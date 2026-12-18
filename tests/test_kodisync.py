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
    kodisync.kodi_call = set_call; player.kodi_call = set_call
    nodes["m1"]["path"] = "Films/Inception (2010)"; nodes["s1"]["path"] = "Séries/Dark"
    k.movies = {"m1": {"w": 0, "p": 600, "t": 7000, "l": "2026-11-23 21:00:00"}}
    k._schedule = lambda d: None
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
    print("OK")
asyncio.run(main())
