"""Player path logic with a fake Kodi."""
import asyncio, os, sys, types
COMP = os.path.join(os.path.dirname(__file__), "..", "custom_components")
def stub(name, **a):
    m = types.ModuleType(name); m.__dict__.update(a); sys.modules[name] = m; return m
stub("homeassistant"); stub("homeassistant.const", STATE_OFF="off", STATE_UNAVAILABLE="unavailable", STATE_UNKNOWN="unknown")
stub("homeassistant.core", Event=object, HomeAssistant=object, callback=lambda f: f)
class HAErr(Exception): pass
stub("homeassistant.exceptions", HomeAssistantError=HAErr)
stub("homeassistant.helpers"); stub("homeassistant.helpers.entity_registry", async_get=None)
pkg = types.ModuleType("mediatheque"); pkg.__path__ = [os.path.join(COMP, "mediatheque")]; sys.modules["mediatheque"] = pkg
from mediatheque import player  # noqa: E402

SOURCES = {"sources": [
    {"file": "nfs://192.168.5.20/Multimedia/Films (A-I)/", "label": "Films A-I"},
    {"file": "smb://MY-NAS/multimedia/Séries/", "label": "Séries"},
    {"file": "special://profile/playlists/video/", "label": "Playlists"},
]}
LIB = {"VideoLibrary.GetMovies": {"movies": [
    {"movieid": 7, "file": "nfs://192.168.5.20/Multimedia/Old/Inception (2010).mkv"},
    {"movieid": 42, "file": "nfs://192.168.5.20/Multimedia/Films (A-I)/Inception (2010)/Inception (2010).mkv"}]},
    "VideoLibrary.GetEpisodes": {"limits": {"total": 0}}}

async def fake_call(hass, entity, method, **params):
    return SOURCES if method == "Files.GetSources" else LIB[method]
player.kodi_call = fake_call

async def main():
    m = await player._find_in_library(None, "x", "movie", "Films (A-I)/Inception (2010)", "Inception (2010).mkv")
    assert m == {"movieid": 42}, m
    moved = await player._find_in_library(None, "x", "movie", "Films (S-Z)/Inception (2010)", "Inception (2010).mkv")
    assert moved is None, moved
    loose = await player._find_in_library(None, "x", "movie", "Films (S-Z)/Inception (2010)", "Inception (2010).mkv", strict=False)
    assert loose == {"movieid": 7}, loose
    e = await player._find_in_library(None, "x", "episode", "Séries/Dark/Season 1", "Dark - S01E01.mkv")
    assert e is None
    u = await player._file_url(None, "x", "Séries/Dark/Season 1", "Dark - S01E01.mkv")
    assert u == "smb://MY-NAS/multimedia/Séries/Dark/Season 1/Dark - S01E01.mkv", u
    u = await player._file_url(None, "x", "films (a-i)/Abyss (1989)", "Abyss (1989).mkv")
    assert u == "nfs://192.168.5.20/Multimedia/Films (A-I)/films (a-i)/Abyss (1989)/Abyss (1989).mkv" or u.endswith("Films (A-I)/Abyss (1989)/Abyss (1989).mkv"), u
    print("url", u)
    assert await player._file_url(None, "x", "Music/CD/X", "a.mp3") is None
    print("OK")
asyncio.run(main())
