"""Private: one remake of a song's straight line or fitted line, by NUMBER, kept with its parts (minutes, not a whole build).

    PYTHONPATH=src python tools/grid/remake.py WORK N line|fitted

WORK is ``gate.py``'s work folder (``WORK/stems/S<n>``, ``WORK/in/S<n>.mp3``). Writes ``WORK/remade/S<n>_<which>.npz``:
the remade mix, drums, bass and melody, the tempo, bar 1 and the recording's second at every beat. The per-bar rounds
of the grid stage are not run. ``splice.py`` lays such a remake into a finished file. Numbers only.
"""
import sys
from pathlib import Path

import numpy as np

from djai.lean import audio_io, bar_mend, grid, groove_build, line_fit, played_cuts
from djai.lean.one_tempo import remake

work, n, which = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
st, rate = work / "stems" / f"S{n}", audio_io.SAMPLE_RATE
mix, stems = groove_build.load_audio(work / "in" / f"S{n}.mp3", groove_build.find_stems(st))
times, downbeats = grid.estimate_beats(str(work / "in" / f"S{n}.mp3"))
beats, downs, heard = bar_mend.steadied(stems, rate, times, downbeats)
if not heard["used"]:
    bpm = min((heard["bpm"] * f for f in (0.5, 1.0, 2.0)), key=lambda t: abs(t / heard["tracked_bpm"] - 1))
    beats, downs = bar_mend.lined(stems, rate, bpm, times, downbeats)
cuts = None
if which == "fitted":
    found = line_fit.fitted(line_fit.heard(stems, rate), beats)
    if found is None:
        raise SystemExit(f"{n}: no fitted line")
    ones = [int(np.argmin(np.abs(beats - at))) for at in downs]
    beats, cuts = found
    downs = beats[ones]
song = remake(mix, stems, beats, downs, rate, extra=played_cuts.read(st, mix, stems["vocals"]),
              nudges=() if cuts is None else (cuts,), splice=cuts is not None, clock=True, one_line=True)
(work / "remade").mkdir(exist_ok=True)
np.savez(work / "remade" / f"S{n}_{which}.npz", bpm=song.bpm, beat0=song.beat0, rate=song.rate,
         source_s=np.asarray(song.report.get("source_s", []), float), mix=song.mix.astype(np.float32),
         **{k: song.stems[k].astype(np.float32) for k in ("drums", "bass", "other")})
print(n, which, "saved", flush=True)
