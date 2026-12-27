"""The scorer of the section finder: the measures as ``mir_eval`` defines them, "not sure" counted apart."""
from __future__ import annotations

import json
import random

import pytest

from tools.analysis import sections_score as ss
from tools.analysis.labels import LabelError

SONG = [(0.0, 10.0, "intro"), (10.0, 30.0, "verse"), (30.0, 50.0, "chorus"), (50.0, 70.0, "verse"), (70.0, 90.0, "chorus")]


def test_the_truth_itself_scores_one_everywhere():
    got = ss.score_song(SONG, SONG)
    assert all(v == pytest.approx(1.0) for v in got.values())


def test_boundaries_count_within_their_window_and_trim_drops_the_two_ends():
    late = [(0.0, 11.0, "intro"), (11.0, 31.0, "verse"), (31.0, 51.0, "chorus"), (51.0, 71.0, "verse"), (71.0, 90.0, "chorus")]
    got = ss.score_song(SONG, late)
    assert got["hr05"] == pytest.approx(2 / 6) and got["hr05_trim"] == 0.0 and got["hr3_trim"] == 1.0


def test_names_swapped_keep_the_grouping_and_the_kind_table_says_so():
    swap = {"verse": "chorus", "chorus": "verse"}
    wrong = [(s, e, swap.get(x, x)) for s, e, x in SONG]
    assert ss.score_song(SONG, wrong)["pwf"] == pytest.approx(1.0)
    table = ss.summary([ss.score_song(SONG, wrong)], [ss.kind_counts(SONG, wrong)])["kinds"]
    assert table["chorus"]["precision"] == 0.0 and table["chorus"]["may_name"] is False and table["intro"]["may_name"]


def test_not_sure_is_no_wrong_name_and_is_counted_apart():
    reply = [(0.0, 10.0, "intro"), (10.0, 30.0, "not_sure"), (30.0, 50.0, "chorus"), (50.0, 70.0, "not_sure"),
             (70.0, 90.0, "chorus")]
    s = ss.summary([ss.score_song(SONG, reply)], [ss.kind_counts(SONG, reply)])
    assert s["kinds"]["verse"] == {"seconds": 40.0, "precision": None, "recall": 0.0, "not_sure": 1.0, "may_name": False}
    assert s["kinds"]["chorus"]["precision"] == 1.0 and s["not_sure_share"] == pytest.approx(40 / 90, abs=0.002)
    assert s["pwf"] < 1.0                                   # the two unsure verses are not grouped together


def test_an_unnamed_part_that_returns_keeps_its_grouping():
    reply = [(s, e, f"not_sure:{x[0]}") for s, e, x in SONG]
    s = ss.summary([ss.score_song(SONG, reply)], [ss.kind_counts(SONG, reply)])
    assert s["pwf"] == pytest.approx(1.0) and s["not_sure_share"] == 1.0 and s["kinds"]["verse"]["recall"] == 0.0


def test_an_answer_is_cut_or_filled_to_the_songs_length():
    assert ss.fit([(5.0, "verse")], 20.0) == [(0.0, 5.0, "not_sure"), (5.0, 20.0, "verse")]
    assert ss.fit([(0.0, "verse"), (30.0, "chorus")], 20.0) == [(0.0, 20.0, "verse")]
    assert ss.fit([(0.0, "verse"), (12.0, "end")], 20.0) == [(0.0, 12.0, "verse"), (12.0, 20.0, "not_sure")]
    assert ss.fit([], 20.0) == [(0.0, 20.0, "not_sure")]


def _files(tmp_path, answers):
    truth = tmp_path / "truth"
    truth.mkdir()
    rows = "".join(f"{sid},{s},{label}\n" for sid in ("a", "b") for s, _, label in SONG) + "a,90,end\nb,1:30,end\n"
    (truth / "sections.csv").write_text("track_id,start_s,label\n" + rows, encoding="utf-8")
    (truth / "songs.csv").write_text("track_id,language,half\na,ar,dev\nb,en,heldout\n", encoding="utf-8")
    path = tmp_path / "answers.csv"
    path.write_text("track_id,start_s,label\n" + answers, encoding="utf-8")
    return truth, path


def test_the_halves_are_apart_and_the_held_out_one_lists_no_song(tmp_path, capsys):
    full = "".join(f"a,{s},{label}\n" for s, _, label in SONG)
    truth, answers = _files(tmp_path, full)
    dev = ss.evaluate(truth, answers, "dev")
    assert (dev["all"]["songs"], dev["all"]["hr05"], list(dev["songs"]), list(dev["by_language"])) == (1, 1.0, ["a"], ["ar"])
    assert all(dev["all"]["pass"].values())
    held = ss.evaluate(truth, answers, "heldout")
    assert "songs" not in held and held["missing"] == 1 and held["all"]["not_sure_share"] == 1.0
    out = tmp_path / "r.json"
    assert ss.main(["--truth", str(truth), "--answers", str(answers), "--half", "all", "--out", str(out)]) == 0
    printed = capsys.readouterr().out
    assert "language en" in printed and "PASS" in printed and "songs" not in json.loads(out.read_text())


@pytest.mark.parametrize("sections, says", [("a,0,verse\n", "end"), ("a,0,hook\na,9,end\n", "label"),
                                            ("a,0,not_sure\na,9,end\n", "label"), ("a,0,verse:a\na,9,end\n", "label"), ("a,0,verse\na,0,chorus\na,9,end\n", "one time")])
def test_truth_that_cannot_be_used_is_refused(tmp_path, sections, says):
    (tmp_path / "sections.csv").write_text("track_id,start_s,label\n" + sections, encoding="utf-8")
    (tmp_path / "answers.csv").write_text("track_id,start_s,label\n", encoding="utf-8")
    with pytest.raises(LabelError, match=says):
        ss.evaluate(tmp_path, tmp_path / "answers.csv")


def test_the_measures_agree_with_mir_eval():
    segment = pytest.importorskip("mir_eval").segment
    np = pytest.importorskip("numpy")
    rng = random.Random(3)

    def made():
        cuts = [0.0, *sorted(round(rng.uniform(1, 119), 2) for _ in range(rng.randint(2, 9))), 120.0]
        return [(a, b, rng.choice(["verse", "chorus", "intro", "bridge"])) for a, b in zip(cuts, cuts[1:]) if b > a]

    for _ in range(20):
        ref, est = made(), made()
        ri, rl = np.array([r[:2] for r in ref]), [r[2] for r in ref]
        ei, el = np.array([r[:2] for r in est]), [r[2] for r in est]
        got = ss.score_song(ref, est)
        assert got["hr05"] == pytest.approx(segment.detection(ri, ei, window=0.5)[2], abs=1e-6)
        assert got["hr3_trim"] == pytest.approx(segment.detection(ri, ei, window=3.0, trim=True)[2], abs=1e-6)
        assert got["pwf"] == pytest.approx(segment.pairwise(ri, rl, ei, el)[2], abs=2e-3)
        assert got["sf"] == pytest.approx(segment.nce(ri, rl, ei, el)[2], abs=3e-3)
