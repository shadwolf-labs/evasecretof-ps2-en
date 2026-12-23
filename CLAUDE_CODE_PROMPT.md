# Secret of Evangelion (PS2) English fan translation - starting brief

I want an English fan translation of **Secret of Evangelion (Japan)** (PS2, SLPM-66569). Read CLAUDE.md and
NOTES.md first - the first survey is done (2026-12-20); verify it rather than repeat it.

## Where things are
- `Secret of Evangelion (Japan).iso` in this folder (1,835,171,840 bytes, DVD). Read-only.

## How I want it done (same as my earlier PS2 translations: Gunbuster, Oh My Goddess, Yamato PS2, Harlock)
- Translate all text: dialogue, choices, menus, system/memory-card messages, and graphics with Japanese text.
- Subtitle all voiced speech that has no on-screen text (movies, voices), not songs; no theme-song title card.
  Don't move subtitles; black box behind ours if they overlap the game's text. Staff credits in movies: English
  on a black box.
- Spoken lines in doubt: several Whisper models incl. anime-trained ones, consensus; limits in CLAUDE.md.
- "Translation by shadwolf-labs" on the title screen. Must work on a real PS2.
- Reviews: at most two scenes per viewing, jumps/states per scene, cutscenes first; feedback in REVIEW_LOG.md.
- Release when I say it's done: xdelta patch against the Redump image, README with title-screen screenshots, v1.0.

## First steps
1. Check the disc against Redump; read the earlier PS2 projects' docs/tools (and the Ayanami project's CVM tools
   if they exist) and say what carries over.
2. DATA.BIN (CVM) unpack/rebuild; crack the G2 script format (SOE.G2 "G2CD0460", encoded/compressed); dump all
   text with counts.
3. List the 61 SFD movies with speech and estimate the subtitle work (Whisper, one model at a time).
4. First English line on screen; propose milestones before translating at scale.
