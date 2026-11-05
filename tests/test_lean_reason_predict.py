"""Predict before audio: scenarios only. Facts go in, bars, derived measures and rejected rules come out.

These establish the logic, nothing about how a join sounds. The real test is ``python -m djai.lean.reason.predict``
against a saved render, recorded in docs/PROGRESS.md.
"""
from __future__ import annotations

import json
from dataclasses import replace

import numpy as np
import pytest

from djai.lean.mix.deck import Shape
from djai.lean.reason import predict as P

BARS = 64
BAR_S = 2.0
LONG = Shape(technique="long_blend", family="long_blend", overlap=8, echo=False, effect=True, fade_beats=1.0, low_out_bars=2, bass_late=True)
PLAIN_CUT = Shape(technique="quick_cut", family="quick_cut", overlap=0, intro_bars=0, sweep_bars=0, echo=False, effect=False, fade_beats=0.125)
BIG_GAP = Shape(technique="big_gap", family="big_gap", overlap=0, intro_bars=0, sweep_bars=0, echo=False, effect=False, fade_beats=0.25,
                low_out_bars=2, stems_out_bars=(4, 2), hold="vocal")
BED = {"drums": 0.0, "bass": 0.0, "melody": 0.0}


def chroma(root: int = 0, intervals: tuple[int, ...] = (0, 4, 7), bars: int = BARS) -> np.ndarray:
    c = np.full((bars, 12, 4), 0.02)
    for i in intervals:
        c[:, (root + i) % 12, :] = 1.0
    return c


def song(name="s", mix=-14.0, bass=-20.0, drums=-20.0, melody=-20.0, vocal=-20.0, words=(), grid=1.0, word_trust=0.9, stems=1.0,
         chords=None, chord_trust=P.CHORD_ROOT) -> P.Song:
    level = {"bass": bass, "drums": drums, "melody": melody, "vocal": vocal}
    parts = {k: np.array(v, float) if np.ndim(v) else np.full(BARS, float(v)) for k, v in level.items()}
    plain = 10 * np.log10(sum(10 ** (v / 10) for v in parts.values()))
    mix_db = plain + (mix - float(np.median(plain)))
    return P.Song(name, np.arange(BARS + 1) * BAR_S, np.full(BARS, float(grid)), mix_db, P.Fact(parts, stems, "scenario"),
                  P.Fact(list(words), word_trust, "scenario"), P.Fact(chroma() if chords is None else chords, chord_trust, "scenario"))


def plan(shape=LONG, under=8, bed=BED, **kw) -> P.JoinPlan:
    return P.JoinPlan(shape, a_bars=tuple(range(16, 40)), b_bars=tuple(range(20, 40)), b_under=tuple(range(4, 4 + under)), bed=bed, **kw)


def cut(shape=PLAIN_CUT, **kw) -> P.JoinPlan:
    return plan(shape, under=shape.intro_bars if shape.intro_bars else 0, **kw)


def row(p: P.Prediction, bar: int) -> P.Row:
    return next(r for r in p.rows if r.bar == bar)


# --------------------------------------------------------------------------- bar by bar
def test_long_blend_hands_the_bass_over_and_keeps_one_voice():
    p = P.predict(plan(), song("a"), song("b"))
    assert row(p, -8).a["bass"] == "on" and row(p, -8).b["bass"] == "off"
    assert row(p, -1).a["bass"] == "off" and row(p, -1).b["bass"] == "off"
    assert row(p, 0).a["bass"] == "off" and row(p, 0).b["bass"] == "on"
    assert row(p, -4).a["vocal"] == "on" and row(p, -4).b["vocal"] == "off" and row(p, 0).b["vocal"] == "on"
    assert row(p, -4).b["drums"] == "on" and row(p, -4).b["melody"] == "on"
    assert (p.double_bass_bars, p.stacked_voice_bars, p.words_overlap) == (0, 0, False)
    assert P.reject(p) == []


def test_a_bed_without_melody_plays_none():
    p = P.predict(plan(bed={"drums": 0.0, "bass": 0.0}), song("a"), song("b"))
    assert row(p, -4).b["melody"] == "off" and row(p, -4).b["drums"] == "on"


def test_big_gap_drops_drums_and_bass_and_holds_the_voice_then_lands_on_the_line():
    p = P.predict(cut(BIG_GAP), song("a"), song("b"))
    assert row(p, -5).a["drums"] == "on" and row(p, -2).a["drums"] == "off" and row(p, -2).a["bass"] == "off"
    assert row(p, -2).a["vocal"] == "on"
    assert row(p, -1).b["drums"] == "off" and row(p, 0).b["vocal"] == "on" and row(p, 0).a["vocal"] == "off"
    assert p.chord_clash is None and p.stacked_clash is not None


def test_a_cut_with_an_intro_runs_the_bed_first_then_the_line():
    s = Shape(technique="filter_fade", family="filter_fade", overlap=0, intro_bars=4, sweep_bars=2, echo=False, effect=False, fade_beats=1.0)
    p = P.predict(cut(s), song("a"), song("b"))
    assert row(p, 0).b["vocal"] == "off" and row(p, 0).b["drums"] == "on"
    assert row(p, 3).b["vocal"] == "off" and row(p, 4).b["vocal"] == "on"
    assert row(p, -1).a["bass"] == "off"       # the sweep takes the low end first


# --------------------------------------------------------------------------- DJAI-004
def test_two_singers_over_an_overlap_are_rejected_naming_djai_004():
    wa = [(70.0, 79.0, "a", 0.9)]             # handover at 80 s
    wb = [(32.0, 39.0, "b", 0.9)]             # its line at 40 s: it plays its own bars 12-19 under the overlap
    plain = P.JoinPlan(LONG, tuple(range(16, 40)), tuple(range(20, 40)), tuple(range(12, 20)), None)
    p = P.predict(plain, song("a", words=wa), song("b", words=wb))
    assert p.words_overlap is True and p.stacked_voice_bars >= 2
    assert any("DJAI-004" in r for r in P.reject(p))


def test_an_incoming_song_with_no_singing_under_the_overlap_is_not_rejected():
    plain = P.JoinPlan(LONG, tuple(range(16, 40)), tuple(range(20, 40)), tuple(range(12, 20)), None)
    silent = np.full(BARS, -90.0)
    silent[20:] = -20.0
    p = P.predict(plain, song("a"), song("b", vocal=silent))
    assert p.stacked_voice_bars == 0 and not any("DJAI-004" in r for r in P.reject(p))


def test_a_gated_pickup_shares_a_bar_without_words_on_words_so_it_passes():
    p = P.predict(plan(pickup_s=0.8), song("a", words=[(70.0, 78.0, "a", 0.9)]), song("b", words=[(39.3, 41.0, "b", 0.9)]))
    assert p.stacked_voice_bars == 1 and p.words_overlap is False
    assert not any("DJAI-004" in r for r in P.reject(p))


# --------------------------------------------------------------------------- DJAI-058
def test_a_tail_past_the_one_is_rejected_naming_djai_058():
    p = replace(P.predict(cut(BIG_GAP), song("a"), song("b")), effects_end_on_one=False, effects_past_one_beats=1.5)
    assert any("DJAI-058" in r for r in P.reject(p))


def test_no_shape_can_ring_past_the_one():
    p = P.predict(cut(BIG_GAP), song("a"), song("b"))
    assert p.effects_end_on_one is True and not any("DJAI-058" in r for r in P.reject(p))


def test_effects_that_end_on_the_one_pass():
    p = P.predict(plan(), song("a"), song("b"))
    assert p.effects_end_on_one is True and not any("DJAI-058" in r for r in P.reject(p))


# --------------------------------------------------------------------------- double bass
@pytest.mark.parametrize("both_on, rejected", [(4, False), (5, True)])
def test_bass_doubled_beyond_four_bars_is_rejected(both_on, rejected):
    on, off = dict.fromkeys(P.PARTS, "on"), dict.fromkeys(P.PARTS, "off")
    rows = [P.Row(-9 + i, on, on if i < both_on else off) for i in range(8)]
    p = P.Prediction("a", "b", "x", rows, both_on, 0, False, None, None, 0.0, 0.0, 0, True, 0.0, False)
    assert any("bass doubled" in r for r in P.reject(p)) is rejected


def test_a_bed_that_plays_its_bass_flat_out_under_the_chorus_is_caught_from_the_numbers():
    hot = np.full(BARS, -30.0)
    hot[4:10] = -6.0                           # 24 dB over the song's usual bass: even the knob at -12 leaves it on
    s = Shape(technique="fixed", family="long_blend", overlap=8, low_out_bars=0)
    p = P.predict(plan(s), song("a", bass=-12.0), song("b", bass=hot))
    assert p.double_bass_bars > 4 and any("bass doubled" in r for r in P.reject(p))


# --------------------------------------------------------------------------- level step
def test_a_step_the_ride_can_absorb_passes_and_says_what_it_read():
    p = P.predict(cut(), song("a", mix=-14.0), song("b", mix=-9.0))
    assert p.raw_step_lu == pytest.approx(5.0, abs=0.01)
    assert abs(p.level_step_lu) < P.STEP_P90_LU and P.reject(p) == []


def test_a_step_past_the_ride_is_rejected_at_the_studys_p90():
    p = P.predict(cut(), song("a", mix=-20.0), song("b", mix=-5.0))
    assert abs(p.level_step_lu) > P.STEP_P90_LU
    assert any("4.8" in r for r in P.reject(p))


def test_a_stated_rule_accepts_that_step():
    p = P.predict(cut(step_rule="peak hand-off: the drop lands 6 LU up, owner's note"), song("a", mix=-20.0), song("b", mix=-5.0))
    assert abs(p.level_step_lu) > P.STEP_P90_LU and P.reject(p) == []


def test_trim_counts_in_the_step():
    assert P.predict(cut(a_trim_db=-3.0), song("a"), song("b")).raw_step_lu == pytest.approx(3.0, abs=0.01)


# --------------------------------------------------------------------------- empty bars and clash
def test_bars_with_nothing_left_in_them_are_counted_and_do_not_reject():
    quiet = np.full(BARS, -20.0)
    quiet[38:40] = -70.0
    a = song("a", bass=quiet, drums=quiet, melody=quiet, vocal=quiet)
    p = P.predict(cut(), a, song("b"))
    assert p.empty_bars == 2 and P.reject(p) == []
    assert P.predict(cut(), song("a"), song("b")).empty_bars == 0


def test_chords_a_tritone_apart_clash_more_than_the_same_chords():
    same = P.predict(plan(), song("a"), song("b"))
    far = P.predict(plan(), song("a"), song("b", chords=chroma(root=6)))
    assert far.chord_clash > same.chord_clash + 20


def test_a_semitone_on_the_incoming_deck_counts_in_the_clash():
    far = P.predict(plan(), song("a"), song("b", chords=chroma(root=11)))
    shifted = P.predict(plan(replace(LONG, semitones=1)), song("a"), song("b", chords=chroma(root=11)))
    assert shifted.chord_clash < far.chord_clash


# --------------------------------------------------------------------------- a word cut
def sung(name="a", last_beats=(0.0, 0.0, 0.0, 0.0)) -> P.Song:
    """Vocal stem per beat, 4 beats a bar: sung throughout at 0 dB, the exit's bar (39) as given."""
    beats = np.zeros(BARS * 4)
    beats[39 * 4:40 * 4] = last_beats
    return replace(song(name), vocal_beats=beats, beat_of_bar=np.arange(BARS) * 4)


@pytest.mark.parametrize("last, expected", [((0.0, 0.0, 0.0, -3.0), True), ((0.0, 0.0, 0.0, -40.0), False)])
def test_a_voice_still_sounding_at_the_bar_line_is_cut(last, expected):
    assert P.predict(plan(), sung(last_beats=last), song("b")).word_cut is expected


def test_a_pickup_moves_the_cut_to_its_gate():
    last = (0.0, 0.0, 0.0, -40.0)
    assert P.predict(plan(), sung(last_beats=last), song("b")).word_cut is False
    assert P.predict(plan(pickup_s=0.8), sung(last_beats=last), song("b")).word_cut is True


def test_no_saved_vocal_levels_leave_the_cut_unknown():
    assert P.predict(plan(), song("a"), song("b")).word_cut == P.UNKNOWN


# --------------------------------------------------------------------------- low trust is unknown, never confident
def test_a_low_trust_grid_gives_unknown_and_rejects_nothing():
    p = P.predict(cut(Shape(technique="c", family="c", overlap=0, intro_bars=0, sweep_bars=0, echo=False, effect=False)),
                  song("a", grid=0.2), song("b", mix=20.0))
    assert p.level_step_lu == P.UNKNOWN and p.raw_step_lu == P.UNKNOWN and p.word_cut == P.UNKNOWN
    assert row(p, -1).a["bass"] == P.UNKNOWN and p.empty_bars == P.UNKNOWN
    assert P.reject(p) == []


def test_low_trust_stems_make_the_overlap_unknown_where_the_other_deck_plays():
    p = P.predict(plan(), song("a", stems=0.2), song("b"))
    assert row(p, -4).a["vocal"] == P.UNKNOWN
    assert p.double_bass_bars == P.UNKNOWN or row(p, -4).b["bass"] == "off"
    assert p.stacked_voice_bars == 0          # the bed has no voice, whatever the other side's stems say


def test_low_word_trust_gives_unknown_words():
    p = P.predict(plan(pickup_s=0.8), song("a", words=[(70.0, 80.0, "w", 0.2)], word_trust=0.2), song("b"))
    assert p.word_cut == P.UNKNOWN and p.words_overlap == P.UNKNOWN
    assert P.reject(p) == []


def test_low_chord_trust_gives_no_clash_number():
    p = P.predict(plan(), song("a", chord_trust=0.2), song("b"))
    assert p.chord_clash == P.UNKNOWN and any("chord" in n for n in p.notes)


# --------------------------------------------------------------------------- compare
def base_prediction(**kw) -> P.Prediction:
    v = dict(a="a", b="b", technique="x", rows=[], double_bass_bars=0, stacked_voice_bars=0, words_overlap=False, chord_clash=40.0,
             stacked_clash=None, raw_step_lu=1.0, level_step_lu=1.0, empty_bars=0, effects_end_on_one=True, effects_past_one_beats=0.0, word_cut=False)
    return P.Prediction(**{**v, **kw})


def test_agreement_within_tolerance_reports_nothing():
    got = dict(double_bass_bars=1.0, stacked_voice_bars=1, words_overlap=False, chord_clash=49.0, raw_step_lu=2.2, level_step_lu=-0.4,
               empty_bars=1, effects_end_on_one=True, word_cut=False)
    assert P.compare(base_prediction(), got) == []


def test_each_difference_names_fact_or_rule():
    got = dict(double_bass_bars=3.0, word_cut=True, effects_end_on_one=False, chord_clash=70.0)
    d = {x.measure: x for x in P.compare(base_prediction(), got)}
    assert set(d) == {"double_bass_bars", "word_cut", "effects_end_on_one", "chord_clash"}
    assert d["double_bass_bars"].suspect == "rule" and d["effects_end_on_one"].suspect == "rule"
    assert d["word_cut"].suspect == "fact" and d["chord_clash"].suspect == "fact"
    assert d["word_cut"].predicted is False and d["word_cut"].measured is True


def test_a_step_is_blamed_on_the_rule_when_the_raw_reading_agrees_and_on_the_fact_when_it_doesnt():
    rule = P.compare(base_prediction(), dict(raw_step_lu=1.2, level_step_lu=5.0))
    assert [(x.measure, x.suspect) for x in rule] == [("level_step_lu", "rule")]
    fact = {x.measure: x.suspect for x in P.compare(base_prediction(), dict(raw_step_lu=5.0, level_step_lu=5.0))}
    assert fact == {"raw_step_lu": "fact", "level_step_lu": "fact"}


def test_unknown_or_unmeasured_is_no_difference():
    assert P.compare(base_prediction(chord_clash=P.UNKNOWN, word_cut=P.UNKNOWN), dict(chord_clash=90.0, word_cut=True)) == []
    assert P.compare(base_prediction(), dict(chord_clash=None)) == []


# --------------------------------------------------------------------------- reading saved results
def test_read_song_lays_chroma_out_as_beats_of_twelve_notes(tmp_path):
    n = 4
    beat_of_note = np.zeros((n, 48))
    beat_of_note[:, 12 * 2 + 7] = 1.0          # beat 2, note 7: sections.boundary_features writes 12 * q + note
    dump = {"analysis.json": {"grid": {"bars": list(range(n + 1)), "bar_confidence": [0.9] * n},
                              "stems": {"model": "m", "alignment": {"corr": 0.99, "applied": True}}},
            "structure_features.json": {"nbars": n, "chroma": beat_of_note.tolist(), "db": {k: [-20.0] * n for k in ("mix", "bass", "drums", "other", "vocals")}},
            "asr.json": {"model": "w", "language_probability": 1.0, "words": [{"start": 0.0, "end": 1.0, "word": "x", "p": 0.8}]},
            "energy.json": {"features": {"lufs": -14.0}}, "profile.json": {"section": {"first_bar": 0, "end_bar": n}}}
    for name, value in dump.items():
        (tmp_path / name).write_text(json.dumps(value), encoding="utf-8")
    s = P.read_song(tmp_path)
    assert s.chroma.value.shape == (n, 12, 4) and s.chroma.value[0, 7, 2] == 1.0 and s.chroma.value[0, 2, 1] == 0.0
    assert s.lufs_offset == pytest.approx(6.0) and s.words.confidence == pytest.approx(0.8)


def test_plan_from_a_saved_report_maps_prepared_bars_to_source_bars():
    facts = dict(a="a", b="b", gap_pct=2.0, gap_bpm=2.0, relation="direct", same_meter=True, exit_line_clean=True, b_has_line=True, pickup_s=0.0,
                 entry_db=0.0, entry_peak_db=-1.0, hook_at_entry=True, a_has_kick=True, hold="vocal", stems_drop_db=20.0, a_bars=40, b_bars=40)
    seg = lambda a, b, src: {"src_start_bar": src, "out_start_bar": a, "out_end_bar": b}
    ta = {"exit": {"prepared_bar": 40}, "trim_db": -2.0, "djedit": {"plan": {"segments": [seg(0, 8, None), seg(8, 40, 30)]}}}
    tb = {"trim_db": -3.0, "bed_policy": "drums_bass", "donor_bar": 16, "pickup_frames": 44100,
          "djedit": {"plan": {"segments": [seg(0, 8, None), seg(8, 40, 12)]}}}
    report = {"manifest": {"transition_chooser": {"joins": [{"chosen": "long_blend", "facts": facts}]}}, "tracks": [ta, tb],
              "handovers": [{"overlap_fast_bars": 8, "overlap_native_bars_out": 8, "overlap_native_bars_in": 8}]}
    p = P.plan_from_report(report, 0)
    assert p.a_bars[-1] == 61 and p.b_bars[0] == 12 and p.pickup_s == 1.0
    assert p.b_under == (16, 17, 18, 19, 16, 17, 18, 19) and "melody" not in p.bed
    assert (p.a_trim_db, p.b_trim_db) == (-2.0, -3.0) and p.shape.technique == "long_blend"
