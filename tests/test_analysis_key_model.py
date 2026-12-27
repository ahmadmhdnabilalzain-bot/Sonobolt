"""analysis/key_model.py, the estimator behind `setplan.estimate_key`: tuning, drums, speed and MP3 robustness,
non major/minor material, certainty fields and key changes with bar positions. Audio is synthetic, made here."""
from __future__ import annotations

import shutil
import subprocess

import numpy as np
import pytest

from djai.lean import setplan
from djai.lean.analysis import key, key_model as km, record, schema

RATE = 22050
SCALES = {"major": (0, 2, 4, 5, 7, 9, 11), "minor": (0, 2, 3, 5, 7, 8, 10)}
SOME_KEYS = [(0, "major"), (9, "minor"), (6, "major"), (3, "minor"), (10, "major"), (1, "minor")]


def _tone(midi, dur):
    t = np.arange(int(RATE * dur)) / RATE
    f = 440.0 * 2 ** ((midi - 69) / 12)
    return sum(np.sin(2 * np.pi * f * h * t) / h for h in (1, 2, 3, 4))


def _song(pc, mode, cents=0.0, repeats=2):
    """Triads with their root below, the tonic chord held twice as long (I IV V I / i VI VII i)."""
    scale, parts = SCALES[mode], []
    for deg in ((0, 3, 4, 0) if mode == "major" else (0, 5, 6, 0)):
        dur = 2.0 if deg == 0 else 1.0
        notes = [48 + pc + cents / 100 + scale[(deg + s) % 7] + (12 if deg + s >= 7 else 0) for s in (0, 2, 4)]
        parts.append(sum(_tone(m, dur) for m in notes) + _tone(notes[0] - 12, dur))
    y = np.concatenate(parts * repeats)
    return (y / np.abs(y).max()).astype(np.float32)


def _drums(n, bpm=126.0):
    rng = np.random.default_rng(0)
    y, step = np.zeros(n, np.float32), int(RATE * 60.0 / bpm)
    t = np.arange(int(0.12 * RATE)) / RATE
    kick = np.sin(2 * np.pi * (50 + 110 * np.exp(-t * 40)) * t) * np.exp(-t * 18)
    hat = rng.standard_normal(int(0.03 * RATE)) * np.exp(-np.arange(int(0.03 * RATE)) / (0.006 * RATE))
    for s in range(0, n - len(kick), step):
        y[s:s + len(kick)] += kick
        h = s + step // 2
        if h + len(hat) < n:
            y[h:h + len(hat)] += 0.5 * hat
    return y


def _camelot(pc, mode):
    return key.camelot_from_key(pc, mode)


@pytest.mark.parametrize("cents", [30.0, -30.0])
def test_detuned_audio_keeps_its_key_and_reports_the_offset(cents):
    for pc, mode in SOME_KEYS:
        est = setplan.estimate_key(_song(pc, mode, cents), RATE)
        assert est["camelot"] == _camelot(pc, mode), (pc, mode, est["key"])
        assert abs(est["tuning_cents"] - cents) < 10


def test_drums_in_the_mix_do_not_change_the_key():
    for pc, mode in SOME_KEYS:
        y = _song(pc, mode)
        mix = (0.6 * y + 0.5 * _drums(len(y))).astype(np.float32)
        assert setplan.estimate_key(mix, RATE)["camelot"] == _camelot(pc, mode), (pc, mode)


@pytest.mark.parametrize("factor", [0.98, 1.02])
def test_a_small_speed_change_keeps_the_key(factor):
    for pc, mode in SOME_KEYS:
        y = _song(pc, mode)
        fast = np.interp(np.arange(0, len(y) - 1, factor), np.arange(len(y)), y).astype(np.float32)
        assert setplan.estimate_key(fast, RATE)["camelot"] == _camelot(pc, mode), (pc, mode)


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs ffmpeg")
def test_mp3_and_wav_agree():
    base = ["ffmpeg", "-v", "error"]
    raw = ["-f", "f32le", "-ar", str(RATE), "-ac", "1"]
    for pc, mode in SOME_KEYS[:3]:
        y = _song(pc, mode)
        mp3 = subprocess.run(base + raw + ["-i", "pipe:0", "-b:a", "128k", "-f", "mp3", "pipe:1"],
                             input=y.tobytes(), capture_output=True, check=True).stdout
        back = subprocess.run(base + ["-f", "mp3", "-i", "pipe:0"] + raw + ["pipe:1"],
                              input=mp3, capture_output=True, check=True).stdout
        a = setplan.estimate_key(y, RATE)
        b = setplan.estimate_key(np.frombuffer(back, np.float32), RATE)
        assert a["camelot"] == b["camelot"] == _camelot(pc, mode)


def test_older_profiles_stay_available():
    for profile in ("krumhansl", "temperley"):
        est = setplan.estimate_key(_song(0, "major"), RATE, profile=profile)
        assert est["camelot"] == "8B" and profile in est["method"]


def test_result_keeps_its_fields_and_confidence_is_a_margin():
    est = setplan.estimate_key(_song(7, "major"), RATE)
    assert {"key", "tonic", "mode", "camelot", "confidence", "correlation", "runner_up", "chroma", "method"} <= set(est)
    assert 0.0 < est["confidence"] <= 1.0 and len(est["chroma"]) == 12 and "heuristic" in est["method"]
    assert set(est["runner_up"]) == {"key", "camelot", "correlation"}
    silent = setplan.estimate_key(np.zeros(RATE, np.float32), RATE)
    assert silent["camelot"] is None and silent["confidence"] == 0.0


def test_record_block_has_open_key_certainty_and_tuning():
    block = key.estimate(_song(9, "minor", 20.0), RATE)
    assert block["camelot"] == "8A" and block["open_key"] == "1m" and block["runner_up"]["open_key"]
    assert block["certainty"] in ("low", "medium", "high") and abs(block["tuning_cents"] - 20) < 10
    assert block["mode_status"] == "clear"
    assert [key.certainty_of(m) for m in (0.05, 0.3, 0.9)] == ["low", "medium", "high"]


def _melody(scale, tonic=62, repeats=3):
    """A tune over a tonic drone; `scale` in semitones, halves are quarter tones."""
    deg = list(scale) + [12]
    order = [0, 1, 2, 3, 2, 1, 0, 4, 3, 2, 1, 0, 5, 6, 7, 4, 2, 0]
    y = np.concatenate([_tone(tonic + deg[i], 1.2 if n == 0 else 0.5) for _ in range(repeats)
                        for n, i in enumerate(order)])
    y = y + 0.8 * _tone(tonic - 12, len(y) / RATE)[:len(y)]
    return (y / np.abs(y).max()).astype(np.float32)


@pytest.mark.parametrize("name,scale", [("rast", (0, 2, 3.5, 5, 7, 9, 10.5)), ("bayati", (0, 1.5, 3, 5, 7, 8, 10)),
                                        ("hijaz", (0, 1, 4, 5, 7, 8, 10)), ("fifths only", (0, 7, 0, 7, 0, 7, 0))])
def test_material_that_is_neither_major_nor_minor_gives_the_tonic_and_says_uncertain(name, scale):
    block = key.estimate(_melody(scale), RATE)
    assert block["tonic"] == "D", (name, block["traditional"])
    assert block["mode_status"] == "uncertain" and "tonic" in block["mode_note"], (name, block["mode_evidence"])


@pytest.mark.parametrize("scale", [SCALES["major"], SCALES["minor"]])
def test_plain_major_and_minor_melodies_are_not_called_uncertain(scale):
    assert key.estimate(_melody(scale), RATE)["mode_status"] == "clear"


def _c_then_a_flat():
    return np.concatenate([_song(0, "major", repeats=4), _song(8, "major", repeats=4)])      # 24 s each


def test_key_track_finds_one_change_and_none_in_a_steady_song():
    segs = km.key_track(km.blocks_of(km.spectral_peaks(_c_then_a_flat())))
    assert [(s["tonic"], s["mode"]) for s in segs] == [(0, "major"), (8, "major")]
    assert abs(segs[1]["start_s"] - 24.0) < 6.0
    assert len(km.key_track(km.blocks_of(km.spectral_peaks(_song(2, "minor", repeats=6))))) == 1


def test_build_reports_changes_with_bar_positions(tmp_path):
    y = _c_then_a_flat()
    bars = [2.0 * i for i in range(25)]
    caches = {"profile": {"camelot": "8B", "key_conf": 0.4},
              "analysis": {"source": {"duration_s": len(y) / RATE}, "grid": {"bars": bars}}}
    ctx = record.TrackContext(track_dir=None, track_id="x", caches=caches,
                              audio_loader=lambda a, b: (y[int(a * RATE):int(b * RATE)], RATE))
    block = key.build(ctx)
    assert block["camelot"] == "8B" and len(block["changes"]) == 1
    change = block["changes"][0]
    assert change["from_camelot"] == "8B" and change["camelot"] == "4B" and change["open_key"] == "9d"
    assert 10 <= change["bar"] <= 14 and change["bar_s"] == bars[change["bar"]]
    assert not [e for e in schema.validate({"key": block}) if ".key" in e]


def test_changes_without_a_bar_grid_carry_times_only():
    rows = key.key_changes([{"start_s": 0.0, "end_s": 30.0, "tonic": 0, "mode": "major"},
                            {"start_s": 30.0, "end_s": 60.0, "tonic": 9, "mode": "minor"}])
    assert rows == [{"at_s": 30.0, "camelot": "8A", "open_key": "1m", "traditional": "A minor", "from_camelot": "8B"}]
