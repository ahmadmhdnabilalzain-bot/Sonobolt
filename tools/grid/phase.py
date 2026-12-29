"""Private: song 71 with the DJ-style order new_phase at a bar: each part's figures and the joins."""
import sys
from pathlib import Path
from djai.lean import grid_view
from djai.lean import bar_mend
from djai.lean.booth import deck
from djai.lean.analyze import SAMPLE_RATE as R
from djai.lean.grid import estimate_beats
P = Path("GRID_WORK/private") / sys.argv[1]
mix, stems, three = deck.read_files(P / "song.mp3", P / "new", [], [])
t, db = estimate_beats(str(P / "song.mp3"))
s = bar_mend.remake_mended(mix, stems, t, db, R, extra=three, track=estimate_beats, new_phase=int(sys.argv[2]))
r = s.report
print(sys.argv[1], "bpm", s.bpm, "bars", s.bars, "new_phase", r.get("new_phase"), "tempo_after", r.get("tempo_after"))
for tag, part in (("A", r), ("B", r.get("second_part"))):
    if part:
        print(tag, "off", len(part["bar_check"]["off"]), "speed", part.get("max_speed_change_pct"), "hits", part.get("hit_damage"))
print("reasons", r["reasons"])
for name, x in (("drums", s.stems["drums"]), ("whole", s.mix)):
    m = grid_view.measure(x, bpm=s.bpm, beat1_s=s.beat0 / s.rate, intro_bars=0, drums=x, rate=s.rate)
    print("check", name, "drift ms", m["drift_ms"], "offsets", [None if w["offset_ms"] is None else round(w["offset_ms"]) for w in m["windows"]])
