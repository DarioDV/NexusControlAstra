from flask import abort, jsonify, render_template, request
from .configuration import ICONS


def register(app, config, pairing, secret):
    @app.get("/admin")
    def admin():
        return render_template("admin.html", csrf=secret)

    @app.route("/admin/config", methods=["GET", "POST"])
    def settings():
        with config.lock:
            config.refresh()
            if request.method == "POST":
                body = request.get_json()
                if not isinstance(body, dict) or body.get("version") != config.version:
                    abort(409)
                try:
                    if body.get("op") == "save":
                        config.save(body.get("data"))
                    elif body.get("op") == "restore":
                        config.save(restore=True)
                    elif body.get("op") == "pin":
                        if not pairing.renew():
                            return jsonify(error='occupied'), 423
                    elif body.get("op") == "revoke":
                        pairing.revoke()
                    else:
                        abort(400)
                except (ValueError, OSError, TypeError, RecursionError, OverflowError):
                    abort(400)
            icons = sorted(p.name for p in ICONS.iterdir() if p.suffix in (".svg", ".png"))
            return jsonify(data=config.data, icons=icons, version=config.version,
                           error=config.error, backup=config.backup.exists(),
                           available=list(config.actions))
