import glob, json, sys
import numpy as np
from djai.lean import audio_io
from djai.lean.song_check import plain
S = sys.argv[1]; B = sys.argv[2] if len(sys.argv) > 2 else S + "/ROUND17/97/build"
q = json.load(open(sorted(glob.glob(f"{B}/*_qa.json"))[0]))
kept = json.load(open(glob.glob(f"{B}/97_work/kept.json")[0]))
mono = plain.decode(glob.glob(f"{B}/*.mp3")[0], trimmed=True)
src = audio_io.load(f"{S}/IN/97.mp3").mean(axis=1)
drums = audio_io.load(glob.glob(f"{S}/STEMS/97/drums.*")[0]).mean(axis=1)
bar, b1 = q["bar_s"], q["beat1_s"]; half = bar / 8; their = 240.0 / q["one_tempo"]["native_bpm"]
first = float(kept["beats"][0][0]); R = plain.RATE

def hits(x):
    low = plain.low_hits(x)[0]
    high = plain.rises(plain.level(x, plain.CLICK_HZ, 0.01), plain.GHOST)[0]
    return low, high

def lag(t, k):                      # ms from the nearest half-beat line, of the hits of file bar k (from 0)
    a = b1 + k * bar
    t = t[(t >= a - 0.06) & (t < a + bar - 0.06)]
    d = (t - b1) - np.round((t - b1) / half) * half
    d = d[np.abs(d) < 0.06]
    return (f"{1000 * np.median(d):+.0f}" if len(d) else "-", len(d))

# where each file bar lies in the untouched song: the sheet's own walk, from bar 1, best of the starts around the first tracked beat
pf, ps = plain.picture(mono), plain.picture(src)
best = max((plain.follow(pf, ps, b1, bar, their, first + k * their)[:16] for k in (-3, -2, -1, 0, 1, 2, 3)), key=lambda w: np.mean([l for *_, l in w[8:]]))
low, high = hits(mono); dl, dh = hits(drums)
print("bar | source start s | source bar length/usual | like | finished file low, high (ms, n) | song drums only low, high (ms, n)")
for k, (here, there, long, like) in enumerate(best):
    place = lambda t: here + (t[(t >= there - 0.1) & (t < there + long)] - there) / long * bar
    sl, sh = lag(place(dl), k), lag(place(dh), k)
    l, h = lag(low, k), lag(high, k)
    print(f"{k + 1:2d} | {there:7.3f} | {long / their:.4f} | {like:.2f} | {l[0]} ({l[1]}), {h[0]} ({h[1]}) | {sl[0]} ({sl[1]}), {sh[0]} ({sh[1]})")
