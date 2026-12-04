"""Intros v2: a song whose drum stem has too few hits to place the grid (real song 51: 19 of 54 downbeats) takes its attack
times from the full mix's kick region (40-150 Hz). Thresholds are starting values. The plan records `attack_source`; the render
records `attack_source` and `loop_source` (drums, or drums + bass when the drum stem alone is below the dead-air floor)."""
from __future__ import annotations

import numpy as np
import pytest
from test_lean_intro_local_grid import RATE, STEADY, plan_of, song

from djai.lean import intro_anchor as A
from djai.lean import intro_render


def test_song_51_takes_its_attacks_from_the_mix_low_band():
    """Real song 51: 19 of 54 downbeats have a drum-stem attack, 48 have one on the mix's low band. On main the plan keeps the
    sparse drum attacks (`attack_source` absent, 38 % of its bar starts with an attack)."""
    from test_lean_intro_real import load, plan
    d = load("51")
    assert np.mean(~np.isnan(d["att"])) == pytest.approx(19 / 54, abs=0.01) and np.mean(~np.isnan(d["att_mix_low"])) > 0.85
    p = plan("51")
    assert p["status"] == "ok" and p["attack_source"] == "mix_low"
    assert p["attack_share"]["drums"] < A.ATTACK_SHARE_MIN < p["attack_share"]["mix_low"]


def test_a_drum_stem_with_enough_hits_keeps_its_own_attacks():
    from test_lean_intro_real import plan
    for n in ("02", "03", "05", "09", "45"):
        assert plan(n)["attack_source"] == "drums", n


def test_the_mix_low_band_finds_a_kick_the_drum_stem_lacks():
    mix, stems, db, beats = song([STEADY] * 30)
    stems["drums"] = np.zeros_like(stems["drums"])                 # a stem with no hits at all
    drums_att = A.attack_downbeats(stems["drums"], RATE, db)
    assert np.all(np.isnan(drums_att))
    low = A.attack_downbeats(A.mix_low_band(mix, RATE), RATE, db)
    assert np.mean(~np.isnan(low)) > 0.8


def test_the_render_places_the_grid_on_the_mix_low_band_when_the_plan_says_so():
    """A drum stem whose downbeat hit is missing in most bars: the straight-grid windows see too few attacks and the render has no loop
    window (main); on the mix's low band the grid is found."""
    mix, stems, db, beats = song([STEADY] * 40)
    sparse = stems["drums"].copy()
    for b, t in enumerate(db[:40]):
        if b % 4:                                                    # the downbeat's hit is missing in three bars of four
            sparse[int((t - 0.1) * RATE):int((t + 0.2) * RATE)] = 0.0
    stems = {**stems, "drums": sparse}
    p = plan_of((mix, stems, db, beats))
    assert p["status"] == "ok" and p["attack_source"] == "mix_low", p.get("attack_share")
    r = intro_render.render_edit(mix, stems, RATE, p, level="clean", family="house", tease="drums")
    assert r.get("loop_window") is not None and r["attack_source"] == "mix_low", r.get("reason")
