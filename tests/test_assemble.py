"""The export with real FFmpeg on tiny generated media: a video shot, a still shot, a missing shot, dialogue, an
effect, a looped ambience and music. Checks the length, the size, the loudness target and the subtitles."""

import os
import re
import shutil

import pytest

from app import assemble
from app.project import Project
from app.qc import tools

pytestmark = pytest.mark.skipif(not tools.find("ffmpeg"), reason="needs ffmpeg")


def make(args, dest):
    tools.run(["ffmpeg", "-v", "error", "-y", *args, dest])
    return dest


def take(p, tid, kind, ttype, target, label, path, verdict="approved"):
    p.data["takes"][tid] = {"id": tid, "kind": kind, "target": {"type": ttype, "id": target}, "label": label,
                            "status": "ready", "verdict": verdict, "file": p.rel(path), "stage": "draft",
                            "created": tid, "seed": 1, "prompt": ""}


@pytest.fixture
def film(fake):
    p = Project("Mix")
    d = p.path("src", "x")
    os.makedirs(os.path.dirname(d), exist_ok=True)
    src = os.path.dirname(d)
    vid = make(["-f", "lavfi", "-i", "testsrc2=s=640x360:r=24:d=3"], os.path.join(src, "v.mp4"))  # shorter than 4 s
    img = make(["-f", "lavfi", "-i", "color=c=orange:s=512x512", "-frames:v", "1"], os.path.join(src, "s.png"))
    voice = make(["-f", "lavfi", "-i", "sine=f=220:d=1.5"], os.path.join(src, "voice.mp3"))
    fx = make(["-f", "lavfi", "-i", "sine=f=880:d=0.6"], os.path.join(src, "fx.mp3"))
    amb = make(["-f", "lavfi", "-i", "anoisesrc=d=2:a=0.1"], os.path.join(src, "amb.mp3"))
    music = make(["-f", "lavfi", "-i", "sine=f=330:d=20"], os.path.join(src, "music.mp3"))
    shots = [{"id": "a", "duration": 4.0, "dialogue": [{"text": "[whispers] Hola."}, {"text": "¿Quién eres?"}]},
             {"id": "b", "duration": 3.0, "dialogue": []}, {"id": "c", "duration": 2.0, "dialogue": []}]
    p.data["script"] = {"title": "Mix: test", "scenes": [{"id": "sc", "shots": shots}]}
    p.data["idea"]["aspect"] = "9:16"
    take(p, "t1", "video", "shot", "a", "video", vid)
    take(p, "t2", "image", "shot", "b", "frame", img)
    take(p, "t3", "image", "shot", "c", "frame", img, verdict="rejected")
    take(p, "t4", "dialogue", "shot", "a", "dialogue", voice)
    take(p, "t5", "sfx", "shot", "b", "sfx", fx)
    take(p, "t6", "sfx", "scene", "sc", "ambience", amb)
    take(p, "t7", "music", "film", "film", "music", music)
    return p


def test_timeline_uses_approved_takes_and_places_the_sound(film):
    tl = assemble.timeline(film)
    assert [c["kind"] for c in tl["clips"]] == ["video", "still", "missing"]
    assert [c["start"] for c in tl["clips"]] == [0.0, 4.0, 7.0] and tl["length"] == 9.0
    buses = {a["bus"]: a for a in tl["audio"]}
    assert buses["dialogue"]["start"] == assemble.DIALOGUE_DELAY and buses["sfx"]["start"] == 4.0
    assert buses["ambience"]["length"] == 9.0 and buses["ambience"]["loop"]
    assert buses["music"]["length"] == 9.0


def test_export_makes_the_film(film):
    r = assemble.export(film)
    out = os.path.join(film.dir, r["file"])
    info = tools.ffprobe_json(out)
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    assert (v["width"], v["height"]) == (1080, 1920)
    assert abs(float(info["format"]["duration"]) - 9.0) < 0.15
    assert r["stills"] == 1 and r["missing"] == 1 and r["subtitles"] == 2
    srt = open(os.path.join(r["folder"], "film.srt"), encoding="utf-8").read()
    assert "Hola." in srt and "[whispers]" not in srt
    loud = tools.run(["ffmpeg", "-hide_banner", "-i", out, "-af", "ebur128", "-f", "null", "-"]).stderr
    lufs = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", loud)[-1])
    assert -16.5 < lufs < -12.5
