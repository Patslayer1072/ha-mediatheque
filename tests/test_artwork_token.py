"""Artwork token: rotation (box revoked, options) and signed URL in mediatheque_new_media."""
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


SIGNED = []
def async_sign_path(hass, path, expiration, *, refresh_token_id=None, use_content_user=False):
    SIGNED.append((path, expiration, use_content_user))
    return path + "&authSig=SIG"


import datetime as dt
stub("homeassistant.helpers.storage", Store=Store)
stub("homeassistant.helpers.event", async_call_later=lambda *a: (lambda: None), async_track_time_interval=lambda *a: (lambda: None))
stub("homeassistant.helpers.dispatcher", async_dispatcher_send=lambda *a: None)
stub("homeassistant.helpers.json", save_json=lambda *a, **k: None)
stub("homeassistant.util"); stub("homeassistant.util.dt", utcnow=lambda: dt.datetime(2026, 12, 18, tzinfo=dt.timezone.utc), now=dt.datetime.now, parse_datetime=dt.datetime.fromisoformat)
stub("homeassistant.util.json", load_json=lambda *a, **k: None)
stub("homeassistant.config_entries", ConfigEntry=object)
stub("homeassistant.core", CALLBACK_TYPE=object)
stub("homeassistant.components"); stub("homeassistant.components.http")
stub("homeassistant.components.http.auth", async_sign_path=async_sign_path)
from mediatheque import library  # noqa: E402

lib = library.MediathequeLibrary.__new__(library.MediathequeLibrary)
lib.hass = object()
lib.entry = types.SimpleNamespace(entry_id="E1")
lib.token = "old-token"
lib.revision = 0
lib._flat = None
lib._store = Store()
lib.index = {"root": "/media", "nodes": {}}
lib.last_scan = None
notified = []
lib._notify = lambda: notified.append(1)
lib.version_tag = lambda node: "v1"
node = {"id": "m1", "art": {"poster": "poster.jpg"}}

# panel / Kodi boxes: URL with the current token
assert lib.image_url(node, "poster", 480).endswith("?v=v1&w=480&t=old-token"), lib.image_url(node, "poster", 480)

# event: signed for 24 h, without the token
url = lib.signed_image_url(node, "poster", 480)
assert "old-token" not in url and "t=" not in url.split("?")[1].replace("authSig", ""), url
path, expiration, content_user = SIGNED[-1]
assert expiration <= dt.timedelta(hours=24) and content_user, SIGNED[-1]
assert path == "/api/mediatheque/img/E1/m1/poster?v=v1&w=480" or path.endswith("/E1/m1/poster?v=v1&w=480"), path

# rotation: new token, saved, panel told to reload
lib.rotate_token()
assert lib.token != "old-token" and len(lib.token) >= 32, lib.token
assert lib._store.data["token"] == lib.token
assert lib.revision == 1 and notified == [1]
assert "old-token" not in lib.image_url(node, "poster")
print("OK")
