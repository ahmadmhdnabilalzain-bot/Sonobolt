"""Which lead, chords and pad a song gets (DJAI-683): different songs differ, and no choice breaks a hard limit."""
from __future__ import annotations

from dataclasses import replace

import pytest

from djai.lean.producer import instrument_fit, sound_registry, styles, tone_sets
from djai.lean.producer.tone_sets import BRIGHT, CHORDS, LEADS, PADS, Card

SOUNDS = sound_registry.sounds()


@pytest.fixture(autouse=True)
def recorded(monkeypatch):
    """The choosing is proven as on a machine with every instrument's recordings; GitHub's machine has none."""
    here = {n: replace(x, ready=lambda: True) for n, x in sound_registry.sounds().items()}
    monkeypatch.setattr(sound_registry, "sounds", lambda: here)
    monkeypatch.setitem(globals(), "SOUNDS", here)


def card(number, **kw):
    told = {"low": 55.0, "high": 67.0, "note_len": 2.0, "own_bright": 5.0, "singing": 0.75} | kw
    return Card(number, **told)


@pytest.mark.parametrize("style", styles.names())
def test_every_style_has_lists_of_known_tagged_sounds(style):
    for names in (LEADS[style], CHORDS[style], PADS):
        assert len(names) >= 3
        assert not [n for n in names if n not in SOUNDS or n not in tone_sets._TAGS]


@pytest.mark.parametrize("style", styles.names())
def test_twelve_songs_alike_but_for_their_number_get_three_leads_or_more(style):
    got = [tone_sets.choose(style, card(1000 + 7919 * i)) for i in range(12)]
    for job in ("lead", "chords", "pad"):
        assert len({g[job] for g in got}) >= 3, job
    assert tone_sets.choose(style, card(5)) == tone_sets.choose(style, card(5))


@pytest.mark.parametrize("style", styles.names())
def test_a_lead_passes_its_card_and_holds_the_tune_and_its_quarter_tones(style):
    for i in range(12):
        of = card(31 * i, low=50.0, high=63.5, quarter=True, oriental=True)
        name = tone_sets.choose(style, of)["lead"]
        sound = SOUNDS[name]
        limit = sound.not_for.get(sound_registry.DROP_LEAD)
        assert sound.ready() and (limit is None or limit.narrow)
        assert instrument_fit.octave_for(of.low, of.high, sound.low, sound.high) is not None
        assert sound.licence == "own synth" or any(f.sound == name and f.bends for f in instrument_fit.FITS), name


def test_the_song_steers_the_choice():
    held = [tone_sets.choose("club", card(i, note_len=6.0))["lead"] for i in range(40)]
    short = [tone_sets.choose("club", card(i, note_len=1.0))["lead"] for i in range(40)]
    assert sum(tone_sets._TAGS[n][0] for n in held) > 30 and sum(tone_sets._TAGS[n][0] for n in short) < 10
    bright = [tone_sets.choose("house", card(i, own_bright=2.0))["lead"] for i in range(40)]
    soft = [tone_sets.choose("house", card(i, own_bright=20.0))["lead"] for i in range(40)]
    assert sum(tone_sets._TAGS[n][1] == BRIGHT for n in bright) > sum(tone_sets._TAGS[n][1] == BRIGHT for n in soft)
    filled = [tone_sets.choose("afro_house", card(i, singing=0.95))["pad"] for i in range(40)]
    assert all(tone_sets._TAGS[n][1] == tone_sets.DARK for n in filled) or sum(tone_sets._TAGS[n][1] == 0 for n in filled) > 30
