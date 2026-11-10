"""The analyser (DJAI-295): band groups, occupancy and the SP1-SP3 rules on synthetic signals."""
from __future__ import annotations

import numpy as np

from djai.lean.ears import spectrum as SP

SR = 44100


def _noise(seconds, seed=0):
    return np.random.default_rng(seed).standard_normal(int(seconds * SR)) * 0.05


def test_full_band_noise_passes_and_a_lowpassed_hole_fails():
    from scipy.signal import butter, sosfilt
    x = _noise(20.0)
    a = SP.analyse(x)
    assert {f.rule: f.status for f in SP.rules(a, 10.0, 18.0)}["SP1"] == "pass"
    y = x.copy()
    i0, i1 = int(11 * SR), int(15 * SR)
    y[i0:i1] = sosfilt(butter(6, 400.0, fs=SR, output="sos"), y[i0:i1])      # mids and highs gone for 4 s
    r = {f.rule: f for f in SP.rules(SP.analyse(y), 10.0, 18.0)}
    assert r["SP1"].status == "fail"
    groups = {h["group"] for h in r["SP1"].measured["empty"]}
    assert {"mid", "presence", "air"} <= groups
    assert r["SP2"].measured["lowest"] < r["SP2"].measured["ref_occupancy"]     # narrower (SP2's 70 % line: WIP)


def test_planned_moves_are_not_counted():
    from scipy.signal import butter, sosfilt
    x = _noise(20.0, 1)
    i0, i1 = int(11 * SR), int(15 * SR)
    x[i0:i1] = sosfilt(butter(6, 300.0, btype="high", fs=SR, output="sos"), x[i0:i1])   # the lows out (a bass swap)
    r = {f.rule: f for f in SP.rules(SP.analyse(x), 10.0, 18.0, planned=[("sub", 10.5, 15.5), ("bass", 10.5, 15.5)])}
    assert not [h for h in r["SP1"].measured["empty"] if h["group"] in ("sub", "bass")]
