#!/usr/bin/env python3
"""
Patch the game program SLPM_665.69 -> work/build/disc/SLPM_665.69

  python -X utf8 -I tools/elfpatch.py

Program: one segment loaded at 0x100000 from file offset 0x80 (0x14B800 bytes from the file, 0x18A100 in
memory; .bss after). $gp = 0x2537F0. Every patch names the original word, which is checked first (a wrong
address stops the build).

Patches (WORDS: address -> (original, new, why)):
- 0x14C9E8 font pitch: the text font object (FUN_0014c8a0) sets the letter pitch (libpfont, extra units
  between letters) to 2.0 (lui v0,0x4000 -> mtc1 f12 -> FUN_0014bb40). English letters looked spaced out
  with 2.0; PITCH_ENGLISH below.
- Memory card / save messages (the only player-visible Japanese in the program): script/elf_strings.json,
  written in place by strings().
- Movie subtitles (tools/movsubs.py): a second program segment at 0x28A100 (code + cues), two hooks, and the
  heap start moved above it (crt0 SetupHeap a0 at 0x1001D0/0x1001D8, sbrk's first break at 0x200B14).
  SOE_NOSUBS=1 leaves them out.
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from game import ROOT, local_path, BOOT  # noqa: E402

BASE, FOFF = 0x100000, 0x80
PITCH_ENGLISH = 0.0     # float; its upper 16 bits go into the lui


def _lui_v0(f):
    return 0x3C020000 | (struct.unpack("<I", struct.pack("<f", f))[0] >> 16)


WORDS = {
    0x14C9E8: (0x3C024000, _lui_v0(PITCH_ENGLISH), "font pitch 2.0 -> English pitch"),
}


def outputs():
    return [BOOT]


def _hi_lo(v):
    return ((v + 0x8000) >> 16) & 0xFFFF, v & 0xFFFF


def sub_words(seg, sym):
    """the words that hook movsubs' code in and move the heap start above its segment."""
    import movsubs
    heap = (movsubs.ORIGIN + len(seg) + 0xFF) & ~0xFF
    hi, lo = _hi_lo(heap)
    jal = lambda t: 0x0C000000 | (t >> 2) & 0x3FFFFFF   # noqa: E731
    return {
        movsubs.HOOK_START: (movsubs.ORIG_START, jal(sym["sub_start"]), "start movie -> pick its subtitles"),
        movsubs.HOOK_DRAW: (movsubs.ORIG_DRAW, jal(sym["sub_draw"]), "draw movie frame -> + subtitles"),
        0x1001D0: (0x3C040029, 0x3C040000 | hi, "SetupHeap start (hi)"),
        0x1001D8: (0x2484A100, 0x24840000 | lo, "SetupHeap start (lo)"),
        0x200B14: (0x0028A100, heap, "sbrk first break"),
    }


def add_segment(b, seg):
    """load SEG at movsubs.ORIGIN through the program's second (empty) PT_LOAD entry."""
    import movsubs
    ph = struct.unpack_from("<I", b, 0x1C)[0] + 32
    typ, off, va, pa, fsz, msz, flags, align = struct.unpack_from("<8I", b, ph)
    if (typ, va, fsz, msz) != (1, movsubs.ORIGIN, 0, 0):
        raise SystemExit("elfpatch: second program header is not the empty one at 0x28A100")
    b += bytes(-len(b) % 64)
    struct.pack_into("<8I", b, ph, 1, len(b), movsubs.ORIGIN, movsubs.ORIGIN, len(seg), len(seg), 7, 64)
    b += seg
    return b


def patch(data):
    b = bytearray(data)
    words = dict(WORDS)
    seg = None
    if os.environ.get("SOE_NOSUBS") != "1":
        import movsubs
        seg, sym = movsubs.blob(debug=os.environ.get("SOE_SUBDEBUG") == "1")
        words.update(sub_words(seg, sym))
    for a, (old, new, why) in sorted(words.items()):
        o = a - BASE + FOFF
        cur = struct.unpack_from("<I", b, o)[0]
        if cur != old:
            raise SystemExit(f"elfpatch: {a:#x} holds {cur:#010x}, expected {old:#010x} ({why})")
        struct.pack_into("<I", b, o, new)
    strings(b)
    if seg:
        b = add_segment(b, seg)
    return bytes(b)


def strings(b):
    """Memory card / save messages (script/elf_strings.json): English written in place of the Japanese
    (checked first), the rest of the old string zeroed; must fit before the next string."""
    import json
    d = json.load(open(os.path.join(ROOT, "script", "elf_strings.json"), encoding="utf-8"))
    for e in d["strings"]:
        o = int(e["addr"], 16) - BASE + FOFF
        ja = e["ja"].encode("cp932")
        if bytes(b[o:o + len(ja) + 1]) != ja + b"\0":
            raise SystemExit(f"elfpatch: {e['addr']} does not hold the expected Japanese string")
        z = o + len(ja)
        while z < len(b) and b[z] == 0:
            z += 1
        en = e["en"].encode("ascii")
        if len(en) > z - o - 1:
            raise SystemExit(f"elfpatch: {e['addr']} English too long ({len(en)} > {z - o - 1})")
        b[o:z] = en + bytes(z - o - len(en))


def build(ddir=None, odir=None):
    odir = odir or os.path.join(ROOT, "work", "build", "disc")
    os.makedirs(odir, exist_ok=True)
    data = patch(open(local_path(BOOT), "rb").read())
    open(os.path.join(odir, BOOT), "wb").write(data)
    return f"{BOOT}: {len(WORDS)} words patched"


if __name__ == "__main__":
    print(build())
