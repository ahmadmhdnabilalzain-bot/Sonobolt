"""Names of parts, on made-up songs (DJAI-569)."""
import json

import numpy as np

from djai.lean.structure import folder, naming
from djai.lean.structure.borders import Music
from djai.lean.structure.parts import Line, Part


def part(keys: str, a: int, level: float = -10.0, bars: int = 8) -> naming.Heard:
    return naming.Heard(tuple(keys), a, a + bars, level, 1.0 if keys else 0.0)


SONG = [part("", 0, -20), part("abcd", 8, -14), part("pq", 16, -13), part("xyz", 24, -9), part("efgh", 32, -14),
        part("pq", 40, -13), part("xyz", 48, -9), part("ij", 56, -15), part("xyz", 64, -8), part("", 72, -22)]


def test_the_rules_name_a_song():
    assert naming.rules(SONG) == ["intro", "verse", "pre_chorus", "chorus", "verse", "pre_chorus", "chorus", "bridge",
                                  "chorus", "outro"]
    assert naming.rules([]) == [] and naming.rules([part("", 0)]) == ["outro"]


def test_the_shipped_weights_give_a_chance_for_every_name():
    weights = json.loads(naming.WEIGHTS_FILE.read_text(encoding="utf-8"))
    assert np.shape(weights["weights"]) == (len(naming.KINDS), naming.features(SONG).shape[1])
    p = naming.chances(SONG)
    assert p.shape == (len(SONG), len(naming.KINDS)) and np.allclose(p.sum(1), 1)
    assert naming.KINDS[int(p[3].argmax())] == "chorus" and naming.KINDS[int(p[0].argmax())] == "intro"


def test_sure_needs_a_high_chance_and_confirmed_words(monkeypatch):
    lines = [Line("x", 16.0, 18.0, "sure")]
    music = Music((8,), tuple([-10.0] * 16), tuple([0.5] * 16))
    parts = [Part("verse", 0, 8, (), None, "likely"), Part("verse", 8, 16, (0,), 16.0, "likely")]
    row = np.full((2, len(naming.KINDS)), 0.0)
    row[:, naming.KINDS.index("drop")] = 0.95
    monkeypatch.setattr(naming, "chances", lambda heard, weights=None, returns=False: row)
    got = folder.named(parts, lines, music)
    assert [p.label for p in got] == ["other", "other"] and [p.certainty for p in got] == ["sure", "likely"]
    assert folder.named(parts, lines, Music((8,))) == parts


def test_words_that_keep_coming_back_across_the_song_differ_from_a_verse_sung_twice():
    def part(a, *keys):
        return naming.Heard(keys, a, a + 8, -10.0, 0.5)

    song = [part(0, "purple kettles hum"), part(8, "purple kettles hum"), part(16, "seven paper boats"),
            part(24, "a lamp for the road"), part(32, "seven paper boats"), part(40, "seven paper boats!"),
            part(48)]
    got = naming.spread(song)
    assert got.shape == (7, 5) and not got[6].any()
    assert got[0].tolist() == [0.25, 16 / 56, 1.0, 0.0, 2 / 6]           # sung twice in a row, once
    assert got[2][0] == 0.5 and got[2][1] > got[0][1]                    # met again after other words, near spelling too


def test_the_return_signal_is_off_unless_asked_for(monkeypatch):
    monkeypatch.delenv(naming.SWITCH, raising=False)
    assert not naming.by_return()
    monkeypatch.setenv(naming.SWITCH, "return")
    assert naming.by_return()
    parts = [naming.Heard(("purple kettles hum",), 0, 8, -10.0, 0.5), naming.Heard((), 8, 16, -20.0, 0.0)]
    for returns in (False, True):
        np.testing.assert_allclose(naming.chances(parts, returns=returns).sum(axis=1), 1.0)
