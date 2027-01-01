"""The audio-only gate on made remixes: a sound one passes, each of the owner's complaints made by numbers is a fault by name."""
from __future__ import annotations

import functools

import numpy as np
import pytest
from scipy.signal import butter, sosfilt

from djai.lean.producer import gate

RATE, BPM = 44100, 128
BEAT = 60 / BPM
BAR = 4 * BEAT
BARS = 64                                   # intro, verse, build, drop, verse, build, drop, outro: eight bars each
DROPS = (24, 48)


def _at(bar: float) -> int:
    return int(round(bar * BAR * RATE))


def _add(out: np.ndarray, x: np.ndarray, bar: float, gain: float = 1.0) -> None:
    a = _at(bar)
    n = min(len(x), len(out) - a)
    if n > 0:
        out[a:a + n] += gain * x[:n]


def _env(seconds: float, decay: float, attack: float = 0.001) -> np.ndarray:
    t = np.arange(int(seconds * RATE)) / RATE
    fade = np.clip((seconds - t) / 0.01, 0, 1)
    return np.minimum(t / attack, 1) * np.exp(-t / decay) * fade


def _noise(seconds: float, seed: int, low: float, high: float | None = None) -> np.ndarray:
    x = np.random.default_rng(seed).standard_normal(int(seconds * RATE))
    return sosfilt(butter(4, [low, high] if high else low, "bandpass" if high else "highpass", fs=RATE, output="sos"), x)


def _kick(hz: float = 55.0, click: float = 1.0) -> np.ndarray:
    t = np.arange(int(0.22 * RATE)) / RATE
    body = np.sin(2 * np.pi * (hz * t + hz * 0.015 * (1 - np.exp(-t / 0.015)))) * _env(0.22, 0.14)
    top = np.zeros_like(body)
    n = int(0.02 * RATE)
    top[:n] = _noise(0.02, 7, 2500, 5500) * _env(0.02, 0.005, 0.0003)
    return body + 0.5 * click * top


def _tone(hz: float, seconds: float) -> np.ndarray:
    t = np.arange(int(seconds * RATE)) / RATE
    return np.sin(2 * np.pi * hz * t) * np.clip(np.minimum(t / 0.01, (seconds - t) / 0.02), 0, 1)


@functools.lru_cache(maxsize=None)
def remix(bass_hz: float = 55.0, kick_hz: float = 55.0, click: float = 1.0, builds: str = "two") -> np.ndarray:
    """``builds``: "two" different ones, "same" twice, or "short" and dry."""
    out = np.zeros(_at(BARS) + RATE // 2)
    hit, hat = _kick(kick_hz, click), _noise(0.05, 3, 6000) * _env(0.05, 0.012)
    chord = sum(_tone(f, BAR * 0.98) for f in (220.0, 261.6, 329.6, 440.0))
    for bar in range(BARS):
        build = 16 <= bar < 24 or 40 <= bar < 48
        if build:
            continue
        for beat in range(4):
            _add(out, hit, bar + beat / 4, 0.8)
            _add(out, hat, bar + (beat + 0.5) / 4, 0.12)
            _add(out, _tone(bass_hz, BEAT * 0.55), bar + (beat + 0.4) / 4,                  # the drops' bass stands out
                 0.85 if DROPS[0] <= bar < DROPS[0] + 8 or DROPS[1] <= bar < DROPS[1] + 8 else 0.4 if bar >= 8 else 0.3)
        _add(out, chord, bar, 0.035 if bar not in range(DROPS[0], DROPS[0] + 8) and bar not in range(DROPS[1], DROPS[1] + 8) else 0.16)
    for k, first in enumerate((16, 40)):
        if builds == "short":                                   # four bars of the break, then the beat just stops: a thin roll and no more
            for bar in range(first, first + 4):
                for beat in range(4):
                    _add(out, hit, bar + beat / 4, 0.8)
                    _add(out, _tone(bass_hz, BEAT * 0.55), bar + (beat + 0.4) / 4, 0.45)
                _add(out, chord, bar, 0.035)
            for bar in range(first + 4, first + 8):
                _add(out, chord, bar, 0.035)
                for s in range(8):
                    _add(out, hat, bar + s / 8, 0.1)
            continue
        other = k == 1 and builds == "two"
        for bar in range(8):
            cut = (30, 30, 30, 30, 30, 35, 60, 400)[bar]                     # as released ones: the lows go at the end
            beaten = np.zeros(_at(1) + RATE // 4)
            for beat in range(4):
                _add(beaten, hit, beat / 4, 0.8)
                _add(beaten, _tone(bass_hz, BEAT * 0.55), (beat + 0.4) / 4, 0.4)
            _add(out, sosfilt(butter(4, cut, "highpass", fs=RATE, output="sos"), beaten)[:_at(1)], first + bar)
            _add(out, chord, first + bar, 0.035)
            strokes = (4, 4, 4, 8, 8, 8, 16, 16)[bar] if not other else (2, 4, 4, 4, 8, 12, 12, 24)[bar]
            for s in range(strokes):
                _add(out, _noise(0.06, 11 + k, 1500 if not other else 3500) * _env(0.06, 0.02), first + bar + s / strokes, 0.01 + 0.006 * bar)
        rise = _noise(8 * BAR, 20 + k, 3000) * np.linspace(0, 1, int(8 * BAR * RATE)) ** 2
        _add(out, rise, first, 0.04)
        if other:
            sweep = np.linspace(200, 1600, int(8 * BAR * RATE))
            _add(out, np.sin(2 * np.pi * np.cumsum(sweep) / RATE) * np.linspace(0, 1, len(sweep)) ** 2, first, 0.05)
        out[_at(first + 7.5):_at(first + 8)] *= 0.02                                    # the hole
    x = np.stack((out, out), axis=1)
    return (0.85 * x / np.abs(x).max()).astype(np.float32)


@functools.lru_cache(maxsize=None)
def _judged(**how) -> dict:
    rules, found = gate.judge(remix(**how), bpm=BPM, drop=DROPS[0] * BAR, key=("A minor", {9, 0, 4}))
    assert found["drops_s"][0] == pytest.approx(DROPS[0] * BAR, abs=0.1), found
    return {r.name: r for r in rules}


def test_a_sound_remix_has_its_bass_kick_and_two_builds():
    assert gate.judge(remix(), bpm=BPM, drop=DROPS[0] * BAR)[1]["drops_s"] == [pytest.approx(d * BAR, abs=0.1) for d in DROPS]
    got = _judged()
    wrong = [f"{n}: {got[n].value} ({got[n].note})" for n in ("running_bass", "drop_lows", "kick", "clipping") if got[n].verdict != gate.PASS]
    assert not wrong, wrong
    assert got["lead_share"].verdict == gate.MISSING and "splitter" in got["lead_share"].note


def test_a_bass_an_octave_high_is_no_running_bass():
    assert _judged(bass_hz=110.0)["running_bass"].verdict == gate.FAULT


@pytest.mark.parametrize("how, said", [({"click": 0.0}, "click"), ({"kick_hz": 31.0}, "Hz")])
def test_a_kick_with_no_click_or_far_too_low_is_named(how, said):
    got = _judged(**how)["kick"]
    assert got.verdict == gate.FAULT and said in got.note, got


def test_the_build_is_described_and_never_faulted_from_audio():
    """Released builds do everything the refused one did, bar by bar (17 places read): only the score can judge ours."""
    for how in ("two", "short"):
        got = _judged(builds=how)["build"]
        assert got.verdict == gate.REMARK and "under the drop" in got.value and "-3 to -9" in got.allowed, got


def test_the_same_build_twice_is_told_and_never_faulted_from_audio():
    """The same kind of reading as the build: released remixes come close too, so only the score judges ours."""
    for ours in (False, True):
        got = {r.name: r for r in gate.judge(remix(builds="same"), bpm=BPM, drop=DROPS[0] * BAR, ours=ours)[0]}["builds_differ"]
        assert got.verdict == gate.REMARK and got.value.startswith("0.") and "score" in got.note, got


def test_a_master_pressed_against_full_scale_clips_and_loses_its_peaks():
    rules, _ = gate.judge(np.clip(remix() * 8, -1, 1), bpm=BPM, drop=DROPS[0] * BAR)
    got = {r.name: r for r in rules}
    assert got["clipping"].verdict == gate.FAULT and got["peaks"].verdict == got["true_peak"].verdict == gate.REMARK, got
    mine = {r.name: r for r in gate.judge(np.clip(remix() * 8, -1, 1), bpm=BPM, drop=DROPS[0] * BAR, ours=True)[0]}
    assert mine["peaks"].verdict == gate.FAULT, mine["peaks"]


def test_drops_given_from_the_score_are_the_drops():
    found = gate.judge(remix(), bpm=BPM, drop=[DROPS[0] * BAR, (DROPS[1] + 4) * BAR])[1]
    assert found["drops_s"] == [pytest.approx(DROPS[0] * BAR, abs=0.1), pytest.approx((DROPS[1] + 4) * BAR, abs=0.1)], found


def test_the_command_prints_every_rule_and_the_two_limits(tmp_path, capsys):
    import soundfile as sf

    path = tmp_path / "remix.wav"
    sf.write(path, remix(), RATE)
    gate.main([str(path), "--bpm", str(BPM), "--drop", str(DROPS[0] * BAR), "--json", str(tmp_path / "out.json")])
    told = capsys.readouterr().out
    assert "running_bass" in told and "true_peak" in told and "taste: not judged" in told and told.count("limit:") == 2
    assert (tmp_path / "out.json").is_file()


# Levels per bar read on three released remixes and on a refused one (1 January 2027): 16 bars before the drop, then 4 of the drop.
READ = {
    "released A": ([-14, -13, -11, -11, -11, -11, -13, -12, -11, -11, -11, -13, -11, -11, -11, -15] + [-8] * 4,
                   [-26, -17, -15, -15, -15, -15, -16, -16, -15, -16, -16, -16, -16, -16, -16, -29] + [-10] * 4),
    "released B": ([-11] * 8 + [-11, -11, -11, -11, -10, -11, -12, -16] + [-9] * 4,
                   [-12] * 8 + [-12, -13, -13, -14, -14, -16, -22, -27] + [-10] * 4),
    "released C": ([-11, -12, -13, -13, -14, -15, -13, -13, -13, -13, -13, -14, -13, -14, -14, -16] + [-8] * 4,
                   [-13, -15, -17, -18, -20, -24, -18, -18, -16, -17, -18, -18, -18, -18, -20, -26] + [-10] * 4),
    "refused": ([-13, -13] + [-12] * 10 + [-16, -15, -15, -15] + [-11, -10, -10, -10],
                [-16, -16, -16, -15, -15, -15, -15, -15, -15, -15, -15, -15, -44, -40, -42, -43] + [-12] * 4),
}


def test_the_build_reading_says_how_far_under_the_drop_and_how_long_without_lows():
    level, low = READ["refused"]
    got = gate.build_reading(level, low)
    assert -7 <= got["under"] <= -4 and got["gone"] == 4 and got["fall"] < 1, got


def test_on_other_peoples_recordings_loudness_and_true_peak_are_remarks():
    x = np.clip(remix() * 2.5, -1, 1)
    theirs = {r.name: r for r in gate.judge(x, bpm=BPM, drop=DROPS[0] * BAR)[0]}
    ours = {r.name: r for r in gate.judge(x, bpm=BPM, drop=DROPS[0] * BAR, ours=True, style="club")[0]}
    assert theirs["true_peak"].verdict == theirs["loudness"].verdict == gate.REMARK, (theirs["true_peak"], theirs["loudness"])
    assert ours["true_peak"].verdict == ours["loudness"].verdict == gate.FAULT, (ours["true_peak"], ours["loudness"])
