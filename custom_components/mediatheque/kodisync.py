"""Watched / in-progress status, read from Kodi.

Every Kodi box keeps its own library. Each box that is on is asked for the
films and episodes it has watched or started (matched to the library by
file name); the last answer of a box that is off is kept. The status shown
is the merge of all boxes: for each film or episode, the most recent one
(Kodi's ``lastplayed``) wins.

Two more sources take part in the merge, with the same rule:
- a film or episode that disappears from a box's answer was marked
  unwatched (or its progress cleared) on that box: it counts as « not
  watched » on that box, dated when it was noticed;
- a change made from the Médiathèque (watched / unwatched / reset) is kept
  with its date, so a box that is off cannot bring back an older state.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from datetime import timedelta
import ipaddress
import logging
import socket
from typing import Any

from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .player import NOT_READY, PlayError, find_in_kodi, kodi_call, kodi_send
from .i18n import L

_LOGGER = logging.getLogger(__name__)

SYNC_INTERVAL = timedelta(minutes=15)
AFTER_STOP_DELAY = 20  # seconds after playback stops (Kodi saves its bookmark)
AFTER_CHANGE_DELAY = 3  # seconds after a box reports a library change
LIB_TIMEOUT = 90
PAGE_SIZE = 100  # items per library query
KEEP_DAYS = 400  # changes made from the Médiathèque, and « gone » marks, are kept this long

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
        out["l"] = last  # "2026-11-24 12:33:09", the box's local time
    return out


def _stamp() -> str:
    """Now, in the format of Kodi's lastplayed (local time)."""
    return dt_util.now().strftime("%Y-%m-%d %H:%M:%S")


def _rank(entry: dict) -> tuple[str, int, int]:
    # most recent first; on a tie, watched beats not watched, then the furthest position
    return (entry.get("l") or "", 1 if entry.get("w") else 0, int(entry.get("p") or 0))


def merge_entries(candidates: Iterable[dict]) -> dict[str, Any] | None:
    """The status to show: the most recent candidate, or None if it says « nothing »."""
    best = max(candidates, key=_rank, default=None)
    if best is None or not (best.get("w") or best.get("p")):
        return None
    return {k: best[k] for k in ("w", "p", "t", "l") if k in best}


def _same_ip(a: str, b: str) -> bool:
    try:
        x, y = ipaddress.ip_address(a), ipaddress.ip_address(b)
    except ValueError:
        return False
    # an IPv4 address may be seen as ::ffff:a.b.c.d
    x = getattr(x, "ipv4_mapped", None) or x
    y = getattr(y, "ipv4_mapped", None) or y
    return x == y


async def player_for_address(hass: HomeAssistant, players: Iterable[str], address: str | None) -> str | None:
    """The Kodi media player (among ``players``) of the box at this IP address."""
    if not address:
        return None
    wanted = set(players)
    registry = er.async_get(hass)
    for entry in hass.config_entries.async_entries("kodi"):
        host = str(entry.data.get("host") or "")
        if not host:
            continue
        ip = host
        try:
            ipaddress.ip_address(host)
        except ValueError:
            try:
                ip = await hass.async_add_executor_job(socket.gethostbyname, host)
            except OSError:
                continue
        if not _same_ip(ip, address):
            continue
        for ent in er.async_entries_for_config_entry(registry, entry.entry_id):
            if ent.domain == "media_player" and ent.entity_id in wanted:
                return ent.entity_id
    return None


def _new_box() -> dict[str, Any]:
    return {"movies": {}, "episodes": {}, "gone": {}, "synced": None, "stats": {}}


class KodiStatus:
    """Status of films (by item id) and episodes (by episode id), merged over the boxes."""

    def __init__(self, hass: HomeAssistant, library: Any, on_change: Callable[[], None]) -> None:
        self.hass = hass
        self.library = library
        self._store: Store[dict[str, Any]] = Store(
            hass, 1, f"{DOMAIN}.{library.entry.entry_id}.kodi_status"
        )
        # what each box said last time: {player: {movies, episodes, gone, synced, stats}}
        self.boxes: dict[str, dict[str, Any]] = {}
        # changes made from the Médiathèque: {"m:<item id>" | "e:<episode id>": entry}
        self.manual: dict[str, dict] = {}
        self.movies: dict[str, dict] = {}  # merged
        self.episodes: dict[str, dict] = {}  # merged
        self.updated: str | None = None
        self.source: str | None = None  # last box read
        self.revision = 0
        self._on_change = on_change
        self._syncing = False
        self._queued: set[str] | None = None  # boxes to read once the running sync ends
        self._queued_all = False
        self.stats: dict[str, Any] = {}
        self._pending_unsub: Callable[[], None] | None = None
        self._pending_players: set[str] | None = None  # None = every box

    async def async_load(self) -> None:
        data = await self._store.async_load() or {}
        self.updated = data.get("updated")
        self.source = data.get("source")
        self.manual = data.get("manual", {})
        self.boxes = {p: {**_new_box(), **b} for p, b in (data.get("boxes") or {}).items()}
        if not self.boxes and self.source and (data.get("movies") or data.get("episodes")):
            # 1.12.3 and older: a single status, read from one box
            self.boxes[self.source] = {
                **_new_box(),
                "movies": data.get("movies", {}),
                "episodes": data.get("episodes", {}),
                "synced": self.updated,
            }
        for player in list(self.boxes):
            if player not in self.library.players:
                del self.boxes[player]  # box removed from the options
        self.movies, self.episodes = self._merge()

    def _data(self) -> dict[str, Any]:
        return {
            "boxes": self.boxes,
            "manual": self.manual,
            "movies": self.movies,
            "episodes": self.episodes,
            "updated": self.updated,
            "source": self.source,
        }

    # ------------------------------------------------------------------

    def _ready_players(self, only: Iterable[str] | None = None) -> list[str]:
        """Boxes that are on, the default one first."""
        order = [p for p in self.library.players if only is None or p in set(only)]
        if self.library.default_player in order:
            order.remove(self.library.default_player)
            order.insert(0, self.library.default_player)
        ready = []
        for entity_id in order:
            state = self.hass.states.get(entity_id)
            if state and state.state not in NOT_READY:
                ready.append(entity_id)
        return ready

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

    async def async_sync(self, only: Iterable[str] | None = None) -> bool:
        """Read the boxes that are on (or only some of them) and merge.

        Returns False if no box could be read.
        """
        wanted = set(only) if only is not None else None
        if self._syncing:
            # read them right after the running sync
            if wanted is None:
                self._queued_all = True
            else:
                self._queued = (self._queued or set()) | wanted
            return True
        if not self.library.nodes:
            # library not loaded yet: nothing would match, and every film would look « unwatched »
            return False
        players = self._ready_players(wanted)
        if not players:
            _LOGGER.debug("No Kodi box is on, watched status not refreshed")
            return False
        self._syncing = True
        read: list[str] = []
        try:
            for player in players:
                try:
                    movies = await self._get_all(player, "VideoLibrary.GetMovies", "movies")
                    episodes = await self._get_all(player, "VideoLibrary.GetEpisodes", "episodes")
                except PlayError as err:
                    _LOGGER.warning("Watched status not refreshed from %s: %s", player, err)
                    continue
                self._store_box(player, *self._match(movies, episodes))
                read.append(player)
        finally:
            self._syncing = False
        if read:
            self.updated = dt_util.utcnow().isoformat()
            self.source = read[-1]
            self._refresh()
        self._run_queued()
        return bool(read)

    def _run_queued(self) -> None:
        if self._queued_all:
            self._queued_all = False
            self._queued = None
            self._schedule(1)
        elif self._queued:
            queued, self._queued = self._queued, None
            self._schedule(1, queued)

    def _store_box(self, player: str, found: tuple[dict, dict], stats: dict) -> None:
        """Keep what a box said; mark what it no longer reports as « gone »."""
        movies, episodes = found
        box = self.boxes.get(player)
        now = _stamp()
        if box is None:
            box = self.boxes[player] = _new_box()
        else:
            for prefix, old, new in (("m", box["movies"], movies), ("e", box["episodes"], episodes)):
                for key in set(old) - set(new):
                    box["gone"][f"{prefix}:{key}"] = now
        for key in list(box["gone"]):
            prefix, item = key.split(":", 1)
            if item in (movies if prefix == "m" else episodes):
                del box["gone"][key]  # watched or started again on this box
        box.update(movies=movies, episodes=episodes, synced=dt_util.utcnow().isoformat(), stats=stats)

    def _merge(self) -> tuple[dict, dict]:
        """Merged status of every film and episode (the most recent source wins)."""
        out: list[dict] = []
        for prefix, table in (("m", "movies"), ("e", "episodes")):
            candidates: dict[str, list[dict]] = {}
            for box in self.boxes.values():
                for key, entry in box[table].items():
                    candidates.setdefault(key, []).append(entry)
                for gone_key, when in box["gone"].items():
                    if gone_key.startswith(prefix + ":"):
                        candidates.setdefault(gone_key[2:], []).append({"w": 0, "l": when})
            for man_key, entry in self.manual.items():
                if man_key.startswith(prefix + ":"):
                    candidates.setdefault(man_key[2:], []).append(entry)
            merged = {}
            for key, entries in candidates.items():
                if (entry := merge_entries(entries)) is not None:
                    merged[key] = entry
            out.append(merged)
        return out[0], out[1]

    def _refresh(self) -> None:
        """Merge again; save and tell the panel if something changed."""
        self._prune()
        new_movies, new_episodes = self._merge()
        totals: dict[str, Any] = {"kodi_movies": 0, "kodi_episodes": 0, "unmatched_movies": 0,
                                  "unmatched_episodes": 0, "unmatched_samples": []}
        for box in self.boxes.values():
            for key in totals:
                value = box["stats"].get(key)
                if isinstance(value, list):
                    totals[key] = (totals[key] + value)[:10]
                elif value:
                    totals[key] += value
        self.stats = {**totals, "boxes": {p: b["stats"] for p, b in self.boxes.items()}}
        changed = new_movies != self.movies or new_episodes != self.episodes
        self.movies, self.episodes = new_movies, new_episodes
        self._store.async_delay_save(self._data, 5)
        if changed:
            self.revision += 1
            _LOGGER.info(
                "Watched status from %s box(es): %s films, %s episodes watched or started",
                len(self.boxes), len(new_movies), len(new_episodes),
            )
            self._prune_watchlists()
            self._on_change()

    def _prune(self) -> None:
        """Forget old « gone » marks and Médiathèque changes, and unknown items."""
        limit = (dt_util.now() - timedelta(days=KEEP_DAYS)).strftime("%Y-%m-%d %H:%M:%S")
        for table in [self.manual, *(b["gone"] for b in self.boxes.values())]:
            for key in [k for k, v in table.items() if (v.get("l") if isinstance(v, dict) else v) < limit]:
                del table[key]

    def _match(self, movies: list[dict], episodes: list[dict]) -> tuple[tuple[dict, dict], dict]:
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
                # the same film twice in one library: keep its most recent entry
                if item_id not in out_movies or _rank(entry) > _rank(out_movies[item_id]):
                    out_movies[item_id] = entry
        out_episodes: dict[str, dict] = {}
        unmatched_eps: list[str] = []
        for item in episodes:
            ep_id = by_episode.get(_base(item.get("file", "")))
            if ep_id is None:
                unmatched_eps.append(item.get("file", ""))
            elif entry := _entry(item):
                if ep_id not in out_episodes or _rank(entry) > _rank(out_episodes[ep_id]):
                    out_episodes[ep_id] = entry
        stats = {
            "kodi_movies": len(movies),
            "kodi_episodes": len(episodes),
            "unmatched_movies": len(unmatched),
            "unmatched_episodes": len(unmatched_eps),
            "unmatched_samples": (unmatched[:5] + unmatched_eps[:5]),
        }
        return (out_movies, out_episodes), stats

    async def async_set(self, item_id: str, episode_id: str | None, action: str) -> None:
        """Reset the resume point, or mark as watched / unwatched, on every box that is on."""
        node = self.library.nodes.get(item_id)
        if node is None:
            raise PlayError(L("Élément introuvable dans la médiathèque", "Item not found in the library"))
        if node["kind"] == "show" and not episode_id:
            raise PlayError(L("Choisis un épisode", "Pick an episode"))
        players = self._ready_players()
        if not players:
            raise PlayError(L("Aucune box Kodi n'est allumée : il en faut une pour modifier la bibliothèque", "No Kodi device is on: one is needed to update the library"))
        now = _stamp()
        params: dict[str, Any] = {"resume": {"position": 0, "total": 0}}
        if action == "watched":
            params.update(playcount=1, lastplayed=now)
        elif action == "unwatched":
            params["playcount"] = 0
        done: list[str] = []
        error: PlayError | None = None
        for player in players:
            try:
                kind, kodi_id = await find_in_kodi(self.hass, player, node, episode_id)
                if kind == "movie":
                    await kodi_send(self.hass, player, "VideoLibrary.SetMovieDetails", movieid=kodi_id, **params)
                else:
                    await kodi_send(self.hass, player, "VideoLibrary.SetEpisodeDetails", episodeid=kodi_id, **params)
                done.append(player)
            except PlayError as err:
                _LOGGER.info("%s: %s not applied on %s: %s", node["title"], action, player, err)
                error = err
        if not done and error is not None:
            raise error
        # Kept with its date: wins over what the boxes that are off remember.
        key = f"m:{item_id}" if node["kind"] == "movie" else f"e:{episode_id}"
        current = (self.movies.get(item_id) if node["kind"] == "movie" else self.episodes.get(episode_id)) or {}
        if action == "watched":
            self.manual[key] = {"w": 1, "l": now}
        elif action == "unwatched":
            self.manual[key] = {"w": 0, "l": now}
        else:  # reset: same watched state, no resume point
            self.manual[key] = {"w": 1 if current.get("w") else 0, "l": now}
        _LOGGER.info("%s: %s (%s) on %s", node["title"], action, episode_id or item_id, ", ".join(done))
        self._refresh()
        self._schedule(5, done)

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
            "sources": {
                player: {"synced": box["synced"], "movies": len(box["movies"]), "episodes": len(box["episodes"])}
                for player, box in self.boxes.items()
            },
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
            # this box first: it is the one whose status just changed
            self._schedule(AFTER_STOP_DELAY, [event.data["entity_id"]])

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
    def _schedule(self, delay: float, players: Iterable[str] | None = None) -> None:
        """Read some boxes (or every box) after a delay; calls add up until it runs."""
        if self._pending_unsub:
            self._pending_unsub()
            if self._pending_players is not None and players is not None:
                players = self._pending_players | set(players)
            else:
                players = None
        self._pending_players = set(players) if players is not None else None

        async def _run(_now: Any) -> None:
            self._pending_unsub = None
            only, self._pending_players = self._pending_players, None
            await self.async_sync(only)

        self._pending_unsub = async_call_later(self.hass, delay, _run)

    @callback
    def async_library_changed(self, player: str | None) -> None:
        """A box reports a change in its library (e.g. marked as watched without playing)."""
        _LOGGER.debug("Library changed on %s: read again in %s s", player or "an unknown box", AFTER_CHANGE_DELAY)
        self._schedule(AFTER_CHANGE_DELAY, [player] if player else None)

    async def async_flush(self) -> None:
        await self._store.async_save(self._data())
