"""Private: does each fallback source follow the drums where the drums can be timed? By store number.

``python fallback_proof.py WORK N ...`` reads ``WORK/private/gm/N.npz`` (a built song's parts and grid). Printed per
source: its drift beside the drums' drift, the worst stretch-by-stretch difference from the drums, and the change it
reads when the second half of the song is moved by 5, 10 and 15 ms against the same grid."""
import sys
from pathlib import Path

import numpy as np

from djai.lean import grid_view
from djai.lean import timing_fallback as tf

R = 44100
for n in sys.argv[2:]:
    z = np.load(Path(sys.argv[1]) / "private" / "gm" / f"{n}.npz")
    parts = {k: z[k] for k in ("beat_bass", "drums", "bass", "other", "vocals") if k in z}
    bpm, beat0, bars = float(z["bpm"]), float(z["beat0"]), int(z["bars"])
    step = 60.0 / bpm / tf.DIVIDE
    drums = grid_view.measure(z["drums"], bpm=bpm, beat1_s=beat0, intro_bars=0, drums=z["drums"], rate=R)
    truth = {w["bar"]: w["offset_ms"] / 1000 for w in drums["windows"] if w["offset_ms"] is not None}
    print(n, "drums: drift", drums["drift_ms"], "ms,", len(truth), "of", len(drums["windows"]), "stretches")
    half = int((beat0 + bars // 2 * 240.0 / bpm) * R)
    base = tf.read(parts, R, bpm, beat0, bars)
    for name, read in base.items():
        known = sum(w.late_s is not None for w in read)
        count, worst = tf.agreement(truth, read, step)
        moved = []
        for ms in (5, 10, 15):
            d = int(ms / 1000 * R)
            late = {k: np.concatenate([x[:half], x[half - d : len(x) - d]]) for k, x in parts.items()}
            got = tf.read(late, R, bpm, beat0, bars)[name]
            change = [((b.late_s - a.late_s + step / 2) % step - step / 2) * 1000 for a, b in zip(read, got)
                      if a.late_s is not None and b.late_s is not None and (a.bar - 1) >= bars // 2]
            moved.append(round(float(np.median(change)), 1) if change else None)
        drift = tf.drift_ms(read, step)
        print(f"{n} {name}: known {known}/{len(read)} drift {None if drift is None else round(drift, 1)} ms | against drums "
              f"on {count} stretches worst {None if worst is None else round(worst, 1)} ms | moved 5/10/15 reads {moved}")
