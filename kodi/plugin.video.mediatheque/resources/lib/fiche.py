# -*- coding: utf-8 -*-
"""Fiche Médiathèque: a film or a series with its saga and its cast.

Buttons: Lire / Reprendre, Depuis le début, Bande-annonce, Épisodes (series),
Ajouter à / Retirer de « À voir » (list of this box, one click).
Saga films open their own fiche; a person opens their filmography.
"""
import time
import urllib.parse

import xbmc
import xbmcaddon
import xbmcgui

from . import box, kodilib
from .haapi import HAError

ADDON_ID = "plugin.video.mediatheque"
NAME = "Médiathèque"
ACTION_CLOSE = (9, 10, 92)  # parent dir, previous menu, back

HDR = {"Dolby Vision": "Dolby Vision", "HDR10": "HDR10", "HDR10+": "HDR10+", "HDR": "HDR", "HLG": "HLG"}


def _minutes(seconds):
    seconds = int(seconds or 0)
    h, m = divmod(seconds // 60, 60)
    return "%d h %02d" % (h, m) if h else "%d min" % m


def _tech(tech):
    if not tech:
        return ""
    parts = []
    if tech.get("res"):
        parts.append(tech["res"])
    if tech.get("hdr"):
        parts.append(HDR.get(tech["hdr"], tech["hdr"]))
    audio = (tech.get("audio") or [])[:1]
    for a in audio:
        label = " ".join(x for x in (a.get("codec"), a.get("ch")) if x)
        if label:
            parts.append(label)
    return "   ·   ".join(parts)


def _meta(data):
    parts = []
    if data.get("year"):
        parts.append(str(data["year"]))
    if data.get("runtime"):
        parts.append(_minutes(int(data["runtime"]) * 60))
    if data.get("kind") == "show":
        n = data.get("season_count") or len(data.get("seasons") or [])
        parts.append("%d saison%s" % (n, "s" if n > 1 else ""))
    if data.get("genres"):
        parts.append(" / ".join(data["genres"][:3]))
    if data.get("rating"):
        parts.append("%.1f / 10" % float(data["rating"]))
    if data.get("mpaa"):
        parts.append(data["mpaa"])
    return "   ·   ".join(parts)


def _next_episode(show):
    """Episode to play: the one in progress, else the first unwatched after the last watched."""
    flat = [ep for season in show.get("seasons") or [] for ep in season["episodes"]]
    if not flat:
        return None
    for ep in flat:
        st = ep.get("status") or {}
        if st.get("p") and not st.get("w"):
            return ep
    last = -1
    for i, ep in enumerate(flat):
        if (ep.get("status") or {}).get("w"):
            last = i
    if last + 1 < len(flat):
        return flat[last + 1]
    return flat[0]


class FicheWindow(xbmcgui.WindowXMLDialog):
    def __init__(self, *args, **kwargs):  # noqa: ARG002 - Kodi builds the window from args
        self.ctx = kwargs["ctx"]
        self.result = None

    def onInit(self):  # noqa: N802
        ctx = self.ctx
        for key, value in ctx["props"].items():
            self.setProperty(key, value or "")
        self.getControl(101).setLabel(ctx["play_label"])
        self._wl_label()
        saga = self.getControl(200)
        saga.reset()
        saga.addItems(ctx["saga_items"])
        cast = self.getControl(300)
        cast.reset()
        cast.addItems(ctx["cast_items"])
        self.setFocusId(101)

    def _wl_label(self):
        who = self.ctx["wl_user_name"]
        if self.ctx["in_watchlist"]:
            label = "Retirer de « À voir »"
        else:
            label = "Ajouter à « À voir »"
        if who:
            label += "  (%s)" % who
        self.setProperty("wl_label", label)

    def onClick(self, control_id):  # noqa: N802
        if control_id == 101:
            self.result = ("play", True)
        elif control_id == 102:
            self.result = ("play", False)
        elif control_id == 103:
            self.result = ("trailer", None)
        elif control_id == 105:
            self.result = ("episodes", None)
        elif control_id == 104:
            self._toggle_watchlist()
            return
        elif control_id == 200:
            item = self.getControl(200).getSelectedItem()
            self.result = ("fiche", item.getProperty("mediatheque_id"))
        elif control_id == 300:
            item = self.getControl(300).getSelectedItem()
            self.result = ("person", item.getProperty("person"))
        else:
            return
        self.close()

    def _toggle_watchlist(self):
        ctx = self.ctx
        add = not ctx["in_watchlist"]
        try:
            ctx["ha"].watchlist_set(ctx["id"], add, ctx["wl_user"])
        except HAError as err:
            xbmcgui.Dialog().notification(NAME, str(err), xbmcgui.NOTIFICATION_ERROR, 5000)
            return
        ctx["in_watchlist"] = add
        self._wl_label()
        xbmcgui.Window(10000).setProperty("mediatheque.refresh", str(xbmc.getInfoLabel("System.Time(hh:mm:ss)")))
        xbmcgui.Dialog().notification(NAME, "Ajouté à « À voir »" if add else "Retiré de « À voir »",
                                      xbmcgui.NOTIFICATION_INFO, 2000)

    def onAction(self, action):  # noqa: N802
        if action.getId() in ACTION_CLOSE:
            self.close()


def _build(plugin, data):
    """Everything the window shows, from the API data."""
    ha = plugin.ha
    art = dict((k, ha.image(v)) for k, v in (data.get("art") or {}).items())
    ctx = {"ha": ha, "id": data["id"], "data": data}
    subtitle = data.get("tagline") or ""
    if data.get("original_title") and data["original_title"] != data["title"]:
        subtitle = ("%s   ·   %s" % (data["original_title"], subtitle)) if subtitle else data["original_title"]
    props = {
        "kind": data["kind"],
        "title": data["title"],
        "subtitle": subtitle,
        "meta": _meta(data),
        "tech": _tech(data.get("tech")),
        "plot": data.get("plot") or "",
        "poster": art.get("poster", ""),
        "fanart": art.get("fanart", ""),
        "clearlogo": art.get("clearlogo", ""),
        "trailer": "1" if data.get("trailer") else "",
        "resumable": "",
    }

    # what « Lire » plays, and from where
    play = None
    if data["kind"] == "movie":
        pair = (data.get("dir"), data.get("file"))
        kodi = kodilib.find_movies([pair]).get(pair)
        path = (kodi or {}).get("file") or kodilib.file_path(pair[0], pair[1], plugin.share_root)
        resume = ((kodi or {}).get("resume") or {}).get("position") or (data.get("status") or {}).get("p") or 0
        total = ((kodi or {}).get("resume") or {}).get("total") or (data.get("status") or {}).get("t") or 0
        play = {"path": path, "dbid": (kodi or {}).get("movieid"), "type": "movie", "title": data["title"],
                "resume": resume, "total": total, "art": art}
        label = ("Reprendre à %s" % _minutes(resume)) if resume else "Lire"
    else:
        ep = _next_episode(data)
        label = "Lire"
        if ep:
            pair = (ep["dir"], ep.get("file"))
            kodi = kodilib.find_episodes([pair]).get(pair)
            path = (kodi or {}).get("file") or kodilib.file_path(pair[0], pair[1], plugin.share_root)
            resume = ((kodi or {}).get("resume") or {}).get("position") or (ep.get("status") or {}).get("p") or 0
            number = "S%02dE%02d" % (ep.get("season") or 0, ep.get("episode") or 0)
            play = {"path": path, "dbid": (kodi or {}).get("episodeid"), "type": "episode",
                    "title": ep.get("title") or number, "show": data["title"], "season": ep.get("season"),
                    "episode": ep.get("episode"), "resume": resume, "art": art}
            label = ("Reprendre %s (%s)" % (number, _minutes(resume))) if resume else "Lire %s" % number
    if play and play["resume"]:
        props["resumable"] = "1"
    ctx["play"] = play
    ctx["play_label"] = label

    # « À voir » of this box
    wl_user = box.watch_user()
    users = []
    try:
        lists = ha.watchlists()
        users = lists.get("users") or []
        wl_user = wl_user or lists.get("current")
    except HAError:
        pass
    ctx["wl_user"] = wl_user
    ctx["wl_user_name"] = next((u["name"] for u in users if u["id"] == wl_user), "") if len(users) > 1 else ""
    ctx["in_watchlist"] = wl_user in (data.get("watchlists") or [])

    # saga
    saga_items = []
    if data.get("collection"):
        props["saga_title"] = "Saga  ·  %s" % data["collection"]
        try:
            films = ha.items(collection=data["collection"], sort="year", limit=60, categories=plugin.cats)["items"]
        except HAError:
            films = []
        for film in films:
            if film["id"] == data["id"]:
                continue
            li = xbmcgui.ListItem("%s%s" % (film["title"], (" (%s)" % film["year"]) if film.get("year") else ""), offscreen=True)
            poster = ha.image((film.get("art") or {}).get("poster"))
            if poster:
                li.setArt({"poster": poster, "thumb": poster})
            li.setProperty("mediatheque_id", film["id"])
            saga_items.append(li)
    ctx["saga_items"] = saga_items

    # cast
    cast_items = []
    seen = set()
    for name in data.get("directors") or []:
        li = xbmcgui.ListItem(name, "Réalisation", offscreen=True)
        li.setProperty("person", name)
        cast_items.append(li)
        seen.add(name)
    for name in data.get("actors") or []:
        if name in seen:
            continue
        li = xbmcgui.ListItem(name, "Interprète", offscreen=True)
        li.setProperty("person", name)
        cast_items.append(li)
    ctx["cast_items"] = cast_items
    ctx["props"] = props
    return ctx


def _play(play, from_start=False):
    if not play or not play.get("path"):
        xbmcgui.Dialog().notification(NAME, "Fichier introuvable sur cette box", xbmcgui.NOTIFICATION_ERROR, 5000)
        return
    li = xbmcgui.ListItem(play["title"], path=play["path"], offscreen=True)
    tag = li.getVideoInfoTag()
    tag.setMediaType(play["type"])
    tag.setTitle(play["title"])
    tag.setFilenameAndPath(play["path"])
    if play.get("dbid"):
        tag.setDbId(int(play["dbid"]))
    if play["type"] == "episode":
        tag.setTvShowTitle(play.get("show") or "")
        if play.get("season") is not None:
            tag.setSeason(int(play["season"]))
        if play.get("episode"):
            tag.setEpisode(int(play["episode"]))
    art = play.get("art") or {}
    li.setArt(dict(art, **({"tvshow.poster": art["poster"]} if "poster" in art else {})))
    if play.get("resume") and not from_start:
        li.setProperty("StartOffset", str(float(play["resume"])))
    xbmc.Player().play(play["path"], li)


def wait_dialogs(seconds=3.0):
    """Wait for the dialogs that are closing (the fiche, Kodi's info screen…).

    Kodi refuses to open a window while a modal dialog is still on screen,
    even during its closing animation ("Activate of window refused because
    there are active modal dialogs"): the list would not open.
    """
    monitor = xbmc.Monitor()
    waited = 0.0
    while waited < seconds and xbmc.getCondVisibility("System.HasActiveModalDialog"):
        if monitor.waitForAbort(0.1):
            return
        waited += 0.1


BROWSE_PROPERTY = "mediatheque.browse"


def open_list(url):
    """Open a list of the add-on now: in the Videos window, opened if needed."""
    if xbmc.getCondVisibility("Window.IsActive(videos)"):
        xbmc.executebuiltin("Container.Update(%s)" % url)
    else:
        xbmc.executebuiltin("ActivateWindow(Videos,\"%s\",return)" % url)


def browse(url):
    """Open a list of the add-on once the dialogs on screen are closed.

    Run from a fiche opened by a click, the add-on is itself behind a modal
    dialog of Kodi that only closes when it ends: the list cannot open from
    here. The add-on's service opens it as soon as nothing is in the way.
    """
    wait_dialogs(0.5)
    if not xbmc.getCondVisibility("System.HasActiveModalDialog"):
        open_list(url)
        return
    xbmcgui.Window(10000).setProperty(BROWSE_PROPERTY, "%d|%s" % (int(time.time()), url))


_browse = browse


def open_fiche(plugin, item_id):
    """Shows the fiche; returns what was done (play, trailer, episodes, person) or None if closed."""
    path = xbmcaddon.Addon(ADDON_ID).getAddonInfo("path")
    seen = 0
    while item_id and seen < 20:
        seen += 1
        xbmc.executebuiltin("ActivateWindow(busydialognocancel)")
        try:
            data = plugin.ha.item(item_id)
            ctx = _build(plugin, data)
        except HAError as err:
            xbmcgui.Dialog().notification(NAME, str(err), xbmcgui.NOTIFICATION_ERROR, 6000)
            return None
        finally:
            xbmc.executebuiltin("Dialog.Close(busydialognocancel)")
        window = FicheWindow("mediatheque-fiche.xml", path, "Default", "1080i", ctx=ctx)
        window.doModal()
        result = window.result
        del window
        if not result:
            return None
        kind, arg = result
        if kind == "fiche":
            item_id = arg
            continue
        if kind == "play":
            _play(ctx["play"], from_start=not arg)
        elif kind == "trailer":
            trailer = data.get("trailer") or {}
            _play({"path": kodilib.file_path(trailer.get("dir"), trailer.get("file"), plugin.share_root),
                   "title": "%s — bande-annonce" % data["title"], "type": "video", "resume": 0,
                   "art": {}}, from_start=True)
        elif kind == "episodes":
            _browse(plugin.base + "?" + urllib.parse.urlencode({"mode": "show", "id": data["id"]}))
        elif kind == "person":
            _browse(plugin.base + "?" + urllib.parse.urlencode(
                {"mode": "items", "person": arg, "sort": "year", "desc": "1"}))
        return kind
    return None
