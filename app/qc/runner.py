# Copied from media-qc (github.com/Choky59/media-qc), src/media_qc/runner.py.
"""Loads a spec and runs the checks it names against one file."""

from __future__ import annotations

import os
import traceback

import yaml

from .checks import CHECKS, Context
from .model import FAIL, CheckResult, Report


def load_spec(spec: str | dict) -> tuple[str, dict]:
    if isinstance(spec, dict):
        return spec.get("name", "inline spec"), spec
    with open(spec, encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    unknown = set(data) - set(CHECKS) - {"name", "description"}
    if unknown:
        raise ValueError(f"unknown section(s) in {spec}: {', '.join(sorted(unknown))}")
    return data.get("name", os.path.basename(spec)), data


def check_file(path: str, spec: str | dict, only: list[str] | None = None) -> Report:
    """Runs every check the spec names (in a fixed order), so a file and a spec always give the same report."""
    if not os.path.isfile(path):
        raise FileNotFoundError(path)
    name, data = load_spec(spec)
    ctx = Context(path, data)
    results = []
    for key, fn in CHECKS.items():
        if key not in data or (only and key not in only):
            continue
        try:
            results.append(fn(ctx, data[key] or {}))
        except Exception as e:  # one broken check must not hide the others
            results.append(CheckResult(key, FAIL, f"check crashed: {e}",
                                       {"traceback": traceback.format_exc(limit=3)}))
    return Report(path, name, results)
