# Copied from media-qc (github.com/Choky59/media-qc), src/media_qc/tools.py.
"""Thin wrappers around ffmpeg and ffprobe: every measurement goes through here."""

from __future__ import annotations

import json
import re
import os
import shutil
import subprocess

import numpy as np


class ToolError(RuntimeError):
    pass


def find(name: str) -> str | None:
    """The tool on PATH, or where winget puts it (the PATH of a running app doesn't see a new install)."""
    path = shutil.which(name)
    if path:
        return path
    links = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "WinGet", "Links", name + ".exe")
    return links if os.path.isfile(links) else None


def _exe(name: str) -> str:
    path = find(name)
    if not path:
        raise ToolError(f"{name} is not installed: use the Install FFmpeg button on the Projects screen")
    return path


STOPPED_FROM_OUTSIDE = 0xC000013A  # Windows: the process got Ctrl+C or its console was closed


def run(args: list[str], binary: bool = False) -> subprocess.CompletedProcess:
    """Runs ffmpeg/ffprobe; raises ToolError with the end of stderr if it fails."""
    # No console window: from a windowless app (pythonw) each ffmpeg would open its own, and closing one kills
    # ffmpeg with STATUS_CONTROL_C_EXIT. That case is retried once.
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    for attempt in range(2):
        p = subprocess.run([_exe(args[0]), *args[1:]], capture_output=True, creationflags=flags)
        if p.returncode != STOPPED_FROM_OUTSIDE:
            break
    if p.returncode != 0:
        err = p.stderr.decode("utf-8", "replace")[-800:].strip()
        if p.returncode == STOPPED_FROM_OUTSIDE:
            raise ToolError(f"{args[0]} was stopped from outside (its window was closed or Ctrl+C was pressed)")
        raise ToolError(f"{args[0]} failed (exit code {p.returncode}): {err or 'no error output'}")
    if not binary:
        p.stdout = p.stdout.decode("utf-8", "replace")
    p.stderr = p.stderr.decode("utf-8", "replace")
    return p


def ffprobe_json(path: str) -> dict:
    p = run(["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", path])
    return json.loads(p.stdout)


def video_pts(path: str) -> np.ndarray:
    """Presentation times of every video packet, sorted (B-frames arrive out of order)."""
    p = run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "packet=pts_time",
             "-of", "csv=p=0", path])
    vals = [float(x) for x in p.stdout.split() if x.strip() not in ("", "N/A")]
    return np.sort(np.array(vals, dtype=np.float64))


def decode_audio(path: str, sr: int = 48000, mono: bool = False, filt: str | None = None) -> np.ndarray:
    """Decodes the first audio stream to float32 (frames x channels), without any limiting."""
    args = ["ffmpeg", "-v", "error", "-i", path, "-map", "0:a:0", "-vn"]
    if filt:
        args += ["-af", filt]
    if mono:
        args += ["-ac", "1"]
    args += ["-ar", str(sr), "-f", "f32le", "-acodec", "pcm_f32le", "-"]
    raw = run(args, binary=True).stdout
    x = np.frombuffer(raw, dtype=np.float32)
    if mono:
        return x.reshape(-1, 1)
    ch = int(next((s.get("channels", 1) for s in ffprobe_json(path)["streams"]
                   if s.get("codec_type") == "audio"), 1))
    return x[: len(x) // ch * ch].reshape(-1, ch)


def decode_gray(path: str, w: int = 64, h: int = 36) -> np.ndarray:
    """Every video frame as a small grayscale image (frames x h x w), for luma analysis."""
    raw = run(["ffmpeg", "-v", "error", "-i", path, "-map", "0:v:0", "-an", "-vf", f"scale={w}:{h},format=gray",
               "-fps_mode", "passthrough", "-f", "rawvideo", "-"], binary=True).stdout
    return np.frombuffer(raw, dtype=np.uint8).reshape(-1, h, w)


def filter_log(path: str, stream: str, filt: str) -> str:
    """Runs an analysis filter (ebur128, blackdetect...) to a null output and returns its log."""
    flag = "-af" if stream == "a" else "-vf"
    drop = "-vn" if stream == "a" else "-an"
    p = run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-map", f"0:{stream}:0", drop, flag, filt,
             "-f", "null", "-"])
    return p.stderr


def intervals(log: str, key: str) -> list[tuple[float, float]]:
    """Pairs '<key>_start: X' / '<key>_end: Y' lines from FFmpeg detector logs."""
    starts = [float(m) for m in re.findall(rf"{key}_start:\s*(-?[\d.]+)", log)]
    ends = [float(m) for m in re.findall(rf"{key}_end:\s*(-?[\d.]+)", log)]
    return list(zip(starts, ends + [float("nan")] * (len(starts) - len(ends))))
