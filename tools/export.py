#!/usr/bin/env python3
"""
Export the script's Japanese text for translation: script/ids.json + script/batches/NNN.tsv.

Texts (tools/g2.py, SOE.G2): op 0x01 messages, and op 0x02 strings with Japanese in them (choices, menus).
One Japanese text = one id (its first place in code order); every place gets the same English.
Ids: M00001 (messages), C0001 (pushed strings: choices / debug menus).

Per message, from the instructions before it in the same block: the voice clip (push '4583' + call 5664),
the face picture shown (push 'gd\\face\\FC21.SPD' ... call 5377; call 5378 = face off) and the label it is in.

ids.json: {id: {"jp": text, "kind": "msg"/"str", "label": label, "voice": "4583" or "", "face": "FC21" or "",
               "n": places, "where": [[(code offset, "msg"/"key"/"str"), ...] per place]}}
Keywords inside a message are written {KEY} (they are separate instructions: push KEY + call 4106).
Batches: story order (code order), about BATCH_CHARS Japanese characters each, never splitting a label.
  python -X utf8 -I tools/export.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import g2  # noqa: E402
from game import ROOT, local_path  # noqa: E402

BATCH_CHARS = 4200
OUT = os.path.join(ROOT, "script")


def jp_chars(t):
    return sum(1 for c in t if ord(c) > 0x2000)


def texts(g):
    """[(parts, kind, text, label, voice, face)] in code order. A message box can be made of several
    instructions: messages (op 0x01) joined by keywords (push string + call 4106, e.g. 'MAGI', 'L.C.L.'),
    e.g. 'なかの' + 'L.C.L.' + 'に注意して！'. Such a chain is one text, the keywords written {L.C.L.};
    parts = [(code offset, "msg" or "key")] in order (the offset of the 0x01, or of the keyword's 0x02)."""
    labels = sorted((o, n.decode("latin-1")) for n, o in g.labels)
    li = 0
    cur_label = ""
    voice = ""
    face = ""
    last_str = None
    last_str_off = None
    out = []
    group = None          # [parts, texts, label, voice, face] of the box being collected
    state = None          # None, "msg" (last was a message), "key" (last was a keyword)

    def close():
        nonlocal group
        if group:
            parts, txt, label, v, f = group
            out.append((parts, "msg", "".join(txt), label, v, f))
        group = None

    for o, op, a in g.ins:
        while li < len(labels) and labels[li][0] <= o:
            cur_label = labels[li][1]
            li += 1
            face = ""
        if op == 0x02:
            last_str, last_str_off = a, o
            t = a.decode("cp932", "replace")
        elif op == 0x05:
            if a == 4106 and last_str is not None:
                if state is None:
                    close()
                    group = [[], [], cur_label, voice, face]
                    voice = ""
                group[0].append((last_str_off, "key"))
                group[1].append("{%s}" % last_str.decode("cp932"))
                state = "key"
                continue
            if a == 5664 and last_str is not None:
                voice = last_str.decode("latin-1")
            elif a == 5377 and last_str is not None and b"face" in last_str.lower():
                face = last_str.decode("latin-1").rsplit("\\", 1)[-1].split(".")[0].upper()
            elif a == 5378:
                face = ""
            if state is not None:
                close()
                state = None
            # a pushed Japanese string used by any other call (choices, menus)
            if last_str is not None and jp_chars(last_str.decode("cp932", "replace")):
                out.append(([(last_str_off, "str")], "str", last_str.decode("cp932", "replace"), cur_label, "", ""))
            last_str = None
        elif op == 0x01:
            if state == "key":
                group[0].append((o, "msg"))
                group[1].append(a.decode("cp932"))
                state = "msg"
            else:
                close()
                group = [[(o, "msg")], [a.decode("cp932")], cur_label, voice, face]
                voice = ""
                state = "msg"
        elif op in (0x07, 0x08, 0x09, 0x0A):
            if state is not None:
                close()
                state = None
    close()
    return out


def main():
    g = g2.G2(open(local_path("SOE.G2"), "rb").read())
    ids, by_text = {}, {}
    order = []
    nm = nc = 0
    for parts, kind, t, label, voice, face in texts(g):
        key = (kind, t, tuple(k for _, k in parts))
        if key in by_text:
            e = ids[by_text[key]]
            e["n"] += 1
            e["where"].append(parts)
            continue
        if kind == "msg":
            nm += 1
            i = "M%05d" % nm
        else:
            nc += 1
            i = "C%04d" % nc
        by_text[key] = i
        ids[i] = {"jp": t, "kind": kind, "label": label, "voice": voice, "face": face, "n": 1, "where": [parts]}
        order.append(i)
    os.makedirs(os.path.join(OUT, "batches"), exist_ok=True)
    json.dump(ids, open(os.path.join(OUT, "ids.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    # batches
    batches, cur, chars, last_label = [], [], 0, None
    for i in order:
        e = ids[i]
        if chars >= BATCH_CHARS and e["label"] != last_label:
            batches.append(cur)
            cur, chars = [], 0
        cur.append(i)
        chars += jp_chars(e["jp"])
        last_label = e["label"]
    if cur:
        batches.append(cur)
    for k, b in enumerate(batches, 1):
        with open(os.path.join(OUT, "batches", "%03d.tsv" % k), "w", encoding="utf-8", newline="\n") as f:
            f.write("id\tlabel\tface\tvoice\tjapanese\n")
            for i in b:
                e = ids[i]
                f.write("%s\t%s\t%s\t%s\t%s\n" % (i, e["label"], e["face"], e["voice"],
                                                  e["jp"].replace("\n", "\\n")))
    total = sum(jp_chars(e["jp"]) for e in ids.values())
    print(f"{nm} messages + {nc} strings = {len(ids)} ids, {total:,} Japanese characters, {len(batches)} batches")


if __name__ == "__main__":
    main()
