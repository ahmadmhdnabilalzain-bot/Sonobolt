"""Known lines timed by two made-up witnesses (DJAI-569)."""
import numpy as np

from djai.lean.structure.acoustic import RATE, Emissions, silence_gate
from djai.lean.structure import place as module
from djai.lean.structure.ctc_decode import JUMP_COST, decode
from djai.lean.structure.place import Witness, _spelled, certainty, place

VOCABULARY = {c: i for i, c in enumerate(" abcdefgh", start=1)}
COLUMN = {c: i for i, c in enumerate(" abcdefgh", start=1)}


def witness(sung: str, hold: int = 3) -> Witness:
    """``sung``: characters and spaces as heard, ``.`` a rest. One column per character, the blank first."""
    frames = []
    for ch in sung:
        frames += [0] * 40 if ch == "." else [COLUMN[ch]] * hold + [0]
    p = np.full((len(frames), len(COLUMN) + 2), 1e-4)
    p[np.arange(len(frames)), frames] = 1.0
    return Witness(Emissions(np.log(p / p.sum(1, keepdims=True)), COLUMN), VOCABULARY)


TEXT = ["Abc, de!", "fgh ab", "..."]


def test_lines_and_words_get_times_and_agreement_makes_them_sure():
    a = witness(".abc de.fgh ab.")
    got = place(TEXT, [a, a])
    assert [(x.line, x.certainty) for x in got] == [(0, "sure"), (1, "sure")]
    assert [w for w, _, _ in got[0].words] == [0, 1]
    assert got[0].start_s == 40 * 0.02 and got[0].words[0][1] == got[0].start_s
    assert got[0].words[1][1] > got[0].words[0][2] - 0.001


def test_one_witness_is_never_sure():
    assert {x.certainty for x in place(TEXT, [witness(".abc de.fgh ab.")])} == {"unsure"}


def test_grades_follow_how_far_apart_the_witnesses_are():
    others = [[("abc", 10.08), ("def", 30.0)]]
    assert certainty(10.0, "abc", others) == "sure"
    assert certainty(9.7, "abc", others) == "likely"
    assert certainty(8.0, "abc", others) == "unsure"
    assert certainty(30.0, "xyz", others) == "unsure"


def test_the_gate_marks_characters_down_in_silence_only():
    wave = np.concatenate([np.zeros(RATE, np.float32), np.full(RATE, 0.5, np.float32)])
    em = Emissions(np.zeros((100, 3), np.float32), {"a": 1})
    got = silence_gate(em, wave).logp
    assert (got[:50, 1:] == -10).all() and (got[50:] == 0).all() and (got[:, 0] == 0).all()
    assert (em.logp == 0).all()


def test_what_a_second_look_finds_counts_only_when_confirmed(monkeypatch):
    lines = ["abc de", "fgh ab", "cab fed", "bad cafe"]
    heard = witness(".abc de.fgh ab......cab fed.bad cafe.")
    partly = witness(".abc de.fgh ab." + "." * 8)

    def first_look_sees_nothing(logp, ids, **kw):     # so that everything comes from searching the stretches again
        return decode(logp, ids, **kw) if kw.get("open_ends") else []

    monkeypatch.setattr(module, "decode", first_look_sees_nothing)
    got = place(lines, [heard, heard])
    assert [x.line for x in got] == [0, 1, 2, 3] and all(x.certainty == "sure" for x in got)
    assert [x.line for x in place(lines, [heard, partly])] == [0, 1]
    assert place(lines, [heard]) == []                       # one witness gets no second look


def test_a_stretch_with_nothing_of_the_text_in_it_gets_no_line():
    silent = witness("......" * 3)
    ids = [s.ids for s in _spelled(["abc de", "fgh ab"], silent)]
    assert decode(silent.emissions.logp, ids, jump_penalty=JUMP_COST, open_ends=True) == []
