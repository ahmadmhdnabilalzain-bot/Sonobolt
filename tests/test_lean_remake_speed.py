"""The faster readings of a remake give the same numbers, bit for bit (DJAI-538). Synthetic audio."""
from __future__ import annotations

import shutil

import numpy as np
import pytest

pytest.importorskip("soxr")

from djai.lean import bar_check, map_guard, one_tempo  # noqa: E402
from djai.lean.heard_once import KEPT, heard_once  # noqa: E402

RATE = 44100


def _drums(seconds: float = 20.0, seed: int = 1) -> np.ndarray:
    rng = np.random.default_rng(seed)
    out = rng.standard_normal((int(seconds * RATE), 2)).astype(np.float32) * 0.003
    n = int(0.15 * RATE)
    t = np.arange(n) / RATE
    for k in range(int(seconds * 2) - 1):
        at = int(k * 0.5 * RATE) + int(rng.integers(0, 200))
        hit = (np.sin(2 * np.pi * 55 * t) if k % 2 else rng.standard_normal(n)) * np.exp(-t * 30) * 0.5
        out[at:at + n] += hit[:, None].astype(np.float32)
    return out


def _same(a, b) -> bool:
    return all(np.array_equal(x, y) and x.dtype == y.dtype for x, y in zip(a, b, strict=True))


@pytest.mark.parametrize("rows", [1, 77, 4096])
def test_the_attack_curve_is_the_same_for_any_number_of_windows_at_a_time(rows, monkeypatch):
    x = _drums()
    now = one_tempo.onset_envelope(x, RATE)
    monkeypatch.setattr(one_tempo, "FLUX_ROWS", rows)
    assert _same(now, one_tempo.onset_envelope(x, RATE))


@pytest.mark.parametrize("frames", [1000, 1 << 19])
def test_reading_at_positions_is_the_same_for_any_number_of_frames_at_a_time(frames, monkeypatch):
    x = _drums(5)
    pos = np.sort(np.random.default_rng(2).uniform(-50, len(x) + 50, len(x)))
    now = one_tempo.read_at(x, pos, RATE)
    monkeypatch.setattr(one_tempo, "READ_FRAMES", frames)
    assert np.array_equal(now, one_tempo.read_at(x, pos, RATE))


def test_a_bars_lag_is_the_same_as_with_the_fold_turned_anew_for_every_bar():
    rng = np.random.default_rng(3)
    template = rng.standard_normal(bar_check.BINS)
    template /= np.linalg.norm(template)
    for _ in range(50):
        h = rng.random(bar_check.BINS)
        centred = h - h.mean()
        centred = centred / (np.linalg.norm(centred) + 1e-12)
        score = np.array([float(np.dot(np.roll(template, k), centred)) for k in range(bar_check.BINS)])
        lag, match, rival = bar_check._lag(bar_check._turned(template), h)
        best = int(np.argmax(score))
        half = bar_check.BINS // 2
        away = np.abs((np.arange(bar_check.BINS) - best + half) % bar_check.BINS - half) > bar_check.BINS // 10
        assert (lag, match) == (((best + half) % bar_check.BINS - half) / bar_check.BINS, float(score[best]))
        assert rival == float(score[away].max() / max(score[best], 1e-9))


def test_a_reading_is_made_once_for_the_same_samples_and_anew_for_others():
    asked = []

    @heard_once
    def loud(x, rate):
        asked.append(rate)
        return np.abs(x).sum(axis=0), np.array([rate])

    x = _drums(1)
    first = loud(x, 1)
    first[0][:] = -1.0                                           # the caller's copy: what is kept stays right
    assert _same(loud(x.copy(), 1), loud(x, 1)) and loud(x, 1)[0][0] > 0 and asked == [1]
    loud(x, 2)
    changed = x.copy()
    changed[-1, 1] = np.nextafter(changed[-1, 1], np.float32(1))        # one sample, by the least there is
    loud(changed, 1)
    loud(x[:, 0], 1)                                             # one channel of it is other audio
    assert asked == [1, 2, 1, 1]
    for k in range(KEPT):
        loud(np.full(4, k, np.float32), 1)
    loud(x, 1)
    assert len(asked) == 4 + KEPT + 1                            # the oldest was let go


def test_the_kept_attacks_and_hits_are_the_measured_ones():
    x = _drums()
    for read in (one_tempo.attacks, one_tempo.drum_hits):
        found = read(x, RATE), read(x, RATE), read.__wrapped__(x, RATE)
        found = [f if isinstance(f, tuple) else (f,) for f in found]
        assert len(found[0][0]) and _same(found[0], found[1]) and _same(found[0], found[2])


def test_the_guard_moves_a_map_the_same_with_the_witnesses_handed_on():
    parts = {"drums": _drums(40), "bass": _drums(40, 5) * 0.3, "other": _drums(40, 6) * 0.2}
    beat_t = np.arange(76) * 0.5 + np.where(np.arange(76) > 30, 0.03, 0.0)
    heard = bar_check.witnesses(parts, RATE)
    assert np.array_equal(map_guard.centre_sections(parts, RATE, beat_t, 0.5),
                          map_guard.centre_sections(parts, RATE, beat_t, 0.5, heard))


@pytest.mark.skipif(shutil.which("rubberband") is None, reason="needs the rubberband command")
@pytest.mark.parametrize("apart", [(), ("instrumental", "beat_bass")])
def test_stems_stretched_side_by_side_are_the_same_as_one_after_another(apart, monkeypatch):
    seconds = 6
    drums, bass, other = _drums(seconds), _drums(seconds, 5) * 0.3, _drums(seconds, 6) * 0.2
    arrays = {"mix": drums + bass + other + _drums(seconds, 7) * 0.1, "drums": drums, "bass": bass,
              "vocals": np.zeros_like(drums), "other": other}
    if apart:
        arrays |= {"instrumental": drums + bass + other, "beat_bass": drums + bass}
    src = np.arange(0.0, seconds + 0.5, 0.5)
    out = src + 0.03 * np.sin(src)                                 # a map that needs the pitch kept
    monkeypatch.setattr(one_tempo, "VARISPEED_MAX", 0.0)
    now, info = one_tempo.render(arrays, out, src, RATE, False, apart)
    assert info["method"] == "rubberband_timemap" and set(now) == set(arrays) and not now["vocals"].any()
    monkeypatch.setattr(one_tempo, "STRETCH_AT_ONCE", 1)
    then, _ = one_tempo.render(arrays, out, src, RATE, False, apart)
    assert all(np.array_equal(now[name], then[name]) for name in arrays)
    # and as each stem alone, straight from the command
    n = len(now["drums"])
    keys = [(int(round(a * RATE)), int(round(b * RATE))) for b, a in zip(out, src)
            if 0 < a * RATE < len(drums) - 1 and 0 < b * RATE < n - 1]
    assert np.array_equal(now["bass"], one_tempo.keyframe_stretch(bass, keys, RATE, n))
