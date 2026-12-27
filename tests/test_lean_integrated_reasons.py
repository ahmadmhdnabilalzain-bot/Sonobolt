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
                a_bars=40, b_bars=40, tempo_trusted=True)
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


def test_the_fast_table_says_what_the_critics_formula_says():
    from djai.lean.ears.common import cross_dissonance
    from djai.lean.music.clash import _cross
    rng = np.random.default_rng(1)
    for _ in range(20):
        a, b = rng.random(12), rng.random(12)
        assert _cross(a, b) == pytest.approx(cross_dissonance(a, b), abs=1e-12)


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


def test_a_fixed_transition_is_named_on_every_join_and_not_compared_with_a_prediction(tmp_path, monkeypatch):
    report = {"manifest": {"transition_chooser": {"fixed": "regular"}}, "handovers": [{"from": "31", "to": "34"}]}
    (tmp_path / "mix_report.json").write_text(json.dumps(report), encoding="utf-8")
    monkeypatch.setattr("djai.lean.ears.critique", lambda *a, **k: None)
    explain.after_render(tmp_path, tmp_path)
    md = (tmp_path / "reasons.md").read_text(encoding="utf-8")
    assert "31 -> 34: regular." in md and "Not compared" not in md


def test_a_failed_comparison_says_so(tmp_path):
    out = explain.compare_render(tmp_path, tmp_path)
    assert "failed" in out


# --------------------------------------------------------------------------- review blockers
def _grid(n=40):
    return {"grid": {"bars": [2.0 * i for i in range(n + 1)], "bar_confidence": [0.9] * n, "bpm": 120.0, "beats_per_bar": 4}}


def _music(n=40):
    return {"chords": {"per_bar": ["C"] * n, "segments": [{"chord": "C", "start_s": 2.0 * i, "end_s": 2.0 * (i + 1), "confidence": 0.9, "beats": 4} for i in range(n)]},
            "key": {"key": "C major", "tonic_pc": 0, "mode": "major", "margin": 0.2},
            "hook": {"best": {"start_bar": 8, "end_bar": 16, "hook_score": 80.0, "similar_passages": []}}}


def _track(root, name, *, music=True, check="revise"):
    t = root / name
    t.mkdir(parents=True)
    a = {**_grid(), "version": 1, "stems": {"check": {"verdict": check, "score": 6.0, "findings": []}}}
    (t / "analysis.json").write_text(json.dumps(a), encoding="utf-8")
    st = {"bars_version": 1, "source": "asr_only", "sections": [{"start_bar": 0, "end_bar": 40, "label": "chorus", "first_word_s": 1.0}]}
    (t / "structure.json").write_text(json.dumps(st), encoding="utf-8")
    if music:
        (t / "music.json").write_text(json.dumps(_music()), encoding="utf-8")
    return t


def _deck(name, exit_bar=40):
    from djai.lean.mix.deck import Deck
    n = 44 * 44100 * 2
    x = np.zeros((n, 2), np.float32)
    segs = [{"kind": "intro", "src_start_bar": None, "src_end_bar": None, "out_start_bar": 0, "out_end_bar": 8},
            {"kind": "body", "src_start_bar": 8, "src_end_bar": 44, "out_start_bar": 8, "out_end_bar": 44}]
    return Deck(name=name, mix=x, vocals=x, bpm=120.0, bar_frames=[i * 88200 for i in range(44)], beats_per_bar=4, exit_bar=exit_bar,
                info={"djedit": {"plan": {"segments": segs}}, "donor_bar": 4, "exit": {"prepared_bar": exit_bar}})


def _job(tmp_path, monkeypatch, **kw):
    """A job's work folder and its decks, the audio measures stubbed: this tests what reaches a decision, not the audio."""
    tracks = tmp_path / "work" / "tracks"
    for name in ("01", "02", "03"):
        _track(tracks, name, **kw)
    monkeypatch.setattr(C, "join_facts", lambda a, b, bpms, rate=44100: facts(a=a.name, b=b.name, hook_at_entry=True))
    monkeypatch.setattr(C, "entry_exit_bpm", lambda d, n, rate: (120.0, 120.0))
    monkeypatch.setattr(C, "_passage", lambda d, b0, b1: _passage(C_MAJ))
    monkeypatch.setattr(C, "_dry_run", lambda *a: _prediction())
    return tracks, [_deck("01"), _deck("02"), _deck("03", exit_bar=None)]


def test_a_web_job_reaches_trusted_hook_and_clash(tmp_path, monkeypatch):
    """The web flow's work folder has no ``out/music_NN.json``: the facts must come from the song's own saved analysis."""
    tracks, decks = _job(tmp_path, monkeypatch)
    assert not (tracks.parent / "out").exists()
    _, _, acct = C.plan_transitions(decks, tracks=tracks)
    assert acct["facts_missing_everywhere"] == []
    first = acct["joins"][0]["facts"]
    assert first["hook_trusted"] is True and first["clash_trusted"] is True and first["tempo_trusted"] is True


def _regrid(track, conf):
    """Rewrite one song's saved grid scores: a number for every bar, or ``None`` for no scores saved."""
    p = track / "analysis.json"
    a = json.loads(p.read_text(encoding="utf-8"))
    if conf is None:
        del a["grid"]["bar_confidence"]
    else:
        a["grid"]["bar_confidence"] = [conf] * len(a["grid"]["bar_confidence"])
    p.write_text(json.dumps(a), encoding="utf-8")


@pytest.mark.parametrize("conf, unknown", [(0.3, False), (None, True)], ids=["grid_scores_low", "no_grid_scores"])
def test_a_grid_that_is_doubted_or_unknown_is_not_trusted_and_no_blend_plays(tmp_path, monkeypatch, conf, unknown):
    """The chooser must set ``tempo_trusted`` from the saved grid scores: left alone, the blends would play on a grid nobody vouched for."""
    tracks, decks = _job(tmp_path, monkeypatch)
    _regrid(tracks / "02", conf)
    _, shapes, acct = C.plan_transitions(decks, tracks=tracks)
    row = acct["joins"][0]
    assert row["facts"]["tempo_trusted"] is False
    assert shapes[0].technique not in ("short_blend", "long_blend") and next(r for r in row["refused"] if r["technique"] == "long_blend")["rule"] == "tempo_unsure_no_blend"
    assert any("grid scores" in u for u in row["unknown"]) is unknown


def test_a_tempo_nobody_vouched_for_is_not_trusted():
    f = facts()
    assert f.tempo_trusted is True                         # this file's clean join vouches for it
    unvouched = JoinFacts(**{k: v for k, v in vars(f).items() if k != "tempo_trusted"})
    assert unvouched.tempo_trusted is False
    assert {decide(unvouched).refused[t] for t in ("short_blend", "long_blend")} == {"tempo_unsure_no_blend"}


def test_the_web_flow_writes_the_analysis_it_needs_once(tmp_path, monkeypatch):
    import djai.lean.music as M
    from djai.lean.web.jobs import LeanEngine
    t = _track(tmp_path / "work" / "tracks", "01", music=False)
    calls = []
    monkeypatch.setattr(M, "analyze_track", lambda d: calls.append(d) or _music())
    engine = LeanEngine()
    assert engine.revise_rounds == 0                   # one render: the critic checks, it doesn't steer
    engine.music(t)
    engine.music(t)
    assert len(calls) == 1 and json.loads((t / "music.json").read_text(encoding="utf-8"))["key"]["key"] == "C major"


@pytest.mark.parametrize("kw, gone", [(dict(music=False), {"hook", "chord_key"}), (dict(check=None), {"stem_check"})])
def test_a_whole_class_of_fact_missing_across_a_job_is_named(tmp_path, monkeypatch, kw, gone, caplog):
    tracks, decks = _job(tmp_path, monkeypatch, **kw)
    if kw.get("check", "x") is None:
        for t in tracks.iterdir():
            a = json.loads((t / "analysis.json").read_text(encoding="utf-8"))
            a["stems"] = {}
            (t / "analysis.json").write_text(json.dumps(a), encoding="utf-8")
    _, _, acct = C.plan_transitions(decks, tracks=tracks)
    assert gone <= set(acct["facts_missing_everywhere"])
    assert "no join of this set had these facts" in caplog.text


def test_a_set_with_no_words_is_not_a_missing_class():
    assert C.missing_everywhere([{"read": dict.fromkeys(C.FACT_CLASSES, True) | {"words": False}}]) == []


@pytest.mark.parametrize("technique", ["big_gap", "quick_cut", "drop_swap"])
def test_a_word_still_sounding_is_never_chopped_by_a_cut(technique):
    assert any("DJAI-004" in r for r in P.reject(_prediction(technique=technique, word_cut=True)))
    assert not any("DJAI-004" in r for r in P.reject(_prediction(technique=technique, word_cut=False)))


def test_a_fade_or_a_blend_lets_a_word_go_and_is_not_rejected_for_it():
    for technique in ("filter_fade", "short_blend", "long_blend"):
        assert P.reject(_prediction(technique=technique, word_cut=True)) == []


@pytest.mark.parametrize("technique", ["big_gap", "drop_swap", "quick_cut", "filter_fade", "short_blend", "long_blend", "tempo_cut"])
def test_a_pickup_gate_on_a_sounding_word_is_a_chop_whatever_the_technique(technique):
    """31 -> 34 was a short blend: ``_pickup_gate`` faded 31's voice out for 34's pickup, and the dry run passed it."""
    chopped = [r for r in P.reject(_prediction(technique=technique, word_cut=True, pickup_gated=True)) if "DJAI-004" in r]
    assert len(chopped) == 1 and "pickup" in chopped[0]
    assert not any("DJAI-004" in r for r in P.reject(_prediction(technique=technique, word_cut=False, pickup_gated=True)))


def test_the_dry_run_marks_a_pickup_gate_only_where_the_mixer_gates():
    from test_lean_reason_predict import PLAIN_CUT, cut, plan, song
    assert P.predict(plan(), song("a"), song("b")).pickup_gated is False        # no pickup in this plan
    assert P.predict(plan(pickup_s=0.8), song("a"), song("b")).pickup_gated is True            # a blend
    assert P.predict(cut(PLAIN_CUT, pickup_s=0.8), song("a"), song("b")).pickup_gated is True  # a cut onto the line
    assert P.predict(cut(replace(PLAIN_CUT, intro_bars=4), pickup_s=0.8), song("a"), song("b")).pickup_gated is False   # an intro first


def test_singing_at_the_bar_line_refuses_the_big_gap_too():
    d = decide(facts(gap_pct=8.6, gap_bpm=9.0, exit_line_clean=False), SetState(total_joins=9))
    assert d.refused["big_gap"] == "owner_no_cut_mid_word" and d.technique == "filter_fade"


def test_a_tail_in_the_mixer_is_what_the_dry_run_rejects(monkeypatch):
    from djai.lean.mix import effects
    from test_lean_reason_predict import plan, song
    assert P.predict(plan(), song("a"), song("b")).effects_end_on_one is True
    monkeypatch.setattr(effects, "EFFECT_TAIL_BEATS", 1.5)
    p = P.predict(plan(), song("a"), song("b"))
    assert p.effects_end_on_one is False and any("DJAI-058" in r for r in P.reject(p))


def test_a_grid_that_stands_behind_the_bars_or_not():
    song = type("S", (), {"bar_scores": Fact((0.9,) * 8 + (0.3,) + (0.9,) * 8, None, "t")})
    assert C._grid_sure(song, 0, 8) is True and C._grid_sure(song, 4, 12) is False
    assert C._grid_sure(song, None, None) is None
    assert C._grid_sure(type("S", (), {"bar_scores": Fact(None, None, "t")}), 0, 8) is None


def test_a_doubted_grid_refuses_the_blends():
    d = decide(facts(tempo_trusted=False))
    assert {d.refused["short_blend"], d.refused["long_blend"]} == {"tempo_unsure_no_blend"}


def test_a_nearly_empty_stem_is_doubted():
    assert C._doubted(Fact(StemHealth(False, 0.8, ("stem_silent",), "revise"), None, "t"))


def test_stem_silent_is_read_against_the_stem_it_names(tmp_path):
    from djai.lean.reason.song import understand
    t = _track(tmp_path / "tracks", "01")
    a = json.loads((t / "analysis.json").read_text(encoding="utf-8"))
    a["stems"]["check"]["findings"] = [{"code": "stem_silent", "title": "drums stem is nearly empty", "severity": 0.8}]
    (t / "analysis.json").write_text(json.dumps(a), encoding="utf-8")
    s = understand(t)
    assert "stem_silent" in s.clean_drums.value.findings and "stem_silent" not in s.clean_vocals.value.findings


def test_190_songs_read_each_song_once_and_compare_hashes(monkeypatch):
    """The cost was every pair through an LRU of 64 songs. A link needs a hash in common, so almost no pair reads a song."""
    import time

    import djai.lean.reason.setlogic as sl
    import djai.lean.reason.words as w
    calls = []
    monkeypatch.setattr(w, "word_links", lambda a, b: calls.append((a, b)) or [])
    songs = [{"id": f"{i:03d}", "harmony": {"track_dir": str(i), "exit_bar": 100, "entry_bar": 8, "exit_words": [f"x{i}"], "entry_words": [f"x{i - 1}" if i % 50 == 0 else f"y{i}"]}}
             for i in range(190)]
    t0 = time.perf_counter()
    linked = [(a["id"], b["id"]) for a in songs for b in songs if a is not b and sl.word_linked(a, b)]
    took = time.perf_counter() - t0
    assert len(calls) == 3 and linked == []       # 50, 100, 150 share a hash with the song before them
    assert took < 2.0, took


@pytest.mark.parametrize("preset, ran", [("dj", ["upgrade", "structure", "music"])])          # the one mix (owner, 3 Dec 2026)
def test_the_job_pipeline_runs_the_music_step_on_the_mix(preset, ran):
    from pathlib import Path

    from djai.lean.web.pipeline import JobRun
    done = []

    class Engine:
        upgrade = structure = music = None

    for step in ran + ["music"]:
        setattr(Engine, step, staticmethod(lambda *a, step=step: done.append(step)))

    class Manager:
        engine = Engine
        settings = None

        def job_dir(self, job_id):
            return Path("job")

        def _step(self, job, step, fn, *args, song=None):
            return fn(*args)

        def _log(self, job, line):
            raise AssertionError(line)
    job = {"id": "x", "preset": preset, "songs": [], "request": {}}
    JobRun(Manager(), job).refine_analysis({"id": "01", "title": "t", "ext": ".mp3"}, "dir", {})
    assert done == ran
