"""The edit and the export. The film follows the script order: each shot shows its approved video (or, until there is
one, its approved still with a slow push-in), trimmed by the shot's in point and length. The sound is placed by the
same clock: dialogue a moment after its shot starts, the shot's effect at its start, each scene's ambience under the
whole scene, the music under the whole film and ducked whenever someone speaks.

Export = one normalized clip per shot (same size, 30 fps, H.264, on the GPU when there is one), joined without
re-encoding, plus one sound mix normalized to -14 LUFS. The same clips and sound files go to Resolve.
"""

from __future__ import annotations

import os
import time

from . import gpu, prompts
from .project import Project
from .qc import tools

FPS = 30
SIZES = {"16:9": (1920, 1080), "9:16": (1080, 1920), "1:1": (1080, 1080)}
DIALOGUE_DELAY = 0.25
GAIN = {"dialogue": 0.0, "sfx": -6.0, "ambience": -16.0, "music": -14.0}


def _pick(p: Project, tid: str | None, ttype: str, target: str, label: str) -> dict | None:
    """The approved take; else the newest ready one nobody rejected (so a first export works without approving)."""
    t = p.data["takes"].get(tid or "")
    if t and t.get("status") == "ready" and t.get("verdict") == "approved" and not t.get("hidden"):
        return t
    ok = [x for x in p.takes_for(ttype, target) if (x.get("label") or x["kind"]) == label and x["status"] == "ready"
          and x.get("verdict") != "rejected" and not x.get("hidden")]
    return sorted(ok, key=lambda x: x["created"])[-1] if ok else None


def _sound(p: Project, ttype: str, tid: str, label: str) -> dict | None:
    slot = (p.data.get("sound") or {}).get(f"{ttype}:{tid}", {})
    return _pick(p, slot.get(label), ttype, tid, label)


def timeline(p: Project) -> dict:
    """{clips: [...], audio: [...], length}. Times in seconds. Pure data: the window shows it, export renders it."""
    clips, audio = [], []
    t = 0.0
    for sc in (p.data.get("script") or {}).get("scenes", []):
        scene_start = t
        for sh in sc["shots"]:
            dur = float(sh["duration"])
            vt = _pick(p, sh.get("video"), "shot", sh["id"], "video")
            ft = (prompts.keyframe(p, sh, "start", unapproved=True) if prompts.cut_of(sh) == "continuous"
                  else _pick(p, sh.get("frame"), "shot", sh["id"], "frame"))
            if vt:
                src = {"kind": "video", "take": vt["id"], "file": vt["file"], "stage": vt["stage"]}
            elif ft:
                src = {"kind": "still", "take": ft["id"], "file": ft["file"], "stage": ft["stage"]}
            else:
                src = {"kind": "missing", "take": None, "file": None, "stage": None}
            clips.append({"shot": sh["id"], "scene": sc["id"], "start": round(t, 3), "length": dur,
                          "in": float(sh.get("trim_in") or 0.0), **src})
            d = _sound(p, "shot", sh["id"], "dialogue") if sh.get("dialogue") else None  # none when the film has no talking
            if d:
                audio.append({"bus": "dialogue", "file": d["file"], "start": round(t + DIALOGUE_DELAY, 3),
                              "take": d["id"], "shot": sh["id"],
                              "lines": [x["text"] for x in sh.get("dialogue", []) if x.get("text")]})
            s = _sound(p, "shot", sh["id"], "sfx")
            if s:
                audio.append({"bus": "sfx", "file": s["file"], "start": round(t, 3), "take": s["id"],
                              "length": dur + 0.5})
            t += dur
        amb = _sound(p, "scene", sc["id"], "ambience")
        if amb and t > scene_start:
            audio.append({"bus": "ambience", "file": amb["file"], "start": round(scene_start, 3), "take": amb["id"],
                          "length": round(t - scene_start, 3), "loop": True})
    m = _sound(p, "film", "film", "music")
    if m and t:
        audio.append({"bus": "music", "file": m["file"], "start": 0.0, "take": m["id"], "length": round(t, 3)})
    return {"clips": clips, "audio": audio, "length": round(t, 3)}


# ---------------------------------------------------------------- export

def _venc() -> list[str]:
    if gpu.status().get("nvidia"):
        return ["-c:v", "h264_nvenc", "-preset", "p5", "-rc", "vbr", "-cq", "19", "-b:v", "0", "-pix_fmt", "yuv420p"]
    return ["-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p"]


def _font() -> str | None:
    for f in ("segoeuib.ttf", "arialbd.ttf", "arial.ttf"):
        path = os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts", f)
        if os.path.isfile(path):
            return path
    return None


def _esc(path: str) -> str:
    """A path inside an ffmpeg filter argument: forward slashes, the drive colon escaped."""
    return path.replace("\\", "/").replace(":", r"\:").replace("'", r"\'")


def _title_filter(text_file: str, h: int, length: float) -> str:
    font = _font()
    fontopt = f"fontfile='{_esc(font)}':" if font else ""
    end = min(3.5, max(1.5, length - 0.3))
    alpha = f"if(lt(t,0.6),t/0.6,if(lt(t,{end - 0.6:.2f}),1,if(lt(t,{end:.2f}),({end:.2f}-t)/0.6,0)))"
    return (f",drawtext={fontopt}textfile='{_esc(text_file)}':fontsize={h // 13}:fontcolor=white:"
            f"shadowcolor=black@0.7:shadowx=3:shadowy=3:x=(w-text_w)/2:y=h*0.72:alpha='{alpha}'")


def render_clip(p: Project, clip: dict, dest: str, size: tuple[int, int], title: str | None = None) -> str:
    w, h = size
    n = max(1, int(round(clip["length"] * FPS)))
    base = f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1,fps={FPS},format=yuv420p"
    extra = ""
    if title:
        tf = dest + ".title.txt"
        with open(tf, "w", encoding="utf-8") as f:
            f.write(title)
        extra = _title_filter(tf, h, clip["length"])
    if clip["kind"] == "video":
        src = os.path.join(p.dir, clip["file"])
        args = ["ffmpeg", "-v", "error", "-y", "-ss", f"{clip['in']:.3f}", "-i", src, "-an",
                "-vf", base + f",tpad=stop_mode=clone:stop_duration={clip['length'] + 1:.2f}" + extra]
    elif clip["kind"] == "still":
        src = os.path.join(p.dir, clip["file"])
        zoom = (f"scale={2 * w}:{2 * h}:force_original_aspect_ratio=increase,crop={2 * w}:{2 * h},"
                f"zoompan=z='1+0.07*on/{n}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={w}x{h}:fps={FPS},"
                f"setsar=1,format=yuv420p")
        args = ["ffmpeg", "-v", "error", "-y", "-loop", "1", "-framerate", str(FPS), "-t", f"{clip['length']:.3f}",
                "-i", src, "-vf", zoom + extra]
    else:
        args = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                f"color=c=black:s={w}x{h}:r={FPS}:d={clip['length']:.3f}", "-vf", "format=yuv420p" + extra]
    tools.run(args + ["-frames:v", str(n), *_venc(), "-r", str(FPS), "-video_track_timescale", "30000", dest])
    return dest


def probe_length(path: str) -> float:
    try:
        return float(tools.ffprobe_json(path)["format"]["duration"])
    except Exception:  # noqa: BLE001
        return 0.0


def stem(p: Project, ev: dict, dest: str) -> str:
    """One sound file cut (and looped) to its length with short fades, as WAV, for the mix and for Resolve."""
    src = os.path.join(p.dir, ev["file"])
    length = ev.get("length")
    pre = ["-stream_loop", "-1"] if ev.get("loop") else []
    af = "aformat=sample_rates=48000:channel_layouts=stereo"
    if length:
        fade_out = 2.0 if ev["bus"] == "music" else 0.4
        af += (f",atrim=0:{length:.3f},afade=t=in:d={0.8 if ev['bus'] == 'ambience' else 0.02},"
               f"afade=t=out:st={max(0.0, length - fade_out):.3f}:d={fade_out}")
    tools.run(["ffmpeg", "-v", "error", "-y", *pre, "-i", src, "-af", af, "-c:a", "pcm_s16le", dest])
    return dest


def mix(stems: list[dict], total: float, dest: str) -> str:
    """All stems on one clock; the music ducks under the dialogue; the result normalized to -14 LUFS."""
    args = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-t", f"{total:.3f}", "-i",
            "anullsrc=r=48000:cl=stereo"]
    parts, buses = [], {"dialogue": [], "fx": [], "music": []}
    for i, ev in enumerate(stems, start=1):
        args += ["-i", ev["path"]]
        ms = int(round(ev["start"] * 1000))
        parts.append(f"[{i}:a]volume={GAIN[ev['bus']]}dB,adelay={ms}|{ms}[s{i}]")
        bus = "dialogue" if ev["bus"] == "dialogue" else "music" if ev["bus"] == "music" else "fx"
        buses[bus].append(f"[s{i}]")
    parts.append("[0:a]asplit=3[z0][z1][z2]")
    for k, (name, items) in enumerate(buses.items()):
        parts.append(f"[z{k}]{''.join(items)}amix=inputs={len(items) + 1}:normalize=0:duration=first[{name}]")
    parts.append("[dialogue]asplit=2[dia][key]")
    parts.append("[music][key]sidechaincompress=threshold=0.02:ratio=8:attack=20:release=500[ducked]")
    parts.append(f"[dia][fx][ducked]amix=inputs=3:normalize=0:duration=first,atrim=0:{total:.3f}[out]")
    raw = dest + ".raw.wav"
    args += ["-filter_complex", ";".join(parts), "-map", "[out]", "-c:a", "pcm_f32le", raw]
    tools.run(args)
    normalize(raw, dest)
    os.remove(raw)
    return dest


def normalize(src: str, dest: str, target: float = -14.0) -> str:
    """Two-pass loudnorm: measure, then apply the exact gain (one pass misses short films by 2-3 LU)."""
    import json
    import re
    lim = f"loudnorm=I={target}:TP=-1.5:LRA=11"
    err = tools.run(["ffmpeg", "-hide_banner", "-i", src, "-af", lim + ":print_format=json", "-f", "null", "-"]).stderr
    m = json.loads(re.findall(r"\{[^{}]*\}", err)[-1])
    if float(m["input_i"]) < -70:  # silence: nothing to normalize
        tools.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-c:a", "pcm_s16le", dest])
        return dest
    second = (f"{lim}:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}:"
              f"measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true,aresample=48000")
    tools.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-af", second, "-c:a", "pcm_s16le", dest])
    return dest


def srt_time(t: float) -> str:
    ms = int(round(t * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def subtitles(p: Project, tl: dict, dest: str) -> int:
    """Each dialogue take's lines spread over its length, in proportion to how long each line is."""
    rows = []
    for ev in tl["audio"]:
        if ev["bus"] != "dialogue" or not ev.get("lines"):
            continue
        length = probe_length(os.path.join(p.dir, ev["file"])) or 2.0 * len(ev["lines"])
        clean = [l.split("]", 1)[1].strip() if l.startswith("[") and "]" in l else l for l in ev["lines"]]
        total_chars = sum(max(1, len(x)) for x in clean)
        t = ev["start"]
        for line in clean:
            d = length * max(1, len(line)) / total_chars
            rows.append((t, t + d, line))
            t += d
    with open(dest, "w", encoding="utf-8") as f:
        for i, (a, b, text) in enumerate(rows, start=1):
            f.write(f"{i}\n{srt_time(a)} --> {srt_time(b)}\n{text}\n\n")
    return len(rows)


def export(p: Project, progress=lambda x, m=None: None, title: bool = True) -> dict:
    tl = timeline(p)
    if not tl["clips"]:
        raise RuntimeError("The film has no shots yet.")
    size = SIZES.get(p.data["idea"]["aspect"], SIZES["16:9"])
    stamp = time.strftime("%Y%m%d-%H%M%S")
    out = p.path("export", stamp, "film.mp4")
    folder = os.path.dirname(out)
    seg_dir = os.path.join(folder, "clips")
    os.makedirs(seg_dir, exist_ok=True)
    name = (p.data.get("script") or {}).get("title") or p.name
    segs = []
    n = len(tl["clips"])
    for i, c in enumerate(tl["clips"]):
        progress(0.05 + 0.6 * i / n, f"Rendering shot {i + 1} of {n}")
        dest = os.path.join(seg_dir, f"{i + 1:03d}_{c['shot']}.mp4")
        render_clip(p, c, dest, size, title=name if (title and i == 0) else None)
        segs.append(dest)
    progress(0.67, "Joining the shots")
    lst = os.path.join(folder, "clips.txt")
    with open(lst, "w", encoding="utf-8") as f:
        f.writelines(f"file '{s.replace(os.sep, '/')}'\n" for s in segs)
    video = os.path.join(folder, "video.mp4")
    tools.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", video])
    progress(0.75, "Mixing the sound")
    stem_dir = os.path.join(folder, "sound")
    os.makedirs(stem_dir, exist_ok=True)
    stems = []
    for k, ev in enumerate(tl["audio"]):
        path = stem(p, ev, os.path.join(stem_dir, f"{k + 1:03d}_{ev['bus']}.wav"))
        stems.append({**ev, "path": path})
    mixed = os.path.join(folder, "mix.wav")
    mix(stems, tl["length"], mixed)
    progress(0.9, "Writing the film")
    tools.run(["ffmpeg", "-v", "error", "-y", "-i", video, "-i", mixed, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
               "-c:a", "aac", "-b:a", "256k", "-shortest", "-movflags", "+faststart", out])
    n_subs = subtitles(p, tl, os.path.join(folder, "film.srt"))
    os.remove(video)
    return {"file": p.rel(out), "folder": folder, "length": tl["length"], "clips": [p.rel(s) for s in segs],
            "stems": [{"bus": s["bus"], "path": s["path"], "start": s["start"], "shot": s.get("shot")}
                      for s in stems], "subtitles": n_subs, "size": list(size), "at": stamp,
            "stills": sum(1 for c in tl["clips"] if c["kind"] == "still"),
            "missing": sum(1 for c in tl["clips"] if c["kind"] == "missing"),
            "drafts": sum(1 for c in tl["clips"] if c["kind"] == "video" and c["stage"] == "draft")}
