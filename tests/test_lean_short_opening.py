"""An opening shorter than the intro, filled with copies of its own bars, needs proof (DJAI-532): synthetic stubs."""
from types import SimpleNamespace

import pytest

from djai.lean import groove_build, groove_loop
from djai.lean.file_check import Check


def phrases(bars, *, phrase_ok, states=None):
    return SimpleNamespace(entry=bars, first=0, n=8, states=states or ["full"] * (bars + 8),
                           evaluate=lambda tier, segments: {"phrase_ok": phrase_ok})


@pytest.mark.parametrize("bars, ok, states, doubted, replaced", [
    (3, True, None, False, False),
    (3, False, None, True, True),
    (3, True, ["full", "none", "full"] + ["full"] * 8, True, True),       # no steady beat of its own
    (6, False, None, True, False),                                         # kept, and the file is held
    (6, True, ["none"] * 14, False, False),                                # the beat rule is for short openings only
    (8, False, None, False, False),                                        # nothing is copied
])
def test_copies_need_a_confirmed_phrase_and_a_short_opening_a_beat(monkeypatch, bars, ok, states, doubted, replaced):
    monkeypatch.setattr(groove_loop, "_own_groove", lambda ph: ["loop"])
    doubt, loops = groove_loop._copied_opening(phrases(bars, phrase_ok=ok, states=states), [])
    assert bool(doubt) is doubted and bool(loops) is replaced


@pytest.mark.parametrize("bass, bare", [([0] * 8, True), ([0, 0, 0, 0, 0, 1, 1, 1], True), ([1] * 8, False)])
def test_a_verse_without_bass_is_told_apart(bass, bare):
    assert groove_loop._bare_verse(SimpleNamespace(present={"bass": bass}, entry=0)) is bare


def groove(tier="o", segments=2, **report):
    return SimpleNamespace(report={"tier": tier, "segments": [[0, 1, "open"]] * segments, "continuous": True, **report})


@pytest.mark.parametrize("judged", [False, True])
def test_a_phrase_failed_or_not_judged_is_not_a_pass_on_copied_bars(judged):
    checks = [Check("intro_phrase", False, None, -0.01, "why", judged=judged)]
    assert groove_build.soften(checks, groove()) == checks
    assert groove_build.copy_doubt(groove(), checks)
    assert groove_build.soften(checks, groove(segments=1))[0].passed       # the song's own bars run in: a warning
    assert groove_build.copy_doubt(groove(segments=1), checks) is None


def test_a_confirmed_phrase_holds_nothing_and_a_loop_stage_doubt_does():
    passed = [Check("intro_phrase", True, 0.1, -0.01, "in step")]
    assert groove_build.copy_doubt(groove(), passed) is None
    assert groove_build.copy_doubt(groove(opening_doubt="not confirmed"), passed) == "not confirmed"
    assert groove_build.copy_doubt(groove(tier="d"), []) is None


def test_a_loop_that_replaced_a_short_opening_holds_the_file_unless_its_phrase_passes():
    loop = groove(tier="d", gave_way=True)
    assert groove_build.copy_doubt(loop, [Check("intro_phrase", False, -0.2, -0.01, "out of step")])
    assert groove_build.copy_doubt(loop, [Check("intro_phrase", True, 0.2, -0.01, "in step")]) is None


def test_a_bare_verse_asks_the_loops_of_both_halves_and_keeps_those_in_step(monkeypatch):
    """The verse (bar 3) plays no bass: windows on and two bars off the entry's grid are tried; the check picks."""
    ph = SimpleNamespace(entry=3, n=8, present={"bass": [0] * 24}, f=SimpleNamespace(bars=24),
                         loop=lambda w, k: (w, k, "mix"), needs_beat=lambda segments: [],
                         evaluate=lambda tier, segments: {"segments": segments, "cropped": False, "level_ok": True,
                                                          "parts": {"missing": 0.0}, "total": segments[0][0]})
    monkeypatch.setattr(groove_loop, "_replacement", lambda ph: [])
    monkeypatch.setattr(groove_loop, "_file_in_step", lambda ph, c: c["segments"][0][0] % 4 == 1)    # half a phrase off
    monkeypatch.setattr(groove_loop, "_lands_on_one", lambda ph, c: True)
    found = groove_loop._own_groove(ph)
    assert found and all(c["segments"][0][0] % 4 == 1 for c in found) and found[0]["segments"][0][0] == 5


@pytest.mark.parametrize("uncropped_in_step, first", [(True, 5), (False, 9)])
def test_a_cropped_loop_in_step_comes_only_after_the_uncropped(monkeypatch, uncropped_in_step, first):
    ph = SimpleNamespace(entry=3, n=8, present={"bass": [0] * 24}, f=SimpleNamespace(bars=24),
                         loop=lambda w, k: (w, k, "mix"), needs_beat=lambda segments: [],
                         evaluate=lambda tier, segments: {"segments": segments, "cropped": segments[0][0] == 9,
                                                          "level_ok": True, "parts": {"missing": 0.0},
                                                          "total": segments[0][0]})
    monkeypatch.setattr(groove_loop, "_replacement", lambda ph: [])
    monkeypatch.setattr(groove_loop, "_file_in_step",
                        lambda ph, c: c["segments"][0][0] in ((5, 9) if uncropped_in_step else (9,)))
    monkeypatch.setattr(groove_loop, "_lands_on_one", lambda ph, c: True)
    assert groove_loop._own_groove(ph)[0]["segments"][0][0] == first

