# Secret of Evangelion PS2 translation - project guide

English fan translation of the Japanese PS2 game *Secret of Evangelion* (シークレット・オブ・エヴァンゲリオン, CyberFront
2006, SLPM-66569, a DVD): a mystery adventure set during the TV series (a murder/sabotage investigation inside
NERV), with many story movies. Translation only, not a port: it stays a PS2 game, released as an xdelta patch.
Done the same way as the finished PS2 projects in `D:\Claude` (Gunbuster PS2, Harlock, Gatchaman, Yamato PS2)
and `..\..\Oh My Goddess PS2` (newest rules and PS2 tools). Do NOT modify those projects; copy what we need.
**Same container family (CRI CVM/ROFS, .PF font, SFD movies, AFS voice) as `..\Shin Seiki Evangelion - Ayanami
Ikusei Keikaku with Asuka Hokan Keikaku`**: if that project is done first, copy its CVM/PF/SFD tools.

## The user
- Not a programmer. Plain English, explain any jargon. Short reports; say clearly what you need from them.
- Decisions: the options, what each means for the game, and a recommendation with reasons.
- When they must do something: one step at a time, wait for them to confirm.
- Never claim something works without proof (screenshots, test runs, memory checks); say what is a guess.
- Ask before anything that can't be undone (deleting, pushing to GitHub, publishing), and before downloading or
  installing new programs. Exception: once a new test disc is confirmed good, the older one it replaces may go.

## Ground rules
- Never modify, move or rename the original disc image. Work on copies; one test disc, rebuilt in place: test_j.iso.
- Only translation-related changes. Must work on a real PS2 (burned disc and usual loaders): no emulator-only
  tricks; respect PS2 memory, timing and disc-reading limits.
- PCSX2 automation stays invisible: hidden desktop "eva_secret_capture", screenshots of the emulator window only, never take
  focus. Use only a private copy in captures\pcsx2 (PINE port 28146; set it up like ..\..\Oh My Goddess PS2,
  tools/ps2/pcsx2_setup.py). Never touch D:\pcsx2-v2.0.2-windows-x64-Qt, the user's PCSX2 settings in Documents,
  or other projects' PCSX2 copies.
- Names: Evangelion names as in the English releases of the TV series (Shinji Ikari, Asuka Langley Soryu,
  Rei Ayanami, Misato Katsuragi, Ritsuko Akagi, Gendo Ikari, Kozo Fuyutsuki, Ryoji Kaji, Maya Ibuki, Makoto
  Hyuga, Shigeru Aoba, Toji Suzuhara, Kensuke Aida, Hikari Horaki, Kaworu Nagisa, Pen Pen; NERV, SEELE, Angel,
  AT Field, Entry Plug, LCL, Unit-01 ...). Wording: the ADV Films English release (dub and subtitles, 1996-2004) - user's decision
  2026-12-20 (not Netflix). Shared notes: ..\..\EVANGELION_OVERVIEW.md. One name per thing everywhere, in docs/GLOSSARY.md; ask the user before settling an unclear one.
- Subtitle all voiced speech that has no on-screen text (movies, voices), not songs; no theme-song title card.
  Don't move subtitles; black box behind ours if they overlap the game's text. Staff credits burned into movies:
  English on a black box. Subtitles inside the TV-safe area.
- "Translation by shadwolf-labs" on the title screen (keep the logo art). Reviews: at most two scenes per viewing,
  a group's pending fixes reviewed together, jumps/states per scene, cutscenes first, feedback in REVIEW_LOG.md.
- Spoken audio (user, 2026-12-20): whenever what is said is in any doubt, run several Whisper models on it, one
  after another, including anime-trained ones (litagin/anime-whisper), and take the consensus. Never run more
  than ONE Whisper model for this project at a time. Other Evangelion (or other) projects may each be running
  one too: before starting a model, count the Whisper jobs already running on the PC (e.g. PowerShell
  `Get-CimInstance Win32_Process | ? CommandLine -match 'whisper'`); if 2 or more are running, wait until one
  ends. Never more than 2 at once on the PC - more slows the whole machine to a crawl.
- Git: NOT used until the translation is finished; then init, commit and push as shadwolf-labs,
  344594856+shadwolf-labs@users.noreply.github.com. Never commit game data or anything extracted.
- C: is nearly full: keep big temporary files off it (or delete our own when done).
- Whole script in script/SecretEva_script.xlsx (Japanese, English, where used) - not in git (game text).
- Release: xdelta patch against the Redump image (SLPM-66569), public repo https://github.com/shadwolf-labs/evasecretof-ps2-en (user, 2026-12-22), README with title-screen screenshots, v1.0 - only when the user says the game is done.
- Release README (user, 2026-12-20): never state that the game wasn't played to the end, or that anything
  wasn't reviewed, tested or seen. Say nothing about how much was played or reviewed.

## Every task
- At the end of every task, update docs/progress.md (finished, learned, didn't work, next step) without being asked.
- Working unattended: don't stop to ask. Take the option most consistent with docs/PLAN.md and the user's
  decisions (earlier projects' carry over unless they say otherwise), log it in docs/DECISIONS.md with how to
  reverse it, note anything only the user can decide in docs/progress.md, and move on.

## Folder layout (create it like ..\..\Oh My Goddess PS2)
- `NOTES.md` technical findings (formats, addresses). Read first. `docs/PLAN.md` milestones + open decisions;
  `docs/progress.md`; `docs/DECISIONS.md`; `docs/GLOSSARY.md`; `docs/translation_brief.md`; `REVIEW_LOG.md`.
- `tools/` our tools (Python 3). `tools/ps2/` game-independent PS2 tools (copy from ..\..\Oh My Goddess PS2\tools\ps2:
  disc_extract, isopatch, ps2elf, pine, pcsx2_ctl, pss ...), `tools/capture/` hidden desktop, `tools/re/` Ghidra
  scripts (Ghidra + JDK from D:\claude\Headhunter\headhunter-enhanced\devtools, read-only). `tools/survey/` = the
  quick scripts used for the first survey (2026-12-20), kept so nothing has to be re-analysed (see NOTES.md).
- Not in git: `work/` (disc files, unpacked archives, builds), `captures/` (PCSX2 copy, screenshots, states),
  `out/` (Ghidra), test discs.
- Python: `python -X utf8 -I tools/X.py`; tools that need Pillow or numpy run without `-I`.
