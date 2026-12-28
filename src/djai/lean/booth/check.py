"""The independent check of a finished booth mix (DJAI-549, 556): what can be measured on the audio itself.

``check_mix(mix, rate, plan, channels)`` returns one ``groove_types.Check`` a fault. It takes nothing from the booth's code:
the plan says where bars, decks and joins are meant to be, and the audio says what happened.

``plan``: ``{"bars": [frame of every bar line, bar 1 first; an end line is optional], "bpm": [...],
"decks": [{"song", "from_bar", "to_bar", "channel"?, "pattern"?}], "joins": [{"from_bar", "to_bar"}], "stops"?: [[from_bar,
to_bar]], "chops"?: [[from_bar, to_bar]] (gates and rolls: a deliberate stutter, no hole and no cut word),
"own_voice"?: {channel: mono audio as long as the mix},
"meant"?: [[from_bar, to_bar]] (where the score cuts on purpose: a brake, a spinback, a scratch), "cut_words"?: [[channel, frame]] (places where the score enters or leaves a song while it is
singing: a jump from voice to voice makes no silence to hear; channel "shot" for a piece in no channel, taken as given), "partial_channels"?: true, "own"?: mono audio as long as the mix}``. ``own``: the songs as they are, laid where the
mix plays them, with none of the mix's moves. A deck's ``hits``: the frames of the mix where its song's own strong kicks
belong. ``pattern``: how strong the song's own kick is in each sixteenth of its bar (16
numbers). ``partial_channels``: the channels hold only the places the overlap checks need. Bars count from 1 and ``to_bar``
is NOT included. ``channels``: ``{"<channel>.<vocals|bass|drums|other>": audio as long as the mix}``; a deck's channel is its
``channel``, else its place in ``decks`` counted from 1.

The limits (27 December 2026); first choices, none judged by a listener. Those of ``two_basses``, ``word_cut`` and the
kick floor were changed after the planted-fault exam of 120 files (DJAI-537): set on its odd-numbered files, then read
on the even ones. Odd / even: cut words found 10 of 11 / 2 of 5, doubled basses 6 of 6 / 10 of 10, clean files with any
failed check 0 of 18 / 0 of 22. On six real songs, a voice muted while singing was found 26 of 36 times.
Cuts of any length and place (60 to 500 ms off a phrase, seeds held back, 28 December): found 90 of 96 with the song's own
voice (86 of 96 stretched and pitch-shifted), no uncut file flagged; from the channel alone 33 and 12 of 96.

* ``grid``      the song's own strong kicks where they belong, found in the drum parts, which the mix must hold in place
  (else strong hits against the nearest sixteenth): at most 15 ms off over any 8 bars. A song whose drums sit 20 dB under
  it has no kicks of its own to judge.
* ``flam``      two decks' kicks 10 to 70 ms apart: fewer than 3 such pairs in any 4 bars.
* ``bar_phase``  each deck's kicks fall in the sixteenths of the MIX bar where the song's own drums have them in its bar
  (the best cyclic shift is none, or no shift fits within 80 % as well). This sees a whole-sixteenth slip that ``grid`` does not.
* ``stops``      a declared stop of at most 2 bars is excused from ``hole`` and ``level_jump``; a longer one is not.
* ``two_basses``  two decks' bass lines (30 to 150 Hz, within 15 dB of the mix's loud low end; a rest of up to one beat is
  inside a line, so two that take turns count as two) together at most one bar within any 4 bars.
* ``two_voices``  two decks' voices (within 18 dB of the mix's loud level) together at most 1.0 s on end.
* ``key_clash``   in an overlap, bars where the two melodies sit a semitone apart (that share over 0.7 of semitone plus
  unison): fewer than 2.
* ``level_jump``  neighbouring bars (K-weighted) at most 6 dB apart.
* ``song_level``  8 bars before a join against 8 bars after it: at most 3 dB apart.
* ``hole``      nowhere 25 dB under the two bars around for longer than half a beat.
* ``click``     no lone spike within 30 ms of a deck's start or end, a join or its end (``file_check``'s spike score).
* ``true_peak``   at most -1 dBTP.
* ``word_cut``    no deck's voice is taken away while it sounds. With ``own_voice`` (the song's voice laid dry where the
  channel plays it) the two are compared every 10 ms: the channel drops 20 dB against the song within 30 ms and stays
  there for 40 ms of the song's voice. Without it, from the channel alone: no dead stop (25 dB down for the 150 ms after); its last 10 ms are within 8 dB of the loud level of the second before
  (a word that ends by itself has mostly fallen further; a cut of a word's quiet last part is not seen this way). Not inside
  ``chops`` or ``meant``. Also every ``cut_words`` frame at which the deck's voice is sounding.
* A kick counts only if it is within 30 dB of the mix's loud level (a detector finds onsets in silence).
* Silence after the last bar line is not part of the mix.

A check without what it needs is ``judged`` False and ``passed`` False: never shown as a pass. Where no two decks sound
together, the overlap checks pass as such. ``at_s`` and ``bar`` give the worst place.

Limits of the method: ``grid`` alone passes a track shifted by a whole sixteenth, and ``bar_phase`` cannot see a shift that
leaves the pattern as it was (a kick on every beat moved by a beat); an undeclared breakdown is reported by ``level_jump``
and ``hole``; voices and basses are what the
separator put into those parts; the key measure is a rough chroma reading; a cut inside a word that keeps sounding
through an echo, or that runs straight into other singing with no ``cut_words`` frame, is not seen.
"""

from __future__ import annotations

from itertools import combinations

import numpy as np
from scipy.signal import butter, correlate, sosfiltfilt, stft

from .. import beat_layer, file_check, loudness
from ..groove_types import Check

GRID_MS, GRID_BARS, GRID_HITS = 15.0, 8, 8          # hits needed before a window is judged
FLAM_MS, FLAM_FAR_MS, FLAM_COUNT, FLAM_BARS = 10.0, 70.0, 3, 4
BASS_HZ, BASS_UNDER_DB, BASS_BARS, BASS_WINDOW_BARS = (30.0, 150.0), 15.0, 1.0, 4
KICK_UNDER_DB, TAIL_FLOOR = 30.0, 1e-3
VOICE_UNDER_DB, VOICE_S = 18.0, 1.0
CHORD_HZ, SEMITONE_SHARE, CLASH_BARS = (100.0, 2000.0), 0.7, 2
JUMP_DB, SONG_DB, SONG_BARS = 6.0, 3.0, 8
HOLE_DB, HOLE_BEATS = 25.0, 0.5
CUT_MS, PEAK_DBTP = 30.0, -1.0
WORD_BEFORE_S, WORD_GAP_S, WORD_AFTER_S, WORD_DROP_DB = 0.03, 0.01, 0.15, 25.0
WORD_END_DB, WORD_UNDER_DB, WORD_HOP_S = -8.0, 20.0, 0.005
OWN_STEP_S, OWN_ON_DB, OWN_GONE_DB = 0.01, 30.0, 20.0    # the song sounds within 30 dB of its loud level; gone: 20 dB down
OWN_HELD, OWN_REF, OWN_FALL = 4, 20, 3                  # in steps: gone for, the level compared with, how fast it went
STOP_BARS, PHASE_FIT, PHASE_HITS = 2.0, 0.8, 8
STRONG, MATCH_MS, OWN_DIP_DB = 0.5, 60.0, 20.0     # a strong kick; how far one is looked for; a song's own dip
LIKE = 0.5              # a drum part is found in the mix when it is there at least at this gain
BLOCK_S = 0.05


def _db(power) -> np.ndarray:
    return 10.0 * np.log10(np.maximum(power, 1e-12))


def _mono(x: np.ndarray) -> np.ndarray:
    return x.mean(axis=1) if x.ndim == 2 else x


def _floored(x: np.ndarray) -> np.ndarray:
    """``x`` over a noise floor at -240 dB. In digital silence a filter's tail falls to denormal numbers, which are about
    40 times slower to work with, and a deck is silent for most of a mix."""
    return x + (1e-12 * np.random.default_rng(0).standard_normal(len(x))).astype(x.dtype)


def _blocks(x: np.ndarray, size: int) -> np.ndarray:
    """Mean power of ``x`` in blocks of ``size`` frames."""
    n = len(x) // size
    return np.mean(np.square(x[:n * size].reshape(n, size), dtype=np.float64), axis=1) if n else np.zeros(0)


def _longest(flags: np.ndarray) -> tuple[int, int]:
    """``(length, start)`` of the longest run of True."""
    best = (0, 0)
    start = None
    for i, on in enumerate([*flags, False]):
        if on and start is None:
            start = i
        elif not on and start is not None:
            best, start = max(best, (i - start, start), key=lambda r: r[0]), None
    return best


class _Mix:
    """The finished audio, the plan's places and the decks' parts."""

    def __init__(self, mix: np.ndarray, rate: int, plan: dict, channels: dict | None):
        self.x, self.mono, self.rate = mix, _floored(_mono(mix).astype(np.float64)), rate
        lines = [int(v) for v in plan["bars"]]
        if len(lines) < 2 or any(b <= a for a, b in zip(lines, lines[1:])):
            raise ValueError("the plan needs at least two bar lines, rising")
        if lines[-1] < len(mix) - (lines[-1] - lines[-2]) // 2 and np.abs(mix[lines[-1]:]).max() > TAIL_FLOOR:
            lines.append(len(mix))
        self.lines = np.array(lines)
        self.bar_s = float(np.median(np.diff(self.lines))) / rate
        self.decks = [{**d, "channel": str(d.get("channel", i + 1))} for i, d in enumerate(plan.get("decks", []))]
        self.joins = list(plan.get("joins", []))
        self.stops = [(float(a), float(b)) for a, b in plan.get("stops", []) if 0 < float(b) - float(a) <= STOP_BARS]
        self.chops = [(float(a), float(b)) for a, b in plan.get("chops", [])]
        self.cut_words = [(str(c), int(f)) for c, f in plan.get("cut_words", [])]
        self.meant = [(float(a), float(b)) for a, b in plan.get("meant", [])]
        self.own_voice = {str(k): np.asarray(v, np.float32) for k, v in (plan.get("own_voice") or {}).items()}
        if any(len(v) != len(mix) for v in self.own_voice.values()):
            raise ValueError("own_voice is not as long as the mix")
        self.partial = bool(plan.get("partial_channels"))
        own = plan.get("own")
        if own is not None and len(own) != len(mix):
            raise ValueError("own is not as long as the mix")
        self.own = None if own is None else _floored(np.asarray(own, np.float32))
        self.done: dict = {}
        self.parts: dict[str, dict[str, np.ndarray]] = {}
        for key, audio in (channels or {}).items():
            name, part = key.rsplit(".", 1)
            if len(audio) != len(mix):
                raise ValueError(f"channel {key} is not as long as the mix")
            self.parts.setdefault(name, {})[part] = _floored(_mono(audio).astype(np.float32))      # a long mix has many parts

    def once(self, key: tuple, make):
        """``make()``, worked out once: a channel is read by many overlaps."""
        if key not in self.done:
            self.done[key] = make()
        return self.done[key]

    def frame(self, bar: float) -> int:
        """Frame of a place, bars counted from 1."""
        return int(round(float(np.interp(bar - 1, np.arange(len(self.lines)), self.lines))))

    def kick_floor(self) -> float:
        """The least RMS a kick may have: ``KICK_UNDER_DB`` under the mix's loud level."""
        loud = self.once(("loud",), lambda: float(np.percentile(_db(_blocks(self.mono, int(BLOCK_S * self.rate))), 95)))
        return 10.0 ** ((loud - KICK_UNDER_DB) / 20.0)

    def bar_of(self, frame: int) -> int:
        return int(np.searchsorted(self.lines, frame, side="right"))

    def check(self, name: str, passed: bool, value, limit, why: str, frame: int | None = None) -> Check:
        at = None if frame is None else round(frame / self.rate, 2)
        return Check(name, bool(passed), None if value is None else round(float(value), 2), limit, why, at,
                     None if frame is None else self.bar_of(frame))

    def unjudged(self, name: str, limit, why: str) -> Check:
        return Check(name, False, None, limit, f"Not judged: {why}.", None, None, False)

    def overlaps(self) -> list[tuple[dict, dict, float, float]]:
        """``(deck, deck, from_bar, to_bar)`` wherever two decks are meant to sound together."""
        out = []
        for a, b in combinations(self.decks, 2):
            lo, hi = max(a["from_bar"], b["from_bar"]), min(a["to_bar"], b["to_bar"])
            if hi > lo:
                out.append((a, b, lo, hi))
        return out

    def part(self, deck: dict, part: str) -> np.ndarray | None:
        return self.parts.get(deck["channel"], {}).get(part)


def _kicks(x: np.ndarray, rate: int, start: int = 0, end: int | None = None, *, strong: float = 0.0,
           floor: float = 0.0) -> np.ndarray:
    """Kick onsets (frames of ``x``) from ``start`` to ``end``, with half a second more on each side for the filters.
    ``strong``: keep those at least this share of the detector's loud rises. ``floor``: and at least this loud (RMS of
    the 50 ms after), for the detector scales itself to whatever it is given, silence included."""
    pad = rate // 2
    lo, hi = max(start - pad, 0), len(x) if end is None else min(end + pad, len(x))
    found, strength = beat_layer._Drums(_floored(x[lo:hi].astype(np.float32)), rate).onsets("kick")
    found = found[strength >= strong] + lo
    if floor > 0:
        after = int(0.05 * rate)
        found = np.array([k for k in found if np.sqrt(np.mean(np.square(x[k:k + after], dtype=np.float64))) >= floor], int)
    return found[(found >= start) & (found < (len(x) if end is None else end))]


def _lag_ms(m: _Mix, part: np.ndarray, a: int, b: int) -> float | None:
    """How far the finished mix is from holding ``part`` where it is, between ``a`` and ``b``: the lag of their best match
    within ``MATCH_MS``. None when the part is not found at about its own level at any lag."""
    reach = int(MATCH_MS / 1000 * m.rate)
    b = min(b, len(m.mono) - reach)
    x, y = part[a:b].astype(np.float64), m.mono[max(a - reach, 0):b + reach]
    if len(x) < m.rate or a < reach or np.sum(x * x) <= 1e-9:
        return None
    match = correlate(y, x, mode="valid", method="fft")
    best = int(np.argmax(match))
    if match[best] < LIKE * np.sum(x * x):                      # the gain at which the mix holds the part, under LIKE
        return None
    return (best - reach) / m.rate * 1000


def check_grid(m: _Mix) -> Check:
    """Where the plan says where each song's own strong kicks belong (``hits``), they are looked for in the drum parts (the
    full mix answers a detector with other onsets), and the mix is then matched against those parts, so that what is judged
    is the finished audio. A swung song sits off straight sixteenths by design and is not judged against them. Without
    ``hits``, strong hits against sixteenths."""
    worst, where = None, None
    expected = [np.asarray(d["hits"], int) for d in m.decks if d.get("hits")]
    drums = [p["drums"] for p in m.parts.values() if "drums" in p]
    if expected and drums:
        summed = np.sum(drums, axis=0)
        heard = m.once(("drumkicks",), lambda: _kicks(summed, m.rate))
        for group in expected:
            if not len(heard):
                continue
            off = np.array([np.min(np.abs(heard - k)) for k in group]) / m.rate * 1000
            group, off = group[off <= MATCH_MS], off[off <= MATCH_MS]
            for bar in range(1, len(m.lines), max(GRID_BARS // 2, 1)):
                a, b = m.frame(bar), m.frame(bar + GRID_BARS)
                inside = (group >= a) & (group < b)
                if inside.sum() < GRID_HITS:
                    continue
                lag = _lag_ms(m, summed, a, b)
                value = max(float(np.median(off[inside])), abs(lag or 0.0))
                if worst is None or value > worst:
                    worst, where = value, a
    elif not any("hits" in d for d in m.decks):
        hits = _kicks(np.sum(drums, axis=0) if drums and not m.partial else m.mono, m.rate, strong=STRONG)
        grid = np.concatenate([np.linspace(a, b, 17)[:-1] for a, b in zip(m.lines, m.lines[1:])] + [m.lines[-1:]])
        hits = hits[(hits >= m.lines[0]) & (hits < m.lines[-1])]
        if len(hits):
            near = np.clip(np.searchsorted(grid, hits), 1, len(grid) - 1)
            off = np.minimum(np.abs(hits - grid[near - 1]), np.abs(hits - grid[near])) / m.rate * 1000
            for bar in range(1, len(m.lines), max(GRID_BARS // 2, 1)):
                inside = (hits >= m.frame(bar)) & (hits < m.frame(bar + GRID_BARS))
                if inside.sum() >= GRID_HITS and (worst is None or np.median(off[inside]) > worst):
                    worst, where = float(np.median(off[inside])), m.frame(bar)
    if worst is None:
        return m.unjudged("grid", GRID_MS, "no stretch has enough of a song's own drum hits")
    what = "their own places" if expected else "the grid"
    return m.check("grid", worst <= GRID_MS, worst, GRID_MS,
                   f"Drum hits sit {worst:.0f} ms off {what} (worst {GRID_BARS} bars).", where)


def check_bar_phase(m: _Mix) -> Check:
    worst, where, judged = 0, None, 0
    for deck in m.decks:
        drums = m.part(deck, "drums")
        own = np.asarray(deck.get("pattern") or np.zeros(16), float)
        if drums is None or own.sum() <= 0:
            continue
        lo, hi = m.frame(deck["from_bar"]), m.frame(min(deck["to_bar"], deck["from_bar"] + GRID_BARS))
        hits = _kicks(drums, m.rate, max(lo - m.rate // 50, 0), hi - m.rate // 50, floor=m.kick_floor())
        if len(hits) < PHASE_HITS:
            continue
        place = np.interp(hits, m.lines, np.arange(len(m.lines)))
        found = np.bincount(np.round(place * 16).astype(int) % 16, minlength=16).astype(float)
        fit = np.array([float(np.dot(np.roll(own, k), found)) for k in range(16)])
        judged += 1
        if fit[0] < PHASE_FIT * fit.max():
            shift = int(np.argmax(fit))
            shift = shift if shift <= 8 else shift - 16
            if abs(shift) > abs(worst):
                worst, where = shift, lo
    if not judged:
        return m.unjudged("bar_phase", 0.0, "no deck has its song's drum pattern and drums to compare")
    return m.check("bar_phase", worst == 0, worst, 0.0,
                   f"A song's drums sit {worst:+d} sixteenths from their place in the bar." if worst else
                   "Every deck's drums sit where its own song has them in the bar.", where)


def _stopped(m: _Mix, a: int, b: int) -> bool:
    """Do the frames [a, b) touch a declared stop, a gate or a roll?"""
    return any(a < m.frame(hi) and b > m.frame(lo) for lo, hi in m.stops + m.chops)


def _needs(m: _Mix, name: str, limit, part: str):
    """The overlaps with that part of both decks, or the Check that answers when there is nothing to measure."""
    over = m.overlaps()
    if not over:
        return m.check(name, True, 0.0, limit, "No two decks sound together.")
    if any(m.part(d, part) is None for a, b, *_ in over for d in (a, b)):
        return m.unjudged(name, limit, f"the {part} of both decks is needed and was not given")
    return over


def check_flam(m: _Mix) -> Check:
    over = _needs(m, "flam", FLAM_COUNT, "drums")
    if isinstance(over, Check):
        return over
    worst, where = 0, None
    for a, b, lo, hi in over:
        span = (m.frame(lo), m.frame(hi))
        one, two = (m.once(("kicks", d["channel"], span), lambda d=d: _kicks(m.part(d, "drums"), m.rate, *span, floor=m.kick_floor()))
                    for d in (a, b))
        if not len(one) or not len(two):
            continue
        apart = np.array([np.min(np.abs(two - k)) for k in one]) / m.rate * 1000
        bad = one[(apart > FLAM_MS) & (apart <= FLAM_FAR_MS)]
        for k in bad:
            count = int(np.sum((bad >= k) & (bad < k + FLAM_BARS * m.bar_s * m.rate)))
            if count > worst:
                worst, where = count, int(k)
    return m.check("flam", worst < FLAM_COUNT, worst, FLAM_COUNT,
                   f"{worst} pairs of kicks land {FLAM_MS:g} to {FLAM_FAR_MS:g} ms apart within {FLAM_BARS} bars.", where)


def _levels(m: _Mix, x: np.ndarray, band=None) -> np.ndarray:
    """Level in dB of every ``BLOCK_S`` of ``x``, within ``band`` when given."""
    if band is not None:
        x = sosfiltfilt(butter(4, band, "bandpass", fs=m.rate, output="sos"), _floored(x))
    return _db(_blocks(x, int(BLOCK_S * m.rate))).astype(np.float32)


def _sounding(m: _Mix, over: list, part: str, under_db: float, band=None):
    """For every overlap: ``(first block, deck one sounds, deck two sounds)`` of that part, block by block."""
    size = int(BLOCK_S * m.rate)
    loud = float(np.percentile(m.once(("mix", part), lambda: _levels(m, m.mono, band)), 95))
    for a, b, lo, hi in over:
        first, last = m.frame(lo) // size, m.frame(hi) // size
        on = [m.once((part, d["channel"]), lambda d=d: _levels(m, m.part(d, part), band))[first:last] > loud - under_db
              for d in (a, b)]
        yield first, on[0], on[1]


def _bridged(on: np.ndarray, gap: int) -> np.ndarray:
    """``on`` with every rest of up to ``gap`` blocks between two notes filled: one line, not a row of notes."""
    out, at = on.copy(), np.flatnonzero(on)
    for a, b in zip(at, at[1:]):
        if 1 < b - a <= gap + 1:
            out[a:b] = True
    return out


def check_two_basses(m: _Mix) -> Check:
    """The time in any ``BASS_WINDOW_BARS`` in which both decks' bass lines run. A hand-over at a bar line has none; two
    lines that take turns note by note, or overlap in pieces, count for as long as both go on."""
    limit = round(BASS_BARS * m.bar_s, 2)
    over = _needs(m, "two_basses", limit, "bass")
    if isinstance(over, Check):
        return over
    size = int(BLOCK_S * m.rate)
    gap, window = int(m.bar_s / 4 / BLOCK_S), max(int(BASS_WINDOW_BARS * m.bar_s / BLOCK_S), 1)
    worst, where = 0.0, None
    for first, one, two in _sounding(m, over, "bass", BASS_UNDER_DB, BASS_HZ):
        both = _bridged(one, gap) & _bridged(two, gap)
        if not both.any():
            continue
        total = np.concatenate(([0], np.cumsum(both)))
        inside = total[np.minimum(np.arange(len(both)) + window, len(both))] - total[:-1]
        k = int(np.argmax(inside))
        if inside[k] * BLOCK_S > worst:
            worst, where = float(inside[k] * BLOCK_S), (first + k + int(np.argmax(both[k:]))) * size
    return m.check("two_basses", worst <= limit, worst, limit,
                   f"Two basses play together for {worst:.1f} s within {BASS_WINDOW_BARS} bars.", where)


def check_two_voices(m: _Mix) -> Check:
    over = _needs(m, "two_voices", VOICE_S, "vocals")
    if isinstance(over, Check):
        return over
    worst, where = 0.0, None
    for first, one, two in _sounding(m, over, "vocals", VOICE_UNDER_DB):
        length, start = _longest(one & two)
        if length * BLOCK_S > worst:
            worst, where = length * BLOCK_S, (first + start) * int(BLOCK_S * m.rate)
    seconds = worst
    return m.check("two_voices", seconds <= VOICE_S, seconds, VOICE_S, f"Two voices sing together for {seconds:.1f} s.", where)


def _chroma(x: np.ndarray, rate: int) -> np.ndarray | None:
    """Twelve pitch classes of one bar, summing to 1; None for silence."""
    if len(x) < 4096 or np.sqrt(np.mean(x * x)) < 1e-4:
        return None
    f, _, z = stft(x, rate, nperseg=4096, noverlap=2048)
    power = np.sum(np.abs(z) ** 2, axis=1)
    keep = (f >= CHORD_HZ[0]) & (f <= CHORD_HZ[1])
    power = np.where(power > np.percentile(power[keep], 90), power, 0.0)      # the notes, not the floor between them
    classes = np.zeros(12)
    np.add.at(classes, np.mod(np.round(12 * np.log2(f[keep] / 440.0)).astype(int), 12), power[keep])
    return classes / classes.sum() if classes.sum() > 0 else None


def check_key_clash(m: _Mix) -> Check:
    over = _needs(m, "key_clash", CLASH_BARS, "other")
    if isinstance(over, Check):
        return over
    bad, where = 0, None
    for a, b, lo, hi in over:
        for bar in range(int(lo), int(hi)):
            cut = slice(m.frame(bar), m.frame(bar + 1))
            one, two = _chroma(m.part(a, "other")[cut], m.rate), _chroma(m.part(b, "other")[cut], m.rate)
            if one is None or two is None:
                continue
            near = float(np.sum(one * (np.roll(two, 1) + np.roll(two, -1))))
            same = float(np.sum(one * two))
            if near + same > 0 and near / (near + same) > SEMITONE_SHARE:
                bad, where = bad + 1, cut.start if where is None else where
    return m.check("key_clash", bad < CLASH_BARS, bad, CLASH_BARS, f"The melodies rub a semitone apart in {bad} bars.", where)


def _bar_levels(m: _Mix, x: np.ndarray | None = None) -> np.ndarray:
    x = m.mono if x is None else x
    heavy = loudness.k_weight(x.astype(np.float32), m.rate)
    heavy = _mono(heavy[0] if isinstance(heavy, tuple) else heavy)
    return np.array([_db(np.mean(np.square(heavy[a:b]))) for a, b in zip(m.lines, m.lines[1:]) if b <= len(heavy)])


def check_level_jump(m: _Mix) -> Check:
    """With ``own`` (what the playing songs do by themselves), only the part of a jump the songs do not make is counted:
    a song's own break is not the mix's."""
    levels = m.once(("bars",), lambda: _bar_levels(m))
    if len(levels) < 2:
        return m.unjudged("level_jump", JUMP_DB, "fewer than two whole bars")
    steps = np.abs(np.diff(levels))
    if m.own is not None:
        theirs = np.diff(_bar_levels(m, m.own))
        steps = np.minimum(steps, np.abs(np.diff(levels) - theirs))
    for i in range(len(steps)):
        if _stopped(m, int(m.lines[i]), int(m.lines[i + 2])):
            steps[i] = 0.0
    k = int(np.argmax(steps))
    return m.check("level_jump", steps[k] <= JUMP_DB, steps[k], JUMP_DB,
                   f"The level jumps {steps[k]:.1f} dB from bar {k + 1} to bar {k + 2}"
                   + (" more than the songs do themselves." if m.own is not None else "."), int(m.lines[k + 1]))


def check_song_level(m: _Mix) -> Check:
    """Each song's level over all the bars it plays alone (its loudness, not the bars beside the join)."""
    if not m.joins:
        return m.check("song_level", True, 0.0, SONG_DB, "The plan has no join.")
    levels = m.once(("bars",), lambda: _bar_levels(m))
    decks = sorted(m.decks, key=lambda d: d["from_bar"])

    def level(deck: dict) -> float | None:
        bars = [k for k in range(len(levels)) if deck["from_bar"] <= k + 1 < deck["to_bar"]]
        alone = [k for k in bars if not any(o is not deck and o["from_bar"] <= k + 1 < o["to_bar"] for o in decks)]
        return float(np.median(levels[alone or bars])) if bars else None

    worst, where = None, None
    for one, two in zip(decks, decks[1:]):
        a, b = level(one), level(two)
        if a is not None and b is not None and (worst is None or abs(b - a) > worst):
            worst, where = abs(b - a), m.frame(two["from_bar"])
    if worst is None:
        return m.unjudged("song_level", SONG_DB, "no two decks with bars of their own")
    return m.check("song_level", worst <= SONG_DB, worst, SONG_DB,
                   f"One song is {worst:.1f} dB louder than the next.", where)


def check_hole(m: _Mix) -> Check:
    size = int(0.02 * m.rate)
    span = max(int(2 * m.bar_s / 0.02), 1)
    limit = HOLE_BEATS * m.bar_s / 4

    def dips(x: np.ndarray, under: float) -> np.ndarray:
        level = _db(_blocks(x[:m.lines[-1]], size))
        around = np.array([np.median(level[max(i - span, 0):i + span]) for i in range(0, len(level), 10)])
        return level < np.repeat(around, 10)[:len(level)] - under

    low = dips(m.mono, HOLE_DB)
    if m.own is not None:                                    # where the songs drop away themselves, so may the mix
        theirs = dips(m.own, OWN_DIP_DB)
        low[:len(theirs)] &= ~theirs[:len(low)]
    low[:m.lines[0] // size] = False
    for lo, hi in m.stops + m.chops:
        low[m.frame(lo) // size:m.frame(hi) // size + 1] = False
    length, start = _longest(low)
    seconds = length * 0.02
    return m.check("hole", seconds <= limit, seconds, round(limit, 2), f"The sound drops away for {seconds:.2f} s.",
                   start * size if length else None)


def check_click(m: _Mix) -> Check:
    cuts = [m.frame(d[k]) for d in m.decks for k in ("from_bar", "to_bar")]
    cuts += [m.frame(j[k]) for j in m.joins for k in ("from_bar", "to_bar")]
    if not cuts:
        return m.unjudged("click", file_check.CLICK_LIMIT, "the plan names no cut")
    x = m.x if m.x.ndim == 2 else m.x[:, None]
    reach, around = int(CUT_MS / 1000 * m.rate), m.rate          # a second on each side: the score needs its surroundings
    step = float(np.abs(x[:2]).max() / (np.abs(x).max() + 1e-9))
    if step > file_check.START_STEP:                                   # as ``file_check``: the file starts mid-wave
        return m.check("click", False, step, file_check.START_STEP, "The mix starts abruptly, mid-wave.", 0)
    worst, where = 0.0, None
    for cut in sorted(set(cuts)):
        lo = max(cut - around, 0)
        near = x[lo:cut + around]
        if len(near) < 2 * reach:
            continue
        scores = np.max([file_check.spike_scores(near[:, c].astype(np.float64), m.rate) for c in range(x.shape[1])], axis=0)
        scores[:max(m.rate // 100 - lo, 0)] = 0.0                      # the file's own start is judged above
        piece = scores[max(cut - reach - lo, 0):cut + reach - lo]
        if len(piece) and piece.max() > worst:
            worst, where = float(piece.max()), max(cut - reach, lo) + int(piece.argmax())
    return m.check("click", worst <= file_check.CLICK_LIMIT, worst, file_check.CLICK_LIMIT,
                   "A click at a cut." if worst > file_check.CLICK_LIMIT else "No click at a cut.", where)


def check_true_peak(m: _Mix) -> Check:
    peak, frame = file_check.true_peak_dbtp(m.x)
    return m.check("true_peak", peak <= PEAK_DBTP, peak, PEAK_DBTP, f"The true peak is {peak:.1f} dBTP.", frame)


def _drops(x: np.ndarray, rate: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """At every ``WORD_HOP_S``: ``(frame, level in the 30 ms before in dB, how far down the 150 ms after are)``."""
    before, gap, after, hop = (int(v * rate) for v in (WORD_BEFORE_S, WORD_GAP_S, WORD_AFTER_S, WORD_HOP_S))
    total = np.concatenate(([0.0], np.cumsum(np.square(x, dtype=np.float64))))
    at = np.arange(before, len(x) - gap - after, hop)
    was = _db((total[at] - total[at - before]) / before)
    then = _db(np.maximum(total[at + gap + after] - total[at + gap], 0.0) / after)
    return at, was, was - then


def _ends(x: np.ndarray, rate: int, at: np.ndarray, was: np.ndarray, drop: np.ndarray, least: float):
    """``(frame, how loud its last 10 ms are against the second before)`` of every place where ``x`` stops dead."""
    hit = np.flatnonzero((was > least) & (drop >= WORD_DROP_DB))
    if not len(hit):
        return []
    step, ten = int(0.002 * rate), int(0.01 * rate)
    out = []
    for group in np.split(hit, np.flatnonzero(np.diff(at[hit]) > int(BLOCK_S * rate)) + 1):
        start, top = int(at[group[0]]), float(was[group].max())
        edge = start
        for k in range(start - step, min(start + int(0.08 * rate), len(x) - step), step):     # the last sound of it
            if _db(np.mean(np.square(x[k:k + step], dtype=np.float64))) > top - WORD_DROP_DB:
                edge = k + step
        near = x[max(edge - rate, 0):edge]
        loud = float(np.percentile(_db(_blocks(near[len(near) % ten:], ten)), 95)) if len(near) >= ten else top
        last = x[max(edge - ten - step, 0):max(edge - step, 1)]
        out.append((edge, float(_db(np.mean(np.square(last, dtype=np.float64))) - loud)))
    return out


def _taken(x: np.ndarray, own: np.ndarray, rate: int, audible: float) -> list[tuple[int, float]]:
    """``(frame, dB missing)`` wherever the channel's voice falls away from the song's own within a few steps and stays
    away while the song goes on: the deck's gain is read from the fifth of a second before, so a level move is no cut and
    a fade is too slow to be one."""
    step = int(OWN_STEP_S * rate)
    heard, song = (_db(_blocks(v, step)) for v in (x, own))
    on = song > _loud_voice(own, rate) - OWN_ON_DB
    over = heard - song
    out, i = [], OWN_REF
    while i < min(len(over), len(on)):
        before = np.flatnonzero(on[i - OWN_REF:i]) + i - OWN_REF
        if on[i] and len(before) >= OWN_HELD:
            gain = float(np.median(over[before]))
            after = i + np.flatnonzero(on[i:i + 3 * OWN_HELD])[:OWN_HELD]
            there = before[over[before] > gain - 6.0]
            if (len(after) == OWN_HELD and np.all(over[after] < gain - OWN_GONE_DB) and len(there)
                    and i - there[-1] <= OWN_FALL and gain > -40.0 and np.median(heard[before]) > audible - 10.0):
                out.append((i * step, float(gain - np.median(over[after]))))
                while i < len(over) and (not on[i] or over[i] < gain - OWN_GONE_DB):
                    i += 1
        i += 1
    return out


def _loud_voice(x: np.ndarray, rate: int) -> float:
    """The level a voice reaches when it sings, in dB."""
    levels = _db(_blocks(x, int(BLOCK_S * rate)))
    heard = levels[levels > -80.0]
    return float(np.percentile(heard, 95)) if len(heard) else 0.0


def check_word_cut(m: _Mix) -> Check:
    """Every place where a deck's voice stops dead, whatever did it (an exit, a mute, a loop, a stop, a jump), and every
    ``cut_words`` place at which it is sounding."""
    if not m.decks:
        return m.check("word_cut", True, 0.0, WORD_DROP_DB, "The plan has no deck.")
    if any(m.part(d, "vocals") is None for d in m.decks):
        return m.unjudged("word_cut", WORD_DROP_DB, "the voice of every deck is needed and was not given")
    size = int(BLOCK_S * m.rate)
    audible = float(np.percentile(_db(_blocks(m.mono, size)), 95)) - VOICE_UNDER_DB
    spans = [(m.frame(lo) - size, m.frame(hi) + size) for lo, hi in m.chops + m.meant]
    worst, where, found = 0.0, None, 0
    for name in sorted({d["channel"] for d in m.decks}):
        x = m.parts[name]["vocals"]
        at, was, drop = _drops(x, m.rate)
        least = max(_loud_voice(x, m.rate) - WORD_UNDER_DB, audible)
        places, depths, own = [], [], m.own_voice.get(name)
        if own is None:
            found_here = [(e, level - WORD_END_DB) for e, level in _ends(x, m.rate, at, was, drop, least) if level >= WORD_END_DB]
        else:
            found_here = _taken(x, own, m.rate, audible)
        for edge, depth in found_here:
            if not any(lo <= edge < hi for lo, hi in spans):
                places.append(edge)
                depths.append(depth)
        places, depths = np.array(places, int), np.array(depths)
        for cut, f in m.cut_words:
            lead = int(WORD_BEFORE_S * m.rate)
            if cut == name and lead <= f < len(x) - lead:
                sound = max(_db(np.mean(np.square(x[f - lead:f]))), _db(np.mean(np.square(x[f:f + lead]))))
                if sound > least:
                    places, depths = np.append(places, f), np.append(depths, sound - _loud_voice(x, m.rate))
        if len(places):
            found += 1 + int(np.sum(np.diff(np.sort(places)) > size))
            k = int(np.argmax(depths))
            if where is None or depths[k] > worst:
                worst, where = float(depths[k]), int(places[k])
    lead = int(WORD_BEFORE_S * m.rate)
    for cut, f in m.cut_words:                  # a shot is in no channel: the score's reading of the song stands
        if cut == "shot" and lead <= f < len(m.mono) - lead:
            found += 1
            where = f if where is None else where
    return m.check("word_cut", found == 0, found, 0.0,
                   f"A voice is cut in {found} places." if found else "No voice is cut.", where)


CHECKS = (check_grid, check_bar_phase, check_flam, check_two_basses, check_two_voices, check_key_clash, check_level_jump, check_song_level,
          check_hole, check_click, check_true_peak, check_word_cut)


def check_mix(mix: np.ndarray, rate: int, plan: dict, channels: dict[str, np.ndarray] | None = None) -> list[Check]:
    """Every check on a finished mix. A check that fails to run is reported as not judged, never as a pass."""
    m = _Mix(np.asarray(mix, np.float32), rate, plan, channels)
    out = []
    for one in CHECKS:
        try:
            out.append(one(m))
        except Exception as exc:  # noqa: BLE001 - one broken measure must not hide the others
            out.append(m.unjudged(one.__name__.removeprefix("check_"), None, f"{type(exc).__name__}: {exc}"))
    return out
