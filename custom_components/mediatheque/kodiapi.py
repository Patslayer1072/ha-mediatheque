"""Catalogue queries for the Kodi add-on (plugin.video.mediatheque).

Pure Python on top of a ``MediathequeLibrary``-like object (``nodes``,
``category()``, ``categories()``, ``image_url()``, ``kodi``, ``watchlists``),
so it can be tested without Home Assistant. The HTTP views live in api.py.

Items carry what a Kodi list item needs (texts, cast, artwork URLs, the
folder and file name used to find the video in Kodi's own library) and the
watched / in-progress status known to Home Assistant.
"""

from __future__ import annotations

import os
import random
import re
from typing import Any

try:
    from .scanner import LOOSE_SUFFIX, VIDEO_EXT, normalize
except ImportError:  # loaded on its own (tests)
    from scanner import LOOSE_SUFFIX, VIDEO_EXT, normalize  # type: ignore[no-redef]

API_VERSION = 1
LEAF_KINDS = ("movie", "show", "album")
VIDEO_KINDS = ("movie", "show")
SORTS = ("title", "added", "year", "rating", "random", "lastplayed", "list")
SEARCH_FIELDS = ("all", "title", "person", "actor", "director", "genre")
MAX_LIMIT = 500

POSTER_W = 480
FANART_W = 1280
THUMB_W = 780


def _rel_dir(node: dict) -> str:
    return node["path"].removesuffix(LOOSE_SUFFIX)


def _art(lib: Any, node: dict) -> dict[str, str]:
    have = node.get("art", {})
    out: dict[str, str] = {}
    if have.get("poster"):
        out["poster"] = lib.image_url(node, "poster", POSTER_W)
    if have.get("fanart"):
        out["fanart"] = lib.image_url(node, "fanart", FANART_W)
    if have.get("logo"):
        out["clearlogo"] = lib.image_url(node, "logo")
    return out


def _added(node: dict) -> int:
    watch = node.get("watch") or {}
    return max(watch.values()) if watch else 0


def _people(node: dict) -> list[str]:
    return list(dict.fromkeys([*node.get("directors", []), *node.get("actors", [])]))


def _status(lib: Any, node: dict) -> dict[str, Any] | None:
    """Watched / in progress, as known to Home Assistant (synced from Kodi)."""
    kodi = getattr(lib, "kodi", None)
    if kodi is None:
        return None
    if node["kind"] == "movie":
        return kodi.movies.get(node["id"])
    if node["kind"] == "show":
        return kodi.show_progress(node)
    return None


def _seen(lib: Any, node: dict) -> bool:
    st = _status(lib, node)
    if not st:
        return False
    return bool(st.get("all")) if node["kind"] == "show" else bool(st.get("w"))


def _last_played(lib: Any, node: dict) -> str:
    st = _status(lib, node) or {}
    return st.get("l") or ""


def item(lib: Any, node: dict) -> dict[str, Any]:
    """A film, a series or an album for a Kodi list."""
    out: dict[str, Any] = {
        "id": node["id"],
        "kind": node["kind"],
        "title": node["title"],
        "category": lib.category(node),
        "section": node.get("section"),
        "added": _added(node),
        "art": _art(lib, node),
    }
    for key in (
        "year", "original_title", "sort_title", "plot", "tagline", "runtime", "genres",
        "rating", "mpaa", "studios", "directors", "actors", "collection", "quality", "artist",
    ):
        if node.get(key):
            out[key] = node[key]
    kind = node["kind"]
    if kind == "movie":
        out["dir"] = _rel_dir(node)
        if node.get("video"):
            out["file"] = node["video"]
        tech = node.get("tech") or {}
        out["tech"] = {k: v for k, v in tech.items() if k in ("res", "vcodec", "hdr", "audio", "subs", "aspect", "3d", "size_px")}
    elif kind == "show":
        out["season_count"] = len(node.get("seasons", []))
        out["episode_count"] = node.get("episode_count", 0)
    elif kind == "album":
        out["track_count"] = len(node.get("tracks", []))
    if (st := _status(lib, node)) is not None:
        out["status"] = st
    return out


def _episode(lib: Any, node: dict, season: dict, ep: dict) -> dict[str, Any]:
    out = {k: v for k, v in ep.items() if k not in ("art", "tech")}
    out["season"] = ep.get("season", season["number"])
    out["dir"] = season.get("path") or _rel_dir(node)
    art = {}
    if ep.get("art", {}).get("thumb"):
        art["thumb"] = lib.image_url(node, f"e{ep['id']}", THUMB_W)
    out["art"] = art
    tech = ep.get("tech") or {}
    if tech:
        out["tech"] = {k: v for k, v in tech.items() if k in ("res", "vcodec", "hdr", "audio", "subs", "aspect", "3d", "size_px")}
    kodi = getattr(lib, "kodi", None)
    if kodi is not None and (st := kodi.episodes.get(ep["id"])):
        out["status"] = st
    return out


def details(lib: Any, item_id: str) -> dict[str, Any] | None:
    """A leaf with its seasons/episodes or tracks."""
    node = lib.nodes.get(item_id)
    if node is None or node["kind"] not in LEAF_KINDS:
        return None
    out = item(lib, node)
    if node["kind"] == "show":
        seasons = []
        for season in node["seasons"]:
            s_art = {}
            if season.get("art", {}).get("poster"):
                s_art["poster"] = lib.image_url(node, f"s{season['number']}", POSTER_W)
            seasons.append(
                {
                    "number": season["number"],
                    "title": season.get("title"),
                    "dir": season.get("path") or _rel_dir(node),
                    "art": s_art,
                    "episodes": [_episode(lib, node, season, ep) for ep in season["episodes"]],
                }
            )
        out["seasons"] = seasons
    elif node["kind"] == "album":
        tracks = []
        for track in node["tracks"]:
            rel = track["file"]
            folder, _, name = rel.rpartition("/")
            tracks.append({**{k: v for k, v in track.items() if k != "file"}, "dir": folder, "file": name})
        out["tracks"] = tracks
    return out


# ----------------------------------------------------------------------
# Lists
# ----------------------------------------------------------------------


def _leaves(lib: Any, categories: list[str] | None = None) -> list[dict]:
    nodes = [n for n in lib.nodes.values() if n["kind"] in LEAF_KINDS]
    return _in_categories(lib, nodes, categories)


def _in_categories(lib: Any, nodes: list[dict], categories: list[str] | None) -> list[dict]:
    """Only the nodes of these categories (a box can be limited to some of them)."""
    if not categories:
        return nodes
    wanted = {c.casefold() for c in categories}
    return [n for n in nodes if lib.category(n).casefold() in wanted]


def _sort_key_title(node: dict) -> str:
    return normalize(node.get("sort_title") or node["title"])


def query(
    lib: Any,
    *,
    category: str | None = None,
    section: str | None = None,
    kind: str | None = None,
    genre: str | None = None,
    collection: str | None = None,
    person: str | None = None,
    q: str | None = None,
    field: str = "all",
    unseen: bool = False,
    ids: list[str] | None = None,
    categories: list[str] | None = None,
    runtime_min: int | None = None,
    runtime_max: int | None = None,
    year_min: int | None = None,
    year_max: int | None = None,
    rating_min: float | None = None,
    exclude: list[str] | None = None,
    sort: str = "title",
    descending: bool | None = None,
    offset: int = 0,
    limit: int = 100,
    seed: int | None = None,
) -> dict[str, Any]:
    """Filtered, sorted and paged items. ``ids`` (a watch list) keeps its order with sort=list."""
    if ids is not None:
        nodes = [lib.nodes[i] for i in ids if i in lib.nodes and lib.nodes[i]["kind"] in LEAF_KINDS]
    else:
        nodes = _leaves(lib)
    nodes = _in_categories(lib, nodes, categories)
    if category:
        cat = category.casefold()
        nodes = [n for n in nodes if lib.category(n).casefold() == cat]
    if section:
        nodes = [n for n in nodes if (n.get("section") or "") == section]
    if kind == "video":
        nodes = [n for n in nodes if n["kind"] in VIDEO_KINDS]
    elif kind:
        nodes = [n for n in nodes if n["kind"] == kind]
    if genre:
        g = normalize(genre)
        nodes = [n for n in nodes if any(normalize(x) == g for x in n.get("genres", []))]
    if collection:
        c = normalize(collection)
        nodes = [n for n in nodes if normalize(n.get("collection") or "") == c]
    if person:
        p = normalize(person)
        nodes = [n for n in nodes if any(normalize(x) == p for x in _people(n))]
    if q and q.strip():
        words = normalize(q).split()

        def haystack(n: dict) -> str:
            if field == "title":
                parts = [n["title"], n.get("original_title"), n.get("collection"), n.get("artist")]
            elif field == "actor":
                parts = n.get("actors", [])
            elif field == "director":
                parts = n.get("directors", [])
            elif field == "person":
                parts = _people(n)
            elif field == "genre":
                parts = n.get("genres", [])
            else:
                parts = [n["title"], n.get("original_title"), n.get("collection"), n.get("artist"),
                         str(n.get("year") or ""), *_people(n), *n.get("genres", [])]
            return normalize(" ".join(p for p in parts if p))

        nodes = [n for n in nodes if all(w in haystack(n) for w in words)]
    if unseen:
        nodes = [n for n in nodes if not _seen(lib, n)]
    # criteria of the random draw (same as the panel): duration in minutes, years, rating
    if runtime_min is not None or runtime_max is not None:
        lo, hi = runtime_min or 0, runtime_max if runtime_max is not None else 10**9
        nodes = [n for n in nodes if n.get("runtime") and lo <= int(n["runtime"]) < hi]
    if year_min is not None or year_max is not None:
        lo, hi = year_min or 0, year_max if year_max is not None else 10**4
        nodes = [n for n in nodes if n.get("year") and lo <= int(n["year"]) < hi]
    if rating_min is not None:
        nodes = [n for n in nodes if (n.get("rating") or 0) >= rating_min]
    if exclude:
        skip = set(exclude)
        rest = [n for n in nodes if n["id"] not in skip]
        nodes = rest or nodes  # everything drawn already: start again

    if sort == "random":
        rng = random.Random(seed)
        nodes = rng.sample(nodes, len(nodes))
    elif sort == "list" and ids is not None:
        pass
    else:
        if sort == "added":
            key, default_desc = (lambda n: (_added(n), _sort_key_title(n))), True
        elif sort == "year":
            key, default_desc = (lambda n: (n.get("year") or 0, _sort_key_title(n))), not collection
        elif sort == "rating":
            key, default_desc = (lambda n: (n.get("rating") or 0, _sort_key_title(n))), True
        elif sort == "lastplayed":
            key, default_desc = (lambda n: (_last_played(lib, n), _sort_key_title(n))), True
        else:
            key, default_desc = _sort_key_title, False
        nodes = sorted(nodes, key=key, reverse=default_desc if descending is None else descending)

    total = len(nodes)
    limit = max(1, min(limit, MAX_LIMIT))
    offset = max(0, offset)
    page = nodes[offset : offset + limit]
    return {"total": total, "offset": offset, "items": [item(lib, n) for n in page]}


def continue_watching(lib: Any, limit: int = 50, categories: list[str] | None = None) -> list[dict[str, Any]]:
    """Started films and series with a next episode, most recently played first."""
    kodi = getattr(lib, "kodi", None)
    if kodi is None:
        return []
    allowed = {c.casefold() for c in categories} if categories else None

    def ok(node: dict) -> bool:
        return allowed is None or lib.category(node).casefold() in allowed

    found: list[tuple[str, dict]] = []
    for item_id, st in kodi.movies.items():
        node = lib.nodes.get(item_id)
        if node and ok(node) and st.get("p") and not st.get("w"):
            found.append((st.get("l") or "", item(lib, node)))
    for node in lib.nodes.values():
        if node["kind"] != "show" or not ok(node):
            continue
        progress = kodi.show_progress(node)
        if not progress or progress.get("all") or not progress.get("next"):
            continue
        entry = item(lib, node)
        next_id = progress["next"]["id"]
        for season in node["seasons"]:
            for ep in season["episodes"]:
                if ep["id"] == next_id:
                    entry["next_episode"] = _episode(lib, node, season, ep)
        if "next_episode" in entry:
            found.append((progress.get("l") or "", entry))
    found.sort(key=lambda pair: pair[0], reverse=True)
    return [entry for _l, entry in found[:limit]]


def people(
    lib: Any, q: str | None = None, role: str = "person", min_count: int = 1, limit: int = 200,
    categories: list[str] | None = None,
) -> list[dict]:
    """Actors and/or directors with the number of titles they appear in."""
    counts: dict[str, dict[str, Any]] = {}
    words = normalize(q).split() if q else []
    for node in _leaves(lib, categories):
        if node["kind"] not in VIDEO_KINDS:
            continue
        roles: dict[str, set[str]] = {}
        if role in ("person", "director"):
            for name in node.get("directors", []):
                roles.setdefault(name, set()).add("director")
        if role in ("person", "actor"):
            for name in node.get("actors", []):
                roles.setdefault(name, set()).add("actor")
        for name, rs in roles.items():
            key = normalize(name)
            if words and not all(w in key for w in words):
                continue
            entry = counts.setdefault(key, {"name": name, "count": 0, "roles": set()})
            entry["count"] += 1
            entry["roles"] |= rs
    out = [
        {"name": e["name"], "count": e["count"], "roles": sorted(e["roles"])}
        for e in counts.values()
        if e["count"] >= min_count
    ]
    out.sort(key=lambda e: (-e["count"], normalize(e["name"])))
    return out[:limit]


def collections(lib: Any, q: str | None = None, categories: list[str] | None = None) -> list[dict]:
    """Sagas: name, number of films and the artwork of the first one."""
    groups: dict[str, list[dict]] = {}
    words = normalize(q).split() if q else []
    for node in _leaves(lib, categories):
        name = node.get("collection")
        if not name:
            continue
        key = normalize(name)
        if words and not all(w in key for w in words):
            continue
        groups.setdefault(key, []).append(node)
    out = []
    for nodes in groups.values():
        nodes.sort(key=lambda n: (n.get("year") or 9999, _sort_key_title(n)))
        first = next((n for n in nodes if n.get("art", {}).get("poster")), nodes[0])
        years = [n["year"] for n in nodes if n.get("year")]
        out.append(
            {
                "name": nodes[0]["collection"],
                "count": len(nodes),
                "years": [min(years), max(years)] if years else None,
                "unseen": sum(1 for n in nodes if not _seen(lib, n)),
                "art": _art(lib, first),
            }
        )
    out.sort(key=lambda e: normalize(e["name"]))
    return out


def genres(
    lib: Any, category: str | None = None, q: str | None = None, categories: list[str] | None = None
) -> list[dict]:
    counts: dict[str, dict[str, Any]] = {}
    words = normalize(q).split() if q else []
    cat = category.casefold() if category else None
    for node in _leaves(lib, categories):
        if cat and lib.category(node).casefold() != cat:
            continue
        for name in node.get("genres", []):
            key = normalize(name)
            if words and not all(w in key for w in words):
                continue
            counts.setdefault(key, {"name": name, "count": 0})["count"] += 1
    return sorted(counts.values(), key=lambda e: normalize(e["name"]))


def next_episode(lib: Any, path: str) -> dict[str, Any] | None:
    """The episode playing at ``path`` (a Kodi path such as smb://NAS/share/Séries/…)
    and the one after it, for « Up Next »."""
    norm = (path or "").replace("\\", "/").casefold()
    if not norm:
        return None
    name = norm.rsplit("/", 1)[-1]
    best = None
    for node in lib.nodes.values():
        if node["kind"] != "show":
            continue
        flat = [(season, ep) for season in node["seasons"] for ep in season["episodes"]]
        for pos, (season, ep) in enumerate(flat):
            if (ep.get("file") or "").casefold() != name:
                continue
            folder = (season.get("path") or _rel_dir(node)).casefold().strip("/")
            score = len(folder) if norm.endswith(f"{folder}/{name}") else 0
            if best is None or score > best[0]:
                best = (score, node, pos, flat)
    if best is None:
        return None
    _score, node, pos, flat = best
    season, ep = flat[pos]
    out: dict[str, Any] = {"show": item(lib, node), "current": _episode(lib, node, season, ep), "next": None}
    # next = following episode, specials (season 0) last
    if pos + 1 < len(flat):
        n_season, n_ep = flat[pos + 1]
        if (n_ep.get("season", n_season["number"]) or 0) != 0 or (ep.get("season", season["number"]) or 0) == 0:
            out["next"] = _episode(lib, node, n_season, n_ep)
    return out


TRAILER_RE = re.compile(r"(?:^|[-._ ])(?:trailer|bande[-._ ]?annonce)s?[-._ ]?\d*$", re.IGNORECASE)
TRAILER_DIRS = {"trailers", "trailer", "bandes-annonces", "bande-annonce", "bandes annonces"}


def find_trailer(root: str, node: dict) -> dict[str, str] | None:
    """Trailer of a film: ``<film>-trailer.mkv``, ``trailer.mp4``… next to the film,
    or the first video of a ``Trailers`` / ``Bandes-annonces`` sub-folder.
    Blocking (reads the folder): run it in the executor."""
    if node.get("kind") != "movie":
        return None
    loose = node["path"].endswith(LOOSE_SUFFIX)
    rel = _rel_dir(node)
    folder = os.path.join(root, rel)
    stem = os.path.splitext(node.get("video") or "")[0].casefold()
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        return None
    for name in names:
        base, ext = os.path.splitext(name)
        if ext.lower() not in VIDEO_EXT:
            continue
        low = base.casefold()
        if loose and not low.startswith(stem):
            continue
        if TRAILER_RE.search(low):
            return {"dir": rel, "file": name}
    if loose:
        return None
    for name in names:
        sub = os.path.join(folder, name)
        if name.casefold() in TRAILER_DIRS and os.path.isdir(sub):
            try:
                videos = sorted(f for f in os.listdir(sub) if os.path.splitext(f)[1].lower() in VIDEO_EXT)
            except OSError:
                continue
            if videos:
                return {"dir": f"{rel}/{name}", "file": videos[0]}
    return None


def info(lib: Any) -> dict[str, Any]:
    return {
        "api": API_VERSION,
        "revision": lib.revision,
        "scanning": lib.scanning,
        "categories": lib.categories(),
        "sections": lib.sections(),
    }
