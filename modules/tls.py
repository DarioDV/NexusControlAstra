"""Terminazione TLS per Waitress, senza interpretare o riscrivere HTTP."""
import asyncio
import hashlib
import ssl
import threading

from .configuration import ROOT
from .security import allowed


def server_fingerprint(folder=ROOT / "secrets"):
    # Safari presenta il certificato del server, distinto dalla radice per iOS.
    pem = (folder / "server.pem").read_text(encoding="ascii")
    der = ssl.PEM_cert_to_DER_cert(pem)
    return hashlib.sha256(der).digest().hex(" ").upper()


def server_context(folder=ROOT / "secrets"):
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.set_alpn_protocols(["http/1.1"])
    context.load_cert_chain(folder / "server.pem", folder / "server.key")
    return context


class Gateway:
    def __init__(self, link):
        self.network = link.network
        self.peers = {}
        self.lock = threading.Lock()

    def peer(self, port):
        # La porta effimera identifica il collegamento interno al processo.
        # Nessuna intestazione HTTP può dichiarare l'IP del dispositivo.
        with self.lock:
            return self.peers.get(port)

    async def listen(self, host, port, backend, context):
        async def connect(reader, writer):
            peer = writer.get_extra_info("peername")[0]
            upstream = key = None
            tasks = []
            try:
                if not allowed(peer, self.network) or len(self.peers) >= 24:
                    return
                source, upstream = await asyncio.wait_for(
                    asyncio.open_connection("127.0.0.1", backend), timeout=3)
                key = str(upstream.get_extra_info("sockname")[1])
                with self.lock:
                    self.peers[key] = peer
                tasks = [asyncio.create_task(copy(reader, upstream)),
                         asyncio.create_task(copy(source, writer))]
                await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            except (OSError, asyncio.TimeoutError):
                pass
            finally:
                with self.lock:
                    self.peers.pop(key, None)
                for task in tasks:
                    task.cancel()
                if upstream:
                    upstream.close()
                writer.close()
                await asyncio.gather(*tasks, return_exceptions=True)

        return await asyncio.start_server(connect, host, port, ssl=context,
                                          ssl_handshake_timeout=5, backlog=32)


async def copy(source, destination):
    while chunk := await source.read(65536):
        destination.write(chunk)
        await destination.drain()
