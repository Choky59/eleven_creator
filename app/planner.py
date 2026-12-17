"""What Claude writes: the script (scenes > shots, with every prompt), a rewritten scene, and a fixed prompt for a
take the filmmaker did not like. Structured outputs, so the answer always has the same shape.

The prompt rules come from real ElevenLabs work (the Edge Racers spots):
- every video starts from an approved still, so each shot needs a full description of its first frame;
- a character's identity holds for about the first 3 seconds of a clip, so close-ups of people stay short;
- clips are 4 to 8 seconds; anything longer is split into two shots;
- prompts are in English (the models follow it best); dialogue is in the film's language.
"""

from __future__ import annotations

import os
from typing import Literal

from pydantic import BaseModel, Field

from . import claude, models, prompts
from .project import Project, new_id

Size = Literal[tuple(models.SIZES)]
Camera = Literal[tuple(models.MOVES)]
Lens = Literal[tuple(models.LENSES)]
Angle = Literal[tuple(models.ANGLES)]
Speed = Literal[tuple(models.SPEEDS)]


class Line(BaseModel):
    character: str = Field(description="Exact name of a character card.")
    text: str = Field(description="What they say, in the film's language. May start with one ElevenLabs v3 audio tag "
                                  "in square brackets, e.g. [whispers] or [laughs], when the delivery matters.")


class Shot(BaseModel):
    duration: float = Field(description="Seconds on screen, 2 to 8.")
    size: Size
    camera: Camera = Field(description="The camera move during the clip.")
    lens: Lens = Field(default="auto", description="The lens: wide lenses for space and energy, long lenses for faces and isolation, "
                                   "macro for details, fisheye or anamorphic for a strong look. auto = no preference.")
    angle: Angle = Field(default="eye level", description="Where the camera looks from: low for power, high for weakness, dutch for "
                                     "unease, top-down for patterns.")
    speed: Speed = Field(default="normal", description="normal, or slow motion / speed ramp / time-lapse / freeze for a key moment.")
    action: str = Field(description="What happens in the shot, one or two plain sentences in the interface language.")
    cast: list[str] = Field(description="Exact names of the character, place and prop cards visible in this shot.")
    image_prompt: str = Field(description="English. The first frame in full: who and what is in frame, where they "
                                          "are, pose and expression, framing, lighting and time of day. Describe each "
                                          "character by their card's look. No style words (the look is added "
                                          "later), no text in the image.")
    motion_prompt: str = Field(description="English. What moves during the clip and how the camera moves, in the "
                                           "order it happens. One or two sentences.")
    end_prompt: str = Field(description="English. The LAST frame of the shot, after the action and the camera move: "
                                        "what has changed and the framing where the move ends (e.g. 'the camera "
                                        "has risen above the crowd; El Choki is small in the center, trophy held "
                                        "high'). Empty for a static shot where nothing changes.")
    cut: Literal["cut", "continuous", "match", "smash", "whip", "fresh"] = Field(
        description="How this shot joins the shot before it. cut = new camera angle on the next moment (the usual); "
                    "continuous = the camera keeps rolling from where the last shot ended (a long take split in "
                    "two); match = a new place or time whose main shape matches the last frame (a graphic match); "
                    "smash = a sudden jump to a loud or shocking moment; whip = a whip pan into the next view; "
                    "fresh = unrelated to the shot before. The first shot of a scene is usually cut or match.")
    dialogue: list[Line] = Field(description="Lines spoken in this shot; empty when nobody speaks.")
    sfx: str = Field(description="English. The sound effects of this shot in one short phrase, or empty.")


class Scene(BaseModel):
    title: str
    summary: str = Field(description="One sentence, in the interface language.")
    ambience: str = Field(description="English. The background sound of the place, e.g. 'stormy sea, wind, rain on "
                                      "glass'.")
    music: str = Field(description="English. The music mood here, e.g. 'tense low strings building slowly'.")
    setting: str = Field(description="English. The continuity bible of this scene: the place card, time of day, "
                                     "weather and light (direction, color, sources), e.g. 'The award hall at night, "
                                     "warm stage spotlights from above, blue haze, rain on the skylights'.")
    state: str = Field(description="English. Where everyone and everything is when the scene starts and how they "
                                   "look now (clothes, damage, what they hold), e.g. 'Lu at the podium on the left "
                                   "holding a gold envelope; El Choki center stage, jacket torn at the sleeve'.")
    shots: list[Shot]


class Card(BaseModel):
    kind: Literal["character", "place", "prop"]
    name: str = Field(description="Short unique name used everywhere in the script.")
    description: str = Field(description="English. The visual look in one or two sentences so an image model draws "
                                         "it the same way every time: age, build, face, hair, clothes, colors; or the "
                                         "layout, materials and light of a place; or the shape and color of a prop.")
    voice: str = Field(description="English. For characters who speak: the voice in a few words (age, gender, "
                                   "accent, tone). Empty otherwise.")


class Script(BaseModel):
    title: str
    logline: str = Field(description="One sentence, in the interface language.")
    cast: list[Card]
    scenes: list[Scene]


class FixedPrompt(BaseModel):
    problem: str = Field(description="What is wrong in the picture, in one plain sentence in the interface language.")
    image_prompt: str = Field(description="The new English first-frame prompt that fixes it, complete.")


SYSTEM = """You are a film director and screenwriter who plans films made with AI image and video models
(ElevenLabs: Gemini / GPT images, Veo and Seedance videos, v3 voices). You turn an idea into a shooting script that
these models can follow shot by shot.

How the film gets made, so you plan for it:
- Every shot starts as one still image (the first frame), then a video model animates it for 4 to 8 seconds.
  So image_prompt must describe the whole first frame on its own: nothing can be "the same man as before" — repeat
  the character's look from their card every time.
- A face stays the same person for about 3 seconds of a clip. Keep close-ups of people at 3 to 5 seconds; let long
  shots be wide, about places, or about the back or silhouette of a character.
- Video models do simple motion well: one clear action and one camera move per shot. Split complex action into
  more shots. Never ask for text, signs with words, logos or subtitles in the picture.
- Shoot it like a film, not a slideshow: vary shot sizes, lenses, angles and camera moves, and use the cut on
  purpose. Use big moves (drone reveal, FPV dive, crash zoom, orbit 180, dolly zoom, bullet time, speed ramp) for
  the key moments, and calm ones in between, so they land. One clear move per shot.
  Each shot has a start picture and, when the camera or the action moves, an end picture; the video model moves
  from one to the other, so describe both (image_prompt = first frame, end_prompt = last frame).
- Characters, places and props that appear more than once get a card, so they look the same in every shot.
- Continuity inside a scene: shots of one scene happen in the same place, light and time, one after the other.
  A character who is in the scene stays in it until the action shows them leave. In every shot, `cast` lists
  everyone visible plus the place card, and image_prompt says where each of them is (e.g. "Lu stands at the podium
  on the left, El Choki in the middle of the stage"). Never let a character vanish between two shots.
- Every scene has a continuity bible: `setting` (place, time of day, weather, light) and `state` (where each
  character and prop is and how they look at the start of the scene). Shots inside the scene follow it, and the
  next scene's state carries over what changed (a torn jacket stays torn). A master plate (a wide picture of the
  whole set) is made from it, so shots can be filmed from any angle and still be the same place.
- Dialogue is short (a line is under 15 words) and spoken in the film's language. Most shots have no dialogue.
- The sum of the shot durations must be close to the requested length. Aim for about one shot every 4-5 seconds.
- Give the film a clear beginning, middle and end, even when it is 15 seconds long.

Writing rules: image_prompt, end_prompt, motion_prompt, sfx, ambience, music, setting, state, card descriptions and voices in English.
title, logline, summary and action in the interface language. Dialogue in the film's language."""

LANG_NAMES = {"en": "English", "es": "Spanish"}
SHEET_KINDS = ("character", "place", "prop")


def has_dialogue(p: Project) -> bool:
    return p.data["idea"].get("dialogue", True) is not False


def _brief(p: Project, lang: str) -> str:
    idea = p.data["idea"]
    tpl = p.data.get("template", "short")
    return (f"Kind of film: {tpl}.\nLength: about {idea['duration']} seconds.\nShape: {idea['aspect']}.\n"
            f"Film language (dialogue): {models.LANGUAGES.get(idea.get('language', 'en'), 'English')}.\n"
            + ("" if has_dialogue(p) else "Dialogue: NONE. Nobody speaks in this film: every shot's dialogue list is "
               "empty. Tell the story with action, faces, sound effects, ambience and music.\n")
            + f"Interface language: {LANG_NAMES.get(lang, 'English')}.\nLook: {idea.get('style_prompt', '')}\n\n"
            f"The idea, in the filmmaker's words:\n{idea.get('text', '').strip()}")


def write_script(p: Project, lang: str) -> tuple[Script, dict]:
    content = [{"type": "text", "text": _brief(p, lang)}]
    existing = [c for c in p.data["cast"] if c.get("description")]
    if existing:
        content.append({"type": "text", "text": "Cards the filmmaker already made (keep these names and looks):\n"
                        + "\n".join(f"- {c['kind']} {c['name']}: {c['description']}" for c in existing)})
    content.append({"type": "text", "text": "Write the shooting script."})
    return claude.ask(SYSTEM, content, Script, effort="medium", max_tokens=16000)


def rewrite_scene(p: Project, scene_id: str, instruction: str, lang: str) -> tuple[Scene, dict]:
    sc = next(s for s in p.data["script"]["scenes"] if s["id"] == scene_id)
    cast = "\n".join(f"- {c['kind']} {c['name']}: {c['description']}" for c in p.data["cast"])
    shots = "\n".join(f"{i + 1}. [{s['duration']} s, {s['size']}, {s['camera']}] {s['action']}"
                      for i, s in enumerate(sc["shots"]))
    text = (f"{_brief(p, lang)}\n\nCards:\n{cast}\n\nThe scene now: {sc['title']} — {sc['summary']}\n{shots}\n\n"
            f"What the filmmaker wants changed: {instruction}\n\nRewrite only this scene. Use only the card names "
            f"above.")
    return claude.ask(SYSTEM, text, Scene, effort="medium", max_tokens=8000)


def fix_prompt(p: Project, take: dict, complaint: str, lang: str) -> tuple[FixedPrompt, dict]:
    path = os.path.join(p.dir, take["file"])
    content = [
        {"type": "text", "text": f"Interface language: {LANG_NAMES.get(lang, 'English')}.\nThis picture was made "
                                 f"from this prompt:\n{take['prompt']}"},
        claude.image(path),
        {"type": "text", "text": f"What the filmmaker says is wrong: {complaint or 'it does not match the shot'}.\n"
                                 + ("Write a better description of how this shot ENDS (its last frame): what "
                                    "has changed and where the camera ended. Keep everything that is right."
                                    if take.get("label") == "end" else
                                    "Write a better first-frame prompt. Keep everything that is right.")},
    ]
    return claude.ask("You fix prompts for AI image models. You look at the picture, find why it differs from what "
                      "was wanted, and rewrite the prompt so the model gets it right: be concrete about the subject, "
                      "pose, framing and placement; say what must not appear only if it keeps appearing. English "
                      "prompt, no style words.", content, FixedPrompt, effort="low", max_tokens=4000)


# ---------------------------------------------------------------- continuity supervisor

class Issue(BaseModel):
    problem: str = Field(description="What breaks continuity, one plain sentence in the interface language, naming "
                                     "who or what, e.g. 'El Choki is missing: he was center stage in the shot before'.")
    fix: str = Field(description="English. An instruction for the image model that fixes it, e.g. 'Show El Choki "
                                 "center stage behind Lu, torn grey jacket'.")
    severity: Literal["high", "low"] = Field(description="high = a viewer would notice (missing or changed "
                                                         "character, different place, light or art style); low = a "
                                                         "small detail.")


class Check(BaseModel):
    ok: bool = Field(description="True when there is no high-severity issue.")
    summary: str = Field(description="One short sentence in the interface language.")
    issues: list[Issue]


CHECK_SYSTEM = """You are the script supervisor (continuity) of a film made with AI image models. You compare a new
picture with the scene's continuity bible, the picture it cuts from, the master plate of the set and the character
sheets, and you list only what breaks continuity:
- a character who should be in the frame is missing, or someone appears who should not;
- a face, hair, body, clothes or a wound/damage changed; a prop changed or moved to another hand;
- the place, the layout of the set, the light, the weather or the time of day changed;
- the art style or rendering changed (illustration vs photo, colors, grain);
- text, letters, logos or watermarks in the picture.
A new camera angle, lens, shot size or framing is NOT a problem: that is the point of a new shot. A character may be
out of frame in a close-up. Do not invent problems; when it is consistent, say so with no issues."""


def check_continuity(p: Project, take: dict, lang: str) -> tuple[Check, dict]:
    shot = p.shot(take["target"]["id"])
    scene = p.scene_of(shot["id"])
    num = next(k for k, s in enumerate(p.shots()) if s["id"] == shot["id"]) + 1
    end = take.get("label") == "end"
    names = {c["id"]: c for c in p.data["cast"]}
    cast = [names[c] for c in shot.get("cast", []) if c in names]
    text = [f"Interface language: {LANG_NAMES.get(lang, 'English')}.",
            f"Shot {num}, the {'LAST' if end else 'FIRST'} frame. Cut from the shot before: {prompts.cut_of(shot)}.",
            f"Action: {shot.get('action', '')}",
            f"What this picture should show: {(shot.get('end_prompt') if end else shot.get('image_prompt')) or ''}"]
    if scene:
        text.append(f"Continuity bible of the scene — setting: {scene.get('setting') or '(none)'}; state: "
                    f"{scene.get('state') or '(none)'}.")
    if cast:
        text.append("Cards in this shot: " + "; ".join(f"{c['kind']} {c['name']}: {c.get('description', '')}"
                                                       for c in cast))
    content: list[dict] = [{"type": "text", "text": "\n".join(text)},
                           {"type": "text", "text": "NEW PICTURE (check this one):"},
                           claude.image(os.path.join(p.dir, take["file"]), 1024)]
    src = p.data["takes"].get(take.get("from_take") or "")
    if src and src.get("file"):
        content += [{"type": "text", "text": "THE START PICTURE OF THIS SHOT (the last frame must match it):" if end
                     else "THE PICTURE THIS SHOT CUTS FROM (where the shot before ends):"},
                    claude.image(os.path.join(p.dir, src["file"]), 768)]
    plate = prompts.scene_plate(p, scene)
    if plate:
        content += [{"type": "text", "text": "MASTER PLATE OF THE SET:"},
                    claude.image(os.path.join(p.dir, plate["file"]), 768)]
    for c in cast[:4]:
        sheet = p.data["takes"].get(c.get("sheet") or "")
        if sheet and sheet.get("file"):
            content += [{"type": "text", "text": f"REFERENCE SHEET OF {c['name']}:"},
                        claude.image(os.path.join(p.dir, sheet["file"]), 768)]
    content.append({"type": "text", "text": "List the continuity problems of the NEW PICTURE."})
    return claude.ask(CHECK_SYSTEM, content, Check, effort="low", max_tokens=4000)


# ---------------------------------------------------------------- "Optimize" on any text box

class Optimized(BaseModel):
    text: str = Field(description="The improved text, ready to replace the box's text.")
    added: list[str] = Field(description="2 to 5 very short labels, in the interface language, of what was added or "
                                         "fixed, e.g. 'lighting', 'camera lens', 'a clear ending'.")


# kind -> (what a complete one has, language rule). "model" = read by an AI model, so English.
OPTIMIZE = {
    "idea": ("a short film premise: a main character with a clear want, an obstacle or conflict, a setting, a turn "
             "and an ending, and the tone. 3 to 6 sentences.", "same"),
    "logline": ("one sentence: who, what they want, what stands in the way, what is at stake.", "film"),
    "summary": ("what happens in the scene, who is in it, where, and how it ends or turns. 1 to 3 sentences.", "film"),
    "action": ("what the viewer sees in this one shot: who, doing what, where. One or two plain sentences.", "film"),
    "line": ("one natural spoken line for this character, short enough for the shot, in character. You may add "
             "ElevenLabs v3 audio tags in square brackets like [whispers], [laughs], [sighs], [excited] where they "
             "help the delivery.", "film"),
    "image": ("a first-frame prompt for an image model: subject with concrete details, pose and action, setting, "
              "framing and camera angle, lighting, time of day, color, lens and depth of field, mood. Keep the names "
              "of the cast. One paragraph, no style-preset words.", "model"),
    "motion": ("a motion prompt for an image-to-video model starting from the first frame: what moves and how, the "
               "camera move and speed, what changes by the end, sounds if any. One beat that fits the shot length.",
               "model"),
    "sfx": ("a sound-effect prompt: the sound sources, materials, distance, intensity and how it starts and ends. "
            "One sentence.", "model"),
    "setting": ("a scene's continuity bible line: the place, time of day, weather, and the light (direction, color, "
                "sources), plus the mood of the light. One or two sentences.", "model"),
    "state": ("a scene's continuity state: where each character and prop is when the scene starts, their pose, "
              "and how they look now (clothes, damage, what they hold). Keep every name.", "model"),
    "ambience": ("a background-sound prompt for a loop: the layers (near and far), the place, the weather and "
                 "the mood, nothing that draws attention. One sentence.", "model"),
    "music": ("a music prompt: genre, instruments, tempo in BPM, key mood, how it builds or changes, instrumental or "
              "not. One or two sentences.", "model"),
    "card": ("a description that keeps the same look in every shot. For a person: age, build, face, hair, skin, "
             "clothing with colors and materials, one distinctive detail. For a place: architecture, materials, "
             "size, time of day, light. For a prop: shape, size, materials, colors, wear.", "model"),
    "voice": ("a voice description for voice design: gender, age, accent, pitch, pace, texture (warm, raspy…), "
              "emotion, and the kind of role.", "model"),
    "style": ("one line of comma-separated look words for every picture of the film: medium, lens, lighting, color "
              "grade, texture or grain, era.", "model"),
}


def optimize(p: Project | None, kind: str, text: str, context: str, lang: str) -> tuple[Optimized, dict]:
    goal, rule = OPTIMIZE.get(kind, ("a clearer, more complete version of the same text.", "same"))
    code = (p.data["idea"].get("language") if p else "") or ""
    film_lang = models.LANGUAGES.get(code, "the language of the text")
    language = {"model": "English (AI models follow English best), even if the text is in another language",
                "film": f"{film_lang} (the film's language)",
                "same": "the same language the text is written in"}[rule]
    content = [{"type": "text", "text": (
        f"Interface language: {LANG_NAMES.get(lang, 'English')}.\n"
        + (f"About the film:\n{context}\n\n" if context else "")
        + f"The text to improve:\n<<<\n{text.strip() or '(empty: write one from the context)'}\n>>>\n\n"
        f"A complete one is {goal}\nWrite it in {language}.")}]
    return claude.ask(
        "You improve one text box of a filmmaking app for beginners. Keep the person's idea, names and every choice "
        "they made; add only what is missing to make it complete and concrete, and fix what is unclear. Do not "
        "change the story, do not add new characters, do not make it much longer than it needs to be. Plain words.",
        content, Optimized, effort="low", max_tokens=3000)


# ---------------------------------------------------------------- turning answers into project data

def _shot_data(s: Shot, names: dict[str, str], talk: bool = True) -> dict:
    return {"id": new_id("sh"), "duration": round(max(2.0, min(8.0, float(s.duration))), 1), "size": s.size,
            "camera": s.camera, "action": s.action, "cast": [names[n.lower()] for n in s.cast if n.lower() in names],
            "image_prompt": s.image_prompt, "motion_prompt": s.motion_prompt,
            "dialogue": [{"character": names.get(x.character.lower()), "name": x.character, "text": x.text}
                         for x in s.dialogue] if talk else [],
            "sfx": s.sfx, "frame": None, "video": None, "continue_prev": False, "cut": s.cut,
            "end_prompt": s.end_prompt, "end_frame": None, "lens": s.lens, "angle": s.angle, "speed": s.speed}


def apply_script(p: Project, sc: Script) -> None:
    """Puts Claude's script in the project. Cards with the same name are kept (with their sheets and voices)."""
    by_name = {c["name"].lower(): c for c in p.data["cast"]}
    for card in sc.cast:
        old = by_name.get(card.name.lower())
        if old:
            old.update(kind=card.kind, description=old.get("description") or card.description,
                       voice_brief=old.get("voice_brief") or card.voice)
        else:
            c = {"id": new_id("c"), "kind": card.kind, "name": card.name, "description": card.description,
                 "voice_brief": card.voice, "refs": [], "sheet": None, "voice": None}
            p.data["cast"].append(c)
            by_name[card.name.lower()] = c
    names = {k: v["id"] for k, v in by_name.items()}
    p.data["script"] = {"title": sc.title, "logline": sc.logline, "scenes": [
        {"id": new_id("sc"), "title": s.title, "summary": s.summary, "ambience": s.ambience, "music": s.music,
         "setting": s.setting, "state": s.state, "plate": None,
         "shots": [_shot_data(x, names, has_dialogue(p)) for x in s.shots]} for s in sc.scenes]}


def apply_scene(p: Project, scene_id: str, s: Scene) -> None:
    names = {c["name"].lower(): c["id"] for c in p.data["cast"]}
    for i, sc in enumerate(p.data["script"]["scenes"]):
        if sc["id"] == scene_id:
            p.data["script"]["scenes"][i] = {"id": scene_id, "title": s.title, "summary": s.summary,
                                             "ambience": s.ambience, "music": s.music, "setting": s.setting,
                                             "state": s.state, "plate": sc.get("plate"),
                                             "shots": [_shot_data(x, names, has_dialogue(p)) for x in s.shots]}
            return
