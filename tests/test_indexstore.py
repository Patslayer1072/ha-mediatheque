"""IndexStore: index kept in .cache (out of backups) or in .storage, with migration."""

import asyncio
import json
import os
import sys
import tempfile
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "custom_components"))


def stub(name, **attrs):
    mod = types.ModuleType(name)
    mod.__dict__.update(attrs)
    sys.modules[name] = mod
    return mod


STORES: dict[str, dict] = {}


class Store:
    def __init__(self, hass, version, key):
        self.key = key

    def __class_getitem__(cls, item):
        return cls

    async def async_load(self):
        return json.loads(json.dumps(STORES.get(self.key))) if self.key in STORES else None

    async def async_save(self, data):
        STORES[self.key] = json.loads(json.dumps(data))


def save_json(path, data, **k):
    with open(path, "w") as f:
        json.dump(data, f)


def load_json(path, default=None):
    with open(path) as f:
        return json.load(f)


stub("homeassistant")
stub("homeassistant.core", HomeAssistant=object, callback=lambda f: f, CALLBACK_TYPE=object)
stub("homeassistant.helpers")
stub("homeassistant.helpers.event", async_call_later=lambda *a: (lambda: None))
stub("homeassistant.helpers.json", save_json=save_json)
stub("homeassistant.helpers.storage", Store=Store)
stub("homeassistant.util")
stub("homeassistant.util.json", load_json=load_json)
pkg = types.ModuleType("mediatheque")
pkg.__path__ = [os.path.join(HERE, "..", "custom_components", "mediatheque")]
sys.modules["mediatheque"] = pkg
stub("mediatheque.const", DOMAIN="mediatheque", STORAGE_VERSION=1)
from mediatheque.indexstore import IndexStore  # noqa: E402


async def main():
    loop = asyncio.get_running_loop()
    hass = types.SimpleNamespace(async_add_executor_job=lambda f, *a: loop.run_in_executor(None, f, *a))
    cache = tempfile.mkdtemp()
    index = {"root": "/media/nas", "nodes": {"a": {"kind": "movie"}}}

    # 1. an older version kept everything in .storage -> moved to the cache
    STORES["mediatheque.E1"] = {"token": "tok", "last_scan": "2026-11-26T10:00:00", "index": index}
    store = IndexStore(hass, "E1", cache, in_backup=False)
    data = await store.async_load()
    assert data["index"] == index and data["token"] == "tok"
    assert "index" not in STORES["mediatheque.E1"], STORES["mediatheque.E1"]
    assert os.path.exists(store.path)

    # 2. reload from the cache
    data = await IndexStore(hass, "E1", cache, in_backup=False).async_load()
    assert data["index"] == index and data["token"] == "tok"

    # 3. option "include in backups" switched on -> back into .storage, cache file removed
    store = IndexStore(hass, "E1", cache, in_backup=True)
    data = await store.async_load()
    assert data["index"] == index
    assert STORES["mediatheque.E1"]["index"] == index and not os.path.exists(store.path)

    # 4. switched off again; broken cache file -> falls back to nothing (rescan)
    store = IndexStore(hass, "E1", cache, in_backup=False)
    await store.async_load()
    with open(store.path, "w") as f:
        f.write("{broken")
    data = await IndexStore(hass, "E1", cache, in_backup=False).async_load()
    assert "index" not in data, data
    print("indexstore ok")


asyncio.run(main())
