#!/usr/bin/env python3
"""Copy the few original files the build reads out of the Redump image (read only):
work/disc/SLPM_665.69 + SYSTEM.CNF (disc files) and work/data/SOE.G2, SOE.G2M + FONT.PF (inside DATA.BIN).

  python -X utf8 -I tools/extract.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "ps2"))
import cvm  # noqa: E402
import isopatch  # noqa: E402
from game import ORIGINAL, local_path  # noqa: E402

SECTOR = 2048


def main():
    img = isopatch.Image(ORIGINAL)
    iso = img.iso_records()
    _, udf = img.udf()
    table = {k: (l, z) for l, z, k in isopatch._file_table(img, iso, udf)}
    for n in ("SLPM_665.69", "SYSTEM.CNF"):
        lba, size = table["/" + n]
        img.f.seek(lba * SECTOR)
        out = local_path(n)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        open(out, "wb").write(img.f.read(size))
        print(out, size)
    c = cvm.Cvm(ORIGINAL)
    files = c.files()
    for n in ("SOE.G2", "SOE.G2M", "FONT.PF"):
        d = c.get(c.find(n, files), files)
        out = local_path(n)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        open(out, "wb").write(d)
        print(out, len(d))
    return 0


if __name__ == "__main__":
    sys.exit(main())
