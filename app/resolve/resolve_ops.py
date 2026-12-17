# Copied from Deliver & Verify (github.com/Choky59/deliver-and-verify), deliver_and_verify/resolve_ops.py.
"""The calls into DaVinci Resolve's scripting API: render one deliverable, and manage QC markers."""

from __future__ import annotations

import os
import time

from .core import TAG, Deliverable, Marker

SCALING = {"fit": "scaleToFit", "crop": "scaleToCrop", "stretch": "stretch", "none": "centerCrop"}


class RenderError(RuntimeError):
    pass


def timeline_info(project, timeline) -> dict:
    fps = float(timeline.GetSetting("timelineFrameRate") or project.GetSetting("timelineFrameRate"))
    return {
        "fps": fps,
        "width": int(timeline.GetSetting("timelineResolutionWidth") or project.GetSetting("timelineResolutionWidth")),
        "height": int(timeline.GetSetting("timelineResolutionHeight") or project.GetSetting("timelineResolutionHeight")),
        "frames": int(timeline.GetEndFrame() - timeline.GetStartFrame()),
    }


def render(project, timeline, d: Deliverable, target_dir: str, scaling: str | None = None, log=print) -> str:
    """Renders the whole timeline with this deliverable's format and size; returns the output file path.

    The render job is removed from the queue afterwards, and any project setting changed for it is restored."""
    info = timeline_info(project, timeline)
    width, height = d.width or info["width"], d.height or info["height"]
    project.SetCurrentTimeline(timeline)
    if not project.SetCurrentRenderFormatAndCodec(d.format, d.codec):
        raise RenderError(f"Resolve rejected format '{d.format}' / codec '{d.codec}'")
    os.makedirs(target_dir, exist_ok=True)
    name = d.filename or f"{timeline.GetName()} - {d.name}"
    settings = {"SelectAllFrames": True, "TargetDir": target_dir, "CustomName": name, "ExportVideo": True,
                "ExportAudio": True, "FormatWidth": width, "FormatHeight": height,
                "AudioCodec": "aac", "AudioSampleRate": 48000}

    # A size different from the timeline's uses the project's output scaling: set it for this job only
    restore = None
    if scaling and (width, height) != (info["width"], info["height"]):
        restore = project.GetSetting("timelineOutputResMismatchBehavior")
        project.SetSetting("timelineOutputResMismatchBehavior", SCALING.get(scaling, scaling))
    try:
        if not project.SetRenderSettings(settings):
            raise RenderError(f"Resolve rejected the render settings for '{d.name}'")
        job = project.AddRenderJob()
        if not job:
            raise RenderError("could not add the render job")
        log(f"Rendering {d.name} ({width}x{height}) ...")
        project.StartRendering([job], isInteractiveMode=False)
        while project.IsRenderingInProgress():
            time.sleep(0.5)
        status = project.GetRenderJobStatus(job) or {}
        job_info = next((j for j in project.GetRenderJobList() if j.get("JobId") == job), {})
        project.DeleteRenderJob(job)
    finally:
        if restore is not None:
            project.SetSetting("timelineOutputResMismatchBehavior", restore)
    if status.get("JobStatus") != "Complete":
        raise RenderError(f"render of '{d.name}' ended as {status.get('JobStatus')}: {status.get('Error', '')}")
    path = os.path.join(job_info.get("TargetDir", target_dir), job_info.get("OutputFilename", ""))
    if not os.path.isfile(path):
        raise RenderError(f"the render finished but {path} is missing")
    return path


def clear_markers(timeline, deliverable: str | None = None) -> int:
    """Removes markers this plugin added before (all of them, or only one deliverable's). User markers stay."""
    n = 0
    for frame, m in list((timeline.GetMarkers() or {}).items()):
        data = (m.get("customData") or "")
        if data.startswith(TAG + "|") and (deliverable is None or deliverable in data.split("|")[1].split("+")):
            if timeline.DeleteMarkerAtFrame(frame):
                n += 1
    return n


def add_markers(timeline, markers: list[Marker]) -> int:
    """Adds the markers; if a frame already holds one (Resolve allows one per frame), the next free frame is used."""
    taken = set((timeline.GetMarkers() or {}).keys())
    added = 0
    for m in markers:
        frame = m.frame
        while frame in taken:
            frame += 1
        if timeline.AddMarker(frame, m.color, m.name, m.note, m.duration, m.custom):
            taken.add(frame)
            added += 1
    return added
