"""One long task at a time (proxies, shot detection, tagging, sending to Resolve), run in a thread.

The window asks for the state with get_job() and also gets it pushed (window.__job) as it changes."""

from __future__ import annotations

import json
import threading
import time
import traceback


class Jobs:
    def __init__(self):
        self.window = None
        self.lock = threading.Lock()
        self.state = {"name": None, "running": False, "progress": 0.0, "message": "", "log": [], "error": None,
                      "done_at": None, "items": []}

    def snapshot(self) -> dict:
        with self.lock:
            return json.loads(json.dumps(self.state))

    def _push(self) -> None:
        if self.window is not None:
            try:
                self.window.evaluate_js(f"window.__job && window.__job({json.dumps(self.snapshot())})")
            except Exception:  # the window may be closing
                pass

    def progress(self, value: float, message: str | None = None) -> None:
        with self.lock:
            self.state["progress"] = max(0.0, min(1.0, float(value)))
            if message is not None:
                self.state["message"] = message
        self._push()

    def log(self, line: str) -> None:
        with self.lock:
            self.state["log"] = (self.state["log"] + [time.strftime("%H:%M:%S ") + line])[-200:]
        self._push()

    def set_items(self, items: list[dict]) -> None:
        """Per-file rows for the window: {name, status: queued|processing|ready|skipped, detail}."""
        with self.lock:
            self.state["items"] = items
        self._push()

    def item(self, i: int, **fields) -> None:
        with self.lock:
            self.state["items"][i].update(fields)
        self._push()

    def start(self, name: str, fn) -> dict:
        with self.lock:
            if self.state["running"]:
                return {"error": f"A task is already running: {self.state['name']}"}
            self.state = {"name": name, "running": True, "progress": 0.0, "message": "Starting…", "log": [],
                          "error": None, "done_at": None, "items": []}

        def worker():
            try:
                fn(self)
                with self.lock:
                    self.state["progress"] = 1.0
                    self.state["message"] = self.state["message"] or "Done"
            except Exception as e:  # noqa: BLE001 - shown in the window
                with self.lock:
                    self.state["error"] = str(e) or type(e).__name__
                    self.state["log"].append("ERROR " + traceback.format_exc(limit=3))
            finally:
                with self.lock:
                    self.state["running"] = False
                    self.state["done_at"] = time.time()
                self._push()

        threading.Thread(target=worker, daemon=True).start()
        return {"started": name}
