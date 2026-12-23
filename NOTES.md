# Technical notes - Secret of Evangelion (PS2, SLPM-66569)

First survey 2026-12-20 (from the Claude app, scripts in tools/survey/). Claude Code work from 2026-12-22.

## Disc (checked 2026-12-22)
- **Exact Redump match**: "Secret of Evangelion (Japan)" SLPM-66569 (same image as SLPM-55084): 1,835,171,840
  bytes, CRC32 2D652E24, MD5 e380776b619aea17b8b343a22c679f83, SHA-1 00b4cb6d5942d0d0e8c0acc382bb4d0fee8325d2
  (libretro's copy of the Redump list). DVD-5, 896,080 sectors, ISO9660 + UDF (anchor in the last sector).
- SYSTEM.CNF BOOT2 = cdrom0:\SLPM_665.69;1, VER 1.01, NTSC. SLPM_665.69 (LBA 339), DATA.BIN (LBA 1003,
  1,811,085,312 bytes) ends at sector 885,322; MODULES\ (IRX, ~500 sectors, CVS leftovers) follows directly,
  then ~10,250 empty sectors up to the UDF anchor at 896,079.
- tools/build.py: copies the original to test_j.iso, patches DATA.BIN inside it; when DATA.BIN grows, the files
  after it (MODULES) are shifted up (opened by name: tested, the game boots and loads with them moved), the image
  grows only if the empty sectors run out. Empty build = byte-identical (CRC 2D652E24).

## DATA.BIN = CRI CVM ("CVMH", ROFSBLD Ver.1.52) - tools/cvm.py
- Same layout as the Ayanami project's: 0x1800-byte header (0x20 whole size, 0x808 whole - 0x80C, 0x834 ISO
  size, big-endian), then a plain ISO9660 image ("SAMPLE_GAME_TITLE"). All 1,343 files are in the root (the
  program's paths like gd\face\FC21.SPD, script/soe.g2 are resolved by name). cvm.py reads straight from the
  original .iso (no extraction needed); work/datalist.txt = list.
- Files: SPD 1,265 (pictures), SFD 61 (movies), AFS: VOICE (331 MB), BGM, ENV_SE; SYS_SE.ACX; G2: SOE.G2 (the
  script) + SC_TEST/DATATEST/DEVTEST.G2 (test versions, not used by the game), SOE.G2M; FONT.PF; TXT: ALBUM,
  SOEIMG (picture lists for the gallery), ZZZ (a C source fragment, leftover); IOPRP300/310.IMG.

## Program SLPM_665.69
- One PT_LOAD: 0x100000 from file offset 0x80, filesz 0x14B800, memsz 0x18A100; second empty PT_LOAD at
  0x28A100. $gp = 0x2537F0 (set at 0x1001C0). No symbols, no section names (unlike Ayanami). Ghidra project
  out/ghidra/soe (tools/re/*.bat); exported text out/ghidra/export/decomp.c, strings.tsv.
- No Japanese text in the program at all.

## Script SOE.G2 ("G2CD0460") - tools/g2.py (parse, disassemble, rebuild identical, all 4 G2 files)
- "G2CD0460", u8 0x1B, u32 A (~highest line number; not changed), u32 label count N, N labels {u32 code
  offset, u32 length, name}, u32 table count T, T u32 code offsets, a 0x1B byte, then code. **Code offsets count
  from the byte after that 0x1B.** All jumps, labels and table entries land on instructions (checked).
- Strings are scrambled: stored byte = plain + length + index (mod 256), for label names, 0x01/0x02/0x0F strings
  and the G2M names. Text is Shift-JIS; single-byte ASCII displays fine (tested in game).
- Stack-machine bytecode, interpreter FUN_00171790 (step; op via stream vtable +0x2c byte, +0x40 u32, +0x20
  tell, +0x1c seek). Operands: u32 for 03 05 07 08 09 0A 0B 13 14 20 21 22 40-42 44-46 50-53; u32 u32 for 0C;
  string (u32 length + bytes) for 01 02 0F; others none. 07 jump, 08 jump-if-false, 09 jump-if-true, 0A call
  (targets = label offsets), 05 call built-in u32 (FUN_00174780), 01 message (FUN_00162ea0), 20 line number,
  21 statement number, 06 statement start, 0x80-0xF0 arithmetic/compare.
- **13 = push a code address** (22 times, all on labels): the place START skips to, set by built-in 4358 right
  after it (e.g. 13 PROLOGUE_EXIT, 05 4358 at the prologue's start). It must be remapped like a jump
  (g2.ADDRS). v1.0 did not: START in the prologue jumped into the middle of other code and the game crashed
  in memcpy (0x12899c reading past 0x2000000; frozen on the TP0102 card, no sound). Fixed in v1.1.
- Built-ins seen with text: 5664 play voice (pushed string = clip number, e.g. '4583'), 5377 show face
  ('gd\face\FC21.SPD' + 4 ints), 5378 face off, 4357 wait for a button and close the box (between boxes),
  4106 print a keyword inside a message (pushed ASCII: MAGI, A.T., L.C.L., ID, NATO ...): a message box can
  be msg + keyword + msg (182 such texts), 4098/4353 other waits.
- Text: 10,717 messages = 9,465 distinct texts (after joining keyword chains) + 71 Japanese strings (choices,
  debug/chapter-select menus), 205,590 Japanese characters. Up to 3 rows per box (rarely 4-5), rows mostly <= 18
  characters. No speaker names in the text: the face picture shows who talks (names are drawn in the face art).
- SOE.G2M ("G2MM0460") = the script's variables ($chapter, $flag ...) with their values: length-prefixed
  scrambled strings one after another (no offsets into them). Holds the 36 save-slot titles ("第壱話　黒い帰還",
  0x9464-0xa059, shown on the save/load screen and stored in each save): English via tools/g2mtext.py.
- The game does not wrap text. Our build wraps (tools/textfit.py, 520 units/row, 3 rows) and splits long
  messages into extra boxes (inserts 21/06/call 4357/21/06/01; tested in game: works, captures/t4).
- A bigger SOE.G2 (1.74 MB vs 1.62 MB) loads and runs (captures/t4).

## Text drawing
- Message window FUN_001641a0 (text buffer at window +0x68, typewriter pointer +0x64); drawn by a font object
  (FUN_0014c8a0 creates it) through Sony libpfont (functions ~0x149000-0x14C000; filter FUN_0014c5b0 handles
  \t, \n and maps a few codes to private-use glyphs 0xE000-0xE00A).
- FONT.PF = the same Sony sample font as the Ayanami project (block 0 = proportional ASCII with per-glyph
  metrics). English is drawn proportionally. The game set the letter pitch to 2.0 (0x14C9E8 lui v0,0x4000,
  FUN_0014bb40 = SetPitch, stored at font +0x2CC): English looked spaced out; tools/elfpatch.py sets 0.0 (looks
  right, captures/t2).
- Measured: 1 font unit = 1.14 px of the 800-wide capture in the tutorial window; Japanese char = 26 units.
  Window sizes differ (tutorial: big; prologue: smaller), the same unit limit works for both.

## Pictures (SPD) - tools/spd.py, contact sheets tools/spdsheets.py -> work/pics/sheets
- "SPD\0", u32 size, u32 chunk count, u32 0, chunks {u32 type, u32 size, u32 offset, u32 0}: type 1 = TIM2
  file, type 2 = sprite table (not decoded yet), type 3 (some). TIM2 pictures seen: 32-bit (type 3), tiles of
  at most 256x256 (640x448 = 6 tiles, column by column, as in Ayanami). Alpha 0x80 = opaque.
- Faces gd\face\FCnn.SPD (160x160) and TFCnn.SPD (phone/monitor version): names in English in the art
  (FC00 Shinji ... FC21 Kyoya; list in docs/GLOSSARY.md).
- Interface text (map place names, tutorial captions, menus) and the intro title cards are pictures: the
  program has no Japanese for these. (Correction 2026-12-22: the program DOES hold the memory card / save
  messages, 31 Shift-JIS strings at 0x246410-0x247dc0 ("Save?", "Format it?", ...), shown in the orange
  dialog; now English via script/elf_strings.json + elfpatch.strings. The other Japanese in the program is
  script-engine error text for developers and a kana table, never shown in play.)

## Emulator
- Private PCSX2 in captures/pcsx2 (copied from the Ayanami project's, PINE 28146, hidden desktop
  "eva_secret_capture", BIOS SCPH-70004 v12). tools/run.py drives it. Boot to the title in ~20 s (CRIWARE,
  CyberFront logos); title menu NEW GAME / CONTINUE / OPTION / EXTRA (already English). Circle = OK.
  New game: Circle (NEW GAME) -> TUTORIAL / MAIN GAME (Down) -> Circle.

## Movies - tools/movies.py (survey, sheets), tools/moviecap.py (scan for caption cards; re-encoding: retired)
- 61 SFD (~650 MB): MPEG-2 640x448 progressive 23.976 fps, ADX stereo 44.1 kHz. Most are TV-series clips
  (story recaps) with Japanese narration on black caption cards (white bold Mincho); some captions over the
  footage (e.g. INS003). moviecap scan found 399 cards in 30 movies (work/movies/caps).
- Speech (three Whisper models, 2026-12-22): almost all movies are music/effects (Whisper invents "ご視聴
  ありがとうございました" etc.). Real speech: INS001 (Toji/Ritsuko), INS003 (Matsushiro test radio), INS021
  (bridge, unclear), E18_00 (radio talk already in English, no subtitle). STM101 = Hallelujah chorus (song).
- Which scene plays which movie: the script pushes "movie/xxx.sfd" (STS_* story scenes, SCM*, gameEnd plays
  EVA_ED, EXTRA_MENU EVA_OP); 00-11/STS00/STS01 etc. are not named in the script (built at run time - to check).
- Idle on the title screen ~60 s plays EVA_OP (the attract demo): an easy in-game movie test.
- Re-encoding (Harlock/Gatchaman method: same packets, same size) needed three extra rules here (these movies
  have sound; the earlier projects' had none). Without them the movie froze after ~3 s (captures/t7-t15):
  1. **Follow the original's byte curve** (the decisive one): the player reads video and sound packets in file
     order; a new video stream that uses fewer bytes than the original fills the video buffer, reading stops,
     the sound starves, the picture freezes. moviecap.follow_original pads each new picture with zero bytes
     (legal before a start code) so the running byte count matches the original's (t16: plays through).
  2. Re-stamp each video packet: PTS (+DTS for I/P) of the first picture starting in it, times fitted on the
     original's own stamps (moviecap.rebuild). The original's are 0-based, step = 90000/fps.
  3. One sequence header only (ffmpeg repeats it each GOP; the originals have one) + end code; every picture
     smaller than the "largest picture" in the CRI header packet (0xBF at +0xA8: ?, ?, ?, picture count,
     largest picture, average picture; the first value (~345 KB) is probably the video buffer).
  Movie sizes/rates differ: E17_00/E17_01/E18_00 640x384, BM0302 320x224, 29.97 fps (STM051, STS00, STS01,
  EVA_ED, E17*, E18_00, BM0302), 24 (EVA_OP), 30 (4GOU*): moviecap reads them from each header.
- Title menu NEW GAME/CONTINUE/OPTION/EXTRA (Down x3 = EXTRA): EXTRA MODE = シナリオチャート (scenario chart),
  イベントCG (event pictures), 戻る (back): pictures with Japanese.

## Movie subtitles drawn by the program - tools/movsubs.py (the way used; movies stay original)
- User 2026-12-22: no movie footage in the patch. The program draws the English over the playing movie.
- Players: CRI Sofdec (MWSFD 3.33, mwPly*). All movies use one player object = scene + 0x430 (scene pointer at
  0x274A00); FUN_0014e370(obj, name, mode) starts one by name (name copied to a stack buffer, then
  FUN_00136800(buf)); FUN_0014e2a0 fetches the current frame (mwPlyGetCurFrm 0x193430 -> obj + 8; obj + 0x28 =
  frame counter from 0 at the movie's start, obj + 0x24 = fps x 1000); FUN_00165be0 (scene draw, every frame)
  draws the frame through FUN_0014e270 (only caller, at 0x165C04) when scene + 0x510 != 0, then the message
  window. The title demo (EVA_OP) and the menu background (movie/rtt2.sfd) go the same way.
- Drawing: rectangles FUN_0014d7d0(f12 = depth, a0 = 4, a1 = 4 corners {float x, float y, u32 ABGR}); text
  through the backlog's text object (scene + 0x628; vtable at scene + 0x630: +0x10 depth (float), +0x14
  position (f12, f13), +0x18 size (int; the font is 24 at scale 1), +0x34 draw (char *), +0x38 finish).
  - Draw order: a sorted list (0x13a300: depth ascending, then order queued); later = on top. Movie 30000 (title
    menu 15000), our boxes 30010, our text 30052 (a box at 29990 vanished behind the movie, captures/u6).
  - The text object shows ONE string per frame (its finish only queues a callback that sends the last string
    prepared): every line due at a frame is one string - rows by "\n" (advance = size), centring by leading
    spaces (width = textfit units x size / 24 px, measured). y = the baseline. Up to ~300 characters.
  - Screen = 640x448; movies are drawn 1:1 from the top left (a 640x384 one leaves black below, captures/v2).
- Patch (tools/elfpatch.py): a new segment at 0x28A100 (old end of program+bss) through the empty second
  PT_LOAD (fixed 0x18000 bytes); heap start moved above it (crt0 SetupHeap 0x1001D0/0x1001D8 and sbrk's first
  break 0x200B14). ~12.7 MB were free during play (dump captures/r1). The program no longer fits its 664 disc
  sectors: build.py moves SLPM_665.69 after the last file (the PS2 finds it by name).
- Data: script/movies.json (texts) + script/movie_cards.json (card frames/boxes from moviecap scan); 436
  segments, ~43 KB. Tests: SOE_SUBDEBUG=1 (frame counter when nothing is due) + SOE_SUBSWAP=NAME.SFD (the title
  demo plays NAME instead of EVA_OP): checked EVA_OP, INS001, E17_00, E18_00, EVA_ED (captures/u7, u9, v1-v4).

## Related English work
- None found.
