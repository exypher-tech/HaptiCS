import asyncio
import math
from profiles import duration, item_id, strength
import ipaddress
import re
import socket
import time
from pathlib import Path

import psutil
from aiohttp import web

CFG = "gamestate_integration_haptics.cfg"
SUFFIX = Path("game/csgo/cfg")
DISCOVERY_PORT = 38765
PC_NAME = re.sub(r"[^a-zA-Z0-9_.-]", "-", socket.gethostname())[:63] or "PC"


class Discovery(asyncio.DatagramProtocol):
    def __init__(self, ip, port):
        self.port = port
        mask = next((a.netmask for entries in psutil.net_if_addrs().values()
                     for a in entries if a.address == ip and a.netmask), None)
        if not mask:
            raise ValueError("No subnet mask for this adapter")
        self.network = ipaddress.IPv4Network((ip, mask), strict=False)

    def connection_made(self, transport):
        self.transport = transport

    def datagram_received(self, data, addr):
        if ipaddress.IPv4Address(addr[0]) not in self.network:
            return
        match = re.fullmatch(rb"HAPTICS/1 FIND ([0-9a-f-]{36})", data)
        if match:
            nonce = match[1].decode("ascii")
            reply = f"HAPTICS/1 {nonce} {self.port} {PC_NAME}"
            self.transport.sendto(reply.encode("ascii"), addr)


def adapters():
    preferred = ""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 80))
            preferred = s.getsockname()[0]
        except OSError:
            pass
    return dict(sorted(((f"{name}  ·  {a.address}", a.address)
                        for name, entries in psutil.net_if_addrs().items()
                        for a in entries if a.family == socket.AF_INET
                        and not ipaddress.ip_address(a.address).is_loopback),
                       key=lambda item: item[1] != preferred))


def locate():
    import winreg
    roots = [Path("C:/Program Files (x86)/Steam")]
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as key:
            roots.insert(0, Path(winreg.QueryValueEx(key, "SteamPath")[0]))
    except OSError:
        pass
    for root in roots:
        libraries = [root]
        for folder in ("steamapps", "config"):
            try:
                vdf = (root / folder / "libraryfolders.vdf").read_text(encoding="utf8")
                libraries.extend(Path(p.replace("\\\\", "\\")) for p in
                                 re.findall(r'"path"\s*"([^"]+)"', vdf))
            except OSError:
                continue
        for lib in libraries:
            base = lib / "steamapps"
            name = "Counter-Strike Global Offensive"
            manifest = base / "appmanifest_730.acf"
            if manifest.exists():
                match = re.search(r'"installdir"\s*"([^"]+)"', manifest.read_text(encoding="utf8"))
                if match:
                    name = match[1]
            path = base / "common" / name
            if (path / SUFFIX).is_dir():
                return str(path)
    return ""


def configure(folder, port, remove=False):
    path = Path(folder) / SUFFIX / CFG
    if not folder or not path.parent.is_dir():
        raise ValueError("Select the CS2 installation folder containing game/csgo/cfg.")
    if remove:
        path.unlink(missing_ok=True)
    else:
        path.write_text(f'''"HaptiCS"
{{
    "uri" "http://127.0.0.1:{port}/gsi"
    "timeout" "2.0"
    "buffer" "0.0"
    "throttle" "0.01"
    "heartbeat" "2.0"
    "data"
    {{
        "provider" "1"
        "player_id" "1"
        "player_state" "1"
        "player_weapons" "1"
        "player_position" "1"
        "round" "1"
    }}
}}
''', encoding="ascii")
    return str(path)


class Detector:
    def __init__(self):
        self.last = None
        self.motion = None
        self.jump_time = -1
        self.last_shot = None

    def ascent(self, position, now):
        previous, self.motion = self.motion, None
        try:
            x, y, z = map(float, position.split(","))
            if not all(map(math.isfinite, (x, y, z))):
                return False
        except (AttributeError, ValueError):
            return False
        self.motion = (now, z, 0)
        if previous is None:
            return False
        t, height, rise = previous
        dt, dz = now - t, z - height
        if 0 < dt <= .22 and 85 < dz / dt < 370 and dz < 55:
            self.motion = (now, z, rise + dz)
            if rise > 0 and rise + dz >= 25 and now - self.jump_time > .6:
                self.jump_time = now
                return True
        return False

    def feed(self, data, now=None):
        now = time.monotonic() if now is None else now
        old, self.last = self.last, None
        player = data.get("player") or {}
        uid = player.get("steamid")
        hp = player.get("state", {}).get("health")
        phase = data.get("round", {}).get("phase")
        if (not uid or uid != data.get("provider", {}).get("steamid")
                or player.get("activity", "playing") != "playing"
                or type(hp) is not int or hp < 0):
            self.motion = None
            return []
        damage = ([dict(kind="damage", count=2, ms=65)]
                  if old and old[0] == uid and hp < old[1] else [])
        if hp == 0 or phase not in (None, "live"):
            self.motion = None
            return damage
        held = next((item_id(v.get("name")) for v in player.get("weapons", {}).values()
                     if v.get("state") in ("active", "reloading")), "other")
        active = [(k, w) for k, w in player.get("weapons", {}).items()
                  if w.get("state") == "active" and type(w.get("ammo_clip")) is int
                  and w["ammo_clip"] >= 0 and w.get("name")
                  and w.get("type") not in ("Grenade", "Knife", "C4")]
        gun = None
        if len(active) == 1:
            slot, w = active[0]
            gun = (slot, w["name"], w.get("ammo_reserve"), w["ammo_clip"])
        self.last = (uid, hp, gun)
        reset = not old or old[0] != uid or hp > old[1]
        if reset:
            self.motion = None
        jump = self.ascent(player.get("position"), now)
        if reset:
            self.last_shot = None
            return []
        events = [dict(kind="jump", count=1, ms=50)] if jump else []
        prev = old[2]
        if not gun or not prev or gun[:3] != prev[:3] or gun[3] > prev[3]:
            self.last_shot = None
        elif gun[3] < prev[3]:
            ms = duration(held, w.get("type"))
            count = prev[3] - gun[3]
            sustained = count > 1 or (self.last_shot is not None and now - self.last_shot <= .25)
            self.last_shot = now
            events.append(dict(kind="fire", count=count, ms=ms, item=held, sustained=sustained))
        return events + damage


class Hub:
    def __init__(self, report, profiles=None):
        self.report = report
        self.profiles = profiles or {}
        self.clients = {}
        self.runners = []
        self.discovery = None
        self.detector = Detector()
        self.seen = 0
        self.lock = asyncio.Lock()

    async def start(self, ip, port):
        try:
            for host, route in [("127.0.0.1", web.post("/gsi", self.receive)),
                                (ip, web.get("/haptics", self.connect))]:
                app = web.Application(client_max_size=262144)
                app.add_routes([route])
                runner = web.AppRunner(app, access_log=None, shutdown_timeout=1)
                await runner.setup()
                self.runners.append(runner)
                await web.TCPSite(runner, host, port).start()
        except Exception:
            await self.stop()
            raise
        if not ipaddress.ip_address(ip).is_loopback:
            try:
                protocol = Discovery(ip, port)
                self.discovery, _ = await asyncio.get_running_loop().create_datagram_endpoint(
                    lambda: protocol, local_addr=("0.0.0.0", DISCOVERY_PORT))
                self.report("log", f"On your phone, tap {PC_NAME} to connect.")
            except (OSError, ValueError) as exc:
                self.report("log", f"Discovery unavailable ({exc}). Enter the address manually.")

    async def stop(self):
        if self.discovery:
            self.discovery.close()
            self.discovery = None
        for ws in list(self.clients):
            await ws.close()
        for runner in reversed(self.runners):
            await runner.cleanup()
        self.runners.clear()

    async def connect(self, request):
        if "Origin" in request.headers:
            raise web.HTTPForbidden()
        ws = web.WebSocketResponse(heartbeat=10, max_msg_size=1024)
        await ws.prepare(request)
        self.clients[ws] = request.remote
        self.report("devices", list(self.clients.values()))
        try:
            async for _ in ws:
                break
        finally:
            self.clients.pop(ws, None)
            self.report("devices", list(self.clients.values()))
        return ws

    async def broadcast(self, event):
        event = event.copy()
        item = event.pop("item", "")
        sustained = event.pop("sustained", False)
        preview = event.pop("preview", None)
        if event["kind"] == "damage" or (event["kind"] == "fire" and (sustained or event["count"] > 1)):
            percent = 100
        else:
            percent = preview or strength(self.profiles, item, event["kind"])
        event = dict(event, power=(255 * percent + 50) // 100)
        self.report("log", f"{event['kind'].title()} × {event['count']}")
        async def send(ws):
            try:
                await asyncio.wait_for(ws.send_json(event), .25)
            except (OSError, RuntimeError, asyncio.TimeoutError):
                await ws.close()
        await asyncio.gather(*(send(ws) for ws in list(self.clients)))

    async def receive(self, request):
        try:
            data = await request.json()
            async with self.lock:
                now = time.monotonic()
                if now - self.seen > 6:
                    self.detector.last = None
                events = self.detector.feed(data, now)
                self.report("position", self.detector.motion is not None)
                self.seen = now
                self.report("gsi", now)
                for event in events:
                    await self.broadcast(event)
        except (ValueError, TypeError, AttributeError, KeyError):
            self.detector.last = None
            raise web.HTTPBadRequest()
        return web.Response()
