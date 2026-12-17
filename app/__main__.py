"""Opens the Eleven Creator window: python -m app

pywebview shows the Vue interface (ui/dist) in a native window and serves it from inside this same process, on
127.0.0.1 only. The same tiny WSGI app also serves the film's images, videos and sounds (/media/...), with range
requests so the videos can seek. Nothing is exposed outside the PC.
"""

from __future__ import annotations

import os
import sys

import bottle
import webview

from .api import Api
from .project import PROJECTS, ROOT

UI = os.path.join(ROOT, "ui", "dist")


def make_app() -> bottle.Bottle:
    app = bottle.Bottle()

    @app.route("/media/<path:path>")
    def media(path):
        return bottle.static_file(path, root=PROJECTS)

    @app.route("/looks/<path:path>")
    def looks(path):
        # Straight from ui/public, so previews made after the last build show up without rebuilding.
        r = bottle.static_file(path, root=os.path.join(ROOT, "ui", "public", "looks"))
        r.set_header("Cache-Control", "no-cache")
        return r

    @app.route("/")
    def index():
        return bottle.static_file("index.html", root=UI)

    @app.route("/<path:path>")
    def ui(path):
        return bottle.static_file(path, root=UI)

    return app


def main() -> int:
    if not os.path.isfile(os.path.join(UI, "index.html")):
        print("The interface is missing: run install.bat (or `npm run build` in ui/).", file=sys.stderr)
        return 2
    os.makedirs(PROJECTS, exist_ok=True)
    api = Api()
    window = webview.create_window("Eleven Creator", make_app(), js_api=api, width=1440, height=900,
                                   min_size=(1100, 700), background_color="#0e1116")
    api._bind(window)
    webview.start(debug="--debug" in sys.argv, private_mode=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
