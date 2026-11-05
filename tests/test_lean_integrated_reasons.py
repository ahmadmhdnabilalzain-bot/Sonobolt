"""The facts flowing from the reasoning layer into a decision, and the decision into a report. No audio: logic only, nothing about how
a join sounds."""
from __future__ import annotations

import json
from dataclasses import replace

import numpy as np
import pytest

from djai.lean import chooser as C
from djai.lean.music import chords as ch
from djai.lean.music.clash import CHORD_SCALE, CHORD_WORST, N_FFT, Passage, _chord_vector, _excess, clash
from djai.lean.reason import explain, predict as P
from djai.lean.reason.rules import BY_ID, SCRATCH_STYLE, JoinFacts, Refuse, SetState, decide, scratch_rule
from djai.lean.reason.song import HOOK, Fact, Hook, StemHealth
from djai.lean.reason.words import Link, link_at

Q = len(ch.QUALITIES)
C_MAJ, G_MAJ, GB_MAJ, A_MIN = 0, 7 * Q, 6 * Q, 9 * Q + 1


def facts(**kw) -> JoinFacts:
    base = dict(a="a", b="b", gap_pct=2.0, gap_bpm=2.0, relation="direct", same_meter=True, exit_line_clean=True, b_has_line=True,
                pickup_s=0.0, entry_db=0.0, entry_peak_db=-1.0, hook_at_entry=False, a_has_kick=True, hold="vocal", stems_drop_db=20.0,
                a_bars=40, b_bars=40)
    return JoinFacts(**{**base, **kw})


def _passage(state: int, beats: int = 16) -> Passage:
    pcs = np.zeros(12)
    pcs[list(ch.chord_pcs(state))] = 1.0 / len(ch.chord_pcs(state))
    return Passage(np.full(beats, state), np.repeat(pcs[:, None], beats, axis=1), np.zeros((N_FFT // 2 + 1, beats)), np.zeros(beats), np.arange(beats) // 4)


# --------------------------------------------------------------------------- finding 1: the clash scale
def test_chord_worst_is_the_worst_two_chords_can_do():
    states = range(ch.NO_CHORD)
    assert max(_excess(_chord_vector(a, 0), _chord_vector(b, 0)) for a in states for b in states) == pytest.approx(CHORD_WORST, abs=0.001)


def test_the_critics_clash_saturates_and_rub_does_not():
    """The cause: a fifth and a tritone both read full on ``clash``, so every pair of songs has a floor of 40."""
    fifth, tritone, relative = [clash(_passage(C_MAJ), _passage(s)) for s in (G_MAJ, GB_MAJ, A_MIN)]
    assert _excess(_chord_vector(C_MAJ, 0), _chord_vector(G_MAJ, 0)) > CHORD_SCALE and fifth["chord"] == tritone["chord"] == 1.0
    assert relative["rub"] < fifth["rub"] < tritone["rub"]
    assert tritone["rub"] - fifth["rub"] > 15


def test_a_chorus_on_itself_reads_zero_on_both():
    same = clash(_passage(C_MAJ), _passage(C_MAJ))
    assert same["clash"] == same["rub"] == 0.0


def test_a_clash_that_is_not_trusted_cannot_move_a_decision():
    rubbing = dict(clash=95.0, clash_shift=(1, 30.0))
    assert decide(facts(**rubbing, clash_trusted=False)).semitones == 0
    assert "try_another_pairing" not in decide(facts(**rubbing, clash_trusted=False)).constraints
    assert decide(facts(**rubbing, clash_trusted=True)).semitones == 1


# --------------------------------------------------------------------------- hook, from the Song
@pytest.mark.parametrize("hook, start, bars, agrees", [
    (Hook(20, 28, 80.0, ()), 20, 8, True),
    (Hook(60, 68, 80.0, ((20, 28),)), 20, 8, True),      # the same melody at the chorus this edit opens on
    (Hook(60, 68, 80.0, ()), 20, 8, False),
])
def test_hook_trusted_when_the_hook_and_the_chorus_agree(hook, start, bars, agrees):
    song = type("S", (), {"hook": Fact(hook, HOOK, "t")})
    assert C._hook_agrees(song, start, bars) is agrees


def test_a_missing_or_unvalidated_hook_is_not_trusted():
    assert not C._hook_agrees(type("S", (), {"hook": Fact(None, None, "none saved")}), 20, 8)
    assert not C._hook_agrees(type("S", (), {"hook": Fact(Hook(20, 28, 80.0, ()), None, "no validation")}), 20, 8)


def test_drop_swap_is_reachable_only_on_a_trusted_hook():
    hook = dict(hook_at_entry=True, entry_peak_db=-1.0, exit_line_clean=True)
    want = SetState(want={"drop_swap": 0.6})
    assert decide(facts(**hook, hook_trusted=True), want).technique == "drop_swap"
    d = decide(facts(**hook, hook_trusted=False), want)
    assert d.technique != "drop_swap" and d.refused["drop_swap"] == "hook_not_trusted"


# --------------------------------------------------------------------------- stems.check
@pytest.mark.parametrize("value, doubted", [
    (StemHealth(False, 0.9, ("sum_residual",), "revise"), False),      # a warn-level finding, as on all 10 songs of new10
    (StemHealth(False, 0.9, ("sum_residual",), "reject"), True),
    (None, False),                                                     # absent stays explicit and says nothing
])
def test_stems_are_doubted_only_on_stemchecks_own_reject(value, doubted):
    assert C._doubted(Fact(value, None, "t")) is doubted


def test_a_big_tempo_gap_with_a_landing_line_plays_the_big_gap_not_the_old_cut():
    f = facts(gap_pct=15.6, gap_bpm=20.0, hold="melody", pickup_s=0.27)
    assert decide(f, SetState(total_joins=9)).technique == "big_gap"
    assert decide(replace(f, b_line_trusted=False, exit_line_trusted=False), SetState(total_joins=9)).technique == "tempo_cut"


# --------------------------------------------------------------------------- word links
def _link(kind="same_word", a_bar=99, b_bar=8, trusted=True):
    return Link(kind, 0, 0, a_bar, b_bar, 10.0, 10.1, 0.1, trusted, "why", "id")


def test_only_a_trusted_link_where_the_join_hands_over_counts():
    assert link_at([_link()], 100, 8).kind == "same_word"
    assert link_at([_link(a_bar=50)], 100, 8) is None         # A sings it somewhere else
    assert link_at([_link(b_bar=40)], 100, 8) is None
    assert link_at([_link(trusted=False)], 100, 8) is None    # Whisper only or a rhyme: it can't move a decision


def test_a_word_link_reaches_the_rules():
    assert "word_link_same_word" in decide(facts(word_link="same_word")).fired


# --------------------------------------------------------------------------- the dry run before audio
def test_a_rejected_plan_falls_to_the_rules_next_choice_with_the_reason():
    f = facts()
    first = decide(f, SetState(total_joins=9))
    second = decide(f, SetState(total_joins=9, rejected=(first.technique,)))
    assert second.technique != first.technique and second.refused[first.technique] == "owner_dry_run_rejected"
    assert isinstance(BY_ID["owner_dry_run_rejected"].then, Refuse)


def _prediction(**kw):
    base = dict(a="a", b="b", technique="long_blend", rows=[], double_bass_bars=0, stacked_voice_bars=0, words_overlap=False, chord_clash=50.0,
                stacked_clash=None, raw_step_lu=1.0, level_step_lu=1.0, empty_bars=0, effects_end_on_one=True, effects_past_one_beats=0.0, word_cut=False)
    return P.Prediction(**{**base, **kw})


def test_summary_holds_no_bars_and_no_words():
    s = P.summary(_prediction(notes=["a note"]))
    assert "rows" not in s and s["notes"] == ["a note"] and set(P.MEASURES) <= set(s)


# --------------------------------------------------------------------------- finding 2: a cut word reads the vocal stem
def _sung(tail_db: float):
    """Two bars, 4 beats each, singing at 0 dB, the last beat at ``tail_db``."""
    v = np.array([0.0] * 7 + [tail_db])
    bars = np.array([0.0, 2.0, 4.0, 6.0])
    return P.Song("a", bars, np.ones(3), np.zeros(3), P.Fact({}, 0.9, ""), P.Fact([], 0.9, ""), P.Fact(None, 0.71, ""), 0.0, v, np.array([0, 4, 8]))


def _word_plan(pickup=0.0):
    shape = C.quick_cut(facts())
    return P.JoinPlan(shape, (0, 1), (0,), pickup_s=pickup)


def test_word_cut_hears_a_held_note_asr_would_miss_and_a_silent_bar_line():
    notes = []
    assert P._word_cut(_word_plan(), _sung(-3.0), 0.0, notes) is True      # no ASR word is even saved here: the stem says it sings
    assert P._word_cut(_word_plan(), _sung(-40.0), 0.0, notes) is False
    assert not notes


def test_word_cut_reads_where_a_pickup_gates_the_voice():
    song = _sung(-40.0)
    assert P._word_cut(_word_plan(), song, 0.5, []) is True        # the gate falls a beat early, on a sung beat


def test_word_cut_without_a_stem_reading_is_unknown_and_rejects_nothing():
    song = replace(_sung(0.0), vocal_beats=None)
    notes = []
    assert P._word_cut(_word_plan(), song, 0.0, notes) == P.UNKNOWN and notes


# --------------------------------------------------------------------------- scratch: off, and it says what it would do
def test_scratch_is_off_unless_the_set_is_battle_and_reports_what_it_would_choose():
    proposal = {"use": True, "technique": "chirp", "beats": 4}
    off = scratch_rule("long_play", proposal)
    assert off["use"] is False and off["would_choose"] == proposal
    assert scratch_rule(SCRATCH_STYLE, proposal) == proposal
    assert "no_scratch" in decide(facts()).constraints


# --------------------------------------------------------------------------- reasons
SECRET = "lyricwordneverwritten"


def _report():
    row = {"from": "31", "to": "34", "chosen": "short_blend", "rule": "target_mix", "reason": "Short blend because this shape is furthest under.",
           "rejected_by_dry_run": {"long_blend": ["bass doubled for 6 bars, over 4"]}, "unknown": ["34 clean_vocals: no stem check saved"], "clash_why": "clash 30 not trusted"}
    return {"manifest": {"transition_chooser": {"joins": [row]}}, "handovers": [{"from": "31", "to": "34"}]}


def test_every_pairing_and_join_writes_a_reason_in_manifest_and_markdown(tmp_path):
    (tmp_path / "mix_report.json").write_text(json.dumps(_report()), encoding="utf-8")
    plan = {"order": ["31", "34"], "plan": {"reasons": {"opening": {"id": "31", "role": "opening", "cost": 0.0}, "unavoidable": ["a note"],
                                                       "pairs": [{"from": "31", "to": "34", "sentence": "31 into 34: the tempo holds."}]}}}
    (tmp_path / "set_plan.json").write_text(json.dumps(plan), encoding="utf-8")
    comparison = {"joins": [{"join": "31 -> 34", "technique": "short_blend", "dry_run_says": [],
                             "differences": [{"measure": "chord_clash", "predicted": 50.0, "measured": 70.0, "suspect": "fact", "why": "saved chroma"}]}]}
    scratch = [{"from": "31", "to": "34", "use": False, "because": "off", "would_choose": {"use": True, "technique": "chirp", "beats": 4, "sample_from": "incoming"}}]
    explain.write_reasons(tmp_path, comparison=comparison, scratch=scratch)
    md = (tmp_path / "reasons.md").read_text(encoding="utf-8")
    for part in ("31 into 34: the tempo holds.", "Short blend because", "ruled out long blend", "bass doubled", "Not known: 34 clean_vocals",
                 "chord_clash: predicted 50.0, measured 70.0", "chirp", "Nobody has listened"):
        assert part in md, part
    saved = json.loads((tmp_path / "mix_report.json").read_text(encoding="utf-8"))["manifest"]
    assert saved["reasons"]["pairings"][0]["reason"] == "31 into 34: the tempo holds."
    assert saved["reasons"]["joins"][0]["reason"].startswith("Short blend")
    assert saved["prediction_vs_render"] == comparison and SECRET not in md


def test_no_chooser_and_no_plan_still_leave_a_report(tmp_path):
    (tmp_path / "mix_report.json").write_text("{}", encoding="utf-8")
    explain.write_reasons(tmp_path)
    assert "Nobody has listened" in (tmp_path / "reasons.md").read_text(encoding="utf-8")


def test_a_failed_comparison_says_so(tmp_path):
    out = explain.compare_render(tmp_path, tmp_path)
    assert "failed" in out
