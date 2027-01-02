"""One octave rule: every ready "notes" sound sounds the note it is given, over its whole range (board row 21, DJAI-683).

The yardstick reads four notes of each sound; this reads six spread from its lowest to its highest, one of them a quarter
tone. Read by the yardstick's ``pitch_of`` (the weighted middle of the first partials), so a stack of detuned voices reads
up to 13 cents off (pulse.opening at MIDI 68) where its middle voice is within 1 cent of the note; the 2 cents of our own synthesis are held by its own tests.
Nothing here was heard.
"""
import numpy as np
import pytest
import soundfile as sf

from djai.lean.producer import sound_registry, yardstick

OWN_CENTS, RECORDED_CENTS = 15.0, 25.0       # ours as a program makes it; a player's recording as it was played
BY_DESIGN = {"riser.pitched": "climbs over the note", "sweep.down": "falls over the note", "drop.sub": "falls over the note",
             "rack.festival_lead": "a layer an octave below, as its words say", "rack.violin_shine": "the section an octave below, as its words say"}


def asked(sound) -> list[float]:
    low, high = float(np.ceil(sound.low)), float(np.floor(sound.high))
    notes = [float(np.round(p)) for p in np.linspace(low, high, 6)]
    notes[2] = min(notes[2] + 0.5, high)
    return notes


def read(name: str):
    """``[(asked, cents, octaves)]``; None where a recording of the sound is not on this machine."""
    sound = sound_registry.sounds()[name]
    out = []
    for p in asked(sound):
        try:
            one = yardstick._single(sound, p)
        except (sf.LibsndfileError, FileNotFoundError):
            if sound.licence == "own synth":
                raise
            return None
        held = one[int((yardstick.PRE + 0.06) * yardstick.RATE):int((yardstick.PRE + 1.0) * yardstick.RATE), 0]
        out.append((p, *yardstick.pitch_of(held, p)) if np.abs(held).max() > 1e-5 else (p, None, 0))
    return out


@pytest.fixture(scope="module")
def pitches():
    names = [n for n in yardstick.registered() if sound_registry.sounds()[n].kind == "notes" and n not in BY_DESIGN]
    return dict(zip(names, yardstick._side_by_side(read, names, None)))


def test_every_sound_sounds_the_note_it_is_given(pitches):
    wrong = []
    for name, got in pitches.items():
        most = OWN_CENTS if sound_registry.sounds()[name].licence == "own synth" else RECORDED_CENTS
        wrong += [f"{name} at MIDI {p:g}: " + ("silent" if c is None else f"{o:+d} octave" if o else f"{c:+.0f} cents")
                  for p, c, o in got or [] if c is None or o or abs(c) > most]
    assert not wrong, "\n".join(wrong)
    ours = [n for n in pitches if sound_registry.sounds()[n].licence == "own synth"]
    assert ours and all(pitches[n] for n in ours)       # nothing of ours is left out for a missing file
