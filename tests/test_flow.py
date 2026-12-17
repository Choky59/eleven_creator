"""The whole workflow through the API with a fake Claude and a fake ElevenLabs: script, cards, storyboard frames,
approval, draft and final videos, voices and sound, then the timeline."""

import time

import pytest

from app import api as api_mod, claude, eleven, planner
from app.api import Api


def wait(cond, timeout=5.0):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if cond():
            return True
        time.sleep(0.02)
    raise AssertionError("timed out")


SCRIPT = planner.Script(
    title="El último faro", logline="Un guardián decide si deja su isla.",
    cast=[planner.Card(kind="character", name="Tomás", description="old keeper, grey beard, yellow raincoat",
                       voice="old man, gravelly, warm"),
          planner.Card(kind="place", name="Lighthouse", description="white stone lighthouse on black rocks", voice="")],
    scenes=[planner.Scene(title="Tormenta", summary="Tomás encuentra la botella.", ambience="storm, wind",
                          setting="The lighthouse at night, storm, cold lamp light from above",
                          state="Tomás inside by the window, yellow raincoat, holding a wet note",
                          music="low strings", shots=[
                              planner.Shot(duration=5, size="wide", camera="slow push in", action="La isla.",
                                           cast=["Lighthouse"], image_prompt="A lighthouse at night in a storm",
                                           motion_prompt="Waves crash", dialogue=[], sfx="thunder",
                                           end_prompt="The lighthouse fills the frame", cut="cut"),
                              planner.Shot(duration=4, size="close-up", camera="static", action="Tomás lee.",
                                           cast=["Tomás", "nobody"], image_prompt="Tomás reads a wet note",
                                           motion_prompt="He looks up",
                                           dialogue=[planner.Line(character="Tomás", text="[whispers] Soy yo.")],
                                           sfx="", end_prompt="", cut="cut")])])


@pytest.fixture
def a(fake, monkeypatch):
    def fake_ask(system, content, schema, **kw):
        if schema is planner.Script:
            return SCRIPT, {"input_tokens": 1000, "output_tokens": 500}
        if schema is planner.FixedPrompt:
            return planner.FixedPrompt(problem="The note is dry.", image_prompt="Tomás reads a soaking wet note"), {}
        raise AssertionError(schema)
    monkeypatch.setattr(claude, "ask", fake_ask)
    x = Api()
    x.new_project("Faro", "short")
    x.set_idea({"text": "A keeper finds a bottle."})
    return x


def last_body(fake, n):
    """The body of the n-th flow ElevenLabs received (generations are sent from background threads)."""
    wait(lambda: len(fake.flows) >= n)
    return fake.flows[f"g{n}"]["body"]


def run_job(a, method, *args):
    r = getattr(a, method)(*args)
    assert "started" in r, r
    wait(lambda: not a._jobs.snapshot()["running"])
    assert not a._jobs.snapshot()["error"], a._jobs.snapshot()["error"]


def test_whole_flow(a, fake, monkeypatch):
    run_job(a, "write_script", "es")
    v = a.project()
    shots = [s for sc in v["script"]["scenes"] for s in sc["shots"]]
    tomas = next(c for c in v["cast"] if c["name"] == "Tomás")
    assert shots[1]["cast"] == [tomas["id"]]  # unknown names are dropped
    assert shots[1]["dialogue"][0]["character"] == tomas["id"]
    assert v["usage"]["calls"] == 1

    # a reference sheet, approved, becomes the reference of every shot with Tomás
    a.generate_sheet(tomas["id"], 1)
    sheet = next(t for t in a._project.data["takes"].values() if t["target"]["id"] == tomas["id"])
    wait(lambda: sheet["status"] == "ready")
    a.set_verdict(sheet["id"], "approved")
    assert a._project.card(tomas["id"])["sheet"] == sheet["id"]

    a.update_shot(shots[1]["id"], {"cut": "fresh"})  # continuity is tested on its own below
    a.generate_frames(shots[1]["id"], 2)
    body = last_body(fake, 3)
    assert body["images"] == [{"type": "generation", "generation_id": sheet["gen_id"]}]
    assert "close-up on the face" in body["prompt"] and "Style:" in body["prompt"]
    frames = a._project.takes_for("shot", shots[1]["id"], "image")
    wait(lambda: all(t["status"] == "ready" for t in frames))
    a.set_verdict(frames[0]["id"], "approved")
    a.set_verdict(frames[1]["id"], "approved")  # only one approved frame per shot
    assert a._project.shot(shots[1]["id"])["frame"] == frames[1]["id"] and frames[0]["verdict"] is None

    # fix a take: Claude rewrites the prompt and a new take is made
    run_job(a, "fix_take", frames[0]["id"], "the note should be wet", "en")
    assert a._project.shot(shots[1]["id"])["image_prompt"] == "Tomás reads a soaking wet note"
    assert len(a._project.takes_for("shot", shots[1]["id"], "image")) == 3

    # draft video from the approved frame, then the final from the approved draft
    assert a.generate_video(shots[0]["id"])["error"].startswith("Approve a storyboard frame")
    a.generate_video(shots[1]["id"], "draft")
    vbody = last_body(fake, 5)
    assert vbody["start_frame"] == {"type": "generation", "generation_id": frames[1]["gen_id"]}
    assert vbody["model_id"] == "veo-3.1-fast-generate-001" and vbody["duration_secs"] == 4
    draft = a._project.takes_for("shot", shots[1]["id"], "video")[0]
    wait(lambda: draft["status"] == "ready")
    a.set_verdict(draft["id"], "approved")
    a.animate_all("final")
    final = [t for t in a._project.takes_for("shot", shots[1]["id"], "video") if t["stage"] == "final"][0]
    assert final["prompt"] == draft["prompt"] and final["model"] == "veo-3.1-generate-001"

    # voices: dialogue needs one; then the sound for everything
    assert "Choose a voice" in a.generate_dialogue(shots[1]["id"])["error"]
    a.set_card_voice(tomas["id"], {"voice_id": "v1", "name": "Old"})
    v = a.sound_all()
    assert "error" not in v, v
    kinds = sorted(t["label"] for t in a._project.data["takes"].values() if t["kind"] in ("tts", "sfx", "music"))
    assert kinds == ["ambience", "dialogue", "music", "sfx"]
    wait(lambda: all(t["status"] in ("ready", "failed") for t in a._project.data["takes"].values()))
    tts = next(c for c in fake.calls if c[1].startswith("/v1/text-to-speech/v1"))
    assert tts[2]["json"]["model_id"] == "eleven_v3" and tts[2]["json"]["text"] == "[whispers] Soy yo."

    tl = a.timeline()
    assert [c["kind"] for c in tl["clips"]] == ["missing", "video"]
    assert {e["bus"] for e in tl["audio"]} == {"dialogue", "sfx", "ambience", "music"}


def test_delete_and_undo_a_shot(a):
    run_job(a, "write_script", "en")
    sc = a.project()["script"]["scenes"][0]
    shot = sc["shots"][0]
    a.delete_shot(shot["id"])
    assert len(a.project()["script"]["scenes"][0]["shots"]) == 1
    a.restore_shot(sc["id"], 0, shot)
    assert a.project()["script"]["scenes"][0]["shots"][0]["id"] == shot["id"]


def test_nothing_is_sent_without_elevenlabs(a, monkeypatch):
    monkeypatch.delenv("ELEVENLABS_API_KEY")
    monkeypatch.setattr(eleven, "_status_cache", {"at": 0.0, "value": None})
    run_job(a, "write_script", "en")
    assert "Connect ElevenLabs" in a.generate_storyboard()["error"]


def test_pictures_with_chatgpt(a, fake, monkeypatch):
    """Signed in to ChatGPT: pictures go there (no ElevenLabs flow, no credits) with the cast sheet as a reference."""
    from app import chatgpt
    run_job(a, "write_script", "en")
    monkeypatch.setattr(chatgpt, "status", lambda refresh=False: {"ok": True, "logged_in": True, "installed": True})
    asked = []

    def fake_generate(prompt, aspect, refs, dest):
        asked.append((prompt, aspect, refs))
        with open(dest, "wb") as f:
            f.write(b"PNG")
    monkeypatch.setattr(chatgpt, "generate", fake_generate)
    tomas = next(c for c in a._project.data["cast"] if c["name"] == "Tomás")
    a.generate_sheet(tomas["id"], 1)
    sheet = a._project.takes_for("cast", tomas["id"], "image")[0]
    wait(lambda: sheet["status"] == "ready")
    assert sheet["model"] == "chatgpt-image" and sheet["cost"] == 0 and not fake.flows
    a.set_verdict(sheet["id"], "approved")
    shot = a._project.shots()[1]
    a.update_shot(shot["id"], {"cut": "fresh"})
    a.generate_frames(shot["id"], 1)
    frame = a._project.takes_for("shot", shot["id"], "image")[0]
    wait(lambda: frame["status"] == "ready")
    assert asked[-1][2] == [a._project.path(sheet["file"])] and asked[-1][1] == "16:9"
    # the ElevenLabs video gets the ChatGPT picture inline, without the app's own _path key
    a.set_verdict(frame["id"], "approved")
    a.generate_video(shot["id"], "draft")
    body = last_body(fake, 1)
    assert body["start_frame"]["type"] == "inline_base64" and "_path" not in body["start_frame"]
    # choosing ElevenLabs for pictures again
    a.set_image_maker("eleven")
    a.generate_frames(shot["id"], 1)
    assert last_body(fake, 2)["model_id"] == "gemini-3.1-flash-image"


def test_optimize(a, monkeypatch):
    run_job(a, "write_script", "en")
    seen = {}

    def fake_ask(system, content, schema, **kw):
        seen["text"] = content[0]["text"]
        return planner.Optimized(text="Better.", added=["lighting"]), {"input_tokens": 10, "output_tokens": 5}
    monkeypatch.setattr(claude, "ask", fake_ask)
    shot = a._project.shots()[1]
    r = a.optimize_text("image", "Tomás reads", "shot", shot["id"], "es")
    assert r == {"text": "Better.", "added": ["lighting"]}
    assert "Write it in English" in seen["text"] and "Tomás: old keeper" in seen["text"]
    r = a.optimize_text("line", "hola", "shot", shot["id"], "es")
    assert "(the film's language)" in seen["text"]


def test_sublook_and_style_refs(a, fake, monkeypatch):
    from app import chatgpt, models
    a.set_idea({"look": "anime", "sublook": "retro"})
    assert a._project.data["idea"]["style_prompt"] == models.sublook("anime", "retro")["prompt"]
    a.set_idea({"look": "noir"})  # a new look drops the variation
    assert a._project.data["idea"]["sublook"] is None and a._project.data["idea"]["style_prompt"] == models.LOOKS["noir"]

    monkeypatch.setattr(chatgpt, "status", lambda refresh=False: {"ok": True})
    asked = []

    def fake_generate(prompt, aspect, refs, dest):
        asked.append(prompt)
        with open(dest, "wb") as f:
            f.write(b"PNG")
    monkeypatch.setattr(chatgpt, "generate", fake_generate)
    a.generate_style_refs(3)
    takes = a._project.takes_for("style", "film", "image")
    wait(lambda: len(takes) == 3 and all(t["status"] == "ready" for t in takes))
    assert "A keeper finds a bottle." in asked[0] and models.LOOKS["noir"] in asked[0]
    a.set_verdict(takes[0]["id"], "approved")
    a.set_verdict(takes[1]["id"], "approved")  # several can be kept
    refs = a._project.data["idea"]["style_refs"]
    assert [r["take"] for r in refs] == [takes[0]["id"], takes[1]["id"]]
    a.remove_style_ref(refs[0]["id"])
    assert takes[0]["verdict"] is None and len(a._project.data["idea"]["style_refs"]) == 1


def test_seed_only_where_accepted():
    """ElevenLabs refuses `seed` ("Extra inputs are not permitted") on most picture models and on Seedance v2.5."""
    from app import models, prompts

    class P:
        data = {"idea": {"aspect": "16:9"}}
    assert "seed" not in prompts.image_body(P(), "gemini-3.1-flash-image", "x", [], 5)
    assert prompts.image_body(P(), "bytedance-seedream-5-lite", "x", [], 5)["seed"] == 5
    assert "seed" not in models.video_body("bytedance-seedance-v2.5", "x", aspect="16:9", duration=5, seed=5)[0]
    assert models.video_body("veo-3.1-fast-generate-001", "x", aspect="16:9", duration=8, seed=5)[0]["seed"] == 5


def test_no_dialogue(a, monkeypatch):
    """"No dialogue": Claude is told nobody speaks, any line it still writes is dropped, and turning it off clears
    the lines already in the script."""
    run_job(a, "write_script", "en")
    lines = lambda: sum(len(s["dialogue"]) for sc in a._p().data["script"]["scenes"] for s in sc["shots"])  # noqa: E731
    assert lines() == 1
    a.set_idea({"dialogue": False})
    assert lines() == 0
    seen = {}
    real = claude.ask

    def spy(system, content, schema, **kw):
        seen["text"] = str(content)
        return real(system, content, schema, **kw)
    monkeypatch.setattr(claude, "ask", spy)
    run_job(a, "write_script", "en")
    assert "Dialogue: NONE" in seen["text"] and lines() == 0


def test_keyframes_and_cuts(a, fake):
    """Each shot cuts from where the shot before ENDS: shot 2's start waits for a picture of shot 1, uses shot 1's
    end picture as its first reference, and a continuous shot starts on that end picture without a start of its
    own. End pictures grow from the shot's own start. The storyboard run chains it all in film order."""
    from app import prompts
    run_job(a, "write_script", "en")
    s1, s2 = a._project.shots()[:2]
    assert "Approve a picture for shot 1" in a.generate_frames(s2["id"], 1)["error"]
    assert "Approve the start picture" in a.generate_end(s1["id"], 1)["error"]
    run_job(a, "generate_storyboard")
    take = lambda s, label: next(t for t in a._project.takes_for("shot", s["id"], "image")  # noqa: E731
                                 if (t.get("label") or "frame") == label and t["status"] == "ready")
    start1, end1, start2 = take(s1, "frame"), take(s1, "end"), take(s2, "frame")
    assert end1["from_take"] == start1["id"] and start2["from_take"] == end1["id"]  # shot 1 moves, so it has an end
    a.set_verdict(start1["id"], "approved")
    a.set_verdict(end1["id"], "approved")
    assert a._project.shot(s1["id"])["end_frame"] == end1["id"] and a._project.shot(s1["id"])["frame"] == start1["id"]
    a.generate_frames(s2["id"], 1)
    body = next(f["body"] for f in reversed(list(fake.flows.values())) if "another camera" in f["body"]["prompt"])
    assert body["images"][0] == {"type": "generation", "generation_id": end1["gen_id"]}
    a.update_shot(s2["id"], {"cut": "continuous"})
    assert prompts.keyframe(a._project, a._project.shot(s2["id"]), "start")["id"] == end1["id"]
    assert "continuous" in a.generate_frames(s2["id"], 1)["error"]
    a.update_shot(s2["id"], {"cut": "fresh"})
    assert prompts.continuity_source(a._project, a._project.shot(s2["id"]))[0] is None


def test_scene_bible_and_plate(a, fake):
    """Each scene has a setting and a state; the storyboard run makes its master plate first, and once a plate is
    approved every shot of the scene sends it as a reference, with the setting and state in the prompt."""
    run_job(a, "write_script", "en")
    sc = a._project.data["script"]["scenes"][0]
    assert sc["setting"] and sc["state"] and sc["plate"] is None
    run_job(a, "generate_storyboard")
    plates = [t for t in a._project.takes_for("scene", sc["id"], "image") if t["status"] == "ready"]
    assert len(plates) == 1 and plates[0]["label"] == "plate" and "Master plate" in plates[0]["prompt"]
    assert "Scene setting: The lighthouse at night" in plates[0]["prompt"]
    a.set_verdict(plates[0]["id"], "approved")
    assert a._project.data["script"]["scenes"][0]["plate"] == plates[0]["id"]
    s1 = a._project.shots()[0]
    a.generate_frames(s1["id"], 1)
    body = list(fake.flows.values())[-1]["body"]
    assert {"type": "generation", "generation_id": plates[0]["gen_id"]} in body["images"]
    assert "master plate" in body["prompt"] and "Continuity: Tomás inside by the window" in body["prompt"]
    a.update_scene(sc["id"], {"setting": "", "state": "dawn"})
    assert a._project.data["script"]["scenes"][0]["state"] == "dawn"


def test_continuity_check(a, fake, monkeypatch):
    """The supervisor sends the new picture, the picture it cuts from and the cast sheets to Claude, stores the
    verdict on the take, and checks every chosen picture in one run."""
    run_job(a, "write_script", "en")
    run_job(a, "generate_storyboard")
    s1, s2 = a._project.shots()[:2]
    pick = lambda s, label: next(t for t in a._project.takes_for("shot", s["id"], "image")  # noqa: E731
                                 if (t.get("label") or "frame") == label and t["status"] == "ready")
    for t in (pick(s1, "frame"), pick(s1, "end"), pick(s2, "frame")):
        a.set_verdict(t["id"], "approved")
    seen = []

    def fake_ask(system, content, schema, **kw):
        assert schema is planner.Check
        seen.append([c.get("text") for c in content if c["type"] == "text"])
        bad = len(seen) == 3
        return planner.Check(ok=not bad, summary="Tomás changed coat." if bad else "Consistent.", issues=[
            planner.Issue(problem="Tomás wears a blue coat.", fix="Yellow raincoat", severity="high")] if bad else []), {}
    monkeypatch.setattr(claude, "ask", fake_ask)
    t2 = pick(s2, "frame")
    run_job(a, "check_take", t2["id"], "en")
    assert a._project.data["takes"][t2["id"]]["check"]["ok"] is True
    assert any("CUTS FROM" in (x or "") for x in seen[0])
    run_job(a, "check_storyboard", "en")  # the two chosen pictures of shot 1 (shot 2 is already checked)
    checks = [a._project.data["takes"][pick(s1, x)["id"]].get("check") for x in ("frame", "end")]
    assert sum(not c["ok"] for c in checks) == 1 and len(seen) == 3
    assert "error" in a.check_storyboard("en")


def test_bytedance_blocked(a, monkeypatch, tmp_path):
    """When the account has ByteDance turned off, the error says so, Seedance is remembered as blocked and every
    video (new, batch or retried) goes to Veo instead."""
    from app import eleven, models, settings
    monkeypatch.setattr(settings, "FILE", str(tmp_path / "config.json"))
    msg = eleven._readable(403, b'{"detail":{"message":"ByteDance models are disabled by default and require '
                                b'explicit approval before use."}}')
    assert "Veo" in msg and settings.blocked() == ["bytedance"]
    assert models.usable_video("bytedance-seedance-v2-fast", "draft", ["bytedance"]) == "veo-3.1-fast-generate-001"
    assert models.usable_video("bytedance-seedance-v2.5", "final", ["bytedance"]) == "veo-3.1-generate-001"
    assert models.usable_video("bytedance-seedance-v2-fast", "draft", []) == "bytedance-seedance-v2-fast"
    assert a._view()["blocked"] == ["bytedance"]
