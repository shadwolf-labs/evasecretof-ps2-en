r"""Movie survey: every SFD in DATA.BIN (read from the original disc image) -> length, streams, loudness, and its
sound as 16 kHz mono WAV in work/movies/audio (for speech checks with Whisper).

  python -X utf8 -I tools/movies.py survey        -> work/movies/survey.json + table on screen
  python -X utf8 -I tools/movies.py frames NAME [fps] -> work/movies/frames/NAME/*.png (320 wide)
  python -X utf8 tools/movies.py sheets [every_s]   -> work/movies/sheets/NAME.jpg (a frame every N s, default 3)
"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cvm  # noqa: E402
from game import ROOT  # noqa: E402

OUT = os.path.join(ROOT, "work", "movies")
DATA = None      # cvm.Cvm(None) = DATA.BIN inside the original disc image


def sfds():
    c = cvm.Cvm(DATA)
    fl = c.files()
    for n in sorted(fl):
        if n.endswith(".SFD"):
            yield n, c.get(n, fl)


def probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,codec_name,"
                        "width,height,sample_rate,channels", "-of", "json", path], capture_output=True, text=True)
    return json.loads(r.stdout or "{}")


def loudness(wav):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", wav, "-af", "volumedetect", "-f", "null", "-"],
                       capture_output=True, text=True)
    mean = [l for l in r.stderr.splitlines() if "mean_volume" in l]
    return float(mean[0].split(":")[1].split()[0]) if mean else None


def survey():
    os.makedirs(os.path.join(OUT, "audio"), exist_ok=True)
    res = {}
    tmp = os.path.join(tempfile.gettempdir(), "soe_movie.sfd")
    for n, b in sfds():
        open(tmp, "wb").write(b)
        p = probe(tmp)
        st = p.get("streams", [])
        wav = os.path.join(OUT, "audio", n[:-4] + ".wav")
        has_a = any(s.get("codec_type") == "audio" for s in st)
        if has_a:
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", tmp, "-vn", "-ac", "1", "-ar", "16000", wav],
                           check=False)
        res[n] = {"bytes": len(b), "dur": float(p.get("format", {}).get("duration", 0) or 0),
                  "streams": [{k: s.get(k) for k in ("codec_type", "codec_name", "width", "height",
                                                     "sample_rate", "channels") if s.get(k)} for s in st],
                  "mean_db": loudness(wav) if has_a and os.path.exists(wav) else None}
        r = res[n]
        print(f"{n:14} {r['dur']:7.1f}s {len(b)/1e6:6.1f} MB  audio={'yes' if has_a else 'no ':3} "
              f"mean={r['mean_db']}")
    os.remove(tmp)
    json.dump(res, open(os.path.join(OUT, "survey.json"), "w"), indent=1)


def frames(name, fps=1):
    d = os.path.join(OUT, "frames", name.upper().replace(".SFD", ""))
    os.makedirs(d, exist_ok=True)
    c = cvm.Cvm(DATA)
    n = name.upper() if name.upper().endswith(".SFD") else name.upper() + ".SFD"
    tmp = os.path.join(tempfile.gettempdir(), "soe_movie.sfd")
    open(tmp, "wb").write(c.get(n))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", tmp, "-vf", f"fps={fps},scale=320:-1",
                    os.path.join(d, "%04d.png")], check=False)
    os.remove(tmp)
    print(d)


def sheets(every=3.0):
    from PIL import Image, ImageDraw
    d = os.path.join(OUT, "sheets")
    os.makedirs(d, exist_ok=True)
    tmp = os.path.join(tempfile.gettempdir(), "soe_movie.sfd")
    fdir = os.path.join(tempfile.gettempdir(), "soe_frames")
    for n, b in sfds():
        open(tmp, "wb").write(b)
        os.makedirs(fdir, exist_ok=True)
        for f in os.listdir(fdir):
            os.remove(os.path.join(fdir, f))
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", tmp, "-vf", f"fps=1/{every},scale=240:-1",
                        os.path.join(fdir, "%04d.png")], check=False)
        fs = sorted(os.listdir(fdir))
        if not fs:
            continue
        ims = [Image.open(os.path.join(fdir, f)).convert("RGB") for f in fs]
        w, h = ims[0].size
        cols = 8
        rows = (len(ims) + cols - 1) // cols
        sh = Image.new("RGB", (cols * w, rows * (h + 12)), (20, 20, 20))
        dr = ImageDraw.Draw(sh)
        for k, im in enumerate(ims):
            x, y = (k % cols) * w, (k // cols) * (h + 12)
            sh.paste(im, (x, y))
            dr.text((x + 2, y + h), "%.0fs" % ((k + 0.5) * every), fill=(255, 255, 0))
        sh.save(os.path.join(d, n[:-4] + ".jpg"), quality=75)
        print(n, len(ims))
    os.remove(tmp)


if __name__ == "__main__":
    if sys.argv[1:2] == ["sheets"]:
        sheets(float(sys.argv[2]) if len(sys.argv) > 2 else 3.0)
        sys.exit()
    a = sys.argv[1:]
    if a[:1] == ["survey"]:
        survey()
    elif a[:1] == ["frames"]:
        frames(a[1], float(a[2]) if len(a) > 2 else 1)
    else:
        print(__doc__)
