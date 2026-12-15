# -*- coding: utf-8 -*-
"""« Au hasard » with criteria, like the Home Assistant panel.

Category, genre, actor or director, duration, period, minimum rating and
« not watched yet »; the number of possible titles; « Tirer au sort » then
« Un autre » (no title twice until all were drawn); the pick opens its fiche.
The criteria are remembered on the box.
"""
import json

import xbmc
import xbmcaddon
import xbmcgui

from . import box
from .haapi import HAError

ADDON_ID = "plugin.video.mediatheque"
NAME = "Médiathèque"
ACTION_CLOSE = (9, 10, 92)

DURATIONS = [
    ("Moins de 45 min", 0, 45),
    ("45 min – 1 h 30", 45, 90),
    ("1 h 30 – 2 h", 90, 120),
    ("2 h – 2 h 30", 120, 150),
    ("Plus de 2 h 30", 150, None),
]
PERIODS = [
    ("Depuis 2020", 2020, None),
    ("Années 2010", 2010, 2020),
    ("Années 2000", 2000, 2010),
    ("Années 90", 1990, 2000),
    ("Années 80", 1980, 1990),
    ("Avant 1980", None, 1980),
]
RATINGS = [("6 et plus", 6), ("7 et plus", 7), ("8 et plus", 8)]
ANY = "Peu importe"

DEFAULT = {"cat": None, "genre": None, "person": None, "duration": None, "period": None,
           "rating": None, "unseen": True}


def _load():
    raw = xbmcaddon.Addon(ADDON_ID).getSetting("random_criteria")
    crit = dict(DEFAULT)
    try:
        crit.update(json.loads(raw) if raw else {})
    except ValueError:
        pass
    crit["person"] = None  # like the panel: the person is not remembered
    return crit


def _save(crit):
    keep = dict((k, v) for k, v in crit.items() if k in DEFAULT and k != "person")
    xbmcaddon.Addon(ADDON_ID).setSetting("random_criteria", json.dumps(keep))


def _minutes(m):
    m = int(m or 0)
    h, m = divmod(m, 60)
    return "%d h %02d" % (h, m) if h else "%d min" % m


def params(crit):
    """API query of the criteria."""
    p = {"categories": box.categories_param()}
    if crit.get("cat"):
        p["category"] = crit["cat"]
    else:
        p["kind"] = "video"
    if crit.get("genre"):
        p["genre"] = crit["genre"]
    if crit.get("person"):
        p["person"] = crit["person"]
    if crit.get("unseen"):
        p["unseen"] = "1"
    if crit.get("duration") is not None:
        _l, lo, hi = DURATIONS[crit["duration"]]
        p["runtime_min"], p["runtime_max"] = lo, hi
    if crit.get("period") is not None:
        _l, lo, hi = PERIODS[crit["period"]]
        p["year_min"], p["year_max"] = lo, hi
    if crit.get("rating") is not None:
        p["rating_min"] = RATINGS[crit["rating"]][1]
    return p


class HasardWindow(xbmcgui.WindowXMLDialog):
    def __init__(self, *args, **kwargs):  # noqa: ARG002 - Kodi builds the window from args
        self.ctx = kwargs["ctx"]
        self.result = None

    # -- display ---------------------------------------------------------

    def onInit(self):  # noqa: N802
        self._labels()
        self._count()
        if self.ctx.get("pick"):
            self._show(self.ctx["pick"])
        self.setFocusId(21)

    def _cat_title(self):
        cat = self.ctx["crit"].get("cat")
        return next((c["title"] for c in self.ctx["cats"] if c["id"] == cat), "Films et séries")

    def _labels(self):
        crit = self.ctx["crit"]
        values = {
            11: ("Catégorie", self._cat_title()),
            12: ("Genre", crit.get("genre") or "Tous les genres"),
            13: ("Avec", crit.get("person") or "Acteur ou réalisateur"),
            14: ("Durée", DURATIONS[crit["duration"]][0] if crit.get("duration") is not None else ANY),
            15: ("Période", PERIODS[crit["period"]][0] if crit.get("period") is not None else ANY),
            16: ("Note", RATINGS[crit["rating"]][0] if crit.get("rating") is not None else ANY),
            17: ("Seulement ce qui n'a pas encore été vu", "Oui" if crit.get("unseen") else "Non"),
        }
        for cid, (label, value) in values.items():
            self.getControl(cid).setLabel(label=label, label2=value)

    def _count(self):
        try:
            total = self.ctx["ha"].items(limit=1, **params(self.ctx["crit"]))["total"]
        except HAError as err:
            self.setProperty("count", str(err))
            return
        self.ctx["total"] = total
        if total:
            self.setProperty("count", "%d titre%s possible%s" % (total, "s" if total > 1 else "", "s" if total > 1 else ""))
        else:
            self.setProperty("count", "Aucun titre ne correspond à ces critères.")
        self.setProperty("can_draw", "1" if total else "")

    def _show(self, pick):
        ha = self.ctx["ha"]
        art = pick.get("art") or {}
        info = [str(pick["year"]) if pick.get("year") else ""]
        if pick["kind"] == "show":
            n = pick.get("season_count") or 0
            info.append("%d saison%s" % (n, "s" if n > 1 else ""))
        elif pick.get("runtime"):
            info.append(_minutes(pick["runtime"]))
        if pick.get("rating"):
            info.append("%.1f / 10" % float(pick["rating"]))
        people = (pick.get("directors") or [])[:1] + (pick.get("actors") or [])[:3]
        self.setProperty("pick_title", pick["title"])
        self.setProperty("pick_info", "   ·   ".join(x for x in info if x))
        self.setProperty("pick_genres", ", ".join((pick.get("genres") or [])[:4]))
        self.setProperty("pick_people", ", ".join(people))
        self.setProperty("pick_plot", pick.get("plot") or "")
        self.setProperty("pick_poster", ha.image(art.get("poster")))
        self.setProperty("pick_fanart", ha.image(art.get("fanart")))
        self.setProperty("has_pick", "1")
        self.getControl(21).setLabel("Un autre")

    # -- actions ---------------------------------------------------------

    def _changed(self):
        self.ctx["recent"] = []
        _save(self.ctx["crit"])
        self._labels()
        self._count()

    def _choose(self, heading, labels, current):
        return xbmcgui.Dialog().select(heading, labels, preselect=current if current is not None else -1)

    def onClick(self, control_id):  # noqa: N802
        crit, ha = self.ctx["crit"], self.ctx["ha"]
        if control_id == 11:
            cats = self.ctx["cats"]
            labels = ["Films et séries"] + [c["title"] for c in cats]
            cur = next((i + 1 for i, c in enumerate(cats) if c["id"] == crit.get("cat")), 0)
            choice = self._choose("Catégorie", labels, cur)
            if choice >= 0:
                crit["cat"] = cats[choice - 1]["id"] if choice else None
                crit["genre"] = None
                self._changed()
        elif control_id == 12:
            try:
                genres = ha.genres(category=crit.get("cat"), categories=box.categories_param())
            except HAError as err:
                xbmcgui.Dialog().notification(NAME, str(err), xbmcgui.NOTIFICATION_ERROR, 4000)
                return
            labels = ["Tous les genres"] + ["%s  (%s)" % (g["name"], g["count"]) for g in genres]
            cur = next((i + 1 for i, g in enumerate(genres) if g["name"] == crit.get("genre")), 0)
            choice = self._choose("Genre", labels, cur)
            if choice >= 0:
                crit["genre"] = genres[choice - 1]["name"] if choice else None
                self._changed()
        elif control_id == 13:
            if crit.get("person") and xbmcgui.Dialog().yesno(
                    NAME, "Avec : %s" % crit["person"], nolabel="Changer", yeslabel="Retirer"):
                crit["person"] = None
                self._changed()
                return
            text = xbmcgui.Dialog().input("Acteur ou réalisateur").strip()
            if not text:
                return
            try:
                found = ha.people(q=text, role="person", limit=40, categories=box.categories_param())
            except HAError as err:
                xbmcgui.Dialog().notification(NAME, str(err), xbmcgui.NOTIFICATION_ERROR, 4000)
                return
            if not found:
                xbmcgui.Dialog().notification(NAME, "Personne ne correspond à « %s »" % text, xbmcgui.NOTIFICATION_INFO, 3000)
                return
            choice = 0 if len(found) == 1 else self._choose(
                "Avec", ["%s  (%s)" % (p["name"], p["count"]) for p in found], None)
            if choice >= 0:
                crit["person"] = found[choice]["name"]
                self._changed()
        elif control_id in (14, 15, 16):
            key, items, heading = {14: ("duration", DURATIONS, "Durée"), 15: ("period", PERIODS, "Période"),
                                   16: ("rating", RATINGS, "Note")}[control_id]
            labels = [ANY] + [x[0] for x in items]
            cur = crit[key] + 1 if crit.get(key) is not None else 0
            choice = self._choose(heading, labels, cur)
            if choice >= 0:
                crit[key] = choice - 1 if choice else None
                self._changed()
        elif control_id == 17:
            crit["unseen"] = not crit.get("unseen")
            self._changed()
        elif control_id == 21:
            self._draw()
        elif control_id == 22 and self.ctx.get("pick"):
            self.result = ("fiche", self.ctx["pick"]["id"])
            self.close()
        elif control_id == 23:
            self.close()

    def _draw(self):
        ctx = self.ctx
        if not ctx.get("total"):
            return
        try:
            res = ctx["ha"].items(sort="random", limit=1, exclude="|".join(ctx["recent"][-200:]) or None,
                                  **params(ctx["crit"]))
        except HAError as err:
            xbmcgui.Dialog().notification(NAME, str(err), xbmcgui.NOTIFICATION_ERROR, 4000)
            return
        if not res["items"]:
            return
        pick = res["items"][0]
        if pick["id"] in ctx["recent"]:  # every title was drawn: start again
            ctx["recent"] = []
        ctx["recent"].append(pick["id"])
        ctx["pick"] = pick
        self._show(pick)
        self.setFocusId(22)

    def onAction(self, action):  # noqa: N802
        if action.getId() in ACTION_CLOSE:
            self.close()


def open_dialog(plugin):
    from . import fiche  # noqa: PLC0415

    path = xbmcaddon.Addon(ADDON_ID).getAddonInfo("path")
    try:
        info = plugin.info()
    except HAError as err:
        xbmcgui.Dialog().notification(NAME, str(err), xbmcgui.NOTIFICATION_ERROR, 6000)
        return
    wanted = box.categories()
    cats = [c for c in info.get("categories") or []
            if c.get("kind") != "album" and c.get("count") and (not wanted or c["id"] in wanted)]
    crit = _load()
    if crit.get("cat") and crit["cat"] not in [c["id"] for c in cats]:
        crit["cat"] = None
    ctx = {"ha": plugin.ha, "crit": crit, "cats": cats, "recent": [], "pick": None}
    while True:
        window = HasardWindow("mediatheque-hasard.xml", path, "Default", "1080i", ctx=ctx)
        window.doModal()
        result = window.result
        del window
        if not result:
            return
        # the fiche of the pick; closing it comes back to the draw
        if fiche.open_fiche(plugin, result[1]):
            return
        xbmc.sleep(100)
