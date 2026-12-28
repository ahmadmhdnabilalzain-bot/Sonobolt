"""One passage at a time, beside the reference, before he may sign (DJAI-643).

Model, ears and most sounds are stand-ins: this shows what is asked, what counts and when a mix is signed, not that an ear hears well.
"""
from __future__ import annotations

import json

import numpy as np
import pytest

pytest.importorskip("librosa")
sf = pytest.importorskip("soundfile")

from djai.lean import knowledge, reviewer  # noqa: E402
from djai.lean.booth import beside, dj, joins  # noqa: E402
from test_lean_booth_run import decks  # noqa: E402, F401  (fixture)

RATE = 8000
ENTRY = knowledge.pool()[0].id
MINE, THEIRS = (np.sin(2 * np.pi * f * np.arange(4 * RATE) / RATE).astype(np.float32) * 0.3 for f in (110, 990))


def _ear(*worse):
    """An ear that gives these answers in turn: "mine" and "theirs" by what it hears, 1, 2 or 0 whatever it hears."""
    said, left = [], list(worse)

    def ask(wav, prompt, read):
        import io
        x, rate = sf.read(io.BytesIO(wav), dtype="float32")
        first = np.abs(np.fft.rfft(x[:2 * rate]))
        mine_at = 1 if np.argmax(first) / 2 < 500 else 2
        said.append((mine_at, prompt))
        w = left.pop(0) if left else "theirs"
        w = {"mine": mine_at, "theirs": 3 - mine_at}.get(w, w)
        return {"heard": {"1": "a tone", "2": "a tone"}, "worse": w, "why": [{"at_s": 1.5, "what": f"recording {w} stumbles"}] if w else []}, 1
    return ask, said


@pytest.mark.parametrize("answers, worse, holds", [(("mine", "mine"), "yours", False), (("theirs", "theirs"), "reference", True),
                                                   ((0, 0), "same", True), ((1, 1), "not sure", False), ((2, 2), "not sure", False),
                                                   ((0, "theirs"), "not sure", False)])
def test_only_what_is_said_in_both_orders_counts(answers, worse, holds):
    ask, said = _ear(*answers)
    got = beside.compare("opening", MINE, THEIRS, RATE, ask)
    assert (got["worse"], beside.holds(got), got["requests"]) == (worse, holds, 2)
    assert [at for at, _ in said] == [1, 2]
    assert beside.WORSE[worse] in got["text"]


def test_the_ear_is_not_told_which_is_whose_and_the_dj_is():
    ask, said = _ear("mine", "mine")
    got = beside.compare("opening", MINE, THEIRS, RATE, ask)
    assert not any(word in prompt.lower() for _, prompt in said for word in ("reference", "professional", "yours"))
    assert [w["what"] for w in got["why"]] == ["yours stumbles"] * 2 and "at 1.5 s: yours stumbles" in got["text"]


@pytest.mark.parametrize("answer", [{}, {"heard": {"1": "x"}, "worse": 0}, {"heard": {"1": "x", "2": "y"}, "worse": 3},
                                    {"heard": {"1": "x", "2": "y"}, "worse": True, "why": [{"what": "z"}]},
                                    {"heard": {"1": "x", "2": "y"}, "worse": 1, "why": []}])
def test_an_answer_without_listening_a_choice_or_a_reason_is_none(answer):
    with pytest.raises(reviewer.NotHeard):
        beside.compare("opening", MINE, THEIRS, RATE, lambda *_: (answer, 1))


def test_the_figures_show_the_beat_going_away_and_coming_back():
    x = MINE.copy()
    x[int(1.5 * RATE):3 * RATE] *= 0.01
    level = [round(row[0]) for row in beside.course(x, RATE)]
    assert level[0] == level[-1] == 0 and max(level[3:6]) <= -39
    assert "not aim at the numbers" in beside.figures(x, THEIRS, RATE)


def test_the_reference_is_read_only_from_outside_a_repository(tmp_path):
    sf.write(tmp_path / "x.wav", np.stack([THEIRS, THEIRS], 1), RATE)
    (tmp_path / "passages.json").write_text(json.dumps({"file": "x.wav", "passages": [{"kind": "ending", "from_s": 1, "to_s": 3}]}))
    got, rate = beside.load(tmp_path)
    assert rate == RATE and [len(x) for x in got["ending"]] == [2 * RATE]
    (tmp_path / ".git").mkdir()
    with pytest.raises(ValueError, match="private"):
        beside.load(tmp_path)


# --------------------------------------------------------------------------- one passage at a time
def _hand_in(kind, first, to, last=False, content=True, name="v1", entries=(ENTRY,)):
    score = {"bars": to - 1, "tempo": [[1, 120]], "plays": [], "name": name}
    return json.dumps({"score": score, "passage": {"kind": kind, "from": first, "to": to, "last": last}, "content": content, "needs": [],
                       "decisions": [{"what": "x", "because": "y", "entries": list(entries)}]})


@pytest.fixture
def booth(tmp_path, monkeypatch):
    monkeypatch.setattr(dj, "songs_text", lambda folder: "THE SONGS")

    def work(answers, ears=(), fine=lambda score, a, b: True, status=0, sound=lambda score: MINE, **kw):
        asked, left, whole = [], list(answers), []

        def ask(before, question):
            asked.append((before, question))
            return left.pop(0) if left else "I give up"

        def play(score, songs, a, b, cache):
            ok = fine(score, a, b)
            return joins.Played(ok, "ALL PASSED" if ok else "FAILED hole", sound(score)[:(b - a) * RATE // 4], RATE)

        def run(score, songs, out):
            whole.append(score)
            out.mkdir()
            (out / "receipt.json").write_text(json.dumps({"measured": []}))
            return status
        ear, said = _ear(*ears)
        made = joins.work("a mix", tmp_path, tmp_path / "out", ask, ({k: [THEIRS] for k in beside.KINDS}, RATE), listen=ear,
                          play=play, whole=run, **{"tries": 3, **kw})
        return made, asked, said, whole
    return work


def test_signed_when_every_passage_held_and_only_then_the_whole_is_played(booth, tmp_path):
    made, asked, said, whole = booth([_hand_in("opening", 1, 5), _hand_in("change", 4, 9), _hand_in("ending", 9, 13, last=True)])
    assert made["signed"] and [p["kind"] for p in made["held"]] == ["opening", "change", "ending"]
    assert len(said) == 6 and len(whole) == 1 and (tmp_path / "out" / "signed" / "receipt.json").is_file()
    assert "opening bars 1 to 5; change bars 4 to 9" in asked[2][1]
    assert joins.WAY in asked[0][0] and dj.ANSWER not in asked[0][0]


def test_he_stays_on_a_passage_that_is_the_worse_one_and_is_told_why(booth, tmp_path):
    made, asked, said, whole = booth([_hand_in("opening", 1, 5)] * 3, ears=["mine"] * 6)
    assert not made["signed"] and not made["held"] and not whole and len(said) == 6
    assert "YOURS IS WORSE" in asked[1][1] and "yours stumbles" in asked[1][1] and "Nothing holds yet" in asked[1][1]
    assert not (tmp_path / "out" / "signed").exists() and not list((tmp_path / "out").glob("**/*.wav"))


@pytest.mark.parametrize("answer, kw", [(_hand_in("opening", 1, 5), {"fine": lambda *_: False}), (_hand_in("opening", 1, 5, content=False), {}),
                                        (_hand_in("opening", 1, 5, entries=("made.up",)), {}), (_hand_in("opening", 2, 5), {})],
                         ids=["a check failed", "he is not content", "an entry that does not exist", "a bar left out"])
def test_his_ears_are_not_spent_before_the_rest_is_in_order(booth, answer, kw):
    made, _, said, _ = booth([answer] * 3, **kw)
    assert not made["held"] and not said


def test_what_holds_may_not_change(booth):
    first, second = _hand_in("opening", 1, 5), _hand_in("change", 5, 9, last=True, name="v2")
    made, asked, _, _ = booth([first] + [second] * 3, sound=lambda s: MINE if s["name"] == "v1" else 0.5 * MINE)
    assert not made["signed"] and len(made["held"]) == 1 and "bars 1 to 5 hold already and sound different now" in asked[2][1]


def test_a_mix_whose_whole_fails_is_not_signed(booth, tmp_path):
    made, *_ = booth([_hand_in("opening", 1, 5, last=True)] * 3, status=2)
    assert not made["signed"] and not made["held"] and not (tmp_path / "out" / "signed").exists() and not (tmp_path / "out" / "trial").exists()


def test_when_no_comparison_is_left_nothing_more_holds(booth):
    made, asked, said, _ = booth([_hand_in("opening", 1, 5)] + [_hand_in("change", 5, 9)] * 3, comparisons=1)
    assert len(made["held"]) == 1 and len(said) == 2 and "no comparison is left" in asked[2][1]


def test_the_real_booth_plays_a_passage_and_the_same_bars_stay_the_same(decks, tmp_path):  # noqa: F811
    short = {"bars": 4, "tempo": [[1, 120]], "plays": [{"id": "a", "song": "01", "from": 1, "at": 1, "bars": 4}]}
    longer = {**short, "bars": 8, "plays": [*short["plays"], {"id": "b", "song": "02", "from": 1, "at": 5, "bars": 4}]}
    louder = {**longer, "plays": [{**longer["plays"][0], "trim_db": -3}, longer["plays"][1]]}
    one, two, three = (joins.play_bars(s, decks, 1, 5, tmp_path / "cache") for s in (short, longer, louder))
    assert one.rate and len(one.audio) and "VERDICT" in one.text
    assert not joins.changed(one.audio, two.audio) and joins.changed(one.audio, three.audio)


def test_a_change_that_is_wrong_on_paper_is_not_played(booth, monkeypatch):
    fact = {"into": "b", "out_of": "a", "at": 5, "songs": ["01", "02"], "tuning": 35.0, "key_now": 0.0, "keys": ["5A", "5B"], "wheel": 1, "notes": None,
            "bpm": [120, 120], "mix_bpm": 120, "speed": [0, 0], "rhythm": ["not known"] * 2, "metre": ["4/4"] * 2,
            "language": [("English", "noted")] * 2}
    monkeypatch.setattr(joins.preflight, "changes", lambda score, songs, first=1, to=99: [fact] if first <= 5 < to else [])
    played = []
    made, asked, said, _ = booth([_hand_in("opening", 1, 5)] + [_hand_in("change", 5, 9)] * 3,
                                 fine=lambda s, a, b: played.append((a, b)) or True)
    assert len(made["held"]) == 1 and len(said) == 2 and set(played) == {(1, 5)}
    assert "NOT TRIED" in asked[2][1] and "35 cents above" in asked[2][1]
