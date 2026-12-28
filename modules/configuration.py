import json
import os
import re
import tempfile
import threading
from ipaddress import IPv4Address
from pathlib import Path
from urllib.parse import urlsplit
from . import commands, multimedia

ROOT = Path(__file__).resolve().parents[1]
ICONS = ROOT / "static/icons"
COLOR = r"#[a-fA-F0-9]{6}"
ID = r"[a-zA-Z0-9_-]{1,60}"
LIMIT = 256 * 1024


def check(condition):
    if not condition:
        raise ValueError("Configurazione non valida")


def string(value, size=100):
    return isinstance(value, str) and 0 < len(value) <= size and value.isprintable()


def validate(data):
    check(type(data) is dict and set(data) == {
        "host", "port", "interval", "columns", "cpu_wmi", "https", "theme", "profiles"})
    check(data["https"] is True)
    check(string(data["host"]) and (data["host"] == "auto" or IPv4Address(data["host"])))
    for field, low, high in (("port", 1024, 65535), ("interval", 2, 300), ("columns", 1, 6)):
        check(type(data[field]) is int and low <= data[field] <= high)
    check(data["port"] != 5051 and type(data["https"]) is type(data["cpu_wmi"]) is bool)
    theme = data["theme"]
    check(type(theme) is dict and set(theme) == {"background", "panel", "accent", "text"})
    for color in theme.values():
        check(string(color) and re.fullmatch(COLOR, color))
    check(type(data["profiles"]) is list and 1 <= len(data["profiles"]) <= 16)
    seen = set()
    for profile in data["profiles"]:
        check(type(profile) is dict and set(profile) == {"id", "name", "buttons"})
        check(type(profile["buttons"]) is list and len(profile["buttons"]) <= 60)
        for obj in [profile, *profile["buttons"]]:
            check(type(obj) is dict and string(obj.get("id")) and re.fullmatch(ID, obj["id"]))
            check(obj["id"] not in seen and string(obj.get("name"), 36))
            seen.add(obj["id"])
        for b in profile["buttons"]:
            check(set(b) <= {"id","name","color","enabled","icon","type","action","path","args","url","detect"})
            check(type(b.get("enabled")) is bool and string(b.get("color")) and re.fullmatch(COLOR,b["color"]))
            check(string(b.get("icon")) and re.fullmatch(r"[\w-]+\.(svg|png)", b["icon"]))
            check((ICONS / b["icon"]).is_file())
            check(string(b.get("detect", "none")))
            if b.get("type") == "application":
                path = b.get("path")
                check(string(path, 1024) and path.lower().endswith(".exe"))
                check(not os.path.expandvars(path).startswith(("\\\\", "//")))
                args = b.get("args", [])
                check(type(args) is list and len(args) <= 64 and all(string(a, 2048) for a in args))
            elif b.get("type") == "url":
                check(string(b.get("url"), 2048))
                url = urlsplit(b["url"])
                check(url.scheme in ("http", "https") and url.hostname and not url.username)
                check(url.port != 0 and "\\" not in b["url"])
            else:
                check(b.get("type") == "media" and string(b.get("action")))
                check(b["action"] in (*multimedia.KEYS, "lock"))
    check(len(json.dumps(data).encode()) <= LIMIT)
    return data


def write_atomic(path, raw):
    # Il file temporaneo risiede sullo stesso volume della destinazione.
    with tempfile.NamedTemporaryFile(dir=path.parent, suffix=".tmp", delete=False) as tmp:
        tmp.write(raw)
    try:
        os.replace(tmp.name, path)
    finally:
        Path(tmp.name).unlink(missing_ok=True)


class Configuration:
    def __init__(self, path=ROOT / "config.json"):
        self.path = path
        self.backup = path.with_suffix(".json.bak")
        self.lock = threading.RLock()
        self.stamp = self.error = None
        self.version = 0
        self.refresh()

    def prepare(self, raw):
        check(len(raw) <= LIMIT)
        data = validate(json.loads(raw.decode("utf-8-sig")))
        public, actions = commands.prepare(data)
        return data, public, actions

    def refresh(self):
        with self.lock:
            try:
                stamp = self.path.stat().st_mtime_ns
                if stamp != self.stamp:
                    self.stamp = stamp
                    check(self.path.stat().st_size <= LIMIT)
                    result = self.prepare(self.path.read_bytes())
                    self.data, self.public, self.actions = result
                    self.version += 1
                    self.error = None
            except (OSError, ValueError, TypeError, RecursionError, OverflowError):
                if not self.version:
                    raise
                self.error = "File non valido o illeggibile. Ultima versione valida attiva."
            return self

    def save(self, data=None, restore=False):
        with self.lock:
            raw = self.backup.read_bytes() if restore else (json.dumps(data, indent=2) + "\n").encode()
            self.prepare(raw)
            write_atomic(self.backup, (json.dumps(self.data, indent=2) + "\n").encode())
            write_atomic(self.path, raw)
            self.stamp = None
            self.refresh()
