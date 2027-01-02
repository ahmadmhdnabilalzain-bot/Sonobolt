"""The made melody and chord sounds, on numbers: aliasing, pitch, clicks, headroom, mono, evenness, determinism.

``python tests/test_lean_producer_synth.py words`` prints what each sound measures (the source of its line of words),
``... time`` renders four minutes of each and says how long that took.
"""
from __future__ import annotations

import re
import sys
import time

import numpy as np
import pytest
from scipy.signal import butter, sosfilt

from djai.lean.loudness import k_weight
from djai.lean.producer import sound_registry, synth_dsp
from djai.lean.producer.sound_registry import Event

RATE = 44100
SOUNDS = {n: s for n, s in sorted(sound_registry.sounds().items()) if s.make.__module__.endswith("sounds_synth")}
NAMES = list(SOUNDS)
ASKED = {"lead.supersaw", "chords.supersaw", "lead.rave", "pluck.festival", "pluck.deep", "keys.organ", "keys.piano", "keys.epiano", "bell.fm",
         "mallet.made_marimba", "mallet.made_kalimba", "pad.warm", "pad.moving", "pad.dark", "stab.brass", "stab.noise", "lead.flute", "synth.pipe_airy",
         "synth.pluck_wood", "synth.pluck_bright", "string.guitar", "lead.vocal",
         "lead.pluck", "stab.saw", "synth.pluck_metal", "synth.reed_loud"}
STILL = {"movement": 0.0, "detune": 0.0, "glide": 0.0, "width": 0.0}          # one pitch, as narrow as the sound goes
RATIOS = {"bell.fm": np.abs(1 + 3.5 * np.arange(-4, 6)), "mallet.made_marimba": np.array([1, 3.99, 9.9]),
          "mallet.made_kalimba": np.array([1, 2, 6.27, 17.55])}


def play(name: str, notes, rate: int = RATE, **values) -> np.ndarray:
    """``notes``: ``(start, length, pitch, velocity)``."""
    s = SOUNDS[name]
    return s.make([Event(a, b, p, v, i) for i, (a, b, p, v) in enumerate(notes)], rate, s.values({k: v for k, v in values.items() if k in s.params}))


@pytest.fixture
def no_noise(monkeypatch):
    monkeypatch.setattr(synth_dsp, "noise", lambda note, low, high, channels=2: np.zeros((note.n, channels), np.float32))


@pytest.fixture
def one_voice(monkeypatch):
    """The unison voices all at the note itself; what they were is kept."""
    seen, real = [], synth_dsp.unison

    def unison(reader, cycles, voices, phases):
        seen.append(voices)
        return real(reader, cycles, [(0.0, pan, gain) for _, pan, gain in voices], phases)

    monkeypatch.setattr(synth_dsp, "unison", unison)
    return seen


def spectrum(x: np.ndarray, rate: int = RATE, pad: int = 1):
    n = len(x) * pad
    return np.fft.rfftfreq(n, 1 / rate), np.abs(np.fft.rfft(x * np.kaiser(len(x), 20.0), n))


def test_every_sound_that_was_asked_for_is_there():
    assert set(NAMES) == ASKED
    for name, s in SOUNDS.items():
        assert s.kind == "notes" and s.licence == "own synth" and s.ready() and s.words and s.low < s.high, name
        assert all(p.low <= p.default <= p.high for p in s.params.values()), name


@pytest.mark.parametrize("name", NAMES)
def test_nothing_lies_between_the_partials_above_minus_60_db(name, no_noise, one_voice):
    s = SOUNDS[name]
    for pitch in (s.low, (s.low + s.high) / 2 + 0.5, s.high - 0.37):
        y = play(name, [(0, 0.75, pitch, 1.0)], **{**STILL, "bright": 1.0, "release": 0.05, "decay": s.params["decay"].high if "decay" in s.params else 0})
        f, mag = spectrum(y[int(0.06 * RATE):int(0.72 * RATE), 0].astype(np.float64))
        f0 = float(synth_dsp.hz(pitch))
        partials = f0 * RATIOS.get(name, np.arange(1, int(22050 / f0) + 1))
        loose = (f >= 20) & (f <= 20000)
        for p in partials:
            loose &= np.abs(f - p) > min(30.0, 0.4 * f0)
        worst = 20 * np.log10(mag[loose].max() / mag.max() + 1e-12)
        assert worst < -60, f"{name} at MIDI {pitch:g}: {worst:.1f} dB between the partials"


@pytest.mark.parametrize("name", NAMES)
def test_moving_notes_do_not_alias(name, no_noise):
    """Glide, vibrato and swinging filters: the same notes made at four times the rate and brought down with a brick wall
    are the same sound, if nothing folded."""
    top = SOUNDS[name].high
    notes = [(0.0, 0.25, top - 12.5, 1.0), (0.2, 0.4, top, 1.0)]          # they overlap, so a sound that slides does
    values = {"glide": 0.12, "movement": 1.0, "width": 0.0, "detune": 0.0, "bright": 1.0}          # each takes those it has
    low, high = play(name, notes, **values).mean(axis=1), play(name, notes, rate=4 * RATE, **values).mean(axis=1)          # mono: the side filter differs a little by rate
    n = max(len(low), len(high) // 4 + 1)
    down = np.fft.irfft(np.fft.rfft(high.astype(np.float64), 4 * n)[:n // 2 + 1], n) / 4
    f, wrong = spectrum(np.pad(low, (0, n - len(low))) - down)
    _, right = spectrum(down)
    worst = 20 * np.log10(wrong[(f >= 20) & (f <= 19000)].max() / right.max() + 1e-12)
    assert worst < -60, f"{name}: {worst:.1f} dB"


def centre(x: np.ndarray, f0: float) -> float:
    """The middle of the power that lies within 60 cents of ``f0``."""
    f, mag = spectrum(x.astype(np.float64), pad=4)
    near = (f > f0 * 2 ** (-0.6 / 12)) & (f < f0 * 2 ** (0.6 / 12))
    power = mag[near] ** 2
    power[power < power.max() * 1e-3] = 0.0
    return float(np.sum(f[near] * power) / np.sum(power))


@pytest.mark.parametrize("name", NAMES)
def test_pitches_are_within_two_cents_quarter_tones_too(name, no_noise, one_voice):
    s = SOUNDS[name]
    for pitch in (round((s.low + s.high) / 2) - 5.5, round((s.low + s.high) / 2) + 6.5):
        y = play(name, [(0, 2.0, pitch, 0.9)], movement=0.0, glide=0.0, width=0.0, detune=0.45)
        f0 = float(synth_dsp.hz(pitch))
        off = 1200 * np.log2(centre(y[int(0.15 * RATE):int(1.9 * RATE), 0], f0) / f0)
        assert abs(off) < 1.0, f"{name} at MIDI {pitch:g} is {off:+.2f} cents off"
    for voices in one_voice:          # and detuned voices lie evenly about the note
        cents, weight = np.array([c for c, _, _ in voices]), np.array([g * g for _, _, g in voices])
        assert abs(np.sum(cents * weight) / np.sum(weight)) < 2.0, f"{name}: {voices}"


@pytest.mark.parametrize("name", NAMES)
def test_starts_ends_and_glides_do_not_click(name, no_noise):
    s = SOUNDS[name]
    mid = round((s.low + s.high) / 2)
    y = play(name, [(0.01, 0.3, mid, 1.0)], attack=0.002, release=0.01, width=0.0)
    peak = np.abs(y).max()
    first = int(0.01 * RATE)
    assert np.abs(y[:first]).max() < 1e-3 * peak and np.abs(y[first:first + 12]).max() < 0.12 * peak, f"{name} starts hard"
    assert np.abs(y[-20:]).max() < 0.01 * peak, f"{name} ends hard"
    if "glide" in s.params:          # legato: the second note takes over from the first without a step
        y = play(name, [(0.0, 0.3, mid, 1.0), (0.25, 0.3, mid + 7.5, 1.0)], glide=0.08, movement=0.0, width=0.0)[:, 0]
        step = np.abs(np.diff(y))
        join = slice(int(0.235 * RATE), int(0.29 * RATE))
        assert step[join].max() < 1.3 * max(step[:int(0.235 * RATE)].max(), step[int(0.29 * RATE):].max()), f"{name} clicks where it glides"


@pytest.mark.parametrize("name", NAMES)
def test_every_parameter_at_its_ends_gives_a_sound_that_starts_and_ends_quietly(name):
    s = SOUNDS[name]
    for end in ("low", "high"):
        values = {k: getattr(p, end) for k, p in s.params.items()}
        y = play(name, [(0, 0.03, s.low, 1.0), (0.05, 0.4, s.high, 0.2)], **values)          # the noises on
        peak = np.abs(y).max()
        assert np.isfinite(y).all() and 0.001 < peak <= 0.971, f"{name} {end}: peak {peak}"
        assert np.abs(y[0]).max() < 0.01 * peak and np.abs(y[-1]).max() < 0.01 * peak, f"{name} {end}"


@pytest.mark.parametrize("name", NAMES)
def test_every_parameter_changes_the_sound(name):
    s = SOUNDS[name]
    mid = round((s.low + s.high) / 2)
    notes = [(0.0, 0.12, mid, 0.9), (0.1, 0.4, mid + 5, 0.9)]          # a short one, for release; a long one, overlapping
    for k, p in s.params.items():
        a, b = play(name, notes, **{k: p.low}), play(name, notes, **{k: p.high})
        n = max(len(a), len(b))
        a, b = np.pad(a, ((0, n - len(a)), (0, 0))), np.pad(b, ((0, n - len(b)), (0, 0)))
        assert db(np.mean((a - b) ** 2), max(np.mean(a ** 2), np.mean(b ** 2))) > -40, f"{name}: {k} does nothing"


@pytest.mark.parametrize("name", NAMES)
def test_nothing_sounds_before_its_note(name):
    mid = round((SOUNDS[name].low + SOUNDS[name].high) / 2)
    y = play(name, [(0.2, 0.3, mid, 1.0)], width=1.0)
    assert np.abs(y[:int(0.2 * RATE)]).max() == 0.0, name


@pytest.mark.parametrize("name", NAMES)
def test_six_notes_at_once_do_not_clip(name):
    s = SOUNDS[name]
    for base in (s.low, (s.low + s.high) / 2 - 8):
        y = play(name, [(0, 0.5, base + step, 1.0) for step in (0, 4, 7, 10, 14, 17)])
        assert np.abs(y).max() < 0.96, f"{name}: {np.abs(y).max():.2f}"          # under PEAK: not even turned down


def db(a: float, b: float) -> float:
    return 10 * np.log10((a + 1e-20) / (b + 1e-20))


@pytest.mark.parametrize("name", [n for n in NAMES if SOUNDS[n].role == "chords"])
def test_notes_struck_together_make_no_click(name):
    s = SOUNDS[name]
    for base in (s.low + 1, (s.low + s.high) / 2 - 8, s.high - 10):
        for seconds in (0.18, 0.9):
            y = play(name, [(0.0, seconds, base + step, 0.75) for step in (0, 3, 7, 10)]).astype(np.float64)
            energy = np.concatenate([[0.0], np.cumsum((y ** 2).mean(axis=1))])
            loud = (energy[441:] - energy[:-441]).max() / 441                  # the loudest 10 ms of the chord
            assert db(float(np.abs(y).max()) ** 2, loud) <= 12.0, f"{name} at {base}, {seconds} s"


@pytest.mark.parametrize("name", NAMES)
def test_the_low_end_is_mono_and_the_wide_sound_folds_down(name):
    s = SOUNDS[name]
    wide = {"width": 1.0, "detune": 1.0} if "detune" in s.params else {"width": 1.0}
    y = play(name, [(0, 1.0, s.low, 1.0), (0, 1.0, s.low + 7, 1.0)], **wide).astype(np.float64)
    low = sosfilt(butter(8, 120, "low", fs=RATE, output="sos"), y, axis=0)
    mid, side = (low[:, 0] + low[:, 1]) / 2, (low[:, 0] - low[:, 1]) / 2
    if np.mean(mid ** 2) > 1e-4 * np.mean(y ** 2):          # there is a low end to speak of
        assert db(np.mean(side ** 2), np.mean(mid ** 2)) < -20, f"{name}: side under 120 Hz {db(np.mean(side ** 2), np.mean(mid ** 2)):.1f} dB"
    y = play(name, [(0, 1.0, (s.low + s.high) / 2, 1.0), (0, 1.0, (s.low + s.high) / 2 + 7, 1.0)], **wide).astype(np.float64)
    fold = db(np.mean(((y[:, 0] + y[:, 1]) / 2) ** 2), np.mean(y ** 2))
    assert fold > -3.0, f"{name}: {fold:.1f} dB in mono"


SUSTAINED = {"pad.warm": 1.2, "pad.dark": 2.2, "pad.moving": 0.6}          # measured after their slow attack


def level(name: str, pitch: float) -> float:
    """K-weighted, over the first 0.4 s; a pad: over 4 s after its attack, its filter still (its voices beat slowly)."""
    start, long = (SUSTAINED[name], 4.0) if name in SUSTAINED else (0.0, 0.4)
    y = play(name, [(0, start + long, pitch, 0.9)], **({"movement": 0.0} if name in SUSTAINED else {}))
    return db(float(np.sum(np.mean(k_weight(y.astype(np.float64), RATE)[int(start * RATE):int((start + long) * RATE)] ** 2, axis=0))), 1.0)


def levels(name: str) -> list[float]:
    s = SOUNDS[name]
    return [level(name, p) for p in np.linspace(s.low, s.high, 6).round() + [0, 0.5, 0, 0, 0.5, 0]]


@pytest.mark.parametrize("name", NAMES)
def test_loudness_is_even_over_the_playing_range(name):
    got = levels(name)
    assert max(got) - min(got) < 2.0, f"{name}: {[round(float(x), 1) for x in got]}"
    assert -30 < np.median(got) < -17, f"{name}: {np.median(got):.1f} dB"


@pytest.mark.parametrize("name", NAMES)
def test_the_same_events_give_the_same_samples(name):
    mid = round((SOUNDS[name].low + SOUNDS[name].high) / 2)
    notes = [(0.0, 0.2, mid, 0.8), (0.1, 0.2, mid + 3.5, 0.6), (0.4, 0.2, mid, 0.8)]
    a, b = play(name, notes), play(name, notes)
    assert a.dtype == np.float32 and a.ndim == 2 and a.shape[1] == 2 and np.array_equal(a, b) and np.isfinite(a).all()
    assert len(a) >= int(0.6 * RATE)


@pytest.mark.parametrize("name", [n for n, s in SOUNDS.items() if "glide" in s.params])
def test_a_slide_is_only_where_notes_overlap(name, no_noise, one_voice):
    mid = round((SOUNDS[name].low + SOUNDS[name].high) / 2)
    f0 = float(synth_dsp.hz(mid + 7))
    for second, slides in ((0.35, False), (0.25, True)):          # the first note is held to 0.3 s
        y = play(name, [(0.0, 0.3, mid, 0.9), (second, 0.4, mid + 7, 0.9)], glide=0.3, movement=0.0, width=0.0)[:, 0]
        f, mag = spectrum(y[int((second + 0.01) * RATE):int((second + 0.07) * RATE)].astype(np.float64), pad=8)
        near = (f > f0 * 0.6) & (f < f0 * 1.2)
        off = 1200 * np.log2(f[near][np.argmax(mag[near])] / f0)
        assert (off < -300) == slides, f"{name}: second note at {second} s begins {off:+.0f} cents from its pitch"


@pytest.mark.parametrize("name", [n for n, s in SOUNDS.items() if "tremolo" in s.params])
def test_tremolo_strikes_a_held_note_again_and_again(name, no_noise):
    mid = round((SOUNDS[name].low + SOUNDS[name].high) / 2)
    y = play(name, [(0.0, 1.0, mid, 0.9)], tremolo=10, decay=0.25)[:, 0].astype(np.float64)
    block = int(0.02 * RATE)
    loud = [np.sqrt(np.mean(y[int(i * 0.1 * RATE):int(i * 0.1 * RATE) + 2 * block] ** 2)) for i in range(10)]
    late = [np.sqrt(np.mean(y[int((i * 0.1 + 0.07) * RATE):int((i * 0.1 + 0.07) * RATE) + block] ** 2)) for i in range(10)]
    assert all(a > 1.4 * b for a, b in zip(loud[1:], late[1:])), f"{name}: {np.round(loud, 3)} {np.round(late, 3)}"


def test_no_events_make_no_sound():
    assert play("lead.supersaw", []).shape == (0, 2)


def test_a_score_takes_these_sounds():
    from djai.lean.producer import score
    one = {"bpm": 124, "bars": 16, "sections": [{"name": "a", "kind": "drop", "from": 1, "to": 17, "energy": 0.9}],
           "tracks": [{"name": "hook", "sound": "synth.pipe_airy", "values": {"breath": 0.8, "glide": 0.1},
                       "play": [{"notes": [[1, 1, 4, "E4-50"], [1, 5, 4, "F4"]], "bars": 1, "from": 1, "to": 17}]}]}
    assert score.check(one) == []


# ---- the words -------------------------------------------------------------------------------------------------------------

def measured(name: str) -> dict:
    """One note near the middle of the range (C4 where it has it), held 1 s (pads 3 s), at velocity 0.9 and the usual values.
    Attack: the time to half of the level it reaches. Spectrum: the centroid of the magnitudes of the first half second
    (pads: of the whole held note). Rings: the last time it is within 20 dB of its loudest. Side: side over mid."""
    s = SOUNDS[name]
    pitch = float(min(max(60, s.low), s.high))
    hold = 3.0 if name.startswith("pad.") else 1.0
    y = play(name, [(0, hold, pitch, 0.9)]).astype(np.float64)
    mono = y.mean(axis=1)
    block = int(0.03 * RATE)
    loud = np.sqrt(np.maximum(np.convolve(mono ** 2, np.ones(block) / block, "same"), 0.0))
    top = np.percentile(loud[:int(hold * RATE)], 99)
    fine = int(0.005 * RATE)
    quick = np.sqrt(np.maximum(np.convolve(mono ** 2, np.ones(fine) / fine)[:len(mono)], 0.0))
    attack = float(np.argmax(quick > 0.5 * top) / RATE)
    f, mag = spectrum(mono[:int(0.5 * RATE) if hold < 2 else int(hold * RATE)])
    keep = (f > 20) & (f < 20000)
    bright = float(np.sum(f[keep] * mag[keep]) / np.sum(mag[keep]))
    mid, side = (y[:, 0] + y[:, 1]) / 2, (y[:, 0] - y[:, 1]) / 2
    rings = float(np.flatnonzero(loud > 0.1 * loud.max())[-1] / RATE)
    return {"attack_ms": attack * 1000, "bright_hz": bright, "side_db": db(np.mean(side ** 2), np.mean(mid ** 2)), "rings_s": rings}


def test_the_words_say_what_is_measured():
    """Each line carries its measured figures; they hold within a third (attack) and a fifth (spectrum)."""
    for name, s in SOUNDS.items():
        said = re.search(r"attack (\d+) ms, spectrum about (\d+(?:\.\d+)?) (k?)Hz, (mono|narrow|wide)", s.words)
        assert said, f"{name}: {s.words}"
        got = measured(name)
        bright = float(said[2]) * (1000 if said[3] else 1)
        assert abs(got["attack_ms"] - int(said[1])) <= max(5, int(said[1]) / 3), f"{name}: attack {got['attack_ms']:.0f} ms"
        assert abs(got["bright_hz"] / bright - 1) < 0.2, f"{name}: spectrum {got['bright_hz']:.0f} Hz"
        wide = "mono" if got["side_db"] < -30 else "narrow" if got["side_db"] < -12 else "wide"
        assert said[4] == wide, f"{name}: side {got['side_db']:.1f} dB is {wide}"
        if rings := re.search(r"gone in (\d+(?:\.\d+)?) s", s.words):
            assert abs(got["rings_s"] / float(rings[1]) - 1) < 0.25, f"{name}: rings {got['rings_s']:.2f} s"


# ---- by hand -----------------------------------------------------------------------------------------------------------------

def four_minutes(name: str) -> tuple[float, int]:
    """A busy four-minute part at 128 beats a minute: a line in eighth notes, or a four-note chord on every beat (pads and
    the chord stack: every two bars, six notes)."""
    s, beat = SOUNDS[name], 60 / 128
    mid = (s.low + s.high) / 2
    if name.startswith("pad."):
        notes = [(b * 8 * beat, 8 * beat, mid + d, 0.8) for b in range(64) for d in (-9, -5, -2, 2, 5, 9)]
    elif s.role in ("chords", "texture"):
        notes = [(b * beat, beat * 0.9, mid - 5 + d + (b // 4) % 3, 0.8) for b in range(512) for d in (0, 3, 7, 10)]
    else:
        notes = [(i * beat / 2, beat * 0.45, mid + (0, 3, 7, 10, 12, 7, 5, 2)[i % 8] + (i // 32) % 3, 0.8) for i in range(1024)]
    t = time.time()
    play(name, notes)
    return time.time() - t, len(notes)


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "words"
    for n in sys.argv[2:] or NAMES:
        if what == "time":
            took, count = four_minutes(n)
            print(f"{n:18s} {took:6.1f} s for {count} notes")
        elif what == "words":
            m, got = measured(n), levels(n)
            print(f"{n:18s} attack {m['attack_ms']:5.0f} ms  spectrum {m['bright_hz']:6.0f} Hz  side {m['side_db']:6.1f} dB  "
                  f"rings {m['rings_s']:5.2f} s  level {np.median(got):6.1f} spread {max(got) - min(got):.1f} dB")
