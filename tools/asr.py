"""(copied from ../Shin Seiki Evangelion - Koutetsu no Girlfriend Tokubetsu-hen/tools/asr.py) Speech recognition (faster-whisper-xxl, GPU), one model at a time.
  python tools/asr.py MODEL OUTDIR [--vad] file1.wav [file2.wav ...]   MODEL: large-v2 | large-v3 | large-v3-turbo | a folder .../faster-whisper-NAME
  (anime-whisper: a local CTranslate2 conversion of litagin/anime-whisper)
ASR_DEVICE=cpu: run on the processor. Writes OUTDIR/<name>.srt (Japanese). Default: no voice-activity filter, so quiet lines are not skipped (but
Whisper then invents YouTube sign-offs on music/noise); --vad: silero speech detector first (for "is it speech?").
"""
import os
import subprocess
import sys


WHISPER_DIR = r"D:\Claude\SubtitleEdit-Windows-x64"   # shared install (as Evangelion 1 PSX), used read-only

EXE = os.path.join(WHISPER_DIR, "SpeechToText", "Purfview-Faster-Whisper-XXL", "faster-whisper-xxl.exe")


def run(model, outdir, wavs, vad=False):
    os.makedirs(outdir, exist_ok=True)
    mdir = []
    if os.path.isdir(model):        # a converted model folder <dir>/faster-whisper-<name> (e.g. anime-whisper)
        mdir = ["--model_dir", os.path.dirname(model)]
        model = os.path.basename(model).replace("faster-whisper-", "")
    cmd = [EXE, *wavs, *mdir, "--model", model, "--language", "Japanese", "--vad_filter", str(vad),
           "--output_format", "srt", "--output_dir", outdir, "--beep_off"]
    if os.environ.get("ASR_DEVICE") == "cpu":      # when the graphics card is busy: processor, 8-bit weights
        cmd += ["--device", "cpu", "--compute_type", "int8"]
    else:
        cmd += ["--compute_type", "float32"]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf8", errors="replace")
    if r.returncode:
        print(r.stdout[-2000:], r.stderr[-2000:])
    return r.returncode


if __name__ == "__main__":
    a = sys.argv[3:]
    vad = "--vad" in a
    sys.exit(run(sys.argv[1], sys.argv[2], [x for x in a if x != "--vad"], vad))
