"""Makes the preview picture of every look and sub-look (ui/public/looks/*.jpg) with the ChatGPT subscription
(app/chatgpt.py). Run once, or again with --force after changing a look's prompt:

    .venv\\Scripts\\python tools\\make_look_previews.py [--force]

Every preview shows the same subject, so the looks can be compared; a few sub-looks use their own subject."""

from __future__ import annotations

import os
import sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PIL import Image  # noqa: E402

from app import chatgpt, models  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ui", "public", "looks")


def jobs() -> list[tuple[str, str, str]]:
    out = []
    for look, prompt in models.LOOKS.items():
        out.append((look, prompt, models.PREVIEW_SUBJECT))
        for s in models.SUBLOOKS.get(look, []):
            out.append((f"{look}-{s['id']}", s["prompt"], s.get("subject", models.PREVIEW_SUBJECT)))
    return out


def make(name: str, style: str, subject: str, force: bool) -> str:
    dest = os.path.join(OUT, name + ".jpg")
    if os.path.exists(dest) and not force:
        return f"skip {name}"
    tmp = os.path.join(OUT, name + ".tmp.png")
    chatgpt.generate(f"{subject}. Style: {style}.", "16:9", [], tmp)
    with Image.open(tmp) as im:
        im = im.convert("RGB")
        im.thumbnail((640, 360))
        im.save(dest, "JPEG", quality=84)
    os.remove(tmp)
    return f"made {name}"


if __name__ == "__main__":
    if not chatgpt.status(True).get("ok"):
        sys.exit("Sign in to ChatGPT in Codex first (codex login).")
    os.makedirs(OUT, exist_ok=True)
    force = "--force" in sys.argv
    with ThreadPoolExecutor(chatgpt.PARALLEL) as pool:
        futs = [pool.submit(make, n, st, su, force) for n, st, su in jobs()]
        for f in futs:
            try:
                print(f.result(), flush=True)
            except Exception as e:  # noqa: BLE001
                print("FAILED", e, flush=True)
