"""Unit tests for the lean beat/bar grid rules (synthetic beat lists and drums).

They establish the counting/fit/phase rules of ``djai.lean.grid``, not beat
tracking accuracy on real recordings.
"""
import numpy as np

from djai.lean.grid import (Grid, build_grid, clean_beats, comb_fit, count_beats,
                            dominant_period, kick_strength, resolve_half_bar_phase)


def _near(a, b, tol):
    """Every element of ``a`` is within ``tol`` of some element of ``b``."""
    a, b = np.asarray(a), np.asarray(b)
    return np.min(np.abs(a[:, None] - b[None, :]), axis=1).max() <= tol


def _jitter(n, sd=0.006, seed=0):
    return np.random.default_rng(seed).normal(0, sd, n)


# --- tempo estimate and beat numbering -------------------------------------------

def test_dominant_period_ignores_missed_and_double_time_intervals():
    p = 0.6
    t = list(np.arange(100) * p)
    t += list(60 + np.arange(40) * p / 2)              # double-time passage
    t += list(80 + np.arange(0, 60, 2) * p)            # every other beat missed
    assert abs(dominant_period(np.sort(t)) - p) < 0.006


def test_count_beats_numbers_gaps_and_drops_spurious_hits():
    t = np.array([0.0, 0.5, 1.0, 2.0, 2.2, 2.5, 3.0])  # gap after 1.0, spurious 2.2
    k = count_beats(t, 0.5)
    assert k.tolist() == [0, 1, 2, 4, -1, 5, 6]


def test_comb_fit_recovers_tempo_with_missing_and_extra_beats():
    p, t0 = 0.5123, 3.21
    n = np.arange(500)
    t = t0 + n * p + _jitter(500)
    t = np.delete(t, [50, 51, 200, 333])                # missed beats
    t = np.sort(np.append(t, [t0 + 100.5 * p, t0 + 300.5 * p]))  # off-beat hits
    period, phase0 = comb_fit(t, dominant_period(t))
    assert abs(period - p) < 2e-4
    assert abs(((phase0 - t0) / p + 0.5) % 1 - 0.5) < 0.02    # same beat phase


# --- regular grid -------------------------------------------------------------

def test_missed_and_spurious_beats_do_not_make_a_steady_track_irregular():
    p = 0.5
    true = 1.0 + np.arange(400) * p
    downs = true[1::4]
    rng = np.random.default_rng(3)
    det = true + _jitter(400, seed=3)
    det = np.delete(det, rng.choice(np.arange(10, 390), 12, replace=False))
    det = np.sort(np.append(det, true[rng.choice(400, 8)] + 0.21))   # spurious onsets
    g = build_grid(det, downs, duration=202.0)
    assert g.regular and abs(g.bpm - 120) < 0.05
    assert _near(g.bars[2:-2], downs, 0.02)            # bar starts on true downbeats
    assert np.allclose(np.diff(g.bars), 4 * p, atol=1e-3)


def test_double_time_passage_is_not_tempo_drift():
    p = 60 / 90
    true = 0.4 + np.arange(300) * p
    det = list(true + _jitter(300, seed=4))
    det += list(true[100:180] + p / 2)                  # tracker at 180 BPM there
    g = build_grid(np.sort(det), true[::4], duration=float(true[-1] + 1))
    assert g.regular and abs(g.bpm - 90) < 0.05
    assert _near(g.beats[1:-1], true, 0.02)            # no half-beat grid points


def test_constant_offset_section_is_still_irregular():
    beats = np.arange(400) * 0.5
    beats[100:140] += 0.12                              # whole section a 16th late
    assert not build_grid(beats, beats[::4], duration=201.0).regular


# --- double-time guard ------------------------------------------------------------

def test_halving_parity_is_counted_in_beat_numbers_not_detection_order():
    p = 60 / 166
    raw = 30.0 + np.arange(800) * p
    downs = raw[::4]
    det = raw + _jitter(800, seed=5)
    # missed single beats flip the parity of the detection order after each gap
    det = np.delete(det, [101, 303, 505, 707])
    g = build_grid(det, downs, duration=float(raw[-1] + 1))
    assert g.regular and abs(g.bpm - 83) < 0.05 and g.bar_period > 2.5
    span = (g.beats > raw[0] - 0.1) & (g.beats < raw[-1] + 0.1)
    assert _near(g.beats[span], raw[::2], 0.02)         # every kept beat is an even raw beat
    bars = g.bars[(g.bars > raw[0] - 0.1) & (g.bars < raw[-1])]
    assert _near(bars, downs, 0.02)


def test_halving_parity_survives_gaps_on_a_drifting_track():
    ibi = np.linspace(60 / 166, 60 / 160, 800)          # slow drift: not one tempo
    raw = 30.0 + np.concatenate(([0.0], np.cumsum(ibi[:-1])))
    downs = raw[::4]
    det = np.delete(raw, [101, 303, 505, 707])
    g = build_grid(det, downs, duration=float(raw[-1] + 1))
    assert not g.regular and g.bar_period > 2.5
    assert len(g.beats) == 400
    assert np.allclose(g.beats, raw[::2], atol=1e-6)
    assert _near(g.bars, downs, 1e-6)


# --- non-constant tempo -------------------------------------------------------------

def test_tempo_change_keeps_bars_on_counted_beats_despite_gaps_and_extras():
    a = 0.5 + np.arange(120) * (60 / 103)
    b = a[-1] + 60 / 111 + np.arange(160) * (60 / 111)
    true = np.concatenate((a, b))
    downs = true[::4]
    det = np.delete(true, [41, 202])                   # two missed beats
    det = np.sort(np.append(det, [true[70] + 0.29, true[150] + 0.27]))   # off-beat hits
    g = build_grid(det, downs, duration=float(true[-1] + 1))
    assert not g.regular
    assert len(g.beats) == len(true)                   # one entry per counted beat
    assert np.allclose(g.bars, downs[:len(g.bars)], atol=0.02)


def test_clean_beats_fills_gaps_and_drops_off_beat_hits():
    t = np.array([0.0, 0.5, 1.0, 2.0, 2.27, 2.5, 3.0, 3.5])
    out, k = clean_beats(t, 0.5)
    assert np.allclose(out, np.arange(8) * 0.5)
    assert k[4] == -1


# --- half-bar phase from the kick ----------------------------------------------------

RATE = 22050


def _drums(beats, gains, rate=RATE, dur=None):
    """Low 60 Hz kick bursts (40 ms, decaying) at each beat with the given gain."""
    n = int(rate * (dur or beats[-1] + 1))
    x = np.zeros(n)
    m = int(0.04 * rate)
    burst = np.sin(2 * np.pi * 60 * np.arange(m) / rate) * np.exp(-np.arange(m) / (0.01 * rate))
    for t, g in zip(beats, gains):
        i = int(t * rate)
        x[i:i + m] += g * burst[:len(x) - i]
    return np.stack((x, x), axis=1).astype(np.float32)


def _grid(beats, phase, votes):
    return Grid(beats=beats, bar_beat_index=phase, beats_per_bar=4, bpm=120.0,
                regular=True, drift_s=0.0, duration=float(beats[-1] + 1), phase_votes=votes)


def test_kick_strength_is_higher_on_louder_kicks():
    beats = 0.5 + np.arange(40) * 0.5
    gains = np.where(np.arange(40) % 2 == 0, 1.0, 0.25)
    k = kick_strength(_drums(beats, gains), RATE, beats)
    assert k[0::2].mean() > 1.3 * k[1::2].mean()


def test_split_votes_follow_the_stronger_kick_half_a_bar_away():
    beats = 0.5 + np.arange(120) * 0.5
    gains = np.where(np.arange(120) % 4 == 2, 1.0, 0.5)     # kick "1" on index 2
    g, info = resolve_half_bar_phase(_grid(beats, 0, [44, 0, 29, 0]),
                                     _drums(beats, gains), RATE)
    assert info["applied"] and g.bar_beat_index == 2


def test_confident_votes_are_not_overruled_by_the_kick():
    beats = 0.5 + np.arange(120) * 0.5
    gains = np.where(np.arange(120) % 4 == 2, 1.0, 0.5)
    g, info = resolve_half_bar_phase(_grid(beats, 0, [100, 0, 30, 0]),
                                     _drums(beats, gains), RATE)
    assert not info["applied"] and g.bar_beat_index == 0


def test_even_kick_keeps_the_voted_phase():
    beats = 0.5 + np.arange(120) * 0.5
    g, info = resolve_half_bar_phase(_grid(beats, 1, [0, 44, 0, 40]),
                                     _drums(beats, np.ones(120)), RATE)
    assert not info["applied"] and g.bar_beat_index == 1


def test_odd_meter_and_missing_votes_are_left_alone():
    beats = 0.5 + np.arange(90) * 0.5
    g3 = Grid(beats=beats, bar_beat_index=0, beats_per_bar=3, bpm=120.0, regular=True,
              drift_s=0.0, duration=46.0, phase_votes=[10, 9, 0])
    assert not resolve_half_bar_phase(g3, _drums(beats, np.ones(90)), RATE)[1]["applied"]
    g4 = _grid(beats, 0, None)
    assert not resolve_half_bar_phase(g4, _drums(beats, np.ones(90)), RATE)[1]["applied"]


def test_phase_votes_round_trip_and_old_records_load():
    beats = np.arange(64) * 0.5
    g = build_grid(beats, beats[1::4], duration=33.0)
    assert g.bar_beat_index == 1 and g.phase_votes[1] == max(g.phase_votes)
    again = Grid.from_json(g.to_json())
    assert again.phase_votes == g.phase_votes
    old = g.to_json()
    old.pop("phase_votes")
    assert Grid.from_json(old).phase_votes is None
