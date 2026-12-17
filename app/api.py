"""What the Vue window can call (window.pywebview.api.<method>). Every method returns plain JSON; errors come back
as {"error": "..."} so the window can show them as they are. The ElevenLabs and Claude keys never leave Python."""

from __future__ import annotations

import functools
import json
import os
import time
import threading
import shutil
import subprocess
import webbrowser

from pydantic import BaseModel, Field

from . import assemble, chatgpt, claude, claude_code, eleven, gpu, models, planner, prompts, qcstep, settings
from .generations import Generator
from .jobs import Jobs
from .project import PROJECTS, Project, list_projects, new_id, slug
from .resolve import client as resolve

IMAGE_EXT = (".jpg", ".jpeg", ".png", ".webp")
IDEA_KEYS = {"dialogue", "text", "duration", "aspect", "language", "look", "sublook", "style_prompt", "notes", "title"}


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
        self._gen = Generator(on_change=self._take_changed, workers=8)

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
                "eleven": eleven.status(), "lang": st.get("lang"), "project": self._view() if self._project else None,
                "chatgpt": chatgpt.status(), "image_maker": self._image_maker()}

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
                "credentials": claude.credentials_status(refresh), "eleven": eleven.status(refresh),
                "chatgpt": chatgpt.status(refresh), "image_maker": self._image_maker()}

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
    def chatgpt_login(self) -> dict:
        chatgpt.open_login()
        return {"ok": True}

    @safe
    def chatgpt_install(self) -> dict:
        chatgpt.open_install()
        return {"ok": True}

    @safe
    def chatgpt_status(self, refresh: bool = False) -> dict:
        return chatgpt.status(refresh)

    @safe
    def set_image_maker(self, who: str) -> dict:
        """Who makes the pictures by default: "chatgpt" (the subscription) or "eleven" (credits)."""
        if who not in ("chatgpt", "eleven"):
            return {"error": "Unknown option."}
        settings.save({"image_maker": who})
        return {"image_maker": who}

    # ---------- "Optimize" on any text box ----------

    @safe
    def optimize_text(self, kind: str, text: str, ref_type: str = "", ref_id: str = "", lang: str = "en") -> dict:
        """Claude improves one text box and says what it added. Nothing is saved: the window shows it with Undo."""
        p = self._project
        ctx = []
        if p:
            idea = p.data["idea"]
            sc = p.data.get("script") or {}
            if idea.get("text"):
                ctx.append(f"Idea: {idea['text']}")
            if sc.get("title"):
                ctx.append(f"Title: {sc['title']} — {sc.get('logline', '')}")
            if idea.get("style_prompt") and kind in ("image", "card", "style"):
                ctx.append(f"Look: {idea['style_prompt']}")
            ctx.append(f"Length {idea.get('duration')} s, {idea.get('aspect')}")
            try:
                if ref_type == "shot":
                    sh = p.shot(ref_id)
                    names = [c["name"] for c in p.data["cast"] if c["id"] in sh.get("cast", [])]
                    ctx.append(f"This shot: {sh.get('size')} shot, camera {sh.get('camera')}, {sh.get('duration')} s. "
                               f"Action: {sh.get('action')}. In it: {', '.join(names) or 'nobody named'}. "
                               f"Picture: {sh.get('image_prompt')}")
                    for c in p.data["cast"]:
                        if c["name"] in names and c.get("description"):
                            ctx.append(f"{c['name']}: {c['description']}")
                elif ref_type == "scene":
                    scn = next(x for x in sc.get("scenes", []) if x["id"] == ref_id)
                    ctx.append(f"This scene: {scn.get('title')} — {scn.get('summary')}")
                elif ref_type == "card":
                    c = p.card(ref_id)
                    ctx.append(f"This is the {c['kind']} called {c['name']}.")
            except (KeyError, StopIteration):
                pass
        if not text.strip() and not ctx:
            return {"error": "Write something first."}
        out, usage = planner.optimize(p, kind, text, "\n".join(ctx), lang)
        if p:
            with p.lock:
                self._add_usage(p, usage)
                p.save()
        return {"text": out.text.strip(), "added": out.added}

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
        d["prices"] = settings.load().get("prices", {})
        d["blocked"] = settings.blocked()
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
            idea = idea or {}
            if "look" in idea and "sublook" not in idea:
                p.data["idea"]["sublook"] = None  # a new look starts without a variation
            if ("look" in idea or "sublook" in idea) and "style_prompt" not in idea:
                d = p.data["idea"]
                sub = models.sublook(d.get("look"), d.get("sublook"))
                if sub or d.get("look") in models.LOOKS:
                    d["style_prompt"] = sub["prompt"] if sub else models.LOOKS[d["look"]]
            d = p.data["idea"]
            if idea.get("dialogue") is False:  # no dialogue: the lines already in the script go too
                for sc in (p.data.get("script") or {}).get("scenes", []):
                    for s in sc["shots"]:
                        s["dialogue"] = []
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
            refs = p.data["idea"].get("style_refs", [])
            for r in refs:
                if r["id"] == rid and r.get("take") in p.data["takes"]:
                    p.data["takes"][r["take"]]["verdict"] = None
            p.data["idea"]["style_refs"] = [r for r in refs if r["id"] != rid]
            p.save()
        return self._view()

    STYLE_SHOTS = [
        "An establishing wide shot of the main place where this story happens",
        "A close portrait of the main character of this story, showing their face and clothes",
        "The most emotional moment of this story, a medium shot",
        "A detail shot of an important object or texture from this story",
    ]

    @safe
    def generate_style_refs(self, count: int = 3, model: str | None = None) -> dict:
        """Style reference pictures made from the idea + the chosen look (ChatGPT by default). Keep the ones you
        like with ✓: they become style references for every picture of the film."""
        p = self._p()
        idea = p.data["idea"]
        if not (idea.get("text") or "").strip():
            return {"error": "Write the idea first: the references show your story in the chosen look."}
        model = self._image_model(model, "final")
        self._need_for(model)
        style = idea.get("style_prompt") or models.LOOKS.get(idea.get("look"), "")
        stage = models.IMAGE_MODELS[model]["stage"]
        for what in self.STYLE_SHOTS[: max(1, min(4, int(count)))]:
            prompt = (f"{what}: {idea['text'].strip()}\nLook: {style}.\nThis picture is a style reference for the "
                      "whole film: make the light, color, texture and lens of that look very clear. No text.")
            self._image_take(p, {"type": "style", "id": "film"}, prompt, [], model, stage, "styleref")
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

    # ---------- script ----------

    @safe
    def write_script(self, lang: str = "en") -> dict:
        p = self._p()
        if not p.data["idea"].get("text", "").strip():
            return {"error": "Write the idea first."}

        def job(j: Jobs):
            j.progress(0.05, "Claude is writing the script… (about a minute)")
            sc, usage = planner.write_script(p, lang)
            with p.lock:
                planner.apply_script(p, sc)
                self._add_usage(p, usage)
                p.save()
            n = sum(len(s.shots) for s in sc.scenes)
            j.progress(1.0, f"Script ready: {len(sc.scenes)} scenes, {n} shots")

        return self._jobs.start("Script", job)

    @safe
    def rewrite_scene(self, scene_id: str, instruction: str, lang: str = "en") -> dict:
        p = self._p()

        def job(j: Jobs):
            j.progress(0.1, "Claude is rewriting the scene…")
            s, usage = planner.rewrite_scene(p, scene_id, instruction, lang)
            with p.lock:
                planner.apply_scene(p, scene_id, s)
                self._add_usage(p, usage)
                p.save()
            j.progress(1.0, "Scene rewritten")

        return self._jobs.start("Rewrite scene", job)

    @safe
    def update_script(self, fields: dict) -> dict:
        p = self._p()
        with p.lock:
            for k in ("title", "logline"):
                if k in (fields or {}):
                    p.data["script"][k] = str(fields[k])
            p.save()
        return self._view()

    SHOT_KEYS = {"duration", "size", "camera", "action", "cast", "image_prompt", "motion_prompt", "dialogue", "sfx",
                 "continue_prev", "follows", "cut", "end_prompt", "lens", "angle", "speed", "video_model",
                 "audio"}
    SCENE_KEYS = {"title", "summary", "ambience", "music", "setting", "state"}

    @safe
    def update_shot(self, shid: str, fields: dict) -> dict:
        p = self._p()
        with p.lock:
            s = p.shot(shid)
            for k, v in (fields or {}).items():
                if k in self.SHOT_KEYS:
                    s[k] = v
            s["duration"] = round(max(1.0, min(20.0, float(s["duration"]))), 1)
            p.save()
        return self._view()

    @safe
    def update_scene(self, scid: str, fields: dict) -> dict:
        p = self._p()
        with p.lock:
            sc = next(s for s in p.data["script"]["scenes"] if s["id"] == scid)
            for k, v in (fields or {}).items():
                if k in self.SCENE_KEYS:
                    sc[k] = v
            p.save()
        return self._view()

    @safe
    def add_shot(self, scid: str, after: str | None = None) -> dict:
        p = self._p()
        with p.lock:
            sc = next(s for s in p.data["script"]["scenes"] if s["id"] == scid)
            new = {"id": new_id("sh"), "duration": 4.0, "size": "medium", "camera": "static", "action": "",
                   "cast": [], "image_prompt": "", "motion_prompt": "", "dialogue": [], "sfx": "", "frame": None,
                   "video": None, "continue_prev": False}
            i = next((k + 1 for k, s in enumerate(sc["shots"]) if s["id"] == after), len(sc["shots"]))
            sc["shots"].insert(i, new)
            p.save()
        return self._view()

    @safe
    def add_scene(self) -> dict:
        p = self._p()
        with p.lock:
            if not p.data.get("script"):
                p.data["script"] = {"title": p.name, "logline": "", "scenes": []}
            p.data["script"]["scenes"].append({"id": new_id("sc"), "title": "New scene", "summary": "",
                                               "ambience": "", "music": "", "setting": "", "state": "",
                                               "plate": None, "shots": []})
            p.save()
        return self.add_shot(p.data["script"]["scenes"][-1]["id"])

    @safe
    def delete_shot(self, shid: str) -> dict:
        p = self._p()
        with p.lock:
            for sc in p.data["script"]["scenes"]:
                sc["shots"] = [s for s in sc["shots"] if s["id"] != shid]
            p.save()
        return self._view()

    @safe
    def restore_shot(self, scid: str, index: int, shot: dict) -> dict:
        """Undo for delete_shot: puts the shot back where it was."""
        p = self._p()
        with p.lock:
            sc = next(s for s in p.data["script"]["scenes"] if s["id"] == scid)
            sc["shots"].insert(max(0, min(len(sc["shots"]), int(index))), shot)
            p.save()
        return self._view()

    @safe
    def move_shot(self, shid: str, delta: int) -> dict:
        p = self._p()
        with p.lock:
            for sc in p.data["script"]["scenes"]:
                ids = [s["id"] for s in sc["shots"]]
                if shid in ids:
                    i = ids.index(shid)
                    j = max(0, min(len(ids) - 1, i + int(delta)))
                    sc["shots"].insert(j, sc["shots"].pop(i))
            p.save()
        return self._view()

    # ---------- cast and places ----------

    CARD_KEYS = {"name", "kind", "description", "voice_brief"}

    @safe
    def add_card(self, kind: str = "character") -> dict:
        p = self._p()
        with p.lock:
            p.data["cast"].append({"id": new_id("c"), "kind": kind if kind in planner.SHEET_KINDS else "character",
                                   "name": "", "description": "", "voice_brief": "", "refs": [], "sheet": None,
                                   "voice": None})
            p.save()
        return self._view()

    @safe
    def update_card(self, cid: str, fields: dict) -> dict:
        p = self._p()
        with p.lock:
            c = p.card(cid)
            for k, v in (fields or {}).items():
                if k in self.CARD_KEYS:
                    c[k] = v
            p.save()
        return self._view()

    @safe
    def delete_card(self, cid: str) -> dict:
        p = self._p()
        with p.lock:
            p.data["cast"] = [c for c in p.data["cast"] if c["id"] != cid]
            for s in p.shots():
                s["cast"] = [x for x in s.get("cast", []) if x != cid]
            p.save()
        return self._view()

    @safe
    def add_card_refs(self, cid: str, paths: list[str]) -> dict:
        p = self._p()
        with p.lock:
            c = p.card(cid)
            for src in paths or []:
                c.setdefault("refs", []).append(self._copy_ref(p, src, "cast"))
            p.save()
        return self._view()

    @safe
    def remove_card_ref(self, cid: str, rid: str) -> dict:
        p = self._p()
        with p.lock:
            c = p.card(cid)
            c["refs"] = [r for r in c.get("refs", []) if r["id"] != rid]
            p.save()
        return self._view()

    # ---------- generating takes ----------

    def _image_maker(self) -> str:
        """ChatGPT (subscription) by default when it is signed in, unless the person chose ElevenLabs."""
        want = settings.load().get("image_maker")
        if want == "eleven":
            return "eleven"
        return "chatgpt" if chatgpt.status().get("ok") else "eleven"

    def _image_model(self, model: str | None, stage: str) -> str:
        if model and model in models.IMAGE_MODELS:
            return model
        return "chatgpt-image" if self._image_maker() == "chatgpt" else models.default_model("image", stage)

    def _need_for(self, model: str) -> None:
        if models.provider(model) == "chatgpt":
            st = chatgpt.status()
            if not st.get("ok"):
                raise RuntimeError("Sign in to ChatGPT first (Setup, on the Films screen), or choose an ElevenLabs "
                                   "picture model.")
        else:
            self._need_eleven()

    def _need_eleven(self) -> None:
        st = eleven.status()
        if not st.get("ok"):
            raise RuntimeError(st.get("error") or "Connect ElevenLabs first (Setup, on the Films screen).")

    def _num(self, p: Project, shot: dict) -> int:
        return next(k for k, s in enumerate(p.shots()) if s["id"] == shot["id"]) + 1

    def _frame(self, p: Project, shot: dict, prompt: str | None = None, unapproved: bool = False):
        """(prompt, refs, from-take) for a shot's START picture. It is made from where the shot before ends (its
        end picture, else its start), so that picture must be chosen first. A continuous shot has no start of its
        own: it starts on the end picture of the shot before."""
        if prompts.cut_of(shot) == "continuous":
            prev = prompts.prev_shot(p, shot)
            n = self._num(p, prev) if prev else 0
            raise RuntimeError(f"This shot is continuous: it starts on the end picture of shot {n}. Make or approve "
                               f"that one (or choose another kind of cut).")
        src, cut, needed = prompts.continuity_source(p, shot, unapproved)
        if needed:
            n = self._num(p, prompts.prev_shot(p, shot))
            raise RuntimeError(f"Approve a picture for shot {n} first (its end picture, or its start): this shot "
                               f"cuts from it, so the characters and the place stay the same.")
        text, refs = prompts.shot_image(p, shot, prompt, src, cut, unapproved)
        return text, refs, (src or {}).get("id")

    def _scene(self, p: Project, scid: str) -> dict:
        return next(s for s in p.data["script"]["scenes"] if s["id"] == scid)

    @safe
    def generate_plate(self, scid: str, count: int = 2, model: str | None = None) -> dict:
        """Continuity bible: `count` master plates for a scene (a wide picture of the whole set)."""
        p = self._p()
        model = self._image_model(model, "draft")
        self._need_for(model)
        sc = self._scene(p, scid)
        if not (sc.get("setting") or "").strip() and not prompts.scene_cast(p, sc):
            return {"error": "Describe the scene's setting first (place, time of day, light)."}
        text, refs = prompts.plate_image(p, sc)
        stage = models.IMAGE_MODELS[model]["stage"]
        for _ in range(max(1, min(4, int(count)))):
            self._image_take(p, {"type": "scene", "id": scid}, text, refs, model, stage, "plate")
        return self._view()

    def _end(self, p: Project, shot: dict, unapproved: bool = False):
        """(prompt, refs, from-take) for a shot's END picture, made from its start picture."""
        start = prompts.keyframe(p, shot, "start", unapproved)
        if not start:
            raise RuntimeError("Approve the start picture of this shot first: the end picture grows from it.")
        text, refs = prompts.shot_end_image(p, shot, start)
        return text, refs, start["id"]

    def _image_take(self, p: Project, target: dict, prompt: str, refs: list[dict], model: str, stage: str,
                    label: str, aspect: str | None = None, seed: int | None = None, from_take: str | None = None) -> dict:
        m = models.IMAGE_MODELS[model]
        take = self._gen.new_take(p, "image", target, prompt=prompt, model=model, stage=stage, seed=seed,
                                  settings_={"resolution": m["res"], "aspect": aspect or p.data["idea"]["aspect"],
                                             "refs": len(refs)}, label=label)
        if from_take:
            take["from_take"] = from_take  # the picture of the shot before that this one continues
        if m.get("provider") == "chatgpt":
            paths = [r["_path"] for r in refs if r.get("_path")]
            asp = aspect or p.data["idea"]["aspect"]
            self._gen.submit(p, take, lambda dest: chatgpt.generate(prompt, asp, paths, dest))
            return take
        body = prompts.image_body(p, model, prompt, refs, take["seed"], aspect)
        self._gen.submit(p, take, lambda dest: {"gen_id": eleven.flow_create("image", body)})
        return take

    @safe
    def generate_frames(self, shid: str, count: int = 2, model: str | None = None, prompt: str | None = None) -> dict:
        """Storyboard: `count` still frames for one shot."""
        p = self._p()
        model = self._image_model(model, "draft")
        self._need_for(model)
        shot = p.shot(shid)
        if not (prompt or shot.get("image_prompt", "")).strip():
            return {"error": "This shot has no picture description yet."}
        try:
            text, refs, src = self._frame(p, shot, prompt)
        except RuntimeError as e:
            return {"error": str(e)}
        stage = models.IMAGE_MODELS[model]["stage"]
        for _ in range(max(1, min(4, int(count)))):
            self._image_take(p, {"type": "shot", "id": shid}, text, refs, model, stage, "frame", from_take=src)
        return self._view()

    @safe
    def generate_end(self, shid: str, count: int = 2, model: str | None = None) -> dict:
        """Storyboard: `count` end pictures for one shot (where the action and the camera move end)."""
        p = self._p()
        model = self._image_model(model, "draft")
        self._need_for(model)
        shot = p.shot(shid)
        try:
            text, refs, src = self._end(p, shot)
        except RuntimeError as e:
            return {"error": str(e)}
        stage = models.IMAGE_MODELS[model]["stage"]
        for _ in range(max(1, min(4, int(count)))):
            self._image_take(p, {"type": "shot", "id": shid}, text, refs, model, stage, "end", from_take=src)
        return self._view()

    @safe
    def generate_storyboard(self, model: str | None = None, only_missing: bool = True) -> dict:
        """Every missing keyframe, in film order: each shot's start picture (cut from where the shot before ends),
        then its end picture when the camera or the action moves. Each picture waits for the one it grows from;
        nobody has chosen yet, so the newest one stands in until you approve."""
        p = self._p()
        model = self._image_model(model, "draft")
        self._need_for(model)
        stage = models.IMAGE_MODELS[model]["stage"]

        def has(shot, label):
            return any((t.get("label") or "frame") == label and t["status"] != "failed"
                       for t in p.takes_for("shot", shot["id"], "image"))
        todo = []
        for sc in p.data["script"]["scenes"]:
            plate_made = any(t["status"] != "failed" and t.get("label") == "plate"
                             for t in p.takes_for("scene", sc["id"], "image"))
            if (sc.get("setting") or "").strip() and not sc.get("plate") and not plate_made:
                todo.append((sc["id"], "plate"))
            for sh in sc["shots"]:
                if sh.get("image_prompt"):
                    if prompts.cut_of(sh) != "continuous" and not (only_missing and has(sh, "frame")):
                        todo.append((sh["id"], "start"))
                    if prompts.wants_end(sh) and not (only_missing and has(sh, "end")):
                        todo.append((sh["id"], "end"))
        if not todo:
            return {"error": "Every shot already has its pictures."}

        def job(j: Jobs):
            for k, (shid, which) in enumerate(todo):
                if which == "plate":
                    sc = self._scene(p, shid)
                    j.progress(k / len(todo), f"Master plate: {sc.get('title', '')} ({k + 1} of {len(todo)})")
                    text, refs = prompts.plate_image(p, sc)
                    take = self._image_take(p, {"type": "scene", "id": shid}, text, refs, model, stage, "plate")
                    while p.data["takes"].get(take["id"], {}).get("status") not in ("ready", "failed", None):
                        time.sleep(1)
                    continue
                shot = p.shot(shid)
                n = self._num(p, shot)
                j.progress(k / len(todo), f"Shot {n} {which} ({k + 1} of {len(todo)})")
                try:
                    text, refs, src = (self._frame if which == "start" else self._end)(p, shot, unapproved=True)
                except RuntimeError as e:
                    j.log(f"Stopped at shot {n}: {e}")
                    break
                take = self._image_take(p, {"type": "shot", "id": shid}, text, refs, model, stage,
                                        "frame" if which == "start" else "end", from_take=src)
                while p.data["takes"].get(take["id"], {}).get("status") not in ("ready", "failed", None):
                    time.sleep(1)
            j.progress(1.0, "Storyboard done: approve the start and end picture you want for each shot")
        return self._jobs.start("Storyboard", job)

    @safe
    def generate_sheet(self, cid: str, count: int = 2, model: str | None = None) -> dict:
        p = self._p()
        model = self._image_model(model, "final")
        self._need_for(model)
        card = p.card(cid)
        if not card.get("description", "").strip() and not card.get("refs"):
            return {"error": "Describe the card or add a photo first."}
        text, refs = prompts.card_image(p, card)
        aspect = "16:9" if card["kind"] == "place" else "1:1"
        for _ in range(max(1, min(4, int(count)))):
            self._image_take(p, {"type": "cast", "id": cid}, text, refs, model, "final", "sheet", aspect=aspect)
        return self._view()

    @safe
    def retry_take(self, tid: str) -> dict:
        """A failed or unwanted take, asked again with the same prompt and a new seed."""
        p = self._p()
        t = p.data["takes"][tid]
        self._need_for(t.get("model") or "")
        tgt = t["target"]
        if t["kind"] != "image":
            return self.generate_video(tgt["id"], t["stage"], t["model"]) if t["kind"] == "video" else \
                {"error": "Use the Generate button of that sound."}
        src = None
        text = t["prompt"]
        if tgt["type"] == "shot":
            try:
                text, refs, src = (self._end if t.get("label") == "end" else self._frame)(p, p.shot(tgt["id"]))
            except RuntimeError as e:
                return {"error": str(e)}
        elif tgt["type"] == "scene":
            text, refs = prompts.plate_image(p, self._scene(p, tgt["id"]))
        else:
            _, refs = prompts.card_image(p, p.card(tgt["id"]))
        self._image_take(p, tgt, text, refs, t["model"], t["stage"], t.get("label", ""),
                         aspect=t["settings"].get("aspect"), from_take=src)
        return self._view()

    @safe
    def fix_take(self, tid: str, complaint: str, lang: str = "en") -> dict:
        """Claude looks at the picture, rewrites the shot's prompt, and a new take is made with it."""
        p = self._p()
        t = p.data["takes"][tid]
        self._need_for(t.get("model") or "")
        if t["target"]["type"] != "shot" or not t.get("file"):
            return {"error": "Only finished storyboard frames can be fixed this way."}

        def job(j: Jobs):
            j.progress(0.1, "Claude is looking at the picture…")
            fixed, usage = planner.fix_prompt(p, t, complaint, lang)
            end = t.get("label") == "end"
            key = "end_prompt" if end else "image_prompt"  # an end picture fixes how the shot ends
            with p.lock:
                shot = p.shot(t["target"]["id"])
                shot.setdefault("prompt_history", []).append(shot.get(key) or "")
                shot[key] = fixed.image_prompt
                self._add_usage(p, usage)
                p.save()
            text, refs, src = (self._end if end else self._frame)(p, shot)
            self._image_take(p, t["target"], text, refs, t["model"], t["stage"], "end" if end else "frame",
                             from_take=src)
            j.progress(1.0, fixed.problem)

        return self._jobs.start("Fix take", job)

    def _check(self, p: Project, tid: str, lang: str) -> dict:
        t = p.data["takes"][tid]
        res, usage = planner.check_continuity(p, t, lang)
        with p.lock:
            t["check"] = {"ok": res.ok and not any(i.severity == "high" for i in res.issues), "summary": res.summary,
                          "issues": [i.model_dump() for i in res.issues], "at": time.strftime("%Y-%m-%d %H:%M")}
            self._add_usage(p, usage)
            p.save()
        return t["check"]

    @safe
    def check_take(self, tid: str, lang: str = "en") -> dict:
        """Continuity supervisor: Claude compares one storyboard picture with the bible, the picture it cuts from,
        the master plate and the cast sheets, and lists what breaks continuity."""
        p = self._p()
        t = p.data["takes"][tid]
        if t["target"]["type"] != "shot" or t["kind"] != "image" or not t.get("file"):
            return {"error": "Only finished storyboard pictures can be checked."}

        def job(j: Jobs):
            j.progress(0.1, "Claude is checking continuity…")
            c = self._check(p, tid, lang)
            j.progress(1.0, c["summary"])
        return self._jobs.start("Continuity check", job)

    @safe
    def check_storyboard(self, lang: str = "en") -> dict:
        """Continuity supervisor for every chosen start and end picture that has not been checked yet."""
        p = self._p()
        todo = []
        for sh in p.shots():
            for slot in ("frame", "end_frame"):
                t = p.data["takes"].get(sh.get(slot) or "")
                if t and t.get("file") and not t.get("check"):
                    todo.append(t["id"])
        if not todo:
            return {"error": "Choose some pictures first, or every chosen picture is already checked."}

        def job(j: Jobs):
            bad = 0
            for k, tid in enumerate(todo):
                j.progress(k / len(todo), f"Checking picture {k + 1} of {len(todo)}")
                try:
                    bad += not self._check(p, tid, lang)["ok"]
                except Exception as e:  # one failed check should not stop the rest
                    j.log(f"{tid}: {e}")
            j.progress(1.0, f"{len(todo) - bad} of {len(todo)} pictures keep continuity" +
                       (f"; {bad} need a fix" if bad else ""))
        return self._jobs.start("Continuity check", job)

    @safe
    def set_verdict(self, tid: str, verdict: str | None) -> dict:
        """approved | rejected | None. Approving a frame, sheet or video makes it the one the next steps use."""
        p = self._p()
        if verdict not in ("approved", "rejected", None):
            return {"error": "Unknown verdict."}
        with p.lock:
            t = p.data["takes"][tid]
            if verdict == "approved" and t["status"] != "ready":
                return {"error": "Wait until the take is ready."}
            tgt = t["target"]
            slot = None
            if tgt["type"] == "shot" and t["kind"] == "image":
                slot = (p.shot(tgt["id"]), "end_frame" if t.get("label") == "end" else "frame")
            elif tgt["type"] == "shot" and t["kind"] == "video":
                slot = (p.shot(tgt["id"]), "video")
            elif tgt["type"] == "cast" and t["kind"] == "image":
                slot = (p.card(tgt["id"]), "sheet")
            elif tgt["type"] == "scene" and t["kind"] == "image":
                slot = (self._scene(p, tgt["id"]), "plate")
            elif tgt["type"] == "style":
                # several style references can be kept at once: each approved one joins the film's style refs
                refs = p.data["idea"].setdefault("style_refs", [])
                refs[:] = [r for r in refs if r.get("take") != tid]
                if verdict == "approved":
                    refs.append({"id": "sr_" + tid, "file": t["file"], "name": "ChatGPT" if
                                 models.provider(t.get("model")) == "chatgpt" else "ElevenLabs", "take": tid})
                t["verdict"] = verdict
                p.save()
                return self._view()
            elif t["kind"] in ("dialogue", "sfx", "music", "tts"):
                slot = (p.data.setdefault("sound", {}).setdefault(f"{tgt['type']}:{tgt['id']}", {}),
                        t.get("label") or t["kind"])
            if verdict == "approved":
                for o in p.takes_for(tgt["type"], tgt["id"], t["kind"]):
                    if o["id"] != tid and o.get("verdict") == "approved" and o.get("label") == t.get("label"):
                        o["verdict"] = None
                if slot:
                    slot[0][slot[1]] = tid
            elif slot and slot[0].get(slot[1]) == tid:
                slot[0][slot[1]] = None
            t["verdict"] = verdict
            p.save()
        return self._view()

    @safe
    def delete_take(self, tid: str) -> dict:
        p = self._p()
        with p.lock:
            t = p.data["takes"].get(tid)
            if t and t["status"] in ("queued", "running"):
                return {"error": "Wait until it finishes."}
            if t:
                self.set_verdict(tid, None)
                t["hidden"] = True
            p.save()
        return self._view()

    @safe
    def unhide_take(self, tid: str) -> dict:
        p = self._p()
        with p.lock:
            p.data["takes"][tid].pop("hidden", None)
            p.save()
        return self._view()

    # ---------- library ----------

    @safe
    def recover_list(self, kind: str = "image") -> dict:
        """Recent ElevenLabs generations that are not in this film (for example made on the website)."""
        p = self._p()
        known = {t.get("gen_id") for t in p.data["takes"].values()}
        r = eleven.flow_list(kind, 40)
        items = [x for x in r.get("generations", r.get("items", [])) if x.get("id") not in known
                 and x.get("status") == "completed"]
        return {"items": [{"id": x["id"], "url": x.get("content_url"), "mime": x.get("content_mime_type")}
                          for x in items]}

    @safe
    def recover_import(self, kind: str, gen_id: str) -> dict:
        p = self._p()
        r = eleven.flow_get(kind, gen_id)
        if not r.get("content_url"):
            return {"error": "That generation is not available any more."}
        take = self._gen.new_take(p, kind, {"type": "library", "id": "recovered"}, prompt="(made outside the app)",
                                  model=r.get("model_id"), stage="final", label="recovered")
        dest = p.path("takes", kind, take["id"] + (".png" if kind == "image" else ".mp4"))
        eleven.download(r["content_url"], dest)
        with p.lock:
            take.update(status="ready", gen_id=gen_id, file=p.rel(dest), cost=0)
            p.save()
        return self._view()

    @safe
    def use_take_for(self, tid: str, target_type: str, target_id: str) -> dict:
        """Reuse any picture anywhere: copies the take onto another shot or card and approves it there."""
        p = self._p()
        with p.lock:
            src = p.data["takes"][tid]
            t = dict(src, id=new_id("t"), target={"type": target_type, "id": target_id}, verdict=None,
                     label={"cast": "sheet", "scene": "plate"}.get(target_type) or ("frame" if src["kind"] == "image" else "video"),
                     cost=0, reused_from=tid)
            p.data["takes"][t["id"]] = t
            p.save()
        return self.set_verdict(t["id"], "approved")

    # ---------- animate ----------

    def _prev_shot(self, p: Project, shid: str) -> dict | None:
        shots = p.shots()
        i = next(k for k, s in enumerate(shots) if s["id"] == shid)
        return shots[i - 1] if i > 0 else None

    def _start_frame(self, p: Project, shot: dict) -> tuple[dict | None, str]:
        if prompts.cut_of(shot) == "continuous":
            prev = self._prev_shot(p, shot["id"])
            vt = p.data["takes"].get(prev.get("video")) if prev else None
            if vt and vt.get("file"):
                jpg = prompts.last_frame(os.path.join(p.dir, vt["file"]),
                                         p.path("frames", f"{shot['id']}_from_{vt['id']}.jpg"))
                return eleven.ref_inline(jpg), "the last frame of the previous shot"
        ft = prompts.keyframe(p, shot, "start")
        if ft:
            return prompts.take_ref(p, ft), "the approved frame"
        return None, ""

    @safe
    def generate_video(self, shid: str, stage: str = "draft", model: str | None = None,
                       from_take: str | None = None) -> dict:
        """A video take of one shot. Draft = cheap and fast from the approved frame; final = the chosen model at
        full quality, usually from an approved draft (same prompt and length)."""
        p = self._p()
        self._need_eleven()
        shot = p.shot(shid)
        start, how = self._start_frame(p, shot)
        if not start:
            return {"error": "Approve a storyboard frame for this shot first."}
        if not model and isinstance(shot.get("video_model"), dict):
            model = shot["video_model"].get(stage)
        if any("ByteDance models are disabled" in (t.get("error") or "") for t in p.data["takes"].values()):
            settings.block_family("bytedance")  # takes that failed before the app learned to remember it
        model = models.usable_video(model or settings.load().get(f"video_{stage}"), stage, settings.blocked())
        src = p.data["takes"].get(from_take) if from_take else None
        prompt = src["prompt"] if src else prompts.shot_motion(p, shot)
        end_t = p.data["takes"].get(shot.get("end_frame") or "")
        end = prompts.take_ref(p, end_t) if end_t else None
        body, notes = models.video_body(model, prompt, aspect=p.data["idea"]["aspect"], duration=shot["duration"],
                                        start=start, end=end, audio=bool(shot.get("audio")),
                                        seed=src["seed"] if src else None)
        take = self._gen.new_take(p, "video", {"type": "shot", "id": shid}, prompt=prompt, model=model,
                                  stage=stage, seed=body.get("seed"), label="video",
                                  settings_={"resolution": body["resolution"], "duration": body["duration_secs"],
                                             "start": how, "from": from_take}, notes=notes)
        if "seed" in body:  # some models refuse a seed
            body["seed"] = take["seed"]
        self._gen.submit(p, take, lambda dest: {"gen_id": eleven.flow_create("video", body)})
        return self._view()

    @safe
    def animate_all(self, stage: str = "draft", model: str | None = None) -> dict:
        """Drafts for every shot with an approved frame and no video yet; or finals for every approved draft."""
        p = self._p()
        self._need_eleven()
        n = 0
        for shot in p.shots():
            vids = [t for t in p.takes_for("shot", shot["id"], "video") if t["status"] != "failed" and not t.get("hidden")]
            if stage == "draft":
                if prompts.keyframe(p, shot, "start") and not vids:
                    r = self.generate_video(shot["id"], "draft", model)
                    n += 0 if r.get("error") else 1
            else:
                vt = p.data["takes"].get(shot.get("video") or "")
                has_final = any(t["stage"] == "final" for t in vids)
                if vt and vt["stage"] == "draft" and not has_final:
                    r = self.generate_video(shot["id"], "final", model, from_take=vt["id"])
                    n += 0 if r.get("error") else 1
        if not n:
            return {"error": "Nothing to animate: approve frames (for drafts) or drafts (for finals) first."}
        return self._view()

    @safe
    def set_end_frame(self, shid: str, tid: str | None) -> dict:
        p = self._p()
        with p.lock:
            p.shot(shid)["end_frame"] = tid
            p.save()
        return self._view()

    # ---------- voices ----------

    @safe
    def voices(self, source: str = "mine", search: str = "", gender: str = "") -> dict:
        self._need_eleven()
        if source == "library":
            lang = self._p().data["idea"].get("language", "en") if self._project else ""
            return {"voices": eleven.library_voices(search, gender, lang)}
        return {"voices": eleven.my_voices(search)}

    @safe
    def set_card_voice(self, cid: str, voice: dict | None) -> dict:
        """voice = {voice_id, name, preview_url, public_owner_id?}. A library voice is added to the account first."""
        p = self._p()
        if voice and voice.get("public_owner_id"):
            self._need_eleven()
            vid = eleven.add_library_voice(voice["public_owner_id"], voice["voice_id"], voice.get("name") or "voice")
            voice = dict(voice, voice_id=vid, public_owner_id=None)
        with p.lock:
            p.card(cid)["voice"] = {k: voice.get(k) for k in ("voice_id", "name", "preview_url")} if voice else None
            p.save()
        return self._view()

    @safe
    def design_voice(self, cid: str, description: str, sample: str = "") -> dict:
        p = self._p()
        self._need_eleven()
        card = p.card(cid)

        def job(j: Jobs):
            j.progress(0.1, "ElevenLabs is designing three voices…")
            previews = eleven.design_voice(description, sample)
            out = []
            for i, pv in enumerate(previews):
                dest = p.path("voices", f"{cid}_design_{i + 1}.mp3")
                with open(dest, "wb") as f:
                    f.write(pv["audio"])
                out.append({"generated_voice_id": pv["generated_voice_id"], "file": p.rel(dest)})
            with p.lock:
                card["voice_designs"] = out
                card["voice_brief"] = description
                p.save()
            j.progress(1.0, "Listen to the three voices and keep one")

        return self._jobs.start("Design voice", job)

    @safe
    def keep_designed_voice(self, cid: str, generated_voice_id: str) -> dict:
        p = self._p()
        card = p.card(cid)
        name = f"{card['name'] or 'Voice'} ({p.name})"[:60]
        vid = eleven.create_voice(name, card.get("voice_brief") or name, generated_voice_id)
        d = next((x for x in card.get("voice_designs", []) if x["generated_voice_id"] == generated_voice_id), {})
        with p.lock:
            card["voice"] = {"voice_id": vid, "name": name, "preview_file": d.get("file")}
            card["voice_designs"] = []
            p.save()
        return self._view()

    # ---------- sound ----------

    def _audio_take(self, p: Project, kind: str, target: dict, prompt: str, label: str, run, settings_=None) -> dict:
        take = self._gen.new_take(p, kind, target, prompt=prompt, stage="final", label=label,
                                  settings_=settings_ or {})
        self._gen.submit(p, take, lambda dest: run(dest, take) and None)
        return take

    @safe
    def generate_dialogue(self, shid: str) -> dict:
        p = self._p()
        self._need_eleven()
        shot = p.shot(shid)
        lines = []
        for ln in shot.get("dialogue", []):
            card = next((c for c in p.data["cast"] if c["id"] == ln.get("character")), None)
            if not card or not (card.get("voice") or {}).get("voice_id"):
                return {"error": f"Choose a voice for {ln.get('name') or 'this character'} first (Cast & places)."}
            if ln.get("text", "").strip():
                lines.append({"text": ln["text"].strip(), "voice_id": card["voice"]["voice_id"]})
        if not lines:
            return {"error": "This shot has no dialogue."}
        text = "\n".join(x["text"] for x in lines)
        if len(lines) == 1:
            run = lambda dest, t: eleven.tts(lines[0]["voice_id"], lines[0]["text"], dest, seed=t["seed"])  # noqa: E731
            kind = "tts"
        else:
            run = lambda dest, t: eleven.dialogue(lines, dest, seed=t["seed"])  # noqa: E731
            kind = "dialogue"
        self._audio_take(p, kind, {"type": "shot", "id": shid}, text, "dialogue", run)
        return self._view()

    @safe
    def generate_sfx(self, shid: str) -> dict:
        p = self._p()
        self._need_eleven()
        shot = p.shot(shid)
        text = (shot.get("sfx") or "").strip()
        if not text:
            return {"error": "Describe the sound of this shot first."}
        dur = max(0.5, min(30.0, float(shot["duration"])))
        self._audio_take(p, "sfx", {"type": "shot", "id": shid}, text, "sfx",
                         lambda dest, t: eleven.sfx(text, dest, duration=dur), {"duration": dur})
        return self._view()

    def _scene_length(self, sc: dict) -> float:
        return sum(float(s["duration"]) for s in sc["shots"])

    @safe
    def generate_ambience(self, scid: str) -> dict:
        p = self._p()
        self._need_eleven()
        sc = next(s for s in p.data["script"]["scenes"] if s["id"] == scid)
        text = (sc.get("ambience") or "").strip()
        if not text:
            return {"error": "Describe the background sound of this scene first."}
        dur = max(2.0, min(30.0, self._scene_length(sc)))
        self._audio_take(p, "sfx", {"type": "scene", "id": scid}, text, "ambience",
                         lambda dest, t: eleven.sfx(text + ", seamless ambience", dest, duration=dur, loop=True),
                         {"duration": dur, "loop": True})
        return self._view()

    def film_length(self, p: Project) -> float:
        return sum(float(s["duration"]) for s in p.shots()) or float(p.data["idea"]["duration"])

    def music_prompt(self, p: Project) -> str:
        sc = p.data.get("script") or {}
        moods = [s.get("music") for s in sc.get("scenes", []) if s.get("music")]
        arc = "; then ".join(moods) if moods else "cinematic score that fits the story"
        return f"Instrumental film score. {arc}. Clean ending, no vocals."

    @safe
    def generate_music(self, prompt: str | None = None, seconds: float | None = None) -> dict:
        p = self._p()
        self._need_eleven()
        text = (prompt or self.music_prompt(p)).strip()
        length = int(1000 * max(10.0, min(600.0, float(seconds or self.film_length(p)))))
        with p.lock:
            p.data["music_prompt"] = text
            p.save()
        self._audio_take(p, "music", {"type": "film", "id": "film"}, text, "music",
                         lambda dest, t: eleven.music(text, dest, length), {"length_ms": length})
        return self._view()

    @safe
    def sound_all(self) -> dict:
        """Everything the script asks for that has no take yet: dialogue, sound effects, ambience and music."""
        p = self._p()
        self._need_eleven()
        made, problems = 0, []
        have = lambda tt, tid, label: any(  # noqa: E731
            t.get("label") == label and t["status"] != "failed" and not t.get("hidden")
            for t in p.takes_for(tt, tid))
        for sh in p.shots():
            for label, fn, cond in (("dialogue", self.generate_dialogue, sh.get("dialogue")),
                                    ("sfx", self.generate_sfx, sh.get("sfx"))):
                if cond and not have("shot", sh["id"], label):
                    r = fn(sh["id"])
                    if r.get("error"):
                        problems.append(r["error"])
                    else:
                        made += 1
        for sc in (p.data.get("script") or {}).get("scenes", []):
            if sc.get("ambience") and not have("scene", sc["id"], "ambience"):
                r = self.generate_ambience(sc["id"])
                made += 0 if r.get("error") else 1
        if not have("film", "film", "music"):
            r = self.generate_music()
            made += 0 if r.get("error") else 1
        if not made:
            return {"error": problems[0] if problems else "Every sound already has a take."}
        v = self._view()
        v["problems"] = sorted(set(problems))
        return v

    # ---------- edit ----------

    @safe
    def timeline(self) -> dict:
        return assemble.timeline(self._p())

    @safe
    def set_trim(self, shid: str, trim_in: float, duration: float | None = None) -> dict:
        p = self._p()
        with p.lock:
            s = p.shot(shid)
            s["trim_in"] = round(max(0.0, float(trim_in)), 2)
            if duration is not None:
                s["duration"] = round(max(1.0, min(20.0, float(duration))), 2)
            p.save()
        return self._view()

    @safe
    def edit_settings(self, fields: dict) -> dict:
        p = self._p()
        with p.lock:
            e = p.data.get("edit") or {}
            for k in ("title_card",):
                if k in (fields or {}):
                    e[k] = bool(fields[k])
            p.data["edit"] = e
            p.save()
        return self._view()

    # ---------- export, Resolve, check ----------

    @safe
    def export_film(self) -> dict:
        p = self._p()

        def job(j: Jobs):
            title = (p.data.get("edit") or {}).get("title_card", True)
            r = assemble.export(p, j.progress, title=title)
            with p.lock:
                p.data["export"] = r
                p.data["qc"] = None
                p.save()
            notes = []
            if r["missing"]:
                notes.append(f"{r['missing']} shot(s) black: no picture yet")
            if r["stills"]:
                notes.append(f"{r['stills']} still(s)")
            if r["drafts"]:
                notes.append(f"{r['drafts']} draft video(s)")
            j.progress(1.0, "Film exported" + (f" ({', '.join(notes)})" if notes else ""))

        return self._jobs.start("Export", job)

    @safe
    def open_path(self, path: str) -> dict:
        """Opens a report or file the app wrote inside this film's folder (nothing outside it)."""
        p = self._p()
        full = os.path.realpath(path if os.path.isabs(path) else os.path.join(p.dir, path))
        if not full.startswith(os.path.realpath(p.dir) + os.sep) or not os.path.exists(full):
            return {"error": "That file is not in this film's folder."}
        os.startfile(full)  # noqa: S606 - a file inside the film's own folder
        return {"ok": True}

    @safe
    def open_export(self) -> dict:
        p = self._p()
        e = p.data.get("export")
        if not e:
            return {"error": "Export the film first."}
        os.startfile(e["folder"])  # noqa: S606 - the app's own export folder
        return {"ok": True}

    @safe
    def resolve_status(self) -> dict:
        try:
            return resolve.call("status", {}, timeout=30)
        except resolve.ResolveError as e:
            return {"running": False, "error": str(e)}

    TRACKS = {"dialogue": 1, "sfx": 2, "ambience": 3, "music": 4}

    @safe
    def send_to_resolve(self) -> dict:
        p = self._p()
        e = p.data.get("export")
        if not e:
            return {"error": "Export the film first: Resolve gets the same clips and sounds."}

        def job(j: Jobs):
            j.progress(0.1, "Building the timeline in Resolve…")
            tl = assemble.timeline(p)
            w, h = e["size"]
            pieces = []
            for i, (c, clip) in enumerate(zip(tl["clips"], e["clips"]), start=1):
                shot = p.shot(c["shot"])
                pieces.append({"slot": i, "record": c["start"], "length": c["length"],
                               "src_path": os.path.join(p.dir, clip), "src_in": 0.0, "src_fps": assemble.FPS,
                               "color": {"video": "Blue", "still": "Yellow", "missing": "Red"}[c["kind"]],
                               "marker_color": "Blue", "marker_name": f"{i}. {shot.get('size', '')}",
                               "marker_note": f"{shot.get('action', '')}\n{c['kind']} · {c.get('stage') or ''}"})
            audio = [{"path": s["path"], "track": self.TRACKS[s["bus"]], "record": s["start"],
                      "length": assemble.probe_length(s["path"])} for s in e["stems"]]
            title = (p.data.get("script") or {}).get("title") or p.name
            r = resolve.call("send", {"timeline": title, "width": w, "height": h, "fps": assemble.FPS,
                                      "fit": "crop", "pieces": pieces, "audio": audio,
                                      "audio_names": ["Dialogue", "Effects", "Ambience", "Music"]})
            with p.lock:
                p.data["resolve"] = r
                p.save()
            j.progress(1.0, f"Timeline “{r['timeline']}” in Resolve: {r['clips']} clips, {r['audio']} sounds")

        return self._jobs.start("Send to Resolve", job)

    @safe
    def run_qc(self) -> dict:
        p = self._p()
        e = p.data.get("export")
        if not e:
            return {"error": "Export the film first."}

        def job(j: Jobs):
            j.progress(0.2, "Checking the film…")
            w, h = e["size"]
            report = qcstep.run(os.path.join(p.dir, e["file"]), w, h, assemble.FPS, True,
                                os.path.join(e["folder"], "reports"))
            with p.lock:
                p.data["qc"] = report
                p.save()
            j.progress(1.0, "Check: pass" if report["passed"] else "Check: something needs a fix")

        return self._jobs.start("Check", job)
