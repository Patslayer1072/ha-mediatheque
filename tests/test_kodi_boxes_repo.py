"""Kodi boxes (pairing, keys) and the Kodi repository served by Home Assistant."""
import datetime
import io
import os
import sys
import tempfile
import types
import zipfile
from xml.etree import ElementTree

COMP = os.path.join(os.path.dirname(__file__), "..", "custom_components")


def stub(name, **attrs):
    mod = sys.modules.get(name) or types.ModuleType(name)
    mod.__dict__.update(attrs)
    sys.modules[name] = mod
    return mod


class _Store:
    def __init__(self, *a, **k):
        pass


stub("homeassistant")
stub("homeassistant.core", HomeAssistant=object, callback=lambda f: f)
stub("homeassistant.helpers")
stub("homeassistant.helpers.storage", Store=_Store)
stub("homeassistant.util")
stub("homeassistant.util.dt", utcnow=lambda: datetime.datetime.now(datetime.timezone.utc))
stub("homeassistant.components")
stub("homeassistant.components.http", HomeAssistantView=object)
stub("aiohttp")
stub("aiohttp.web", Request=object, Response=object, StreamResponse=object)
sys.modules["aiohttp"].web = sys.modules["aiohttp.web"]
pkg = types.ModuleType("mediatheque")
pkg.__path__ = [os.path.join(COMP, "mediatheque")]
sys.modules.setdefault("mediatheque", pkg)
stub("mediatheque.const", DOMAIN="mediatheque", VERSION="1.11.0")

from mediatheque import kodiboxes, kodirepo  # noqa: E402

# --- pairing --------------------------------------------------------------
boxes = kodiboxes.KodiBoxes(None, "e")
start = boxes.start_pair("KODI-SALON", "192.168.5.31")
assert len(start["code"]) == 6 and start["code"].isdigit()
assert boxes.pair_status(start["pair_id"], "wrong")["status"] == "expired"
assert boxes.pair_status(start["pair_id"], start["secret"]) == {"status": "pending", "code": start["code"]}
assert boxes.pending_requests() == [{"code": start["code"], "name": "KODI-SALON", "address": "192.168.5.31"}]
assert boxes.approve("000000" if start["code"] != "000000" else "111111") is None
box = boxes.approve(" %s %s " % (start["code"][:3], start["code"][3:]), "u1")  # spaces are fine
assert box["name"] == "KODI-SALON" and box["user_id"] == "u1"
status = boxes.pair_status(start["pair_id"], start["secret"])
assert status["status"] == "approved" and status["key"].startswith("mtk_")
key = status["key"]
assert boxes.pair_status(start["pair_id"], start["secret"])["status"] == "expired"  # key given once
assert key not in str(boxes.boxes)  # only the hash is stored
assert boxes.authenticate(key)["id"] == box["id"]
assert boxes.authenticate(key + "x") is None and boxes.authenticate(None) is None
assert boxes.authenticate("Bearer-like-token") is None
for i in range(12):
    boxes.start_pair(f"b{i}")
assert len(boxes.pending) == kodiboxes.MAX_PENDING
assert boxes.remove([box["id"]]) == 1 and boxes.authenticate(key) is None

# --- repository -------------------------------------------------------------
folder = tempfile.mkdtemp()


def make_zip(addon_id, version, extra=None):
    path = os.path.join(folder, f"{addon_id}-{version}.zip")
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr(f"{addon_id}/addon.xml",
                    f'<?xml version="1.0" encoding="UTF-8"?>\n<addon id="{addon_id}" version="{version}" name="x"></addon>\n')
        for name, data in (extra or {}).items():
            zf.writestr(f"{addon_id}/{name}", data)


make_zip("plugin.video.mediatheque", "1.2.1")
make_zip("plugin.video.mediatheque", "1.3.0", {"icon.png": b"PNG"})
make_zip("skin.mediatheque", "1.1.0", {"resources/fanart.jpg": b"JPG"})
repo = kodirepo.KodiRepository(folder)
base = "http://192.168.5.50:8123/api/mediatheque/repo/"
text, md5 = repo.index(base)
root = ElementTree.fromstring(text.encode("utf-8"))
found = {a.get("id"): a.get("version") for a in root}
assert found == {"plugin.video.mediatheque": "1.3.0", "skin.mediatheque": "1.1.0", "repository.mediatheque": "1.11.0"}, found
datadir = root.find(".//datadir")
assert datadir.text == base and datadir.get("zip") == "true"
assert len(md5) == 32
with zipfile.ZipFile(io.BytesIO(repo.repository_zip(base))) as zf:
    names = zf.namelist()
    assert "repository.mediatheque/addon.xml" in names and "repository.mediatheque/icon.png" in names
    assert base in zf.read("repository.mediatheque/addon.xml").decode()
assert repo.asset("plugin.video.mediatheque", "icon.png") == b"PNG"
assert repo.asset("skin.mediatheque", "fanart.jpg") == b"JPG"
assert repo.find("plugin.video.mediatheque").path.endswith("1.3.0.zip")
page = repo.page(base)
assert "repository.mediatheque-1.11.0.zip" in page and "skin.mediatheque-1.1.0.zip" in page
print("OK")

# the repository zip is served from a file (byte ranges for Kodi's zip://)
p1 = repo.repository_zip_path(base)
assert os.path.isfile(p1) and repo.repository_zip_path(base) == p1
assert repo.repository_zip_path("http://autre:8123/api/mediatheque/repo/") != p1
with zipfile.ZipFile(p1) as zf:
    assert base in zf.read("repository.mediatheque/addon.xml").decode()
print("OK zip file")
assert 'href="addons.xml"' in page and 'href="addons.xml.md5"' in page  # Kodi's directory cache
print("OK page")
