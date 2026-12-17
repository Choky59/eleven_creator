# Copied from media-qc (github.com/Choky59/media-qc), src/media_qc/report.py.
"""Console, JSON and HTML output for a Report."""

from __future__ import annotations

import html
import json

from .model import FAIL, PASS, SKIP, WARN, Report

_MARK = {PASS: "PASS", FAIL: "FAIL", WARN: "WARN", SKIP: "SKIP"}


def _t(s: float) -> str:
    m, sec = divmod(max(s, 0.0), 60)
    return f"{int(m):02d}:{sec:06.3f}"


def text(report: Report) -> str:
    lines = [f"{report.file}  [{report.spec}]"]
    for r in report.results:
        lines.append(f"  {_MARK[r.status]:4}  {r.check:<9} {r.message}")
        for i in r.issues[:10]:
            lines.append(f"            at {_t(i.start)}  {i.note}")
        if len(r.issues) > 10:
            lines.append(f"            … and {len(r.issues) - 10} more")
    lines.append("RESULT: " + ("PASS" if report.passed else "FAIL"))
    return "\n".join(lines)


def to_json(report: Report) -> str:
    return json.dumps(report.to_dict(), indent=2, default=float)


def to_html(report: Report) -> str:
    color = {PASS: "#1a7f37", FAIL: "#cf222e", WARN: "#9a6700", SKIP: "#6e7781"}
    rows = []
    for r in report.results:
        issues = "".join(f"<li><code>{_t(i.start)}</code> {html.escape(i.note)}</li>" for i in r.issues[:50])
        measured = html.escape(", ".join(f"{k}={v}" for k, v in r.measured.items() if k != "traceback"))
        rows.append(f"<tr><td style='color:{color[r.status]};font-weight:600'>{_MARK[r.status]}</td>"
                    f"<td>{r.check}</td><td>{html.escape(r.message)}<div class=m>{measured}</div>"
                    f"{'<ul>' + issues + '</ul>' if issues else ''}</td></tr>")
    verdict = "PASS" if report.passed else "FAIL"
    return f"""<!doctype html><meta charset=utf-8><title>media-qc: {html.escape(report.file)}</title>
<style>body{{font:15px/1.45 system-ui,sans-serif;max-width:980px;margin:32px auto;padding:0 16px;color:#1f2328}}
table{{border-collapse:collapse;width:100%}}td{{border-bottom:1px solid #d0d7de;padding:8px;vertical-align:top}}
.m{{color:#57606a;font-size:13px}}ul{{margin:6px 0 0;padding-left:18px}}h1{{font-size:20px}}
.v{{display:inline-block;padding:2px 10px;border-radius:12px;color:#fff;background:{color[PASS if report.passed else FAIL]}}}</style>
<h1>{html.escape(report.file)} <span class=v>{verdict}</span></h1><p>Spec: {html.escape(report.spec)}</p>
<table>{''.join(rows)}</table>"""
