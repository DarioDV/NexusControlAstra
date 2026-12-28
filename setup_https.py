"""Crea i certificati locali senza modificare gli archivi di Windows."""
import hashlib
import os
import secrets
import shutil
import subprocess
import tempfile
from pathlib import Path
from modules.configuration import Configuration, ROOT
from modules.security import select_network


def openssl_path():
    git = Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Git/usr/bin/openssl.exe"
    return str(git) if git.is_file() else shutil.which("openssl.exe")


def generate(ip, folder):
    executable = openssl_path()
    if not executable:
        raise SystemExit("OpenSSL assente. Vedi docs/HTTPS.md.")

    def run(*args, key=None):
        return subprocess.run([executable, *args], cwd=folder, input=key,
                              stdout=subprocess.PIPE, check=True).stdout

    # La CA temporanea è cifrata con una password casuale passata solo su pipe.
    ca = secrets.token_hex(32).encode() + b"\n"
    run("genpkey", "-quiet", "-algorithm", "RSA", "-pkeyopt", "rsa_keygen_bits:3072",
        "-aes-256-cbc", "-pass", "stdin", "-out", "ca.key", key=ca)
    run("req", "-new", "-x509", "-key", "ca.key", "-passin", "stdin", "-sha256", "-days", "730",
        "-subj", "/CN=Nexus Control Local " + secrets.token_hex(4),
        "-addext", "basicConstraints=critical,CA:TRUE,pathlen:0",
        "-addext", "keyUsage=critical,keyCertSign,cRLSign",
        "-out", "root.pem", key=ca)
    run("genpkey", "-quiet", "-algorithm", "RSA", "-pkeyopt", "rsa_keygen_bits:2048",
        "-out", "server.key")
    run("req", "-new", "-key", "server.key", "-subj", "/CN=" + str(ip), "-out", "server.csr")
    (folder / "extensions.cnf").write_text(
        "basicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature,keyEncipherment\n"
        f"extendedKeyUsage=serverAuth\nsubjectAltName=IP:{ip}\n", encoding="ascii")
    run("x509", "-req", "-in", "server.csr", "-CA", "root.pem", "-CAkey", "ca.key", "-passin", "stdin",
        "-set_serial", str(secrets.randbits(128) or 1), "-sha256", "-days", "365",
        "-extfile", "extensions.cnf", "-out", "server.pem", key=ca)
    run("verify", "-purpose", "sslserver", "-verify_ip", str(ip), "-CAfile", "root.pem", "server.pem")
    run("x509", "-in", "root.pem", "-outform", "DER", "-out", "Nexus-iPad.cer")


if __name__ == "__main__":
    config = Configuration().data
    _, link = select_network(config["host"])
    target = ROOT / "secrets"
    if target.exists():
        raise SystemExit("Certificati già presenti. Per il rinnovo vedi docs/HTTPS.md.")
    with tempfile.TemporaryDirectory(dir=ROOT) as temp:
        folder = Path(temp)
        generate(link.ip, folder)
        target.mkdir()
        for name in ("server.key", "server.pem", "Nexus-iPad.cer"):
            (folder / name).rename(target / name)
    cert = target / "Nexus-iPad.cer"
    print("Solo se installi il profilo, trasferisci esclusivamente", cert)
    print("SHA-256 RADICE (profilo iPad):", hashlib.sha256(cert.read_bytes()).hexdigest().upper())
