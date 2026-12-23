#!/usr/bin/env python3
"""
SPD pictures (1,265 files in DATA.BIN: faces, events, backgrounds, menus ...).

SPD file (little-endian): "SPD\\0", u32 file size, u32 chunk count, u32 0, then chunks of 16 bytes:
  {u32 type, u32 size, u32 offset, u32 0}. Type 1 = a TIM2 picture file (one or more pictures),
  type 2 = sprite table (rectangles of the picture used on screen; not decoded yet).
TIM2: "TIM2", u8 version, u8 format, u16 picture count, 8 bytes; pictures: {u32 total size, u32 clut size,
  u32 image size, u16 header size, u16 clut colours, u8 pict format, u8 mipmaps, u8 clut type, u8 image type,
  u16 width, u16 height, GsTex0 (8), GsTex1 (8), u32 GsRegs, u32 GsTexClut} + image + clut.
  Image types: 1 = 16-bit, 2 = 24-bit, 3 = 32-bit, 4 = 4-bit CLUT, 5 = 8-bit CLUT. Alpha 0x80 = opaque.

  python -X utf8 tools/spd.py info FILE...            chunks and pictures
  python -X utf8 tools/spd.py png FILE OUTDIR [--bright]   pictures as PNG
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def chunks(d):
    assert d[:4] == b"SPD\0", d[:4]
    n = struct.unpack_from("<I", d, 8)[0]
    return [struct.unpack_from("<4I", d, 16 + 16 * i)[:3] for i in range(n)]


def tim2_pictures(d, base=0):
    """[(header offset, dict)] of the pictures in the TIM2 at d[base:]."""
    assert d[base:base + 4] == b"TIM2", d[base:base + 4]
    count = struct.unpack_from("<H", d, base + 6)[0]
    fmt = d[base + 5]
    p = base + (0x80 if fmt == 1 else 0x10)
    out = []
    for _ in range(count):
        total, clut_size, img_size, hdr_size, clut_colors = struct.unpack_from("<IIIHH", d, p)
        pict_fmt, mip, clut_type, img_type = d[p + 0x10:p + 0x14]
        w, h = struct.unpack_from("<HH", d, p + 0x14)
        out.append((p, dict(total=total, clut_size=clut_size, img_size=img_size, hdr=hdr_size,
                            clut_colors=clut_colors, clut_type=clut_type, img_type=img_type, w=w, h=h,
                            img=p + hdr_size, clut=p + hdr_size + img_size)))
        p += total
    return out


def _clut(d, info):
    t = info["clut_type"] & 0x3F
    n = info["clut_colors"]
    o = info["clut"]
    cols = []
    for i in range(n):
        if t == 3:      # 32-bit
            cols.append(tuple(d[o + 4 * i:o + 4 * i + 4]))
        elif t == 2:    # 24-bit
            cols.append(tuple(d[o + 3 * i:o + 3 * i + 3]) + (0x80,))
        else:           # 16-bit
            v = struct.unpack_from("<H", d, o + 2 * i)[0]
            cols.append(((v & 31) << 3, ((v >> 5) & 31) << 3, ((v >> 10) & 31) << 3, 0x80 if v & 0x8000 else 0))
    if info["img_type"] == 5 and not info["clut_type"] & 0x80 and n >= 256:   # CSM1: swap 8-colour blocks
        sw = list(cols)
        for i in range(n):
            j = (i & ~0x18) | ((i & 0x08) << 1) | ((i & 0x10) >> 1)
            sw[i] = cols[j]
        cols = sw
    return cols


def rgba(d, info):
    """Picture as (w, h, bytes RGBA with alpha 0..0x80 as stored)."""
    w, h, t, o = info["w"], info["h"], info["img_type"], info["img"]
    n = w * h
    if t == 3:
        return w, h, bytes(d[o:o + 4 * n])
    out = bytearray(4 * n)
    if t == 2:
        for i in range(n):
            out[4 * i:4 * i + 3] = d[o + 3 * i:o + 3 * i + 3]
            out[4 * i + 3] = 0x80
    elif t == 1:
        for i in range(n):
            v = struct.unpack_from("<H", d, o + 2 * i)[0]
            out[4 * i:4 * i + 4] = bytes(((v & 31) << 3, ((v >> 5) & 31) << 3, ((v >> 10) & 31) << 3,
                                          0x80 if v & 0x8000 else 0))
    else:
        pal = _clut(d, info)
        for i in range(n):
            if t == 5:
                k = d[o + i]
            else:
                b = d[o + i // 2]
                k = b & 15 if i % 2 == 0 else b >> 4
            out[4 * i:4 * i + 4] = bytes(pal[k] if k < len(pal) else (0, 0, 0, 0))
    return w, h, bytes(out)


def pictures(d):
    """[(chunk index, picture index, info)] of every picture in an SPD file."""
    out = []
    for ci, (t, size, off) in enumerate(chunks(d)):
        if t == 1 and d[off:off + 4] == b"TIM2":
            for pi, (_, info) in enumerate(tim2_pictures(d, off)):
                out.append((ci, pi, info))
    return out


def to_image(d, info, bright=False):
    from PIL import Image
    w, h, px = rgba(d, info)
    a = bytearray(px)
    for i in range(3, len(a), 4):
        a[i] = min(255, a[i] * 2)
    if bright:
        for i in range(len(a)):
            if i % 4 != 3:
                a[i] = min(255, a[i] * 255 // 185)
    return Image.frombytes("RGBA", (w, h), bytes(a))


def sprites(d):
    """[(x0, y0, x1, y1)] screen rectangles of the sprites in the type-2 chunk(s), in order. Each sprite is a
    GS packet: after the tag 0x6D048007 come 4 vertices {i16 x, i16 y, u32}; sprite k shows picture k."""
    out = []
    for t, size, off in chunks(d):
        if t != 2:
            continue
        b = d[off:off + size]
        i = 0
        while True:
            i = b.find(bytes.fromhex("0780046d"), i)
            if i < 0:
                break
            vs = [struct.unpack_from("<hh", b, i + 4 + 8 * k) for k in range(4)]
            xs, ys = [v[0] for v in vs], [v[1] for v in vs]
            out.append((min(xs), min(ys), max(xs), max(ys)))
            i += 36
    return out


def compose(d):
    """Whole picture as an RGBA PIL image (alpha 0..255) put together from its tiles, plus the layout
    [(picture index, x, y)] (x, y relative to the top-left). Needs one sprite per picture of the same size."""
    from PIL import Image
    pics = pictures(d)
    sp = sprites(d)
    if len(sp) != len(pics) or any(x1 - x0 != i["w"] or y1 - y0 != i["h"] for (x0, y0, x1, y1), (_, _, i)
                                   in zip(sp, pics)):
        raise ValueError("sprites do not match the pictures")
    X, Y = min(s[0] for s in sp), min(s[1] for s in sp)
    W, H = max(s[2] for s in sp) - X, max(s[3] for s in sp) - Y
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    lay = []
    for k, ((x0, y0, _, _), (_, _, info)) in enumerate(zip(sp, pics)):
        im.paste(to_image(d, info), (x0 - X, y0 - Y))
        lay.append((k, x0 - X, y0 - Y))
    return im, lay


def write(d, im):
    """New SPD bytes: the composed picture im (RGBA, alpha 0..255; same size as compose's) written back into
    the 32-bit pictures (same size, nothing else changes)."""
    out = bytearray(d)
    pics = pictures(d)
    _, lay = compose(d)
    im = im.convert("RGBA")
    for k, x, y in lay:
        info = pics[k][2]
        if info["img_type"] != 3:
            raise ValueError("only 32-bit pictures can be written")
        w, h = info["w"], info["h"]
        px = bytearray(im.crop((x, y, x + w, y + h)).tobytes())
        for i in range(3, len(px), 4):
            px[i] = (px[i] + 1) // 2
        out[info["img"]:info["img"] + 4 * w * h] = px
    return bytes(out)


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    cmd = argv[0]
    if cmd == "info":
        for f in argv[1:]:
            d = open(f, "rb").read()
            print(f, [(t, size, off) for t, size, off in chunks(d)])
            for ci, pi, info in pictures(d):
                print("   chunk %d pic %d: %dx%d type %d clut %d/%d" % (ci, pi, info["w"], info["h"],
                      info["img_type"], info["clut_colors"], info["clut_type"]))
    elif cmd == "png":
        d = open(argv[1], "rb").read()
        os.makedirs(argv[2], exist_ok=True)
        base = os.path.basename(argv[1]).rsplit(".", 1)[0]
        for ci, pi, info in pictures(d):
            to_image(d, info, "--bright" in argv).save(os.path.join(argv[2], f"{base}_{ci}_{pi}.png"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
