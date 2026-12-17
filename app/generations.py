"""Every generation is a take saved in project.json the moment it is asked for.

A take = {id, kind: image|video|tts|dialogue|sfx|music|voice, target: {type: shot|cast|scene|film|style, id},
stage: draft|final, label, prompt, model, settings, seed, status: queued|running|ready|failed, gen_id, file,
cost, created, verdict: approved|rejected|None, error, notes}.

Images and videos run at ElevenLabs in the background: the app stores the generation id as soon as it has one, so
if the window closes, the next start picks the pending takes up again and downloads them. Audio comes back in the
same request.

Cost: ElevenLabs has no price list in its API, so the app reads the account's used credits before and after a
generation that ran alone and learns the price of that model and setting. With several running at once it uses
the learned price, or leaves the cost empty until one has been measured.
"""

from __future__ import annotations

import os
import random
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Callable

from . import eleven, settings
from .project import Project, new_id

POLL = 4.0
MAX_WAIT = 30 * 60
EXT = {"image": ".png", "video": ".mp4", "tts": ".mp3", "dialogue": ".mp3", "sfx": ".mp3", "music": ".mp3",
       "voice": ".mp3"}


def price_key(take: dict) -> str:
    s = take.get("settings") or {}
    if take["kind"] == "video":
        return f"video|{take['model']}|{s.get('resolution')}|{s.get('duration')}"
    if take["kind"] == "image":
        return f"image|{take['model']}|{s.get('resolution')}"
    if take["kind"] in ("sfx",):
        return f"sfx|{round(float(s.get('duration') or 0))}"
    if take["kind"] == "music":
        return f"music|{round((s.get('length_ms') or 0) / 1000)}"
    return f"{take['kind']}|chars"


def free(take: dict) -> bool:
    """Made outside ElevenLabs (ChatGPT pictures): no credits to measure."""
    return take.get("model") == "chatgpt-image"


def estimate(take: dict) -> int | None:
    """Credits this take will probably cost, from what earlier ones really cost. None = not measured yet."""
    if free(take):
        return 0
    prices = settings.load().get("prices", {})
    if take["kind"] in ("tts", "dialogue", "voice"):
        per = prices.get(price_key(take))
        n = len(take.get("prompt") or "")
        return round(per * n) if per else n  # text to speech costs about one credit per character
    return prices.get(price_key(take))


def learn(take: dict, credits: int) -> None:
    prices = dict(settings.load().get("prices", {}))
    if take["kind"] in ("tts", "dialogue", "voice"):
        n = max(1, len(take.get("prompt") or ""))
        prices[price_key(take)] = round(credits / n, 3)
    else:
        prices[price_key(take)] = int(credits)
    settings.save({"prices": prices})


class Generator:
    def __init__(self, on_change: Callable[[Project, dict], None] | None = None, workers: int = 4):
        self.pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="gen")
        self.on_change = on_change
        self._active = 0
        self._started = 0           # bumps on every start: a take ran alone if nothing started during it
        self._lock = threading.Lock()

    # ---- bookkeeping ----
    def _update(self, p: Project, take: dict, **fields) -> None:
        with p.lock:
            take.update(fields)
            p.data["takes"][take["id"]] = take
            p.save()
        if self.on_change:
            self.on_change(p, take)

    def new_take(self, p: Project, kind: str, target: dict, *, prompt: str, model: str | None = None,
                 stage: str = "draft", settings_: dict | None = None, seed: int | None = None,
                 label: str = "", notes: list[str] | None = None) -> dict:
        take = {"id": new_id("t"), "kind": kind, "target": target, "stage": stage, "label": label,
                "prompt": prompt, "model": model, "settings": settings_ or {},
                "seed": seed if seed is not None else random.randint(1, 2**31 - 2),
                "status": "queued", "gen_id": None, "file": None, "cost": None, "estimated": None,
                "created": time.strftime("%Y-%m-%d %H:%M:%S"), "verdict": None, "error": None,
                "notes": notes or []}
        take["estimated"] = estimate(take)
        with p.lock:
            p.data["takes"][take["id"]] = take
            p.save()
        return take

    # ---- running ----
    def submit(self, p: Project, take: dict, run: Callable[[str], dict | None]) -> None:
        """run(dest) does the work: for flows it returns {"gen_id": ...} right after asking; for audio it writes
        the file to dest and returns None."""
        self.pool.submit(self._run, p, take, run)

    def resume(self, p: Project) -> int:
        """After a restart: collect the takes ElevenLabs was still making."""
        n = 0
        for take in list(p.data["takes"].values()):
            if take["status"] in ("queued", "running") and take.get("gen_id") and take["kind"] in ("image", "video"):
                self.pool.submit(self._collect, p, take, None, None)
                n += 1
            elif take["status"] in ("queued", "running"):
                self._update(p, take, status="failed", error="The app closed before this take was sent. Try again.")
        return n

    def _begin(self) -> tuple[int | None, int]:
        with self._lock:
            alone = self._active == 0
            self._active += 1
            self._started += 1
            mark = self._started
        return (eleven.credits_used() if alone else None), mark

    def _end(self, p: Project, take: dict, before: int | None, mark: int) -> None:
        with self._lock:
            self._active -= 1
            alone = before is not None and self._started == mark and self._active == 0
        cost = None
        if alone:
            after = eleven.credits_used()
            if after is not None and after >= before:
                cost = after - before
                if cost > 0:
                    learn(take, cost)
        if cost is None:
            cost = estimate(take)
        with p.lock:
            p.data["credits_spent"] = int(p.data.get("credits_spent") or 0) + int(cost or 0)
        self._update(p, take, cost=cost, measured=alone)

    def _run(self, p: Project, take: dict, run: Callable[[str], dict | None]) -> None:
        if free(take):
            dest = p.path("takes", take["kind"], take["id"] + EXT[take["kind"]])
            try:
                self._update(p, take, status="running")
                run(dest)
                self._update(p, take, status="ready", file=p.rel(dest), cost=0)
            except Exception as e:  # noqa: BLE001
                self._update(p, take, status="failed", error=str(e) or type(e).__name__)
            return
        before, mark = self._begin()
        dest = p.path("takes", take["kind"], take["id"] + EXT[take["kind"]])
        try:
            self._update(p, take, status="running")
            got = run(dest)
            if got and got.get("gen_id"):
                self._update(p, take, gen_id=got["gen_id"])
                self._collect(p, take, before, mark, counted=True)
                return
            self._update(p, take, status="ready", file=p.rel(dest))
        except Exception as e:  # noqa: BLE001 - stored on the take, shown in the window
            self._update(p, take, status="failed", error=str(e) or type(e).__name__)
            with self._lock:
                self._active -= 1
            return
        self._end(p, take, before, mark)

    def _collect(self, p: Project, take: dict, before: int | None, mark: int | None, counted: bool = False) -> None:
        if not counted:
            with self._lock:
                self._active += 1
                self._started += 1
                mark = self._started
        dest = p.path("takes", take["kind"], take["id"] + EXT[take["kind"]])
        t0 = time.time()
        try:
            while True:
                r = eleven.flow_get(take["kind"], take["gen_id"])
                st = r.get("status")
                if st == "completed" and r.get("content_url"):
                    eleven.download(r["content_url"], dest)
                    self._update(p, take, status="ready", file=p.rel(dest))
                    break
                if r.get("error"):
                    raise eleven.ElevenError(r["error"], reason=r.get("failure_reason"))
                if time.time() - t0 > MAX_WAIT:
                    raise eleven.ElevenError("ElevenLabs is taking more than 30 minutes. Press Retry later to "
                                             "check again; the take is not lost.")
                time.sleep(POLL)
        except Exception as e:  # noqa: BLE001
            failed_at_eleven = isinstance(e, eleven.ElevenError) and getattr(e, "reason", None)
            self._update(p, take, status="failed", error=str(e) or type(e).__name__,
                         free=bool(failed_at_eleven))
            with self._lock:
                self._active -= 1
            return
        self._end(p, take, before, mark if mark is not None else -1)


def file_path(p: Project, take: dict) -> str | None:
    return os.path.join(p.dir, take["file"]) if take.get("file") else None
