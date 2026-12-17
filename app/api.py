"""What the Vue window can call (window.pywebview.api.<method>). Every method returns plain JSON; errors come back
as {"error": "..."} so the window can show them as they are. The ElevenLabs and Claude keys never leave Python."""

from __future__ import annotations

import functools
import json
import os
import shutil
import subprocess
import webbrowser

from pydantic import BaseModel, Field

from . import claude, claude_code, eleven, gpu, models, settings
from .generations import Generator
from .jobs import Jobs
from .project import PROJECTS, Project, list_projects, new_id, slug
from .resolve import client as resolve

IMAGE_EXT = (".jpg", ".jpeg", ".png", ".webp")
IDEA_KEYS = {"text", "duration", "aspect", "language", "look", "style_prompt", "notes", "title"}


def safe(fn):
    @functools.wraps(fn)
    def wrapper(self, *a, **kw):
        try:
            return fn(self, *a, **kw)
        except Exception as e:  # noqa: BLE001 - the window shows it
            return {"error": str(e) or type(e).__name__}
    return wrapper


class StyleBible(BaseModel):
    style_prompt: str = Field(description="One line of comma-separated visual style words added to every image and "
                                          "video prompt: medium, lens, lighting, color, texture. English.")
    palette: list[str] = Field(description="4 to 6 main colors as plain names, e.g. 'warm amber'.")
    summary: str = Field(description="Two sentences, in the interface language, describing the look for a beginner.")


class Api:
    def __init__(self):
        self._jobs = Jobs()
        self._project: Project | None = None
        self._window = None
        self._gen = Generator(on_change=self._take_changed)

    def _bind(self, window) -> None:
        self._window = window
        self._jobs.window = window

    def _push(self, fn: str, data) -> None:
        if self._window is not None:
            try:
                self._window.evaluate_js(f"window.{fn} && window.{fn}({json.dumps(data, ensure_ascii=False)})")
            except Exception:  # noqa: BLE001 - the window may be closing
                pass

    def _take_changed(self, p: Project, take: dict) -> None:
        if self._project and self._project.name == p.name:
            self._push("__take", {"take": take, "credits_spent": p.data.get("credits_spent", 0)})

    # ---------- general ----------

    @safe
    def init(self) -> dict:
        st = settings.load()
        return {"projects": list_projects(), "catalog": models.catalog(), "credentials": claude.credentials_status(),
                "eleven": eleven.status(), "lang": st.get("lang"), "project": self._view() if self._project else None}

    @safe
    def set_language(self, lang: str) -> dict:
        if lang not in ("en", "es"):
            return {"error": "Unknown language."}
        settings.save({"lang": lang})
        return {"lang": lang}

    @safe
    def setup_status(self, refresh: bool = False) -> dict:
        from .qc import tools
        try:
            resolve_py = resolve.resolve_python()
        except Exception:  # noqa: BLE001
            resolve_py = None
        return {"ffmpeg": bool(tools.find("ffmpeg") and tools.find("ffprobe")), "resolve": bool(resolve_py),
                "winget": bool(shutil.which("winget")), "gpu": gpu.status(),
                "credentials": claude.credentials_status(refresh), "eleven": eleven.status(refresh)}

    @safe
    def credits(self, refresh: bool = False) -> dict:
        return eleven.status(refresh)

    @safe
    def save_eleven_key(self, key: str) -> dict:
        settings.save({"eleven_key": (key or "").strip() or None})
        return eleven.status(True)

    @safe
    def save_api_key(self, key: str) -> dict:
        settings.save({"api_key": (key or "").strip() or None, "provider": "api"})
        return claude.credentials_status()

    @safe
    def set_provider(self, prov: str) -> dict:
        if prov not in ("subscription", "api"):
            return {"error": "Unknown option."}
        settings.save({"provider": prov})
        return claude.credentials_status()

    @safe
    def claude_login(self) -> dict:
        claude_code.open_login()
        return {"ok": True}

    @safe
    def claude_install(self) -> dict:
        claude_code.open_install()
        return {"ok": True}

    @safe
    def ffmpeg_install(self) -> dict:
        if not shutil.which("winget"):
            webbrowser.open("https://www.gyan.dev/ffmpeg/builds/")
            return {"ok": True, "manual": True}
        subprocess.Popen(["powershell", "-NoProfile", "-NoExit", "-Command",
                          "winget install --id Gyan.FFmpeg -e --accept-source-agreements --accept-package-agreements; "
                          "Write-Host ''; Write-Host 'Done. Go back to Eleven Creator and press Check again.'"],
                         creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))
        return {"ok": True}

    @safe
    def open_url(self, url: str) -> dict:
        if not url.startswith("https://"):
            return {"error": "Only https links."}
        webbrowser.open(url)
        return {"ok": True}

    @safe
    def get_job(self) -> dict:
        return self._jobs.snapshot()

    @safe
    def open_folder(self) -> dict:
        os.startfile(self._p().dir)  # noqa: S606 - the project's own folder
        return {"ok": True}

    # ---------- projects ----------

    def _p(self) -> Project:
        if not self._project:
            raise RuntimeError("Open or create a film first.")
        return self._project

    def _view(self) -> dict:
        p = self._p()
        d = json.loads(json.dumps(p.data))
        d["dir"] = p.dir
        d["media"] = f"/media/{p.name}/"
        d["claude_usd"] = round(claude.cost(d.get("usage") or {}), 2)
        return d

    @safe
    def new_project(self, name: str, template: str = "short") -> dict:
        name = slug(name or "")
        if not name.strip():
            return {"error": "Give the film a name."}
        if os.path.exists(os.path.join(PROJECTS, name)):
            return {"error": f"A film called “{name}” already exists."}
        p = Project(name, template)
        t = models.TEMPLATES.get(template, models.TEMPLATES["short"])
        p.data["idea"].update(duration=t["duration"], aspect=t["aspect"], look=t["look"],
                              style_prompt=models.LOOKS[t["look"]])
        lang = settings.load().get("lang")
        if lang in models.LANGUAGES:
            p.data["idea"]["language"] = lang
        p.save()
        self._project = p
        return self._view()

    @safe
    def open_project(self, name: str) -> dict:
        if not os.path.isfile(os.path.join(PROJECTS, slug(name), "project.json")):
            return {"error": "That film does not exist any more."}
        self._project = Project(name)
        self._gen.resume(self._project)
        return self._view()

    @safe
    def close_project(self) -> dict:
        self._project = None
        return {"projects": list_projects()}

    @safe
    def project(self) -> dict:
        return self._view()

    @safe
    def set_step(self, step: int) -> dict:
        p = self._p()
        with p.lock:
            p.data["step"] = int(step)
            p.save()
        return {"ok": True}

    # ---------- idea and look ----------

    @safe
    def set_idea(self, idea: dict) -> dict:
        p = self._p()
        with p.lock:
            for k, v in (idea or {}).items():
                if k in IDEA_KEYS:
                    p.data["idea"][k] = v
            if "look" in (idea or {}) and "style_prompt" not in idea and idea["look"] in models.LOOKS:
                p.data["idea"]["style_prompt"] = models.LOOKS[idea["look"]]
            d = p.data["idea"]
            d["duration"] = max(10, min(600, int(d.get("duration") or 30)))
            if d.get("aspect") not in models.ASPECTS:
                d["aspect"] = "16:9"
            p.save()
        return self._view()

    @safe
    def pick_images(self, multiple: bool = True) -> dict:
        import webview
        paths = self._window.create_file_dialog(
            webview.FileDialog.OPEN, allow_multiple=multiple,
            file_types=("Images (*.jpg;*.jpeg;*.png;*.webp)", "All files (*.*)"))
        return {"paths": list(paths or [])}

    def _copy_ref(self, p: Project, src: str, folder: str) -> dict:
        if not src.lower().endswith(IMAGE_EXT):
            raise RuntimeError(f"Only images: {os.path.basename(src)}")
        rid = new_id("r")
        dest = p.path("refs", folder, rid + os.path.splitext(src)[1].lower())
        shutil.copy2(src, dest)
        return {"id": rid, "file": p.rel(dest), "name": os.path.basename(src)}

    @safe
    def add_style_refs(self, paths: list[str]) -> dict:
        p = self._p()
        with p.lock:
            for src in paths or []:
                p.data["idea"].setdefault("style_refs", []).append(self._copy_ref(p, src, "style"))
            p.save()
        return self._view()

    @safe
    def remove_style_ref(self, rid: str) -> dict:
        p = self._p()
        with p.lock:
            p.data["idea"]["style_refs"] = [r for r in p.data["idea"].get("style_refs", []) if r["id"] != rid]
            p.save()
        return self._view()

    @safe
    def write_style_bible(self, lang: str = "en") -> dict:
        p = self._p()
        refs = p.data["idea"].get("style_refs", [])
        if not refs:
            return {"error": "Add at least one style reference image first."}

        def job(j: Jobs):
            j.progress(0.1, "Claude is looking at your references…")
            idea = p.data["idea"]
            content: list[dict] = [{"type": "text", "text": (
                f"Film idea: {idea.get('text') or '(not written yet)'}\nChosen look: {idea.get('look')} — "
                f"{models.LOOKS.get(idea.get('look'), '')}\nThese are the style references the filmmaker chose:")}]
            for r in refs[:8]:
                content.append(claude.image(os.path.join(p.dir, r["file"])))
            content.append({"type": "text", "text": "Write the style bible. Write the summary in "
                            + ("Spanish." if lang == "es" else "English.")})
            sb, usage = claude.ask(
                "You are a director of photography. From reference images you write a short style line that "
                "image and video models can follow, so every shot of a film looks like the same film. Describe only "
                "the look (medium, lens, light, color, texture, era), never the subjects in the references.",
                content, StyleBible, effort="low", max_tokens=4000)
            with p.lock:
                p.data["idea"]["style_prompt"] = sb.style_prompt
                p.data["idea"]["palette"] = sb.palette
                p.data["idea"]["style_summary"] = sb.summary
                self._add_usage(p, usage)
                p.save()
            j.progress(1.0, "Style written from your references")

        return self._jobs.start("Style bible", job)

    def _add_usage(self, p: Project, usage: dict) -> None:
        u = p.data.setdefault("usage", {"input_tokens": 0, "output_tokens": 0, "calls": 0})
        for k, v in usage.items():
            u[k] = u.get(k, 0) + int(v or 0)
        u["calls"] = u.get("calls", 0) + 1
