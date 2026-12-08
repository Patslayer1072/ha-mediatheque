"""Player.Open confirmation: lost answer but playback started, or refused."""
import asyncio, os, sys, types
sys.path.insert(0, os.path.dirname(__file__))
import test_player  # noqa: F401  (installs the HA stubs)
from mediatheque import player

class Bus:
    def __init__(self): self.l = []
    def async_listen(self, t, cb):
        self.l.append((t, cb)); return lambda: self.l.remove((t, cb))
    def fire(self, t, data):
        for tt, cb in list(self.l):
            if tt == t: cb(types.SimpleNamespace(data=data))

class Hass:
    def __init__(self, behaviour):
        self.loop = asyncio.get_running_loop(); self.bus = Bus(); self.behaviour = behaviour
        self.services = types.SimpleNamespace(async_call=self.call)
    def async_create_background_task(self, coro, name): return self.loop.create_task(coro)
    async def call(self, domain, service, data, blocking=False):
        b = self.behaviour
        if b == "lost":  # playback starts, websocket dies, answer = failure after a long time
            await asyncio.sleep(0.05)
            self.bus.fire("state_changed", {"entity_id": data["entity_id"], "new_state": types.SimpleNamespace(state="playing")})
            await asyncio.sleep(5)
            self.bus.fire(player.EVENT_KODI_RESULT, {"entity_id": data["entity_id"], "result_ok": False, "result": None, "input": {"method": "Player.Open"}})
        elif b == "refused":
            self.bus.fire(player.EVENT_KODI_RESULT, {"entity_id": data["entity_id"], "result_ok": False, "result": "File not found", "input": {"method": "Player.Open"}})
        elif b == "ok":
            self.bus.fire(player.EVENT_KODI_RESULT, {"entity_id": data["entity_id"], "result_ok": True, "result": "OK", "input": {"method": "Player.Open"}})

async def main():
    player.OPEN_TIMEOUT = 0.5
    import time
    t = time.time(); await player._open(Hass("lost"), "media_player.k", {"movieid": 1}); assert time.time() - t < 0.4
    await player._open(Hass("ok"), "media_player.k", {"movieid": 1})
    try:
        await player._open(Hass("refused"), "media_player.k", {"movieid": 1}); raise SystemExit("should fail")
    except player.PlayError as e:
        assert "File not found" in str(e), e; print("refus:", e)
    for t in asyncio.all_tasks():
        if t is not asyncio.current_task(): t.cancel()
    print("OK")
asyncio.run(main())
