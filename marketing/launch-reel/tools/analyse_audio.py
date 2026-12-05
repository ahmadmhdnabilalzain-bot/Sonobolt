"""Beat grid and envelopes for the reel's music bed.

Usage:  py -I tools/analyse_audio.py public/audio/music-1.mp3 [--write [out.json]]
Prints the tempo, the bar grid and the energy of each bar. With --write it saves
src/audio-map.json (or the path given after --write), which the composition reads for its cuts and audio-reactive motion.

Method (numpy only): mono 22.05 kHz decode with Remotion's bundled FFmpeg; RMS envelopes
at 120 Hz for the full band and for a sub-150 Hz band; tempo from the autocorrelation of
the low-band onset curve (folded into 120-160 BPM, the trap range); beat phase from the
comb sum of that curve. The bar's first beat is taken as the phase with the most low-end
onset energy. These are estimates: check the grid by eye on the render.
"""
import json
import os
import pathlib
import shutil
import subprocess
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
# Remotion's bundled FFmpeg has no raw PCM muxer, so a full build is needed: $FFMPEG, else ffmpeg on PATH.
FFMPEG = os.environ.get("FFMPEG") or shutil.which("ffmpeg") or sys.exit("Set FFMPEG to a full ffmpeg build.")
SR = 22050
HZ = 120  # envelope rate; frame rate independent (60 and 30 fps both divide it)


def decode(path):
    raw = subprocess.run(
        [str(FFMPEG), "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
        capture_output=True, check=True,
    ).stdout
    return np.frombuffer(raw, dtype=np.float32)


def rms(x, hop):
    n = len(x) // hop
    return np.sqrt(np.mean(x[: n * hop].reshape(n, hop) ** 2, axis=1))


def lowpass(x, hz):
    """Four-pole low-pass made of one-pole sections, applied in the frequency domain."""
    f = np.fft.rfftfreq(len(x), 1 / SR)
    return np.fft.irfft(np.fft.rfft(x) / (1 + (f / hz) ** 8) ** 0.5, len(x)).astype(np.float32)


def norm(v):
    return np.clip(v / (np.percentile(v, 99) + 1e-9), 0, 1)


def analyse(path):
    x = decode(path)
    hop = SR // HZ
    full = rms(x, hop)
    low = rms(lowpass(x, 150), hop)
    onset = np.maximum(np.diff(np.log(low + 1e-4), prepend=0), 0)

    lags = np.arange(int(HZ * 60 / 200), int(HZ * 60 / 60))
    o = onset - onset.mean()
    ac = np.array([np.dot(o[:-l], o[l:]) for l in lags])
    bpm = 60 * HZ / lags[np.argmax(ac)]
    while bpm < 120:
        bpm *= 2
    while bpm > 160:
        bpm /= 2
    beat = 60 / bpm

    # Refine the period and phase by maximising the comb sum (linear interpolation between envelope samples).
    t_axis = np.arange(len(onset)) / HZ
    best = (-1.0, beat, 0.0)
    for b in np.linspace(beat * 0.99, beat * 1.01, 81):
        for ph in np.arange(0, b, 1 / HZ):
            s = np.interp(np.arange(ph, t_axis[-1], b), t_axis, onset).sum()
            if s > best[0]:
                best = (s, b, ph)
    _, beat, phase = best

    beats = np.arange(phase, t_axis[-1], beat)
    sums = [np.interp(beats[k::4], t_axis, onset).sum() for k in range(4)]
    downbeat0 = float(beats[int(np.argmax(sums))])

    bar = 4 * beat
    nbars = int((t_axis[-1] - downbeat0) // bar)
    bar_energy = []
    for k in range(nbars):
        a = int((downbeat0 + k * bar) * HZ)
        bar_energy.append(float(np.sqrt(np.mean(full[a: a + int(bar * HZ)] ** 2))))

    kicks = []
    thr = np.percentile(onset, 97)
    for i in range(1, len(onset) - 1):
        if onset[i] > thr and onset[i] >= onset[i - 1] and onset[i] >= onset[i + 1]:
            if not kicks or i / HZ - kicks[-1] > 0.12:
                kicks.append(round(i / HZ, 3))

    return {
        "file": pathlib.Path(path).name,
        "duration": round(len(x) / SR, 3),
        "bpm": round(60 / beat, 3),
        "beat": round(beat, 5),
        "downbeat0": round(downbeat0, 4),
        "hz": HZ,
        "barEnergy": [round(e, 4) for e in bar_energy],
        "env": [round(float(v), 3) for v in norm(full)],
        "low": [round(float(v), 3) for v in norm(low)],
        "kicks": kicks,
    }


if __name__ == "__main__":
    m = analyse(sys.argv[1])
    peak = max(m["barEnergy"])
    print(f"{m['file']}: {m['bpm']} BPM, beat {m['beat']} s, first downbeat {m['downbeat0']} s, {m['duration']} s")
    for k, e in enumerate(m["barEnergy"][:28]):
        t = m["downbeat0"] + k * 4 * m["beat"]
        kk = sum(1 for q in m["kicks"] if t <= q < t + 4 * m["beat"])
        print(f"  bar {k:2d} @ {t:6.2f}s  kicks {kk:2d}  {'#' * int(40 * e / peak)}")
    if "--write" in sys.argv:
        rest = sys.argv[sys.argv.index("--write") + 1:]
        out = ROOT / (rest[0] if rest else "src/audio-map.json")
        out.write_text(json.dumps(m, separators=(",", ":")))
        print(f"wrote {out}")
