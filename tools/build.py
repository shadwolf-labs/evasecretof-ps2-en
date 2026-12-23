#!/usr/bin/env python3
"""
Build the test disc test_j.iso from the original disc + our changed files.

  python -X utf8 -I tools/build.py [NAME=FILE ...]

  0. our steps write their results into work/build: (later) g2text.py (English script -> work/build/data/
     SOE.G2), elfpatch.py (program -> work/build/disc/SLPM_665.69), pictures, movies ...
     SOE_SKIP=text,elf,... leaves a step out.
  1. the original disc is copied to test_j.iso (the original is only read)
  2. DATA.BIN is patched inside test_j.iso (tools/cvm.py apply): every file in work/build/data/ (named as in
     DATA.BIN, e.g. SOE.G2) and NAME=FILE arguments. A file that grows goes after the end of the CVM. DATA.BIN
     is followed on the disc only by the small MODULES folder (~500 sectors) and ~10,250 empty sectors before
     the UDF anchor in the last sector: when DATA.BIN grows, the files after it are shifted up by as much
     (they are opened by name), and the image is made longer only if the empty sectors run out.
  3. files outside DATA.BIN (work/build/disc/*, e.g. SLPM_665.69) are written in place (must fit their sectors).
ISO9660 and UDF records are both updated (tools/ps2/isopatch.py helpers).
"""
import os
import shutil
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "ps2"))
import cvm  # noqa: E402
import isopatch  # noqa: E402
from game import ORIGINAL, TEST, ROOT  # noqa: E402

BUILD = os.path.join(ROOT, "work", "build")
SECTOR = 2048


def steps(skip):
    """Run our build steps (each writes into work/build). Imported here so a missing step never stops a build."""
    ddir, odir = os.path.join(BUILD, "data"), os.path.join(BUILD, "disc")
    os.makedirs(ddir, exist_ok=True)
    os.makedirs(odir, exist_ok=True)
    for name, mod, func in (("text", "g2text", "build"), ("savetitles", "g2mtext", "build"), ("elf", "elfpatch", "build"),
                            ("pics", "picedit", "build"), ("movies", "moviecap", "build")):
        # movies: NOT built by default (user 2026-12-22: no movie footage in the patch); SOE_MOVIES=1 builds them.
        # SOE_SKIP keeps a step's last outputs (as before); turned-off movies are removed (original movies).
        off = name == "movies" and os.environ.get("SOE_MOVIES") != "1"
        if name in skip and not off:
            continue
        m = __import__(mod) if os.path.exists(os.path.join(HERE, mod + ".py")) else None
        if m and hasattr(m, "outputs"):
            for f in m.outputs():
                for d in (ddir, odir):
                    if os.path.exists(os.path.join(d, f)):
                        os.remove(os.path.join(d, f))
        if m is None or off:
            continue
        print(f"{name}: {getattr(m, func)(ddir, odir)}")


def grow_tail(img, iso, udf, pstart, after_lba, grow):
    """Shift every file that starts at or after AFTER_LBA up by GROW sectors (last first). Keeps the UDF
    anchor in the last sector; makes the image longer only when needed. Returns the number of files moved."""
    table = isopatch._file_table(img, iso, udf)
    tail = sorted([(l, z, k) for l, z, k in table if l >= after_lba], reverse=True)
    last = img.sectors()
    anchor = img.read(last - 1)
    has_anchor = struct.unpack_from("<H", anchor, 0)[0] == 2
    files_end = max(l + (z + SECTOR - 1) // SECTOR for l, z, k in table)
    need_end = files_end + grow + (1 if has_anchor else 0)
    if need_end > last:                                   # extend the image (keep the anchor last)
        img.f.seek(need_end * SECTOR - 1)
        img.f.write(b"\0")
        if has_anchor:
            img.write(last - 1, bytes(SECTOR))
            struct.pack_into("<I", anchor, 12, need_end - 1)
            isopatch.fix_tag(anchor, 0)
            img.write(need_end - 1, anchor)
        pvd = img.read(16)
        struct.pack_into("<I", pvd, 80, need_end)
        struct.pack_into(">I", pvd, 84, need_end)
        img.write(16, pvd)
        for s in range(32, 80):
            b = img.read(s)
            tag = struct.unpack_from("<H", b, 0)[0]
            if tag == 5:
                struct.pack_into("<I", b, 192, need_end - pstart)
                isopatch.fix_tag(b, 0)
                img.write(s, b)
            elif tag == 9:
                n_parts = struct.unpack_from("<I", b, 72)[0]
                for k in range(n_parts):
                    struct.pack_into("<I", b, 80 + 4 * n_parts + 4 * k, need_end - pstart)
                isopatch.fix_tag(b, 0)
                img.write(s, b)
    for l, z, k in tail:
        n = (z + SECTOR - 1) // SECTOR
        isopatch._move(img, l, l + grow, n)
        isopatch._set_place(img, iso, udf, pstart, k, l + grow, z)
    if tail:   # zero the sectors the shifted files left (now inside DATA.BIN's new room)
        lo = min(l for l, _, _ in tail)
        for s in range(lo, lo + grow, 4096):
            img.write(s, bytes(min(4096, lo + grow - s) * SECTOR))
    return len(tail)


def main(argv):
    t0 = time.time()
    skip = set(os.environ.get("SOE_SKIP", "").split(","))
    steps(skip)
    ddir, odir = os.path.join(BUILD, "data"), os.path.join(BUILD, "disc")
    repl = {}
    for n in sorted(os.listdir(ddir)):
        repl[n.upper()] = os.path.join(ddir, n)
    for a in argv:
        n, p = a.split("=", 1)
        repl[n.upper()] = p
    shutil.copyfile(ORIGINAL, TEST)
    img = isopatch.Image(TEST)
    iso = img.iso_records()
    pstart, udf = img.udf()
    table = {k: (l, z) for l, z, k in isopatch._file_table(img, iso, udf)}
    dlba, dsize = table["/DATA.BIN"]
    c = cvm.Cvm(f=img.f, base=dlba * SECTOR)
    new_total = cvm.HDR + cvm.plan(c, repl) * SECTOR
    have = (dsize + SECTOR - 1) // SECTOR
    grow = (new_total + SECTOR - 1) // SECTOR - have
    moved = 0
    if grow > 0:
        moved = grow_tail(img, iso, udf, pstart, dlba + have, grow)
    total = cvm.apply(c, repl)
    isopatch._set_place(img, iso, udf, pstart, "/DATA.BIN", dlba, total)
    print(f"DATA.BIN: {len(repl)} files replaced ({', '.join(sorted(repl)) or '-'}), {total:,} bytes"
          + (f" (+{grow} sectors, {moved} later files shifted)" if grow > 0 else ""))
    table = {k: (l, z) for l, z, k in isopatch._file_table(img, iso, udf)}
    for n in sorted(os.listdir(odir)):
        key = "/" + n.upper()
        lba, size = table[key]
        data = open(os.path.join(odir, n), "rb").read()
        have = (size + SECTOR - 1) // SECTOR
        if len(data) > have * SECTOR:     # too big for its place: move it after the last file (blank the old)
            need = (len(data) + SECTOR - 1) // SECTOR
            files_end = max(l + (z + SECTOR - 1) // SECTOR for l, z, k in isopatch._file_table(img, iso, udf))
            grow_tail(img, iso, udf, pstart, files_end, need)
            img.write(lba, bytes(have * SECTOR))
            print(f"{n}: moved from sector {lba} to {files_end} (needs {need} sectors, had {have})")
            lba, have = files_end, need
        img.write(lba, data + bytes(have * SECTOR - len(data)))
        isopatch._set_place(img, iso, udf, pstart, key, lba, len(data))
        print(f"{n}: replaced ({len(data):,} bytes)")
    img.f.close()
    print(f"{TEST}: {os.path.getsize(TEST):,} bytes ({time.time() - t0:.0f} s)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
