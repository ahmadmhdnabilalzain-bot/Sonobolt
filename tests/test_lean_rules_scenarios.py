"""Scenarios for the rulebook: facts in, a technique and a named rule out.

Written from the owner's notes (DJAI-144 and the ledger), `docs/TRANSITION-STUDY.md`, `docs/PRODUCER-KNOWLEDGE.md` and
`docs/ENGINE-PLAN.md` before the rules. No audio and no renders: these establish the logic of a decision, nothing about
how a join sounds. Only the owner's ear can say that.
"""
from __future__ import annotations

import itertools
import json
import re
import time
from dataclasses import fields
from pathlib import Path

import pytest

from djai.lean.reason.rules import (
    LONG_PLAY,
    OWNER,
    RULEBOOK,
    STRENGTHS,
    TECHNIQUES,
    Decision,
    JoinFacts,
    Prefer,
    Refuse,
    SetState,
    decide,
)

BLENDS = {"short_blend", "long_blend"}
LONG, SHORT, QUICK, FILT, DROP = "long_blend", "short_blend", "quick_cut", "filter_fade", "drop_swap"
NO_LINE = dict(b_has_line=False)
MID_WORD = dict(exit_line_clean=False)
BIG = dict(gap_pct=18.5, gap_bpm=20.0)
DROP_WANTED = SetState(want={DROP: 0.6, LONG: 0.4, SHORT: 0.2})     # a set that wants a drop swap, so only a refusal can stop it
HOOK = dict(hook_at_entry=True, hook_trusted=True)
ALL_UNSURE = dict(tempo_trusted=False, exit_line_trusted=False, b_line_trusted=False, stems_trusted=False, hook_trusted=False,
                  clash=95.0, clash_trusted=False, hook_at_entry=True)


def facts(**kw) -> JoinFacts:
    """A clean join: close tempo, the last line finished, the next song sings on the one."""
    base = dict(a="a", b="b", gap_pct=2.0, gap_bpm=2.0, relation="direct", same_meter=True, exit_line_clean=True, b_has_line=True,
                pickup_s=0.0, entry_db=0.0, entry_peak_db=-1.0, hook_at_entry=False, a_has_kick=True, hold="vocal", stems_drop_db=20.0,
                a_bars=40, b_bars=40, tempo_trusted=True)
    return JoinFacts(**{**base, **kw})


SCENARIOS = [
    # ------------------------------------------------------------------ the owner's listening notes (DJAI-144, part 0)
    ("note1_39_31_small_drop_keeps_the_blend_and_the_level_must_hold", {}, None, LONG, "target_mix", {"level_holds"}),
    ("note2_34_36_quality_drop_is_a_dirty_bed_so_no_bed", dict(bed_coupling=0.35), None, QUICK, "owner_dirty_bed", {"level_holds"}),
    ("note3_37_40_sweep_loud_effect_stays_under_the_music", {}, None, LONG, "target_mix", {"effects_under_the_music"}),
    ("note4_40_35_drum_loop_not_clean_coupling_is_negative", dict(bed_coupling=-0.395), None, QUICK, "owner_dirty_bed", set()),
    ("note4_dirty_bed_and_no_line_leaves_only_the_old_cut", dict(bed_coupling=0.4, **NO_LINE), None, "tempo_cut", "last_resort_echo_cut", set()),
    ("note5_35_33_horrible_bridge_becomes_a_big_gap", dict(hold="melody", **BIG), None, "big_gap", "big_gap_over_8pct", {"no_ride_no_generated_kit"}),
    ("note5_bridge_only_when_asked_for", BIG, SetState(use_bridges=True), "bridge", "owner_bridge_only_on_request", set()),
    ("note5_instrumental_with_instrumental_no_voice_no_8_bars", dict(hold=None), None, SHORT, "owner_instrumental_on_instrumental", set()),
    ("note5_instrumental_with_instrumental_melody_is_not_a_voice", dict(hold="melody"), None, SHORT, "owner_instrumental_on_instrumental", set()),
    ("fine_joins_31_34_and_36_37_change_nothing", {}, None, LONG, "target_mix", {"effects_end_on_the_one"}),
    ("plan_33_38_128_to_70_double_time_over_8_is_still_a_big_gap", dict(gap_pct=8.6, gap_bpm=12.0, relation="double"), None, "big_gap", "big_gap_over_8pct", set()),
    # ------------------------------------------------------------------ tempo: the study's bands and the owner's limit
    ("gap_3_exactly_is_flat_and_long", dict(gap_pct=3.0, gap_bpm=3.0), None, LONG, "target_mix", {"hold_tempo_flat"}),
    ("gap_over_3_a_long_blend_would_ride", dict(gap_pct=3.1, gap_bpm=3.5), None, SHORT, "ride_on_a_long_blend", set()),
    ("gap_exactly_8_can_still_blend", dict(gap_pct=8.0, gap_bpm=8.0), None, SHORT, "ride_on_a_long_blend", set()),
    ("gap_just_over_8_lets_the_beat_go", dict(gap_pct=8.01, gap_bpm=9.0), None, "big_gap", "big_gap_over_8pct", set()),
    ("gap_over_8_with_no_stems_cuts_instead", dict(stems_drop_db=None, **BIG), None, QUICK, "big_gap_needs_stems", set()),
    ("gap_over_8_with_bleeding_stems_cuts_instead", dict(stems_drop_db=4.0, **BIG), None, QUICK, "big_gap_stems_bleed", set()),
    ("gap_over_8_no_line_and_no_stems_fades_into_an_intro", dict(stems_drop_db=None, **BIG, **NO_LINE), None, FILT, "no_line_to_land_on", set()),
    ("gap_over_8_mid_word_with_a_pickup_leaves_only_the_echo_cut_no_big_gap_chops_a_word", dict(pickup_s=0.3, **BIG, **MID_WORD), None, "tempo_cut", "last_resort_echo_cut", set()),
    ("gap_over_8_nothing_to_hold_stays_a_short_breath", dict(hold=None, **BIG), None, "big_gap", "big_gap_over_8pct", {"short_breath"}),
    ("gap_over_8_mid_word_into_a_pickup_with_no_stems_leaves_the_old_cut", dict(stems_drop_db=None, pickup_s=0.3, **BIG, **MID_WORD), None, "tempo_cut", "last_resort_echo_cut", set()),
    # ------------------------------------------------------------------ owner rules against measured preferences
    ("owner_10_bpm_beats_a_gap_the_study_would_blend", dict(gap_pct=7.0, gap_bpm=11.0), None, QUICK, "owner_blend_within_10_bpm", set()),
    ("owner_mid_word_beats_a_set_that_wants_a_cut", MID_WORD, SetState(want={QUICK: 9.0, LONG: 0.5}), LONG, "owner_no_cut_mid_word", set()),
    ("owner_mid_word_beats_the_word_link", dict(word_link="same_word", **MID_WORD), None, LONG, "owner_no_cut_mid_word", set()),
    ("owner_no_chopped_word_at_a_pickup_beats_a_set_that_wants_a_filter", dict(pickup_s=0.2, **MID_WORD), SetState(want={FILT: 9.0, LONG: 0.5}), "tempo_cut", "last_resort_echo_cut", set()),
    ("owner_no_chopped_word_at_a_pickup_beats_a_set_that_wants_a_blend", dict(pickup_s=0.8, **MID_WORD), SetState(want={LONG: 9.0, SHORT: 0.5}), "tempo_cut", "last_resort_echo_cut", set()),
    ("a_pickup_over_a_finished_line_chops_nothing", dict(pickup_s=0.8), None, LONG, "target_mix", set()),
    ("singing_into_no_pickup_lets_a_blend_fade_the_word", dict(pickup_s=0.0, **MID_WORD), None, LONG, "target_mix", set()),
    ("owner_instrumental_rule_beats_the_long_play_target", dict(hold=None), SetState(want={LONG: 9.0, SHORT: 0.3}), SHORT, "owner_instrumental_on_instrumental", set()),
    ("owner_dirty_bed_beats_the_long_play_target", dict(bed_coupling=0.5), SetState(want={LONG: 9.0, QUICK: 0.3}), QUICK, "owner_dirty_bed", set()),
    ("owner_live_dj_cuts_count_together_while_a_blend_can_play", {}, SetState(previous=(QUICK, FILT, DROP), total_joins=5, want={QUICK: 9.0, LONG: 0.5}), LONG, "owner_cuts_count_together", set()),
    ("owner_bass_by_bar_7_beats_the_study_s_late_bass_on_8_bars", {}, None, LONG, "target_mix", {"bass_crosses_by_bar_7"}),
    # ------------------------------------------------------------------ refusals by the study and the practitioners
    ("no_kick_nothing_to_drop", dict(a_has_kick=False, **HOOK), DROP_WANTED, LONG, "no_kick_to_take_out", set()),
    ("hook_not_at_entry_no_drop_swap", dict(hook_trusted=True), DROP_WANTED, LONG, "hook_not_at_entry", set()),
    ("hook_under_its_peak_no_drop_swap", dict(entry_peak_db=-5.0, **HOOK), DROP_WANTED, LONG, "drop_swap_under_peak", set()),
    ("hook_and_everything_right_drops", HOOK, DROP_WANTED, DROP, "target_mix", set()),
    ("different_meters_no_blend", dict(same_meter=False), None, QUICK, "different_meters", set()),
    ("too_short_for_8_bars", dict(a_bars=6), None, SHORT, "too_short_for_8_bars", set()),
    ("too_short_for_either_blend", dict(b_bars=3), None, QUICK, "too_short_for_8_bars", set()),
    ("cut_into_a_quiet_line_would_drop_the_floor", dict(entry_db=-9.0, word_link="same_word"), None, LONG, "cut_drops_the_floor", set()),
    ("no_line_no_cut_and_no_big_gap_a_blend_is_fine", NO_LINE, None, LONG, "target_mix", set()),
    # ------------------------------------------------------------------ low confidence must not force a decision
    ("hook_untrusted_refused_by_name_even_with_everything_right", dict(hook_at_entry=True, hook_trusted=False), DROP_WANTED, LONG, "hook_not_trusted", set()),
    ("clash_untrusted_changes_nothing", dict(clash=95.0, clash_shift=(1, 20.0)), None, LONG, "target_mix", set()),
    ("clash_trusted_rubs_asks_for_another_pairing_and_never_moves_the_ranking", dict(clash=95.0, clash_trusted=True), None, LONG, "target_mix", {"try_another_pairing", "bed_harmony_out"}),
    ("tempo_untrusted_no_blend_and_no_big_gap_bonus", dict(tempo_trusted=False, **BIG), None, QUICK, "tempo_unsure_no_blend", set()),
    ("tempo_untrusted_at_a_small_gap_still_no_blend", dict(tempo_trusted=False), None, QUICK, "tempo_unsure_no_blend", set()),
    ("word_untrusted_counts_as_still_singing", dict(exit_line_trusted=False, word_link="same_word"), None, LONG, "owner_no_cut_mid_word", set()),
    ("line_untrusted_counts_as_no_line", dict(b_line_trusted=False, **BIG), None, FILT, "no_line_to_land_on", set()),
    ("stems_untrusted_count_as_no_stems", dict(stems_trusted=False, **BIG), None, QUICK, "stems_not_trusted", set()),
    ("everything_unsure_plays_the_move_that_asks_least", ALL_UNSURE, None, FILT, "tempo_unsure_no_blend", {"land_on_the_intro"}),
    ("everything_unsure_and_singing_into_a_pickup_old_cut", dict(pickup_s=0.2, **ALL_UNSURE), None, "tempo_cut", "last_resort_echo_cut", set()),
    # ------------------------------------------------------------------ words: a preference, never a demand
    ("same_word_prefers_the_cut_on_the_line", dict(word_link="same_word"), None, QUICK, "word_link_same_word", {"hand_over_within_a_quarter_second"}),
    ("rhyme_does_not_force_a_cut_over_a_clean_long_blend", dict(word_link="rhyme"), None, LONG, "target_mix", set()),
    ("rhyme_settles_a_close_call", dict(word_link="rhyme"), SetState(previous=(LONG,)), QUICK, "word_link_loose", set()),
    # ------------------------------------------------------------------ the set: long play by default, no family over 60 %
    ("set_first_join_is_long_play", {}, SetState(), LONG, "target_mix", set()),
    ("set_second_join_changes_shape", {}, SetState(previous=(LONG,)), SHORT, "target_mix", set()),
    ("set_third_join_cuts", {}, SetState(previous=(LONG, SHORT)), QUICK, "target_mix", set()),
    ("set_shape_just_played_waits", {}, SetState(previous=(QUICK, FILT, SHORT, DROP, LONG)), SHORT, "same_as_last_join", set()),
    ("set_cap_stops_a_family_the_target_still_wants", {}, SetState(previous=(LONG, LONG, LONG), total_joins=5, want={LONG: 9.0, SHORT: 0.3}), SHORT, "family_cap", set()),
    ("set_cap_on_everything_open_leaves_the_old_cut", dict(same_meter=False, **NO_LINE), SetState(previous=(FILT, FILT, FILT), total_joins=5), "tempo_cut", "last_resort_echo_cut", set()),
    ("set_quick_mix_on_request_leans_short", {}, SetState(want={LONG: 0.364, SHORT: 0.468, QUICK: 0.169}), SHORT, "target_mix", set()),
    ("set_a_bridge_counts_for_no_family", {}, SetState(previous=("bridge",)), LONG, "target_mix", set()),
]


@pytest.mark.parametrize("name, kw, state, technique, rule, constraints", SCENARIOS, ids=[s[0] for s in SCENARIOS])
def test_scenario(name, kw, state, technique, rule, constraints):
    d = decide(facts(**kw), state or SetState())
    assert d.technique == technique, d.reason
    assert d.rule == rule, d.reason
    assert constraints <= set(d.constraints)
    assert rule in d.fired


def test_at_least_40_scenarios_and_every_technique_is_reached():
    assert len(SCENARIOS) >= 40
    assert {s[3] for s in SCENARIOS} == set(TECHNIQUES) | {"tempo_cut", "bridge"}


# ---------------------------------------------------------------------- what a decision carries
def test_decision_names_each_refused_technique_with_its_rule():
    d = decide(facts(hook_at_entry=True, **MID_WORD))
    assert isinstance(d, Decision)
    assert d.refused["quick_cut"] == "owner_no_cut_mid_word"
    assert d.refused["drop_swap"] == "owner_no_cut_mid_word"       # the owner's rule is named before the study's
    assert d.refused["big_gap"] == "owner_no_cut_mid_word"
    assert "filter_fade" not in d.refused


@pytest.mark.parametrize("technique", TECHNIQUES)
def test_a_word_still_sounding_at_the_pickup_is_chopped_by_every_technique_so_none_plays(technique):
    """The mixer fades the outgoing voice out for the incoming pickup in any move that lands the line on the handover, so the
    rule cannot be a list of cutting techniques: the singing at the bar line with a pickup rules out all of them."""
    d = decide(facts(pickup_s=0.795, hook_at_entry=True, hook_trusted=True, **MID_WORD), SetState(total_joins=9))
    assert d.refused[technique] in {"owner_no_cut_mid_word", "owner_no_two_voices"}
    assert d.technique == "tempo_cut" and d.rule == "last_resort_echo_cut"
    assert "ruled out" in d.reason


def test_31_to_34_saved_facts_no_longer_choose_the_short_blend_that_cut_its_word():
    """The facts of 31 -> 34 as saved in integrated2_new10: 31 still singing at its last bar line, 34 with a 0.795 s pickup. The
    render chose the short blend, and the critic found ``outgoing_word_cut_for_pickup`` at 180.2 s."""
    saved = dict(gap_pct=5.26, gap_bpm=5.0, exit_line_clean=False, b_has_line=True, pickup_s=0.795, entry_db=-8.75, entry_peak_db=-0.47,
                 hook_at_entry=True, hook_trusted=False, a_has_kick=True, hold="vocal", stems_drop_db=10.2, a_bars=24, b_bars=29,
                 clash=29.8, clash_shift=(1, 20.8), clash_trusted=False, exit_on_chorus=True, bed_coupling=0.042, b_kick_db=-3.0, hold_gap_db=10.5)
    state = SetState(previous=("big_gap",), total_joins=9)
    assert decide(facts(**{**saved, "pickup_s": 0.0}), state).technique == SHORT            # as chosen, had it no pickup to gate for
    d = decide(facts(**saved), state)
    assert d.technique == "tempo_cut" and d.refused[SHORT] == "owner_no_two_voices"


def test_the_reason_is_one_plain_sentence_and_names_the_tempo_gap():
    d = decide(facts(**BIG))
    assert d.reason.startswith("Big gap")
    assert "tempo gap" in d.reason and d.reason.count(".") == 1 and d.reason.endswith(".")


def test_a_song_not_ending_on_its_chorus_cannot_be_fixed_by_a_technique():
    d = decide(facts(exit_on_chorus=False))
    assert d.technique == LONG and "exit_must_move_to_chorus" in d.constraints
    assert "owner_last_bar_is_chorus" in d.fired and "chorus" in d.reason
    assert "exit_must_move_to_chorus" not in decide(facts(exit_on_chorus=True)).constraints
    assert "exit_must_move_to_chorus" not in decide(facts()).constraints        # not known: says nothing


def test_key_never_blocks_alone():
    d = decide(facts(clash=99.0, clash_trusted=True))
    assert d.technique == LONG and not BLENDS & set(d.refused) and "bed_harmony_out" in d.constraints


def test_a_semitone_only_when_the_harmony_is_trusted_and_the_shift_earns_it():
    trusted = dict(clash=60.0, clash_trusted=True)
    d = decide(facts(clash_shift=(1, 20.0), **trusted))
    assert d.technique == LONG and d.semitones == 1 and "try_another_pairing" not in d.fired
    assert decide(facts(clash=60.0, clash_shift=(1, 20.0))).semitones == 0                       # not trusted
    assert decide(facts(clash_shift=(1, 55.0), **trusted)).semitones == 0                        # helps too little
    assert decide(facts(clash=30.0, clash_trusted=True, clash_shift=(1, 5.0))).semitones == 0    # no rub to fix
    assert decide(facts(clash_shift=(2, 5.0), **trusted)).semitones == 0                         # never over one semitone
    assert decide(facts(clash_shift=(1, 20.0), hold="vocal", word_link="same_word", **trusted)).technique == QUICK
    assert decide(facts(clash_shift=(1, 20.0), word_link="same_word", **trusted)).semitones == 0  # nothing overlaps, nothing to shift


def test_effects_end_on_the_one_on_every_technique():
    for kw, state in [({}, None), (BIG, None), (dict(word_link="same_word"), None), (BIG, SetState(use_bridges=True)), (dict(bed_coupling=0.4, **NO_LINE), None)]:
        assert "effects_end_on_the_one" in decide(facts(**kw), state or SetState()).constraints


def test_only_the_8_bar_blend_takes_the_owner_s_bass_cross():
    assert "bass_crosses_by_bar_7" in decide(facts()).constraints
    d = decide(facts(hold=None))
    assert d.technique == SHORT and "bass_crosses_by_bar_7" not in d.constraints and "bass_on_the_handover" in d.constraints


def test_a_shape_scoped_constraint_does_not_fire_on_other_techniques():
    d = decide(facts(word_link="same_word"))
    assert d.technique == QUICK and "hold_tempo_flat" not in d.constraints and "hold_tempo_flat" not in d.fired


def test_low_confidence_never_changes_a_decision_through_the_reading_it_doubts():
    """An untrusted clash reads as no clash at all, whatever its number."""
    for clash in (0.0, 40.0, 99.0):
        d = decide(facts(clash=clash, clash_shift=(1, 0.0)))
        assert (d.technique, d.semitones) == (LONG, 0) and "bed_harmony_out" not in d.constraints


# ---------------------------------------------------------------------- the owner's rules hold on every combination
GRID = dict(
    gap_pct=(1.0, 4.0, 6.0, 12.0), gap_bpm=(1.0, 12.0), same_meter=(True, False), exit_line_clean=(True, False), b_has_line=(True, False),
    pickup_s=(0.0, 0.3), hook_at_entry=(True, False), hold=("vocal", None), stems_drop_db=(None, 20.0), clash=(None, 80.0),
    clash_trusted=(True, False), tempo_trusted=(True, False), bed_coupling=(None, 0.5), word_link=(None, "same_word"),
)
STATES = (SetState(), SetState(previous=(LONG, LONG), total_joins=4), SetState(previous=(QUICK, FILT), total_joins=3), SetState(want={QUICK: 9.0, FILT: 9.0}))


def _grid():
    keys = list(GRID)
    for values in itertools.islice(itertools.product(*GRID.values()), 0, None, 31):
        for s in STATES:
            yield dict(zip(keys, values, strict=True)), s


def test_owner_rules_hold_everywhere_and_every_decision_names_a_rule():
    ids = {r.id for r in RULEBOOK}
    n = 0
    for kw, s in _grid():
        f = facts(**kw)
        d = decide(f, s)
        n += 1
        assert d.rule in ids and set(d.fired) <= ids and d.reason
        assert set(d.refused.values()) <= ids and d.technique not in d.refused
        assert "effects_end_on_the_one" in d.constraints
        if not f.exit_line_clean:
            assert d.technique not in {QUICK, DROP}
        if f.gap_bpm > 10.05:
            assert d.technique not in BLENDS
        if f.hold != "vocal":
            assert d.technique != LONG
        if f.bed_coupling:
            assert d.technique not in BLENDS
        if f.b_has_line and not f.exit_line_clean and f.pickup_s:      # every move would chop the word: the old cut, with its intro, plays
            assert d.technique == "tempo_cut" and set(d.refused) == set(TECHNIQUES)
        if not f.tempo_trusted:
            assert d.technique not in BLENDS and "big_gap_over_8pct" not in d.fired
        if not f.clash_trusted:
            assert "try_another_pairing" not in d.fired and "bed_harmony_out" not in d.constraints
        if not f.hook_trusted:
            assert d.technique != DROP
        assert d.technique != "bridge"
    assert n > 1000


def test_deterministic():
    state = SetState(previous=(LONG, SHORT, QUICK), total_joins=9)
    f = facts(gap_pct=4.0, gap_bpm=4.0, word_link="rhyme", clash=45.0, clash_trusted=True)
    assert len({repr(decide(f, state)) for _ in range(20)}) == 1


def test_a_whole_set_stays_under_the_cap_on_its_own_decisions():
    previous: tuple[str, ...] = ()
    n = 20
    for _ in range(n):
        previous += (decide(facts(hook_at_entry=True, hook_trusted=True), SetState(previous=previous, total_joins=n)).technique,)
    counts = {t: previous.count(t) for t in set(previous)}
    assert max(counts.values()) <= 12 and len(counts) >= 3
    assert sum(previous.count(t) for t in (QUICK, FILT, DROP, "big_gap", "tempo_cut")) <= 12


# ---------------------------------------------------------------------- the book itself
def test_every_rule_is_complete_and_sourced():
    ids = [r.id for r in RULEBOOK]
    assert len(ids) == len(set(ids))
    for r in RULEBOOK:
        assert r.strength in STRENGTHS, r.id
        assert r.because[0].isupper() and r.because.endswith(".") and r.because.count(".") == 1, r.id
        assert re.search(r"DJAI-\d+|Study (rule )?\d|Knowledge \d|Plan (step )?\d", r.source), r.id
        if r.strength == OWNER:
            assert "DJAI-" in r.source, r.id


def test_owner_rules_only_refuse_or_require_so_no_weight_can_outvote_them():
    assert not [r.id for r in RULEBOOK if r.strength == OWNER and isinstance(r.then, Prefer)]
    assert all(not isinstance(r.then, Refuse) or r.then.techniques for r in RULEBOOK)


def test_first_guesses_say_so():
    """Every threshold the scale has no listener for carries its doubt."""
    for rid in ("big_gap_stems_bleed", "cut_drops_the_floor", "try_another_pairing", "bed_out_on_a_clash", "semitone_shift_earned"):
        assert next(r for r in RULEBOOK if r.id == rid).strength == "provisional", rid


def test_nothing_the_study_excludes_is_used():
    """Study section 9, do not use: vocal-on-vocal readings, filter share as evidence, loop, brake or bass-swap frequencies."""
    ref = json.loads((Path(__file__).parents[1] / "src/djai/lean/ears/reference_transitions.json").read_text(encoding="utf-8"))
    tech = ref["groups"]["club_long_play"]["techniques"]
    for k in ("long_blend", "short_blend", "quick_cut", "drop_swap"):
        assert LONG_PLAY[k] == tech[k]["share"]
    assert LONG_PLAY["filter_fade"] != tech["filter_fade"]["share"]
    assert not {"loop_and_exit", "bass_swap", "brake", "vocal_overlap"} & set(LONG_PLAY)
    names = " ".join(f.name for f in fields(JoinFacts)) + " ".join(r.id for r in RULEBOOK)
    assert not re.search(r"vocal_overlap|bass_swap|brake|loop", names)


def test_decide_reads_no_files_and_no_audio():
    src = (Path(__file__).parents[1] / "src/djai/lean/reason/rules.py").read_text(encoding="utf-8")
    assert not re.search(r"^\s*(import|from)\s+(numpy|scipy|librosa|pathlib|json|os)\b|open\(|\.read_text", src, re.M)


def test_the_whole_book_is_fast():
    t = time.perf_counter()
    for _ in range(500):
        decide(facts(**BIG), SetState(previous=(LONG, SHORT), total_joins=9))
    assert time.perf_counter() - t < 2.0
