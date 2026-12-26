"""Loopback-only browser shell. No remote resources or analytics."""

import os
import threading
import webbrowser
from datetime import datetime, timezone
from pathlib import Path

from flask import Flask, abort, render_template, request
from werkzeug.serving import make_server


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def workspace():
    p = Path(os.environ.get("WORKSPACE", Path(__file__).parent / ".local")).resolve()
    p.mkdir(mode=0o700, parents=True, exist_ok=True)
    return p


def create(name, color, mark):
    app = Flask(__name__)
    app.config.update(MAX_CONTENT_LENGTH=32 * 1024**2)
    app.jinja_env.globals.update(product=name, accent=color, mark=mark)

    @app.before_request
    def protect():
        if request.host.split(":")[0] != "127.0.0.1" or request.headers.get("Sec-Fetch-Site") in (
            "cross-site",
            "same-site",
        ):
            abort(403)
        if request.method != "GET" and request.headers.get("Origin") != "http://" + request.host:
            abort(403)

    @app.after_request
    def secure(response):
        response.headers.update(
            {
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
                "Referrer-Policy": "same-origin",
                "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; base-uri 'none'; frame-ancestors 'none'; form-action 'self'; object-src 'none'",
            }
        )
        return response

    @app.errorhandler(ValueError)
    def invalid(e):
        return render_template("error.html", error=str(e)), 400

    return app


def serve(app, port):
    server = make_server("127.0.0.1", int(os.environ.get("PORT", port)), app)
    url = f"http://127.0.0.1:{server.server_port}"
    print(f"Open {url}  •  Ctrl+C to stop", flush=True)
    if not os.environ.get("NO_BROWSER"):
        threading.Timer(0.3, lambda: webbrowser.open(url)).start()
    server.serve_forever()
