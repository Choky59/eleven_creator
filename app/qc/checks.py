# Copied from media-qc (github.com/Choky59/media-qc), src/media_qc/checks.py.
"""The checks. Each one takes the file, its section of the spec and a shared context, and returns a CheckResult.

Every number here is measured from the file itself (ffprobe, FFmpeg's own detectors, or NumPy on the
decoded samples), so the same file and spec always give the same result.
"""

from __future__ import annotations

import math
import re
from functools import cached_property

import numpy as np

from . import tools
from .model import FAIL, PASS, SKIP, WARN, CheckResult, Issue


class Context:
    """What several checks need, measured once per file."""

    def __init__(self, path: str, spec: dict | None = None):
        self.path = path
        self.spec = spec or {}

    @cached_property
    def probe(self) -> dict:
        return tools.ffprobe_json(self.path)

    def stream(self, kind: str) -> dict | None:
        return next((s for s in self.probe["streams"] if s.get("codec_type") == kind), None)

    @cached_property
    def duration(self) -> float:
        return float(self.probe["format"].get("duration", 0.0))

    @cached_property
    def pts(self) -> np.ndarray:
        return tools.video_pts(self.path)

    def video_log(self, spec: dict) -> str:
        """blackdetect and freezedetect in one decoding pass (at 480 px wide: same verdicts, much faster)."""
        if not hasattr(self, "_video_log"):
            b, f = spec.get("black") or {}, spec.get("freeze") or {}
            filt = (f"scale=480:-2,blackdetect=d=0.04:pix_th={b.get('pixel_threshold', 0.10)},"
                    f"freezedetect=n={f.get('noise_db', -60)}dB:d=0.2")
            self._video_log = tools.filter_log(self.path, "v", filt)
        return self._video_log


def _fmt_t(t: float) -> str:
    m, s = divmod(max(t, 0.0), 60)
    return f"{int(m):02d}:{s:06.3f}"


# ---------------------------------------------------------------- format


def check_format(ctx: Context, spec: dict) -> CheckResult:
    """Container, codecs, resolution, pixel format, frame rate (and whether it is constant), duration, frames."""
    problems, measured, expected = [], {}, {}
    issues: list[Issue] = []

    def compare(name, got, want, ok=None):
        measured[name], expected[name] = got, want
        good = ok if ok is not None else got == want
        if not good:
            problems.append(f"{name} is {got}, expected {want}")

    v, a = ctx.stream("video"), ctx.stream("audio")
    vs, as_ = spec.get("video"), spec.get("audio")

    if vs is not None:
        if v is None:
            problems.append("no video stream")
        else:
            for key in ("codec", "width", "height", "pix_fmt"):
                if key in vs:
                    got = v.get("codec_name" if key == "codec" else key)
                    compare(f"video.{key}", got, vs[key])
            pts = ctx.pts
            if len(pts) > 1:
                d = np.diff(pts)
                fps = 1.0 / float(np.median(d))
                if "fps" in vs:
                    compare("video.fps", round(fps, 3), vs["fps"], ok=abs(fps - vs["fps"]) < 0.01)
                if vs.get("cfr"):
                    # Any frame duration more than 25% off the median is a gap or a duplicate time stamp
                    bad = np.where(np.abs(d - np.median(d)) > 0.25 * np.median(d))[0]
                    measured["video.cfr"] = len(bad) == 0
                    expected["video.cfr"] = True
                    if len(bad):
                        problems.append(f"variable frame rate: {len(bad)} irregular frame intervals")
                        for i in bad[:20]:
                            issues.append(Issue(float(pts[i]), float(pts[i + 1]),
                                                f"Frame interval {d[i] * 1000:.1f} ms (expected {np.median(d) * 1000:.1f} ms)"))
                if "frames" in vs:
                    compare("video.frames", int(len(pts)), vs["frames"])

    if as_ is not None:
        if a is None:
            problems.append("no audio stream")
        else:
            for key, field in (("codec", "codec_name"), ("sample_rate", "sample_rate"), ("channels", "channels")):
                if key in as_:
                    got = a.get(field)
                    got = int(got) if key in ("sample_rate", "channels") and got is not None else got
                    compare(f"audio.{key}", got, as_[key])

    dur = spec.get("duration")
    if dur:
        lo, hi = dur.get("min", 0.0), dur.get("max", math.inf)
        compare("duration", round(ctx.duration, 3), f"{lo}–{hi} s", ok=lo <= ctx.duration <= hi)

    status = FAIL if problems else PASS
    msg = "; ".join(problems) if problems else "container and streams match the spec"
    return CheckResult("format", status, msg, measured, expected, issues)


# ---------------------------------------------------------------- loudness


_SUMMARY = re.compile(r"Summary:(.*)", re.S)


def measure_loudness(path: str) -> dict:
    """Integrated loudness (LUFS), loudness range (LU) and true peak (dBTP), per EBU R128 / ITU-R BS.1770."""
    log = tools.filter_log(path, "a", "ebur128=peak=true:framelog=quiet")
    m = _SUMMARY.search(log)
    if not m:
        raise tools.ToolError("ebur128 printed no summary")
    s = m.group(1)

    def num(pattern):
        mm = re.search(pattern, s, re.S)
        return float(mm.group(1)) if mm and mm.group(1) != "-inf" else -math.inf

    return {"integrated_lufs": num(r"I:\s*(-?[\d.]+|-inf)\s*LUFS"),
            "lra_lu": num(r"LRA:\s*(-?[\d.]+|-inf)\s*LU"),
            "true_peak_dbtp": num(r"True peak:.*?Peak:\s*(-?[\d.]+|-inf)\s*dBFS")}


def check_loudness(ctx: Context, spec: dict) -> CheckResult:
    if ctx.stream("audio") is None:
        return CheckResult("loudness", SKIP, "no audio stream")
    m = measure_loudness(ctx.path)
    target, tol = spec.get("integrated_lufs"), spec.get("tolerance_lu", 1.0)
    max_tp = spec.get("max_true_peak_dbtp")
    problems, issues = [], []
    if target is not None and not abs(m["integrated_lufs"] - target) <= tol:
        problems.append(f"integrated {m['integrated_lufs']:.1f} LUFS, expected {target} +/- {tol}")
    if max_tp is not None and m["true_peak_dbtp"] > max_tp:
        problems.append(f"true peak {m['true_peak_dbtp']:.1f} dBTP, max {max_tp}")
        # Where the loudest sample is, so an editor can jump to it (true peak itself is measured oversampled)
        x = np.abs(tools.decode_audio(ctx.path)).max(axis=1)
        t = float(np.argmax(x)) / 48000
        issues.append(Issue(t, t, f"Loudest peak ({20 * math.log10(max(x.max(), 1e-9)):.1f} dBFS sample)"))
    expected = {k: v for k, v in (("integrated_lufs", target), ("tolerance_lu", tol), ("max_true_peak_dbtp", max_tp))
                if v is not None}
    msg = "; ".join(problems) or (f"{m['integrated_lufs']:.1f} LUFS, true peak {m['true_peak_dbtp']:.1f} dBTP")
    return CheckResult("loudness", FAIL if problems else PASS, msg, m, expected, issues)


# ---------------------------------------------------------------- clipping


def find_clipping(x: np.ndarray, sr: int, level: float = 0.999, min_run: int = 3, merge_s: float = 0.05):
    """Runs of >= min_run consecutive samples at full scale on any channel, merged into regions."""
    hot = (np.abs(x) >= level).any(axis=1).astype(np.int8)
    if not hot.any():
        return []
    edges = np.diff(np.concatenate([[0], hot, [0]]))
    starts, ends = np.where(edges == 1)[0], np.where(edges == -1)[0]
    runs = [(s, e) for s, e in zip(starts, ends) if e - s >= min_run]
    regions: list[list[float]] = []
    for s, e in runs:
        ts, te = s / sr, e / sr
        if regions and ts - regions[-1][1] <= merge_s:
            regions[-1][1] = te
            regions[-1][2] += 1
        else:
            regions.append([ts, te, 1])
    return regions


def check_clipping(ctx: Context, spec: dict) -> CheckResult:
    if ctx.stream("audio") is None:
        return CheckResult("clipping", SKIP, "no audio stream")
    sr = 48000
    x = tools.decode_audio(ctx.path, sr=sr)
    regions = find_clipping(x, sr, spec.get("level", 0.999), spec.get("min_run", 3))
    runs = sum(r[2] for r in regions)
    max_events = spec.get("max_events", 0)
    issues = [Issue(s, e, f"Clipping: {n} full-scale run(s)") for s, e, n in regions[:50]]
    status = FAIL if runs > max_events else PASS
    msg = f"{runs} clipped run(s) in {len(regions)} region(s)" if runs else "no clipping"
    return CheckResult("clipping", status, msg, {"clipped_runs": runs, "regions": len(regions)},
                       {"max_events": max_events}, issues)


# ---------------------------------------------------------------- silence, black, freeze


def _duration_check(name: str, found: list[tuple[float, float]], max_s: float, duration: float,
                    label: str, measured_extra: dict | None = None) -> CheckResult:
    spans = [(s, e if not math.isnan(e) else duration) for s, e in found]
    longest = max((e - s for s, e in spans), default=0.0)
    bad = [(s, e) for s, e in spans if e - s > max_s]
    issues = [Issue(s, e, f"{label} {e - s:.2f} s") for s, e in bad]
    measured = {"longest_s": round(longest, 3), "count": len(spans), **(measured_extra or {})}
    msg = (f"{len(bad)} {label.lower()} section(s) over {max_s} s (longest {longest:.2f} s)" if bad
           else (f"longest {label.lower()} {longest:.2f} s" if spans else f"no {label.lower()}"))
    return CheckResult(name, FAIL if bad else PASS, msg, measured, {"max_seconds": max_s}, issues)


def check_silence(ctx: Context, spec: dict) -> CheckResult:
    if ctx.stream("audio") is None:
        return CheckResult("silence", SKIP, "no audio stream")
    th, max_s = spec.get("threshold_db", -60), spec.get("max_seconds", 1.0)
    log = tools.filter_log(ctx.path, "a", f"silencedetect=noise={th}dB:d={min(max_s, 0.1)}")
    return _duration_check("silence", tools.intervals(log, "silence"), max_s, ctx.duration, "Silence")


def check_black(ctx: Context, spec: dict) -> CheckResult:
    if ctx.stream("video") is None:
        return CheckResult("black", SKIP, "no video stream")
    max_s = spec.get("max_seconds", 0.5)
    log = ctx.video_log(ctx.spec)
    return _duration_check("black", tools.intervals(log, "black"), max_s, ctx.duration, "Black")


def check_freeze(ctx: Context, spec: dict) -> CheckResult:
    if ctx.stream("video") is None:
        return CheckResult("freeze", SKIP, "no video stream")
    max_s = spec.get("max_seconds", 1.0)
    log = ctx.video_log(ctx.spec)
    # A black section is also "frozen"; it is reported once, by the black check
    black = [(s, e if not math.isnan(e) else ctx.duration) for s, e in tools.intervals(log, "black")]

    def mostly_black(s, e):
        e = e if not math.isnan(e) else ctx.duration
        cover = sum(max(0.0, min(e, be) - max(s, bs)) for bs, be in black)
        return e > s and cover >= 0.8 * (e - s)

    found = [(s, e) for s, e in tools.intervals(log, "freeze") if not mostly_black(s, e)]
    return _duration_check("freeze", found, max_s, ctx.duration, "Frozen video")


# ---------------------------------------------------------------- letterbox / pillarbox


def check_bars(ctx: Context, spec: dict) -> CheckResult:
    """Black bars (letterbox or pillarbox) found with cropdetect, as the share of the frame they cover."""
    v = ctx.stream("video")
    if v is None:
        return CheckResult("bars", SKIP, "no video stream")
    w, h = int(v["width"]), int(v["height"])
    log = tools.filter_log(ctx.path, "v", "select='not(mod(n\\,5))',cropdetect=limit=24:round=2:reset=0")
    crops = re.findall(r"crop=(\d+):(\d+):(\d+):(\d+)", log)
    if not crops:
        return CheckResult("bars", WARN, "cropdetect found nothing to measure")
    cw, ch, cx, cy = (int(c) for c in crops[-1])  # reset=0: the last line covers the whole file
    frac = 1 - (cw * ch) / (w * h)
    max_frac = spec.get("max_fraction", 0.02)
    kind = "letterbox" if ch < h and cw >= w - 4 else "pillarbox" if cw < w and ch >= h - 4 else "bars"
    measured = {"active_area": f"{cw}x{ch}+{cx}+{cy}", "bar_fraction": round(frac, 4)}
    if frac > max_frac:
        return CheckResult("bars", FAIL, f"{kind}: picture is {cw}x{ch} inside {w}x{h} ({frac:.0%} bars)",
                           measured, {"max_fraction": max_frac}, [Issue(0.0, ctx.duration, f"{kind.capitalize()} {cw}x{ch}")])
    return CheckResult("bars", PASS, "no black bars", measured, {"max_fraction": max_frac})


# ---------------------------------------------------------------- A/V sync


def flash_times(frames: np.ndarray, pts: np.ndarray) -> np.ndarray:
    """First frame of each flash: mean luma well above the clip's typical level.

    Relative, not absolute, so a flash still counts when the picture only fills part of the frame
    (a letterboxed or pillarboxed delivery)."""
    luma = frames.reshape(len(frames), -1).mean(axis=1)
    t = pts[: len(luma)] if len(pts) >= len(luma) else np.arange(len(luma)) / 30.0
    base, top = float(np.median(luma)), float(luma.max(initial=0))
    if top - base < 20:  # a real flash, even one that only fills part of the frame
        return np.array([])
    on = luma > base + 0.5 * (top - base)
    first = on & ~np.concatenate([[False], on[:-1]])
    return t[np.where(first)[0]]


def beep_times(x: np.ndarray, sr: int, min_gap_s: float = 0.25) -> np.ndarray:
    """Onsets of the sync beeps: the band-passed envelope crossing half its maximum after a quiet gap."""
    env = np.convolve(np.abs(x[:, 0]), np.ones(48) / 48, "same")  # 1 ms moving average
    if env.max() <= 0:
        return np.array([])
    above = env > 0.5 * env.max()
    rises = np.where(above & ~np.concatenate([[False], above[:-1]]))[0]
    out, last = [], -1e9
    for i in rises:
        if (i - last) / sr >= min_gap_s:
            out.append(i / sr)
        last = i
    return np.array(out)


def check_sync(ctx: Context, spec: dict) -> CheckResult:
    """For files that carry a sync pattern (a white flash frame with a 1 kHz beep, as in a clapper or 2-pop)."""
    if ctx.stream("video") is None or ctx.stream("audio") is None:
        return CheckResult("sync", SKIP, "needs both audio and video")
    sr = 48000
    vt = flash_times(tools.decode_gray(ctx.path), ctx.pts)
    at = beep_times(tools.decode_audio(ctx.path, sr=sr, mono=True, filt="bandpass=f=1000:width_type=q:w=4"), sr)
    pairs = []
    for t in vt:
        if len(at):
            j = int(np.argmin(np.abs(at - t)))
            if abs(at[j] - t) <= 0.5:
                pairs.append((t, at[j] - t))
    if not pairs:
        return CheckResult("sync", WARN, "no flash/beep pairs found: this file has no sync pattern",
                           {"flashes": len(vt), "beeps": len(at)})
    offs = np.array([o for _, o in pairs])
    med = float(np.median(offs)) * 1000
    max_ms = spec.get("max_offset_ms", 40)
    late = "late" if med > 0 else "early"
    issues = [Issue(t, t + o, f"Audio {abs(o) * 1000:.0f} ms {'late' if o > 0 else 'early'}")
              for t, o in pairs if abs(o) * 1000 > max_ms]
    status = FAIL if abs(med) > max_ms else PASS
    msg = f"audio {abs(med):.0f} ms {late} (median of {len(pairs)} sync points)"
    return CheckResult("sync", status, msg, {"offset_ms": round(med, 1), "pairs": len(pairs),
                                              "spread_ms": round(float(np.ptp(offs)) * 1000, 1)},
                       {"max_offset_ms": max_ms}, issues)


CHECKS = {
    "format": check_format,
    "loudness": check_loudness,
    "clipping": check_clipping,
    "silence": check_silence,
    "black": check_black,
    "bars": check_bars,
    "freeze": check_freeze,
    "sync": check_sync,
}
