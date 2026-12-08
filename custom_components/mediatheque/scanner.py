"""Library scanner for Kodi/tinyMediaManager style folders.

Pure Python (no Home Assistant imports) so it can be tested on its own.

The scanner walks a root folder and builds an index of nodes:

* ``section`` – a top-level folder of the share (``Films (A-I)``, ``Séries`` …)
* ``folder``  – an intermediate folder (``Music/Zik/Nightwish`` …)
* ``movie``   – a folder holding one film (NFO + poster + video)
* ``show``    – a TV show, with seasons and episodes
* ``album``   – a folder holding audio tracks

Every node has a stable ``id`` (hash of its relative path).  Artwork is stored
as paths relative to the root; serving them is the job of the integration.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
import hashlib
import logging
import os
import re
import unicodedata
import xml.etree.ElementTree as ET

try:
    from .i18n import season_title
except ImportError:  # loaded on its own (tests)
    from i18n import season_title  # type: ignore[no-redef]

_LOGGER = logging.getLogger(__name__)

INDEX_VERSION = 6  # 2: tech, 3: codecs, 4: video names, 5: nfo flag, 6: "01" seasons
# Suffix of the virtual item made of loose videos/tracks inside a folder.
LOOSE_SUFFIX = "#loose"

VIDEO_EXT = {
    ".mkv", ".mp4", ".m4v", ".avi", ".mov", ".wmv", ".ts", ".m2ts", ".mts",
    ".iso", ".mpg", ".mpeg", ".vob", ".webm", ".divx", ".flv", ".ogm", ".rmvb",
}
AUDIO_EXT = {
    ".mp3", ".flac", ".m4a", ".aac", ".ogg", ".oga", ".opus", ".wav", ".wma",
    ".alac", ".ape", ".dsf", ".dff", ".aiff", ".aif", ".wv", ".mka",
}
IMAGE_EXT = (".jpg", ".jpeg", ".png", ".webp", ".tbn")

# Folders never worth looking into.
IGNORED_DIRS = {
    ".actors", "extrafanart", "extrathumbs", "extras", "featurettes",
    "behind the scenes", "deleted scenes", "trailers", "sample", "samples",
    "subs", "subtitles", "$recycle.bin", "system volume information",
    "#recycle", "#snapshot", "lost+found", "metadata", ".@__thumb",
}
DISC_DIRS = {"video_ts", "bdmv"}

SEASON_RE = re.compile(
    r"^(?:season|saison|staffel|temporada|stagione|seizoen|s)[\s._-]*(\d{1,3})\b",
    re.IGNORECASE,
)
SPECIALS_RE = re.compile(r"^(?:specials?|sp[ée]ciaux|bonus)$", re.IGNORECASE)
DISC_RE = re.compile(r"^(?:cd|disc|disque|disk|dvd)[\s._-]*\d+\b", re.IGNORECASE)
SXXEXX_RE = re.compile(r"[Ss](\d{1,3})[\s._-]*[Ee](\d{1,4})")
NXN_RE = re.compile(r"\b(\d{1,2})x(\d{1,3})\b")
TRAILING_NUM_RE = re.compile(r"(\d{1,4})(?!.*\d)")
YEAR_SUFFIX_RE = re.compile(r"\s*\((\d{4})\)\s*$")
TRACK_RE = re.compile(r"^\s*(?:(\d{1,2})[-.](?=\d))?(\d{1,3})\s*(?:[.\-_)]\s*|\s+)(.+)$")
EXTRA_VIDEO_RE = re.compile(r"(?:-trailer|-sample|\bsample\b|-behindthescenes|-featurette)", re.IGNORECASE)


def make_id(rel_path: str) -> str:
    """Stable id from a relative path."""
    return hashlib.sha1(rel_path.encode("utf-8")).hexdigest()[:16]


def normalize(text: str) -> str:
    """Lower-case, accent-free text for searching/sorting."""
    text = unicodedata.normalize("NFKD", text or "")
    return "".join(c for c in text if not unicodedata.combining(c)).casefold()


def split_title_year(name: str) -> tuple[str, int | None]:
    """'Inception (2010)' -> ('Inception', 2010)."""
    match = YEAR_SUFFIX_RE.search(name)
    if match:
        return name[: match.start()].strip(), int(match.group(1))
    return name.strip(), None


# --------------------------------------------------------------------------
# NFO parsing
# --------------------------------------------------------------------------


def _read_nfo(path: str) -> list[ET.Element]:
    """Parse an NFO file. Returns the root element(s) (multi-episode files)."""
    try:
        with open(path, "rb") as fh:
            raw = fh.read(4_000_000)
    except OSError as err:
        _LOGGER.debug("Cannot read %s: %s", path, err)
        return []
    text = raw.decode("utf-8", errors="replace").lstrip("﻿")
    # Drop XML declarations (there may be several) and anything after the
    # last closing tag (some NFOs end with a scraper URL).
    text = re.sub(r"<\?xml[^>]*\?>", "", text)
    last = text.rfind(">")
    if last == -1:
        return []
    text = text[: last + 1]
    try:
        wrapper = ET.fromstring(f"<nfo-wrapper>{text}</nfo-wrapper>")
    except ET.ParseError as err:
        _LOGGER.debug("Invalid NFO %s: %s", path, err)
        return []
    return list(wrapper)


def _txt(elem: ET.Element | None, tag: str) -> str | None:
    if elem is None:
        return None
    child = elem.find(tag)
    if child is None or child.text is None:
        return None
    value = child.text.strip()
    return value or None


def _int(value: str | None) -> int | None:
    if not value:
        return None
    try:
        return int(float(value))
    except ValueError:
        return None


def _all_txt(elem: ET.Element, tag: str, limit: int = 20) -> list[str]:
    out: list[str] = []
    for child in elem.findall(tag):
        if child.text and child.text.strip() and child.text.strip() not in out:
            out.append(child.text.strip())
        if len(out) >= limit:
            break
    return out


def _rating(elem: ET.Element) -> float | None:
    ratings = elem.find("ratings")
    if ratings is not None:
        chosen = None
        for rating in ratings.findall("rating"):
            if chosen is None or rating.get("default") == "true":
                chosen = rating
        if chosen is not None:
            try:
                value = float(_txt(chosen, "value") or "")
            except ValueError:
                value = None
            if value:
                return round(value, 1)
    try:
        value = float(_txt(elem, "rating") or "")
    except ValueError:
        return None
    return round(value, 1) if value else None


def _year(elem: ET.Element) -> int | None:
    year = _int(_txt(elem, "year"))
    if year:
        return year
    for tag in ("premiered", "aired", "releasedate"):
        value = _txt(elem, tag)
        if value and value[:4].isdigit():
            return int(value[:4])
    return None


def _common_meta(elem: ET.Element) -> dict:
    meta: dict = {
        "title": _txt(elem, "title"),
        "original_title": _txt(elem, "originaltitle"),
        "sort_title": _txt(elem, "sorttitle"),
        "year": _year(elem),
        "plot": _txt(elem, "plot") or _txt(elem, "outline"),
        "tagline": _txt(elem, "tagline"),
        "runtime": _int(_txt(elem, "runtime")),
        "genres": _all_txt(elem, "genre"),
        "rating": _rating(elem),
        "mpaa": _txt(elem, "mpaa"),
        "studios": _all_txt(elem, "studio", 3),
        "directors": _all_txt(elem, "director", 3),
        "actors": [
            name
            for actor in elem.findall("actor")[:8]
            if (name := _txt(actor, "name"))
        ],
    }
    set_elem = elem.find("set")
    if set_elem is not None:
        meta["collection"] = _txt(set_elem, "name") or (
            set_elem.text.strip() if set_elem.text and set_elem.text.strip() else None
        )
    return {k: v for k, v in meta.items() if v not in (None, [], "")}


# --------------------------------------------------------------------------
# Technical info (resolution, HDR, codecs…)
# --------------------------------------------------------------------------

AUDIO_CODECS = {
    "dtshd_ma": "DTS-HD MA", "dts-hd ma": "DTS-HD MA", "dtshd-ma": "DTS-HD MA",
    "dtshd_hra": "DTS-HD HRA", "dts-hd hra": "DTS-HD HRA",
    "dtsx": "DTS:X", "dts-x": "DTS:X", "dts_x": "DTS:X", "dts": "DTS", "dca": "DTS",
    "truehd_atmos": "TrueHD Atmos", "truehd": "TrueHD", "mlp": "TrueHD",
    "eac3_atmos": "DD+ Atmos", "eac3": "DD+", "e-ac-3": "DD+", "ac3": "Dolby Digital", "ac-3": "Dolby Digital",
    "aac": "AAC", "flac": "FLAC", "mp3": "MP3", "mp2": "MP2", "opus": "Opus", "vorbis": "Vorbis",
    "pcm": "PCM", "lpcm": "PCM", "pcm_s16le": "PCM", "pcm_s24le": "PCM", "wma": "WMA", "alac": "ALAC",
}
VIDEO_CODECS = {
    "hevc": "HEVC", "h265": "HEVC", "x265": "HEVC", "h264": "H.264", "avc": "H.264", "avc1": "H.264",
    "x264": "H.264", "av1": "AV1", "vp9": "VP9", "mpeg2": "MPEG-2", "mpeg2video": "MPEG-2",
    "vc1": "VC-1", "vc-1": "VC-1", "xvid": "XviD", "divx": "DivX", "mpeg4": "MPEG-4",
}
HDR_TYPES = {
    "dolbyvision": "Dolby Vision", "dolby vision": "Dolby Vision", "dovi": "Dolby Vision",
    "hdr10plus": "HDR10+", "hdr10+": "HDR10+", "hdr10": "HDR10", "hdr": "HDR", "hlg": "HLG",
}
NAME_TAGS = [
    (re.compile(r"\b(2160p|4k|uhd)\b", re.I), "res", "4K"),
    (re.compile(r"\b1080[pi]\b", re.I), "res", "1080p"),
    (re.compile(r"\b720p\b", re.I), "res", "720p"),
    (re.compile(r"\b(dv|dovi|dolby[ ._-]?vision)\b", re.I), "hdr", "Dolby Vision"),
    (re.compile(r"\bhdr10(\+|plus)\b", re.I), "hdr", "HDR10+"),
    (re.compile(r"\bhdr(10)?\b", re.I), "hdr", "HDR"),
    (re.compile(r"\b(x265|h\.?265|hevc)\b", re.I), "vcodec", "HEVC"),
    (re.compile(r"\b(x264|h\.?264|avc)\b", re.I), "vcodec", "H.264"),
    (re.compile(r"\batmos\b", re.I), "atmos", True),
    (re.compile(r"\b(dts[ ._-]?hd([ ._-]?ma)?)\b", re.I), "acodec", "DTS-HD MA"),
    (re.compile(r"\btruehd\b", re.I), "acodec", "TrueHD"),
    (re.compile(r"\b(bluray|blu-ray|bdrip|brrip|remux)\b", re.I), "source", "Blu-ray"),
    (re.compile(r"\b(web[ ._-]?dl|webrip)\b", re.I), "source", "WEB"),
]


def resolution_label(width: int | None, height: int | None) -> str | None:
    if not width and not height:
        return None
    width, height = width or 0, height or 0
    if width >= 3200 or height >= 2000:
        return "4K"
    if width >= 1800 or height >= 1000:
        return "1080p"
    if width >= 1200 or height >= 700:
        return "720p"
    return "SD"


def channels_label(channels: int | None) -> str | None:
    if not channels:
        return None
    return {1: "1.0", 2: "2.0", 3: "2.1", 6: "5.1", 7: "6.1", 8: "7.1"}.get(channels, f"{channels} can.")


AUDIO_ALIASES = {
    "dts_es": "DTS-ES", "dtshd_ma_x": "DTS:X", "dts_hd_ma": "DTS-HD MA", "dts_hd_hra": "DTS-HD HRA",
    "dts_x": "DTS:X", "dtsx_imax": "DTS:X", "eac3_ddp": "DD+", "ddp": "DD+", "dd": "Dolby Digital",
}


def _audio_label(codec: str | None) -> str | None:
    """'TRUEHD/ATMOS' -> 'TrueHD Atmos', 'EAC3_DDP_ATMOS' -> 'DD+ Atmos', 'DTSHD_MA_X' -> 'DTS:X'."""
    if not codec:
        return None
    key = re.sub(r"[/\s.-]+", "_", codec.strip().lower())
    if label := AUDIO_ALIASES.get(key) or AUDIO_CODECS.get(key):
        return label
    if "atmos" in key:
        base_key = key.replace("_atmos", "").replace("atmos", "").strip("_")
        base = AUDIO_ALIASES.get(base_key) or AUDIO_CODECS.get(base_key) or ""
        if base.startswith("DD+") or base_key.startswith("eac3"):
            return "DD+ Atmos"
        if base == "TrueHD" or base_key.startswith("truehd"):
            return "TrueHD Atmos"
        return f"{base or codec.upper().replace('_ATMOS', '')} Atmos".strip()
    return codec.upper()


def parse_tech(elem: ET.Element | None, filename: str | None = None) -> dict:
    """Technical info from an NFO's <fileinfo><streamdetails>, else from the file name."""
    tech: dict = {}
    details = elem.find("fileinfo/streamdetails") if elem is not None else None
    if details is not None:
        video = details.find("video")
        if video is not None:
            width = _int(_txt(video, "width"))
            height = _int(_txt(video, "height"))
            if res := resolution_label(width, height):
                tech["res"] = res
                tech["size_px"] = f"{width}×{height}"
            codec = (_txt(video, "codec") or "").lower()
            if codec:
                tech["vcodec"] = VIDEO_CODECS.get(codec, codec.upper())
            hdr = (_txt(video, "hdrtype") or "").lower().replace("_", "")
            if hdr and hdr not in ("sdr", "none"):
                tech["hdr"] = HDR_TYPES.get(hdr, hdr.upper())
            if (_txt(video, "stereomode") or "").strip():
                tech["3d"] = True
            if aspect := _txt(video, "aspect"):
                tech["aspect"] = aspect
        audios = []
        for audio in details.findall("audio"):
            label = _audio_label(_txt(audio, "codec"))
            if not label:
                continue
            audios.append(
                {
                    k: v
                    for k, v in (
                        ("codec", label),
                        ("ch", channels_label(_int(_txt(audio, "channels")))),
                        ("lang", _txt(audio, "language")),
                    )
                    if v
                }
            )
        if audios:
            tech["audio"] = audios
        subs = [lang for sub in details.findall("subtitle") if (lang := _txt(sub, "language"))]
        if subs:
            tech["subs"] = list(dict.fromkeys(subs))
    if elem is not None:
        source = (_txt(elem, "source") or "").strip()
        if source and source.upper() not in ("UNKNOWN", "NONE"):
            tech["source"] = SOURCES.get(source.upper(), source.replace("_", " "))
        edition = (_txt(elem, "edition") or "").strip()
        if edition and edition.upper() not in ("UNKNOWN", "NONE"):
            tech["edition"] = edition.replace("_", " ").title()
    if filename:
        found: dict = {}
        for regex, key, value in NAME_TAGS:
            if key not in found and regex.search(filename):
                found[key] = value
        for key in ("res", "hdr", "vcodec", "source"):
            if key in found and key not in tech:
                tech[key] = found[key]
        if found.get("atmos") and tech.get("audio"):
            first = tech["audio"][0]
            if "Atmos" not in first["codec"]:
                first["codec"] = {"TrueHD": "TrueHD Atmos", "DD+": "DD+ Atmos"}.get(first["codec"], first["codec"] + " Atmos")
        elif "audio" not in tech and "acodec" in found:
            tech["audio"] = [{"codec": found["acodec"] + (" Atmos" if found.get("atmos") else "")}]
        elif "audio" not in tech and found.get("atmos"):
            tech["audio"] = [{"codec": "Atmos"}]
    return tech


SOURCES = {
    "BLURAY": "Blu-ray", "UHD_BLURAY": "UHD Blu-ray", "WEB_DL": "WEB-DL", "WEBDL": "WEB-DL",
    "WEBRIP": "WEBRip", "TV": "TV", "HDTV": "HDTV", "DVD": "DVD", "HDDVD": "HD DVD", "TS": "TS",
    "VHS": "VHS", "LASERDISC": "LaserDisc", "D_VHS": "D-VHS", "STREAM": "Streaming", "REMUX": "Remux",
}

AUDIO_RANK = ["Atmos", "DTS:X", "TrueHD", "DTS-HD MA", "DTS-HD HRA", "DD+", "DTS", "PCM", "FLAC"]


def quality_tags(tech: dict | None) -> list[str]:
    """Short tags used for badges and filters (eg. ['4K', 'HDR', 'Atmos'])."""
    if not tech:
        return []
    tags = []
    if tech.get("res"):
        tags.append(tech["res"])
    if tech.get("hdr"):
        tags.append("Dolby Vision" if tech["hdr"] == "Dolby Vision" else "HDR")
    codecs = " ".join(a.get("codec", "") for a in tech.get("audio", []))
    for name in AUDIO_RANK:
        if name in codecs:
            tags.append("Atmos" if name == "Atmos" else ("DTS" if name.startswith("DTS") else name))
            break
    if tech.get("3d"):
        tags.append("3D")
    return tags


def merge_quality(techs: list[dict]) -> list[str]:
    """Show level tags: best resolution and anything most episodes have."""
    order = ["4K", "1080p", "720p", "SD"]
    tags_list = [quality_tags(t) for t in techs if t]
    if not tags_list:
        return []
    out = []
    res = [t for tags in tags_list for t in tags if t in order]
    if res:
        out.append(min(res, key=order.index))
    counts: dict[str, int] = {}
    for tags in tags_list:
        for tag in tags:
            if tag not in order:
                counts[tag] = counts.get(tag, 0) + 1
    out += [tag for tag, n in counts.items() if n * 2 >= len(tags_list)]
    return out


# --------------------------------------------------------------------------
# Directory listing helpers
# --------------------------------------------------------------------------


@dataclass
class Listing:
    """Contents of one directory."""

    path: str
    files: dict[str, str] = field(default_factory=dict)  # lower name -> real name
    dirs: dict[str, str] = field(default_factory=dict)

    @classmethod
    def read(cls, path: str) -> Listing:
        listing = cls(path)
        try:
            with os.scandir(path) as it:
                for entry in it:
                    name = entry.name
                    if name.startswith((".", "@", "~")) and name.lower() != ".actors":
                        continue
                    try:
                        if entry.is_dir(follow_symlinks=True):
                            listing.dirs[name.lower()] = name
                        elif entry.is_file(follow_symlinks=True):
                            listing.files[name.lower()] = name
                    except OSError:
                        continue
        except OSError as err:
            _LOGGER.warning("Cannot list %s: %s", path, err)
        return listing

    def find(self, *candidates: str) -> str | None:
        """First existing file (case-insensitive) among candidates."""
        for cand in candidates:
            real = self.files.get(cand.lower())
            if real:
                return real
        return None

    def find_image(self, *stems: str) -> str | None:
        for stem in stems:
            for ext in IMAGE_EXT:
                real = self.files.get(f"{stem}{ext}".lower())
                if real:
                    return real
        return None

    def with_ext(self, exts: set[str]) -> list[str]:
        return sorted(
            (real for low, real in self.files.items() if os.path.splitext(low)[1] in exts),
            key=natural_key,
        )

    def nfos(self) -> list[str]:
        return sorted(r for low, r in self.files.items() if low.endswith(".nfo"))


def natural_key(text: str) -> list:
    return [int(t) if t.isdigit() else normalize(t) for t in re.split(r"(\d+)", text)]


def _stem(name: str) -> str:
    return os.path.splitext(name)[0]


def _main_videos(listing: Listing) -> list[str]:
    return [v for v in listing.with_ext(VIDEO_EXT) if not EXTRA_VIDEO_RE.search(_stem(v))]


NUMBERED_SEASON_RE = re.compile(r"^0?(\d{1,2})$")


def _season_number(dirname: str, bare: bool = False) -> int | None:
    """'Season 2', 'Saison 02', 'S2', 'Specials'…

    With ``bare`` (inside a folder already known to be a series), also
    plain numbers like '01' or '2' (but not for albums named '25').
    """
    if SPECIALS_RE.match(dirname):
        return 0
    match = SEASON_RE.match(dirname)
    if match is None and bare:
        match = NUMBERED_SEASON_RE.match(dirname.strip())
    return int(match.group(1)) if match else None


# --------------------------------------------------------------------------
# Scanner
# --------------------------------------------------------------------------


class Scanner:
    """Build the library index from a root folder."""

    def __init__(
        self,
        root: str,
        excluded: Iterable[str] = (),
        previous: dict | None = None,
        workers: int = 6,
        progress: Callable[[int], None] | None = None,
    ) -> None:
        self.root = os.path.abspath(root)
        self.excluded = {normalize(e.strip().strip("/\\")) for e in excluded if e.strip()}
        self.workers = workers
        self.progress = progress
        self._count = 0
        # Previous leaf nodes, keyed by relative path, for incremental scans.
        self._cache: dict[str, dict] = {}
        if previous and previous.get("version") == INDEX_VERSION:
            for node in previous.get("nodes", {}).values():
                if node.get("kind") in ("movie", "show", "album") and "sig" in node:
                    self._cache[node["path"]] = node
        self.reused = 0
        self.parsed = 0

    # -- helpers ---------------------------------------------------------

    def _rel(self, abs_path: str) -> str:
        return os.path.relpath(abs_path, self.root).replace(os.sep, "/")

    def _abs(self, rel: str) -> str:
        return os.path.join(self.root, *rel.split("/"))

    def _join_rel(self, rel_dir: str, name: str | None) -> str | None:
        if not name:
            return None
        return f"{rel_dir}/{name}" if rel_dir not in ("", ".") else name

    @staticmethod
    def _size(path: str, names: list[str]) -> int:
        total = 0
        for name in names:
            try:
                total += os.stat(os.path.join(path, name)).st_size
            except OSError:
                continue
        return total

    @staticmethod
    def _mtime(path: str) -> int:
        try:
            return int(os.stat(path).st_mtime)
        except OSError:
            return 0

    def _tick(self) -> None:
        self._count += 1
        if self.progress and self._count % 50 == 0:
            self.progress(self._count)

    # -- entry point -----------------------------------------------------

    def scan(self) -> dict:
        """Scan everything and return the index."""
        if not os.path.isdir(self.root):
            raise FileNotFoundError(self.root)
        nodes: dict[str, dict] = {}
        root_listing = Listing.read(self.root)
        sections: list[str] = []
        with ThreadPoolExecutor(max_workers=self.workers) as pool:
            for name in sorted(root_listing.dirs.values(), key=natural_key):
                if normalize(name) in self.excluded or name.lower() in IGNORED_DIRS:
                    continue
                node = self._process_container(
                    os.path.join(self.root, name), nodes, pool, kind="section"
                )
                if node:
                    nodes[node["id"]] = node
                    sections.append(node["id"])
        self._annotate(nodes, sections)
        if self.progress:
            self.progress(self._count)
        return {
            "version": INDEX_VERSION,
            "root": self.root,
            "mtime": self._mtime(self.root),
            "sections": sections,
            "nodes": nodes,
        }

    # -- containers ------------------------------------------------------

    def _process_container(
        self, path: str, nodes: dict, pool: ThreadPoolExecutor | None, kind: str = "folder"
    ) -> dict | None:
        listing = Listing.read(path)
        rel = self._rel(path)
        children_paths = [
            os.path.join(path, real)
            for low, real in sorted(listing.dirs.items(), key=lambda kv: natural_key(kv[1]))
            if low not in IGNORED_DIRS
            and not self._is_excluded(self._join_rel(rel, real) or real)
        ]
        # A section/folder can itself be a leaf (eg. a show at top level).
        leaf = self._classify(path, listing)
        if leaf and kind == "folder" and (
            self._strong_leaf(listing) or not self._real_subdirs(listing)
        ):
            node = self._process_leaf(path, listing, leaf)
            if node:
                nodes[node["id"]] = node
            return node
        if leaf and self._strong_leaf(listing):
            # A strong leaf at section level: ignore its sub folders.
            children_paths = []

        def work(child: str) -> dict | None:
            return self._process_container(child, nodes, None)

        if pool is not None:
            results = list(pool.map(work, children_paths))
        else:
            results = [work(c) for c in children_paths]

        children: list[str] = []
        for child in results:
            if not child:
                continue
            nodes[child["id"]] = child
            children.append(child["id"])

        # Loose videos / albums directly inside a container.
        if leaf:
            node = self._process_leaf(path, listing, leaf, as_child=True)
            if node:
                nodes[node["id"]] = node
                children.append(node["id"])

        if not children:
            return None
        title = os.path.basename(path)
        return {
            "id": make_id(rel),
            "kind": kind,
            "title": title,
            "path": rel,
            "mtime": self._mtime(path),
            "children": children,
        }

    @staticmethod
    def _strong_leaf(listing: Listing) -> bool:
        """Folder is clearly one item (NFO, seasons or disc structure)."""
        if any(low.endswith(".nfo") for low in listing.files):
            return True
        return any(
            _season_number(d) is not None or d.lower() in DISC_DIRS
            for d in listing.dirs.values()
        )

    @staticmethod
    def _real_subdirs(listing: Listing) -> list[str]:
        return [
            d
            for low, d in listing.dirs.items()
            if low not in IGNORED_DIRS
            and low not in DISC_DIRS
            and _season_number(d) is None
            and not DISC_RE.match(d)
        ]

    def _is_excluded(self, rel: str) -> bool:
        return normalize(rel) in self.excluded

    def _classify(self, path: str, listing: Listing) -> str | None:
        """Return 'movie', 'show', 'album' or None for a container."""
        if "tvshow.nfo" in listing.files:
            return "show"
        season_dirs = [d for d in listing.dirs.values() if _season_number(d) is not None]
        videos = _main_videos(listing)
        if season_dirs:
            # Season dirs must actually contain videos to be a show.
            return "show"
        if any(d in listing.dirs for d in DISC_DIRS):
            return "movie"
        nfo_movie = any(
            low.endswith(".nfo") and low != "tvshow.nfo" for low in listing.files
        )
        if videos:
            if len(videos) <= 2 or nfo_movie:
                return "movie"
            return "show"  # bunch of episodes without seasons
        if listing.with_ext(AUDIO_EXT):
            return "album"
        disc_dirs = [d for d in listing.dirs.values() if DISC_RE.match(d)]
        if disc_dirs:
            for d in disc_dirs:
                sub = Listing.read(os.path.join(path, d))
                if sub.with_ext(AUDIO_EXT):
                    return "album"
                if _main_videos(sub):
                    return "movie"
        return None

    # -- leaves ----------------------------------------------------------

    def _process_leaf(
        self, path: str, listing: Listing, kind: str, as_child: bool = False
    ) -> dict | None:
        rel = self._rel(path)
        key = rel + (LOOSE_SUFFIX if as_child else "")
        sig, watch = self._signature(path, listing, kind)
        cached = self._cache.get(key)
        self._tick()
        if cached and cached.get("sig") == sig:
            self.reused += 1
            if cached.get("watch") != watch:
                cached = {**cached, "watch": watch}
            return cached
        self.parsed += 1
        try:
            if kind == "movie":
                node = self._movie(path, rel, listing)
            elif kind == "show":
                node = self._show(path, rel, listing)
            else:
                node = self._album(path, rel, listing)
        except Exception:  # noqa: BLE001 - never let one folder break the scan
            _LOGGER.exception("Error while reading %s", path)
            return None
        if node is None:
            return None
        if as_child and kind == "movie" and node.get("files") == 1 and "plot" not in node:
            node["title"], year = split_title_year(_stem(_main_videos(listing)[0]))
            node["year"] = year or node.get("year")
        node["path"] = key
        node["id"] = make_id(key)
        node["sig"] = sig
        node["watch"] = watch
        return node

    def _signature(
        self, path: str, listing: Listing, kind: str
    ) -> tuple[list[int], dict[str, int]]:
        """Signature (for the cache) and watched folders (for quick checks)."""
        rel = self._rel(path)
        dir_mtime = self._mtime(path)
        sig = [dir_mtime]
        watch = {rel: dir_mtime}
        for low, real in sorted(listing.files.items()):
            if low.endswith(".nfo") and (kind != "show" or low == "tvshow.nfo"):
                sig.append(self._mtime(os.path.join(path, real)))
        if kind in ("show", "album"):
            for real in sorted(listing.dirs.values()):
                if real.lower() not in IGNORED_DIRS:
                    mtime = self._mtime(os.path.join(path, real))
                    sig.append(mtime)
                    watch[f"{rel}/{real}"] = mtime
        return sig, watch

    # movie ---------------------------------------------------------------

    def _movie(self, path: str, rel: str, listing: Listing) -> dict | None:
        videos = _main_videos(listing)
        base = _stem(videos[0]) if videos else None
        folder_title, folder_year = split_title_year(os.path.basename(path))

        meta: dict = {}
        nfo_name = None
        candidates = []
        if base:
            candidates.append(f"{base}.nfo")
        candidates.append("movie.nfo")
        nfo_name = listing.find(*candidates)
        if not nfo_name:
            others = [n for n in listing.nfos() if n.lower() != "tvshow.nfo"]
            nfo_name = others[0] if others else None
        movie_elem = None
        if nfo_name:
            for elem in _read_nfo(os.path.join(path, nfo_name)):
                if elem.tag in ("movie", "musicvideo", "episodedetails"):
                    meta = _common_meta(elem)
                    movie_elem = elem
                    break
        tech = parse_tech(movie_elem, videos[0] if videos else None)
        size = self._size(path, videos)
        if size:
            tech["size"] = size

        stems = ([f"{base}-poster"] if base else []) + ["poster", "folder", "movie", "cover"]
        if base:
            stems.append(base)
        poster = listing.find_image(*stems)
        fanart_stems = ([f"{base}-fanart", f"{base}.fanart"] if base else []) + [
            "fanart", "backdrop", "landscape", "background",
        ]
        fanart = listing.find_image(*fanart_stems)
        logo = listing.find_image(*(([f"{base}-clearlogo"] if base else []) + ["clearlogo", "logo"]))

        node = {
            "kind": "movie",
            "title": meta.pop("title", None) or folder_title,
            "year": meta.pop("year", None) or folder_year,
            **meta,
            "art": {
                k: self._join_rel(rel, v)
                for k, v in (("poster", poster), ("fanart", fanart), ("logo", logo))
                if v
            },
            "files": len(videos),
            "nfo": movie_elem is not None,
            "video": videos[0] if videos else None,
            "tech": tech,
            "quality": quality_tags(tech),
        }
        return {k: v for k, v in node.items() if v not in ({}, [])}

    # show ----------------------------------------------------------------

    def _show(self, path: str, rel: str, listing: Listing) -> dict | None:
        folder_title, folder_year = split_title_year(os.path.basename(path))
        meta: dict = {}
        has_nfo = False
        if "tvshow.nfo" in listing.files:
            for elem in _read_nfo(os.path.join(path, listing.files["tvshow.nfo"])):
                if elem.tag == "tvshow":
                    meta = _common_meta(elem)
                    has_nfo = True
                    break

        seasons: dict[int, dict] = {}

        def season(num: int, dir_rel: str | None) -> dict:
            if num not in seasons:
                seasons[num] = {
                    "number": num,
                    "title": season_title(num),
                    "path": dir_rel,
                    "art": {},
                    "episodes": [],
                }
            return seasons[num]

        bare = "tvshow.nfo" in listing.files
        season_dirs = sorted(
            ((n, d) for d in listing.dirs.values() if (n := _season_number(d, bare)) is not None),
            key=lambda x: (x[0], natural_key(x[1])),
        )
        for num, dirname in season_dirs:
            sub_path = os.path.join(path, dirname)
            sub = Listing.read(sub_path)
            sub_rel = self._join_rel(rel, dirname)
            entry = season(num, sub_rel)
            img = sub.find_image("folder", "poster", "cover")
            if img and "poster" not in entry["art"]:
                entry["art"]["poster"] = self._join_rel(sub_rel, img)
            for ep in self._episodes(sub_path, sub_rel, sub, num):
                entry["episodes"].append(ep)

        # Episodes directly in the show folder.
        loose = _main_videos(listing)
        for ep in self._episodes(path, rel, listing, None):
            season(ep["season"], rel)["episodes"].append(ep)
        if loose and not season_dirs and len(seasons) == 1:
            only = next(iter(seasons.values()))
            if only["number"] in (0, 1) and not any(
                SXXEXX_RE.search(v) or NXN_RE.search(v) for v in loose
            ):
                only["title"] = "Épisodes"

        # Season posters stored in the show folder.
        for num, entry in seasons.items():
            stems = (
                ["season-specials-poster", "season00-poster"]
                if num == 0
                else [f"season{num:02d}-poster", f"season{num}-poster"]
            )
            img = listing.find_image(*stems)
            if img:
                entry["art"]["poster"] = self._join_rel(rel, img)
            for ep in entry["episodes"]:
                ep.pop("_sort", None)
            entry["episodes"].sort(key=lambda e: (e.get("episode") or 0, normalize(e["title"])))

        result_seasons = [
            s for _, s in sorted(seasons.items(), key=lambda kv: (kv[0] == 0, kv[0])) if s["episodes"]
        ]
        if not result_seasons:
            return None

        poster = listing.find_image("poster", "folder", "cover", "show")
        fanart = listing.find_image("fanart", "backdrop", "landscape", "background")
        logo = listing.find_image("clearlogo", "logo")
        return {
            "kind": "show",
            "title": meta.pop("title", None) or folder_title,
            "year": meta.pop("year", None) or folder_year,
            **meta,
            "art": {
                k: self._join_rel(rel, v)
                for k, v in (("poster", poster), ("fanart", fanart), ("logo", logo))
                if v
            },
            "seasons": result_seasons,
            "nfo": has_nfo,
            "episode_count": sum(len(s["episodes"]) for s in result_seasons),
            "quality": merge_quality(
                [ep.get("tech", {}) for s in result_seasons for ep in s["episodes"]]
            ),
            "size": sum(ep.get("tech", {}).get("size", 0) for s in result_seasons for ep in s["episodes"]),
        }

    def _episodes(
        self, path: str, rel: str, listing: Listing, season_num: int | None
    ) -> list[dict]:
        out = []
        for video in _main_videos(listing):
            stem = _stem(video)
            ep: dict = {}
            nfo = listing.find(f"{stem}.nfo")
            ep_elem = None
            if nfo:
                elems = [e for e in _read_nfo(os.path.join(path, nfo)) if e.tag == "episodedetails"]
                if elems:
                    first = elems[0]
                    ep_elem = first
                    ep = {
                        "title": _txt(first, "title"),
                        "plot": _txt(first, "plot") or _txt(first, "outline"),
                        "aired": _txt(first, "aired") or _txt(first, "premiered"),
                        "runtime": _int(_txt(first, "runtime")),
                        "rating": _rating(first),
                        "season": _int(_txt(first, "season")),
                        "episode": _int(_txt(first, "episode")),
                    }
                    if len(elems) > 1:
                        last_ep = _int(_txt(elems[-1], "episode"))
                        if last_ep:
                            ep["episode_end"] = last_ep
                        titles = [t for e in elems if (t := _txt(e, "title"))]
                        if titles:
                            ep["title"] = " / ".join(titles)
            s_num, e_num, title = self._parse_episode_name(stem)
            if ep.get("season") is None:
                ep["season"] = s_num if s_num is not None else (season_num if season_num is not None else 1)
            if season_num is not None and ep["season"] != season_num and s_num is None:
                ep["season"] = season_num
            if not ep.get("episode"):
                ep["episode"] = e_num
            if not ep.get("title"):
                ep["title"] = title
            thumb = listing.find_image(f"{stem}-thumb", stem)
            if thumb:
                ep["art"] = {"thumb": self._join_rel(rel, thumb)}
            tech = parse_tech(ep_elem, video)
            size = self._size(path, [video])
            if size:
                tech["size"] = size
            if tech:
                ep["tech"] = tech
            ep["id"] = make_id(self._join_rel(rel, video) or video)
            ep["file"] = video
            out.append({k: v for k, v in ep.items() if v not in (None, "", {})})
        return out

    @staticmethod
    def _parse_episode_name(stem: str) -> tuple[int | None, int | None, str]:
        match = SXXEXX_RE.search(stem) or NXN_RE.search(stem)
        if match:
            title = stem[match.end():].strip(" -._")
            return int(match.group(1)), int(match.group(2)), title or stem
        num = TRAILING_NUM_RE.search(stem)
        if num:
            return None, int(num.group(1)), stem
        return None, None, stem

    # album ---------------------------------------------------------------

    def _album(self, path: str, rel: str, listing: Listing) -> dict | None:
        name = os.path.basename(path)
        title, year = split_title_year(name)
        parent = os.path.basename(os.path.dirname(path))
        artist = None
        if " - " in title:
            artist, title = (p.strip() for p in title.split(" - ", 1))
        elif self._rel(os.path.dirname(path)).count("/") >= 2:
            artist = parent

        tracks: list[dict] = []
        discs: list[tuple[str, Listing, str]] = [(path, listing, rel)]
        for d in sorted(listing.dirs.values(), key=natural_key):
            if DISC_RE.match(d):
                discs.append((os.path.join(path, d), Listing.read(os.path.join(path, d)), self._join_rel(rel, d)))
        multi = len(discs) > 1
        for disc_index, (_dpath, dlisting, drel) in enumerate(discs):
            for audio in dlisting.with_ext(AUDIO_EXT):
                stem = _stem(audio)
                match = TRACK_RE.match(stem)
                track: dict = {"file": self._join_rel(drel, audio)}
                if match:
                    if match.group(1):
                        track["disc"] = int(match.group(1))
                    track["number"] = int(match.group(2))
                    track["title"] = match.group(3).strip()
                else:
                    track["title"] = stem
                if multi and disc_index:
                    track["disc"] = disc_index
                tracks.append(track)
        if not tracks:
            return None

        cover = listing.find_image("folder", "cover", "front", "album", "albumart", "poster", "thumb")
        if not cover:
            images = [r for low, r in sorted(listing.files.items()) if low.endswith(IMAGE_EXT[:4])]
            cover = images[0] if images else None
        fanart = listing.find_image("fanart", "backdrop")
        art = {}
        if cover:
            art["poster"] = self._join_rel(rel, cover)
        else:
            # Resolved later from the embedded tag of the first track.
            art["poster"] = "embedded:" + tracks[0]["file"]
        if fanart:
            art["fanart"] = self._join_rel(rel, fanart)
        node = {
            "kind": "album",
            "title": title,
            "artist": artist,
            "year": year,
            "art": art,
            "tracks": tracks,
            "quality": sorted(
                {os.path.splitext(t["file"])[1].lstrip(".").upper() for t in tracks}
            ),
        }
        return {k: v for k, v in node.items() if v not in (None, "")}

    # -- post processing -------------------------------------------------

    def _annotate(self, nodes: dict, sections: list[str]) -> None:
        """Add section/breadcrumb/parent info to every node."""

        def walk(node_id: str, section: str, crumbs: list[str], parent: str | None) -> None:
            node = nodes[node_id]
            node["section"] = section
            node["parent"] = parent
            node["crumbs"] = crumbs
            for child in node.get("children", []):
                walk(child, section, crumbs + [node["title"]] if parent else crumbs, node_id)

        for sid in sections:
            walk(sid, nodes[sid]["title"], [], None)


def flatten_item(node: dict) -> dict:
    """Light version of a leaf node for list views."""
    out = {
        "id": node["id"],
        "kind": node["kind"],
        "title": node["title"],
        "section": node.get("section"),
        "crumbs": node.get("crumbs", []),
    }
    for key in ("year", "original_title", "sort_title", "artist", "genres", "rating", "collection", "episode_count", "quality", "runtime"):
        if node.get(key):
            out[key] = node[key]
    people = list(dict.fromkeys([*node.get("directors", []), *node.get("actors", [])]))
    if people:
        out["people"] = people
    if node["kind"] == "show":
        out["season_count"] = len(node.get("seasons", []))
    if node["kind"] == "album":
        out["track_count"] = len(node.get("tracks", []))
    return out


# --------------------------------------------------------------------------
# Incremental updates: quick change detection and targeted rescans
# --------------------------------------------------------------------------

LEAF_KINDS = ("movie", "show", "album")
CONTAINER_KINDS = ("section", "folder")


@dataclass
class Patch:
    """Changes to apply to an index (built in a worker thread, applied in HA)."""

    upsert: dict[str, dict] = field(default_factory=dict)
    delete: set[str] = field(default_factory=set)
    sections: list[str] | None = None
    root_mtime: int | None = None
    checked: int = 0

    def __bool__(self) -> bool:
        return bool(self.upsert or self.delete or self.sections is not None)

    def apply(self, index: dict) -> None:
        nodes = index.setdefault("nodes", {})
        for node_id in self.delete:
            nodes.pop(node_id, None)
        nodes.update(self.upsert)
        if self.sections is not None:
            index["sections"] = self.sections
        if self.root_mtime is not None:
            index["mtime"] = self.root_mtime


class Updater:
    """Find and rescan what changed, without walking the whole share.

    Network shares (SMB/NFS) do not deliver file-system notifications for
    changes made by other machines, so changes are detected by comparing the
    modification time of every known folder: adding/removing a film folder
    changes its parent's mtime, adding an episode changes the season folder's
    mtime, scraping a film (new NFO/poster) changes the film folder's mtime.
    """

    def __init__(self, root: str, index: dict, excluded: Iterable[str] = (), full: bool = False) -> None:
        self.index = index
        self.nodes: dict[str, dict] = index.get("nodes", {})
        self.scanner = Scanner(root, excluded=excluded, previous=None if full else index, workers=4)
        self.root = self.scanner.root
        self._by_path = {n["path"]: n for n in self.nodes.values()}

    # -- public ----------------------------------------------------------

    def check(self) -> Patch:
        """Stat every known folder and rescan only the ones that changed."""
        patch = Patch()
        changed_containers: list[dict] = []
        changed_leaves: list[dict] = []
        root_mtime = Scanner._mtime(self.root)
        if root_mtime != self.index.get("mtime"):
            patch.root_mtime = root_mtime
            self._diff_root(patch)
        for node in list(self.nodes.values()):
            kind = node.get("kind")
            if kind in CONTAINER_KINDS:
                patch.checked += 1
                if Scanner._mtime(self._abs(node["path"])) != node.get("mtime"):
                    changed_containers.append(node)
            elif kind in LEAF_KINDS:
                watch = node.get("watch")
                if not watch:
                    changed_leaves.append(node)
                    continue
                for rel, mtime in watch.items():
                    patch.checked += 1
                    if Scanner._mtime(self._abs(rel)) != mtime:
                        changed_leaves.append(node)
                        break
        for node in changed_containers:
            if node["id"] not in patch.delete:
                self._diff_container(node, patch)
        for node in changed_leaves:
            if node["id"] in patch.delete or node["id"] in patch.upsert:
                continue
            self._refresh_leaf(node, patch)
        return patch

    def rescan(self, rel: str) -> Patch:
        """Rescan one folder (relative path), e.g. 'Séries/Breaking Bad'."""
        rel = rel.strip().strip("/\\").replace("\\", "/")
        patch = Patch()
        if not rel:
            raise ValueError("empty path")
        node = self._by_path.get(rel) or self._find_by_title_path(rel)
        if node is None:
            # Unknown folder: refresh the nearest known ancestor.
            parent_rel = rel
            while "/" in parent_rel:
                parent_rel = parent_rel.rsplit("/", 1)[0]
                parent = self._by_path.get(parent_rel)
                if parent is not None and parent["kind"] in CONTAINER_KINDS:
                    self._diff_container(parent, patch)
                    return patch
                if parent is not None:
                    self._refresh_leaf(parent, patch)
                    return patch
            self._diff_root(patch)
            return patch
        if node["kind"] in CONTAINER_KINDS:
            self._replace_subtree(node, patch)
        else:
            self._refresh_leaf(node, patch)
        return patch

    # -- helpers ---------------------------------------------------------

    def _abs(self, rel: str) -> str:
        return os.path.join(self.root, *rel.removesuffix(LOOSE_SUFFIX).split("/"))

    def _find_by_title_path(self, rel: str) -> dict | None:
        """Accept paths regardless of case/accents."""
        target = normalize(rel)
        for path, node in self._by_path.items():
            if normalize(path) == target:
                return node
        return None

    def _descendants(self, node_id: str) -> list[str]:
        out = [node_id]
        node = self.nodes.get(node_id)
        for child in (node or {}).get("children", []):
            out.extend(self._descendants(child))
        return out

    def _current(self, node_id: str, patch: Patch) -> dict | None:
        if node_id in patch.delete:
            return None
        return patch.upsert.get(node_id) or self.nodes.get(node_id)

    def _annotate(self, new_nodes: dict, node: dict, parent: dict | None) -> None:
        """Set section/crumbs/parent on a freshly built subtree."""
        if parent is None:
            section, crumbs, parent_id = node["title"], [], None
        else:
            section = parent.get("section") or parent["title"]
            crumbs = (parent.get("crumbs", []) + [parent["title"]]) if parent.get("parent") else []
            parent_id = parent["id"]

        def walk(n: dict, crumbs: list[str], parent_id: str | None) -> None:
            n["section"] = section
            n["parent"] = parent_id
            n["crumbs"] = crumbs
            for child_id in n.get("children", []):
                child = new_nodes.get(child_id) or self.nodes.get(child_id)
                if child is not None:
                    if child_id not in new_nodes:
                        child = new_nodes[child_id] = dict(child)
                    walk(child, crumbs + [n["title"]] if parent_id else crumbs, n["id"])

        walk(node, crumbs, parent_id)

    def _build(self, abs_path: str, kind: str = "folder") -> tuple[dict | None, dict]:
        built: dict[str, dict] = {}
        node = self.scanner._process_container(abs_path, built, None, kind=kind)
        if node is None:
            return None, {}
        built[node["id"]] = node
        # Copies: cached nodes are shared with the live index.
        new_nodes = {k: dict(v) for k, v in built.items()}
        return new_nodes[node["id"]], new_nodes

    def _remove(self, node: dict, patch: Patch) -> None:
        """Remove a node (and its subtree) and unlink it from its parent."""
        for node_id in self._descendants(node["id"]):
            patch.delete.add(node_id)
            patch.upsert.pop(node_id, None)
        parent = self._current(node.get("parent") or "", patch)
        if parent is not None:
            parent = dict(parent)
            parent["children"] = [c for c in parent.get("children", []) if c != node["id"]]
            patch.upsert[parent["id"]] = parent
        elif node["kind"] == "section":
            sections = patch.sections if patch.sections is not None else list(self.index.get("sections", []))
            patch.sections = [s for s in sections if s != node["id"]]

    def _replace_subtree(self, node: dict, patch: Patch) -> None:
        """Rebuild a node completely (same id) and swap it in."""
        parent = self._current(node.get("parent") or "", patch)
        kind = "section" if node["kind"] == "section" else "folder"
        new, new_nodes = self._build(self._abs(node["path"]), kind)
        if new is None:
            self._remove(node, patch)
            return
        if new["id"] != node["id"]:  # path changed type (eg. '#loose')
            self._remove(node, patch)
            self._attach(new, new_nodes, parent, patch)
            return
        self._annotate(new_nodes, new, parent)
        for old_id in self._descendants(node["id"]):
            if old_id not in new_nodes:
                patch.delete.add(old_id)
        for node_id, n in new_nodes.items():
            patch.delete.discard(node_id)
            patch.upsert[node_id] = n

    def _attach(self, new: dict, new_nodes: dict, parent: dict | None, patch: Patch) -> None:
        self._annotate(new_nodes, new, parent)
        patch.upsert.update(new_nodes)
        if parent is None:
            sections = patch.sections if patch.sections is not None else list(self.index.get("sections", []))
            if new["id"] not in sections:
                sections.append(new["id"])
                sections.sort(key=lambda sid: natural_key((patch.upsert.get(sid) or self.nodes[sid])["title"]))
            patch.sections = sections
            return
        parent = dict(self._current(parent["id"], patch) or parent)
        children = list(parent.get("children", []))
        if new["id"] not in children:
            children.append(new["id"])
        parent["children"] = sorted(
            children,
            key=lambda cid: natural_key(
                os.path.basename(((patch.upsert.get(cid) or self.nodes.get(cid) or {}).get("path") or "").removesuffix(LOOSE_SUFFIX))
            ),
        )
        patch.upsert[parent["id"]] = parent

    def _refresh_leaf(self, node: dict, patch: Patch) -> None:
        if node["path"].endswith(LOOSE_SUFFIX):
            parent = self._current(node.get("parent") or "", patch)
            if parent is not None:
                self._replace_subtree(parent, patch)
            return
        self._replace_subtree(node, patch)

    def _child_names(self, listing: Listing, rel: str) -> dict[str, str]:
        return {
            real: self.scanner._join_rel(rel, real)
            for low, real in listing.dirs.items()
            if low not in IGNORED_DIRS and not self.scanner._is_excluded(self.scanner._join_rel(rel, real) or real)
        }

    def _diff_container(self, node: dict, patch: Patch) -> None:
        """New/removed sub folders of a section or folder."""
        abs_path = self._abs(node["path"])
        if not os.path.isdir(abs_path):
            self._remove(node, patch)
            return
        if any(self.nodes.get(c, {}).get("path", "").endswith(LOOSE_SUFFIX) for c in node.get("children", [])):
            self._replace_subtree(node, patch)
            return
        listing = Listing.read(abs_path)
        if self.scanner._classify(abs_path, listing) and Scanner._strong_leaf(listing):
            self._replace_subtree(node, patch)
            return
        current = self._child_names(listing, node["path"])
        known: dict[str, dict] = {}
        for child_id in node.get("children", []):
            child = self.nodes.get(child_id)
            if child is not None:
                known[os.path.basename(child["path"])] = child
        updated = dict(self._current(node["id"], patch) or node)
        updated["mtime"] = Scanner._mtime(abs_path)
        patch.upsert[node["id"]] = updated
        for name, child in known.items():
            if name not in current:
                self._remove(child, patch)
        for name, rel in current.items():
            if name in known:
                continue
            new, new_nodes = self._build(self._abs(rel))
            if new is not None:
                self._attach(new, new_nodes, patch.upsert[node["id"]], patch)
        if not patch.upsert.get(node["id"], {}).get("children"):
            self._remove(node, patch)

    def _diff_root(self, patch: Patch) -> None:
        listing = Listing.read(self.root)
        current = {
            real
            for low, real in listing.dirs.items()
            if low not in IGNORED_DIRS and normalize(real) not in self.scanner.excluded
        }
        sections = list(self.index.get("sections", []))
        known = {self.nodes[s]["title"]: self.nodes[s] for s in sections if s in self.nodes}
        for title, node in known.items():
            if title not in current:
                self._remove(node, patch)
        for name in sorted(current - set(known), key=natural_key):
            new, new_nodes = self._build(os.path.join(self.root, name), kind="section")
            if new is not None:
                self._attach(new, new_nodes, None, patch)


def new_items(before: dict, patch: Patch) -> list[dict]:
    """Leaves added by a patch, and shows that gained episodes."""
    out = []
    for node_id, node in patch.upsert.items():
        if node.get("kind") not in LEAF_KINDS:
            continue
        old = before.get(node_id)
        if old is None:
            out.append({"node": node, "new_episodes": []})
        elif node["kind"] == "show":
            old_eps = {ep["id"] for s in old.get("seasons", []) for ep in s["episodes"]}
            added = [
                {"season": s["number"], **ep}
                for s in node.get("seasons", [])
                for ep in s["episodes"]
                if ep["id"] not in old_eps
            ]
            if added:
                out.append({"node": node, "new_episodes": added})
    return out
