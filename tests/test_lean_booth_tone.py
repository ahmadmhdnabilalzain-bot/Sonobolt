"""A held note (the DJ's need): its pitch, length and soft edges as written. Made-up audio."""
from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("scipy")

from djai.lean.booth import engine, rehearse, score as sc  # noqa: E402
from test_lean_booth_rehearse import BAR, BEAT, RATE, _folder, _score  # noqa: E402

TONE = {"note": "A2", "at": 2, "beats": 24, "level": -6, "fade_beats": 2}


def _render(tone, **score):
    return engine.render({"bars": 10, "tempo": [[1, 120]], "plays": [], "tones": [tone], **score}, {"01": _song()},
                         limit=False).audio[:, 0]


def _song():
    from test_lean_booth_three import _song as made

    return made()


def _hz(x):
    y = x * np.hanning(len(x))
    s = np.abs(np.fft.rfft(y, 8 * len(y)))
    return np.argmax(s) * RATE / (8 * len(y))


def _cents(hz, want):
    return 1200 * np.log2(hz / want)


def test_a_tone_has_its_note_its_length_and_soft_edges():
    x = _render(TONE)
    env = np.array([np.abs(x[i:i + 441]).max() for i in range(0, len(x), 441)])
    on = np.flatnonzero(env > 0.01 * env.max())
    assert on[0] / 100 == pytest.approx(2.0, abs=0.15) and on[-1] / 100 == pytest.approx(14.0, abs=0.15)      # 24 beats
    middle = x[4 * RATE:12 * RATE]
    assert abs(_cents(_hz(middle), 110.0)) < 2 and np.ptp([np.abs(middle[i:i + RATE]).max() for i in (0, 3 * RATE)]) < 0.01
    half_a_beat_in = np.abs(x[2 * RATE:2 * RATE + BEAT // 2]).max()
    assert half_a_beat_in < 0.25 * np.abs(middle).max()
    assert np.abs(np.diff(x)).max() < 1.5 * np.abs(np.diff(middle)).max()                     # no step anywhere
    assert abs(_cents(_hz(_render({**TONE, "cents": 30})[4 * RATE:12 * RATE]), 110.0) - 30) < 2


@pytest.mark.parametrize("wrong, words", [({"note": "H2"}, "a tone is"), ({"beats": 200}, "inside the mix"),
                                          ({"fade_beats": 20}, "half its length"), ({"note": "C0"}, "between C1 and C7"),
                                          ({"volume": 1}, "a tone is")])
def test_a_tone_that_cannot_be_played_is_refused_in_words(wrong, words):
    refused, _ = sc.check({"bars": 10, "tempo": [[1, 120]], "plays": [], "tones": [{**TONE, **wrong}]}, {})
    assert refused and words in refused[0], refused


def test_a_low_tone_shows_in_the_rehearsal_and_counts_as_a_bass(tmp_path):
    for no in ("01", "02"):
        _folder(tmp_path / no, no)
    r = rehearse.rehearse({**_score(), "tones": [{"note": "A1", "at": 2, "beats": 16, "level": -3}]}, tmp_path, 3, 5)
    assert "refused" not in r, r["text"]
    assert all("tone 1" in row["thrown"] for row in r["beats"]) and r["beats"][0]["two_basses"], r["text"]
    assert "tone 1" in r["text"] and BAR
