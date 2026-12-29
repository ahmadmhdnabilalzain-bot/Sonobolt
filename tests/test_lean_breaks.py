"""The two Khaleeji rules as evidence, on made-up parts (DJAI-668)."""
import numpy as np

from djai.lean.structure import breaks, naming
from djai.lean.structure.borders import Music
from djai.lean.structure.parts import Grid, Line, Part

GRID = Grid(0.0, 120.0, 64)            # a bar is 2 s
VERSE, CHORUS = naming.KINDS.index("verse"), breaks.CHORUS


def part(a, b, lines=()):
    return Part("verse", a, b, tuple(lines), None, "likely")


def chances(*rows):
    out = np.full((len(rows), len(naming.KINDS)), 1e-6)
    for i, (verse, chorus) in enumerate(rows):
        out[i, VERSE], out[i, CHORUS] = verse, chorus
    return out / out.sum(axis=1, keepdims=True)


def test_a_part_that_runs_into_a_break_leans_to_chorus_and_the_end_is_no_break():
    parts = [part(0, 8, [0]), part(8, 12), part(12, 20, [1]), part(20, 28)]
    assert breaks.before_break(parts, 0) and not breaks.before_break(parts, 2) and not breaks.before_break(parts, 1)
    got = breaks.weigh(parts, chances((0.6, 0.4), (0.5, 0.5), (0.6, 0.4), (0.5, 0.5)))
    assert got[0].argmax() == CHORUS and got[2].argmax() == VERSE
    assert breaks.weigh(parts, chances((0.9, 0.1), (0, 1), (1, 0), (0, 1)))[0].argmax() == VERSE      # evidence, not law


def test_a_short_part_is_no_chorus_alone():
    alone = [part(0, 8, [0]), part(8, 12, [1])]
    assert breaks.weigh(alone, chances((0.9, 0.1), (0.3, 0.7)))[1].argmax() == VERSE
    assert breaks.weigh(alone, chances((0.1, 0.9), (0.3, 0.7)))[1].argmax() == CHORUS
    halves = [part(0, 4, [0]), part(4, 8, [1])]                       # two halves make the 8 bars together
    assert [r.argmax() for r in breaks.weigh(halves, chances((0.1, 0.9), (0.1, 0.9)))] == [CHORUS, CHORUS]


def test_a_long_block_before_a_break_is_cut_on_an_8_bar_line_or_says_it_could_not():
    lines = [Line(k, at, at + 1, "sure") for k, at in (("a b", 0.0), ("c d", 16.0), ("e f", 32.0), ("e f", 64.0))]
    parts = [part(0, 24, [0, 1, 2]), part(24, 32), part(32, 40, [3])]
    quiet = Music((), tuple([-10.0] * 64), tuple([0.5] * 64))
    got = breaks.split(parts, lines, GRID, quiet)
    assert [(p.start_bar, p.end_bar, p.lines) for p in got[:2]] == [(0, 16, (0, 1)), (16, 24, (2,))]
    assert "come back" in got[1].why[-1]
    lines[2] = Line("g h", 32.0, 33.0, "sure")
    same = breaks.split(parts, lines, GRID, quiet)
    assert len(same) == 3 and "no border" in same[0].why[-1]
    loud = Music((), tuple([-14.0] * 16 + [-10.0] * 48), tuple([0.5] * 64))
    assert [p.end_bar for p in breaks.split(parts, lines, GRID, loud)[:2]] == [16, 24]


def test_it_is_off_unless_switched_on(monkeypatch):
    monkeypatch.delenv(breaks.SWITCH, raising=False)
    assert not breaks.enabled()
