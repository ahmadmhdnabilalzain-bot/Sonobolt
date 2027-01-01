"""The Latin set: the strokes, the figures and the montuno. No network: recordings are stood in for by short files."""
import numpy as np
import pytest
import soundfile as sf

from djai.lean.producer import latin_patterns as lp
from djai.lean.producer import packs, sound_registry, sounds_latin
from djai.lean.producer.score import hits
from djai.lean.producer.sound_registry import Event

RATE = 44100


def _stand_ins(folder, name):
    """One short, different file for every recording of a sound."""
    pack = packs.packs()[sounds_latin.RECORDED[name][0]]
    for i, file in enumerate(f for takes in sounds_latin.files_of(name).values() for f in takes):
        path = pack.path(file, folder)
        path.parent.mkdir(parents=True, exist_ok=True)
        x = np.zeros((2000, 2), np.float32)
        x[200:1200] = np.sin(2 * np.pi * (300 + 40 * i) * np.arange(1000) / RATE)[:, None] * 0.5
        sf.write(path, x, RATE, subtype="FLOAT")


def test_every_stroke_is_registered_with_takes_and_a_free_licence():
    sounds = sound_registry.sounds()
    for name in (*sounds_latin.RECORDED, *sounds_latin.MADE):
        assert sounds[name].kind == "drum" and sounds[name].role == "percussion"
        assert sounds[name].licence == "own synth" or "CC0-1.0" in sounds[name].licence
    for name in sounds_latin.RECORDED:
        assert sounds_latin.files_of(name), name


def test_takes_turn_round_and_nothing_sounds_before_the_beat(tmp_path):
    name = "latin.guiro_long"
    _stand_ins(tmp_path, name)
    events = [Event(0.5 * k + 0.25, 0.1, 0, 0.8, nth=k) for k in range(3)]
    y = sounds_latin.make(events, RATE, {}, name=name, folder=tmp_path)
    assert np.array_equal(y, sounds_latin.make(events, RATE, {}, name=name, folder=tmp_path))
    first, second = (y[int((0.5 * k + 0.25) * RATE):][:1500, 0] for k in (0, 1))
    assert not np.allclose(first, second, atol=0.05)
    assert not y[:int(0.25 * RATE)].any()
    assert np.argmax(np.abs(first) > 0.05) < int(0.016 * RATE)      # the lead-in is cut


def test_the_made_shell_strikes_at_once_and_differs_by_take():
    a, b = sounds_latin.shell(0, RATE), sounds_latin.shell(1, RATE)
    assert not np.array_equal(a, b) and np.array_equal(a, sounds_latin.shell(0, RATE))
    assert np.argmax(np.abs(a[:, 0]) > 0.2) < int(0.002 * RATE)
    assert np.abs(a[int(0.1 * RATE):]).max() < 0.01


def test_figures_and_fills_are_writable_in_a_score():
    for part, rows in lp.PARTS.items():
        for _, pattern, _ in rows:
            assert len(pattern) == 16 and hits(pattern), part
    for which in lp.FILLS:
        for track in lp.fill(which, 4):
            play = track["play"][0]
            assert (play["from"], play["to"], play["bars"]) == (4, 5, 1)
            assert all(1 <= h[1] < 17 for h in play["hits"])


def test_the_montuno_anticipates_the_next_chord():
    notes = lp.montuno(["Gm", "F"], low=55)
    last_of_bar_1 = {n[3] for n in notes if n[0] == 1 and n[1] == 15}
    assert last_of_bar_1 == {53 + 12, 53 + 24} or last_of_bar_1 == {65, 77}
    assert {n[3] for n in notes if n[0] == 2 and n[1] == 15} == {55, 67}          # back to the first chord
    with pytest.raises(ValueError):
        lp.chord_tones("H")


def test_brass_and_tres_are_registered_as_note_sounds():
    sounds = sound_registry.sounds()
    for name in ("latin.brass_fall", "latin.brass_swell", "latin.tres"):
        assert sounds[name].kind == "notes" and "CC0-1.0" in sounds[name].licence


@pytest.mark.skipif(not sound_registry.sounds()["latin.brass_swell"].ready(), reason="brass recordings not fetched")
def test_a_swell_grows_and_a_fall_ends_low():
    sounds = sound_registry.sounds()
    y = sounds["latin.brass_swell"].make([Event(0.0, 1.5, 67, 0.9, 0)], RATE, sounds["latin.brass_swell"].values())
    quarter = lambda k: float(np.sqrt(np.mean(y[int(k * 0.375 * RATE):int((k + 1) * 0.375 * RATE)] ** 2)))
    assert quarter(3) > 3 * quarter(0)
    z = sounds["latin.brass_fall"].make([Event(0.0, 0.5, 67, 0.9, 0)], RATE, sounds["latin.brass_fall"].values())
    assert np.abs(z[int(0.93 * RATE):]).max() < 0.1 * np.abs(z).max()


def test_a_figure_keeps_clear_of_the_melody_in_register_and_strokes():
    lead = [[1, 1, 2, 60, 0.9], [1, 7, 2, 67, 0.8], [2, 1, 4, 62, 0.9]]
    got = lp.clear_of(lp.montuno(["Gm", "Gm"], low=55), lead)
    assert got and min(n[3] for n in got) >= 67                                  # lifted above a low melody
    assert not [n for n in got if (n[0], n[1]) in {(1, 1), (1, 7), (2, 1)}]
    high = [[1, 2, 2, 78, 0.9], [1, 8, 2, 86, 0.8]]
    assert max(n[3] for n in lp.clear_of(lp.montuno(["Gm"], low=67), high)) < 77      # under a high one
    assert lp.clear_of(lp.montuno(["Gm"]), []) == lp.montuno(["Gm"])
    assert lp.chord_tones("Gmaj7/B", 55) == (55, 59, 62)
