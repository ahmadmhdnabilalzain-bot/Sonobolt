"""bands_eval on synthetic stems: the tool runs end to end, the sum is kept, and an obvious leak makes B1 accepted."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bands_eval as E   # noqa: E402

RATE = 44100


def make(tmp, tracks=("t1", "t2", "t3"), seconds=3):
    est_root, tr_root = tmp / "est", tmp / "truth"
    n = seconds * RATE
    t = np.arange(n) / RATE
    for i, name in enumerate(tracks):
        rng = np.random.default_rng(i)
        st = lambda x: np.stack([x, x * 0.9], 1)
        truth = {"bass": st(0.3 * np.sin(2 * np.pi * (45 + 5 * i) * t) + 0.1 * np.sin(2 * np.pi * 180 * t)),
                 "drums": st(0.1 * rng.standard_normal(n) * (np.sin(2 * np.pi * 2 * t) > 0.8)),
                 "vocals": st(0.2 * np.sin(2 * np.pi * 400 * t) * (np.sin(2 * np.pi * 0.5 * t) > 0)),
                 "melody": st(0.1 * np.sin(2 * np.pi * 700 * t))}
        est = {k: v.copy() for k, v in truth.items()}
        hat = st(0.05 * rng.standard_normal(n))                     # hi-hat bleed: drums -> bass (above 3 kHz)
        hat = E.band(hat, 5000, 20000)
        est["bass"] = est["bass"] + hat
        est["drums"] = est["drums"] - hat
        for root, d in ((est_root, est), (tr_root, truth)):
            (root / name).mkdir(parents=True, exist_ok=True)
            for k, v in d.items():
                sf.write(str(root / name / f"{k}.wav"), v, RATE, subtype="FLOAT")
    return est_root, tr_root


def test_end_to_end_and_b1_accepted(tmp_path):
    est, truth = make(tmp_path)
    out = tmp_path / "r.json"
    assert E.main([str(est), str(truth), "--out", str(out), "--seconds", "0", "--no-leak"]) == 0
    import json
    rep = json.loads(out.read_text())
    assert set(rep["arms"]) >= {"base", "D1", "B1", "V1", "M1", "all", "adaptive", "B1-fc1000", "B1-fc1500", "B1-s1", "V1-fc60", "M1-fc50"}
    assert rep["accept"]["V1"]["discarded_vocal_fraction_mean"] is not None and rep["arms"]["V1"]["t1"]["removed"]["V1"]["to"] == "discard"
    b1 = rep["accept"]["B1"]
    assert b1["ok"]["sum"] and b1["ok"]["removes_no_real_content"], b1
    assert b1["target_leak_diff_db"]["mean"] < -10                    # the bass's energy above 3 kHz falls a lot
    assert b1["sdr"]["bass"]["mean"] > 0                              # the leak was real: SDR rises, never falls
    assert all(rep["arms"]["all"][t]["sum_error"] <= 1e-6 for t in rep["arms"]["all"])
    assert rep["arms"]["B1"]["t1"]["removed"]["B1"]["to"] == "melody"


def test_accept_rejects_a_rule_that_cuts_real_content(tmp_path):
    est, truth = make(tmp_path)
    rows = {"base": {}, "bad": {}}
    for tname in ("t1", "t2"):
        e, tr = E.load_track(est, tname, None), E.load_track(truth, tname, None)
        rows["base"][tname] = E.evaluate_track(e, tr, ((), ()), False)
        rows["bad"][tname] = E.evaluate_track(e, tr, ((E.replace(E.B.B1, fc=60.0, id="B1"),), ()), False)   # a 60 Hz low-pass
    a = E.accept(rows, "bad")
    assert not a["ok"]["sdr"] and not a["accepted"]
