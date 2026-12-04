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


# ---------------------------------------------------------------- K2: the plan shortens an overlap that would have two voices

def _deck(name, voc_bars, exit_bar=None, nbars=40, bar_n=RATE):
    """One bar a second; vocals sing in the given (first, last+1) bars."""
    from djai.lean.mix import Deck
    v = np.zeros(nbars * bar_n + bar_n, np.float32)
    for a, b in voc_bars:
        t = np.arange((b - a) * bar_n) / RATE
        v[a * bar_n:b * bar_n] = 0.3 * np.sin(2 * np.pi * 330 * t)
    st = np.stack((v, v), axis=1)
    return Deck(name=name, mix=st, vocals=st, bar_frames=[i * bar_n for i in range(nbars + 1)], bpm=240.0, beats_per_bar=4,
                exit_bar=exit_bar, info={})


def _joins(mode="direct"):
    return [{"mode": mode}]


def test_a_clean_overlap_keeps_its_length():
    from djai.lean.mix.deck import Shape
    a = _deck("A", [(10, 20)], exit_bar=30)                       # silent over its last 8 bars
    b = _deck("B", [(12, 30)])                                    # cue at bar 8: its intro (bars 0-8) is silent
    shapes, notes = vg.shorten_overlaps([a, b], [Shape(overlap=8)], [False], _joins(), RATE)
    assert shapes[0].overlap == 8 and notes == {}


def test_an_overlap_with_two_voices_is_shortened_to_the_longest_that_is_clean():
    from djai.lean.mix.deck import Shape
    a = _deck("A", [(10, 26)], exit_bar=30)          # sings until bar 26: the first 4 of an 8-bar overlap (bars 22-30) clash...
    b = _deck("B", [(0, 8)])                         # ...with the incoming intro singing over all of its bars 0-8
    s8 = Shape(overlap=8)
    clash8 = vg.overlap_clash_s(a, 30, b, 8, 8, RATE)
    assert clash8 >= 3.5                              # bars 22-26 sing together
    shapes, notes = vg.shorten_overlaps([a, b], [s8], [False], _joins(), RATE)
    assert shapes[0].overlap == 4 and notes[0]["from"] == 8 and notes[0]["to"] == 4
    assert vg.overlap_clash_s(a, 30, b, 8, 4, RATE) <= vg.BOUND_S and notes[0]["two_vocal_s"] <= vg.BOUND_S


def test_half_and_double_time_joins_keep_an_even_overlap():
    from djai.lean.mix.deck import Shape
    a = _deck("A", [(10, 28)], exit_bar=30)
    b = _deck("B", [(0, 8)])
    shapes, notes = vg.shorten_overlaps([a, b], [Shape(overlap=8)], [False], _joins("half"), RATE)
    assert shapes[0].overlap % 2 == 0 and shapes[0].overlap < 8


def test_a_tempo_cut_and_a_deck_without_vocals_are_left_alone():
    from djai.lean.mix.deck import TEMPO_CUT, Shape
    a, b = _deck("A", [(10, 28)], exit_bar=30), _deck("B", [(0, 8)])
    assert vg.shorten_overlaps([a, b], [TEMPO_CUT], [True], _joins("cut"), RATE) == ([TEMPO_CUT], {})
    a.vocals = None
    assert vg.shorten_overlaps([a, b], [Shape(overlap=8)], [False], _joins(), RATE)[1] == {}


def test_plan_records_a_shortened_overlap_in_the_join_and_in_join_overlap():
    from djai.lean.mix import plan
    a = _deck("A", [(10, 26)], exit_bar=30)
    b = _deck("B", [(0, 8)])
    b.bpm = a.bpm
    p = plan([a, b], overlap=8, rate=RATE)
    assert p["join_overlap"][0] < 8 and p["joins"][0]["overlap_shortened"]["from"] == 8
    assert p["joins"][0]["overlap_fast_bars"] == p["join_overlap"][0]


# ---------------------------------------------------------------- K2: word times from the edit reach the guard

def test_words_prepared_s_maps_source_words_through_the_blocks():
    from djai.lean.djedit import words_prepared_s
    tl = {"segment_src_frames": [[0, 0], [10 * RATE, 14 * RATE], [30 * RATE, 36 * RATE]],
          "segment_out_frames": [0, 8 * RATE, 12 * RATE]}
    words = [{"start": 11.0, "end": 11.5}, {"start": 13.8, "end": 14.6}, {"start": 31.0, "end": 31.4}, {"start": 20.0, "end": 20.5}]
    got = words_prepared_s(words, tl, RATE)
    assert got == [(9.0, 9.5), (11.8, 12.0), (13.0, 13.4)]          # the second is cut at its block's end; 20.0 is in no block
    assert words_prepared_s([], tl, RATE) == [] and words_prepared_s(None, tl, RATE) == []


def test_words_reach_output_time_through_the_render_bar_map():
    dk = SimpleNamespace(d=SimpleNamespace(info={"words_prepared_s": [(1.0, 1.5), (3.0, 3.5)]}), o0=2 * RATE,
                         src_b=[0, RATE, 2 * RATE, 3 * RATE, 4 * RATE], local=np.array([0, 2 * RATE, 4 * RATE, 6 * RATE, 8 * RATE]))
    # the deck is stretched to twice its length (each native bar plays as two output bars' worth) and starts at 2 s
    assert vg.words_output_s(dk, RATE) == [(4.0, 5.0), (8.0, 9.0)]
    assert vg.words_output_s(SimpleNamespace(d=SimpleNamespace(info={})), RATE) == []


def test_the_guard_uses_the_decks_words_when_it_has_them(tmp_path):
    va, vb = tone([(0.0, 4.0)], 6.0), tone([(0.6, 1.5), (1.7, 2.5), (2.7, 3.6)], 6.0, 330.0)
    st, dk = _fake(tmp_path, va, vb)
    dk.d.info["words_prepared_s"] = [(0.6, 1.5), (1.7, 2.5), (2.7, 3.6)]
    dk.src_b, dk.local = [0, 6 * RATE], np.array([0, 6 * RATE])
    vg.guard_render(st, dk)
    assert st.vocal_clash[0]["after_s"] <= vg.BOUND_S
    for a, b in dk.d.info["words_prepared_s"]:
        seg = dk.vv_full[int(a * RATE):int(b * RATE)]
        assert (seg == 0).all() or (seg == vb[int(a * RATE):int(b * RATE)]).all()          # a word is ducked whole or kept whole
