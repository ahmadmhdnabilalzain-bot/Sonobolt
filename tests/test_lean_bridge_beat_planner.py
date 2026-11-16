"""DJAI-297: the planner picks the bridge beat only behind its flag (off by default), on gaps its design table covers, and
the mix still renders the tempo cut there (the bridge beat's render is not wired into ``mix.render`` yet)."""
from __future__ import annotations

import numpy as np

from djai.lean.mix import SAMPLE_RATE as SR, Deck, plan
from djai.lean.reason.rules import JoinFacts, SetState, decide


def facts(**kw) -> JoinFacts:
    base = dict(a="a", b="b", gap_pct=15.0, gap_bpm=15.0, relation="direct", same_meter=True, exit_line_clean=True,
                b_has_line=True, pickup_s=0.0, entry_db=0.0, entry_peak_db=-1.0, hook_at_entry=False, a_has_kick=True,
                hold="vocal", stems_drop_db=20.0, a_bars=40, b_bars=40, tempo_trusted=True, a_bpm=100.0, b_bpm=115.0)
    return JoinFacts(**{**base, **kw})


def test_off_by_default():
    assert decide(facts()).technique != "bridge_beat"
    assert SetState().use_bridge_beat is False


def test_flag_on_picks_the_bridge_beat_on_a_15_bpm_gap():
    d = decide(facts(), SetState(use_bridge_beat=True))
    assert d.technique == "bridge_beat" and d.rule == "owner_bridge_beat_on_request"


def test_flag_on_leaves_blendable_and_too_wide_gaps_alone():
    assert decide(facts(gap_pct=3.0, gap_bpm=3.0, a_bpm=100.0, b_bpm=103.0), SetState(use_bridge_beat=True)).technique != "bridge_beat"
    wide = facts(gap_pct=40.0, gap_bpm=60.0, a_bpm=100.0, b_bpm=160.0)       # no ride of <= 8 bars keeps the rates
    assert decide(wide, SetState(use_bridge_beat=True)).technique != "bridge_beat"
    assert decide(facts(a_bpm=None, b_bpm=None), SetState(use_bridge_beat=True)).technique != "bridge_beat"


def test_bridge_beat_wins_over_the_old_generated_bridge():
    d = decide(facts(), SetState(use_bridges=True, use_bridge_beat=True))
    assert d.technique == "bridge_beat"


def _deck(name, bpm, nbars, exit_bar=None, beats=4):
    bar = int(round(SR * 60 * beats / bpm))
    frames = [k * bar for k in range(nbars + 1)]
    pcm = np.zeros((frames[-1], 2), np.float32)
    rng = np.random.default_rng(len(name) + int(bpm))
    for k in range(0, frames[-1] - 400, bar // beats):
        pcm[k:k + 300] += (0.5 * rng.standard_normal((300, 2)) * np.exp(-np.arange(300) / 60)[:, None]).astype(np.float32)
    return Deck(name=name, mix=pcm, vocals=np.zeros_like(pcm), bar_frames=frames, bpm=bpm, beats_per_bar=beats,
                exit_bar=exit_bar, info={"choruses": []})


def test_mix_plan_marks_the_join_only_with_the_flag_and_keeps_the_cut():
    decks = [_deck("a", 100, 40, 30), _deck("b", 116, 40)]
    off = plan(decks, overlap=8, allow_cuts=True, rate=SR)
    assert off["cuts"] == [True] and "bridge_beat" not in off["joins"][0]
    on = plan([_deck("a", 100, 40, 30), _deck("b", 116, 40)], overlap=8, allow_cuts=True, rate=SR, use_bridge_beat=True)
    j = on["joins"][0]
    assert on["cuts"] == [True] and j["bridge_beat"]["bridge"] is True and j["bridge_beat"]["renders_as"] == "tempo_cut"
    assert on["total_bars"] == off["total_bars"]              # nothing about the render changes yet


def test_mix_plan_flag_ignores_blendable_joins():
    p = plan([_deck("a", 120, 60, 50), _deck("b", 124, 60)], overlap=8, allow_cuts=True, rate=SR, use_bridge_beat=True)
    assert p["cuts"] == [False] and "bridge_beat" not in p["joins"][0]
