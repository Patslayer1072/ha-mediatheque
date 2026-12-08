"""Expose the library in the Home Assistant media browser (browse only)."""

from __future__ import annotations

from homeassistant.components.media_player import BrowseError, MediaClass, MediaType
from homeassistant.components.media_source import (
    BrowseMediaSource,
    MediaSource,
    MediaSourceItem,
    PlayMedia,
    Unresolvable,
)
from homeassistant.core import HomeAssistant

from .core import get_library
from .const import DOMAIN, NAME
from .i18n import L, season_title
from .library import MediathequeLibrary

THUMB = 320

KIND_CLASS = {
    "section": (MediaClass.DIRECTORY, MediaType.VIDEO),
    "folder": (MediaClass.DIRECTORY, MediaType.VIDEO),
    "movie": (MediaClass.MOVIE, MediaType.MOVIE),
    "show": (MediaClass.TV_SHOW, MediaType.TVSHOW),
    "album": (MediaClass.ALBUM, MediaType.ALBUM),
}


async def async_get_media_source(hass: HomeAssistant) -> MediaSource:
    """Set up the media source."""
    return MediathequeMediaSource(hass)


def _title(node: dict) -> str:
    title = node["title"]
    if node.get("artist") and node["kind"] == "album":
        title = f"{node['artist']} – {title}"
    if node.get("year") and node["kind"] in ("movie", "show", "album"):
        title = f"{title} ({node['year']})"
    return title


class MediathequeMediaSource(MediaSource):
    """Browse films, series (by season) and albums."""

    name = NAME

    def __init__(self, hass: HomeAssistant) -> None:
        super().__init__(DOMAIN)
        self.hass = hass

    async def async_resolve_media(self, item: MediaSourceItem) -> PlayMedia:
        raise Unresolvable(L("La médiathèque sert uniquement à parcourir le catalogue", "The library can only be browsed"))

    async def async_browse_media(self, item: MediaSourceItem) -> BrowseMediaSource:
        library = get_library(self.hass)
        if library is None:
            raise BrowseError(L("Médiathèque non configurée", "Library not configured"))
        identifier = item.identifier or ""
        if not identifier:
            return self._root(library)
        node_id, _, season = identifier.partition("/")
        node = library.nodes.get(node_id)
        if node is None:
            raise BrowseError(L("Élément introuvable", "Item not found"))
        if season:
            try:
                return self._season(library, node, int(season.split("/")[0]))
            except ValueError as err:
                raise BrowseError(L("Élément introuvable", "Item not found")) from err
        return self._node(library, node, children=True)

    # ------------------------------------------------------------------

    def _root(self, library: MediathequeLibrary) -> BrowseMediaSource:
        return BrowseMediaSource(
            domain=DOMAIN,
            identifier="",
            media_class=MediaClass.DIRECTORY,
            media_content_type=MediaType.VIDEO,
            title=NAME,
            can_play=False,
            can_expand=True,
            children_media_class=MediaClass.DIRECTORY,
            children=[
                self._node(library, library.nodes[sid], children=False)
                for sid in library.index.get("sections", [])
                if sid in library.nodes
            ],
        )

    def _node(self, library: MediathequeLibrary, node: dict, children: bool) -> BrowseMediaSource:
        media_class, content_type = KIND_CLASS[node["kind"]]
        thumbnail = None
        if node.get("art", {}).get("poster"):
            thumbnail = library.image_url(node, "poster", THUMB)
        kids: list[BrowseMediaSource] | None = None
        child_class = None
        if children:
            if node["kind"] in ("section", "folder"):
                kids = [
                    self._node(library, library.nodes[c], children=False)
                    for c in node.get("children", [])
                    if c in library.nodes
                ]
                kids.sort(key=lambda k: k.title.casefold())
                child_class = MediaClass.DIRECTORY
            elif node["kind"] == "show":
                kids = [self._season_entry(library, node, s) for s in node["seasons"]]
                child_class = MediaClass.SEASON
            elif node["kind"] == "album":
                kids = [
                    BrowseMediaSource(
                        domain=DOMAIN,
                        identifier=f"{node['id']}/t{i}",
                        media_class=MediaClass.TRACK,
                        media_content_type=MediaType.MUSIC,
                        title=(f"{t['number']:02d}. " if t.get("number") else "") + t["title"],
                        can_play=False,
                        can_expand=False,
                        thumbnail=thumbnail,
                    )
                    for i, t in enumerate(node["tracks"])
                ]
                child_class = MediaClass.TRACK
            else:
                kids = []
        return BrowseMediaSource(
            domain=DOMAIN,
            identifier=node["id"],
            media_class=media_class,
            media_content_type=content_type,
            title=_title(node),
            can_play=False,
            can_expand=node["kind"] != "movie",
            thumbnail=thumbnail,
            children=kids,
            children_media_class=child_class,
        )

    def _season_entry(self, library: MediathequeLibrary, show: dict, season: dict) -> BrowseMediaSource:
        art = f"s{season['number']}" if season.get("art", {}).get("poster") else "poster"
        return BrowseMediaSource(
            domain=DOMAIN,
            identifier=f"{show['id']}/{season['number']}",
            media_class=MediaClass.SEASON,
            media_content_type=MediaType.SEASON,
            title=f"{season_title(season['number'])} ({len(season['episodes'])} {L('épisodes', 'episodes')})",
            can_play=False,
            can_expand=True,
            thumbnail=library.image_url(show, art, THUMB) if show.get("art") or season.get("art") else None,
        )

    def _season(self, library: MediathequeLibrary, show: dict, number: int) -> BrowseMediaSource:
        season = next((s for s in show["seasons"] if s["number"] == number), None)
        if season is None:
            raise BrowseError("Saison introuvable")
        entry = self._season_entry(library, show, season)
        entry.title = f"{show['title']} – {season['title']}"
        entry.children_media_class = MediaClass.EPISODE
        entry.children = []
        for ep in season["episodes"]:
            prefix = f"{ep['episode']:02d}. " if ep.get("episode") is not None else ""
            entry.children.append(
                BrowseMediaSource(
                    domain=DOMAIN,
                    identifier=f"{show['id']}/{number}/{ep['id']}",
                    media_class=MediaClass.EPISODE,
                    media_content_type=MediaType.EPISODE,
                    title=prefix + ep["title"],
                    can_play=False,
                    can_expand=False,
                    thumbnail=library.image_url(show, f"e{ep['id']}", THUMB)
                    if ep.get("art", {}).get("thumb")
                    else None,
                )
            )
        return entry
