# Decisions

User decisions of 2026-12-20 are in docs/PLAN.md ("Decisions made by the user"). Decisions taken
while working unattended go here, each with how to reverse it.

## 2026-12-22 (unattended)
1. **Letter pitch 0 instead of the game's 2.0** (tools/elfpatch.py, 0x14C9E8): with 2.0 English looked spaced
   out (captures/t1 vs t2). Reverse: delete the entry in elfpatch.WORDS.
2. **The build wraps English** (520 font units a row = 20 Japanese characters, 3 rows) and splits a message
   that needs more rows into extra boxes (inserted "wait for a button" + new message; tested, captures/t4).
   The game itself never wraps. Reverse: change textfit.LINE_W / ROWS.
3. **DATA.BIN may grow**; the files after it on the disc (MODULES\*.IRX) are moved up, using the empty sectors
   before the disc's end (tested: boots and plays, captures/t4, t5). Reverse: none needed (empty build is
   byte-identical).
4. **Keywords** (MAGI, A.T., L.C.L. ... printed by a separate instruction inside a message) are written {KEY}
   in the script files; English keywords: {MAGI} {AT} {LCL} {ID} {NATO} {7.62x51} {HK} {G3/SG-1}.
5. **Terms chosen by the translators, unified**: 技術部 = "Technical Department", 技術一課 = "Technical Section
   1", 諜報一課 = "Intelligence Section 1" (digits for section numbers). Glossary updated. Reverse: edit
   script/en/*.json.
6. **Movie captions** (white text cards on black in the story movies) are replaced by English in the same
   place, Times New Roman Bold (tools/moviecap.py), the movie re-encoded to the same size (Harlock/Gatchaman
   method). Reverse: remove the movie from script/movies.json.
7. **Movies: captions over the footage and credits** get a black box with the English (moviecap "boxes"),
   spoken lines (INS001, INS003) bottom subtitles; E18_00's radio talk is already English (no subtitle);
   INS021's bridge chatter is too unclear for Whisper (3 models disagree) - left without subtitle for now.
   EVA_ED credits: English on a black band (hides much of the ending art); EVA_OP newspaper-headline montage
   left as is (background props). Reverse: edit script/movies.json.

## 8. No re-encoded movies in the patch (user, 2026-12-22)
The user: re-encoded movies put the footage into the xdelta patch, so they can't be distributed. build.py no
longer builds movies (SOE_MOVIES=1 still does, for tests only); test_j.iso has the original movies again.
The caption/box/subtitle texts and timings stay in script/movies.json for whatever replaces it (proposed: the
game program draws the English over the playing movie). Battle card TP0102 kept as "The First Battle Directly
Above", ending-credit boxes kept as they are (user, 2026-12-22).
Reverse: SOE_MOVIES=1 python tools/build.py.

## 9. Movie subtitles drawn by the game program (2026-12-22, user chose this option)
The movies stay untouched; new code in the program draws black boxes + English over them at the right frames
(tools/movsubs.py, NOTES.md "Movie subtitles drawn by the program"). Sizes: caption cards and boxed captions 30
(shrunk to fit), spoken-line subtitles 26 on a half-dark box near the bottom (48 px above the edge, TV-safe).
The game's own font (the dialogue font) is used, not the Times-style lettering of the re-encoded test.
The program file grew (1.46 MB) and is moved to the end of the disc by build.py.
Reverse: SOE_NOSUBS=1 python tools/build.py (no movie subtitles, program unchanged in size).

