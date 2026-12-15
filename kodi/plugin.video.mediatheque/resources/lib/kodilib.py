# -*- coding: utf-8 -*-
"""Find Médiathèque items in this box's Kodi library (shared MariaDB).

Playing the very file the library knows (same path, same database id) keeps
Kodi's resume points and watched state, shared by every box. Items that
Kodi has not scraped are played from a path built from the box's sources.
"""
import json
import time

import xbmc
import xbmcgui

CHUNK = 80
PROPS = ["file", "playcount", "resume", "lastplayed", "dateadded"]
HOME = 10000


def rpc(method, **params):
    request = {"jsonrpc": "2.0", "id": 1, "method": method}
    if params:
        request["params"] = params
    try:
        answer = json.loads(xbmc.executeJSONRPC(json.dumps(request)))
    except ValueError:
        return {}
    if "error" in answer:
        xbmc.log("[plugin.video.mediatheque] %s: %s" % (method, answer["error"]), xbmc.LOGWARNING)
        return {}
    return answer.get("result") or {}


def _norm(path):
    return (path or "").replace("\\", "/").casefold()


def _tail(rel_dir, filename):
    rel_dir = (rel_dir or "").strip("/")
    return _norm(rel_dir + "/" + filename if rel_dir else filename)


def _filter(names):
    rules = [{"field": "filename", "operator": "is", "value": n} for n in names]
    return rules[0] if len(rules) == 1 else {"or": rules}


def _lookup(kind, wanted):
    """{(dir, file): kodi item} for (dir, file) pairs, in a few JSON-RPC calls."""
    if kind == "movie":
        method, key = "VideoLibrary.GetMovies", "movies"
    else:
        method, key = "VideoLibrary.GetEpisodes", "episodes"
    names = sorted(set(f for _d, f in wanted if f))
    by_name = {}
    for start in range(0, len(names), CHUNK):
        result = rpc(method, filter=_filter(names[start:start + CHUNK]), properties=PROPS)
        for entry in result.get(key) or []:
            file = entry.get("file", "")
            if file.startswith("stack://"):
                file = file[len("stack://"):].split(" , ")[0]
            by_name.setdefault(_norm(file).rsplit("/", 1)[-1], []).append(entry)
    out = {}
    for rel_dir, filename in wanted:
        if not filename:
            continue
        candidates = by_name.get(filename.casefold()) or []
        if not candidates:
            continue
        tail = _tail(rel_dir, filename)
        best = next((c for c in candidates if _norm(c.get("file")).endswith(tail)), None)
        if best is None and len(candidates) == 1:
            best = candidates[0]
        if best is not None:
            out[(rel_dir, filename)] = best
            _learn_root(best.get("file", ""), rel_dir, filename)
    return out


def find_movies(pairs):
    return _lookup("movie", pairs)


def find_episodes(pairs):
    return _lookup("episode", pairs)


# ----------------------------------------------------------------------
# Paths of files Kodi's library does not know
# ----------------------------------------------------------------------

_root_cache = {}


def _learn_root(kodi_file, rel_dir, filename):
    """smb://NAS/share/ from a library file whose relative path is known."""
    if kodi_file.startswith("stack://") or _root_cache.get("learned"):
        return
    tail = _tail(rel_dir, filename)
    norm = _norm(kodi_file)
    if norm.endswith(tail) and len(norm) > len(tail):
        root = kodi_file[: len(kodi_file) - len(tail)]
        if root.endswith(("/", "\\")):
            _root_cache["learned"] = root
            xbmcgui.Window(HOME).setProperty("mediatheque.root", root)


def _sources():
    win = xbmcgui.Window(HOME)
    cached = win.getProperty("mediatheque.sources")
    if cached:
        try:
            stamp, paths = json.loads(cached)
            if time.time() - stamp < 600:
                return paths
        except ValueError:
            pass
    paths = []
    for media in ("video", "music"):
        for source in rpc("Files.GetSources", media=media).get("sources") or []:
            path = source.get("file", "")
            if path.startswith("multipath://"):
                from urllib.parse import unquote
                paths.extend(unquote(p) for p in path[len("multipath://"):].split("/") if p)
            elif path and not path.startswith(("special://", "addons://", "plugin://")):
                paths.append(path)
    win.setProperty("mediatheque.sources", json.dumps([time.time(), paths]))
    return paths


def _from_sources(rel_dir, filename):
    parts = [p for p in (rel_dir or "").split("/") if p] + [filename]
    lowered = [p.casefold() for p in parts]
    best = None
    for path in _sources():
        sep = "\\" if ("\\" in path and "/" not in path) else "/"
        clean = path.rstrip("/\\")
        segs = [s.casefold() for s in clean.replace("\\", "/").split("/")]
        for k in range(min(len(segs), len(parts) - 1), 0, -1):
            if segs[-k:] == lowered[:k]:
                if best is None or k > best[0]:
                    best = (k, clean + sep + sep.join(parts[k:]))
                break
    return best[1] if best else None


def _join(root, rel_dir, filename):
    root = root.strip()
    if root.startswith("\\\\"):  # \\NAS\share -> smb://NAS/share
        root = "smb://" + root[2:].replace("\\", "/")
    parts = [p for p in (rel_dir or "").split("/") if p] + [filename]
    return root.rstrip("/\\") + "/" + "/".join(parts)


def file_path(rel_dir, filename, fallback_root=""):
    """Kodi path of a file of the share, or None."""
    if not filename:
        return None
    learned = _root_cache.get("learned") or xbmcgui.Window(HOME).getProperty("mediatheque.root")
    if learned:
        return _join(learned, rel_dir, filename)
    found = _from_sources(rel_dir, filename)
    if found:
        return found
    if fallback_root:
        return _join(fallback_root, rel_dir, filename)
    return None
