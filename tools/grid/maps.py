"""Private: a song by NUMBER: every candidate map with every limit and its value, and which was kept."""
import sys
from pathlib import Path
from djai.lean import bar_mend
from djai.lean.booth import deck
from djai.lean.analyze import SAMPLE_RATE as R
from djai.lean.grid import estimate_beats
P = Path("GRID_WORK/private")
real = bar_mend._fewest
last = {}
def fewest(built, counted):
    name = real(built, counted)
    for n, s in built.items():
        counted(s)
        last[n] = (s, counted(s))
    last["->"] = name
    return name
bar_mend._fewest = fewest
for n in sys.argv[1:]:
    mix, stems, three = deck.read_files(P / n / "song.mp3", P / n / "new", [], [])
    t, db = estimate_beats(str(P / n / "song.mp3"))
    last.clear()
    s = bar_mend.remake_mended(mix, stems, t, db, R, extra=three, track=estimate_beats)
    for name, value in last.items():
        if name == "->":
            continue
        song, count = value
        r = song.report
        print(n, name, "count", count, "| bars off", [(x["bar"], x["off_ms"]) for x in r["bar_check"]["off"]][:8], "| hits", r.get("hit_damage"),
              "| over limits ms", r.get("drift_over"), "| speed %", r.get("max_speed_change_pct"), "| bpm", song.bpm, flush=True)
    print(n, "kept", s.report["pulse"]["map"], "builds", s.report["builds"], flush=True)
for name, value in last.items():
    if name == "line":
        r = value[0].report
        print(sys.argv[1], "line edits", {k: r[k] for k in r if any(w in k for w in ("half", "jump", "bar_edit", "edit", "shift", "tail", "speed"))}, "| reasons", r["reasons"], flush=True)
