"""File checks that the finished audio alone often cannot decide, read again with what the build knows (DJAI-655, 657).

``switch_timing`` and ``grid_switch`` ask one question: do the drums keep their place over the switch. Both look for them
in the full mix, and have no answer when a voice, a bass or a beat laid under one side hides them, or (``grid_switch``)
when the rhythm keeps off the beat lines. The build knows its drums apart from the rest: their step is read on those
(``laid_drums``), and what the finished file moved is added (``steps``).
``intro_phrase`` says nothing when the intro's bass fits the song after it at no shift, or at all of them. Here every intro
bar of the file is first found in the song by its waveform; then its place in the phrase is known and not guessed from
chords. It passes only by a reading that fails the same loop started in mid-phrase. Chords no bar of the song after the
entry plays are a fault for the DJ to judge; nothing is changed for it, another loop or bass is his choice.

What none can decide stays "not judged". Limits: timing steps up to ``file_check.SWITCH_REACH_MS`` only; whether a laid
beat fits the music over it is not asked here, only whether it goes on in time; the phrase line of an opening is
``groove_loop.phrase_phase``, a heuristic; tried on 11 real songs (the numbers beside the thresholds) and synthetic ones.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

import numpy as np
from scipy.signal import resample_poly

from . import file_check, grid_view, intro_source
from .groove_types import BEATS, STEMS, Check, Edit, Groove, Song

ASR = file_check.ASR
# A side moves with its source as one waveform, so its attacks match it far better than two different bars match each
# other: the same likeness the check itself asks for is a low bar here, and an added beat falls under it.
LIKE = file_check.SWITCH_CORR
# Two bars that share under half of their bass notes are on other chords; bars of one song that repeat share nearly all.
OTHER_CHORDS, REPEATS = 0.5, 0.8
SONG_BARS = file_check.PHRASE_SONG_BARS
DECIDED = ("switch_timing", "grid_switch", "intro_phrase")
GRID_BARS = grid_view.WIN_BARS      # of the song after the entry, as ``grid_view`` reads them
HEARD_MS = 12.0             # a step the checks must never let pass, whichever way a reading leans
PHRASE = 4
PLACE_RATE = 11025          # frames a second for finding a bar: its energy lies far below 5 kHz
# A found bar explains a tenth of the file's energy there (0.3 squared: a loud beat may lie over it) and beats every bar at
# another place of the phrase clearly. Finished MP3s of ten real songs, the laid beat taken out: 79 of 80 bars were found and each
# was the right one; two bars of a song that share only their style read 0.05 to 0.2.
HOLDS, CLEARLY = 0.3, 1.4
FOUND = 0.75                # of the intro's bars; one lost to a fill or a voice does not hide where the others are
OPENING_BARS = 16           # further back than this from the entry a section may have been a bar longer
CONTRAST = 0.1              # the song's own right and wrong places closer than this: its chords do not tell a bar
SURE = 0.5                  # nearer to "as the song itself" than to the middle


def _asr(x: np.ndarray, rate: int) -> np.ndarray:
    g = np.gcd(ASR, rate)
    return resample_poly(x, ASR // g, rate // g) if rate != ASR else x


def _lag(got: np.ndarray, want: np.ndarray, band: tuple[int, int]) -> float | None:
    """ms by which the attacks of ``got`` come later than those of ``want`` (the same stretch); None: not the same hits."""
    a, b = (file_check.band_rise(x, *band, file_check.FINE_HOP) for x in (got, want))
    size = min(len(a), len(b))
    reach = int(file_check.SWITCH_REACH_MS / 1000 * ASR / file_check.FINE_HOP) + 1
    if size < 8 * reach:
        return None
    a, b = a[:size] - a[:size].mean(), b[:size] - b[:size].mean()
    core = b[reach:size - reach]
    corr = np.array([a[reach + k:size - reach + k] @ core / (np.linalg.norm(a[reach + k:size - reach + k])
                     * np.linalg.norm(core) + 1e-12) for k in range(-reach, reach + 1)])
    k = int(corr.argmax())
    if corr[k] < LIKE or k in (0, 2 * reach):
        return None
    y0, y1, y2 = corr[k - 1:k + 2]
    curve = y0 - 2 * y1 + y2
    frac = 0.5 * (y0 - y2) / curve if curve < 0 else 0.0
    return float((k - reach + frac) * file_check.FINE_HOP / ASR * 1000.0)


def _moved(got: np.ndarray, source: np.ndarray, rate: int, span: slice, low_only: bool) -> float | None:
    """ms by which the file holds that stretch later than ``source`` has it. ``low_only``: only the low band may say so."""
    x, y = _asr(got[span], rate), _asr(source[span], rate)
    low, *rest = [_lag(x, y, band) for band in file_check.BANDS]
    if low is not None:
        return low
    rest = [v for v in rest if v is not None]
    whole = rest and max(rest) - min(rest) <= file_check.SWITCH_LIMIT_MS
    return float(np.median(rest)) if whole and not low_only else None


def laid_drums(song: Song, sounding: Song, laid: Groove, lead_beats: int = 0) -> np.ndarray:
    """The drums the build put on both sides of the switch, mono, alone: the intro's own with the beat laid under them, then
    the song's from the entry with the beat laid under the verse (``sounding``: that song)."""
    under = [x for name, x in laid.layers.items() if name == "drums" or name not in (*STEMS, "rest")]
    intro = np.array(sum(under), np.float32) if under else np.zeros_like(laid.audio)
    line = song.at(laid.entry_bar)
    own = min(int(round(lead_beats * song.bar / BEATS)), line, len(intro))
    if own:                                                     # finishing laid the song's own last beats over the loop
        intro[-own:] = song.stems["drums"][line - own:line]
    after = sounding.stems["drums"][line:line + int(round((GRID_BARS + 1) * song.bar))]
    return np.concatenate([intro, after]).mean(axis=1)


def steps(got: np.ndarray, own: intro_source.Taken, plan: np.ndarray, drums: np.ndarray, intro_bars: int) -> dict:
    """``{"switch_timing", "grid_switch"}``: ms the drums come later after the switch than before it, or None.

    Two parts add up. Where the build PUT the drums: read on ``drums`` (``laid_drums``), where no voice, chord or bass
    lies over them, by ``file_check.switch_step`` and ``grid_view``. And what the FILE did to that: each side of it
    against the plan, and the bars of the song against the song's own."""
    beat, rate = own.beat, own.rate
    count = min(file_check.SWITCH_BARS, intro_bars)
    switch = int(round(intro_bars * BEATS * beat))
    before, after = switch - int(round(count * BEATS * beat)), switch + int(round(count * BEATS * beat))
    track = own.track()
    after = min(after, len(got), len(track), len(plan))
    # each side against the plan, which holds the laid beat; its place in the plan is read on the drums themselves
    intro = _moved(got, plan, rate, slice(before, switch), True)
    song = _moved(got, plan, rate, slice(switch, after), True)
    if intro is None:
        intro = _moved(got, plan, rate, slice(before, switch), False)
    if song is None:
        song = _moved(got, plan, rate, slice(switch, after), False)
    none = {"switch_timing": None, "grid_switch": None}
    if intro is None or song is None or after - switch < BEATS * beat:
        return none
    put, _ = file_check.switch_step(_asr(drums, rate).astype(np.float64), own.bpm, intro_bars)
    both = song - intro
    if put is not None:                                         # the same hits on both sides: their step is exact
        return {"switch_timing": put + both, "grid_switch": put + both}
    view = grid_view.measure(drums, bpm=own.bpm, beat1_s=0.0, intro_bars=intro_bars, rate=rate)["switch_step_ms"]
    # Other hits after the switch than before it: their mean distance from the beat lines differs by itself. Such a
    # reading counts only where ``HEARD_MS`` more or less of it would be told: it fails, or it is near enough to none.
    if view is None or HEARD_MS - grid_view.SWITCH_LIMIT_MS < abs(view + both) <= grid_view.SWITCH_LIMIT_MS:
        return none
    return {**none, "grid_switch": view + both}


def _of_step(was: Check, step: float | None, limit: float, bar: int) -> Check:
    if was.judged or step is None:
        return was
    side = f"{abs(step):.0f} ms {'late' if step > 0 else 'early'}"
    return replace(was, judged=True, passed=bool(abs(step) <= limit), value=abs(step), limit=limit,
                   why=f"The drums keep their place over the switch (within {abs(step):.1f} ms, read on the drums the build "
                       "laid on both sides)." if abs(step) <= limit else
                   f"After the switch at bar {bar} the drums come {side}, read on the drums the build laid on both sides.")


# --------------------------------------------------------------------------- the phrase
def _bar(x: np.ndarray, at: int, size: int) -> np.ndarray:
    return x[max(at, 0):max(at, 0) + size]


def playing(got: np.ndarray, song: Song, intro_bars: int, beat: np.ndarray | None = None) -> list[int | None]:
    """The song bar (from 0) that sounds in each intro bar of the finished file, found by its waveform alone. Of the build
    only ``beat`` is used, the beat it laid under the intro (mono): it is taken out first, as it is borrowed from yet
    another bar. None where no bar stands out from the bars at the other places of the four-bar phrase (a beat of
    its own, a voice, one bar the song repeats all through)."""
    step = max(int(song.rate // PLACE_RATE), 1)

    def thin(x: np.ndarray) -> np.ndarray:
        return resample_poly(x, 1, step).astype(np.float32) if step > 1 else np.array(x, np.float32)

    bar, zero = song.bar / step, song.beat0 / step
    size = int(bar)
    refs = [thin(x.mean(axis=1)) for x in (song.mix, song.instrumental)]
    file = thin(got[:int(round((intro_bars + 1) * song.bar))])
    if beat is not None and len(beat) and np.any(beat):
        under = thin(beat)
        for i in range(intro_bars):
            x, y = _bar(file, int(round(i * bar)), size), _bar(under, int(round(i * bar)), size)
            m = min(len(x), len(y))
            x[:m] -= y[:m] * np.float32(float(x[:m] @ y[:m]) / (float(y[:m] @ y[:m]) + 1e-9))
    fits = np.zeros((2, intro_bars, song.bars))
    for r, ref in enumerate(refs):
        for b in range(song.bars):
            y = _bar(ref, int(round(zero + b * bar)), size)
            for i in range(intro_bars):
                x = _bar(file, int(round(i * bar)), size)
                m = min(len(x), len(y))
                fits[r, i, b] = float(x[:m] @ y[:m]) / (np.linalg.norm(x[:m]) * np.linalg.norm(y[:m]) + 1e-9)
    out: list[int | None] = []
    for i in range(intro_bars):
        fit = fits[int(fits[:, i].max(axis=1).argmax()), i]             # with its voice or without, the nearer
        best = int(fit.argmax())
        other = fit[[b for b in range(song.bars) if (b - best) % PHRASE]].max(initial=0.0)
        out.append(best if fit[best] >= HOLDS and fit[best] >= CLEARLY * other else None)
    return out


def notes(song: Song) -> np.ndarray:
    """The low notes of every half bar of the song's bass and melody parts, without its drums and its voice."""
    x = (song.stems["bass"] + song.stems["other"])[song.beat0:].mean(axis=1)
    return file_check.bar_chroma(_asr(x, song.rate), song.bpm, song.bars, first=0)[..., 12:]


def _likeness(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    x, y = file_check._unit(a), file_check._unit(b)
    return np.einsum("ihc,jhc->ij", x, y) / a.shape[1]


def _others(low: np.ndarray, bars: list[int], entry: int) -> np.ndarray:
    """The likeness of these song bars to each bar after ``entry``; a bar beside itself tells nothing."""
    out = _likeness(low[bars], low[entry:entry + SONG_BARS])
    for i, b in enumerate(bars):
        if 0 <= b - entry < out.shape[1]:
            out[i, b - entry] = -1.0
    return out


def in_step(low: np.ndarray, bars: list[int], entry: int) -> float | None:
    """How the chords of an intro made of these song bars sit in the four-bar cycle of the song after ``entry``: 1 and more,
    as surely in step as the song is with itself; -1 and less, as surely out of step; None: the song has no such cycle.

    Each bar is laid beside the bars of the song at its own place of the phrase and at the three others, and the best
    likeness is taken. The song's own bars, laid beside each other the same way, say how far apart right and wrong are."""
    after = low[entry:entry + SONG_BARS]
    n, place = len(after), np.arange(len(after))
    if n < 3 * PHRASE:
        return None
    among = _likeness(after, after)
    np.fill_diagonal(among, -1.0)                               # a bar beside itself tells nothing
    own = [float(np.median([among[i, (place - i) % PHRASE == k].max(initial=-1.0) for i in range(n)])) for k in range(PHRASE)]
    contrast = own[0] - max(own[1:])
    if contrast < CONTRAST:
        return None
    across = _others(low, bars, entry)
    fits = [float(np.median([across[i, place % PHRASE == (i + k) % PHRASE].max() for i in range(len(bars))]))
            for k in range(PHRASE)]
    return (fits[0] - max(fits[1:])) / contrast


def intro_phrase(was: Check, got: np.ndarray, song: Song, entry: int, phase: int | None, intro_bars: int,
                 beat: np.ndarray | None = None) -> Check:
    """``was`` when it was judged; else what the bars that really sound in the file say.

    1. Every bar is looked up in the song by its waveform (``playing``). One that sits at another place of the four-bar
       phrase than its place in the intro asks for is a loop started in mid-phrase: a fault.
    2. The song's own opening, running into the entry: in phrase when the entry is on the song's phrase line
       (``groove_loop.phrase_phase``, a weak heuristic on some songs), or when nothing is repeated and the entry is whole
       phrases from the song's first bar.
    3. A loop from elsewhere in the song: the count of bars proves nothing (a section may be a bar longer), so the chords
       have to be in step (``in_step``), and the same loop started one, two and three bars later has to read as out of step.
       A bass and melody unlike every bar after the entry are other chords, a fault for the DJ.
    Anything else stays not judged."""
    if was.judged:
        return was
    bars = playing(got, song, intro_bars, beat)
    heard = [i for i, b in enumerate(bars) if b is not None]
    if intro_bars % PHRASE or bars[0] is None or len(heard) < FOUND * intro_bars:
        return replace(was, why=f"{was.why} (Only {len(heard)} of {intro_bars} intro bars could be found in the song.)")
    off = [i for i in heard if (bars[i] - entry - (i - intro_bars)) % PHRASE]
    if off:
        i = off[0]
        late = (bars[i] - entry - (i - intro_bars)) % PHRASE
        return replace(was, judged=True, passed=False, value=float(late), limit=0.0,
                       why=f"The intro is out of phrase: its bar {i + 1} plays bar {bars[i] + 1} of the song, {late} bar(s) "
                           f"further into the four-bar phrase than its place before the switch ({len(off)} bar(s)).")
    if all(max(entry - OPENING_BARS, 0) <= bars[i] < entry for i in heard):
        whole = all(bars[i] == entry - intro_bars + i for i in heard)
        if phase is not None and (entry - phase) % PHRASE == 0:
            said = "the song's own bars before the entry, each at its place, and the entry is on the song's phrase line"
        elif whole and entry % PHRASE == 0:
            said = "the song's own bars straight into the entry, which is whole phrases from the song's first bar"
        else:
            return replace(was, why=f"{was.why} (The intro plays the song's own bars at their place before the entry, but "
                                    "nothing shows that the entry itself starts a phrase of the song.)")
        chords = None if None in bars[:-1] else in_step(notes(song), bars[:-1], entry)
        turn = chords is not None and chords <= -SURE            # told, not failed: nothing of it was joined by us
        return replace(was, judged=True, passed=True, value=0.0, limit=0.0,
                       why=("Warning: the chords read out of step at the switch, as the song itself has them there. " if turn
                            else "") + f"In phrase: the file plays {said}.")
    low, body = notes(song), intro_bars - 1                     # the last bar is finished on purpose
    if None in bars[:body]:
        held = bars[:body]
        for i, b in enumerate(held):                            # a repeat of the same loop fills a bar not found
            twin = next((held[j] for j in (i + PHRASE, i - PHRASE) if 0 <= j < body and held[j] is not None), None)
            held[i] = b if b is not None else twin
        if None in held:
            return was
        bars = held
    step = in_step(low, bars[:body], entry)
    if step is not None and step >= SURE:
        planted = [in_step(low, [b + k for b in bars[:body]], entry) if max(bars[:body]) + k < len(low) else None
                   for k in range(1, PHRASE)]
        if all(p is not None and p <= -SURE for p in planted):
            return replace(was, judged=True, passed=True, value=step, limit=SURE,
                           why="The intro's chords are in step with the song at the switch: read from the song's bass and "
                               "melody, and the same loop started 1, 2 or 3 bars later reads as out of step.")
        return was
    after = low[entry:entry + SONG_BARS]
    near = float(np.median(_others(low, bars[:body], entry).max(axis=1)))
    among = _likeness(after, after)
    np.fill_diagonal(among, -1.0)
    among = float(np.median(among.max(axis=1)))
    if among >= REPEATS and near < OTHER_CHORDS:
        return replace(was, judged=True, passed=False, value=None,
                       why=f"The intro plays other chords than the song it leads into: its usual bar shares {near:.0%} of its "
                           f"low notes with the nearest bar after the switch (the song's own bars share {among:.0%} with "
                           "each other). For the DJ to judge: another loop, or an intro without its bass.")
    return was


def decide(checks: list, audio: np.ndarray, edit: Edit, song: Song, groove: Groove, laid: Groove,
           sounding: Callable[[], Song] | None = None) -> list:
    """``checks`` of a finished file (``audio``: that file, as ``edit`` describes it) with ``DECIDED`` read again where they
    are open. ``sounding``: the song with the beat laid under its verse (only asked for when needed)."""
    open_ = {c.name for c in checks if not c.judged and c.name in DECIDED}
    if not open_ or edit.plan is None:
        return checks
    got = audio.mean(axis=1)[edit.beat0:]
    bars, done = edit.intro_bars, {}
    if open_ & {"switch_timing", "grid_switch"}:
        lead = (edit.report.get("added") or {}).get("lead_beats", 0)
        own = intro_source.taken(song, groove, lead, laid.audio)
        drums = laid_drums(song, sounding() if sounding else song, laid, lead)
        found = steps(got, own, edit.plan, drums, bars)
        for name, limit in (("switch_timing", file_check.SWITCH_LIMIT_MS), ("grid_switch", grid_view.SWITCH_LIMIT_MS)):
            done[name] = lambda c, name=name, limit=limit: _of_step(c, found[name], limit, bars + 1)
    if "intro_phrase" in open_:
        under = [x for name, x in laid.layers.items() if name in ("beat", "kick")]
        beat = sum(under).mean(axis=1) if under else None
        phase = (groove.report.get("entry") or {}).get("phrase_phase")
        done["intro_phrase"] = lambda c: intro_phrase(c, got, song, groove.entry_bar, phase, bars, beat)
    return [done[c.name](c) if c.name in done else c for c in checks]
