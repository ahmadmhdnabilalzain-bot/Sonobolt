"""A dull or mono-losing sound as a drop's lead: in the sound list and refused by the score's check (DJAI-683)."""
import numpy as np
import pytest
import soundfile as sf

from djai.lean.producer import doubling, drop_leads, score as sc, sound_registry
from djai.lean.producer.sound_registry import DROP_LEAD, NOT_FOR, Event

SOUNDS = sound_registry.sounds()
NOTES = [[1, 1, 2, "D4", 0.8], [1, 5, 2, "F4", 0.8], [1, 9, 4, "A4", 0.8]]


def score(*tracks):
    return {"style": "house", "bpm": 124, "bars": 16, "key": "D minor",
            "sections": [{"name": "break", "kind": "break", "from": 1, "to": 9, "energy": 0.4},
                         {"name": "drop", "kind": "drop", "from": 9, "to": 17, "energy": 0.9}],
            "tracks": list(tracks)}


def track(name, sound, a=9, b=17, **more):
    return {"name": name, "sound": sound, "role": "lead", "play": [{"notes": NOTES, "bars": 1, "from": a, "to": b}], **more}


def test_every_limit_is_on_a_sounds_card_and_in_the_sound_list():
    rows = {line.split()[1]: line for line in sound_registry.manual(everything=True).splitlines() if line.startswith("- ")}
    for name in NOT_FOR:
        assert name in SOUNDS, f"{name} is in NOT_FOR and is no sound"
        assert SOUNDS[name].not_for == NOT_FOR[name]
        if SOUNDS[name].ready():
            assert f"[not a drop lead: {sound_registry.unfit(SOUNDS[name], DROP_LEAD)}]" in rows[name]
    assert "not a drop lead" not in rows["synth.pluck_bright"]


@pytest.mark.parametrize("name", ["synth.pluck_wood", "rack.pluck_wood_soft", "bell.dark"])
def test_a_dull_sound_alone_as_the_lead_of_a_drop_is_refused_and_two_are_named(name):
    if name not in SOUNDS or not SOUNDS[name].ready():
        pytest.skip(f"{name} cannot play on this machine")
    wrong = sc.check(score(track("hook", name)))
    assert len(wrong) == 1 and "drop" in wrong[0] and sound_registry.unfit(SOUNDS[name], DROP_LEAD) in wrong[0]
    named = drop_leads.instead(SOUNDS[name])
    assert len(named) == 2 and all(n in wrong[0] and not SOUNDS[n].not_for for n in named)


def test_a_dull_sound_may_play_outside_a_drop_and_under_a_fit_lead():
    assert sc.check(score(track("hook", "synth.pluck_wood", a=1, b=9))) == []
    assert sc.check(score(track("body", "synth.pluck_wood"), track("hook", "synth.pluck_bright"))) == []
    assert sc.check(score(track("body", "synth.pluck_wood"), track("hook", "synth.pluck_bright", a=13))) == []
    assert sc.check(score(track("body", "synth.pluck_wood"), track("hook", "synth.pluck_bright", a=15)))     # alone for most of it
    assert sc.check(score(track("body", "synth.pluck_wood", role="chords"))) == []                           # no lead at all


def test_a_sound_that_loses_too_much_in_mono_leads_a_drop_only_narrowed():
    if not SOUNDS["mallet.marimba"].ready():
        pytest.skip("the marimba's recordings are not here")
    wrong = sc.check(score(track("hook", "mallet.marimba")))
    assert len(wrong) == 1 and "in mono" in wrong[0] and '"width": 0.3}' in wrong[0]
    assert sc.check(score(track("hook", "mallet.marimba", strip=[{"kind": "width", "width": 0.3}]))) == []


def test_what_the_producers_tools_offer_for_a_lead_is_not_refused():
    for style in ("house", "future_rave", "afro_house"):
        for notes in ([(60, 2)] * 4, [(60, 6)] * 4):
            assert not [c for c in doubling.made(style, notes) if SOUNDS[c["sound"]].not_for]
    for name in (*drop_leads.MADE, *drop_leads.RECORDED):
        assert name in SOUNDS and not SOUNDS[name].not_for


def _read(name, middle):
    sound = SOUNDS[name]
    tune = (0, 2, 4, 2, 2, 0, -2, -5, 0, 0, 0, 0)
    events = [Event(i * 0.4, 0.35, float(np.clip(middle + p, sound.low, sound.high)), 0.85, i) for i, p in enumerate(tune)]
    try:
        y = np.asarray(sound.make(events, 44100, sound.values()), np.float64)
    except (sf.LibsndfileError, FileNotFoundError):
        pytest.skip(f"a recording of {name} is not on this machine")
    power = (np.abs(np.fft.rfft(y, axis=0)) ** 2).sum(axis=1)
    hz = np.fft.rfftfreq(len(y), 1 / 44100)
    return (power[hz >= 1000].sum() / power.sum(), power[hz >= 2500].sum() / power.sum(),
            -10 * np.log10(np.mean(y.mean(axis=1) ** 2) / np.mean(y ** 2)))


@pytest.mark.parametrize("name", sorted(NOT_FOR))
def test_the_measurement_behind_each_limit_still_holds(name):
    if not SOUNDS[name].ready():
        pytest.skip(f"{name} cannot play on this machine")
    over_1k, over_2k5, lost = map(max, zip(_read(name, 62), _read(name, 70)))
    limit = NOT_FOR[name][DROP_LEAD]
    if limit.narrow:
        assert lost > 3.0, f"{name} loses {lost:.1f} dB in mono"
    elif limit.why.startswith("dull"):
        assert over_1k < 0.02, f"{name}: {100 * over_1k:.1f} % over 1 kHz"
    else:
        assert over_2k5 < 0.03, f"{name}: {100 * over_2k5:.1f} % over 2.5 kHz"
