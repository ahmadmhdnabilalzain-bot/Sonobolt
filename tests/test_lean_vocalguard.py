"""Vocal clash guard (package K): at most one vocal sings in a transition overlap. Synthetic stems only; the activity rule
is ``mix.report.vocal_active``, the one the report uses."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent))
from djai.lean.mix import vocalguard as vg  # noqa: E402
from djai.lean.mix.report import vocal_overlap  # noqa: E402

RATE = 8000


def tone(spans, seconds, freq=440.0, amp=0.3):
    t = np.arange(int(seconds * RATE)) / RATE
    x = np.zeros_like(t, np.float32)
    for a, b in spans:
        i, j = int(a * RATE), int(b * RATE)
        x[i:j] = amp * np.sin(2 * np.pi * freq * t[i:j])
    return x


def test_two_vocals_singing_over_each_other_end_with_at_most_the_bound():
    va, vb = tone([(0.0, 4.0)], 6.0), tone([(1.0, 5.0)], 6.0, 330.0)
    assert vocal_overlap([va, vb], RATE)["seconds"] == pytest.approx(3.0, abs=0.1)          # 1 s to 4 s
    r = vg.guard_overlap(va, vb, RATE)
    assert r["before_s"] >= 2.9 and r["remedy"] in ("duck", "duck_forced")
    assert r["after_s"] <= vg.BOUND_S
    ducked = vb * r["gain"]
    assert vocal_overlap([va, ducked], RATE, refs=[va, vb])["seconds"] <= vg.BOUND_S          # the report's own measure agrees
    assert np.array_equal(r["gain"][:int(0.9 * RATE)], np.ones(int(0.9 * RATE), np.float32))          # nothing ducked before the clash


def test_fades_are_30_ms_or_less():
    g = vg.duck_gain(6 * RATE, RATE, [(2.0, 3.0)])
    inside = np.nonzero(g == 0.0)[0]
    fade_in = np.nonzero((g < 1.0) & (np.arange(len(g)) < inside[0]))[0]
    fade_out = np.nonzero((g < 1.0) & (np.arange(len(g)) > inside[-1]))[0]
    assert 0 < len(fade_in) <= int(vg.FADE_S * RATE) and 0 < len(fade_out) <= int(vg.FADE_S * RATE)


def test_the_remedy_never_cuts_inside_a_word():
    words = [(0.5, 1.4), (1.6, 2.4), (2.6, 3.5), (3.7, 4.6)]          # the ducked deck's words
    # the clash starts inside the first word and stops inside the third
    g = vg.duck_gain(6 * RATE, RATE, [(1.0, 3.0)], words)
    for ws, we in words:
        seg = g[int(ws * RATE):int(we * RATE)]
        assert seg.min() == seg.max(), (ws, we)          # a word is wholly ducked or wholly kept, never cut half way
    assert g[int(0.6 * RATE)] == 0.0 and g[int(3.4 * RATE)] == 0.0          # both touched words are ducked whole
    assert g[int(4.0 * RATE)] == 1.0                                          # the fourth is untouched


def test_the_guard_uses_word_edges_when_the_deck_knows_its_words():
    va, vb = tone([(0.0, 4.0)], 6.0), tone([(0.6, 1.5), (1.7, 2.5), (2.7, 3.6)], 6.0, 330.0)
    words = [(0.6, 1.5), (1.7, 2.5), (2.7, 3.6)]
    r = vg.guard_overlap(va, vb, RATE, words_b=words)
    assert r["after_s"] <= vg.BOUND_S
    for ws, we in words:
        seg = r["gain"][int(ws * RATE):int(we * RATE)]
        assert seg.min() == seg.max()


def test_a_pair_that_does_not_overlap_is_left_untouched():
    va, vb = tone([(0.0, 2.0)], 6.0), tone([(3.0, 5.0)], 6.0, 330.0)
    r = vg.guard_overlap(va, vb, RATE)
    assert r["gain"] is None and r["remedy"] == "none" and r["before_s"] == 0.0 and r["after_s"] == 0.0


def _fake(tmp_path, va, vb, o_prev=0, o_next=0, incoming=True):
    np.save(tmp_path / "prev_vocal.npy", va)
    st = SimpleNamespace(out_dir=tmp_path, rate=RATE, vocal_clash=[],
                         spans=[{"name": "A", "offset_frames": o_prev, "vocal": "prev_vocal.npy"}])
    y = np.repeat((vb + 0.01)[:, None], 2, axis=1).astype(np.float32)
    dk = SimpleNamespace(incoming=incoming, o0=o_next, vv_full=vb.copy(), y=y, d=SimpleNamespace(name="B", info={}))
    return st, dk


def test_render_hook_leaves_a_non_overlapping_pair_bit_identical(tmp_path):
    va, vb = tone([(0.0, 2.0)], 6.0), tone([(3.0, 5.0)], 6.0, 330.0)
    st, dk = _fake(tmp_path, va, vb)
    y0, v0 = dk.y.copy(), dk.vv_full.copy()
    vg.guard_render(st, dk)
    assert np.array_equal(dk.y, y0) and np.array_equal(dk.vv_full, v0)
    assert st.vocal_clash[0]["remedy"] == "none" and st.vocal_clash[0]["after_s"] == 0.0


def test_render_hook_ducks_the_incoming_vocal_and_reports_before_and_after(tmp_path):
    va, vb = tone([(0.0, 4.0)], 6.0), tone([(1.0, 5.0)], 6.0, 330.0)
    st, dk = _fake(tmp_path, va, vb)
    vg.guard_render(st, dk)
    row = st.vocal_clash[0]
    assert row["from"] == "A" and row["to"] == "B" and row["before_s"] >= 2.9 and row["after_s"] <= vg.BOUND_S
    assert row["remedy"] in ("duck", "duck_forced") and row["windows"]
    assert np.abs(dk.vv_full[int(1.5 * RATE):int(3.5 * RATE)]).max() == 0.0          # the incoming vocal is out of the clash
    assert np.abs(dk.y[int(1.5 * RATE):int(3.5 * RATE), 0] - 0.01).max() < 1e-6      # and out of the mix (vocal removed from y)
    assert np.array_equal(dk.vv_full[int(4.5 * RATE):int(4.9 * RATE)], vb[int(4.5 * RATE):int(4.9 * RATE)])


def test_a_forced_redo_that_still_clashes_fails_and_the_row_says_so():
    va, vb = tone([(0.0, 4.0)], 6.0), tone([(1.0, 5.0)], 6.0, 330.0)
    r = vg.guard_overlap(va, vb, RATE, bound_s=-1.0)          # an impossible bound: even a full duck cannot meet it
    assert r["remedy"] == "failed" and r["rerendered"] is True


def test_shift_candidates_measure_the_options_and_are_not_applied():
    va, vb = tone([(0.0, 3.0)], 12.0), tone([(0.0, 3.0)], 12.0, 330.0)
    rows = vg.shift_candidates(va, vb, RATE, bar_s=2.0)
    assert {r["bars"] for r in rows} == {-2, -1, 0, 1, 2} and rows[0]["seconds"] == 0.0 and rows[-1]["bars"] == 0


def test_the_bound_is_the_same_number_in_the_engine_and_the_web_gate():
    from djai.lean.web import planning
    assert planning.VOCAL_CLASH_BOUND_S == vg.BOUND_S == 0.25


# ---------------------------------------------------------------- the web gate (mocked engine)

pytest.importorskip("fastapi")
from test_lean_web import FakeEngine, wait_for  # noqa: E402
from test_lean_web_business import make, order  # noqa: E402


class ClashEngine(FakeEngine):
    def __init__(self, after_s, **kw):
        super().__init__(**kw)
        self.after_s = after_s

    def render(self, songs, work, out):
        rep = super().render(songs, work, out)
        rep["vocal_clash"] = [{"from": "01", "to": "02", "before_s": 2.0, "after_s": self.after_s, "remedy": "duck_forced",
                               "windows": [[10.0, 12.0]], "rerendered": True}]
        (out / "mix_report.json").write_text(json.dumps(rep))
        return rep


def _run(tmp_path, after_s):
    client, _ = make(tmp_path, ClashEngine(after_s))
    with client:
        r = order(client, version="explicit")
        j = wait_for(client, r.json()["id"], lambda j: j["status"] in ("done", "failed", "review"))
        job = json.loads((tmp_path / "data" / "jobs" / r.json()["id"] / "job.json").read_text())
        return j["status"], job


def test_the_gate_holds_a_mix_whose_forced_redo_still_clashes(tmp_path):
    status, job = _run(tmp_path, 0.8)
    assert status == "review" and "two vocals overlap" in job["review"]["hold_reason"]
    assert job["result"]["vocal_clash"]["failed"]


def test_the_gate_delivers_a_mix_inside_the_bound(tmp_path):
    status, job = _run(tmp_path, 0.2)
    assert status == "done" and job["result"]["vocal_clash"]["failed"] == []
