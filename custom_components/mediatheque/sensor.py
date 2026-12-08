"""Sensor showing the size of the library."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .core import MediathequeConfigEntry
from .const import DOMAIN, NAME, SIGNAL_UPDATED, VERSION
from .library import MediathequeLibrary


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MediathequeConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensor."""
    async_add_entities([MediathequeSensor(entry.runtime_data)])


class MediathequeSensor(SensorEntity):
    """Number of items in the library."""

    _attr_has_entity_name = True
    _attr_translation_key = "items"
    _attr_icon = "mdi:filmstrip-box-multiple"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_should_poll = False
    _unrecorded_attributes = frozenset(
        {"mediatheque_entry_id", "sections", "categories", "scanning", "progress", "error", "revision", "last_check", "watchlist_revision", "kodi_revision"}
    )

    def __init__(self, library: MediathequeLibrary) -> None:
        self.library = library
        entry_id = library.entry.entry_id
        self._attr_unique_id = f"{entry_id}_items"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry_id)},
            name=NAME,
            manufacturer="Médiathèque",
            sw_version=VERSION,
            entry_type=DeviceEntryType.SERVICE,
        )

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                f"{SIGNAL_UPDATED}_{self.library.entry.entry_id}",
                self._handle_update,
            )
        )

    @callback
    def _handle_update(self) -> None:
        self.async_write_ha_state()

    @property
    def native_value(self) -> int:
        counts = self.library.stats()["counts"]
        return counts["movie"] + counts["show"] + counts["album"]

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        stats = self.library.stats()
        return {
            "mediatheque_entry_id": self.library.entry.entry_id,
            "films": stats["counts"]["movie"],
            "series": stats["counts"]["show"],
            "episodes": stats["counts"]["episode"],
            "albums": stats["counts"]["album"],
            "sections": stats["sections"],
            "categories": stats["categories"],
            "scanning": self.library.scanning,
            "progress": self.library.progress,
            "last_scan": self.library.last_scan.isoformat() if self.library.last_scan else None,
            "error": self.library.last_error,
            "revision": self.library.revision,
            "watchlist_revision": self.library.watchlists.revision,
            "kodi_revision": self.library.kodi.revision,
            "last_check": self.library.last_check.isoformat() if self.library.last_check else None,
        }
