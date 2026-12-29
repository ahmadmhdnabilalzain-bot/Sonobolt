"""Colour, filters, dirt and speed: one task for every ``colour.*``, ``filter.*``, ``dist.*`` and ``pitch.*`` effect."""
from __future__ import annotations

import numpy as np

from .tasks_fx_common import (centroid, diff, gain, item, on, ref, same, sides, solo, task, tonal,
                              used_fx)

CHORD = (440, 554, 659)
TASKS: list = []


def _add(tid, kind, text, start, items, wrong, check, where="a", used=None):
    TASKS.append(task(tid, f"fx.{kind}", text, start, on(start, *items, where=where), wrong, used or used_fx(kind), check))


def _also_listed(name, *more):
    """The same device can be written in a ``colour`` list."""
    def used(s):
        listed = [i for p in [*s.get("plays", []), s.get("master") or {}] for i in p.get("colour", [])]
        return used_fx(f"colour.{name}", *more)(s) or any(i.get("kind") == name for i in listed)
    return used


def _gains(h, r, hz, bar, step, n):
    """What ``hz`` gained on the start over ``n`` steps of ``step`` bars from ``bar``."""
    return np.array([max(gain(h, r, hz, bar + k * step, bar + (k + 1) * step), -24.0) for k in range(n)])


def _level(h, r, a, b):
    return h.db(a, b) - r.db(a, b)


# ---------------------------------------------------------------- colour

def _jet(h):
    r, d = ref(h, solo()), diff(h, solo())
    moves = max(np.ptp(_gains(h, r, hz, 7, 0.125, 16)) for hz in CHORD)
    return [same(d, 1, 6.98, "untouched before bar 7"), same(d, 9.02, 16, "untouched from bar 9"),
            ("the notes swirl in and out", moves > 4, f"{moves:.1f} dB of movement"),
            ("the same in both speakers", sides(h, 7, 9) < -50, "")]


def _soft_turn(h):
    r, d = ref(h, solo()), diff(h, solo())
    curves = [np.concatenate([_gains(h, r, hz, bar, 0.125, 8) for hz in CHORD]) for bar in (9, 10, 11)]
    again = min(np.corrcoef(curves[0], c)[0, 1] for c in curves[1:])
    moves = float(np.ptp(curves[0].reshape(3, 8), axis=1).max())
    return [same(d, 1, 8.98, "untouched before bar 9"), same(d, 13.02, 16, "untouched from bar 13"),
            ("the notes swirl", moves > 2.5, f"{moves:.1f} dB of movement"),
            ("the same turn every bar", again > 0.8, f"likeness {again:.2f}")]


def _walk(h):
    d = diff(h, solo())

    def lean(a, b):
        return h.db(a, b, "left") - h.db(a, b, "right")

    got = [(lean(bar, bar + 0.5), lean(bar + 0.5, bar + 1)) for bar in (9, 10, 11, 12)]
    return [same(d, 1, 8.98, "untouched before bar 9"), same(d, 13.02, 16, "untouched from bar 13"),
            ("one side, then the other, every bar", all(a * b < 0 and abs(a - b) > 4 for a, b in got),
             " ".join(f"{a:+.0f}/{b:+.0f}" for a, b in got))]


def _crush(h):
    r, d = ref(h, solo()), diff(h, solo())
    top, was = h.band(5000, 14000, 9, 13), r.band(5000, 14000, 9, 13)
    notes = [h.peak_hz(420, 460, 9 + k / 2, 9.5 + k / 2) for k in range(8)]
    return [same(d, 1, 8.98, "untouched before bar 9"), same(d, 13.02, 16, "untouched from bar 13"),
            ("harsh new grit up top", top > max(was + 15, -60), f"{was:.0f} then {top:.0f} dB"),
            ("about as loud", abs(_level(h, r, 9, 13)) < 3, f"{_level(h, r, 9, 13):+.1f} dB"),
            ("the notes do not waver", max(notes) - min(notes) < 0.6, f"{np.ptp(notes):.2f} Hz")]


def _grit(h):
    r, d = ref(h, solo()), diff(h, solo())
    up, edge = _level(h, r, 7, 9), gain(h, r, 246, 7, 9)
    return [same(d, 1, 6.98, "untouched before bar 7"), same(d, 9.02, 16, "untouched from bar 9"),
            ("it pushes louder", up > 2, f"{up:+.1f} dB"),
            ("and dirtier", edge > 15, f"the bass grew an overtone by {edge:.0f} dB")]


_SIDEWAYS = solo()
_SIDEWAYS["plays"][0]["colour"] = [{"kind": "autopan", "at": 1, "beats": 64, "amount": 0.8}]


def _fold(h):
    d = diff(h, _SIDEWAYS)
    return [same(d, 1, 8.98, "as it was before bar 9"), same(d, 13.02, 16, "as it was from bar 13"),
            ("dead centre", sides(h, 9.02, 12.98) < -50, f"sides {sides(h, 9.02, 12.98):.0f} dB"),
            ("still walking outside", sides(h, 5, 9) > -40, ""),
            ("and still heard", h.db(9, 13) > -30, "")]


_add("fx-jet", "colour.flanger",
     "Over mix bars 7 and 8 put a jet-plane swirl on the record: one slow turn up and back down across the two bars.",
     solo(), [item("colour.flanger", 7, 8, amount=0.9, every=8)],
     on(solo(), item("colour.flanger", 11, 8, amount=0.9, every=8)), _jet,
     used=_also_listed("flanger", "mod.flanger"))
_add("fx-soft-turn", "colour.phaser",
     "Lift the loop on mix bars 9 to 12 with a soft, round swirl that goes up and comes back down once in every bar.",
     solo(), [item("colour.phaser", 9, 16, amount=0.9, every=4)],
     on(solo(), item("colour.phaser", 9, 16, amount=0.9, every=16)), _soft_turn, used=_also_listed("phaser"))
_add("fx-walk", "colour.autopan",
     "Mix bars 9 to 12: let the sound walk between the speakers, over to one side and then the other, one round trip "
     "every bar.",
     solo(), [item("colour.autopan", 9, 16, amount=0.8, every=4)],
     on(solo(), item("colour.autopan", 9, 16, amount=0.8, every=16)), _walk, used=_also_listed("autopan"))
_add("fx-crush", "colour.bitcrusher",
     "Mix bars 9 to 12, the break: give it a crushed digital edge, like too few bits in an old machine. No hiss and no "
     "wavering, about as loud as before.",
     solo(), [item("colour.bitcrusher", 9, 16, amount=0.7)],
     on(solo(), item("colour.bitcrusher", 13, 16, amount=0.7)), _crush, used=_also_listed("bitcrusher"))
_add("fx-grit-push", "colour.distortion",
     "The two bars before bar 9 (mix bars 7 and 8): add grit and let it push harder, dirtier and plainly louder than "
     "the bars before, then clean again on the 1 of bar 9.",
     solo(), [item("colour.distortion", 7, 8, amount=0.5)],
     on(solo(), item("dist.hard", 7, 8, drive=0.6)), _grit, used=_also_listed("distortion"))
_add("fx-fold-in", "colour.width",
     "The record has been walking from side to side the whole way. For mix bars 9 to 12 only, keep that as it is "
     "written but pull the result in to dead centre, both speakers the same, to make room. After bar 12 it walks again.",
     _SIDEWAYS, [item("colour.width", 9, 16, amount=0)],
     on(_SIDEWAYS, item("colour.width", 9, 16, amount=1)), _fold, used=_also_listed("width"))


# ---------------------------------------------------------------- filters

def _walk_up(h):
    r, d = ref(h, solo()), diff(h, solo())
    early = h.amp(3000, 9, 9.3) - h.amp(440, 9, 9.3)
    late = h.amp(3000, 12, 12.3) - h.amp(440, 12, 12.3)
    bass = gain(h, r, 82, 12, 13)
    return [same(d, 1, 8.98, "untouched before bar 9"), same(d, 13.02, 16, "untouched from bar 13"),
            ("the window moves from the low notes to the high", late > early + 15, f"{early:.0f} then {late:.0f} dB"),
            ("only a slice: the bass is away at the top", bass < -20, f"{bass:.0f} dB")]


def _gap(h):
    r, d = ref(h, solo("05")), diff(h, solo("05"))
    low = _gains(h, r, 440, 9, 0.125, 32)
    high = _gains(h, r, 1000, 9, 0.125, 32)
    bass = gain(h, r, 82, 9, 13)
    return [same(d, 1, 8.98, "untouched before bar 9"), same(d, 13.02, 16, "untouched from bar 13"),
            ("a hole passes the low notes", low.min() < -6, f"{low.min():.0f} dB"),
            ("and later the voice above them", high.min() < -6 and high.argmin() > low.argmin() + 2,
             f"{high.min():.0f} dB, steps {low.argmin()} then {high.argmin()}"),
            ("everything else stays", abs(bass) < 3, f"bass {bass:+.1f} dB")]


def _scream(h):
    r, d = ref(h, solo("05")), diff(h, solo("05"))
    low = _gains(h, r, 440, 9, 0.125, 32)
    high = _gains(h, r, 2000, 9, 0.125, 32)
    bass = gain(h, r, 82, 9, 13)
    return [same(d, 1, 8.98, "untouched before bar 9"), same(d, 13.02, 16, "untouched from bar 13"),
            ("a note jumps out as the bump passes", low.max() > 6, f"{low.max():+.0f} dB"),
            ("higher ones later", high.max() > 6 and high.argmax() > low.argmax() + 2,
             f"{high.max():+.0f} dB, steps {low.argmax()} then {high.argmax()}"),
            ("nothing cut away", abs(bass) < 3 and low.min() > -3, f"bass {bass:+.1f} dB")]


def _talk(h):
    r, d = ref(h, solo("05")), diff(h, solo("05"))
    # the two mouth shapes favour different chord notes: how far the low one gains on the high one
    lean = _gains(h, r, 440, 9, 0.5, 8) - _gains(h, r, 659, 9, 0.5, 8)
    bass = gain(h, r, 82, 9, 13)
    return [same(d, 1, 8.98, "untouched before bar 9"), same(d, 13.02, 16, "untouched from bar 13"),
            ("the whole record speaks through a mouth", bass < -10, f"bass {bass:.0f} dB"),
            ("its mouth closes from ah to oo", lean[3:].max() > lean[0] + 12,
             " ".join(f"{v:.0f}" for v in lean)),
            ("heard all the way", min(h.db(9, 10), h.db(12, 13)) > -40, "")]


def _muffle(h):
    r, d = ref(h, solo()), diff(h, solo())
    top = h.band(2500, 8000, 7, 9) - r.band(2500, 8000, 7, 9)
    level, dirt = _level(h, r, 7, 9), gain(h, r, 246, 7, 9)
    return [same(d, 1, 6.98, "untouched before bar 7"), same(d, 9.02, 16, "untouched from bar 9"),
            ("muffled", top < -10, f"top {top:.0f} dB"),
            ("dirty", dirt > 15, f"the bass grew an overtone by {dirt:.0f} dB"),
            ("no louder or softer", abs(level) < 4, f"{level:+.1f} dB")]


def _wind(h):
    d = diff(h, solo())
    at = [centroid(d, a, a + 0.25) for a in (9.0, 10.85, 12.75)]
    levels = [d.db(9 + k, 10 + k) for k in range(4)]
    return [same(d, 1, 8.98, "untouched before bar 9"), same(d, 13.02, 16, "untouched from bar 13"),
            ("a wind through all four bars", min(levels) > -50, " ".join(f"{v:.0f}" for v in levels)),
            ("it is air, not notes", tonal(d, 9, 13) < 0.6, f"{tonal(d, 9, 13):.2f}"),
            ("its height climbs", at[1] > at[0] * 2, f"{at[0]:.0f} to {at[1]:.0f} Hz"),
            ("and falls back", at[2] < at[1] / 2, f"{at[2]:.0f} Hz"),
            ("the song is left whole", h.part("01", "bass", 9, 13) > -25 and h.part("01", "music", 9, 13) > -32, "")]


_add("fx-slice-of-sound", "filter.sweep",
     "Mix bars 9 to 12: let through only a narrow slice of the record, and walk that slice from the bottom of the "
     "sound all the way up to the top.",
     solo(), [item("filter.sweep", 9, 16, hz=[[9, 150], [13, 4000]], q=2)],
     on(solo(), item("filter.sweep", 9, 16, hz=[[9, 4000], [13, 150]], q=2)), _walk_up)
_add("fx-hollow", "filter.notch",
     "Mix bars 9 to 12: send a hollow gap travelling upwards through the record, from the low mids to the high mids; "
     "everything outside the gap stays as it is.",
     solo("05"), [item("filter.notch", 9, 16, hz=[[9, 200], [13, 2500]], q=1)],
     on(solo("05"), item("filter.notch", 9, 16, hz=[[9, 2500], [13, 200]], q=1)), _gap)
_add("fx-scream", "filter.peak",
     "Mix bars 9 to 12: a sharp ringing bump that screams its way up through the record, from the low mids to the "
     "highs. Nothing gets cut away.",
     solo("05"), [item("filter.peak", 9, 16, hz=[[9, 250], [13, 3500]], q=8, gain=15)],
     on(solo("05"), item("filter.peak", 9, 16, hz=[[9, 3500], [13, 250]], q=8, gain=15)), _scream)
_add("fx-talking", "filter.formant",
     "Mix bars 9 to 12: make the whole record talk, opening as an 'ah' and slowly closing into an 'oo'.",
     solo("05"), [item("filter.formant", 9, 16, vowel=[[9, 0], [13, 1]])],
     on(solo("05"), item("filter.formant", 9, 16, vowel=[[9, 1], [13, 0]])), _talk)
_add("fx-muffled-dirt", "filter.drive",
     "Going into the break, mix bars 7 and 8: muffle the record, tops gone, and make what is left growl with dirt. Keep "
     "it about as loud as it was.",
     solo(), [item("filter.drive", 7, 8, hz=700, q=1.5, drive=0.7)],
     on(solo(), item("dist.hard", 7, 8, drive=0.7)), _muffle)
_add("fx-wind", "filter.noise",
     "Mix bars 9 to 12: blow a wind of hiss under the record at one setting of its volume. It climbs in height over the "
     "first two bars and sinks back down over the last two. The record itself is untouched.",
     solo(), [item("filter.noise", 9, 16, hz=[[9, 400], [11, 7000], [13, 400]], q=2, level=-20)],
     on(solo(), item("filter.noise", 9, 16, hz=400, q=2, level=-20)), _wind)


# ---------------------------------------------------------------- dirt

def _crunch(h):
    r, d = ref(h, solo()), diff(h, solo())
    level, edge = _level(h, r, 7, 9), gain(h, r, 246, 7, 9)
    return [same(d, 1, 6.98, "untouched before bar 7"), same(d, 9.02, 16, "clean again from bar 9"),
            ("crunched", edge > 15, f"the bass grew an overtone by {edge:.0f} dB"),
            ("no louder", abs(level) < 2.5, f"{level:+.1f} dB")]


def _torn(h):
    r, d = ref(h, solo()), diff(h, solo())
    level, even = _level(h, r, 9, 13), gain(h, r, 164, 9, 13)
    return [same(d, 1, 8.98, "untouched before bar 9"), same(d, 13.02, 16, "clean again from bar 13"),
            ("the bass is torn", even > 15, f"its octave grew by {even:.0f} dB"),
            ("no louder", abs(level) < 2.5, f"{level:+.1f} dB"),
            ("the voice is left clean", abs(gain(h, r, 1000, 9, 13)) < 1.5, "")]


def _worn(h):
    r, d = ref(h, solo()), diff(h, solo())
    hiss, was = h.band(9000, 14000, 1, 5), r.band(9000, 14000, 1, 5)
    notes = [h.peak_hz(425, 455, 1 + k / 4, 1.25 + k / 4) for k in range(16)]
    return [("a hiss under the intro", hiss > max(was + 15, -75), f"{was:.0f} then {hiss:.0f} dB"),
            ("the notes waver", float(np.ptp(notes)) > 0.5, f"{np.ptp(notes):.2f} Hz"),
            same(d, 5.02, 16, "clean from bar 5")]


_add("fx-flat-tops", "dist.hard",
     "Crunch the whole record through the last two bars of the build-up, mix bars 7 and 8: tops flattened off, clean "
     "brutal clipping rather than a woolly tear, and no louder than it was.",
     solo(), [item("dist.hard", 7, 8, drive=0.8)], on(solo(), item("dist.hard", 1, 8, drive=0.8)), _crunch)
_add("fx-torn", "dist.fuzz",
     "Mix bars 9 to 12: a thick, torn, woolly dirt on the bass line underneath, the voice left clean, the whole thing "
     "no louder than before.",
     solo(), [item("dist.fuzz", 9, 16, drive=0.6, band=1, part="beat")],
     on(solo(), item("dist.hard", 9, 16, drive=0.6, band=1, part="beat")), _torn)
_add("fx-worn", "dist.lofi",
     "The intro, mix bars 1 to 4: make it sound like a worn old record on an old machine, hiss under it and the notes "
     "gently wavering once a bar. Full clean sound from bar 5.",
     solo(), [item("dist.lofi", 1, 16, wow=0.6, hiss=-36)], on(solo(), item("colour.bitcrusher", 1, 16, amount=0.6)), _worn)


# ---------------------------------------------------------------- speed and pitch

def _climb_up(h):
    d = diff(h, solo())
    early, late = h.peak_hz(850, 1900, 7.0, 7.25), h.peak_hz(850, 2600, 8.0, 8.25)
    return [same(d, 1, 6.98, "untouched before bar 7"), same(d, 9.02, 16, "back on bar 9"),
            ("the voice climbs", late > early * 1.2 and early > 970, f"{early:.0f} then {late:.0f} Hz"),
            ("in time", h.db(8.0, 8.1) > -35 and h.db(7.0, 7.1) > -35, ""),
            ("the next word on the 1 as written", abs(h.peak_hz(850, 2600, 9.0, 9.25) - 1000) < 10, "")]


def _half(h):
    d = diff(h, solo())
    voice, bass = h.peak_hz(350, 1300, 8.02, 8.5), h.peak_hz(30, 130, 8, 9)
    return [same(d, 1, 7.98, "untouched before bar 8"), same(d, 9.02, 16, "back on bar 9"),
            ("the voice an octave down", abs(voice - 500) < 20, f"{voice:.0f} Hz"),
            ("the low end with it", h.amp(41, 8, 9) > h.amp(82, 8, 9) or h.amp(25, 8, 9) > h.amp(50, 8, 9), f"{bass:.0f} Hz")]


def _standstill(h):
    r, d = ref(h, solo()), diff(h, solo())
    first, then = h.peak_hz(250, 700, 8.0, 8.1), h.peak_hz(100, 700, 8.35, 8.5)
    heard = h.band(300, 700, 8.0, 8.1)
    end = max(gain(h, r, hz, 8.88, 9.0) for hz in CHORD)
    return [same(d, 1, 7.98, "untouched before bar 8"), same(d, 9.02, 16, "back on bar 9"),
            ("the chords start to drag from near their own note", 330 < first < 670 and heard > -40,
             f"{first:.0f} Hz, {heard:.0f} dB"),
            ("they sink as they slow", then < first * 0.8, f"{first:.0f} down to {then:.0f} Hz"),
            ("standing by the last beat", end < -18, f"{end:.0f} dB"),
            ("the drums go on", abs(gain(h, r, 50, 8, 9)) < 3, f"kick {gain(h, r, 50, 8, 9):+.1f} dB")]


_LEAVING = solo(bars=10, mix=14)


def _bounce(h):
    starts = h.onsets(9.0, 11.0, gate_db=-40)
    gaps = np.diff(starts) * 4                                     # beats
    levels = [h.amp(1000, a, a + 0.1) for a in starts[:4]]
    return [same(diff(h, _LEAVING), 1, 8.98, "untouched before bar 9"),
            ("at least three bounces", len(starts) >= 3, f"{len(starts)}"),
            ("further and further apart", len(gaps) >= 2 and bool(np.all(np.diff(gaps[:4]) > 0.04)),
             " ".join(f"{g:.2f}" for g in gaps)),
            ("quieter and quieter", len(levels) >= 3 and bool(np.all(np.diff(levels) < -1)),
             " ".join(f"{v:.0f}" for v in levels))]


_add("fx-climb-into", "pitch.sweep",
     "Over mix bars 7 and 8 bend the whole record smoothly upwards, about an octave by the top, without it getting any "
     "faster, and be back to normal on the 1 of bar 9.",
     solo(), [item("pitch.sweep", 7, 8, semitones=[[7, 0], [9, 12]])],
     on(solo(), item("pitch.sweep", 7, 8, semitones=[[7, 0], [9, -12]])), _climb_up)
_add("fx-heavy-half", "pitch.halftime",
     "Mix bar 8, the heavy break before the change: drop the record to half its speed, an octave down, for that bar "
     "only, and be on time again on bar 9.",
     solo(), [item("pitch.halftime", 8, 4, every=4)], on(solo(), item("slice.retro", 8, 4)), _half)
_add("fx-chords-die", "pitch.brake",
     "Over mix bar 8 drag only the chords down to a complete standstill, like a hand on the record, standing still by "
     "the last beat; drums and voice carry on as they are. Chords back on the 1 of bar 9.",
     solo(), [item("pitch.brake", 8, 4, over=0.7, part="music")], on(solo(), item("pitch.brake", 8, 4, over=0.7)), _standstill)
_add("fx-bounce-away", "pitch.rollout",
     "We leave this song at the end of mix bar 10. From the 1 of bar 9 take what is on that 1 and let it bounce away: "
     "again and again, each bounce further from the last and quieter, with nothing else of the record under it.",
     _LEAVING, [item("pitch.rollout", 9, 8, size=0.5, grow=0.25, fall=4)],
     on(_LEAVING, item("slice.roll", 9, 8, size=1)), _bounce)
