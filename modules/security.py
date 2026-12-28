import secrets
import threading
import socket
from collections import deque
from ipaddress import ip_address, ip_interface, ip_network
from time import monotonic

PRIVATE = [ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")]


def select_network(host):
    import psutil
    options = []
    stats = psutil.net_if_stats()
    for name, addresses in psutil.net_if_addrs().items():
        if name not in stats or not stats[name].isup:
            continue
        for item in addresses:
            if item.family != socket.AF_INET or not item.netmask:
                continue
            link = ip_interface(item.address + "/" + item.netmask)
            if not any(link.network.subnet_of(n) for n in PRIVATE):
                continue
            if host == item.address:
                return name, link
            if not name.lower().startswith(("vethernet", "virtual", "vmware")):
                options.append((name, link))
    if host == "auto" and len(options) == 1:
        return options[0]
    raise ValueError("Seleziona in config.json un host IPv4 privato attivo: " + str(options))


def allowed(peer, network):
    try:
        return ip_address(peer) in network
    except (ValueError, TypeError):
        return False


class Pairing:
    def __init__(self, announce=True):
        self.lock = threading.RLock()
        self.session = None
        self.pending = None
        self.attempts = deque()
        self.pin = None
        self.deadline = 0
        if announce:
            self.renew()

    def renew(self):
        with self.lock:
            self.expire()
            if self.session or self.pending:
                return False
            self.pin = f"{secrets.randbelow(1000000):06d}"
            self.deadline = monotonic() + 300
            self.attempts.clear()
            print("PIN iPad (5 minuti, monouso):", self.pin, flush=True)
            return True

    def expire(self):
        # Chiamato sotto lock. Anche una risposta tardiva deve fallire.
        now = monotonic()
        if self.session and now >= self.session[2]:
            self.session = None
        if self.pending and now >= self.pending[2]:
            self.pending = None

    def pair(self, pin, peer=None):
        with self.lock:
            now = monotonic()
            self.expire()
            if self.session or self.pending:
                return None, 409
            while self.attempts and self.attempts[0] <= now - 60:
                self.attempts.popleft()
            if len(self.attempts) >= 5:
                return None, 429
            self.attempts.append(now)
            if (not self.pin or now >= self.deadline or not isinstance(pin, str)
                    or not pin.isascii() or not secrets.compare_digest(pin, self.pin)):
                return None, 403
            self.pin = None
            token = secrets.token_urlsafe(32)
            self.pending = (token, f"{secrets.randbelow(1000000):06d}", now + 60)
            print(f"Richiesta da {peer}. Per accettare digita il codice mostrato "
                  "sull'iPad entro 60 secondi e premi Invio. N per rifiutare.", flush=True)
            return token, 202

    def decide(self, answer):
        with self.lock:
            self.expire()
            if not self.pending:
                return False
            token, code, _ = self.pending
            self.pending = None
            if not answer.isascii() or not secrets.compare_digest(answer, code):
                return False
            self.session = (token, secrets.token_urlsafe(32), monotonic() + 86400)
            return True

    def pending_code(self, token):
        with self.lock:
            self.expire()
            if self.pending and token == self.pending[0]:
                return self.pending[1]

    def csrf(self, token):
        with self.lock:
            self.expire()
            if self.session and token == self.session[0]:
                return self.session[1]

    def failure_reason(self, status):
        if status == 409:
            return "occupied"
        if status == 429:
            return "rate_limit"
        if self.pin is None:
            return "used"
        if monotonic() >= self.deadline:
            return "expired"
        return "incorrect"

    def revoke(self):
        with self.lock:
            self.session = self.pending = None
            self.pin = None
