"""The bridge to DaVinci Resolve. Runs under Resolve's own Python (ResolvePython.exe), which is the only Python
that can import DaVinciResolveScript, so it uses nothing but the standard library and the two modules copied from
Deliver & Verify:

    ResolvePython.exe app/resolve/bridge.py <action> <input.json> <output.json>

actions: status | send (build the timeline) | render | markers
"""

from __future__ import annotations

import json
import os
import re
import sys
import traceback

if __package__ in (None, ""):  # run as a file
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    __package__ = "app.resolve"

from .core import Deliverable, Marker  # noqa: E402
from .resolve_ops import add_markers, render  # noqa: E402

TAG = "eleven-creator"
FIT = {"crop": "scaleToCrop", "fit": "scaleToFit"}


class BridgeError(RuntimeError):
    pass


class ImportFailed(BridgeError):
    """Resolve refused these files (a codec it does not read); the app makes compatible copies and retries."""

    def __init__(self, paths: list[str]):
        super().__init__("Resolve could not import: " + ", ".join(os.path.basename(p) for p in paths))
        self.paths = paths


def connect():
    import DaVinciResolveScript as dvr

    resolve = dvr.scriptapp("Resolve")
    if resolve is None:
        raise BridgeError("DaVinci Resolve is not open (or it is not the Studio version).")
    pm = resolve.GetProjectManager()
    return resolve, pm


def current_project(pm, name: str | None = None):
    if name:
        project = pm.LoadProject(name) or pm.CreateProject(name)
        if not project:
            raise BridgeError(f"Could not open or create the project '{name}' in Resolve.")
        return project
    project = pm.GetCurrentProject()
    if not project:
        raise BridgeError("Resolve is on the project manager screen: open or create a project first.")
    return project


def find_timeline(project, name: str):
    for i in range(1, int(project.GetTimelineCount() or 0) + 1):
        tl = project.GetTimelineByIndex(i)
        if tl and tl.GetName() == name:
            return tl
    raise BridgeError(f"Timeline '{name}' not found.")


def clean_timeline_name(name: str) -> str:
    """Resolve refuses timeline names with the characters Windows forbids in file names (: / \\ * ? " < > |)."""
    name = re.sub(r"\s*:\s*", " - ", name)
    name = re.sub(r'[\\/*?"<>|]+', " ", name)
    return re.sub(r"\s+", " ", name).strip(" .-") or "Eleven Creator"


def unique_timeline_name(project, name: str) -> str:
    name = clean_timeline_name(name)
    names = {project.GetTimelineByIndex(i).GetName() for i in range(1, int(project.GetTimelineCount() or 0) + 1)}
    if name not in names:
        return name
    n = 2
    while f"{name} ({n})" in names:
        n += 1
    return f"{name} ({n})"


def has_video(clip) -> bool:
    """Resolve imports some files it can't decode (e.g. analog DVR .ts) as audio-only clips."""
    return "video" in str(clip.GetClipProperty("Type") or "").lower() and bool(clip.GetClipProperty("Frames"))


def import_items(media_pool, paths: list[str], video: set[str] | None = None) -> dict:
    """path -> MediaPoolItem; reuses clips already in the media pool's root folder.
    Paths in `video` must come in with a video stream, otherwise they count as failed imports."""
    def key(p):
        return os.path.normcase(os.path.abspath(p))

    found = {}
    for clip in media_pool.GetRootFolder().GetClipList() or []:
        fp = clip.GetClipProperty("File Path")
        if fp:
            found[key(fp)] = clip
    missing = [p for p in dict.fromkeys(paths) if key(p) not in found]
    if missing:
        for item in media_pool.ImportMedia(missing) or []:
            found[key(item.GetClipProperty("File Path"))] = item
    video_keys = {key(v) for v in (video or ())}
    failed = [p for p in dict.fromkeys(paths)
              if key(p) not in found or (key(p) in video_keys and not has_video(found[key(p)]))]
    if failed:
        raise ImportFailed(failed)
    return {p: found[key(p)] for p in paths}


def action_status(_: dict) -> dict:
    resolve, pm = connect()
    project = pm.GetCurrentProject()
    return {"running": True, "version": resolve.GetVersionString(),
            "project": project.GetName() if project else None}


def action_send(req: dict) -> dict:
    """Builds the edit as a new timeline: each piece on V1 at its beat, the song on A1, a marker per piece."""
    resolve, pm = connect()
    project = current_project(pm, req.get("project"))
    media_pool = project.GetMediaPool()
    pieces = sorted(req["pieces"], key=lambda p: p["record"])
    audio = req.get("audio") or []
    paths = [p["src_path"] for p in pieces] + ([req["song"]["path"]] if req.get("song") else []) \
        + [a["path"] for a in audio]
    items = import_items(media_pool, paths, video={p["src_path"] for p in pieces})

    name = unique_timeline_name(project, req.get("timeline") or "Eleven Creator")
    tl = media_pool.CreateEmptyTimeline(name)
    if not tl:
        raise BridgeError(f"Resolve did not create the timeline '{name}'.")
    project.SetCurrentTimeline(tl)
    fps = float(req["fps"])
    settings = {"useCustomSettings": "1", "timelineResolutionWidth": str(req["width"]),
                "timelineResolutionHeight": str(req["height"]), "timelineFrameRate": f"{fps:g}",
                "timelineInputResMismatchBehavior": FIT.get(req.get("fit", "crop"), "scaleToCrop")}
    rejected = [k for k, v in settings.items() if not tl.SetSetting(k, v)]
    tl_fps = float(tl.GetSetting("timelineFrameRate") or fps)
    start = int(tl.GetStartFrame())

    infos = []
    for p in pieces:
        # Each piece is placed by its rounded start and end on the timeline, so pieces tile with no gap or overlap
        rec0 = int(round(p["record"] * tl_fps))
        rec1 = int(round((p["record"] + p["length"]) * tl_fps))
        src_fps = float(p["src_fps"])
        first = int(round(p["src_in"] * src_fps))
        count = max(1, int(round((rec1 - rec0) * src_fps / tl_fps)))  # a 60 fps clip on 30 fps uses 2x frames
        # endFrame is exclusive (measured in Resolve 21: first + count gives exactly count frames)
        infos.append({"mediaPoolItem": items[p["src_path"]], "startFrame": first, "endFrame": first + count,
                      "recordFrame": start + rec0, "trackIndex": 1, "mediaType": 1})
    edit_frames = int(round(max(p["record"] + p["length"] for p in pieces) * tl_fps))
    added = list(media_pool.AppendToTimeline(infos) or [])
    refused = [p for p, it in zip(pieces, added + [None] * (len(infos) - len(added))) if it is None]
    if refused:
        media_pool.DeleteTimelines([tl])  # don't leave a half-built timeline behind
        files = sorted({os.path.basename(p["src_path"]) for p in refused})
        raise BridgeError(f"Resolve refused {len(refused)} of {len(infos)} shots "
                          f"(slots {', '.join(str(p['slot']) for p in refused)}) from: {', '.join(files)}.")

    song_added = False
    if req.get("song"):
        s = req["song"]
        song_item = items[s["path"]]
        # an audio clip is addressed in its own "FPS" (the project's rate when it was imported), not the timeline's
        sfps = float(song_item.GetClipProperty("FPS") or tl_fps)
        first = int(round(s["start"] * sfps))
        count = int(round(edit_frames * sfps / tl_fps))  # exactly as long as the video
        song_added = bool(media_pool.AppendToTimeline([{
            "mediaPoolItem": song_item, "startFrame": first, "endFrame": first + count,
            "recordFrame": start, "trackIndex": 1, "mediaType": 2}]))

    # Other sounds, each on its own track (A1 dialogue, A2 effects, A3 ambience, A4 music), placed by time
    audio_added = 0
    if audio:
        need = max(a["track"] for a in audio)
        while (tl.GetTrackCount("audio") or 0) < need:
            if not tl.AddTrack("audio", "stereo"):
                break
        for a in sorted(audio, key=lambda x: (x["track"], x["record"])):
            it = items[a["path"]]
            afps = float(it.GetClipProperty("FPS") or tl_fps)
            count = max(1, int(round(a["length"] * afps)))
            ok = media_pool.AppendToTimeline([{
                "mediaPoolItem": it, "startFrame": 0, "endFrame": count,
                "recordFrame": start + int(round(a["record"] * tl_fps)), "trackIndex": a["track"], "mediaType": 2}])
            audio_added += 1 if ok else 0
        for i, label in enumerate(req.get("audio_names") or [], start=1):
            if i <= (tl.GetTrackCount("audio") or 0):
                tl.SetTrackName("audio", i, label)

    for item, p in zip(added, pieces):
        if p.get("color"):
            item.SetClipColor(p["color"])
    markers = [Marker(frame=int(round(p["record"] * tl_fps)), color=p.get("marker_color", "Blue"),
                      name=p.get("marker_name", "")[:60], note=p.get("marker_note", ""), duration=1,
                      custom=f"{TAG}|{p['slot']}") for p in pieces]
    n_markers = add_markers(tl, markers)
    placed = [{"slot": p["slot"], "record_frame": int(it.GetStart()) - start, "duration": int(it.GetDuration()),
               "source_start": int(it.GetSourceStartFrame()), "source_end": int(it.GetSourceEndFrame())}
              for it, p in zip(added, pieces)]
    song_len = None
    if song_added:
        a1 = tl.GetItemListInTrack("audio", 1) or []
        song_len = int(a1[-1].GetDuration()) if a1 else None
    return {"project": project.GetName(), "timeline": name, "clips": len(added), "song": song_added,
            "audio": audio_added, "audio_wanted": len(audio),
            "song_frames": song_len,
            "markers": n_markers, "fps": tl_fps, "start_frame": start, "end_frame": int(tl.GetEndFrame()),
            "rejected_settings": rejected, "placed": placed}


def action_render(req: dict) -> dict:
    _, pm = connect()
    project = current_project(pm, req.get("project"))
    tl = find_timeline(project, req["timeline"])
    d = Deliverable(name=req.get("name", "QC"), spec={}, filename=req.get("filename"))
    path = render(project, tl, d, req["out_dir"], log=lambda *a: None)
    return {"path": path}


def action_markers(req: dict) -> dict:
    _, pm = connect()
    project = current_project(pm, req.get("project"))
    tl = find_timeline(project, req["timeline"])
    markers = [Marker(**m) for m in req["markers"]]
    return {"added": add_markers(tl, markers)}


ACTIONS = {"status": action_status, "send": action_send, "render": action_render, "markers": action_markers}


def main(argv: list[str]) -> int:
    action, src, dst = argv
    with open(src, encoding="utf-8") as f:
        req = json.load(f)
    try:
        out = {"ok": True, **ACTIONS[action](req)}
    except ImportFailed as e:
        out = {"ok": False, "error": str(e), "import_failed": e.paths}
    except BridgeError as e:
        out = {"ok": False, "error": str(e)}
    except Exception as e:  # noqa: BLE001 - the app shows the error; the trace helps fix it
        out = {"ok": False, "error": f"{type(e).__name__}: {e}", "trace": traceback.format_exc(limit=4)}
    with open(dst, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
