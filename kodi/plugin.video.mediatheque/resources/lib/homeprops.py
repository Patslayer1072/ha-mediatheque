# -*- coding: utf-8 -*-
"""Window(Home) properties used by the « Médiathèque » skin.

    mediatheque.ok          "1" when Home Assistant answered
    mediatheque.error       message to show on the home screen, else empty
    mediatheque.unpaired    "1" when the box must be paired first
    mediatheque.user        name of the « À voir » list shown by this box
    mediatheque.summary     "Films 1 234  ·  Séries 210  ·  …"
    mediatheque.cat.N.title / .q   video categories of this box (N = 1..6) for
                            the « Nouveautés · <catégorie> » rows; .q is the
                            URL-encoded query (category=…)
    mediatheque.wl.N.id / .name   « À voir » rows of the home screen (N = 1..8): the lists
                            chosen for this box, or every list that is not empty
    mediatheque.catsq       "&categories=a|b" when the box shows only some categories
    mediatheque.refresh     changes when the rows should reload
    mediatheque.greet.title / .line / .author   greeting of the home screen (see greetings.py)
"""
import time
import urllib.parse

import xbmcaddon
import xbmcgui

from . import greetings
from .haapi import HAError, from_settings

MAX_CATS = 8
MAX_LISTS = 8


_CTX = {"name": "", "films": 0, "series": 0, "lists": []}


def greet(win=None):
    """New phrase for the home screen (style and name of this box)."""
    win = win or xbmcgui.Window(10000)
    addon = xbmcaddon.Addon("plugin.video.mediatheque")
    try:
        style = int(addon.getSetting("greet_style") or greetings.MIX)
    except ValueError:
        style = greetings.MIX
    title, line, author = greetings.pick(style, _CTX["name"], _CTX, avoid=win.getProperty("mediatheque.greet.line") or None)
    win.setProperty("mediatheque.greet.title", title)
    win.setProperty("mediatheque.greet.line", line)
    win.setProperty("mediatheque.greet.author", author)


def greet_name(addon, info, watch):
    """Name in the greeting: chosen person, « Famille » (no name) or the « À voir » person."""
    choice = addon.getSetting("greet_name")
    if choice == "family":
        return ""
    users = info.get("users") or []
    chosen = next((u for u in users if u["id"] == choice), None)
    return (chosen or watch or {}).get("name") or ""


def _fmt(n):
    return "{:,}".format(int(n)).replace(",", " ")


def update():
    addon = xbmcaddon.Addon("plugin.video.mediatheque")
    win = xbmcgui.Window(10000)
    ha = from_settings(addon, timeout=15)
    try:
        info = ha.info()
    except HAError as err:
        win.setProperty("mediatheque.error", str(err))
        if err.status == 401 or not ha.configured:
            win.setProperty("mediatheque.unpaired", "1")
        else:
            win.clearProperty("mediatheque.unpaired")
        win.clearProperty("mediatheque.ok")
        win.setProperty("mediatheque.refresh", str(int(time.time())))
        return False
    win.clearProperty("mediatheque.error")
    win.clearProperty("mediatheque.unpaired")
    win.setProperty("mediatheque.ok", "1")
    wanted = [c for c in (addon.getSetting("categories") or "").split("|") if c]
    win.setProperty("mediatheque.catsq", ("&" + urllib.parse.urlencode({"categories": "|".join(wanted)})) if wanted else "")
    users = info.get("users") or []
    watch_id = addon.getSetting("watch_user")
    watch = next((u for u in users if u["id"] == watch_id), None) or info.get("user") or {}
    win.setProperty("mediatheque.user", watch.get("name") or "")
    _CTX["name"] = greet_name(addon, info, watch)
    cats = [c for c in info.get("categories") or [] if not wanted or c["id"] in wanted]
    win.setProperty("mediatheque.summary", "  ·  ".join(
        "%s %s" % (c["title"], _fmt(c.get("count", 0))) for c in cats if c.get("count")))
    video = [c for c in cats if c.get("kind") != "album" and c.get("count")]
    home_cats = [c for c in (addon.getSetting("home_categories") or "").split("|") if c]
    if home_cats:
        video = [c for c in video if c["id"] in home_cats]
    for n in range(1, MAX_CATS + 1):
        if n <= len(video):
            cat = video[n - 1]
            win.setProperty("mediatheque.cat.%d.title" % n, cat["title"])
            win.setProperty("mediatheque.cat.%d.q" % n, urllib.parse.urlencode({"category": cat["id"]}))
        else:
            win.clearProperty("mediatheque.cat.%d.title" % n)
            win.clearProperty("mediatheque.cat.%d.q" % n)
    by_title = dict((c["title"], c.get("count") or 0) for c in info.get("categories") or [])
    _CTX["films"] = by_title.get("Films", 0)
    _CTX["series"] = by_title.get("Séries", 0)
    # « À voir » rows: chosen lists, or all those that are not empty
    try:
        lists = ha.watchlists().get("users") or []
    except HAError:
        lists = []
    chosen = [u for u in (addon.getSetting("home_watchlists") or "").split("|") if u]
    rows = [u for u in lists if u.get("count") and (not chosen or u["id"] in chosen)]
    _CTX["lists"] = [(u["name"], u.get("count") or 0) for u in lists]
    greet(win)
    if chosen:
        rows.sort(key=lambda u: chosen.index(u["id"]))
    for n in range(1, MAX_LISTS + 1):
        if n <= len(rows):
            win.setProperty("mediatheque.wl.%d.id" % n, rows[n - 1]["id"])
            win.setProperty("mediatheque.wl.%d.name" % n, rows[n - 1]["name"])
        else:
            win.clearProperty("mediatheque.wl.%d.id" % n)
            win.clearProperty("mediatheque.wl.%d.name" % n)
    # rows that just got a path were hidden (empty) and Kodi does not load hidden lists:
    # show every row for a few seconds so that they load (the service clears it)
    signature = "|".join(win.getProperty("mediatheque.%s.%d.%s" % (k, n, f))
                         for k, f, top in (("wl", "id", MAX_LISTS), ("cat", "q", MAX_CATS)) for n in range(1, top + 1))
    if signature != win.getProperty("mediatheque.rowsig"):
        win.setProperty("mediatheque.rowsig", signature)
        win.setProperty("mediatheque.warm", str(int(time.time())))
    win.setProperty("mediatheque.refresh", str(int(time.time())))
    return True
