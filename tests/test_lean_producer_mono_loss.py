"""The card field ``Sound.mono_db`` and the width a lead needs for it (DJAI-683). Sounds alone; not a remix, not heard."""
import numpy as np
import pytest
import soundfile as sf

from djai.lean.producer import devices_tone, mono_loss, sound_registry

SOUNDS = sound_registry.sounds()
GESTURES = {"sweep.down"}          # a long fall, no hook can be played on it


def test_every_ready_note_sound_of_ours_has_the_figure_on_its_card():
    missing = [n for n, s in SOUNDS.items()
               if s.kind == "notes" and s.ready() and s.licence == "own synth" and s.mono_db is None and n not in GESTURES | {"test.lead"}
               and s.make.__module__.startswith("djai.")]
    assert not missing, f"run `python -m djai.lean.producer.mono_loss write`: {missing}"


def test_the_loss_of_two_sides_that_cancel_and_of_two_that_agree():
    tone = np.sin(2 * np.pi * 440 * np.arange(44100) / 44100)
    assert mono_loss.loss(np.stack([tone, tone], 1)) < 0.01
    assert mono_loss.loss(np.stack([tone, np.zeros_like(tone)], 1)) == pytest.approx(3.01, abs=0.05)
    assert mono_loss.loss(np.stack([tone, -tone], 1)) > 40


@pytest.mark.parametrize("name", ["synth.pluck_bright", "keys.clav", "wind.flute", "mallet.marimba", "piano.house"])
def test_the_figure_holds_and_the_width_it_names_keeps_a_lead_within_1_db(name):
    sound = SOUNDS[name]
    if not sound.ready():
        pytest.skip(f"{name} cannot play on this machine")
    events = [sound_registry.Event(s, n, float(np.clip(62 + up, sound.low, sound.high)), 0.85, i)
              for i, (s, n, up) in enumerate(mono_loss.HOOK)]
    try:
        assert mono_loss.measure(sound) == pytest.approx(sound.mono_db, abs=0.7)
        audio = np.asarray(sound.make(events, 44100, sound.values()), np.float64)
    except (sf.LibsndfileError, FileNotFoundError):
        pytest.skip(f"a recording of {name} is not on this machine")
    width = sound_registry.width_to_lead(sound)
    if sound.mono_db <= sound_registry.LEAD_MONO_DB:
        assert width is None
        return
    narrowed = devices_tone.Width(width=width).apply(audio)
    assert mono_loss.loss(narrowed) <= sound_registry.LEAD_MONO_DB + 0.1
