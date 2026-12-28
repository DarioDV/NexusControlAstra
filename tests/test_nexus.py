import json
import re
import tempfile
import unittest
from ipaddress import ip_interface
from pathlib import Path
from unittest.mock import Mock, patch

from modules import commands, hardware, security
from modules.configuration import Configuration, ROOT, validate

try:
    from main import make_apps
except ModuleNotFoundError as e:
    if e.name not in ("flask", "waitress"):
        raise
    make_apps = None


class Files(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(dir=ROOT)
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "config.json"
        self.path.write_bytes((ROOT / "config.example.json").read_bytes())
        self.config = Configuration(self.path)

    def test_read(self):
        self.assertEqual(len(self.config.public), 4)
        self.assertEqual(self.config.refresh().version, 1)
        self.assertNotIn("path", json.dumps(self.config.public))

    def test_invalid_reload(self):
        self.path.write_text("{")
        self.config.stamp = None
        self.assertTrue(self.config.refresh().error)
        self.assertEqual(self.config.version, 1)

    def test_validation(self):
        for key, bad in [("port",5051), ("interval",0), ("columns",True), ("profiles",[])]:
            with self.assertRaises(ValueError):
                validate({**self.config.data, key:bad})

    def test_save(self):
        self.config.save({**self.config.data, "interval":11})
        self.assertEqual(Configuration(self.path).data["interval"], 11)
        self.config.save(restore=True)
        self.assertEqual(self.config.data["interval"], 5)

    def test_missing(self):
        with patch.object(commands, "resolve", return_value=None):
            public, actions = commands.prepare(self.config.data)
        self.assertFalse(public[0]["buttons"][1]["enabled"])
        self.assertNotIn("gaming-steam",actions)

    @patch("modules.commands.subprocess.Popen")
    def test_arguments(self, popen):
        commands.launch(dict(type="application",args=["one two"]), "app.exe")
        self.assertEqual(popen.call_args.args[0],["app.exe","one two"])
        self.assertFalse(popen.call_args.kwargs["shell"])


class Sensors(unittest.TestCase):
    def test_wmi_temperatures(self):
        readings = [Mock(Identifier=identifier, Name=name, Value=value) for identifier, name, value in [
            ("/amdcpu/0/temperature/1", "Package", 55),
            ("/gpu-nvidia/0/temperature/1", "Memory", 80),
            ("/ram/0/temperature/1", "DIMM A", 38),
            ("/ram/1/temperature/1", "DIMM B", 41.5),
            ("/ram/2/temperature/1", "DIMM C", None)]]
        self.assertEqual(hardware.wmi_values(readings), (55, 41.5))
        self.assertEqual(hardware.wmi_values(readings[:2]), (55, None))

    def test_afterburner_entries(self):
        import struct
        data = bytearray(1324*3)
        for i, sample in enumerate([(83, 0, 2), (54, 1, 128), (48, 0xffffffff, 128)]):
            struct.pack_into("<f12xII", data, 1324*i+1300, *sample)
        self.assertIsNone(hardware.cpu_from_entries(data, 0, 1, 1324))
        self.assertEqual(hardware.cpu_from_entries(data, 0, 2, 1324), 54)
        self.assertEqual(hardware.cpu_from_entries(data, 0, 3, 1324), 48)

    def test_network(self):
        self.assertEqual(hardware.rates((0,0),(2048,4096),2),(1,2))
        self.assertEqual(hardware.rates((1,1),(0,0),1),(None,None))

    def test_gpu(self):
        with patch.dict("sys.modules", {"pynvml":None}):
            self.assertEqual(hardware.GPU().read(), {})

    @patch("modules.hardware.afterburner_cpu", return_value=None)
    @patch("modules.hardware.temperature",side_effect=OSError)
    def test_sensors(self, temp, afterburner):
        gpu = Mock()
        gpu.read.return_value = {}
        p = Mock()
        p.virtual_memory.side_effect = OSError
        device = hardware.Hardware("LAN", p, gpu)
        result = device.snapshot(5,True)
        self.assertIsNone(result["cpuTemp"])
        self.assertIsNone(result["ramTemp"])
        self.assertIsNone(result["ram"])

    def test_cache(self):
        gpu = Mock()
        gpu.read.return_value = {}
        device = hardware.Hardware("LAN", Mock(), gpu)
        self.assertIs(device.snapshot(5),device.snapshot(5))
        gpu.read.assert_called_once()


class Security(unittest.TestCase):
    def test_lan(self):
        network = ip_interface("192.168.1.1/24").network
        self.assertTrue(security.allowed("192.168.1.123",network))
        self.assertFalse(security.allowed("192.168.2.25",network))

    @patch("builtins.print")
    def test_auth(self, output):
        auth = security.Pairing()
        pin = auth.pin
        token, status = auth.pair(pin)
        self.assertEqual(status,202)
        self.assertIsNone(auth.csrf(token))
        self.assertFalse(auth.renew())
        self.assertTrue(auth.decide(auth.pending_code(token)))
        self.assertFalse(auth.renew())
        self.assertTrue(auth.csrf(token))
        self.assertEqual(auth.pair(pin)[1],409)
        auth.revoke()
        self.assertFalse(auth.csrf(token))

    @patch("builtins.print")
    def test_exclusive(self, output):
        from concurrent.futures import ThreadPoolExecutor
        auth = security.Pairing()
        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(auth.pair, [auth.pin]*2))
        self.assertEqual(sorted(status for _, status in results), [202,409])
        token = next(t for t, status in results if status == 202)
        code = auth.pending_code(token)
        self.assertIsNone(auth.pending_code("other"))
        auth.revoke()
        self.assertFalse(auth.decide(code))
        self.assertFalse(auth.csrf(token))

    @patch("builtins.print")
    def test_denial_and_timeout(self, output):
        auth = security.Pairing()
        for answer in ("N", "", "invalid"):
            token, _ = auth.pair(auth.pin)
            code = auth.pending_code(token)
            self.assertFalse(auth.decide(answer))
            self.assertFalse(auth.decide(code))
            self.assertIsNone(auth.csrf(token))
            self.assertTrue(auth.renew())
        token, _ = auth.pair(auth.pin)
        code = auth.pending_code(token)
        with patch("modules.security.monotonic", return_value=auth.pending[2]):
            self.assertFalse(auth.decide(code))
        self.assertTrue(auth.renew())

    @patch("builtins.print")
    def test_limit(self, output):
        auth = security.Pairing()
        for _ in range(5):
            self.assertEqual(auth.pair("bad")[1],403)
        self.assertEqual(auth.pair("bad")[1],429)

    @patch("builtins.print")
    def test_expiry(self, output):
        auth = security.Pairing()
        auth.deadline = 0
        self.assertEqual(auth.pair(auth.pin)[1],403)


@unittest.skipUnless(make_apps, "Installa Flask e Waitress")
class API(unittest.TestCase):
    def setUp(self):
        with patch("builtins.print"):
            self.auth = security.Pairing()
        sensor = Mock()
        sensor.snapshot.return_value = {}
        cfg = Configuration(ROOT/"config.example.json")
        self.gateway = Mock()
        self.gateway.peer.return_value = "192.168.1.32"
        lan, local = make_apps(cfg, sensor, self.auth, ip_interface("192.168.1.123/24"), self.gateway)
        self.client, self.local = lan.test_client(), local.test_client()
        self.origin = "https://192.168.1.123:5050"
        self.options = dict(base_url=self.origin, environ_base={"REMOTE_ADDR":"127.0.0.1"})

    def test_ip_filter(self):
        for peer in (None, "10.0.0.8", "192.168.2.32"):
            self.gateway.peer.return_value = peer
            result = self.client.get("/", headers={"X-Nexus-IP":"192.168.1.32"}, **self.options)
            self.assertEqual(result.status_code, 403)

    def approve(self):
        session = self.client.get("/api/session", **self.options).json
        self.assertFalse(session["active"])
        self.assertRegex(session["code"], r"^[0-9]{6}$")
        self.assertTrue(self.auth.decide(session["code"]))

    def test_ip_change(self):
        self.assertEqual(self.post("/api/pair", {"pin":self.auth.pin}).status_code, 202)
        self.approve()
        self.gateway.peer.return_value = "192.168.1.8"
        self.assertEqual(self.client.get("/api/state", **self.options).status_code, 200)
        self.gateway.peer.return_value = "192.168.2.8"
        self.assertEqual(self.client.get("/api/state", **self.options).status_code, 403)

    def csrf(self):
        page = self.client.get("/",**self.options)
        return re.search('name="csrf" content="([^"]+)"',page.text).group(1)

    def post(self, url, body):
        return self.client.post(url,json=body,headers={"Origin":self.origin,"X-CSRF-Token":self.csrf()},**self.options)

    def test_login(self):
        self.assertEqual(self.client.get("/api/state",**self.options).status_code,401)
        paired = self.post("/api/pair",{"pin":self.auth.pin})
        self.assertEqual(paired.status_code,202)
        other = self.client.application.test_client()
        self.assertIsNone(other.get("/api/session", **self.options).json["code"])
        self.assertEqual(self.client.get("/api/state", **self.options).status_code,401)
        self.assertEqual(self.post("/api/action",{}).status_code,401)
        self.approve()
        self.assertEqual(other.get("/api/state", **self.options).status_code,401)
        self.assertIn("Secure", paired.headers["Set-Cookie"])
        result = self.client.get("/api/state",**self.options)
        self.assertEqual(result.status_code,200)
        self.assertNotIn("path",result.text)

    @patch("builtins.print")
    def test_console_and_admin(self, output):
        from main import read_console
        self.post("/api/pair", {"pin":self.auth.pin})
        self.assertIn('data-pending="1"', self.client.get("/", **self.options).text)
        url = "http://127.0.0.1:5051"
        page = self.local.get("/admin", base_url=url)
        csrf = re.search('name="csrf" content="([^"]+)"', page.text).group(1)
        def admin(op):
            return self.local.post("/admin/config", base_url=url,
                                   headers={"Origin":url, "X-CSRF-Token":csrf},
                                   json={"version":1,"op":op})
        self.assertEqual(admin("pin").status_code,423)
        code = self.client.get("/api/session", **self.options).json["code"]
        def console():
            yield code
            self.assertEqual(self.client.get("/api/state", **self.options).status_code,200)
            self.assertEqual(admin("pin").status_code,423)
            self.assertEqual(admin("revoke").status_code,200)
            self.assertEqual(self.client.get("/api/state", **self.options).status_code,401)
            self.assertEqual(admin("pin").status_code,200)
            raise EOFError
        with patch("builtins.input", side_effect=console()):
            read_console(self.auth)

    def test_legacy_browser(self):
        headers = {"Referer": self.origin + "/", "X-CSRF-Token": self.csrf()}
        pin = self.auth.pin
        def send(**changes):
            return self.client.post("/api/pair", json={"pin":pin},
                                    headers={**headers, **changes}, **self.options)
        for ref in ("", self.origin + ".evil/", "http://example.org/"):
            self.assertEqual(send(Referer=ref).json["error"], "origin")
        self.assertEqual(send(Origin="null").json["error"], "origin")
        self.assertEqual(send(Origin="http://example.org").json["error"], "origin")
        self.assertEqual(send(**{"X-CSRF-Token":"old"}).json["error"], "stale_page")
        self.assertEqual(len(self.auth.attempts), 0)
        self.assertFalse(self.client.get("/api/session",**self.options).json["active"])
        self.assertEqual(send().status_code, 202)
        self.approve()
        self.assertTrue(self.client.get("/api/session",**self.options).json["active"])
        self.assertEqual(send().json["error"], "occupied")

    def test_pin_messages(self):
        self.auth.pin = "012345"
        def submit(pin):
            return self.post("/api/pair", {"pin":pin})
        self.assertEqual(submit("123456").json["error"], "incorrect")
        self.auth.deadline = 0
        self.assertEqual(submit("012345").json["error"], "expired")
        for _ in range(3):
            submit("123456")
        self.assertEqual(submit("012345").json["error"], "rate_limit")
        with patch("builtins.print"):
            self.auth.renew()
        self.auth.pin = "012345"
        self.assertEqual(submit("012345").status_code, 202)

    @patch("modules.commands.launch")
    def test_action(self, launch):
        self.post("/api/pair",{"pin":self.auth.pin})
        self.approve()
        for body, status in [({"id":"unknown","version":1},403),
                             ({"id":"home-lock","version":1,"args":[]},400),
                             ({"id":"home-lock","version":2},409),
                             ({"id":"home-lock","version":1},200)]:
            self.assertEqual(self.post("/api/action",body).status_code,status)
        launch.assert_called_once()

    def test_admin(self):
        url = "http://127.0.0.1:5051"
        self.assertEqual(self.client.get("/admin",**self.options).status_code,404)
        self.assertEqual(self.local.get("/admin",base_url=url,environ_base={"REMOTE_ADDR":"192.168.1.5"}).status_code,403)
        self.assertEqual(self.local.get("/admin",base_url=url).status_code,200)
        self.assertEqual(self.local.post("/admin/config",json={},base_url=url,headers={"Origin":url}).status_code,403)

    def test_origin(self):
        self.assertEqual(self.client.post("/api/pair",json={},headers={"Origin":"http://example.org"},**self.options).status_code,403)
        self.assertEqual(self.client.get("/",headers={"Host":"example.org"},**self.options).status_code,403)
