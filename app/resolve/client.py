"""Runs the Resolve bridge under ResolvePython (from the app's own Python, which cannot talk to Resolve)."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile

from ..project import ROOT

CANDIDATES = [
    r"C:\Program Files\Blackmagic Design\DaVinci Resolve\ResolvePython\ResolvePython.exe",
    r"C:\Program Files\Blackmagic Design\DaVinci Resolve Studio\ResolvePython\ResolvePython.exe",
]


class ResolveError(RuntimeError):
    def __init__(self, message: str, import_failed: list[str] | None = None):
        super().__init__(message)
        self.import_failed = import_failed or []


def resolve_python() -> str:
    env = os.environ.get("RESOLVE_PYTHON")
    for p in ([env] if env else []) + CANDIDATES:
        if p and os.path.isfile(p):
            return p
    raise ResolveError("ResolvePython.exe not found. Install DaVinci Resolve Studio or set RESOLVE_PYTHON.")


def call(action: str, request: dict, timeout: float = 3600) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        src, dst = os.path.join(tmp, "in.json"), os.path.join(tmp, "out.json")
        with open(src, "w", encoding="utf-8") as f:
            json.dump(request, f, ensure_ascii=False)
        bridge = os.path.join(ROOT, "app", "resolve", "bridge.py")
        p = subprocess.run([resolve_python(), bridge, action, src, dst], cwd=ROOT,
                           capture_output=True, text=True, timeout=timeout,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if not os.path.isfile(dst):
            raise ResolveError(f"The Resolve bridge failed: {(p.stderr or p.stdout)[-600:]}")
        with open(dst, encoding="utf-8") as f:
            out = json.load(f)
    if not out.get("ok"):
        raise ResolveError(out.get("error", "unknown error in Resolve"), out.get("import_failed"))
    return out
