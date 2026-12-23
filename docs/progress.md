# Progress

## 2026-12-22 - cleanup after v1.2 (user: "clean up unneeded files but leave the patched version")
- Deleted: captures c1-c7 and f1-f9 (test screenshots), work/build, work/data, work/disc (rebuilt by
  tools/extract.py + tools/build.py), the v1.0 and v1.1 patches (still on GitHub), __pycache__, temp files.
- Kept: original iso, test_j.iso (= v1.2 disc), work/release (v1.2 patch + README.txt), script, captures/pcsx2
  (sound ON, controller set up, both memory cards formatted with the user's save).

## 2026-12-22 - memory cards formatted; Japanese save messages found
- Both memory cards of captures/pcsx2 formatted by the game itself (hidden run: Save -> Yes -> "Format?" Yes;
  card 2 via a temporary slot swap in PCSX2.ini, restored). Card 1 may hold a chapter-1 save in slot 00.
- The half-second flash at boot was most likely PCSX2's "Controller SDL-0 connected" message: this PCSX2
  uses OsdMessagesPos (OsdShowMessages is ignored) -> set OsdMessagesPos = 0; not seen in later captures.
- Found: the save / load / memory card messages are Japanese, inside the program (31 strings). English written
  (script/elf_strings.json, all fit), elfpatch.strings applies them. Seen in game: Save?, Overwrite this save
  data?, Saving... (captures/f6).
- Save-slot titles ("第壱話　黒い帰還") were Japanese too: 36 strings in SOE.G2M (NOTES.md was wrong that it
  holds only variable names). tools/g2mtext.py + script/save_titles.json ("Episode 1: Black Return", wording
  of the title cards); build step "savetitles"; extract.py now also copies SOE.G2M. Longest (41 letters) fits
  before CANCEL (captures/f8); full build shows "Episode 1: Black Return" (captures/f9). Saves made before
  keep their Japanese title (stored in the save).
- Full rebuild = test_j.iso; launched for the user (sound on).
- v1.2 RELEASED (user: "release latest"): commit 71c7fca pushed, release v1.2 = Latest with the patch
  (CRC32 of patched image E9EC8B4E) + README.txt; uploads checked by SHA-256. v1.0 and v1.1 still listed.

## 2026-12-22 - v1.0 bug found by the user, v1.1 prepared
- User: pressing START to skip the first movie froze the game (still picture, no sound). Reproduced on the
  hidden desktop; the original disc skips to "Episode 1"; the English disc with and without the movie-subtitle
  code crashed, the English script alone too -> cause in SOE.G2: op 13 (skip target address) was not remapped
  (NOTES.md). Fixed in tools/g2.py (ADDRS); all 22 skip targets now land on the same labels as in the original;
  START in the prologue now goes to "Episode 1 / Black Return" and chapter 1 (captures/c7), no crash.
- work/release: Secret.of.Evangelion.English.v1.1.xdelta (checked by applying it); README.md -> 1.1.
- Published v1.1 (user OK): pushed, release v1.1 = Latest, uploaded patch checked (SHA-256). Temp copy D:\soe_release_backup.iso (old v1.0
  disc, made for the bug hunt) deleted at the user's request. Fixed disc launched for the user to test.
- captures/pcsx2 sound turned ON for the user's play (inis/PCSX2.ini OutputMuted = false; it was muted for the
  hidden test runs). Set it back to true before running automatic tests again.

## 2026-12-22 - v1.0 RELEASED
- The user played the test disc, gave the repo address and said "release as v1.0".
- Release: tools/release.py (+ vcdiff.py, from Oh My Goddess) -> Secret.of.Evangelion.English.v1.0.xdelta
  (28,566,095 bytes, SHA-256 286e8cc2...) + README.txt; the patch was checked by applying it to the Redump image.
  Patched image: 1,835,171,840 bytes, CRC32 705CBA1D, MD5 190da550ab5b11ba548d2edd57baa0ac.
- Clean-build check: work/ set aside, tools/extract.py (new: the 4 original files the build reads) + a full
  build gave the same disc, byte for byte (MD5 above).
- Pushed to https://github.com/shadwolf-labs/evasecretof-ps2-en (main) and published release v1.0 with the
  patch + README.txt; the downloaded assets match (SHA-256). README.md with 12 screenshots (screenshots/).
- Paths naming the user's Windows folder were made relative before the commit.
- Cleaned up (user's request): work/ except work/release, captures/ except the PCSX2 copy (controller set up
  for the user: SDL on, pad bindings next to the keyboard ones), out/, review/. Kept: the original image,
  test_j.iso (= the released disc), work/release, script/ (incl. the xlsx).
- Next: nothing pending. Possible later: in-scene check of a story movie, real-PS2 reports from players.

## 2026-12-22 (unattended) - movie subtitles without changing the movies
- Finished: the game program now draws the movie English itself (tools/movsubs.py, hooks in elfpatch.py):
  caption cards, boxed captions, ending credits and spoken-line subtitles, timed by the movie's own frame
  counter. Movies on the disc stay the original files, so the patch holds no footage.
  Seen working in PCSX2: opening demo EVA_OP (cards "The Year 2000 / Antarctica", "15 Years Later", "Dummy
  System"...), INS001 (Toji's two lines), E17_00 + E18_00 (640x384, 29.97 fps, radio lines), EVA_ED credits;
  New Game -> prologue -> first dialogue still plays normally (captures/u7, u9, v1-v6).
- Learned (NOTES.md): one text string per frame (combined, centred with spaces); depth order movie < box <
  text; 640x384 movies drawn 1:1 from the top; program moved to the disc's end (it grew past its sectors).
- Didn't work at first: two strings per frame (only one shows), box at the movie's depth (covered the text).
- Cleaned up: work/movcache (old re-encoded movies, 542 MB) deleted; card timings now in
  script/movie_cards.json.
- Not yet seen in game: the story movies inside scenes (only reachable by playing; the title-demo swap test
  shows the same drawing code works for any movie), BM0302 (320x224, no text), real PS2.
- Played on (captures/v7, state slot 3 = chapter 1 map): prologue, Gendo/Kaji/Fuyutsuki scenes, Kenzaki's
  arrival, Cage 3, the chapter 1 map (place names in English: Misato's Office, Cage 3, Tokyo-3 Residential
  Area, Intelligence Office, Cage 7), Shinji/Kensuke/Toji scene: all English, no problems seen. The face
  name plates in the original art said "GENDOH": changed to "GENDO" (user 2026-12-22) in FC09 + TFC09
  (picedit op "labelcut"); seen in game, captures/v8. "TOHJI" -> "TOJI" too (user 2026-12-22; FC18 + TFC18, labelcut with "shift": the H is taken out and JI moved back).
- Tutorial: the map screenshot's place labels (and the system menu in TU14/TU15) are now English on all
  tutorial pages: TU03 relabelled, TU14 = TU03 dimmed (op dimref) + menu relabel, the other pages copy TU03's
  English over the same screenshot (op warpref: found by matching, 1x or zoomed 1.546x; callouts kept).
  Seen in game, captures/v10.
- INS021 subtitled from the user's listening: "In any case, the situation at 1st Branch is all right,
  then?" / "Let the MAGI decide." Seen in game (captures/v13). Subtitle rows now wrap automatically inside
  the TV-safe width (movsubs.wrap; only this line was too long).
- GitHub address from the user: https://github.com/shadwolf-labs/evasecretof-ps2-en (in CLAUDE.md;
  nothing pushed - git only when the user says the game is done).
- INS021 clips for the user to listen to: review/INS021_*.wav / .mp4.
- Next: play into chapter 1 to see a scene movie (INS000/INS001) in context; check the message window is not
  covered if a movie plays while it is open; INS021 still without subtitle (no Whisper consensus).

## 2026-12-22 (user back) - movies taken out of the patch
- User: keep TP0102 wording and the ending-credit boxes; no movie footage in the patch (DECISIONS 8).
- build.py no longer builds movies; test_j.iso rebuilt with the ORIGINAL movies (checked byte-identical) +
  English text, pictures and program.
- INS021 re-run: 5 models (large-v3, kotoba, anime-whisper, large-v2, large-v3-turbo; one at a time) on a
  cleaned and a slowed copy (work/movies/asr2). Line 1 mostly agrees: "とにかく ○○の状況は無事なんだな"
  (○○ unclear: 外地/大地震/第一森...). Line 2 ("...レーダー...判断させる") does not agree. Still no subtitle.
- The game plays movies with CRI Sofdec (mwPly..., M2V 1.945): a subtitle overlay drawn by the game program
  looks possible (proposed to the user; not started).
- Next: user decides the movie approach.

## 2026-12-22 (unattended, later) - pictures and movies in English; full English test disc
- Finished:
  - **Pictures**: 366 picture files redrawn in English (tools/picedit.py + script/pics.json; list in
    docs/pictures_done.md): place tags/plates/cards/buttons, 39 episode title cards, time/place captions and
    the prologue lines, tutorial pages, menus (mode, options, system menu, save, results, alerts), the warning
    letter, graffiti, a plan document, and the title screen credit "Translation by shadwolf-labs".
  - **Movies**: 38 movies changed (tools/moviecap.py + script/movies.json; docs/movies_done.md): ~400 caption
    cards, captions over footage and the ending's staff credits on black boxes, spoken-line subtitles in
    INS001/INS003 (3 Whisper models each).
  - **Movie freeze found and fixed**: re-encoded movies froze after ~3 s in the game; cause: the new video used
    fewer bytes than the original and filled the player's video buffer, starving the sound. Fix: pad the new
    video to follow the original's byte count (+ new time stamps, one sequence header). Details in NOTES.md.
    Proof: the opening movie plays through with English captions (captures/t16).
  - **Full test disc** test_j.iso: script + pictures + movies. Title screen (credit), new game menu, the whole
    prologue and Gendo's office play in English (captures/t17); tutorial text in English (captures/t8).
  - Glossary: places and terms chosen during translation added. Workbook script/SecretEva_script.xlsx.
- Learned: see NOTES.md "Movies" (three rules for re-encoding movies with sound).
- Didn't work at first: plain re-encoding (froze; fixed as above).
- Only the user can decide (see also DECISIONS 1-7):
  - 第一次直上会戦 card: "The First Battle Directly Above" (literal) - fine, or another wording?
  - EVA_ED ending credits are on a black band that hides much of the ending art: keep, or smaller boxes?
  - INS021 (a few seconds of bridge chatter): no model could make it out; left without subtitles.
  - Repo name (docs/PLAN.md).
- Still to do / check:
  - Play further in game: map screen (place tags), chapter cards, menus with numbers the game draws itself
    (CS_CARD "Left N", CS_GAUGE "Ch./Sec.", "N Turns": positions not yet seen in game), a story movie in a
    scene (only the opening has been watched in game), save/load screen.
  - Movies E17_00 (556 kbit/s) and STS111 (1160) came out at a low bit rate: check how they look.
  - Tutorial screenshots still show small Japanese map labels inside the pictures (TU03, TU14 untouched).
  - Translators' notes on unsure lines: in their reports (summarised in docs/DECISIONS.md / here): Kenzaki's
    eye (M05731-3), Ritsuko's "Rei" pun (M01954, M02714), lines without faces where the speaker was guessed.
  - Real-PS2 test (burned disc) once the user can.

## 2026-12-22 (unattended) - script cracked, whole script translated, English runs in game
- Finished:
  - Disc = exact Redump match. Tools copied from the Ayanami project and adapted (game.py, cvm.py, build.py
    rewritten; PCSX2 private copy, port 28146, hidden desktop). Ghidra project out/ghidra/soe.
  - SOE.G2 script format solved (tools/g2.py: read, rebuild identical; NOTES.md). Export to 46 batches
    (tools/export.py), English build (tools/g2text.py: wraps, extra boxes, keywords), checker tools/fit.py.
  - docs/translation_brief.md, docs/GLOSSARY.md written. **The whole script (9,536 texts) translated** by
    helper agents into script/en/001-046.json; fit.py: 0 errors. Terms unified (DECISIONS 5).
  - test_j.iso: whole English script + pitch fix. Prologue plays in English (captures/t5).
  - Picture survey (docs/pictures.md): ~360 pictures with Japanese that matter (39 episode title cards,
    ~210 place-name plates/tags/buttons, 35 time/place captions, 16 tutorial pages, ~22 menus), 5 story
    pictures (warning letter, graffiti, a plan).
  - Movie survey: 61 movies (work/movies/survey.json, sheets in work/movies/sheets). The story movies are TV
    clips with Japanese narration on black caption cards; tools/moviecap.py finds and replaces them.
- Learned: the game shows no speaker names (face art has English name plates). The program has no Japanese.
  ㌔ ㌍ ㍍ in the Japanese are special glyphs (S2, !?, heart) - English uses plain letters.
- Didn't work: see NOTES.md (first G2 parse off by one; fixed).
- Only the user can decide: (none new yet) - see docs/PLAN.md open decisions.
- Next: movie captions (read, translate, re-encode, test); pictures (SPD writer, redraw); title credit;
  consistency review of the script; workbook script/SecretEva_script.xlsx; speech in movies (Whisper).

## 2026-12-22 - what carries over from the other projects (reading only, nothing copied yet)
- Ayanami (..\Shin Seiki Evangelion - Ayanami...) is far along (whole script in English, in game, pictures, staff
  roll; 2026-12-22). Reusable there, with what must change for Secret:
  - As is: tools/ps2/*, tools/capture/hidden_desktop.py, tools/ps2/pcsx2_setup.py (port 28146,
    desktop eva_secret_capture), tools/re/* (Ghidra .bat + scripts), run.py (scripted PCSX2), sheet.py, asr.py
    (Whisper, one model at a time; shared install D:\Claude\SubtitleEdit-Windows-x64), script_xlsx.py pattern.
  - Adapt: game.py (names), cvm.py + build.py (Ayanami's CVM has every file in the root; Secret's DATA.BIN has
    folders - SOUND/, script/, movie/, GD\EVENT ... - so cvm.py needs directory walking and rebuild; build.py's
    trick of putting grown files into DUMMY2.DAT's filler only works if Secret has such filler - to check),
    movies.py (movie survey + 16 kHz WAV for Whisper).
  - Likely reusable if FONT.PF is the same Sony libpfont as Ayanami's SAMPLE.PF (to check): textfit.py
    (letter widths from the font), wordwrap.py (English line breaker - addresses differ), the 90-letter-cap
    lesson, elfpatch.py's "check the original word first" pattern.
  - Not reusable: scd.py/export.py/scdtext.py/fit.py (Ayanami's script format .SCD; Secret's SOE.G2 is
    encoded and must be cracked first - same workflow though: export batches -> en/*.json -> checker ->
    rebuild); pics.py/picedit.py (TIM2/ACS; Secret's pictures are .SPD - picedit's drawing/erasing part is
    reusable once SPD is decoded).
- Movie subtitles (Secret's biggest job; Ayanami needed none): D:\Claude\Harlock PS2\tools\moviefix.py and
  D:\Claude\Gatchaman PS2\tools\moviefix.py edit Sofdec SFD movies: decode with ffmpeg, draw English into
  the pictures, re-encode the MPEG video and pour it back into the original packets (file keeps its size,
  sound untouched). This is the most likely route for burned-in subtitles in Secret's 61 SFDs. Harlock's
  sfdframes.py (contact sheets of every movie), subdetect.py, and its cvm.py (CVM with folders, but also
  descrambling Secret doesn't need) are worth copying from too.
- Voice subtitles drawn by the program (if story scenes have voiced lines without text): Typing-E
  tools/subs.py + subtimes.py (timing from pauses / Whisper word times) and Battle Orchestra
  tools/voicesubs.py (hook that draws English each frame).
- Next step: milestone 1 - Redump check, copy the tools above, CVM with folders, PCSX2 set-up, then SOE.G2.

## 2026-12-20 - survey (done from the Claude app, before Claude Code started)
- Finished: disc layout read, main containers identified, script/text located and sized where possible, effort
  estimated. Everything found is in NOTES.md; the survey scripts are in tools/survey/.
- Not done yet: Redump check, full text dump, anything in PCSX2.
- Next step: milestone 1 in docs/PLAN.md (start with "First steps" in CLAUDE_CODE_PROMPT.md).

## 2026-12-22 - movie captions translated
- Finished: English for every story movie's burned-in captions in script/movies.json (see docs/movies_done.md).
- Learned: E17_00/E17_01/E18_00 are 640x384; several movies run at 29.97 or 24.000 pictures/s (box times scaled).
- Didn't work: scan misses some cards (added as boxes by hand).
- Next: make moviecap.py handle 640x384 movies; user to look over staff-name readings in EVA_ED.
