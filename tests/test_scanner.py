"""Scanner tests on a fake tree mirroring the real NAS layout."""

import json
import os
import shutil
import sys
import tempfile
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "custom_components", "mediatheque"))
import i18n
i18n.set_language("fr")
import scanner  # noqa: E402

SAMPLES = "/mnt/user-data/uploads/m"


def touch(path, content=b""):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(content)


def build(root):
    # Movie with real NFO
    m = f"{root}/Films (A-I)/Inception (2010)"
    for f in ["Inception (2010).mkv", "poster.jpg", "fanart.jpg", "folder.jpg", "clearlogo.png", ".actors/A.jpg"]:
        touch(f"{m}/{f}")
    shutil.copy(f"{SAMPLES}/Films (A-I)/Inception (2010)/Inception (2010).nfo", m)
    # Movie without NFO
    touch(f"{root}/Films (A-I)/Abyss (1989)/Abyss (1989).mkv")
    touch(f"{root}/Films (A-I)/Abyss (1989)/Abyss (1989)-trailer.mkv")
    # Show with real NFOs
    s = f"{root}/Séries/Breaking Bad"
    shutil.copy(f"{SAMPLES}/Séries/Breaking Bad/tvshow.nfo", touch_dir(s))
    for f in ["poster.jpg", "fanart.jpg", "season01-poster.jpg", "season-specials-poster.jpg"]:
        touch(f"{s}/{f}")
    ep = "Breaking Bad - S01E01 - Chute libre"
    touch(f"{s}/Season 1/{ep}.mkv")
    touch(f"{s}/Season 1/{ep}-thumb.jpg")
    shutil.copy(f"{SAMPLES}/Séries/Breaking Bad/Season 1/{ep}.nfo", f"{s}/Season 1/")
    touch(f"{s}/Season 1/Breaking Bad - S01E02 - Le choix.mkv")
    touch(f"{s}/Season 2/Breaking Bad - S02E01 - Traqués.mkv")
    touch(f"{s}/Season 2/folder.jpg")
    touch(f"{s}/Specials/Breaking Bad - S00E01 - Bonus.mkv")
    # Kids show with "Saison N" and numbered files, no episode NFO
    n = f"{root}/Enfants/Naruto"
    touch(f"{n}/tvshow.nfo", b"<?xml version='1.0'?><tvshow><title>Naruto</title><plot>Ninja</plot><year>2002</year></tvshow>")
    touch(f"{n}/poster.jpg")
    for i in (1, 2, 3):
        touch(f"{n}/Saison 1/Naruto - {i:03d}.mkv")
    touch(f"{n}/Saison 2/Naruto - 027.mkv")
    # Show without tvshow.nfo, flat episodes
    touch(f"{root}/Emissions TV/C'est pas sorcier/Les volcans.mp4")
    touch(f"{root}/Emissions TV/C'est pas sorcier/Les abeilles.mp4")
    touch(f"{root}/Emissions TV/C'est pas sorcier/La lune.mp4")
    # Concert
    touch(f"{root}/Concerts/Muse - Live At Rome Olympic Stadium (2013)/Muse - Live At Rome Olympic Stadium (2013).mkv")
    touch(f"{root}/Concerts/Muse - Live At Rome Olympic Stadium (2013)/poster.jpg")
    # Music
    a = f"{root}/Music/CD/A Perfect Circle - Thirteenth Step"
    for t in ["01. The Package.mp3", "02. Weak and Powerless.mp3", "10. Pet.mp3"]:
        touch(f"{a}/{t}")
    touch(f"{root}/Music/Zik/Nightwish/Nightwish - Over The Hills/01. Over The Hills.mp3")
    touch(f"{root}/Music/Apple Music/Adele/25/01 Hello.m4a")
    touch(f"{root}/Music/Apple Music/Adele/25/cover.jpg")
    touch(f"{root}/Music/CD/Multi/CD1/01 - A.flac")
    touch(f"{root}/Music/CD/Multi/CD2/01 - B.flac")
    # Mixed folder: loose video + sub folders
    touch(f"{root}/Sports/Foot/Finale 2006.mkv")
    touch(f"{root}/Sports/Foot/Euro 2016/Euro 2016.mkv")
    # Noise
    touch(f"{root}/@Recycle/x.mkv")
    touch(f"{root}/Icons/a.png")
    touch(f"{root}/Vidéos perso/x.mp4")
    touch(f"{root}/Vidéos perso/y.mp4")
    touch(f"{root}/Vidéos perso/z.mp4")


def touch_dir(path):
    os.makedirs(path, exist_ok=True)
    return path


def main():
    root = tempfile.mkdtemp()
    build(root)
    idx = scanner.Scanner(root, excluded=["Vidéos perso"]).scan()
    nodes = idx["nodes"]
    sections = [nodes[s]["title"] for s in idx["sections"]]
    print("sections", sections)
    assert "Icons" not in sections and "@Recycle" not in sections and "Vidéos perso" not in sections

    leaves = {n["path"]: n for n in nodes.values() if n["kind"] in ("movie", "show", "album")}
    for p, n in sorted(leaves.items()):
        print(f"{n['kind']:6} {p} -> {n['title']!r} {n.get('year')} art={sorted(n.get('art', {}))} crumbs={n['crumbs']}")

    inc = leaves["Films (A-I)/Inception (2010)"]
    assert inc["kind"] == "movie" and inc["title"] == "Inception" and inc["year"] == 2010
    assert inc["plot"].startswith("Dom Cobb") and "Science-Fiction" in inc["genres"]
    assert inc["rating"] == 8.8 and inc["runtime"] == 148 and inc["art"]["poster"].endswith("poster.jpg")
    assert inc["art"]["logo"].endswith("clearlogo.png")
    abyss = leaves["Films (A-I)/Abyss (1989)"]
    assert abyss["title"] == "Abyss" and abyss["year"] == 1989 and abyss["files"] == 1

    bb = leaves["Séries/Breaking Bad"]
    assert bb["kind"] == "show" and bb["year"] == 2008 and bb["plot"].startswith("La vie de Walter")
    nums = [s["number"] for s in bb["seasons"]]
    assert nums == [1, 2, 0], nums
    s1 = bb["seasons"][0]
    assert s1["art"]["poster"].endswith("season01-poster.jpg")
    assert s1["episodes"][0]["title"] == "Chute Libre" and s1["episodes"][0]["plot"].startswith("Walter")
    assert s1["episodes"][0]["art"]["thumb"].endswith("-thumb.jpg")
    assert s1["episodes"][1]["title"] == "Le choix" and s1["episodes"][1]["episode"] == 2
    assert bb["seasons"][1]["art"]["poster"].endswith("Season 2/folder.jpg")
    assert bb["seasons"][2]["title"] == "Spéciaux" and bb["seasons"][2]["art"]["poster"].endswith("specials-poster.jpg")

    nar = leaves["Enfants/Naruto"]
    assert [s["number"] for s in nar["seasons"]] == [1, 2]
    assert [e["episode"] for e in nar["seasons"][0]["episodes"]] == [1, 2, 3]
    assert nar["seasons"][1]["episodes"][0]["episode"] == 27

    cps = leaves["Emissions TV/C'est pas sorcier"]
    assert cps["kind"] == "show" and cps["seasons"][0]["title"] == "Épisodes" and cps["episode_count"] == 3

    apc = leaves["Music/CD/A Perfect Circle - Thirteenth Step"]
    assert apc["kind"] == "album" and apc["artist"] == "A Perfect Circle" and apc["title"] == "Thirteenth Step"
    assert [t["number"] for t in apc["tracks"]] == [1, 2, 10] and apc["tracks"][0]["title"] == "The Package"
    assert apc["art"]["poster"].startswith("embedded:")
    adele = leaves["Music/Apple Music/Adele/25"]
    assert adele["artist"] == "Adele" and adele["art"]["poster"].endswith("cover.jpg")
    assert adele["crumbs"] == ["Apple Music", "Adele"], adele["crumbs"]
    multi = leaves["Music/CD/Multi"]
    assert multi["kind"] == "album" and len(multi["tracks"]) == 2 and "artist" not in multi
    assert leaves["Music/Zik/Nightwish/Nightwish - Over The Hills"]["artist"] == "Nightwish"

    assert "Sports/Foot#loose" in leaves or any(p.startswith("Sports/Foot") for p in leaves)
    assert "Sports/Foot/Euro 2016" in leaves
    assert leaves["Sports/Foot#loose"]["kind"] == "movie"

    # Incremental: second scan reuses everything
    sc = scanner.Scanner(root, excluded=["Vidéos perso"], previous=idx)
    idx2 = sc.scan()
    assert sc.parsed == 0 and sc.reused == len(leaves), (sc.parsed, sc.reused)
    assert idx2["nodes"].keys() == nodes.keys()
    # Add an episode -> only that show re-parsed
    time.sleep(1.1)
    touch(f"{root}/Séries/Breaking Bad/Season 2/Breaking Bad - S02E02 - Chasse.mkv")
    sc = scanner.Scanner(root, excluded=["Vidéos perso"], previous=json.loads(json.dumps(idx2)))
    idx3 = sc.scan()
    assert sc.parsed == 1, sc.parsed
    flat = [scanner.flatten_item(n) for n in idx3["nodes"].values() if n["kind"] in ("movie", "show", "album")]
    print("flat sample", flat[0])
    print("index json bytes", len(json.dumps(idx3)))
    shutil.rmtree(root)
    print("OK")


if __name__ == "__main__":
    main()
