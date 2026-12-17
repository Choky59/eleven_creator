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


# Variations inside each look. "prompt" replaces the look's style line; "en"/"es" are the button names.
# "subject" (optional) is what the preview picture shows when the person on a street would not fit the look.
SUBLOOKS = {
    "cinematic": [
        {"id": "epic", "en": "Epic adventure", "es": "Aventura épica",
         "prompt": "epic cinematic film still, anamorphic widescreen, golden hour backlight, vast scale, atmospheric haze, "
                   "rich warm color grade, fine film grain"},
        {"id": "thriller", "en": "Thriller", "es": "Suspenso",
         "prompt": "tense thriller film still, cool desaturated teal grade, hard side light, deep shadows, 35mm lens, "
                   "subtle grain, unsettling stillness"},
        {"id": "romance", "en": "Romance", "es": "Romance",
         "prompt": "romantic drama film still, soft warm light, gentle bloom and halation, pastel tones, 85mm lens, "
                   "creamy shallow depth of field"},
        {"id": "scifi", "en": "Neon sci-fi", "es": "Ciencia ficción neón",
         "prompt": "neon science fiction film still, night city, magenta and cyan neon light, wet reflective streets, "
                   "light rain, anamorphic flares, high contrast"},
    ],
    "anime": [
        {"id": "painted", "en": "Hand-painted classic", "es": "Clásico pintado a mano",
         "prompt": "hand-drawn anime feature film frame, lush watercolor painted backgrounds, soft natural light, "
                   "gentle warm colors, detailed nature, nostalgic calm mood"},
        {"id": "action", "en": "Modern action", "es": "Acción moderna",
         "prompt": "modern action anime frame, dynamic low camera angle, crisp line art, high contrast cel shading, "
                   "glowing effects, saturated colors, speed and energy"},
        {"id": "pastel", "en": "Soft pastel", "es": "Pastel suave",
         "prompt": "soft pastel anime frame, delicate thin line art, light airy colors, sparkles and bloom, "
                   "dreamy gentle lighting, romantic slice of life mood"},
        {"id": "retro", "en": "Retro 90s", "es": "Retro de los 90",
         "prompt": "1990s retro anime cel frame, hand-painted cels, slightly muted colors, film grain and soft VHS "
                   "blur, bold shadows, vintage broadcast look"},
    ],
    "pixar": [
        {"id": "family", "en": "Family feature", "es": "Película familiar",
         "prompt": "3D animated family feature film frame, stylized characters with big expressive eyes, soft global "
                   "illumination, rich saturated colors, subsurface skin, warm friendly mood"},
        {"id": "clay", "en": "Stop-motion clay", "es": "Plastilina stop-motion",
         "prompt": "stop-motion claymation frame, handmade clay characters with visible fingerprints, miniature "
                   "practical sets, soft studio lighting, tactile felt and wood textures"},
        {"id": "toy", "en": "Toy and vinyl", "es": "Juguete y vinilo",
         "prompt": "3D render of a stylized vinyl toy world, glossy plastic materials, rounded simple shapes, bright "
                   "candy colors, soft studio light, miniature tilt-shift look"},
        {"id": "painterly", "en": "Painterly 3D", "es": "3D pictórico",
         "prompt": "painterly stylized 3D animation frame, visible brushstroke textures, illustrated lighting, "
                   "graphic shapes, rich storybook colors"},
    ],
    "documentary": [
        {"id": "verite", "en": "Handheld vérité", "es": "Cámara en mano",
         "prompt": "observational documentary frame, handheld 24mm lens, available light, true to life colors, "
                   "candid unposed moment, slight grain"},
        {"id": "nature", "en": "Nature and wildlife", "es": "Naturaleza",
         "prompt": "nature documentary frame, long telephoto lens, soft natural light, crisp detail, rich greens and "
                   "earth tones, calm majestic mood",
         "subject": "a red fox standing in a misty meadow at sunrise"},
        {"id": "archival", "en": "Archival 16mm", "es": "Archivo en 16mm",
         "prompt": "archival 16mm film documentary frame, faded warm colors, heavy grain, gate weave, soft focus "
                   "edges, 1970s home movie feeling"},
        {"id": "interview", "en": "Clean interview", "es": "Entrevista limpia",
         "prompt": "documentary interview frame, soft key light from one side, clean softly blurred background, "
                   "50mm lens, natural skin tones, calm and honest",
         "subject": "a middle-aged woman sitting in a warm workshop, speaking to someone just off camera"},
    ],
    "noir": [
        {"id": "classic", "en": "Classic 1940s", "es": "Clásico de los 40",
         "prompt": "classic 1940s black and white film noir frame, hard key light, deep shadows, venetian blind "
                   "light patterns, cigarette smoke, high contrast"},
        {"id": "neo", "en": "Neo-noir color", "es": "Neo-noir a color",
         "prompt": "neo-noir film frame, saturated red and blue neon light in darkness, rain-slicked streets, hard "
                   "shadows, moody night, cinematic contrast"},
        {"id": "rain", "en": "Rainy detective", "es": "Detective bajo la lluvia",
         "prompt": "black and white noir frame, heavy rain under a lone street lamp, wet cobblestones, long shadows, "
                   "silhouettes, fog, mystery"},
        {"id": "ink", "en": "Graphic novel ink", "es": "Novela gráfica",
         "prompt": "graphic novel noir frame, stark black ink and white with one red accent color, bold flat shadows, "
                   "high contrast comic illustration"},
    ],
    "commercial": [
        {"id": "luxury", "en": "Luxury product", "es": "Producto de lujo",
         "prompt": "luxury product commercial, dark glossy background, elegant rim lighting, reflections, deep "
                   "blacks with gold highlights, macro detail",
         "subject": "an elegant wristwatch on a black stone surface"},
        {"id": "lifestyle", "en": "Bright lifestyle", "es": "Estilo de vida",
         "prompt": "bright lifestyle commercial, natural daylight, airy and warm, real happy moments, soft "
                   "highlights, clean fresh colors"},
        {"id": "tech", "en": "Clean tech", "es": "Tecnología limpia",
         "prompt": "minimal tech commercial, clean white seamless background, precise soft shadows, cool blue "
                   "accents, crisp sharp detail, modern and simple",
         "subject": "a pair of white wireless earbuds and their open case"},
        {"id": "food", "en": "Food", "es": "Comida",
         "prompt": "food commercial, close macro shot, warm side light, visible steam, rich appetizing colors, "
                   "shallow depth of field, rustic wooden table",
         "subject": "a steaming cup of coffee and a fresh croissant"},
    ],
}
PREVIEW_SUBJECT = "a young woman with a red scarf standing on a city street at dusk, a lit café behind her"


def sublook(look: str, sub: str | None) -> dict | None:
    return next((s for s in SUBLOOKS.get(look, []) if s["id"] == sub), None)


def catalog() -> dict:
    return {"image": IMAGE_MODELS, "video": VIDEO_MODELS, "lipsync": LIPSYNC_MODELS, "templates": TEMPLATES,
            "looks": LOOKS, "sublooks": SUBLOOKS, "aspects": ASPECTS, "languages": LANGUAGES}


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
