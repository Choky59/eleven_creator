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
    "bytedance-seedream-5-lite": {"label": "Seedream lite", "stage": "draft", "res": "2K", "max_refs": 10, "seed": True,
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
    "bytedance-seedance-v2-fast": {"family": "bytedance", "label": "Seedance fast", "stage": "draft", "res": "480p",
                                   "durations": [4, 5, 6, 8, 10], "end_frame": True, "negative": False,
                                   "subject_refs": False, "about": "The cheapest way to see a shot move."},
    "bytedance-seedance-v2.5": {"family": "bytedance", "no_seed": True, "label": "Seedance", "stage": "final", "res": "1080p", "durations": [4, 5, 6, 8, 10],
                               "end_frame": True, "negative": False, "subject_refs": False,
                               "about": "Long, steady camera moves at 1080p."},
}

LIPSYNC_MODELS = {"creatify-aurora-2": {"label": "Talking close-up", "about": "A still plus a line of dialogue."}}

# ---------------------------------------------------------------- the camera department
# Each choice turns into precise film vocabulary: size, lens and angle shape the pictures; the move and the speed
# shape the video (and where the end picture is framed). ids stay in English: they are also what Claude writes.
def _opts(rows):
    return {r[0]: {"en": r[1], "es": r[2], "prompt": r[3]} for r in rows}


SIZES = _opts([
    ("extreme wide", "Extreme wide", "Gran plano general", "extreme wide shot, tiny figures in a vast space"),
    ("wide", "Wide", "Plano general", "wide shot, full body and surroundings"),
    ("medium", "Medium", "Plano medio", "medium shot from the waist up"),
    ("medium close-up", "Medium close-up", "Plano medio corto", "medium close-up, head and shoulders"),
    ("close-up", "Close-up", "Primer plano", "close-up on the face"),
    ("extreme close-up", "Extreme close-up", "Primerísimo plano", "extreme close-up on a detail"),
    ("insert", "Insert", "Inserto", "insert shot of an object"),
    ("over the shoulder", "Over the shoulder", "Sobre el hombro", "over-the-shoulder shot"),
    ("aerial", "Aerial", "Aéreo", "aerial view from high above"),
    ("point of view", "Point of view", "Subjetivo (POV)", "point-of-view shot, seen through the character's eyes"),
    ("two shot", "Two shot", "Plano a dos", "two shot, both characters framed together"),
    ("cowboy", "Cowboy", "Plano americano", "cowboy shot from mid-thigh up"),
])

LENSES = _opts([
    ("auto", "Auto", "Automático", ""),
    ("14mm", "14 mm ultra wide", "14 mm ultra angular", "shot on a 14mm ultra-wide lens, strong perspective, deep space, "
                                                       "slight edge distortion"),
    ("24mm", "24 mm wide", "24 mm angular", "shot on a 24mm wide lens, roomy perspective, deep focus"),
    ("35mm", "35 mm", "35 mm", "shot on a 35mm lens, natural perspective, environmental framing"),
    ("50mm", "50 mm normal", "50 mm normal", "shot on a 50mm lens, human-eye perspective"),
    ("85mm", "85 mm portrait", "85 mm retrato", "shot on an 85mm portrait lens, flattering compression, creamy "
                                               "shallow depth of field"),
    ("135mm", "135 mm telephoto", "135 mm teleobjetivo", "shot on a 135mm telephoto lens, strong compression, "
                                                        "background pulled close and soft"),
    ("macro", "Macro", "Macro", "macro lens, extreme detail, razor-thin focus"),
    ("fisheye", "Fisheye", "Ojo de pez", "fisheye lens, curved horizon, exaggerated perspective"),
    ("anamorphic", "Anamorphic", "Anamórfico", "anamorphic lens, oval bokeh, horizontal blue lens flares, "
                                                "widescreen feel"),
    ("tilt-shift", "Tilt-shift", "Tilt-shift", "tilt-shift lens, miniature effect, a thin band of focus"),
])

ANGLES = _opts([
    ("eye level", "Eye level", "A la altura de los ojos", ""),
    ("low", "Low angle (hero)", "Contrapicado (héroe)", "low angle looking up, the subject looms heroic"),
    ("high", "High angle", "Picado", "high angle looking down, the subject looks small"),
    ("top-down", "Top-down", "Cenital", "straight top-down overhead view"),
    ("worm", "Worm's eye", "Ras de suelo", "worm's-eye view from the ground"),
    ("dutch", "Dutch tilt", "Plano holandés", "dutch angle, the horizon tilted for unease"),
    ("profile", "Profile", "Perfil", "side profile view"),
    ("behind", "From behind", "Desde atrás", "seen from behind the subject"),
])

MOVES = _opts([
    ("static", "Static", "Fija", "The camera stays still."),
    ("slow push in", "Slow push in", "Acercamiento lento", "The camera slowly pushes in."),
    ("pull out", "Pull out", "Alejamiento", "The camera slowly pulls back."),
    ("pan left", "Pan left", "Paneo izquierda", "The camera pans left."),
    ("pan right", "Pan right", "Paneo derecha", "The camera pans right."),
    ("tilt up", "Tilt up", "Inclinación arriba", "The camera tilts up."),
    ("tilt down", "Tilt down", "Inclinación abajo", "The camera tilts down."),
    ("tracking", "Tracking", "Travelling lateral", "The camera tracks alongside the subject."),
    ("steadicam follow", "Steadicam follow", "Steadicam siguiendo", "A smooth steadicam follows the subject from "
                                                                     "behind."),
    ("handheld", "Handheld", "Cámara en mano", "Subtle handheld camera movement."),
    ("orbit", "Orbit", "Órbita", "The camera orbits slowly around the subject."),
    ("orbit 180", "Orbit 180°", "Órbita 180°", "The camera arcs 180 degrees around the subject, ending on the other "
                                               "side."),
    ("crane up", "Crane up", "Grúa arriba", "The camera cranes up."),
    ("crane down", "Crane down", "Grúa abajo", "The camera cranes down."),
    ("drone reveal", "Drone reveal", "Revelación con dron", "A drone rises and pulls back to reveal the whole place."),
    ("fpv dive", "FPV drone dive", "Picada FPV", "An FPV drone dives fast and low through the space, banking around "
                                                 "obstacles."),
    ("crash zoom", "Crash zoom", "Zoom de impacto", "A sudden fast crash zoom onto the subject."),
    ("dolly zoom", "Dolly zoom (vertigo)", "Dolly zoom (vértigo)", "Dolly zoom: the background stretches while the "
                                                                   "subject stays the same size."),
    ("whip pan", "Whip pan", "Barrido rápido", "A fast whip pan with motion blur to the next subject."),
    ("rack focus", "Rack focus", "Cambio de foco", "The focus racks from the foreground to the background."),
    ("snorricam", "Snorricam", "Snorricam", "The camera is fixed to the character's body: they stay centered while "
                                           "the world sways around them."),
    ("bullet time", "Bullet time", "Bullet time", "Time almost freezes while the camera sweeps around the frozen "
                                                  "moment."),
    ("barrel roll", "Barrel roll", "Giro de cámara", "The camera rolls a full turn around its axis."),
])

SPEEDS = _opts([
    ("normal", "Normal", "Normal", ""),
    ("slow motion", "Slow motion", "Cámara lenta", "In slow motion, every detail drawn out."),
    ("speed ramp", "Speed ramp", "Rampa de velocidad", "A speed ramp: real time, then dramatic slow motion at the peak "
                                                       "of the action, then real time again."),
    ("time-lapse", "Time-lapse", "Time-lapse", "Time-lapse: clouds, light and crowds rush by."),
    ("freeze", "Freeze frame", "Cuadro congelado", "The action freezes at its peak while particles hang in the air."),
])


# How a shot joins the one before it (the editor's cut). The picture of the shot before is used as a reference for
# all but "fresh"; only "continuous" reuses it as this shot's first frame.
CUTS = {
    "cut": {"en": "Cut", "es": "Corte", "icon": "✂", "about_en": "New angle, same moment",
            "about_es": "Otro ángulo, mismo momento"},
    "continuous": {"en": "Continuous", "es": "Continuo", "icon": "⟶", "about_en": "Starts where the last one ends",
                   "about_es": "Empieza donde acaba la anterior"},
    "match": {"en": "Match cut", "es": "Corte por forma", "icon": "◐", "about_en": "Same shape, new place or time",
              "about_es": "Misma forma, otro lugar o tiempo"},
    "smash": {"en": "Smash cut", "es": "Corte brusco", "icon": "⚡", "about_en": "Sudden, bold jump",
              "about_es": "Salto repentino y fuerte"},
    "whip": {"en": "Whip pan", "es": "Barrido", "icon": "↯", "about_en": "Fast blur into the next view",
             "about_es": "Barrido rápido con desenfoque"},
    "fresh": {"en": "Fresh start", "es": "Desde cero", "icon": "✦", "about_en": "Ignores the shot before",
              "about_es": "No usa la toma anterior"},
}

NEGATIVE = ("text, subtitles, captions, logos, watermark, film borders, letterbox bars, split screen, collage, "
            "deformed hands, extra fingers, distorted faces, face changing identity, morphing objects, a character "
            "turning into a different person, change of art style, illustration turning photorealistic, people "
            "disappearing")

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


# Variations inside each look (25 each). "prompt" replaces the look's style line; "en"/"es" are the button names.
# "subject" (optional) is what the preview picture shows when the person on a street would not fit the look.
# Styles are described by their visual traits, never by naming a studio, artist or film.
def _subs(rows: list[tuple]) -> list[dict]:
    out = []
    for r in rows:
        d = {"id": r[0], "en": r[1], "es": r[2], "prompt": r[3]}
        if len(r) > 4:
            d["subject"] = r[4]
        out.append(d)
    return out


SUBLOOKS = {
    "cinematic": _subs([
        ("epic", "Epic adventure", "Aventura épica", "epic cinematic film still, anamorphic widescreen, golden hour backlight, vast scale, atmospheric haze, rich warm color grade, fine film grain"),
        ("thriller", "Thriller", "Suspenso", "tense thriller film still, cool desaturated teal grade, hard side light, deep shadows, 35mm lens, subtle grain, unsettling stillness"),
        ("romance", "Romance", "Romance", "romantic drama film still, soft warm light, gentle bloom and halation, pastel tones, 85mm lens, creamy shallow depth of field"),
        ("scifi", "Neon sci-fi", "Ciencia ficción neón", "neon science fiction film still, night city, magenta and cyan neon light, wet reflective streets, light rain, anamorphic flares, high contrast"),
        ("western", "Western", "Western", "western film still, dusty sun-bleached frontier, warm sepia and ochre grade, harsh midday sun, wide lens, heat haze, grainy film"),
        ("horror", "Horror", "Terror", "horror film still, near darkness, sickly green desaturated grade, single harsh light source, deep black shadows, unsettling framing, grain"),
        ("war", "War drama", "Drama bélico", "war drama film still, bleach bypass look, desaturated steel colors, crushed blacks, handheld 35mm, smoke and dust, gritty texture"),
        ("period", "Period drama", "Drama de época", "period drama film still, candlelit interior, soft warm firelight, painterly composition, rich velvet colors, 18th century elegance"),
        ("musical", "Musical", "Musical", "classic musical film still, vibrant saturated technicolor palette, theatrical colored stage lighting, joyful symmetry, glossy and bright"),
        ("heist", "Heist", "Golpe perfecto", "stylish heist film still, sleek cool steel and blue palette, crisp contrast, precise symmetrical framing, glossy reflections"),
        ("indie", "Indie", "Independiente", "indie film still, natural window light, muted earthy colors, 16mm grain, intimate handheld framing, quiet and honest"),
        ("fantasy", "Fantasy", "Fantasía", "high fantasy film still, glowing magical light, mist and god rays, lush saturated greens and golds, sweeping scale, storybook wonder"),
        ("space", "Space opera", "Ópera espacial", "space opera film still, vast starfield and nebula colors, glowing control lights, cool blues with warm accents, epic cosmic scale"),
        ("wasteland", "Post-apocalyptic", "Postapocalíptico", "post-apocalyptic film still, orange dust storm haze, bleached sun, rusted metal, desaturated warm palette, harsh grit"),
        ("spy60", "1960s spy", "Espías de los 60", "1960s spy film still, retro technicolor, bold saturated colors, sharp tailored silhouettes, glamorous lighting, film grain"),
        ("road", "Road movie", "Película de carretera", "road movie film still, sun-bleached highway, faded warm colors, lens flare, open sky, nostalgic 35mm film look"),
        ("summer", "Coming of age", "Verano de juventud", "coming of age film still, warm summer afternoon light, soft nostalgic haze, faded pastel colors, gentle grain"),
        ("dystopia", "Dystopian", "Distópico", "dystopian film still, cold gray-green palette, brutalist concrete, overcast flat light, oppressive symmetry"),
        ("mystery", "Mystery", "Misterio", "mystery film still, low-key moody light, drifting fog, muted cold colors, pools of lamplight, suspenseful framing"),
        ("wuxia", "Martial arts epic", "Épico de artes marciales", "martial arts epic film still, bamboo forest, flowing silk, soft mist, rich jade and crimson colors, graceful wide composition"),
        ("disaster", "Disaster", "Catástrofe", "disaster film still, dramatic storm sky, enormous scale, debris in the air, desaturated blue-gray grade with orange fire glow"),
        ("arthouse", "Art house B&W", "Cine de autor B/N", "art house black and white film still, minimalist composition, soft natural light, silver grain, contemplative stillness"),
        ("technicolor", "1950s Technicolor", "Technicolor de los 50", "1950s three-strip technicolor film still, lush saturated primaries, glossy studio lighting, painted backdrop feel"),
        ("crime70", "70s crime", "Crimen de los 70", "1970s crime film still, gritty grainy film stock, warm brown and amber tones, sodium street light, zoom lens look"),
        ("dream", "Dreamlike", "Onírico", "dreamlike surreal film still, soft focus glow, impossible floating elements, pastel fog, slow and weightless mood"),
    ]),
    "anime": _subs([
        ("painted", "Hand-painted classic", "Clásico pintado a mano", "hand-drawn anime feature film frame, lush watercolor painted backgrounds, soft natural light, gentle warm colors, detailed nature, nostalgic calm mood"),
        ("action", "Modern action", "Acción moderna", "modern action anime frame, dynamic low camera angle, crisp line art, high contrast cel shading, glowing effects, saturated colors, speed and energy"),
        ("pastel", "Soft pastel", "Pastel suave", "soft pastel anime frame, delicate thin line art, light airy colors, sparkles and bloom, dreamy gentle lighting, romantic slice of life mood"),
        ("retro", "Retro 90s", "Retro de los 90", "1990s retro anime cel frame, hand-painted cels, slightly muted colors, film grain and soft VHS blur, bold shadows, vintage broadcast look"),
        ("cyber", "Cyberpunk", "Cyberpunk", "cyberpunk anime frame, dense neon megacity, holographic signs, rain, cyan and magenta glow, detailed tech, dark atmosphere"),
        ("mecha", "Giant robots", "Robots gigantes", "mecha anime frame, giant detailed robot silhouettes, dramatic sky, metallic shading, lens flares, heroic low angle", "a young pilot standing in front of a giant robot in a hangar"),
        ("magical", "Magical girl", "Chica mágica", "magical girl anime frame, sparkling transformation light, ribbons and stars, bright candy colors, glowing aura, cheerful energy"),
        ("samurai", "Historical samurai", "Samuráis históricos", "historical samurai anime frame, feudal village, ink-like shading, muted earthy colors, falling leaves, dramatic stillness"),
        ("sumie", "Ink wash", "Tinta sumi-e", "anime frame in ink wash style, black sumi ink brush strokes on rice paper, minimal color accents, elegant negative space"),
        ("lofi", "Lo-fi cozy", "Lo-fi acogedor", "cozy lo-fi anime frame, warm desk lamp light, rainy window, soft purple and orange tones, calm study mood"),
        ("vapor", "Vaporwave", "Vaporwave", "vaporwave anime frame, pink and teal gradients, retro grid, sunset glow, glitch accents, 80s nostalgia"),
        ("seinen", "Dark and mature", "Oscuro y adulto", "dark mature anime frame, realistic proportions, heavy shadows, desaturated colors, detailed gritty backgrounds, serious tone"),
        ("comedy", "Comedy", "Comedia", "comedy anime frame, exaggerated expressions, bright flat colors, bold outlines, playful simple backgrounds"),
        ("school", "School life", "Vida escolar", "school life anime frame, sunny classroom, cherry blossoms outside, clean bright colors, soft afternoon light", "a student by a classroom window with cherry blossoms outside"),
        ("steam", "Steampunk", "Steampunk", "steampunk anime frame, brass gears and airships, warm copper and sepia tones, intricate machinery, adventurous sky"),
        ("cosmic", "Space anime", "Anime espacial", "space anime frame, starry nebula sky, sleek spaceships, glowing cockpit lights, deep blue and violet palette"),
        ("manga", "Black and white manga", "Manga en blanco y negro", "black and white manga panel style, screentone shading, bold ink lines, speed lines, dramatic contrast"),
        ("ukiyo", "Woodblock print", "Grabado en madera", "anime frame inspired by traditional japanese woodblock prints, flat colors, bold outlines, stylized waves and clouds, paper texture"),
        ("neonnight", "Neon city night", "Noche de neón", "anime frame of a city at night, glowing shop signs, wet streets reflecting neon, warm and cool light mix, cinematic"),
        ("rural", "Countryside summer", "Verano en el campo", "anime frame of a countryside summer, tall cumulus clouds, rice fields, bright blue sky, cicada heat, vivid greens"),
        ("winter", "Snowy winter", "Invierno nevado", "winter anime frame, falling snow, soft blue shadows, warm window lights, breath in the cold air, quiet beauty"),
        ("underwater", "Underwater fantasy", "Fantasía submarina", "underwater fantasy anime frame, light rays through water, floating bubbles, glowing fish, turquoise and teal palette"),
        ("stars", "Starry sky", "Cielo estrellado", "anime frame under a vast starry night sky, milky way, shooting stars, deep blue gradients, emotional wonder"),
        ("chibi", "Cute chibi", "Chibi tierno", "cute chibi anime style, big heads and small bodies, round shapes, soft pastel colors, simple shading, adorable"),
        ("horror", "Horror anime", "Anime de terror", "horror anime frame, unsettling shadows, desaturated colors with red accents, distorted perspective, eerie silence"),
    ]),
    "pixar": _subs([
        ("family", "Family feature", "Película familiar", "3D animated family feature film frame, stylized characters with big expressive eyes, soft global illumination, rich saturated colors, subsurface skin, warm friendly mood"),
        ("clay", "Stop-motion clay", "Plastilina stop-motion", "stop-motion claymation frame, handmade clay characters with visible fingerprints, miniature practical sets, soft studio lighting, tactile felt and wood textures"),
        ("toy", "Toy and vinyl", "Juguete y vinilo", "3D render of a stylized vinyl toy world, glossy plastic materials, rounded simple shapes, bright candy colors, soft studio light, miniature tilt-shift look"),
        ("painterly", "Painterly 3D", "3D pictórico", "painterly stylized 3D animation frame, visible brushstroke textures, illustrated lighting, graphic shapes, rich storybook colors"),
        ("lowpoly", "Low poly", "Low poly", "low poly 3D render, faceted geometric shapes, flat shaded triangles, clean pastel gradients, soft ambient light"),
        ("voxel", "Voxel blocks", "Bloques vóxel", "voxel art 3D render, everything built from small cubes, bright colors, isometric feel, soft shadows"),
        ("toon", "Cel-shaded 3D", "3D estilo cómic", "cel-shaded 3D animation frame, flat toon shading, bold ink outlines, comic book colors, graphic shadows"),
        ("paper", "Paper craft", "Papel recortado", "paper craft 3D scene, layered cut paper, visible paper fibers, soft shadows between layers, handmade diorama"),
        ("felt", "Felt and wool", "Fieltro y lana", "stop-motion frame made of felt and knitted wool, fuzzy textures, soft warm lighting, cozy handmade miniature set"),
        ("puppet", "Puppet animation", "Marionetas", "puppet stop-motion frame, carved wooden puppets with fabric clothes, handcrafted miniature set, moody theatrical light"),
        ("hyper", "Hyper-real CGI", "CGI hiperrealista", "hyper-realistic CGI render, photoreal materials, ray-traced reflections, cinematic lighting, extreme detail"),
        ("cartoon", "Classic cartoon 3D", "Caricatura 3D", "bouncy cartoon 3D style, squash and stretch shapes, oversized features, bright primary colors, playful lighting"),
        ("ps1", "Retro 90s game", "Videojuego retro", "retro 1990s video game 3D render, low resolution textures, jagged polygons, fog in the distance, nostalgic console look"),
        ("diorama", "Isometric diorama", "Diorama isométrico", "isometric 3D diorama, a tiny cut-out world on a floating block, soft studio lighting, clean pastel colors"),
        ("glass", "Glass and crystal", "Vidrio y cristal", "3D render of a world made of glass and crystal, refractions, caustic light patterns, iridescent highlights, clean dark background"),
        ("plush", "Plush toys", "Peluches", "3D render of soft plush toy characters, fuzzy fabric, visible stitching, cozy pastel nursery lighting"),
        ("bricks", "Toy bricks", "Bloques de juguete", "3D render of a world built from plastic toy building bricks, glossy studs, bright primary colors, miniature photography look"),
        ("origami", "Origami", "Origami", "3D render of an origami world, folded paper characters and scenery, crisp creases, soft daylight, pastel paper colors"),
        ("cardboard", "Cardboard", "Cartón", "3D stop-motion world made of cardboard and tape, corrugated textures, handmade feel, warm desk lamp lighting"),
        ("wood", "Wooden toys", "Juguetes de madera", "3D render of carved wooden toys, painted wood grain, rounded shapes, warm natural light, nostalgic"),
        ("chrome", "Chrome future", "Futuro cromado", "sleek futuristic 3D render, polished chrome and white surfaces, soft reflections, cool blue accents, minimal"),
        ("tiny", "Miniature world", "Mundo en miniatura", "miniature world 3D render, tilt-shift shallow focus, tiny detailed buildings and people, bright sunny colors"),
        ("spooky", "Spooky 3D", "3D tenebroso", "spooky stylized 3D animation frame, crooked shapes, purple and green moonlight, playful gothic mood"),
        ("holiday", "Holiday magic", "Magia navideña", "festive 3D animation frame, snow, warm string lights, red and gold decorations, cozy magical mood"),
        ("ocean", "Under the sea 3D", "Fondo del mar 3D", "colorful underwater 3D animation frame, coral reef, light rays, bubbles, vivid turquoise and coral colors"),
    ]),
    "documentary": _subs([
        ("verite", "Handheld vérité", "Cámara en mano", "observational documentary frame, handheld 24mm lens, available light, true to life colors, candid unposed moment, slight grain"),
        ("nature", "Nature and wildlife", "Naturaleza", "nature documentary frame, long telephoto lens, soft natural light, crisp detail, rich greens and earth tones, calm majestic mood", "a red fox standing in a misty meadow at sunrise"),
        ("archival", "Archival 16mm", "Archivo en 16mm", "archival 16mm film documentary frame, faded warm colors, heavy grain, gate weave, soft focus edges, 1970s home movie feeling"),
        ("interview", "Clean interview", "Entrevista limpia", "documentary interview frame, soft key light from one side, clean softly blurred background, 50mm lens, natural skin tones, calm and honest", "a middle-aged woman sitting in a warm workshop, speaking to someone just off camera"),
        ("aerial", "Aerial drone", "Aérea con dron", "aerial drone documentary shot, top-down view, sweeping landscape patterns, crisp morning light, natural colors", "a winding river through autumn forest seen from above"),
        ("travel", "Travel", "Viajes", "travel documentary frame, vivid local colors, golden hour, bustling street life, wide 24mm lens, sense of discovery"),
        ("street", "Street photography", "Fotografía callejera", "street photography documentary frame, candid moment, strong light and shadow, 35mm lens, natural colors, urban texture"),
        ("food", "Food culture", "Cultura gastronómica", "food documentary frame, close shot of cooking hands, steam, warm kitchen light, rich textures", "a cook's hands making fresh tortillas on a hot griddle"),
        ("sports", "Sports", "Deportes", "sports documentary frame, telephoto action freeze, sweat and motion, stadium lights, high contrast, intense energy", "a runner sprinting on a track at night under stadium lights"),
        ("concert", "Live music", "Música en vivo", "concert documentary frame, stage lights and haze, colored spotlights, crowd silhouettes, energetic grain", "a guitarist playing on a hazy stage under colored spotlights"),
        ("reenact", "Historical reenactment", "Recreación histórica", "historical reenactment documentary frame, period costumes, soft window light, muted earthy colors, painterly composition"),
        ("truecrime", "True crime", "Crimen real", "true crime documentary frame, moody low light, cold blue tones, evidence-board details, slow ominous stillness"),
        ("science", "Science lab", "Laboratorio", "science documentary frame, clean lab light, glassware and screens, cool white and blue tones, precise detail", "a scientist looking at a glowing sample in a laboratory"),
        ("spacearch", "Space archive", "Archivo espacial", "space program archive footage look, grainy 1960s film, rockets and control rooms, faded colors, historic feel", "a rocket on a launch pad at dawn"),
        ("underwater", "Underwater", "Submarino", "underwater documentary frame, clear blue water, sun rays from the surface, natural marine colors, calm", "a sea turtle swimming over a coral reef"),
        ("infrared", "Night infrared", "Infrarrojo nocturno", "night wildlife documentary frame, infrared camera look, monochrome green-gray, glowing eyes, grainy darkness", "a deer in a dark forest seen through a night camera"),
        ("photojournal", "B&W photojournalism", "Fotoperiodismo B/N", "black and white photojournalism frame, high grain, decisive moment, strong composition, raw emotion"),
        ("timelapse", "City time-lapse", "Ciudad en time-lapse", "city time-lapse documentary frame, light trails from traffic, blue hour sky, sharp architecture, long exposure", "a busy city intersection at blue hour with light trails"),
        ("macro", "Macro world", "Mundo macro", "macro documentary frame, extreme close-up, tiny details, soft natural light, shallow focus, vivid natural colors", "a dewdrop on a leaf with a tiny beetle"),
        ("super8", "Super 8 home video", "Video casero Super 8", "super 8 home movie frame, warm faded colors, heavy grain, light leaks, soft focus, family memory feeling"),
        ("news", "TV news", "Noticiero", "tv news documentary frame, bright flat broadcast lighting, clean video look, wide angle, real location"),
        ("urbex", "Urban exploration", "Exploración urbana", "urban exploration documentary frame, abandoned building, dust in light beams, decay textures, cool muted colors", "an abandoned theater with light coming through a broken roof"),
        ("portrait", "Portrait series", "Serie de retratos", "documentary portrait frame, subject looking at the camera, soft daylight, simple background, honest and dignified"),
        ("slow", "Slow landscape", "Paisaje lento", "contemplative landscape documentary frame, wide static shot, soft overcast light, muted natural colors, quiet vastness", "a lonely house on a vast plain under a cloudy sky"),
        ("workers", "People at work", "Gente trabajando", "documentary frame of people at work, sparks and tools, warm practical light, gritty textures, respectful realism", "a blacksmith hammering glowing metal in a dark workshop"),
    ]),
    "noir": _subs([
        ("classic", "Classic 1940s", "Clásico de los 40", "classic 1940s black and white film noir frame, hard key light, deep shadows, venetian blind light patterns, cigarette smoke, high contrast"),
        ("neo", "Neo-noir color", "Neo-noir a color", "neo-noir film frame, saturated red and blue neon light in darkness, rain-slicked streets, hard shadows, moody night, cinematic contrast"),
        ("rain", "Rainy detective", "Detective bajo la lluvia", "black and white noir frame, heavy rain under a lone street lamp, wet cobblestones, long shadows, silhouettes, fog, mystery"),
        ("ink", "Graphic novel ink", "Novela gráfica", "graphic novel noir frame, stark black ink and white with one red accent color, bold flat shadows, high contrast comic illustration"),
        ("tech", "Future noir", "Noir futurista", "future noir frame, smoky dark city, giant glowing billboards, hard shafts of light, amber and teal haze, rain"),
        ("desert", "Desert noir", "Noir del desierto", "desert noir frame, scorching sun, long hard shadows, sun-bleached motel, washed-out warm colors, menace in broad daylight"),
        ("tropical", "Tropical noir", "Noir tropical", "tropical noir frame, humid night, ceiling fans, palm shadows, sweaty green and amber light, decadent mood"),
        ("paris", "Paris 1950s", "París de los 50", "1950s Paris noir frame, black and white, foggy cobblestone streets, café lights, trench coats, poetic gloom"),
        ("tokyo", "Tokyo night", "Noche en Tokio", "neon Tokyo noir frame, narrow alley, glowing paper lanterns and signs, rain, red and cyan reflections"),
        ("gothic", "Gothic", "Gótico", "gothic noir frame, cathedral shadows, candlelight, moonlit stone, deep blacks with cold silver highlights"),
        ("glamour", "Glamour portrait", "Retrato glamour", "noir glamour portrait frame, soft butterfly key light, smoky background, satin and pearls, silver black and white"),
        ("boxing", "Boxing gym", "Gimnasio de box", "boxing noir frame, sweaty gym, single overhead lamp, haze, hard shadows, black and white grit", "a boxer resting on the ropes in a dark gym"),
        ("jazz", "Jazz club", "Club de jazz", "jazz club noir frame, smoky stage, single spotlight, brass instruments glinting, deep amber and black"),
        ("flash", "Crime scene flash", "Flash de escena del crimen", "1940s press flash photo noir frame, harsh on-camera flash, black background, stark contrast, tabloid grit"),
        ("silhouette", "Silhouettes", "Siluetas", "noir frame of strong silhouettes against a bright doorway, fog, long dramatic shadows, minimal and graphic"),
        ("express", "Expressionist", "Expresionista", "expressionist noir frame, tilted angles, painted angular shadows, distorted architecture, stark black and white"),
        ("pulp", "Pulp cover", "Portada pulp", "pulp novel cover painting style, lurid saturated colors, dramatic pose, dark city backdrop, retro illustration"),
        ("bar", "Smoky bar", "Bar con humo", "noir frame of a smoky bar, low hanging lamps, glasses gleaming, layers of smoke, warm amber in darkness"),
        ("gold", "Black and gold", "Negro y dorado", "noir frame in black and gold, deep shadows, warm golden rim light, luxurious and dangerous"),
        ("hongkong", "Hong Kong neon", "Neón de Hong Kong", "Hong Kong neon noir frame, crowded signs, step-printed motion blur, saturated green and red, humid night"),
        ("sunset", "Sunset noir", "Noir al atardecer", "sunset noir frame, low orange sun, venetian blind stripes of orange light, long shadows, smoky gold haze"),
        ("snow", "Snow noir", "Noir en la nieve", "snow noir frame, white snowfield, dark figures, cold blue shadows, quiet menace, stark contrast"),
        ("subway", "Subway", "Metro", "subway noir frame, fluorescent flicker, tiled tunnel, green-tinted light, rushing train blur, tension"),
        ("hotel", "Hotel corridor", "Pasillo de hotel", "hotel corridor noir frame, endless patterned carpet, wall sconces, deep perspective, ominous symmetry"),
        ("conspiracy", "70s conspiracy", "Conspiración de los 70", "1970s conspiracy thriller frame, telephoto surveillance look, muted brown and green, grain, paranoid framing"),
    ]),
    "commercial": _subs([
        ("luxury", "Luxury product", "Producto de lujo", "luxury product commercial, dark glossy background, elegant rim lighting, reflections, deep blacks with gold highlights, macro detail", "an elegant wristwatch on a black stone surface"),
        ("lifestyle", "Bright lifestyle", "Estilo de vida", "bright lifestyle commercial, natural daylight, airy and warm, real happy moments, soft highlights, clean fresh colors"),
        ("tech", "Clean tech", "Tecnología limpia", "minimal tech commercial, clean white seamless background, precise soft shadows, cool blue accents, crisp sharp detail, modern and simple", "a pair of white wireless earbuds and their open case"),
        ("food", "Food", "Comida", "food commercial, close macro shot, warm side light, visible steam, rich appetizing colors, shallow depth of field, rustic wooden table", "a steaming cup of coffee and a fresh croissant"),
        ("fashion", "Fashion editorial", "Editorial de moda", "fashion editorial commercial, bold studio light, strong pose, saturated backdrop, crisp fabric detail, magazine look"),
        ("beauty", "Beauty", "Belleza", "beauty commercial, flawless soft light, dewy skin, clean pastel background, close-up, luminous and fresh", "a close-up of a face with glowing skin and a skincare bottle"),
        ("auto", "Automotive", "Automotriz", "automotive commercial, sleek car on wet asphalt, dramatic light streaks, reflections, dusk sky, dynamic angle", "a sleek sports car on a wet road at dusk"),
        ("sport", "Sports energy", "Energía deportiva", "sports commercial, high energy, dramatic rim light, sweat drops frozen mid-air, bold contrast, motion", "an athlete jumping with sweat drops frozen in the air"),
        ("tourism", "Tourism", "Turismo", "tourism commercial, breathtaking destination, golden sunlight, turquoise water, inviting and bright, wide lens", "a person on a cliff above a turquoise beach"),
        ("interior", "Real estate interior", "Interiores", "real estate commercial, bright airy interior, wide lens, natural window light, clean lines, inviting warmth", "a bright modern living room with big windows"),
        ("kids", "Kids and toys", "Niños y juguetes", "toy commercial, bright primary colors, playful low angle, joyful energy, soft clean studio light", "colorful toy blocks and a toy rocket on a playroom floor"),
        ("health", "Health and care", "Salud", "healthcare commercial, clean clinical white and soft blue, gentle daylight, calm reassuring mood"),
        ("corporate", "Corporate", "Corporativo", "corporate commercial, modern glass office, cool daylight, confident people, clean blue and gray palette"),
        ("perfume", "Perfume", "Perfume", "perfume commercial, glass bottle with liquid glints, flowing silk, soft gradient background, dreamy glow", "a glass perfume bottle with flowing silk behind it"),
        ("drink", "Drink splash", "Bebida con salpicadura", "beverage commercial, frozen splash, ice cubes and condensation, backlit liquid glowing, vivid colors", "a cold soda can with a frozen splash and ice"),
        ("jewelry", "Jewelry", "Joyería", "jewelry commercial, sparkling diamonds, black velvet, pinpoint highlights, macro detail, elegant", "a diamond ring on black velvet"),
        ("outdoor", "Outdoor gear", "Equipo de aventura", "outdoor gear commercial, rugged mountain landscape, dramatic weather, durable textures, adventurous spirit", "a hiker with a backpack on a mountain ridge"),
        ("cafe", "Coffee shop", "Cafetería", "coffee shop commercial, warm cozy interior, latte art, soft window light, wood and ceramic textures", "a latte with heart latte art on a wooden counter"),
        ("fastfood", "Bold fast food", "Comida rápida", "fast food commercial, bold saturated colors, juicy close-up, glossy highlights, high energy", "a juicy burger with melting cheese"),
        ("eco", "Natural and eco", "Natural y ecológico", "eco friendly commercial, soft green tones, natural materials, sunlight through leaves, calm and pure", "a bamboo toothbrush and leaves on a stone"),
        ("gaming", "Gaming setup", "Gaming", "gaming commercial, RGB lights glowing in a dark room, purple and cyan, sleek gear, energetic", "a gaming keyboard and headset glowing with RGB light"),
        ("xmas", "Holiday season", "Temporada navideña", "holiday commercial, warm string lights, gift boxes, red and gold, cozy fireplace glow, festive", "wrapped gifts under a lit tree"),
        ("ecommerce", "Pastel e-commerce", "Tienda pastel", "minimal e-commerce product shot, pastel seamless background, soft shadows, simple geometric props", "a pastel sneaker on a geometric pedestal"),
        ("retro80", "Retro 80s ad", "Anuncio de los 80", "1980s commercial look, bold neon gradients, soft glow, VHS grain, retro typography-free frame, chrome accents"),
        ("pets", "Pets", "Mascotas", "pet commercial, happy dog in bright home, soft daylight, warm friendly colors, playful mood", "a happy golden dog with a toy in a bright living room"),
    ]),
}
PREVIEW_SUBJECT = "a young woman with a red scarf standing on a city street at dusk, a lit café behind her"


def sublook(look: str, sub: str | None) -> dict | None:
    return next((s for s in SUBLOOKS.get(look, []) if s["id"] == sub), None)


def catalog() -> dict:
    return {"image": IMAGE_MODELS, "video": VIDEO_MODELS, "lipsync": LIPSYNC_MODELS, "templates": TEMPLATES,
            "looks": LOOKS, "sublooks": SUBLOOKS, "cuts": CUTS, "sizes": SIZES, "lenses": LENSES,
            "angles": ANGLES, "moves": MOVES, "speeds": SPEEDS, "aspects": ASPECTS, "languages": LANGUAGES}


def default_model(kind: str, stage: str, blocked: list[str] | None = None) -> str:
    """The first ElevenLabs model for that stage that the account can use (ChatGPT is chosen in the API)."""
    table = IMAGE_MODELS if kind == "image" else VIDEO_MODELS
    return next(k for k, v in table.items() if v["stage"] == stage and v.get("provider") != "chatgpt"
                and v.get("family") not in (blocked or []))


def usable_video(model: str | None, stage: str, blocked: list[str]) -> str:
    """The model to use: the one asked for, unless the account cannot use its family."""
    m = VIDEO_MODELS.get(model or "")
    if m and m.get("family") not in blocked:
        return model
    return default_model("video", (m or {}).get("stage") or stage, blocked)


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
    if seed is not None and not m.get("no_seed"):  # some models refuse a seed
        body["seed"] = int(seed)
    return body, notes
