"""One task for each control of a deck (a play), and for the mix's tempo and tuning."""
from __future__ import annotations

import numpy as np

from djai.lean.booth import score as booth_score

from .core import Heard, Task, base, play, with_play
from .songs import RATE

A = {"id": "a", "song": "01", "from": 1, "at": 1, "bars": 24}
B = {"id": "b", "song": "02", "from": 1, "at": 17, "bars": 8}


def _a(**fields) -> dict:
    return {**A, **fields}


def _b(**fields) -> dict:
    return {**B, **fields}


def _solo(bars=24, **fields) -> dict:
    """The old song alone."""
    return base(bars=bars, plays=[_a(**{"bars": bars, **fields})])


def _split(start: float, end: float, **fields) -> list:
    """The old song in three plays, with ``fields`` on the middle one (mix bars ``start`` to ``end``)."""
    return [_a(bars=start - 1),
            _a(**{"id": "mid", "from": start, "at": start, "bars": end - start, **fields}),
            _a(id="rest", **{"from": end}, at=end, bars=25 - end)]


def _plays(s: dict, song: str | None = None) -> list:
    return [p for p in s["plays"] if song is None or p["song"] == song]


def _any(field: str, song: str = "01"):
    return lambda s: any(field in p for p in _plays(s, song))


def _row(what: str, ok, *values) -> tuple:
    return what, bool(ok), " / ".join(f"{v:.1f}" for v in values)


def _cents(hz: float, ref: float) -> float:
    return float(1200 * np.log2(hz / ref))


# what is measured that core does not have

def _env(h: Heard, hz: float, a: float, b: float, side: str = "mono") -> tuple[np.ndarray, int]:
    """Amplitude at ``hz`` sample by sample (10 ms window, which is blind to tones 100 Hz apart from it) and its first frame."""
    x = h.stereo[:, {"left": 0, "right": 1}[side]] if side != "mono" else h.mono
    n = RATE // 100
    lo, hi = max(h.frame(a) - n, 0), min(h.frame(b) + n, len(x))
    z = x[lo:hi] * np.exp(-2j * np.pi * hz * np.arange(lo, hi) / RATE)
    return 2 * np.abs(np.convolve(z, np.ones(n) / n, "same")), lo


def _hits(h: Heard, hz: float, a: float, b: float, floor: float = 0.03) -> list[float]:
    """Seconds into the mix at which a short hit at ``hz`` starts, from mix bar ``a`` to ``b``. ``floor``: the amplitude
    under which nothing counts (the made-up drums click faintly where they are cut off)."""
    env, lo = _env(h, hz, a, b)
    out, i = [], 0
    while i < len(env):
        if env[i] < floor:
            i += 1
            continue
        top = env[i:i + RATE // 25].max()
        on = i + int(np.argmax(env[i:i + RATE // 25] > 0.5 * top))
        t = (lo + on) / RATE
        if h.frame(a) / RATE - 0.004 <= t < h.frame(b) / RATE - 0.004:
            out.append(t)
        i += RATE // 10
    return out


def _bars_of(h: Heard, seconds: list[float]) -> list[float]:
    return [1 + float(h.tempo.seconds_to_beat(t)) / 4 for t in seconds]


def _near(got: list[float], want: list[float], tol: float) -> bool:
    return len(got) == len(want) and all(abs(g - w) <= tol for g, w in zip(got, want))


def _said(what: str, ok, got: list[float]) -> tuple:
    return what, bool(ok), ", ".join(f"{v:.3f}" for v in got)


def _ticks(a: int, b: int) -> list[float]:
    """Seconds of song 01's or 02's ticks (beats 2 and 4) in mix bars ``a`` to ``b`` at 120, on the grid."""
    return [(bar - 1) * 2 + t for bar in range(a, b) for t in (0.5, 1.5)]


# from, at, bars, loop, pickup

def _from(h):
    first, third = h.amp(1000, 1, 1.15), h.amp(1000, 1.5, 1.65)
    return [_row("it sounds from the 1 of mix bar 1", h.db(1, 1.25) > -30, h.db(1, 1.25)),
            _row("its word waits for beat 3", third > -30 and first < third - 20, first, third),
            _row("and again a bar later", h.amp(1000, 2.5, 2.65) > -30 and h.amp(1000, 2, 2.15) < -40),
            _row("it goes on for eight bars", h.part("01", "bass", 8, 9) > -30 and h.db(9.05, 10) < -50)]


def _at(h):
    return [_row("nothing of the new song before bar 15", h.part("02", "bass", 13, 14.95) < -40, h.part("02", "bass", 13, 14.95)),
            _row("its bass from bar 15", h.part("02", "bass", 15, 16) > -30, h.part("02", "bass", 15, 16)),
            _row("its first word on the 1 of 15", h.amp(1400, 15, 15.15) > -30, h.amp(1400, 15, 15.15)),
            _row("still there in bar 24", h.part("02", "bass", 24, 25) > -30),
            _row("old song undisturbed", h.part("01", "bass", 1, 25) > -25)]


def _bars(h):
    before, after = h.part("01", "bass", 20.5, 21), h.part("01", "bass", 21.05, 22)
    return [_row("old song whole up to the end of bar 20", before > -30 and h.part("01", "bass", 1, 17) > -25, before),
            _row("old song gone from bar 21", after < -40 and h.amp(1000, 21, 21.3) < -40, after),
            _row("new song goes on", h.part("02", "bass", 21, 25) > -30)]


def _words(h: Heard, bar: int) -> list[float]:
    return [h.amp(1000, bar + k / 4 + 0.08, bar + k / 4 + 0.2) for k in range(4)]


def _loop(h):
    looped = [v for bar in (9, 10, 11, 12) for v in _words(h, bar)]
    before, after = _words(h, 8), _words(h, 13)
    return [_row("the first beat comes on every beat, bars 9 to 12", min(looped) > -30, min(looped)),
            _row("bar 8 as written", before[0] > -30 and max(before[2:]) < -40, *before),
            _row("bar 13 on again as written", after[0] > -30 and max(after[2:]) < -40, *after),
            _row("never a hole", all(h.part("01", "bass", b, b + 1) > -30 for b in range(8, 15)))]


def _pickup(h):
    ticks = _bars_of(h, _hits(h, 3200, 1, 5))
    bass, rung = h.part("01", "bass", 1, 3), h.part("01", "bass", 3.05, 3.45)
    return [_said("drums for exactly the last two bars", _near(ticks, [1.25, 1.75, 2.25, 2.75], 0.01), ticks),
            _row("the record rings on after the last drum", bass > -30 and rung > -30 and h.db(3.05, 3.45) > -35, rung),
            _row("and is over half a bar later", h.db(3.55, 4.5) < -50, h.db(3.55, 4.5))]


# key, wide, stretcher

def _pitched(semis: float, what: str):
    r = 2 ** (semis / 12)

    def check(h):
        bass = h.peak_hz(30 * r + 30, 100 * r + 20, 9, 17)
        moved, old = h.band(440 * r - 5, 440 * r + 5, 9, 17), h.band(435, 445, 9, 17)
        word = h.peak_hz(700 * r, 1300 * r, 9, 17)
        # the stretched bass tone comes out as two lines about 1 Hz either side of its place, so the strongest is loose
        return [_row(f"bass {what}", abs(_cents(bass, 82 * r)) < 35, bass),
                _row(f"voice {what}", abs(_cents(word, 1000 * r)) < 25, word),
                _row(f"chord {what}", moved > -34 and old < moved - 15, moved, old),
                _row("speed unchanged", _near(_hits(h, 3200 * r, 9, 11), _ticks(9, 11), 0.015)
                     or _near(_hits(h, 3200, 9, 11), _ticks(9, 11), 0.015))]

    return check


def _stretcher(h):
    usual = Heard(base(bars=24, plays=[_a(key=-2)]), h.songs)
    r = 2 ** (-2 / 12)
    a, b = h.frame(5), h.frame(21)
    apart = float(np.sqrt(np.mean((h.stereo[a:b] - usual.stereo[a:b]) ** 2)) / np.sqrt(np.mean(usual.stereo[a:b] ** 2)))
    bass, chord = h.peak_hz(60, 95, 9, 17), h.band(440 * r - 5, 440 * r + 5, 9, 17)
    return [_row("two semitones down", abs(_cents(bass, 82 * r)) < 35 and chord > -34, bass, chord),
            _row("as loud as ever", abs(h.db(5, 21) - usual.db(5, 21)) < 2, h.db(5, 21), usual.db(5, 21)),
            ("not the sound the usual engine gives", apart > 0.01, f"{apart:.3f}")]


# time, bpm, bend, ride, nudge, tempo

def _half_time(h):
    words = [h.amp(1150, b, b + 0.15) for b in range(1, 9)]
    ticks = _hits(h, 5200, 1, 9)
    want = [(2 * k + 1) * 0.6 * 1.0 for k in range(len(ticks))]
    return [_row("a song bar over two mix bars: word on 1, 3, 5, 7", min(words[0::2]) > -30 and max(words[1::2]) < -40, *words),
            _said("ticks every 1.2 s from 0.6 s (its own speed)", len(ticks) == 8 and _near(ticks, want, 0.012), ticks),
            _row("at its own pitch", abs(_cents(h.peak_hz(90, 130, 1, 9), 110)) < 25, h.peak_hz(90, 130, 1, 9))]


def _own_tempo(h):
    ticks = _hits(h, 5200, 5, 13)
    want = [8 + 0.6 + 1.2 * k for k in range(len(ticks))]
    bass = h.peak_hz(100, 122, 5, 13)
    return [_said("song 03 at 100 from mix bar 5", len(ticks) >= 12 and _near(ticks, want, 0.015), ticks),
            _row("at its own pitch", abs(_cents(bass, 110)) < 25, bass),
            _said("the old song stays on the grid", _near(_hits(h, 3200, 5, 13), _ticks(5, 13), 0.012), _hits(h, 3200, 5, 13))]


def _bend(h):
    ticks, t = _hits(h, 3200, 7, 13), _ticks(7, 13)
    late = [g - w for g, w in zip(ticks, t)]
    during = h.peak_hz(70, 95, 9, 9.25)
    return [_said("on the grid before bar 9", len(late) == len(t) and max(map(abs, late[:4])) < 0.006, late),
            _said("20 ms ahead afterwards, and staying there",
                  len(late) == len(t) and all(abs(v + 0.020) < 0.006 for v in late[5:]), late),
            _row("pitch up with the push", 40 < _cents(during, 82) < 100, during),
            _row("pitch back after it", abs(_cents(h.peak_hz(70, 95, 10, 12), 82)) < 15, h.peak_hz(70, 95, 10, 12))]


def _offsets(h: Heard, hz: float, a: int, b: int, beat4: bool = False) -> list[float] | None:
    """How late each tick of bars ``a`` to ``b`` is against the grid. ``beat4``: only those of beat 4, for song 02, whose
    word has a harmonic at its tick's pitch and hides the one on beat 2."""
    got, want = _hits(h, hz, a, b), _ticks(a, b)
    if beat4:
        got, want = [t for t in got if 1.2 < t % 2 < 1.8], [t for t in want if t % 2 > 1]
    return [g - w for g, w in zip(got, want)] if len(got) == len(want) else None


def _ride(h):
    spans = [(2, 5, 0.0), (9, 13, 0.040), (18, 24, 0.0)]
    rows = []
    for a, b, want in spans:
        off = _offsets(h, 3200, a, b)
        rows.append(_said(f"ticks {want * 1000:.0f} ms late in bars {a} to {b - 1}",
                          off is not None and all(abs(v - want) < 0.006 for v in off), off or []))
    way = _offsets(h, 3200, 7, 8)
    rows.append(_said("half way there in bar 7: eased, not jumped", way is not None and all(0.008 < v < 0.032 for v in way), way or []))
    return rows


def _nudge(h):
    off = _offsets(h, 4200, 18, 24, beat4=True)
    old = _offsets(h, 3200, 18, 24)
    return [_said("new song's ticks 30 ms late", off is not None and all(abs(v - 0.030) < 0.006 for v in off), off or []),
            _said("old song where it was", old is not None and max(map(abs, old)) < 0.006, old or [])]


RAMP = [[1, 120], [9, 120], [17, 126]]


def _tempo(h):
    grid = booth_score.tempo_map({"bars": 24, "tempo": RAMP}, RATE)
    want = [float(grid.beat_to_seconds((bar - 1) * 4 + beat)) for bar in range(2, 24) for beat in (1, 3)]
    got = _hits(h, 3200, 2, 24)
    off = [g - w for g, w in zip(got, want)]
    return [("every tick where a mix ramping 120 to 126 over bars 9 to 17 puts it", len(got) == len(want) and max(map(abs, off)) < 0.015,
             f"{len(got)} of {len(want)}, worst {max(map(abs, off), default=9) * 1000:.0f} ms")]


# echo, resonance, reverb

def _echoes(want: list[float], quiet: list[float]):
    """``want``: mix bars the last tick must come back on after the song ends at 17; ``quiet``: where it must not."""
    def check(h):
        got = _bars_of(h, _hits(h, 3200, 17.02, 18.5, 0.006))
        there = [h.amp(3200, q - 0.005, q + 0.025) for q in quiet]
        return [_said(f"the snare comes back at bars {want}", _near(got[:len(want)], want, 0.012), got),
                _row("and nowhere else there", all(v < -55 for v in there), *there),
                _row("the song itself has stopped", h.part("01", "bass", 17.5, 18.5) < -40)]

    return check


def _echo_solo(**fields) -> dict:
    return base(plays=[_a(bars=16, moves={"echo": [[16.7, -60], [16.7, -3], [17, -3]]}, **fields)])


def _delayed(s: dict) -> bool:
    return any(f.get("kind", "").startswith("delay.") for p in s["plays"] for f in p.get("fx", []))


def _pingpong(h):
    sides = []
    for bar in (17.125, 17.5, 17.875):
        left, right = h.amp(3200, bar - 0.003, bar + 0.02, "left"), h.amp(3200, bar - 0.003, bar + 0.02, "right")
        sides.append((left - right, max(left, right)))
    d = [s[0] for s in sides]
    return [_row("three repeats heard", all(s[1] > -55 for s in sides), *(s[1] for s in sides)),
            _row("each from the other side", all(abs(v) > 10 for v in d) and d[0] * d[1] < 0 and d[1] * d[2] < 0, *d),
            _row("the song itself stays in the middle", abs(h.db(9, 17, "left") - h.db(9, 17, "right")) < 1)]


def _resonance(h):
    plain, swept = h.amp(440, 5, 7), h.amp(440, 10, 12)
    return [_row("low cut on in bars 9 to 12: bass gone", h.part("01", "bass", 10, 12) < h.part("01", "bass", 5, 7) - 20),
            _row("the filter whistles: 440 stands up", swept > plain + 8, plain, swept),
            _row("and only for those bars", abs(h.amp(440, 15, 17) - plain) < 2 and h.part("01", "bass", 15, 17) > -30)]


def _tail(h: Heard, a: float, b: float) -> float:
    return h.band(2900, 3500, a, b)


def _hall(h):
    early, late = _tail(h, 17.05, 17.5), _tail(h, 18.25, 19)
    return [_row("a tail after the song has stopped", early > -70, early),
            _row("a long one: still ringing over a bar later", late > -90, late),
            _row("the song itself has stopped", h.part("01", "bass", 17.5, 18.5) < -40)]


def _dull(h):
    mids, air = h.band(400, 700, 17.02, 17.25), _tail(h, 17.02, 17.25)
    return [_row("a tail after the song has stopped", mids > -50, mids),
            _row("the highs die out of it", mids - air > 28, mids, air),
            _row("the song itself has stopped", h.part("01", "bass", 17.5, 18.5) < -40)]


def _verb_solo(**fields) -> dict:
    return base(plays=[_a(bars=16, moves={"reverb": [[15.9, -60], [16, 0], [17, 0]]}, **fields)])


# duck, trim, eq, polarity, fades

def _duck(h):
    def dip(a, b):
        out = []
        for bar in range(a, b):
            for k in range(4):
                beat = bar + k / 4
                out.append(h.amp(440, beat + 0.25 * 0.04, beat + 0.25 * 0.14) - h.amp(440, beat + 0.25 * 0.72, beat + 0.25 * 0.97))
        return float(np.median(out))

    under, before = dip(18, 24), dip(9, 15)
    return [_row("old song goes down about 9 dB on the new kick", -12.5 < under < -6, under),
            _row("not before the new song is in", abs(before) < 2, before),
            _row("the new song does not go down", h.part("02", "bass", 18, 24) > -20)]


def _trim(h):
    ref = Heard(base(), h.songs)
    rows = []
    for name, level in (("bass", lambda x: x.part("02", "bass", 19, 24)), ("chord", lambda x: x.part("02", "music", 19, 24)),
                        ("snare", lambda x: x.band(4150, 4250, 19, 24)), ("voice", lambda x: x.amp(1400, 19, 19.15))):
        d = level(h) - level(ref)
        rows.append(_row(f"new song's {name} 6 dB down", -7 < d < -5, d))
    d = h.part("01", "bass", 19, 24) - ref.part("01", "bass", 19, 24)
    return [*rows, _row("old song untouched", abs(d) < 0.7, d)]


def _eq(h):
    low, chord, word = h.part("01", "bass", 9.1, 13), h.amp(440, 9.1, 13), h.amp(1000, 10, 10.3)
    ref = h.amp(440, 5, 7)
    return [_row("bass gone in bars 9 to 12", low < h.part("01", "bass", 5, 7) - 30, low),
            _row("the 440 of the chord gone with it", chord < ref - 10, ref, chord),
            _row("the voice stays", word > h.amp(1000, 6, 6.3) - 3, word),
            _row("back from bar 13", h.amp(440, 15, 17) > ref - 2 and h.part("01", "bass", 15, 17) > -30)]


def _cancel(h):
    one = Heard(_solo(), h.songs)
    gone = h.db(9.02, 12.98)
    return [_row("silent from 9 to the end of 12", gone < -60, gone),
            _row("both copies sounding before and after",
                 all(h.db(a, b) > one.db(a, b) + 5 for a, b in ((5, 9), (13, 17))), h.db(5, 9), h.db(13, 17))]


def _fade(part_no: str, at: dict, tol: float = 2.0, level: tuple = (5, 9)):
    """``at``: {mix bar: dB under the full level} of the old or new song's bass, read a quarter bar around it."""
    def check(h):
        full = h.part(part_no, "bass", *level)
        rows = []
        for bar, want in at.items():
            d = h.part(part_no, "bass", bar - 0.125, bar + 0.125) - full
            rows.append(_row(f"about {want:.0f} dB at bar {bar:g}", abs(d - want) < tol, d))
        return rows

    return check


# roll, gate, stops, compressor, tuning

def _roll(h):
    got = _bars_of(h, _hits(h, 3200, 16, 18))
    want = [16.25, 16.375, 16.5, 16.625, 16.75, 17.25, 17.75]
    return [_said("the snare stutters in eighths on beats 2 and 3 of bar 16, then the song is where it was", _near(got, want, 0.01), got),
            _row("song goes on", h.part("01", "bass", 17, 21) > -30)]


def _gated(h):
    opened = [h.db(9 + k / 8 + 0.008, 9 + k / 8 + 0.054) for k in range(16)]
    shut = [h.db(9 + k / 8 + 0.070, 9 + k / 8 + 0.117) for k in range(16)]
    return [_row("sounds in the first half of every half beat, bars 9 and 10", min(opened) > -35, min(opened)),
            _row("shut in the other half", max(shut) < -50, max(shut)),
            _row("untouched before and after", h.db(8.8, 8.86) > -35 and h.db(11.07, 11.12) > -35)]


def _brake(h):
    early, late = h.peak_hz(500, 1150, 16.0, 16.1), h.peak_hz(300, 1150, 16.2, 16.35)
    return [_row("the song right up to bar 16", h.part("01", "bass", 15, 16) > -30),
            _row("its word sags", 850 < early < 1010, early),
            _row("and keeps sinking", 550 < late < 850, late),
            _row("the bass has left its note by the second half", h.amp(82, 16.5, 17) < -32, h.amp(82, 16.5, 17)),
            _row("still grinding before the stop", h.db(16.5, 16.75) > -40, h.db(16.5, 16.75)),
            _row("dead from bar 17", h.db(17.02, 19) < -60, h.db(17.02, 19))]


def _spinback(h):
    high, usual = h.band(1500, 2900, 16.5, 16.625), h.band(1500, 2900, 15.5, 15.625)
    return [_row("untouched up to beat 3 of bar 16", h.part("01", "bass", 16, 16.5) > -30),
            _row("thrown backwards: the pitch leaps up", high > max(usual, -60) + 15, usual, high),
            _row("over in two beats", h.db(17.02, 19) < -60, h.db(17.02, 19))]


def _spinup(h):
    low = h.peak_hz(80, 900, 1.06, 1.19)
    ticks = _bars_of(h, _hits(h, 3200, 1.6, 3))
    return [_row("the chord starts low", 100 < low < 420, low),
            _row("something is moving from the start", h.db(1.02, 1.25) > -40, h.db(1.02, 1.25)),
            _row("at pitch from beat 3", abs(_cents(h.peak_hz(70, 95, 1.55, 3), 82)) < 25, h.peak_hz(70, 95, 1.55, 3)),
            _said("and in time", _near(ticks, [1.75, 2.25, 2.75], 0.01), ticks)]


def _squash(h):
    ref = Heard(base(), h.songs)

    def pump(x):
        return float(np.median([x.amp(440, bar + k / 4 + 0.01, bar + k / 4 + 0.035) - x.amp(440, bar + k / 4 + 0.18, bar + k / 4 + 0.245)
                                for bar in range(5, 9) for k in range(4)]))

    down, breathes = h.db(5, 13) - ref.db(5, 13), pump(h) - pump(ref)
    new = h.part("02", "bass", 18, 24) - ref.part("02", "bass", 18, 24)
    return [_row("old song held down", down < -4, down),
            _row("it breathes: the chord dips on every kick", breathes < -1.5, breathes),
            _row("the new song is left alone", abs(new) < 0.7, new)]


def _sharp(h):
    bass, word = h.peak_hz(68, 80, 18, 25), h.peak_hz(1200, 1320, 18, 25)
    old = h.peak_hz(78, 90, 1, 16)
    return [_row("song 04 as cut, 35 cents sharp", abs(_cents(bass, 73) - 35) < 10 and abs(_cents(word, 1250) - 35) < 10, bass, word),
            _row("song 01 at concert pitch", abs(_cents(old, 82)) < 10, old)]


def _tuned_to(h):
    old, word = h.peak_hz(78, 90, 1, 16), h.peak_hz(960, 1080, 1, 16)
    bass = h.peak_hz(68, 80, 18, 25)
    return [_row("song 01 brought up 35 cents", abs(_cents(old, 82) - 35) < 10 and abs(_cents(word, 1000) - 35) < 10, old, word),
            _row("song 04 left where it was cut", abs(_cents(bass, 73) - 35) < 10, bass)]


WITH_04 = base(plays=[_a(), _b(song="04")])


def _quarter_up(s: dict, pid: str) -> bool:
    return abs(float(play(s, pid).get("key", 0)) - 0.35) < 0.08


TASKS = [
    Task(id="start-mid-bar", control="from",
         text="Drop the old song (a) on the 1 of mix bar 1, but not from the top of its record: cue it two beats into "
              "its own first bar, so that its next downbeat falls on beat 3 of our bar. Run it for 8 mix bars.",
         start=_solo(8), solution=base(bars=24, plays=[_a(bars=8, **{"from": 1.5})]),
         wrong=base(bars=24, plays=[_a(bars=8, **{"from": 1.25})]),
         used=lambda s: any(p["from"] % 1 for p in _plays(s, "01")), check=_from),
    Task(id="bring-in-earlier", control="at",
         text="Bring the new song (b) in earlier: its first bar on the 1 of mix bar 15, and let it play out to the end "
              "of mix bar 24. The old song stays as it is.",
         solution=base(plays=[_a(), _b(at=15, bars=10)]), wrong=base(plays=[_a(), _b(at=13, bars=12)]),
         used=lambda s: any(p["at"] == 15 for p in _plays(s, "02")), check=_at),
    Task(id="cut-short", control="bars",
         text="Get the old song (a) out earlier: its last bar is mix bar 20, then it is gone, a clean cut. The new song "
              "carries on alone.",
         solution=with_play("a", bars=20), wrong=with_play("a", bars=22),
         used=lambda s: any(p["at"] + p["bars"] == 21 for p in _plays(s, "01")), check=_bars),
    Task(id="hold-first-beat", control="loop",
         text="Hold the old song (a) on its downbeat from mix bar 9 to the end of bar 12: the first beat of the bar, that one "
              "beat only, again on every beat. At bar 13 let it run on from its own bar 13.",
         start=_solo(), solution=base(plays=_split(9, 13, loop=0.25)), wrong=base(plays=_split(9, 13, loop=0.5)),
         used=lambda s: any(p.get("loop") or p.get("roll") for p in s["plays"]), check=_loop),
    Task(id="ring-out-the-record", control="pickup_before_bar_1",
         text="On the 1 of mix bar 1 play the last two bars of song 01, and do not stop on its last drum: leave the "
              "record running another half a bar, so its ring-out past the final bar is heard. Nothing else.",
         start=_solo(2), solution=base(plays=[_a(bars=2.5, **{"from": 31})]),
         wrong=base(plays=[_a(bars=2, **{"from": 31})]),
         used=lambda s: any(p["from"] < 1 or p["from"] + p["bars"] / p.get("time", 1) > 33 for p in _plays(s, "01")),
         check=_pickup),
    Task(id="two-down", control="key",
         text="Take the old song (a) down two semitones for the whole of it, at the same speed.",
         start=_solo(), solution=_solo(key=-2), wrong=_solo(key=-1),
         used=lambda s: any(p.get("key") for p in _plays(s, "01")), check=_pitched(-2, "two semitones down")),
    Task(id="up-a-fifth", control="wide",
         text="I know it will sound processed, do it anyway: push the old song (a) up a fifth, seven semitones, at the "
              "same speed, past the range you would normally allow yourself.",
         start=_solo(), solution=_solo(key=7, wide=True), wrong=_solo(key=3),
         used=lambda s: any(p.get("wide") is True for p in _plays(s, "01")), check=_pitched(7, "a fifth up")),
    Task(id="other-algorithm", control="stretcher",
         text="Take the old song (a) down two semitones, and have the voice and the music processed by the Signalsmith "
              "algorithm instead of the usual Rubber Band.",
         start=_solo(key=-2), solution=_solo(key=-2, stretcher="signalsmith"), wrong=_solo(key=-2),
         used=lambda s: any(p.get("stretcher") == "signalsmith" for p in _plays(s, "01")), check=_stretcher),
    Task(id="half-time", control="time",
         text="We are running at 200 beats a minute and song 03 is a 100 tune. Play it from the top at its own natural "
              "speed, so that each of its bars spans two of ours, from mix bar 1 for 8 mix bars.",
         start=base(bars=8, tempo=[[1, 200]], plays=[]),
         solution=base(bars=8, tempo=[[1, 200]], plays=[{"id": "c", "song": "03", "from": 1, "at": 1, "bars": 8, "time": 2}]),
         wrong=base(bars=8, tempo=[[1, 200]], plays=[{"id": "c", "song": "03", "from": 1, "at": 2, "bars": 7, "time": 2}]),
         used=lambda s: any(p.get("time") == 2 or p.get("bpm") == 100 for p in _plays(s, "03")), check=_half_time),
    Task(id="sync-off", control="bpm",
         text="From mix bar 5 to the end of bar 12, lay song 03 (from its top) over the old song with sync off: it runs "
              "at its own 100 beats a minute while the floor stays at 120.",
         start=_solo(),
         solution=base(plays=[_a(), {"id": "c", "song": "03", "from": 1, "at": 5, "bars": 8, "bpm": 100}]),
         wrong=base(plays=[_a(), {"id": "c", "song": "03", "from": 1, "at": 5, "bars": 8, "bpm": 104}]),
         used=lambda s: any("bpm" in p for p in _plays(s, "03")), check=_own_tempo),
    Task(id="platter-push", control="bend",
         text="Give the old song (a) a push on the platter: on the 1 of mix bar 9, for one beat, 4 percent faster, pitch "
              "and all. Let go and leave it as far ahead as the push put it.",
         start=_solo(), solution=_solo(bend=[{"at": 9, "beats": 1, "percent": 4}]),
         wrong=_solo(bend=[{"at": 9, "beats": 1, "percent": -4}]),
         used=_any("bend"), check=_bend),
    Task(id="ride-late-and-back", control="ride",
         text="Work the pitch fader on the old song (a), gently: starting on bar 5, ease it back so that by bar 9 it sits 40 "
              "milliseconds behind the grid. Hold it there to bar 13, then ease it back to dead on by bar 17.",
         start=_solo(), solution=_solo(ride=[[5, 0], [9, 40], [13, 40], [17, 0]]), wrong=_solo(nudge_ms=40),
         used=_any("ride"), check=_ride),
    Task(id="nudge-later", control="nudge_ms",
         text="The new song (b) is flamming ahead of the old one. Set its whole play 30 milliseconds later, the same all "
              "the way through.",
         solution=with_play("b", nudge_ms=30), wrong=with_play("b", nudge_ms=-30),
         used=lambda s: any("nudge_ms" in p or "ride" in p for p in _plays(s, "02")), check=_nudge),
    Task(id="speed-up", control="tempo",
         text="Lift the whole floor: 120 beats a minute up to the end of bar 8, then climb evenly from the 1 of bar 9 and "
              "arrive at 126 on the 1 of bar 17, and stay there.",
         start=_solo(), solution=base(tempo=RAMP, plays=[_a()]),
         wrong=base(tempo=[[1, 120], [13, 120], [13, 126]], plays=[_a()]),
         used=lambda s: len(s["tempo"]) > 1, check=_tempo),
    Task(id="echo-dotted", control="echo_beats",
         text="The old song (a) ends with mix bar 16. Throw only its very last snare (beat 4) into the echo, with the "
              "repeats a beat and a half apart, ringing on after the cut.",
         start=base(plays=[_a(bars=16)]), solution=_echo_solo(echo_beats=1.5), wrong=_echo_solo(echo_beats=0.75),
         used=lambda s: any("echo_beats" in p for p in s["plays"]) or _delayed(s),
         check=_echoes([17.125, 17.5, 17.875], [17.3125, 17.6875])),
    Task(id="echo-once", control="echo_feedback",
         text="The old song (a) ends with mix bar 16. Echo its last snare (beat 4) so that it comes back exactly once, a "
              "beat and a half later, and no more.",
         start=base(plays=[_a(bars=16)]), solution=_echo_solo(echo_beats=1.5, echo_feedback=0),
         wrong=_echo_solo(echo_beats=1.5),
         used=lambda s: any("echo_feedback" in p for p in s["plays"]) or _delayed(s),
         check=_echoes([17.125], [17.5, 17.875])),
    Task(id="echo-left-right", control="echo_pingpong",
         text="The old song (a) ends with mix bar 16. Echo its last snare (beat 4) every beat and a half, and have the "
              "repeats bounce across the room: one side, then the other, then back.",
         start=_echo_solo(echo_beats=1.5), solution=_echo_solo(echo_beats=1.5, echo_pingpong=True),
         wrong=_echo_solo(echo_beats=1.5),
         used=lambda s: any(p.get("echo_pingpong") for p in s["plays"]) or _delayed(s), check=_pingpong),
    Task(id="screaming-low-cut", control="resonance",
         text="From mix bar 9 to the end of bar 12, cut everything under 440 Hz off the old song (a), and wind the filter "
              "up so hard that it whistles right at the cutoff. Out again on the 1 of bar 13.",
         start=_solo(), solution=_solo(resonance=8, moves={"hp": [[9, 20], [9, 440], [13, 440], [13, 20]]}),
         wrong=_solo(moves={"hp": [[9, 20], [9, 440], [13, 440], [13, 20]]}),
         used=lambda s: any("resonance" in p for p in s["plays"])
         or any("filter" in f.get("kind", "") for p in s["plays"] for f in p.get("fx", [])), check=_resonance),
    Task(id="huge-hall", control="reverb_size",
         text="The old song (a) ends with mix bar 16. Send its last bar into the biggest hall you have, so it is still "
              "hanging in the air well over a bar after the cut.",
         start=base(plays=[_a(bars=16)]), solution=_verb_solo(reverb_size=1.0), wrong=_verb_solo(reverb_size=0.2),
         used=lambda s: any("reverb_size" in p for p in s["plays"])
         or any(f.get("kind", "").startswith("reverb.") for p in s["plays"] for f in p.get("fx", [])), check=_hall),
    Task(id="dark-tail", control="reverb_damping",
         text="The old song (a) ends with mix bar 16. Leave a reverb tail from its last bar, a dark one: as dull as the "
              "unit goes, the highs soaked up.",
         start=base(plays=[_a(bars=16)]), solution=_verb_solo(reverb_damping=1.0), wrong=_verb_solo(reverb_damping=0.0),
         used=lambda s: any("reverb_damping" in p for p in s["plays"])
         or any(f.get("kind", "").startswith("reverb.") for p in s["plays"] for f in p.get("fx", [])), check=_dull),
    Task(id="pump-under-kick", control="duck",
         text="While the new song (b) is in, make the old one (a) pump out of the way of the new kick: down 9 dB on every "
              "kick and straight back up.",
         solution=with_play("a", duck={"under": "b", "of": "kick", "depth_db": 9}),
         wrong=with_play("a", duck={"under": "b", "of": "voice", "depth_db": 9}),
         used=lambda s: any("duck" in p for p in _plays(s, "01")), check=_duck),
    Task(id="gain-down", control="trim_db",
         text="The new song (b) is coming in hot. Turn its input gain down by 6 dB, everything of it, for as long as it "
              "plays; leave the old one alone.",
         solution=with_play("b", trim_db=-6), wrong=with_play("b", trim_db=-3),
         used=lambda s: any("trim_db" in p or "level" in p.get("moves", {}) for p in _plays(s, "02")), check=_trim),
    Task(id="move-the-split", control="eq_hz",
         text="On the old song (a), shift where your low band hands over to your mids up to 600 Hz (highs from 2.5 kHz), "
              "then kill the lows from mix bar 9 to the end of bar 12.",
         start=_solo(),
         solution=_solo(eq_hz=[600, 2500], moves={"low": [[9, 0], [9, -60], [13, -60], [13, 0]]}),
         wrong=_solo(moves={"low": [[9, 0], [9, -60], [13, -60], [13, 0]]}),
         used=_any("eq_hz"), check=_eq),
    Task(id="phase-cancel", control="polarity",
         text="Two copies of song 01 are running on top of each other (a and c). From mix bar 9 to the end of bar 12 make "
              "them cancel each other out to silence by flipping the phase of one, both records still running.",
         start=base(plays=[_a(), _a(id="c")]),
         solution=base(plays=[_a(), _a(id="c", bars=8), _a(id="c2", **{"from": 9}, at=9, bars=4, polarity=-1),
                              _a(id="c3", **{"from": 13}, at=13, bars=12)]),
         wrong=base(plays=[_a(), _a(id="c", polarity=-1)]),
         used=lambda s: any(p.get("polarity") == -1 for p in s["plays"]), check=_cancel),
    Task(id="slow-fade-in", control="fade_in_ms",
         text="Fade the new song (b) in from nothing over two bars, four seconds, rising evenly in a straight line.",
         solution=with_play("b", fade_in_ms=4000), wrong=with_play("b", fade_in_ms=1000),
         used=lambda s: any("fade_in_ms" in p or "level" in p.get("moves", {}) for p in _plays(s, "02")),
         check=_fade("02", {17.25: -18.0, 18: -6.0, 18.5: -2.5, 20: 0.0}, 2.5, (20, 24))),
    Task(id="slow-fade-out", control="fade_out_ms",
         text="Fade the old song (a) away over its last four bars, eight seconds, falling evenly in a straight line to "
              "nothing at the end of bar 24.",
         solution=with_play("a", fade_out_ms=8000), wrong=with_play("a", fade_out_ms=2000),
         used=lambda s: any("fade_out_ms" in p or "level" in p.get("moves", {}) for p in _plays(s, "01")),
         check=_fade("01", {20: 0.0, 22: -2.5, 23: -6.0, 24: -12.0})),
    Task(id="equal-power-out", control="fade_shape",
         text="Fade the old song (a) out over its last four bars, eight seconds, with an equal-power curve, the kind that "
              "holds up in the middle of a crossfade.",
         start=with_play("a", fade_out_ms=8000), solution=with_play("a", fade_out_ms=8000, fade_shape="equal_power"),
         wrong=with_play("a", fade_out_ms=8000),
         used=lambda s: any(p.get("fade_shape") == "equal_power" or "level" in p.get("moves", {}) for p in _plays(s, "01")),
         check=_fade("01", {20: 0.0, 23: -3.0, 24: -8.3}, 1.5)),
    Task(id="stutter", control="roll",
         text="On beat 2 of mix bar 16 stutter the old song (a): the first eighth of that beat over and over for two "
              "beats, then it carries on as if it had never stopped.",
         start=_solo(), solution=_solo(roll={"at": 16.25, "beats": 2, "slice": 0.5}),
         wrong=_solo(roll={"at": 16.25, "beats": 2, "slice": 1}),
         used=lambda s: any("roll" in p or p.get("loop") for p in s["plays"]), check=_roll),
    Task(id="chop", control="gate",
         text="Chop the old song (a) for bars 9 and 10: in every eighth note let it through for the first half and shut "
              "it for the second. Whole again from bar 11.",
         start=_solo(), solution=_solo(gate={"at": 9, "beats": 8, "every": 0.5, "open": 0.5}),
         wrong=_solo(gate={"at": 9, "beats": 8, "every": 1, "open": 0.5}),
         used=_any("gate"), check=_gated),
    Task(id="hit-stop", control="brake",
         text="End the old song (a) by hitting stop on the 1 of mix bar 16: the record drags down to a standstill over "
              "that whole bar, and nothing of it after.",
         start=_solo(), solution=_solo(bars=16, brake={"at": 16, "beats": 4}),
         wrong=_solo(bars=16, brake={"at": 16.75, "beats": 1}),
         used=_any("brake"), check=_brake),
    Task(id="rewind", control="spinback",
         text="On beat 3 of mix bar 16 yank the old song (a) backwards and let it wind down over two beats, then it is "
              "gone.",
         start=_solo(), solution=_solo(bars=16, spinback={"at": 16.5, "beats": 2}),
         wrong=_solo(bars=16, brake={"at": 16.5, "beats": 2}),
         used=_any("spinback"), check=_spinback),
    Task(id="dead-platter-start", control="spinup",
         text="Start the old song (a) off a dead platter on the 1 of mix bar 1: let the motor drag it up so that it is at "
              "speed, and in its right place, by beat 3.",
         start=_solo(), solution=_solo(spinup={"beats": 2}), wrong=_solo(fade_in_ms=1000),
         used=_any("spinup"), check=_spinup),
    Task(id="squash-one-deck", control="compressor",
         text="Squash the old song (a) alone, all the way through, to hold its peaks down: threshold -30 dB, ratio 8 to 1, "
              "1 ms attack, 100 ms release, no make-up gain.",
         solution=with_play("a", compressor={"threshold_db": -30, "ratio": 8, "attack_ms": 1, "release_ms": 100}),
         wrong=with_play("a", trim_db=-6),
         used=_any("compressor"), check=_squash),
    Task(id="leave-it-sharp", control="tune_off",
         text="The new song (b) is song 04, cut a third of a semitone sharp, and I like it that way: do not let it be "
              "pulled to concert pitch. The old song stays at concert pitch.",
         start=WITH_04, solution=with_play("b", WITH_04, tune_off="he likes it as it was cut"),
         wrong=base(tune_to="04", plays=[_a(), _b(song="04")]),
         used=lambda s: bool(play(s, "b").get("tune_off")) or _quarter_up(s, "b"), check=_sharp),
    Task(id="tune-the-night-to-it", control="tune_to",
         text="The new song (b) is song 04, cut sharp of concert pitch. Do not move it: bring everything else up to meet "
              "it.",
         start=WITH_04, solution=base(tune_to="04", plays=[_a(), _b(song="04")]),
         wrong=with_play("b", WITH_04, tune_off="leave it"),
         used=lambda s: s.get("tune_to") == "04" or _quarter_up(s, "a"), check=_tuned_to),
]
