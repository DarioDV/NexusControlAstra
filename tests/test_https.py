"""Prova il percorso TLS completo su loopback con certificati temporanei."""
import asyncio
import hashlib
import http.client
import json
import re
import socket
import ssl
import tempfile
import threading
import unittest
from ipaddress import ip_interface
from pathlib import Path
from unittest.mock import Mock

from main import make_apps, create_server
from modules.configuration import Configuration, ROOT
from modules.security import Pairing
from modules.tls import Gateway, server_context, server_fingerprint
from setup_https import generate, openssl_path


@unittest.skipUnless(openssl_path(), "OpenSSL richiesto per i certificati di prova")
class HTTPS(unittest.IsolatedAsyncioTestCase):
    async def test_transport(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temp:
            folder = Path(temp)
            generate("127.0.0.1", folder)
            config = Configuration(ROOT / "config.example.json")
            link = ip_interface("127.0.0.1/8")
            gateway = Gateway(link)
            auth = Pairing(announce=False)
            auth.pin = "012345"
            import time
            auth.deadline = time.monotonic() + 60
            hardware = Mock()
            hardware.snapshot.return_value = {}
            backend = create_server(lambda e, r: app(e, r), host="127.0.0.1",
                                    port=0, map={}, url_scheme="https", threads=2)
            try:
                server = await gateway.listen("127.0.0.1", 0, int(backend.effective_port),
                                              server_context(folder))
                async with server:
                    port = server.sockets[0].getsockname()[1]
                    config.data["port"] = port
                    app, _ = make_apps(config, hardware, auth, link, gateway)
                    threading.Thread(target=backend.run, daemon=True).start()
                    await asyncio.to_thread(self.check_client, port, int(backend.effective_port), folder, auth)
                    gateway.network = ip_interface("127.0.0.2/32").network
                    await asyncio.to_thread(self.rejected, port, folder)
            finally:
                backend.close()
                backend.task_dispatcher.shutdown()

    def connect(self, port, folder):
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.load_verify_locations(cadata=(folder / "Nexus-iPad.cer").read_bytes())
        context.maximum_version = ssl.TLSVersion.TLSv1_2
        return http.client.HTTPSConnection("127.0.0.1", port, context=context, timeout=4)

    def rejected(self, port, folder):
        c = self.connect(port, folder)
        try:
            with self.assertRaises((ConnectionError, ssl.SSLError)):
                c.request("GET", "/", headers={"X-Nexus-IP":"127.0.0.1"})
                c.getresponse()
        finally:
            c.close()

    def check_client(self, port, internal, folder, auth):
        host = f"127.0.0.1:{port}"
        direct = http.client.HTTPConnection("127.0.0.1", internal, timeout=4)
        direct.request("GET", "/", headers={"Host":host, "X-Nexus-IP":"127.0.0.1"})
        self.assertEqual(direct.getresponse().status, 403)
        direct.close()
        with socket.create_connection(("127.0.0.1", port), timeout=4) as plain:
            plain.sendall(b"GET / HTTP/1.0\r\n\r\n")
            try:
                self.assertEqual(plain.recv(12), b"")
            except ConnectionResetError:
                pass
        # Senza la radice, un client con verifica standard deve rifiutare il server.
        untrusted = http.client.HTTPSConnection("127.0.0.1", port, timeout=4,
                                               context=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT))
        try:
            with self.assertRaises(ssl.SSLCertVerificationError):
                untrusted.connect()
        finally:
            untrusted.close()
        c = self.connect(port, folder)
        try:
            c.connect()
            der = c.sock.getpeercert(binary_form=True)
            self.assertEqual(server_fingerprint(folder), hashlib.sha256(der).digest().hex(" ").upper())
            c.request("GET", "/")
            page = c.getresponse().read().decode()
            token = re.search('name="csrf" content="([^"]+)"',page).group(1)
            c.request("POST", "/api/pair", '{"pin":"012345"}', {
                "Content-Type":"application/json", "Origin":"https://" + host,
                "X-CSRF-Token":token})
            r = c.getresponse()
            self.assertEqual(r.status, 202)
            cookie = r.getheader("Set-Cookie")
            self.assertIn("Secure", cookie)
            r.read()
            c.request("GET", "/api/session", headers={"Cookie":cookie.split(";")[0]})
            pending = json.loads(c.getresponse().read())
            self.assertFalse(pending["active"])
            self.assertTrue(auth.decide(pending["code"]))
            c.request("GET", "/api/state", headers={"Cookie":cookie.split(";")[0]})
            self.assertEqual(c.getresponse().status, 200)
        finally:
            c.close()
