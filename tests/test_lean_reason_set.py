"""Set reasoning scenarios: facts go in, an order and its reasons come out. No audio, nothing rendered.

These establish the logic of the rules, not how a set sounds. Chord windows are synthetic chroma.
"""
import json

import numpy as np
import pytest

from djai.lean.reason.rules import BLEND_MAX_GAP_PCT
from djai.lean.reason import setlogic as sl
from djai.lean.setplan import plan_order

C, FS, G = (0, 4, 7), (6, 10, 1), (7, 11, 2)   # C major, F# major (a tritone from C), G major


def _chroma(pcs, beats):
    c = np.full((beats, 12), 0.01)
    c[:, list(pcs)] = 1.0
    return c


def window(pcs, beats=32):
    return sl.chord_window(_chroma(pcs, beats), np.zeros(beats), 4)


def harmony(exit_=C, entry=C, confidence=sl.CHORD_ROOT):
    return {"exit": window(exit_), "entry": window(entry), "confidence": confidence, "method": "synthetic"}


def S(i, bpm, energy, **kw):
    return {"id": i, "title": i, "bpm": bpm, "energy": energy, **kw}


def order(songs, **kw):
    return plan_order(songs, **{"energy_shape": "build", **kw})["order"]


def why(plan, a, b):
    return next(p for p in plan["reasons"]["pairs"] if (p["from"], p["to"]) == (a, b))


def term(pair, name):
    return next(t for t in pair["terms"] if t["name"] == name)


# ---------------------------------------------------------------- tempo

def test_forced_pairing_half_time_partner_stays_beside_its_only_neighbour():
    songs = [S("a", 100, 0.2), S("b", 102, 0.3), S("c", 140, 0.6), S("half", 70, 0.5)]
    plan = plan_order(songs, energy_shape="build")
    o = plan["order"]
    assert abs(o.index("c") - o.index("half")) == 1 and abs(o.index("a") - o.index("b")) == 1
    assert sl.tempo_islands(songs) == [["a", "b"], ["c", "half"]]
    assert any("at least 1 big gaps; this one has 1" in n for n in plan["reasons"]["unavoidable"])
    between = next(p for p in plan["reasons"]["pairs"] if term(p, "tempo_step")["big_gap"])
    assert "the beat lets go" in between["sentence"]


# ---------------------------------------------------------------- tuning

def tuned(i, cents, **kw):
    return S(i, 120, 0.5, key_detail={"tuning_cents": cents}, **kw)


@pytest.mark.parametrize("a,b,gap", [(38.0, 0.0, 38.0), (45.0, -45.0, None), (10.0, -10.0, None), (None, 38.0, None)])
def test_songs_tuned_apart_cost_and_the_reason_says_so(a, b, gap):
    pair = why(plan_order([tuned("a", a), tuned("b", b)], energy_shape="as_given"), "a", "b")
    named = [t for t in pair["terms"] if t["name"] == "tuning"]      # +45 and -45 cents are 10 apart: the next semitone
    assert [t["gap_cents"] for t in named] == ([] if gap is None else [gap])
    assert ("cents apart" in pair["sentence"]) == (gap is not None)


def test_two_songs_tuned_alike_are_put_together():
    songs = [tuned("a", 0.0), tuned("x", 38.0), tuned("b", 0.0), tuned("y", 36.0), tuned("c", 0.0)]
    o = order(songs)
    seams = sum((p[0] in "xy") != (q[0] in "xy") for p, q in zip(o, o[1:]))
    assert seams == 1      # the odd pair opens or closes the set, side by side


@pytest.mark.parametrize("gap,cost", [(3.0, 0.0), (5.5, 0.5), (8.0, 1.0)])
def test_tempo_step_is_flat_to_3_pct_then_walks_to_the_8_pct_line(gap, cost):
    a, b = S("a", 100, 0.5), S("b", 100 / (1 - gap / 100), 0.5)
    assert sl.tempo_cost(a, b)[0] == pytest.approx(cost, abs=1e-6) and not sl.tempo_cost(a, b)[3]


def test_over_8_pct_is_a_big_gap_and_one_the_mixer_cant_blend_costs_more():
    assert sl.BIG_PCT == BLEND_MAX_GAP_PCT      # one line, decided here and at the join
    blendable, cut = sl.tempo_cost(S("a", 82, 0.5), S("b", 90, 0.5)), sl.tempo_cost(S("a", 108, 0.5), S("b", 128, 0.5))
    assert blendable[3] and cut[3] and blendable[0] < cut[0] and 1.0 < blendable[0]


def test_a_meter_change_is_a_big_gap_at_any_tempo():
    p = why(plan_order([S("f", 120, 0.5), S("w", 120, 0.6, beats_per_bar=3)], energy_shape="as_given"), "f", "w")
    assert term(p, "tempo_step")["big_gap"] and "meters differ" in p["sentence"]


def test_big_gap_minimised_against_the_energy_shape():
    # Energy alone says calm, mid, high, hot: that zigzags between two tempo groups, with three big gaps
    songs = [S("hot", 90, 0.9), S("calm", 92, 0.2), S("mid", 128, 0.5), S("high", 130, 0.6)]
    plan = plan_order(songs, energy_shape="build")
    assert sum(term(p, "tempo_step")["big_gap"] for p in plan["reasons"]["pairs"]) == 1
    o = plan["order"]
    assert abs(o.index("hot") - o.index("calm")) == 1 and abs(o.index("mid") - o.index("high")) == 1
    assert plan["energy_violations"]                     # the shape gave way, and the plan says so
    assert any("Energy steps past" in n for n in plan["reasons"]["unavoidable"])


# ---------------------------------------------------------------- chords

def _rubbing_set(**hx):
    return [S("x", 120, 0.50, harmony=harmony(exit_=C, **hx)), S("y", 120, 0.51, harmony=harmony(entry=FS, exit_=C, **hx)),
            S("z", 120, 0.52, harmony=harmony(entry=C, exit_=C, **hx))]


def test_clash_avoided_when_energy_has_no_real_opinion():
    # x -> y rubs, and y only ever rubs, so y goes first where nothing plays under its entry
    assert order([{**s, "harmony": None} for s in _rubbing_set()]) == ["x", "y", "z"]
    plan = plan_order(_rubbing_set(), energy_shape="build")
    assert plan["order"].index("y") == 0
    assert all(term(p, "chord_clash")["clash"] < sl.HIGH_CLASH for p in plan["reasons"]["pairs"])


def test_clash_that_cannot_be_avoided_is_named_as_the_worst_pair():
    songs = [S("a", 120, 0.3, harmony=harmony(exit_=C)), S("b", 120, 0.6, harmony=harmony(entry=FS))]
    plan = plan_order(songs, energy_shape="build", start="a", end="b")
    worst = plan["reasons"]["worst_pair"]
    assert plan["order"] == ["a", "b"] and (worst["from"], worst["to"]) == ("a", "b")
    assert term(worst, "chord_clash")["clash"] >= sl.HIGH_CLASH and "the chords rub" in worst["sentence"]


def test_low_trust_harmony_is_ignored_and_says_so():
    plan = plan_order(_rubbing_set(confidence=0.3), energy_shape="build")
    assert plan["order"] == ["x", "y", "z"]              # as if no chords were known
    t = term(plan["reasons"]["pairs"][0], "chord_clash")
    assert t["cost"] == 0.0 and t["clash"] is None and not t["trusted"] and "can't be trusted" in t["says"]
    assert any("Chords were left out" in n for n in plan["reasons"]["unavoidable"])


def test_one_song_without_chords_only_blinds_its_own_pairings():
    songs = _rubbing_set()
    songs[2]["harmony"] = None
    assert sl.chord_clash(songs[0], songs[1]) is not None
    assert sl.chord_clash(songs[0], songs[2]) is None and "z has no saved chords" in sl.clash_term(songs[0], songs[2])["says"]


def test_silent_windows_are_not_a_clean_pairing():
    quiet = window(C)
    quiet["level_db"] = [-60.0] * 32
    a, b = S("a", 120, 0.5, harmony=harmony()), S("b", 120, 0.5, harmony={**harmony(), "entry": quiet})
    assert sl.chord_clash(a, b) is None and "too few beats" in sl.clash_term(a, b)["says"]


def test_half_time_lays_one_slow_beat_over_two():
    fit_then_rub = harmony()
    fit_then_rub["exit"] = sl.chord_window(np.concatenate([_chroma(C, 16), _chroma(FS, 16)]), np.zeros(32), 4)
    same_speed = sl.chord_clash(S("a", 140, 0.5, harmony=fit_then_rub), S("b", 140, 0.5, harmony=harmony(entry=C)))
    slow = sl.chord_clash(S("a", 70, 0.5, harmony=fit_then_rub), S("b", 140, 0.5, harmony=harmony(entry=C)))
    assert slow["clash"] > same_speed["clash"]           # B's 32 beats now lie under A's last 16 only, the rubbing ones


def test_key_alone_never_changes_the_order():
    far, near = ("8A", "2B"), ("8A", "8A")
    make = lambda k: [S("a", 120, 0.3, camelot=k[0], key_conf=0.5), S("b", 121, 0.6, camelot=k[1], key_conf=0.5)]
    assert order(make(far)) == order(make(near)) == ["a", "b"]
    cost = lambda k: plan_order(make(k), energy_shape="build")["reasons"]["set_cost"]
    assert cost(far) == cost(near)


# ---------------------------------------------------------------- words

def test_word_link_is_a_preference_and_absent_words_do_nothing(monkeypatch):
    plain = [S("x", 120, 0.50), S("y", 120, 0.50), S("z", 120, 0.50)]
    assert order(plain) == ["x", "y", "z"]         # no harmony, no track folder, no links read
    monkeypatch.setattr(sl, "word_linked", lambda a, b, memo=None: (a["id"], b["id"]) == ("x", "z"))
    plan = plan_order(plain, energy_shape="build")
    assert plan["order"].index("z") == plan["order"].index("x") + 1
    p = why(plan, "x", "z")
    assert term(p, "word_link")["cost"] < 0


def test_set_word_links_read_where_the_songs_leave_and_arrive(monkeypatch):
    import djai.lean.reason.words as w
    seen = {}

    def link(kind="same_word", trusted=True):
        return w.Link(kind, 0, 0, 99, 8, 10.0, 10.1, 0.1, trusted, "why", "hash")
    a = S("a", 120, 0.5, harmony={"track_dir": "ta", "exit_bar": 100, "exit_words": ["hash"]})
    b = S("b", 120, 0.5, harmony={"track_dir": "tb", "entry_bar": 8, "entry_words": ["hash"]})
    monkeypatch.setattr(w, "word_links", lambda x, y: seen.setdefault("args", (x, y)) and [link()])
    assert sl.word_linked(a, b) and seen["args"] == ("ta", "tb")
    monkeypatch.setattr(w, "word_links", lambda x, y: [link(trusted=False)])
    assert not sl.word_linked(a, b)                 # Whisper only or a rhyme: it says nothing


def test_a_word_link_never_buys_a_big_gap(monkeypatch):
    monkeypatch.setattr(sl, "word_linked", lambda a, b, memo=None: (a["id"], b["id"]) == ("a", "far"))
    songs = [S("a", 100, 0.5), S("b", 101, 0.5), S("far", 130, 0.5)]
    plan = plan_order(songs, energy_shape="build")
    assert sum(term(p, "tempo_step")["big_gap"] for p in plan["reasons"]["pairs"]) == 1
    assert plan["order"][:2] != ["a", "far"]


# ---------------------------------------------------------------- shape and roles

def test_shape_build_keeps_working_and_names_the_roles():
    songs = [S(f"s{i}", 118 + i, 0.3 + 0.08 * i) for i in range(5)]
    plan = plan_order(list(reversed(songs)), energy_shape="build")
    assert plan["order"] == [f"s{i}" for i in range(5)]
    assert list(plan["reasons"]["roles"].values()) == ["opening", "build", "build", "build", "peak"]


def test_peak_end_has_a_close_after_the_peak():
    songs = [S(f"s{i}", 118 + i, 0.3 + 0.08 * i) for i in range(5)]
    plan = plan_order(songs, energy_shape="peak_end")
    roles = plan["reasons"]["roles"]
    assert roles[plan["order"][-1]] == "close" and roles[plan["order"][-2]] == "peak"
    assert "as the close" in plan["reasons"]["pairs"][-1]["sentence"]


# ---------------------------------------------------------------- the output

def test_tied_order_stays_the_input_order_and_repeats_exactly():
    songs = [S(i, 120, 0.5, camelot="8A") for i in "dbca"]
    first = plan_order(songs, energy_shape="build")
    assert first["order"] == ["d", "b", "c", "a"]
    assert plan_order(songs, energy_shape="build")["reasons"] == first["reasons"]


def test_every_song_plays_and_every_pairing_says_why():
    songs = [S("a", 70, 0.9, harmony=harmony()), S("b", 200, 0.1, harmony=None), S("c", 120, 0.5, beats_per_bar=3),
             S("d", 90, 0.3, harmony=harmony(confidence=None)), S("e", 121, 0.6)]
    plan = plan_order(songs, energy_shape="build")
    why_all = plan["reasons"]
    assert sorted(plan["order"]) == ["a", "b", "c", "d", "e"] and plan["unplaced"] == []
    assert len(why_all["pairs"]) == 4
    for p in why_all["pairs"]:
        assert {t["name"] for t in p["terms"]} >= {"tempo_step", "chord_clash", "energy_role"}
        assert p["cost"] == pytest.approx(sum(t["cost"] for t in p["terms"]), abs=1e-6)
        assert p["sentence"].startswith(f"{p['from']} into {p['to']}: ") and p["sentence"].endswith(".")
        assert ". " not in p["sentence"] and "\n" not in p["sentence"]       # one sentence
    assert why_all["worst_pair"]["cost"] == max(p["cost"] for p in why_all["pairs"])
    json.dumps(why_all)                                 # the run manifest stores it


def test_every_term_has_a_source_and_a_written_reason():
    assert set(sl.RULES) == {"tempo_step", "chord_clash", "tuning", "energy_role", "word_link", "timbre"}
    assert all(len(r["source"]) > 20 and len(r["reason"]) > 20 for r in sl.RULES.values())


def test_set_cost_is_the_named_terms_and_nothing_hidden():
    songs = [S("a", 118, 0.3, harmony=harmony()), S("b", 121, 0.5, harmony=harmony(entry=G)), S("c", 124, 0.7, last_word="x"),
             S("d", 127, 0.8, first_word="x")]
    plan = plan_order(songs, energy_shape="build")
    r = plan["reasons"]
    assert r["set_cost"] == pytest.approx(r["opening"]["cost"] + sum(p["cost"] for p in r["pairs"]) + plan["running_penalty"], abs=0.02)


def test_avoiding_the_worst_pair_is_priced():
    songs = [S("a", 100, 0.3), S("b", 102, 0.4), S("c", 130, 0.5), S("d", 132, 0.6)]
    plan = plan_order(songs, energy_shape="build")
    w = plan["reasons"]["worst_pair"]
    note = next(n for n in plan["reasons"]["unavoidable"] if n.startswith(f"Avoiding {w['from']} into {w['to']}"))
    assert "more overall" in note and f"{w['from']} -> {w['to']}" not in note


def test_as_given_keeps_the_order_and_still_explains_it():
    songs = [S("z", 150, 0.9), S("a", 100, 0.2)]
    plan = plan_order(songs, energy_shape="as_given")
    assert plan["order"] == ["z", "a"] and plan["reasons"]["roles"] == {"z": "as given", "a": "as given"}
    assert plan["reasons"]["worst_pair"]["from"] == "z"


def test_one_song_has_no_pairs():
    plan = plan_order([S("only", 120, 0.5)], energy_shape="build")
    assert plan["order"] == ["only"] and plan["reasons"]["pairs"] == [] and plan["reasons"]["worst_pair"] is None


# ---------------------------------------------------------------- saved analysis

def _saved_track(tmp_path, chroma_pcs=C):
    t = tmp_path / "tracks" / "07"
    t.mkdir(parents=True)
    bars, bpb = 24, 4
    bar = _chroma(chroma_pcs, bpb).ravel().tolist()
    (t / "structure_features.json").write_text(json.dumps({
        "nbars": bars, "beats_per_bar": bpb, "downbeat_index": list(range(0, bars * bpb, bpb)), "chroma": [bar] * bars,
        "beat_db": {"other": [-10.0] * bars * bpb, "bass": [-10.0] * bars * bpb}}), encoding="utf-8")
    (t / "structure.json").write_text(json.dumps({
        "mix_chorus": {"start_bar": 16, "end_bar": 24}, "choruses": [{"start_bar": 4, "end_bar": 12, "confidence": 0.9},
                                                                       {"start_bar": 16, "end_bar": 24, "confidence": 0.5}]}), encoding="utf-8")
    return t


def test_saved_harmony_reads_chorus_two_and_the_songs_start(tmp_path):
    h = sl.saved_harmony(_saved_track(tmp_path))
    assert len(h["exit"]["states"]) == len(h["entry"]["states"]) == 32 and h["confidence"] == sl.CHORD_ROOT
    assert sl.chord_clash(S("a", 120, 0.5, harmony=h), S("b", 120, 0.5, harmony=h))["clash"] < sl.HIGH_CLASH
    assert (h["entry_bar"], h["exit_bar"]) == (4, 24)    # the song opens with chorus 1; chorus 2 ends the mix
    json.dumps(h)                                       # a profile is stored as JSON


@pytest.mark.parametrize("broken", ["structure.json", "structure_features.json"])
def test_missing_or_broken_saved_analysis_means_no_chords_not_a_failure(tmp_path, broken):
    t = _saved_track(tmp_path)
    (t / broken).write_text("{not json", encoding="utf-8")
    assert sl.saved_harmony(t) is None
    (t / broken).unlink()
    assert sl.saved_harmony(t) is None
