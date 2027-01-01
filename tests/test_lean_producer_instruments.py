"""The producer's recorded instruments: the sampler on stand-in recordings with a known, wrong pitch, and the table of real
instruments against the packs' file lists. No network, no real audio."""
import hashlib
import json

import numpy as np
import pytest
import soundfile as sf

from djai.lean.producer import packs
from djai.lean.producer import sounds_instruments as si
from djai.lean.producer.sound_registry import Event, sounds

RATE = 44100
NOTES, OFF = (48, 53, 58), (37, -23, 11)          # stand-in recordings: these notes, out of tune by so many cents


def recording(midi: float, seconds: float, held: bool, level: float) -> np.ndarray:
    t = np.arange(int(seconds * RATE)) / RATE
    f = si.freq(midi)
    x = sum(a * np.sin(2 * np.pi * k * f * t) for k, a in ((1, 1.0), (2, 0.5), (3, 0.25)))
    env = np.minimum(t / 0.06, 1) * (1 + 0.05 * np.sin(2 * np.pi * 5 * t)) if held else np.minimum(t / 0.003, 1) * np.exp(-t / 0.35)
    if held:
        env *= np.clip((seconds - t) / 0.2, 0, 1)
    return (level * x * env).astype(np.float32)


@pytest.fixture(scope="module")
def made(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("pack")
    files = {}
    for part, held, seconds in (("pluck", False, 1.2), ("bow", True, 1.6)):
        for n, (midi, off) in enumerate(zip(NOTES, OFF)):
            name = f"{part}/{midi:03d}_v1_r1.wav"
            path = tmp / "audio" / "stand_in" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            sf.write(path, recording(midi + off / 100, seconds, held, (0.05, 0.2, 0.5)[n]), RATE, subtype="FLOAT")
            files[name] = {"from": name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "bytes": path.stat().st_size}
    (tmp / "pack_stand_in.json").write_text(json.dumps(
        {"pack": "stand_in", "base": "https://example.org/", "license": "CC0-1.0", "license_url": "https://example.org/l",
         "evidence": "CC0.", "files": files}))
    return tmp


@pytest.fixture
def stand_in(made, monkeypatch):
    monkeypatch.setattr(packs, "MANIFESTS", made)
    monkeypatch.setenv(packs.ENV, str(made / "audio"))
    packs.packs.cache_clear()
    yield
    packs.packs.cache_clear()


def inst(part: str, **over) -> si.Inst:
    return si.Inst(f"test.{part}", "lead", "stand-in", ((("stand_in", part, 0, 128),),), 45, 62, **over)


PLUCK, BOW = inst("pluck"), inst("bow", loop=True, legato=True, onset=-18, release=0.2)


def cents(y: np.ndarray, midi: float) -> float:
    """Error against ``midi``, by autocorrelation (not the sampler's own tuner)."""
    x = y[int(0.08 * RATE):int(0.4 * RATE)].mean(1).astype(float)
    period = RATE / si.freq(midi)
    lo, hi = int(period * 0.93), int(period * 1.07) + 2
    a = x[:len(x) - hi]
    score = np.array([a @ x[lag:lag + len(a)] / np.sqrt((x[lag:lag + len(a)] ** 2).sum()) for lag in range(lo, hi)])
    i = int(np.argmax(score))
    p, q, r = score[i - 1:i + 2]
    return 1200 * np.log2(period / (lo + i + 0.5 * (p - r) / (p - 2 * q + r)))


@pytest.mark.parametrize("which", [PLUCK, BOW], ids=["struck", "held"])
def test_every_pitch_comes_out_within_3_cents_quarter_tones_too(stand_in, which):
    for pitch in (46.0, 48.0, 50.5, 53.0, 55.5, 58.0, 61.5):
        y = si.render(which, [Event(0.0, 0.5, pitch, 0.8)], RATE, {})
        assert abs(cents(y, pitch)) < 3.0, pitch


def test_the_recordings_own_mistuning_is_measured(stand_in):
    for voice, midi, off in zip(si.zones(PLUCK.voices[0]).values(), NOTES, OFF):
        assert (si.read_take(voice[0][0], midi, False, -34).root - midi) * 100 == pytest.approx(off, abs=2)


def test_notes_are_one_level_whatever_the_recordings_level_and_velocity_turns_it(stand_in):
    def level(pitch, velocity=0.8):
        y = si.render(BOW, [Event(0.0, 0.8, pitch, velocity)], RATE, {})
        return 20 * np.log10(np.sqrt(np.mean(y[int(0.2 * RATE):int(0.6 * RATE)] ** 2)))

    assert max(level(n) for n in NOTES) - min(level(n) for n in NOTES) < 1.5
    assert level(53, 0.4) < level(53, 0.8) - 6


def test_the_same_score_gives_the_same_samples_at_any_rate(stand_in):
    events = [Event(0.0, 0.4, 50.5, 0.9), Event(0.41, 0.4, 53.0, 0.6, 1), Event(0.5, 1.0, 58.0, 0.7, 2)]
    once = si.render(BOW, events, RATE, {"bright": 3.0})
    si.read_take.cache_clear()
    assert np.array_equal(once, si.render(BOW, events, RATE, {"bright": 3.0}))
    assert once.dtype == np.float32 and once.shape[1] == 2
    assert abs(len(si.render(BOW, events, 48000, {})) / 48000 - len(once) / RATE) < 0.01


def bend(y: np.ndarray) -> float:
    """The sharpest turn of the waveform: a click or a step stands far above a smooth tone's."""
    return float(np.abs(np.diff(y, 2, axis=0)).max())


def test_held_looped_released_and_slurred_notes_do_not_click(stand_in):
    smooth = bend(si.render(BOW, [Event(0.0, 1.0, 58.0, 0.8)], RATE, {})[int(0.3 * RATE):int(0.8 * RATE)])
    long = si.render(BOW, [Event(0.0, 6.0, 53.0, 0.8)], RATE, {})                 # four times the recording
    slurred = si.render(BOW, [Event(0.0, 0.5, 53.0, 0.8), Event(0.5, 0.5, 58.0, 0.8, 1), Event(1.0, 0.5, 55.0, 0.8, 2)], RATE, {})
    cut = si.render(BOW, [Event(0.0, 0.137, 53.0, 1.0)], RATE, {"release": 0.02})
    plucks = si.render(PLUCK, [Event(0.0, 0.2, 53.0, 0.8), Event(0.25, 3.0, 58.0, 0.8, 1)], RATE, {})
    for y in (long, slurred, cut, plucks):
        assert bend(y) < 3 * smooth                        # a hard cut of the same tone stands near a hundred times higher
        assert abs(y[0]).max() < 0.01 and abs(y[-1]).max() < 0.01
    assert len(long) == pytest.approx(6.2 * RATE, abs=RATE // 100)
    chopped = long[:int(2.0013 * RATE)]                                           # the measure does see a hard cut
    assert bend(np.concatenate([chopped, np.zeros((64, 2), np.float32)])) > 10 * smooth


def test_a_held_note_keeps_its_level_round_the_loop(stand_in):
    y = si.render(BOW, [Event(0.0, 6.0, 53.0, 0.8)], RATE, {})[RATE // 2:int(5.9 * RATE), 0]
    levels = np.sqrt(np.mean(y[:len(y) // 4410 * 4410].reshape(-1, 4410) ** 2, axis=1))
    assert levels.max() / levels.min() < 1.25


def test_a_note_that_follows_on_takes_over_without_a_new_attack(stand_in):
    events = [Event(0.0, 0.6, 53.0, 0.8), Event(0.6, 0.6, 58.0, 0.8, 1)]
    y = si.render(BOW, events, RATE, {})[:, 0]
    at = int(0.6 * RATE)
    steady = np.sqrt(np.mean(y[at - RATE // 5:at] ** 2))
    assert min(np.sqrt(np.mean(y[i:i + 441] ** 2)) for i in range(at - 441, at + 3000, 441)) > 0.6 * steady
    assert si._legato(events, False) == ({}, set())
    assert si._legato([Event(0.0, 0.6, 53.0, 0.8), Event(0.0, 0.6, 58.0, 0.8, 1), Event(0.6, 0.5, 55.0, 0.8, 2)], True)[1] == set()


def test_every_instrument_is_registered_and_not_ready_without_its_recordings(tmp_path, monkeypatch):
    monkeypatch.setenv(packs.ENV, str(tmp_path))
    registry = sounds()
    for one in si.INSTRUMENTS:
        s = registry[one.name]
        assert s.kind == "notes" and s.licence.startswith("inst_") and s.words and not s.ready()
        assert set(s.values()) == {"release", "attack", "bright"}


def test_every_instruments_range_is_covered_by_pinned_files_of_a_usable_licence():
    for one in si.INSTRUMENTS:
        for voice in one.voices:
            notes = list(si.zones(voice))                                  # reading the manifests checks licence and pins
            assert notes, one.name
        for pitch in range(int(one.low), int(one.high) + 1):
            assert any(min(abs(n - pitch) for n in si.zones(v)) <= 7 for v in one.voices), (one.name, pitch)


def test_a_note_that_swells_is_started_early_so_that_it_is_there_on_the_beat(stand_in, tmp_path):
    t = np.arange(int(1.2 * RATE)) / RATE
    swell = (0.2 * np.sin(2 * np.pi * si.freq(53) * t) * np.minimum(t / 0.2, 1)).astype(np.float32)      # full after 200 ms
    sf.write(tmp_path / "swell.wav", swell, RATE, subtype="FLOAT")
    take = si.read_take(tmp_path / "swell.wav", 53, False, -34)
    assert take.lead / RATE == pytest.approx(0.05, abs=0.01)                      # a quarter of full level: 12 dB under
    early = (take.lead - int(si.EARLY * RATE)) / RATE
    assert si.EARLY < early < si.MOST_EARLY

    def there(y):
        level = np.sqrt(np.convolve(y[:, 0].astype(float) ** 2, np.ones(441) / 441, "same"))
        return np.argmax(level >= 0.25 * level[:int(1.2 * RATE)].max()) / RATE

    voice = (("stand_in", "bow", 0, 128),)
    y = si.render(si.Inst("test.bow", "lead", "", (voice,), 45, 62, onset=-34), [Event(0.5, 0.5, 53.0, 0.8)], RATE, {})
    assert there(y) == pytest.approx(0.5, abs=0.012)


def test_a_chorus_is_tuned_by_the_middle_of_its_voices():
    t = np.arange(3 * RATE) / RATE
    voices = sum(np.sin(2 * np.pi * k * si.freq(60 + cents / 100) * t) / k for cents in (4, 28) for k in (1, 2, 3))
    assert si.ensemble_cents(voices, RATE, 60) == pytest.approx(16, abs=3)
