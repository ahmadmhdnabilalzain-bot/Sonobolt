"""One yardstick for every sound in the registry (DJAI-683): level, pitch and octave, onset, velocity, cleanness, speed,
all measured the same way, whoever built the sound.

    python -m djai.lean.producer.yardstick write      # measure every ready sound: the table, the data file (minutes)
    python -m djai.lean.producer.yardstick one kick.punch

``sound_yardstick.json`` beside this module holds per sound ``level_db`` (what to add so that it stands at its role's level
on the part below) and ``onset_ms``: written start to where the sound strikes. For a drum that is the steepest rise, as ``checks`` times a drum
track, but not fooled by the cycles of a low drum or by a swell after it is already loud (``strikes``); for a pitched sound, half the peak of its attack (a held note's steepest rise may fall anywhere). ``slow``
marks a pitched attack that is long by design and should not be shifted. The table is ``docs/research/producer/SOUNDS.md``.

What it cannot tell: nothing here says whether a sound is good, and "level" is BS.1770 loudness, which undercounts deep bass
and short clicks compared with ears in a club.
"""
from __future__ import annotations

import json
import multiprocessing
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy.fft import next_fast_len
from scipy.ndimage import uniform_filter1d
from scipy.signal import butter, hilbert, sosfiltfilt

from . import sound_registry
from .render_mix import loudness
from .sound_registry import Event, Sound

RATE = 44100
BPM = 124.0
SIXTEENTH = 60.0 / BPM / 4
PRE = 0.25                                     # seconds of silence before the note whose onset is read
TABLE = Path(__file__).with_name("sound_yardstick.json")
PAGE = Path(__file__).resolve().parents[4] / "docs" / "research" / "producer" / "SOUNDS.md"

# the usual part of a role: sixteenth of a bar each event starts on, how long it is held (sixteenths), notes above the base
PARTS = {"kick": ((0, 4, 8, 12), 2, (0,)), "snare": ((4, 12), 2, (0,)), "hats": ((0, 2, 4, 6, 8, 10, 12, 14), 1, (0,)),
         "percussion": ((0, 3, 6, 10, 12), 2, (0,)), "fx": ((0,), 8, (0,)),
         "bass": ((0, 2, 4, 6, 8, 10, 12, 14), 1.8, (0, 0, 12, 0, 7, 0, 5, 3)),
         "lead": ((0, 2, 4, 6, 8, 10, 12, 14), 1.8, (0, 2, 4, 7, 4, 2, 0, -3)),
         "chords": ((0, 8), 7, (0,)), "texture": ((0,), 15, (0,))}
BASE = {"bass": 38, "lead": 69, "chords": 60, "texture": 57}
CHORD = (0, 4, 7)
SLOW_MS = 60.0                                 # from first heard to half its peak: longer is an attack meant to be slow
LATE_MS = 15.0


def hz(midi: float) -> float:
    return 440.0 * 2.0 ** ((midi - 69.0) / 12.0)


def db(x: float) -> float:
    return float(20 * np.log10(max(x, 1e-9)))


def usual(sound: Sound) -> float:
    """The note a role usually plays, kept where the whole phrase fits the sound's range."""
    low, high = int(np.ceil(sound.low)), int(np.floor(sound.high))
    return float(np.clip(BASE.get(sound.role, 60), min(low + 3, high), max(high - 12, low)))


def part(sound: Sound, velocity: float = 0.8, bars: int = 2) -> list[Event]:
    """The usual part of the sound's role: what its level is read on and, longer, what is timed."""
    steps, held, above = PARTS.get(sound.role, PARTS["lead" if sound.kind == "notes" else "percussion"])
    events = []
    for bar in range(bars):
        if sound.role == "fx" and bar % 2:
            continue
        for i, step in enumerate(steps):
            at, long = (bar * 16 + step) * SIXTEENTH, held * SIXTEENTH
            if sound.kind == "drum":
                events.append(Event(at, long, 0.0, velocity, len(events)))
                continue
            pitch = float(np.clip(usual(sound) + above[i % len(above)], sound.low, sound.high))
            for n in CHORD if sound.role == "chords" else (0,):
                events.append(Event(at, long, float(min(pitch + n, sound.high)), velocity, len(events)))
    return events


def render(sound: Sound, events: list[Event]) -> np.ndarray:
    return np.asarray(sound.make(events, RATE, sound.values()), np.float64)


def _single(sound: Sound, pitch: float, velocity: float = 0.8, length: float = 1.2) -> np.ndarray:
    x = render(sound, [Event(PRE, length, pitch if sound.kind == "notes" else 0.0, velocity, 0)])
    return np.pad(x, ((0, max(0, int((PRE + 0.5) * RATE) - len(x))), (0, 0)))


# ---- the measurements -------------------------------------------------------------------------------------------------

def strikes(mono: np.ndarray) -> float:
    """ms after the written start to where a drum strikes: the steepest rise within 60 ms, as ``checks`` finds a late
    drum, but read on the analytic envelope, which does not ripple with each cycle of a low drum. A drum already within
    3 dB of its loudest in the first 10 ms strikes there, whatever beats or swells later."""
    env = uniform_filter1d(np.abs(hilbert(mono, next_fast_len(len(mono)))[:len(mono)]), int(0.003 * RATE))
    rise = env - np.concatenate((np.zeros(int(0.003 * RATE)), env[:-int(0.003 * RATE)]))
    start, w, soon = int(PRE * RATE), int(0.06 * RATE), int(0.01 * RATE)
    at_once = env[start - w:start + soon].max() >= env.max() * 10 ** (-3 / 20)
    return float(1000 * (np.argmax(rise[start - w:start + (soon if at_once else w)]) - w) / RATE)


def onsets(mono: np.ndarray) -> tuple[float, float, bool]:
    """ms after the written start (at ``PRE``) until it is first heard (30 dB under its peak) and until its attack is
    there (half the peak of the first 150 ms), and whether the attack is a slow one (the whole peak's half comes more than
    ``SLOW_MS`` after it is first heard)."""
    env = np.sqrt(np.maximum(uniform_filter1d(mono ** 2, int(0.003 * RATE)), 0))
    start, top = int(PRE * RATE), float(env.max())
    ms = lambda i: 1000 * (i - start) / RATE
    first = env[:start + int(0.15 * RATE)]
    heard, attack = ms(np.argmax(env > top * 10 ** (-30 / 20))), ms(np.argmax(first > first.max() / 2))
    return float(heard), float(attack), bool(ms(np.argmax(env > top / 2)) - heard > SLOW_MS)


def pitch_of(segment: np.ndarray, asked: float) -> tuple[float, int]:
    """``(cents, octaves)`` by which the note in ``segment`` lies off ``asked`` (MIDI). Octaves: -1 when there are lines
    at half the pitch and one and a half times it, +1 when fundamental and third harmonic are both missing."""
    n = 1 << 19
    power = np.abs(np.fft.rfft(segment * np.hanning(len(segment)), n)) ** 2
    f, step = hz(asked), RATE / n

    def band(centre: float, cents: float) -> slice:
        return slice(int(centre * 2 ** (-cents / 1200) / step), int(np.ceil(centre * 2 ** (cents / 1200) / step)) + 1)

    def line(ratio: float) -> float:
        return float(power[band(ratio * f, 60)].max(initial=0.0))

    top = max(line(k) for k in (1, 2, 3, 4, 5)) + 1e-30
    half, three_halves = line(0.5), line(1.5)
    octaves = 0
    if (half > 0.01 * top and three_halves > 0.003 * top) or half > 10 * top:
        octaves = -1
    elif line(1) < 1e-3 * top and line(3) < 1e-3 * top:
        octaves = 1
    base = f * 2.0 ** octaves
    found = []                                      # (power, cents) of each of the first partials that has a line
    for k in range(1, 7):
        near = band(k * base, max(80.0, 1200 * np.log2(1 + 3.0 / (k * base))))       # never narrower than 3 Hz each side
        if near.stop >= len(power) or power[near].max(initial=0.0) <= 0:
            continue
        # the weighted middle of all that sounds there: several players spread round a note are that note
        centre = float((power[near] * np.arange(near.start, near.stop)).sum() / power[near].sum()) * step
        found.append((float(power[near].max()), float(1200 * np.log2(centre / (k * base)))))
    strongest = max((p for p, _ in found), default=0.0)
    cents = [c for p, c in found if p > 0.03 * strongest]          # the middle one: noise beside one partial moves nothing
    return float(np.median(cents)) if cents else 0.0, octaves


def measure(sound: Sound) -> dict:
    """Everything the yardstick reads of one sound, at its usual settings."""
    notes = sound.kind == "notes"
    one = _single(sound, usual(sound) if notes else 0.0)
    mono, peak = one.mean(axis=1), float(np.abs(one).max())
    m = {"role": sound.role, "kind": sound.kind, "finite": bool(np.isfinite(one).all()), "peak": db(peak),
         "same": bool(np.array_equal(one, _single(sound, usual(sound) if notes else 0.0)))}
    if peak < 10 ** (-50 / 20) or not m["finite"]:
        return m | {"level": None}
    heard, attack, slow = onsets(np.abs(one).max(axis=1))
    if not notes:                              # a drum: where its check will look
        attack, slow = strikes(mono), False
    m |= {"heard_ms": heard, "onset_ms": attack, "slow": slow,
          "early": db(float(np.abs(one[:int((PRE - 0.003) * RATE)]).max(initial=0.0)) / peak),
          "end": db(float(np.abs(one[-int(0.005 * RATE):]).max()) / peak)}
    spec = (np.abs(np.fft.rfft(one, axis=0)) ** 2).sum(axis=1)          # both sides: they may cancel in the sum
    m["dc"] = float(10 * np.log10(spec[:int(10 * len(mono) / RATE) + 1].sum() / spec.sum() + 1e-12))
    low = butter(6, 120, "low", fs=RATE, output="sos")
    mid, side = sosfiltfilt(low, mono), sosfiltfilt(low, (one[:, 0] - one[:, 1]) / 2)
    whole = float(np.sum(mono ** 2)) + 1e-20
    m["stereo_low"] = None if np.sum(mid ** 2 + side ** 2) < 1e-3 * whole else float(10 * np.log10(np.sum(side ** 2) / (np.sum(mid ** 2) + 1e-20) + 1e-9))
    click = 0.0
    if notes:                                   # the largest step where the key goes up against the largest while it is held
        off = int((PRE + 1.2) * RATE)
        if len(mono) > off + 100:
            held = np.abs(np.diff(mono[off - int(0.2 * RATE):off - 50])).max(initial=0.0)
            after = np.abs(np.diff(mono[off - 50:off + int(0.1 * RATE)])).max(initial=0.0)
            click = float(after / (held + 0.004 * peak))
    m["click"] = click
    m["level"] = loudness(render(sound, part(sound)), RATE)
    levels = [loudness(render(sound, part(sound, v, 1)), RATE) for v in (0.3, 0.55, 0.8, 1.0)]
    levels = [-90.0 if v is None else v for v in levels]
    m["velocity"] = levels[-1] - levels[0]
    m["velocity_step"] = float(min(np.diff(levels)))
    m["peak"] = db(max(peak, float(np.abs(render(sound, part(sound, 1.0, 1))).max())))
    if notes:
        asked = [usual(sound), usual(sound) + 7.5, sound.low + 2, sound.high - 2]
        asked = [float(np.clip(p, sound.low, sound.high)) for p in asked]
        m["pitches"] = [(p, *pitch_of(_single(sound, p)[int((PRE + 0.06) * RATE):int((PRE + 1.0) * RATE), 0], p)) for p in asked]
    return m


def faults(sound: Sound, m: dict) -> dict[str, str]:
    """What is wrong with the sound by these measurements, ``{check: what}``."""
    out: dict[str, str] = {}
    if not m["finite"]:
        return {"finite": "not a number in the audio"}
    if not m["same"]:
        out["same"] = "two renders of the same events differ"
    if m["level"] is None:
        return out | {"silent": f"peak {m['peak']:.0f} dBFS"}
    if m["peak"] > 3:
        out["peak"] = f"peaks at {m['peak']:+.1f} dBFS"
    if m["onset_ms"] < -LATE_MS:               # a swell that begins ahead and lands on the beat is how a player plays
        out["early"] = f"strikes {-m['onset_ms']:.0f} ms before the written start"
    if not m["slow"] and m["onset_ms"] > LATE_MS and sound.role != "fx":
        out["late"] = f"strikes {m['onset_ms']:.0f} ms after the written start (first heard at {m['heard_ms']:.0f} ms)"
    if m["end"] > -40:
        out["cut"] = f"the audio ends at {m['end']:.0f} dB under its peak"
    if m["click"] > 2.5:
        out["click"] = f"a step {m['click']:.1f} times the largest of the held note where the key goes up"
    if m["dc"] > -25:
        out["dc"] = f"{m['dc']:.0f} dB of it lies under 10 Hz"
    limit = -30 if sound.role in ("kick", "bass") else -10
    if m["stereo_low"] is not None and m["stereo_low"] > limit:
        out["stereo_low"] = f"side {m['stereo_low']:.0f} dB against mid below 120 Hz (limit {limit})"
    if m["velocity"] < 4 or m["velocity_step"] < -1:
        out["velocity"] = f"0.3 to 1.0 changes the level by {m['velocity']:.1f} dB, the smallest step {m['velocity_step']:+.1f} dB"
    for p, cents, octaves in m.get("pitches", ()):
        if octaves and "octave" not in out:
            out["octave"] = f"asked MIDI {p:g}, sounds {octaves:+d} octave"
        if abs(cents) > 20 and "pitch" not in out:
            out["pitch"] = f"asked MIDI {p:g}, sounds {cents:+.0f} cents off"
    return out


# ---- every sound ------------------------------------------------------------------------------------------------------

def registered() -> list[str]:
    """Every ready sound of a ``sounds_*`` module, by name (not a stand-in somebody else has plugged in, as tests do)."""
    home = f"{__package__}.sounds_"
    return sorted(n for n, s in sound_registry.sounds().items() if getattr(s.make, "func", s.make).__module__.startswith(home) and s.ready())

def _named(name: str) -> dict:
    return measure(sound_registry.sounds()[name])


def _timed(name: str) -> float:
    sound = sound_registry.sounds()[name]
    events = part(sound, 0.8, int(round(240 / (16 * SIXTEENTH))))
    t0 = time.perf_counter()
    render(sound, events)
    return time.perf_counter() - t0


def _side_by_side(work, names: list[str], workers: int | None) -> list:
    sound_registry.sounds()                    # read once here, so that the forked workers have them
    workers = workers or os.cpu_count() or 1
    if workers == 1:
        return [work(n) for n in names]
    with ProcessPoolExecutor(workers, mp_context=multiprocessing.get_context("fork")) as pool:
        return list(pool.map(work, names, chunksize=2))


def measure_all(names: list[str], workers: int | None = None) -> dict[str, dict]:
    return dict(zip(names, _side_by_side(_named, names, workers)))


def table() -> dict:
    return json.loads(TABLE.read_text(encoding="utf-8")) if TABLE.exists() else {"roles": {}, "sounds": {}}


def _cell(x, form: str = ".1f") -> str:
    return "" if x is None else format(x, form)


def write(retarget: bool = False, workers: int | None = None) -> None:
    """Measure and time every ready sound; write the data file and the table. Role levels stay unless ``retarget``."""
    every, names = sound_registry.sounds(), registered()
    measured = measure_all(names, workers)
    seconds = dict(zip(names, _side_by_side(_timed, names, workers)))
    roles = {} if retarget else table()["roles"]
    for role in sorted({m["role"] for m in measured.values()}):
        roles.setdefault(role, round(float(np.median([m["level"] for m in measured.values() if m["role"] == role and m["level"] is not None])), 1))
    rows = {n: {"level_db": round(roles[m["role"]] - m["level"], 1), "onset_ms": round(m["onset_ms"], 1), "slow": m["slow"]}
            for n, m in measured.items() if m["level"] is not None}
    TABLE.write_text('{"roles": ' + json.dumps(roles) + ',\n "sounds": {\n' + ",\n".join(f'  "{n}": {json.dumps(v)}' for n, v in rows.items()) + "\n }}\n",
                     encoding="utf-8")
    PAGE.parent.mkdir(parents=True, exist_ok=True)
    PAGE.write_text(_page(every, measured, seconds, roles), encoding="utf-8")


def _page(every, measured, seconds, roles) -> str:
    out = ["# The producer's sounds on one yardstick", "",
           "Written by `python -m djai.lean.producer.yardstick write`; do not edit the tables. Measured on this machine, nothing heard.",
           "", "**How.** Level: BS.1770 loudness (the renderer's own) of the role's usual two bars at 124 bpm, velocity 0.8, usual settings. "
           "Offset: dB to the role's level. Peak: highest sample at velocity 1. Heard / strikes: ms from the written start to 30 dB under the peak / to where "
           "it strikes: for a drum the steepest rise of its analytic envelope (at the start if it is within 3 dB of its loudest in 10 ms), for a pitched sound half the peak of the first 150 ms "
           "(`s` after it: a slow attack by design, not to be shifted). Vel: loudness at velocity 1.0 minus at 0.3. Cents: the weighted middle of the first partials, worst of four notes "
           "(usual, a quarter tone above a fifth up, near the lowest, near the highest); Oct: octaves off. Low side: side against mid below 120 Hz, dB "
           "(empty: hardly anything there). 4 min: seconds to render 124 bars of the usual part, sounds measured side by side on all cores.",
           "", "Role levels (LUFS): " + ", ".join(f"{r} {v}" for r, v in sorted(roles.items())), ""]
    for role in sorted({m["role"] for m in measured.values()}):
        names = [n for n, m in measured.items() if m["role"] == role]
        levels = [measured[n]["level"] for n in names if measured[n]["level"] is not None]
        out += [f"## {role} ({len(names)}; levels as built {min(levels):.1f} to {max(levels):.1f} LUFS)", "",
                "| sound | LUFS | offset | peak | heard | strikes | vel | cents | oct | low side | 4 min | faults |", "|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|---|"]
        for n in names:
            m = measured[n]
            pitches = m.get("pitches") or []
            cents = max((p[1] for p in pitches), key=abs, default=None)
            octaves = max((p[2] for p in pitches), key=abs, default=None)
            found = ", ".join(faults(every[n], m)) or ""
            out.append(f"| {n} | {_cell(m['level'])} | {_cell(None if m['level'] is None else roles[role] - m['level'], '+.1f')} | {m['peak']:.1f} | "
                       f"{_cell(m.get('heard_ms'), '.0f')} | {_cell(m.get('onset_ms'), '.0f')}{' s' if m.get('slow') else ''} | {_cell(m.get('velocity'))} | "
                       f"{_cell(cents, '+.0f')} | {_cell(octaves, '+d') if octaves else ''} | {_cell(m.get('stereo_low'), '.0f')} | {seconds[n]:.1f} | {found} |")
        out.append("")
    return "\n".join(out)


def main(argv: list[str]) -> int:
    if argv[:1] == ["write"]:
        write(retarget="--retarget" in argv)
    elif argv[:1] == ["one"] and argv[1:]:
        sound = sound_registry.sounds()[argv[1]]
        m = measure(sound)
        sys.stdout.write(json.dumps(m, default=float) + "\n" + json.dumps(faults(sound, m)) + "\n")
    else:
        sys.stdout.write((__doc__ or "") + "\n")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
