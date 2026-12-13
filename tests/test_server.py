import asyncio
import socket
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
from pathlib import Path

from aiohttp import ClientSession

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Server (PC)"))
import profiles
from server import Detector, Discovery, Hub, PC_NAME, configure, SUFFIX, CFG


class DiscoveryTests(unittest.TestCase):
    def test_local_queries_only(self):
        adapter = Mock(address="192.168.1.2", netmask="255.255.255.0")
        with patch("server.psutil.net_if_addrs", return_value={"wifi": [adapter]}):
            discovery = Discovery(adapter.address, 9988)
        transport = Mock()
        discovery.connection_made(transport)
        nonce = "a1234567-1234-1234-1234-123456789abc"
        query = f"HAPTICS/1 FIND {nonce}".encode()
        phone = ("192.168.1.15", 55123)
        discovery.datagram_received(query, ("192.168.2.15", 55123))
        discovery.datagram_received(b"bad query", phone)
        transport.sendto.assert_not_called()
        discovery.datagram_received(query, phone)
        transport.sendto.assert_called_once_with(f"HAPTICS/1 {nonce} 9988 {PC_NAME}".encode(), phone)


def sample(clip, name="weapon_ak47", hp=100, state="active", uid="1", reserve=90):
    return {"provider": {"steamid": "1"}, "round": {"phase": "live"},
            "player": {"steamid": uid, "state": {"health": hp},
                       "weapons": {"weapon_0": {"name": name, "state": state,
                                                "ammo_clip": clip, "ammo_reserve": reserve}}}}


class DetectorTests(unittest.TestCase):
    def test_jump(self):
        d = Detector()
        frame = sample(12)
        for i, z in enumerate([0, 14, 27, 38, 45, 33, 0]):
            frame["player"]["position"] = f"0, 0, {z}"
            events = d.feed(frame, 10 + i * .06)
            self.assertEqual([e["kind"] for e in events], ["jump"] if i == 2 else [])
        self.assertEqual(d.feed(sample(12)), [])
        self.assertIsNone(d.motion)

    def test_grenade(self):
        d = Detector()
        for hp in [100, 85]:
            frame = sample(hp-85, "weapon_hegrenade", hp)
            frame["player"]["weapons"]["weapon_0"]["type"] = "Grenade"
            events = d.feed(frame)
        self.assertEqual(events, [dict(kind="damage", count=2, ms=65)])
        self.assertNotIn("hegrenade", profiles.GUNS)
        self.assertEqual(profiles.matches("high explosive"), ["hegrenade"])
        self.assertEqual(profiles.matches("glock18"), ["glock"])
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "profiles.json"
            profiles.save({"hegrenade.damage": 98}, path)
            self.assertEqual(profiles.strength(profiles.load(path), "hegrenade", "damage"), 100)
            profiles.save({}, path)
            self.assertEqual(profiles.strength(profiles.load(path), "hegrenade", "damage"), 100)

    def test_transitions(self):
        d = Detector()
        for frame in (sample(30), sample(8, "weapon_deagle"), sample(7, state="reloading"),
                      sample(30), {}, sample(9), sample(8, uid="2"),
                      sample(6), sample(5, reserve=60), sample(30, reserve=60),
                      sample(30, reserve=60), {}, sample(1)):
            self.assertEqual(d.feed(frame), [])
        self.assertEqual(d.feed(sample(0))[0]["count"], 1)

    def test_sustained_fire(self):
        d = Detector()
        d.feed(sample(30), 1)
        self.assertFalse(d.feed(sample(29), 1.1)[0]["sustained"])
        self.assertEqual(d.feed(sample(29), 1.15), [])
        self.assertTrue(d.feed(sample(28), 1.2)[0]["sustained"])
        self.assertFalse(d.feed(sample(27), 2)[0]["sustained"])
        self.assertEqual(d.feed(sample(30), 2.05), [])
        self.assertFalse(d.feed(sample(29), 2.1)[0]["sustained"])
        self.assertTrue(d.feed(sample(26), 3)[0]["sustained"])
        self.assertEqual(d.feed(sample(10, "weapon_mp9"), 3.05), [])
        self.assertFalse(d.feed(sample(9, "weapon_mp9"), 3.1)[0]["sustained"])

    def test_fatal_damage(self):
        d = Detector()
        d.feed(sample(20))
        death = sample(0, hp=0)
        death["round"]["phase"] = "over"
        self.assertEqual(d.feed(death), [dict(kind="damage", count=2, ms=65)])
        self.assertEqual(d.feed(death), [])
        self.assertEqual(d.feed(sample(10)), [])

    def test_damage(self):
        d = Detector()
        d.feed(sample(20))
        self.assertEqual([e["kind"] for e in d.feed(sample(19, hp=70))], ["fire", "damage"])
        self.assertEqual(d.feed(sample(19, hp=70)), [])

    def test_config(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / SUFFIX / CFG
            path.parent.mkdir(parents=True)
            configure(temp, 8765)
            self.assertIn("127.0.0.1:8765/gsi", path.read_text())
            configure(temp, 8765, True)
            self.assertFalse(path.exists())


class Integration(unittest.IsolatedAsyncioTestCase):
    async def test_delivery(self):
        hub = Hub(lambda *_: None)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        await hub.start("127.0.0.2", port)
        self.addAsyncCleanup(hub.stop)
        with self.assertRaises(OSError):
            await Hub(lambda *_: None).start("127.0.0.2", port)
        async with ClientSession() as client:
            url = f"ws://127.0.0.2:{port}/haptics"
            async with client.ws_connect(url) as a, client.ws_connect(url) as b:
                for data in (sample(30), sample(27), sample(30), sample(7, "weapon_deagle"),
                             sample(6, "weapon_deagle")):
                    async with client.post(f"http://127.0.0.1:{port}/gsi", json=data) as response:
                        self.assertEqual(response.status, 200)
                await hub.broadcast(dict(kind="test", count=2, ms=100))
                for ws in (a, b):
                    events = [await asyncio.wait_for(ws.receive_json(), 2) for _ in range(3)]
                    self.assertEqual([(e["kind"], e["count"]) for e in events],
                                     [("fire", 3), ("fire", 1), ("test", 2)])
                    self.assertNotEqual(events[0]["ms"], events[1]["ms"])
                    self.assertEqual([e["power"] for e in events], [255, 230, 255])
                hub.profiles = {"glock.fire": 70, "glock.damage": 98, ".jump": 80}
                for clip in (12, 11):
                    frame = sample(clip, "weapon_glock")
                    frame["player"]["weapons"]["weapon_0"]["type"] = "Pistol"
                    async with client.post(f"http://127.0.0.1:{port}/gsi", json=frame) as response:
                        self.assertEqual(response.status, 200)
                shot = await asyncio.wait_for(a.receive_json(), 2)
                self.assertEqual((shot["power"], shot["ms"]), (179, 45))
                await hub.broadcast(dict(kind="fire", item="glock", count=1, ms=45, sustained=True))
                self.assertEqual(await a.receive_json(), dict(kind="fire", count=1, ms=45, power=255))
                async with client.post(f"http://127.0.0.1:{port}/gsi", json=sample(0, "weapon_glock", hp=0)) as response:
                    self.assertEqual(response.status, 200)
                self.assertEqual(await a.receive_json(), dict(kind="damage", count=2, ms=65, power=255))
                await hub.broadcast(dict(kind="jump", count=1, ms=50))
                self.assertEqual((await a.receive_json())["power"], 204)


if __name__ == "__main__":
    unittest.main()
