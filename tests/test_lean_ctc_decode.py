"""The line decoder on made-up probability tables (DJAI-569)."""
import numpy as np
import pytest

from djai.lean.structure.ctc_decode import decode

A, B, C, D, E, F = 1, 2, 3, 4, 5, 6
LINES = [[A, B], [C, D], [E, F]]


def table(sung: str, symbols: int = 8, hold: int = 3, rest: int = 4):
    """``sung``: one letter a character (a = 1), ``.`` a rest. Returns log probabilities and each letter's first frame."""
    frames, starts = [], []
    for ch in sung:
        if ch == ".":
            frames += [0] * rest
        else:
            starts.append(len(frames))
            frames += [ord(ch) - ord("a") + 1] * hold + [0]
    p = np.full((len(frames), symbols), 1e-4)
    p[np.arange(len(frames)), frames] = 1.0
    return np.log(p / p.sum(1, keepdims=True)), starts


def test_in_order():
    logp, starts = table(".ab..cd..ef.")
    got = decode(logp, LINES)
    assert [p.line for p in got] == [0, 1, 2]
    assert [t[0] for p in got for t in p.tokens] == starts
    assert min(p.score for p in got) > -0.01


def test_a_repeated_line_is_found_twice():
    logp, starts = table(".ab.cd.cd.ef.")
    got = decode(logp, LINES, jump_penalty=3.0)
    assert [p.line for p in got] == [0, 1, 1, 2]
    assert [p.start for p in got] == starts[0::2]


def test_a_missing_line_is_left_out():
    logp, _ = table(".ab.....ef.")
    assert [p.line for p in decode(logp, LINES, jump_penalty=3.0)] == [0, 2]


def test_a_recording_that_starts_in_the_middle_and_stops_early():
    logp, _ = table(".cd.")
    assert [p.line for p in decode(logp, LINES, jump_penalty=3.0)] == [1]


def test_singing_that_is_not_in_the_text_goes_to_the_filler():
    logp, starts = table(".ab.gggg.cd.")
    got = decode(logp, LINES[:2], jump_penalty=3.0)
    assert [p.line for p in got] == [0, 1]
    assert got[1].start == starts[6]


def test_a_doubled_character_needs_the_blank_between():
    logp, starts = table(".aa.")
    got = decode(logp, [[A, A]])
    assert [t[0] for t in got[0].tokens] == starts


@pytest.mark.parametrize("lines", [[], [[]], [[A] * 500]])
def test_nothing_to_place(lines):
    logp, _ = table(".ab.")
    assert decode(logp, lines) == []


def faint(sung: str, peak: float = 0.2):
    """Like ``table`` but every character is heard weakly: the blank stays likeliest throughout."""
    logp, starts = table(sung)
    p = np.exp(logp)
    loud = p.argmax(1) != 0
    p[loud, p[loud].argmax(1)] = peak
    p[loud, 0] = 1 - peak
    return np.log(p / p.sum(1, keepdims=True)), starts


def test_a_faint_repeat_needs_the_blank_marked_down():
    logp, starts = faint(".ab.cd.cd.ef.")
    assert [p.line for p in decode(logp, LINES, jump_penalty=3.0)] == [0, 1, 1, 2]
    assert [p.line for p in decode(logp, LINES, jump_penalty=3.0, blank_bias=0.0)] != [0, 1, 1, 2]


def test_faint_lines_are_kept_but_cut_ones_left_out():
    logp, _ = faint(".ab.....ef.")
    assert [p.line for p in decode(logp, LINES, jump_penalty=3.0)] == [0, 2]
