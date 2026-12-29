"""Private: the half-beat reading on built songs by NUMBER, as built and moved half a beat on purpose."""
import sys, tempfile
import numpy as np, soundfile as sf
from djai.lean import half_beat
from djai.lean.grid import estimate_beats
total = {}
for n in sys.argv[1:]:
    z = np.load(f"GRID_WORK/private/gm/{n}.built.npz")
    R = 44100
    parts = {k: (z[k] if z[k].ndim == 2 else np.stack([z[k], z[k]], 1)).astype(np.float32) for k in ("beat_bass", "drums", "bass", "other", "vocals") if k in z}
    beat, b0, bars = 60 / float(z["bpm"]), float(z["beat0"]), int(z["bars"])
    with tempfile.TemporaryDirectory() as d:
        sf.write(f"{d}/x.wav", z["mix"], R, subtype="FLOAT"); beats, _ = estimate_beats(f"{d}/x.wav")
    a = half_beat.read(parts, R, b0, beat, bars, beats)
    b = half_beat.read(parts, R, b0 + beat / 2, beat, bars - 1, beats)
    total[(a.verdict, b.verdict)] = total.get((a.verdict, b.verdict), 0) + 1
    print(n, "as built:", a.verdict, a.leans, "| moved:", b.verdict, flush=True)
print("as built / moved:", total)
