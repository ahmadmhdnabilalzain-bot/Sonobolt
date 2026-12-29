"""Private: by NUMBER, what tempo the recording keeps along its length (raw drums+bass), and what a tracker counts."""
import sys
import numpy as np, soundfile as sf
from djai.lean import pulse
from djai.lean.grid import estimate_beats
P = f"GRID_WORK/private/{sys.argv[1]}/"
d, r = sf.read(P + "new/drums.flac", dtype="float32"); b, _ = sf.read(P + "new/bass.flac", dtype="float32")
whole = pulse.read(d, r, b); print("whole", whole.bpm, round(whole.score, 2), "steady", whole.steady, "fifths", whole.parts)
beats, _ = estimate_beats(P + "song.mp3")
for a in range(0, int(len(d) / r), 20):
    x, y = d[a * r:(a + 20) * r], b[a * r:(a + 20) * r]
    if len(x) < 10 * r:
        break
    at = beats[(beats >= a) & (beats < a + 20)]
    print(f"{a:4d}s", "level", round(float(np.sqrt(np.mean(x ** 2))), 3), "| at whole", round(pulse.score_at(x, r, whole.bpm, y), 2), "| at x7/6", round(pulse.score_at(x, r, whole.bpm * 127.2 / 110, y), 2),
          "| best", pulse.read(x, r, y).bpm, "| tracker", round(60 / float(np.median(np.diff(at))), 1) if len(at) > 4 else None)
