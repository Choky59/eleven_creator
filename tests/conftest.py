"""A fake ElevenLabs and a throwaway projects folder, so tests never touch the network, the real key or real films."""

from __future__ import annotations

import json
import re

import pytest

from app import api as api_mod
from app import chatgpt, eleven, generations, project, settings


class FakeEleven:
    """Answers the endpoints the app uses. `credits` grows by `charge[kind]` when a generation completes."""

    def __init__(self):
        self.credits = 1000
        self.limit = 100000
        self.charge = {"image": 40, "video": 800, "tts": 0, "sfx": 120, "music": 600}
        self.flows: dict[str, dict] = {}
        self.polls_before_done = 1
        self.calls: list[tuple[str, str, dict]] = []
        self.fail_reason: str | None = None

    def send(self, method: str, url: str, **kw):
        path = url.replace(eleven.BASE, "")
        self.calls.append((method, path, kw))
        if url.startswith("https://cdn.test/"):
            return 200, {}, b"FILE:" + url.encode()
        if path == "/v1/user/subscription":
            return 200, {}, json.dumps({"tier": "pro", "character_count": self.credits,
                                        "character_limit": self.limit}).encode()
        m = re.fullmatch(r"/v1/flows/(image|video)", path)
        if m and method == "POST":
            gid = f"g{len(self.flows) + 1}"
            self.flows[gid] = {"kind": m.group(1), "polls": 0, "body": kw.get("json")}
            return 200, {}, json.dumps({"id": gid, "status": "pending"}).encode()
        m = re.fullmatch(r"/v1/flows/(image|video)/(\w+)", path)
        if m:
            f = self.flows[m.group(2)]
            f["polls"] += 1
            if self.fail_reason:
                return 200, {}, json.dumps({"status": "failed", "failure_reason": self.fail_reason}).encode()
            if f["polls"] > self.polls_before_done:
                if not f.get("charged"):
                    self.credits += self.charge[f["kind"]]
                    f["charged"] = True
                return 200, {}, json.dumps({"status": "completed",
                                            "content_url": f"https://cdn.test/{m.group(2)}"}).encode()
            return 200, {}, json.dumps({"status": "processing"}).encode()
        if path.startswith("/v1/text-to-speech/"):
            self.credits += len(kw["json"]["text"])
            return 200, {}, b"MP3"
        if path == "/v1/sound-generation":
            self.credits += self.charge["sfx"]
            return 200, {}, b"MP3"
        if path == "/v1/music":
            self.credits += self.charge["music"]
            return 200, {}, b"MP3"
        return 404, {}, b'{"detail": {"message": "not faked"}}'


@pytest.fixture
def fake(monkeypatch, tmp_path):
    f = FakeEleven()
    monkeypatch.setattr(eleven, "_send", f.send)
    monkeypatch.setenv("ELEVENLABS_API_KEY", "test-key")
    monkeypatch.setattr(settings, "FILE", str(tmp_path / "config.local.json"))
    monkeypatch.setattr(project, "PROJECTS", str(tmp_path / "projects"))
    monkeypatch.setattr(api_mod, "PROJECTS", str(tmp_path / "projects"))
    monkeypatch.setattr(generations, "POLL", 0.01)
    monkeypatch.setattr(eleven, "_status_cache", {"at": 0.0, "value": None})
    # never the real ChatGPT: signed out unless a test says otherwise
    monkeypatch.setattr(chatgpt, "status", lambda refresh=False: {"installed": False, "logged_in": False, "ok": False})
    return f
