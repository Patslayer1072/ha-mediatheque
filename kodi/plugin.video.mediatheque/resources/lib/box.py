# -*- coding: utf-8 -*-
"""This box: pairing with Home Assistant, its « À voir » list and its categories."""
import time

import xbmc
import xbmcaddon
import xbmcgui

from . import homeprops
from .haapi import HAError, from_settings

ADDON_ID = "plugin.video.mediatheque"
NAME = "Médiathèque"


def _addon():
    return xbmcaddon.Addon(ADDON_ID)


def categories():
    """Category ids this box shows (empty list = all)."""
    raw = _addon().getSetting("categories")
    return [c for c in raw.split("|") if c] if raw else []


def categories_param():
    cats = categories()
    return "|".join(cats) if cats else None


def watch_user():
    """Home Assistant user whose « À voir » list this box shows (None = the box's default)."""
    return _addon().getSetting("watch_user") or None


def device_name():
    name = xbmc.getInfoLabel("System.FriendlyName") or ""
    return name.strip() or "Kodi"


# ----------------------------------------------------------------------
# Pairing
# ----------------------------------------------------------------------


def pair(ask_url=True):
    """Pairing assistant: shows the code to enter in Home Assistant, waits for approval."""
    addon = _addon()
    dialog = xbmcgui.Dialog()
    if ask_url:
        url = dialog.input("Adresse de Home Assistant", addon.getSetting("ha_url") or "http://192.168.5.50:8123").strip()
        if not url:
            return False
        addon.setSetting("ha_url", url)
    ha = from_settings(addon, timeout=10)
    try:
        start = ha.pair_start(device_name())
    except HAError as err:
        dialog.ok(NAME, "Impossible de joindre Home Assistant :\n%s" % err)
        return False
    code = start["code"]
    pretty = "%s %s" % (code[:3], code[3:])
    progress = xbmcgui.DialogProgress()
    progress.create(
        "Associer « %s » à Home Assistant" % device_name(),
        "Code : [B]%s[/B]\n\nDans Home Assistant : Paramètres → Appareils et services → Médiathèque → "
        "Configurer → « Associer une box Kodi », puis saisissez ce code." % pretty,
    )
    deadline = time.time() + int(start.get("expires_in") or 600)
    monitor = xbmc.Monitor()
    result = None
    try:
        while time.time() < deadline and not monitor.abortRequested():
            if progress.iscanceled():
                return False
            left = deadline - time.time()
            progress.update(int(100 * left / float(start.get("expires_in") or 600)))
            try:
                status = ha.pair_status(start["pair_id"], start["secret"])
            except HAError:
                status = {"status": "pending"}
            if status.get("status") == "approved":
                result = status
                break
            if status.get("status") == "expired":
                break
            if monitor.waitForAbort(2):
                return False
    finally:
        progress.close()
    if result is None:
        dialog.ok(NAME, "Le code a expiré sans être validé. Relancez l'association.")
        return False
    addon.setSetting("box_key", result["key"])
    addon.setSetting("box_name", result.get("name") or device_name())
    addon.setSetting("ha_token", "")  # the box key replaces the old token
    xbmcgui.Dialog().notification(NAME, "Box associée à Home Assistant", xbmcgui.NOTIFICATION_INFO, 4000)
    # choose this box's « À voir » list right away (optional)
    try:
        info = from_settings().info()
        if len(info.get("users") or []) > 1:
            pick_user(info)
        else:
            homeprops.update()
    except HAError as err:
        dialog.ok(NAME, str(err))
    return True


# ----------------------------------------------------------------------
# Box settings
# ----------------------------------------------------------------------


def pick_user(info=None):
    addon = _addon()
    info = info or from_settings().info()
    users = info.get("users") or []
    if not users:
        return False
    current = addon.getSetting("watch_user") or (info.get("user") or {}).get("id")
    labels = [("[B]%s[/B]  (actuelle)" % u["name"]) if u["id"] == current else u["name"] for u in users]
    choice = xbmcgui.Dialog().select("Bouton « À voir » de la fiche : liste de…", labels)
    if choice < 0:
        return False
    addon.setSetting("watch_user", users[choice]["id"])
    addon.setSetting("watch_user_name", users[choice]["name"])
    homeprops.update()
    return True


def pick_greet_name(info=None):
    """Name of the home greeting: a person, « Famille » (no name), or automatic."""
    addon = _addon()
    info = info or from_settings().info()
    users = info.get("users") or []
    entries = [("", "Automatique (la personne du bouton « À voir »)")] + [(u["id"], u["name"]) for u in users] + [("family", "Famille")]
    current = addon.getSetting("greet_name")
    labels = [("[B]%s[/B]  (actuel)" % label) if key == current else label for key, label in entries]
    choice = xbmcgui.Dialog().select("Prénom de l'accueil", labels)
    if choice < 0:
        return False
    addon.setSetting("greet_name", entries[choice][0])
    homeprops.update()
    return True


GREET_STYLES = ["Classique", "Citations", "Rigolo", "Mélange"]


def pick_greet_style():
    addon = _addon()
    try:
        current = int(addon.getSetting("greet_style") or 3)
    except ValueError:
        current = 3
    choice = xbmcgui.Dialog().select("Phrase de l'accueil", GREET_STYLES, preselect=current)
    if choice < 0:
        return False
    addon.setSetting("greet_style", str(choice))
    homeprops.update()
    return True


def pick_categories(info=None):
    addon = _addon()
    info = info or from_settings().info()
    cats = info.get("categories") or []
    if not cats:
        return False
    current = categories()
    preselect = [i for i, c in enumerate(cats) if not current or c["id"] in current]
    labels = ["%s  (%s)" % (c["title"], c.get("count", 0)) for c in cats]
    chosen = xbmcgui.Dialog().multiselect("Catégories affichées sur cette box", labels, preselect=preselect)
    if chosen is None:
        return False
    if not chosen:
        xbmcgui.Dialog().ok(NAME, "Aucune catégorie choisie : toutes restent affichées.")
    ids = [cats[i]["id"] for i in chosen] if chosen and len(chosen) < len(cats) else []
    addon.setSetting("categories", "|".join(ids))
    addon.setSetting("categories_label", ", ".join(c["title"] for c in cats if c["id"] in ids) if ids else "Toutes")
    homeprops.update()
    return True


def _auto_or_choose(heading, auto_label, entries, setting):
    """« Automatic » or a hand-picked subset of entries [(id, label)], saved as « a|b »."""
    addon = _addon()
    current = [c for c in (addon.getSetting(setting) or "").split("|") if c]
    first = xbmcgui.Dialog().select(heading, [auto_label, "Choisir…"], preselect=1 if current else 0)
    if first < 0:
        return False
    if first == 0:
        addon.setSetting(setting, "")
        homeprops.update()
        return True
    preselect = [i for i, (eid, _l) in enumerate(entries) if eid in current] if current else list(range(len(entries)))
    if current == ["-"]:
        preselect = []
    chosen = xbmcgui.Dialog().multiselect(heading, [label for _i, label in entries], preselect=preselect)
    if chosen is None:
        return False
    addon.setSetting(setting, "|".join(entries[i][0] for i in chosen) or "-")  # « - » = none
    if not chosen:
        xbmcgui.Dialog().notification(NAME, "Aucune rangée choisie : la rangée est masquée.", xbmcgui.NOTIFICATION_INFO, 3000)
    homeprops.update()
    return True


def pick_home_watchlists():
    lists = from_settings().watchlists().get("users") or []
    entries = [(u["id"], "%s  (%s)" % (u["name"], u.get("count", 0))) for u in lists]
    return _auto_or_choose("Rangées « À voir » de l'accueil", "Toutes les listes non vides (automatique)",
                           entries, "home_watchlists")


def pick_home_categories(info=None):
    info = info or from_settings().info()
    wanted = categories()
    cats = [c for c in info.get("categories") or []
            if c.get("kind") != "album" and c.get("count") and (not wanted or c["id"] in wanted)]
    entries = [(c["id"], "%s  (%s)" % (c["title"], c["count"])) for c in cats]
    return _auto_or_choose("Rangées « Nouveautés » de l'accueil", "Toutes les catégories (automatique)",
                           entries, "home_categories")


def home_label(setting, names):
    """« Automatique » or the chosen names, for the box menu."""
    ids = [c for c in (_addon().getSetting(setting) or "").split("|") if c]
    if not ids:
        return "automatique"
    if ids == ["-"]:
        return "aucune"
    return ", ".join(names.get(i, "?") for i in ids)
