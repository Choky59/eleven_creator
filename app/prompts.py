"""Builds what is sent to ElevenLabs for each take: the full prompt (shot + framing + look) and the reference
images (approved cast sheets, the card's own photos, the style references)."""

from __future__ import annotations

import os

from . import eleven, models
from .project import Project

SIZE_WORDS = {
    "extreme wide": "extreme wide shot, tiny figures in a vast space", "wide": "wide shot, full body and surroundings",
    "medium": "medium shot from the waist up", "medium close-up": "medium close-up, head and shoulders",
    "close-up": "close-up on the face", "extreme close-up": "extreme close-up on a detail",
    "insert": "insert shot of an object", "over the shoulder": "over-the-shoulder shot",
    "aerial": "aerial view from high above", "point of view": "point-of-view shot",
}

SHEET = {
    "character": ("Character reference sheet of the same person in a 2x2 grid: front view full body, three-quarter "
                  "view, side profile, and a close-up of the face. Neutral light grey background, even soft light, "
                  "same clothes in all four. {d}"),
    "place": ("Location reference sheet in a 2x2 grid of the same place from four angles: wide establishing view, "
              "a closer view, a reverse angle, and a detail. No people. {d}"),
    "prop": ("Prop reference sheet in a 2x2 grid of the same object: front, side, three-quarter view and a close "
             "detail. Plain light grey background. {d}"),
}


def look(p: Project) -> str:
    return (p.data["idea"].get("style_prompt") or "").strip()


def take_ref(p: Project, take: dict) -> dict | None:
    """A finished take as a reference: by its ElevenLabs id when it has one (nothing to upload), else the file."""
    if take.get("gen_id") and take["kind"] == "image":
        r = eleven.ref_generation(take["gen_id"])
        if take.get("file"):
            r["_path"] = os.path.join(p.dir, take["file"])
        return r
    if take.get("file"):
        return eleven.ref_inline(os.path.join(p.dir, take["file"]))
    return None


def card_refs(p: Project, card: dict) -> list[dict]:
    out = []
    if card.get("sheet") and card["sheet"] in p.data["takes"]:
        r = take_ref(p, p.data["takes"][card["sheet"]])
        if r:
            out.append(r)
    for r in card.get("refs", [])[: 3 - len(out)]:
        out.append(eleven.ref_inline(os.path.join(p.dir, r["file"])))
    return out


def style_refs(p: Project, n: int = 2) -> list[dict]:
    return [eleven.ref_inline(os.path.join(p.dir, r["file"])) for r in p.data["idea"].get("style_refs", [])[:n]]


def prev_shot(p: Project, shot: dict) -> dict | None:
    """The shot just before this one in the film (across scenes); None for the first shot or a fresh start
    (follows = False)."""
    if shot.get("follows") is False:
        return None
    shots = p.shots()
    i = next((k for k, s in enumerate(shots) if s["id"] == shot["id"]), 0)
    return shots[i - 1] if i > 0 else None


def continuity_take(p: Project, shot: dict, unapproved: bool = False) -> dict | None:
    """The frame this shot continues from: the picture the user approved for the shot before. With `unapproved`
    (the automatic whole-storyboard run, where nobody can choose yet) the newest ready one is used instead."""
    prev = prev_shot(p, shot)
    if not prev:
        return None
    t = p.data["takes"].get(prev.get("frame"))
    if t and t.get("file"):
        return t
    if not unapproved:
        return None
    ready = [x for x in p.takes_for("shot", prev["id"], "image") if x.get("status") == "ready" and x.get("file")
             and x.get("verdict") != "rejected"]
    return ready[-1] if ready else None


def shot_image(p: Project, shot: dict, prompt: str | None = None, prev: dict | None = None) -> tuple[str, list[dict]]:
    """The picture prompt and references for one shot. `prev` is the take this shot continues from (see
    continuity_take); its picture goes first, so the story stays the same place, people and look."""
    text = (prompt or shot["image_prompt"]).strip().rstrip(".")
    parts = [f"{SIZE_WORDS.get(shot['size'], shot['size'])}. {text}."]
    refs: list[dict] = []
    names = []
    if prev:
        r = take_ref(p, prev)
        if r:
            refs.append(r)
            parts.append("This shot comes right after the first reference image in the same story: keep the same "
                         "characters with the same faces and clothes, and the same art style. If this description "
                         "is in the same place, keep the place, set, props, lighting and time of day too, and "
                         "anyone who was there stays there unless the description says they left (a close-up may "
                         "leave them out of frame). Change only the camera angle and what this description says "
                         "happens.")
    for cid in shot.get("cast", []):
        card = next((c for c in p.data["cast"] if c["id"] == cid), None)
        if not card:
            continue
        rs = card_refs(p, card)
        if rs:
            names.append(card["name"])
            refs.extend(rs)
    if names:
        parts.append(f"Keep {', '.join(names)} exactly as in the reference images.")
    if p.data["idea"].get("style_refs"):
        refs.extend(style_refs(p))
        parts.append("Match the look of the style reference images.")
    if look(p):
        parts.append(f"Style: {look(p)}.")
    parts.append("No text, no letters, no watermark.")
    return " ".join(parts), refs[:14]


def card_image(p: Project, card: dict) -> tuple[str, list[dict]]:
    text = SHEET[card["kind"]].format(d=card.get("description", "").strip())
    refs = [eleven.ref_inline(os.path.join(p.dir, r["file"])) for r in card.get("refs", [])[:4]]
    if refs:
        text += " Use the reference photos for the look."
    if look(p):
        text += f" Style: {look(p)}."
    return text, refs


def image_body(p: Project, model: str, prompt: str, refs: list[dict], seed: int, aspect: str | None = None) -> dict:
    m = models.IMAGE_MODELS[model]
    body = {"model_id": model, "prompt": prompt, "aspect_ratio": aspect or p.data["idea"]["aspect"],
            "resolution": m["res"]}
    if m.get("seed"):  # Only some ElevenLabs image models take a seed; the others refuse the request with it.
        body["seed"] = seed
    if refs:
        body["images"] = refs[: m["max_refs"]]
    return body


CAMERA_WORDS = {
    "static": "The camera stays still.", "slow push in": "The camera slowly pushes in.",
    "pull out": "The camera slowly pulls back.", "pan left": "The camera pans left.",
    "pan right": "The camera pans right.", "tilt up": "The camera tilts up.", "tilt down": "The camera tilts down.",
    "tracking": "The camera tracks alongside the subject.", "handheld": "Subtle handheld camera movement.",
    "orbit": "The camera orbits slowly around the subject.", "crane up": "The camera cranes up.",
    "crane down": "The camera cranes down.", "dolly zoom": "Dolly zoom: the background stretches while the subject "
                                                          "stays the same size.",
}


def shot_motion(p: Project, shot: dict) -> str:
    # The first frame already carries the look. A style line here fights it: an illustrated frame with "film
    # still, grain" turns into live action within two seconds and the characters become other people.
    parts = [(shot.get("motion_prompt") or shot.get("action") or "").strip().rstrip(".") + ".",
             CAMERA_WORDS.get(shot.get("camera"), ""),
             "Keep the exact art style, rendering and colors of the first frame for the whole clip: if it is an "
             "illustration or animation, it stays one; never turn it into live action or another style.",
             "Every character keeps the same face, hair, body and clothes from the first to the last frame; nobody "
             "turns into someone else, and nobody vanishes unless the action says they leave.",
             "No text, no subtitles, no watermark."]
    return " ".join(x for x in parts if x and x != ".")


def last_frame(video: str, dest: str) -> str:
    """The last frame of a clip as a JPEG, to start the next shot where this one ends."""
    from .qc import tools
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    tools.run(["ffmpeg", "-v", "error", "-y", "-sseof", "-0.15", "-i", video, "-frames:v", "1", "-q:v", "2", dest])
    return dest
