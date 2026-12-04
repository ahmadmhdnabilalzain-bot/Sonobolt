"""tools/stemlab/gates_eval.py on synthetic signals: gate A arithmetic, the museval wrapper (when museval is installed),
calibration from true stems, the run document and the ranking. No audio files, no models, no network.
Run: python -m pytest tools/stemlab/test_gates_eval.py"""
import json
import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("scipy")
sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parents[2] / "tests"))
import gates_eval as E  # noqa: E402
from test_lean_stem_gates import _layout  # noqa: E402

SECS = 8


def _clip(seed, track):
    parts = _layout(seed)
    st = {k: np.stack([v, v], axis=1).astype("float64") for k, v in parts.items()}
    mix = sum(st.values())
    return {"track": track, "mix": mix, "truth": {"drums": st["drums"], "bass": st["bass"], "vocals": st["vocals"], "melody": st["melody"], "rhythm": st["drums"] + st["bass"]}}


def test_gate_a_applies_the_owners_numbers():
    ok = E.gate_a({"drums": {"sdr": 7.0, "sir": 13.0, "sar": 8.0}, "bass": {"sdr": 6.0, "sir": 20.0, "sar": 8.0}})
    assert ok["drums"]["pass"] and ok["bass"]["pass"]
    low_sir = E.gate_a({"drums": {"sdr": 7.0, "sir": 11.0, "sar": 8.0}})
    assert not low_sir["drums"]["pass"] and "SIR" in low_sir["drums"]["why"][0]
    low_sar = E.gate_a({"bass": {"sdr": 6.0, "sir": 20.0, "sar": 6.5}})
    assert not low_sar["bass"]["pass"]
    unusable = E.gate_a({"vocals": {"sdr": 4.0, "sir": 9.0, "sar": 9.0}})
    assert unusable["vocals"]["unusable"] and not unusable["vocals"]["pass"]
    assert E.gate_a({"vocals": None, "melody": {"sdr": None, "sir": None, "sar": None}}) == {"vocals": None, "melody": None}
    edge = E.gate_a({"drums": {"sdr": 6.5, "sir": 12.0, "sar": 7.0}})
    assert not edge["drums"]["pass"]          # "greater than", not "at least"


def test_bss_wrapper_scores_a_clean_estimate_high_and_a_leaky_one_lower():
    pytest.importorskip("museval")
    clip = _clip(0, "t")
    t = E.truth_parts(clip["truth"])
    near = {k: v + 0.01 * np.random.default_rng(1).standard_normal(v.shape) for k, v in t.items()}
    leaky = dict(near)
    leaky["drums"] = t["drums"] + 0.6 * t["vocals"]
    a, b = E.bss(t, near), E.bss(t, leaky)
    assert a["drums"]["sdr"] > 10 and a["drums"]["sir"] > 10
    assert b["drums"]["sir"] < a["drums"]["sir"] - 5
    assert set(a) == {"drums", "bass", "vocals", "melody"}


def test_calibrate_writes_a_line_per_proxy_from_true_stems():
    doc = E.calibrate([_clip(0, "a"), _clip(1, "b"), {"track": "c", "error": "missing"}])
    assert doc["tracks"] == ["a", "b"] and doc["half"] == "tune"
    assert doc["lines"]["drum_gap"]["n"] == 2
    json.dumps(doc)


def test_run_document_summary_and_rank_prefer_the_cleaner_system(monkeypatch):
    clips = [_clip(0, "a"), _clip(1, "b")]
    lines = E.calibrate(clips)["lines"]
    monkeypatch.setattr(E, "bss", lambda truth, est, rate=E.RATE: {k: {"sdr": 8.0 if k != "drums" else dsdr["v"], "sir": 14.0 if k != "drums" else dsir["v"], "sar": 9.0} for k in est})
    dsdr, dsir = {"v": 7.0}, {"v": 15.0}

    def good(mix, track):
        c = next(c for c in clips if c["track"] == track)
        return {k: v for k, v in c["truth"].items() if k != "rhythm"}

    def leaky(mix, track):
        c = next(c for c in clips if c["track"] == track)
        t = dict(c["truth"])
        return {"drums": t["drums"] + 0.8 * t["vocals"], "bass": t["bass"], "vocals": t["vocals"], "melody": t["melody"]}

    g = E.evaluate(good, clips, "good", lines)
    dsdr["v"], dsir["v"] = 5.0, 9.0
    l = E.evaluate(leaky, clips, "leaky", lines)
    json.dumps([g, l])
    sg, sl = E.summary(g), E.summary(l)
    assert sg["A_clips_passed"] == 2 and sl["A_clips_passed"] == 0
    assert sg["B_passed"] > sl["B_passed"]
    rows = E.rank([l, g])
    assert [r["system"] for r in rows] == ["good", "leaky"] and rows[0]["rank"] == 1
    assert "| 1 | good |" in E.markdown(rows)


def test_rank_puts_a_system_without_drum_sir_last_among_equal_passes():
    base = {"tracks": {}, "skipped": [], "method": ""}
    a = {**base, "system": "a"}
    b = {**base, "system": "b"}
    assert [r["system"] for r in E.rank([a, b])] == ["a", "b"]
