"""Scratch v8 (DJAI-294, unfinished): the reference-shaped plan, the hit bounds and the scratch-in. Demo and gate work only."""
from __future__ import annotations

import numpy as np

from djai.lean import scratch_transitions as X
from djai.lean import scratch_ttm as S
from djai.lean import scratch_v8 as V8

SR = 44100
BPM = 98.0


def test_the_plan_builds_and_varies():
    p = V8.reference_plan(4, seed=1)
    per_beat = [sum(1 for x in p if b * 4 <= x["step"] < b * 4 + 4) for b in range(4)]
    assert per_beat[0] < per_beat[1] < per_beat[2] and per_beat[-1] > per_beat[0]   # the last beat leaves the golden gap
    assert all(x["back"] > x["push"] for x in p)                    # the pull is slower than the push
    assert 0 < sum(x["kind"] == "chirp" for x in p) < len(p)
    assert len({x["peak"] for x in p}) == len(p)


def test_hit_bounds():
    good = dict(f0_hz=250.0, steady_ms=120.0, centroid_hz=800.0, rolloff10_hz=260.0, bleed_db=20.0)
    assert V8.hit_passes(good)
    for k, v in (("f0_hz", 50.0), ("steady_ms", 40.0), ("centroid_hz", 100.0), ("rolloff10_hz", 60.0), ("bleed_db", 5.0)):
        assert not V8.hit_passes(dict(good, **{k: v})), k


def test_scratch_in_keeps_a_until_the_1_and_cuts_to_b():
    t = np.arange(int(20 * SR)) / SR
    y = 0.2 * np.sin(2 * np.pi * 110 * t) + 0.05 * np.sin(2 * np.pi * 900 * t)
    a = X.Song(np.stack([y, y], 1), BPM, 0.5, "A")
    b = X.Song(np.stack([y, y], 1).copy(), BPM, 0.5, "B")
    vowel = 0.4 * np.sin(2 * np.pi * 250 * np.arange(int(0.25 * SR)) / SR)
    tr = V8.scratch_in(a, 5, b, S.Source(S.trim_to_transient(vowel), "test vowel", True), gain_db=-6.0, seed=2)
    tb = tr.tb
    assert tr.report["golden_ok"]
    assert np.abs(tr.parts["a"][int((tb + 0.01) * SR):]).max() < 1e-6     # A out on the 1
    span = tr.report["scratch"]["span"]
    assert 2 * 60 / BPM <= tb - span[0] <= 6 * 60 / BPM + 0.05             # 2-6 beats (Blakey)
    assert np.std([s["peak"] for s in tr.report["stroke_speeds"]]) > 0
