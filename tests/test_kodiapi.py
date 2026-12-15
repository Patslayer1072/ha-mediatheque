"""Catalogue queries of the Kodi add-on API."""
import os, sys, types
COMP = os.path.join(os.path.dirname(__file__), "..", "custom_components")
pkg = types.ModuleType("mediatheque"); pkg.__path__ = [os.path.join(COMP, "mediatheque")]; sys.modules.setdefault("mediatheque", pkg)
from mediatheque import kodiapi  # noqa: E402


def ep(i, s, e, f):
    return {"id": i, "season": s, "episode": e, "title": f"Ep {e}", "file": f, "art": {"thumb": "x.jpg"}}


NODES = {
    "m1": {"id": "m1", "kind": "movie", "title": "Le Seigneur des anneaux : La Communauté de l'anneau", "sort_title": "Seigneur 1",
           "year": 2001, "path": "Films/LOTR 1", "video": "LOTR1.mkv", "collection": "Le Seigneur des anneaux",
           "genres": ["Fantastique", "Aventure"], "directors": ["Peter Jackson"], "actors": ["Elijah Wood", "Ian McKellen"],
           "rating": 8.8, "art": {"poster": "p.jpg", "fanart": "f.jpg"}, "watch": {"Films/LOTR 1": 100}, "section": "Films",
           "tech": {"res": "4K", "size": 1}},
    "m2": {"id": "m2", "kind": "movie", "title": "Le Retour du roi", "sort_title": "Seigneur 3", "year": 2003,
           "path": "Films/LOTR 3", "video": "LOTR3.mkv", "collection": "Le Seigneur des anneaux", "genres": ["Fantastique"],
           "directors": ["Peter Jackson"], "actors": ["Elijah Wood"], "rating": 9.0, "art": {}, "watch": {"Films/LOTR 3": 300}, "section": "Films"},
    "m3": {"id": "m3", "kind": "movie", "title": "Amélie", "year": 2001, "path": "Enfants/Amelie#loose", "video": "Amelie.mkv",
           "genres": ["Comédie"], "directors": ["Jean-Pierre Jeunet"], "actors": ["Audrey Tautou"], "art": {"poster": "a.jpg"},
           "watch": {"Enfants/Amelie": 200}, "section": "Enfants"},
    "s1": {"id": "s1", "kind": "show", "title": "Dark", "year": 2017, "path": "Séries/Dark", "genres": ["Science-fiction"],
           "actors": ["Louis Hofmann"], "art": {"poster": "d.jpg"}, "watch": {"Séries/Dark": 50}, "section": "Séries",
           "episode_count": 3,
           "seasons": [{"number": 1, "path": "Séries/Dark/Saison 1", "art": {"poster": "s1.jpg"},
                        "episodes": [ep("e11", 1, 1, "Dark S01E01.mkv"), ep("e12", 1, 2, "Dark S01E02.mkv")]},
                       {"number": 2, "path": "Séries/Dark/Saison 2", "art": {}, "episodes": [ep("e21", 2, 1, "Dark S02E01.mkv")]}]},
    "a1": {"id": "a1", "kind": "album", "title": "Once", "artist": "Nightwish", "path": "Musique/Nightwish/Once",
           "tracks": [{"file": "Musique/Nightwish/Once/01 - Dark Chest.flac", "number": 1, "title": "Dark Chest"}],
           "art": {"poster": "embedded:x"}, "watch": {}, "section": "Musique"},
    "f1": {"id": "f1", "kind": "folder", "title": "Nightwish", "path": "Musique/Nightwish"},
}


class Kodi:
    movies = {"m1": {"w": 1, "l": "2026-11-01 20:00:00"}, "m3": {"w": 0, "p": 600, "t": 7000, "l": "2026-11-20 20:00:00"}}
    episodes = {"e11": {"w": 1, "l": "2026-11-25 21:00:00"}}

    def show_progress(self, node):
        if node["id"] != "s1":
            return None
        return {"watched": 1, "total": 3, "all": False, "l": "2026-11-25 21:00:00",
                "next": {"id": "e12", "label": "S01E02", "title": "Ep 2"}}


lib = types.SimpleNamespace(
    nodes=NODES, kodi=Kodi(), revision=3, scanning=False,
    category=lambda n: {"Enfants": "Enfants", "Musique": "Musique"}.get(n.get("section"), {"movie": "Films", "show": "Séries"}.get(n["kind"])),
    image_url=lambda n, art, w=None: f"/api/mediatheque/img/E/{n['id']}/{art}?t=T" + (f"&w={w}" if w else ""),
    categories=lambda: [{"id": "Films"}], sections=lambda: [],
)

r = kodiapi.query(lib)
assert r["total"] == 5, r["total"]  # leaves only
assert [i["id"] for i in r["items"]][:2] == ["m3", "s1"], [i["title"] for i in r["items"]]  # Amélie, Dark, Once, Seigneur 1, 3
assert [i["id"] for i in r["items"]][-2:] == ["m1", "m2"]
m3 = next(i for i in r["items"] if i["id"] == "m3")
assert m3["dir"] == "Enfants/Amelie" and m3["file"] == "Amelie.mkv" and m3["status"]["p"] == 600, m3
assert m3["art"]["poster"].endswith("/poster?t=T&w=480")

r = kodiapi.query(lib, category="films", sort="added")
assert [i["id"] for i in r["items"]] == ["m2", "m1"], r
r = kodiapi.query(lib, collection="le seigneur des anneaux", sort="year")
assert [i["id"] for i in r["items"]] == ["m1", "m2"]  # sagas: oldest first
assert [i["id"] for i in kodiapi.query(lib, q="jackson", field="director")["items"]] == ["m1", "m2"]
assert [i["id"] for i in kodiapi.query(lib, q="elijah", field="director")["items"]] == []
assert [i["id"] for i in kodiapi.query(lib, q="amelie", field="title")["items"]] == ["m3"]  # accents ignored
assert [i["id"] for i in kodiapi.query(lib, genre="fantastique", unseen=True)["items"]] == ["m2"]
assert [i["id"] for i in kodiapi.query(lib, person="Audrey Tautou")["items"]] == ["m3"]
assert [i["id"] for i in kodiapi.query(lib, ids=["m2", "zz", "m3"], sort="list")["items"]] == ["m2", "m3"]
assert kodiapi.query(lib, kind="video", sort="random", seed=1, limit=2)["total"] == 4
p = kodiapi.query(lib, offset=4, limit=2)
assert p["total"] == 5 and len(p["items"]) == 1

c = kodiapi.continue_watching(lib)
assert [i["id"] for i in c] == ["s1", "m3"], c
assert c[0]["next_episode"]["id"] == "e12" and c[0]["next_episode"]["dir"] == "Séries/Dark/Saison 1", c[0]

d = kodiapi.details(lib, "s1")
assert d["seasons"][0]["art"]["poster"].endswith("/s1?t=T&w=480")
assert d["seasons"][0]["episodes"][0]["status"]["w"] == 1
assert d["seasons"][1]["episodes"][0]["art"]["thumb"].endswith("/ee21?t=T&w=780")
a = kodiapi.details(lib, "a1")
assert a["tracks"][0] == {"number": 1, "title": "Dark Chest", "dir": "Musique/Nightwish/Once", "file": "01 - Dark Chest.flac"}, a
assert kodiapi.details(lib, "f1") is None

pp = kodiapi.people(lib)
assert pp[0] == {"name": "Elijah Wood", "count": 2, "roles": ["actor"]} or pp[0]["name"] == "Peter Jackson", pp[:3]
assert kodiapi.people(lib, "jack", role="director") == [{"name": "Peter Jackson", "count": 2, "roles": ["director"]}]
assert kodiapi.people(lib, "jack", role="actor") == []
col = kodiapi.collections(lib)
assert col[0]["name"] == "Le Seigneur des anneaux" and col[0]["count"] == 2 and col[0]["unseen"] == 1 and col[0]["years"] == [2001, 2003]
g = kodiapi.genres(lib, category="Films")
assert [x["name"] for x in g] == ["Aventure", "Fantastique"] and g[1]["count"] == 2
print("OK")

# --- 1.11.0: categories of a box, next episode, trailer ---------------------
r = kodiapi.query(lib, categories=["Films", "Enfants"])
assert sorted(i["id"] for i in r["items"]) == ["m1", "m2", "m3"], r
assert [i["id"] for i in kodiapi.continue_watching(lib, categories=["Enfants"])] == ["m3"]
assert [c["name"] for c in kodiapi.collections(lib, categories=["Séries"])] == []
assert [g["name"] for g in kodiapi.genres(lib, categories=["Enfants"])] == ["Comédie"]
assert kodiapi.people(lib, "audrey", categories=["Films"]) == []
n = kodiapi.next_episode(lib, "smb://NAS/Multimedia/Séries/Dark/Saison 1/Dark S01E02.mkv")
assert n["current"]["id"] == "e12" and n["next"]["id"] == "e21" and n["show"]["id"] == "s1", n
assert kodiapi.next_episode(lib, "nfs://x/Séries/Dark/Saison 2/Dark S02E01.mkv")["next"] is None
assert kodiapi.next_episode(lib, "smb://x/Autre/inconnu.mkv") is None
import tempfile as _t
_root = _t.mkdtemp()
for rel in ("Films/LOTR 1/LOTR1.mkv", "Films/LOTR 1/LOTR1-trailer.mkv", "Films/LOTR 3/LOTR3.mkv",
            "Films/LOTR 3/Trailers/teaser.mp4", "Enfants/Amelie.mkv", "Enfants/Autre-trailer.mkv", "Enfants/Amelie-trailer.mp4"):
    os.makedirs(os.path.join(_root, os.path.dirname(rel)), exist_ok=True)
    open(os.path.join(_root, rel), "w").close()
assert kodiapi.find_trailer(_root, NODES["m1"]) == {"dir": "Films/LOTR 1", "file": "LOTR1-trailer.mkv"}
assert kodiapi.find_trailer(_root, NODES["m2"]) == {"dir": "Films/LOTR 3/Trailers", "file": "teaser.mp4"}
NODES["m3"]["path"] = "Enfants#loose"
assert kodiapi.find_trailer(_root, NODES["m3"]) == {"dir": "Enfants", "file": "Amelie-trailer.mp4"}
assert kodiapi.find_trailer(_root, NODES["s1"]) is None
print("OK 1.11")

# --- 1.12.0: random draw criteria --------------------------------------------
NODES["m1"]["runtime"] = 178; NODES["m2"]["runtime"] = 201; NODES["m3"]["runtime"] = 122
assert [i["id"] for i in kodiapi.query(lib, runtime_min=120, runtime_max=150)["items"]] == ["m3"]
assert sorted(i["id"] for i in kodiapi.query(lib, runtime_min=150)["items"]) == ["m1", "m2"]
assert sorted(i["id"] for i in kodiapi.query(lib, year_min=2000, year_max=2002)["items"]) == ["m1", "m3"]
assert [i["id"] for i in kodiapi.query(lib, rating_min=8.9)["items"]] == ["m2"]
r = kodiapi.query(lib, kind="movie", exclude=["m1", "m3"], sort="random", limit=1)
assert r["total"] == 1 and r["items"][0]["id"] == "m2"
r = kodiapi.query(lib, kind="movie", exclude=["m1", "m2", "m3"], sort="random", limit=1)
assert r["total"] == 3  # all drawn already: starts again
print("OK 1.12")
