#!/usr/bin/env python3
"""
DATA.BIN = CRI CVM container ("CVMH", ROFSBLD Ver.1.52): a 0x1800-byte header, then a plain ISO9660 image
(2048-byte sectors, files in folders, no UDF). Adapted from the Ayanami project's cvm.py (root only) to walk
sub-folders: files are named by their path, e.g. "SOUND/VOICE.AFS", "SCRIPT/SOE.G2".

Header fields we keep in step (big-endian):
  0x020 u32  size of the whole CVM file
  0x808 u32  size of the whole CVM file - 0x80C  ("ZONE" record)
  0x834 u32  size of the ISO part (= whole - 0x1800)
Everything else in the header is copied unchanged.

DATA.BIN may be a file of its own or read straight from the disc image (the original .iso, read-only).

  cvm.py list   [IMAGE_OR_DATA.BIN]                    sector (in the ISO), size, path
  cvm.py get    OUTDIR [PATH ...] [--from IMAGE]       copy files out (no PATH = all), folders kept
  A replacement (apply) that fits in the file's sectors is written there (rest zero-filled); a bigger one goes
  after the end of the ISO and its old sectors are zero-filled. Directory record (both byte orders), ISO
  volume size and the header sizes are updated. No replacements = nothing changes.
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

HDR = 0x1800
SECTOR = 2048
DATA_LBA = 1003            # DATA.BIN's sector on the original disc


class Cvm:
    """A CVM in a file of its own (base 0) or inside a disc image (base = DATA.BIN's byte offset)."""
    def __init__(self, path=None, mode="rb", base=None, f=None):
        if f is None:
            from game import ORIGINAL
            path = path or ORIGINAL
            f = open(path, mode)
            if base is None:
                base = DATA_LBA * SECTOR if path.lower().endswith(".iso") else 0
        self.f = f
        self.base = base or 0

    def read(self, sector, count=1):
        self.f.seek(self.base + HDR + sector * SECTOR)
        return bytearray(self.f.read(count * SECTOR))

    def write(self, sector, data):
        self.f.seek(self.base + HDR + sector * SECTOR)
        self.f.write(data)

    def volume_end(self):
        return struct.unpack_from("<I", self.read(16), 80)[0]

    def files(self):
        """{PATH: (record sector, offset in that sector, lba, size)}, every file in every folder."""
        pvd = self.read(16)
        out = {}

        def walk(lba, size, prefix):
            for s in range((size + SECTOR - 1) // SECTOR):
                d = self.read(lba + s)
                pos = 0
                while pos < SECTOR and d[pos]:
                    n = d[pos]
                    nl = d[pos + 32]
                    name = d[pos + 33:pos + 33 + nl].decode("latin-1")
                    flb = struct.unpack_from("<I", d, pos + 2)[0]
                    fsz = struct.unpack_from("<I", d, pos + 10)[0]
                    if name not in ("\0", "\1"):
                        name = name.split(";")[0].upper()
                        if d[pos + 25] & 2:
                            walk(flb, fsz, prefix + name + "/")
                        else:
                            out[prefix + name] = (lba + s, pos, flb, fsz)
                    pos += n
        walk(struct.unpack_from("<I", pvd, 158)[0], struct.unpack_from("<I", pvd, 166)[0], "")
        return out

    def find(self, name, files=None):
        """A path, or a bare file name if it is unique."""
        files = files or self.files()
        name = name.upper().replace("\\", "/")
        if name in files:
            return name
        hits = [p for p in files if p.rsplit("/", 1)[-1] == name]
        if len(hits) != 1:
            raise KeyError(f"{name}: {len(hits)} matches")
        return hits[0]

    def get(self, name, files=None):
        files = files or self.files()
        _, _, lba, size = files[self.find(name, files)]
        return bytes(self.read(lba, (size + SECTOR - 1) // SECTOR)[:size])


def plan(c, repl):
    """Sectors the ISO part will have after apply(c, repl) (nothing written). repl: {path: bytes or file}."""
    files = c.files()
    end = c.volume_end()
    for name, data in repl.items():
        _, _, _, size = files[c.find(name, files)]
        n = len(data) if isinstance(data, (bytes, bytearray)) else os.path.getsize(data)
        if (n + SECTOR - 1) // SECTOR > (size + SECTOR - 1) // SECTOR:
            end += (n + SECTOR - 1) // SECTOR
    return end


def apply(c, repl, limit=None):
    """Write the replacements (path -> bytes or local file) into an open, writable CVM; return its new size
    in bytes. LIMIT = the most bytes the CVM may take (inside a disc image)."""
    files = c.files()
    pvd = c.read(16)
    end = struct.unpack_from("<I", pvd, 80)[0]          # ISO volume size in sectors
    if limit is not None and HDR + plan(c, repl) * SECTOR > limit:
        raise SystemExit(f"DATA.BIN would need {HDR + plan(c, repl) * SECTOR:,} bytes, only {limit:,} available")
    for name, src in repl.items():
        key = c.find(name, files)
        rs, ro, lba, size = files[key]
        data = bytes(src) if isinstance(src, (bytes, bytearray)) else open(src, "rb").read()
        have = (size + SECTOR - 1) // SECTOR
        need = (len(data) + SECTOR - 1) // SECTOR
        padded = data + bytes(need * SECTOR - len(data))
        if need <= have:
            c.write(lba, padded + bytes((have - need) * SECTOR))
            new = lba
        else:
            for s in range(lba, lba + have, 4096):
                c.write(s, bytes(min(4096, lba + have - s) * SECTOR))
            new = end
            c.write(new, padded)
            end += need
        rec = c.read(rs)
        struct.pack_into("<I", rec, ro + 2, new)
        struct.pack_into(">I", rec, ro + 6, new)
        struct.pack_into("<I", rec, ro + 10, len(data))
        struct.pack_into(">I", rec, ro + 14, len(data))
        c.write(rs, rec)
        files[key] = (rs, ro, new, len(data))
    struct.pack_into("<I", pvd, 80, end)
    struct.pack_into(">I", pvd, 84, end)
    c.write(16, pvd)
    total = HDR + end * SECTOR
    for off, val in ((0x20, total), (0x808, total - 0x80C), (0x834, total - HDR)):
        c.f.seek(c.base + off)
        c.f.write(struct.pack(">I", val))
    return total


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    cmd = argv[0]
    src = None
    if "--from" in argv:
        i = argv.index("--from")
        src = argv[i + 1]
        argv = argv[:i] + argv[i + 2:]
    if cmd == "list":
        c = Cvm(argv[1] if len(argv) > 1 else src)
        for name, (_, _, lba, size) in sorted(c.files().items(), key=lambda x: x[1][2]):
            print(f"{lba}\t{size}\t{name}")
    elif cmd == "get":
        c = Cvm(src)
        files = c.files()
        for name in [c.find(n, files) for n in argv[2:]] or sorted(files):
            dest = os.path.join(argv[1], *name.split("/"))
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            open(dest, "wb").write(c.get(name, files))
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
