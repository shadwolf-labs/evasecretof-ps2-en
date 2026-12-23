"""Contact sheets of every SPD picture in DATA.BIN (read from the original disc, nothing extracted):
whole pictures put together from their tiles (pictures.json layout guess: the tiles as stored, side by side).
  python -X utf8 tools/spdsheets.py OUTDIR       -> OUTDIR/sheet_NNN.jpg + index.txt (sheet: files)
Each cell: the SPD's pictures pasted left to right (scaled to fit 300x225), name below."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cvm  # noqa: E402
import spd  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

CW, CH, COLS, ROWS = 300, 240, 6, 5


def cell(d):
    pics = spd.pictures(d)
    ims = [spd.to_image(d, info, True) for _, _, info in pics]
    w = sum(i.width for i in ims) + 2 * (len(ims) - 1)
    h = max(i.height for i in ims)
    W = Image.new("RGBA", (max(w, 1), max(h, 1)), (60, 60, 90, 255))
    x = 0
    for i in ims:
        W.paste(i, (x, 0), i)
        x += i.width + 2
    W.thumbnail((CW, CH - 15))
    return W


def main(out):
    os.makedirs(out, exist_ok=True)
    c = cvm.Cvm()
    fl = c.files()
    names = sorted(n for n in fl if n.endswith(".SPD"))
    per = COLS * ROWS
    idx = open(os.path.join(out, "index.txt"), "w", encoding="utf-8")
    for s in range(0, len(names), per):
        sheet = Image.new("RGB", (CW * COLS, CH * ROWS), (25, 25, 25))
        dr = ImageDraw.Draw(sheet)
        group = names[s:s + per]
        for k, n in enumerate(group):
            x, y = (k % COLS) * CW, (k // COLS) * CH
            try:
                im = cell(c.get(n, fl))
                sheet.paste(im, (x, y), im)
            except Exception as e:  # noqa: BLE001
                dr.text((x + 4, y + 20), "ERR %s" % e, fill=(255, 80, 80))
            dr.text((x + 4, y + CH - 14), n, fill=(255, 255, 0))
        sheet.save(os.path.join(out, "sheet_%03d.jpg" % (s // per)), quality=80)
        idx.write("sheet_%03d: %s\n" % (s // per, " ".join(group)))
        idx.flush()
    print(len(names), "files")


if __name__ == "__main__":
    main(sys.argv[1])
