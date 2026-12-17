# Eleven Creator

Make a short film, an ad spot, a music video or an explainer with ElevenLabs, step by step, on your own PC.
Claude writes the script and every prompt; ElevenLabs makes the pictures, the motion, the voices, the sound
effects and the music; you approve or reject each take; the app assembles the film and can send it to
DaVinci Resolve.

The interface is in English and Spanish.

## Steps

1. **Idea & look** — the story in your words, length, shape (wide, vertical, square), dialogue language and a
   look preset. Add style reference pictures and Claude writes a style line from them.
2. **Script** — Claude writes the scenes and shots: framing, camera move, action, dialogue, sound and music.
3. **Cast & places** — a card for every character, place and prop, with a locked reference sheet and a voice.
4. **Storyboard** — cheap still frames for every shot. Approve, reject, or ask Claude to fix a take.
5. **Animate** — a fast draft of each approved frame first, the final render only for approved drafts.
6. **Voices & sound** — dialogue, sound effects and music, each with takes to approve.
7. **Edit** — the approved takes in order: reorder, trim, swap, play the whole film.
8. **Export** — an MP4 at −14 LUFS, or a DaVinci Resolve timeline with each kind of sound on its own track.
9. **Check** — loudness, black and frozen frames on the exported film.

## Install

Needs Python 3.10+, Node.js 20+ and FFmpeg (the app has an Install FFmpeg button). Run `install.bat`, then open
`Eleven Creator.bat`.

- **ElevenLabs:** set the `ELEVENLABS_API_KEY` environment variable, or paste a key in the setup panel. The key
  stays in Python and in the gitignored `config.local.json`; the window never sees it.
- **Claude:** your Claude subscription through Claude Code (Install and Sign in buttons in the app), or the
  Claude API (`ant auth login`, `ANTHROPIC_API_KEY`, or a key pasted in the app).
- **ChatGPT (optional, for pictures):** your ChatGPT subscription through OpenAI's Codex CLI signed in with
  ChatGPT (Install Codex and Sign in with ChatGPT buttons in the app). When it is signed in, every picture
  (reference sheets and storyboard frames) is made there and costs no ElevenLabs credits; the setup panel has a
  switch to use ElevenLabs picture models instead. Codex signed in with an API key is not used. One picture
  takes about 30-60 s; three run at a time.

Every text box has an **✨ Optimize** button: Claude keeps what you wrote and adds what that kind of text is
missing (a picture prompt gets framing, light and lens; a line of dialogue gets a delivery tag; a character
gets the details that keep the same look in every shot). Undo puts your text back.

## Credits

ElevenLabs has no price list in its API, so the app reads your used credits before and after a generation that
runs alone and learns what each model and setting costs. The side bar shows your credits left and what this
film has spent; every Generate button shows the cost once it is known. Failed generations are not charged.

## Files

Each film is a folder under `projects/` with a `project.json` (idea, script, cast, every take, the edit) and the
files ElevenLabs made. No database.

## Tests

`.venv\Scripts\python -m pytest` runs against a fake ElevenLabs: no network, no credits.
