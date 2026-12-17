"""The ElevenLabs API client: images and videos (flows), voices, dialogue, sound effects, music, assets, speech to
text and the account's credits.

The key comes from the app settings or the ELEVENLABS_API_KEY environment variable. It is never returned to the
window, printed or written to a log. Every error comes back as ElevenError with a sentence a beginner can read.

Tests replace `_send` with a fake, so nothing here talks to the network during pytest.
"""

from __future__ import annotations

import base64
import json
import os
import threading
import time

import requests

from . import settings

BASE = "https://api.elevenlabs.io"
TIMEOUT = 180

# Failure reasons the flows endpoints return, in plain words.
REASONS = {
    "moderated": "ElevenLabs blocked this prompt or image under its content rules. Change the wording or the "
                 "reference and try again (no credits were spent).",
    "invalid_parameters": "ElevenLabs refused one of the settings for this model.",
    "timeout": "The generation took too long at ElevenLabs. Try again.",
}


class ElevenError(Exception):
    def __init__(self, message: str, status: int | None = None, reason: str | None = None):
        super().__init__(message)
        self.status = status
        self.reason = reason


def key() -> str | None:
    return settings.load().get("eleven_key") or os.environ.get("ELEVENLABS_API_KEY") or None


def key_source() -> str | None:
    if settings.load().get("eleven_key"):
        return "saved in the app"
    if os.environ.get("ELEVENLABS_API_KEY"):
        return "ELEVENLABS_API_KEY"
    return None


# ---------------------------------------------------------------- transport

def _send(method: str, url: str, **kw) -> tuple[int, dict, bytes]:
    r = requests.request(method, url, timeout=kw.pop("timeout", TIMEOUT), **kw)
    return r.status_code, dict(r.headers), r.content


def _readable(status: int, body: bytes) -> str:
    detail = ""
    try:
        d = json.loads(body.decode("utf-8", "replace"))
        det = d.get("detail", d)
        if isinstance(det, dict):
            detail = det.get("message") or det.get("status") or json.dumps(det)[:300]
        elif isinstance(det, list):
            detail = "; ".join(str(x.get("msg", x)) if isinstance(x, dict) else str(x) for x in det)[:300]
        else:
            detail = str(det)[:300]
    except (ValueError, AttributeError):
        detail = body[:200].decode("utf-8", "replace")
    if "bytedance models are disabled" in detail.lower():
        settings.block_family("bytedance")
        return ("Your ElevenLabs account does not have the ByteDance (Seedance) models turned on. The app now uses "
                "Veo instead: press Try again. To use Seedance, ask ElevenLabs support to enable it for your account.")
    if status == 401:
        return ("ElevenLabs did not accept the key, or the key is not allowed to use this feature. "
                "Check its permissions at elevenlabs.io → Developers → API keys.")
    if status == 402 or "quota" in detail.lower() or "credits" in detail.lower():
        return "Not enough ElevenLabs credits for this generation. " + detail
    if status == 422 or status == 400:
        return "ElevenLabs refused the request: " + detail
    if status == 429:
        return "ElevenLabs is busy or the plan's limit of parallel generations was reached. Try again in a moment."
    return f"ElevenLabs error {status}: {detail}"


def request(method: str, path: str, *, body: dict | None = None, params: dict | None = None,
            files: dict | None = None, data: dict | None = None, raw: bool = False, retries: int = 3,
            timeout: int = TIMEOUT):
    k = key()
    if not k:
        raise ElevenError("No ElevenLabs key. Set ELEVENLABS_API_KEY or paste a key in Setup.")
    headers = {"xi-api-key": k}
    kw: dict = {"headers": headers, "params": params, "timeout": timeout}
    if body is not None:
        kw["json"] = body
    if files is not None:
        kw["files"] = files
        kw["data"] = data or {}
    url = BASE + path
    wait = 2.0
    for attempt in range(retries):
        try:
            status, hdrs, content = _send(method, url, **kw)
        except requests.RequestException as e:
            if attempt == retries - 1:
                raise ElevenError("Could not reach ElevenLabs. Check the internet connection.") from e
            time.sleep(wait)
            wait *= 2
            continue
        if status in (429, 500, 502, 503, 504) and attempt < retries - 1:
            time.sleep(float(hdrs.get("retry-after") or wait))
            wait *= 2
            continue
        if status >= 400:
            raise ElevenError(_readable(status, content), status)
        if raw:
            return content, hdrs
        return json.loads(content.decode("utf-8")) if content else {}
    raise ElevenError("ElevenLabs did not answer.")


# ---------------------------------------------------------------- account

_status_cache: dict = {"at": 0.0, "value": None}
_status_lock = threading.Lock()


def status(refresh: bool = False) -> dict:
    """Key present, plan and credits. Cached for 30 s so the window can ask often."""
    if not key():
        return {"ok": False, "has_key": False, "how": None}
    with _status_lock:
        if not refresh and _status_cache["value"] and time.time() - _status_cache["at"] < 30:
            return _status_cache["value"]
    try:
        s = request("GET", "/v1/user/subscription", retries=1, timeout=20)
        used, limit = int(s.get("character_count") or 0), int(s.get("character_limit") or 0)
        v = {"ok": True, "has_key": True, "how": key_source(), "tier": s.get("tier"), "used": used,
             "limit": limit, "left": max(0, limit - used), "reset": s.get("next_character_count_reset_unix")}
    except ElevenError as e:
        v = {"ok": False, "has_key": True, "how": key_source(), "error": str(e)}
    with _status_lock:
        _status_cache.update(at=time.time(), value=v)
    return v


def credits_used() -> int | None:
    """The account's used credits right now (not cached), to measure what one generation cost."""
    try:
        return int(request("GET", "/v1/user/subscription", retries=2, timeout=20).get("character_count") or 0)
    except ElevenError:
        return None


# ---------------------------------------------------------------- images and videos (flows)

def ref_inline(path: str) -> dict:
    """A local picture as a reference. Big pictures (a 2.7 MB ChatGPT PNG, for example) go as a JPEG so the request
    stays small. `_path` stays on the dict for other picture makers; it is removed before anything is sent."""
    ext = os.path.splitext(path)[1].lower()
    mime = {".png": "image/png", ".webp": "image/webp"}.get(ext, "image/jpeg")
    if os.path.getsize(path) > 1_500_000:
        import io

        from PIL import Image
        with Image.open(path) as im:
            im = im.convert("RGB")
            im.thumbnail((2048, 2048))
            buf = io.BytesIO()
            im.save(buf, "JPEG", quality=92)
        data, mime = buf.getvalue(), "image/jpeg"
    else:
        with open(path, "rb") as f:
            data = f.read()
    return {"type": "inline_base64", "mime_type": mime, "content_base64": base64.b64encode(data).decode(),
            "_path": path}


def _clean(o):
    """Drops the app's own `_keys` (like `_path`) from a request body."""
    if isinstance(o, dict):
        return {k: _clean(v) for k, v in o.items() if not k.startswith("_")}
    if isinstance(o, list):
        return [_clean(v) for v in o]
    return o


def ref_generation(gen_id: str) -> dict:
    return {"type": "generation", "generation_id": gen_id}


def ref_asset(asset_id: str) -> dict:
    return {"type": "asset", "asset_id": asset_id}


def flow_create(kind: str, body: dict) -> str:
    """kind = image | video. Returns the generation id; the result is collected with flow_get."""
    r = request("POST", f"/v1/flows/{kind}", body=_clean(body), retries=2)
    gid = r.get("id") or r.get("generation_id")
    if not gid:
        raise ElevenError("ElevenLabs did not return a generation id.")
    return gid


def flow_get(kind: str, gen_id: str) -> dict:
    """{status: pending|processing|completed|failed, content_url?, error?}"""
    r = request("GET", f"/v1/flows/{kind}/{gen_id}", retries=3, timeout=60)
    st = r.get("status")
    if st in ("failed", "error", "cancelled"):
        reason = r.get("failure_reason")
        msg = REASONS.get(reason or "", "") or "The generation failed at ElevenLabs."
        if r.get("error_message"):
            msg += " " + str(r["error_message"])[:300]
        r["error"] = msg.strip()
    return r


def flow_list(kind: str, page_size: int = 30, cursor: str | None = None) -> dict:
    params = {"page_size": page_size}
    if cursor:
        params["cursor"] = cursor
    return request("GET", f"/v1/flows/{kind}", params=params)


def download(url: str, dest: str) -> str:
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    status_, _, content = _send("GET", url, timeout=300)
    if status_ >= 400:
        raise ElevenError(f"Could not download the result ({status_}). Links expire after about an hour.")
    tmp = dest + ".part"
    with open(tmp, "wb") as f:
        f.write(content)
    os.replace(tmp, dest)
    return dest


# ---------------------------------------------------------------- audio

def _save(content: bytes, dest: str) -> str:
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest, "wb") as f:
        f.write(content)
    return dest


def tts(voice_id: str, text: str, dest: str, model: str = "eleven_v3", stability: float | None = None,
        seed: int | None = None) -> str:
    body: dict = {"text": text, "model_id": model}
    if stability is not None:
        body["voice_settings"] = {"stability": stability}
    if seed is not None:
        body["seed"] = seed
    content, _ = request("POST", f"/v1/text-to-speech/{voice_id}", body=body,
                         params={"output_format": "mp3_44100_192"}, raw=True, timeout=300)
    return _save(content, dest)


def dialogue(lines: list[dict], dest: str, seed: int | None = None) -> str:
    """lines = [{text, voice_id}], up to 10 voices and 2000 characters in all."""
    body: dict = {"inputs": [{"text": x["text"], "voice_id": x["voice_id"]} for x in lines]}
    if seed is not None:
        body["seed"] = seed
    content, _ = request("POST", "/v1/text-to-dialogue", body=body, params={"output_format": "mp3_44100_192"},
                         raw=True, timeout=300)
    return _save(content, dest)


def sfx(text: str, dest: str, duration: float | None = None, loop: bool = False, influence: float = 0.5) -> str:
    body: dict = {"text": text, "prompt_influence": influence}
    if duration:
        body["duration_seconds"] = max(0.5, min(30.0, round(float(duration), 2)))
    if loop:
        body["loop"] = True
    content, _ = request("POST", "/v1/sound-generation", body=body, params={"output_format": "mp3_44100_192"},
                         raw=True, timeout=300)
    return _save(content, dest)


def music(prompt: str, dest: str, length_ms: int, instrumental: bool = True) -> str:
    body = {"prompt": prompt, "music_length_ms": max(3000, min(600000, int(length_ms))),
            "force_instrumental": instrumental}
    content, _ = request("POST", "/v1/music", body=body, params={"output_format": "mp3_44100_192"}, raw=True,
                         timeout=600)
    return _save(content, dest)


def speech_to_text(path: str, language: str | None = None) -> dict:
    with open(path, "rb") as f:
        data = {"model_id": "scribe_v2", "timestamps_granularity": "word"}
        if language:
            data["language_code"] = language
        return request("POST", "/v1/speech-to-text", files={"file": (os.path.basename(path), f)}, data=data,
                       timeout=600)


# ---------------------------------------------------------------- voices and assets

def _voice(v: dict) -> dict:
    labels = v.get("labels") or {}
    return {"voice_id": v.get("voice_id"), "name": v.get("name"), "category": v.get("category"),
            "preview_url": v.get("preview_url"), "public_owner_id": v.get("public_owner_id"),
            "gender": v.get("gender") or labels.get("gender"), "accent": v.get("accent") or labels.get("accent"),
            "age": v.get("age") or labels.get("age"),
            "use_case": v.get("use_case") or labels.get("use_case") or labels.get("use case"),
            "description": (v.get("description") or labels.get("description") or "")[:200]}


def my_voices(search: str = "", page_size: int = 50) -> list[dict]:
    params = {"page_size": page_size}
    if search:
        params["search"] = search
    return [_voice(v) for v in request("GET", "/v2/voices", params=params).get("voices", [])]


def library_voices(search: str = "", gender: str = "", language: str = "", page_size: int = 30) -> list[dict]:
    params: dict = {"page_size": page_size}
    for k, v in (("search", search), ("gender", gender), ("language", language)):
        if v:
            params[k] = v
    return [_voice(v) for v in request("GET", "/v1/shared-voices", params=params).get("voices", [])]


def add_library_voice(public_owner_id: str, voice_id: str, name: str) -> str:
    r = request("POST", f"/v1/voices/add/{public_owner_id}/{voice_id}", body={"new_name": name})
    return r["voice_id"]


def design_voice(description: str, text: str | None = None) -> list[dict]:
    """Three short previews of a new voice. Each = {generated_voice_id, audio (bytes), duration}."""
    body: dict = {"voice_description": description}
    if text and len(text) >= 100:
        body["text"] = text[:1000]
    else:
        body["auto_generate_text"] = True
    r = request("POST", "/v1/text-to-voice/design", body=body, timeout=300)
    return [{"generated_voice_id": p["generated_voice_id"], "audio": base64.b64decode(p["audio_base_64"]),
             "duration": p.get("duration_secs")} for p in r.get("previews", [])]


def create_voice(name: str, description: str, generated_voice_id: str) -> str:
    r = request("POST", "/v1/text-to-voice", body={"voice_name": name, "voice_description": description,
                                                   "generated_voice_id": generated_voice_id})
    return r["voice_id"]


def upload_asset(path: str, name: str | None = None) -> str:
    with open(path, "rb") as f:
        r = request("POST", "/v1/assets", files={"asset": (os.path.basename(path), f)},
                    data={"name": name or os.path.basename(path)}, timeout=300)
    return r["asset_id"]
