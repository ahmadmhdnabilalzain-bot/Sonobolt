"""Private: song 80 untouched: the beat length by a robust fit of all hits after the seam against the one the grid uses;
and where the hits of the two early bars fall."""
import sys
import numpy as np, soundfile as sf
from djai.lean import pulse, bar_check
from djai.lean.one_tempo import attacks
from djai.lean.analyze import SAMPLE_RATE as R
from djai.lean import audio_io
P = "GRID_WORK/private/" + sys.argv[1] + "/new/"
d, b = audio_io.load(P + "drums.flac"), audio_io.load(P + "bass.flac")
SEAM = 0.0
for name, x, y in (("whole", d, b),):
    beats, _ = pulse.grid(x, R, pulse.read(x, R, y).bpm, y)
    used = float(beats[1] - beats[0])
    t, s = attacks(x, R); t = t[s > np.median(s)]
    u = (t - beats[0]) / used; near = np.abs(u - np.round(u)) < 0.12
    k, late = np.round(u[near]), (u - np.round(u))[near] * used
    pick = np.random.default_rng(0).integers(0, len(k), (20000, 2)); a, c = pick[:, 0], pick[:, 1]
    far = np.abs(k[a] - k[c]) > 64
    slope = float(np.median((late[c][far] - late[a][far]) / (k[c][far] - k[a][far])))
    print(name, "grid uses bpm", round(60 / used, 4), "| robust fit of", int(near.sum()), "hits: bpm", round(60 / (used + slope), 4),
          "| drift over the part by the difference, ms", round(1000 * slope * k.max(), 1),
          "| median ms late by 64 beats", [round(1000 * float(np.median(late[(k >= i) & (k < i + 64)]))) for i in range(0, int(k.max()), 64)])
z = np.load("GRID_WORK/private/gm/80.built.npz") if False else None
