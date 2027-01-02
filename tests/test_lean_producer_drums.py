"""The producer's synthesised drums and transitions, on numbers. What they sound like is not tested."""
import numpy as np
import pytest

from djai.lean.producer import risers, sound_registry, sounds_drums, yardstick
from djai.lean.producer.sound_registry import Event

RATE = 44100
DRUMS = {n: s for n, s in sound_registry.sounds().items() if getattr(s.make, "func", None) is sounds_drums._part}


def play(name, *hits, rate=RATE, **values):
    """``hits``: (seconds, velocity); ``nth`` counts up."""
    sound = DRUMS[name]
    return sound.make([Event(at, 0.1, 0, v, i) for i, (at, v) in enumerate(hits)], rate, sound.values(values))


def db(x):
    return 20 * np.log10(max(float(x), 1e-12))


def rms_db(x):
    return db(np.sqrt(np.mean(np.square(x, dtype=float))))


def centroid(x):
    mono = x.mean(axis=1)
    power = np.abs(np.fft.rfft(mono)) ** 2                       # no window: a hit may sit on the first sample
    return float(np.sum(np.fft.rfftfreq(len(mono), 1 / RATE) * power) / np.sum(power))


def test_every_family_is_there():
    assert {n.split(".")[0] for n in DRUMS} == {"kick", "clap", "snare", "hat", "ride", "shaker", "perc"}
    for style in ("punch", "house", "tech", "hard", "slap", "afro", "amapiano", "reggaeton"):
        assert DRUMS[f"kick.{style}"].role == "kick"
    assert DRUMS["shaker.soft"].role == DRUMS["shaker.bright"].role == "hats"       # the styles balance a shaker as a hat
    assert DRUMS["snare.rim"].role == "snare" and DRUMS["shaker.tambourine"].role == "percussion"
    for name in ("clap.club", "snare.rim", "snare.dembow", "hat.open", "hat.closed", "perc.doum", "perc.tek", "perc.ka", "perc.jingle_tek",
                 "perc.frame_doum", "perc.conga_low", "perc.tom_low", "perc.woodblock"):
        assert DRUMS[name].kind == "drum" and DRUMS[name].licence == "own synth"


def test_every_drum_but_a_clap_peaks_at_minus_three_ends_at_zero_and_is_the_same_twice():
    for name in DRUMS:
        y = play(name, (0.0, 1.0))
        assert y.dtype == np.float32 and y.ndim == 2 and y.shape[1] == 2, name
        if name.startswith("clap."):        # claps are set by loudness, so that one can be swapped for another
            assert db(np.abs(y).max()) < 0.0, name
        else:
            assert db(np.abs(y).max()) == pytest.approx(-3.0, abs=0.1), name
        assert np.abs(y[-1]).max() < 1e-6 and np.abs(y[-20:]).max() < 0.02, name          # no click at the end
        assert np.abs(y[0]).max() < 0.35, name
    for name in ("kick.house", "clap.club", "shaker.soft"):
        np.testing.assert_array_equal(play(name, (0, 1), (0.5, 0.5)), play(name, (0, 1), (0.5, 0.5)))


def test_every_drum_strikes_on_its_written_time_and_rings_out():
    """Read as the yardstick and the checks read a drum: the steepest rise; a clap's loudest sample is its first hand too."""
    for name in DRUMS:
        for nth in (0, 1):
            sound = DRUMS[name]
            y = sound.make([Event(yardstick.PRE, 0.1, 0, 0.8, nth)], RATE, sound.values()).astype(float)
            assert -1.0 < yardstick.strikes(y.mean(axis=1)) < 6.0, (name, nth)
            if name.startswith("clap."):
                loudest = np.argmax(np.abs(y).max(axis=1)) / RATE - yardstick.PRE
                assert loudest < 0.008, (name, nth, loudest)
            if not name.startswith("kick."):                  # a kick is gated: still sounding when its fade begins
                assert db(np.abs(y[-int(0.005 * RATE):]).max() / np.abs(y).max()) < -40, (name, nth)


def test_velocity_repeats_and_an_empty_part():
    assert db(np.abs(play("snare.house", (0, 0.3))).max()) < db(np.abs(play("snare.house", (0, 1.0))).max()) - 10
    for name in ("snare.house", "hat.closed", "clap.club", "perc.conga_low"):
        y = play(name, (0.0, 1.0), (2.0, 1.0))
        n = min(2 * RATE, len(y) - 2 * RATE)
        first, second = y[:n], y[2 * RATE:2 * RATE + n]
        assert not np.array_equal(first, second), name
        assert abs(rms_db(first) - rms_db(second)) < 2.0, name                          # a little, not another drum
    assert DRUMS["hat.closed"].make([], RATE, {"tune": 0, "length": 1}).shape == (0, 2)


def _pitch(y, a, b):
    """Hz between ``a`` and ``b`` seconds, from the rising zero crossings."""
    x = y[int(a * RATE):int(b * RATE), 0].astype(float)
    i = np.flatnonzero((x[:-1] < 0) & (x[1:] >= 0))
    at = i - x[i] / (x[i + 1] - x[i])
    return RATE * (len(at) - 1) / (at[-1] - at[0])


@pytest.mark.parametrize("style", sorted(sounds_drums.KICKS))
def test_a_kick_ends_on_the_pitch_asked_for_and_is_mono(style):
    for tune, length in ((41.2, 0.3), (55.0, 0.5), (73.4, 0.9)):
        y = play(f"kick.{style}", (0.0, 1.0), tune=tune, length=length)
        assert _pitch(y, 0.5 * length, length - 0.012) == pytest.approx(tune, abs=1.0), (tune, length)
        np.testing.assert_array_equal(y[:, 0], y[:, 1])
        assert len(y) == int(round(length * RATE))


def test_a_kick_starts_in_the_same_phase_each_hit_and_cuts_its_own_tail():
    y = play("kick.tech", (0.0, 1.0), (1.0, 1.0), click=0)
    n = int(0.27 * RATE)
    a, b = y[:n, 0], y[RATE:RATE + n, 0]
    assert np.abs(a / np.abs(a).max() - b / np.abs(b).max()).max() < 1e-5
    long = play("kick.afro", (0.0, 1.0), (0.25, 1.0), length=1.5)
    alone = play("kick.afro", (0.0, 1.0), length=1.5)
    assert np.abs(long[int(0.27 * RATE):]).max() <= np.abs(alone).max() + 1e-3           # nothing piles up


def test_the_groove_hat_opens_on_X_and_the_next_stroke_shuts_it():
    ring = slice(int(0.35 * RATE), int(0.5 * RATE))
    assert rms_db(play("hat.groove", (0.0, 1.0))[ring]) > -45                             # open: still ringing
    assert len(play("hat.groove", (0.0, 0.8))) < 0.2 * RATE                               # closed: over at once
    shut = play("hat.groove", (0.0, 1.0), (0.2, 0.8))
    assert rms_db(shut[ring]) < -60
    assert rms_db(play("hat.groove", (0.0, 1.0), (0.0, 1.0), (0.2, 0.8))[ring]) < -60      # two at once are both shut
    assert rms_db(play("hat.open", (0.0, 1.0), (0.2, 0.05))[int(0.5 * RATE):]) < rms_db(play("hat.open", (0.0, 1.0))[int(0.5 * RATE):]) - 8


def test_a_shaker_goes_forward_and_back():
    y = play("shaker.soft", (0.0, 1.0), (0.5, 1.0))
    forward, back = y[:int(0.2 * RATE)], y[int(0.5 * RATE):int(0.7 * RATE)]
    assert np.abs(back).max() < 0.8 * np.abs(forward).max()
    assert np.argmax(np.abs(back).max(axis=1)) > np.argmax(np.abs(forward).max(axis=1))
    assert centroid(back) < centroid(forward)


def test_distortion_and_squares_do_not_fold_back():
    t = np.arange(RATE) / RATE
    signals = [(f, sounds_drums._drive(0.95 * np.sin(2 * np.pi * f * t), 1.0)) for f in (97.0, 997.0, 4987.0)]
    signals.append((800.0, sounds_drums._square(t, RATE, 800.0)))
    for hz, y in signals:
        y = y[2000:-2000]
        spec = np.abs(np.fft.rfft(y * np.kaiser(len(y), 14)))
        f = np.fft.rfftfreq(len(y), 1 / RATE)
        harmonic = (np.abs(f - hz * np.round(f / hz)) < 15)                               # 0 Hz included
        assert db(spec[~harmonic].max() / spec.max()) < -60, hz


# ---- transitions -------------------------------------------------------------------------------------------------------
def beats(y, bpm):
    n = int(round(60 / bpm * RATE))
    return [y[i * n:(i + 1) * n] for i in range(int(round(len(y) / n)))]


@pytest.mark.parametrize("bars,bpm", [(1, 180), (2, 122), (4, 60), (8, 140), (16, 150)])
def test_every_transition_is_exactly_as_long_as_asked(bars, bpm):
    seconds = bars * 4 * 60 / bpm
    for kind in risers.KINDS:
        y = risers.make(kind, seconds, bpm, RATE, key="F# minor")
        assert y.shape == (int(round(seconds * RATE)), 2) and y.dtype == np.float32, kind
        assert np.abs(y[-1]).max() < 1e-6, kind
        if kind != "silence":
            assert db(np.abs(y).max()) == pytest.approx(-3.0, abs=0.1), kind


@pytest.mark.parametrize("kind", ["riser", "snare_roll", "reverse"])
@pytest.mark.parametrize("bars,bpm", [(1, 128), (8, 124)])
def test_the_climb_is_steady_to_the_end(kind, bars, bpm):
    parts = beats(risers.make(kind, bars * 240 / bpm, bpm, RATE, key="A minor"), bpm)
    loud, bright = [rms_db(p) for p in parts], [centroid(p) for p in parts]
    assert all(b > a for a, b in zip(loud, loud[1:])), loud
    assert all(b > 0.95 * a for a, b in zip(bright, bright[1:])), bright                  # noise wobbles by a few per cent
    quarter = max(1, len(parts) // 4)
    means = [np.mean(bright[i:i + quarter]) for i in range(0, len(bright), quarter)]
    assert all(b > a for a, b in zip(means, means[1:])) and means[-1] > 1.5 * means[0], means
    assert loud[-1] - loud[0] > 15
    assert risers.peak_at(kind, 3.5) == 3.5


def test_a_downlifter_falls_and_the_hits_lie_at_their_start():
    parts = beats(risers.make("downlifter", 8.0, 120, RATE), 120)
    assert all(rms_db(b) < rms_db(a) for a, b in zip(parts, parts[1:]))
    assert centroid(parts[-1]) < 0.3 * centroid(parts[0])
    for kind in ("downlifter", "impact", "crash"):
        assert risers.peak_at(kind, 4.0) == 0.0
        y = risers.make(kind, 4.0, 120, RATE)
        assert rms_db(y[:RATE // 4]) > rms_db(y[-RATE // 4:]) + 12, kind


def test_the_roll_goes_from_quarters_to_thirty_seconds():
    for total in (4, 8, 64):
        steps = [step for _, step in risers.roll_hits(total)]
        assert sorted(set(steps), reverse=True) == [1.0, 0.5, 0.25, 0.125] and steps == sorted(steps, reverse=True)
        assert sum(steps) == pytest.approx(total)


def _strongest(x, low, high):
    spec = np.abs(np.fft.rfft(x * np.hanning(len(x)), 1 << 18))
    f = np.fft.rfftfreq(1 << 18, 1 / RATE)
    band = (f >= low) & (f <= high)
    return float(f[band][spec[band].argmax()])


def test_the_tones_are_tuned_to_the_key():
    y = risers.make("impact", 4.0, 120, RATE, key="F minor")[:, 0]
    assert _strongest(y[RATE // 2:2 * RATE], 25, 70) == pytest.approx(43.65, abs=0.7)      # the sub drop ends on F1
    y = risers.make("impact", 4.0, 120, RATE, key="A minor", cents=-50)[:, 0]
    assert _strongest(y[RATE // 2:2 * RATE], 25, 70) == pytest.approx(55.0 * 2 ** (-50 / 1200), abs=0.7)
    y = risers.make("riser", 8.0, 120, RATE, key="D major").mean(axis=1)
    assert _strongest(y[-RATE // 10:], 400, 750) == pytest.approx(4 * 146.83, rel=0.02)      # two octaves up, on D
    assert not np.array_equal(risers.make("riser", 2, 120, RATE, seed=1), risers.make("riser", 2, 120, RATE, seed=2))
    np.testing.assert_array_equal(risers.make("crash", 2, 120, RATE, seed=3), risers.make("crash", 2, 120, RATE, seed=3))


def test_a_wrong_kind_or_length_is_refused():
    with pytest.raises(ValueError):
        risers.make("whoosh", 1, 120, RATE)
    with pytest.raises(ValueError):
        risers.make("riser", 0, 120, RATE)
