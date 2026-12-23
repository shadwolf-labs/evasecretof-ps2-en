"""
Word wrap for the game's line breaker (replaces StrKinsokuLine__Fv at 0x195F70, 0x35C bytes).

The original breaks Japanese style (any character, with kinsoku rules) and measures every single byte as 13
units. Ours: real widths of the ASCII letters (from the font, same as tools/textfit.py), breaks at the last space
that fits (the space is dropped), a word longer than the line is cut. '\\n' ends a line as before. Double-byte
characters count 26, half-width kana 13. Contract kept: copies one line from str_from to str_to, appends
str_return_code ("\\n") when it wrapped, returns the number of source bytes consumed (StrKinsoku loops on it).
Limit = str_width / scale (g_pCodeWidth[0]), so 450 for both message window types.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "ps2"))
from mipsasm import assemble  # noqa: E402
import textfit  # noqa: E402

ADDR, SIZE = 0x195F70, 0x35C
EXTERN = {"str_width": 0x264E24, "g_pCodeWidth": 0x264E10, "str_from": 0x264E18, "str_to": 0x264E14,
          "str_return_code": 0x264870}

SRC = """
    la    t0, str_width
    lwc1  f0, 0(t0)
    la    t0, g_pCodeWidth
    lw    t0, 0(t0)
    lwc1  f1, 0(t0)
    .word 0x46010003          # div.s f0, f0, f1
    .word 0x46000024          # cvt.w.s f0, f0
    .word 0x44080000          # mfc1 t0, f0      t0 = limit
    la    t1, str_from
    lw    t2, 0(t1)           # t2 = start
    move  a3, t2              # a3 = start (kept)
    move  t3, t2              # t3 = p
    move  t4, zero            # t4 = width so far
    move  t5, zero            # t5 = last space
    la    t6, WTAB
loop:
    lbu   t7, 0(t3)
    beq   t7, zero, at_end
    addiu t8, zero, 10
    beq   t7, t8, at_nl
    nop
    sltiu t8, t7, 0x20
    bne   t8, zero, w_ctl
    sltiu t8, t7, 0x7F
    bne   t8, zero, w_ascii
    sltiu t8, t7, 0x81
    bne   t8, zero, w_13
    sltiu t8, t7, 0xA0
    bne   t8, zero, w_dbl
    sltiu t8, t7, 0xE0
    bne   t8, zero, w_13
    sltiu t8, t7, 0xFD
    bne   t8, zero, w_dbl
    nop
w_13:
    addiu v0, zero, 13
    b     measured
    addiu v1, zero, 1
w_ctl:
    move  v0, zero
    b     measured
    addiu v1, zero, 1
w_ascii:
    addu  t8, t6, t7
    lbu   v0, -32(t8)
    b     measured
    addiu v1, zero, 1
w_dbl:
    lbu   t8, 1(t3)
    beq   t8, zero, w_13
    addiu v0, zero, 26
    addiu v1, zero, 2
measured:
    addu  t9, t4, v0
    slt   t8, t0, t9
    beq   t8, zero, fits
    nop
    beq   t3, t2, fits
    nop
    beq   t5, zero, cut
    nop
    move  a0, t5              # break at the last space, drop it
    addiu a1, t5, 1
    b     copy
    addiu a2, zero, 1
cut:
    move  a0, t3
    move  a1, t3
    b     copy
    addiu a2, zero, 1
fits:
    addiu t8, zero, 32
    bne   t7, t8, notsp
    nop
    move  t5, t3
notsp:
    move  t4, t9
    b     loop
    addu  t3, t3, v1
at_end:
    move  a0, t3
    move  a1, t3
    b     copy
    move  a2, zero
at_nl:
    addiu a0, t3, 1
    move  a1, a0
    move  a2, zero
copy:                         # copy [t2, a0) to *str_to; a2: append return code; str_from = a1
    la    t1, str_to
    lw    t7, 0(t1)
cl:
    beq   t2, a0, cdone
    nop
    lbu   t8, 0(t2)
    sb    t8, 0(t7)
    addiu t2, t2, 1
    b     cl
    addiu t7, t7, 1
cdone:
    beq   a2, zero, fin
    nop
    la    t8, str_return_code
    lw    t8, 0(t8)
rl:
    lbu   t9, 0(t8)
    beq   t9, zero, fin
    nop
    sb    t9, 0(t7)
    addiu t8, t8, 1
    b     rl
    addiu t7, t7, 1
fin:
    sb    zero, 0(t7)
    sw    t7, 0(t1)
    la    t1, str_from
    sw    a1, 0(t1)
    jr    ra
    subu  v0, a1, a3
    .align 4
WTAB:
"""


def code():
    adv = textfit.advances()
    tab = ", ".join(str(adv[chr(c)]) for c in range(0x20, 0x7F))
    c, _ = assemble(SRC + "    .byte " + tab + "\n", origin=ADDR, extern=EXTERN, ee=True)
    if len(c) > SIZE:
        raise SystemExit(f"wordwrap: {len(c)} bytes > {SIZE}")
    return c
