"""Private: a built song by NUMBER: the 16-bar drum check as the build reads it, and low and high hits bar by bar."""
import sys
import numpy as np
from scipy.signal import butter, sosfiltfilt
from djai.lean.one_tempo import attacks, measure_grid
z = np.load(f"GRID_WORK/private/gm/{sys.argv[1]}.built.npz")
R = 44100
bpm, b0, bars = float(z["bpm"]), float(z["beat0"]), int(z["bars"])
st = lambda x: x if x.ndim == 2 else np.stack([x, x], 1)
for name in ("drums", "beat_bass"):
    w = measure_grid(st(z[name]).astype(np.float32), R, bpm, int(b0 * R), bars)["windows"]
    print(name, "16-bar windows (bar, offset ms, lost):", [(x["bar"], x["offset_ms"], x["lost"]) for x in w])
mono = st(z["drums"]).mean(axis=1)
for name, sos in (("low", butter(4, 150, "low", fs=R, output="sos")), ("high", butter(4, (1500, 6000), "bandpass", fs=R, output="sos"))):
    x = sosfiltfilt(sos, mono).astype(np.float32)
    t, s = attacks(np.stack([x, x], 1), R)
    t = t[s > np.median(s)]
    u = (t - b0) * bpm / 60
    d = (u - np.round(u)) * 60000 / bpm
    near = np.abs(d) < 80
    print(name, "on-beat hits, median ms late by bar 1-20 (count):", [(round(float(np.median(d[m]))), int(m.sum())) if (m := near & (np.round(u) >= 4 * i) & (np.round(u) < 4 * i + 4)).any() else None for i in range(20)])
