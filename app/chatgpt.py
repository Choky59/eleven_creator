"""Pictures with the user's ChatGPT subscription, through OpenAI's Codex CLI signed in with ChatGPT (the same way
Claude Code runs on the Claude subscription). No OpenAI API key and no ElevenLabs credits. Personal use on this PC:
each person signs in with their own ChatGPT account.

Codex runs headless (`codex exec`), makes one image with its built-in image tool, and saves it under
CODEX_HOME/generated_images/<thread id>/; the picture is moved from there into the film."""

from __future__ import annotations

import glob
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
HOME = os.environ.get("CODEX_HOME") or os.path.join(os.path.expanduser("~"), ".codex")
PARALLEL = 3                      # pictures made at the same time (more only waits on ChatGPT's own limits)
TIMEOUT = 600
_sem = threading.Semaphore(PARALLEL)
_cache: dict = {"at": 0.0, "value": None}

ORIENT = {"16:9": "landscape, 16:9", "9:16": "portrait, 9:16", "1:1": "square, 1:1"}


def _ver(path: str) -> tuple:
    m = re.search(r"(\d+)\.(\d+)\.(\d+)", path)
    return tuple(int(x) for x in m.groups()) if m else (0,)


def exe() -> str | None:
    """codex on PATH, else the newest copy bundled with the ChatGPT/Codex extension for VS Code (or Cursor)."""
    found = shutil.which("codex")
    if found:
        return found
    home = os.path.expanduser("~")
    hits = []
    for editor in (".vscode", ".vscode-insiders", ".cursor", ".windsurf"):
        hits += glob.glob(os.path.join(home, editor, "extensions", "openai.chatgpt-*", "bin", "*", "codex.exe"))
    return max(hits, key=_ver) if hits else None


def _run(args: list[str], timeout: int = 30, **kw) -> subprocess.CompletedProcess:
    return subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace",
                          timeout=timeout, creationflags=NO_WINDOW, **kw)


def status(refresh: bool = False) -> dict:
    if not refresh and _cache["value"] and time.time() - _cache["at"] < 60:
        return _cache["value"]
    path = exe()
    st = {"installed": bool(path), "logged_in": False, "ok": False, "version": None, "method": None}
    if path:
        try:
            v = _run([path, "--version"])
            st["version"] = (v.stdout.strip().split() or [None])[-1]
            r = _run([path, "login", "status"])
            out = (r.stdout + r.stderr).strip()
            st["logged_in"] = r.returncode == 0 and "Logged in" in out
            st["method"] = "chatgpt" if "ChatGPT" in out else ("api" if st["logged_in"] else None)
            # Only the subscription: signed in with an API key it would bill OpenAI's API, which the user did not want
            st["ok"] = st["method"] == "chatgpt"
        except (OSError, subprocess.SubprocessError) as e:
            st["error"] = str(e)
    _cache.update(at=time.time(), value=st)
    return st


def open_login() -> None:
    """A console window with `codex login`; the sign-in itself happens in the browser."""
    path = exe()
    if not path:
        raise RuntimeError("Install Codex first.")
    subprocess.Popen(["cmd", "/c", "start", "Sign in with ChatGPT", "cmd", "/k", path, "login"],  # noqa: S603,S607
                     creationflags=NO_WINDOW)
    _cache["value"] = None


def open_install() -> None:
    """npm install -g @openai/codex in a console window (needs Node.js); else the official page."""
    if shutil.which("npm"):
        subprocess.Popen(["cmd", "/c", "start", "Install Codex", "cmd", "/k",  # noqa: S603,S607
                          "npm install -g @openai/codex && echo. && echo Done. Close this window."],
                         creationflags=NO_WINDOW)
    else:
        os.startfile("https://developers.openai.com/codex/cli")  # noqa: S606 - official install page
    _cache["value"] = None


def _ask_text(prompt: str, aspect: str, n_refs: int) -> str:
    refs = ("Use the attached image(s) as references: keep the people, places and objects exactly as they look "
            "in them, and match their style. " if n_refs else "")
    return (f"Use your image generation tool to create exactly one image ({ORIENT.get(aspect, aspect)}). {refs}"
            "No text, captions, logos or watermarks in the image unless the description asks for them.\n\n"
            f"Image description:\n{prompt}\n\n"
            "Do not run commands, do not write files and do not ask questions. When the image is done, reply only: DONE")


def generate(prompt: str, aspect: str, refs: list[str], dest: str) -> None:
    """Makes one picture and saves it at dest (PNG). Raises RuntimeError with a readable reason."""
    path = exe()
    if not path:
        raise RuntimeError("Codex is not installed (Setup, on the Films screen).")
    refs = [r for r in refs if r and os.path.exists(r)][:4]
    with _sem:
        work = tempfile.mkdtemp(prefix="eleven-creator-chatgpt-")
        args = [path, "exec", "--json", "--ephemeral", "--skip-git-repo-check", "--ignore-user-config",
                "-s", "read-only", "-c", "model_reasoning_effort=low"]
        for r in refs:
            args += ["-i", r]
        args.append("-")  # the prompt comes from stdin, after the image list
        try:
            r = _run(args, timeout=TIMEOUT, cwd=work, input=_ask_text(prompt, aspect, len(refs)))
        except subprocess.TimeoutExpired:
            raise RuntimeError("ChatGPT took more than 10 minutes. Try again.") from None
        finally:
            shutil.rmtree(work, ignore_errors=True)
    thread, said, errors = None, [], []
    for line in r.stdout.splitlines():
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if ev.get("type") == "thread.started":
            thread = ev.get("thread_id")
        item = ev.get("item") or {}
        if item.get("type") == "agent_message" and item.get("text"):
            said.append(item["text"])
        if ev.get("type") in ("error", "turn.failed"):
            errors.append(str(ev.get("message") or (ev.get("error") or {}).get("message") or ev))
    pics = sorted(glob.glob(os.path.join(HOME, "generated_images", thread or "-", "*.png")), key=os.path.getmtime)
    if not pics:
        why = errors[-1] if errors else (said[-1] if said and said[-1].strip() != "DONE" else "")
        if not why and r.returncode:
            why = (r.stderr or "").strip().splitlines()[-1:] or [""]
            why = why[0]
        if re.search(r"usage limit|rate limit|429", why, re.I):
            raise RuntimeError("You reached your ChatGPT image limit for now. Wait a while, or use an ElevenLabs "
                               "picture model for this one.")
        raise RuntimeError("ChatGPT did not make the picture" + (f": {why[:300]}" if why else "."))
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    shutil.move(pics[-1], dest)
    shutil.rmtree(os.path.dirname(pics[-1]), ignore_errors=True)
