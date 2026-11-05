"""Synthetic tests for djai.lean.setplan (no audio files).

They establish software behaviour (Camelot arithmetic, key-profile correlation on
clean synthetic chords, BPM feasibility, ordering constraints), not how well the
key or energy heuristics match listeners on real recordings.
"""
import numpy as np
import pytest

from djai.lean.setplan import (bpm_feasible, bpm_gap, camelot_code, camelot_distance, pair_feasible,
                               camelot_relation, estimate_key, pair_cost, plan_order, transition_score)

SR = 22050
NOTE = {"C": 0, "C#": 1, "D": 2, "Eb": 3, "E": 4, "F": 5, "F#": 6, "G": 7, "Ab": 8, "A": 9,
        "Bb": 10, "B": 11}


def chord(names, seconds=1.0, octave=4, bass=None):
    t = np.arange(int(seconds * SR)) / SR
    y = np.zeros_like(t)
    notes = [12 * (octave + 1) + NOTE[n] for n in names]
    if bass:
        notes.append(12 * 3 + NOTE[bass])
    for m in notes:
        f = 440.0 * 2 ** ((m - 69) / 12)
        y += np.sin(2 * np.pi * f * t)
    env = np.minimum(1, np.minimum(t / 0.02, (seconds - t) / 0.05))
    return (y * env / len(notes)).astype(np.float32)


def progression(chords, repeats=3):
    return np.concatenate([chord(c, bass=c[0]) for c in chords] * repeats)


# ---------------------------------------------------------------- Camelot

@pytest.mark.parametrize("pc,mode,code", [
    (0, "major", "8B"), (9, "minor", "8A"), (7, "major", "9B"), (4, "minor", "9A"),
    (5, "major", "7B"), (2, "minor", "7A"), (11, "major", "1B"), (8, "minor", "1A"),
    (4, "major", "12B"), (1, "minor", "12A"), (6, "major", "2B"), (3, "minor", "2A"),
])
def test_camelot_mapping(pc, mode, code):
    assert camelot_code(pc, mode) == code


def test_camelot_distance_and_relation():
    assert camelot_distance("8A", "8A") == 0 and camelot_relation("8A", "8A") == "same"
    assert camelot_distance("8A", "9A") == 1 and camelot_relation("8A", "9A") == "adjacent"
    assert camelot_distance("8A", "8B") == 1 and camelot_relation("8A", "8B") == "relative"
    assert camelot_distance("12B", "1B") == 1                      # wraps round the wheel
    assert camelot_distance("8A", "9B") == 2 and camelot_relation("8A", "9B") == "diagonal"
    assert camelot_distance("1A", "7A") == 6
    assert camelot_distance("3A", "10B") == 6                      # 5 steps + letter
    assert camelot_relation("1A", "4A") == "clash+3"
    assert camelot_distance("5B", "7B") == camelot_distance("7B", "5B")


# ---------------------------------------------------------------- key

def test_key_c_major_I_IV_V_I():
    y = progression([("C", "E", "G"), ("F", "A", "C"), ("G", "B", "D"), ("C", "E", "G")])
    k = estimate_key(y, SR)
    assert (k["key"], k["camelot"]) == ("C major", "8B")
    assert k["confidence"] > 0


def test_key_a_minor_i_iv_V_i_from_stems_dict():
    y = progression([("A", "C", "E"), ("D", "F", "A"), ("E", "Ab", "B"), ("A", "C", "E")])
    # stereo stems at 44.1 kHz: estimate_key resamples and sums other + bass
    up = np.repeat(np.repeat(y, 2)[:, None], 2, axis=1)
    k = estimate_key({"other": up, "bass": 0.2 * up, "drums": np.zeros_like(up)}, 44100)
    assert (k["key"], k["camelot"]) == ("A minor", "8A")


def test_key_transposed_g_major():
    y = progression([("G", "B", "D"), ("C", "E", "G"), ("D", "F#", "A"), ("G", "B", "D")])
    assert estimate_key(y, SR)["camelot"] == "9B"


# ---------------------------------------------------------------- BPM

def test_half_double_on_now_that_the_mixer_renders_it():
    # mix.tempo_frames blends half/double pairs in the fast frame (test_lean_halftime)
    assert bpm_gap(83, 166) == (0, "double") and bpm_feasible(83, 166)
    assert bpm_gap(120, 124)[1] == "direct"


def test_bpm_feasibility_with_half_double(monkeypatch):
    import djai.lean.setplan as sp
    monkeypatch.setattr(sp, "ALLOW_HALF_DOUBLE", True)
    assert bpm_gap(120, 128) == (8, "direct") and bpm_feasible(120, 128)
    assert bpm_feasible(120, 130)                 # exactly 10 is allowed
    assert not bpm_feasible(120, 130.5)
    assert bpm_gap(83, 166) == (0, "double") and bpm_feasible(83, 166)
    assert bpm_gap(170, 86)[1] == "half" and bpm_feasible(170, 86)
    assert not bpm_feasible(85.7, 100)
    assert not bpm_feasible(60, 140)               # 120 vs 140 still 20 apart


def P(i, bpm, energy, camelot="8A", conf=0.1):
    return {"id": i, "title": i, "bpm": bpm, "energy": energy, "camelot": camelot,
            "key_conf": conf}


def test_transition_score_prefers_compatible_key_and_refuses_jump():
    a = P("a", 120, 0.5, "8A")
    good = transition_score(a, P("b", 122, 0.55, "9A"))
    clash = transition_score(a, P("c", 122, 0.55, "2B"))
    far = transition_score(a, P("d", 131, 0.55, "8A"))
    assert good["feasible"] and good["score"] > clash["score"]
    assert not far["feasible"] and far["score"] == float("-inf")
    up = transition_score(a, P("e", 120, 0.6))["score"]
    down = transition_score(a, P("f", 120, 0.4))["score"]
    assert up > down                                # build prefers a slightly higher next song


# ---------------------------------------------------------------- ordering

def _set():
    keys = ["8A", "3B", "11A", "5A", "8B", "1B", "6A"]
    bpms = [118, 121, 124, 119, 126, 122, 120]
    energies = [0.62, 0.21, 0.83, 0.40, 0.55, 0.30, 0.72]
    return [P(f"s{i}", b, e, k) for i, (b, e, k) in enumerate(zip(bpms, energies, keys))]


def test_build_order_energy_non_decreasing_and_highest_last():
    plan = plan_order(_set(), energy_shape="build")
    e = [t["energy_a"] for t in plan["transitions"]] + [plan["transitions"][-1]["energy_b"]]
    assert plan["feasible"] and len(plan["order"]) == 7
    assert all(b >= a for a, b in zip(e, e[1:]))
    assert plan["order"][-1] == "s2"


def test_descend_and_fixed_start_end():
    plan = plan_order(_set(), energy_shape="descend")
    assert plan["order"][0] == "s2" and plan["order"][-1] == "s1"
    plan = plan_order(_set(), energy_shape="build", start="s6", end="s3")
    assert plan["order"][0] == "s6" and plan["order"][-1] == "s3"
    assert all(t["feasible"] for t in plan["transitions"])


def test_peak_middle_puts_highest_inside():
    plan = plan_order(_set(), energy_shape="peak_middle")
    assert plan["order"].index("s2") not in (0, 6)


def test_every_song_plays_with_the_fewest_tempo_cuts(monkeypatch):
    """DJAI-064: a client's songs all play. Songs no blend can reach are joined by a
    tempo cut, as few as the songs allow, each reported with a client note."""
    import djai.lean.setplan as sp
    monkeypatch.setattr(sp, "ALLOW_HALF_DOUBLE", True)
    songs = [P("a", 100, 0.2), P("b", 104, 0.4), P("c", 109, 0.6), P("d", 140, 0.9),
             P("e", 70, 0.1)]                       # 70 = half of 140 -> compatible with d only
    plan = plan_order(songs, energy_shape="build")
    assert sorted(plan["order"]) == ["a", "b", "c", "d", "e"] and plan["unplaced"] == []
    assert plan["breaks"] == 1 and plan["transition_types"] == {"blend": 3, "tempo_cut": 1}
    (cut,) = plan["tempo_cuts"]
    assert cut["transition"] == "tempo_cut" and cut["bpm_gap"] > 10
    # d and e stay together (their half/double blend), the cut joins the two chains
    o = plan["order"]
    assert abs(o.index("d") - o.index("e")) == 1
    kinds = [t["transition"] for t in plan["transitions"]]
    assert kinds.count("tempo_cut") == 1
    assert all(t["feasible"] == (t["transition"] == "blend") for t in plan["transitions"])
    assert plan["client_notes"] and "too far apart in tempo" in plan["client_notes"][0]
    assert sorted(map(sorted, plan["segments"])) == [["a", "b", "c"], ["d", "e"]]
    # legacy: only the longest blendable chain, the rest reported unplaced
    legacy = plan_order(songs, energy_shape="build", require_feasible=True)
    assert legacy["order"] == ["a", "b", "c"]
    reasons = {u["id"]: u["reason"] for u in legacy["unplaced"]}
    assert set(reasons) == {"d", "e"} and "outside the chosen chain" in reasons["d"]
    assert any("not in the mix" in n for n in legacy["client_notes"])


def test_tempo_cuts_are_minimised_not_spread():
    # three tempo islands: 2 cuts are needed and never more, whatever the energy shape
    songs = [P("a", 90, 0.2), P("b", 95, 0.5), P("c", 128, 0.6), P("d", 132, 0.7),
             P("e", 155, 0.9), P("f", 150, 0.8)]
    for shape in ("build", "descend", "peak_middle"):
        plan = plan_order(songs, energy_shape=shape)
        assert len(plan["order"]) == 6 and plan["breaks"] == 2, shape
        assert len(plan["tempo_cuts"]) == 2


def test_isolated_song_reason_and_as_given():
    songs = [P("a", 100, 0.2), P("b", 105, 0.4), P("z", 150, 0.9)]
    plan = plan_order(songs, energy_shape="build")
    assert plan["order"][-1] == "z" and plan["unplaced"] == []      # the peak closes, after a cut
    (c,) = plan["tempo_cuts"]
    assert c["to"] == "z" and "no blend within 10 BPM" in c["reason"]
    legacy = plan_order(songs, energy_shape="build", require_feasible=True)
    (u,) = legacy["unplaced"]
    assert u["id"] == "z" and u["reason"].startswith("no song within 10 BPM")
    given = plan_order([songs[1], songs[0]], energy_shape="as_given")
    assert given["order"] == ["b", "a"]


def test_local_search_path_for_large_sets_is_feasible_and_deterministic():
    rng = np.random.default_rng(3)
    codes = [f"{n}{l}" for n in range(1, 13) for l in "AB"]
    songs = [P(f"t{i:02d}", float(b), float(e), codes[int(c)])
             for i, (b, e, c) in enumerate(zip(rng.uniform(110, 126, 15), rng.uniform(0, 1, 15),
                                               rng.integers(0, 24, 15)))]
    p1 = plan_order(songs, energy_shape="build", start="t04")
    p2 = plan_order(songs, energy_shape="build", start="t04")
    assert p1["order"] == p2["order"] and p1["method"].startswith("greedy+beam")
    assert p1["order"][0] == "t04" and len(p1["order"]) == 15
    assert all(t["feasible"] for t in p1["transitions"])
    e = [s["energy"] for s in sorted(songs, key=lambda s: p1["order"].index(s["id"]))][1:]
    assert np.corrcoef(np.arange(len(e)), e)[0, 1] > 0.9      # broadly building


def test_cross_meter_join_is_planned_as_the_tempo_cut_the_mix_makes():
    # mix.tempo_frames cuts a 4/4 -> 3/4 join whatever the tempo: the planner must agree
    four, waltz = P("f", 120, 0.5), {**P("w", 122, 0.6), "beats_per_bar": 3}
    assert not pair_feasible(four, waltz) and not pair_feasible(waltz, four)
    assert pair_feasible(four, P("g", 122, 0.6))
    t = transition_score(four, waltz)
    assert not t["feasible"] and t["score"] == -float("inf") and t["bpm_gap"] == 2
    plan = plan_order([four, waltz], energy_shape="as_given")
    assert plan["breaks"] == 1 and plan["transition_types"] == {"blend": 0, "tempo_cut": 1}
    (c,) = plan["tempo_cuts"]
    assert "meters" in c["reason"] and "beats per bar" in c["note"]
    # a far tempo cut still explains the tempo
    far = plan_order([P("a", 100, 0.2), P("z", 150, 0.9)], energy_shape="as_given")["tempo_cuts"][0]
    assert "no blend within 10 BPM" in far["reason"] and "too far apart" in far["note"]


def test_build_prefers_a_flatter_trend_over_a_calm_song_right_after_a_peak():
    # DJAI-071: the 10-song set's energies and tempos (no keys). Three tempo islands, so 2 cuts
    # whatever the order; 35 (0.82) must not sit straight before 40 (0.59) when 40 can lead into it
    data = {"34": (95.0, 0.653), "37": (97.0, 0.677), "36": (100.0, 0.582), "35": (108.0, 0.816),
            "40": (100.0, 0.585), "31": (90.0, 0.738), "39": (82.0, 0.679), "33": (128.0, 0.717),
            "38": (70.0, 0.748), "32": (148.0, 1.0)}
    plan = plan_order([P(i, b, e) for i, (b, e) in data.items()], energy_shape="build")
    assert plan["breaks"] == 2
    e = [data[i][1] for i in plan["order"]]
    assert max(a - b for a, b in zip(e, e[1:])) <= 0.15 + 1e-9


def test_no_code_defaults_to_a_machine_path():
    from pathlib import Path

    import djai.lean as lean
    root = Path(lean.__file__).parent
    assert not [str(f) for f in root.rglob("*.py") if "/home/claude" in f.read_text(encoding="utf-8")]


def test_work_directory_must_be_given(capsys):
    import djai.lean.energy as en
    import djai.lean.setplan as sp
    with pytest.raises(SystemExit):
        sp.main([])
    assert "--work" in capsys.readouterr().err
    for fn in (sp.song_profile, en.song_features, en.song_energy):
        with pytest.raises(TypeError, match="work_dir"):
            fn("01")


# ---------------------------------------------------------------- the order hears the clash
def _trio_set():
    """A tempo chain whose build order runs through one pair that rubs, with a neighbour the same tempo and energy that doesn't."""
    return [P("a", 100, 0.30), P("b", 102, 0.40), P("c", 104, 0.41), P("d", 106, 0.60)]


def _rub(pairs: dict) -> dict:
    ids = "abcd"
    return {x: {y: pairs.get(x + y, 30.0) for y in ids if y != x} for x in ids}


def test_clash_reorders_when_the_energy_barely_cares():
    plain = plan_order(_trio_set(), energy_shape="build")
    assert plain["order"] == ["a", "b", "c", "d"]
    plan = plan_order(_trio_set(), energy_shape="build", clash=_rub({"ab": 75.0, "bc": 75.0}))
    assert plan["order"] == ["a", "c", "b", "d"]
    cost = plan["order_cost"]
    assert cost["without_clash"]["order"] == plain["order"] and cost["with_clash"]["clash_per_join"][0] == 30.0


def test_clash_never_drops_a_song_or_adds_a_tempo_cut():
    songs = [P("a", 100, 0.3), P("b", 104, 0.4), P("c", 140, 0.5), P("d", 144, 0.6)]
    clash = {x: {y: (80.0 if x + y in ("ab", "cd") else 30.0) for y in "abcd" if y != x} for x in "abcd"}
    plan = plan_order(songs, energy_shape="build", clash=clash)
    assert sorted(plan["order"]) == ["a", "b", "c", "d"] and plan["breaks"] == 1      # a clash is a score, the BPM limit still rules


def test_a_clash_is_not_fixed_by_a_bigger_jump_for_nothing():
    a, b, c = P("a", 100, 0.5), P("b", 106, 0.5), P("c", 140, 0.5)
    assert pair_cost(a, b, {"a": {"b": 40.0}}) == 0.0
    assert pair_cost(a, c, {"a": {"c": 40.0}}) > pair_cost(a, b, {"a": {"b": 40.0}})
    assert pair_cost(a, b, None) == 0.0
    assert pair_cost(a, b, {"a": {"b": 70.0}}) > pair_cost(a, b, {"a": {"b": 50.0}}) * 4     # the worst join weighs most


def test_last_song_may_step_down_only_with_the_clash_matrix():
    songs = [P("a", 100, 0.3), P("b", 102, 0.5), P("c", 104, 0.95), P("d", 106, 0.6)]
    assert plan_order(songs, energy_shape="build")["order"][-1] == "c"
    worst = _rub({"bd": 90.0, "ad": 90.0, "dc": 90.0})
    assert plan_order(songs, energy_shape="build", clash=worst)["order"][-1] == "d"


def test_as_given_keeps_its_order_with_a_matrix():
    plan = plan_order(_trio_set(), energy_shape="as_given", clash=_rub({"ab": 90.0}))
    assert plan["order"] == ["a", "b", "c", "d"] and "order_cost" not in plan
