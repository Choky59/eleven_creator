"""A film project: one folder under projects/ with project.json and every file the app made for it.

project.json holds the idea and look, the script (scenes > shots), the cast (characters, places, props), every
take ever generated (images, videos, voices, sounds, music) and the edit. No database."""

from __future__ import annotations

import json
import os
import re
import threading
import time
import uuid

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJECTS = os.path.join(ROOT, "projects")

_lock = threading.RLock()


def slug(name: str) -> str:
    s = re.sub(r"[^\w\- ]+", "", name, flags=re.UNICODE).strip()
    return re.sub(r"\s+", " ", s)[:60] or "film"


def new_id(prefix: str) -> str:
    return f"{prefix}{uuid.uuid4().hex[:8]}"


def empty(name: str, template: str = "short") -> dict:
    return {
        "name": name, "created": time.strftime("%Y-%m-%d %H:%M"), "step": 2, "template": template,
        "idea": {"text": "", "duration": 30, "aspect": "16:9", "language": "en", "look": "cinematic",
                 "style_prompt": "", "style_refs": [], "notes": ""},
        "script": None,      # {title, logline, scenes: [{id, title, summary, shots: [...]}]}
        "cast": [],          # [{id, kind, name, description, refs: [...], sheet: take id, voice: {...}}]
        "takes": {},         # take id -> take (see generations.py)
        "edit": None, "resolve": None, "qc": None, "export": None,
        "usage": {"input_tokens": 0, "output_tokens": 0, "calls": 0},
        "credits_spent": 0,
    }


class Project:
    def __init__(self, name: str, template: str = "short"):
        self.name = slug(name)
        self.dir = os.path.join(PROJECTS, self.name)
        self.file = os.path.join(self.dir, "project.json")
        if os.path.isfile(self.file):
            with open(self.file, encoding="utf-8") as f:
                self.data = json.load(f)
        else:
            self.data = empty(self.name, template)
        self.lock = _lock

    def path(self, *parts: str) -> str:
        p = os.path.join(self.dir, *parts)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        return p

    def rel(self, path: str) -> str:
        return os.path.relpath(path, self.dir).replace("\\", "/")

    def save(self) -> None:
        with _lock:
            os.makedirs(self.dir, exist_ok=True)
            tmp = self.file + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.data, f, ensure_ascii=False, indent=1)
            os.replace(tmp, self.file)

    # ---- lookups ----
    def shots(self) -> list[dict]:
        sc = self.data.get("script") or {}
        return [sh for s in sc.get("scenes", []) for sh in s.get("shots", [])]

    def shot(self, shid: str) -> dict:
        return next(s for s in self.shots() if s["id"] == shid)

    def scene_of(self, shid: str) -> dict:
        sc = self.data.get("script") or {}
        return next(s for s in sc.get("scenes", []) if any(sh["id"] == shid for sh in s.get("shots", [])))

    def card(self, cid: str) -> dict:
        return next(c for c in self.data["cast"] if c["id"] == cid)

    def takes_for(self, target_type: str, target_id: str, kind: str | None = None) -> list[dict]:
        return [t for t in self.data["takes"].values()
                if t["target"]["type"] == target_type and t["target"]["id"] == target_id
                and (kind is None or t["kind"] == kind)]


def list_projects() -> list[dict]:
    out = []
    if os.path.isdir(PROJECTS):
        for name in sorted(os.listdir(PROJECTS)):
            f = os.path.join(PROJECTS, name, "project.json")
            if os.path.isfile(f):
                with open(f, encoding="utf-8") as fh:
                    d = json.load(fh)
                takes = d.get("takes", {}).values()
                cover = next((t["file"] for t in takes if t.get("kind") == "image" and t.get("verdict") == "approved"
                              and t.get("file")), None)
                out.append({"name": name, "created": d.get("created"), "step": d.get("step", 2),
                            "title": (d.get("script") or {}).get("title") or "", "idea": d["idea"].get("text", "")[:140],
                            "shots": sum(len(s.get("shots", [])) for s in (d.get("script") or {}).get("scenes", [])),
                            "takes": len(d.get("takes", {})), "cover": cover})
    return out
