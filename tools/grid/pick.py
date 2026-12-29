"""Private: a song by NUMBER with every candidate map's bars off and damage printed at each choice."""
import sys
from pathlib import Path
from djai.lean import bar_mend
from djai.lean.booth import deck
from djai.lean.analyze import SAMPLE_RATE as R
from djai.lean.grid import estimate_beats
P = Path("GRID_WORK/private")
real = bar_mend._fewest
def fewest(built, counted):
    name = real(built, counted)
    print("choice", {n: (len(s.report["bar_check"]["off"]), counted(s), s.report.get("max_speed_change_pct"), s.report.get("drift_over")) for n, s in built.items()}, "->", name, flush=True)
    return name
bar_mend._fewest = fewest
for n in sys.argv[1:]:
    mix, stems, three = deck.read_files(P / n / "song.mp3", P / n / "new", [], [])
    t, db = estimate_beats(str(P / n / "song.mp3"))
    s = bar_mend.remake_mended(mix, stems, t, db, R, extra=three, track=estimate_beats)
    print(n, "kept", s.report.get("pulse", {}).get("map"), "off", [(x["bar"], x["off_ms"]) for x in s.report["bar_check"]["off"]][:24], "|", s.report["reasons"], flush=True)
