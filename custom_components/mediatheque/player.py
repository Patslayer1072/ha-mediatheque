"""Play a film or an episode on a Kodi box.

Steps:
1. run the room's preparation script, if one exists
   (``script.mediatheque_before_<kodi object id>`` or ``script.mediatheque_avant_…``: turn the TV/amp on, wake the box…);
2. wait until Home Assistant's Kodi integration reaches the box;
3. find the item in Kodi's own library (keeps resume points and watched
   status), else build the file URL from Kodi's video sources;
4. ``Player.Open`` with resume.

Kodi JSON-RPC calls go through the Kodi integration's ``kodi.call_method``
service; its answer comes back as a ``kodi_call_method_result`` event.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
import logging
from typing import Any

from homeassistant.const import STATE_OFF, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError

from .i18n import L
from homeassistant.helpers import entity_registry as er

_LOGGER = logging.getLogger(__name__)

EVENT_KODI_RESULT = "kodi_call_method_result"
READY_TIMEOUT = 150  # seconds to wait for a box to boot
CALL_TIMEOUT = 15
OPEN_TIMEOUT = 25
NOT_READY = (STATE_OFF, STATE_UNAVAILABLE, STATE_UNKNOWN, None)


class PlayError(HomeAssistantError):
    """Playback could not be started (message shown to the user)."""


def kodi_players(hass: HomeAssistant) -> list[str]:
    """All media players provided by the Kodi integration."""
    registry = er.async_get(hass)
    return sorted(
        entry.entity_id
        for entry in registry.entities.values()
        if entry.platform == "kodi" and entry.domain == "media_player" and not entry.disabled
    )


PREPARE_PREFIXES = ("script.mediatheque_before_", "script.mediatheque_avant_")


def prepare_script(hass: HomeAssistant, entity_id: str) -> str | None:
    """The room's preparation script, if one exists (English or French name)."""
    object_id = entity_id.split(".", 1)[1]
    return next(
        (f"{p}{object_id}" for p in PREPARE_PREFIXES if hass.states.get(f"{p}{object_id}")), None
    )


def player_info(hass: HomeAssistant, entity_id: str) -> dict[str, Any]:
    state = hass.states.get(entity_id)
    return {
        "entity_id": entity_id,
        "name": (state.attributes.get("friendly_name") if state else None) or entity_id,
        "state": state.state if state else None,
        "ready": bool(state and state.state not in NOT_READY),
        "script": prepare_script(hass, entity_id),
    }


def _start_call(hass: HomeAssistant, entity_id: str, method: str, params: dict) -> None:
    """Send a JSON-RPC call without waiting for the service to return.

    The Kodi integration only returns when Kodi answers; if its websocket
    drops meanwhile that can take a minute. The answer is read from the
    result event instead, with our own timeout.
    """

    async def _call() -> None:
        try:
            await hass.services.async_call(
                "kodi",
                "call_method",
                {"entity_id": entity_id, "method": method, **params},
                blocking=True,
            )
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("kodi.call_method %s on %s failed: %s", method, entity_id, err)

    hass.async_create_background_task(_call(), f"mediatheque_kodi_{method}")


async def _open(hass: HomeAssistant, entity_id: str, item: dict) -> None:
    """Player.Open, confirmed by Kodi's answer *or* by the player starting to play.

    The answer can get lost when the box's websocket reconnects while the
    video starts, even though playback did start.
    """
    loop = hass.loop
    done: asyncio.Future = loop.create_future()

    @callback
    def _result(event: Event) -> None:
        data = event.data
        if data.get("entity_id") != entity_id or data.get("input", {}).get("method") != "Player.Open":
            return
        if data.get("result_ok") and not done.done():
            done.set_result(True)
        elif not done.done():
            refused[0] = data.get("result")

    @callback
    def _state(event: Event) -> None:
        if event.data.get("entity_id") != entity_id:
            return
        new = event.data.get("new_state")
        if new is not None and new.state in ("playing", "paused") and not done.done():
            done.set_result(True)

    refused: list[Any] = [None]
    unsubs = [
        hass.bus.async_listen(EVENT_KODI_RESULT, _result),
        hass.bus.async_listen("state_changed", _state),
    ]
    try:
        _start_call(hass, entity_id, "Player.Open", {"item": item, "options": {"resume": True}})
        await asyncio.wait_for(done, OPEN_TIMEOUT)
    except TimeoutError as err:
        if refused[0] is not None:
            raise PlayError(L(f"Kodi a refusé la lecture : {refused[0]}", f"Kodi refused to play: {refused[0]}")) from err
        raise PlayError(L("Kodi n'a pas confirmé le démarrage de la lecture", "Kodi did not confirm that playback started")) from err
    finally:
        for unsub in unsubs:
            unsub()


def _kodi_client(hass: HomeAssistant, entity_id: str) -> Any:
    """The Kodi integration's own JSON-RPC client for a player, if reachable.

    Calling it directly returns the result without going through the event
    bus (whose events the recorder would store, which matters for the large
    library queries of the watched-status sync).
    """
    component = hass.data.get("entity_components", {}).get("media_player")
    entity = component.get_entity(entity_id) if component else None
    client = getattr(entity, "_kodi", None)
    return client if client is not None and hasattr(client, "call_method") else None


async def kodi_call(
    hass: HomeAssistant, entity_id: str, method: str, timeout: float = CALL_TIMEOUT, **params: Any
) -> Any:
    """Call a Kodi JSON-RPC method and return its result."""
    if (client := _kodi_client(hass, entity_id)) is not None:
        try:
            return await asyncio.wait_for(client.call_method(method, **params), timeout)
        except TimeoutError as err:
            raise PlayError(L(f"Kodi ne répond pas ({method})", f"Kodi is not responding ({method})")) from err
        except Exception as err:  # noqa: BLE001 - jsonrpc errors of all kinds
            raise PlayError(L(f"Kodi : {method} a échoué ({err})", f"Kodi: {method} failed ({err})")) from err
    loop = hass.loop
    future: asyncio.Future = loop.create_future()

    @callback
    def _listener(event: Event) -> None:
        data = event.data
        if data.get("entity_id") != entity_id or data.get("input", {}).get("method") != method:
            return
        if not future.done():
            future.set_result(data)

    unsub = hass.bus.async_listen(EVENT_KODI_RESULT, _listener)
    try:
        _start_call(hass, entity_id, method, params)
        data = await asyncio.wait_for(future, timeout)
    except TimeoutError as err:
        raise PlayError(L(f"Kodi ne répond pas ({method})", f"Kodi is not responding ({method})")) from err
    finally:
        unsub()
    if not data.get("result_ok"):
        raise PlayError(L(f"Kodi a refusé {method} : {data.get('result')}", f"Kodi refused {method}: {data.get('result')}"))
    return data.get("result")


async def _wait_ready(hass: HomeAssistant, entity_id: str, timeout: int) -> bool:
    def ready() -> bool:
        state = hass.states.get(entity_id)
        return bool(state and state.state not in NOT_READY)

    if ready():
        return True
    deadline = hass.loop.time() + timeout
    tick = 0
    while hass.loop.time() < deadline:
        await asyncio.sleep(3)
        if ready():
            return True
        tick += 1
        if tick % 4 == 0:
            # Nudge the Kodi integration to try connecting again sooner.
            await hass.services.async_call(
                "homeassistant", "update_entity", {"entity_id": entity_id}, blocking=False
            )
    return False


def _match_path(kodi_file: str, rel_dir: str, filename: str) -> bool:
    tail = f"{rel_dir}/{filename}".casefold() if rel_dir else filename.casefold()
    return kodi_file.replace("\\", "/").casefold().endswith(tail)


async def _find_in_library(
    hass: HomeAssistant, entity_id: str, kind: str, rel_dir: str, filename: str, strict: bool = True
) -> dict | None:
    method, key, id_key = (
        ("VideoLibrary.GetMovies", "movies", "movieid")
        if kind == "movie"
        else ("VideoLibrary.GetEpisodes", "episodes", "episodeid")
    )
    result = await kodi_call(
        hass,
        entity_id,
        method,
        filter={"field": "filename", "operator": "is", "value": filename},
        properties=["file", "title"],
    )
    items = (result or {}).get(key) or []
    if not items:
        return None
    best = next((i for i in items if _match_path(i.get("file", ""), rel_dir, filename)), None)
    if best is None:
        if strict:
            _LOGGER.info(
                "%s: Kodi library has %s only at %s, not in %s: playing from the sources",
                entity_id, filename, [i.get("file") for i in items], rel_dir,
            )
            return None
        best = items[0]
    return {id_key: best[id_key]}


async def _file_url(hass: HomeAssistant, entity_id: str, rel_dir: str, filename: str) -> str | None:
    """Kodi URL of a file, from the box's video sources (smb://…, nfs://…)."""
    result = await kodi_call(hass, entity_id, "Files.GetSources", media="video")
    parts = [p for p in rel_dir.split("/") if p] + [filename]
    lowered = [p.casefold() for p in parts]
    best: tuple[int, str] | None = None
    for source in (result or {}).get("sources", []):
        path = source.get("file", "").rstrip("/")
        if not path or path.startswith(("multipath://", "special://", "addons://")):
            continue
        segs = [s.casefold() for s in path.split("/")]
        # Longest k such that the source ends with the first k parts of our path.
        for k in range(min(len(segs), len(parts) - 1), 0, -1):
            if segs[-k:] == lowered[:k]:
                if best is None or k > best[0]:
                    best = (k, path + "/" + "/".join(parts[k:]))
                break
    return best[1] if best else None


def locate(node: dict, episode_id: str | None) -> tuple[str, str, str, str]:
    """(kind, folder relative to the share, file name, label) of a film or episode."""
    rel_path = node["path"].removesuffix("#loose")
    if node["kind"] == "movie":
        if not node.get("video"):
            raise PlayError(L("Aucun fichier vidéo pour ce titre", "No video file for this title"))
        return "movie", rel_path, node["video"], node["title"]
    if node["kind"] == "show":
        pairs = [(s, ep) for s in node["seasons"] for ep in s["episodes"]]
        season, episode = next(
            ((s, ep) for s, ep in pairs if episode_id is None or ep["id"] == episode_id),
            (None, None),
        )
        if episode is None or not episode.get("file"):
            raise PlayError(L("Épisode introuvable", "Episode not found"))
        label = f"{node['title']} – {episode.get('title', '')}"
        return "episode", season.get("path") or rel_path, episode["file"], label
    raise PlayError(L("Seuls les films et les épisodes peuvent être lus", "Only movies and episodes can be played"))


async def find_in_kodi(
    hass: HomeAssistant, entity_id: str, node: dict, episode_id: str | None
) -> tuple[str, int]:
    """("movie"|"episode", Kodi library id) of a film or episode."""
    kind, rel_dir, filename, _label = locate(node, episode_id)
    item = await _find_in_library(hass, entity_id, kind, rel_dir, filename, strict=False)
    if item is None:
        raise PlayError(L("Ce titre n'est pas dans la bibliothèque Kodi", "This title is not in the Kodi library"))
    return kind, next(iter(item.values()))


async def async_play(
    hass: HomeAssistant,
    library: Any,
    item_id: str,
    episode_id: str | None,
    player: str,
    status: Callable[[str], None] | None = None,
    dry_run: bool = False,
    prepare: dict[str, bool] | None = None,
) -> dict[str, Any]:
    """Prepare the room and start playback. Returns a summary."""

    def say(text: str) -> None:
        _LOGGER.debug("%s: %s", player, text)
        if status:
            status(text)

    node = library.nodes.get(item_id)
    if node is None:
        raise PlayError(L("Élément introuvable dans la médiathèque", "Item not found in the library"))
    if player not in kodi_players(hass):
        raise PlayError(L(f"{player} n'est pas un lecteur Kodi", f"{player} is not a Kodi player"))

    kind, rel_dir, filename, label = locate(node, episode_id)

    info = player_info(hass, player)
    if dry_run and not info["ready"]:
        raise PlayError(L(f"{info['name']} est éteint (test sans allumage)", f"{info['name']} is off (test without power-on)"))
    if info["script"] and not dry_run:
        say(L("Allumage…", "Powering on…"))
        data: dict[str, Any] = {"entity_id": info["script"]}
        if prepare:
            # Devices ticked in the panel (the script's boolean fields).
            data["variables"] = dict(prepare)
        await hass.services.async_call("script", "turn_on", data, blocking=False)
    if not info["ready"]:
        say(L(f"Attente de {info['name']}…", f"Waiting for {info['name']}…"))
        if not await _wait_ready(hass, player, READY_TIMEOUT):
            raise PlayError(
                L(f"{info['name']} ne répond pas : la box est-elle allumée ?", f"{info['name']} is not responding: is the device on?")
            )
        await asyncio.sleep(4)  # let Kodi finish starting up

    say(L("Recherche dans Kodi…", "Looking up in Kodi…"))
    item = await _find_in_library(hass, player, kind, rel_dir, filename)
    how = L("bibliothèque Kodi", "Kodi library")
    if item is None:
        url = await _file_url(hass, player, rel_dir, filename)
        if url is None:
            raise PlayError(
                L(f"{info['name']} ne connaît pas ce fichier (ni dans sa bibliothèque, ni dans ses sources)", f"{info['name']} does not know this file (neither in its library nor in its sources)")
            )
        item, how = {"file": url}, url
    if dry_run:
        return {"title": label, "player": info["name"], "via": how, "item": item, "dry_run": True}
    say(L("Lecture…", "Playing…"))
    await _open(hass, player, item)
    _LOGGER.info("Playing %s on %s (%s)", label, player, how)
    return {"title": label, "player": info["name"], "via": how}
