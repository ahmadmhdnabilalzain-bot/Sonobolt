"""The DJ step: symptoms from facts, the pool's text to the ear, which techniques are candidates, and how a comparison can
(and cannot) change the rulebook's choice.

Synthetic decks and a stand-in ear: these show the logic, nothing about how a join sounds.
"""
from __future__ import annotations

import argparse
import io
import json
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

pytest.importorskip("librosa")

from djai.lean import chooser as C  # noqa: E402
from djai.lean import cli, dj_mind as M, ear_audit, knowledge  # noqa: E402
from djai.lean import groove_deck as gd  # noqa: E402
from djai.lean.groove_types import Edit, Song  # noqa: E402
from djai.lean.mix import deck as md  # noqa: E402
from djai.lean.reason import rules  # noqa: E402

RATE = 8000
BAR = 2 * RATE


def facts(**kw) -> rules.JoinFacts:
    base = dict(a="a", b="b", gap_pct=1.0, gap_bpm=1.0, relation="direct", same_meter=True, exit_line_clean=True, b_has_line=True,
                pickup_s=0.0, entry_db=0.0, entry_peak_db=-1.0, hook_at_entry=True, hook_trusted=True, a_has_kick=True,
                hold="vocal", stems_drop_db=20.0, a_bars=40, b_bars=40, clash_trusted=True, tempo_trusted=True)
    return rules.JoinFacts(**{**base, **kw})


@pytest.fixture(scope="module")
def pair():
    return _groove_pair(RATE)


def _groove_pair(rate):
    """Two groove decks, 40 bars of song each, the first one handing over at bar 36 of the song."""
    RATE, BAR = rate, 2 * rate
    rng = np.random.default_rng(1)
    bars = 48
    stems = {k: rng.standard_normal((bars * BAR + 500, 2)).astype(np.float32) * 0.05 for k in ("drums", "bass", "vocals", "other")}
    sections = [{"label": a, "start_bar": b, "end_bar": c, "level": "high"}
                for a, b, c in (("verse", 4, 12), ("chorus", 12, 20), ("verse", 20, 28), ("chorus", 28, 36))]
    song = Song(sum(stems.values()), stems, 120, 100, bars, RATE, {"song_map": {"sections": sections}, "exact": True})
    intro = np.full((8 * BAR, 2), 0.01, np.float32)
    edit = Edit(np.concatenate((intro, song.mix[song.at(4):] * 0.5)), 120, 0, len(intro), 8, RATE)
    a, b = (gd.deck_of(n, song, edit, entry_bar=4) for n in ("one", "two"))
    a.info["words"] = {"leave": {"at": a.bar_frames[a.exit_bar] - BAR // 2, "id": "x"}, "enter": None}
    b.scratch_word = {"start": 0, "voice": rng.standard_normal((RATE, 2)).astype(np.float32) * 0.1}
    return a, gd.as_last(b)


def _decide(f, **state):
    return rules.decide(f, rules.SetState(**state))


# --------------------------------------------------------------------------- symptoms and advice
def test_clean_facts_show_no_symptom():
    assert M.symptoms(facts(clash=10.0)) == {}


@pytest.mark.parametrize("kw, symptom", [
    (dict(clash=70.0), "key_clash"), (dict(entry_db=-9.0), "energy_drop"), (dict(entry_db=9.0), "abrupt_change"),
    (dict(exit_line_clean=False), "cut_phrase"), (dict(bed_coupling=0.5), "voice_leak")])
def test_each_symptom_comes_from_a_measured_fact(kw, symptom):
    found = M.symptoms(facts(**kw))
    assert list(found) == [symptom] and symptom in knowledge.SYMPTOMS


def test_an_untrusted_clash_is_no_key_clash():
    assert M.symptoms(facts(clash=90.0, clash_trusted=False)) == {}


def test_a_refusal_that_names_a_fault_is_a_symptom_and_others_are_not():
    refused = [{"technique": "quick_cut", "rule": "cut_drops_the_floor"}, {"technique": "drop_swap", "rule": "no_kick_to_take_out"}]
    assert M.symptoms(facts(), refused) == {"energy_drop": "rule cut_drops_the_floor"}


def test_every_refusal_rule_named_exists_and_every_symptom_is_the_pools():
    assert set(M.REFUSAL_SYMPTOMS) <= set(rules.BY_ID) and set(M.REFUSAL_SYMPTOMS.values()) <= set(knowledge.SYMPTOMS)


def test_the_entry_text_not_only_the_ids_is_given_and_scratch_waits_for_permission():
    ids, text = M.advice({"key_clash": "x"})
    assert ids and all(f"[{i}]" in text for i in ids) and "Do: " in text
    assert not any(e.stages == ("scratch",) for e in knowledge.pool() if e.id in ids)
    allowed_ids, _ = M.advice({"key_clash": "x"}, allowed={"scratch"})
    only_scratch = {e.id for e in knowledge.pool() if "scratch" in e.stages and not {"mix", "effects"} & set(e.stages)}
    assert set(allowed_ids) & only_scratch and not set(ids) & only_scratch


def test_genre_families_become_the_pools_style_names(pair):
    a, b = (replace(d, info={**d.info, "genre": {"family": f}}) for d, f in zip(pair, ("hip_hop", "metal")))
    assert M.styles_of((a, b)) == ("hip hop",)


# --------------------------------------------------------------------------- candidates
def test_by_default_no_roll_word_loop_or_scratch_is_a_candidate(pair):
    names = [n for n, _ in M.candidates(_decide(facts()), facts(), *pair)]
    assert names[1] == "regular" and not set(names) & set(M.EXTRAS)


def test_allowed_extras_are_offered_where_the_deck_has_what_they_need(pair):
    a, b = pair
    f = facts()
    names = [n for n, _ in M.candidates(_decide(f), f, a, b, allowed=set(M.EXTRAS))]
    assert set(M.EXTRAS) <= set(names) and names[1] in M.EXTRAS
    bare = replace(a, info={**a.info, "words": {"leave": None}}, beats_per_bar=3)
    names = [n for n, _ in M.candidates(_decide(f), f, bare, replace(b, scratch_word=None), allowed=set(M.EXTRAS))]
    assert not set(names) & set(M.EXTRAS)


def test_the_rulebooks_choice_leads_and_no_refused_technique_is_ever_a_candidate(pair):
    for f in (facts(), facts(exit_line_clean=False), facts(hold=None), facts(gap_pct=12.0, gap_bpm=12.0)):
        decision = _decide(f)
        names = [n for n, _ in M.candidates(decision, f, *pair, allowed=set(M.EXTRAS))]
        assert names[0] == decision.technique and not set(names[1:]) & set(decision.refused)
        if "long_blend" in decision.refused:
            assert not set(names[1:]) & set(M.EXTRA_SHAPES)


def test_where_nothing_can_play_the_old_cut_is_the_only_candidate(pair):
    f = facts(exit_line_clean=False, pickup_s=1.0)
    decision = _decide(f)
    assert decision.technique == "tempo_cut"
    assert [n for n, _ in M.candidates(decision, f, *pair, allowed=set(M.EXTRAS))] == ["tempo_cut"]


def test_the_shape_just_played_and_the_often_played_go_last(pair):
    f = facts()
    names = [n for n, _ in M.candidates(_decide(f), f, *pair, last="regular", used={"regular": 2})]
    assert names[-1] == "regular"


def test_the_incoming_bass_is_held_where_the_rule_asks():
    f = facts(b_kick_db=-3.0)
    assert M.rulebook_shape(f, "quick_cut").bass_in_bars == rules.BASS_IN_BARS
    assert M.rulebook_shape(f, "long_blend").bass_in_bars == M.rulebook_shape(f, "drop_swap").bass_in_bars == 0
    assert M.rulebook_shape(f, "quick_cut", bass_run=rules.BASS_RUN_MAX).bass_in_bars == 0


# --------------------------------------------------------------------------- the ear
OPTIONS = [("short_blend", md.REGULAR), ("regular", md.REGULAR), ("long_blend", md.REGULAR)]


def _ear(*better, error=None):
    """A stand-in: answers in turn, then raises."""
    answers, prompts = list(better), []

    def hear(wav, prompt, read):
        prompts.append(prompt)
        if not answers:
            raise M.NotHeard(error or "no more answers", 1)
        return {"version1": "drums", "version2": "voice", "better": answers.pop(0), "why": "w"}, 1
    return M._Listening(hear, RATE), prompts


def _compare(ear, options=OPTIONS, text="THE ENTRY TEXT"):
    return M.compare_by_ear(options, lambda shape: np.zeros(RATE, np.float32), ear, text)


def test_a_challenger_wins_only_when_it_wins_in_both_orders():
    ear, prompts = _ear(2, 1, 0, 0)            # beats the champion in both orders, then ties the next
    best, heard, why = _compare(ear)
    assert best == 1 and ear.sent == 4 and prompts[0] == "THE ENTRY TEXT" and "both orders" in why
    assert heard[1]["champion"] == "regular" and heard[1]["challenger"] == "long_blend"


@pytest.mark.parametrize("answers", [(2, 2, 2, 2), (1, 1, 1, 1), (0, 0, 0, 0), (2, 0, 1, 0)])
def test_different_answers_or_a_tie_keep_the_rulebooks_choice(answers):
    ear, _ = _ear(*answers)
    assert _compare(ear)[0] == 0


def test_no_answer_keeps_the_rulebooks_choice_even_after_a_win():
    ear, _ = _ear(2, 1)                        # wins, then the ear stops answering
    best, _, why = _compare(ear)
    assert best == 0 and why.startswith("not heard")


def test_a_version_that_cannot_be_rendered_keeps_the_rulebooks_choice():
    ear, _ = _ear(2, 1)

    def broken(shape):
        raise ValueError("no")
    assert M.compare_by_ear(OPTIONS, broken, ear, "p")[0] == 0 and ear.sent == 0


def test_the_budget_stops_the_listening(monkeypatch):
    monkeypatch.setattr(M, "MAX_REQUESTS_PER_JOIN", 2)
    ear, _ = _ear(0, 0, 2, 1)
    assert _compare(ear)[2] == "the listening budget is spent" and ear.sent == 2
    ear, _ = _ear(2, 1)
    ear.sent = M.MAX_REQUESTS_PER_MIX - 1
    assert _compare(ear)[0] == 0 and ear.sent == M.MAX_REQUESTS_PER_MIX - 1


def test_the_switch_that_forbids_sending_is_obeyed_and_nothing_more_is_rendered(monkeypatch):
    monkeypatch.setenv(ear_audit.SWITCH_ENV, "0")
    monkeypatch.setattr(ear_audit, "ask_gemini", lambda *a, **k: pytest.fail("asked"))
    ear = M._Listening(M.hear_gemini, RATE)
    assert _compare(ear)[0] == 0 and ear.sent == 0 and ear.off
    assert M.compare_by_ear(OPTIONS, lambda s: pytest.fail("rendered"), ear, "p")[0] == 0


def test_one_request_per_question_and_a_failure_is_not_heard(monkeypatch):
    seen = {}

    def ask(model, wav, prompt, **kw):
        seen.update(kw)
        raise ear_audit.EarUnavailable("HTTP 402")
    monkeypatch.setattr(ear_audit, "sending_allowed", lambda: (True, ""))
    monkeypatch.setattr(ear_audit, "ask_gemini", ask)
    with pytest.raises(M.NotHeard) as exc:
        M.hear_gemini(b"", "p")
    assert exc.value.requests == 1 and seen["tries"] == 1 and seen["read"] is M.read_answer


@pytest.mark.parametrize("content", ['{"better": 1}', '{"version1":"a","version2":"b"}', '{"version1":"a","version2":"b","better":3}',
                                     '{"version1":"a","version2":"b","better":true}'])
def test_an_answer_without_a_choice_or_without_listening_is_refused(content):
    with pytest.raises(ValueError):
        M.read_answer({"choices": [{"message": {"content": content}}]})


def test_both_versions_travel_in_one_clip():
    wav = M.pair_wav(np.ones(RATE, np.float32) * 0.5, np.ones(RATE, np.float32) * 0.5, RATE)
    audio, rate = sf.read(io.BytesIO(wav))
    assert len(audio) / rate == pytest.approx(2 + M.GAP_S, abs=0.01)


# --------------------------------------------------------------------------- the render of one join
FULL = 44100                                  # the scratch simulator filters above what a low test rate can carry


@pytest.fixture(scope="module")
def full_pair():
    return _groove_pair(FULL)


@pytest.mark.parametrize("name", ["regular", "roll", "word_loop", "scratch", "long_blend", "quick_cut"])
def test_every_candidate_renders_around_the_join_without_touching_the_decks(full_pair, name):
    a, b = full_pair
    before = (list(a.bar_frames), a.exit_bar, dict(a.info), a.exit_stems["start"], a.info["words"]["leave"]["at"])
    shape = M.EXTRA_SHAPES.get(name) or M.rulebook_shape(facts(), name)
    clip = M.join_clip(a, b, shape, rate=FULL)
    assert np.isfinite(clip).all() and np.abs(clip).max() > 0.01
    # eight bars before the hand-over and about eight after it, not the whole songs
    assert 14 * 2 * FULL <= len(clip) <= 19 * 2 * FULL
    assert (list(a.bar_frames), a.exit_bar, dict(a.info), a.exit_stems["start"], a.info["words"]["leave"]["at"]) == before


def test_the_extras_change_what_is_heard(full_pair):
    clips = {n: M.join_clip(*full_pair, M.EXTRA_SHAPES[n], rate=FULL) for n in M.EXTRA_SHAPES}
    for name in M.EXTRAS:
        n = min(len(clips[name]), len(clips["regular"]))
        assert np.abs(clips[name][:n] - clips["regular"][:n]).max() > 0.01, name


# --------------------------------------------------------------------------- the set
def _plan(f, technique):
    """A stand-in for the chooser: two joins with these facts, each picked as ``technique``."""
    def plan(decks, **kw):
        rows = [{"join": k, "from": decks[k].name, "to": decks[k + 1].name, "facts": asdict(f), "chosen": technique,
                 "reason": "chooser", "rule": "r"} for k in range(len(decks) - 1)]
        return decks, [M.rulebook_shape(f, technique)] * len(rows), {"joins": rows, "targets": rules.LONG_PLAY}
    return plan


def _think(pair, hear, **kw):
    decks = [pair[0], pair[0], pair[1]]
    f = facts(clash=60.0)
    kw.setdefault("regular_only", False)
    kw.setdefault("owner_heard", True)          # synthetic decks and a fake ear; closed is in test_lean_owner_gate
    kw.setdefault("hear_rebuilds", True)
    kw.setdefault("plan", _plan(f, rules.decide(f, rules.SetState(total_joins=2)).technique))
    return M.think(decks, hear=hear, clip=lambda a, b, shape, **k: np.zeros(RATE, np.float32), rate=RATE, **kw)


def _says(*better, ids=()):
    answers = list(better)

    def hear(wav, prompt, read):
        if read is M.read_named:
            hear.consulted.append(prompt)
            return {"ids": list(ids)}, 1
        hear.prompts.append(prompt)
        return {"version1": "x", "version2": "y", "better": answers.pop(0) if answers else 0}, 1
    hear.prompts, hear.consulted = [], []
    return hear


def test_a_winner_plays_and_every_step_is_written(pair):
    hear = _says(2, 1)
    decks, shapes, acct = _think(pair, hear)
    note = acct["dj_mind"]["joins"][0]
    assert note["choice"] == "regular" and shapes[0].technique == "regular" and acct["joins"][0]["chosen"] == "regular"
    assert acct["joins"][0]["rulebook_chose"] and acct["joins"][0]["family"] == "long_blend"
    assert note["symptoms"].keys() == {"key_clash"} and note["candidates"][1] == "regular" and len(note["candidates"]) <= 3
    assert note["heard"][0]["answers"][0]["order"] == "champion first" and "key_clash" not in note["why"]
    assert note["entries"] and all(f"[{i}]" in hear.prompts[0] for i in note["entries"])
    assert acct["dj_mind"]["requests"] == len(hear.prompts) + len(hear.consulted) <= 2 * M.MAX_REQUESTS_PER_JOIN
    assert len(shapes) == len(decks) - 1 == 2


def test_without_an_ear_the_rulebooks_choices_stand_and_still_vary(pair):
    def deaf(wav, prompt, read):
        raise M.NotHeard("off")
    f = facts()
    first = rules.decide(f, rules.SetState(total_joins=2)).technique
    second = rules.decide(f, rules.SetState(previous=(first,), total_joins=2)).technique
    _, shapes, acct = _think(pair, deaf, plan=_plan(f, first))
    assert [r["chosen"] for r in acct["joins"]] == [first, second] and first != second
    assert shapes[1] == M.rulebook_shape(f, second) and acct["dj_mind"]["requests"] == 0


def test_a_join_that_fails_keeps_the_choosers_pick(pair, monkeypatch):
    monkeypatch.setattr(M, "advice", lambda *a, **k: 1 / 0)
    _, shapes, acct = _think(pair, _says(), plan=_plan(facts(), "short_blend"))
    assert [s.technique for s in shapes] == ["short_blend"] * 2
    assert "ZeroDivisionError" in acct["dj_mind"]["joins"][0]["why"]


def test_an_unknown_allowed_technique_is_refused():
    with pytest.raises(ValueError, match="airhorn"):
        M.think([], allowed={"airhorn"}, regular_only=False)


def test_the_chooser_and_the_dj_step_work_on_real_groove_decks(pair):
    a, b = pair
    decks, shapes, acct = M.think([a, b], hear=_says(), rate=RATE, regular_only=False)
    note = acct["dj_mind"]["joins"][0]
    assert note["choice"] == acct["joins"][0]["chosen"] and len(shapes) == 1 and note["facts"] and note["entries"]


# --------------------------------------------------------------------------- the command line
def _choose(monkeypatch, tmp_path, decks, **kw):
    args = argparse.Namespace(style="groove", work=tmp_path, songs=[Path("one.mp3"), Path("two.mp3")], **kw)
    return cli._choose_joins(args, decks, None)


def test_without_the_flag_the_regular_transition_plays_and_the_dj_step_is_not_called(monkeypatch, tmp_path, pair):
    monkeypatch.setattr(M, "think", lambda *a, **k: pytest.fail("called"))
    (_, shapes), acct = _choose(monkeypatch, tmp_path, list(pair))
    assert shapes == [md.REGULAR] and acct == {"fixed": "regular"}


def test_the_flag_runs_the_dj_step_with_what_was_allowed(monkeypatch, tmp_path, pair):
    seen = {}

    def think(decks, **kw):
        seen.update(kw)
        return decks, [md.ROLL], {"joins": []}
    monkeypatch.setattr(M, "think", think)
    monkeypatch.setattr(cli.mastering, "detect_family", lambda p: None)
    (_, shapes), _ = _choose(monkeypatch, tmp_path, list(pair), dj=True, allow=("roll",))
    assert shapes == [md.ROLL] and seen["allowed"] == ("roll",) and seen["tracks"] is None


@pytest.mark.parametrize("extra, said", [(["--dj"], "--style groove"), (["--allow", "roll"], "--allow needs --dj"),
                                         (["--style", "groove", "--dj", "--allow", "roll"], "--all-techniques"),
                                         (["--all-techniques"], "--all-techniques needs --dj"),
                                         (["--style", "groove", "--dj", "--all-techniques", "--allow", "airhorn"], "airhorn"),
                                         (["--style", "groove", "--dj", "--fixed-joins"], "--fixed-joins")])
def test_the_command_line_refuses_what_it_cannot_do(tmp_path, capsys, extra, said):
    with pytest.raises(SystemExit):
        cli.main(["mix", "a.mp3", "b.mp3", "--work", str(tmp_path), "--out", str(tmp_path / "o"), *extra])
    assert said in capsys.readouterr().err


def test_the_chooser_is_untouched():
    assert not hasattr(C, "dj_mind") and set(M.EXTRAS).isdisjoint(C.SHAPES)


# --------------------------------------------------------------------------- the whole pool is in reach (DJAI-524)
def _unreached():
    """A mix entry that ``advice`` does not bring up for the join of ``_think``."""
    got = set(M.advice({"key_clash": "x"})[0])
    return next(e for e in knowledge.pool() if "mix" in e.stages and not e.styles and e.id not in got)


@pytest.mark.parametrize("allowed", [(), ("scratch",)])
def test_every_entry_of_the_stages_is_in_the_text_sent(pair, allowed):
    hear = _says()
    _think(pair, hear, allowed=allowed)
    stages = {"mix", "effects", *allowed}
    sent = hear.consulted[0]
    listed = {line[1:line.index("]")] for line in sent.splitlines() if line.startswith("[")}
    assert listed == {e.id for e in knowledge.pool() if stages & set(e.stages)}
    assert "cut_phrase" not in sent and '"a":' not in sent and '"gap_pct"' in sent and len(hear.consulted) == 2


def test_an_entry_look_up_misses_is_opened_when_named_and_reaches_the_comparison(pair):
    missed = _unreached()
    scratch = next(e for e in knowledge.pool() if e.stages == ("scratch",))
    hear = _says(ids=[missed.id, "made.up", scratch.id])
    _, _, acct = _think(pair, hear)
    note = acct["dj_mind"]["joins"][0]
    read = note["knowledge"]
    assert read["opened"] == [missed.id] and read["invented"] == ["made.up"] and read["not_offered"] == [scratch.id]
    assert read["named"] == [missed.id, "made.up", scratch.id] and read["offered"] > 150
    assert note["entries"][0] == missed.id and f"Do: {missed.do}" in hear.prompts[0]


def test_no_answer_about_the_list_falls_back_to_look_up(pair):
    seen = []

    def hear(wav, prompt, read):
        if read is M.read_named:
            raise M.NotHeard("HTTP 500", 1)
        seen.append(prompt)
        return {"version1": "x", "version2": "y", "better": 0}, 1
    _, _, acct = _think(pair, hear)
    note = acct["dj_mind"]["joins"][0]
    assert note["knowledge"]["opened"] == [] and "look_up only" in note["knowledge"]["why"] and seen
    assert note["entries"] == M.advice(note["symptoms"], styles=tuple(note["styles"]))[0]
    assert acct["dj_mind"]["requests"] == len(seen) + 2


def test_the_reading_of_the_list_counts_against_both_caps(pair, monkeypatch):
    hear = _says()
    _, _, acct = _think(pair, hear)
    assert acct["dj_mind"]["requests"] == 10 and len(hear.prompts) == 8          # five a join
    monkeypatch.setattr(M, "MAX_REQUESTS_PER_MIX", 7)
    hear = _says()
    _, _, acct = _think(pair, hear)
    assert acct["dj_mind"]["requests"] <= 7 and len(hear.consulted) == 1


@pytest.mark.parametrize("content", ['{"ids": "a"}', '{}'])
def test_an_answer_without_a_list_of_ids_is_refused(content):
    with pytest.raises(ValueError):
        M.read_named({"choices": [{"message": {"content": content}}]})


# --------------------------------------------------------------------------- the owner's regular transition only (DJAI-521)
def _regular(pair, hear, f=None, **kw):
    f = f or facts()
    return _think(pair, hear, regular_only=True, plan=_plan(f, rules.decide(f, rules.SetState(total_joins=2)).technique), **kw)


def test_by_default_only_the_regular_transition_plays_and_the_dj_picks_its_riser(pair):
    hear = _says(2, 1, 0, 0)
    _, shapes, acct = _regular(pair, hear)
    assert {s.technique for s in shapes} == {"regular"} and acct["dj_mind"]["regular_only"]
    note, row = acct["dj_mind"]["joins"][0], acct["joins"][0]
    assert note["candidates"] == ["regular", "regular_whoosh", "regular_quiet_riser"]
    assert note["choice"] == "regular_whoosh" and shapes[0].riser == "whoosh" and row["chosen"] == "regular"
    assert row["variant"] == "regular_whoosh" and note["served"] and acct["dj_mind"]["not_served"] == []
    assert M.think.__kwdefaults__["regular_only"] is True


def test_on_ties_the_riser_still_changes_from_join_to_join(pair):
    _, shapes, _ = _regular(pair, _says())
    assert [s.riser for s in shapes] == ["uplifter", "whoosh"]


@pytest.mark.parametrize("kw, rule", [(dict(hold=None), "owner_instrumental_on_instrumental"),
                                      (dict(gap_pct=12.0, gap_bpm=15.0), "owner_blend_within_10_bpm")])
def test_a_pair_the_regular_cannot_serve_is_reported_and_gets_no_other_technique(pair, kw, rule):
    _, shapes, acct = _regular(pair, _says(), f=facts(**kw))
    note = acct["dj_mind"]["joins"][0]
    assert not note["served"] and acct["dj_mind"]["not_served"] == [0, 1]
    assert any(line.startswith(rule) for line in note["not_served_because"])
    assert any(line.startswith("measured: tempo gap") for line in note["not_served_because"])
    assert {s.technique for s in shapes} == {"regular"} and "not possible" in acct["joins"][0]["reason"]


def test_a_cut_the_mixer_must_make_is_said_and_nothing_is_compared(pair, monkeypatch):
    monkeypatch.setattr(M, "mixer_would", lambda decks, rate, overlap: [("tempo_cut", 0)] * (len(decks) - 1))
    hear = _says()
    _, _, acct = _regular(pair, hear)
    note = acct["dj_mind"]["joins"][0]
    assert not note["served"] and "will cut" in note["not_served_because"][0] and not hear.prompts and not hear.consulted
    assert note["mixer_plays"] == {"technique": "tempo_cut", "bars": 0}


def test_only_ids_that_were_shown_count_as_cited_and_order_advice_is_kept(pair):
    def hear(wav, prompt, read):
        if read is M.read_named:
            return {"ids": [], "order": "keep them together"}, 1
        first = prompt[prompt.index("\n[") + 2:].split("]")[0]
        return {"version1": "x", "version2": "y", "better": 0, "cites": [first, "made.up"]}, 1
    _, _, acct = _regular(pair, hear)
    note = acct["dj_mind"]["joins"][0]
    cites = note["heard"][0]["answers"][0]["cites"]
    assert len(cites) == 1 and cites[0] in note["entries"] and note["knowledge"]["order_advice"] == "keep them together"


def test_extras_cannot_be_allowed_while_only_the_regular_plays():
    with pytest.raises(ValueError, match="regular"):
        M.think([], allowed={"roll"})


@pytest.mark.parametrize("shape", [md.REGULAR, replace(md.REGULAR, riser="whoosh")])
def test_the_regular_transitions_last_bar_is_always_a_riser(full_pair, tmp_path, shape):
    from djai.lean.mix import plan, render
    decks = [replace(d, info=dict(d.info)) for d in full_pair]
    report = render(decks, plan(decks, allow_cuts=True, techniques=[shape], rate=FULL), tmp_path, rate=FULL, master=False)
    made = [r for r in report["master"]["risers"] if r.get("preset")]
    assert made and all(r["preset"].split("_")[0] in ("up", "whoosh", "tone", "combo") for r in made)


def test_a_key_clash_lowers_a_groove_decks_melody_and_never_takes_it_out_whole(full_pair, tmp_path):
    from djai.lean.mix import plan, render
    a, b = (replace(d, info={**d.info, "camelot": k}) for d, k in zip(full_pair, ("1A", "7A")))     # six steps apart: hard
    t = np.arange(8 * 2 * FULL) / FULL
    b.intro_other = np.repeat((0.05 * np.sin(2 * np.pi * 880 * t))[:, None], 2, axis=1).astype(np.float32)
    render([a, b], plan([a, b], allow_cuts=True, techniques=[md.REGULAR], rate=FULL), tmp_path, rate=FULL, master=False)
    assert b.info["key_rule"]["hard"] and not b.info["key_rule"]["other_applied"]
    assert b.info["melody_eq"]["max_dip_db"] <= 12.0


def test_in_the_default_mode_the_whole_list_is_offered_and_the_mix_report_records_each_join(pair, monkeypatch, tmp_path):
    """DJAI-524 on the path that runs: ``mix --style groove --dj`` to ``mix_report.json``, building and rendering stood in for."""
    missed = _unreached()
    hear = _says(ids=[missed.id, "made.up"])
    real = M.think
    monkeypatch.setattr(M, "think", lambda decks, **kw: real(decks, hear=hear, rate=RATE, clip=lambda a, b, s, **k:
                                                             np.zeros(RATE, np.float32), plan=_plan(facts(), "long_blend"),
                                                             allowed=kw["allowed"], regular_only=kw["regular_only"],
                                                             owner_heard=True, hear_rebuilds=True))
    monkeypatch.setattr(M, "mixer_would", lambda decks, rate, overlap: [("regular", 8)] * (len(decks) - 1))
    monkeypatch.setattr(cli, "build_deck", lambda s, *a, **k: (replace(pair[0], name=Path(s).stem, info=dict(pair[0].info)), {}))
    monkeypatch.setattr(cli, "song_versions", lambda r: {})
    monkeypatch.setattr(cli.mastering, "detect_family", lambda p: None)
    monkeypatch.setattr(cli, "plan", lambda decks, **kw: {})
    monkeypatch.setattr(cli, "render", lambda decks, p, out, **kw: {"duration_s": 1.0, "master": {}, "vocal_overlap": {}})
    args = argparse.Namespace(songs=[Path("a.mp3"), Path("b.mp3")], work=tmp_path / "w", out=tmp_path / "o", overlap=8,
                              style="groove", ceiling=-1.0, dj=True, allow=(), all_techniques=False)
    cli.render_songs(args)
    manifest = json.loads((args.out / "mix_report.json").read_text())["manifest"]
    read = manifest["dj_mind"]["joins"][0]["knowledge"]
    stages = {e.id for e in knowledge.pool() if {"mix", "effects"} & set(e.stages)}
    assert read["offered"] == len(stages) and all(f"[{i}]" in hear.consulted[0] for i in stages)
    assert read["named"] == [missed.id, "made.up"] and read["opened"] == [missed.id] and read["invented"] == ["made.up"]
    assert manifest["dj_mind"]["regular_only"] and "dj_mind" not in manifest["transition_chooser"]


# --------------------------------------------------------------------------- no cut slips into a regular-only mix unseen
def _set(pair, *bpms):
    """Decks of one synthetic song read at different tempos: names say the tempo. The last one closes the set."""
    out = []
    for i, bpm in enumerate(bpms):
        d = pair[1] if i == len(bpms) - 1 else pair[0]
        stretch = 120.0 / bpm
        out.append(replace(d, name=f"s{bpm}", bpm=float(bpm), bar_frames=[int(round(x * stretch)) for x in d.bar_frames],
                           mix=np.zeros((int(len(d.mix) * stretch) + 8, 2), np.float32),
                           vocals=np.zeros((int(len(d.mix) * stretch) + 8, 2), np.float32), info=dict(d.info)))
    return out


def test_a_cut_join_is_named_with_its_measured_reason_and_the_neighbour_that_works(pair):
    from djai.lean.mix import plan
    decks = _set(pair, 120, 150, 122)
    planned = plan(decks, allow_cuts=True, techniques=[md.REGULAR] * 2, rate=RATE)
    cut = M.cut_joins(decks, planned, rate=RATE)
    assert [c["join"] for c in cut] == [0, 1] and "BPM apart" in cut[0]["reason"]
    assert cut[0]["would_blend_after_leaving"] == ["s122"] and cut[1]["would_blend_before_next"] == ["s120"]
    line = M.attention_lines(cut)[0]
    assert line.startswith("NEEDS ATTENTION: join 1, s120 -> s150") and "s122 would blend after s120" in line


def test_a_pair_nothing_can_fix_says_so(pair):
    from djai.lean.mix import plan
    decks = _set(pair, 120, 150)
    cut = M.cut_joins(decks, plan(decks, allow_cuts=True, techniques=[md.REGULAR], rate=RATE), rate=RATE)
    assert "No other song of this set" in M.attention_lines(cut)[0]


@pytest.mark.parametrize("kw, regular", [({}, True), (dict(dj=True), True), (dict(dj=True, all_techniques=True), False),
                                         (dict(varied_joins=True), False), (dict(fixed_joins=True), False),
                                         (dict(style="djedit"), False)])
def test_which_mixes_are_meant_to_be_regular_throughout(kw, regular):
    assert cli._regular_only(argparse.Namespace(**{"style": "groove", **kw})) is regular


def test_the_command_ends_with_status_2_and_names_the_join(tmp_path, caplog):
    cli._exit_on_attention(tmp_path)                                  # no report: nothing to say
    (tmp_path / "mix_report.json").write_text(json.dumps({"needs_attention": []}))
    cli._exit_on_attention(tmp_path)
    (tmp_path / "mix_report.json").write_text(json.dumps({"needs_attention": ["NEEDS ATTENTION: join 1, a -> b"]}))
    with pytest.raises(SystemExit) as stop:
        cli._exit_on_attention(tmp_path)
    assert stop.value.code == cli.NEEDS_ATTENTION and "join 1, a -> b" in caplog.text


def test_a_mix_with_a_cut_is_marked_in_its_report_summary_and_exit_status(pair, monkeypatch, tmp_path, caplog):
    """``mix --style groove`` as typed, building and rendering stood in for; the plan is the mixer's own."""
    decks = {d.name: d for d in _set(pair, 120, 150)}
    monkeypatch.setattr(cli, "build_deck", lambda s, *a, **k: (replace(decks[Path(s).stem], info=dict(decks[Path(s).stem].info)), {}))
    monkeypatch.setattr(cli, "song_versions", lambda r: {})
    monkeypatch.setattr(cli.mastering, "detect_family", lambda p: None)
    real = cli.plan
    monkeypatch.setattr(cli, "plan", lambda d, **kw: real(d, **{**kw, "rate": RATE}))
    real_cut = M.cut_joins
    monkeypatch.setattr(M, "cut_joins", lambda d, p, **kw: real_cut(d, p, **{**kw, "rate": RATE}))
    monkeypatch.setattr(cli, "render", lambda d, p, out, **kw: {"duration_s": 1.0, "master": {}, "vocal_overlap": {}})
    out = tmp_path / "o"
    with pytest.raises(SystemExit) as stop:
        cli.main(["mix", "s120.mp3", "s150.mp3", "--work", str(tmp_path / "w"), "--out", str(out), "--style", "groove"])
    report = json.loads((out / "mix_report.json").read_text())
    assert stop.value.code == 2 and "s120 -> s150" in report["needs_attention"][0]
    assert "NEEDS ATTENTION" in (out / "reasons.md").read_text() and "NEEDS ATTENTION" in caplog.text
