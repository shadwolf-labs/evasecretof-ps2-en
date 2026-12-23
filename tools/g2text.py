#!/usr/bin/env python3
"""
Put the English into the script: script/en/*.json ({id: English}) -> work/build/data/SOE.G2.

- Every place of an id (script/ids.json "where") gets its English. English is single-byte ASCII.
- Messages are word-wrapped by the build (tools/textfit.py: 520 units a row, 3 rows); the game itself never
  wraps. A message that needs more than 3 rows is split into several boxes: after the first box the build
  inserts what the script does between two boxes (0x21, 0x06, call 4357 = wait for a button and close, 0x21,
  0x06) and a new 0x01 for the next box.
- Keyword chains (message + push KEY + call 4106 + message ..., see tools/export.py) are written by the
  translator with the keywords in braces: "Be careful of the {LCL} inside." The text is wrapped whole, then
  cut at the braces: the pieces go into the 0x01 messages in order, the keywords into their 0x02 strings.
  The English must have the same number of {...} as the Japanese and start (end) with one exactly where the
  Japanese does (tools/fit.py checks). Keyword chains must fit one box.
- Jumps, labels, the offset table: remapped by tools/g2.py (build).

  python -X utf8 -I tools/g2text.py          (also run by tools/build.py)
  SOE_TEST=1: every message without English gets a test text "[M01234] ..." (to find lines in game).
"""
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import g2  # noqa: E402
import textfit  # noqa: E402
from game import ROOT, local_path  # noqa: E402

KEY = re.compile(r"\{([^{}]*)\}")


def outputs():
    return ["SOE.G2"]


def english():
    en = {}
    for f in sorted(glob.glob(os.path.join(ROOT, "script", "en", "*.json"))):
        for k, v in json.load(open(f, encoding="utf-8")).items():
            if not k.startswith("_"):
                en[k] = v
    return en


def encode(text):
    return text.encode("cp932")


def pieces(text, kinds):
    """Cut wrapped English at the keywords: list of strings matching kinds ("msg"/"key")."""
    out = []
    pos = 0
    for m in KEY.finditer(text):
        out.append(("msg", text[pos:m.start()]))
        out.append(("key", m.group(1)))
        pos = m.end()
    out.append(("msg", text[pos:]))
    # drop the empty message before a leading keyword / after a trailing one if the Japanese has none
    if kinds[0] == "key" and out[0] == ("msg", ""):
        out = out[1:]
    if kinds[-1] == "key" and out[-1] == ("msg", ""):
        out = out[:-1]
    if [k for k, _ in out] != list(kinds):
        raise ValueError("keyword layout differs from the Japanese: %r" % text)
    return [t for _, t in out]


def build(ddir, odir=None):
    ids = json.load(open(os.path.join(ROOT, "script", "ids.json"), encoding="utf-8"))
    en = english()
    test = os.environ.get("SOE_TEST") == "1"
    g = g2.G2(open(local_path("SOE.G2"), "rb").read())
    repl = {}       # code offset -> new operand (bytes) or list of box texts (message split)
    n_split = n_places = 0
    for i, e in ids.items():
        t = en.get(i)
        if t is None:
            if not test or e["kind"] != "msg" or "{" in e["jp"]:
                continue
            t = "[%s] The quick brown fox jumps over the lazy dog." % i
        for parts in e["where"]:
            n_places += 1
            kinds = [k for _, k in parts]
            if e["kind"] == "str":
                repl[parts[0][0]] = encode(t)
                continue
            if len(parts) == 1:
                boxes = textfit.boxes(t)
                if len(boxes) > 1:
                    n_split += 1
                repl[parts[0][0]] = [encode(b) for b in boxes]
                continue
            rows = textfit.wrap(t)
            wrapped = "\n".join(rows)
            for (o, k), piece in zip(parts, pieces(wrapped, kinds)):
                repl[o] = encode(piece)
    ins = []
    stmt = 0
    for o, op, a in g.ins:
        if op == 0x21:
            stmt = a
        if o in repl and op in (0x01, 0x02):
            r = repl[o]
            if isinstance(r, list):
                ins.append((o, op, r[0]))
                for box in r[1:]:     # same statement number as the message's own 0x21
                    ins += [(None, 0x21, stmt), (None, 0x06, None), (None, 0x05, 4357),
                            (None, 0x21, stmt), (None, 0x06, None), (None, 0x01, box)]
            else:
                ins.append((o, op, r))
        else:
            ins.append((o, op, a))
    data = g.build(ins)
    g2.G2(data)      # must parse again
    open(os.path.join(ddir, "SOE.G2"), "wb").write(data)
    return f"{n_places} places in English ({len(en)} ids), {n_split} split into extra boxes, SOE.G2 {len(data):,} bytes"


if __name__ == "__main__":
    d = os.path.join(ROOT, "work", "build", "data")
    os.makedirs(d, exist_ok=True)
    print(build(d))
