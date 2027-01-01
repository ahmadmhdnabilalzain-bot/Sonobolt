"""Private. RULE, fixed before looking: a LIWA build counts if beat_one WITH the tracker reads it known and 0. On each
such song bar 1 is moved by 1, 2 and 3 beats and read WITHOUT the tracker. At least 12 songs; "known" and wrong: 0."""
import sys, tempfile
from pathlib import Path
import numpy as np, soundfile as sf
from djai.lean import beat_one
from djai.lean.grid import estimate_beats
P = Path("GRID_WORK/private/gm")
# SECOND RULE, written after the crate shift test and BEFORE any LIWA result: "known" also needs two evidences on the
# chosen beat, one of them harmony or bass, and no evidence leading by 0.2 or more for another (kick_and_clap: its pair).
def strict(r):
    on = lambda name, k: k % 2 == r.shift % 2 if name == "kick_and_clap" else k == r.shift
    backers = [n for n, k in r.first_choices.items() if on(n, k)]
    against = [n for n, k in r.first_choices.items() if not on(n, k) and r.leads[n] >= 0.2]
    return r.known and len(backers) >= 2 and bool({"harmony", "bass"} & set(backers)) and not against
second = {"right_known": 0, "wrong_known": 0, "right_unsure": 0, "wrong_unsure": 0}
total = {"songs": 0, "trials": 0, "right_known": 0, "wrong_known": 0, "right_unsure": 0, "wrong_unsure": 0}
for n in sys.argv[1:]:
    path = P / f"{n}.built.npz" if (P / f"{n}.built.npz").exists() else P / f"{n}.npz"
    if not path.exists():
        print(n, "not built"); continue
    z = np.load(path)
    scale = 1.0 if z["mix"].dtype != np.int16 else 1 / 32767
    rate = 44100 if "built" in path.name else 22050
    st = lambda k: np.stack([z[k], z[k]], 1).astype(np.float32) * scale
    parts = {k: st(k) for k in ("beat_bass", "drums", "bass", "other", "vocals") if k in z}
    beat, b0, bars = 60 / float(z["bpm"]), float(z["beat0"]), int(z["bars"])
    with tempfile.TemporaryDirectory() as d:
        sf.write(f"{d}/x.wav", z["mix"].astype(np.float32) * scale, rate); _, downs = estimate_beats(f"{d}/x.wav")
    full = beat_one.read(parts, rate, b0, beat, bars, downs)
    if not (full.known and full.shift == 0):
        print(n, "not in the set: with tracker", full.shift, full.margin, full.known, flush=True); continue
    total["songs"] += 1
    got = []
    for k in (1, 2, 3):
        r = beat_one.read(parts, rate, b0 + k * beat, beat, bars - 1)
        right = r.shift == (4 - k) % 4
        total["trials"] += 1
        total[("right" if right else "wrong") + ("_known" if r.known else "_unsure")] += 1
        second[("right" if right else "wrong") + ("_known" if strict(r) else "_unsure")] += 1
        got.append((k, r.shift, r.margin, r.known, strict(r), right, None if right else r.first_choices))
    print(n, "in the set |", got, flush=True)
print("first rule", total, flush=True)
print("second rule", second, flush=True)
