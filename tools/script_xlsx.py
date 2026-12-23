r"""The whole script in one workbook: script/SecretEva_script.xlsx (not in git: game text).
Sheets: Script (every distinct text of SOE.G2: id, kind, label, speaker (face), voice, Japanese, English, uses),
Movies (caption cards in the story movies: movie, number, time, English), Pictures (script/pics.json, if any).

  python -X utf8 tools/script_xlsx.py
"""
import glob
import json
import os
import sys

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from game import ROOT  # noqa: E402

FACES = ["Shinji", "Rei", "Asuka", "Misato", "Ritsuko", "Kaji", "Hyuga", "Aoba", "Maya", "Gendo", "Fuyutsuki",
         "Kaworu", "Hitomi", "Suruga", "Katori", "Wakatake", "Hawk", "Porter", "Toji", "Kensuke", "Hikari",
         "Kenzaki"]


def speaker(face):
    if not face:
        return ""
    f = face.upper()
    tel = f.startswith("TFC")
    try:
        n = int(f[3:5] if tel else f[2:4])
    except ValueError:
        return face
    name = FACES[n] if n < len(FACES) else face
    return name + (" (phone)" if tel else "")


def load():
    en = {}
    for p in sorted(glob.glob(os.path.join(ROOT, "script", "en", "[0-9]*.json"))):
        en.update({k: v for k, v in json.load(open(p, encoding="utf-8")).items() if not k.startswith("_")})
    return en


def main():
    ids = json.load(open(os.path.join(ROOT, "script", "ids.json"), encoding="utf-8"))
    en = load()
    wb = Workbook()
    ws = wb.active
    ws.title = "Script"
    ws.append(["id", "kind", "label", "speaker (face)", "voice", "Japanese", "English", "uses"])
    for k, e in ids.items():
        ws.append([k, "message" if e["kind"] == "msg" else "choice/menu", e["label"], speaker(e.get("face")),
                   e.get("voice") or "", e["jp"], en.get(k) or "", e.get("n", 1)])
    sheets = [(ws, [9, 11, 14, 14, 7, 55, 65, 6])]
    mp = os.path.join(ROOT, "script", "movies.json")
    if os.path.exists(mp):
        ws2 = wb.create_sheet("Movies")
        ws2.append(["movie", "caption", "time (s)", "English"])
        for name, sp in json.load(open(mp, encoding="utf-8")).items():
            if name.startswith("_"):
                continue
            cp = os.path.join(ROOT, "work", "movies", "caps", name + ".json")
            ev = json.load(open(cp)) if os.path.exists(cp) else []
            for i, t in enumerate(sp["caps"]):
                tm = "%.1f" % (ev[i]["a"] / 23.976) if i < len(ev) else ""
                ws2.append([name, i, tm, t if t is not None else "(unchanged)"])
        sheets.append((ws2, [10, 8, 8, 70]))
    pp = os.path.join(ROOT, "script", "pics.json")
    if os.path.exists(pp):
        ws3 = wb.create_sheet("Pictures")
        ws3.append(["entry", "data"])
        for k, v in json.load(open(pp, encoding="utf-8")).items():
            ws3.append([k, json.dumps(v, ensure_ascii=False)[:2000]])
        sheets.append((ws3, [20, 120]))
    for s, widths in sheets:
        for i, w in enumerate(widths):
            s.column_dimensions[chr(65 + i)].width = w
        for c in s[1]:
            c.font = Font(bold=True)
        for row in s.iter_rows(min_row=2):
            for c in row:
                c.alignment = Alignment(wrap_text=True, vertical="top")
        s.freeze_panes = "A2"
    out = os.path.join(ROOT, "script", "SecretEva_script.xlsx")
    wb.save(out)
    done = sum(1 for k in ids if en.get(k) is not None)
    print(f"{out}: {len(ids)} script texts ({done} in English)")


if __name__ == "__main__":
    main()
