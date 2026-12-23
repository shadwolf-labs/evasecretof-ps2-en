#!/usr/bin/env python3
"""
Patch the game program SLPM_653.34 -> work/build/disc/SLPM_653.34

  python -X utf8 -I tools/elfpatch.py

Every patch names the original word, which is checked first (a wrong address stops the build).
Program loaded at 0x100000 from file offset 0x80 (one segment, 0x100000-0x264C00 file-backed).

Patches:
- Line breaker StrKinsokuLine (0x195F70) replaced by an English word wrap with the font's real letter widths
  (tools/wordwrap.py). Our build pre-wraps script text with the same widths (tools/textfit.py), so those lines
  are never re-broken; text the program assembles at run time (mental care, items) is wrapped by the game.
  (Before 2026-12-22 evening: the message window's break width was raised to 2048 instead - dropped.)
"""
import zlib
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from game import ROOT, local_path  # noqa: E402
import wordwrap  # noqa: E402
import nameentry  # noqa: E402
import progtext  # noqa: E402
import glob  # noqa: E402
import json  # noqa: E402

BASE, FOFF = 0x100000, 0x80
ORIG = open(local_path("SLPM_653.34"), "rb").read()


def _crc(a, n):
    return zlib.crc32(ORIG[a - BASE + FOFF:a - BASE + FOFF + n])
PATCHES = [
    # (address, original word, new word, note)
    (0x1D1870, 0x2403005A, 0x24030200, "message window: at the end show up to 512 letters, not 90 (EndTextControl)"),
    # keyboard opens on the letter board (3): Input keeps 3 (v1) as board; Open calls SetBoardType(3)
    # instead of SetCursorPos (InputExec calls SetCursorPos every frame); the zero store it replaces is
    # already done by the memset just before.
    (0x1CC4DC, 0xAC800018, 0xAC830018, "keyboard: Input starts on board 3 (letters)"),
    (0x1CBE64, 0xAE000120, 0x24020001, "keyboard Open: v0 = 1"),
    (0x1CBE68, 0x24020001, 0xAE020124, "keyboard Open: sw v0, 0x124(s0)"),
    (0x1CBE6C, 0xAE020124, 0x24050003, "keyboard Open: a1 = 3"),
    (0x1CBE70, 0x0C073038, 0x0C073230, "keyboard Open: jal SetBoardType"),
    (0x1CC668, 0x24020002, 0x24020063, "name entry: never open the kanji window (its table holds our text)"),
    # numbers in text (g_GetValText 0x1CA490: money \3, number \4, stat changes) were full-width digits
    # (2 bytes each, from the table at 0x2158C0); step 1 byte per digit instead (table now plain digits)
    (0x1CA544, 0x26310002, 0x26310001, "number text: 1 byte per digit"),
]
# (address, size, crc32 of the original bytes, new code function, note)
BLOCKS = [
    (wordwrap.ADDR, wordwrap.SIZE, 0x68633477, wordwrap.code, "word wrap"),
    (nameentry.CODE_AT, nameentry.CODE_SIZE, 0x27743758, lambda: nameentry.code()[0], "name entry Add/Del"),
    (nameentry.ADD, 8, 0xcc43b900, lambda: nameentry.jump(nameentry.code()[1]["add"]), "CEditLine::Add -> new"),
    (nameentry.DEL, 8, 0xcd5d7a62, lambda: nameentry.jump(nameentry.code()[1]["del"]), "CEditLine::Del -> new"),
    (nameentry.BOARD3, 0xC0, 0x5f87a144, lambda: nameentry.board(ORIG[nameentry.BOARD3 - BASE + FOFF:
                                                              nameentry.BOARD3 - BASE + FOFF + 0xC0]),
     "letter board: single-byte letters"),
    (0x2158C0, 22, 0x8b2ea2a5, lambda: b"0 1 2 3 4 5 6 7 8 9 - ", "number text: plain digits"),
    (0x24BF90, 8, 0xf740c051, lambda: b"Nanashi\0", "default surname"),
    (0x24BF98, 8, 0xfe2577c0, lambda: b"Jiro\0\0\0\0", "default given name"),
    # stat change message (CEvChangeParamView::MessageView 0x1D2210): name + [が] + number + [上がりました\n] or
    # [下がりました\n]; the direction only comes after the number, slots 8 / 16 / 16 bytes -> "Fatigue: 2 up"
    (0x24EE68, 8, 0x97e7d1ee, lambda: b": ".ljust(8, b"\0"), "stat change: name/number joint"),
    (0x24EE70, 16, 0xde369e0f, lambda: b" up\n".ljust(16, b"\0"), "stat change: went up"),
    (0x24EE80, 16, 0x754c04b6, lambda: b" down\n".ljust(16, b"\0"), "stat change: went down"),
    # Rei's mental-care reply (CMentalCare::MakeResStr/MakeResStr2, sprintf format _6277): 綾波「%s」\n
    (0x24D3E0, 16, 0xb593e760, lambda: b'Rei: "%s"\n'.ljust(16, b"\0"), "mental care: Rei's reply format"),
    # the player's word in quotes (MakeResStr %s0 and the "...what is that?" question): 「%s」%s -> '%s'%s
    (0x24D3F0, 16, 0xe8a3d953, lambda: b"'%s'%s".ljust(16, b"\0"), "mental care: word in quotes"),
    # the player's word as %s0 inside Rei's sentences (MakeResStr _6087): “%s” -> '%s'
    (0x24D3B0, 8, 0x4e906d1a, lambda: b"'%s'".ljust(8, b"\0"), "mental care: word in Rei's reply"),
]


def apply(elf):
    for a, old, new, note in PATCHES:
        o = a - BASE + FOFF
        cur = struct.unpack_from("<I", elf, o)[0]
        if cur != old:
            raise SystemExit(f"elfpatch: {a:#x} holds {cur:#010x}, expected {old:#010x} ({note})")
        struct.pack_into("<I", elf, o, new)
    for a, size, crc, fn, note in BLOCKS:
        o = a - BASE + FOFF
        if zlib.crc32(elf[o:o + size]) != crc:
            raise SystemExit(f"elfpatch: {a:#x} is not the original code ({note})")
        c = fn()
        elf[o:o + size] = c + bytes(size - len(c))
    return elf


def main(argv):
    elf = bytearray(open(local_path("SLPM_653.34"), "rb").read())
    apply(elf)
    # the program's own text (script/en/P*.json, tools/progtext.py)
    en = {}
    for p in sorted(glob.glob(os.path.join(ROOT, "script", "en", "P*.json"))):
        en.update({k: v for k, v in json.load(open(p, encoding="utf-8")).items()
                   if not k.startswith("_") and v is not None})
    if en:
        used, free = progtext.pack(elf, en)
        print(f"SLPM_653.34: {len(en)} program texts in English, text pool {used:,} bytes used, {free:,} free")
    out = os.path.join(ROOT, "work", "build", "disc")
    os.makedirs(out, exist_ok=True)
    open(os.path.join(out, "SLPM_653.34"), "wb").write(elf)
    print(f"SLPM_653.34: {len(PATCHES)} patches, {len(BLOCKS)} code blocks")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
