"""Where the library index is kept.

The index (several MB for a big share) can be rebuilt by a scan at any time,
so by default it lives in ``<config>/.cache/mediatheque`` — a folder Home
Assistant OS leaves out of its backups. The small part that matters (image
token, date of the last scan) always stays in ``.storage``.
Option "Include the index in backups" keeps everything in ``.storage``.
"""

from __future__ import annotations

from collections.abc import Callable
import logging
import os
from typing import Any

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.json import save_json
from homeassistant.helpers.storage import Store
from homeassistant.util.json import load_json

from .const import DOMAIN, STORAGE_VERSION

_LOGGER = logging.getLogger(__name__)


class IndexStore:
    """Store-like object: metadata in .storage, index in .cache (or both in .storage)."""

    def __init__(self, hass: HomeAssistant, entry_id: str, cache_dir: str, in_backup: bool) -> None:
        self.hass = hass
        self.in_backup = in_backup
        self._meta: Store[dict[str, Any]] = Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry_id}")
        self.path = os.path.join(cache_dir, f"index_{entry_id}.json")
        self._timer: CALLBACK_TYPE | None = None
        self._pending: Callable[[], dict[str, Any]] | None = None

    async def async_load(self) -> dict[str, Any]:
        data = await self._meta.async_load() or {}
        if self.in_backup:
            if "index" not in data:
                cached = await self.hass.async_add_executor_job(self._read)
                if isinstance(cached, dict) and cached.get("nodes") is not None:
                    data["index"] = cached
                    await self.async_save(data)
            return data
        legacy = data.pop("index", None)
        cached = await self.hass.async_add_executor_job(self._read)
        if isinstance(cached, dict) and cached.get("nodes") is not None:
            data["index"] = cached
        elif legacy is not None:
            # Index saved in .storage by an older version: move it to the cache.
            data["index"] = legacy
            await self.async_save(data)
            _LOGGER.info("Library index moved to %s (left out of backups)", self.path)
        return data

    async def async_save(self, data: dict[str, Any]) -> None:
        self._cancel()
        if self.in_backup:
            await self._meta.async_save(data)
            await self.hass.async_add_executor_job(self._remove)
            return
        await self.hass.async_add_executor_job(self._write, data.get("index") or {})
        await self._meta.async_save({k: v for k, v in data.items() if k != "index"})

    @callback
    def async_delay_save(self, data_func: Callable[[], dict[str, Any]], delay: float) -> None:
        self._pending = data_func
        if self._timer is None:
            self._timer = async_call_later(self.hass, delay, self._fire)

    @callback
    def _fire(self, _now: Any) -> None:
        self._timer = None
        if (func := self._pending) is not None:
            self._pending = None
            self.hass.async_create_task(self.async_save(func()), eager_start=False)

    def _cancel(self) -> None:
        if self._timer is not None:
            self._timer()
            self._timer = None
        self._pending = None

    # executor ------------------------------------------------------------

    def _read(self) -> Any:
        if not os.path.exists(self.path):
            return None
        try:
            return load_json(self.path, default=None)
        except Exception as err:  # noqa: BLE001 - a broken cache is simply rebuilt
            _LOGGER.warning("Unreadable index cache %s: %s", self.path, err)
            return None

    def _write(self, index: dict[str, Any]) -> None:
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        save_json(self.path, index, atomic_writes=True)

    def _remove(self) -> None:
        if os.path.exists(self.path):
            os.remove(self.path)
