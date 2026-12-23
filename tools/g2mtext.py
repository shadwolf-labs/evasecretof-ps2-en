#!/usr/bin/env python3
"""Save-slot titles ("第壱話　黒い帰還" shown on the save/load screen) -> English.

They are string values in SOE.G2M (the script's variable file): u32 length + scrambled bytes (same scrambling
as SOE.G2, g2.scramble), one after another with no offsets pointing into them, so a string may change length.
English comes from script/save_titles.json (ja -> en, same wording as the episode title cards).
Reads work/data/SOE.G2M (tools/extract.py), writes work/build/data/SOE.G2M.
"""
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import g2  # noqa: E402
from game import local_path  # noqa: E402


def outputs():
    return ["SOE.G2M"]


def find(d):
    """(offset of the length word, length, text) of every episode-title string."""
    out, p = [], 8
    while p < len(d) - 4:
        n = struct.unpack_from("<I", d, p)[0]
        if 4 <= n <= 64 and p + 4 + n <= len(d):
            s = g2.unscramble(d[p + 4:p + 4 + n])
            if s.startswith("第".encode("cp932")):
                try:
                    t = s.decode("cp932")
                except UnicodeDecodeError:
                    t = ""
                if "話\u3000" in t:
                    out.append((p, n, t))
                    p += 4 + n
                    continue
        p += 1
    return out


def patch(d):
    table = json.load(open(os.path.join(ROOT, "script", "save_titles.json"), encoding="utf-8"))["titles"]
    hits = find(d)
    missing = [t for _, _, t in hits if t not in table]
    if missing:
        raise SystemExit(f"g2mtext: no English for {missing}")
    if len(hits) != len(table):
        raise SystemExit(f"g2mtext: found {len(hits)} titles, table has {len(table)}")
    b, last = bytearray(), 0
    for p, n, t in hits:
        en = table[t].encode("ascii")
        b += d[last:p] + struct.pack("<I", len(en)) + g2.scramble(en)
        last = p + 4 + n
    b += d[last:]
    return bytes(b), len(hits)


def build(ddir, odir):
    d = open(local_path("SOE.G2M"), "rb").read()
    new, n = patch(d)
    open(os.path.join(ddir, "SOE.G2M"), "wb").write(new)
    return f"SOE.G2M: {n} save titles ({len(d)} -> {len(new)} bytes)"
