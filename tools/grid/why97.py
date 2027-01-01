"""Private: per-bar readings of a saved build by NUMBER: what each witness says and where the kicks fall."""
import sys, collections
import numpy as np
from djai.lean import bar_check, pulse, quantise
z = np.load(f"GRID_WORK/private/gm/{sys.argv[1]}.built.npz")
rate, bpm, beat0, bars = 44100, float(z["bpm"]), float(z["beat0"]), int(z["bars"])
parts = {k: z[k] for k in ("beat_bass", "drums", "bass", "other", "vocals") if k in z}
v = bar_check.check_bars(parts, rate, bpm, beat0, bars)
print("states", collections.Counter(x["state"] for x in v))
for name in ("low", "high", "notes"):
    got = [x["lags_ms"].get(name) for x in v]
    seen = [g for g in got if g is not None]
    print(name, "judges", len(seen), "of", bars, "| median", np.median(seen) if seen else None, "| beyond 25 ms", sum(abs(g) > 25 for g in seen),
          "| by 8 bars", [round(float(np.median([g for g in got[i:i+8] if g is not None]))) if any(g is not None for g in got[i:i+8]) else None for i in range(0, bars, 8)])
k = quantise.read(parts["drums"], rate, bpm, beat0)
late = k.late_ms
print("kick on a line: beats with one", int((~np.isnan(late)).sum()), "of", len(late), "| by 8 bars",
      [round(float(np.nanmedian(late[i:i+32]))) if (~np.isnan(late[i:i+32])).any() else None for i in range(0, len(late), 32)])
# every strong low hit's place in the beat, by 8 bars: where they really fall
from scipy.signal import butter, sosfiltfilt
from djai.lean.one_tempo import attacks
mono = parts["drums"].mean(axis=1)
low = sosfiltfilt(butter(4, 150.0, "lowpass", fs=rate, output="sos"), mono).astype(np.float32)
t, s = attacks(np.stack([low, low], 1), rate)
strong = s > np.median(s)
u = (t[strong] - beat0) * bpm / 60
for i in range(0, bars, 8):
    sel = u[(u >= 4 * i) & (u < 4 * i + 32)]
    h = np.histogram(sel % 1.0, bins=8, range=(0, 1))[0]
    print("bars", i + 1, "low hits by eighth of beat", h.tolist())
