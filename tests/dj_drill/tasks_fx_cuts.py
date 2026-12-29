"""Slicing, modulation and the two whole-move macros: one task for every ``slice.*``, ``mod.*`` and ``macro.*`` effect."""
from __future__ import annotations

import numpy as np

from .tasks_fx_common import (diff, gain, item, on, ref, same, sides, solo, span, task, used_fx)

CHORD = (440, 554, 659)
TASKS: list = []


def _add(tid, kind, text, start, items, wrong, check, where="a"):
    TASKS.append(task(tid, f"fx.{kind}", text, start, on(start, *items, where=where), wrong, used_fx(kind), check))


def _untouched(h, start, a, b, end=16):
    d = diff(h, start)
    return [same(d, 1, a - 0.02, f"untouched before bar {a}"), same(d, b + 0.02, end, f"untouched from bar {b}")]


# ---------------------------------------------------------------- slicing

def _pulse(h):
    r = ref(h, solo())
    open_, shut = [], []
    for k in range(32):                      # eighth notes from bar 9
        a = 9 + k / 8
        open_.append(h.amp(440, a + 0.008, a + 0.055))
        shut.append(h.amp(440, a + 0.072, a + 0.12))
    return [*_untouched(h, solo(), 9, 13),
            ("the chords pulse in eighths", min(open_) > -40 and max(shut) < min(open_) - 15,
             f"on at least {min(open_):.0f}, off at most {max(shut):.0f} dB"),
            ("drums and voice are whole", abs(gain(h, r, 50, 9, 13)) < 2 and abs(gain(h, r, 1000, 9, 13)) < 2,
             f"kick {gain(h, r, 50, 9, 13):+.1f}, voice {gain(h, r, 1000, 9, 13):+.1f} dB")]


def _groove(h):
    r = ref(h, solo())
    steps = []
    for k in range(64):                      # sixteenth notes from bar 9
        a = 9 + k / 16
        steps.append(h.band(380, 720, a + 0.012, a + 0.05) > r.band(380, 720, a + 0.012, a + 0.05) - 12)
    bars = [steps[i:i + 16] for i in range(0, 64, 16)]
    one = bars[0]
    uneven = all(one != one[p:] + one[:p] for p in (1, 2, 4))
    return [*_untouched(h, solo(), 9, 13),
            ("cut into sixteenths, some on and some off", 4 <= sum(one) <= 13, "".join("x" if v else "." for v in one)),
            ("uneven, not a plain pulse", uneven, ""),
            ("the same groove every bar", all(b == one for b in bars[1:]), "")]


def _period(x: np.ndarray, beat: int) -> float:
    """The shortest length in beats after which ``x`` comes round again (0: it does not)."""
    for p in (0.125, 0.25, 0.5):
        n = int(round(p * beat))
        a, b = x[200:-n - 600], x[200 + n:-600]
        if np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-12) > 0.95:
            return p
    return 0.0


def _tighten(h):
    r = ref(h, solo())
    beat = 22050
    got = [_period(span(h, 8 + k / 4, 8 + (k + 1) / 4), beat) for k in range(4)]
    own = [float(np.abs(span(h, 8 + k / 4 + 0.002, 8 + k / 4 + 0.025) - span(r, 8 + k / 4 + 0.002, 8 + k / 4 + 0.025)).max())
           for k in range(4)]
    return [*_untouched(h, solo(), 8, 9),
            ("every beat repeats a bit of itself", all(got), f"beats come round after {got}"),
            ("the bits get shorter", all(got) and got == sorted(got, reverse=True) and got[0] >= 0.25 and got[-1] <= 0.125,
             f"{got}"),
            ("each beat starts from its own place in the song", max(own) < 0.02, f"{max(own):.3f}")]


def _drag(h):
    def word(beat0, beat1):               # a band, not a line: repeated grains spread the note
        return h.band(930, 1070, 9 + beat0 / 4, 9 + beat1 / 4)

    stretched = [word(0.75, 1.0), word(2.75, 3.0), word(4.75, 5.0)]
    gaps = [word(1.4, 1.9), word(3.4, 3.9), word(5.4, 5.9)]
    hz = h.peak_hz(700, 1300, 9, 11)
    return [*_untouched(h, solo("05"), 9, 11),
            ("each word drags twice as long", min(stretched) > -35, " ".join(f"{v:.0f}" for v in stretched)),
            ("half as many words go by", max(gaps) < min(stretched) - 15, " ".join(f"{v:.0f}" for v in gaps)),
            ("at its own note", abs(hz - 1000) < 20 and h.band(475, 525, 9, 11) < h.band(930, 1070, 9, 11) - 10,
             f"{hz:.0f} Hz, below it {h.band(475, 525, 9, 11):.0f} dB")]


def _hold(h):
    r = ref(h, solo())
    held = [h.amp(1000, 8 + k / 8 + 0.01, 8 + k / 8 + 0.115) for k in range(8)]
    a, b = span(h, 8.3, 8.45) - span(r, 8.3, 8.45), span(h, 8.55, 8.7) - span(r, 8.55, 8.7)
    again = float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-12))
    return [*_untouched(h, solo(), 8, 9),
            ("the word is looped to the end of the bar", min(held) > -30, " ".join(f"{v:.0f}" for v in held)),
            ("the drums and the rest go on", abs(gain(h, r, 50, 8, 9)) < 2 and abs(gain(h, r, 440, 8, 9)) < 2, ""),
            ("the same bit each time", again > 0.3, f"likeness {again:.2f}")]


_add("fx-pulse", "slice.gate",
     "Mix bars 9 to 12: turn the held chords into a pulse in eighth notes, half of each eighth sounding and half silent. "
     "Drums and voice stay as they are.",
     solo(), [item("slice.gate", 9, 16, every=0.5, open=0.5, part="music")],
     on(solo(), item("slice.gate", 9, 16, every=0.5, open=0.5)), _pulse)
_add("fx-new-groove", "slice.chop",
     "Mix bars 9 to 12: cut the whole record into a new groove, an uneven, syncopated sixteenth-note rhythm of sound and "
     "silence, the same in every bar.",
     solo(), [item("slice.chop", 9, 16, pattern=2, every=0.25)],
     on(solo(), item("slice.gate", 9, 16, every=0.25, open=0.5)), _groove)
_add("fx-tighten", "slice.stutter",
     "Mix bar 8, end of the phrase: make each beat repeat its own opening bit, and make the bit shorter from beat to "
     "beat, from eighth notes on the first beat down to thirty-seconds on the last.",
     solo(), [item("slice.stutter", 8, 4, every=1, size=0.5, to_size=0.125)],
     on(solo(), item("slice.roll", 8, 4, size=0.25)), _tighten)
_add("fx-drag", "slice.retro",
     "Mix bars 9 and 10: let the phrase drag along at half its speed, grainy like an old sampler stretching time, with "
     "its notes no lower, and be right back on time on the 1 of bar 11.",
     solo("05"), [item("slice.retro", 9, 8, grain=0.125, repeats=2)],
     on(solo("05"), item("pitch.halftime", 9, 8, every=4)), _drag)
_add("fx-catch-word", "slice.roll",
     "Mix bar 8: catch the start of the word on the 1 and loop only the voice, an eighth note at a time, to the end of "
     "the bar. The drums and chords carry on untouched, and the voice is normal again on bar 9.",
     solo(), [item("slice.roll", 8, 4, size=0.5, part="voice")],
     on(solo(), item("slice.roll", 8, 4, size=0.5)), _hold)


# ---------------------------------------------------------------- modulation

def _tone_gains(h, r, hz, bar, step, n):
    return np.array([max(gain(h, r, hz, bar + k * step, bar + (k + 1) * step), -20.0) for k in range(n)])


def _jumps(h):
    r = ref(h, solo())
    g = np.array([_tone_gains(h, r, hz, 9, 0.125, 32) for hz in CHORD])          # half beats
    within = float(np.median(np.abs(g[:, 0::2] - g[:, 1::2]).max(axis=0)))
    between = float(np.median(np.abs(np.diff(g[:, 0::2], axis=1)).max(axis=0)))
    return [*_untouched(h, solo(), 9, 13),
            ("a new place on every beat", between > 2, f"{between:.1f} dB from beat to beat"),
            ("and it holds still inside the beat", within < between / 3, f"{within:.1f} dB inside a beat")]


def _soften(h):
    r = ref(h, solo())
    spread = [sides(h, a, a + 0.5) for a in np.arange(9, 13, 0.5)]
    level = h.db(9, 13) - r.db(9, 13)
    return [*_untouched(h, solo(), 9, 13),
            ("spread between the speakers", max(spread) > -45 and float(np.median(spread)) > -50,
             f"sides {np.median(spread):.0f} dB"),
            ("the chords still there, no louder", h.band(380, 720, 9, 13) > -40 and level < 1.5, f"{level:+.1f} dB"),
            ("the drums left alone", abs(gain(h, r, 50, 9, 13)) < 1.5, "")]


def _robot(h):
    r = ref(h, solo("05"))
    d = diff(h, solo("05"))
    own = gain(h, r, 1000, 8, 9)
    new = d.band(200, 6000, 8, 9) - r.amp(1000, 8, 9)
    return [*_untouched(h, solo("05"), 8, 9),
            ("the voice no longer at its own note", own < -10, f"{own:.0f} dB"),
            ("but something metallic in its place", new > -12, f"{new:.0f} dB"),
            ("the drums left alone", abs(gain(h, r, 50, 8, 9)) < 1.5, "")]


def _rising(h):
    r = ref(h, solo("01", 24))
    # 32 beats, a step every half beat; the notches lie on each other, so the whole chord sits low: a deep floor
    low, high = (np.array([max(gain(h, r, hz, 9 + k / 8, 9 + (k + 1) / 8), -60.0) for k in range(64)]) for hz in (440, 659))
    lag = 9                                             # 4.67 beats: 0.58 octaves at an octave every two bars

    def like(a, b):
        return float(np.corrcoef(a, b)[0, 1])

    after, before = like(high[lag:], low[:-lag]), like(high[:-lag], low[lag:])
    again = like(low[16:], low[:-16])
    return [*_untouched(h, solo("01", 24), 9, 17, end=24),
            ("notches move through the chord", float(np.ptp(low)) > 6, f"{np.ptp(low):.0f} dB"),
            ("it comes round every two bars", again > 0.8, f"likeness {again:.2f}"),
            ("it goes upwards: the higher note is met later", after > 0.6 and after > before + 0.3,
             f"later {after:.2f}, earlier {before:.2f}")]


_add("fx-jet-steps", "mod.flanger",
     "Mix bars 9 to 12: a jet-plane swirl that does not glide but jumps to its next place on every beat and sits there "
     "until the following one.",
     solo(), [item("mod.flanger", 9, 16, every=8, step=1)], on(solo(), item("mod.flanger", 9, 16, every=8)), _jumps)
_add("fx-soften", "mod.chorus",
     "Mix bars 9 to 12, the breakdown: thicken the chords and make them soft and roomy between the speakers, like "
     "several players at once, without making them louder. Drums untouched.",
     solo(), [item("mod.chorus", 9, 16, every=8, part="music")],
     on(solo(), item("colour.width", 9, 16, amount=1, part="music")), _soften)
_add("fx-robot", "mod.ring",
     "Mix bar 8: turn the voice into a clanging metal robot, hardly anything left of its own note, drums as they are.",
     solo("05"), [item("mod.ring", 8, 4, hz=300, part="voice")],
     on(solo("05"), item("dist.hard", 8, 4, part="voice")), _robot)
_add("fx-endless-up", "mod.barber",
     "Mix bars 9 to 16: a hollow swirl that only ever climbs and never comes back down, gaining one octave every two "
     "bars.",
     solo("01", 24), [item("mod.barber", 9, 32, every=8, up=1)],
     on(solo("01", 24), item("mod.barber", 9, 32, every=8, up=0)), _rising)


# ---------------------------------------------------------------- the whole move in one

def _lift(h):
    r, d = ref(h, solo()), diff(h, solo())
    bass = gain(h, r, 82, 8.25, 8.7)
    early, late = d.band(1000, 14000, 7.1, 7.5), d.band(1000, 14000, 8.3, 8.7)
    silent = h.db(8.77, 8.99)
    return [*_untouched(h, solo(), 7, 9),
            ("the bass has left before the top", bass < -15, f"{bass:.0f} dB"),
            ("a hiss grows", late > early + 6 and late > -50, f"{early:.0f} then {late:.0f} dB"),
            ("one beat of nothing", silent < -50, f"{silent:.0f} dB"),
            ("the record is back on the 1, nothing added", gain(h, r, 82, 9, 10) > -1 and d.db(9.02, 9.5) < -55,
             f"{d.db(9.02, 9.5):.0f} dB")]


_CHANGE = {"bars": 24, "tempo": [[1, 120]], "plays": [
    {"id": "a", "song": "01", "from": 1, "at": 1, "bars": 16},
    {"id": "b", "song": "02", "from": 1, "at": 17, "bars": 8}]}


def _land(h):
    r, d = ref(h, _CHANGE), diff(h, _CHANGE)
    early, late = d.band(1000, 14000, 15.1, 15.5), d.band(1000, 14000, 16.3, 16.7)
    silent = h.db(16.77, 16.99)
    hit, after = d.band(500, 4000, 17.0, 17.2), d.band(500, 4000, 17.8, 18.0)
    return [same(d, 1, 14.98, "untouched before bar 15"),
            ("a hiss grows out of the old song", late > early + 6 and late > -50, f"{early:.0f} then {late:.0f} dB"),
            ("a breath of silence", silent < -50, f"{silent:.0f} dB"),
            ("a crash on the 1 of bar 17", hit > -40, f"{hit:.0f} dB"),
            ("that dies away", after < hit - 15, f"{after:.0f} dB"),
            ("the new song is whole", gain(h, r, 98, 17, 19) > -2, "")]


_add("fx-lift", "macro.build",
     "Mix bars 7 and 8, the run into bar 9: take the low end out as we go while a hiss climbs higher and louder, then "
     "one beat of total silence, and the record slams back clean on the 1 of bar 9 with no crash added.",
     solo(), [item("macro.build", 7, 8, drop=1, level=-16)],
     on(solo(), item("macro.merge", 7, 8, drop=1, level=-16)), _lift)
_add("fx-crash-change", "macro.merge",
     "Song a ends with mix bar 16 and song b starts on 17. Cover that change in one move: over bars 15 and 16 thin out "
     "a under a climbing hiss, a beat of silence, then a crash on the 1 of bar 17 that dies away as b gets going.",
     _CHANGE, [item("macro.merge", 15, 8, drop=1, impact=-12, tail=4)],
     on(_CHANGE, item("macro.build", 15, 8, drop=1)), _land)
