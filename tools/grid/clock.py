"""Private: a song's own clock by NUMBER: the straight line's tempo, and what ``line_fit`` reads off each part's attacks.

    PYTHONPATH=src python tools/grid/clock.py WORK 66 80 105

WORK is ``gate.py``'s work folder (``WORK/stems/S<n>``). No build, no tracker, numbers only. The line is the engine's
only where the song's line map comes from the pulse (the tracker counted another); elsewhere it is close to it.
"""
import sys
from pathlib import Path

import numpy as np

from djai.lean import audio_io, line_fit, pulse

RATE = audio_io.SAMPLE_RATE

for n in sys.argv[2:]:
    folder = Path(sys.argv[1]) / "stems" / f"S{n}"
    stems = {name: audio_io.load(folder / f"{file}.flac") for name, file in (("drums", "drums"), ("other", "melody"), ("bass", "bass"))}
    found = pulse.read(stems["drums"], RATE, stems["bass"])
    bpm = found.bpm * (2.0 if found.bpm < 70 else 0.5 if found.bpm > 180 else 1.0)
    beats, _ = pulse.grid(stems["drums"], RATE, bpm, stems["bass"])
    parts = line_fit.heard(stems, RATE)
    for name, part in zip(("kick", "drums", "other", "bass"), parts):
        read = line_fit._read(*part, beats)
        if read is None:
            print(n, f"{name:6s} not known", flush=True)
            continue
        x, _, levels, cuts, zero, beat, *_, share = read
        print(n, f"{name:6s} {60 / beat:.4f} BPM, readings on the fit {share:.2f}, cuts at s {[round(float(zero + beat * x[c]), 1) for c in cuts]},"
                 f" levels ms {[round(float(v) * 1000, 1) for v in levels]}", flush=True)
    taken = line_fit.fitted(parts, beats)
    print(n, "line", round(float(60 / np.mean(np.diff(beats))), 4), "-> fitted", None if taken is None else line_fit.told(*taken), flush=True)
