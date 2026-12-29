"""Repeats and rooms: one task for every ``delay.*`` and ``reverb.*`` effect."""
from __future__ import annotations

from .tasks_fx_common import blip, centroid, diff, item, on, ref, same, solo, stops, task, used_fx


def _fx_task(tid, kind, text, start, items, wrong, check, where="a"):
    return task(tid, f"fx.{kind}", text, start, on(start, *items, where=where), wrong, used_fx(kind), check)


# ---------------------------------------------------------------- repeats

def _dub(h):
    d = diff(h, stops())
    def dark(a, b):
        return d.amp(3000, a, b) - d.amp(1000, a, b)
    first, third = d.amp(1000, 8.4, 8.65), d.amp(1000, 9.15, 9.4)
    return [same(d, 1, 7.98, "nothing before the word of bar 8"),
            ("the word comes back after a beat and a half", first > -40, f"{first:.0f} dB"),
            ("still going after the song has stopped", third > -55, f"{third:.0f} dB"),
            ("each return quieter", third < first - 2, f"{first:.0f} then {third:.0f} dB"),
            ("each return darker", dark(9.15, 9.4) < dark(8.4, 8.65) - 1.5,
             f"top against body {dark(8.4, 8.65):.1f} then {dark(9.15, 9.4):.1f} dB")]


_SAG = blip(0.5, [8])


def _tape(h):
    d = diff(h, _SAG)
    got = []
    for a, b in ((8.4, 9.0), (9.0, 9.75)):
        hz = d.peak_hz(500, 1300, a, b)
        got.append((round(d.amp(hz, a, a + 0.25)), round(d.db(a, b)), round(hz)))
    return [same(d, 1, 7.98, "nothing before the hit"),
            ("the hit is heard again and again", all(level > -50 for _, level, _hz in got), f"{got}"),
            ("its note sags under 1000 Hz", got[0][2] < 970 and got[1][2] < 970, f"{got[0][2]}, {got[1][2]} Hz")]


def _backwards(h):
    start = solo()
    d = diff(h, start)
    early, late = d.amp(1000, 9.02, 9.3), d.amp(1000, 9.72, 10.0)
    return [same(d, 1, 7.98, "nothing before bar 8"),
            ("the word arrives at the end of bar 9", late > -35, f"{late:.0f} dB"),
            ("not at the start of bar 9", early < late - 15, f"{early:.0f} dB"),
            ("the song goes on under it", h.db(9.05, 9.6) > -30, "")]


def _climb(h):
    d = diff(h, stops())
    one, two = d.peak_hz(900, 4500, 8.4, 8.65), d.peak_hz(900, 4500, 8.77, 9.02)
    return [same(d, 1, 7.98, "nothing before bar 8"),
            ("first return higher than the word", one > 1040 and d.amp(one, 8.4, 8.65) > -45, f"{one:.0f} Hz"),
            ("second higher again", two > one * 1.05 and d.amp(two, 8.77, 9.02) > -50, f"{two:.0f} Hz")]


def _pile(h):
    start = solo()
    d = diff(h, start)
    low = [d.band(20, 150, a, a + 0.5) for a in (7.0, 8.5)]
    colour = [centroid(d, a, a + 0.5) for a in (7.0, 8.5)]
    return [same(d, 1, 6.98, "nothing before bar 7"),
            ("repeats from bar 7", d.db(7.25, 7.75) > -45, f"{d.db(7.25, 7.75):.0f} dB"),
            ("still crowding at the top of the climb", d.db(8.5, 9.0) > -45, f"{d.db(8.5, 9.0):.0f} dB"),
            ("the low end drains out of them", low[1] < low[0] - 12, f"{low[0]:.0f} then {low[1]:.0f} dB"),
            ("so they get thinner", colour[1] > colour[0] * 1.3, f"{colour[0]:.0f} then {colour[1]:.0f} Hz"),
            ("the song still under them", h.part("01", "bass", 8, 9) > -30, "")]


_TAPS = blip(0.5, [8])


def _taps(h):
    d = diff(h, _TAPS)

    def at(beat):
        return d.amp(1000, 8 + (beat + 0.04) / 4, 8 + (beat + 0.44) / 4)

    on_ = {b: at(b) for b in (0.75, 2.0, 2.75)}
    off = {b: at(b) for b in (0.0, 1.35, 3.4, 4.0, 4.75)}
    return [same(d, 1, 7.98, "nothing before the hit"),
            ("repeats 3/4, 2 and 2 3/4 beats after the hit", min(on_.values()) > -40,
             ", ".join(f"{b}: {v:.0f}" for b, v in on_.items())),
            ("nothing between or after them", max(off.values()) < min(on_.values()) - 20,
             ", ".join(f"{b}: {v:.0f}" for b, v in off.items()))]


_TURN = blip(0.25, [8, 10])


def _turn(h):
    d = diff(h, _TURN)

    def at(bar, beat):
        return d.amp(1000, bar + (beat + 0.02) / 4, bar + (beat + 0.23) / 4)

    one, gap, half = [at(8, 1), at(8, 2)], at(8, 1.5), [at(10, 0.5), at(10, 1.5)]
    hz = d.peak_hz(600, 1600, 10.12, 10.19)
    return [same(d, 1, 7.98, "nothing before bar 8"),
            ("a repeat every beat from bar 8", min(one) > -45 and gap < min(one) - 15,
             f"on {one[0]:.0f}, {one[1]:.0f}; between {gap:.0f} dB"),
            ("a repeat every half beat from bar 10", min(half) > -45, f"{half[0]:.0f}, {half[1]:.0f} dB"),
            ("no bend in its note", abs(hz - 1000) < 30, f"{hz:.0f} Hz")]


TASKS = [
    _fx_task("fx-delay-darker", "delay.dub",
             "The song stops at the end of mix bar 8. Leave the word on the 1 of bar 8 behind: it comes back every beat "
             "and a half as the song runs out, every return darker and murkier than the one before, and fading.",
             stops(), [item("delay.dub", 8, 4, time=1.5, feedback=0.75, level=0, high_hz=2500)],
             on(stops(), item("delay.dub", 6, 4, time=1.5, feedback=0.75, level=0, high_hz=2500)), _dub),
    _fx_task("fx-delay-sag", "delay.tape",
             "A short cut of the word is hit on the 1 of mix bar 8 after the song has stopped. Let that hit hang on in "
             "repeats through bar 9 and, while it hangs, have its note bend steadily downwards, like a machine whose "
             "motor is slowing.",
             _SAG, [item("delay.tape", 8, 8, time=0.75, to_time=2, feedback=0.7, level=0)],
             on(_SAG, item("delay.dub", 8, 8, time=0.75, feedback=0.7, level=0, drive=0), where="shot"), _tape, where="shot"),
    _fx_task("fx-delay-suck", "delay.reverse",
             "Suck the word of mix bar 8 back at us: it returns backwards during bar 9, finishing right on the 1 of "
             "bar 10, while the song itself carries on forwards underneath. Once only.",
             solo(), [item("delay.reverse", 8, 4, time=4, feedback=0, level=0, part="voice")],
             on(solo(), item("delay.dub", 8, 4, time=4, feedback=0, level=0)), _backwards),
    _fx_task("fx-delay-climb", "delay.pitch",
             "The song stops at the end of mix bar 8. Make the word of bar 8 answer itself every beat and a half, each "
             "answer a few notes higher than the one before, like a little melody walking upwards.",
             stops(), [item("delay.pitch", 8, 4, time=1.5, semitones=4, feedback=0.8, level=0)],
             on(stops(), item("delay.pitch", 8, 4, time=1.5, semitones=-4, feedback=0.8, level=0)), _climb),
    _fx_task("fx-delay-pile", "delay.rising",
             "Over mix bars 7 and 8, the last two before the new section on bar 9, let repeats pile up on the whole "
             "record, crowding each other, thinner and thinner, the low end draining out of them until by the top "
             "there is none.",
             solo(), [item("delay.rising", 7, 8, time=0.75, feedback=0.5, level=-4)],
             on(solo(), item("delay.rising", 13, 8, time=0.75, feedback=0.5, level=-4)), _pile),
    _fx_task("fx-delay-written", "delay.taps",
             "A short cut of the word is hit on the 1 of mix bar 8 after the song has stopped. Answer that hit with "
             "exactly three copies, landing 3/4 of a beat, 2 beats and 2 3/4 beats after it, and nothing else.",
             _TAPS, [item("delay.taps", 8, 4, pattern=0, tap1=0.75, tap2=2, tap3=2.75, feedback=0, level=0)],
             on(_TAPS, item("delay.taps", 8, 4, pattern=1, feedback=0, level=0), where="shot"), _taps, where="shot"),
    _fx_task("fx-delay-switch", "delay.beat",
             "A tiny cut of the word is hit on the 1 of mix bar 8 and again on the 1 of bar 10. Keep one clean repeat "
             "running on it from bar 8 to the end of bar 10: once every quarter note at first, and from the 1 of "
             "bar 10 turn it to twice as often while it runs, with no click and no slide in its note.",
             _TURN, [item("delay.beat", 8, 12, time=[[8, 1, "hold"], [10, 0.5, "hold"]], feedback=0.7, level=0)],
             on(_TURN, item("delay.beat", 8, 12, time=1, feedback=0.7, level=0), where="shot"), _turn, where="shot"),
]


# ---------------------------------------------------------------- rooms

def _long_room(h):
    d = diff(h, stops())
    just, later = d.db(9.02, 9.25), d.db(9.75, 10.0)
    return [same(d, 1, 7.98, "nothing before bar 8"),
            ("the sound hangs after the song stops", just > -50, f"{just:.0f} dB"),
            ("still there a second and a half on", later > -66, f"{later:.0f} dB"),
            ("and it fades", later < just - 3, "")]


def _sheen(h):
    d = diff(h, solo())
    high, low = d.band(2500, 7000, 9, 13), d.band(30, 120, 9, 13)
    after = d.db(14, 15)
    return [same(d, 1, 8.98, "nothing before bar 9"),
            ("a shine on the ticks", high > -60, f"{high:.0f} dB"),
            ("no weight added", low < high - 6, f"low {low:.0f} dB"),
            ("short: gone soon after bar 12", after < -60, f"{after:.0f} dB"),
            ("the kick goes on", h.part("01", "kick", 9, 13) > -30, "")]


_STAB = blip(0.5, [8])


def _splash(h):
    d = diff(h, _STAB)
    tail = d.db(8.15, 8.4)
    return [same(d, 1, 7.98, "nothing before the hit"),
            ("a splash after the hit", tail > -55, f"{tail:.0f} dB"),
            ("it dies", d.db(11, 12) < tail - 25, "")]


def _swell_up(h):
    d = diff(h, _STAB)
    early, top, gone = d.db(8.2, 8.4), d.db(8.75, 9.0), d.db(9.35, 9.65)
    return [same(d, 1, 7.98, "nothing before bar 8"),
            ("the room grows after the word", top > early + 6 and top > -50, f"{early:.0f} up to {top:.0f} dB"),
            ("and is cut off after the 1 of bar 9", gone < top - 15, f"{gone:.0f} dB")]


def _slam(h):
    d = diff(h, solo())
    out = [same(d, 1, 8.98, "nothing before bar 9")]
    for bar in (9, 11):
        # the tick of beat 2 falls half a second into the bar; a bar is two seconds
        ring = d.band(2000, 6000, bar + 0.33, bar + 0.40)
        shut = d.band(2000, 6000, bar + 0.455, bar + 0.495)
        out += [(f"a room round the hit in bar {bar}", ring > -65, f"{ring:.0f} dB"),
                (f"shut before the next beat in bar {bar}", shut < ring - 15, f"{shut:.0f} dB")]
    return out


def _halo(h):
    d = diff(h, solo())
    up = max(d.amp(hz, 10, 12) for hz in (880, 1108, 1318))
    return [same(d, 1, 8.98, "nothing before bar 9"),
            ("the chord sounds an octave up", up > -55, f"{up:.0f} dB"),
            ("the chord itself still there", h.part("01", "music", 10, 12) > -35, "")]


def _release(h):
    d, r = diff(h, solo()), ref(h, solo())
    early, wide = d.db(7.05, 7.5), d.db(8.25, 8.7)
    bass = h.part("01", "bass", 8.85, 9.0) - r.part("01", "bass", 8.85, 9.0)
    return [same(d, 1, 6.98, "nothing before bar 7"),
            ("the space opens wider", wide > early + 3 and wide > -45, f"{early:.0f} then {wide:.0f} dB"),
            ("the song itself has left by the end of bar 8", bass < -10, f"its bass {bass:.0f} dB down"),
            ("its wash hangs on there", h.db(8.85, 9.0) > -55, f"{h.db(8.85, 9.0):.0f} dB"),
            ("the song is back on bar 9", h.part("01", "bass", 9, 10) - r.part("01", "bass", 9, 10) > -3, "")]


TASKS += [
    _fx_task("fx-reverb-leave", "reverb.hall",
             "The song stops at the end of mix bar 8. Give its last bar a big deep space, far walls, so that we leave "
             "the song on a long wash that is still fading two seconds after it has gone.",
             stops(), [item("reverb.hall", 8, 4, decay=4, level=-4)],
             on(stops(), item("reverb.hall", 8, 4, decay=0.3, level=-4)), _long_room),
    _fx_task("fx-reverb-sheen", "reverb.plate",
             "Mix bars 9 to 12: put a bright, short sheen on the drums' ticks, about a second of it, no low weight and "
             "no long wash afterwards.",
             solo(), [item("reverb.plate", 9, 16, decay=0.8, level=-6, low_hz=600, part="beat")],
             on(solo(), item("reverb.plate", 1, 16, decay=0.8, level=-6, low_hz=600, part="beat")), _sheen),
    _fx_task("fx-reverb-boing", "reverb.spring",
             "A short stab of the word is hit on the 1 of mix bar 8 after the song has stopped. Give that stab the "
             "boingy, wobbling splash of an old sound-system box.",
             _STAB, [item("reverb.spring", 8, 1, decay=2, level=-2)],
             on(_STAB, item("reverb.spring", 11, 1, decay=2, level=-2), where="shot"), _splash, where="shot"),
    _fx_task("fx-reverb-backwards-room", "reverb.inverse",
             "A short cut of the word is hit on the 1 of mix bar 8 after the song has stopped. The space around that "
             "hit should get louder and louder instead of dying, run up into the 1 of bar 9 and cut off there.",
             _STAB, [item("reverb.inverse", 8, 1, decay=1.9, level=0)],
             on(_STAB, item("reverb.hall", 8, 1, decay=1.9, level=0), where="shot"), _swell_up, where="shot"),
    _fx_task("fx-reverb-slam", "reverb.gated",
             "Mix bars 9 to 12: make the drums punch, a huge room round each hit that slams shut within a third of a "
             "second, so nothing is left ringing when the next beat lands.",
             solo(), [item("reverb.gated", 9, 16, level=0, part="beat")],
             on(solo(), item("reverb.hall", 9, 16, level=0, part="beat")), _slam),
    _fx_task("fx-reverb-halo", "reverb.shimmer",
             "Mix bars 9 to 12 are the breakdown: let an airy halo float up over the chords, sounding an octave above "
             "them.",
             solo(), [item("reverb.shimmer", 9, 16, decay=3, level=-4, part="music")],
             on(solo(), item("reverb.hall", 9, 16, decay=3, level=-4, part="music")), _halo),
    _fx_task("fx-reverb-release", "reverb.drop",
             "Mix bars 7 and 8, the run-up to bar 9: open the space wider and wider round the record, and by the last "
             "half bar take the record itself away so only its wash hangs. On the 1 of bar 9 the record is back.",
             solo(), [item("reverb.drop", 7, 8, decay=2.5, level=-4)],
             on(solo(), item("reverb.hall", 7, 8, decay=2.5, level=-4)), _release),
]
