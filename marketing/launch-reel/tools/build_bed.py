"""Edit version A's music bed out of whole bars of music-2, so slow-reading frames get more time on the beat.

Usage:  py -I tools/build_bed.py
Reads public/audio/music-2.mp3 and its grid (src/audio-map.json), joins the bars listed in BARS end to end
with 3 ms crossfades at the downbeats, and writes public/audio/bed-a.wav (gitignored) and src/audio-map-a.json
(the same envelopes, re-laid on the new timeline, which starts on a downbeat). Needs numpy and a full FFmpeg
build on PATH or in $FFMPEG. The Pixabay Content License allows editing the track.
"""
import json
import os
import pathlib
import shutil
import subprocess
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
FFMPEG = os.environ.get("FFMPEG") or shutil.which("ffmpeg") or sys.exit("Set FFMPEG to a full ffmpeg build.")
SR = 48000
XF = int(0.003 * SR)  # crossfade at each join

# Bars of the original, in play order (owner, 14 Nov 2026: give the quick frames about another second).
BARS = [
    0, 1, 1, 2, 3,   # hook: intro without bass, one extra bar
    4, 5, 6,         # the drop and the logo
    7, 8,            # songs
    9, 10, 10, 11,   # the set and one file: one extra quiet bar
    12, 12,          # price: the hit twice
    13, 14, 15,      # products, on the build
    16, 17, 16,      # the claim: one extra bar of the full beat
    18, 19,          # end card, with the bed's own drop-out
    20,              # the slam; the reel fades out inside this bar
]


def main():
    grid = json.loads((ROOT / "src/audio-map.json").read_text())
    beat, d0, hz = grid["beat"], grid["downbeat0"], grid["hz"]
    bar = 4 * beat

    raw = subprocess.run(
        [FFMPEG, "-v", "error", "-i", str(ROOT / "public/audio/music-2.mp3"), "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"],
        capture_output=True, check=True,
    ).stdout
    src = np.frombuffer(raw, dtype=np.float32).reshape(-1, 2)

    out = np.zeros((round(len(BARS) * bar * SR) + XF, 2), dtype=np.float32)
    ramp = np.linspace(0, 1, XF, dtype=np.float32)[:, None]
    for k, b in enumerate(BARS):
        s0 = round((d0 + b * bar) * SR)
        s1 = round((d0 + (b + 1) * bar) * SR) + XF  # run on past the join, under the next bar's fade-in
        o0 = round(k * bar * SR)
        seg = src[s0:s1].copy()
        if k > 0:
            seg[:XF] *= ramp
        seg[-XF:] *= ramp[::-1]
        out[o0:o0 + len(seg)] += seg

    wav = ROOT / "public/audio/bed-a.wav"
    subprocess.run(
        [FFMPEG, "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-c:a", "pcm_s24le", str(wav)],
        input=out.tobytes(), check=True,
    )

    # Envelopes on the new timeline: each output instant maps to the same instant of its source bar.
    t = np.arange(int(len(BARS) * bar * hz)) / hz
    k = np.minimum((t // bar).astype(int), len(BARS) - 1)
    src_t = d0 + np.array(BARS)[k] * bar + (t - k * bar)
    axis = np.arange(len(grid["env"])) / hz
    m = {
        "file": "bed-a.wav (edit of music-2.mp3)",
        "bars": BARS,
        "duration": round(len(BARS) * bar, 3),
        "bpm": grid["bpm"],
        "beat": beat,
        "downbeat0": 0,
        "hz": hz,
        "env": [round(float(v), 3) for v in np.interp(src_t, axis, grid["env"])],
        "low": [round(float(v), 3) for v in np.interp(src_t, axis, grid["low"])],
    }
    (ROOT / "src/audio-map-a.json").write_text(json.dumps(m, separators=(",", ":")))
    print(f"wrote {wav.name} ({m['duration']} s, {len(BARS)} bars) and src/audio-map-a.json")


if __name__ == "__main__":
    main()
