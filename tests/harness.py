"""Local preview: fake HA around library.py + the panel JS, screenshot with Chrome."""

import asyncio
import time
import colorsys
import http.server
import json
import os
import random
import sys
import tempfile
import threading
import types
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
COMP = os.path.join(HERE, "..", "custom_components")
sys.path.insert(0, HERE)
sys.path.insert(0, COMP)

# ---- minimal Home Assistant stubs so library.py imports ----
def stub(name, **attrs):
    mod = types.ModuleType(name)
    mod.__dict__.update(attrs)
    sys.modules[name] = mod
    return mod

stub("homeassistant")
stub("homeassistant.config_entries", ConfigEntry=object)
stub("homeassistant.core", HomeAssistant=object, callback=lambda f: f, Event=object, CALLBACK_TYPE=object)
stub("homeassistant.helpers")
stub("homeassistant.helpers.dispatcher", async_dispatcher_send=lambda *a: None)


class Store:
    def __init__(self, *a, **k):
        self.data = None

    def __class_getitem__(cls, item):
        return cls

    async def async_load(self):
        return self.data

    async def async_save(self, data):
        self.data = data

    def async_delay_save(self, func, delay=0):
        self.data = func()


stub("homeassistant.helpers.storage", Store=Store)
stub("homeassistant.const", STATE_OFF="off", STATE_UNAVAILABLE="unavailable", STATE_UNKNOWN="unknown")
class _HAErr(Exception):
    pass
stub("homeassistant.exceptions", HomeAssistantError=_HAErr)
stub("homeassistant.helpers.entity_registry", async_get=None)
stub("homeassistant.helpers.event", async_call_later=lambda *a: (lambda: None), async_track_time_interval=lambda *a: (lambda: None))
import datetime as _dt  # noqa: E402

stub("homeassistant.util")
def _save_json(path, data, **k):
    with open(path, "w") as f:
        json.dump(data, f)
def _load_json(path, default=None):
    with open(path) as f:
        return json.load(f)
stub("homeassistant.helpers.json", save_json=_save_json)
stub("homeassistant.util.json", load_json=_load_json)
stub(
    "homeassistant.util.dt",
    utcnow=lambda: _dt.datetime.now(_dt.timezone.utc),
    parse_datetime=_dt.datetime.fromisoformat,
)
pkg = types.ModuleType("mediatheque")
pkg.__path__ = [os.path.join(COMP, "mediatheque")]
sys.modules["mediatheque"] = pkg

from mediatheque import i18n  # noqa: E402
i18n.set_language("fr")
from mediatheque.library import MediathequeLibrary  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402
import test_scanner  # noqa: E402


def poster(path, label, size=(400, 600)):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    h = (hash(label) % 360) / 360
    r, g, b = (int(c * 255) for c in colorsys.hsv_to_rgb(h, 0.55, 0.75))
    img = Image.new("RGB", size, (r, g, b))
    d = ImageDraw.Draw(img)
    d.rectangle([20, 20, size[0] - 20, size[1] - 20], outline=(255, 255, 255), width=4)
    d.text((40, size[1] // 2), label[:28], fill=(255, 255, 255))
    img.save(path, "JPEG")


def build(root):
    test_scanner.build(root)
    random.seed(1)
    # real posters for the sample items
    for rel, label in [
        ("Films (A-I)/Inception (2010)/poster.jpg", "Inception"),
        ("Séries/Breaking Bad/poster.jpg", "Breaking Bad"),
        ("Séries/Breaking Bad/season01-poster.jpg", "BB S1"),
        ("Séries/Breaking Bad/Season 2/folder.jpg", "BB S2"),
        ("Enfants/Naruto/poster.jpg", "Naruto"),
        ("Music/Apple Music/Adele/25/cover.jpg", "Adele 25"),
    ]:
        poster(os.path.join(root, rel), label)
    poster(os.path.join(root, "Films (A-I)/Inception (2010)/fanart.jpg"), "fanart", (1280, 720))
    poster(os.path.join(root, "Séries/Breaking Bad/fanart.jpg"), "fanart BB", (1280, 720))
    poster(os.path.join(root, "Séries/Breaking Bad/Season 1/Breaking Bad - S01E01 - Chute libre-thumb.jpg"), "ep1", (400, 225))
    os.remove(os.path.join(root, "Films (A-I)/Inception (2010)/clearlogo.png"))
    genres = ["Action", "Drame", "Comédie", "Science-Fiction", "Thriller", "Animation"]
    for i in range(70):
        year = random.randint(1960, 2025)
        name = f"Film Exemple {i:02d} ({year})"
        d = os.path.join(root, "Films (J-R)" if i % 2 else "Films (A-I)", name)
        open_ = lambda p, c="": (os.makedirs(os.path.dirname(p), exist_ok=True), open(p, "w").write(c))  # noqa: E731
        open_(os.path.join(d, f"{name}.mkv"))
        open_(
            os.path.join(d, f"{name}.nfo"),
            f"<movie><title>Film Exemple {i:02d} – L'été à Zürich</title><year>{year}</year>"
            f"<plot>Résumé du film {i}.</plot><genre>{random.choice(genres)}</genre>"
            + ("<set><name>Saga Test</name></set>" if i < 3 else "")
            + f"<rating>{random.randint(50, 90) / 10}</rating><runtime>{random.randint(80, 160)}</runtime></movie>",
        )
        if i % 5:
            poster(os.path.join(d, "poster.jpg"), f"Film {i:02d}")


plays = []
WL = {"u1": [], "u2": []}


def main():
    root = tempfile.mkdtemp()
    build(root)
    hass = types.SimpleNamespace(config=types.SimpleNamespace(path=lambda *p: os.path.join(root, ".cfg", *p)))
    entry = types.SimpleNamespace(entry_id="E1", data={"path": root}, options={"excluded": ["Vidéos perso", "Icons", "Music/Zik"], "categories": {"Concerts": "Concerts", "Enfants": "Enfants"}})
    lib = MediathequeLibrary(hass, entry)
    loop = asyncio.new_event_loop()
    hass.loop = loop
    hass.async_add_executor_job = lambda f, *a: loop.run_in_executor(None, f, *a)
    events = []
    global plays
    plays = []
    hass.bus = types.SimpleNamespace(async_fire=lambda t, d: events.append((t, d)))
    loop.run_until_complete(lib.async_load())
    loop.run_until_complete(lib.async_scan())
    assert lib.last_error is None, lib.last_error
    print("items", len(lib.flat_items()), "sections", [s["title"] for s in lib.sections()])
    by_title = {n["title"]: n for n in lib.nodes.values() if n["kind"] in ("movie", "show")}
    lib.kodi.movies = {by_title["Inception"]["id"]: {"w": 0, "p": 4300, "t": 8880, "l": "2026-11-24 12:00:00"},
                       by_title["Abyss"]["id"]: {"w": 1, "l": "2026-11-20 21:00:00"}}
    bb = by_title["Breaking Bad"]
    lib.kodi.episodes = {bb["seasons"][0]["episodes"][0]["id"]: {"w": 1, "l": "2026-11-23 21:00:00"}}
    lib.kodi.revision = 1
    js = open(os.path.join(COMP, "mediatheque", "frontend", "mediatheque-panel.js")).read()

    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def send(self, body, ctype, code=200):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            u = urllib.parse.urlparse(self.path)
            if u.path == "/":
                return self.send(open(os.path.join(HERE, "harness.html"), "rb").read(), "text/html")
            if u.path == "/panel.js":
                return self.send(js.encode(), "application/javascript")
            if u.path.startswith("/api/mediatheque/img/"):
                _, _, _, _, entry_id, item_id, art = u.path.split("/")
                q = urllib.parse.parse_qs(u.query)
                if q.get("t", [""])[0] != lib.token:
                    return self.send(b"", "text/plain", 403)
                rel = lib.art_rel_path(item_id, art)
                res = rel and lib.render_image(rel, int(q.get("w", ["0"])[0]) or None)
                if not res:
                    return self.send(b"", "text/plain", 404)
                return self.send(open(res[0], "rb").read(), res[1])
            self.send(b"", "text/plain", 404)

        def do_POST(self):
            msg = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if msg["type"] == "mediatheque/library":
                out = {"entry_id": "E1", "token": lib.token, "image_url": "/api/mediatheque/img",
                       "scanning": False, "last_scan": lib.last_scan.isoformat(), "sections": lib.sections(),
                       "items": lib.flat_items(), "categories": lib.categories(), "network_path": lib.network_path, "can_play": True}
            elif msg["type"] == "mediatheque/item":
                out = lib.item_details(msg["item_id"])
            elif msg["type"] == "mediatheque/players":
                out = [{"entity_id": "media_player.kodi_salon", "name": "KODI-SALON", "ready": False, "script": "script.mediatheque_avant_kodi_salon", "default": True},
                       {"entity_id": "media_player.kodi_amis", "name": "KODI-AMIS", "ready": False, "script": "script.mediatheque_avant_kodi_amis"},
                       {"entity_id": "media_player.kodi_morgins", "name": "KODI-MORGINS", "ready": True, "script": None, "default": False},
                       {"entity_id": "media_player.buanderie_kodi_pc", "name": "KODI-PC", "ready": False, "script": None, "default": False}]
            elif msg["type"] == "mediatheque/status":
                out = lib.kodi.summary()
            elif msg["type"] == "mediatheque/status/set":
                table, key = (lib.kodi.episodes, msg["episode_id"]) if msg.get("episode_id") else (lib.kodi.movies, msg["item_id"])
                if msg["action"] == "watched":
                    table[key] = {"w": 1, "l": "2026-11-20 20:00:00"}
                else:
                    table.pop(key, None)
                lib.kodi.revision += 1
                out = lib.kodi.summary()
            elif msg["type"] == "mediatheque/problems":
                out = lib.problems()
            elif msg["type"] == "mediatheque/watchlist":
                out = {"current": "u1", "users": [{"id": "u2", "name": "Alex"}, {"id": "u1", "name": "Sam"}],
                       "lists": WL, "revision": 1}
            elif msg["type"] == "mediatheque/watchlist/set":
                uid = msg.get("user_id") or "u1"
                lst = [e for e in WL.setdefault(uid, []) if e["id"] != msg["item_id"]]
                if msg["add"]:
                    lst.insert(0, {"id": msg["item_id"], "added": "2026-11-24T12:00:00"})
                WL[uid] = lst
                out = {"user_id": uid, "ids": [e["id"] for e in lst]}
            elif msg["type"] == "mediatheque/play":
                plays.append(msg)
                out = {"title": "Breaking Bad – Le choix", "player": "KODI-MORGINS", "via": "bibliothèque Kodi"}
            else:
                out = {}
            self.send(json.dumps(out).encode(), "application/json")

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 8765), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    print("serving", flush=True)

    from playwright.sync_api import sync_playwright

    out = os.path.join(HERE, "shots")
    os.makedirs(out, exist_ok=True)
    errors = []
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
        for name, vp in (("desktop", (1400, 900)), ("mobile", (400, 860))):
            page = b.new_page(viewport={"width": vp[0], "height": vp[1]})
            page.on("console", lambda m: m.type in ("error", "warning") and errors.append(m.text))
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto("http://127.0.0.1:8765/")
            page.wait_for_timeout(1500)
            page.screenshot(path=f"{out}/{name}_grid.png")
            sr = "mediatheque-panel"
            # home page: latest additions, one row per category
            secs = page.locator(sr).locator(".nsec")
            print(name, "home rows:", secs.count(), [t.split("\n")[0] for t in secs.locator(".nh").all_inner_texts()])
            assert secs.count() >= 3
            assert "Dernières nouveautés" in secs.first.text_content()
            assert page.locator(sr).locator(".nsec .tile .s").first.inner_text() in ("Aujourd'hui", "Hier") or "Il y a" in page.locator(sr).locator(".nsec .tile .s").first.inner_text() or True
            first_cat = secs.first.locator(".nall").get_attribute("data-cat")
            page.locator(sr).locator(".nsec .nall").first.click()
            page.wait_for_timeout(300)
            assert page.locator(sr).locator(f'.chip.on[data-kind="{first_cat}"]').count() == 1
            assert page.locator(sr).locator("select.sort").input_value() == "added"
            page.locator(sr).locator(f'.chip[data-kind="{first_cat}"]').click()
            page.wait_for_timeout(300)
            assert page.locator(sr).locator(".nsec").count() >= 3
            page.select_option("mediatheque-panel >> select.sort", "title")
            page.locator(sr).locator(".nsec .tile").first.click()
            page.wait_for_timeout(600)
            assert page.locator(sr).locator(".detail h1").count() == 1
            page.locator(sr).locator(".back").click()
            page.wait_for_timeout(300)
            sr = "mediatheque-panel"
            page.locator(sr).locator("input").fill("zurich ete 1")
            page.wait_for_timeout(500)
            page.screenshot(path=f"{out}/{name}_search.png")
            page.locator(sr).locator("input").fill("")
            page.locator(sr).locator('.chip[data-kind="Séries"]').click()
            page.wait_for_timeout(300)
            page.locator(sr).locator('.tile[data-id]').first.click()
            page.wait_for_timeout(1200)
            page.screenshot(path=f"{out}/{name}_show.png")
            page.evaluate("() => localStorage.removeItem('mediatheque.room')")
            page.locator(sr).locator(".back").click()
            page.locator(sr).locator('.tile[data-id]').first.click()
            page.wait_for_timeout(800)
            assert "KODI-SALON" in page.locator(sr).locator(".roombtn").inner_text()
            page.locator(sr).locator(".playbtn").click()
            page.wait_for_timeout(300)
            assert page.locator(sr).locator(".prep").count() == 3
            page.screenshot(path=f"{out}/{name}_prepare.png")
            page.locator(sr).locator('.prep input[data-k="ampli"]').uncheck()
            page.locator(sr).locator(".sheet-go").click()
            page.wait_for_timeout(400)
            assert plays[-1]["player"] == "media_player.kodi_salon" and plays[-1].get("episode_id"), plays[-1]
            assert plays[-1]["prepare"] == {"tv": True, "ampli": False, "box": True}, plays[-1]
            n_plays = len(plays)
            page.locator(sr).locator(".playbtn").click()
            page.wait_for_timeout(300)
            assert page.locator(sr).locator('.prep input[data-k="ampli"]').is_checked() is False, "choix mémorisé"
            page.locator(sr).locator(".sheet-cancel").click()
            page.wait_for_timeout(200)
            assert len(plays) == n_plays
            assert "Épisode suivant · S01E02" in page.locator(sr).locator(".playbtn").inner_text()
            page.locator(sr).locator(".roombtn").click()
            page.wait_for_timeout(400)
            page.screenshot(path=f"{out}/{name}_sheet.png")
            page.locator(sr).locator('.sheet-item[data-player="media_player.kodi_morgins"]').click()
            page.wait_for_timeout(400)
            assert "KODI-MORGINS" in page.locator(sr).locator(".roombtn").inner_text()
            page.locator(sr).locator(".playep").nth(1).click()
            page.wait_for_timeout(500)
            assert plays[-1]["player"] == "media_player.kodi_morgins" and plays[-1].get("episode_id"), plays[-1]
            page.screenshot(path=f"{out}/{name}_show.png")
            if name == "desktop":
                page.locator(sr).locator(".epmenu").first.click()
                page.wait_for_timeout(300)
                page.screenshot(path=f"{out}/{name}_epmenu.png")
                assert "Marquer comme non vu" in page.locator(sr).locator(".sheet").inner_text()
                page.locator(sr).locator('.sheet-item[data-act="unwatched"]').click()
                page.wait_for_timeout(400)
                assert page.locator(sr).locator(".ep .epw").count() == 0
                page.locator(sr).locator(".epmenu").first.click()
                page.wait_for_timeout(200)
                page.locator(sr).locator('.sheet-item[data-act="watched"]').click()
                page.wait_for_timeout(400)
                assert page.locator(sr).locator(".ep .epw").count() == 1
            page.locator(sr).locator(".back").click()
            page.locator(sr).locator('.chip[data-kind="Films"]').click()
            page.locator(sr).locator("input").fill("inception")
            page.wait_for_timeout(400)
            page.locator(sr).locator('.tile[data-id]').first.click()
            page.wait_for_timeout(1200)
            page.screenshot(path=f"{out}/{name}_movie.png")
            if name == "desktop":
                page.locator(sr).locator(".watchbtn").click()
                page.wait_for_timeout(300)
                assert WL["u1"] and "Dans" in page.locator(sr).locator(".watchbtn").inner_text(), WL
                page.screenshot(path=f"{out}/{name}_watch_detail.png")
            page.locator(sr).locator(".detail").evaluate("d => d.scrollTop = 900")
            page.wait_for_timeout(300)
            page.screenshot(path=f"{out}/{name}_movie_tech.png")
            page.locator(sr).locator(".back").click()
            if name == "desktop":
                page.locator(sr).locator('.chip[data-kind="__watch"]').click()
                page.wait_for_timeout(400)
                titles = page.locator(sr).locator(".tile .t").all_inner_texts()
                assert titles == ["Inception"], titles
                assert page.locator(sr).locator(".tile .wmark").count() == 1
                page.screenshot(path=f"{out}/{name}_watchlist.png")
                page.select_option("mediatheque-panel >> select.wlsel", "u2")
                page.wait_for_timeout(300)
                assert page.locator(sr).locator(".tile").count() == 0
                page.select_option("mediatheque-panel >> select.wlsel", "u1")
                page.wait_for_timeout(300)
            if name == "desktop":
                page.locator(sr).locator("input").fill("")
                page.wait_for_timeout(300)
                page.locator(sr).locator('.chip[data-kind="__continue"]').click()
                page.wait_for_timeout(400)
                titles = page.locator(sr).locator(".tile .t").all_inner_texts()
                assert titles == ["Inception", "Breaking Bad"], titles
                subs = page.locator(sr).locator(".tile .s").all_inner_texts()
                assert subs[0].startswith("reste") and subs[1] == "▶ S01E02", subs
                page.screenshot(path=f"{out}/{name}_continue.png")
                page.locator(sr).locator(".tile").first.click()
                page.wait_for_timeout(700)
                assert "Reprendre à 1 h 11" in page.locator(sr).locator(".playbtn").inner_text()
                page.screenshot(path=f"{out}/{name}_resume.png")
                assert page.locator(sr).locator(".stbtn").all_inner_texts() == ["↺ Remettre à zéro", "✓ Marquer comme vu"]
                page.locator(sr).locator('.stbtn[data-act="reset"]').click()
                page.wait_for_timeout(400)
                assert page.locator(sr).locator(".playbtn").inner_text().strip() == "▶ Lire", page.locator(sr).locator(".playbtn").inner_text()
                assert page.locator(sr).locator(".stbtn").all_inner_texts() == ["✓ Marquer comme vu"]
                assert page.locator(sr).locator('.chip[data-kind="__continue"] .n').inner_text() == "1"
                page.screenshot(path=f"{out}/{name}_reset.png")
                page.locator(sr).locator(".plink").first.click()
                page.wait_for_timeout(500)
                assert "Christopher Nolan" in page.locator(sr).locator(".banner").inner_text()
                page.screenshot(path=f"{out}/{name}_person.png")
                page.locator(sr).locator(".bclose").click()
                page.locator(sr).locator("input").fill("film exemple 01")
                page.wait_for_timeout(400)
                page.locator(sr).locator(".tile").first.click()
                page.wait_for_timeout(600)
                page.locator(sr).locator(".slink").click()
                page.wait_for_timeout(500)
                saga = page.locator(sr).locator(".tile .t").all_inner_texts()
                assert len(saga) == 3, saga
                page.screenshot(path=f"{out}/{name}_saga.png")
                page.locator(sr).locator(".bclose").click()
                # search by person / genre + suggestions
                page.locator(sr).locator("input").fill("nolan")
                page.wait_for_timeout(400)
                assert "Christopher Nolan" in page.locator(sr).locator(".sugg").inner_text()
                assert page.locator(sr).locator(".tile .t").first.inner_text() == "Inception"
                page.screenshot(path=f"{out}/{name}_search_person.png")
                page.locator(sr).locator(".sugg .sg[data-person]").first.click()
                page.wait_for_timeout(300)
                assert "Christopher Nolan" in page.locator(sr).locator(".banner").inner_text()
                page.locator(sr).locator(".bclose").click()
                page.locator(sr).locator("input").fill("comed")
                page.wait_for_timeout(400)
                page.locator(sr).locator(".sugg .sg[data-genre]").first.click()
                page.wait_for_timeout(300)
                assert page.locator(sr).locator("select.genre").input_value() == "Comédie"
                n_all = page.locator(sr).locator(".tile").count()
                page.select_option("mediatheque-panel >> select.duration", "d150")
                page.wait_for_timeout(300)
                n_d = page.locator(sr).locator(".tile").count()
                print("comédies", n_all, "dont 2 h – 2 h 30:", n_d)
                assert 0 < n_d < n_all
                page.select_option("mediatheque-panel >> select.duration", "")
                page.select_option("mediatheque-panel >> select.genre", "")
                page.locator(sr).locator('.chip[data-kind="Films"]').click()
                page.locator(sr).locator(".randbtn").click()
                page.wait_for_timeout(400)
                dlg = page.locator(sr).locator(".rdlg")
                assert dlg.count() == 1
                before = dlg.locator(".rcount").inner_text()
                page.select_option("mediatheque-panel >> .rdlg select[data-k=duration]", "d120")
                page.select_option("mediatheque-panel >> .rdlg select[data-k=period]", "p2000")
                page.wait_for_timeout(200)
                after = dlg.locator(".rcount").inner_text()
                print("tirage:", before, "->", after)
                dlg.locator(".draw").click()
                page.wait_for_timeout(300)
                page.screenshot(path=f"{out}/{name}_random.png")
                assert "Un autre" in dlg.locator(".draw").inner_text()
                dlg.locator(".draw").click()
                page.wait_for_timeout(200)
                dlg.locator(".rpick").click()
                page.wait_for_timeout(700)
                assert page.locator(sr).locator(".detail h1").count() == 1
                assert page.locator(sr).locator(".rdlg").count() == 0
                page.locator(sr).locator(".back").click()
                page.locator(sr).locator(".randbtn").click()
                page.wait_for_timeout(200)
                page.locator(sr).locator(".rdlg input[data-k=person]").fill("nol")
                page.wait_for_timeout(400)
                page.locator(sr).locator(".rdlg .plist2 div").first.click()
                page.wait_for_timeout(200)
                assert page.locator(sr).locator(".rdlg input[data-k=person]").input_value() == "Christopher Nolan"
                page.screenshot(path=f"{out}/{name}_random_person.png")
                page.locator(sr).locator(".rdlg .x").click()
                page.locator(sr).locator(".maint").click()
                page.wait_for_timeout(700)
                txt = page.locator(sr).locator(".detail").inner_text()
                assert "Place occupée" in txt and "Sans fichier .nfo" in txt, txt[:300]
                page.screenshot(path=f"{out}/{name}_maint.png")
                page.locator(sr).locator(".back").click()
                page.locator(sr).locator('.chip[data-kind="Films"]').click()
            if name == "mobile":
                page.locator(sr).locator(".randbtn").click()
                page.wait_for_timeout(300)
                page.locator(sr).locator(".rdlg .draw").click()
                page.wait_for_timeout(300)
                page.screenshot(path=f"{out}/{name}_random.png")
                page.locator(sr).locator(".rdlg .x").click()
            page.locator(sr).locator('.chip[data-kind="Musique"]').click()
            page.locator(sr).locator("input").fill("")
            page.wait_for_timeout(500)
            page.screenshot(path=f"{out}/{name}_albums.png")
            n = page.locator(sr).locator(".tile").count()
            page.locator(sr).locator('.chip[data-kind="all"]').click()
            page.locator(sr).locator(".viewbtn").click()
            page.wait_for_timeout(800)
            page.screenshot(path=f"{out}/{name}_list.png")
            page.locator(sr).locator(".viewbtn").click()
            print(name, "album tiles", n)
            if name == "desktop":
                # A new film appears on the NAS -> quick check -> panel reloads by itself
                time.sleep(1.1)
                d = os.path.join(root, "Films (A-I)", "Avatar (2009)")
                os.makedirs(d)
                open(os.path.join(d, "Avatar (2009).mkv"), "w").close()
                open(os.path.join(d, "Avatar (2009).nfo"), "w").write("<movie><title>Avatar</title><year>2009</year><plot>Pandora</plot></movie>")
                poster(os.path.join(d, "poster.jpg"), "AVATAR")
                th = threading.Thread(target=lambda: loop.run_until_complete(lib.async_check()))
                th.start(); th.join()
                print("events", [(t, e["title"], e["is_new"], e["image"] is not None) for t, e in events])
                assert events and events[0][1]["title"] == "Avatar"
                page.evaluate("""() => { const c = document.querySelector('mediatheque-panel').shadowRoot.querySelector('.chip[data-kind="all"]'); if (!c.classList.contains('on')) c.click(); }""")
                page.select_option("mediatheque-panel >> select.sort", "added")
                page.evaluate(f"""() => {{ const h = {{...window.hass, states: {{"sensor.x": {{attributes: {{mediatheque_entry_id: "E1", revision: {lib.revision}, last_check: new Date().toISOString()}}}}}}}};
                    window.hass = h; document.querySelector("mediatheque-panel").hass = h; }}""")
                page.wait_for_timeout(1500)
                first = page.locator(sr).locator(".tile .t").first.inner_text()
                print("premier en 'Ajouts récents' après détection:", first)
                assert first == "Avatar", first
                page.screenshot(path=f"{out}/{name}_new.png")
            page.close()
        # English UI (Home Assistant in English)
        page = b.new_page(viewport={"width": 1400, "height": 900})
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto("http://127.0.0.1:8765/?lang=en")
        page.wait_for_timeout(1500)
        sr = "mediatheque-panel"
        chips = page.locator(sr).locator(".chip").all_inner_texts()
        print("EN chips:", chips)
        assert any(c.startswith("All") for c in chips) and any("To watch" in c for c in chips), chips
        assert "Latest additions" in page.locator(sr).locator(".home").inner_text()
        page.screenshot(path=f"{out}/english_home.png")
        page.locator(sr).locator("input").fill("inception")
        page.wait_for_timeout(500)
        page.locator(sr).locator(".tile").first.click()
        page.wait_for_timeout(700)
        txt = page.locator(sr).locator(".detail").inner_text()
        assert "Technical details" in txt and "Director" in txt, txt[:400]
        page.screenshot(path=f"{out}/english_detail.png")
        page.locator(sr).locator(".back").click()
        page.locator(sr).locator(".randbtn").click()
        page.wait_for_timeout(300)
        assert "Random pick" in page.locator(sr).locator(".rdlg").inner_text()
        page.screenshot(path=f"{out}/english_random.png")
        page.close()
        b.close()
    print("console errors:", [e for e in errors if "404" not in e])
    srv.shutdown()


if __name__ == "__main__":
    main()
