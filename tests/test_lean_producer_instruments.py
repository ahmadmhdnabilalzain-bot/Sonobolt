"""The producer's recorded instruments: the sampler on stand-in recordings with a known, wrong pitch, and the table of real
instruments against the packs' file lists. No network, no real audio."""
import hashlib
import io
import json
import re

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
    for part, held, seconds in (("pluck", False, 1.2), ("bow", True, 1.6), ("click", False, 1.2), ("twin", False, 1.2)):
        for n, (midi, off) in enumerate(zip(NOTES, OFF)):
            name = f"{part}/{midi:03d}_v1_r1.wav"
            path = tmp / "audio" / "stand_in" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            take = recording(midi + off / 100, seconds, held, (0.05, 0.2, 0.5)[n])
            if part == "click":                                  # a pick that spikes far over the note itself
                take[int(0.008 * RATE)] = 8 * np.abs(take).max()
            if part == "twin":                                   # two spikes 8 ms apart: a second string's can land on them
                take[[int(0.008 * RATE), 2 * int(0.008 * RATE)]] = 8 * np.abs(take).max()
            sf.write(path, take, RATE, subtype="FLOAT")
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
        own = next(i for i in si.INSTRUMENTS if i.name == s.name)
        assert set(s.values()) == {"release", "attack", "bright"} | ({"tremolo"} if own.roll else set()) | ({"ornament", "loose"} if own.hand else set()) | ({"tremolo_from"} if own.tremolo else set())


def test_every_instruments_range_is_covered_by_pinned_files_of_a_usable_licence():
    for one in si.INSTRUMENTS:
        for voice in one.voices:
            notes = list(si.zones(voice))                                  # reading the manifests checks licence and pins
            assert notes, one.name
        for pitch in range(int(one.low), int(one.high) + 1):
            assert any(min(abs(n - pitch) for n in si.zones(v)) <= 7 for v in one.voices), (one.name, pitch)


def test_a_recording_that_swells_is_cut_in_so_that_it_is_on_the_beat_and_not_before(stand_in, tmp_path):
    t = np.arange(int(1.2 * RATE)) / RATE
    swell = (0.2 * np.sin(2 * np.pi * si.freq(53) * t) * np.minimum(t / 0.2, 1)).astype(np.float32)      # full after 200 ms
    sf.write(tmp_path / "swell.wav", swell, RATE, subtype="FLOAT")
    y = si.read_take(tmp_path / "swell.wav", 53, False, -34).audio[:, 0].astype(float)
    level = np.sqrt(np.convolve(y ** 2, np.ones(132) / 132, "same"))
    assert np.argmax(level > level[:int(0.15 * RATE)].max() / 2) / RATE < 0.015 and abs(y[0]) < 0.001
    played = si.render(PLUCK, [Event(0.5, 0.4, 53.0, 0.8)], RATE, {})
    assert not played[:int(0.5 * RATE)].any()                                       # nothing before the written start


def test_a_chorus_is_tuned_by_the_middle_of_its_voices():
    t = np.arange(3 * RATE) / RATE
    voices = sum(np.sin(2 * np.pi * k * si.freq(60 + cents / 100) * t) / k for cents in (4, 28) for k in (1, 2, 3))
    assert si.ensemble_cents(voices, RATE, 60) == pytest.approx(16, abs=3)


def test_a_fantasia_file_gives_its_recordings_with_the_two_sides_side_by_side():
    left, right = np.arange(6, dtype="<f4") / 10, -np.arange(6, dtype="<f4") / 10
    zone = lambda name, a, b: (6).to_bytes(4, "little") + name + a.tobytes() + b.tobytes()
    data = b"FMSINST1" + bytes(12) + zone(b"one.wav", left, right) + zone(b"two.wav", left, left)
    for name, sides, want in (("one.wav", 2, np.stack([left, right], 1)), ("two.wav", 1, left[:, None])):
        got, rate = sf.read(io.BytesIO(packs._fmsi(data, name)), dtype="float32", always_2d=True)
        assert rate == 44100 and got.shape == (6, sides) and np.array_equal(got, want)
        assert packs._fmsi(data, name) == packs._fmsi(data, name)
    with pytest.raises(KeyError):
        packs._fmsi(data, "three.wav")
    with pytest.raises(ValueError):
        packs._fmsi(b"RIFF" + bytes(20), "one.wav")


def test_a_take_that_sounds_a_second_time_is_cut_there():
    t = np.arange(int(2.0 * 44100)) / 44100
    pluck = np.sin(2 * np.pi * 330 * t) * np.exp(-t / 0.15)
    twice = pluck.copy()
    twice[44100:] += pluck[:44100]
    assert si.again(np.stack([pluck, pluck], 1), 44100) == len(pluck)
    assert abs(si.again(np.stack([twice, twice], 1), 44100) / 44100 - 1.0) < 0.05


def test_a_repeated_note_borrows_its_neighbours_and_a_roll_strikes_again():
    zmap = {60: [["soft60"], ["loud60"]], 61: [["soft61"], ["loud61"]], 59: [["soft59"], ["loud59"]], 66: [["soft66"], ["loud66"]]}
    assert si._alternates(zmap, 60, 0.9, 1) == [("loud60", 60), ("loud59", 59), ("loud61", 61)]
    assert si._alternates(zmap, 60, 0.2, 0) == [("soft60", 60)]
    struck = si._rolled([Event(1.0, 1.0, 62.5, 0.8, 3)], 12.0)
    assert len(struck) == 12 and struck[0].start == 1.0 and {e.pitch for e in struck} == {62.5}
    assert all(b.start > a.start for a, b in zip(struck, struck[1:])) and struck[-1].start + struck[-1].length <= 2.01
    assert len({e.nth for e in struck}) == 12


def test_a_hand_never_strikes_twice_alike_and_ornaments_only_a_melody():
    line = [Event(n * 0.6, 0.5, p, 0.8, n) for n, p in enumerate([62.0, 63.5, 65.0, 63.5, 62.0, 65.0, 67.0, 62.0])]
    plain, none = si._played(line, 0.0, "pluck")
    assert none == {} and len(plain) == len(line) and plain[0] == line[0]
    assert all(0 <= a.start - b.start <= 0.0101 and abs(a.pitch - b.pitch) <= 0.05 for a, b in zip(plain, line))
    assert len({round(a.velocity, 4) for a in plain}) > 5
    graced, _ = si._played([Event(0.0, 0.5, 62.0, 0.8, 0), Event(2.0, 0.5, 63.5, 0.8, 1), Event(3.0, 0.5, 65.0, 0.8, 2)], 1.0, "pluck")
    assert len(graced) >= 5 and graced[1].length == 0.05 and graced[1].pitch == 65.0 and graced[2].start > graced[1].start
    assert all(e.start >= 2.0 for e in graced[1:])
    assert len(si._played([Event(n * 0.6, 0.5, 60.0, 0.8, n) for n in range(4)], 1.0, "pluck")[0]) == 4
    blown, bends = si._played(line, 1.0, "wind")
    assert "fall" in [kind for kind, _ in bends.values()]
    tone = np.sin(2 * np.pi * 440 * np.arange(44100) / 44100)[:, None].repeat(2, 1).astype(np.float32)
    for kind, cycle in (("scoop", 0), ("fall", -1)):            # the first cycle of a scoop and the last of a fall are long: low
        bent = si._bent(tone, 44100, kind, -150.0, 1.0)
        rising = np.flatnonzero(np.diff(np.signbit(bent[:, 0]).astype(int)) == -1)
        assert bent.shape == tone.shape and np.diff(rising)[cycle] > 1.03 * 44100 / 440


def test_the_guide_for_the_producer_names_only_sounds_that_are_there():
    named = set(re.findall(r"\b[a-z]+\.[a-z0-9_]+", si.GUIDE))
    assert len(named) > 20
    assert not named - set(sounds()), named - set(sounds())


def test_with_no_looseness_a_hand_strikes_exactly_where_the_tune_is():
    line = [Event(n * 0.4, 0.3, p, 0.8, n) for n, p in enumerate([62.0, 63.5, 65.0, 62.0])]
    exact, bends = si._played(line, 0.0, "pluck", 0.0)
    assert exact == line and not bends


def test_a_repeated_note_is_not_the_same_recording_twice_running(stand_in, monkeypatch):
    zmap = {60: [["a60"]], 61: [["a61"]], 59: [["a59"]]}
    read, asked = si.read_take, []
    monkeypatch.setattr(si, "zones", lambda voice: zmap)

    def watch(path, note, *a, **k):
        asked.append(path)
        t = np.arange(4410) / 44100
        return si.Take(np.repeat(np.sin(2 * np.pi * 262 * t)[:, None], 2, 1).astype(np.float32), 44100, float(note), 1.0, None, 0)

    monkeypatch.setattr(si, "read_take", watch)
    inst = si.Inst("t.t", "lead", "?", ((("p", "s", 0, 128),),), 50, 70)
    si.render(inst, [Event(k * 0.3, 0.2, p, 0.8, k * 2) for k, p in enumerate([60, 60, 60, 62, 60])], 44100, {})
    assert asked[0] == "a60" and all(x != y for x, y in zip(asked[:3], asked[1:3]))
    assert read is not watch


def test_a_long_note_plays_the_recorded_tremolo_and_a_short_one_does_not(monkeypatch, tmp_path):
    sf.write(tmp_path / "t.wav", np.zeros(8), 44100)
    plain, shake = {60: [["plain60"]]}, {60: [[tmp_path / "t.wav"]]}
    monkeypatch.setattr(si, "zones", lambda voice: shake if voice[0][1] == "shake" else plain)
    asked = []

    def read(path, note, loop, *a, held=False, **k):
        asked.append((str(path), loop, held))
        t = np.arange(44100) / 44100
        return si.Take(np.repeat(np.sin(2 * np.pi * 262 * t)[:, None], 2, 1).astype(np.float32), 44100, float(note), 1.0, None, 0)

    monkeypatch.setattr(si, "read_take", read)
    monkeypatch.setattr(si, "_rolled", lambda *a: pytest.fail("a made roll was used"))
    inst = si.Inst("t.t", "lead", "?", ((("p", "s", 0, 128),),), 50, 70, tremolo=("p", "shake"))
    notes = [Event(0.0, 0.2, 60, 0.8, 0), Event(0.5, 0.9, 60, 0.8, 1)]
    si.render(inst, notes, 44100, {"tremolo_from": 0.48})
    assert asked == [("plain60", False, False), (str(tmp_path / "t.wav"), True, True)]
    asked.clear()
    si.render(inst, notes, 44100, {})
    assert [p for p, _, _ in asked] == ["plain60", "plain60"]


def over_its_loudest(y: np.ndarray) -> float:
    """The highest sample against the loudest 10 ms, dB."""
    w = RATE // 100
    run = np.concatenate([[0.0], np.cumsum(np.mean(y.astype(float) ** 2, axis=1))])
    return float(20 * np.log10(np.abs(y).max()) - 10 * np.log10((run[w:] - run[:-w]).max() / w))


def test_a_chords_strike_holds_no_spike_and_fades_at_both_ends(stand_in):
    chords = si.Inst("test.click", "chords", "stand-in", ((("stand_in", "click", 0, 128),),), 45, 62, release=0.06)
    for pitches in ((50.0,), (48.0, 53.0, 58.0)):                   # a note, and three struck together
        y = si.render(chords, [Event(0.0, 0.18, p, 0.8, k) for k, p in enumerate(pitches)], RATE, {})
        assert over_its_loudest(y) <= 12.0, pitches
        assert np.abs(y[0]).max() < 1e-3 and np.abs(y[-20:]).max() < 1e-3
    # a lead's pluck is left as recorded
    assert over_its_loudest(si.render(inst("click"), [Event(0.0, 0.18, 50.0, 0.8)], RATE, {})) > 12.0


def test_two_strings_a_few_ms_apart_are_one_strike(stand_in):
    course = si.Inst("test.twin", "chords", "stand-in", ((("stand_in", "twin", 0, 128),),), 45, 62, release=0.06)
    one = np.abs(si.render(course, [Event(0.0, 0.18, 50.0, 0.8, 0)], RATE, {})[:, 0])
    first = int(np.argmax(one))
    second = first + 100 + int(np.argmax(one[first + 100:]))      # the stand-in's other spike
    late = (second - first) / RATE                                 # the second string's spike lands on it
    y = si.render(course, [Event(0.0, 0.18, 50.0, 0.8, 0), Event(late, 0.18, 50.0, 0.8, 1)], RATE, {})
    assert 0.004 < late < 0.012 and over_its_loudest(y) <= 12.0
