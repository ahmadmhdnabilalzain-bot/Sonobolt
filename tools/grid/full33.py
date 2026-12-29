"""Private: a song by NUMBER through the full customer build of the joined head; the grid's facts and checks, and the first
8 bars of the remade song against a saved older build."""
import sys
from pathlib import Path
import numpy as np
from djai.lean import bar_mend, groove_build
from djai.lean.analyze import SAMPLE_RATE as R
S = Path("GRID_WORK"); n = sys.argv[1]
kept = {}
real = bar_mend.remake_mended
def mended(*a, **k):
    s = real(*a, **k); kept.setdefault("calls", []).append(1); kept["song"] = s; return s
bar_mend.remake_mended = mended
SECTIONS = True
out = S / "full" / n; out.mkdir(parents=True, exist_ok=True)
rep = groove_build.build_song(S / "private" / n / "song.mp3", S / "private" / n / "new", out, listen=False, sections=SECTIONS, deck=True)
song = kept["song"]
off = [(x["bar"], x["off_ms"]) for x in song.report["bar_check"]["off"]]
print("status", rep.get("status"), "| bpm", song.bpm, "map", song.report.get("pulse", {}).get("map"), "beat0 s", round(song.beat0 / R, 4), "off", off[:20])
print("reason", rep.get("reason"))
for c in (rep.get("checks") or []):
    if c.get("name") in ("one_tempo", "grid_switch", "switch_timing", "grid_offset", "grid_drift", "song_drift", "beat_one"):
        print("check", c.get("name"), c.get("passed"), c.get("value"), c.get("why"))
if len(sys.argv) > 2:
    old = np.load(sys.argv[2]).mean(axis=1); new = song.mix[: len(old)].mean(axis=1)
    size = 1 << 21
    x = np.fft.irfft(np.fft.rfft(old, size) * np.conj(np.fft.rfft(new, size)), size)
    lag = int(np.argmax(x)); lag = lag if lag < size // 2 else lag - size
    print("first 8 bars against the older build: lag ms", round(1000 * lag / R, 2), "correlation at 0", round(float(np.corrcoef(old, new)[0, 1]), 4))
print("sections", [t for t in rep.get("trace", []) if t.get("stage") in ("sections", "song_map", "one_tempo", "entry", "lyrics")][:6])
print("entry", rep.get("entry_bar"), rep.get("entry_s"), "native", song.report.get("native_bpm"), "maps", song.report.get("damage"))
for name, x in (("grid-stage drums", song.stems["drums"]), ("grid-stage whole", song.mix)):
    from djai.lean import grid_view
    m = grid_view.measure(x, bpm=song.bpm, beat1_s=song.beat0 / R, intro_bars=0, drums=x, rate=R)
    print("check", name, "drift", m["drift_ms"], "offsets", [None if w["offset_ms"] is None else round(w["offset_ms"]) for w in m["windows"]])
print("check over", song.report.get("drift_over"), "trace", [(t.get("stage"), str(t.get("decision"))[:60]) for t in rep.get("trace", []) if t.get("stage") in ("one_tempo", "beat_layer", "reinforce", "song_drift", "make_beat", "layer", "settle")])
