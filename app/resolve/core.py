# Copied from Deliver & Verify (github.com/Choky59/deliver-and-verify), deliver_and_verify/core.py.
"""Deliver & Verify: everything that does not need DaVinci Resolve.

Turning a media-qc report into timeline markers, building the spec for each deliverable, and running the
media-qc command. Kept free of Resolve imports so it can be unit-tested with plain pytest.
"""

from __future__ import annotations

import json
import math
import os
import subprocess
import tempfile
from dataclasses import dataclass

TAG = "media-qc"  # every marker this plugin adds carries this in its customData, so a re-run can clean up its own

# Marker color per check, so the kind of problem is readable at a glance on the timeline
COLORS = {
    "loudness": "Red",
    "clipping": "Red",
    "silence": "Yellow",
    "sync": "Purple",
    "black": "Blue",
    "bars": "Blue",
    "freeze": "Cyan",
    "format": "Pink",
}


@dataclass
class Marker:
    frame: int          # offset from the start of the timeline, as Timeline.AddMarker expects
    color: str
    name: str
    note: str
    duration: int       # in frames, at least 1
    custom: str


@dataclass
class Deliverable:
    name: str
    spec: dict                      # a media-qc spec (the same shape as the YAML files)
    format: str = "mp4"             # Resolve render format key
    codec: str = "H264"             # Resolve render codec key
    width: int | None = None        # None = timeline resolution
    height: int | None = None
    filename: str | None = None
    scaling: str | None = None      # when the size differs from the timeline: "crop", "fit" or "stretch"

    @classmethod
    def from_dict(cls, d: dict) -> "Deliverable":
        return cls(**{k: d[k] for k in ("name", "spec", "format", "codec", "width", "height", "filename", "scaling") if k in d})

    def spec_for(self, timeline_fps: float, width: int, height: int) -> dict:
        """The spec with "timeline" placeholders filled in (frame rate and size come from the timeline)."""
        spec = json.loads(json.dumps(self.spec))
        video = spec.get("format", {}).get("video")
        if video:
            if video.get("fps") == "timeline":
                video["fps"] = round(timeline_fps, 3)
            if video.get("width") == "output":
                video["width"] = width
            if video.get("height") == "output":
                video["height"] = height
        spec.setdefault("name", self.name)
        return spec


def load_config(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        cfg = json.load(f)
    cfg["deliverables"] = [Deliverable.from_dict(d) for d in cfg["deliverables"]]
    return cfg


def seconds_to_frame(t: float, fps: float, total_frames: int) -> int:
    """File time (s from the first rendered frame) to a timeline frame offset, clamped inside the timeline."""
    f = int(math.floor(t * fps + 1e-6))
    return max(0, min(f, max(total_frames - 1, 0)))


def markers_from_report(report: dict, fps: float, total_frames: int, deliverable: str) -> list[Marker]:
    """One marker per located issue. Failed checks with no location get one marker at the start."""
    out: list[Marker] = []
    for r in report.get("results", []):
        if r["status"] != "fail":
            continue
        color = COLORS.get(r["check"], "Rose")
        issues = r.get("issues") or [{"start": 0.0, "end": 0.0, "note": r["message"]}]
        for i, issue in enumerate(issues):
            frame = seconds_to_frame(issue["start"], fps, total_frames)
            end = issue["end"] if issue["end"] is not None and not math.isnan(issue["end"]) else issue["start"]
            dur = max(1, int(round((end - issue["start"]) * fps)))
            dur = min(dur, max(total_frames - frame, 1))
            out.append(Marker(
                frame=frame, color=color,
                name=f"QC {r['check']}: {issue['note']}"[:60],
                note=f"[{deliverable}] {r['message']}",
                duration=dur, custom=f"{TAG}|{deliverable}|{r['check']}|{i}"))
    out.sort(key=lambda m: m.frame)
    return out


def merge_markers(markers: list[Marker]) -> list[Marker]:
    """One marker per problem: the same check at the same frame in several deliverables becomes one marker
    whose note lists each deliverable (instead of a pile of markers one frame apart)."""
    merged: dict[tuple[int, str], Marker] = {}
    for m in sorted(markers, key=lambda m: m.frame):
        _, who, check, idx = m.custom.split("|")
        key = (m.frame, check)
        if key in merged:
            first = merged[key]
            _, whos, _, i0 = first.custom.split("|")
            first.custom = f"{TAG}|{whos}+{who}|{check}|{i0}"
            first.note += "\n" + m.note
            first.duration = max(first.duration, m.duration)
        else:
            merged[key] = Marker(m.frame, m.color, m.name, m.note, m.duration, m.custom)
    return sorted(merged.values(), key=lambda m: m.frame)


def run_media_qc(command: list[str], media: str, spec: dict, report_dir: str) -> dict:
    """Runs the media-qc CLI on a rendered file and returns its JSON report (exit 1 = checks failed, still a report)."""
    os.makedirs(report_dir, exist_ok=True)
    base = os.path.splitext(os.path.basename(media))[0]
    js, html = os.path.join(report_dir, base + ".qc.json"), os.path.join(report_dir, base + ".qc.html")
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump(spec, f)  # JSON is valid YAML, so media-qc reads it like its own spec files
        spec_path = f.name
    try:
        p = subprocess.run([*command, "check", media, "-s", spec_path, "--json", js, "--html", html, "-q"],
                           capture_output=True, text=True,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    finally:
        os.remove(spec_path)
    if p.returncode not in (0, 1):
        raise RuntimeError(f"media-qc could not run (exit {p.returncode}): {p.stderr.strip()[-400:]}")
    with open(js, encoding="utf-8") as f:
        report = json.load(f)
    report["html"] = html
    return report


def summary(report: dict) -> str:
    bad = [f"{r['check']} ({r['message']})" for r in report["results"] if r["status"] == "fail"]
    return "PASS" if not bad else "FAIL: " + "; ".join(bad)
