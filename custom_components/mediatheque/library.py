"""Runtime library object: index storage, scanning and artwork."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
import hashlib
import logging
import os
import secrets
from typing import Any

from homeassistant.components.http.auth import async_sign_path
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.util import dt as dt_util

from .const import (
    CONF_BACKUP_INDEX,
    CONF_CATEGORIES,
    CONF_DEFAULT_PLAYER,
    CONF_EXCLUDED,
    CONF_NETWORK_PATH,
    CONF_PATH,
    CONF_CATEGORY_ORDER,
    CONF_PLAYERS,
    CONF_WATCH_USERS,
    DEFAULT_NETWORK_PATH,
    DEFAULT_CATEGORIES,
    DEFAULT_EXCLUDED,
    DOMAIN,
    EVENT_NEW_MEDIA,
    IMAGE_URL,
    MAX_EVENTS,
    SIGNAL_UPDATED,
    THUMB_WIDTHS,
)
from .indexstore import IndexStore
from .i18n import L, kind_category, season_title
from .kodiboxes import KodiBoxes
from .kodisync import KodiStatus
from .watchlist import Watchlists
from .scanner import INDEX_VERSION, LOOSE_SUFFIX, normalize, Patch, Scanner, Updater, flatten_item, new_items

_LOGGER = logging.getLogger(__name__)

SIGNED_URL_HOURS = 24  # lifetime of the artwork URL sent in mediatheque_new_media

LEAF_KINDS = ("movie", "show", "album")


class MediathequeLibrary:
    """Holds the index of one media share."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.root: str = entry.data[CONF_PATH]
        self.excluded: list[str] = entry.options.get(CONF_EXCLUDED, DEFAULT_EXCLUDED)
        self.category_map: dict[str, str] = entry.options.get(CONF_CATEGORIES, DEFAULT_CATEGORIES)
        self.network_path: str = entry.options.get(CONF_NETWORK_PATH, DEFAULT_NETWORK_PATH)
        self.category_order: list[str] = [
            name.strip() for name in (entry.options.get(CONF_CATEGORY_ORDER) or "").split(",") if name.strip()
        ]
        self.players: list[str] = entry.options.get(CONF_PLAYERS, [])
        self.default_player: str | None = entry.options.get(CONF_DEFAULT_PLAYER)
        self.cache_dir = hass.config.path(".cache", "mediatheque")
        self._store = IndexStore(
            hass, entry.entry_id, self.cache_dir, entry.options.get(CONF_BACKUP_INDEX, False)
        )
        self.index: dict[str, Any] = {"nodes": {}, "sections": []}
        self.token: str = ""
        self.last_scan: datetime | None = None
        self.last_error: str | None = None
        self.scanning = False
        self.progress = 0
        self.revision = 0
        self.last_check: datetime | None = None
        self._lock = asyncio.Lock()
        self._flat: list[dict] | None = None
        self.kodi = KodiStatus(hass, self, self._notify)
        self.watchlists = Watchlists(
            hass, entry.entry_id, self._notify, entry.options.get(CONF_WATCH_USERS)
        )
        self.boxes = KodiBoxes(hass, entry.entry_id)

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    async def async_load(self) -> None:
        await self.watchlists.async_load()
        await self.boxes.async_load()
        await self.kodi.async_load()
        data = await self._store.async_load() or {}
        self.token = data.get("token") or secrets.token_urlsafe(24)
        if data.get("index", {}).get("root") == self.root:
            self.index = data["index"]
        if data.get("last_scan"):
            self.last_scan = dt_util.parse_datetime(data["last_scan"])
        self._flat = None

    def _data_to_save(self) -> dict[str, Any]:
        return {
            "token": self.token,
            "last_scan": self.last_scan.isoformat() if self.last_scan else None,
            "index": self.index,
        }

    @callback
    def _schedule_save(self) -> None:
        self._store.async_delay_save(self._data_to_save, 15)

    @callback
    def rotate_token(self) -> None:
        """Replace the artwork token: every URL handed out so far stops working.

        Called when a Kodi box is revoked, and from the options (Regenerate the
        artwork key). The panel and the boxes get new URLs on their next request.
        """
        self.token = secrets.token_urlsafe(24)
        self._changed()
        self._store.async_delay_save(self._data_to_save, 0)
        self._notify()
        _LOGGER.info("Artwork key regenerated")

    async def async_flush(self) -> None:
        """Write pending changes (on unload)."""
        await self._store.async_save(self._data_to_save())
        await self.watchlists.async_flush()
        await self.boxes.async_flush()
        await self.kodi.async_flush()

    # ------------------------------------------------------------------
    # Scanning
    # ------------------------------------------------------------------

    @property
    def is_empty(self) -> bool:
        return not self.index.get("nodes")

    async def async_scan(self, full: bool = False, path: str | None = None) -> None:
        """Rescan the whole share, or only ``path`` (relative, eg. 'Séries/Dark').

        Without ``full`` only folders whose files changed are read again.
        """
        if self._lock.locked():
            _LOGGER.debug("Scan already running, request ignored")
            return
        async with self._lock:
            self.scanning = True
            self.progress = 0
            self._notify()
            start = dt_util.utcnow()
            try:
                if path:
                    patch = await self.hass.async_add_executor_job(self._rescan_path, path, full)
                    self._apply(patch, f"rescan of {path}")
                else:
                    await self._full_scan(full)
                self.last_error = None
            except FileNotFoundError:
                self.last_error = f"Dossier introuvable : {self.root}"
                _LOGGER.error(
                    "Media folder %s not found (is the network storage mounted?)", self.root
                )
            except Exception as err:  # noqa: BLE001
                self.last_error = str(err)
                _LOGGER.exception("Scan of %s failed", path or self.root)
            finally:
                self.scanning = False
                _LOGGER.debug("Scan %s took %s", path or "(all)", dt_util.utcnow() - start)
                self._notify()

    async def async_startup(self) -> None:
        """After (re)loading: full pass if the excluded folders changed, else a quick check."""
        if not self.is_empty and self.index.get("version") != INDEX_VERSION:
            _LOGGER.info("Index format changed, reading every folder again")
            await self.async_scan()
        elif not self.is_empty and self.index.get("excluded") != sorted(self.excluded):
            _LOGGER.info("Excluded folders changed, rescanning")
            await self.async_scan()
        else:
            await self.async_check()

    async def async_check(self) -> None:
        """Quick change detection (only stats known folders)."""
        if self._lock.locked():
            return
        if self.is_empty:
            await self.async_scan()
            return
        async with self._lock:
            start = dt_util.utcnow()
            try:
                patch = await self.hass.async_add_executor_job(self._check)
            except FileNotFoundError:
                self.last_error = f"Dossier introuvable : {self.root}"
                self._notify()
                return
            except Exception:  # noqa: BLE001
                _LOGGER.exception("Change detection failed")
                return
            self.last_check = dt_util.utcnow()
            duration = self.last_check - start
            if duration.total_seconds() > 60:
                _LOGGER.warning("Change detection took %s (%s folders)", duration, patch.checked)
            else:
                _LOGGER.debug("Change detection: %s folders in %s", patch.checked, duration)
            if self.last_error and "introuvable" in self.last_error:
                self.last_error = None
            self._apply(patch, "change detection")
            self._notify()

    # executor jobs -----------------------------------------------------

    def _check(self) -> Patch:
        if not os.path.isdir(self.root):
            raise FileNotFoundError(self.root)
        return Updater(self.root, self.index, self.excluded).check()

    def _rescan_path(self, path: str, full: bool) -> Patch:
        if not os.path.isdir(self.root):
            raise FileNotFoundError(self.root)
        return Updater(self.root, self.index, self.excluded, full=full).rescan(path)

    async def _full_scan(self, full: bool) -> None:
        @callback
        def _progress(count: int) -> None:
            self.progress = count
            self._notify()

        def _threadsafe_progress(count: int) -> None:
            self.hass.loop.call_soon_threadsafe(_progress, count)

        scanner = Scanner(
            self.root,
            excluded=self.excluded,
            previous=None if full else self.index,
            progress=_threadsafe_progress,
        )
        start = dt_util.utcnow()
        index = await self.hass.async_add_executor_job(scanner.scan)
        index["excluded"] = sorted(self.excluded)
        before = self.nodes
        first = self.is_empty
        self.index = index
        self.last_scan = dt_util.utcnow()
        self._changed()
        if not first:
            # Same "new media" events as the quick check.
            patch = Patch(upsert={k: v for k, v in index["nodes"].items() if before.get(k) is not v})
            self._fire_new(before, patch)
        _LOGGER.info(
            "Scan of %s done in %s: %s items (%s read, %s unchanged)",
            self.root,
            self.last_scan - start,
            sum(1 for n in index["nodes"].values() if n["kind"] in LEAF_KINDS),
            scanner.parsed,
            scanner.reused,
        )
        await self._store.async_save(self._data_to_save())

    # applying changes --------------------------------------------------

    @callback
    def _apply(self, patch: Patch, origin: str) -> None:
        if not patch:
            return
        before = dict(self.nodes)
        patch.apply(self.index)
        self._changed()
        _LOGGER.info(
            "%s: %s folders updated, %s removed", origin, len(patch.upsert), len(patch.delete)
        )
        self._fire_new(before, patch)
        self._schedule_save()

    @callback
    def _changed(self) -> None:
        self._flat = None
        self.revision += 1

    @callback
    def _fire_new(self, before: dict, patch: Patch) -> None:
        added = new_items(before, patch)
        if len(added) > MAX_EVENTS:
            _LOGGER.info("%s new items, not sending one event per item", len(added))
            added = []
        for entry in added:
            node = entry["node"]
            data: dict[str, Any] = {
                "id": node["id"],
                "kind": node["kind"],
                "title": node["title"],
                "year": node.get("year"),
                "section": node.get("section"),
                "artist": node.get("artist"),
                "plot": node.get("plot"),
                "image": self.signed_image_url(node, "poster", 480) if node.get("art", {}).get("poster") else None,
                "new_episodes": [
                    f"S{ep['season']:02d}E{ep.get('episode') or 0:02d} – {ep['title']}"
                    for ep in entry["new_episodes"]
                ],
                "is_new": not entry["new_episodes"],
            }
            self.hass.bus.async_fire(EVENT_NEW_MEDIA, data)

    @callback
    def _notify(self) -> None:
        async_dispatcher_send(self.hass, f"{SIGNAL_UPDATED}_{self.entry.entry_id}")

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------

    @property
    def nodes(self) -> dict[str, dict]:
        return self.index.get("nodes", {})

    def category(self, node: dict) -> str:
        """Filter category of a leaf: from its top-level folder, else its type."""
        return self.category_map.get(node.get("section") or "") or kind_category(node["kind"])

    def stats(self) -> dict[str, Any]:
        counts: dict[str, int] = {"movie": 0, "show": 0, "album": 0, "episode": 0}
        sections: dict[str, int] = {}
        categories: dict[str, int] = {}
        for node in self.nodes.values():
            kind = node["kind"]
            if kind not in LEAF_KINDS:
                continue
            counts[kind] += 1
            counts["episode"] += node.get("episode_count", 0)
            sections[node.get("section", "?")] = sections.get(node.get("section", "?"), 0) + 1
            cat = self.category(node)
            categories[cat] = categories.get(cat, 0) + 1
        return {"counts": counts, "sections": sections, "categories": categories}

    def categories(self) -> list[dict]:
        """Filter chips, in the order set in the options (else movies, shows, …, music)."""
        counts: dict[str, int] = {}
        kinds: dict[str, dict[str, int]] = {}
        for node in self.nodes.values():
            if node["kind"] not in LEAF_KINDS:
                continue
            cat = self.category(node)
            counts[cat] = counts.get(cat, 0) + 1
            per = kinds.setdefault(cat, {})
            per[node["kind"]] = per.get(node["kind"], 0) + 1
        if self.category_order:
            order = {name.casefold(): i for i, name in enumerate(self.category_order)}
        else:
            order = {kind_category("movie").casefold(): 0, kind_category("show").casefold(): 1,
                     kind_category("album").casefold(): 999}
        return [
            {"id": name, "title": name, "count": count, "kind": max(kinds[name], key=kinds[name].get)}
            for name, count in sorted(
                counts.items(), key=lambda kv: (order.get(kv[0].casefold(), 500), kv[0].casefold())
            )
        ]

    @staticmethod
    def version_tag(node: dict) -> str:
        return hashlib.md5(repr(node.get("sig")).encode()).hexdigest()[:8]  # noqa: S324

    def flat_items(self) -> list[dict]:
        if self._flat is None:
            items = []
            for node in self.nodes.values():
                if node["kind"] not in LEAF_KINDS:
                    continue
                item = flatten_item(node)
                item["art"] = [k for k in node.get("art", {}) if k in ("poster", "fanart")]
                item["v"] = self.version_tag(node)
                item["category"] = self.category(node)
                if node.get("watch"):
                    item["m"] = max(node["watch"].values())
                items.append(item)
            self._flat = items
        return self._flat

    def sections(self) -> list[dict]:
        stats = self.stats()["sections"]
        return [
            {"id": sid, "title": self.nodes[sid]["title"], "count": stats.get(self.nodes[sid]["title"], 0)}
            for sid in self.index.get("sections", [])
            if sid in self.nodes
        ]

    def item_details(self, item_id: str) -> dict | None:
        node = self.nodes.get(item_id)
        if node is None:
            return None
        out = {k: v for k, v in node.items() if k not in ("sig", "path", "watch")}
        out["path"] = node["path"].removesuffix(LOOSE_SUFFIX)
        out["v"] = self.version_tag(node)
        out["art"] = list(node.get("art", {}))
        if node["kind"] in LEAF_KINDS:
            out["category"] = self.category(node)
        if node["kind"] == "show":
            seasons = []
            for season in node["seasons"]:
                seasons.append(
                    {
                        **{k: v for k, v in season.items() if k not in ("path", "art", "episodes")},
                        "art": list(season.get("art", {})),
                        "episodes": [
                            {**{k: v for k, v in ep.items() if k != "art"}, "art": list(ep.get("art", {}))}
                            for ep in season["episodes"]
                        ],
                    }
                )
            out["seasons"] = seasons
        if node["kind"] == "album":
            out["tracks"] = [{k: v for k, v in t.items() if k != "file"} for t in node["tracks"]]
        if node["kind"] in ("section", "folder"):
            out["children"] = [
                {**flatten_item(self.nodes[c]), "art": list(self.nodes[c].get("art", {})), "v": self.version_tag(self.nodes[c])}
                if self.nodes[c]["kind"] in LEAF_KINDS
                else {"id": c, "kind": self.nodes[c]["kind"], "title": self.nodes[c]["title"]}
                for c in node.get("children", [])
                if c in self.nodes
            ]
        return out

    # ------------------------------------------------------------------
    # Maintenance
    # ------------------------------------------------------------------

    def problems(self) -> dict[str, Any]:
        """Things to fix on the NAS, and the space used."""

        def ref(node: dict, detail: str | None = None) -> dict:
            out = {"id": node["id"], "title": node["title"], "section": node.get("section")}
            if node.get("year"):
                out["year"] = node["year"]
            if detail:
                out["detail"] = detail
            return out

        no_nfo, no_poster, gaps = [], [], []
        dups: dict[tuple, list[dict]] = {}
        space: dict[str, dict[str, int]] = {}
        for node in self.nodes.values():
            kind = node["kind"]
            if kind not in LEAF_KINDS:
                continue
            cat = self.category(node)
            size = node.get("tech", {}).get("size", 0) if kind == "movie" else node.get("size", 0)
            bucket = space.setdefault(cat, {"count": 0, "size": 0})
            bucket["count"] += 1
            bucket["size"] += size or 0
            if kind == "album":
                continue
            if node.get("nfo") is False:
                no_nfo.append(ref(node, L("Film", "Movie") if kind == "movie" else L("Série (tvshow.nfo)", "TV show (tvshow.nfo)")))
            if not node.get("art", {}).get("poster"):
                no_poster.append(ref(node))
            if kind == "movie":
                key = (normalize(node["title"]), node.get("year"))
                dups.setdefault(key, []).append(node)
            else:
                for season in node["seasons"]:
                    if season["number"] == 0:
                        continue
                    present: set[int] = set()
                    for ep in season["episodes"]:
                        if ep.get("episode"):
                            present.update(range(ep["episode"], (ep.get("episode_end") or ep["episode"]) + 1))
                    if not present:
                        continue
                    # Seasons numbered on from the previous one (anime: 27, 28…)
                    # start where they start; otherwise from episode 1.
                    first = 1 if min(present) <= 2 else min(present)
                    missing = [n for n in range(first, max(present) + 1) if n not in present]
                    if missing:
                        shown = ", ".join(str(n) for n in missing[:20]) + (" …" if len(missing) > 20 else "")
                        plural = len(missing) > 1
                        text = L(
                            f"épisode{'s' if plural else ''} {shown} manquant{'s' if plural else ''}",
                            f"episode{'s' if plural else ''} {shown} missing",
                        )
                        gaps.append(ref(node, f"{season_title(season['number'])}{L(' : ', ': ')}{text}"))
        duplicates = []
        for nodes in dups.values():
            if len(nodes) < 2:
                continue
            for node in nodes:
                tech = node.get("tech", {})
                bits = [node.get("section") or "", tech.get("res") or "", tech.get("vcodec") or ""]
                if tech.get("size"):
                    bits.append(f"{tech['size'] / 1024**3:.1f} Go")
                duplicates.append(ref(node, " · ".join(b for b in bits if b)))
        duplicates.sort(key=lambda r: (normalize(r["title"]), r.get("detail", "")))
        for lst in (no_nfo, no_poster, gaps):
            lst.sort(key=lambda r: normalize(r["title"]))
        total = sum(b["size"] for b in space.values())
        return {
            "no_nfo": no_nfo,
            "no_poster": no_poster,
            "gaps": gaps,
            "duplicates": duplicates,
            "space": sorted(
                ({"category": k, **v} for k, v in space.items()), key=lambda b: -b["size"]
            ),
            "total_size": total,
        }

    # ------------------------------------------------------------------
    # Artwork
    # ------------------------------------------------------------------

    def _image_path(self, node: dict, art: str, width: int | None) -> str:
        url = f"{IMAGE_URL}/{self.entry.entry_id}/{node['id']}/{art}?v={self.version_tag(node)}"
        if width:
            url += f"&w={width}"
        return url

    def image_url(self, node: dict, art: str, width: int | None = None) -> str:
        """Artwork URL for the panel, the media browser and the paired Kodi boxes."""
        return f"{self._image_path(node, art, width)}&t={self.token}"

    @callback
    def signed_image_url(self, node: dict, art: str, width: int | None = None) -> str:
        """Artwork URL valid for a limited time, without the artwork token.

        Used in the ``mediatheque_new_media`` event, whose data people forward
        to notification services.
        """
        return async_sign_path(
            self.hass,
            self._image_path(node, art, width),
            timedelta(hours=SIGNED_URL_HOURS),
            use_content_user=True,
        )

    def art_rel_path(self, item_id: str, art: str) -> str | None:
        """Relative path of an artwork. ``art`` is poster/fanart/logo, sN or e<id>."""
        node = self.nodes.get(item_id)
        if node is None:
            return None
        if art in ("poster", "fanart", "logo"):
            return node.get("art", {}).get(art)
        if node["kind"] == "show" and art.startswith("s") and art[1:].isdigit():
            for season in node["seasons"]:
                if season["number"] == int(art[1:]):
                    return season.get("art", {}).get("poster")
        if node["kind"] == "show" and art.startswith("e"):
            for season in node["seasons"]:
                for ep in season["episodes"]:
                    if ep.get("id") == art[1:]:
                        return ep.get("art", {}).get("thumb")
        return None

    def _safe_abs(self, rel: str) -> str | None:
        root = os.path.realpath(self.root)
        path = os.path.realpath(os.path.join(root, *rel.split("/")))
        if not path.startswith(root + os.sep):
            return None
        return path

    def render_image(self, rel: str, width: int | None) -> tuple[str, str] | None:
        """Return (file path, content type) of the image to serve. Runs in executor."""
        embedded = rel.startswith("embedded:")
        src = self._safe_abs(rel.removeprefix("embedded:"))
        if src is None or not os.path.isfile(src):
            return None
        os.makedirs(self.cache_dir, exist_ok=True)
        try:
            mtime = int(os.stat(src).st_mtime)
        except OSError:
            return None
        key = hashlib.sha1(f"{rel}|{mtime}".encode()).hexdigest()  # noqa: S324

        if embedded:
            original = os.path.join(self.cache_dir, f"{key}.orig")
            missing = os.path.join(self.cache_dir, f"{key}.none")
            if os.path.exists(missing):
                return None
            if not os.path.exists(original):
                data = _extract_embedded_cover(src)
                if not data:
                    open(missing, "wb").close()  # noqa: SIM115
                    return None
                with open(original, "wb") as fh:
                    fh.write(data)
            src = original

        if width:
            width = min((w for w in THUMB_WIDTHS if w >= width), default=THUMB_WIDTHS[-1])
            thumb = os.path.join(self.cache_dir, f"{key}_{width}.jpg")
            if os.path.exists(thumb):
                return thumb, "image/jpeg"
            try:
                from PIL import Image  # noqa: PLC0415

                with Image.open(src) as img:
                    img.thumbnail((width, width * 3))
                    if img.mode not in ("RGB", "L"):
                        img = img.convert("RGB")
                    tmp = thumb + ".tmp"
                    img.save(tmp, "JPEG", quality=82, optimize=True)
                    os.replace(tmp, thumb)
                return thumb, "image/jpeg"
            except Exception:  # noqa: BLE001
                _LOGGER.debug("Cannot resize %s, serving original", src, exc_info=True)

        ext = os.path.splitext(src)[1].lower()
        ctype = {".png": "image/png", ".webp": "image/webp"}.get(ext, "image/jpeg")
        return src, ctype


def _extract_embedded_cover(path: str) -> bytes | None:
    """Embedded cover from an audio file (mutagen ships with Home Assistant)."""
    try:
        import mutagen  # noqa: PLC0415
    except ImportError:
        return None
    try:
        audio = mutagen.File(path)
    except Exception:  # noqa: BLE001
        return None
    if audio is None:
        return None
    pictures = getattr(audio, "pictures", None)
    if pictures:
        return pictures[0].data
    tags = audio.tags
    if tags is None:
        return None
    if hasattr(tags, "getall"):
        apic = tags.getall("APIC")
        if apic:
            front = [p for p in apic if getattr(p, "type", None) == 3]
            return (front or apic)[0].data
    covr = tags.get("covr") if hasattr(tags, "get") else None
    if covr:
        return bytes(covr[0])
    for key in ("metadata_block_picture", "METADATA_BLOCK_PICTURE"):
        if hasattr(tags, "get") and tags.get(key):
            import base64  # noqa: PLC0415

            from mutagen.flac import Picture  # noqa: PLC0415

            try:
                return Picture(base64.b64decode(tags[key][0])).data
            except Exception:  # noqa: BLE001
                return None
    return None

