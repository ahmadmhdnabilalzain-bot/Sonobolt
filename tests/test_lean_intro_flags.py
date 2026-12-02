"""Scenario flags per song (``djai.lean.intro_flags``): pure functions over synthetic records, no audio."""

from __future__ import annotations

import numpy as np

from djai.lean import intro_flags as F


def make_rec(n=40, cue=20, wordless=(), words_from=None, regular=True, dur=200.0):
    """A synthetic analysis record: bar i starts at 2 i s; ``wordless`` bars are vocal-active without a word."""
    active = [0] * n
    tokens = [""] * n
    for i in range(words_from if words_from is not None else cue, n):
        active[i], tokens[i] = 1, "w"
    for i in wordless:
        active[i], tokens[i] = 1, ""
    return {
        "grid": {"bars": [2.0 * i for i in range(n + 1)], "regular": regular},
        "bars": {"vocal_active": active, "tokens": tokens},
        "first_vocal_bar": cue,
        "source": {"duration_s": dur},
    }


def names(flags):
    return [f["flag"] for f in flags]


def one(flags, name):
    return next(f for f in flags if f["flag"] == name)


def test_every_flag_has_the_documented_shape():
    flags = F.scenario_flags(
        {"intro_kind": "generated", "native_intro_skipped": "irregular bar grid"},
        make_rec(),
        has_confirmed=False,
    )
    for f in flags:
        assert (
            set(f) >= {"flag", "rule", "why", "severity"}
            and f["severity"] in ("info", "check")
            and f["why"]
        )


def test_ok_native_and_ok_generated():
    nat = F.scenario_flags(
        {"intro_kind": "native", "native_intro": {"passage_bars": 7, "fill_bars": 1}},
        make_rec(),
        has_confirmed=False,
    )
    assert "ok_native" in names(nat) and "ok_generated" not in names(nat)
    assert "7 own bars" in one(nat, "ok_native")["why"]
    gen = F.scenario_flags({"intro_kind": "generated"}, make_rec(), has_confirmed=False)
    assert "ok_generated" in names(gen) and "native_refused" not in names(gen)


def test_native_refused_carries_the_engine_reason_kind():
    cases = {
        "engine cue bar 12: only 3 clean bars before it (< 4); first rejecting bar 8 (vocal / ASR word, vocal -5 dB re singing)": "vocal_in_window",
        "engine cue bar 12: kick pattern unreliable: no loop": "kick_pattern_unreliable",
        "irregular bar grid": "irregular_grid",
        "engine cue bar 3: fewer than 4 bars before it": "too_few_clean_bars",
        "native intro error: ValueError": "error",
        "engine cue bar 9: drums present in only 3 of the 8 passage bars": "drums_missing",
        "something new": "other",
    }
    for reason, kind in cases.items():
        f = one(
            F.scenario_flags(
                {"intro_kind": "generated", "native_intro_skipped": reason},
                None,
                has_confirmed=False,
            ),
            "native_refused",
        )
        assert f["kind"] == kind and reason in f["why"]
    err = one(
        F.scenario_flags(
            {
                "intro_kind": "generated",
                "native_intro_skipped": "native intro error: X",
            },
            None,
            has_confirmed=False,
        ),
        "native_refused",
    )
    assert err["severity"] == "check"


def test_irregular_grid_from_the_record_or_the_quality_block():
    assert "irregular_grid" in names(
        F.scenario_flags({}, make_rec(regular=False), has_confirmed=False)
    )
    assert "irregular_grid" in names(
        F.scenario_flags(
            {"quality": {"grid_regular": False}}, None, has_confirmed=False
        )
    )
    assert "irregular_grid" not in names(
        F.scenario_flags(
            {"quality": {"grid_regular": True}}, make_rec(), has_confirmed=False
        )
    )


def test_pickup_loud_within_3_db_of_singing():
    def flags(rel):
        return F.scenario_flags(
            {"intro_kind": "native", "native_intro": {"pickup": {"rel_db": rel}}},
            None,
            has_confirmed=False,
        )

    assert "pickup_loud" in names(flags(-2.0)) and "pickup_loud" in names(flags(-3.0))
    assert "pickup_loud" not in names(flags(-10.0))
    assert "pickup_loud" not in names(
        F.scenario_flags(
            {"intro_kind": "native", "native_intro": {"pickup": None}},
            None,
            has_confirmed=False,
        )
    )


def test_spoken_or_wordless_opening_when_the_cue_is_far_from_the_first_word():
    spoken = make_rec(cue=20, words_from=5)  # words from bar 5, cue at bar 20
    f = one(
        F.scenario_flags({}, spoken, has_confirmed=False), "spoken_or_wordless_opening"
    )
    assert "15 bars apart" in f["why"] and f["severity"] == "check"
    assert "spoken_or_wordless_opening" not in names(
        F.scenario_flags({}, make_rec(cue=20, words_from=19), has_confirmed=False)
    )
    silent = make_rec()
    silent["bars"]["tokens"] = [""] * 40
    assert (
        "no transcribed word"
        in one(
            F.scenario_flags({}, silent, has_confirmed=False),
            "spoken_or_wordless_opening",
        )["why"]
    )


def test_a_16_bar_wordless_run_before_the_cue_proposes_its_start():
    rec = make_rec(
        n=60, cue=30, wordless=range(10, 26)
    )  # bars 10..25, ends before the cue, starts 20 bars before
    f = one(
        F.scenario_flags({}, rec, has_confirmed=False), "possible_missed_opening_vocal"
    )
    assert (
        f["proposed_first_vocal_s"] == 20.0
        and f["severity"] == "check"
        and f["rule"] == "DJAI-323"
    )
    assert "16 bars" in f["why"]


def test_the_run_must_be_at_least_8_bars():
    assert F.MISSED_RUN_BARS == 8
    eight = make_rec(n=60, cue=30, wordless=range(10, 18))
    assert (
        one(
            F.scenario_flags({}, eight, has_confirmed=False),
            "possible_missed_opening_vocal",
        )["proposed_first_vocal_s"]
        == 20.0
    )
    seven = make_rec(n=60, cue=30, wordless=range(10, 17))
    assert "possible_missed_opening_vocal" not in names(
        F.scenario_flags({}, seven, has_confirmed=False)
    )


def test_a_confirmed_song_does_not_get_the_proposal():
    rec = make_rec(n=60, cue=30, wordless=range(10, 26))
    flags = F.scenario_flags({}, rec, has_confirmed=True)
    assert "possible_missed_opening_vocal" not in names(flags)


def test_a_broken_run_does_not_count_and_a_run_after_the_cue_does_not_count():
    broken = make_rec(
        n=60, cue=30, wordless=[*range(10, 17), *range(18, 25)]
    )  # a bar without activity at 17
    broken["bars"]["vocal_active"][17] = 0
    assert "possible_missed_opening_vocal" not in names(
        F.scenario_flags({}, broken, has_confirmed=False)
    )
    worded = make_rec(n=60, cue=30, wordless=range(10, 25))
    worded["bars"]["tokens"][17] = "word"  # a transcribed word splits the run
    assert "possible_missed_opening_vocal" not in names(
        F.scenario_flags({}, worded, has_confirmed=False)
    )
    after = make_rec(n=60, cue=10, wordless=range(30, 50))
    assert "possible_missed_opening_vocal" not in names(
        F.scenario_flags({}, after, has_confirmed=False)
    )


def test_a_run_that_ends_at_the_cue_but_starts_less_than_4_bars_before_it_is_ignored():
    assert F.missed_opening_run([1] * 12, [""] * 12, 3) is None  # runs over the cue
    assert F.missed_opening_run([1] * 8, [""] * 8, 8) == (0, 8)
    assert (
        F.missed_opening_run(None, None, 8) is None
        and F.missed_opening_run([1] * 9, [""] * 9, None) is None
    )


def test_the_proposal_is_only_a_proposal_the_inputs_are_untouched():
    rec = make_rec(n=60, cue=30, wordless=range(10, 26))
    before = repr(rec)
    F.scenario_flags({}, rec, has_confirmed=False)
    assert repr(rec) == before and rec["first_vocal_bar"] == 30


def test_tail_silence_from_the_report_number_or_the_audio():
    assert "tail_silence" in names(
        F.scenario_flags({"tail_silence_s": 2.5}, None, has_confirmed=False)
    )
    assert "tail_silence" not in names(
        F.scenario_flags({"tail_silence_s": 1.0}, None, has_confirmed=False)
    )
    assert "tail_silence" not in names(
        F.scenario_flags({}, None, has_confirmed=False)
    )  # no number: skipped
    x = np.zeros((1000, 2), np.float32)
    x[100, 0] = 0.5
    assert F.tail_silence_s(x, 100) == 8.99
    assert F.tail_silence_s(np.zeros((300, 2), np.float32), 100) == 3.0


def test_short_song_and_refused_rows():
    assert "short_song" in names(
        F.scenario_flags({}, make_rec(dur=90.0), has_confirmed=False)
    )
    assert "short_song" not in names(
        F.scenario_flags({}, make_rec(dur=200.0), has_confirmed=False)
    )
    r = F.refused_flags(
        "SongTooShort: a.mp3: 30 s is shorter than 60 s, so it is not a song"
    )
    assert names(r) == ["refused", "short_song"] and r[1]["rule"] == "DJAI-321"
    assert names(F.refused_flags("ValueError: boom")) == ["refused"]


def test_no_inputs_gives_no_crash():
    assert F.scenario_flags({}, None, has_confirmed=False) == []
