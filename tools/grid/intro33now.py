"""Private: song 33 as built now (the whole grid stage), and how its first 8 bars lie against a saved older build."""
import sys
from pathlib import Path
import numpy as np
from djai.lean import bar_mend
from djai.lean.booth import deck
from djai.lean.analyze import SAMPLE_RATE as R
from djai.lean.grid import estimate_beats
P = Path("GRID_WORK/private")
mix, stems, three = deck.read_files(P / "33" / "song.mp3", P / "33" / "new", [], [])
t, db = estimate_beats(str(P / "33" / "song.mp3"))
song = bar_mend.remake_mended(mix, stems, t, db, R, extra=three, track=estimate_beats)
old = np.load(sys.argv[1])
beat = 60 / song.bpm
n = int(round(song.beat0 + 8 * 4 * beat * R))
new = song.mix[:n]
a, b = old.mean(axis=1), new.mean(axis=1)
size = 1 << 21
x = np.fft.irfft(np.fft.rfft(a, size) * np.conj(np.fft.rfft(b, size)), size)
lag = int(np.argmax(x)); lag = lag if lag < size // 2 else lag - size
L = min(len(a), len(b) + lag) if lag > 0 else min(len(a) + lag, len(b))
aa, bb = (a[lag:lag + L], b[:L]) if lag >= 0 else (a[:L], b[-lag:-lag + L])
print("33 map", song.report["pulse"]["map"], "bpm", song.bpm, "beat0 s now", round(song.beat0 / R, 4), "| first 8 bars: samples old", len(a), "now", len(b),
      "| lag old-now ms", round(1000 * lag / R, 2), "| lag in beats", round(lag / R / beat, 3), "| correlation", round(float(np.corrcoef(aa, bb)[0, 1]), 4))
