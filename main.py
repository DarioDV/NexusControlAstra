import asyncio
import os
import secrets
import socket
import sys
import threading
from ipaddress import ip_network

from flask import Flask, abort, g, jsonify, render_template, request
from waitress import create_server
from modules import admin, commands
from modules.configuration import Configuration, LIMIT
from modules.hardware import Hardware
from modules.security import Pairing, allowed, select_network
from modules.tls import Gateway, server_context, server_fingerprint


def make_apps(config, hardware, pairing, link, gateway):
    lan, local = Flask("main"), Flask("main")
    cfg = config.data
    authority = f"{link.ip}:{cfg['port']}"
    local_secret = secrets.token_urlsafe(32)
    login_secret = secrets.token_urlsafe(32)
    hostname = socket.gethostname()

    def guard(app, host, network, private):
        app.config.update(DEBUG=False, MAX_CONTENT_LENGTH=LIMIT + 4096)
        origin = ("http" if private else "https") + "://" + host

        @app.before_request
        def verify():
            if request.environ.get("HTTP_HOST") != host:
                abort(403)
            peer = request.remote_addr
            if not private:
                if peer != "127.0.0.1":
                    abort(403)
                peer = gateway.peer(request.environ.get("REMOTE_PORT"))
            if not allowed(peer, network):
                abort(403)
            g.peer = peer
            source = request.headers.get("Origin")
            if source is not None and source != origin:
                return jsonify(error="origin"), 403
            if request.method == "POST":
                # Su client meno recenti Origin può mancare. Accettiamo solo
                # la pagina LAN esatta e richiediamo comunque il token CSRF.
                if source is None and (private or request.referrer != origin + "/"):
                    return jsonify(error="origin"), 403
                if not request.is_json:
                    abort(415)
                expected = local_secret if private else login_secret
                if not private and request.path != "/api/pair":
                    expected = pairing.csrf(request.cookies.get("nexus"))
                    if not expected:
                        abort(401)
                value = request.headers.get("X-CSRF-Token", "")
                if not value.isascii() or not secrets.compare_digest(value, expected):
                    return jsonify(error="stale_page"), 403

        @app.after_request
        def headers(response):
            response.headers.update({
                "Cache-Control": "no-store" if request.endpoint != "static" else "private, max-age=3600",
                "X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY",
                "Referrer-Policy": "same-origin",
                "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"})
            return response

    guard(lan, authority, link.network, False)
    guard(local, "127.0.0.1:5051", ip_network("127.0.0.1/32"), True)
    admin.register(local, config, pairing, local_secret)

    @lan.get("/")
    def dashboard():
        csrf = pairing.csrf(request.cookies.get("nexus"))
        if csrf:
            return render_template("index.html", csrf=csrf)
        return render_template("login.html", csrf=login_secret,
                               pending=bool(pairing.pending_code(request.cookies.get("nexus"))))

    @lan.post("/api/pair")
    def pair():
        body = request.get_json()
        if type(body) is not dict or set(body) != {"pin"}:
            abort(400)
        with pairing.lock:
            token, status = pairing.pair(body["pin"], g.peer)
            if not token:
                return jsonify(error=pairing.failure_reason(status)), status
        response = jsonify(ok=True)
        response.set_cookie("nexus", token, httponly=True, secure=True,
                            samesite="Strict", max_age=86400)
        return response, status

    @lan.get("/api/session")
    def session_check():
        token = request.cookies.get("nexus")
        with pairing.lock:
            return jsonify(active=bool(pairing.csrf(token)), code=pairing.pending_code(token))

    @lan.get("/api/state")
    def state():
        if not pairing.csrf(request.cookies.get("nexus")):
            abort(401)
        with config.lock:
            data = config.refresh().data
            result = dict(version=config.version, interval=data["interval"], host=hostname)
            if request.args.get("v") != str(config.version):
                result.update(profiles=config.public, columns=data["columns"], theme=data["theme"])
        result["stats"] = hardware.snapshot(data["interval"], data["cpu_wmi"])
        return jsonify(result)

    @lan.post("/api/action")
    def action():
        body = request.get_json()
        if type(body) is not dict or set(body) != {"id","version"} or type(body["id"]) is not str:
            abort(400)
        with config.lock:
            config.refresh()
            if type(body["version"]) is not int or body["version"] != config.version:
                abort(409)
            target = config.actions.get(body["id"])
        if not target:
            abort(403)
        try:
            commands.launch(*target)
        except Exception:
            abort(503)
        return jsonify(ok=True)

    return lan, local


def read_console(auth):
    while True:
        try:
            answer = input().strip()
        except (EOFError, OSError):
            auth.revoke()
            return
        if auth.decide(answer):
            print("Accesso approvato.", flush=True)
        else:
            print("Accesso negato o richiesta scaduta. Usa Nuovo PIN nell'editor.", flush=True)


async def main():
    if not sys.stdin or not sys.stdin.isatty() or not sys.stdout.isatty():
        raise SystemExit("Avvia start.bat in una console interattiva.")
    config = Configuration()
    data = config.data
    interface, link = select_network(data["host"])
    gateway = Gateway(link)
    context = server_context()
    fingerprint = server_fingerprint()
    hardware = Hardware(interface)
    local_ip = "127.0.0.1"
    servers = []
    try:
        auth = Pairing(announce=False)
        lan, local = make_apps(config, hardware, auth, link, gateway)
        for app, port in [(local, 5051), (lan, 0)]:
            # Mappe distinte per i due cicli di I/O Waitress.
            servers.append(create_server(app, host=local_ip, port=port, map={}, threads=2,
                           url_scheme="https" if app is lan else "http",
                           max_request_body_size=LIMIT + 4096, connection_limit=32,
                           channel_timeout=30, asyncore_loop_timeout=1))
        listener = await gateway.listen(str(link.ip), data["port"],
                                        int(servers[1].effective_port), context)
        async with listener:
            threads = [threading.Thread(target=s.run, daemon=True) for s in servers]
            for thread in threads:
                thread.start()
            print(f"PC {link.ip} ({interface}) | PID {os.getpid()}")
            print(f"iPad: https://{link.ip}:{data['port']}")
            print("Prova senza profilo: verifica in Safari la SHA-256 del SERVER (due righe):")
            print(fingerprint[:47])
            print(fingerprint[48:])
            print("Se manca o non coincide, fermati. Vedi docs/HTTPS.md.")
            print("Sottorete per l'associazione:", link.network)
            print("Editor: http://127.0.0.1:5051/admin | CTRL+C per uscire")
            auth.renew()
            threading.Thread(target=read_console, args=(auth,), daemon=True).start()
            while all(t.is_alive() for t in threads):
                await asyncio.sleep(1)
    finally:
        for server in servers:
            server.close()
            server.task_dispatcher.shutdown()
        hardware.gpu.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Arresto.")
