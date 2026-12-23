r"""Burned-in Japanese captions in the story movies (SFD, MPEG-2, mostly 640x448 at 23.976 pictures a second, some 640x384 or 29.97/24/30 fps: read from each
movie's own header; ADX sound):
white serif text on black pictures ("松代 第2実験場", narration). They become English.

Method (as the Harlock/Gatchaman PS2 projects' moviefix.py): decode with ffmpeg, edit the pictures, encode
MPEG-2 again (closed GOPs, within the original's peak rate and buffer) and pour the new video into the payloads
of the original video packets, the rest zero-filled: pack headers, sound packets and sizes untouched, so the
file keeps its size and the sound its timing. Pictures are streamed (a movie does not fit in memory).

Caption = a picture that is almost all black with bright, grey-white pixels; consecutive caption pictures with
the same letter shape = one caption (fades in/out included: their brightness relative to the brightest picture
of the caption is kept for the English). The English is drawn in the same block (same alignment: left, right
or centred rows; same vertical centre), the Japanese is painted over with the black around it.

  python -X utf8 tools/moviecap.py scan [NAME ...]   -> work/movies/caps/NAME.json + NAME.jpg (captions)
  python -X utf8 tools/moviecap.py preview NAME DIR  -> edited peak pictures as PNG (needs script/movies.json)
script/movies.json: {"00": {"caps": ["Matsushiro Second Test Site", null, ...]}}: one per caption found by
scan, in order; null = leave as it is (not a caption, or no text to change). Optional "subs": [[start s,
end s, "English"], ...] = subtitles for spoken lines (no caption on screen), drawn at the bottom inside the
TV-safe area, white with a dark outline. Optional "boxes": [[start s, end s, [x0, y0, x1, y1], "English"], ...]
= captions over the footage (not on black): the box is painted black (soft 2-px edge) and the English drawn
in it (Times Bold, centred, as large as fits; "\n" = row break).
Used by tools/build.py: outputs(), build(ddir, odir).
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cvm  # noqa: E402
from game import ROOT  # noqa: E402

SPEC = os.path.join(ROOT, "script", "movies.json")
CAPS = os.path.join(ROOT, "work", "movies", "caps")
CACHE = os.path.join(ROOT, "work", "movcache")
SEQ = bytes([0, 0, 1, 0xB3])
FONT = r"C:\Windows\Fonts\timesbd.ttf"
W, H = 640, 448        # set per movie by setup()
FPS, RATE = 24000 / 1001, "24000/1001"
RATES = {1: (24000 / 1001, "24000/1001"), 2: (24.0, "24"), 3: (25.0, "25"), 4: (30000 / 1001, "30000/1001"),
         5: (30.0, "30")}


def setup(sfd):
    """size and picture rate of this movie (from its MPEG sequence header) into W, H, FPS, RATE."""
    global W, H, FPS, RATE
    o = sfd.find(SEQ)
    x = int.from_bytes(sfd[o + 4:o + 12], "big")
    W, H = x >> 52, (x >> 40) & 0xFFF
    FPS, RATE = RATES[(x >> 32) & 15]
LIT = 70               # letter pixel (luma)
BLACK = 28             # background pixel
SAFE_X = (40, 600)     # TV-safe columns for the English
_cvm = None


def disc():
    global _cvm
    if _cvm is None:
        _cvm = cvm.Cvm()
    return _cvm


def original(name):
    return disc().get(name.upper() + ".SFD")


def limits(sfd):
    o = sfd.find(SEQ)
    x = int.from_bytes(sfd[o + 4:o + 12], "big")
    w, h = x >> 52, (x >> 40) & 0xFFF
    rate = ((x >> 14) & 0x3FFFF) * 400
    vbv = ((x >> 3) & 0x3FF) * 16384
    return w, h, rate, vbv


def frames(path):
    """yield RGB pictures (H, W, 3) of the movie file at path."""
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", path, "-map", "0:v:0", "-fps_mode", "passthrough",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE,
                         stderr=subprocess.DEVNULL)
    n = W * H * 3
    try:
        while True:
            b = p.stdout.read(n)
            if len(b) < n:
                break
            yield np.frombuffer(b, np.uint8).reshape(H, W, 3)
    finally:
        if p.poll() is None:
            p.kill()
        p.stdout.close()
        p.wait()


def luma(f):
    return f[..., 0] * 0.299 + f[..., 1] * 0.587 + f[..., 2] * 0.114


def caption_mask(f):
    """bool letter mask if f looks like a caption picture (black with grey-white letters), else None."""
    y = luma(f)
    if (y < BLACK).mean() < 0.80:
        return None
    m = y > LIT
    if m.sum() < 60:
        return None
    sat = f.max(2).astype(np.int16) - f.min(2)
    if np.median(sat[m]) > 40:          # coloured: not a white caption
        return None
    return m


def small(m):
    return m.reshape(H // 8, 8, W // 8, 8).any((1, 3))


def scan(name, tmpdir):
    path = os.path.join(tmpdir, name + ".sfd")
    sfd = original(name)
    setup(sfd)
    open(path, "wb").write(sfd)
    ev, cur = [], None
    for i, f in enumerate(frames(path)):
        m = caption_mask(f)
        if m is not None:
            s = small(m)
            if cur is not None:
                inter, union = (s & cur["s"]).sum(), (s | cur["s"]).sum()
                if union and inter / union < 0.5 and not (s & ~cur["union"]).sum() < 0.15 * s.sum():
                    ev.append(cur)
                    cur = None
            lum = float(luma(f)[m].sum())
            if cur is None:
                cur = {"a": i, "b": i, "s": s, "union": s.copy(), "peak": i, "pl": lum, "pm": m, "lum": []}
            cur["b"] = i
            cur["union"] |= s
            cur["lum"].append(lum)
            if lum > cur["pl"]:
                cur["peak"], cur["pl"], cur["pm"], cur["s"] = i, lum, m, s
            elif s.sum() >= cur["s"].sum() * 0.8:
                cur["s"] = cur["s"]
        elif cur is not None:
            ev.append(cur)
            cur = None
    if cur is not None:
        ev.append(cur)
    out = []
    for e in ev:
        if e["b"] - e["a"] < 6:
            continue
        m = e["pm"]
        ys = np.nonzero(m.any(1))[0]
        xs = np.nonzero(m.any(0))[0]
        rows = []                                    # text rows: runs of lit rows, gaps >= 6 px split
        r0 = prev = ys[0]
        for y in ys[1:]:
            if y - prev > 6:
                rows.append((int(r0), int(prev) + 1))
                r0 = y
            prev = y
        rows.append((int(r0), int(prev) + 1))
        rows = [r for r in rows if r[1] - r[0] >= 8]
        if not rows:
            continue
        rx = []
        for y0, y1 in rows:
            c = np.nonzero(m[y0:y1].any(0))[0]
            rx.append((int(c.min()), int(c.max()) + 1))
        if len(rows) == 1:
            align = "c"
        else:
            ls = [a for a, _ in rx]
            rs = [b for _, b in rx]
            align = "l" if max(ls) - min(ls) <= 6 else "r" if max(rs) - min(rs) <= 6 else "c"
        out.append({"a": e["a"], "b": e["b"], "peak": e["peak"],
                    "box": [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1],
                    "rows": [[y0, y1, x0, x1] for (y0, y1), (x0, x1) in zip(rows, rx)], "align": align,
                    "rel": [round(v / e["pl"], 3) for v in e["lum"]]})
    return out, path


def grab(path, idx):
    """RGB pictures at the given indices."""
    want = set(idx)
    got = {}
    g = frames(path)
    for i, f in enumerate(g):
        if i in want:
            got[i] = f.copy()
            if len(got) == len(want):
                break
    g.close()
    return got


def scan_cmd(names):
    os.makedirs(CAPS, exist_ok=True)
    if not names:
        names = sorted(n[:-4] for n in disc().files() if n.endswith(".SFD"))
    with tempfile.TemporaryDirectory() as tmp:
        for name in names:
            ev, path = scan(name, tmp)
            json.dump(ev, open(os.path.join(CAPS, name + ".json"), "w"), indent=0)
            if ev:
                pics = grab(path, [e["peak"] for e in ev])
                cells = []
                for k, e in enumerate(ev):
                    x0, y0, x1, y1 = e["box"]
                    im = Image.fromarray(pics[e["peak"]][max(0, y0 - 6):y1 + 6, max(0, x0 - 6):x1 + 6])
                    cells.append((k, e, im))
                cw = max(c[2].width for c in cells) + 10
                hh = sum(c[2].height + 22 for c in cells)
                sh = Image.new("RGB", (max(cw, 300), hh), (40, 40, 60))
                dr = ImageDraw.Draw(sh)
                y = 0
                for k, e, im in cells:
                    dr.text((4, y + 4), "#%d  %.1f-%.1fs  align %s" % (k, e["a"] / FPS, e["b"] / FPS,
                                                                     e["align"]), fill=(255, 255, 0))
                    sh.paste(im, (5, y + 18))
                    y += im.height + 22
                sh.save(os.path.join(CAPS, name + ".jpg"), quality=85)
            os.remove(path)
            print(name, len(ev), "captions")


# ---------------------------------------------------------------- drawing the English

def wrap(text, font, width):
    words = text.split()
    rows, cur = [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if cur and font.getlength(t) > width:
            rows.append(cur)
            cur = w
        else:
            cur = t
    if cur:
        rows.append(cur)
    return rows


def layer(e, text):
    """alpha (H, W) float of the English for caption e (4x supersampled)."""
    rows_jp = e["rows"]
    rh = int(np.median([r[1] - r[0] for r in rows_jp]))
    x0, y0, x1, y1 = e["box"]
    S = 4
    size = max(14, int(rh * 1.05))
    if "\n" in text:
        forced = text.split("\n")
    else:
        forced = None
    while True:
        font = ImageFont.truetype(FONT, size * S)
        width = max(x1 - x0, int(len(text) and 0.62 * W))
        if e["align"] == "l":
            width = min(width, SAFE_X[1] - x0)
        elif e["align"] == "r":
            width = min(width, x1 - SAFE_X[0])
        else:
            width = min(width, SAFE_X[1] - SAFE_X[0])
        rows = forced or wrap(text, font, width * S)
        if all(font.getlength(r) <= (SAFE_X[1] - SAFE_X[0]) * S for r in rows) and \
                len(rows) * size * 1.25 <= max(y1 - y0 + 2 * rh, 4 * size) or size <= 14:
            break
        size -= 1
    lh = int(size * 1.3)
    total = lh * len(rows)
    cy = (y0 + y1) / 2
    top = cy - total / 2
    im = Image.new("L", (W * S, H * S), 0)
    dr = ImageDraw.Draw(im)
    asc = font.getbbox("Hg")[1]
    for k, r in enumerate(rows):
        wpx = font.getlength(r) / S
        if e["align"] == "l":
            x = x0
        elif e["align"] == "r":
            x = x1 - wpx
        else:
            x = (x0 + x1) / 2 - wpx / 2
        x = min(max(x, SAFE_X[0]), SAFE_X[1] - wpx)
        dr.text((x * S, (top + k * lh + (lh - size) / 2) * S - asc * 0), r, font=font, fill=255)
    return np.array(im.resize((W, H), Image.LANCZOS)).astype(np.float32) / 255


SUB_FONT = r"C:\Windows\Fonts\arialbd.ttf"


def sub_layer(text):
    """(letters, outline) alpha (H, W) of a spoken-line subtitle, bottom centre inside the TV-safe area."""
    S = 4
    font = ImageFont.truetype(SUB_FONT, 22 * S)
    rows = wrap(text, font, (SAFE_X[1] - SAFE_X[0]) * S)
    lh = 27
    top = H - 30 - lh * len(rows)
    a = Image.new("L", (W * S, H * S), 0)
    o = Image.new("L", (W * S, H * S), 0)
    for k, r in enumerate(rows):
        x = (W * S - font.getlength(r)) / 2
        y = (top + k * lh) * S
        ImageDraw.Draw(a).text((x, y), r, font=font, fill=255)
        ImageDraw.Draw(o).text((x, y), r, font=font, fill=255, stroke_width=3 * S, stroke_fill=255)
    return (np.array(a.resize((W, H), Image.LANCZOS)).astype(np.float32) / 255,
            np.array(o.resize((W, H), Image.LANCZOS)).astype(np.float32) / 255)


def box_layer(box, text):
    """(box alpha, letters alpha) (H, W) for a caption over the footage."""
    x0, y0, x1, y1 = box
    S = 4
    bw, bh = x1 - x0, y1 - y0
    forced = text.split("\n") if "\n" in text else None
    size = max(12, int(bh * 0.8))
    while True:
        font = ImageFont.truetype(FONT, size * S)
        rows = forced or wrap(text, font, (bw - 8) * S)
        lh = size * 1.2
        if (all(font.getlength(r) <= (bw - 8) * S for r in rows) and lh * len(rows) <= bh - 4) or size <= 12:
            break
        size -= 1
    a = Image.new("L", (W * S, H * S), 0)
    dr = ImageDraw.Draw(a)
    top = y0 + (bh - lh * len(rows)) / 2
    for k, r in enumerate(rows):
        dr.text(((x0 + x1) / 2 * S - font.getlength(r) / 2, (top + k * lh + (lh - size) / 2) * S), r,
                font=font, fill=255)
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).rectangle((x0, y0, x1 - 1, y1 - 1), fill=255)
    from PIL import ImageFilter
    m = m.filter(ImageFilter.GaussianBlur(1.2))
    return (np.array(m).astype(np.float32) / 255,
            np.array(a.resize((W, H), Image.LANCZOS)).astype(np.float32) / 255)


def _edit_boxes(stream, boxl):
    for i, f in enumerate(stream):
        for a, b, (lb, lt) in boxl:
            if a <= i <= b:
                g = f.astype(np.float32)
                g = g * (1 - lb[..., None])
                g = g * (1 - lt[..., None]) + 235 * lt[..., None]
                f = g.clip(0, 255).astype(np.uint8)
        yield f


def edit_stream(path, ev, caps, subs=(), boxes=()):
    """yield edited pictures of the movie."""
    subl = [(int(round(a * FPS)), int(round(b * FPS)), sub_layer(t)) for a, b, t in subs]
    boxl = [(int(round(a * FPS)), int(round(b * FPS)), box_layer(bx, t)) for a, b, bx, t in boxes]
    for f in _edit_subs(_edit_boxes(_edit_caps(path, ev, caps), boxl), subl):
        yield f


def _edit_subs(stream, subl):
    for i, f in enumerate(stream):
        for a, b, (lt, lo) in subl:
            if a <= i <= b:
                g = f.astype(np.float32)
                g = g * (1 - lo[..., None] * 0.85)
                g = g * (1 - lt[..., None]) + 240 * lt[..., None]
                f = g.clip(0, 255).astype(np.uint8)
        yield f


def _edit_caps(path, ev, caps):
    todo = []
    for e, t in zip(ev, caps):
        if t is not None:
            todo.append((e, layer(e, t)))
    k = 0
    for i, f in enumerate(frames(path)):
        while k < len(todo) and todo[k][0]["b"] < i:
            k += 1
        if k < len(todo) and todo[k][0]["a"] <= i <= todo[k][0]["b"]:
            e, a = todo[k]
            g = f.astype(np.float32)
            x0, y0, x1, y1 = e["box"]
            bx0, by0, bx1, by1 = max(0, x0 - 8), max(0, y0 - 8), min(W, x1 + 8), min(H, y1 + 8)
            reg = g[by0:by1, bx0:bx1]
            bg = np.median(reg[luma(reg) < BLACK], axis=0) if (luma(reg) < BLACK).any() else np.zeros(3)
            g[by0:by1, bx0:bx1] = bg
            rel = e["rel"][i - e["a"]]
            peak = 235.0
            g = g * (1 - a[..., None] * rel) + peak * a[..., None] * rel
            yield g.clip(0, 255).astype(np.uint8)
        else:
            yield f


def header_stats(sfd):
    """numbers in the CRI header packet (0xBF, at +0xA8, little-endian): (?, ?, ?, picture count, largest
    picture in bytes, average picture in bytes). The player sizes its picture buffer from the largest
    picture: a re-encoded movie with a bigger picture freezes (captures/t11-t13); keep every picture smaller."""
    import struct
    i = sfd.find(b"\x00\x00\x01\xbf")
    return struct.unpack_from("<6I", sfd, i + 0xA8)


def max_picture(es):
    pics = es_pictures(es)
    off = [q[0] for q in pics] + [len(es.rstrip(b"\x00"))]
    return max(off[k + 1] - off[k] for k in range(len(pics)))


def encode(stream, tmp, kbps, lim, buf=None):
    p = os.path.join(tmp, "out.m2v")
    rate, vbv = lim[2], min(lim[3], buf or lim[3])
    kbps = min(kbps, rate // 1000 - 50)
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (W, H),
                            "-r", RATE, "-i", "-", "-c:v", "mpeg2video", "-b:v", "%dk" % kbps,
                            "-maxrate", str(rate), "-bufsize", str(vbv), "-rc_init_occupancy", str(vbv * 3 // 4),
                            "-g", "15", "-bf", "2", "-flags", "+cgop", "-sc_threshold", "1000000000",
                            "-pix_fmt", "yuv420p", "-color_primaries", "smpte170m", "-color_trc", "smpte170m",
                            "-colorspace", "smpte170m", "-f", "mpeg2video", p], stdin=subprocess.PIPE)
    n = 0
    for f in stream:
        enc.stdin.write(f.tobytes())
        n += 1
    enc.stdin.close()
    enc.wait()
    return open(p, "rb").read(), n


def video_packets(sfd):
    """(payload start, payload end) of every video (0xE0) packet, in order."""
    out = []
    i = 0
    while True:
        i = sfd.find(b"\x00\x00\x01", i)
        if i < 0 or i + 6 > len(sfd):
            break
        sid = sfd[i + 3]
        if sid == 0xBA:
            i += 12 if (sfd[i + 4] >> 4) == 2 else 14 + (sfd[i + 13] & 7)
            continue
        if sid < 0xBB:
            i += 3
            continue
        ln = int.from_bytes(sfd[i + 4:i + 6], "big")
        if sid == 0xE0:
            j = i + 6
            if sfd[j] >> 6 == 2:
                j += 3 + sfd[j + 2]
            else:
                while sfd[j] == 0xFF:
                    j += 1
                if sfd[j] >> 6 == 1:
                    j += 2
                if sfd[j] >> 4 == 2:
                    j += 5
                elif sfd[j] >> 4 == 3:
                    j += 10
                else:
                    j += 1
            out.append((j, i + 6 + ln))
        i += 6 + ln
    return out


def _ts_read(b):
    return ((b[0] >> 1) & 7) << 30 | b[1] << 22 | (b[2] >> 1) << 15 | b[3] << 7 | b[4] >> 1


def _ts_bytes(prefix, v):
    v &= (1 << 33) - 1
    return bytes([(prefix << 4) | ((v >> 29) & 0x0E) | 1, (v >> 22) & 0xFF, ((v >> 14) & 0xFE) | 1,
                  (v >> 7) & 0xFF, ((v << 1) & 0xFE) | 1])


def video_packs(sfd):
    """every video (0xE0) packet: dict(start=header start i, end, std=bytes of the STD-buffer field or b"",
    pts, dts, pay=payload start). Packets are MPEG-1 system packets (the SFDs use no MPEG-2 PES)."""
    out = []
    i = 0
    while True:
        i = sfd.find(b"\x00\x00\x01", i)
        if i < 0 or i + 6 > len(sfd):
            break
        sid = sfd[i + 3]
        if sid == 0xBA:
            i += 12 if (sfd[i + 4] >> 4) == 2 else 14 + (sfd[i + 13] & 7)
            continue
        if sid < 0xBB:
            i += 3
            continue
        ln = int.from_bytes(sfd[i + 4:i + 6], "big")
        if sid == 0xE0:
            j = i + 6
            assert sfd[j] >> 6 != 2, "MPEG-2 PES header in an SFD"
            while sfd[j] == 0xFF:
                j += 1
            std = b""
            if sfd[j] >> 6 == 1:
                std = sfd[j:j + 2]
                j += 2
            t = sfd[j] >> 4
            pts = dts = None
            if t == 2:
                pts = _ts_read(sfd[j:j + 5])
                j += 5
            elif t == 3:
                pts, dts = _ts_read(sfd[j:j + 5]), _ts_read(sfd[j + 5:j + 10])
                j += 10
            else:
                j += 1
            out.append({"start": i, "end": i + 6 + ln, "std": std, "pts": pts, "dts": dts, "pay": j})
        i += 6 + ln
    return out


def es_pictures(es):
    """[(offset, picture type 1=I 2=P 3=B, display index)] in decode order."""
    out = []
    base = 0
    i = 0
    while True:
        i = es.find(b"\x00\x00\x01", i)
        if i < 0 or i + 6 > len(es):
            break
        c = es[i + 3]
        if c == 0xB8:
            base = len(out)
        elif c == 0x00:
            tref = es[i + 4] << 2 | es[i + 5] >> 6
            out.append((i, (es[i + 5] >> 3) & 7, base + tref))
        i += 4
    return out


def time_fit(sfd):
    """(a, b): the original's picture times PTS = a + b * display index (90 kHz), fitted on its own stamps."""
    packs = video_packs(sfd)
    es = b"".join(sfd[p["pay"]:p["end"]] for p in packs)
    pics = es_pictures(es)
    starts = [q[0] for q in pics]
    import bisect
    xs, ys = [], []
    pos = 0
    for p in packs:
        n = p["end"] - p["pay"]
        if p["pts"] is not None:
            k = bisect.bisect_left(starts, pos)
            if k < len(starts) and starts[k] < pos + n:
                xs.append(pics[k][2])
                ys.append(p["pts"])
        pos += n
    x, y = np.array(xs, float), np.array(ys, float)
    b, a = np.polyfit(x, y, 1)
    return a, b


def single_sequence(es):
    """ffmpeg repeats the sequence header (+ extensions) before every GOP; the game's movie player freezes at
    the second one (tested: captures/t11, t12). Keep only the first, as the original movies have, and end
    with a sequence end code like the originals."""
    first = es.find(SEQ)
    out = bytearray(es[:first + 4])
    i = first + 4
    while True:
        j = es.find(SEQ, i)
        if j < 0:
            out += es[i:]
            break
        out += es[i:j]
        k = es.find(b"\x00\x00\x01\xb8", j)         # drop up to the GOP header that follows
        i = k
    out = bytes(out).rstrip(b"\x00")
    if not out.endswith(b"\x00\x00\x01\xb7"):
        out += b"\x00\x00\x01\xb7"
    return out


def follow_original(orig_es, es, slack=4096):
    """pad the new stream with zero bytes (allowed before any start code) so that, picture by picture, its
    running byte count follows the original's. The player reads video and sound packets in file order; a
    video stream that uses fewer bytes than the original fills the player's video buffer, reading stops, the
    sound starves and the picture freezes (captures/t11-t15). Following the original keeps the buffers as
    the original's. Where the new stream is ahead of the original it is left as is."""
    op = [q[0] for q in es_pictures(orig_es)]
    np_ = [q[0] for q in es_pictures(es)]
    if len(op) != len(np_):
        raise ValueError("picture count differs")
    ends_o = op[1:] + [len(orig_es.rstrip(b"\x00"))]
    out = bytearray(es[:np_[0]])
    shift = op[0] - np_[0]
    if shift > 0:
        out = bytearray(bytes(shift)) + out      # zeros before the first start code? keep header first:
        out = bytearray(es[:np_[0]]) + bytearray(bytes(shift))
    ends_n = np_[1:] + [len(es)]
    for k in range(len(np_)):
        out += es[np_[k]:ends_n[k]]
        want = ends_o[k] - op[0] - slack + len(es[:np_[0]]) + max(shift, 0)
        if len(out) < want and k + 1 < len(np_):
            out += bytes(want - len(out))
    return bytes(out)


def rebuild(sfd, es):
    """pour the new video stream es into the original video packets (sizes untouched) and give every packet in
    which a picture starts the right time stamps (PTS, and DTS for I/P pictures), as the original has; the
    player times the pictures against the sound with them."""
    packs = video_packs(sfd)
    o = sfd.find(SEQ)
    es = single_sequence(es)
    orig_es = b"".join(sfd[q["pay"]:q["end"]] for q in packs)
    es = follow_original(orig_es, es)
    es = bytearray(es)
    es[es.find(SEQ) + 7] = sfd[o + 7]                 # same aspect / frame-rate code as the original
    es = bytes(es)
    a, b = time_fit(sfd)
    pics = es_pictures(es)
    import bisect
    starts = [q[0] for q in pics]
    out = bytearray(sfd)
    pos = 0
    for p in packs:
        room = p["end"] - (p["start"] + 6) - len(p["std"])
        k = bisect.bisect_left(starts, pos)
        ts = b"\x0f"
        if k < len(starts) and starts[k] < pos + room - 1:
            _, typ, disp = pics[k]
            pts = int(round(a + b * disp))
            dts = int(round(a + b * k))
            if typ != 3 and dts < pts:
                cand = _ts_bytes(3, pts) + _ts_bytes(1, dts)
            else:
                cand = _ts_bytes(2, pts)
            if starts[k] < pos + room - len(cand):
                ts = cand
        n = room - len(ts)
        chunk = es[pos:pos + n]
        chunk += bytes(n - len(chunk))
        h = p["start"] + 6
        out[h:p["end"]] = p["std"] + ts + chunk
        pos += n
    if pos < len(es):
        raise ValueError("new video %d bytes, room %d" % (len(es), pos))
    return bytes(out)


def count(path):
    return sum(1 for _ in frames(path))


def new_movie(name, caps, log=print, subs=(), boxes=()):
    sfd = original(name)
    setup(sfd)
    ev = json.load(open(os.path.join(CAPS, name + ".json")))
    if caps and len(ev) != len(caps):
        raise ValueError("%s: %d captions found, %d in script/movies.json" % (name, len(ev), len(caps)))
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "in.sfd")
        open(path, "wb").write(sfd)
        room = sum(b - a for a, b in video_packets(sfd)) - 10 * len(video_packets(sfd)) // 3
        n0 = count(path)
        kbps = int(room * 8 / (n0 / FPS) / 1000 * 0.93)
        cap = header_stats(sfd)[4] - 16                # largest picture the player expects
        buf = int(cap * 8 * 0.85)
        new = None
        for _ in range(10):
            es, n = encode(edit_stream(path, ev, caps, subs, boxes), tmp, kbps, limits(sfd), buf)
            mp = max_picture(es)
            if mp > cap:
                log("movie: %s largest picture %d > %d, retrying" % (name, mp, cap))
                buf = int(buf * 0.9)
                continue
            try:
                new = rebuild(sfd, es)
                break
            except ValueError:
                kbps = int(kbps * 0.92)
        if new is None:
            raise ValueError("%s: could not re-encode within the limits" % name)
        p2 = os.path.join(tmp, "new.sfd")
        open(p2, "wb").write(new)
        if count(p2) != n0:
            raise AssertionError("%s: re-encoded movie has %d pictures, original %d" % (name, count(p2), n0))
    return new, kbps


def spec():
    if not os.path.exists(SPEC):
        return {}
    return {k: v for k, v in json.load(open(SPEC, encoding="utf-8")).items()
            if not k.startswith("_") and (any(c is not None for c in v.get("caps", [])) or v.get("subs") or v.get("boxes"))}


def outputs():
    return [k + ".SFD" for k in spec()]


def build(ddir, odir=None, log=print):
    os.makedirs(CACHE, exist_ok=True)
    me = open(os.path.abspath(__file__), "rb").read()
    done = []
    for name, sp in spec().items():
        ev = open(os.path.join(CAPS, name + ".json"), "rb").read()
        key = hashlib.sha1(me + ev + json.dumps([sp.get("caps", []), sp.get("subs", []), sp.get("boxes", [])]).encode()).hexdigest()[:16]
        path = os.path.join(CACHE, "%s_%s.SFD" % (name, key))
        if not os.path.exists(path):
            for old in os.listdir(CACHE):
                if old.startswith(name + "_"):
                    os.remove(os.path.join(CACHE, old))
            new, kbps = new_movie(name, sp.get("caps", []), log, sp.get("subs", []), sp.get("boxes", []))
            open(path, "wb").write(new)
            log("movie: %s re-encoded at %d kbit/s" % (name, kbps))
        open(os.path.join(ddir, name + ".SFD"), "wb").write(open(path, "rb").read())
        done.append(name)
    return "%d movies" % len(done)


def preview(name, outdir):
    os.makedirs(outdir, exist_ok=True)
    sp = json.load(open(SPEC, encoding="utf-8"))[name]
    caps, subs, boxes = sp.get("caps", []), sp.get("subs", []), sp.get("boxes", [])
    ev = json.load(open(os.path.join(CAPS, name + ".json")))
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "in.sfd")
        sfd = original(name)
        setup(sfd)
        open(path, "wb").write(sfd)
        want = {e["peak"]: k for k, e in enumerate(ev)}
        for k, (a, b, t) in enumerate(subs):
            want[int((a + b) / 2 * FPS)] = "sub%02d" % k
        for k, (a, b, _, t) in enumerate(boxes):
            want[int((a + b) / 2 * FPS)] = "box%02d" % k
        for i, f in enumerate(edit_stream(path, ev, caps, subs, boxes)):
            if i in want:
                Image.fromarray(f).save(os.path.join(outdir, "%s_%s.png" % (name, want[i])))
    print(outdir)


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["scan"]:
        scan_cmd(a[1:])
    elif a[:1] == ["preview"]:
        preview(a[1], a[2])
    else:
        print(__doc__)
