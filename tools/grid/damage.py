"""Private: every strong low hit of the source followed into the finished file: missing, weaker, doubled, and bars whose
source span is squeezed or stretched. Numbers only."""
import sys
from pathlib import Path
import numpy as np
from scipy.signal import butter, sosfiltfilt
from djai.lean import bar_mend, one_tempo as ot
from djai.lean.booth import deck
from djai.lean.analyze import SAMPLE_RATE as R
from djai.lean.grid import estimate_beats
P = Path("GRID_WORK/private")
def low(x):
    m = x.mean(axis=1) if x.ndim == 2 else x
    return sosfiltfilt(butter(4, 150, "low", fs=R, output="sos"), m).astype(np.float32)
def peak(x, t, w=0.045):
    a = max(int((t - w) * R), 0); b = int((t + w) * R)
    return float(np.abs(x[a:b]).max()) if b <= len(x) and b > a else 0.0
real = bar_mend.checked; kept = {}
def checked(song, track=None):
    src = list(song.report["source_s"]); v = real(song, track); kept[id(song)] = src; return v
bar_mend.checked = checked
for n in sys.argv[1:]:
    mix, stems, three = deck.read_files(P / n / "song.mp3", P / n / "new", [], [])
    t, db = estimate_beats(str(P / n / "song.mp3"))
    song = bar_mend.remake_mended(mix, stems, t, db, R, extra=three, track=estimate_beats)
    source = np.asarray(kept[id(song)])                     # source time of each final beat from bar 1
    beat = 60 / song.bpm; b0 = song.beat0 / R
    out_t = b0 + beat * np.arange(len(source))
    s_low, o_low = low(stems["drums"]), low(song.stems["drums"])
    times, strength = ot.attacks(np.stack([s_low, s_low], 1), R)
    times = times[strength > np.percentile(strength, 60)]
    missing, weaker, seen = [], [], 0
    for ts in times:
        i = int(np.searchsorted(source, ts)) - 1
        if i < 0 or i + 1 >= len(source) or not 0 < source[i + 1] - source[i] < 2 * beat:
            continue                                         # outside, or at a cut: not followed
        to = out_t[i] + (ts - source[i]) / (source[i + 1] - source[i]) * beat
        a, b = peak(s_low, ts), peak(o_low, to)
        if a < 0.05:
            continue
        seen += 1; bar = i // 4 + 1
        if b < 0.35 * a: missing.append(bar)
        elif b < 0.6 * a: weaker.append(bar)
    spans = np.diff(source[::4]); usual = float(np.median(spans))
    odd = [(k + 1, round(float(v / usual), 3)) for k, v in enumerate(spans) if abs(v / usual - 1) > 0.04]
    print(n, "map", song.report["pulse"]["map"], "kicks followed", seen, "missing", len(missing), "bars", sorted(set(missing))[:15], "| weaker", len(weaker), "bars", sorted(set(weaker))[:15], "| bars squeezed/stretched >4%", odd[:12], flush=True)
