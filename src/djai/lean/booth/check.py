"""The independent check of a finished booth mix (DJAI-549, 556): what can be measured on the audio itself.

``check_mix(mix, rate, plan, channels)`` returns one ``groove_types.Check`` a fault. It takes nothing from the booth's code:
the plan says where bars, decks and joins are meant to be, and the audio says what happened.

``plan``: ``{"bars": [frame of every bar line, bar 1 first; an end line is optional], "bpm": [...],
"decks": [{"song", "from_bar", "to_bar", "channel"?, "pattern"?}], "joins": [{"from_bar", "to_bar"}], "stops"?: [[from_bar,
to_bar]], "partial_channels"?: true}``. ``pattern``: how strong the song's own kick is in each sixteenth of its bar (16
numbers). ``partial_channels``: the channels hold only the places the overlap checks need. Bars count from 1 and ``to_bar``
is NOT included. ``channels``: ``{"<channel>.<vocals|bass|drums|other>": audio as long as the mix}``; a deck's channel is its
``channel``, else its place in ``decks`` counted from 1.

The limits, written before any test (27 December 2026); all are first choices, none judged by a listener:

* ``grid``      drum hits against the nearest sixteenth of the bar lines: median offset of any 8 bars at most 15 ms.
* ``flam``      two decks' kicks 10 to 70 ms apart: fewer than 3 such pairs in any 4 bars.
* ``bar_phase``  each deck's kicks fall in the sixteenths of the MIX bar where the song's own drums have them in its bar
  (the best cyclic shift is none, or no shift fits within 80 % as well). This sees a whole-sixteenth slip that ``grid`` does not.
* ``stops``      a declared stop of at most 2 bars is excused from ``hole`` and ``level_jump``; a longer one is not.
* ``two_basses``  two decks' bass (30 to 150 Hz, within 15 dB of the mix's loud low end) together at most one bar on end.
* ``two_voices``  two decks' voices (within 18 dB of the mix's loud level) together at most 1.0 s on end.
* ``key_clash``   in an overlap, bars where the two melodies sit a semitone apart (that share over 0.7 of semitone plus
  unison): fewer than 2.
* ``level_jump``  neighbouring bars (K-weighted) at most 6 dB apart.
* ``song_level``  8 bars before a join against 8 bars after it: at most 3 dB apart.
* ``hole``      nowhere 25 dB under the two bars around for longer than half a beat.
* ``click``     no lone spike within 30 ms of a deck's start or end, a join or its end (``file_check``'s spike score).
* ``true_peak``   at most -1 dBTP.
* ``word_cut``    no deck's voice stops dead at its exit (sounding in the 150 ms before, 25 dB down right after).

A check without what it needs is ``judged`` False and ``passed`` False: never shown as a pass. Where no two decks sound
together, the overlap checks pass as such. ``at_s`` and ``bar`` give the worst place.

Limits of the method: ``grid`` alone passes a track shifted by a whole sixteenth, and ``bar_phase`` cannot see a shift that
leaves the pattern as it was (a kick on every beat moved by a beat); an undeclared breakdown is reported by ``level_jump``
and ``hole``; voices and basses are what the
separator put into those parts; the key measure is a rough chroma reading; a cut inside a word that keeps sounding
through an echo is not seen.
"""

from __future__ import annotations

from itertools import combinations

import numpy as np
from scipy.signal import butter, sosfiltfilt, stft

from .. import beat_layer, file_check, loudness
from ..groove_types import Check

GRID_MS, GRID_BARS, GRID_HITS = 15.0, 8, 8          # hits needed before a window is judged
FLAM_MS, FLAM_FAR_MS, FLAM_COUNT, FLAM_BARS = 10.0, 70.0, 3, 4
BASS_HZ, BASS_UNDER_DB, BASS_BARS = (30.0, 150.0), 15.0, 1.0
VOICE_UNDER_DB, VOICE_S = 18.0, 1.0
CHORD_HZ, SEMITONE_SHARE, CLASH_BARS = (100.0, 2000.0), 0.7, 2
JUMP_DB, SONG_DB, SONG_BARS = 6.0, 3.0, 8
HOLE_DB, HOLE_BEATS = 25.0, 0.5
CUT_MS, PEAK_DBTP = 30.0, -1.0
WORD_BEFORE_S, WORD_GAP_S, WORD_DROP_DB = 0.15, 0.02, 25.0
STOP_BARS, PHASE_FIT, PHASE_HITS = 2.0, 0.8, 8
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
        if lines[-1] < len(mix) - (lines[-1] - lines[-2]) // 2:
            lines.append(len(mix))
        self.lines = np.array(lines)
        self.bar_s = float(np.median(np.diff(self.lines))) / rate
        self.decks = [{**d, "channel": str(d.get("channel", i + 1))} for i, d in enumerate(plan.get("decks", []))]
        self.joins = list(plan.get("joins", []))
        self.stops = [(float(a), float(b)) for a, b in plan.get("stops", []) if 0 < float(b) - float(a) <= STOP_BARS]
        self.partial = bool(plan.get("partial_channels"))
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


def _floored(x: np.ndarray) -> np.ndarray:
    """``x`` with noise at -240 dB. A silent channel is exact zeros, on which a recursive filter decays into denormal
    numbers and runs tens of times slower."""
    return x + np.random.default_rng(0).standard_normal(len(x)).astype(x.dtype) * 1e-12


def _kicks(x: np.ndarray, rate: int, start: int = 0, end: int | None = None) -> np.ndarray:
    """Kick onsets (frames of ``x``) from ``start`` to ``end``, with half a second more on each side for the filters."""
    pad = rate // 2
    lo, hi = max(start - pad, 0), len(x) if end is None else min(end + pad, len(x))
    found = beat_layer._Drums(_floored(x[lo:hi].astype(np.float32)), rate).onsets("kick")[0] + lo
    return found[(found >= start) & (found < (len(x) if end is None else end))]


def check_grid(m: _Mix) -> Check:
    drums = [] if m.partial else [p["drums"] for p in m.parts.values() if "drums" in p]
    hits = _kicks(np.sum(drums, axis=0) if drums else m.mono, m.rate)
    grid = np.concatenate([np.linspace(a, b, 17)[:-1] for a, b in zip(m.lines, m.lines[1:])] + [m.lines[-1:]])
    hits = hits[(hits >= m.lines[0]) & (hits < m.lines[-1])]
    worst, where = None, None
    if len(hits):
        near = np.clip(np.searchsorted(grid, hits), 1, len(grid) - 1)
        off = np.minimum(np.abs(hits - grid[near - 1]), np.abs(hits - grid[near])) / m.rate * 1000
        for bar in range(1, len(m.lines), max(GRID_BARS // 2, 1)):
            inside = (hits >= m.frame(bar)) & (hits < m.frame(bar + GRID_BARS))
            if inside.sum() >= GRID_HITS and (worst is None or np.median(off[inside]) > worst):
                worst, where = float(np.median(off[inside])), m.frame(bar)
    if worst is None:
        return m.unjudged("grid", GRID_MS, "too few drum hits in any stretch")
    return m.check("grid", worst <= GRID_MS, worst, GRID_MS,
                   f"Drum hits sit {worst:.0f} ms off the grid (median of the worst {GRID_BARS} bars).", where)


def check_bar_phase(m: _Mix) -> Check:
    worst, where, judged = 0, None, 0
    for deck in m.decks:
        drums = m.part(deck, "drums")
        own = np.asarray(deck.get("pattern") or np.zeros(16), float)
        if drums is None or own.sum() <= 0:
            continue
        lo, hi = m.frame(deck["from_bar"]), m.frame(min(deck["to_bar"], deck["from_bar"] + GRID_BARS))
        hits = _kicks(drums, m.rate, max(lo - m.rate // 50, 0), hi - m.rate // 50)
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
    """Do the frames [a, b) touch a declared stop?"""
    return any(a < m.frame(hi) and b > m.frame(lo) for lo, hi in m.stops)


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
        one, two = (m.once(("kicks", d["channel"], span), lambda d=d: _kicks(m.part(d, "drums"), m.rate, *span))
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


def _together(m: _Mix, over: list, part: str, under_db: float, band=None) -> tuple[float, int | None]:
    """The longest stretch in seconds in which both decks of an overlap sound ``part``, and where it starts."""
    def levels(x):
        if band is not None:
            x = sosfiltfilt(butter(4, band, "bandpass", fs=m.rate, output="sos"), _floored(x))
        return _db(_blocks(x, size)).astype(np.float32)

    size = int(BLOCK_S * m.rate)
    loud = float(np.percentile(m.once(("mix", part), lambda: levels(m.mono)), 95))
    worst, where = 0.0, None
    for a, b, lo, hi in over:
        first, last = m.frame(lo) // size, m.frame(hi) // size
        on = [m.once((part, d["channel"]), lambda d=d: levels(m.part(d, part)))[first:last] > loud - under_db for d in (a, b)]
        length, start = _longest(on[0] & on[1])
        if length * BLOCK_S > worst:
            worst, where = length * BLOCK_S, (first + start) * size
    return worst, where


def check_two_basses(m: _Mix) -> Check:
    limit = round(BASS_BARS * m.bar_s, 2)
    over = _needs(m, "two_basses", limit, "bass")
    if isinstance(over, Check):
        return over
    seconds, where = _together(m, over, "bass", BASS_UNDER_DB, BASS_HZ)
    return m.check("two_basses", seconds <= limit, seconds, limit, f"Two basses play together for {seconds:.1f} s.", where)


def check_two_voices(m: _Mix) -> Check:
    over = _needs(m, "two_voices", VOICE_S, "vocals")
    if isinstance(over, Check):
        return over
    seconds, where = _together(m, over, "vocals", VOICE_UNDER_DB)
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


def _bar_levels(m: _Mix) -> np.ndarray:
    heavy = loudness.k_weight(m.mono.astype(np.float32), m.rate)
    heavy = _mono(heavy[0] if isinstance(heavy, tuple) else heavy)
    return np.array([_db(np.mean(np.square(heavy[a:b]))) for a, b in zip(m.lines, m.lines[1:]) if b <= len(heavy)])


def check_level_jump(m: _Mix) -> Check:
    levels = _bar_levels(m)
    if len(levels) < 2:
        return m.unjudged("level_jump", JUMP_DB, "fewer than two whole bars")
    steps = np.abs(np.diff(levels))
    for i in range(len(steps)):
        if _stopped(m, int(m.lines[i]), int(m.lines[i + 2])):
            steps[i] = 0.0
    k = int(np.argmax(steps))
    return m.check("level_jump", steps[k] <= JUMP_DB, steps[k], JUMP_DB,
                   f"The level jumps {steps[k]:.1f} dB from bar {k + 1} to bar {k + 2}.", int(m.lines[k + 1]))


def check_song_level(m: _Mix) -> Check:
    if not m.joins:
        return m.check("song_level", True, 0.0, SONG_DB, "The plan has no join.")
    levels = _bar_levels(m)
    worst, where = None, None
    for join in m.joins:
        a, b = int(join["from_bar"]) - 1, int(join["to_bar"]) - 1
        before, after = levels[max(a - SONG_BARS, 0):a], levels[b:b + SONG_BARS]
        if len(before) and len(after):
            gap = abs(float(np.median(after) - np.median(before)))
            if worst is None or gap > worst:
                worst, where = gap, m.frame(join["from_bar"])
    if worst is None:
        return m.unjudged("song_level", SONG_DB, "no join has bars on both sides")
    return m.check("song_level", worst <= SONG_DB, worst, SONG_DB,
                   f"One song is {worst:.1f} dB louder than the other around a join.", where)


def check_hole(m: _Mix) -> Check:
    size = int(0.02 * m.rate)
    level = _db(_blocks(m.mono[:m.lines[-1]], size))
    span = max(int(2 * m.bar_s / 0.02), 1)
    limit = HOLE_BEATS * m.bar_s / 4
    around = np.array([np.median(level[max(i - span, 0):i + span]) for i in range(0, len(level), 10)])
    low = level < np.repeat(around, 10)[:len(level)] - HOLE_DB
    low[:m.lines[0] // size] = False
    for lo, hi in m.stops:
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


def check_word_cut(m: _Mix) -> Check:
    exits = [d for d in m.decks if m.frame(d["to_bar"]) + int((WORD_GAP_S + WORD_BEFORE_S) * m.rate) <= len(m.mono)]
    if not exits:
        return m.check("word_cut", True, 0.0, WORD_DROP_DB, "No deck leaves before the mix ends.")
    if any(m.part(d, "vocals") is None for d in exits):
        return m.unjudged("word_cut", WORD_DROP_DB, "the voice of every leaving deck is needed and was not given")
    size = int(BLOCK_S * m.rate)
    loud = float(np.percentile(_db(_blocks(m.mono, size)), 95))
    worst, where = 0.0, None
    for d in exits:
        x, cut = m.part(d, "vocals"), m.frame(d["to_bar"])
        before = _db(np.mean(np.square(x[max(cut - int(WORD_BEFORE_S * m.rate), 0):cut])))
        start = cut + int(WORD_GAP_S * m.rate)
        after = _db(np.mean(np.square(x[start:start + int(WORD_BEFORE_S * m.rate)])))
        if before > loud - VOICE_UNDER_DB and float(before - after) > worst:
            worst, where = float(before - after), cut
    return m.check("word_cut", worst < WORD_DROP_DB, worst, WORD_DROP_DB,
                   "A voice stops dead at an exit." if worst >= WORD_DROP_DB else "No voice is cut at an exit.", where)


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
