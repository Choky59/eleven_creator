"""What the app offers: ElevenLabs models in plain words, the film templates and the look presets.

Draft models are cheap and fast, final models are for approved shots only. The labels are what the window shows;
the ids are what ElevenLabs expects.
"""

from __future__ import annotations

IMAGE_MODELS = {
    # provider "chatgpt": made with the user's ChatGPT subscription through Codex (app/chatgpt.py), no credits
    "chatgpt-image": {"label": "ChatGPT", "stage": "final", "res": "1.5K", "max_refs": 4, "provider": "chatgpt",
                      "about": "Made with your ChatGPT subscription: no ElevenLabs credits. About 30-60 s each."},
    "gemini-3.1-flash-image": {"label": "Fast image", "stage": "draft", "res": "1K", "max_refs": 14,
                               "about": "Quick and cheap. Good for trying ideas and storyboards."},
    "gemini-3-pro-image": {"label": "Best image", "stage": "final", "res": "2K", "max_refs": 14,
                           "about": "Sharper, follows references and text best. Use it for approved frames."},
    "gpt-image-2": {"label": "GPT image", "stage": "final", "res": "2K", "max_refs": 10,
                    "about": "Strong at text inside the image and at precise layouts."},
    "bytedance-seedream-5-lite": {"label": "Seedream lite", "stage": "draft", "res": "2K", "max_refs": 10,
                                  "about": "Fast photographic look."},
}

# durations: what the model accepts. subject_refs: Veo only, 8 s, never together with start or end frames.
VIDEO_MODELS = {
    "veo-3.1-fast-generate-001": {"label": "Veo fast", "stage": "draft", "res": "720p", "durations": [4, 6, 8],
                                  "end_frame": True, "negative": True, "subject_refs": True,
                                  "about": "Fast draft of the motion, with sound if you want it."},
    "veo-3.1-generate-001": {"label": "Veo", "stage": "final", "res": "1080p", "durations": [4, 6, 8],
                             "end_frame": True, "negative": True, "subject_refs": True,
                             "about": "Best motion and faces. Use it for the final take."},
    "bytedance-seedance-v2-fast": {"label": "Seedance fast", "stage": "draft", "res": "480p",
                                   "durations": [4, 5, 6, 8, 10], "end_frame": True, "negative": False,
                                   "subject_refs": False, "about": "The cheapest way to see a shot move."},
    "bytedance-seedance-2.5": {"label": "Seedance", "stage": "final", "res": "1080p", "durations": [4, 5, 6, 8, 10],
                               "end_frame": True, "negative": False, "subject_refs": False,
                               "about": "Long, steady camera moves at 1080p."},
}

LIPSYNC_MODELS = {"creatify-aurora-2": {"label": "Talking close-up", "about": "A still plus a line of dialogue."}}

NEGATIVE = ("text, subtitles, captions, logos, watermark, film borders, letterbox bars, split screen, collage, "
            "deformed hands, extra fingers, distorted faces, face changing identity, morphing objects")

TEMPLATES = {
    "short": {"duration": 60, "aspect": "16:9", "look": "cinematic"},
    "ad": {"duration": 30, "aspect": "16:9", "look": "commercial"},
    "music": {"duration": 90, "aspect": "9:16", "look": "cinematic"},
    "explainer": {"duration": 45, "aspect": "16:9", "look": "pixar"},
}

# Each look = the style line added to every image and video prompt.
LOOKS = {
    "cinematic": "cinematic film still, anamorphic 35mm lens, shallow depth of field, natural film grain, "
                 "soft contrast, motivated lighting, teal and warm amber color grade",
    "anime": "high quality anime film frame, clean line art, painted backgrounds, soft cel shading, "
             "vivid but balanced colors, studio feature film quality",
    "pixar": "3D animated feature film frame, stylized characters with expressive faces, soft global "
             "illumination, rich saturated colors, subsurface skin, family film look",
    "documentary": "documentary photograph, handheld 24mm lens, available light, true to life colors, "
                   "candid, slight grain, honest and unstaged",
    "noir": "black and white film noir frame, hard key light, deep shadows, venetian blind light patterns, "
            "high contrast, 1940s detective film look",
    "commercial": "high end commercial photography, clean studio lighting, crisp detail, polished product "
                  "look, bright and premium color grade",
}

ASPECTS = ["16:9", "9:16", "1:1"]
LANGUAGES = {"en": "English", "es": "Spanish", "pt": "Portuguese", "fr": "French", "de": "German",
             "it": "Italian", "ja": "Japanese"}


def catalog() -> dict:
    return {"image": IMAGE_MODELS, "video": VIDEO_MODELS, "lipsync": LIPSYNC_MODELS, "templates": TEMPLATES,
            "looks": LOOKS, "aspects": ASPECTS, "languages": LANGUAGES}


def default_model(kind: str, stage: str) -> str:
    """The first ElevenLabs model for that stage (ChatGPT, when it is ready, is chosen in the API)."""
    table = IMAGE_MODELS if kind == "image" else VIDEO_MODELS
    return next(k for k, v in table.items() if v["stage"] == stage and v.get("provider") != "chatgpt")


def provider(model: str | None) -> str:
    return (IMAGE_MODELS.get(model or "") or {}).get("provider", "eleven")


def video_body(model: str, prompt: str, *, aspect: str, duration: float, start: dict | None = None,
               end: dict | None = None, subjects: list[dict] | None = None, audio: bool = False,
               seed: int | None = None, resolution: str | None = None) -> tuple[dict, list[str]]:
    """The request for one video take, made valid for that model. Returns (body, notes) where notes explain
    anything the app had to change, in plain words, so the window can show it."""
    m = VIDEO_MODELS[model]
    notes: list[str] = []
    dur = min(m["durations"], key=lambda d: (abs(d - duration), -d))
    if dur != duration:
        notes.append(f"{m['label']} makes {dur}-second clips; the edit will trim it.")
    body: dict = {"model_id": model, "prompt": prompt, "aspect_ratio": aspect if aspect != "1:1" else "16:9",
                  "resolution": resolution or m["res"], "generate_audio": bool(audio)}
    if aspect == "1:1":
        notes.append("Video models make 16:9 or 9:16; the square version is cropped in the edit.")
    use_subjects = bool(subjects) and m["subject_refs"] and not start and not end
    if subjects and not use_subjects:
        if not m["subject_refs"]:
            notes.append("This model can't take character references; the start frame carries the look.")
        else:
            notes.append("Character references can't be combined with a start or end frame; using the frame.")
    if use_subjects:
        dur = 8
        body["images"] = [{"role": "subject", "image": s} for s in subjects[:3]]
        notes.append("Character references need 8-second clips.")
    if start:
        body["start_frame"] = start
    if end and m["end_frame"]:
        body["end_frame"] = end
    body["duration_secs"] = dur
    if m["negative"]:
        body["negative_prompt"] = NEGATIVE
    if seed is not None:
        body["seed"] = int(seed)
    return body, notes
