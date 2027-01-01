"""Private: song 33's first 8 bars, built with the present code and with the approved-era code, sample by sample."""
import sys
from pathlib import Path
import numpy as np
from djai.lean import one_tempo
from djai.lean.booth import deck
from djai.lean.analyze import SAMPLE_RATE as R
from djai.lean.grid import estimate_beats
P = Path("GRID_WORK/private")
mix, stems, three = deck.read_files(P / "33" / "song.mp3", P / "33" / "new", [], [])
t, db = estimate_beats(str(P / "33" / "song.mp3"))
song = one_tempo.remake(mix, stems, t, db, R, extra=three)
n = int(round(song.beat0 + 8 * 4 * 60 / song.bpm * R))
np.save(sys.argv[1], song.mix[:n])
print("saved", n, song.beat0)
