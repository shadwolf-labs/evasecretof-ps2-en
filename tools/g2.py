#!/usr/bin/env python3
"""
SOE.G2 = the game's whole script ("G2CD0460"): a stack-machine bytecode, read by the interpreter at
FUN_00171790 (step) through a stream object (vtable +0x2c read byte, +0x40 read u32, +0x20 tell, +0x1c seek).
See NOTES.md "Script (SOE.G2)".

File layout (little-endian):
  "G2CD0460", u8 0x1B, u32 A (highest line number?), u32 label count N,
  N labels {u32 code offset, u32 length, name (scrambled)} (sorted by name; call targets of op 0x0A),
  u32 table count T, T code offsets (increasing; one per 0x14 op? - kept in step),
  code: a 0x1B byte, then the instructions. Code offsets count from the byte AFTER the 0x1B.
  Strings (labels, op 0x01/0x02/0x0F operands) are scrambled: stored byte = plain byte + length + index (mod 256).

Opcodes (operand after the op byte; u = u32, s = u32 length + scrambled bytes):
  0x01 s  message text (shown in the message window)     0x02 s  push string     0x0F s  (string)
  0x03 u  push int   0x13 u  push int   0x05 u  call built-in function u   0x14 u, 0x0B u  (skipped)
  0x07 u  jump to u (code offset)   0x08 u  jump if false   0x09 u  jump if true   0x0A u  call u
  0x0C u u  (second = bytes to skip forward)   0x20 u  line   0x21 u, 0x22 u  statement
  0x40-0x42, 0x44-0x46, 0x50-0x53 u  variables   others: no operand.

  python -X utf8 -I tools/g2.py check [FILE]     parse, rebuild, compare (identical?) + counts
  python -X utf8 -I tools/g2.py dis FILE [START [END]]   disassembly
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

U32 = {0x03, 0x05, 0x07, 0x08, 0x09, 0x0A, 0x0B, 0x13, 0x14, 0x20, 0x21, 0x22,
       0x40, 0x41, 0x42, 0x44, 0x45, 0x46, 0x50, 0x51, 0x52, 0x53}
STR = {0x01, 0x02, 0x0F}
U32X2 = {0x0C}
JUMPS = {0x07, 0x08, 0x09, 0x0A}
# 13 pushes a code address: the place START skips to (built-in 4358 after it), e.g. PROLOGUE_EXIT. It must be
# remapped like a jump, or START jumps into the middle of other code and the game crashes (found 2026-12-22).
ADDRS = JUMPS | {0x13}


def unscramble(b):
    n = len(b)
    return bytes((x - n - i) & 255 for i, x in enumerate(b))


def scramble(b):
    n = len(b)
    return bytes((x + n + i) & 255 for i, x in enumerate(b))


class G2:
    def __init__(self, data):
        d = bytes(data)
        assert d[:8] == b"G2CD0460", d[:8]
        self.flag = d[8]
        self.a, n = struct.unpack_from("<II", d, 9)
        p = 17
        self.labels = []
        for _ in range(n):
            off, ln = struct.unpack_from("<II", d, p)
            self.labels.append([unscramble(d[p + 8:p + 8 + ln]), off])
            p += 8 + ln
        t = struct.unpack_from("<I", d, p)[0]
        self.table = list(struct.unpack_from("<%dI" % t, d, p + 4))
        p += 4 + 4 * t
        assert d[p] == 0x1B, hex(d[p])
        self.code_start = p + 1
        self.code = d[p + 1:]
        self.ins = self.parse(self.code)

    @staticmethod
    def parse(code):
        """[(offset, op, operand)] operand: None, int, (int, int) or bytes (unscrambled)."""
        out = []
        p = 0
        n = len(code)
        while p < n:
            op = code[p]
            q = p + 1
            if op in U32:
                arg = struct.unpack_from("<I", code, q)[0]
                q += 4
            elif op in U32X2:
                arg = struct.unpack_from("<II", code, q)
                q += 8
            elif op in STR:
                ln = struct.unpack_from("<I", code, q)[0]
                arg = unscramble(code[q + 4:q + 4 + ln])
                q += 4 + ln
            else:
                arg = None
            out.append((p, op, arg))
            p = q
        if p != n:
            raise ValueError("code ends inside an instruction")
        return out

    def build(self, ins=None):
        """Bytes of the file from instructions (same offsets if nothing changed). Jump targets, labels and
        the offset table are remapped when instruction sizes change."""
        ins = self.ins if ins is None else ins
        code = bytearray()
        newpos = {}
        for off, op, arg in ins:
            if off is not None:          # inserted instructions have no original offset
                newpos[off] = len(code)
            code.append(op)
            if op in U32:
                code += struct.pack("<I", arg)
            elif op in U32X2:
                code += struct.pack("<II", *arg)
            elif op in STR:
                code += struct.pack("<I", len(arg)) + scramble(arg)
        newpos[len(self.code)] = len(code)

        def remap(v):
            if v not in newpos:
                raise ValueError("target %d is not an instruction" % v)
            return newpos[v]
        # second pass: jumps
        out = bytearray()
        p = 0
        for off, op, arg in ins:
            if op in ADDRS and arg != 0xFFFFFFFF:
                struct.pack_into("<I", code, p + 1, remap(arg))
            p += 1 + (4 if op in U32 else 8 if op in U32X2 else 4 + len(arg) if op in STR else 0)
        head = bytearray(b"G2CD0460") + bytes([self.flag]) + struct.pack("<II", self.a, len(self.labels))
        for name, o in self.labels:
            head += struct.pack("<II", remap(o), len(name)) + scramble(name)
        head += struct.pack("<I", len(self.table))
        for v in self.table:
            head += struct.pack("<I", remap(v))
        out = head + b"\x1b" + code
        return bytes(out)


def main(argv):
    from game import local_path
    if not argv:
        print(__doc__)
        return 2
    cmd = argv[0]
    path = argv[1] if len(argv) > 1 else local_path("SOE.G2")
    d = open(path, "rb").read()
    g = G2(d)
    if cmd == "check":
        from collections import Counter
        c = Counter(op for _, op, _ in g.ins)
        print(f"labels {len(g.labels)}, table {len(g.table)}, code at 0x{g.code_start:X}, {len(g.code):,} bytes, "
              f"{len(g.ins):,} instructions")
        print("ops:", " ".join(f"{op:02X}:{n}" for op, n in sorted(c.items())))
        starts = {o for o, _, _ in g.ins}
        bad = [(o, op, a) for o, op, a in g.ins if op in ADDRS and a != 0xFFFFFFFF and a not in starts]
        print("jumps not on an instruction:", len(bad), bad[:5])
        print("labels not on an instruction:", sum(1 for _, o in g.labels if o not in starts))
        print("table entries not on an instruction:", sum(1 for o in g.table if o not in starts))
        print("rebuild identical:", g.build() == d)
    elif cmd == "dis":
        s = int(argv[2], 0) if len(argv) > 2 else 0
        e = int(argv[3], 0) if len(argv) > 3 else len(g.code)
        for o, op, a in g.ins:
            if s <= o < e:
                if isinstance(a, bytes):
                    a = a.decode("cp932", "replace")
                print(f"{o:08X}  {op:02X}  {a!r}" if a is not None else f"{o:08X}  {op:02X}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
