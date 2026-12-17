"""NVIDIA hardware video (NVDEC decode, scale_cuda, NVENC encode) for proxies and compatible copies.
Checked once with a tiny real encode; any PC without it (or with an old driver) keeps using the CPU."""
from __future__ import annotations

import subprocess
import threading

from .qc import tools

_lock = threading.Lock()
_state: dict = {}


def _name() -> str | None:
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"], capture_output=True,
                           text=True, timeout=10, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return r.stdout.strip().splitlines()[0] if r.returncode == 0 and r.stdout.strip() else None
    except (OSError, subprocess.SubprocessError, IndexError):
        return None


def status() -> dict:
    """{'nvidia': bool, 'name': str|None}: True only if NVENC + scale_cuda really work on this PC."""
    with _lock:
        if not _state:
            ok = False
            name = _name()
            if name and tools.find("ffmpeg"):
                try:
                    r = subprocess.run(
                        [tools.find("ffmpeg"), "-v", "error", "-init_hw_device", "cuda", "-f", "lavfi",
                         "-i", "color=c=black:s=320x240:d=0.2", "-vf", "hwupload_cuda,scale_cuda=160:120",
                         "-c:v", "h264_nvenc", "-f", "null", "-"],
                        capture_output=True, text=True, timeout=30,
                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                    ok = r.returncode == 0
                except (OSError, subprocess.SubprocessError):
                    ok = False
            _state.update(nvidia=ok, name=name)
        return dict(_state)

