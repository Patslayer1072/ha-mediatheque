# -*- coding: utf-8 -*-
"""Menus of the « Médiathèque » add-on.

Every listing is a plain plugin:// URL, so it can also be used as a widget
on the home screen of skins that allow it (see README).
"""
import time
import urllib.parse

import xbmc
import xbmcaddon
import xbmcgui
import xbmcplugin
import xbmcvfs

from . import box, homeprops, kodilib
from .haapi import HA, HAError, from_settings

ADDON = xbmcaddon.Addon()
ADDON_ID = ADDON.getAddonInfo("id")
NAME = ADDON.getAddonInfo("name")
ICON = ADDON.getAddonInfo("icon")
FANART = ADDON.getAddonInfo("fanart")

CODECS = {
    "hevc": "hevc", "h.264": "h264", "av1": "av1", "vc-1": "vc1", "mpeg-2": "mpeg2video", "mpeg-4": "mpeg4",
    "xvid": "xvid", "divx": "divx", "vp9": "vp9",
}
AUDIO = {
    "truehd atmos": "truehd", "truehd": "truehd", "dts-hd ma": "dtshd_ma", "dts-hd hra": "dtshd_hra",
    "dts:x": "dtshd_ma", "dts": "dca", "dd+": "eac3", "dd+ atmos": "eac3", "dolby digital": "ac3",
    "ac3": "ac3", "aac": "aac", "flac": "flac", "mp3": "mp3", "opus": "opus", "pcm": "pcm",
}
HDR = {"Dolby Vision": "dolbyvision", "HDR10": "hdr10", "HDR10+": "hdr10", "HDR": "hdr10", "HLG": "hlg"}
# Views of the « Médiathèque » skin (Estuary ids): affiches pour les titres, liste large pour les épisodes.
SKIN_VIEWS = {"movies": 54, "tvshows": 54, "sets": 54, "seasons": 54, "episodes": 55}
KIND_ICON = {"movie": "DefaultMovies.png", "show": "DefaultTVShows.png", "album": "DefaultMusicAlbums.png"}


def setting(key, default=""):
    value = ADDON.getSetting(key)
    return value if value != "" else default


def setting_int(key, default):
    try:
        return int(float(setting(key, default)))
    except ValueError:
        return default


def setting_bool(key, default=True):
    value = ADDON.getSetting(key)
    return default if value == "" else value.lower() == "true"


def notify(message, error=False, ms=5000):
    xbmcgui.Dialog().notification(NAME, message, xbmcgui.NOTIFICATION_ERROR if error else ICON, ms)


class Plugin(object):
    def __init__(self, argv):
        self.base = argv[0]
        self.handle = int(argv[1]) if len(argv) > 1 and argv[1].lstrip("-").isdigit() else -1
        self.params = dict(urllib.parse.parse_qsl((argv[2] if len(argv) > 2 else "").lstrip("?")))
        self.ha = from_settings(ADDON)
        self.cats = box.categories_param()
        self.fiche_first = setting_bool("fiche_first", True)
        self.widget = self.params.get("widget") == "1"
        self.share_root = setting("share_root")
        self._info = None

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def url(self, **params):
        if self.widget and "widget" not in params:
            params["widget"] = "1"
        return self.base + "?" + urllib.parse.urlencode(dict((k, v) for k, v in params.items() if v not in (None, "")))

    def info(self):
        if self._info is None:
            self._info = self.ha.info()
        return self._info

    def categories(self):
        cats = self.info().get("categories") or []
        wanted = box.categories()
        if wanted:
            cats = [c for c in cats if c["id"] in wanted]
        if not setting_bool("show_music", True):
            cats = [c for c in cats if c.get("kind") != "album"]
        return cats

    def folder(self, label, icon="DefaultFolder.png", art=None, plot="", label2=""):
        li = xbmcgui.ListItem(label, label2, offscreen=True)
        li.setArt(dict({"icon": icon, "thumb": icon, "fanart": FANART}, **(art or {})))
        if plot:
            li.getVideoInfoTag().setPlot(plot)
        return li

    def end(self, items, content="", cache=True, sorts=None):
        if self.handle < 0:
            return
        xbmcplugin.addDirectoryItems(self.handle, items, len(items))
        if content:
            xbmcplugin.setContent(self.handle, content)
        for method in sorts or [xbmcplugin.SORT_METHOD_NONE]:
            xbmcplugin.addSortMethod(self.handle, method)
        xbmcplugin.endOfDirectory(self.handle, succeeded=True, cacheToDisc=cache)
        if not self.widget and content in SKIN_VIEWS and xbmc.getSkinDir() == "skin.mediatheque":
            xbmc.executebuiltin("Container.SetViewMode(%d)" % SKIN_VIEWS[content])

    def fail(self, err):
        """Error: a notification (widgets stay quiet), an empty list."""
        xbmc.log("[%s] %s" % (ADDON_ID, err), xbmc.LOGWARNING)
        if not self.widget:
            notify(str(err), error=True, ms=8000)
        if self.handle >= 0:
            xbmcplugin.endOfDirectory(self.handle, succeeded=False)

    # ------------------------------------------------------------------
    # Routing
    # ------------------------------------------------------------------

    def run(self):
        mode = self.params.get("mode", "root")
        action = getattr(self, "do_" + mode, None)
        if action is None:
            return self.fail("Menu inconnu : %s" % mode)
        try:
            action()
        except HAError as err:
            if err.status == 401 and mode == "root" and not self.widget:
                if self.handle >= 0:
                    xbmcplugin.endOfDirectory(self.handle, succeeded=False)
                if xbmcgui.Dialog().yesno(NAME, str(err) + "\n\nAssocier cette box à Home Assistant maintenant ?"):
                    if box.pair():
                        xbmc.executebuiltin("Container.Refresh")
                return
            self.fail(err)

    # ------------------------------------------------------------------
    # Menus
    # ------------------------------------------------------------------

    def do_root(self):
        cats = self.categories()
        entries = [
            ("Continuer", self.url(mode="continue"), "DefaultInProgressShows.png", "Films commencés et prochain épisode des séries en cours."),
            ("Dernières nouveautés", self.url(mode="new"), "DefaultRecentlyAddedMovies.png", "Les derniers ajouts, par catégorie."),
            ("À voir", self.url(mode="watchlists"), "DefaultPlaylist.png", "Les listes « À voir » de chacun."),
            ("Au hasard", self.url(mode="random_dialog"), "DefaultAddonGame.png", "Tirage au sort avec critères : catégorie, genre, acteur, durée, période, note."),
        ]
        items = [(u, self.folder(label, icon, plot=plot), "random_dialog" not in u) for label, u, icon, plot in entries]
        for cat in cats:
            label = "%s  [COLOR grey](%s)[/COLOR]" % (cat["title"], cat["count"])
            items.append((self.url(mode="category", category=cat["id"]),
                          self.folder(label, KIND_ICON.get(cat.get("kind"), "DefaultFolder.png")), True))
        for label, u, icon, plot in (
            ("Rechercher", self.url(mode="search_menu"), "DefaultAddonsSearch.png", "Titre, acteur, réalisateur ou genre."),
            ("Sagas", self.url(mode="collections"), "DefaultSets.png", "Les films d'une même saga, dans l'ordre de sortie."),
            ("Filmographies", self.url(mode="people_menu"), "DefaultActor.png", "Les titres d'un acteur ou d'un réalisateur."),
            ("Réglages de cette box", self.url(mode="box_menu"), "DefaultAddonService.png", "Association à Home Assistant, liste « À voir », catégories affichées."),
        ):
            items.append((u, self.folder(label, icon, plot=plot), True))
        self.end(items, cache=False)

    def do_box_menu(self):
        info = self.info()
        name = setting("box_name") or box.device_name()
        users = info.get("users") or []
        watch_id = setting("watch_user")
        watch = next((u for u in users if u["id"] == watch_id), None) or info.get("user") or {}
        names = dict((u["id"], u["name"]) for u in users)
        cat_names = dict((c["id"], c["title"]) for c in info.get("categories") or [])
        entries = [
            ("Association : %s" % (("« %s »" % name) if setting("box_key") else "jeton longue durée"),
             "Refaire l'association avec Home Assistant (nouveau code).", "pair"),
            ("Rangées « À voir » de l'accueil : %s" % box.home_label("home_watchlists", names),
             "Une rangée par personne, les unes sous les autres. Automatique : toutes les listes non vides.", "home_wl"),
            ("Rangées « Nouveautés » de l'accueil : %s" % box.home_label("home_categories", cat_names),
             "Les catégories qui ont leur rangée de nouveautés sur l'accueil.", "home_cats"),
            ("Phrase de l'accueil : %s" % box.GREET_STYLES[min(3, max(0, setting_int("greet_style", 3)))],
             "Classique, citations, trucs rigolos ou un mélange. Elle change à chaque retour sur l'accueil.", "greet_style"),
            ("Prénom de l'accueil : %s" % ("Famille" if setting("greet_name") == "family" else names.get(setting("greet_name"), "automatique")),
             "Une personne, ou « Famille » pour un accueil sans prénom.", "greet_who"),
            ("Bouton « À voir » de la fiche : %s" % (watch.get("name") or "?"),
             "La liste à laquelle le bouton de la fiche ajoute un titre.", "box_user"),
            ("Catégories affichées : %s" % (setting("categories_label") or "Toutes"),
             "Limiter cette box à certaines catégories (ex. Enfants).", "box_categories"),
            ("Fiche avant la lecture : %s" % ("oui" if self.fiche_first else "non"),
             "Films et séries : ouvrir la fiche Médiathèque au lieu de lancer la lecture.", "toggle_fiche"),
            ("Tester la connexion", "", "test"),
        ]
        items = []
        for label, plot, mode in entries:
            li = self.folder(label, "DefaultAddonService.png", plot=plot)
            items.append((self.url(mode=mode), li, False))
        self.end(items, cache=False)

    def do_pair(self):
        if box.pair(ask_url=not setting("box_key") and not setting("ha_token")):
            xbmc.executebuiltin("Container.Refresh")

    def do_home_wl(self):
        if box.pick_home_watchlists():
            xbmc.executebuiltin("Container.Refresh")

    def do_home_cats(self):
        if box.pick_home_categories():
            xbmc.executebuiltin("Container.Refresh")

    def do_random_dialog(self):
        from . import hasard  # noqa: PLC0415

        hasard.open_dialog(self)

    def do_kodi_settings(self):
        xbmc.executebuiltin("Dialog.Close(all,true)")
        xbmc.sleep(200)
        xbmc.executebuiltin("ActivateWindow(Settings)")

    def do_skin_settings(self):
        xbmc.executebuiltin("Dialog.Close(all,true)")
        xbmc.sleep(200)
        xbmc.executebuiltin("ActivateWindow(SkinSettings)")

    def do_greet_style(self):
        if box.pick_greet_style():
            xbmc.executebuiltin("Container.Refresh")

    def do_greet_who(self):
        if box.pick_greet_name():
            xbmc.executebuiltin("Container.Refresh")

    def do_box_user(self):
        if box.pick_user():
            xbmc.executebuiltin("Container.Refresh")

    def do_box_categories(self):
        if box.pick_categories():
            xbmc.executebuiltin("Container.Refresh")

    def do_toggle_fiche(self):
        ADDON.setSetting("fiche_first", "false" if self.fiche_first else "true")
        xbmc.executebuiltin("Container.Refresh")

    def do_category(self):
        cat = self.params["category"]
        kind = next((c.get("kind") for c in self.categories() if c["id"] == cat), "movie")
        entries = [
            ("Tous les titres", dict(mode="items", category=cat), "DefaultMovieTitle.png"),
            ("Dernières nouveautés", dict(mode="items", category=cat, sort="added", limit=setting_int("new_count", 40), nopage="1"), "DefaultRecentlyAddedMovies.png"),
        ]
        if kind != "album":
            entries += [
                ("Pas encore vus", dict(mode="items", category=cat, unseen="1"), "DefaultMovies.png"),
                ("Les mieux notés", dict(mode="items", category=cat, sort="rating"), "DefaultMovieTitle.png"),
                ("Au hasard", dict(mode="items", category=cat, sort="random", limit=setting_int("random_count", 25),
                                    unseen="1" if setting_bool("random_unseen") else "", nopage="1"), "DefaultAddonGame.png"),
                ("Genres", dict(mode="genres", category=cat), "DefaultGenre.png"),
            ]
        entries.append(("Par année", dict(mode="items", category=cat, sort="year"), "DefaultYear.png"))
        self.end([(self.url(**p), self.folder(label, icon), True) for label, p, icon in entries])

    def do_categories(self):
        items = []
        for cat in self.categories():
            label = "%s  [COLOR grey](%s)[/COLOR]" % (cat["title"], cat["count"])
            items.append((self.url(mode="category", category=cat["id"]),
                          self.folder(label, KIND_ICON.get(cat.get("kind"), "DefaultFolder.png")), True))
        self.end(items, cache=False)

    def do_home_props(self):
        """Refreshes the home screen of the Médiathèque skin (rows, user, errors)."""
        homeprops.update()  # on failure the skin shows the error message itself

    def do_new(self):
        n = setting_int("new_count", 40)
        items = []
        for cat in self.categories():
            items.append((self.url(mode="items", category=cat["id"], sort="added", limit=n, nopage="1"),
                          self.folder("Nouveautés · %s" % cat["title"], "DefaultRecentlyAddedMovies.png"), True))
        self.end(items, cache=False)

    def do_random_menu(self):
        n = setting_int("random_count", 25)
        unseen = "1" if setting_bool("random_unseen") else ""
        items = [(self.url(mode="items", kind="video", sort="random", limit=n, unseen=unseen, nopage="1"),
                  self.folder("Films et séries", "DefaultAddonGame.png"), True)]
        for cat in self.categories():
            if cat.get("kind") == "album":
                continue
            items.append((self.url(mode="items", category=cat["id"], sort="random", limit=n, unseen=unseen, nopage="1"),
                          self.folder(cat["title"], KIND_ICON.get(cat.get("kind"), "DefaultFolder.png")), True))
        self.end(items, cache=False)

    def do_watchlists(self):
        data = self.ha.watchlists()
        items = []
        users = sorted(data["users"], key=lambda u: (u["id"] != data["current"], u["name"].casefold()))
        for user in users:
            label = "%s  [COLOR grey](%s)[/COLOR]" % (user["name"], user["count"])
            items.append((self.url(mode="items", watchlist=user["id"]), self.folder(label, "DefaultUser.png"), True))
        self.end(items, cache=False)

    def do_genres(self):
        cat = self.params.get("category")
        items = []
        for g in self.ha.genres(category=cat, q=self.params.get("q"), categories=self.cats):
            label = "%s  [COLOR grey](%s)[/COLOR]" % (g["name"], g["count"])
            items.append((self.url(mode="items", category=cat, genre=g["name"]), self.folder(label, "DefaultGenre.png"), True))
        self.end(items)

    def do_collections(self):
        items = []
        for col in self.ha.collections(q=self.params.get("q"), categories=self.cats):
            art = dict((k, self.ha.image(v)) for k, v in (col.get("art") or {}).items())
            if "poster" in art:
                art["thumb"] = art["poster"]
            years = col.get("years")
            span = ""
            if years:
                span = str(years[0]) if years[0] == years[1] else "%s–%s" % (years[0], years[1])
            plot = "%s film%s%s · %s non vu%s" % (
                col["count"], "s" if col["count"] > 1 else "", (" · " + span) if span else "",
                col["unseen"], "s" if col["unseen"] > 1 else "")
            li = self.folder("%s  [COLOR grey](%s)[/COLOR]" % (col["name"], col["count"]), "DefaultSets.png", art, plot)
            tag = li.getVideoInfoTag()
            tag.setMediaType("set")
            tag.setTitle(col["name"])
            if years:
                tag.setYear(int(years[0]))
            items.append((self.url(mode="items", collection=col["name"], sort="year", nopage="1", limit=500), li, True))
        self.end(items, content="sets")

    def do_people_menu(self):
        entries = [
            ("Rechercher une personne…", dict(mode="search", field="person"), "DefaultAddonsSearch.png", False),
            ("Réalisateurs", dict(mode="people", role="director", min="2"), "DefaultDirector.png", True),
            ("Acteurs", dict(mode="people", role="actor", min="3"), "DefaultActor.png", True),
        ]
        self.end([(self.url(**p), self.folder(label, icon), is_dir) for label, p, icon, is_dir in entries])

    def do_people(self):
        role = self.params.get("role", "person")
        found = self.ha.people(role=role, q=self.params.get("q"), min=self.params.get("min", "1"), limit=500,
                               categories=self.cats)
        icon = "DefaultDirector.png" if role == "director" else "DefaultActor.png"
        items = []
        for person in found:
            label = "%s  [COLOR grey](%s)[/COLOR]" % (person["name"], person["count"])
            roles = " et ".join({"actor": "acteur", "director": "réalisateur"}[r] for r in person["roles"])
            items.append((self.url(mode="items", person=person["name"], sort="year", desc="1"),
                          self.folder(label, icon, plot=roles), True))
        self.end(items)

    # Search -------------------------------------------------------------

    def do_search_menu(self):
        entries = [
            ("Titre…", "title", "DefaultMovieTitle.png"),
            ("Acteur…", "actor", "DefaultActor.png"),
            ("Réalisateur…", "director", "DefaultDirector.png"),
            ("Genre…", "genre", "DefaultGenre.png"),
            ("Partout…", "all", "DefaultAddonsSearch.png"),
            ("Saga…", "collection", "DefaultSets.png"),
        ]
        # Not folders: Kodi runs them as actions (RunPlugin), so the keyboard and the
        # Container.Update that follows never race with a directory being loaded.
        self.end([(self.url(mode="search", field=f), self.folder(label, icon), False) for label, f, icon in entries])

    def do_search(self):
        field = self.params.get("field", "all")
        headings = {"title": "Titre", "actor": "Acteur", "director": "Réalisateur", "person": "Acteur ou réalisateur",
                    "genre": "Genre", "all": "Rechercher", "collection": "Saga"}
        win = xbmcgui.Window(10000)
        last = win.getProperty("mediatheque.search." + field)
        text = xbmcgui.Dialog().input(headings.get(field, "Rechercher"), last).strip()
        if not text:
            return
        win.setProperty("mediatheque.search." + field, text)
        if field in ("actor", "director", "person"):
            target = self.url(mode="people", role=field, q=text)
        elif field == "genre":
            target = self.url(mode="genres", q=text)
        elif field == "collection":
            target = self.url(mode="collections", q=text)
        else:
            target = self.url(mode="items", q=text, field=field)
        xbmc.executebuiltin("Container.Update(%s)" % target)

    # ------------------------------------------------------------------
    # Titles
    # ------------------------------------------------------------------

    def do_items(self):
        p = self.params
        size = setting_int("page_size", 100)
        limit = int(p.get("limit") or size)
        offset = int(p.get("offset") or 0)
        query = dict(
            category=p.get("category"), section=p.get("section"), kind=p.get("kind"), genre=p.get("genre"),
            collection=p.get("collection"), person=p.get("person"), q=p.get("q"), field=p.get("field"),
            unseen=p.get("unseen"), watchlist=p.get("watchlist"), sort=p.get("sort"), desc=p.get("desc"),
            categories=self.cats,
        )
        if query["watchlist"] == "me" and box.watch_user():
            query["watchlist"] = box.watch_user()
        if not setting_bool("show_music", True) and not query["kind"] and not query["category"]:
            query["kind"] = "video"
        result = self.ha.items(offset=offset, limit=limit, **query)
        entries = result["items"]
        items = self.titles(entries, watchlist=p.get("watchlist"))
        if not self.widget and not p.get("nopage") and offset + len(entries) < result["total"]:
            nxt = dict(p, offset=str(offset + limit))
            page = offset // limit + 2
            pages = (result["total"] + limit - 1) // limit
            items.append((self.url(**nxt), self.folder("Page suivante  [COLOR grey](%s/%s)[/COLOR]" % (page, pages), "DefaultFolderBack.png"), True))
        kinds = set(e["kind"] for e in entries)
        content = "tvshows" if kinds == {"show"} else "albums" if kinds == {"album"} else "movies"
        sorts = [xbmcplugin.SORT_METHOD_NONE, xbmcplugin.SORT_METHOD_TITLE_IGNORE_THE, xbmcplugin.SORT_METHOD_VIDEO_YEAR,
                 xbmcplugin.SORT_METHOD_DATEADDED, xbmcplugin.SORT_METHOD_VIDEO_RATING]
        random_list = p.get("sort") == "random" or p.get("watchlist")
        self.end(items, content=content, cache=not random_list and p.get("sort") != "added", sorts=sorts)

    def do_continue(self):
        entries = self.ha.continue_watching(limit=int(self.params.get("limit") or 50), categories=self.cats)
        movies = [e for e in entries if e["kind"] == "movie"]
        episodes = [(e, e["next_episode"]) for e in entries if e.get("next_episode")]
        found_m = kodilib.find_movies([(m.get("dir"), m.get("file")) for m in movies])
        found_e = kodilib.find_episodes([(ep["dir"], ep.get("file")) for _s, ep in episodes])
        items = []
        for entry in entries:
            if entry["kind"] == "movie":
                items.append(self.movie_item(entry, found_m.get((entry.get("dir"), entry.get("file")))))
            elif entry.get("next_episode"):
                ep = entry["next_episode"]
                li_url, li, folder = self.episode_item(entry, ep, found_e.get((ep["dir"], ep.get("file"))), with_show=True)
                items.append((li_url, li, folder))
        self.end(items, content="movies" if not episodes else "episodes" if not movies else "movies", cache=False)

    def titles(self, entries, watchlist=None):
        movies = [e for e in entries if e["kind"] == "movie"]
        found = kodilib.find_movies([(m.get("dir"), m.get("file")) for m in movies]) if movies else {}
        out = []
        for entry in entries:
            if entry["kind"] == "movie":
                url, li, folder = self.movie_item(entry, found.get((entry.get("dir"), entry.get("file"))), watchlist)
            elif entry["kind"] == "show":
                url, li, folder = self.show_item(entry, watchlist)
            else:
                url, li, folder = self.album_item(entry, watchlist)
            out.append((url, li, folder))
        return out

    # List items ---------------------------------------------------------

    def art(self, entry, extra=None):
        art = dict((k, self.ha.image(v)) for k, v in (entry.get("art") or {}).items())
        if "poster" in art:
            art.setdefault("thumb", art["poster"])
        art.setdefault("icon", KIND_ICON.get(entry.get("kind"), "DefaultVideo.png"))
        if extra:
            art.update(extra)
        return art

    def fill_tag(self, tag, entry, kodi=None):
        tag.setTitle(entry["title"])
        if entry.get("original_title"):
            tag.setOriginalTitle(entry["original_title"])
        if entry.get("sort_title"):
            tag.setSortTitle(entry["sort_title"])
        if entry.get("year"):
            tag.setYear(int(entry["year"]))
        plot = entry.get("plot") or ""
        tag.setPlot(plot)
        if entry.get("tagline"):
            tag.setTagLine(entry["tagline"])
        if entry.get("runtime"):
            tag.setDuration(int(entry["runtime"]) * 60)
        if entry.get("genres"):
            tag.setGenres(entry["genres"])
        if entry.get("rating"):
            tag.setRating(float(entry["rating"]), 0, "default", True)
        if entry.get("mpaa"):
            tag.setMpaa(entry["mpaa"])
        if entry.get("studios"):
            tag.setStudios(entry["studios"])
        if entry.get("directors"):
            tag.setDirectors(entry["directors"])
        if entry.get("collection"):
            tag.setSet(entry["collection"])
        if entry.get("actors"):
            tag.setCast([xbmc.Actor(name, "", i) for i, name in enumerate(entry["actors"])])
        if entry.get("added"):
            tag.setDateAdded(time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(entry["added"])))
        self.fill_status(tag, entry.get("status"), kodi)
        self.fill_streams(tag, entry.get("tech"))

    @staticmethod
    def fill_status(tag, status, kodi):
        """Watched / resume point: from this box's library, else as known to Home Assistant."""
        if kodi:
            tag.setDbId(int(kodi.get("movieid") or kodi.get("episodeid")))
            tag.setPlaycount(int(kodi.get("playcount") or 0))
            resume = kodi.get("resume") or {}
            if resume.get("position"):
                tag.setResumePoint(float(resume["position"]), float(resume.get("total") or 0))
            if kodi.get("lastplayed"):
                tag.setLastPlayed(kodi["lastplayed"])
            return
        if not status:
            return
        if "w" in status:
            tag.setPlaycount(1 if status.get("w") else 0)
            if status.get("p"):
                tag.setResumePoint(float(status["p"]), float(status.get("t") or 0))
            if status.get("l"):
                tag.setLastPlayed(status["l"])

    @staticmethod
    def fill_streams(tag, tech):
        if not tech:
            return
        width = height = 0
        if tech.get("size_px"):
            try:
                width, height = (int(x) for x in tech["size_px"].replace("x", "×").split("×"))
            except ValueError:
                pass
        if not width and tech.get("res"):
            width, height = {"4K": (3840, 2160), "2160p": (3840, 2160), "1080p": (1920, 1080), "720p": (1280, 720),
                             "576p": (720, 576), "480p": (720, 480), "SD": (720, 576)}.get(tech["res"], (0, 0))
        codec = CODECS.get((tech.get("vcodec") or "").lower(), (tech.get("vcodec") or "").lower())
        if width or codec:
            tag.addVideoStream(xbmc.VideoStreamDetail(width=width, height=height, codec=codec,
                                                      stereomode="sbs" if tech.get("3d") else "",
                                                      hdrtype=HDR.get(tech.get("hdr") or "", "")))
        for audio in tech.get("audio") or []:
            channels = {"7.1": 8, "5.1": 6, "2.0": 2, "Stéréo": 2, "Stereo": 2, "Mono": 1, "6.1": 7}.get(audio.get("ch") or "", -1)
            tag.addAudioStream(xbmc.AudioStreamDetail(channels=channels,
                                                      codec=AUDIO.get((audio.get("codec") or "").lower(), (audio.get("codec") or "").lower()),
                                                      language=audio.get("lang") or ""))
        for lang in tech.get("subs") or []:
            tag.addSubtitleStream(xbmc.SubtitleStreamDetail(language=lang))

    def context(self, entry, watchlist=None):
        menu = [("Fiche Médiathèque", "RunPlugin(%s)" % self.url(mode="fiche", id=entry["id"]))]
        if watchlist:
            menu.append(("Retirer de « À voir »", "RunPlugin(%s)" % self.url(mode="wl_set", id=entry["id"], add="0", user=watchlist)))
        else:
            menu.append(("Ajouter à « À voir »…", "RunPlugin(%s)" % self.url(mode="wl_set", id=entry["id"], add="1")))
        if entry.get("collection"):
            menu.append(("Saga : %s" % entry["collection"], "Container.Update(%s)" % self.url(
                mode="items", collection=entry["collection"], sort="year", nopage="1", limit=500)))
        if entry.get("directors") or entry.get("actors"):
            menu.append(("Filmographie…", "RunPlugin(%s)" % self.url(mode="pick_person", id=entry["id"])))
        return menu

    def movie_item(self, entry, kodi, watchlist=None):
        title = entry["title"]
        li = xbmcgui.ListItem(title, offscreen=True)
        tag = li.getVideoInfoTag()
        tag.setMediaType("movie")
        self.fill_tag(tag, entry, kodi)
        li.setArt(self.art(entry))
        li.addContextMenuItems(self.context(entry, watchlist))
        li.setProperty("mediatheque_id", entry["id"])
        path = kodi.get("file") if kodi else kodilib.file_path(entry.get("dir"), entry.get("file"), self.share_root)
        if not path:
            # Should not happen; let the play route explain the problem.
            path = self.url(mode="play", id=entry["id"])
            li.setProperty("IsPlayable", "true")
        else:
            tag.setPath(path)
            tag.setFilenameAndPath(path)
        if self.fiche_first:
            # not a folder, not playable: Kodi runs it as an action (the fiche)
            fiche = self.url(mode="fiche", id=entry["id"])
            li.setPath(fiche)
            li.setProperty("IsPlayable", "false")
            return fiche, li, False
        li.setPath(path)
        return path, li, False

    def show_item(self, entry, watchlist=None):
        li = xbmcgui.ListItem(entry["title"], offscreen=True)
        tag = li.getVideoInfoTag()
        tag.setMediaType("tvshow")
        entry = dict(entry)
        status = entry.pop("status", None)
        self.fill_tag(tag, entry)
        tag.setTvShowTitle(entry["title"])
        if status:
            li.setProperty("TotalEpisodes", str(status.get("total", entry.get("episode_count", 0))))
            li.setProperty("WatchedEpisodes", str(status.get("watched", 0)))
            li.setProperty("UnWatchedEpisodes", str(max(0, status.get("total", 0) - status.get("watched", 0))))
            if status.get("all"):
                tag.setPlaycount(1)
        else:
            li.setProperty("TotalEpisodes", str(entry.get("episode_count", 0)))
            li.setProperty("UnWatchedEpisodes", str(entry.get("episode_count", 0)))
            li.setProperty("WatchedEpisodes", "0")
        li.setProperty("TotalSeasons", str(entry.get("season_count", 0)))
        li.setArt(self.art(entry))
        li.addContextMenuItems(self.context(entry, watchlist))
        li.setProperty("mediatheque_id", entry["id"])
        if self.fiche_first:
            return self.url(mode="fiche", id=entry["id"]), li, False
        return self.url(mode="show", id=entry["id"]), li, True

    def album_item(self, entry, watchlist=None):
        label = "%s – %s" % (entry["artist"], entry["title"]) if entry.get("artist") else entry["title"]
        li = xbmcgui.ListItem(label, offscreen=True)
        tag = li.getMusicInfoTag()
        tag.setMediaType("album")
        tag.setAlbum(entry["title"])
        tag.setTitle(entry["title"])
        if entry.get("artist"):
            tag.setArtist(entry["artist"])
            tag.setAlbumArtist(entry["artist"])
        if entry.get("year"):
            tag.setYear(int(entry["year"]))
        if entry.get("genres"):
            tag.setGenres(entry["genres"])
        li.setArt(self.art(entry))
        li.addContextMenuItems(self.context(entry, watchlist))
        return self.url(mode="album", id=entry["id"]), li, True

    def episode_item(self, show, ep, kodi, with_show=False):
        number = "S%02dE%02d" % (ep.get("season") or 0, ep.get("episode") or 0)
        title = ep.get("title") or number
        label = "%s – %s · %s" % (show["title"], number, title) if with_show else "%s. %s" % (ep.get("episode") or "?", title)
        li = xbmcgui.ListItem(label, offscreen=True)
        tag = li.getVideoInfoTag()
        tag.setMediaType("episode")
        tag.setTitle(title)
        tag.setTvShowTitle(show["title"])
        tag.setSeason(int(ep.get("season") or 0))
        if ep.get("episode"):
            tag.setEpisode(int(ep["episode"]))
        tag.setPlot(ep.get("plot") or "")
        if ep.get("aired"):
            tag.setFirstAired(ep["aired"])
            tag.setPremiered(ep["aired"])
        if ep.get("runtime"):
            tag.setDuration(int(ep["runtime"]) * 60)
        if ep.get("rating"):
            tag.setRating(float(ep["rating"]), 0, "default", True)
        if show.get("genres"):
            tag.setGenres(show["genres"])
        if show.get("actors"):
            tag.setCast([xbmc.Actor(name, "", i) for i, name in enumerate(show["actors"])])
        self.fill_status(tag, ep.get("status"), kodi)
        self.fill_streams(tag, ep.get("tech"))
        show_art = dict((k, self.ha.image(v)) for k, v in (show.get("art") or {}).items())
        art = {"icon": "DefaultTVShows.png"}
        for key in ("poster", "fanart", "clearlogo"):
            if key in show_art:
                art["tvshow." + key] = show_art[key]
        if "fanart" in show_art:
            art["fanart"] = show_art["fanart"]
        if "poster" in show_art:
            art["poster"] = show_art["poster"]
        thumb = self.ha.image((ep.get("art") or {}).get("thumb"))
        art["thumb"] = thumb or show_art.get("fanart") or show_art.get("poster", "")
        li.setArt(art)
        path = kodi.get("file") if kodi else kodilib.file_path(ep.get("dir"), ep.get("file"), self.share_root)
        if path:
            tag.setPath(path)
            tag.setFilenameAndPath(path)
        else:
            path = self.url(mode="play", id=show["id"], episode=ep["id"])
            li.setProperty("IsPlayable", "true")
        li.setPath(path)
        if with_show:
            li.addContextMenuItems([("Aller à la série", "Container.Update(%s)" % self.url(mode="show", id=show["id"]))])
        return path, li, False

    # Series -------------------------------------------------------------

    def do_show(self):
        show = self.ha.item(self.params["id"])
        seasons = show.get("seasons") or []
        if len(seasons) == 1 and setting_bool("skip_single_season", True):
            return self._episodes(show, seasons[0])
        items = []
        show_art = self.art(show)
        for season in seasons:
            eps = season["episodes"]
            seen = sum(1 for e in eps if (e.get("status") or {}).get("w"))
            label = season.get("title") or ("Saison %s" % season["number"])
            li = xbmcgui.ListItem(label, offscreen=True)
            tag = li.getVideoInfoTag()
            tag.setMediaType("season")
            tag.setTvShowTitle(show["title"])
            tag.setSeason(int(season["number"]))
            tag.setTitle(label)
            tag.setPlot(show.get("plot") or "")
            if seen and seen >= len(eps):
                tag.setPlaycount(1)
            li.setProperty("TotalEpisodes", str(len(eps)))
            li.setProperty("WatchedEpisodes", str(seen))
            li.setProperty("UnWatchedEpisodes", str(len(eps) - seen))
            art = dict(show_art)
            for key in ("poster", "fanart", "clearlogo"):
                if key in show_art:
                    art["tvshow." + key] = show_art[key]
            season_poster = self.ha.image((season.get("art") or {}).get("poster"))
            if season_poster:
                art["poster"] = art["thumb"] = season_poster
            li.setArt(art)
            items.append((self.url(mode="season", id=show["id"], season=str(season["number"])), li, True))
        self.end(items, content="seasons", cache=False)

    def do_season(self):
        show = self.ha.item(self.params["id"])
        number = int(self.params["season"])
        season = next((s for s in show.get("seasons") or [] if s["number"] == number), None)
        if season is None:
            return self.fail("Saison introuvable")
        self._episodes(show, season)

    def _episodes(self, show, season):
        eps = season["episodes"]
        found = kodilib.find_episodes([(e["dir"], e.get("file")) for e in eps])
        items = [self.episode_item(show, e, found.get((e["dir"], e.get("file")))) for e in eps]
        self.end(items, content="episodes", cache=False,
                 sorts=[xbmcplugin.SORT_METHOD_EPISODE, xbmcplugin.SORT_METHOD_TITLE, xbmcplugin.SORT_METHOD_VIDEO_RATING])

    # Music --------------------------------------------------------------

    def do_album(self):
        album = self.ha.item(self.params["id"])
        art = self.art(album)
        items = []
        for track in album.get("tracks") or []:
            label = "%s. %s" % (track["number"], track["title"]) if track.get("number") else track["title"]
            li = xbmcgui.ListItem(label, offscreen=True)
            tag = li.getMusicInfoTag()
            tag.setMediaType("song")
            tag.setTitle(track["title"])
            tag.setAlbum(album["title"])
            if album.get("artist"):
                tag.setArtist(album["artist"])
            if track.get("number"):
                tag.setTrack(int(track["number"]))
            if track.get("disc"):
                tag.setDisc(int(track["disc"]))
            li.setArt(art)
            path = kodilib.file_path(track["dir"], track["file"], self.share_root)
            if not path:
                continue
            li.setPath(path)
            items.append((path, li, False))
        self.end(items, content="songs", sorts=[xbmcplugin.SORT_METHOD_TRACKNUM, xbmcplugin.SORT_METHOD_TITLE])

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------

    def do_play(self):
        """Fallback for a title whose file path could not be found."""
        item = self.ha.item(self.params["id"])
        if self.params.get("episode"):
            ep = next((e for s in item.get("seasons") or [] for e in s["episodes"] if e["id"] == self.params["episode"]), None)
            pair = (ep["dir"], ep.get("file")) if ep else (None, None)
            kodi = kodilib.find_episodes([pair]).get(pair) if ep else None
        else:
            pair = (item.get("dir"), item.get("file"))
            kodi = kodilib.find_movies([pair]).get(pair)
        path = (kodi or {}).get("file") or kodilib.file_path(pair[0], pair[1], self.share_root)
        if not path:
            notify("Fichier introuvable dans les sources de cette box : réglez « Chemin du partage dans Kodi ».", error=True)
            xbmcplugin.setResolvedUrl(self.handle, False, xbmcgui.ListItem())
            return
        xbmcplugin.setResolvedUrl(self.handle, True, xbmcgui.ListItem(path=path))

    def do_wl_set(self):
        add = self.params.get("add") == "1"
        user = self.params.get("user")
        if add:
            data = self.ha.watchlists()
            first = box.watch_user() or data["current"]
            users = sorted(data["users"], key=lambda u: (u["id"] != first, u["name"].casefold()))
            if len(users) > 1:
                choice = xbmcgui.Dialog().select("Ajouter à la liste « À voir » de…", [u["name"] for u in users])
                if choice < 0:
                    return
                user = users[choice]["id"]
            elif users:
                user = users[0]["id"]
        self.ha.watchlist_set(self.params["id"], add, user)
        notify("Ajouté à « À voir »" if add else "Retiré de « À voir »", ms=2500)
        if not add:
            xbmc.executebuiltin("Container.Refresh")
        _bump_widgets()

    def do_fiche(self):
        from . import fiche  # noqa: PLC0415

        fiche.open_fiche(self, self.params["id"])

    def do_pick_person(self):
        item = self.ha.item(self.params["id"])
        people = list(dict.fromkeys((item.get("directors") or []) + (item.get("actors") or [])))
        if not people:
            return
        labels = ["%s  [COLOR grey](réalisation)[/COLOR]" % p if p in (item.get("directors") or []) else p for p in people]
        choice = xbmcgui.Dialog().select("Filmographie de…", labels)
        if choice >= 0:
            xbmc.executebuiltin("Container.Update(%s)" % self.url(mode="items", person=people[choice], sort="year", desc="1"))

    def do_cast(self):
        """Directors and actors of an item, for the cast row of Kodi's own info screen.

        Kodi's info screen searches its own library when a name is clicked,
        which finds nothing for the Médiathèque: this list opens the
        person's films in the Médiathèque instead (mode=person).
        """
        item = self.ha.item(self.params["id"])
        directors = item.get("directors") or []
        items = []
        for name in list(dict.fromkeys(directors + (item.get("actors") or []))):
            li = xbmcgui.ListItem(name, "Réalisation" if name in directors else "", offscreen=True)
            li.setArt({"icon": "DefaultActor.png"})
            li.setProperty("IsPlayable", "false")
            items.append((self.url(mode="person", name=name), li, False))
        self.end(items, cache=False)

    def do_person(self):
        """Films of a person (from Kodi's own info screen): closes it and opens the list."""
        name = self.params.get("name")
        if not name and self.params.get("id"):
            item = self.ha.item(self.params["id"])
            people = item.get("directors") if self.params.get("role") == "director" else item.get("actors")
            people = list(dict.fromkeys(people or []))
            if not people:
                return
            choice = 0
            if len(people) > 1:
                choice = xbmcgui.Dialog().select("Filmographie de…", people)
                if choice < 0:
                    return
            name = people[choice]
        if not name:
            return
        url = self.url(mode="items", person=name, sort="year", desc="1")
        xbmc.executebuiltin("Dialog.Close(movieinformation,true)")
        xbmc.sleep(150)
        if xbmc.getCondVisibility("Window.IsActive(videos)"):
            xbmc.executebuiltin("Container.Update(%s)" % url)
        else:
            xbmc.executebuiltin("ActivateWindow(Videos,%s,return)" % url)

    def do_test(self):
        try:
            info = self.ha.info()
        except HAError as err:
            xbmcgui.Dialog().ok(NAME, "Échec : %s" % err)
            return
        cats = ", ".join("%s (%s)" % (c["title"], c["count"]) for c in info.get("categories") or [])
        root = xbmcgui.Window(10000).getProperty("mediatheque.root")
        who = (info.get("box") or {}).get("name")
        xbmcgui.Dialog().ok(
            NAME,
            "Connecté à Home Assistant (Médiathèque %s) %s.\n%s%s" % (
                info.get("version"),
                ("comme box « %s »" % who) if who else "avec le jeton de %s" % (info.get("user") or {}).get("name", "?"),
                cats,
                ("\nPartage NAS vu par Kodi : %s" % root) if root else ""),
        )

    def do_import_token(self):
        path = xbmcgui.Dialog().browse(1, "Fichier contenant le jeton", "files", ".txt")
        if not path:
            return
        f = xbmcvfs.File(path)
        try:
            raw = f.read()
        finally:
            f.close()
        token = "".join(raw.split()) if raw else ""
        if token.count(".") != 2 or len(token) < 100:
            xbmcgui.Dialog().ok(NAME, "Ce fichier ne contient pas un jeton d'accès longue durée valide.")
            return
        ADDON.setSetting("ha_token", token)
        ADDON.setSetting("box_key", "")
        self.ha = HA(setting("ha_url"), token, setting_int("timeout", 20))
        self.do_test()


def _bump_widgets():
    xbmcgui.Window(10000).setProperty("mediatheque.refresh", str(int(time.time())))


def run(argv):
    Plugin(argv).run()
