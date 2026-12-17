import json
import time

import pytest

from app import eleven, generations, models, settings
from app.api import Api
from app.project import Project


def wait_for(cond, timeout=5.0):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if cond():
            return True
        time.sleep(0.02)
    return False


def test_status_reads_credits_and_never_returns_the_key(fake):
    s = eleven.status(True)
    assert s["ok"] and s["left"] == fake.limit - fake.credits and s["tier"] == "pro"
    assert "test-key" not in json.dumps(s)


def test_no_key_is_a_readable_error(fake, monkeypatch):
    monkeypatch.delenv("ELEVENLABS_API_KEY")
    assert eleven.status(True) == {"ok": False, "has_key": False, "how": None}
    with pytest.raises(eleven.ElevenError, match="No ElevenLabs key"):
        eleven.flow_create("image", {})


def test_errors_are_plain_words(fake, monkeypatch):
    monkeypatch.setattr(eleven, "_send", lambda *a, **k: (401, {}, b'{"detail":{"message":"bad"}}'))
    with pytest.raises(eleven.ElevenError, match="did not accept the key"):
        eleven.flow_get("image", "x")


def test_image_take_is_collected_downloaded_and_its_cost_learned(fake):
    p = Project("Film")
    p.save()
    gen = generations.Generator()
    take = gen.new_take(p, "image", {"type": "shot", "id": "s1"}, prompt="a lighthouse",
                        model="gemini-3.1-flash-image", settings_={"resolution": "1K"})
    assert take["estimated"] is None  # nothing measured yet
    gen.submit(p, take, lambda dest: {"gen_id": eleven.flow_create("image", {"prompt": "a lighthouse"})})
    assert wait_for(lambda: take["status"] == "ready" and take["cost"] is not None)
    assert open(generations.file_path(p, take), "rb").read().startswith(b"FILE:")
    assert take["cost"] == 40 and take["measured"]
    assert p.data["credits_spent"] == 40
    again = gen.new_take(p, "image", {"type": "shot", "id": "s1"}, prompt="x", model="gemini-3.1-flash-image",
                         settings_={"resolution": "1K"})
    assert again["estimated"] == 40


def test_moderated_generation_fails_free_with_a_clear_reason(fake):
    fake.fail_reason = "moderated"
    p = Project("Film")
    gen = generations.Generator()
    take = gen.new_take(p, "image", {"type": "shot", "id": "s1"}, prompt="x", model="gemini-3.1-flash-image")
    gen.submit(p, take, lambda dest: {"gen_id": eleven.flow_create("image", {})})
    assert wait_for(lambda: take["status"] == "failed")
    assert "content rules" in take["error"] and take["free"]


def test_pending_takes_resume_after_a_restart(fake):
    p = Project("Film")
    gid = eleven.flow_create("video", {"prompt": "x"})
    p.data["takes"]["t1"] = {"id": "t1", "kind": "video", "target": {"type": "shot", "id": "s1"}, "stage": "draft",
                             "prompt": "x", "model": "veo-3.1-fast-generate-001", "settings": {}, "seed": 1,
                             "status": "running", "gen_id": gid, "file": None, "cost": None, "verdict": None}
    p.data["takes"]["t2"] = dict(p.data["takes"]["t1"], id="t2", gen_id=None, status="queued")
    p.save()
    p2 = Project("Film")  # what the next app start reads
    assert generations.Generator().resume(p2) == 1
    assert wait_for(lambda: p2.data["takes"]["t1"]["status"] == "ready")
    assert p2.data["takes"]["t2"]["status"] == "failed"


def test_audio_take_writes_the_file(fake):
    p = Project("Film")
    gen = generations.Generator()
    take = gen.new_take(p, "sfx", {"type": "scene", "id": "sc1"}, prompt="waves", settings_={"duration": 5})
    gen.submit(p, take, lambda dest: eleven.sfx("waves", dest, duration=5) and None)
    assert wait_for(lambda: take["status"] == "ready" and take["cost"] is not None)
    assert take["cost"] == 120 and take["file"].endswith(".mp3")


def test_video_body_follows_each_models_rules():
    start = eleven.ref_generation("g1")
    body, notes = models.video_body("veo-3.1-fast-generate-001", "p", aspect="16:9", duration=5, start=start)
    assert body["duration_secs"] in (4, 6) and body["start_frame"] == start and "negative_prompt" in body
    # Veo character references only without frames, and always 8 s
    body, notes = models.video_body("veo-3.1-generate-001", "p", aspect="9:16", duration=4,
                                    subjects=[start, start, start, start])
    assert body["duration_secs"] == 8 and len(body["images"]) == 3 and "start_frame" not in body
    body, notes = models.video_body("veo-3.1-generate-001", "p", aspect="16:9", duration=8, start=start,
                                    subjects=[start])
    assert "images" not in body and any("can't be combined" in n for n in notes)
    # Seedance: no negative prompt, no character references; square becomes 16:9 with a note
    body, notes = models.video_body("bytedance-seedance-v2-fast", "p", aspect="1:1", duration=10, subjects=[start])
    assert "negative_prompt" not in body and "images" not in body and body["aspect_ratio"] == "16:9"
    assert body["resolution"] == "480p" and len(notes) == 2


def test_new_film_from_a_template_and_idea_saves(fake):
    a = Api()
    v = a.new_project("The Last Lighthouse", "ad")
    assert v["idea"]["duration"] == 30 and v["idea"]["look"] == "commercial"
    assert v["idea"]["style_prompt"] == models.LOOKS["commercial"]
    v = a.set_idea({"text": "A keeper finds a bottle.", "look": "noir", "duration": 9999, "aspect": "4:3",
                    "evil": 1})
    assert v["idea"]["style_prompt"] == models.LOOKS["noir"]
    assert v["idea"]["duration"] == 600 and v["idea"]["aspect"] == "16:9" and "evil" not in v["idea"]
    assert a.new_project("The Last Lighthouse")["error"].startswith("A film called")
    assert [x["name"] for x in a.close_project()["projects"]] == ["The Last Lighthouse"]


def test_settings_keep_secrets_out_of_the_window(fake):
    a = Api()
    a.save_eleven_key("sk-secret")
    a.save_api_key("sk-ant-secret")
    out = json.dumps([a.init(), a.setup_status()])
    assert "sk-secret" not in out and "sk-ant-secret" not in out
    assert settings.load()["eleven_key"] == "sk-secret"
