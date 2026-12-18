"""Médiathèque NAS: setup, HTTP view, websocket API and services."""

from __future__ import annotations

import hmac
import logging
import os
from typing import Any

from aiohttp import web
import voluptuous as vol

from homeassistant.components import frontend, panel_custom, websocket_api
from homeassistant.components.http import KEY_AUTHENTICATED, HomeAssistantView, StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.typing import ConfigType

from .const import (
    CONF_SIDEBAR,
    DOMAIN,
    IMAGE_URL,
    NAME,
    PANEL_ELEMENT,
    PANEL_URL_PATH,
    CHECK_INTERVAL,
    SCAN_INTERVAL,
    URL_BASE,
    VERSION,
)
from . import api as kodi_api, kodirepo
from .library import MediathequeLibrary
from .i18n import L, set_language
from .player import PlayError, async_play, kodi_players, player_info

_LOGGER = logging.getLogger(__name__)

PLATFORMS = [Platform.SENSOR]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type MediathequeConfigEntry = ConfigEntry[MediathequeLibrary]

FRONTEND_FILE = "mediatheque-panel.js"


def get_library(hass: HomeAssistant, entry_id: str | None = None) -> MediathequeLibrary | None:
    """Return the library of an entry (or the first one)."""
    for entry in hass.config_entries.async_loaded_entries(DOMAIN):
        if entry_id is None or entry.entry_id == entry_id:
            return entry.runtime_data
    return None


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register frontend, HTTP view, websocket commands and service."""
    frontend_dir = os.path.join(os.path.dirname(__file__), "frontend")
    await hass.http.async_register_static_paths(
        [StaticPathConfig(URL_BASE, frontend_dir, cache_headers=False)]
    )
    # Makes the dashboard card available without adding a resource by hand.
    frontend.add_extra_js_url(hass, f"{URL_BASE}/{FRONTEND_FILE}?v={VERSION}")

    hass.http.register_view(MediathequeImageView(hass))
    # HTTP API of the Kodi add-on (needs a long-lived access token).
    kodi_api.async_register(hass)
    # Kodi repository (add-on + skin) for the boxes, no authentication.
    kodirepo.async_register(hass)
    websocket_api.async_register_command(hass, ws_library)
    websocket_api.async_register_command(hass, ws_item)
    websocket_api.async_register_command(hass, ws_scan)
    websocket_api.async_register_command(hass, ws_players)
    websocket_api.async_register_command(hass, ws_play)
    websocket_api.async_register_command(hass, ws_status_set)
    websocket_api.async_register_command(hass, ws_watchlist)
    websocket_api.async_register_command(hass, ws_watchlist_set)
    websocket_api.async_register_command(hass, ws_status)
    websocket_api.async_register_command(hass, ws_problems)

    async def _scan_service(call: ServiceCall) -> None:
        library = get_library(hass)
        if library is None:
            raise ServiceValidationError(L("Médiathèque non configurée", "Library not configured"))
        path = (call.data.get("path") or "").strip().strip("/\\")
        hass.async_create_background_task(
            library.async_scan(full=call.data["full"], path=path or None), f"{DOMAIN}_scan"
        )

    async def _check_service(call: ServiceCall) -> None:
        library = get_library(hass)
        if library is None:
            raise ServiceValidationError(L("Médiathèque non configurée", "Library not configured"))
        await library.async_check()

    hass.services.async_register(
        DOMAIN,
        "scan",
        _scan_service,
        schema=vol.Schema(
            {
                vol.Optional("path"): cv.string,
                vol.Optional("full", default=False): cv.boolean,
            }
        ),
    )
    hass.services.async_register(DOMAIN, "check", _check_service)

    async def _play_service(call: ServiceCall) -> None:
        library = get_library(hass)
        if library is None:
            raise ServiceValidationError(L("Médiathèque non configurée", "Library not configured"))
        await async_play(
            hass,
            library,
            call.data["item_id"],
            call.data.get("episode_id"),
            call.data["player"],
            prepare=call.data.get("prepare"),
        )

    hass.services.async_register(
        DOMAIN,
        "play",
        _play_service,
        schema=vol.Schema(
            {
                vol.Required("item_id"): cv.string,
                vol.Optional("episode_id"): cv.string,
                vol.Required("player"): cv.entity_id,
                vol.Optional("prepare"): {cv.string: cv.boolean},
            }
        ),
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: MediathequeConfigEntry) -> bool:
    """Set up the library from a config entry."""
    set_language(hass.config.language)
    library = MediathequeLibrary(hass, entry)
    await library.async_load()
    entry.runtime_data = library

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    if entry.options.get(CONF_SIDEBAR, True):
        await panel_custom.async_register_panel(
            hass,
            frontend_url_path=PANEL_URL_PATH,
            webcomponent_name=PANEL_ELEMENT,
            sidebar_title=L("Médiathèque", "Media library"),
            sidebar_icon="mdi:filmstrip-box-multiple",
            module_url=f"{URL_BASE}/{FRONTEND_FILE}?v={VERSION}",
            embed_iframe=False,
            require_admin=False,
            config={"entry_id": entry.entry_id},
        )

    @callback
    def _start_scan(_hass: HomeAssistant) -> None:
        # First start: full scan. Afterwards: quick check of what changed.
        entry.async_create_background_task(
            hass, library.async_startup(), f"{DOMAIN}_initial_check"
        )

    # Runs now if Home Assistant is already started, else once it is.
    entry.async_on_unload(async_at_started(hass, _start_scan))

    async def _periodic_scan(_now: Any) -> None:
        await library.async_scan()

    async def _periodic_check(_now: Any) -> None:
        await library.async_check()

    entry.async_on_unload(async_track_time_interval(hass, _periodic_scan, SCAN_INTERVAL))
    entry.async_on_unload(async_track_time_interval(hass, _periodic_check, CHECK_INTERVAL))
    entry.async_on_unload(library.kodi.async_setup_triggers())
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    return True


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: MediathequeConfigEntry) -> bool:
    """Unload a config entry."""
    if entry.options.get(CONF_SIDEBAR, True):
        frontend.async_remove_panel(hass, PANEL_URL_PATH, warn_if_unknown=False)
    await entry.runtime_data.async_flush()
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


# ----------------------------------------------------------------------
# HTTP: artwork
# ----------------------------------------------------------------------


class MediathequeImageView(HomeAssistantView):
    """Serve posters, fanart and thumbnails.

    ``<img>`` tags cannot send the auth header, so access is checked with an
    artwork token handed out to logged-in users over the websocket and to the
    paired Kodi boxes. The token is replaced when a box is revoked or an admin
    regenerates it (options). A path signed by Home Assistant (``authSig``,
    used in the ``mediatheque_new_media`` event) is accepted too.
    """

    url = IMAGE_URL + "/{entry_id}/{item_id}/{art}"
    name = "api:mediatheque:image"
    requires_auth = False

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass

    async def get(
        self, request: web.Request, entry_id: str, item_id: str, art: str
    ) -> web.StreamResponse:
        library = get_library(self.hass, entry_id)
        if library is None:
            return web.Response(status=404)
        if not request.get(KEY_AUTHENTICATED):  # not a signed path
            token = request.query.get("t", "")
            if not token or not hmac.compare_digest(token, library.token):
                return web.Response(status=403)
        rel = library.art_rel_path(item_id, art)
        if not rel:
            return web.Response(status=404)
        try:
            width = int(request.query.get("w", "0")) or None
        except ValueError:
            width = None
        result = await self.hass.async_add_executor_job(library.render_image, rel, width)
        if result is None:
            return web.Response(status=404)
        path, content_type = result
        return web.FileResponse(
            path,
            headers={
                "Content-Type": content_type,
                "Cache-Control": "private, max-age=604800",
            },
        )


# ----------------------------------------------------------------------
# Websocket API (used by the panel and the card)
# ----------------------------------------------------------------------


def _library_or_error(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> MediathequeLibrary | None:
    library = get_library(hass, msg.get("entry_id"))
    if library is None:
        connection.send_error(msg["id"], "not_found", L("Médiathèque non configurée", "Library not configured"))
    return library


def _status(library: MediathequeLibrary) -> dict[str, Any]:
    return {
        "entry_id": library.entry.entry_id,
        "token": library.token,
        "image_url": IMAGE_URL,
        "scanning": library.scanning,
        "progress": library.progress,
        "revision": library.revision,
        "last_scan": library.last_scan.isoformat() if library.last_scan else None,
        "error": library.last_error,
        "root": library.root,
        "network_path": library.network_path,
        "can_play": bool(library.players),
        "title": NAME,
    }


@websocket_api.websocket_command(
    {vol.Required("type"): "mediatheque/library", vol.Optional("entry_id"): str}
)
@callback
def ws_library(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """Everything needed for the grid: sections + light items."""
    if (library := _library_or_error(hass, connection, msg)) is None:
        return
    connection.send_result(
        msg["id"],
        {
            **_status(library),
            "sections": library.sections(),
            "categories": library.categories(),
            "items": library.flat_items(),
        },
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): "mediatheque/item",
        vol.Required("item_id"): str,
        vol.Optional("entry_id"): str,
    }
)
@callback
def ws_item(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """Full details of one item (seasons, episodes, tracks…)."""
    if (library := _library_or_error(hass, connection, msg)) is None:
        return
    details = library.item_details(msg["item_id"])
    if details is None:
        connection.send_error(msg["id"], "not_found", L("Élément introuvable", "Item not found"))
        return
    connection.send_result(msg["id"], details)


@websocket_api.websocket_command(
    {
        vol.Required("type"): "mediatheque/scan",
        vol.Optional("mode", default="scan"): vol.In(["scan", "check"]),
        vol.Optional("path"): str,
        vol.Optional("full", default=False): bool,
        vol.Optional("entry_id"): str,
    }
)
@websocket_api.require_admin
@callback
def ws_scan(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """Start a quick check, a rescan of one folder, or a whole rescan."""
    if (library := _library_or_error(hass, connection, msg)) is None:
        return
    if msg["mode"] == "check":
        job = library.async_check()
    else:
        job = library.async_scan(full=msg["full"], path=msg.get("path") or None)
    library.entry.async_create_background_task(hass, job, f"{DOMAIN}_scan")
    connection.send_result(msg["id"], _status(library))



@websocket_api.websocket_command(
    {vol.Required("type"): "mediatheque/players", vol.Optional("entry_id"): str}
)
@callback
def ws_players(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """Kodi players offered for playback, with their current state."""
    if (library := _library_or_error(hass, connection, msg)) is None:
        return
    available = set(kodi_players(hass))
    players = [player_info(hass, p) for p in library.players if p in available]
    for info in players:
        info["default"] = info["entity_id"] == library.default_player
    if players and not any(p["default"] for p in players):
        players[0]["default"] = True
    connection.send_result(msg["id"], players)


@websocket_api.websocket_command(
    {
        vol.Required("type"): "mediatheque/status/set",
        vol.Required("item_id"): str,
        vol.Optional("episode_id"): str,
        vol.Required("action"): vol.In(["reset", "watched", "unwatched"]),
        vol.Optional("entry_id"): str,
    }
)
@websocket_api.async_response
async def ws_status_set(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """Reset a resume point / mark watched or unwatched, in Kodi's library."""
    if (library := _library_or_error(hass, connection, msg)) is None:
        return
    try:
        await library.kodi.async_set(msg["item_id"], msg.get("episode_id"), msg["action"])
    except PlayError as err:
        connection.send_error(msg["id"], "status_failed", str(err))
        return
    connection.send_result(msg["id"], library.kodi.summary())


@websocket_api.websocket_command(
    {
        vol.Required("type"): "mediatheque/play",
        vol.Required("item_id"): str,
        vol.Optional("episode_id"): str,
        vol.Required("player"): str,
        vol.Optional("dry_run", default=False): bool,
        vol.Optional("prepare"): {str: bool},
        vol.Optional("entry_id"): str,
    }
)
@websocket_api.async_response
async def ws_play(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """Prepare the room and play (may take a while if the box must boot)."""
    if (library := _library_or_error(hass, connection, msg)) is None:
        return
    try:
        result = await async_play(
            hass,
            library,
            msg["item_id"],
            msg.get("episode_id"),
            msg["player"],
            dry_run=msg["dry_run"],
            prepare=msg.get("prepare"),
        )
    except PlayError as err:
        connection.send_error(msg["id"], "play_failed", str(err))
        return
    connection.send_result(msg["id"], result)


@websocket_api.websocket_command(
    {vol.Required("type"): "mediatheque/watchlist", vol.Optional("entry_id"): str}
)
@websocket_api.async_response
async def ws_watchlist(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """« À voir » lists of every user, and who is asking."""
    if (library := _library_or_error(hass, connection, msg)) is None:
        return
    wl = library.watchlists
    users = await wl.async_users(include=connection.user.id)
    connection.send_result(
        msg["id"],
        {
            "current": connection.user.id,
            "users": users,
            "lists": {u["id"]: wl.lists.get(u["id"], []) for u in users},
            "revision": wl.revision,
        },
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): "mediatheque/watchlist/set",
        vol.Required("item_id"): str,
        vol.Required("add"): bool,
        vol.Optional("user_id"): str,
        vol.Optional("entry_id"): str,
    }
)
@websocket_api.async_response
async def ws_watchlist_set(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """Add/remove an item to a user's list (the caller's by default)."""
    if (library := _library_or_error(hass, connection, msg)) is None:
        return
    user_id = msg.get("user_id") or connection.user.id
    if user_id not in {
        u["id"] for u in await library.watchlists.async_users(include=connection.user.id)
    }:
        connection.send_error(msg["id"], "unknown_user", "Utilisateur inconnu")
        return
    if msg["add"] and msg["item_id"] not in library.nodes:
        connection.send_error(msg["id"], "not_found", L("Élément introuvable", "Item not found"))
        return
    library.watchlists.set(user_id, msg["item_id"], msg["add"])
    connection.send_result(
        msg["id"], {"user_id": user_id, "ids": library.watchlists.ids(user_id)}
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): "mediatheque/status",
        vol.Optional("sync", default=False): bool,
        vol.Optional("entry_id"): str,
    }
)
@websocket_api.async_response
async def ws_status(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """Watched / in-progress status from Kodi (optionally refreshed first)."""
    if (library := _library_or_error(hass, connection, msg)) is None:
        return
    if msg["sync"]:
        await library.kodi.async_sync()
    connection.send_result(msg["id"], library.kodi.summary())


@websocket_api.websocket_command(
    {vol.Required("type"): "mediatheque/problems", vol.Optional("entry_id"): str}
)
@callback
def ws_problems(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """Maintenance report."""
    if (library := _library_or_error(hass, connection, msg)) is None:
        return
    connection.send_result(msg["id"], library.problems())
