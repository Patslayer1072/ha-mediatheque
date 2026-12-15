# -*- coding: utf-8 -*-
"""« Up Next » (service.upnext) for Médiathèque episodes.

Episodes known to Kodi's library are handled by Up Next on its own. For the
others (not scraped yet), the service tells Up Next which episode comes next,
with the signal documented by Up Next (JSONRPC.NotifyAll « upnext_data »).
"""
import base64
import json

import xbmc
import xbmcaddon

from . import kodilib
from .haapi import HAError, from_settings

SENDER = "plugin.video.mediatheque"


def _log(msg):
    xbmc.log("[%s] Up Next: %s" % (SENDER, msg), xbmc.LOGINFO)


def _episode_info(ha, show, ep, kodi=None):
    show_art = dict((k, ha.image(v)) for k, v in (show.get("art") or {}).items())
    thumb = ha.image((ep.get("art") or {}).get("thumb")) or show_art.get("fanart", "")
    status = ep.get("status") or {}
    return {
        "episodeid": int((kodi or {}).get("episodeid") or -1),
        "tvshowid": -1,
        "title": ep.get("title") or "",
        "art": {
            "thumb": thumb,
            "tvshow.clearart": "",
            "tvshow.clearlogo": show_art.get("clearlogo", ""),
            "tvshow.fanart": show_art.get("fanart", ""),
            "tvshow.landscape": show_art.get("fanart", ""),
            "tvshow.poster": show_art.get("poster", ""),
        },
        "season": int(ep.get("season") or 0),
        "episode": int(ep.get("episode") or 0),
        "showtitle": show.get("title") or "",
        "plot": ep.get("plot") or "",
        "playcount": int((kodi or {}).get("playcount") or (1 if status.get("w") else 0)),
        "rating": float(ep.get("rating") or 0),
        "firstaired": ep.get("aired") or "",
        "runtime": int(ep.get("runtime") or 0) * 60,
    }


def signal(next_info):
    data = [base64.b64encode(json.dumps(next_info).encode("utf-8")).decode("ascii")]
    kodilib.rpc("JSONRPC.NotifyAll", sender=SENDER + ".SIGNAL", message="upnext_data", data=data)


def on_av_started(player):
    if not xbmc.getCondVisibility("System.HasAddon(service.upnext)"):
        return
    item = (kodilib.rpc("Player.GetItem", playerid=1, properties=["file"]) or {}).get("item") or {}
    if item.get("type") == "episode" and int(item.get("id") or -1) > 0:
        return  # a library episode: Up Next finds the next one itself
    try:
        path = player.getPlayingFile()
    except RuntimeError:
        return
    if not path or path.startswith(("plugin://", "pvr://", "http://", "https://")):
        return
    ha = from_settings(timeout=8)
    if not ha.configured:
        return
    try:
        data = ha.next_episode(path)
    except HAError as err:
        if err.status != 404:
            _log(str(err))
        return
    nxt = data.get("next")
    if not nxt:
        return
    pair = (nxt["dir"], nxt.get("file"))
    kodi = kodilib.find_episodes([pair]).get(pair)
    share_root = xbmcaddon.Addon(SENDER).getSetting("share_root")
    url = (kodi or {}).get("file") or kodilib.file_path(pair[0], pair[1], share_root)
    if not url:
        _log("next episode file not found on this box")
        return
    show = data["show"]
    signal({
        "current_episode": _episode_info(ha, show, data["current"]),
        "next_episode": _episode_info(ha, show, nxt, kodi),
        "play_url": url,
    })
    _log("next episode sent: %s S%02dE%02d" % (show.get("title"), nxt.get("season") or 0, nxt.get("episode") or 0))
