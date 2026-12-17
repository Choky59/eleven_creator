"""Step 9: check the exported film with media-qc (copied from drone_editor/app/qcstep.py, which copied it from the
media-qc project)."""

from __future__ import annotations

import os

from .qc import check_file
from .qc.report import to_html


def spec_for(width: int, height: int, fps: float, has_sound: bool) -> dict:
    spec = {
        "name": f"Eleven Creator {width}x{height} @ {fps:g}",
        "format": {"video": {"codec": "h264", "width": width, "height": height, "pix_fmt": "yuv420p", "fps": fps,
                             "cfr": True}},
        "black": {"max_seconds": 0.5},
        "freeze": {"max_seconds": 1.5},
        "bars": {"max_fraction": 0.02},
    }
    if has_sound:
        spec["format"]["audio"] = {"codec": "aac", "sample_rate": 48000}
        spec["loudness"] = {"integrated_lufs": -14, "tolerance_lu": 1.5, "max_true_peak_dbtp": -1.0}
        spec["clipping"] = {"max_events": 0}
    return spec


def run(path: str, width: int, height: int, fps: float, has_sound: bool, report_dir: str) -> dict:
    report = check_file(path, spec_for(width, height, fps, has_sound))
    data = report.to_dict()
    os.makedirs(report_dir, exist_ok=True)
    html = os.path.join(report_dir, os.path.splitext(os.path.basename(path))[0] + ".qc.html")
    with open(html, "w", encoding="utf-8") as f:
        f.write(to_html(report))
    data["html"] = html
    return data
