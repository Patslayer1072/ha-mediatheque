"""Quick-check / targeted rescan tests: patched index must equal a fresh scan."""

import copy
import os
import shutil
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(__file__))
from test_scanner import build, touch  # noqa: E402
import scanner  # noqa: E402

EXCL = ["Vidéos perso"]
KEYS = ("kind", "title", "year", "section", "crumbs", "parent", "episode_count")


def snapshot(index):
    out = {}
    for nid, n in index["nodes"].items():
        out[nid] = {k: n.get(k) for k in KEYS}
        if "children" in n:
            out[nid]["children"] = sorted(n["children"])
        if n["kind"] == "show":
            out[nid]["eps"] = sorted(e["id"] for s in n["seasons"] for e in s["episodes"])
    return out, list(index["sections"])


def same_as_fresh(root, index, label):
    fresh = scanner.Scanner(root, excluded=EXCL).scan()
    a, sa = snapshot(index)
    b, sb = snapshot(fresh)
    missing, extra = b.keys() - a.keys(), a.keys() - b.keys()
    diff = [k for k in a.keys() & b.keys() if a[k] != b[k]]
    for k in diff[:5]:
        print("  DIFF", k, a[k], "\n      ", b[k])
    assert not missing and not extra and not diff, (label, missing, extra, diff)
    assert sorted(sa) == sorted(sb), (label, sa, sb)
    print(f"  {label}: identique à un scan complet ({len(a)} nœuds)")


def check(root, index, label, expect_new=None):
    before = copy.deepcopy(index["nodes"])
    t = time.time()
    patch = scanner.Updater(root, index, EXCL).check()
    news = scanner.new_items(before, patch)
    patch.apply(index)
    print(f"{label}: {len(patch.upsert)} maj, {len(patch.delete)} suppr, {patch.checked} dossiers vérifiés en {time.time()-t:.3f}s,"
          f" nouveautés={[ (n['node']['title'], len(n['new_episodes'])) for n in news]}")
    if expect_new is not None:
        assert [(n["node"]["title"], len(n["new_episodes"])) for n in news] == expect_new, news
    same_as_fresh(root, index, label)
    return patch


def bump():
    time.sleep(1.05)  # mtime granularity


def main():
    root = tempfile.mkdtemp()
    build(root)
    index = scanner.Scanner(root, excluded=EXCL).scan()

    p = check(root, index, "rien n'a changé", [])
    assert not p

    # Folder names containing '#' (real cases on the NAS)
    bump()
    touch(f"{root}/Films (A-I)/#Chef (2014)/#Chef (2014).mkv")
    touch(f"{root}/Music/CD/Pearl Jam - Dissident #2/01. Dissident.mp3")
    check(root, index, "dossiers avec #", None)
    for _ in range(2):
        p = check(root, index, "re-vérification après #", [])
        assert not p, (len(p.upsert), len(p.delete))
    patch = scanner.Updater(root, index, EXCL).rescan("Films (A-I)/#Chef (2014)")
    assert list(patch.upsert) and all(n["title"] == "#Chef" for n in patch.upsert.values() if n["kind"] == "movie")

    bump()
    touch(f"{root}/Films (A-I)/Avatar (2009)/Avatar (2009).mkv")
    check(root, index, "nouveau film", [("Avatar", 0)])

    bump()
    touch(f"{root}/Films (A-I)/Avatar (2009)/Avatar (2009).nfo",
          b"<movie><title>Avatar</title><plot>Pandora.</plot><year>2009</year></movie>")
    touch(f"{root}/Films (A-I)/Avatar (2009)/poster.jpg")
    check(root, index, "film scrapé (nfo + affiche)", [])
    av = next(n for n in index["nodes"].values() if n["title"] == "Avatar")
    assert av["plot"] == "Pandora." and "poster" in av["art"]

    bump()
    touch(f"{root}/Séries/Breaking Bad/Season 2/Breaking Bad - S02E02 - Chasse à l'homme.mkv")
    check(root, index, "nouvel épisode", [("Breaking Bad", 1)])

    bump()
    touch(f"{root}/Séries/Breaking Bad/Season 3/Breaking Bad - S03E01 - Crash.mkv")
    check(root, index, "nouvelle saison", [("Breaking Bad", 1)])

    bump()
    touch(f"{root}/Séries/Dark/tvshow.nfo", b"<tvshow><title>Dark</title></tvshow>")
    touch(f"{root}/Séries/Dark/Season 1/Dark - S01E01 - Secrets.mkv")
    touch(f"{root}/Music/CD/Muse - Drones/01. Dead Inside.mp3")
    check(root, index, "nouvelle série + nouvel album", None)

    bump()
    shutil.rmtree(f"{root}/Films (A-I)/Abyss (1989)")
    check(root, index, "film supprimé", [])
    assert not any(n["title"] == "Abyss" for n in index["nodes"].values())

    bump()
    touch(f"{root}/Théatre/Florence Foresti - Epilogue (2019)/Florence Foresti - Epilogue (2019).mkv")
    check(root, index, "nouveau dossier racine", [("Florence Foresti - Epilogue", 0)])

    bump()
    touch(f"{root}/Music/Zik/Adele/Adele - 30/01. Strangers.mp3")
    check(root, index, "nouvel artiste (dossier intermédiaire)", None)

    bump()
    shutil.rmtree(f"{root}/Emissions TV")
    check(root, index, "section supprimée", [])

    bump()
    touch(f"{root}/Sports/Foot/Finale 2022.mkv")
    check(root, index, "vidéo en vrac", None)

    # Targeted rescan: edit an NFO in place without touching folder mtimes
    path = f"{root}/Films (A-I)/Inception (2010)/Inception (2010).nfo"
    st = os.stat(f"{root}/Films (A-I)/Inception (2010)")
    txt = open(path, encoding="utf-8").read().replace("<title>Inception</title>", "<title>Inception (édition)</title>")
    open(path, "w", encoding="utf-8").write(txt)
    os.utime(f"{root}/Films (A-I)/Inception (2010)", ns=(st.st_atime_ns, st.st_mtime_ns))
    os.utime(path, (time.time() + 5, time.time() + 5))
    u = scanner.Updater(root, index, EXCL)
    patch = u.rescan("films (a-i)/inception (2010)")  # case/accents tolerant
    patch.apply(index)
    assert any(n["title"] == "Inception (édition)" for n in index["nodes"].values())
    same_as_fresh(root, index, "rescan ciblé d'un film")

    for target in ("Séries", "Music/CD", "Séries/Nouvelle série inconnue"):
        patch = scanner.Updater(root, index, EXCL).rescan(target)
        patch.apply(index)
        same_as_fresh(root, index, f"rescan ciblé « {target} »")

    shutil.rmtree(root)
    print("OK")


if __name__ == "__main__":
    main()
