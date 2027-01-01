"""Private: build songs by NUMBER with the current code and keep parts, map facts and the trackers' downbeats."""
import json, sys
from pathlib import Path
import numpy as np
from djai.lean import bar_mend
from djai.lean.booth import deck
from djai.lean.analyze import SAMPLE_RATE as R
from djai.lean.grid import estimate_beats
P = Path("GRID_WORK/private")
for n in sys.argv[1:]:
    mix, stems, three = deck.read_files(P / n / "song.mp3", P / n / "new", [], [])
    t, db = estimate_beats(str(P / n / "song.mp3"))
    seen = {}
    def track(path):
        seen["last"] = estimate_beats(path)
        return seen["last"]
    song = bar_mend.remake_mended(mix, stems, t, db, R, extra=three, track=track)
    r = song.report
    np.savez(P / "gm" / f"{n}.built.npz", mix=song.mix, bpm=song.bpm, beat0=song.beat0 / song.rate, bars=song.bars,
             src_beats=np.asarray(t), src_downs=np.asarray(db), **song.stems)
    print(n, "bpm", song.bpm, "beat0", round(song.beat0 / song.rate, 3), "bars", song.bars, r["pulse"], r["beat_one"],
          "| off", len(r["bar_check"]["off"]), r["bar_check"]["verdict"], r["reasons"], flush=True)
