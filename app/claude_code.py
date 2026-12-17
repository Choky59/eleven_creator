"""Claude through Claude Code (`claude -p`), so the user's own Claude subscription pays instead of API credit.

For personal use on this PC: each person signs in with their own account. The request goes in as stream-json, so
the frames are sent as images, and --json-schema makes Claude Code return the same structured answer the API does.
Claude Code runs with no tools, no MCP servers, no slash commands and no saved session, in an empty folder."""

from __future__ import annotations

import glob
import json
import os
import shutil
import subprocess
import tempfile
import time

INSTALL_PS = "irm https://claude.ai/install.ps1 | iex"   # Anthropic's native installer for Windows
_status_cache: tuple[float, dict] | None = None


class ClaudeCodeError(RuntimeError):
    pass


_cli_cache: str | None = None


def _candidates() -> list[str]:
    out = []
    for name in ("claude", "claude.exe", "claude.cmd"):
        p = shutil.which(name)
        if p:
            out.append(p)
    home = os.path.expanduser("~")
    for p in (os.path.join(home, ".local", "bin", "claude.exe"),
              os.path.join(os.environ.get("APPDATA", ""), "npm", "claude.cmd")):
        if os.path.isfile(p):
            out.append(p)
    out += glob.glob(os.path.join(home, ".vscode", "extensions", "anthropic.claude-code-*", "resources",
                                  "native-binary", "claude.exe"))
    return list(dict.fromkeys(os.path.normcase(os.path.abspath(p)) for p in out))


def _version(cli: str) -> tuple[int, ...]:
    try:
        v = subprocess.run([cli, "--version"], capture_output=True, text=True, timeout=30, creationflags=_flags())
        return tuple(int(x) for x in (v.stdout or "").split(" ")[0].strip().split("."))
    except (OSError, subprocess.SubprocessError, ValueError):
        return ()


def find_cli(refresh: bool = False) -> str | None:
    """The newest claude.exe found: on PATH, from the native installer, from npm, or bundled with VS Code."""
    global _cli_cache
    if _cli_cache and not refresh and os.path.isfile(_cli_cache):
        return _cli_cache
    found = [(v, c) for c in _candidates() if (v := _version(c))]
    _cli_cache = max(found)[1] if found else None
    return _cli_cache


def _flags() -> int:
    return getattr(subprocess, "CREATE_NO_WINDOW", 0)


def status(refresh: bool = False) -> dict:
    """{installed, path, version, logged_in, method}. method is 'claude.ai' for a subscription."""
    global _status_cache
    if _status_cache and not refresh and time.time() - _status_cache[0] < 20:
        return _status_cache[1]
    cli = find_cli(refresh)
    out = {"installed": bool(cli), "path": cli, "version": None, "logged_in": False, "method": None}
    if cli:
        try:
            v = subprocess.run([cli, "--version"], capture_output=True, text=True, timeout=30, creationflags=_flags())
            out["version"] = (v.stdout or "").split(" ")[0].strip() or None
            a = subprocess.run([cli, "auth", "status"], capture_output=True, text=True, timeout=30,
                               creationflags=_flags())
            info = json.loads(a.stdout or "{}")
            out["logged_in"] = bool(info.get("loggedIn"))
            out["method"] = info.get("authMethod")
        except (OSError, subprocess.SubprocessError, ValueError):
            pass
    _status_cache = (time.time(), out)
    return out


def open_login() -> None:
    """Opens a terminal running `claude auth login --claudeai`; the sign-in itself happens in the browser."""
    cli = find_cli()
    if not cli:
        raise ClaudeCodeError("Claude Code is not installed yet.")
    subprocess.Popen(["cmd", "/c", "title Sign in to Claude && \"" + cli + "\" auth login --claudeai && pause"],
                     creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))


def open_install() -> None:
    """Opens PowerShell running Anthropic's installer, so the person sees what it does."""
    subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-NoExit", "-Command",
                      "Write-Host 'Installing Claude Code...'; " + INSTALL_PS
                      + "; Write-Host ''; Write-Host 'Done. Go back to Eleven Creator and press Check again.'"],
                     creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))


def structured(system: str, content: list[dict] | str, schema: dict, model: str, timeout: int = 300) -> dict:
    """One request; returns the JSON object that matches the schema. Raises ClaudeCodeError with a readable message."""
    cli = find_cli()
    if not cli:
        raise ClaudeCodeError("Claude Code is not installed: use Install Claude Code in Setup.")
    if isinstance(content, str):
        content = [{"type": "text", "text": content}]
    msg = json.dumps({"type": "user", "message": {"role": "user", "content": content}}) + "\n"
    cmd = [cli, "-p", "--model", model, "--tools", "", "--json-schema", json.dumps(schema), "--system-prompt", system,
           "--no-session-persistence", "--disable-slash-commands", "--strict-mcp-config",
           "--input-format", "stream-json", "--output-format", "stream-json", "--verbose"]
    with tempfile.TemporaryDirectory(prefix="eleven-creator-") as cwd:
        try:
            p = subprocess.run(cmd, input=msg, capture_output=True, text=True, encoding="utf-8", cwd=cwd,
                               timeout=timeout, creationflags=_flags())
        except subprocess.TimeoutExpired as e:
            raise ClaudeCodeError("Claude took too long to answer.") from e
    result = None
    for line in (p.stdout or "").splitlines():
        try:
            o = json.loads(line)
        except ValueError:
            continue
        if o.get("type") == "result":
            result = o
    if result is None:
        err = (p.stderr or p.stdout or "").strip()[-400:]
        if "login" in err.lower() or "auth" in err.lower():
            raise ClaudeCodeError("Claude Code is not signed in: press Sign in with Claude in Setup.")
        raise ClaudeCodeError(f"Claude Code failed (exit code {p.returncode}): {err or 'no output'}")
    if result.get("is_error") or result.get("structured_output") is None:
        text = str(result.get("result") or result.get("subtype") or "")
        low = text.lower()
        if "limit" in low:
            raise ClaudeCodeError("Your Claude subscription reached its usage limit. Wait until it resets, or switch to the API.")
        if "login" in low or "authenticat" in low:
            raise ClaudeCodeError("Claude Code is not signed in: press Sign in with Claude in Setup.")
        raise ClaudeCodeError(f"Claude Code did not return an answer: {text[:300] or 'unknown error'}")
    return result["structured_output"]
