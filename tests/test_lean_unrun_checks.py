"""A check that did not run is never "passed": not in the checks, the choice between attempts, the trace or the list."""
from types import SimpleNamespace

import numpy as np
import pytest

from djai.lean import file_check, groove_build, groove_loop
from djai.lean.file_check import Check


def check(name, passed=True, judged=True, advisory=False):
    return Check(name, passed, None, None, f"{name} why", judged=judged, advisory=advisory)


def intro(**over):
    return SimpleNamespace(**{"entry_bar": 8, "window_bar": 4, "window_bars": 4, "report": {}, **over})


def voice(monkeypatch, *sung_bars):
    """``sung_between`` answers for a song sung in these bars (from 0)."""
    asked = []

    def between(song, a, b):
        asked.append((a, b))
        return any(a < (k + 1) * 4 and b > k * 4 for k in sung_bars)

    monkeypatch.setattr(groove_build, "_module", lambda name: SimpleNamespace(PICKUP_MAX_BEATS=2.0, sung_between=between))
    return asked


@pytest.mark.parametrize("sung_bars", [(5,), (1,)])          # in the intro's own bars, or before the entry
def test_singing_without_a_matched_line_is_not_judged_and_held(monkeypatch, sung_bars):
    voice(monkeypatch, *sung_bars)
    got = groove_build.lyric_check(SimpleNamespace(report={}), intro(), None)
    assert got is not None and not got.judged and not got.advisory and not got.passed
    assert "no lyric line was matched" in got.why


def test_no_singing_is_not_applicable_and_holds_nothing(monkeypatch):
    voice(monkeypatch, 12)                                     # the singing starts after the entry
    got = groove_build.lyric_check(SimpleNamespace(report={}), intro(), None)
    assert got is not None and got.advisory and not got.judged and not got.passed
    assert got.why.startswith("Not applicable, no singing")


def test_the_pickup_kept_before_the_entry_is_not_counted(monkeypatch):
    asked = voice(monkeypatch)
    groove_build.lyric_check(SimpleNamespace(report={}), intro(report={"entry": {"pickup_beats": 3.0}}), None)
    assert max(b for a, b in asked if a < 0) == 29             # entry on beat 32, three beats kept


def test_voice_that_cannot_be_read_is_not_judged(monkeypatch):
    def broken(*a):
        raise KeyError("vocals")
    monkeypatch.setattr(groove_build, "_module", lambda name: SimpleNamespace(PICKUP_MAX_BEATS=2.0, sung_between=broken))
    got = groove_build.lyric_check(SimpleNamespace(report={}), intro(), None)
    assert not got.judged and not got.advisory


def test_sung_between_wants_two_voiced_beats_in_one_bar(monkeypatch):
    on = np.zeros(40, bool)
    on[[4 + 9, 4 + 14, 4 + 20, 4 + 21]] = True                 # beats 9, 14 (one a bar) and 20, 21 (bar 5)
    monkeypatch.setattr(groove_loop, "match_stems", lambda song: (song, 1.0, 0.0))
    monkeypatch.setattr(groove_loop, "_sung_beats", lambda song: (-4, on))
    assert not groove_loop.sung_between(None, -4, 16) and groove_loop.sung_between(None, 0, 24)


def test_an_unjudged_phrase_on_a_continuous_intro_stays_unjudged():
    groove = SimpleNamespace(report={"continuous": True})
    left = groove_build.soften([check("intro_phrase", False, judged=False)], None, groove)[0]
    assert not left.judged and not left.passed
    failed = groove_build.soften([check("intro_phrase", False)], None, groove)[0]        # judged and failed: warns, as before
    assert failed.passed and failed.why.startswith("Warning:")


def test_of_two_attempts_with_nothing_failed_the_one_with_fewer_unjudged_wins(monkeypatch):
    made = {"first": [check("a"), check("b", False, judged=False)], "straight": [check("a"), check("b")]}
    monkeypatch.setattr(groove_build, "first_groove", lambda *a: (SimpleNamespace(report={}), None))
    monkeypatch.setattr(groove_build, "sung_from", lambda *a: (True, None))
    monkeypatch.setattr(groove_build, "ladder", lambda *a: [("straight", lambda: None, "straight")])
    monkeypatch.setattr(groove_build, "HELPS", {"straight": {"a"}})
    # the first fails "a", so the ladder runs; the second fails as much but has nothing unjudged
    made = {"first": [check("a", False), check("b", False, judged=False)], "straight": [check("a", False), check("b")]}
    monkeypatch.setattr(groove_build, "_attempt", lambda label, *a, **k: {
        "label": label, "checks": made[label], "score": groove_build.score(made[label])})
    best, tried, _ = groove_build.best_edit(SimpleNamespace(report={}), [])
    assert [t["label"] for t in tried] == ["first", "straight"] and best["label"] == "straight"
    made["straight"] = [check("a", False), check("c", False), check("b")]          # failed comes first
    assert groove_build.best_edit(SimpleNamespace(report={}), [])[0]["label"] == "first"


def test_a_delivered_version_with_fewer_unjudged_ranks_first():
    heard = lambda final: {"attempt": {"score": (0, 0, 0.0)}, "ear": {"status": "heard_ok"}, "final": final}
    assert groove_build.rank(heard([check("a")])) < groove_build.rank(heard([check("a", False, judged=False)]))


def test_an_intro_of_none_of_the_songs_bars_has_no_vocal_to_measure():
    got = groove_build.vocal_check(SimpleNamespace(), SimpleNamespace(window_bar=None))
    assert not got.judged and not got.passed and got.advisory and got.why.startswith("Nothing to measure")


def test_the_summary_names_a_warning_only_check_that_did_not_run():
    out = file_check.summary([check("clicks"), check("intro_crop", False, judged=False)])
    assert out["passed"] and "intro_crop why" in out["notes"]                      # reported, still decides nothing


def test_a_song_without_singing_may_be_usable_one_with_unchecked_singing_not():
    applies = check("lyric_before_entry", False, judged=False, advisory=True)
    held = check("lyric_before_entry", False, judged=False)
    assert groove_build.usability({"checks": [check("a"), applies], "sung": (True, 6.0)})["usable"]
    got = groove_build.usability({"checks": [check("a"), held], "sung": (True, 6.0)})
    assert not got["usable"] and got["reasons"] == [groove_build.NO_LYRIC_CHECK]


def test_nothing_failed_but_not_judged_is_said_in_plain_words():
    said = groove_build.not_clean({"failed": [], "not_judged": ["beat_one"], "reasons": []})["reasons"]
    assert said == ["not clean: nothing failed, but these checks were not judged: beat_one"]
    for facts in ({"failed": ["clicks"], "not_judged": ["beat_one"]}, {"failed": [], "not_judged": []}):
        assert groove_build.not_clean({**facts, "reasons": []})["reasons"] == []
