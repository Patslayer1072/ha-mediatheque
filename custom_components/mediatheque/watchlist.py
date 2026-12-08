"""« À voir » lists, one per Home Assistant user."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import DOMAIN

STORAGE_VERSION = 1


class Watchlists:
    """Per-user lists of library item ids, newest first."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry_id: str,
        on_change: Callable[[], None],
        allowed: list[str] | None = None,
    ) -> None:
        self.hass = hass
        self.allowed = set(allowed or [])
        self._store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, f"{DOMAIN}.{entry_id}.watchlists"
        )
        self.lists: dict[str, list[dict[str, str]]] = {}
        self.revision = 0
        self._on_change = on_change

    async def async_load(self) -> None:
        data = await self._store.async_load() or {}
        self.lists = data.get("lists", {})

    def _data(self) -> dict[str, Any]:
        return {"lists": self.lists}

    async def async_users(self, include: str | None = None) -> list[dict[str, Any]]:
        """Users offered in the list picker.

        The ones chosen in the options (all real users when none are chosen),
        plus ``include`` (the person asking always has their own list).
        """
        users = await self.hass.auth.async_get_users()
        return sorted(
            (
                {"id": user.id, "name": user.name or "?"}
                for user in users
                if user.is_active
                and not user.system_generated
                and (not self.allowed or user.id in self.allowed or user.id == include)
            ),
            key=lambda u: u["name"].casefold(),
        )

    def ids(self, user_id: str) -> list[str]:
        return [entry["id"] for entry in self.lists.get(user_id, [])]

    @callback
    def set(self, user_id: str, item_id: str, add: bool) -> bool:
        """Add/remove an item. Returns True if something changed."""
        entries = self.lists.setdefault(user_id, [])
        present = any(e["id"] == item_id for e in entries)
        if add and not present:
            entries.insert(0, {"id": item_id, "added": dt_util.utcnow().isoformat()})
        elif not add and present:
            self.lists[user_id] = [e for e in entries if e["id"] != item_id]
        else:
            return False
        self.revision += 1
        self._store.async_delay_save(self._data, 2)
        self._on_change()
        return True

    async def async_flush(self) -> None:
        await self._store.async_save(self._data())
