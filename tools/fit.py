#!/usr/bin/env python3
"""
Check translated batches: python -X utf8 -I tools/fit.py script/en/NNN.json [...]   (no argument = all)

Per id of the batch (script/batches/NNN.tsv): present, plain ASCII from the allowed set, keywords {KEY} laid out
as in the Japanese (same count; starts/ends with a keyword exactly where the Japanese does), length:
  message: at most 2 boxes (3 rows of 520 units) - 3 boxes = warning, more = error;
           a message with keywords must fit 1 box (3 rows).
  string (C ids: choices, menus): at most 30 letters.
Exit code 1 if any error.
"""
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import textfit  # noqa: E402
from game import ROOT  # noqa: E402

ALLOWED = re.compile(r"^[A-Za-z0-9 .,'\"!?\-:;()&/%+*#=\[\]{}~_<>@$\n]*$")
KEY = re.compile(r"\{([^{}]*)\}")


def layout(t):
    keys = KEY.findall(t)
    return len(keys), t.startswith("{"), t.endswith("}")


def check(path, ids):
    errors, warns = [], []
    name = os.path.basename(path).rsplit(".", 1)[0]
    tsv = os.path.join(ROOT, "script", "batches", name + ".tsv")
    want = [l.split("\t", 1)[0] for l in open(tsv, encoding="utf-8").read().splitlines()[1:]] \
        if os.path.exists(tsv) else []
    en = json.load(open(path, encoding="utf-8"))
    for i in want:
        if i not in en:
            errors.append(f"{i}: missing")
    for i, t in en.items():
        if i.startswith("_"):
            continue
        if i not in ids:
            errors.append(f"{i}: unknown id")
            continue
        if t is None:
            continue
        e = ids[i]
        if not ALLOWED.match(t):
            bad = sorted(set(c for c in t if not ALLOWED.match(c)))
            errors.append(f"{i}: characters not allowed {bad!r}")
            continue
        if "\n" in t:
            warns.append(f"{i}: line break (the build wraps by itself; remove it)")
        if layout(t) != layout(e["jp"]):
            errors.append(f"{i}: keywords {layout(t)} differ from the Japanese {layout(e['jp'])}: {t!r}")
        if e["kind"] == "msg":
            nb = len(textfit.boxes(t.replace("\n", " ")))
            if "{" in e["jp"] and nb > 1:
                errors.append(f"{i}: message with a keyword must fit one box (3 rows), needs {nb}")
            elif nb > 3:
                errors.append(f"{i}: needs {nb} boxes (max 2): {t!r}")
            elif nb == 3:
                warns.append(f"{i}: needs 3 boxes")
        elif len(t) > 30:
            errors.append(f"{i}: string longer than 30 letters")
    return errors, warns


def main(argv):
    ids = json.load(open(os.path.join(ROOT, "script", "ids.json"), encoding="utf-8"))
    files = argv or sorted(f for f in glob.glob(os.path.join(ROOT, "script", "en", "*.json"))
                           if not os.path.basename(f).startswith("_"))
    bad = 0
    for f in files:
        errors, warns = check(f, ids)
        for m in errors:
            print(f"{os.path.basename(f)}: ERROR {m}")
        for m in warns:
            print(f"{os.path.basename(f)}: warning {m}")
        bad += len(errors)
        print(f"{os.path.basename(f)}: {len(errors)} errors, {len(warns)} warnings")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
