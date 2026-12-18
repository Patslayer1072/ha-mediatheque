"""Watched / in-progress status, read from Kodi.

The Kodi boxes share one SQL library, so any box that is on knows the
status of everything. The first reachable player is asked for the films
and episodes that have been watched or started, matched to the
library by file name.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
import logging
from typing import Any

from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .player import NOT_READY, PlayError, find_in_kodi, kodi_call
from .i18n import L

_LOGGER = logging.getLogger(__name__)

SYNC_INTERVAL = timedelta(minutes=15)
AFTER_STOP_DELAY = 20  # seconds after playback stops (Kodi saves its bookmark)
LIB_TIMEOUT = 90
PAGE_SIZE = 100  # items per library query

WATCHED_FILTER = {
    "or": [
        {"field": "playcount", "operator": "greaterthan", "value": "0"},
        {"field": "inprogress", "operator": "true", "value": ""},
    ]
}


def _base(path: str) -> str:
    return path.replace("\\", "/").rsplit("/", 1)[-1].casefold()


def _entry(item: dict) -> dict[str, Any] | None:
    resume = item.get("resume") or {}
    watched = (item.get("playcount") or 0) > 0
    position = int(resume.get("position") or 0)
    total = int(resume.get("total") or 0)
    if not watched and not position:
        return None
    out: dict[str, Any] = {"w": 1 if watched else 0}
    if position and total:
        out["p"] = position
        out["t"] = total
    if last := item.get("lastplayed"):
        out["l"] = last  # "2026-11-24 12:33:09"
    return out


class KodiStatus:
    """Status of films (by item id) and episodes (by episode id)."""

    def __init__(self, hass: HomeAssistant, library: Any, on_change: Callable[[], None]) -> None:
        self.hass = hass
        self.library = library
        self._store: Store[dict[str, Any]] = Store(
            hass, 1, f"{DOMAIN}.{library.entry.entry_id}.kodi_status"
        )
        self.movies: dict[str, dict] = {}
        self.episodes: dict[str, dict] = {}
        self.updated: str | None = None
        self.source: str | None = None
        self.revision = 0
        self._on_change = on_change
        self._syncing = False
        self.stats: dict[str, Any] = {}
        self._pending_unsub: Callable[[], None] | None = None

    async def async_load(self) -> None:
        data = await self._store.async_load() or {}
        self.movies = data.get("movies", {})
        self.episodes = data.get("episodes", {})
        self.updated = data.get("updated")
        self.source = data.get("source")

    def _data(self) -> dict[str, Any]:
        return {
            "movies": self.movies,
            "episodes": self.episodes,
            "updated": self.updated,
            "source": self.source,
        }

    # ------------------------------------------------------------------

    def _source_player(self) -> str | None:
        """First player that is on (the default one first)."""
        order = list(self.library.players)
        if self.library.default_player in order:
            order.remove(self.library.default_player)
            order.insert(0, self.library.default_player)
        for entity_id in order:
            state = self.hass.states.get(entity_id)
            if state and state.state not in NOT_READY:
                return entity_id
        return None

    async def _get_all(self, player: str, method: str, key: str) -> list[dict]:
        """Watched/started items of a library query, read page by page.

        Each answer comes back as a ``kodi_call_method_result`` event; small
        pages keep those events (stored by the recorder) small.
        """
        items: list[dict] = []
        while True:
            result = await kodi_call(
                self.hass,
                player,
                method,
                timeout=LIB_TIMEOUT,
                filter=WATCHED_FILTER,
                properties=["file", "playcount", "resume", "lastplayed"],
                limits={"start": len(items), "end": len(items) + PAGE_SIZE},
            )
            page = (result or {}).get(key) or []
            items.extend(page)
            total = ((result or {}).get("limits") or {}).get("total")
            if len(page) < PAGE_SIZE or total is None or len(items) >= total:
                return items

    async def async_sync(self) -> bool:
        """Read the status from Kodi. Returns False if no box was reachable."""
        if self._syncing:
            return True
        player = self._source_player()
        if player is None:
            _LOGGER.debug("No Kodi box is on, watched status not refreshed")
            return False
        self._syncing = True
        try:
            movies = await self._get_all(player, "VideoLibrary.GetMovies", "movies")
            episodes = await self._get_all(player, "VideoLibrary.GetEpisodes", "episodes")
        except PlayError as err:
            _LOGGER.warning("Watched status not refreshed from %s: %s", player, err)
            return False
        finally:
            self._syncing = False

        new_movies, new_episodes = self._match(movies, episodes)
        changed = new_movies != self.movies or new_episodes != self.episodes
        self.movies, self.episodes = new_movies, new_episodes
        self.updated = dt_util.utcnow().isoformat()
        self.source = player
        if changed:
            self.revision += 1
            self._store.async_delay_save(self._data, 5)
            _LOGGER.info(
                "Watched status from %s: %s films, %s episodes watched or started",
                player,
                len(new_movies),
                len(new_episodes),
            )
            self._prune_watchlists()
            self._on_change()
        return True

    def _match(self, movies: list[dict], episodes: list[dict]) -> tuple[dict, dict]:
        """Kodi items -> library ids, by file name."""
        by_video: dict[str, str] = {}
        by_episode: dict[str, str] = {}
        for node in self.library.nodes.values():
            if node["kind"] == "movie" and node.get("video"):
                by_video[node["video"].casefold()] = node["id"]
            elif node["kind"] == "show":
                for season in node["seasons"]:
                    for ep in season["episodes"]:
                        if ep.get("file"):
                            by_episode[ep["file"].casefold()] = ep["id"]
        out_movies: dict[str, dict] = {}
        unmatched: list[str] = []
        for item in movies:
            file = item.get("file", "")
            if file.startswith("stack://"):
                file = file.split(" , ")[0].removeprefix("stack://")
            item_id = by_video.get(_base(file))
            if item_id is None:
                unmatched.append(file)
            elif entry := _entry(item):
                out_movies[item_id] = entry
        out_episodes: dict[str, dict] = {}
        unmatched_eps: list[str] = []
        for item in episodes:
            ep_id = by_episode.get(_base(item.get("file", "")))
            if ep_id is None:
                unmatched_eps.append(item.get("file", ""))
            elif entry := _entry(item):
                out_episodes[ep_id] = entry
        self.stats = {
            "kodi_movies": len(movies),
            "kodi_episodes": len(episodes),
            "unmatched_movies": len(unmatched),
            "unmatched_episodes": len(unmatched_eps),
            "unmatched_samples": (unmatched[:5] + unmatched_eps[:5]),
        }
        return out_movies, out_episodes

    async def async_set(self, item_id: str, episode_id: str | None, action: str) -> None:
        """Reset the resume point, or mark as watched / unwatched, in Kodi."""
        node = self.library.nodes.get(item_id)
        if node is None:
            raise PlayError(L("Élément introuvable dans la médiathèque", "Item not found in the library"))
        if node["kind"] == "show" and not episode_id:
            raise PlayError(L("Choisis un épisode", "Pick an episode"))
        player = self._source_player()
        if player is None:
            raise PlayError(L("Aucune box Kodi n'est allumée : il en faut une pour modifier la bibliothèque", "No Kodi device is on: one is needed to update the library"))
        kind, kodi_id = await find_in_kodi(self.hass, player, node, episode_id)
        now = dt_util.now().strftime("%Y-%m-%d %H:%M:%S")
        params: dict[str, Any] = {"resume": {"position": 0, "total": 0}}
        if action == "watched":
            params.update(playcount=1, lastplayed=now)
        elif action == "unwatched":
            params["playcount"] = 0
        if kind == "movie":
            await kodi_call(self.hass, player, "VideoLibrary.SetMovieDetails", movieid=kodi_id, **params)
            table, key = self.movies, item_id
        else:
            await kodi_call(self.hass, player, "VideoLibrary.SetEpisodeDetails", episodeid=kodi_id, **params)
            table, key = self.episodes, episode_id
        # Update right away; the next sync confirms it.
        entry = dict(table.get(key) or {})
        entry.pop("p", None)
        entry.pop("t", None)
        if action == "watched":
            entry.update(w=1, l=now)
        elif action == "unwatched":
            entry["w"] = 0
        if entry.get("w"):
            table[key] = entry
        else:
            table.pop(key, None)
        _LOGGER.info("%s: %s (%s)", node["title"], action, episode_id or item_id)
        self.revision += 1
        self._store.async_delay_save(self._data, 5)
        if action == "watched":
            self._prune_watchlists()
        self._on_change()
        self._schedule(5)

    # ------------------------------------------------------------------
    # Derived views
    # ------------------------------------------------------------------

    def show_progress(self, node: dict) -> dict[str, Any] | None:
        """Watched count and the episode to play next for a show."""
        ordered = [
            (season["number"], ep)
            for season in sorted(node["seasons"], key=lambda s: (s["number"] == 0, s["number"]))
            for ep in season["episodes"]
        ]
        if not ordered:
            return None
        watched = 0
        last = None
        in_progress = None
        for _num, ep in ordered:
            status = self.episodes.get(ep["id"])
            if not status:
                continue
            if status.get("w"):
                watched += 1
            elif status.get("p"):
                in_progress = in_progress or ep
            if status.get("l") and (last is None or status["l"] > last):
                last = status["l"]
        if not watched and in_progress is None:
            return None
        nxt = in_progress
        if nxt is None:
            # First unwatched episode after the last watched one (specials last).
            last_watched_index = max(
                i for i, (_n, ep) in enumerate(ordered) if self.episodes.get(ep["id"], {}).get("w")
            )
            nxt = next(
                (
                    ep
                    for n, ep in ordered[last_watched_index + 1 :]
                    if n != 0 and not self.episodes.get(ep["id"], {}).get("w")
                ),
                None,
            )
        total = sum(1 for n, _ep in ordered if n != 0)
        out: dict[str, Any] = {
            "watched": watched,
            "total": total,
            "all": watched >= total,
            "l": last,
        }
        if nxt is not None:
            season_num = next(n for n, ep in ordered if ep is nxt)
            out["next"] = {
                "id": nxt["id"],
                "label": f"S{season_num:02d}E{(nxt.get('episode') or 0):02d}",
                "title": nxt.get("title"),
            }
        return out

    def summary(self) -> dict[str, Any]:
        """Compact status for the panel."""
        shows: dict[str, dict] = {}
        for node in self.library.nodes.values():
            if node["kind"] == "show" and (progress := self.show_progress(node)):
                shows[node["id"]] = progress
        return {
            "movies": self.movies,
            "episodes": self.episodes,
            "shows": shows,
            "updated": self.updated,
            "source": self.source,
            "revision": self.revision,
            "stats": self.stats,
        }

    # ------------------------------------------------------------------

    @callback
    def _prune_watchlists(self) -> None:
        """Remove watched films (and fully watched series) from « À voir »."""
        wl = self.library.watchlists
        for user_id, entries in list(wl.lists.items()):
            for entry in list(entries):
                node = self.library.nodes.get(entry["id"])
                if node is None:
                    continue
                last = None
                if node["kind"] == "movie":
                    status = self.movies.get(node["id"])
                    if not status or not status.get("w"):
                        continue
                    last = status.get("l")
                elif node["kind"] == "show":
                    progress = self.show_progress(node)
                    if not progress or not progress["all"]:
                        continue
                    last = progress.get("l")
                else:
                    continue
                # Only if watched after it was added (a film can be added to re-watch it).
                added = (entry.get("added") or "")[:19].replace("T", " ")
                if last and added and last < added:
                    continue
                _LOGGER.info("« %s » watched, removed from a watch list", node["title"])
                wl.set(user_id, node["id"], False)

    @callback
    def async_setup_triggers(self) -> Callable[[], None]:
        """Sync periodically and shortly after playback stops on a box."""
        from homeassistant.helpers.event import async_track_time_interval  # noqa: PLC0415

        @callback
        def _state_changed(event: Event) -> None:
            if event.data.get("entity_id") not in self.library.players:
                return
            old = event.data.get("old_state")
            new = event.data.get("new_state")
            if old is None or old.state not in ("playing", "paused"):
                return
            if new is not None and new.state in ("playing", "paused"):
                return
            self._schedule(AFTER_STOP_DELAY)

        async def _periodic(_now: Any) -> None:
            await self.async_sync()

        unsubs = [
            self.hass.bus.async_listen("state_changed", _state_changed),
            async_track_time_interval(self.hass, _periodic, SYNC_INTERVAL),
        ]
        self._schedule(30)

        def _unsub() -> None:
            for unsub in unsubs:
                unsub()
            if self._pending_unsub:
                self._pending_unsub()

        return _unsub

    @callback
    def _schedule(self, delay: float) -> None:
        if self._pending_unsub:
            self._pending_unsub()

        async def _run(_now: Any) -> None:
            self._pending_unsub = None
            await self.async_sync()

        self._pending_unsub = async_call_later(self.hass, delay, _run)

    async def async_flush(self) -> None:
        await self._store.async_save(self._data())
