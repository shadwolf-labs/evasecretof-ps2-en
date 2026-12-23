#!/usr/bin/env python3
"""
Pictures (SPD) with Japanese text redrawn in English. The English and the layout are in script/pics.json.

  python -X utf8 tools/picedit.py preview [NAME|PREFIX* ...]   before/after PNGs -> work/pics/preview/
  python -X utf8 tools/picedit.py list                         the SPD files this changes
  python -X utf8 tools/picedit.py build [DIR]                  edited SPDs -> DIR (default work/build/data)

tools/build.py calls outputs() and build(ddir, odir).

How a picture is edited: the original SPD is read from the original disc (read-only). Whole pictures are put
together from their tiles (spd.compose) and written back with spd.write; menu atlases whose sprites do not
match are edited tile by tile ("pic": k in an operation, k = picture index in the SPD). Each picture gets a
list of operations, either written out in pics.json ("pictures") or made by a group rule from a short entry
(place names, title cards, captions; see the "_about" notes in pics.json):
  erase:  fill (flat colour), rowcopy (copy one clean row down a box: horizontal gradients), copyref (copy from
          another picture or a cleaned donor), inpaint (letter mask = pixels far from a median-smoothed
          background, plus a ring; refilled by diffusion from the pixels around it)
  text:   English drawn 4x supersampled and scaled down; font, size, colour or gradient, outline, shadow and
          glow as sampled from the Japanese; it is shrunk or condensed to fit its box, never overflows.
"""
import json
import os
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import spd  # noqa: E402

ROOT = os.path.dirname(HERE)
JSON = os.path.join(ROOT, "script", "pics.json")
PREVIEW = os.path.join(ROOT, "work", "pics", "preview")
FONTS = r"C:\Windows\Fonts"
SS = 4                                   # supersampling

_cvm = None
_cache = {}


# ---------------------------------------------------------------- disc access
def original(name):
    """Bytes of NAME.SPD from the original disc (read only)."""
    global _cvm
    name = name.upper()
    if not name.endswith(".SPD"):
        name += ".SPD"
    if name not in _cache:
        import cvm
        if _cvm is None:
            c = cvm.Cvm()
            _cvm = (c, c.files())
        c, fl = _cvm
        _cache[name] = bytes(c.get(name, fl))
    return _cache[name]


def composed(name):
    return spd.compose(original(name))[0]


def tile(name, k):
    d = original(name)
    return spd.to_image(d, spd.pictures(d)[k][2])


# ---------------------------------------------------------------- data
def load():
    with open(JSON, encoding="utf-8") as f:
        return json.load(f)


def font(name, size):
    key = (name, size)
    if key not in _cache:
        p = name if os.path.isabs(name) else os.path.join(FONTS, name)
        _cache[key] = ImageFont.truetype(p, size)
    return _cache[key]


# ---------------------------------------------------------------- text
def _line_mask(text, fnt, stroke, track):
    """(fill, outer) L images of one line at SS scale, baseline at y = asc; plus ink x0 offset."""
    asc, desc = fnt.getmetrics()
    pad = stroke + 4 * SS
    if track:
        w = int(sum(fnt.getlength(ch) for ch in text) + track * SS * max(0, len(text) - 1)) + 1
    else:
        w = int(fnt.getlength(text)) + 1
    W, H = w + 2 * pad, asc + desc + 2 * pad
    out = []
    for sw in (0, stroke):
        im = Image.new("L", (W, H), 0)
        dr = ImageDraw.Draw(im)
        if track:
            x = pad
            for ch in text:
                dr.text((x, pad + asc), ch, font=fnt, fill=255, anchor="ls", stroke_width=sw, stroke_fill=255)
                x += fnt.getlength(ch) + track * SS
        else:
            dr.text((pad, pad + asc), text, font=fnt, fill=255, anchor="ls", stroke_width=sw, stroke_fill=255)
        out.append(im)
    return out[0], out[1], pad, pad + asc


def _bbox(im):
    b = im.getbbox()
    return b if b else (0, 0, 1, 1)


def layout(st, lines, bw, bh):
    """Render the lines in style st into a box of bw x bh (1x pixels). Returns dict with SS-scale fill and outer
    masks (block size), the block position inside the box (SS scale), size used, condense used."""
    size0 = st.get("size", 24)
    min_size = st.get("min_size", max(6, int(size0 * 0.55)))
    sx_min = st.get("condense", 0.82)            # first squeeze this far, then shrink
    sx_hard = st.get("condense_max", 0.62)
    lead = st.get("lead", 1.15)
    stroke = st.get("stroke", 0)
    track = st.get("track", 0)
    sizes = st.get("line_sizes")                 # per-line relative sizes (e.g. [1, 0.6])
    BW, BH = bw * SS, bh * SS
    size = size0
    sx = st.get("sx", 1.0)
    while True:
        res = _render_block(st, lines, size, sx, lead, stroke, track, sizes)
        w, h = res["ink"][2] - res["ink"][0], res["ink"][3] - res["ink"][1]
        fitw, fith = w <= BW, h <= BH
        if fitw and fith:
            break
        if not fitw and sx > sx_min + 1e-6 and fith:
            sx = max(sx_min, sx * BW / w * 0.995)
            continue
        if size > min_size:
            size = max(min_size, size - max(1, size // 25))
            continue
        if not fitw and sx > sx_hard + 1e-6:
            sx = max(sx_hard, sx * BW / w * 0.995)
            continue
        print(f"  warning: {lines!r} does not fit {bw}x{bh}", file=sys.stderr)
        break
    res["size"], res["sx"] = size, sx
    return res


def _render_block(st, lines, size, sx, lead, stroke, track, sizes):
    fname = st.get("font", "arialbd.ttf")
    align = st.get("align", "left")
    rows = []
    y = 0
    for i, ln in enumerate(lines):
        rel = sizes[i] if sizes and i < len(sizes) else 1.0
        fs = max(4, int(round(size * rel)))
        fnt = font(fname, fs * SS)
        sw = int(round(stroke * SS * (rel if st.get("stroke_scale") else 1)))
        f, o, pad, base = _line_mask(ln, fnt, sw, track)
        if sx != 1.0:
            nw = max(1, int(round(f.width * sx)))
            f, o = f.resize((nw, f.height), Image.LANCZOS), o.resize((nw, o.height), Image.LANCZOS)
        if i > 0:
            y += int(round(fs * SS * lead * st.get("gaps", [1] * 99)[i - 1])) if "gaps" in st else \
                int(round(fs * SS * lead))
        rows.append((f, o, base, y, fs))
    # block canvas: baselines at y (first baseline = 0)
    inks = [_bbox(o) for f, o, b, y, fs in rows]
    widths = [b[2] - b[0] for b in inks]
    W = max(widths)
    top = min(y - b + ink[1] for (f, o, b, y, fs), ink in zip(rows, inks))
    bot = max(y - b + ink[3] for (f, o, b, y, fs), ink in zip(rows, inks))
    H = bot - top
    aligns = list(st.get("aligns") or [])
    aligns += [aligns[-1] if aligns else align] * (len(rows) - len(aligns))
    indents = st.get("indents", [])
    if indents:
        W += int(round(max(indents) * SS))
    fill = Image.new("L", (W, H), 0)
    outer = Image.new("L", (W, H), 0)
    for li, ((f, o, b, y, fs), ink, a) in enumerate(zip(rows, inks, aligns)):
        iw = ink[2] - ink[0]
        x = 0 if a == "left" else (W - iw if a == "right" else (W - iw) // 2)
        x += int(round(indents[li] * SS)) if li < len(indents) else 0
        px, py = x - ink[0], y - b - top
        fill.paste(f, (px, py), f)
        outer.paste(o, (px, py), o)
    # cap/baseline reference for "baseline" vertical alignment: first baseline in block coords
    return {"fill": fill, "outer": outer, "ink": (0, 0, W, H), "base0": -top, "W": W, "H": H}


def _gradient(st, w, h):
    """RGB(A) colour image w x h for the fill."""
    g = st.get("gradient")
    if not g:
        c = tuple(st.get("color", [255, 255, 255]))
        return Image.new("RGB", (w, h), c[:3])
    stops = g["stops"]                         # [[pos 0..1, [r,g,b]], ...]
    n = w if g.get("dir", "x") == "x" else h
    t = np.linspace(0, 1, max(n, 1))
    cols = np.zeros((len(t), 3))
    ps = [s[0] for s in stops]
    for c in range(3):
        cols[:, c] = np.interp(t, ps, [s[1][c] for s in stops])
    if g.get("dir", "x") == "x":
        arr = np.repeat(cols[None, :, :], h, 0)
    else:
        arr = np.repeat(cols[:, None, :], w, 1)
    return Image.fromarray(arr.clip(0, 255).astype(np.uint8), "RGB")


def draw_text(im, op, styles):
    """Draw op["text"] (str with \\n or list) into op["box"] of im (RGBA, alpha 0..255), in place.
    Returns the ink box drawn (1x)."""
    st = dict(styles.get(op.get("style"), {})) if op.get("style") else {}
    st.update({k: v for k, v in op.items() if k not in ("op", "style", "box", "text")})
    lines = op["text"] if isinstance(op["text"], list) else op["text"].split("\n")
    x0, y0, x1, y1 = op["box"]
    bw, bh = x1 - x0, y1 - y0
    res = layout(st, lines, bw, bh)
    W, H = res["W"], res["H"]
    BW, BH = bw * SS, bh * SS
    align = st.get("align", "left")
    valign = st.get("valign", "middle")
    bx = 0 if align == "left" else (BW - W if align == "right" else (BW - W) // 2)
    if valign == "top":
        by = 0
    elif valign == "bottom":
        by = BH - H
    elif valign == "baseline":
        by = (st["baseline"] - y0) * SS - res["base0"]
        by = max(0, min(by, BH - H)) if st.get("clamp", True) else by
    else:
        by = (BH - H) // 2
    bx, by = int(bx) // SS * SS + int(bx) % SS, int(by)
    # canvas covering the box plus effect margin, SS scale, aligned to whole 1x pixels
    m = int(st.get("margin", 6))
    cw, ch = (bw + 2 * m) * SS, (bh + 2 * m) * SS
    def place(mask):
        c = Image.new("L", (cw, ch), 0)
        c.paste(mask, (bx + m * SS, by + m * SS))
        return c.resize((bw + 2 * m, bh + 2 * m), Image.BOX)
    fill = place(res["fill"])
    outer = place(res["outer"]) if st.get("stroke") else None
    ox, oy = x0 - m, y0 - m
    layers = []
    fb = fill.getbbox() or (0, 0, 1, 1)
    if st.get("glow"):
        gw = st["glow"]
        src = outer or fill
        gl = src.filter(ImageFilter.GaussianBlur(gw.get("radius", 2)))
        gl = gl.point(lambda v: min(255, int(v * gw.get("strength", 1.5))))
        layers.append((gl, gw["color"], gw.get("alpha", 255)))
    if st.get("shadow"):
        sh = st["shadow"]
        src = outer if (outer is not None and sh.get("of", "outer") == "outer") else fill
        dx, dy = sh.get("dx", 1), sh.get("dy", 1)
        s2 = Image.new("L", src.size, 0)
        s2.paste(src, (dx, dy))
        if sh.get("blur"):
            s2 = s2.filter(ImageFilter.GaussianBlur(sh["blur"]))
        layers.append((s2, sh["color"], sh.get("alpha", 255)))
    if outer is not None:
        layers.append((outer, st.get("stroke_color", [0, 0, 0]), st.get("stroke_alpha", 255)))
    # fill colour: gradient over the fill ink box
    col = Image.new("RGB", fill.size, (0, 0, 0))
    gw_, gh_ = fb[2] - fb[0], fb[3] - fb[1]
    col.paste(_gradient(st, gw_, gh_), (fb[0], fb[1]))
    layers.append((fill, col, st.get("alpha", 255)))
    region = im.crop((ox, oy, ox + fill.width, oy + fill.height))
    if st.get("tint"):                          # paint on a lit surface: multiply the picture by the tint
        r = np.array(region).astype(float)
        fm = fill.filter(ImageFilter.MaxFilter(2 * st["embolden"] + 1)) if st.get("embolden") else fill
        a = np.array(fm).astype(float)[..., None] / 255.0 * st.get("alpha", 255) / 255.0
        t = np.array(st["tint"], float)[None, None, :3]
        r[..., :3] = r[..., :3] * (1 - a + a * t)
        region = Image.fromarray(np.clip(r + 0.5, 0, 255).astype(np.uint8), "RGBA")
        layers = layers[:-1]
    for mask, color, alpha in layers:
        if isinstance(color, Image.Image):
            layer = color.convert("RGBA")
        else:
            layer = Image.new("RGBA", mask.size, tuple(color[:3]) + (255,))
        a = mask if alpha >= 255 else mask.point(lambda v: v * alpha // 255)
        layer.putalpha(a)
        region = Image.alpha_composite(region, layer)
    im.paste(region, (ox, oy))
    ib = fill.getbbox()
    return (ox + ib[0], oy + ib[1], ox + ib[2], oy + ib[3]) if ib else None


# ---------------------------------------------------------------- erasing
def _diffuse(arr, mask, iters=None):
    """Fill arr (H x W x C float) where mask is True from the surrounding pixels (multi-scale diffusion)."""
    H, W = mask.shape
    if not mask.any():
        return arr
    known = ~mask
    out = arr.copy()
    # coarse start: pyramid of averages of known pixels
    def coarse(a, k, lev):
        if lev == 0 or min(a.shape[:2]) < 4:
            s = (a * k[..., None]).sum((0, 1)) / max(k.sum(), 1)
            return np.broadcast_to(s, a.shape).copy()
        h2, w2 = (a.shape[0] + 1) // 2, (a.shape[1] + 1) // 2
        ap = np.zeros((h2 * 2, w2 * 2, a.shape[2]))
        kp = np.zeros((h2 * 2, w2 * 2))
        ap[:a.shape[0], :a.shape[1]] = a * k[..., None]
        kp[:a.shape[0], :a.shape[1]] = k
        sa = ap.reshape(h2, 2, w2, 2, -1).sum((1, 3))
        sk = kp.reshape(h2, 2, w2, 2).sum((1, 3))
        small = np.where(sk[..., None] > 0, sa / np.maximum(sk, 1)[..., None], 0)
        small_k = sk > 0
        filled = coarse(small, small_k, lev - 1)
        small = np.where(small_k[..., None], small, filled)
        up = small.repeat(2, 0).repeat(2, 1)[:a.shape[0], :a.shape[1]]
        return up
    init = coarse(out, known.astype(float), 6)
    out[mask] = init[mask]
    n = iters or int(min(400, 30 + 4 * max(H, W)))
    for _ in range(n):
        p = np.pad(out, ((1, 1), (1, 1), (0, 0)), mode="edge")
        avg = (p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:]) / 4
        out[mask] = avg[mask]
    return out


def _box_blur(a, r, n=3):
    """Approximate Gaussian blur of a 2-D float array (n box passes of radius r)."""
    for _ in range(n):
        for ax in (0, 1):
            p = np.pad(a, [(r + 1, r) if i == ax else (0, 0) for i in (0, 1)], mode="edge")
            c = np.cumsum(p, axis=ax)
            a = (np.take(c, range(2 * r + 1, c.shape[ax]), axis=ax) - np.take(c, range(0, c.shape[ax] - 2 * r - 1), axis=ax)) / (2 * r + 1)
    return a


def _dilate(m, r):
    if r <= 0:
        return m
    im = Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(2 * r + 1))
    return np.array(im) > 0


def text_mask(region, op):
    """Letter mask in a region (RGBA array): pixels far from a median-smoothed background, or matching
    op['colors'] (list of [r,g,b] within op['tol'])."""
    m = _text_mask(region, op)
    if "rbox" in op:                          # only inside a rotated rectangle (see rotated_inside)
        x0, y0 = op["box"][:2]
        m &= rotated_inside(op, m.shape, x0, y0)
    r = op.get("open", 0)                    # drop strokes thinner than 2r+1 px (outlines, paper edges)
    if r:
        im = Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(2 * r + 1))
        seed = _dilate(np.array(im) > 0, r) & m
        for _i in range(300):                # grow back to the whole letters that contain a thick part
            nxt = _dilate(seed, 1) & m
            if (nxt == seed).all():
                break
            seed = nxt
        m = seed
    return m


def rotated_inside(op, shape, x0=0, y0=0):
    """Bool array (shape) of the pixels, offset by (x0, y0), that lie in op['rbox'] (x0, y0, x1, y1) after
    the picture is turned back by op['angle'] degrees (counter-clockwise on screen) about op['center']."""
    cx, cy = op["center"]
    t = np.radians(op["angle"])
    yy, xx = np.mgrid[0:shape[0], 0:shape[1]]
    dx, dy = xx + x0 - cx, yy + y0 - cy
    ux = cx + dx * np.cos(t) - dy * np.sin(t)
    uy = cy + dx * np.sin(t) + dy * np.cos(t)
    bx0, by0, bx1, by1 = op["rbox"]
    return (ux >= bx0) & (ux < bx1) & (uy >= by0) & (uy < by1)


def rtext(im, op, styles):
    """Text on a turned page: draw it level (box in the level frame), then turn it by op['angle'] degrees
    (counter-clockwise) about op['center'] and lay it over the picture."""
    canvas = Image.new("RGBA", im.size, (0, 0, 0, 0))
    o = dict(op)
    o["op"] = "text"
    draw_text(canvas, o, styles)
    canvas = canvas.rotate(op["angle"], center=tuple(op["center"]), resample=Image.BICUBIC)
    im.alpha_composite(canvas)


def _text_mask(region, op):
    a = region.astype(float)
    if op.get("mask") == "all":
        return np.ones(a.shape[:2], bool)
    if op.get("mask") == "dark":             # pixels darker than thr (max channel)
        m = a[..., :3].max(-1) < op.get("thr", 90)
        if "max_sat" in op:                  # grey/black only (leave coloured ink such as red stamps)
            m &= a[..., :3].max(-1) - a[..., :3].min(-1) < op["max_sat"]
        return m
    if op.get("mask") == "red":              # reddish paint: R exceeds G and B by more than thr
        return a[..., 0] - a[..., 1:3].max(-1) > op.get("thr", 40)
    if op.get("mask") == "redrel":           # redder than the median-smoothed surroundings (paint in mixed light)
        r = a[..., 0] - a[..., 1:3].max(-1)
        r8 = np.clip(r + 128, 0, 255).astype(np.uint8)
        bg = np.array(Image.fromarray(r8).filter(ImageFilter.MedianFilter(op.get("bgsize", 31) | 1))) - 128.0
        return (r - bg > op.get("thr", 8)) | (r > op.get("abs_thr", 999))
    if "colors" in op:
        tol = op.get("tol", 40)
        m = np.zeros(a.shape[:2], bool)
        for c in op["colors"]:
            m |= np.abs(a[..., :3] - np.array(c[:3], float)).max(-1) <= tol
        return m
    if "bg" in op:
        tol = op.get("thr", 24)
        return np.abs(a[..., :3] - np.array(op["bg"][:3], float)).max(-1) > tol
    k = op.get("bgsize", 15) | 1
    sm = np.array(Image.fromarray(region.astype(np.uint8), "RGBA").filter(ImageFilter.MedianFilter(k))).astype(float)
    d = np.abs(a - sm)
    d[..., 3] *= 0.5
    return d.max(-1) > op.get("thr", 28)


def sample_colors(im, box):
    """(fill RGBA, outline RGBA) of the letters in box: most common colour of the brightest and of the darkest
    well-opaque pixels."""
    x0, y0, x1, y1 = box
    full = np.array(im).astype(int)
    a = full[y0:y1, x0:x1].reshape(-1, 4)
    ring = np.concatenate([full[y0, x0:x1], full[y1 - 1, x0:x1], full[y0:y1, x0], full[y0:y1, x1 - 1]])
    bg = np.median(ring, 0)
    if bg[3] > 200:                              # opaque background: letters = pixels unlike it
        a = a[np.abs(a[:, :3] - bg[:3]).max(1) > 40]
        if not len(a):
            return None, None
    amax = a[:, 3].max()
    p = a[a[:, 3] >= max(8, int(amax * 0.6))]
    if not len(p):
        return None, None
    lum = p[:, :3].mean(1)
    order = np.argsort(lum)
    n = len(p)
    def mode(rows):
        q = (rows // 8) * 8
        keys, inv, cnt = np.unique(q, axis=0, return_inverse=True, return_counts=True)
        k = cnt.argmax()
        sel = rows[np.asarray(inv).ravel() == k]
        return [int(v) for v in np.median(sel, 0)]
    dark = mode(p[order[:max(1, n // 4)]])
    bright = mode(p[order[-max(1, n * 35 // 100):]])
    return bright, dark


def relabel(im, op, styles, refs):
    """Replace a label: sample its colours, erase it (transparent background -> alpha 0, otherwise refill),
    draw the English in op's style with the sampled colours (unless given)."""
    box = op["box"]
    fill, outline = sample_colors(im, op.get("sample", box))
    x0, y0, x1, y1 = box
    arr = np.array(im)
    ring = np.concatenate([arr[y0, x0:x1], arr[y1 - 1, x0:x1], arr[y0:y1, x0], arr[y0:y1, x1 - 1]])
    e = dict(op.get("erase", {}))
    e.setdefault("box", op.get("erase_box", box))
    if "op" not in e:
        if ring[:, 3].mean() < 12:
            e["op"], e["color"] = "fill", [int(v) for v in arr[y0, x0, :3]] + [0]
        else:
            e["op"] = "inpaint"
    erase(im, e, refs)
    t = {k: v for k, v in op.items() if k not in ("op", "erase", "erase_box", "sample", "pic")}
    t["op"] = "text"
    t["box"] = op.get("text_box", box)
    st = styles.get(op.get("style"), {})
    if fill and "color" not in op and "gradient" not in op and "color" not in st:
        t["color"] = fill[:3]
        if fill[3] < 250 and "alpha" not in op:
            t["alpha"] = fill[3]
    if outline and "stroke_color" not in op and "stroke_color" not in st and (op.get("stroke") or st.get("stroke")):
        t["stroke_color"] = outline[:3]
        if outline[3] < 250 and "stroke_alpha" not in op:
            t["stroke_alpha"] = outline[3]
    draw_text(im, t, styles)


def erase(im, op, refs):
    """Erase in place. im: RGBA PIL image (alpha 0..255)."""
    x0, y0, x1, y1 = op["box"]
    arr = np.array(im).astype(float)
    kind = op["op"]
    if kind == "fill":
        arr[y0:y1, x0:x1] = op.get("color", [0, 0, 0, 255])
    elif kind == "clear":                       # fully transparent, colour kept
        arr[y0:y1, x0:x1, 3] = 0
    elif kind == "rowcopy":
        ry = op["row"]
        arr[y0:y1, x0:x1] = arr[ry, x0:x1][None]
    elif kind == "hlerp":                       # each row: straight blend from the pixel left of the box to the one right of it
        t = np.linspace(0, 1, x1 - x0 + 2)[1:-1][None, :, None]
        arr[y0:y1, x0:x1] = arr[y0:y1, x0 - 1][:, None] * (1 - t) + arr[y0:y1, x1][:, None] * t
    elif kind == "colcopy":
        rx = op["col"]
        arr[y0:y1, x0:x1] = arr[y0:y1, rx][:, None]
    elif kind == "copyref":
        ref = np.array(refs(op["ref"])).astype(float)
        dx, dy = op.get("from", [x0, y0])
        arr[y0:y1, x0:x1] = ref[dy:dy + (y1 - y0), dx:dx + (x1 - x0)]
    elif kind == "unpaint":
        # red paint over a grey wall keeps the red channel and darkens green/blue: rebuild green/blue from red
        # with the wall's local green/red and blue/red ratios (the wall's grain survives in the red channel)
        reg = arr[y0:y1, x0:x1]
        m = _dilate(text_mask(reg, op), op.get("ring", 1))
        R = np.maximum(reg[..., 0], 4.0)
        w = (~m).astype(float)
        def bgfill(v):                          # local average of v over the unpainted pixels
            out, done = np.zeros_like(v), np.zeros(v.shape, bool)
            for rad in (6, 16, 40, 100):
                ww = _box_blur(w, rad)
                est = _box_blur(v * w, rad) / np.maximum(ww, 1e-6)
                ok = (ww > 0.08) & ~done
                out[ok] = est[ok]
                done |= ok
            out[~done] = (v * w).sum() / max(w.sum(), 1)
            return out
        Rbg = bgfill(R)
        k = float(np.median(R[m] / np.maximum(Rbg[m], 1)))     # how much the paint darkens red, too
        R = np.where(m, R / max(min(k, 1.0), 0.5), R)
        if op.get("edge_fix", 0):               # paint edges that stay much darker than the wall: wall level
            R = np.where(m & (R < Rbg * (1 - op["edge_fix"])), Rbg * (1 - op["edge_fix"] / 2), R)
        reg[..., 0] = np.minimum(R, 255)
        for c in (1, 2):
            ratio = reg[..., c] / R
            bg = bgfill(ratio)
            reg[..., c] = np.where(m, R * bg, reg[..., c])
        arr[y0:y1, x0:x1] = reg
    elif kind == "maskfill":
        # letter pixels (by colour) set to a flat colour; straight frame lines running through the box are kept
        reg = arr[y0:y1, x0:x1]
        m = text_mask(reg, op)
        lines = np.zeros_like(m)
        if op.get("protect_lines", True):        # frame lines: long runs in the outer 3 px of the box
            h, w = m.shape
            for yy in list(range(min(3, h))) + list(range(max(0, h - 3), h)):
                if m[yy].sum() > 0.5 * w:
                    lines[yy] = m[yy]
            for xx in list(range(min(3, w))) + list(range(max(0, w - 3), w)):
                if m[:, xx].sum() > 0.6 * h:
                    lines[:, xx] |= m[:, xx]
        m = _dilate(m & ~lines, op.get("ring", 1)) & ~lines
        reg[m] = op.get("color", [0, 0, 0, 255])
    elif kind == "fit":
        # smooth background model (plane, or quadratic with deg 2) fitted robustly to the box and a margin
        # around it; letters and lines are left out as outliers. The box (or only its letter pixels) is
        # refilled from the model.
        pad = op.get("pad", 4)
        X0, Y0 = max(0, x0 - pad), max(0, y0 - pad)
        X1, Y1 = min(arr.shape[1], x1 + pad), min(arr.shape[0], y1 + pad)
        reg = arr[Y0:Y1, X0:X1].reshape(-1, 4)
        yy, xx = np.mgrid[Y0:Y1, X0:X1]
        xs, ys = (xx.ravel() - x0) / 32.0, (yy.ravel() - y0) / 32.0
        cols = [np.ones_like(xs), xs, ys]
        if op.get("deg", 1) >= 2:
            cols += [xs * xs, ys * ys, xs * ys]
        M = np.stack(cols, 1)
        base = np.ones(len(reg), bool)
        if "only" in op:                         # sample only pixels close to this colour
            base &= np.abs(reg[:, :3] - np.array(op["only"][:3])).max(1) < op.get("only_tol", 40)
        if "only_alpha" in op:                   # sample only pixels of the background's alpha
            base &= np.abs(reg[:, 3] - op["only_alpha"]) <= 2
        ok = base.copy()
        for _ in range(5):
            coef, *_r = np.linalg.lstsq(M[ok], reg[ok], rcond=None)
            res = np.abs(M @ coef - reg).max(1)
            thr = max(op.get("thr", 12), np.percentile(res[ok], 50) * 2.5)
            ok = base & (res < thr)
        model = (M @ coef).reshape(Y1 - Y0, X1 - X0, 4)
        sub = model[y0 - Y0:y1 - Y0, x0 - X0:x1 - X0]
        if op.get("mask", "all") == "all":
            arr[y0:y1, x0:x1] = sub
        else:
            r = res.reshape(Y1 - Y0, X1 - X0)[y0 - Y0:y1 - Y0, x0 - X0:x1 - X0] > thr
            r = _dilate(r, op.get("ring", 1))
            arr[y0:y1, x0:x1][r] = sub[r]
    elif kind == "inpaint":
        reg = arr[y0:y1, x0:x1]
        m = text_mask(reg, op)
        m = _dilate(m, op.get("ring", 1))
        if "keep" in op:                         # never touch these sub-boxes (relative to the picture)
            for kx0, ky0, kx1, ky1 in op["keep"]:
                m[max(0, ky0 - y0):max(0, ky1 - y0), max(0, kx0 - x0):max(0, kx1 - x0)] = False
        if op.get("mask") == "all":
            # fill the whole box from its border: pad with a 1-px frame of known pixels
            X0, Y0, X1, Y1 = max(0, x0 - 1), max(0, y0 - 1), min(arr.shape[1], x1 + 1), min(arr.shape[0], y1 + 1)
            reg2 = arr[Y0:Y1, X0:X1]
            m2 = np.zeros(reg2.shape[:2], bool)
            m2[y0 - Y0:y1 - Y0, x0 - X0:x1 - X0] = True
            arr[Y0:Y1, X0:X1] = _diffuse(reg2, m2)
        else:
            if op.get("fill") == "fit":         # smooth gradients: quadratic model of the known pixels
                yy, xx = np.mgrid[0:y1 - y0, 0:x1 - x0]
                xs, ys = xx.ravel() / 32.0, yy.ravel() / 32.0
                M = np.stack([np.ones_like(xs), xs, ys, xs * xs, ys * ys, xs * ys], 1)
                k = ~m
                if op.get("mask") == "dark":         # samples: paper only (not other dark print)
                    k &= reg[..., :3].max(-1) >= op.get("thr", 90) + 20
                if "rbox" in op:                     # ... and near the turned rectangle
                    g = dict(op, rbox=[op["rbox"][0] - 14, op["rbox"][1] - 14, op["rbox"][2] + 14, op["rbox"][3] + 14])
                    k &= rotated_inside(g, k.shape, x0, y0)
                k = k.ravel()
                coef, *_r = np.linalg.lstsq(M[k], reg.reshape(-1, 4)[k], rcond=None)
                model = (M @ coef).reshape(reg.shape)
                reg = reg.copy()
                reg[m] = model[m]
                arr[y0:y1, x0:x1] = reg
            else:
                arr[y0:y1, x0:x1] = _diffuse(reg, m)
    else:
        raise ValueError(kind)
    im.paste(Image.fromarray(arr.round().clip(0, 255).astype(np.uint8), "RGBA"))


# ---------------------------------------------------------------- group rules
_derived = {}


def tag_mode_rgb(data):
    """Per-pixel most common RGB of the TAG band over all place tags (the hex pattern without letters)."""
    if "tagmode" not in _derived:
        names = [f"TAG_{n}{s}" for n in data["places"] if data["places"][n].get("tag", True) for s in "ABF"]
        stack = np.stack([np.array(composed(n)) for n in names]).astype(np.int32)
        key = (stack[..., 0] << 16) | (stack[..., 1] << 8) | stack[..., 2]
        N, H, W = key.shape
        out = key[0].astype(np.int64).copy()
        known = np.ones((H, W), bool)
        # the band itself is never more than ~170 alpha: samples above that are letters or their outline
        for y in range(30, 78):
            for x in range(W):
                ok = stack[:, y, x, 3] < 190
                if ok.sum() < 5:
                    known[y, x] = False
                    continue
                v, c = np.unique(key[ok, y, x], return_counts=True)
                out[y, x] = v[c.argmax()]
        rgb = np.stack([(out >> 16) & 255, (out >> 8) & 255, out & 255], -1)
        # where every name has letters, take the hex pattern from one period (112 px) to the left
        for y, x in zip(*np.nonzero(~known)):
            for p in (112, 224, 336):
                if x - p >= 0 and known[y, x - p]:
                    rgb[y, x] = rgb[y, x - p]
                    break
        _derived["tagmode"] = rgb
    return _derived["tagmode"]


def tag_clean(data, num):
    """TAG_numA picture with its letters removed: RGB = the band's pattern, alpha refilled (diffusion)."""
    key = "tagclean" + num
    if key not in _derived:
        rgbm = tag_mode_rgb(data)
        a = np.array(composed(f"TAG_{num}A")).astype(float)
        diff = np.abs(a[..., :3] - rgbm).max(-1) > 6
        diff[:30] = False
        diff[78:] = False
        m = _dilate(diff, 2)
        m[:30] = False
        m[78:] = False
        line = rgbm.max(-1) > 20
        alpha = a[..., 3:4].copy()
        known_line = line & ~m
        # line pixels carry a little more alpha: fill from plain pixels only, then add the line boost
        ratio = np.median(alpha[known_line & (alpha[..., 0] > 100), 0] /
                          np.maximum(1, _diffuse(alpha, line)[known_line & (alpha[..., 0] > 100), 0])) \
            if (known_line & (alpha[..., 0] > 100)).any() else 1.15
        filled = _diffuse(alpha, m | line)
        filled[line] *= ratio
        alpha = np.where(m[..., None], filled, alpha)
        out = np.concatenate([np.where(m[..., None], rgbm, a[..., :3]), alpha], -1)
        _derived[key] = Image.fromarray(out.round().clip(0, 255).astype(np.uint8), "RGBA")
    return _derived[key]


def tag_left(num):
    """Left edge of the original letters of TAG_numA."""
    a = np.array(composed(f"TAG_{num}A")).astype(int)
    m = (a[..., 1] - a[..., 0] > 40)[30:78]
    xs = np.nonzero(m.any(0))[0]
    return int(xs.min()) if len(xs) else 600


def ops_for(name, data):
    """(ops, kind) for picture NAME, or None."""
    S = data["styles"]
    pics = data.get("pictures", {})
    if name in pics:
        return pics[name]["ops"], pics[name].get("kind", "compose")
    places = data["places"]
    # place tags TAG_nnS
    if name.startswith("TAG_") and len(name) == 7:
        num, state = name[4:6], name[6]
        p = places.get(num)
        if not p or not p.get("tag", True):
            return None
        return [{"op": "tag", "num": num, "text": p["name"], "style": "tag_" + state}], "compose"
    if name.startswith("PLC") and len(name) == 6:
        p = places.get(name[4:6]) if name[3] == "0" else None
        if not p or not p.get("plc", True):
            return None
        g = data["groups"]["PLC"]
        return [{"op": "fill", "color": g["plate"], "box": g["erase"]},
                {"op": "text", "style": "plc", "box": g["box"], "text": p["name"]}], "compose"
    if name.startswith("INF") and len(name) == 6:
        inf = data["inf"].get(name[3:])
        if inf is None:
            return None
        g = data["groups"]["INF"]
        ops = [{"op": "rowcopy", "box": g["desc_erase"], "row": g["clean_row"]}]
        if inf.get("title", True):
            ops.append({"op": "fill", "box": g["title_erase"], "color": [0, 0, 0, 255]})
            num = name[4:6]
            ops.append({"op": "text", "style": "inf_title", "box": g["title_box"],
                        "text": inf.get("title_text", places.get(num, {}).get("name", ""))})
        if inf.get("desc"):
            ops.append({"op": "text", "style": "inf_desc", "box": g["desc_box"], "text": inf["desc"]})
        if inf.get("access"):
            ops.append({"op": "text", "style": "inf_desc", "box": g["access_box"], "text": inf["access"]})
        return ops, "compose"
    if name.startswith("PA_B"):
        b = data["buttons"].get(name[4:])
        if b is None:
            return None
        g = data["groups"]["PA_B"]
        return [{"op": "inpaint", "box": g["erase"], "bg": g["bg"], "thr": 10, "ring": 1},
                {"op": "text", "style": "pab", "box": g["box"], "text": b}], "compose"
    if name.startswith("SC_"):
        c = data["cards"].get(name[3:])
        if c is None:
            return None
        return sc_ops(c, data, name), "compose"
    if name.startswith("SB") and name[2] in "BHK":
        c = data["cards"].get(name[2:])
        if c is None or c.get("sb") is False:
            return None
        return sb_ops(c, data), "compose"
    if name.startswith("TU") and name in data.get("tutorial", {}):
        return tutorial_ops(name, data["tutorial"][name], data), "compose"
    if name.startswith("TP"):
        c = data["captions"].get(name)
        if c is None:
            return None
        return tp_ops(c, data), "compose"
    return None


def callout_box(name):
    """Inside of the lavender-framed callout box on a tutorial page (x0, y0, x1, y1), or None."""
    a = np.array(composed(name)).astype(int)
    m = (np.abs(a[..., 0] - 170) < 30) & (np.abs(a[..., 1] - 178) < 30) & (a[..., 2] > 220)
    m[:70] = False
    ys, xs = np.nonzero(m)
    if len(xs) < 50:
        return None
    x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
    return [int(x0) + 4, int(y0) + 4, int(x1) - 3, int(y1) - 3]


def tutorial_ops(name, t, data):
    g = data["groups"]["TU"]
    ops = list(t.get("pre_ops", []))           # e.g. the map labels of the screenshot (warpref from TU03)
    if t.get("header"):
        ops.append({"op": "inpaint", "box": g["header_erase"], "thr": 30, "ring": 1, "bgsize": 15})
        ops.append({"op": "text", "style": "tu_header", "box": g["header_box"], "text": t["header"]})
    c = t.get("callout")
    if c:
        box = callout_box(name)
        e = {"op": "inpaint", "box": box, "colors": g["callout_colors"], "tol": 30, "ring": 1}
        if "keep" in c:
            e["keep"] = c["keep"]
        ops.append(e)
        o = {"op": "text", "style": "tu_callout", "box": [box[0] + 4, box[1] + 2, box[2] - 4, box[3] - 2],
             "text": c["lines"]}
        for k in ("indents", "size", "align"):
            if k in c:
                o[k] = c[k]
        ops.append(o)
    return ops


def card_key(name):
    """SC_B1_2 / SBB1_2 -> 'B1_2'."""
    if name.startswith("SC_"):
        return name[3:]
    if name.startswith("SB"):
        return name[2:]
    return None


def sc_ops(c, data, name):
    W = 296 if c.get("narrow") else 336
    ops = [{"op": "fill", "box": [0, 0, W, 168], "color": [232, 232, 232, 0]}]
    ops.append({"op": "text", "style": "sc_ep", "box": [8, 4, W - 7, 40], "text": c["ep"]})
    t = c["title"]
    if c.get("sub"):
        ops.append({"op": "text", "style": "sc_title", "box": [6, 44, W - 6, 106], "text": t})
        ops.append({"op": "text", "style": "sc_sub", "box": [6, 108, W - 6, 164], "text": c["sub"]})
    else:
        lines = t if isinstance(t, list) else [t]
        st = "sc_title" if len(lines) == 1 else "sc_title2"
        ops.append({"op": "text", "style": st, "box": [6, 44, W - 6, 165], "text": lines})
    return ops


CORNERS = {"tl": ([20, 18, 300, 92], "left"), "tr": ([340, 18, 620, 92], "right"),
           "bl": ([20, 352, 300, 430], "left"), "br": ([340, 352, 620, 430], "right")}


def best_split(title, st, box, max_lines=3):
    """The line breaks of TITLE that let it be drawn biggest in BOX (fewer lines on a tie)."""
    import itertools
    words = (" ".join(title) if isinstance(title, list) else title).split()
    bw, bh = box[2] - box[0], box[3] - box[1]
    best = None
    for n in range(1, min(max_lines, len(words)) + 1):
        for cuts in itertools.combinations(range(1, len(words)), n - 1):
            idx = (0,) + cuts + (len(words),)
            lines = [" ".join(words[idx[i]:idx[i + 1]]) for i in range(n)]
            r = _quiet_layout(st, lines, bw, bh)
            score = r["size"] * min(1.0, r["sx"] / 0.9) - 0.5 * n
            if best is None or score > best[0] + 1e-6:
                best = (score, lines)
    return best[1]


def _quiet_layout(st, lines, bw, bh):
    import contextlib
    import io
    with contextlib.redirect_stderr(io.StringIO()):
        return layout(st, lines, bw, bh)


def sb_ops(c, data):
    sb = c.get("sb", {})
    ops = [{"op": "fill", "box": [0, 0, 640, 448], "color": [0, 0, 0, 255]}]
    ep = sb.get("ep", "tl")
    if ep != "none":
        box, al = CORNERS[ep]
        ops.append({"op": "text", "style": "sb_ep", "box": box, "text": c["ep"], "align": al,
                    "valign": "top" if ep[0] == "t" else "bottom"})
    box = sb.get("box")
    if box is None:
        box = [20, 18, 620, 430]
        if ep[0] == "t":
            box[1] = 104
        elif ep[0] == "b":
            box[3] = 342
    lines = sb.get("lines") or best_split(c["title"], data["styles"]["sb_title"], box, sb.get("max_lines", 3))
    o = {"op": "text", "style": "sb_title", "box": box, "text": lines,
         "align": sb.get("align", "left"), "valign": sb.get("valign", "middle")}
    if "aligns" in sb:
        o["aligns"] = sb["aligns"]
    if "size" in sb:
        o["size"] = sb["size"]
    ops.append(o)
    if c.get("sub"):
        sbox = sb.get("sub_box", [20, 330, 620, 430])
        ops.append({"op": "text", "style": "sb_sub", "box": sbox, "text": c["sub"],
                    "align": sb.get("sub_align", "right"), "valign": "middle"})
    return ops


def tp_ops(c, data):
    ops = [{"op": "fill", "box": [0, 0, 640, 448], "color": [0, 0, 0, 255]}]
    o = {"op": "text", "style": c.get("style", "tp"), "box": c.get("box", [40, 120, 600, 330]),
         "text": c["text"]}
    for k in ("align", "valign", "size", "aligns", "font", "lead"):
        if k in c:
            o[k] = c[k]
    ops.append(o)
    return ops


# ---------------------------------------------------------------- run
def thumb_op(im, op, data):
    """Gallery thumbnail of an edited picture: add (edited source - original source), scaled into op['box'],
    to the thumbnail, so its frame and everything the edit did not change stay as they are."""
    src = op["src"]
    x0, y0, x1, y1 = op["box"]
    size = (x1 - x0, y1 - y0)
    o = np.array(composed(src).convert("RGBA").resize(size, Image.BILINEAR)).astype(float)
    n = np.array(edit(src, data)[1][None].convert("RGBA").resize(size, Image.BILINEAR)).astype(float)
    arr = np.array(im).astype(float)
    reg = arr[y0:y1, x0:x1]
    ch = _dilate(np.abs(n - o)[..., :3].max(-1) > 6, 2)           # where the edit changed the picture
    w = np.array(Image.fromarray((ch * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1))) / 255.0
    reg[..., :3] = reg[..., :3] * (1 - w[..., None]) + n[..., :3] * w[..., None]
    arr[y0:y1, x0:x1] = reg
    im.paste(Image.fromarray(np.clip(arr + 0.5, 0, 255).astype(np.uint8), "RGBA"))


def edit(name, data):
    """(original image(s), edited image(s), new SPD bytes) for NAME, or None if NAME is not ours."""
    r = ops_for(name, data)
    if r is None:
        return None
    ops, kind = r
    d = original(name)
    S = data["styles"]
    refs = lambda n: composed(n) if not n.startswith("@") else _special_ref(n, data)  # noqa: E731
    if kind == "compose":
        im0, _ = spd.compose(d)
        ims = {None: im0.copy()}
        before = {None: im0}
    else:                                       # tiles
        before, ims = {}, {}
        for k, (_, _, info) in enumerate(spd.pictures(d)):
            before[k] = spd.to_image(d, info)
            ims[k] = before[k].copy()
    for op in ops:
        k = op.get("pic") if kind != "compose" else None
        im = ims[k]
        if op["op"] == "text":
            draw_text(im, op, S)
        elif op["op"] == "tag":
            tag_op(im, op, data)
        elif op["op"] == "relabel":
            relabel(im, op, S, refs)
        elif op["op"] == "rtext":
            rtext(im, op, S)
        elif op["op"] == "thumb":
            thumb_op(im, op, data)
        elif op["op"] == "labelcut":
            label_cut(im, op)
        elif op["op"] == "dimref":
            dim_ref(im, op, data)
        elif op["op"] == "warpref":
            warp_ref(im, op, data)
        else:
            erase(im, op, refs)
    if kind == "compose":
        new = spd.write(d, ims[None])
    else:
        new = bytearray(d)
        pics = spd.pictures(d)
        for k, im in ims.items():
            info = pics[k][2]
            if info["img_type"] != 3:
                raise ValueError("only 32-bit pictures can be written")
            px = bytearray(im.convert("RGBA").tobytes())
            for i in range(3, len(px), 4):
                px[i] = (px[i] + 1) // 2
            new[info["img"]:info["img"] + len(px)] = px
        new = bytes(new)
    assert len(new) == len(d)
    return before, ims, new


def dim_ref(im, op, data):
    """Copy op["box"] from the EDITED picture op["ref"] into im, matched to im's colours: per channel
    im = k * ref + c, fitted on the two originals in that box (for tutorial pages that show the same
    screenshot dimmed by a menu)."""
    x0, y0, x1, y1 = op["box"]
    A = np.array(composed(op["ref"]).convert("RGB")).astype(float)[y0:y1, x0:x1]
    B = np.array(im.convert("RGBA")).astype(float)
    E = np.array(edit(op["ref"], data)[1][None].convert("RGB")).astype(float)[y0:y1, x0:x1]
    for ch in range(3):
        a, b = A[..., ch].ravel(), B[y0:y1, x0:x1, ch].ravel()
        k, c = np.polyfit(a, b, 1)
        B[y0:y1, x0:x1, ch] = k * E[..., ch] + c
    im.paste(Image.fromarray(B.clip(0, 255).astype(np.uint8), "RGBA"))


def warp_ref(im, op, data):
    """The same screenshot as in picture op["ref"], shown here at op["scale"] (page = scale * ref + offset)
    and maybe dimmed: copy the ref's English (pixels where its edited version differs from its original,
    inside op["box"] of the ref) wherever this page still shows the untouched screenshot (so callouts and
    frames drawn over it stay). Colours matched per channel (page = k * ref + c, robust fit)."""
    s, (ox, oy) = op["scale"], op["offset"]
    bx0, by0, bx1, by1 = op["box"]
    W, H = im.size
    X0, Y0 = max(0, int(bx0 * s + ox)), max(0, int(by0 * s + oy))
    X1, Y1 = min(W, int(bx1 * s + ox) + 1), min(H, int(by1 * s + oy) + 1)
    if "clip" in op:                            # only inside this box of the page (where the screenshot shows)
        cx0, cy0, cx1, cy1 = op["clip"]
        X0, Y0, X1, Y1 = max(X0, cx0), max(Y0, cy0), min(X1, cx1), min(Y1, cy1)
    if X1 <= X0 or Y1 <= Y0:
        return
    aff = (1 / s, 0, (X0 - ox) / s, 0, 1 / s, (Y0 - oy) / s)
    warp = lambda pic: np.array(pic.convert("RGB").transform((X1 - X0, Y1 - Y0), Image.AFFINE, aff,  # noqa: E731
                                                              Image.BICUBIC)).astype(float)
    O = warp(composed(op["ref"]))
    E = warp(edit(op["ref"], data)[1][None])
    B = np.array(im.convert("RGBA")).astype(float)
    P = B[Y0:Y1, X0:X1, :3]
    keep = np.ones(P.shape[:2], bool)
    for _ in range(4):
        kc = [np.polyfit(O[..., ch][keep], P[..., ch][keep], 1) for ch in range(3)]
        fitO = np.stack([kc[ch][0] * O[..., ch] + kc[ch][1] for ch in range(3)], -1)
        res = np.abs(P - fitO).max(-1)
        keep = res < op.get("tol", 14)
    fitE = np.stack([kc[ch][0] * E[..., ch] + kc[ch][1] for ch in range(3)], -1)
    changed = _dilate(np.abs(E - O).max(-1) > 6, 1)
    ok = changed if op.get("force") else changed & ~_dilate(~keep, 1)
    P[ok] = fitE[ok]
    B[Y0:Y1, X0:X1, :3] = P
    im.paste(Image.fromarray(B.clip(0, 255).astype(np.uint8), "RGBA"))


def label_cut(im, op):
    """Remove the last letters of a slanted name plate (face pictures: GENDOH -> GENDO). The plate's letters
    (fill colour range op["fill"]) inside op["area"] give its axis (principal direction); everything past
    u = op["cut"] along the axis and within the band is replaced by the frame behind it: frame colour taken
    from just outside the band on the frame side (v > 0), transparent on the other side (edge at v = op["edge"])
    and right of op["frame_x1"]."""
    a = np.array(im.convert("RGBA")).astype(float)
    H, W = a.shape[:2]
    x0, y0, x1, y1 = op["area"]
    lo, hi = np.array(op["fill"][0]), np.array(op["fill"][1])
    rgb = a[y0:y1, x0:x1, :3]
    m = np.all((rgb >= lo) & (rgb <= hi), axis=2)
    ys, xs = np.nonzero(m)
    P = np.stack([xs + x0, ys + y0], 1).astype(float)
    c = P.mean(0)
    ax = np.linalg.svd(P - c)[2][0]
    if ax[0] < 0:
        ax = -ax
    nv = np.array([ax[1], -ax[0]])
    if nv[1] > 0:
        nv = -nv
    pu = (P - c) @ ax
    vb = op["band"]
    if "shift" in op:                           # take letters out of the middle: from u = min + shift_from on,
        dx, dy = op["shift"]                    # move the rest of the plate back by (dx, dy) pixels
        us = pu.min() + op["shift_from"]
        sh = a.copy()
        for y in range(H):
            for x in range(W):
                q = np.array([x, y], float) - c
                if us <= q @ ax <= pu.max() + 2 and abs(q @ nv) <= vb + 3 and 0 <= x + dx < W and 0 <= y + dy < H \
                        and (a[y + dy, x + dx, 3] >= 200 or a[y, x, 3] < 200):   # never cut into the frame
                    sh[y, x] = a[y + dy, x + dx]
        a = sh
        u0 = pu.max() - np.hypot(dx, dy) + 1
    else:
        u0 = pu.min() + op["cut"]
    u1 = pu.max() + 8
    out = a.copy()
    for y in range(H):
        for x in range(W):
            q = np.array([x, y], float) - c
            uu, vv = q @ ax, q @ nv
            if not (u0 < uu < u1 and -vb - 3 <= vv <= vb):
                continue
            if x > op["frame_x1"]:
                out[y, x] = 0
                continue
            al = np.clip((vv - op["edge"]) / 2.0, 0, 1)
            sp = c + ax * uu + nv * (vb + 1.5)
            sx, sy = int(round(sp[0])), int(round(sp[1]))
            out[y, x, :3] = a[sy, sx, :3] if a[sy, sx, 3] > 200 else 90
            out[y, x, 3] = 255 * al
    im.paste(Image.fromarray(out.clip(0, 255).astype(np.uint8), "RGBA"))


def _special_ref(n, data):
    if n.startswith("@tag"):
        return tag_clean(data, n[4:])
    raise ValueError(n)


def tag_op(im, op, data):
    """Place tag: pick the original band made for a name about as long as ours (its letters removed),
    then draw the English right-aligned like the Japanese."""
    S = data["styles"]
    g = data["groups"]["TAG"]
    st = dict(S[op["style"]])
    x0, y0, x1, y1 = g["box"]
    lines = [op["text"]]
    res = layout(st, lines, x1 - x0, y1 - y0)
    left = x1 - res["W"] / SS - 6
    nums = [n for n, p in data["places"].items() if p.get("tag", True)]
    lefts = {n: tag_left(n) for n in nums}
    fits = [n for n in nums if lefts[n] <= left + 4]
    donor = max(fits, key=lambda n: lefts[n]) if fits else min(nums, key=lambda n: lefts[n])
    clean = tag_clean(data, donor)
    im.paste(clean)
    draw_text(im, {"op": "text", "style": op["style"], "box": g["box"], "text": lines}, S)
    op["_donor"] = donor


def names(data):
    out = set(data.get("pictures", {}))
    for n, p in data["places"].items():
        if p.get("tag", True):
            out |= {f"TAG_{n}{s}" for s in "ABF"}
        if p.get("plc", True):
            out.add(f"PLC0{n}")
    out |= {"INF" + k for k in data["inf"]}
    out |= {"PA_B" + k for k in data["buttons"]}
    for k in data["cards"]:
        out.add("SC_" + k)
        out.add("SB" + k)
    out |= set(data["captions"])
    out |= set(data.get("tutorial", {}))
    return sorted(out)


def outputs():
    return [n + ".SPD" for n in names(load())]


def build(ddir, odir=None):
    data = load()
    os.makedirs(ddir, exist_ok=True)
    n = 0
    for name in names(data):
        r = edit(name, data)
        if r is None:
            continue
        with open(os.path.join(ddir, name + ".SPD"), "wb") as f:
            f.write(r[2])
        n += 1
    return f"{n} pictures redrawn in English"


def _flat(im, bg=(48, 48, 48)):
    b = Image.new("RGBA", im.size, bg + (255,))
    return Image.alpha_composite(b, im.convert("RGBA")).convert("RGB")


def preview(sel, data):
    import fnmatch
    os.makedirs(PREVIEW, exist_ok=True)
    all_ = names(data)
    todo = [n for n in all_ if not sel or any(fnmatch.fnmatch(n, s.upper()) for s in sel)]
    for name in todo:
        r = edit(name, data)
        if r is None:
            print("not ours:", name)
            continue
        before, after, _ = r
        pairs = [(before[k], after[k]) for k in before if before[k].tobytes() != after[k].tobytes()]
        if not pairs:
            continue
        bg = (255, 0, 255) if name.startswith(("SC_", "TAG_", "PLC")) else (48, 48, 48)
        cols = []
        for b, a in pairs:
            b, a = _flat(b, bg), _flat(a, bg)
            if b.width > b.height * 1.6:
                c = Image.new("RGB", (b.width, b.height * 2 + 4), (255, 255, 255))
                c.paste(b, (0, 0)); c.paste(a, (0, b.height + 4))
            else:
                c = Image.new("RGB", (b.width * 2 + 4, b.height), (255, 255, 255))
                c.paste(b, (0, 0)); c.paste(a, (b.width + 4, 0))
            cols.append(c)
        W = max(c.width for c in cols)
        H = sum(c.height for c in cols) + 6 * (len(cols) - 1)
        out = Image.new("RGB", (W, H), (255, 255, 255))
        y = 0
        for c in cols:
            out.paste(c, (0, y)); y += c.height + 6
        out.save(os.path.join(PREVIEW, name + ".png"))
        print("preview", name)


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    data = load()
    if argv[0] == "preview":
        preview(argv[1:], data)
    elif argv[0] == "list":
        print("\n".join(names(data)))
    elif argv[0] == "build":
        print(build(argv[1] if len(argv) > 1 else os.path.join(ROOT, "work", "build", "data")))
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
