"""The singer's chain (``producer.voice_chain``), on made signals; nothing here says how it sounds."""
from __future__ import annotations

import numpy as np
import pytest

from djai.lean.producer import devices, score, voice, voice_chain

R = 44100
BPM = 120.0


def sung(*notes, seconds: float = 8.0) -> np.ndarray:
    """``(from second, seconds, hz)``: harmonics up to 11 kHz, as a bright voice has."""
    x = np.zeros((int(seconds * R), 2), np.float32)
    for at, long, hz in notes:
        t = np.arange(int(long * R)) / R
        y = sum(np.sin(2 * np.pi * hz * k * t) / k for k in range(1, int(11000 / hz)))
        y *= 0.15 * np.clip(t / 0.01, 0, 1) * np.clip((long - t) / 0.03, 0, 1)
        x[int(at * R):int(at * R) + len(t)] += y[:, None].astype(np.float32)
    return x


@pytest.mark.parametrize("style", [*voice_chain.STYLES, "polka"])
def test_every_style_is_a_strip_and_sends_a_score_takes(style):
    how = voice_chain.singer(style)
    assert devices.problems(how["strip"]) == []
    track = {"name": "voice", "part": "voice", "strip": how["strip"], "sends": how["sends"], "play": [{"take": [1, 5], "at": 1}]}
    kick = {"name": "kick", "sound": "kick.punch", "play": [{"pattern": "X...x...x...x...", "from": 1, "to": 17}]}
    if how["duck"]:
        track["duck"] = {**how["duck"], "by": "kick"}
    said = score.check({"bpm": BPM, "bars": 16, "sections": [{"name": "a", "kind": "drop", "from": 1, "to": 17, "energy": 1}],
                        "tracks": [kick, track]})
    assert [line for line in said if "voice" in line] == []


def test_the_chain_brightens_evens_and_adds_the_space_without_changing_the_length():
    x = sung((0.5, 1.0, 220), (2.0, 1.0, 220), (4.0, 1.0, 220))
    x[int(2.0 * R):int(3.0 * R)] *= 0.3                                      # the middle phrase 10 dB quieter
    y = voice_chain.sing(x, BPM, "house")
    assert y.shape == x.shape and np.isfinite(y).all() and np.array_equal(y, voice_chain.sing(x, BPM, "house"))

    def db(a, t0, t1):
        return 10 * np.log10(np.mean(np.square(a[int(t0 * R):int(t1 * R)], dtype=float)) + 1e-20)

    def tilt(a):
        f = np.abs(np.fft.rfft(a[int(0.6 * R):int(1.4 * R), 0])) ** 2
        hz = np.fft.rfftfreq(int(1.4 * R) - int(0.6 * R), 1 / R)
        return 10 * np.log10(f[(hz > 7000) & (hz < 10000)].sum() / f[(hz > 400) & (hz < 2000)].sum())

    assert 1.5 < tilt(y) - tilt(x) < 7
    assert (db(y, 0.6, 1.4) - db(y, 2.1, 2.9)) < (db(x, 0.6, 1.4) - db(x, 2.1, 2.9)) - 2
    assert db(x, 5.2, 5.6) < -90 < -75 < db(y, 5.2, 5.6) + 20                # the echo rings where the singer stops


def test_throws_open_the_echo_for_the_last_word_and_close_it_again():
    x = sung((0.0, 0.5, 220), (0.5, 0.5, 247), (3.0, 0.5, 262), (3.55, 3.0, 262))
    points = voice_chain.throws(x, BPM, at=9, style="club")
    base = voice_chain.STYLES["club"]["echo"]
    assert points[0] == [9, base] and [p[1] for p in points].count(base + 10) == 2 * (len(points) // 4)
    assert all(q[0] >= p[0] for p, q in zip(points, points[1:])) and points[-1][1] == base
    first_up = next(p[0] for p in points if p[1] > base)
    assert 9.2 < first_up < 9.5                                              # the second note, the last of the first phrase
    assert voice_chain.throws(sung((0.0, 7.9, 220)), BPM, at=1) == []        # no room to throw into


def test_wide_sides_are_capped_and_a_narrow_voice_is_left_alone():
    rng = np.random.default_rng(3)
    mid, side = rng.normal(0, 0.1, R), rng.normal(0, 0.1, R)
    for ratio in (1.0, 0.1):
        x = np.stack((mid + ratio * side, mid - ratio * side), axis=1).astype(np.float32)
        y = voice.centre(x, [(0, R)])
        wide = 10 * np.log10(np.mean((y[:, 0] - y[:, 1]) ** 2) / np.mean((y[:, 0] + y[:, 1]) ** 2))
        assert (-7.5 < wide < -5) if ratio == 1.0 else np.allclose(x, y, atol=2e-3)


def test_the_chains_de_esser_takes_the_s_sounds_down_and_leaves_the_vowels():
    rng = np.random.default_rng(4)
    x = sung((0.5, 1.0, 220), (2.0, 1.0, 247), (3.5, 1.0, 262))
    hiss = np.diff(rng.normal(0, 1, R // 8 + 1)) * np.hanning(R // 8)                  # bright noise, as an s is
    for at in (1.52, 3.02, 4.52):
        x[int(at * R):int(at * R) + len(hiss)] += (0.12 * hiss)[:, None].astype(np.float32)
    strip = voice_chain.singer("club")["strip"]
    assert strip[-1]["kind"] == "deesser"
    with_it, without = (devices.run(devices.chain_of(steps), x) for steps in (strip, strip[:-1]))

    def db(a, t0, t1):
        return 10 * np.log10(np.mean(np.square(a[int(t0 * R):int(t1 * R)], dtype=float)) + 1e-20)

    assert all(db(with_it, t + 0.03, t + 0.1) < db(without, t + 0.03, t + 0.1) - 3 for t in (1.52, 3.02, 4.52))
    assert all(abs(db(with_it, t, t + 0.6) - db(without, t, t + 0.6)) < 0.3 for t in (0.7, 2.2, 3.7))


def test_a_lift_of_the_top_is_held_to_what_the_s_sounds_bear():
    from scipy.signal import butter, sosfiltfilt

    rate = 44100
    t = np.arange(rate) / rate
    vowel = 0.2 * np.sin(2 * np.pi * 220 * t) + 0.1 * np.sin(2 * np.pi * 660 * t)
    hiss = sosfiltfilt(butter(4, [5500, 8500], "bandpass", fs=rate, output="sos"), np.random.default_rng(0).standard_normal(rate // 4))
    mono = np.concatenate((vowel, 0.03 * hiss, vowel, 0.03 * hiss, vowel))
    x = np.stack((mono, mono), 1).astype(np.float32)
    strip = [{"kind": "eq", "bands": [[4032, 6.0, 0.7], [6400, 9.0, 0.7]]}]
    was = voice.sibilance(x)
    assert voice.sibilance(devices.run(devices.chain_of(strip), x)) - was > 5
    held = voice_chain.hold_s(strip, x)
    assert [s["kind"] for s in held] == ["eq", "deesser"] and held[0]["bands"][1][1] <= 9.0
    assert voice.sibilance(devices.run(devices.chain_of(held), x)) - was <= voice_chain.S_MOST_DB + 0.5
    assert strip == [{"kind": "eq", "bands": [[4032, 6.0, 0.7], [6400, 9.0, 0.7]]}]          # the given one is not touched
    low = [{"kind": "eq", "bands": [[500, -2.0, 1.0]]}]
    assert voice_chain.hold_s(low, x) is low



def test_a_singer_with_no_written_strip_is_held_through_the_chain_the_renderer_gives_it(monkeypatch):
    from types import SimpleNamespace

    from scipy.signal import butter, sosfiltfilt

    rate = 44100
    t = np.arange(rate) / rate
    vowel = 0.9 * np.sin(2 * np.pi * 220 * t) + 0.45 * np.sin(2 * np.pi * 660 * t)      # loud: the compressor turns it down
    hiss = sosfiltfilt(butter(4, [5500, 8500], "bandpass", fs=rate, output="sos"), np.random.default_rng(0).standard_normal(rate // 4))
    mono = np.concatenate((vowel, 0.15 * hiss, vowel, 0.15 * hiss, vowel))              # quiet: it leaves the s sounds
    x = np.stack((mono, mono), 1).astype(np.float32)
    monkeypatch.setattr(voice, "take", lambda *a, **k: x)
    material = SimpleNamespace(song=SimpleNamespace(bpm=124.0))
    score = {"bpm": 124, "style": "house",
             "tracks": [{"name": "vox", "part": "voice", "play": [{"take": [1, 3], "at": 1}]}]}
    held, notes = voice_chain.held_s(score, material)
    strip = held["tracks"][0]["strip"]
    assert "deesser" in [step["kind"] for step in strip] and notes
    assert voice.sibilance(devices.run(devices.chain_of(strip), x)) - voice.sibilance(x) <= voice_chain.S_MOST_DB + 0.5
    assert "strip" not in score["tracks"][0]                                            # the given score is not touched
    monkeypatch.setattr(voice_chain, "S_MOST_DB", 10.0)                                 # a rise that is borne: no strip written
    assert voice_chain.held_s(score, material) == (score, [])


def test_a_record_with_sharp_s_sounds_is_brought_down_to_what_releases_hold(monkeypatch):
    from types import SimpleNamespace

    from scipy.signal import butter, sosfiltfilt

    rate = 44100
    t = np.arange(rate) / rate
    vowel = 0.2 * np.sin(2 * np.pi * 220 * t) + 0.1 * np.sin(2 * np.pi * 660 * t)
    hiss = sosfiltfilt(butter(4, [5500, 8500], "bandpass", fs=rate, output="sos"), np.random.default_rng(0).standard_normal(rate // 4))

    def sung(level):
        mono = np.concatenate((vowel, level * hiss, vowel, level * hiss, vowel))
        return np.stack((mono, mono), 1).astype(np.float32)

    material = SimpleNamespace(song=SimpleNamespace(bpm=124.0))
    score = {"bpm": 124, "style": "house",
             "tracks": [{"name": "vox", "part": "voice", "play": [{"take": [n, n + 1], "at": n} for n in range(1, 12)]}]}
    # only the eleventh take is sharp: every take is read, not the first few
    monkeypatch.setattr(voice, "take", lambda song, part, a, b, bpm, *more, **named: sung(0.5 if a == 11 else 0.02))
    monkeypatch.setattr(voice_chain, "S_MOST_DB", 40.0)                          # the rise is not what is read here
    held, notes = voice_chain.held_s(score, material)
    strip = held["tracks"][0]["strip"]
    assert voice.sibilance(devices.run(devices.chain_of(strip), sung(0.5))) <= 1.5 and notes
    kinds = [step["kind"] for step in strip]
    assert "deesser" in kinds and ("reverb" not in kinds or kinds.index("deesser") < kinds.index("reverb"))
    monkeypatch.setattr(voice, "take", lambda *a, **k: sung(0.02))               # soft s sounds: left alone
    assert voice_chain.held_s(score, material) == (score, [])


def test_a_line_whose_s_the_chain_raises_over_the_record_gets_a_gentle_de_esser(monkeypatch):
    from types import SimpleNamespace

    from scipy.signal import butter, sosfiltfilt

    rate = 44100
    t = np.arange(rate) / rate
    vowel = 0.9 * np.sin(2 * np.pi * 220 * t) + 0.45 * np.sin(2 * np.pi * 660 * t)
    hiss = sosfiltfilt(butter(4, [5500, 8500], "bandpass", fs=rate, output="sos"), np.random.default_rng(0).standard_normal(rate // 4))
    mono = np.concatenate((vowel, 0.15 * hiss, vowel, 0.15 * hiss, vowel))
    x = np.stack((mono, mono), 1).astype(np.float32)
    monkeypatch.setattr(voice, "take", lambda *a, **k: x)
    monkeypatch.setattr(voice, "read_part", lambda *a, **k: x)
    monkeypatch.setattr(voice, "_kept", lambda *a: (x, [(0, len(x))], np.zeros(0, int)))
    material = SimpleNamespace(song=SimpleNamespace(bpm=124.0, audio={"mix": x}, at=lambda bar: 0 if bar == 1 else len(x)))
    squeeze = {"kind": "compressor", "ratio": 3.0, "threshold_db": -10.0, "attack_ms": 5, "release_ms": 90}      # no lift: only this
    score = {"bpm": 124, "style": "house",
             "tracks": [{"name": "vox", "part": "voice", "strip": [squeeze], "play": [{"take": [1, 2], "at": 1}]}]}
    assert voice.sibilance(devices.run(devices.chain_of([squeeze]), x)) - voice.sibilance(x) > voice_chain.RAISED_MOST_DB
    held, notes = voice_chain.held_s(score, material)
    strip = held["tracks"][0]["strip"]
    assert [s["kind"] for s in strip] == ["deesser", "compressor"] and strip[0]["range_db"] <= 3 and notes
    assert voice.sibilance(devices.run(devices.chain_of(strip), x)) - voice.sibilance(x) <= voice_chain.RAISED_MOST_DB
    monkeypatch.setattr(voice_chain, "RAISED_MOST_DB", 40.0)                          # a rise that is borne: left alone
    assert voice_chain.held_s(score, material) == (score, [])
