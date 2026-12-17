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

from . import claude, models
from .project import Project, new_id

Size = Literal["extreme wide", "wide", "medium", "medium close-up", "close-up", "extreme close-up", "insert",
               "over the shoulder", "aerial", "point of view"]
Camera = Literal["static", "slow push in", "pull out", "pan left", "pan right", "tilt up", "tilt down", "tracking",
                 "handheld", "orbit", "crane up", "crane down", "dolly zoom"]


class Line(BaseModel):
    character: str = Field(description="Exact name of a character card.")
    text: str = Field(description="What they say, in the film's language. May start with one ElevenLabs v3 audio tag "
                                  "in square brackets, e.g. [whispers] or [laughs], when the delivery matters.")


class Shot(BaseModel):
    duration: float = Field(description="Seconds on screen, 2 to 8.")
    size: Size
    camera: Camera
    action: str = Field(description="What happens in the shot, one or two plain sentences in the interface language.")
    cast: list[str] = Field(description="Exact names of the character, place and prop cards visible in this shot.")
    image_prompt: str = Field(description="English. The first frame in full: who and what is in frame, where they "
                                          "are, pose and expression, framing, lighting and time of day. Describe each "
                                          "character by their card's look. No style words (the look is added "
                                          "later), no text in the image.")
    motion_prompt: str = Field(description="English. What moves during the clip and how the camera moves, in the "
                                           "order it happens. One or two sentences.")
    dialogue: list[Line] = Field(description="Lines spoken in this shot; empty when nobody speaks.")
    sfx: str = Field(description="English. The sound effects of this shot in one short phrase, or empty.")


class Scene(BaseModel):
    title: str
    summary: str = Field(description="One sentence, in the interface language.")
    ambience: str = Field(description="English. The background sound of the place, e.g. 'stormy sea, wind, rain on "
                                      "glass'.")
    music: str = Field(description="English. The music mood here, e.g. 'tense low strings building slowly'.")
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
- Characters, places and props that appear more than once get a card, so they look the same in every shot.
- Dialogue is short (a line is under 15 words) and spoken in the film's language. Most shots have no dialogue.
- The sum of the shot durations must be close to the requested length. Aim for about one shot every 4-5 seconds.
- Give the film a clear beginning, middle and end, even when it is 15 seconds long.

Writing rules: image_prompt, motion_prompt, sfx, ambience, music, card descriptions and voices in English.
title, logline, summary and action in the interface language. Dialogue in the film's language."""

LANG_NAMES = {"en": "English", "es": "Spanish"}
SHEET_KINDS = ("character", "place", "prop")


def _brief(p: Project, lang: str) -> str:
    idea = p.data["idea"]
    tpl = p.data.get("template", "short")
    return (f"Kind of film: {tpl}.\nLength: about {idea['duration']} seconds.\nShape: {idea['aspect']}.\n"
            f"Film language (dialogue): {models.LANGUAGES.get(idea.get('language', 'en'), 'English')}.\n"
            f"Interface language: {LANG_NAMES.get(lang, 'English')}.\nLook: {idea.get('style_prompt', '')}\n\n"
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
                                 "Write a better first-frame prompt. Keep everything that is right."},
    ]
    return claude.ask("You fix prompts for AI image models. You look at the picture, find why it differs from what "
                      "was wanted, and rewrite the prompt so the model gets it right: be concrete about the subject, "
                      "pose, framing and placement; say what must not appear only if it keeps appearing. English "
                      "prompt, no style words.", content, FixedPrompt, effort="low", max_tokens=4000)


# ---------------------------------------------------------------- turning answers into project data

def _shot_data(s: Shot, names: dict[str, str]) -> dict:
    return {"id": new_id("sh"), "duration": round(max(2.0, min(8.0, float(s.duration))), 1), "size": s.size,
            "camera": s.camera, "action": s.action, "cast": [names[n.lower()] for n in s.cast if n.lower() in names],
            "image_prompt": s.image_prompt, "motion_prompt": s.motion_prompt,
            "dialogue": [{"character": names.get(x.character.lower()), "name": x.character, "text": x.text}
                         for x in s.dialogue],
            "sfx": s.sfx, "frame": None, "video": None, "continue_prev": False}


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
         "shots": [_shot_data(x, names) for x in s.shots]} for s in sc.scenes]}


def apply_scene(p: Project, scene_id: str, s: Scene) -> None:
    names = {c["name"].lower(): c["id"] for c in p.data["cast"]}
    for i, sc in enumerate(p.data["script"]["scenes"]):
        if sc["id"] == scene_id:
            p.data["script"]["scenes"][i] = {"id": scene_id, "title": s.title, "summary": s.summary,
                                             "ambience": s.ambience, "music": s.music,
                                             "shots": [_shot_data(x, names) for x in s.shots]}
            return
