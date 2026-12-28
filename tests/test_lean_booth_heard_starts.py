"""Every named scratch is HEARD on its written beat (the owner: our scratches are wrong). Made-up word, three tempos: from
each place a note is due (a fader opening, or a turn with the fader open) to the first sound after the silence there.
"""
from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("scipy")

from djai.lean import scratch as S  # noqa: E402
from djai.lean.booth import turntable as T  # noqa: E402

RATE = 44100
CUE = 3 * RATE
# a click just before the record is back at the cue falls on silence with a sample that starts there: nothing to hear
SILENT_CLICKS = {"twiddle", "orbit_triplets"}


def _audio():
    u = np.arange(3 * RATE) / RATE
    word = sum(0.15 / h * np.sin(2 * np.pi * 330 * h * u) for h in (1, 2, 3, 4, 5))
    word = word * np.clip(u / 0.003, 0, 1) * np.clip(u[::-1] / 0.02, 0, 1)
    x = np.zeros(8 * RATE)
    x[CUE:CUE + len(word)] = word
    return np.stack((x, x), 1)


AUDIO = _audio()


def _beats(name: str) -> float:
    if name in S.PHRASES:
        return sum(S.TECHNIQUES[p.technique].steps * p.scale * p.repeats for p in S.PHRASES[name]) / 4
    try:
        S.phrase(name, 4)
        return 4
    except ValueError:
        return S.TECHNIQUES[name].steps / 4


def _errors(name: str, bpm: float, **spec) -> tuple[float, list[float]]:
    """(ms of the first sound from the first fader opening, ms of every due note from its place)."""
    out, receipt = T.perform({"pattern": name, "beats": _beats(name), "cue_s": CUE / RATE, **spec}, AUDIO, RATE, bpm)
    assert receipt["refused"] is None, receipt["refused"]
    curves = S.curves(tuple(S.Part(**p) for p in receipt["did"]["parts"]), bpm, RATE)
    x = np.abs(out).max(axis=1)
    loud = 0.1 * x.max()
    direction = S._direction(curves.speed)
    turns = (np.flatnonzero(direction[:-1] * direction[1:] < 0) + 1 - curves.pre) / RATE
    due = list(curves.notes) + [t for t in turns if t > 0 and curves.gain[min(curves.pre + int(t * RATE), len(curves.gain) - 1)] > 0.99]
    errors = []
    for t in due:
        i = int(t * RATE)
        if not 0 <= i < len(x) - 10:
            continue
        a, b = max(i - int(0.035 * RATE), 0), min(i + int(0.07 * RATE), len(x))
        quiet = np.flatnonzero(x[a:b] <= loud) + a
        if i == 0:
            errors.append(1000 * np.argmax(x > loud) / RATE)
        elif len(quiet):
            near = quiet[np.argmin(np.abs(quiet - i))]
            after = np.flatnonzero(x[near:b] > loud)
            if len(after):
                errors.append(1000 * ((near + after[0]) / RATE - t))
    return 1000 * (np.argmax(x > loud) / RATE - curves.notes[0]), errors


@pytest.mark.parametrize("name", [*S.TECHNIQUES, *S.PHRASES])
def test_a_named_scratch_is_heard_on_its_beat(name):
    firsts, errors = [], []
    for bpm in (95, 120, 128):
        first, mine = _errors(name, bpm)
        firsts.append(abs(first))
        errors += [abs(e) for e in mine]
    assert max(firsts) <= 5, f"the first note: {max(firsts):.1f} ms"
    assert np.median(errors) <= 5, f"median {np.median(errors):.1f} ms"
    worst = np.percentile(errors, 90) if name in SILENT_CLICKS else max(errors)
    assert worst <= 12.5, f"worst {max(errors):.1f} ms, 90th {np.percentile(errors, 90):.1f} ms"


def test_raw_leaves_a_stroke_from_rest_late():
    assert _errors("orbit", 120, raw=True)[0] > 25 and abs(_errors("orbit", 120)[0]) <= 5


def _voice(attack_s: float, seconds: float = 0.6, decay_s: float | None = None) -> np.ndarray:
    u = np.arange(int(seconds * RATE)) / RATE
    word = sum(np.sin(2 * np.pi * 220 * h * u) / h for h in (1, 2, 3, 4, 5)) * np.clip(u / attack_s, 0, 1) * np.clip(u[::-1] / 0.02, 0, 1)
    if decay_s:
        word *= np.exp(-u / decay_s)
    x = np.zeros(8 * RATE)
    x[CUE:CUE + len(word)] = 0.6 * word / np.abs(word).max()
    return np.stack((x, x), 1)


SOUNDS = {"sharp": _voice(0.005), "slow": _voice(0.07), "hit": _voice(0.001, 0.4, 0.12)}


@pytest.mark.parametrize("sound", SOUNDS)
@pytest.mark.parametrize("name", ["baby", "backward", "transformer", "flare_1", "chirp"])
def test_the_beat_is_kept_on_sounds_of_different_attack(name, sound):
    out, receipt = T.perform({"pattern": name, "beats": _beats(name), "cue_s": CUE / RATE}, SOUNDS[sound], RATE, 120)
    assert receipt["refused"] is None, receipt["refused"]
    notes, turns = T.due_places(S.curves(tuple(S.Part(**p) for p in receipt["did"]["parts"]), 120, RATE))
    late = T.late_at(out, RATE, notes + turns)
    assert None not in late, "a click fell on silence"
    assert max(abs(v) for v in late) <= 0.005, f"worst {max(abs(v) for v in late) * 1000:.1f} ms"


def test_a_short_sound_keeps_the_hand_inside_it():
    _, receipt = T.perform({"pattern": "baby", "beats": 4, "cue_s": CUE / RATE}, _voice(0.001, 0.15, 0.05), RATE, 95)
    assert receipt["did"]["reach"] < 1 and any("short" in d for d in receipt["differs"])
