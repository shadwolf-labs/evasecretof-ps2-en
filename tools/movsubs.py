#!/usr/bin/env python3
"""
Movie subtitles drawn by the game program over the playing movie (no movie file is changed: the patch holds
only this code and the English, user's decision 2026-12-22, docs/DECISIONS.md 8).

  python -X utf8 tools/movsubs.py            list the cues per movie (check)
  SOE_SUBDEBUG=1 (build)                     also draw the movie's frame counter top left (timing tests)

How (see NOTES.md "Movie subtitles"):
- New code + the cue table go in a new program segment at 0x28A100 (old end of the program); the heap start
  (crt0 SetupHeap + sbrk's first break 0x200B14) moves up by the same amount.
- 0x14E394 (in FUN_0014e370 "start movie by name"): jal FUN_00136800 -> jal sub_start: calls it, then looks the
  movie's base name (e.g. "00" from ...\\00.SFD) up in our table -> sub_track (0 = no subtitles).
- 0x165C04 (in FUN_00165be0, the scene's draw): jal FUN_0014e270 (draws the movie frame) -> jal sub_draw: draws
  the frame, then every cue whose frame range holds the movie's frame counter (movie object +0x28, from
  mwPlyGetCurFrm): a box through FUN_0014d7d0 (z, 4 corners {x, y, ABGR}) and the lines through the scene's
  text object (scene +0x628, the backlog's: vtable +0x18 size, +0x14 position, +0x34 draw, +0x38 finish).
Cue: u16 first frame, u16 last frame, u32 line count, u32 box?, 4 corners (12 bytes each), then lines
{float x, float y, u32 text address, u32 size}. Ends with first frame 0xFFFF.
"""
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "ps2"))
from mipsasm import assemble  # noqa: E402
import textfit  # noqa: E402

ROOT = os.path.dirname(HERE)
ORIGIN = 0x28A100
SCREEN_W, SCREEN_H = 640, 448
BLACK, SHADE = 0x80000000, 0x60000000       # ABGR (PS2 alpha 0x80 = opaque)
SIZE_CARD, SIZE_BOX, SIZE_SUB = 30, 30, 26  # font sizes (the font is 24 at scale 1)
BOX_Z, TEXT_Z = 30010.0, 30052.0            # depths: movie 30000 < box < text (larger = drawn later)
ASCENT = 0.74                               # baseline below the line's top, x size (captures/u6)
SAFE_BOTTOM = 48                            # subtitle box bottom above the screen's bottom (TV-safe)
SEG_SIZE = 0x18000                          # fixed size: the heap start does not move between builds
LINE_GAP = 1.0                             # line height = size * this
HOOK_START, HOOK_DRAW = 0x14E394, 0x165C04
ORIG_START, ORIG_DRAW = 0x0C04DA00, 0x0C05389C   # jal 0x136800 / jal 0x14e270

CODE = r"""
sub_track: .word 0
f_z:       .word 0x46EA6000          # 30000.0, the scene's movie / backlog depth
f_zbox:    .word %(zbox)d              # BOX_Z: above the movie (30000)
f_ztxt:    .word %(ztxt)d              # TEXT_Z: above our boxes
f_dbgx:    .word 0x42200000          # 40.0
f_dbgy:    .word 0x42200000
numbuf:    .space 16

# --- a0 = the movie's name (buffer); after FUN_00136800, find it in the table
sub_start:
    addiu sp, sp, -32
    sw ra, 0(sp)
    sw a0, 4(sp)
    la t4, swap_name             # test builds only: the title demo's EVA_OP -> another movie
    lbu t2, 0(t4)
    beq t2, zero, s_call
    nop
    move t0, a0
w_find:                          # find "eva_" (any case) in the name
    lbu t2, 0(t0)
    beq t2, zero, s_call
    ori t2, t2, 0x20
    addiu t3, zero, 0x65
    bne t2, t3, w_find
    addiu t0, t0, 1
    lbu t2, 0(t0)
    ori t2, t2, 0x20
    addiu t3, zero, 0x76
    bne t2, t3, w_find
    nop
    lbu t2, 2(t0)
    addiu t3, zero, 0x5F
    bne t2, t3, w_find
    nop
    addiu t0, t0, -1
w_copy:
    lbu t2, 0(t4)
    sb t2, 0(t0)
    addiu t4, t4, 1
    bne t2, zero, w_copy
    addiu t0, t0, 1
s_call:
    lw a0, 4(sp)
    jal 0x136800
    nop
    lw t0, 4(sp)
    move t1, t0
s_scan:
    lbu t2, 0(t0)
    beq t2, zero, s_end
    addiu t0, t0, 1
    addiu t3, zero, 0x2F
    beq t2, t3, s_slash
    addiu t3, zero, 0x5C
    bne t2, t3, s_scan
    nop
s_slash:
    b s_scan
    move t1, t0
s_end:
    la t5, sub_track
    sw zero, 0(t5)
    la t4, movtab
s_ent:
    lbu t2, 0(t4)
    beq t2, zero, s_done
    nop
    move t6, t1
    move t7, t4
s_cmp:
    lbu t2, 0(t6)
    lbu t3, 0(t7)
    sltiu t8, t2, 0x61
    bne t8, zero, s_up
    sltiu t8, t2, 0x7B
    beq t8, zero, s_up
    nop
    addiu t2, t2, -32
s_up:
    addiu t8, zero, 0x2E
    bne t2, t8, s_nodot
    nop
    move t2, zero
s_nodot:
    bne t2, t3, s_next
    nop
    beq t3, zero, s_match
    addiu t6, t6, 1
    b s_cmp
    addiu t7, t7, 1
s_next:
    b s_ent
    addiu t4, t4, 16
s_match:
    lw t2, 12(t4)
    sw t2, 0(t5)
s_done:
    lw ra, 0(sp)
    jr ra
    addiu sp, sp, 32

# --- a0 = movie object: draw the frame, then the cues due now
sub_draw:
    addiu sp, sp, -80
    sw ra, 0(sp)
    sq s0, 16(sp)
    sq s1, 32(sp)
    sq s2, 48(sp)
    sq s3, 64(sp)
    move s0, a0
    jal 0x14E270
    nop
    lw t0, 0(s0)
    beq t0, zero, d_ret
    nop
    lw s2, 0x28(s0)
    la t0, 0x274A00
    lw s3, 0(t0)
    beq s3, zero, d_ret
    nop
d_cues:
    la t0, sub_track
    lw s1, 0(t0)
    beq s1, zero, d_dbg
    nop
d_loop:
    lhu t0, 0(s1)
    ori t1, zero, 0xFFFF
    beq t0, t1, d_dbg
    nop
    sltu t2, s2, t0
    bne t2, zero, d_dbg          # segments are sorted: nothing due yet
    nop
    lhu t1, 2(s1)
    sltu t2, t1, s2
    beq t2, zero, d_found
    nop
    lw t0, 4(s1)                 # next segment: 24 + 48 x boxes
    sll t1, t0, 5
    sll t0, t0, 4
    addu t0, t0, t1
    addu s1, s1, t0
    b d_loop
    addiu s1, s1, 24
d_found:
    jal draw_seg
    move a0, s1
    b d_ret
    nop
d_dbg:
    la t0, DEBUG
    lw t0, 0(t0)
    beq t0, zero, d_ret
    nop
    jal dbg_frame
    nop
d_ret:
    lw ra, 0(sp)
    lq s0, 16(sp)
    lq s1, 32(sp)
    lq s2, 48(sp)
    lq s3, 64(sp)
    jr ra
    addiu sp, sp, 80

# --- a0 = segment; s3 = scene (kept by the caller). Boxes first, then the one text block.
draw_seg:
    addiu sp, sp, -48
    sw ra, 0(sp)
    sq s0, 16(sp)
    sq s1, 32(sp)
    move s0, a0
    sw a0, 4(sp)
    lw s1, 4(s0)
    addiu s0, s0, 24
g_box:
    beq s1, zero, g_text
    nop
    la t1, f_zbox
    lwc1 $f12, 0(t1)
    addiu a0, zero, 4
    jal 0x14D7D0
    move a1, s0
    addiu s0, s0, 48
    b g_box
    addiu s1, s1, -1
g_text:
    lw s0, 4(sp)
    lw t0, 8(s0)
    beq t0, zero, g_end
    nop
    la t1, f_ztxt
    jal txt_z
    lwc1 $f12, 0(t1)
    jal txt_size
    lw a1, 12(s0)
    lwc1 $f12, 16(s0)
    jal txt_pos
    lwc1 $f13, 20(s0)
    jal txt_draw
    lw a1, 8(s0)
    jal txt_size
    addiu a1, zero, 20
    la t1, f_z
    jal txt_z
    lwc1 $f12, 0(t1)
g_end:
    lw ra, 0(sp)
    lq s0, 16(sp)
    lq s1, 32(sp)
    jr ra
    addiu sp, sp, 48

# text object calls (s3 = scene; object = scene + 0x628, its vtable at scene + 0x630)
txt_size:
    lw t9, 0x630(s3)
    lw t9, 0x18(t9)
    jr t9
    addiu a0, s3, 0x628
txt_z:
    lw t9, 0x630(s3)
    lw t9, 0x10(t9)
    jr t9
    addiu a0, s3, 0x628
txt_pos:
    lw t9, 0x630(s3)
    lw t9, 0x14(t9)
    jr t9
    addiu a0, s3, 0x628
txt_draw:
    addiu sp, sp, -16
    sw ra, 0(sp)
    lw t9, 0x630(s3)
    lw t9, 0x34(t9)
    jalr t9
    addiu a0, s3, 0x628
    lw t9, 0x630(s3)
    lw t9, 0x38(t9)
    jalr t9
    addiu a0, s3, 0x628
    lw ra, 0(sp)
    jr ra
    addiu sp, sp, 16

# --- debug: the frame counter (s2) top left
dbg_frame:
    addiu sp, sp, -16
    sw ra, 0(sp)
    la t0, numbuf
    addiu t0, t0, 15
    sb zero, 0(t0)
    move t1, s2
    addiu t2, zero, 10
n_loop:
    divu t1, t2
    mfhi t3
    mflo t1
    addiu t3, t3, 0x30
    addiu t0, t0, -1
    bne t1, zero, n_loop
    sb t3, 0(t0)
    sw t0, 4(sp)
    jal txt_size
    addiu a1, zero, 20
    la t0, f_dbgx
    lwc1 $f12, 0(t0)
    lwc1 $f13, 4(t0)
    jal txt_pos
    nop
    jal txt_draw
    lw a1, 4(sp)
    jal txt_size
    addiu a1, zero, 20
    lw ra, 0(sp)
    jr ra
    addiu sp, sp, 16

.align 4
DEBUG: .word %(debug)d
swap_name: .ascii "%(swap)s"
.byte 0
.align 4
"""


def fbits(x):
    return struct.unpack("<I", struct.pack("<f", float(x)))[0]


def text_w(s, size):
    """width in screen pixels (measured: 1 textfit unit = size/24 px, captures/u6)."""
    return textfit.width(s) * size / 24.0


def frames_per_s(name):
    import moviecap
    moviecap.setup(moviecap.original(name))
    return moviecap.FPS, moviecap.W, moviecap.H


def screen_box(box, w, h):
    """movie pixels -> screen: the game draws a movie 1:1 from the top left (a 640x384 one leaves 64 black
    rows below; measured captures/v2)."""
    return list(box)


SUB_MAXW = SCREEN_W - 2 * 56 - 28          # widest subtitle row: inside the TV-safe area, box margins included


def wrap(text, size, maxw):
    """Break rows wider than maxw at spaces into the fewest rows, as even in width as possible."""
    out = []
    for row in text.split("\n"):
        words = row.split(" ")
        if text_w(row, size) <= maxw or len(words) < 2:
            out.append(row)
            continue
        n = 2
        while True:
            best = None
            def split(ws, k):               # all ways to cut ws into k rows
                if k == 1:
                    yield [" ".join(ws)]
                    return
                for i in range(1, len(ws) - k + 2):
                    for rest in split(ws[i:], k - 1):
                        yield [" ".join(ws[:i])] + rest
            for rows in split(words, n):
                w = max(text_w(r, size) for r in rows)
                if w <= maxw and (best is None or w < best[0]):
                    best = (w, rows)
            if best or n >= len(words):
                out += best[1] if best else words
                break
            n += 1
    return "\n".join(out)


def block(box, text, size):
    """lines of TEXT centred in BOX -> (size, [(x, baseline, line)]); shrinks the size to fit the width."""
    rows = text.split("\n")
    while rows and not rows[0].strip():
        rows.pop(0)
    while rows and not rows[-1].strip():
        rows.pop()
    x0, y0, x1, y1 = box
    widest = max([text_w(r, size) for r in rows] + [1])
    if widest > (x1 - x0) - 12:
        size = max(14, int(size * ((x1 - x0) - 12) / widest))
    lh = size * LINE_GAP
    while lh * len(rows) > (y1 - y0) and size > 14:     # and the height
        size -= 1
        lh = size * LINE_GAP
    top = (y0 + y1) / 2 - lh * len(rows) / 2
    return size, [((x0 + x1) / 2 - text_w(r, size) / 2, top + i * lh + size * ASCENT, r) for i, r in enumerate(rows)]


_cards = {}


def CARDS():
    """script/movie_cards.json: per movie the caption cards (first frame, last frame, [x0, y0, x1, y1]) that
    moviecap scan found (copied from work/movies/caps so the build needs no work files); captions in
    script/movies.json "caps" go with these in order (null = card left alone)."""
    if not _cards:
        _cards.update(json.load(open(os.path.join(ROOT, "script", "movie_cards.json"), encoding="utf-8")))
    return _cards


def cues_for(name, spec):
    """[(first frame, last frame, box or None, colour, size, [(x, baseline, line)])]"""
    fps, w, h = frames_per_s(name)
    out = []
    caps = spec.get("caps") or []
    if caps:
        ev = CARDS()[name]            # caption cards found by moviecap scan: [first, last frame, box]
        for (a, b_, (x0, y0, x1, y1)), t in zip(ev, caps):
            if t is None:
                continue
            b = screen_box([max(0, x0 - 10), max(0, y0 - 10), min(w, x1 + 10), min(h, y1 + 10)], w, h)
            out.append((a, b_, b, BLACK) + block(b, t, SIZE_CARD))
    for a, b, bx, t in spec.get("boxes") or []:
        sb = screen_box(bx, w, h)
        out.append((int(round(a * fps)), int(round(b * fps)), sb, BLACK) + block(sb, t, SIZE_BOX))
    for a, b, t in spec.get("subs") or []:
        t = wrap(t, SIZE_SUB, SUB_MAXW)
        rows = t.split("\n")
        lh = SIZE_SUB * LINE_GAP
        y1 = SCREEN_H - SAFE_BOTTOM
        y0 = y1 - lh * len(rows) - 10
        widest = max(text_w(r, SIZE_SUB) for r in rows)
        sb = [SCREEN_W / 2 - widest / 2 - 14, y0, SCREEN_W / 2 + widest / 2 + 14, y1]
        out.append((int(round(a * fps)), int(round(b * fps)), sb, SHADE) + block(sb, t, SIZE_SUB))
    out.sort(key=lambda c: c[0])
    return out


def segments(cues):
    """split the time line where the set of cues changes -> [(a, b, [(box, colour)], size, x, y, text)].
    The text object draws one string per frame (NOTES.md), so all lines due together become one string:
    rows by newlines (one row = size * LINE_GAP... the font advances `size` per newline, so LINE_GAP = 1),
    centring by leading spaces."""
    cuts = sorted({c[0] for c in cues} | {c[1] + 1 for c in cues})
    out = []
    for a, b in zip(cuts, cuts[1:]):
        on = [c for c in cues if c[0] <= a and b - 1 <= c[1]]
        if not on:
            continue
        size = min(c[4] for c in on)
        lines = sorted((y, x, t) for c in on for x, y, t in c[5])
        xs = min(x for y, x, t in lines)
        sw = text_w(" ", size)
        rows, y_first = [], lines[0][0]
        for y, x, t in lines:
            n = int(round((y - y_first) / size))          # this line's row
            while len(rows) < n:
                rows.append("")
            rows.append(" " * int(round((x - xs) / sw)) + t) if len(rows) == n else rows.__setitem__(-1, rows[-1] + "  " + t)
        out.append((a, b - 1, [(c[2], c[3]) for c in on], size, xs, y_first, "\n".join(rows)))
    return out


def all_cues():
    spec = json.load(open(os.path.join(ROOT, "script", "movies.json"), encoding="utf-8"))
    return {n: cues_for(n, s) for n, s in spec.items() if not n.startswith("_")}


def blob(debug=False, cues=None):
    """-> (bytes to load at ORIGIN, symbols)"""
    cues = all_cues() if cues is None else cues
    names = [n for n in cues if cues[n]]
    swap = os.environ.get("SOE_SUBSWAP", "") if debug else ""       # e.g. INS001.SFD (test builds)
    src = CODE % {"debug": 1 if debug else 0, "zbox": fbits(BOX_Z), "ztxt": fbits(TEXT_Z), "swap": swap}
    code, sym = assemble(src + "\nmovtab:\n", ORIGIN, ee=True)
    tab = sym["movtab"]
    seg_base = tab + 16 * (len(names) + 1)
    tracks, segb, strings, refs = {}, bytearray(), bytearray(), []
    for n in names:
        tracks[n] = seg_base + len(segb)
        for a, b, boxes, size, x, y, text in segments(cues[n]):
            refs.append((len(segb) + 8, len(strings)))
            segb += struct.pack("<HHIIIII", a, min(0xFFFE, b), len(boxes), 0, size, fbits(x), fbits(y))
            for (x0, y0, x1, y1), col in boxes:
                for vx, vy in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
                    segb += struct.pack("<III", fbits(vx), fbits(vy), col)
            strings += text.encode("ascii") + b"\0"
        segb += struct.pack("<HHIIIII", 0xFFFF, 0xFFFF, 0, 0, 0, 0, 0)
    str_base = seg_base + len(segb)
    for at, so in refs:
        struct.pack_into("<I", segb, at, str_base + so)
    data = bytearray()
    for n in names:
        nb = n.upper().encode("ascii")[:11]
        data += nb + bytes(12 - len(nb)) + struct.pack("<I", tracks[n])
    data += bytes(16)
    out = code + bytes(data) + bytes(segb) + bytes(strings)
    if len(out) > SEG_SIZE:
        raise SystemExit("movsubs: %d bytes > SEG_SIZE" % len(out))
    return out + bytes(SEG_SIZE - len(out)), sym


def check():
    cues = all_cues()
    total = 0
    for n, cs in cues.items():
        sg = segments(cs)
        total += len(sg)
        print(f"{n}: {len(cs)} cues, {len(sg)} segments")
    b, sym = blob(cues=cues)
    print(f"{total} segments; segment {len(b):,} bytes at {ORIGIN:#x}; sub_start {sym['sub_start']:#x}, "
          f"sub_draw {sym['sub_draw']:#x}")


if __name__ == "__main__":
    check()
