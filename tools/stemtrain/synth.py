"""Synthetic EDM-style songs with exact stems, for the drums fine-tune (FINETUNE-PLAN 3.2 and 3.3).

``render(seed, seconds, pool=None, grooves=None) -> {"drums", "bass", "melody", "vocals", "mixture"}``: stereo
float32 at 44.1 kHz, the four stems summing to ``mixture`` (the owner's four stems; melody is everything else). Everything is DSP we wrote, plus optional CC0 and
CC BY files from ``sources.json`` (vocals, 808 one-shots, synth loops) and Groove MIDI drum patterns (CC BY 4.0).

Target definition, fixed before rendering: "drums" is kit hits (kick attack and body, about 150 ms); 808 and sub
notes are "bass" (with the reese or sub line), even when an 808 sits on a kick; risers and sweeps are "melody".
EDM shaping, inside the stems so the targets stay exact: sidechain ducking of every non-drum part keyed to the kick
(p 0.7, 3 to 12 dB, release 80 to 250 ms); an 808 under each kick in half the songs (-6 to +3 dB re the kick);
mastering as a gain envelope computed on the full mix (2 to 12 dB of reduction) and multiplied into every stem.
No clipping: it is not linear and would break the sum.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from scipy.ndimage import maximum_filter1d, minimum_filter1d
from scipy.signal import butter, fftconvolve, lfilter, sosfilt

SR = 44100
STYLES = {"four_floor": (118, 132), "trance": (132, 142), "breakbeat": (160, 176), "halftime": (136, 150)}


@dataclass
class Pool:
    """External audio by role: ``vocals`` and ``eight08`` are any length; ``synth_loops`` maps a tempo to loops."""
    vocals: list[np.ndarray] = field(default_factory=list)
    eight08: list[np.ndarray] = field(default_factory=list)
    synth_loops: dict[int, list[np.ndarray]] = field(default_factory=dict)


# --------------------------------------------------------------------------- voices (mono, float32)
def _t(seconds: float) -> np.ndarray:
    return np.arange(int(seconds * SR)) / SR


def _env(seconds: float, tau: float, attack: float = 0.001) -> np.ndarray:
    t = _t(seconds)
    return np.minimum(1.0, t / attack) * np.exp(-t / tau)


def _band(x: np.ndarray, lo: float | None, hi: float | None, order: int = 2) -> np.ndarray:
    if lo and hi:
        sos = butter(order, (lo, hi), "bandpass", fs=SR, output="sos")
    elif lo:
        sos = butter(order, lo, "highpass", fs=SR, output="sos")
    else:
        sos = butter(order, hi, "lowpass", fs=SR, output="sos")
    return sosfilt(sos, x)


def _sweep(f0: float, f1: float, tau: float, seconds: float) -> np.ndarray:
    """Sine whose frequency falls exponentially from f0 to f1 with time constant tau."""
    t = _t(seconds)
    f = f1 + (f0 - f1) * np.exp(-t / tau)
    return np.sin(2 * np.pi * np.cumsum(f) / SR)


def kit(rng: np.random.Generator) -> dict[str, np.ndarray]:
    """A random electronic kit: one sample per voice."""
    noise = lambda s: rng.standard_normal(int(s * SR))  # noqa: E731
    kick_len = rng.uniform(0.15, 0.3)
    kick = _sweep(rng.uniform(150, 320), rng.uniform(42, 62), rng.uniform(0.02, 0.05), kick_len) * _env(kick_len, rng.uniform(0.04, 0.09))
    kick[:220] += _band(noise(0.005), 2000, None) * rng.uniform(0.2, 0.6)
    snare = (_sweep(rng.uniform(200, 260), 180, 0.03, 0.25) * _env(0.25, 0.04) * rng.uniform(0.3, 0.8)
             + _band(noise(0.25), rng.uniform(1500, 3000), 9000) * _env(0.25, rng.uniform(0.05, 0.12)))
    burst = np.concatenate([_env(0.011, 0.004) for _ in range(3)] + [_env(0.2, rng.uniform(0.04, 0.08))])
    clap = _band(noise(len(burst) / SR), 900, 2600) * burst
    hat_c = _band(noise(0.08), rng.uniform(6000, 9000), None, 4) * _env(0.08, rng.uniform(0.012, 0.03))
    hat_o = _band(noise(0.5), rng.uniform(6000, 9000), None, 4) * _env(0.5, rng.uniform(0.12, 0.25))
    partials = rng.uniform(300, 900) * np.array([1.0, 1.48, 1.93, 2.53, 3.11, 3.79])
    ride = _band(sum(np.sign(np.sin(2 * np.pi * f * _t(1.2))) for f in partials), 3000, None) * _env(1.2, 0.5) * 0.15
    crash = _band(noise(2.0), 4000, None, 2) * _env(2.0, rng.uniform(0.6, 1.0))
    tom = _sweep(rng.uniform(140, 220), rng.uniform(70, 110), 0.08, 0.35) * _env(0.35, 0.12)
    voices = {"kick": kick, "snare": snare, "clap": clap, "hat_c": hat_c, "hat_o": hat_o, "ride": ride,
              "crash": crash, "tom": tom}
    return {k: (v / (np.max(np.abs(v)) + 1e-9)).astype(np.float32) for k, v in voices.items()}


def saw(freq: float, seconds: float, rng: np.random.Generator, voices: int = 1, detune: float = 0.0) -> np.ndarray:
    """Detuned saw stack (the supersaw when voices > 1), lowpassed at 6 kHz to keep the naive saw's aliasing low."""
    t = _t(seconds)
    cents = np.linspace(-detune, detune, voices) if voices > 1 else [0.0]
    x = sum(2 * ((freq * 2 ** (c / 1200) * t + rng.random()) % 1.0) - 1 for c in cents) / voices
    return _band(x, None, 6000)


# --------------------------------------------------------------------------- patterns
def pattern(style: str, bars: int, rng: np.random.Generator) -> list[tuple[float, str, float]]:
    """Drum hits as (beat, voice, velocity) on a 16th grid, with a crash every 8 bars."""
    hits = []
    for bar in range(bars):
        b0 = 4 * bar
        steps = {"four_floor": {"kick": [0, 4, 8, 12], "clap": [4, 12], "hat_c": [2, 6, 10, 14]},
                 "trance": {"kick": [0, 4, 8, 12], "snare": [4, 12], "hat_o": [2, 6, 10, 14]},
                 "breakbeat": {"kick": [0, 10], "snare": [4, 12], "hat_c": list(range(0, 16, 2))},
                 "halftime": {"kick": [0] + sorted(rng.choice(range(3, 16), 2, replace=False).tolist()),
                              "snare": [8], "hat_c": list(range(16))}}[style]
        for voice, ss in steps.items():
            hits += [(b0 + s / 4, voice, rng.uniform(0.75, 1.0)) for s in ss]
        if rng.random() < 0.3:
            hits += [(b0 + s / 4, "hat_c", rng.uniform(0.4, 0.7)) for s in range(1, 16, 2)]
        if rng.random() < 0.15:
            hits += [(b0 + s / 4, rng.choice(["ride", "hat_o"]), rng.uniform(0.5, 0.8)) for s in (2, 6, 10, 14)]
        if bar % 8 == 0:
            hits.append((b0, "crash", rng.uniform(0.6, 0.9)))
        if bar % 8 == 7 and rng.random() < 0.5:
            hits += [(b0 + 3 + s / 4, "tom", rng.uniform(0.6, 0.9)) for s in range(4)]
    return hits


GM_TO_VOICE = {35: "kick", 36: "kick", 37: "clap", 38: "snare", 39: "clap", 40: "snare", 42: "hat_c", 44: "hat_c",
               46: "hat_o", 49: "crash", 57: "crash", 51: "ride", 59: "ride", 53: "ride", 41: "tom", 43: "tom",
               45: "tom", 47: "tom", 48: "tom", 50: "tom"}


def groove_hits(notes: list[tuple[float, int, int]], bars: int) -> list[tuple[float, str, float]]:
    """Groove MIDI notes (beat, GM note, velocity) looped to ``bars`` 4/4 bars, mapped to our kit's voices."""
    length = max(4.0, np.ceil(max(b for b, _, _ in notes) / 4) * 4)
    out = []
    for rep in range(int(np.ceil(4 * bars / length))):
        out += [(rep * length + b, GM_TO_VOICE[n], v / 127) for b, n, v in notes if n in GM_TO_VOICE]
    return [h for h in out if h[0] < 4 * bars]


# --------------------------------------------------------------------------- placing and shaping
def place(n: int, events: list[tuple[float, np.ndarray, float]]) -> np.ndarray:
    """Mono buffer of ``n`` samples with each (seconds, sample, gain) added in."""
    out = np.zeros(n, np.float32)
    for t, x, g in events:
        i = int(t * SR)
        if 0 <= i < n:
            m = min(len(x), n - i)
            out[i:i + m] += g * x[:m]
    return out


def pan(x: np.ndarray, position: float) -> np.ndarray:
    """Equal-power pan, position -1 (left) to 1 (right): (n, 2)."""
    a = (position + 1) * np.pi / 4
    return np.stack([x * np.cos(a), x * np.sin(a)], axis=1).astype(np.float32)


def duck(n: int, kicks_s: list[float], depth_db: float, release_s: float) -> np.ndarray:
    """Sidechain gain: a dip of ``depth_db`` at each kick (5 ms attack), recovering with ``release_s``."""
    k = np.arange(int(5 * release_s * SR)) / SR
    kernel = np.minimum(1.0, k / 0.005) * np.exp(-k / release_s)
    kernel /= kernel.max()                                  # the full depth is reached at the dip's bottom
    train = np.zeros(n)
    train[[int(t * SR) for t in kicks_s if t * SR < n]] = 1.0
    depth = np.minimum(1.0, fftconvolve(train, kernel)[:n])
    return (1 - (1 - 10 ** (-depth_db / 20)) * depth).astype(np.float32)


def master_gain(mix: np.ndarray, reduction_db: float, release_s: float = 0.08) -> np.ndarray:
    """A limiter's gain envelope on the full mix: the threshold sits ``reduction_db`` under the mix's 99.5th-percentile
    peak, and every peak above it is pulled down to it (3 ms look-ahead, ``release_s`` release), so loud passages lose
    about ``reduction_db``. Multiplying every stem by it keeps their sum equal to the loud mix."""
    peak = maximum_filter1d(np.max(np.abs(mix), axis=1), int(0.003 * SR))
    threshold = np.percentile(peak, 99.5) * 10 ** (-reduction_db / 20) + 1e-9
    g = np.minimum(1.0, threshold / (peak + 1e-9))
    g = minimum_filter1d(g, int(0.003 * SR))
    a = np.exp(-1 / (release_s * SR))
    smooth = lfilter([1 - a], [1, -a], g - 1) + 1          # one pole towards 1; dips start at full depth
    return np.minimum(g, smooth).astype(np.float32)


def tile(x: np.ndarray, n: int) -> np.ndarray:
    x = x if x.ndim == 2 else np.stack([x, x], axis=1)
    return np.tile(x, (int(np.ceil(n / len(x))), 1))[:n].astype(np.float32)


# --------------------------------------------------------------------------- the song
def _chords(rng: np.random.Generator, bars: int) -> list[float]:
    """Root frequency per bar from a random 4-chord minor progression."""
    root = 36 + rng.integers(0, 12)
    prog = rng.choice([[0, 8, 3, 10], [0, 5, 8, 7], [0, 10, 8, 7], [0, 3, 8, 10]])
    return [440 * 2 ** ((root + prog[b % 4] - 69) / 12) for b in range(bars)]


def _pads(n, bar_s, roots, rng) -> np.ndarray:
    """Supersaw minor triads, one per bar: plucky stabs or slow pads by the envelope drawn."""
    attack, decay = rng.uniform(0.005, 0.3), rng.uniform(0.3, 3.0)
    events = [(b * bar_s, sum(saw(2 * f * 2 ** (i / 12), bar_s, rng, 7, rng.uniform(10, 30)) for i in (0, 3, 7))
               * _env(bar_s, decay, attack), 0.25) for b, f in enumerate(roots)]
    return np.stack([place(n, events)] * 2, axis=1) * np.float32([1.0, 0.97])


def _arp(n, bar_s, roots, rng) -> np.ndarray:
    """A 16th-note pluck arpeggio on the chord tones."""
    events = [(b * bar_s + s * bar_s / 16, saw(4 * f * 2 ** (rng.choice([0, 3, 7, 12]) / 12), 0.2, rng) * _env(0.2, 0.05), 0.2)
              for b, f in enumerate(roots) for s in range(16) if rng.random() < 0.6]
    return pan(place(n, events), rng.uniform(-0.6, 0.6))


def _low(n, bar_s, roots, rng) -> np.ndarray:
    """Reese (two detuned saws) or sub sine on the root, below 400 Hz."""
    reese = rng.random() < 0.5
    events = [(b * bar_s, saw(f, bar_s, rng, 2, rng.uniform(5, 20)) if reese else np.sin(2 * np.pi * f * _t(bar_s)), 0.4)
              for b, f in enumerate(roots)]
    return pan(_band(place(n, events), None, 400), 0.0)


def _808s(n, bar_s, roots, kicks, rng, pool: Pool | None) -> np.ndarray:
    """An 808 under each kick, -6 to +3 dB re the kick: a CC0 one-shot or our own gliding, saturated sine."""
    gain = 10 ** (rng.uniform(-6, 3) / 20)
    shot = pool.eight08[rng.integers(len(pool.eight08))].mean(1) if pool and pool.eight08 and rng.random() < 0.5 else None
    decay = rng.uniform(0.2, 0.5)

    def note(t):
        f = roots[min(int(t / bar_s), len(roots) - 1)]
        return shot if shot is not None else np.tanh(2 * _sweep(1.2 * f, f, 0.05, 0.8)) * _env(0.8, decay)
    return pan(place(n, [(t, note(t), gain) for t in kicks]), 0.0)


def _risers(n, bar_s, bars, rng) -> np.ndarray:
    """A noise riser into every 8th bar."""
    m = int(4 * bar_s * SR)
    events = [(b * bar_s - 4 * bar_s, _band(rng.standard_normal(m), 500, 8000) * np.linspace(0, 1, m) ** 2, 0.15)
              for b in range(8, bars, 8)]
    return pan(place(n, events), rng.uniform(-0.3, 0.3))


def _bass(n: int, bar_s: float, roots: list[float], kicks: list[float], rng, pool: Pool | None) -> np.ndarray:
    """The low line, plus an 808 under each kick in half the songs. 808s are bass by the target rule."""
    parts = [_low(n, bar_s, roots, rng)]
    if rng.random() < 0.5:
        parts.append(_808s(n, bar_s, roots, kicks, rng, pool))
    return sum(p * rng.uniform(0.5, 1.0) for p in parts).astype(np.float32)


def _melody(n: int, bar_s: float, roots: list[float], rng, pool: Pool | None, bpm: int) -> np.ndarray:
    """Chords, arp, risers and, at the loops' tempo, a CC BY synth loop."""
    parts = [_pads(n, bar_s, roots, rng), _arp(n, bar_s, roots, rng), _risers(n, bar_s, len(roots), rng)]
    if pool and bpm in pool.synth_loops and rng.random() < 0.5:
        loops = pool.synth_loops[bpm]
        parts.append(tile(loops[rng.integers(len(loops))], n) * rng.uniform(0.2, 0.5))
    return sum(p * rng.uniform(0.5, 1.0) for p in parts).astype(np.float32)


def _vocals(n: int, rng, pool: Pool | None) -> np.ndarray:
    if not pool or not pool.vocals or rng.random() > 0.3:
        return np.zeros((n, 2), np.float32)
    v = tile(pool.vocals[rng.integers(len(pool.vocals))], n)
    v = np.roll(v, rng.integers(n), axis=0)
    gate = np.repeat(rng.random(int(np.ceil(n / (4 * SR)))) < 0.6, 4 * SR)[:n, None]
    return (v * gate * rng.uniform(0.3, 0.8)).astype(np.float32)


def balance(x: np.ndarray, ref: np.ndarray, db: float) -> np.ndarray:
    """``x`` scaled to ``db`` re ``ref`` by RMS (silence stays silent)."""
    rms = lambda y: np.sqrt(np.mean(y ** 2)) + 1e-12  # noqa: E731
    return x if rms(x) < 1e-9 else x * (rms(ref) / rms(x) * 10 ** (db / 20))


def spread(voice: str, rng) -> float:
    """Kick, snare and clap in the centre; hats, ride and toms panned up to 40 %."""
    return rng.uniform(-0.4, 0.4) if voice.startswith(("hat", "ride", "tom")) else 0.0


def render(seed: int, seconds: float = 60.0, pool: Pool | None = None,
           grooves: list[list[tuple[float, int, int]]] | None = None) -> dict[str, np.ndarray]:
    rng = np.random.default_rng(seed)
    style = rng.choice(list(STYLES))
    bpm = int(rng.integers(*STYLES[style]))
    if pool and pool.synth_loops and rng.random() < 0.2:
        bpm = int(rng.choice(list(pool.synth_loops)))
    bar_s = 240.0 / bpm
    bars, n = int(np.ceil(seconds / bar_s)), int(seconds * SR)
    hits = groove_hits(grooves[rng.integers(len(grooves))], bars) if grooves and rng.random() < 0.4 else pattern(style, bars, rng)
    silent = {b for b in range(bars) if rng.random() < 0.2}    # breakdowns: music without drums
    hits = [h for h in hits if int(h[0] // 4) not in silent]
    voices, beat_s = kit(rng), bar_s / 4
    drums = sum(pan(place(n, [(b * beat_s, voices[v], g) for b, v, g in hits if v == name]), spread(name, rng))
                for name in voices)
    kicks = [b * beat_s for b, v, _ in hits if v == "kick"]
    roots = _chords(rng, bars)
    music = {"bass": _bass(n, bar_s, roots, kicks, rng, pool), "melody": _melody(n, bar_s, roots, rng, pool, bpm)}
    if rng.random() < 0.7:                                    # sidechain: every non-drum part ducks to the kick
        g = duck(n, kicks, rng.uniform(3, 12), rng.uniform(0.08, 0.25))[:, None]
        music = {k: v * g for k, v in music.items()}
    rest = music["bass"] + music["melody"]
    stems = {"drums": balance(drums, rest, rng.uniform(-6, 3)), **music,
             "vocals": balance(_vocals(n, rng, pool), rest, rng.uniform(-9, 0))}
    stems = {k: v / (np.max(np.abs(sum(stems.values()))) + 1e-9) for k, v in stems.items()}
    g = master_gain(sum(stems.values()), rng.uniform(2, 12))[:, None]
    stems = {k: (v * g).astype(np.float32) for k, v in stems.items()}
    peak = max(np.max(np.abs(x)) for x in (*stems.values(), sum(stems.values()))) + 1e-9   # 16-bit files never clip
    stems = {k: (v * 0.98 / peak).astype(np.float32) for k, v in stems.items()}
    return {**stems, "mixture": sum(stems.values()).astype(np.float32), "meta": {"seed": seed, "style": str(style), "bpm": bpm}}


STEMS = ("drums", "bass", "melody", "vocals")


def write(song: dict, folder: Path) -> None:
    """The four stems as 16-bit WAVs; the mixture is their sum, made at load time, so it is exact by construction."""
    import soundfile as sf
    folder.mkdir(parents=True, exist_ok=True)
    for k in STEMS:
        sf.write(str(folder / f"{k}.wav"), song[k], SR, subtype="PCM_16")
