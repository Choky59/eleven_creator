"""Builds what is sent to ElevenLabs for each take: the full prompt (shot + framing + look) and the reference
images (approved cast sheets, the card's own photos, the style references)."""

from __future__ import annotations

import os

from . import eleven, models
from .project import Project

SIZE_WORDS = {k: v["prompt"] for k, v in models.SIZES.items()}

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


CUT_STARTS = ("cut", "smash", "whip")  # a new camera on the same moment


def cut_of(shot: dict) -> str:
    """How this shot joins the one before it (models.CUTS). Old films: continue_prev = continuous, follows False =
    fresh."""
    if shot.get("cut") in models.CUTS:
        return shot["cut"]
    if shot.get("continue_prev"):
        return "continuous"
    if shot.get("follows") is False:
        return "fresh"
    return "cut"


def prev_shot(p: Project, shot: dict) -> dict | None:
    """The shot just before this one in the film, across scenes."""
    shots = p.shots()
    i = next((k for k, s in enumerate(shots) if s["id"] == shot["id"]), 0)
    return shots[i - 1] if i > 0 else None


def same_scene(p: Project, a: dict, b: dict) -> bool:
    try:
        return p.scene_of(a["id"])["id"] == p.scene_of(b["id"])["id"]
    except StopIteration:
        return False


def _newest(p: Project, shot: dict, label: str) -> dict | None:
    ready = [x for x in p.takes_for("shot", shot["id"], "image") if x.get("status") == "ready" and x.get("file")
             and x.get("verdict") != "rejected" and (x.get("label") or "frame") == label]
    return ready[-1] if ready else None


def keyframe(p: Project, shot: dict, which: str, unapproved: bool = False) -> dict | None:
    """The shot's start or end picture. A continuous shot starts on the end picture of the shot before. With
    `unapproved` (the automatic storyboard run) the newest ready picture stands in for an approved one."""
    if which == "start" and cut_of(shot) == "continuous":
        prev = prev_shot(p, shot)
        return keyframe(p, prev, "end", unapproved) if prev else None
    t = p.data["takes"].get(shot.get("frame" if which == "start" else "end_frame") or "")
    if t and t.get("file"):
        return t
    return _newest(p, shot, "frame" if which == "start" else "end") if unapproved else None


def continuity_source(p: Project, shot: dict, unapproved: bool = False) -> tuple[dict | None, str | None, bool]:
    """(picture, cut, needed) for this shot's start picture. The picture is where the shot before ENDS (its end
    picture, or its start when it has no end), so a new shot never copies where the last one began. `needed` says
    the cut asks for a picture that is not there yet. A new scene with a plain cut starts fresh (the cast and place
    references carry the look); a match cut may cross scenes."""
    cut = cut_of(shot)
    prev = prev_shot(p, shot)
    if not prev or cut == "fresh" or (cut in CUT_STARTS and not same_scene(p, prev, shot)):
        return None, None, False
    src = keyframe(p, prev, "end", unapproved) or keyframe(p, prev, "start", unapproved)
    return src, cut, src is None


CONTINUITY_WORDS = {
    "cut": ("Reference 1 is the moment just before this shot, seen by another camera. Keep the same characters "
            "(faces, hair, clothes, what they hold), the same place, light and time of day, and where everyone "
            "stands. Use a clearly different camera setup: do not copy its framing, angle or lens."),
    "smash": ("Reference 1 is the shot just before; this is a smash cut to a sudden, bolder moment in the same "
              "story. Keep the same characters and their clothes; the framing is new and striking."),
    "whip": ("Reference 1 is the shot just before; this shot arrives with a fast whip pan. Keep the same characters, "
             "clothes, place and light; the camera now faces a different part of the scene."),
    "match": ("Match cut from reference 1: put the main shape of this picture in the same place, size and angle in "
              "the frame as the main shape of reference 1, so one image can dissolve into the other. The subject, "
              "place and time are the ones described here."),
}


def shot_image(p: Project, shot: dict, prompt: str | None = None, prev: dict | None = None,
               cut: str | None = None, unapproved: bool = False) -> tuple[str, list[dict]]:
    """The start picture's prompt and references. `prev` is the picture this shot cuts from (continuity_source);
    it goes first, with words for the kind of cut."""
    text = (prompt or shot["image_prompt"]).strip().rstrip(".")
    cam = camera_words(shot)
    parts = [f"{SIZE_WORDS.get(shot['size'], shot['size'])}{', ' + cam if cam else ''}. {text}."]
    refs: list[dict] = []
    names = []
    if prev:
        r = take_ref(p, prev)
        if r:
            refs.append(r)
            parts.append(CONTINUITY_WORDS.get(cut or "cut", CONTINUITY_WORDS["cut"]))
    scene = p.scene_of(shot["id"])
    parts.append(scene_words(scene))
    plate = scene_plate(p, scene, unapproved)
    if plate and (not prev or plate["id"] != prev["id"]):
        r = take_ref(p, plate)
        if r:
            refs.append(r)
            parts.append("One reference is the master plate of this scene: the same set, layout, light and time of "
                         "day; the camera can be anywhere in it.")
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
    return " ".join(x for x in parts if x), refs[:14]


def wants_end(shot: dict) -> bool:
    """An end picture is worth making when the camera moves or the shot says how it ends."""
    return bool(shot.get("end_prompt")) or (shot.get("camera") or "static") != "static"


def shot_end_image(p: Project, shot: dict, start: dict) -> tuple[str, list[dict]]:
    """The end picture: the same shot a few seconds later, after the action and the camera move, made from the
    start picture so the two keyframes belong together (the video model animates from one to the other)."""
    end = (shot.get("end_prompt") or "").strip().rstrip(".")
    move = CAMERA_WORDS.get(shot.get("camera"), "")
    parts = [f"The LAST frame of this shot, {shot.get('duration', 5)} seconds after reference 1, which is its first "
             f"frame.",
             f"By now: {end or (shot.get('motion_prompt') or shot.get('action') or '').strip().rstrip('.')}.",
             f"Camera: {move} Show the framing where that move ends." if move else "",
             f"Same lens and angle: {camera_words(shot)}." if camera_words(shot) else "",
             "Keep the same characters with the same faces, hair and clothes, the same place, light, time of day and "
             "art style as reference 1. Only the camera position and what the action changed are different.",
             scene_words(p.scene_of(shot["id"])),
             "No text, no letters, no watermark."]
    refs = [take_ref(p, start)]
    plate = scene_plate(p, p.scene_of(shot["id"]))
    if plate:
        refs.append(take_ref(p, plate))
    for cid in shot.get("cast", []):
        card = next((c for c in p.data["cast"] if c["id"] == cid), None)
        if card:
            refs.extend(card_refs(p, card))
    return " ".join(x for x in parts if x), [r for r in refs if r][:14]


def scene_words(scene: dict | None) -> str:
    """The scene's continuity bible as prompt words: setting (place, time, light) and state (who is where)."""
    if not scene:
        return ""
    parts = []
    if (scene.get("setting") or "").strip():
        parts.append(f"Scene setting: {scene['setting'].strip().rstrip('.')}.")
    if (scene.get("state") or "").strip():
        parts.append(f"Continuity: {scene['state'].strip().rstrip('.')}.")
    return " ".join(parts)


def scene_plate(p: Project, scene: dict | None, unapproved: bool = False) -> dict | None:
    """The scene's master plate: the approved one, or (in the automatic storyboard run) the newest ready one."""
    if not scene:
        return None
    t = p.data["takes"].get(scene.get("plate") or "")
    if t and t.get("file"):
        return t
    if not unapproved:
        return None
    ready = [x for x in p.takes_for("scene", scene["id"], "image") if x.get("status") == "ready" and x.get("file")
             and x.get("verdict") != "rejected"]
    return ready[-1] if ready else None


def scene_cast(p: Project, scene: dict) -> list[dict]:
    """Every card that appears in the scene, in order of first appearance."""
    seen, out = set(), []
    for sh in scene.get("shots", []):
        for cid in sh.get("cast", []):
            if cid not in seen:
                seen.add(cid)
                card = next((c for c in p.data["cast"] if c["id"] == cid), None)
                if card:
                    out.append(card)
    return out


def plate_image(p: Project, scene: dict) -> tuple[str, list[dict]]:
    """A master plate: one wide, clear establishing picture of the whole set, with everyone where the scene starts.
    Every shot of the scene uses it as a reference, so the camera can go anywhere and it is still the same place."""
    cards = scene_cast(p, scene)
    parts = ["Master plate of one film scene: a wide establishing shot that shows the whole set and its layout "
             "clearly, eye level, deep focus, nothing important cut off by the frame."]
    if scene_words(scene):
        parts.append(scene_words(scene))
    places = [c for c in cards if c["kind"] == "place"]
    people = [c for c in cards if c["kind"] != "place"]
    if places:
        parts.append("Place: " + " ".join(f"{c['name']}: {c.get('description', '').strip()}" for c in places))
    if people:
        parts.append("In the scene: " + "; ".join(f"{c['name']}: {c.get('description', '').strip()}" for c in people))
    refs: list[dict] = []
    for c in places + people:
        refs.extend(card_refs(p, c))
    if refs:
        parts.append("Keep every place, person and prop exactly as in the reference images.")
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


CAMERA_WORDS = {k: v["prompt"] for k, v in models.MOVES.items()}


def camera_words(shot: dict) -> str:
    """Lens and angle, for the pictures (empty when left on auto / eye level)."""
    lens = models.LENSES.get(shot.get("lens") or "auto", {}).get("prompt", "")
    angle = models.ANGLES.get(shot.get("angle") or "eye level", {}).get("prompt", "")
    return ", ".join(x for x in (angle, lens) if x)


WHIP_IN = "The clip opens on a fast whip pan with heavy motion blur that settles into the shot."


def shot_motion(p: Project, shot: dict) -> str:
    # The first frame already carries the look. A style line here fights it: an illustrated frame with "film
    # still, grain" turns into live action within two seconds and the characters become other people.
    parts = [WHIP_IN if cut_of(shot) == "whip" else "",
             (shot.get("motion_prompt") or shot.get("action") or "").strip().rstrip(".") + ".",
             CAMERA_WORDS.get(shot.get("camera"), ""),
             models.SPEEDS.get(shot.get("speed") or "normal", {}).get("prompt", ""),
             "The clip ends exactly on the last frame given." if shot.get("end_frame") else "",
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
