"""Kodi boxes paired with the library (add-on plugin.video.mediatheque).

A box asks to be paired (it shows a 6-digit code); someone approves the code
in the integration options; the box then gets its own key, sent in the
``X-Mediatheque-Key`` header. Keys are stored hashed and can be revoked.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
import time
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import DOMAIN

STORAGE_VERSION = 1
KEY_PREFIX = "mtk_"
PAIR_TTL = 600  # seconds
MAX_PENDING = 8
SEEN_EVERY = 3600  # seconds between "last seen" saves


def _hash(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


class KodiBoxes:
    """Paired boxes and pending pairing requests."""

    def __init__(self, hass: HomeAssistant | None, entry_id: str) -> None:
        self.hass = hass
        self._store: Store[dict[str, Any]] | None = (
            Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry_id}.kodi_boxes") if hass else None
        )
        self.boxes: dict[str, dict[str, Any]] = {}
        self.pending: dict[str, dict[str, Any]] = {}
        self._seen: dict[str, float] = {}

    async def async_load(self) -> None:
        if self._store is None:
            return
        data = await self._store.async_load() or {}
        self.boxes = data.get("boxes", {})

    def _save(self) -> None:
        if self._store is not None:
            self._store.async_delay_save(lambda: {"boxes": self.boxes}, 2)

    async def async_flush(self) -> None:
        if self._store is not None:
            await self._store.async_save({"boxes": self.boxes})

    # Pairing -----------------------------------------------------------

    def _purge(self, now: float) -> None:
        for pair_id in [p for p, req in self.pending.items() if req["expires"] < now]:
            del self.pending[pair_id]

    @callback
    def start_pair(self, name: str, address: str | None = None) -> dict[str, Any]:
        """New request: the code to show on the box, and a secret to poll with."""
        now = time.time()
        self._purge(now)
        while len(self.pending) >= MAX_PENDING:
            oldest = min(self.pending, key=lambda p: self.pending[p]["expires"])
            del self.pending[oldest]
        used = {req["code"] for req in self.pending.values()}
        code = f"{secrets.randbelow(1_000_000):06d}"
        while code in used:
            code = f"{secrets.randbelow(1_000_000):06d}"
        pair_id = secrets.token_urlsafe(12)
        self.pending[pair_id] = {
            "code": code,
            "secret": secrets.token_urlsafe(24),
            "name": (name or "Kodi").strip()[:60] or "Kodi",
            "address": address,
            "expires": now + PAIR_TTL,
            "key": None,
        }
        req = self.pending[pair_id]
        return {"pair_id": pair_id, "secret": req["secret"], "code": code, "expires_in": PAIR_TTL}

    @callback
    def drop_pending(self, address: str | None) -> list[str]:
        """Forget the waiting requests of a box (by address); returns their codes."""
        if not address:
            return []
        codes = []
        for pair_id in [p for p, r in self.pending.items() if r["address"] == address and r["key"] is None]:
            codes.append(self.pending.pop(pair_id)["code"])
        return codes

    def pending_requests(self) -> list[dict[str, Any]]:
        now = time.time()
        self._purge(now)
        return [
            {"code": r["code"], "name": r["name"], "address": r["address"]}
            for r in self.pending.values()
            if r["key"] is None
        ]

    @callback
    def approve(self, code: str, user_id: str | None = None) -> dict[str, Any] | None:
        """Approve the request with this code: creates the box and its key."""
        now = time.time()
        self._purge(now)
        code = "".join(ch for ch in str(code) if ch.isdigit())
        req = next((r for r in self.pending.values() if r["code"] == code and r["key"] is None), None)
        if req is None:
            return None
        key = KEY_PREFIX + secrets.token_urlsafe(32)
        box_id = secrets.token_hex(6)
        self.boxes[box_id] = {
            "id": box_id,
            "name": req["name"],
            "key_hash": _hash(key),
            "created": dt_util.utcnow().isoformat(),
            "last_seen": None,
            "address": req["address"],
            "user_id": user_id,
        }
        req["key"] = key
        req["box_id"] = box_id
        req["expires"] = now + 120  # time left for the box to collect its key
        self._save()
        return self.boxes[box_id]

    @callback
    def pair_status(self, pair_id: str, secret: str) -> dict[str, Any]:
        """What the box sees while waiting: pending, approved (with its key once) or expired."""
        self._purge(time.time())
        req = self.pending.get(pair_id)
        if req is None or not hmac.compare_digest(req["secret"], secret or ""):
            return {"status": "expired"}
        if req["key"] is None:
            return {"status": "pending", "code": req["code"]}
        key, box_id = req["key"], req["box_id"]
        del self.pending[pair_id]  # the key is handed out only once
        return {"status": "approved", "key": key, "box_id": box_id, "name": self.boxes[box_id]["name"]}

    # Use ---------------------------------------------------------------

    @callback
    def authenticate(self, key: str | None) -> dict[str, Any] | None:
        if not key or not key.startswith(KEY_PREFIX):
            return None
        digest = _hash(key)
        for box in self.boxes.values():
            if hmac.compare_digest(box["key_hash"], digest):
                now = time.time()
                if now - self._seen.get(box["id"], 0) > SEEN_EVERY:
                    self._seen[box["id"]] = now
                    box["last_seen"] = dt_util.utcnow().isoformat()
                    self._save()
                return box
        return None

    @callback
    def rename(self, box_id: str, name: str) -> None:
        if box_id in self.boxes and name:
            self.boxes[box_id]["name"] = name.strip()[:60]
            self._save()

    @callback
    def remove(self, box_ids: list[str]) -> int:
        removed = 0
        for box_id in box_ids:
            if self.boxes.pop(box_id, None) is not None:
                removed += 1
        if removed:
            self._save()
        return removed
