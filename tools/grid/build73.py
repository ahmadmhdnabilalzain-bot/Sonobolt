"""Private: a two-tempo build by NUMBER: where the join is, both tempos, each part's figures."""
import sys, numpy as np
from pathlib import Path
from djai.lean import bar_mend, pulse
from djai.lean.booth import deck
from djai.lean.analyze import SAMPLE_RATE as R
from djai.lean.grid import estimate_beats
P = Path("GRID_WORK/private")
for n in sys.argv[1:]:
    mix, stems, three = deck.read_files(P / n / "song.mp3", P / n / "new", [], [])
    t, db = estimate_beats(str(P / n / "song.mp3"))
    s = bar_mend.remake_mended(mix, stems, t, db, R, extra=three, track=estimate_beats)
    r = s.report
    np.savez(P / "gm" / f"{n}.built.npz", mix=s.mix, bpm=s.bpm, beat0=s.beat0 / s.rate, bars=s.bars, **s.stems)
    print(n, "bpm", s.bpm, "bars", s.bars, "tempo_after", r.get("tempo_after"), "seconds", round(len(s.mix) / s.rate, 1), "source", round(len(mix) / R, 1))
    for tag, part in (("A", r), ("B", r.get("second_part"))):
        if part:
            print(tag, "off", len(part["bar_check"]["off"]), "speed", part.get("max_speed_change_pct"), "damage", part.get("damage"), "hits", part.get("hit_damage"))
    if r.get("tempo_after"):
        at = int(r["tempo_after"]["at_s"] * s.rate)
        for tag, x, bpm in (("A", s.stems["drums"][:at], s.bpm), ("B", s.stems["drums"][at:], r["tempo_after"]["bpm"])):
            print(tag, "finished score at its tempo", round(pulse.score_at(x, s.rate, bpm), 2))
    print("reasons", r["reasons"])
