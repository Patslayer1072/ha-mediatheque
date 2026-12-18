"""Watched-status matching, next episode and watch-list pruning."""
import asyncio, os, sys, types
sys.path.insert(0, os.path.dirname(__file__))
import test_player  # noqa: F401  HA stubs (const/core/exceptions/entity_registry)
def stub(name, **a):
    m = sys.modules.get(name) or types.ModuleType(name); m.__dict__.update(a); sys.modules[name] = m; return m
class Store:
    def __init__(self, *a, **k): self.data = None
    def __class_getitem__(cls, i): return cls
    async def async_load(self): return self.data
    def async_delay_save(self, f, d=0): self.data = f()
    async def async_save(self, d): self.data = d
stub("homeassistant.helpers.storage", Store=Store)
stub("homeassistant.helpers.event", async_call_later=lambda *a: (lambda: None), async_track_time_interval=lambda *a: (lambda: None))
import datetime as dt
stub("homeassistant.util"); stub("homeassistant.util.dt", utcnow=lambda: dt.datetime(2026, 11, 24, 13, 0, tzinfo=dt.timezone.utc), now=lambda: dt.datetime(2026, 11, 25, 20, 0))
from mediatheque import kodisync, player  # noqa: E402

def ep(i, s, e, f): return {"id": i, "episode": e, "title": f"Ep {e}", "file": f}
nodes = {
  "m1": {"id": "m1", "kind": "movie", "title": "Inception", "video": "Inception (2010).mkv"},
  "m2": {"id": "m2", "kind": "movie", "title": "Avatar", "video": "Avatar (2009).mkv"},
  "s1": {"id": "s1", "kind": "show", "title": "Dark", "seasons": [
      {"number": 1, "episodes": [ep("e11", 1, 1, "Dark S01E01.mkv"), ep("e12", 1, 2, "Dark S01E02.mkv")]},
      {"number": 2, "episodes": [ep("e21", 2, 1, "Dark S02E01.mkv")]},
      {"number": 0, "episodes": [ep("e01", 0, 1, "Dark S00E01.mkv")]}]},
}
removed = []
wl = types.SimpleNamespace(lists={"u1": [{"id": "m1", "added": "2026-11-20T10:00:00"}, {"id": "m2", "added": "2026-11-24T10:00:00"}, {"id": "s1", "added": "2026-11-01T00:00:00"}]},
                           set=lambda u, i, add: removed.append(i))
lib = types.SimpleNamespace(nodes=nodes, players=["media_player.k"], default_player="media_player.k",
                            entry=types.SimpleNamespace(entry_id="E"), watchlists=wl)
class States:
    def get(self, e): return types.SimpleNamespace(state="idle")
hass = types.SimpleNamespace(states=States())

async def fake_call(h, e, method, timeout=0, **p):
    if method == "VideoLibrary.GetMovies":
        return {"movies": [
            {"file": "nfs://nas/Films (A-I)/Inception (2010)/Inception (2010).mkv", "playcount": 1, "resume": {"position": 0, "total": 0}, "lastplayed": "2026-11-23 21:00:00"},
            {"file": "nfs://nas/Films/Avatar (2009)/AVATAR (2009).mkv", "playcount": 1, "resume": {"position": 0, "total": 0}, "lastplayed": "2026-11-22 21:00:00"},
            {"file": "nfs://nas/x/Unknown.mkv", "playcount": 1, "resume": {}, "lastplayed": ""}]}
    return {"episodes": [
        {"file": "smb://nas/Séries/Dark/Season 1/Dark S01E01.mkv", "playcount": 1, "resume": {"position": 0, "total": 0}, "lastplayed": "2026-11-20 20:00:00"},
        {"file": "smb://nas/Séries/Dark/Season 1/Dark S01E02.mkv", "playcount": 0, "resume": {"position": 1200, "total": 3000}, "lastplayed": "2026-11-21 20:00:00"}]}
kodisync.kodi_call = fake_call

async def main():
    k = kodisync.KodiStatus(hass, lib, lambda: None)
    assert await k.async_sync()
    assert set(k.movies) == {"m1", "m2"} and k.movies["m1"]["w"] == 1, k.movies
    assert k.episodes["e12"] == {"w": 0, "p": 1200, "t": 3000, "l": "2026-11-21 20:00:00"}
    prog = k.show_progress(nodes["s1"])
    assert prog["watched"] == 1 and prog["total"] == 3 and not prog["all"], prog
    assert prog["next"]["id"] == "e12" and prog["next"]["label"] == "S01E02", prog  # in progress first
    # Inception watched after being added -> removed; Avatar added after it was watched -> kept; Dark not finished -> kept
    assert removed == ["m1"], removed
    # next episode when nothing in progress
    k.episodes = {"e11": {"w": 1}, "e12": {"w": 1}}
    assert k.show_progress(nodes["s1"])["next"]["label"] == "S02E01"
    k.episodes = {"e11": {"w": 1}, "e12": {"w": 1}, "e21": {"w": 1}}
    p = k.show_progress(nodes["s1"]); assert p["all"] and "next" not in p, p  # specials ignored
    # reset / watched / unwatched, sent to Kodi
    calls = []
    async def set_call(h, e, method, timeout=0, **p):
        calls.append((method, p))
        if method == "VideoLibrary.GetMovies": return {"movies": [{"movieid": 42, "file": "x/Inception (2010).mkv"}]}
        if method == "VideoLibrary.GetEpisodes": return {"episodes": [{"episodeid": 7, "file": "x/Dark S01E02.mkv"}]}
        return "OK"
    kodisync.kodi_call = set_call; player.kodi_call = set_call; kodisync.kodi_send = set_call
    nodes["m1"]["path"] = "Films/Inception (2010)"; nodes["s1"]["path"] = "Séries/Dark"
    k.movies = {"m1": {"w": 0, "p": 600, "t": 7000, "l": "2026-11-23 21:00:00"}}
    k._schedule = lambda *a, **kw: None
    await k.async_set("m1", None, "reset")
    assert calls[-1] == ("VideoLibrary.SetMovieDetails", {"movieid": 42, "resume": {"position": 0, "total": 0}}), calls[-1]
    assert "m1" not in k.movies
    await k.async_set("m1", None, "watched")
    assert calls[-1][1]["playcount"] == 1 and k.movies["m1"]["w"] == 1
    await k.async_set("m1", None, "unwatched")
    assert calls[-1][1]["playcount"] == 0 and "m1" not in k.movies
    k.episodes = {"e12": {"w": 0, "p": 1200, "t": 3000}}
    await k.async_set("s1", "e12", "reset")
    assert calls[-1] == ("VideoLibrary.SetEpisodeDetails", {"episodeid": 7, "resume": {"position": 0, "total": 0}}), calls[-1]
    assert "e12" not in k.episodes
    # library queries are read in pages of PAGE_SIZE (small kodi_call_method_result events)
    pages = []
    async def paged(h, e, method, timeout=0, limits=None, **p):
        pages.append(limits)
        rows = [{"file": f"f{i}.mkv"} for i in range(250)][limits["start"]:limits["end"]]
        return {"movies": rows, "limits": {"start": limits["start"], "end": limits["start"] + len(rows), "total": 250}}
    kodisync.kodi_call = paged
    got = await k._get_all("media_player.k", "VideoLibrary.GetMovies", "movies")
    assert len(got) == 250 and [p["start"] for p in pages] == [0, 100, 200], pages
    print("summary keys", sorted(k.summary()))
    await multi_box()
    print("OK")


# ---------------------------------------------------------------------------
# Several boxes, each with its own Kodi library: the most recent wins.
# ---------------------------------------------------------------------------

def movie(name, playcount=0, pos=0, total=0, last=""):
    return {"file": f"smb://nas/Films/{name}", "playcount": playcount,
            "resume": {"position": pos, "total": total}, "lastplayed": last}


async def multi_box():
    clock = {"now": dt.datetime(2026, 12, 15, 20, 0)}
    kodisync.dt_util.now = lambda: clock["now"]
    salon, pc, amis = "media_player.kodi_salon", "media_player.kodi_pc", "media_player.kodi_amis"
    on = {salon, pc}
    libs = {
        salon: {"movies": [movie("Inception (2010).mkv", playcount=1, last="2026-12-01 20:00:00")], "episodes": []},
        pc: {"movies": [movie("Inception (2010).mkv", pos=1800, total=8000, last="2026-12-05 21:00:00"),
                        movie("Avatar (2009).mkv", playcount=1, last="2026-11-10 20:00:00")], "episodes": []},
        amis: {"movies": [], "episodes": []},
    }
    reads = []

    async def call(h, entity, method, timeout=0, limits=None, **p):
        if method == "VideoLibrary.GetMovies" and "or" in p.get("filter", {}):
            reads.append(entity)
            return {"movies": list(libs[entity]["movies"]), "limits": {"total": len(libs[entity]["movies"])}}
        if method == "VideoLibrary.GetEpisodes" and "or" in p.get("filter", {}):
            return {"episodes": [], "limits": {"total": 0}}
        if method == "VideoLibrary.GetMovies":  # find_in_kodi
            name = p["filter"]["value"] if "filter" in p else ""
            return {"movies": [{"movieid": 1, "file": "smb://nas/Films/" + name}]}
        return "OK"

    kodisync.kodi_call = call
    kodisync.kodi_send = call
    player.kodi_call = call
    states = types.SimpleNamespace(get=lambda e: types.SimpleNamespace(state="idle" if e in on else "off"))
    h = types.SimpleNamespace(states=states)
    lib2 = types.SimpleNamespace(nodes=nodes, players=[salon, pc, amis], default_player=salon,
                                 entry=types.SimpleNamespace(entry_id="E2"),
                                 watchlists=types.SimpleNamespace(lists={}, set=lambda *a: None))
    changes = []
    k = kodisync.KodiStatus(h, lib2, lambda: changes.append(1))
    scheduled = []
    k._schedule = lambda delay, players=None: scheduled.append((delay, players and sorted(players)))

    # 1. both boxes on: Inception watched on the salon (1 Dec), restarted on the PC (5 Dec) -> in progress
    assert await k.async_sync()
    assert reads == [salon, pc], reads  # every box that is on, the default one first
    assert k.movies["m1"] == {"w": 0, "p": 1800, "t": 8000, "l": "2026-12-05 21:00:00"}, k.movies
    assert k.movies["m2"]["w"] == 1  # Avatar, only known by the PC
    assert set(k.summary()["sources"]) == {salon, pc}

    # 2. the PC is off: its last answer is kept
    on.discard(pc)
    reads.clear()
    libs[salon]["movies"] = [movie("Inception (2010).mkv", playcount=1, last="2026-12-01 20:00:00")]
    assert await k.async_sync()
    assert reads == [salon] and k.movies["m2"]["w"] == 1 and k.movies["m1"].get("p") == 1800, k.movies

    # 3. Inception finished later on the salon -> watched wins over the PC's older resume point
    libs[salon]["movies"] = [movie("Inception (2010).mkv", playcount=2, last="2026-12-10 22:00:00")]
    await k.async_sync()
    assert k.movies["m1"] == {"w": 1, "l": "2026-12-10 22:00:00"}, k.movies["m1"]

    # 4. marked unwatched in Kodi on the salon: it disappears from its answer -> « gone », dated now
    libs[salon]["movies"] = []
    await k.async_sync()
    assert "m:m1" in k.boxes[salon]["gone"] and "m1" not in k.movies, (k.boxes[salon], k.movies)

    # 5. only one box is read when asked (after playback stops on it)
    on.add(pc)
    reads.clear()
    await k.async_sync([pc])
    assert reads == [pc], reads
    assert "m1" not in k.movies  # the PC's resume point (5 Dec) is older than the « gone » mark

    # 6. changed from the Médiathèque: applied on every box that is on, and wins over boxes that are off
    clock["now"] = dt.datetime(2026, 12, 16, 9, 0)
    nodes["m2"]["path"] = "Films/Avatar (2009)"
    on.discard(pc)
    await k.async_set("m2", None, "unwatched")
    assert "m2" not in k.movies and k.manual["m:m2"]["w"] == 0, k.movies
    assert scheduled[-1] == (5, [salon]), scheduled
    await k.async_sync()
    assert "m2" not in k.movies  # the PC (off) still remembers it watched in November: older
    await k.async_set("m2", None, "watched")
    assert k.movies["m2"]["w"] == 1

    # 7. playback stops on a box -> that box is read first
    k2 = kodisync.KodiStatus(h, lib2, lambda: None)
    sched2 = []
    k2._schedule = lambda delay, players=None: sched2.append((delay, players))
    captured = {}
    h.bus = types.SimpleNamespace(async_listen=lambda ev, cb: captured.setdefault("cb", cb) and (lambda: None) or (lambda: None))
    kodisync.async_call_later = lambda *a: (lambda: None)
    k2.async_setup_triggers()
    old = types.SimpleNamespace(state="playing")
    new = types.SimpleNamespace(state="idle")
    captured["cb"](types.SimpleNamespace(data={"entity_id": pc, "old_state": old, "new_state": new}))
    assert sched2[-1] == (kodisync.AFTER_STOP_DELAY, [pc]), sched2
    k2.async_library_changed(amis)
    assert sched2[-1] == (kodisync.AFTER_CHANGE_DELAY, [amis]), sched2

    # 8. calls to _schedule add up until the timer runs
    k3 = kodisync.KodiStatus(h, lib2, lambda: None)
    timers = []
    kodisync.async_call_later = lambda hass, delay, fn: timers.append(fn) or (lambda: None)
    k3._schedule(20, [pc])
    k3._schedule(3, [amis])
    assert k3._pending_players == {pc, amis}
    k3._schedule(30)
    assert k3._pending_players is None  # every box

    # 9. stored data of 1.12.3 (one status, read from one box) is taken over
    k4 = kodisync.KodiStatus(h, lib2, lambda: None)
    k4._store.data = {"movies": {"m1": {"w": 1, "l": "2026-11-01 20:00:00"}}, "episodes": {},
                      "updated": "2026-11-02T10:00:00", "source": salon}
    await k4.async_load()
    assert k4.boxes[salon]["movies"]["m1"]["w"] == 1 and k4.movies["m1"]["w"] == 1, k4.boxes

    # 9b. library not loaded yet: no reading (it would mark everything « gone »)
    empty = types.SimpleNamespace(**{**vars(lib2), "nodes": {}})
    k5 = kodisync.KodiStatus(h, empty, lambda: None)
    reads.clear()
    assert not await k5.async_sync() and reads == []

    # 9c. the box that reports a change is found by its address
    assert kodisync._same_ip("192.168.5.31", "::ffff:192.168.5.31")
    assert not kodisync._same_ip("192.168.5.31", "192.168.5.32")
    assert not kodisync._same_ip("kodi-salon.local", "192.168.5.31")

    # 10. merge rule on its own
    m = kodisync.merge_entries
    assert m([{"w": 1, "l": "2026-01-01 10:00:00"}, {"w": 0, "p": 5, "t": 9, "l": "2026-02-01 10:00:00"}])["p"] == 5
    assert m([{"w": 1, "l": "2026-03-01 10:00:00"}, {"w": 0, "l": "2026-02-01 10:00:00"}])["w"] == 1
    assert m([{"w": 1, "l": "2026-01-01 10:00:00"}, {"w": 0, "l": "2026-02-01 10:00:00"}]) is None
    assert m([{"w": 1}, {"w": 0, "p": 3, "t": 9, "l": "2026-01-01 00:00:00"}])["p"] == 3  # no date = oldest
    print("multi-box OK")


asyncio.run(main())
