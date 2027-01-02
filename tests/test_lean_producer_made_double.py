"""The made double of a thin lead: which sound, which octave, and that it fills 1 to 4 kHz on a made-up hook (DJAI-683).

Measured on the sound alone; nothing here says how it sounds beside a recording.
"""
from pathlib import Path

import numpy as np
import pytest

from djai.lean.producer import doubling, sound_registry
from djai.lean.producer.sound_registry import Event

STYLES = sorted(p.stem for p in (Path(doubling.__file__).parent / "styles").glob("*.toml"))
SHORT = [(58, 1.5), (60, 2), (62, 2), (56, 1), (53, 1), (58, 2)]
HELD = [(58, 6), (62, 4), (60, 8)]


@pytest.mark.parametrize("style", STYLES)
@pytest.mark.parametrize("notes", [SHORT, HELD, [(p + 14, n) for p, n in SHORT]])
def test_every_style_gets_made_sounds_that_can_play_the_notes(style, notes):
    chain = doubling.made(style, notes)
    assert len(chain) == 2 and chain[0]["sound"] != chain[1]["sound"]
    for choice in chain:
        sound = sound_registry.sounds()[choice["sound"]]
        assert sound.licence == "own synth" and set(choice["values"]) <= set(sound.params)
        assert all(sound.low <= p + 12 * choice["octave"] <= sound.high for p, _ in notes)
    assert "lead.club" not in [c["sound"] for c in chain]       # never the default for an oriental tune


def test_a_low_hook_goes_up_an_octave_and_a_high_one_stays():
    assert doubling.made("house", SHORT)[0] == {"sound": "synth.pluck_bright", "octave": 1, "values": {"bright": 0.7}}
    assert doubling.made("house", [(p + 14, n) for p, n in SHORT])[0]["octave"] == 0
    assert doubling.made("house", HELD)[0]["sound"] == "synth.reed_loud"
    assert doubling.made("future_rave", SHORT)[0]["sound"] == "lead.rave"
    assert doubling.made("house", []) == []


def test_raised_moves_written_notes_and_gives_a_tune_its_octave():
    play = {"notes": [[1, 1, 2, "A3-50", 0.7], [1, 5, 2, 60]], "bars": 1, "from": 1, "to": 2}
    assert [n[3] for n in doubling.raised(play, 1)["notes"]] == [68.5, 72.0]
    assert doubling.raised(play, 1)["notes"][0][4] == 0.7 and play["notes"][0][3] == "A3-50"
    assert doubling.raised({"tune": "hook", "octave": 1, "from": 1, "to": 2}, 1)["octave"] == 2
    assert doubling.raised({"under": "melody", "song": [1, 3], "from": 1, "to": 3}, 0) == {"under": "melody", "song": [1, 3], "from": 1, "to": 3}


@pytest.mark.parametrize("style,notes", [("house", SHORT), ("house", HELD), ("future_rave", SHORT)])
def test_the_first_choice_fills_1_to_4_khz_and_holds_up_in_mono(style, notes):
    choice = doubling.made(style, notes)[0]
    sound = sound_registry.sounds()[choice["sound"]]
    events = [Event(i * 0.4, 0.35, p + 12 * choice["octave"], 0.85, i) for i, (p, _) in enumerate(notes)]
    y = sound.make(events, 44100, dict(choice["values"]))
    power = np.abs(np.fft.rfft(y.mean(axis=1))) ** 2
    hz = np.fft.rfftfreq(len(y), 1 / 44100)
    assert 10 * np.log10(power[(hz >= 1000) & (hz < 4000)].sum() / power.sum()) > -5.0
    assert 10 * np.log10(np.mean(y.mean(axis=1) ** 2) / np.mean(y ** 2)) > -1.0
