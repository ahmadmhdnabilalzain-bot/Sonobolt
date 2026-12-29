"""What a song may sing in a clean mix. Made-up sound and words; "damn" stands for a marked word."""
from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("librosa")

from djai.lean import clean_song as clean  # noqa: E402

RATE = 8000


def _voice(spans, seconds=60):
    x = np.zeros((seconds * RATE, 2), np.float32)
    rng = np.random.default_rng(1)
    for a, b in spans:
        x[int(a * RATE):int(b * RATE)] = 0.2 * rng.standard_normal((int(b * RATE) - int(a * RATE), 1))
    return x


def _line(a, b, text="come and see the light", certainty="sure", **k):
    return {"start_s": a, "end_s": b, "text": text, "certainty": certainty, "from": "reference", **k}


LINES = [_line(4 * k, 4 * k + 3) for k in range(1, 12)]
SPANS = [(x["start_s"], x["end_s"]) for x in LINES]


def _marked():
    word = next(w for w in ("fuck", "shit", "bitch") if clean.explicit.find([{"id": 0, "text": w, "start_s": 0.0, "end_s": 1.0}]))
    return _line(20, 23, f"you {word} liar")


def test_known_words_without_a_marked_one_sing_as_they_are():
    made = clean.plan(LINES, _voice(SPANS), RATE)
    mix = _voice(SPANS) + 0.1
    assert made.kind == clean.AS_IT_IS and clean.render(mix, mix * 0, made, RATE) is mix


def test_a_marked_word_takes_its_whole_line_and_no_other():
    lines = [_marked() if x["start_s"] == 20 else x for x in LINES]
    voice = _voice(SPANS)
    made = clean.plan(lines, voice, RATE)
    assert made.kind == clean.IN_PLACES and made.marked == 1
    others = np.full_like(voice, 0.05)
    out = clean.render(voice + others, others, made, RATE)
    assert np.array_equal(out[int(20 * RATE):int(23 * RATE)], others[int(20 * RATE):int(23 * RATE)])        # not a sample of the voice
    for a, b in SPANS:
        if a != 20:
            assert np.allclose(out[int(a * RATE):int(b * RATE)], (voice + others)[int(a * RATE):int(b * RATE)], atol=1e-6), a


def test_a_doubtful_line_and_singing_outside_every_line_go_too():
    lines = [{**x, "certainty": "likely"} if x["start_s"] == 12 else x for x in LINES]
    voice = _voice([*SPANS, (50, 52)])
    made = clean.plan(lines, voice, RATE)
    out = clean.render(voice, voice * 0, made, RATE)
    assert made.kind == clean.IN_PLACES and not out[12 * RATE:15 * RATE].any() and not out[50 * RATE:52 * RATE].any() and out[16 * RATE:19 * RATE].any()


@pytest.mark.parametrize("lines", [None, [], LINES[:4], [{**x, "certainty": "unsure"} for x in LINES], [{**x, "from": "heard"} for x in LINES]])
def test_words_that_are_not_known_well_enough_leave_no_voice_at_all(lines):
    voice = _voice(SPANS)
    made = clean.plan(lines, voice, RATE)
    assert made.kind == clean.NO_VOICE and not clean.render(voice, voice * 0, made, RATE).any()


def test_a_song_nobody_sings_in_and_an_arabic_song_play_as_they_are():
    assert clean.plan(None, _voice([]), RATE).kind == clean.AS_IT_IS
    assert clean.plan([_line(4, 7, "يا ليل يا عين")], _voice([(4, 7), (30, 40)]), RATE).kind == clean.AS_IT_IS
    assert clean.plan(None, _voice(SPANS), RATE, heard=("يا", "ليل")).kind == clean.AS_IT_IS and clean.plan(None, _voice(SPANS), RATE, heard=("the", "night")).kind == clean.NO_VOICE
