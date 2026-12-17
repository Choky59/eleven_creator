"""Asking Claude for structured answers (the script, prompts, fixes), with the user's Claude subscription through
Claude Code or with the Claude API. Same choice and buttons as Drone Editor (copied from drone_editor/app/tagging.py).
"""

from __future__ import annotations

import base64
import os

import anthropic
from pydantic import BaseModel

from . import claude_code, settings

MODEL = "claude-opus-5-5"
PRICES = {"claude-opus-5-5": (4.0, 20.0, 5.0, 0.20)}  # USD per million tokens: in, out, cache write, cache read
FALLBACK_BETA = "server-side-fallback-2026-07-01"
NO_USAGE = {"input_tokens": 0, "output_tokens": 0, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0}


class ClaudeError(RuntimeError):
    pass


def api_status() -> dict:
    if settings.load().get("api_key"):
        return {"ok": True, "how": "key saved in the app"}
    if os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"):
        return {"ok": True, "how": "environment variable"}
    if os.path.isdir(os.path.join(os.path.expanduser("~"), ".config", "anthropic")):
        return {"ok": True, "how": "ant auth login"}
    return {"ok": False, "how": None}


def provider() -> str:
    chosen = settings.load().get("provider")
    if chosen in ("subscription", "api"):
        return chosen
    return "api" if api_status()["ok"] else "subscription"


def credentials_status(refresh: bool = False) -> dict:
    api = api_status()
    cc = claude_code.status(refresh)
    prov = provider()
    ok = api["ok"] if prov == "api" else (cc["installed"] and cc["logged_in"])
    return {"ok": ok, "provider": prov, "api": api, "claude_code": cc,
            "how": api["how"] if prov == "api" else "Claude subscription (Claude Code)"}


def image(path: str, max_side: int | None = None) -> dict:
    """A picture for Claude. With `max_side` it is shrunk to a JPEG first (several pictures in one question)."""
    if max_side:
        import io
        from PIL import Image, UnidentifiedImageError
        try:
            with Image.open(path) as im:
                im = im.convert("RGB")
                im.thumbnail((max_side, max_side))
                buf = io.BytesIO()
                im.save(buf, "JPEG", quality=85)
            return {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                                "data": base64.standard_b64encode(buf.getvalue()).decode()}}
        except (UnidentifiedImageError, OSError):
            pass  # not something Pillow can read: send the file as it is
    ext = os.path.splitext(path)[1].lower()
    mime = {".png": "image/png", ".webp": "image/webp", ".gif": "image/gif"}.get(ext, "image/jpeg")
    with open(path, "rb") as f:
        data = base64.standard_b64encode(f.read()).decode()
    return {"type": "image", "source": {"type": "base64", "media_type": mime, "data": data}}


def ask(system: str, content: list[dict] | str, schema: type[BaseModel], effort: str = "medium",
        max_tokens: int = 16000) -> tuple[BaseModel, dict]:
    """(parsed answer, token usage). Raises ClaudeError with a sentence the window can show."""
    if isinstance(content, str):
        content = [{"type": "text", "text": content}]
    if provider() == "subscription":
        try:
            out = claude_code.structured(system, content, schema.model_json_schema(), MODEL, timeout=600)
            return schema.model_validate(out), dict(NO_USAGE)
        except claude_code.ClaudeCodeError as e:
            raise ClaudeError(str(e)) from e
        except ValueError as e:
            raise ClaudeError("Claude's answer did not have the expected shape. Try again.") from e
    key = settings.load().get("api_key")
    client = anthropic.Anthropic(api_key=key) if key else anthropic.Anthropic()
    try:
        resp = client.beta.messages.parse(
            model=MODEL, max_tokens=max_tokens, timeout=900,
            system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
            messages=[{"role": "user", "content": content}],
            output_config={"effort": effort}, output_format=schema,
            betas=[FALLBACK_BETA], fallbacks="default",
        )
    except anthropic.AuthenticationError as e:
        raise ClaudeError("Claude rejected the credentials: check Setup.") from e
    except anthropic.RateLimitError as e:
        raise ClaudeError("Claude asked to wait (rate limit). Try again in a minute.") from e
    except anthropic.APIStatusError as e:
        raise ClaudeError(f"Claude API error ({e.status_code}): {e.message}") from e
    except anthropic.APIConnectionError as e:
        raise ClaudeError("No connection to the Claude API.") from e
    usage = {k: getattr(resp.usage, k, 0) or 0 for k in NO_USAGE}
    if resp.stop_reason == "refusal":
        raise ClaudeError("Claude declined this request. Change the idea or the wording and try again.")
    parsed = getattr(resp, "parsed_output", None)
    if resp.stop_reason == "max_tokens" or parsed is None:
        raise ClaudeError("Claude's answer came back incomplete. Try a shorter film or fewer scenes.")
    return parsed, usage


def cost(usage: dict) -> float:
    pin, pout, pwrite, pread = PRICES[MODEL]
    return (usage.get("input_tokens", 0) * pin + usage.get("output_tokens", 0) * pout
            + usage.get("cache_creation_input_tokens", 0) * pwrite
            + usage.get("cache_read_input_tokens", 0) * pread) / 1e6
