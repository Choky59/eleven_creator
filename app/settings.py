"""App settings in config.local.json (gitignored): the Claude provider, an optional key, the interface
language and the measured price of each kind of ElevenLabs generation."""

from __future__ import annotations

import json
import os
import threading

from .project import ROOT

FILE = os.path.join(ROOT, "config.local.json")
_lock = threading.Lock()


def load() -> dict:
    if os.path.isfile(FILE):
        with open(FILE, encoding="utf-8") as f:
            return json.load(f)
    return {}


def save(data: dict) -> dict:
    with _lock:
        cur = load()
        for k, v in data.items():
            if v is None:
                cur.pop(k, None)
            else:
                cur[k] = v
        tmp = FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(cur, f, indent=1)
        os.replace(tmp, FILE)
        return cur
