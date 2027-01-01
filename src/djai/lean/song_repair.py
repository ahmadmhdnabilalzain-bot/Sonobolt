"""Repairs of a built song that the DJ can order after his check of the finished file (DJAI-660).

Seven kinds, each a plain function on the engine's own shapes, none of which decides anything:

* the count: ``move_count`` puts beat 1 any number of sixteenths earlier or later. Not a sample of the song changes; only where bars are counted from.
* the tempo counted: ``recount`` counts the same sound at half or at twice the tempo, so that eight bars last twice or half as long.
* the loop: ``longer_loops`` picks, among the passages the loop stage ranked, those repeated less often than the present one.
* the opening of the intro: ``four_later`` lets a bar four bars later, the same place in the phrase, stand in for a soft first bar.
* the join: ``ring_over`` lets a held note die away over the start of the repeat that cut it off; ``declick`` closes a lone spike.
* the level of single bars: ``even_bars``.
* the way out: ``ways_out`` lists the phrase lines on which no sung sound is under way.

``DOES`` is what he is offered; ``can`` says which of it leads somewhere on this song. ``groove_build`` builds what is asked (``replay``).

Limits: 4/4. ``ring_over`` goes on with the steady tones of the note's last 0.1 s, without its vibrato or noise. ``ways_out`` hears the voice stem only:
a lead instrument may still be in the middle of its line, and which part of the song has just ended is not known here. Nothing here is a listening verdict.
"""
from __future__ import annotations

from dataclasses import replace

import numpy as np

from . import file_check, groove_loop, tempo_grid
from .groove_types import BEATS, Groove, Song
from .tempo_grid import TempoGrid

SHIFT, MOST_SHIFT = "count_shift", 8       # ``count_shift_-1``: the count so many sixteenths later (minus: earlier)
COUNT = {"count_half_later": 0.5, "count_1_later": 1.0, "count_2_later": 2.0, "count_3_later": 3.0}
VOICE_OFF = "leave_voice_off"
TEMPO = {"count_at_half": 0.5, "count_at_double": 2.0}
TEMPO_FROM, TEMPO_TO = 50.0, 200.0      # BPM a recount may end at: chosen wide, he decides which count is right
HEADS_CLEAR = 1.15                      # new bars that begin on one kind of old bar line change this much more than on the other
LESS_BEAT, LESS_BEAT_DB = "less_beat_after", -6.0      # each such order takes this much off our beat after the entry
EXIT = {"leave_earlier": -1, "leave_later": 1}
DOES = {
    "count_half_later": "count the song from half a beat later: every bar line and the entry move, and the 8 bars of intro are made anew in front of the new entry; the song itself is not touched",
    "count_1_later": "count the song from one beat later: every bar line and the entry move, and the 8 bars of intro are made anew in front of the new entry; the song itself is not touched",
    "count_2_later": "count the song from two beats later: every bar line and the entry move, and the 8 bars of intro are made anew in front of the new entry; the song itself is not touched",
    "count_3_later": "count the song from three beats later (one beat earlier): every bar line and the entry move, and the 8 bars of intro are made anew in front of the new entry; the song itself is not touched",
    SHIFT: "count the song from any number of sixteenths later (minus: earlier), told in \"sixteenths\": 2 is half a beat, 4 a beat; every bar line and the entry move, and the 8 bars of intro are "
           "made anew in front of the new entry; the song itself is not touched",
    "count_at_half": "count the song at half the tempo: two of our bars become one, the 8 bars of intro last twice as many seconds and are made anew; the song's sound is not touched",
    "count_at_double": "count the song at twice the tempo: one of our bars becomes two, the 8 bars of intro last half as many seconds and are made anew; the song's sound is not touched",
    "longer_loop": "build the intro from a passage that is repeated less often (a longer loop)",
    "opening_four_later": "open the intro with the bars four later, the same place in the phrase, in place of its soft first bars",
    "ring_over": "let a held note that the loop's repeat cuts off die away over the repeat",
    "declick": "close a click in the intro",
    "even_bars": "bring the intro bars that are clearly louder or softer than the others to their level, bar by bar",
    "lay_bars": "lay the bars you name again from the untouched song, each run at one speed between its two bar lines (needs \"bars\"; at most 2 % of speed; not done where the "
                "kicks get no better, and the next sheet says so)",
    "new_phase": "lay everything from the bar you name again from the untouched song, on its own beat one: for a song that from one bar on is played a part of a beat beside our "
                 "count, to its end (needs \"bars\" with that one bar; the seam is looked for within two bars of it; what lies before it stays)",
    LESS_BEAT: "play our own added beat 6 dB softer from the entry on, where the song has no drums of its own; the intro and the song itself stay",
    "leave_earlier": "hand over at the phrase line before, where no sung sound is under way",
    "leave_later": "hand over at the next phrase line where no sung sound is under way",
    VOICE_OFF: "hand over at the same line with the voice taken off: it stops where the last sung sound before the line ends, and the song's instruments go on to the line"}
RING_BEATS, RING_DB = 1.5, -30.0       # a cut note rings on this long and falls by this much
EVEN_FROM_DB, EVEN_MOST_DB = 1.0, 6.0  # a bar this far from the usual one is turned, by this much at most
EVEN_RAMP_S = 0.03                     # before the bar line, so that a hit on the 1 has its new level
PATCH_S = 0.0015                       # either side of a click
VOICE_UNDER_DB = 25.0                  # under the usual level of the singing: silence, or the separator's spill
LINE_CLEAR_S = 0.06                    # a word that ends this shortly before a bar line, or later, runs over it
MIN_BODY_BARS, PHRASE_BARS = 16, 4     # as ``groove_deck``


LEAVE = (*EXIT, VOICE_OFF)              # orders about the way out: the finished file stays as it is


def shift_name(sixteenths: int) -> str:
    return f"{SHIFT}_{sixteenths}"


def count_beats(action: str) -> float | None:
    """Beats an order moves the count by, None for any other order."""
    if action in COUNT:
        return COUNT[action]
    head, _, told = action.rpartition("_")
    return int(told) / 4 if head == SHIFT and told.lstrip("-").isdigit() else None


def of_the_song(action: str) -> bool:
    """An order about the song itself or where it is left, not about its intro."""
    return count_beats(action) is not None or action in TEMPO or action in EXIT or action in (VOICE_OFF, LESS_BEAT)


# --------------------------------------------------------------------------- the count
def _change(song: Song, beat0: int, bpm: float, beats: float, factor: float = 1.0) -> dict:
    """The song's tempo changes told by a new count: ``beats`` later in every tempo, or ``factor`` times as fast. The bar cut short by one, if any, is the last one before."""
    told, line, since, own = [], 0, beat0 / song.rate, bpm
    for after in tempo_grid.changes(song.report):
        at = float(after["at_s"]) + beats * 60.0 / float(after["bpm"])
        line += max(int(np.ceil((at - since) / (240.0 / own) - 0.25)), 1)
        since, own = at, float(after["bpm"]) * factor
        told.append({"bar": line + 1, "bpm": own, "at_s": round(at, 6)})
    return {"tempo_after": tempo_grid.as_after(told)} if told else {}


def _counted(song: Song) -> Song:
    """``song`` with the number of full bars its own grid gives."""
    if not song.report.get("tempo_after"):
        return replace(song, bars=int((len(song.mix) - song.beat0) / song.bar))
    return replace(song, bars=song.grid.bars_until(len(song.mix) / song.rate))


def move_count(song: Song, beats: float) -> Song:
    """``song`` counted from ``beats`` later. ``report["moved_count"]`` adds up what was moved."""
    beat = song.bar / BEATS
    beat0 = int(round(song.beat0 + beats * beat))
    while beat0 - song.bar >= 0:                             # the first full bar the audio holds
        beat0 = int(round(beat0 - song.bar))
    if beat0 < 0:
        beat0 = int(round(beat0 + song.bar))
    after = _change(song, beat0, song.bpm, beats)
    moved = float(song.report.get("moved_count") or 0.0) + beats
    report = {**song.report, "moved_count": moved, **after}
    if one := report.get("beat_one"):                        # what was read stays read, told from the new bar line
        whole = float(beats).is_integer()
        report["beat_one"] = {**one, "shift_beats": int((one["shift_beats"] - beats) % BEATS) if whole else one["shift_beats"], "known": bool(one["known"] and whole),
                              "first_choices": {k: int((v - beats) % BEATS) for k, v in one.get("first_choices", {}).items()} if whole else {}}
    return _counted(replace(song, beat0=beat0, report=report))


def _heads(song: Song) -> tuple[int, float]:
    """Which of our bar lines, the even (0) or the odd (1), begin the longer bars, and how clearly: the sound changes more over them (chords, sections)."""
    mono, notes = song.instrumental.mean(axis=1).astype(np.float64), []
    for k in range(song.bars):
        x = mono[song.at(k):song.at(k + 1)]
        power = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2 if len(x) else np.zeros(1)
        hz = np.fft.rfftfreq(max(len(x), 1), 1 / song.rate)
        keep = (hz >= 55) & (hz <= 1760)
        place = np.round(12 * np.log2(hz[keep] / 55)).astype(int)
        notes.append(np.sqrt(np.bincount(place, power[keep], 61)[:61]))
    turns = np.array([float(np.linalg.norm(b - a) / (np.linalg.norm(a) + np.linalg.norm(b) + 1e-9)) for a, b in zip(notes, notes[1:])])
    even, odd = (float(turns[k::2].mean()) if len(turns[k::2]) else 0.0 for k in (1, 0))
    return int(odd > even), max(even, odd) / max(min(even, odd), 1e-9)


def recount(song: Song, factor: float) -> Song:
    """``song`` counted at ``factor`` (half or double) times its tempo. Not a sample changes. At half, one bar line in two stays: the kind over which the
    song changes more; where neither does clearly, the first stays and beat 1 is no longer called known."""
    if factor not in (0.5, 2.0):
        raise ValueError("a song is counted anew at half or at double")
    report = {**song.report, "recounted": {"from_bpm": song.bpm, "from_bars": song.bars}}
    if "native_bpm" in report:
        report["native_bpm"] = report["native_bpm"] * factor
    beat0, sure = song.beat0, True
    if factor == 0.5:
        side, lead = _heads(song)
        sure = lead >= HEADS_CLEAR
        beat0 = song.at(side if sure else 0)
        report["recounted"].update(began_on="odd" if sure and side else "even", lead=round(lead, 2), sure=sure)
    new = replace(song, bpm=song.bpm * factor, report=report)
    while beat0 - new.bar >= 0:
        beat0 = int(round(beat0 - new.bar))
    if one := report.get("beat_one"):
        moved = one["shift_beats"] * factor
        whole = float(moved).is_integer()
        report["beat_one"] = {**one, "shift_beats": int(moved) % BEATS, "known": bool(one["known"] and sure and whole),
                              "first_choices": {k: int(v * factor) % BEATS for k, v in one.get("first_choices", {}).items() if float(v * factor).is_integer()}}
    if laid := report.get("laid_bars"):                      # the runs are told by the new count
        def told(line: int) -> float:
            return (song.at(line) - beat0) / new.bar
        report["laid_bars"] = [{**x, "bars": [int(round(told(x["bars"][0] - 1) - 0.25)) + 1, max(1, int(np.ceil(told(x["bars"][1]) - 0.01)))]} for x in laid]
    report.update(_change(song, beat0, new.bpm, 0.0, factor))
    return _counted(replace(new, beat0=beat0))


# --------------------------------------------------------------------------- the loop
def runs(segments: list) -> list[int]:
    """Bars played without a join, in order, of an intro's ``[[bar, bars, source], ...]``."""
    out, end = [], None
    for bar, count, source in segments:
        if out and source != "lead" and bar == end:
            out[-1] += count
        else:
            out.append(count)
        end = bar + count
    return out


def longer_loops(ranked: list[dict], groove: Groove) -> list[dict]:
    """The ranked passages with fewer joins than ``groove``, in their order; none when it has no join."""
    now = len(runs(groove.report.get("segments") or []))
    return [c for c in ranked if c.get("segments") and len(runs(c["segments"])) < now]


SOFT_DB, SOFT_MOST = 2.0, 4             # the first bars this far under the usual bar of the intro are too soft to open it (as ``file_check``); no more than one phrase of them


def four_later(groove: Groove, bar: float) -> dict | None:
    """The passage of ``groove`` with its soft first bars replaced by those four bars later, the same place in the phrase; None when it does not open softly, when the bars
    four later are as soft, or when the intro has no bars of the song. Bars go in pairs: a chord that takes two is not halved."""
    held = [((groove.entry_bar - int(k) if source == "lead" else int(w)) + i, source) for w, k, source in groove.report.get("segments") or [] for i in range(int(k))]
    if len(held) != groove.n_bars or groove.n_bars < 8:
        return None
    edges = [int(round(k * bar)) for k in range(groove.n_bars + 1)]
    level = np.array([10 * np.log10(np.mean(np.square(groove.audio[a:b], dtype=np.float64)) + 1e-12) for a, b in zip(edges, edges[1:])])
    away = level - np.median(level[:-1])
    soft = next((k for k, x in enumerate(away) if x > -SOFT_DB), len(away))
    count = soft + soft % 2
    if not 0 < count <= SOFT_MOST or (away[4:4 + count] <= -SOFT_DB).any():
        return None
    new = [(w + 4, "mix" if source == "lead" else source) for w, source in held[:count]] + held[count:]
    segments: list[list] = []
    for w, source in new:
        if segments and segments[-1][2] == source and segments[-1][0] + segments[-1][1] == w:
            segments[-1][1] += 1
        else:
            segments.append([w, 1, source])
    kept = {k: groove.report[k] for k in ("tier",) if k in groove.report}
    return {**kept, "segments": segments, "window_bar": segments[0][0], "window_bars": segments[0][1], "source": groove.source}


# --------------------------------------------------------------------------- the joins
def joins(song: Song, groove: Groove) -> list[tuple[int, int, int]]:
    """``(intro frame, song frame the music stops at, song frame it goes on from)`` of every repeat or jump."""
    out, at, end = [], 0, None
    for bar, count, source in groove.report.get("segments") or []:
        start = song.at(groove.entry_bar) - int(round(count * song.bar)) if source == "lead" else song.at(bar)
        if end is not None and abs(end - start) > 1:
            out.append((int(round(at * song.bar)), end, start))
        at, end = at + count, start + int(round(count * song.bar))
    return out


def _going_on(before: np.ndarray, partials: list[int], frames: int) -> np.ndarray:
    """The tones ``partials`` (bins of ``before``'s spectrum) of one channel, going on from its end."""
    size = len(before)
    spectrum = np.fft.rfft(before * np.hanning(size)) * 4.0 / size
    t = np.arange(frames)
    out = np.zeros(frames)
    for k in partials:
        a, b, c = np.log(np.abs(spectrum[k - 1:k + 2]) + 1e-12)
        bend = a - 2 * b + c
        shift = float(np.clip(0.5 * (a - c) / bend, -0.5, 0.5)) if bend < 0 else 0.0
        turn = 2 * np.pi * (k + shift) / size
        phase = np.angle(spectrum[k]) - np.pi * shift * (size - 1) / size      # of the window's first sample, freed of its own delay
        level = np.exp(b - 0.25 * (a - c) * shift)
        out += level * np.cos(turn * (size + t) + phase)
    return out


def ring_over(song: Song, groove: Groove) -> Groove | None:
    """``groove`` with every cut note of its melody ringing out over the join; None when nothing is cut or the intro has no melody."""
    if "other" not in groove.layers or not np.any(groove.layers["other"]):
        return None
    other, mono = song.stems["other"], song.stems["other"].mean(axis=1)
    beat, size = song.bar / BEATS, groove_loop.CROP_WINDOW
    frames = int(RING_BEATS * beat)
    fall = 10 ** (RING_DB / 20 * np.arange(frames) / frames) * np.clip((frames - np.arange(frames)) / (0.2 * beat), 0, 1)
    added, bars = np.zeros_like(groove.audio), []
    gap = int(0.005 * song.rate)
    for at, end, start in joins(song, groove):
        there = groove_loop._spectrum(mono, start + gap)
        cut = [k for k, level in groove_loop._held(mono, end, song.rate) if there[k - 1:k + 2].max() < groove_loop.CROP_GONE * level]
        if not cut or end < size:
            continue
        tail = np.stack([_going_on(other[end - size:end, c].astype(np.float64), cut, frames) for c in range(2)], axis=1)
        tail *= (fall * np.clip(np.arange(frames) / gap, 0, 1))[:, None]
        n = min(frames, len(added) - at)
        added[at:at + n] += tail[:n].astype(np.float32)
        bars.append(int(round(at / song.bar)) + 1)
    if not bars:
        return None
    gain = np.float32(groove.report.get("stem_gain", 1.0)) if groove.source != "mix" else np.float32(1.0)
    return replace(groove, audio=groove.audio + gain * added, layers={**groove.layers, "other": groove.layers["other"] + gain * added},
                   report={**groove.report, "ring_over": bars})


def declick(groove: Groove, rate: int) -> Groove | None:
    """``groove`` with its lone spikes closed by a straight line; None when it has none."""
    audio, reach, places = groove.audio.copy(), int(PATCH_S * rate), []
    for _ in range(file_check.SOURCE_TRIES):
        scores = np.max([file_check.spike_scores(audio[:, c].astype(np.float64), rate) for c in range(2)], axis=0)
        scores[:rate // 100] = 0.0
        k = int(np.argmax(scores))
        if scores[k] <= file_check.CLICK_LIMIT:
            break
        a, b = max(k - reach, 0), min(k + reach, len(audio) - 1)
        audio[a:b + 1] = np.linspace(audio[a], audio[b], b - a + 1)
        places.append(round(k / rate, 3))
    if not places:
        return None
    rest = groove.layers.get("other", np.zeros_like(audio)) + (audio - groove.audio)
    return replace(groove, audio=audio, layers={**groove.layers, "other": rest}, report={**groove.report, "declicked_s": places})


def even_bars(groove: Groove, rate: int, bar: float) -> Groove | None:
    """``groove`` with every bar that stands out by ``EVEN_FROM_DB`` or more turned to the level of the usual bar; None when none does. The last bar is left as it is: its
    lead into the song is made on purpose."""
    edges = [int(round(k * bar)) for k in range(groove.n_bars + 1)]
    power = [float(np.mean(np.square(groove.audio[a:b], dtype=np.float64))) for a, b in zip(edges, edges[1:])]
    level = 10 * np.log10(np.array(power) + 1e-12)
    away = level - np.median(level[:-1])
    turn = np.where((np.abs(away) >= EVEN_FROM_DB) & (level > -60), np.clip(-away, -EVEN_MOST_DB, EVEN_MOST_DB), 0.0)
    turn[-1] = 0.0
    if not turn.any():
        return None
    ramp = int(EVEN_RAMP_S * rate)
    points, values = [0], [turn[0]]
    for k in range(1, groove.n_bars):
        points += [edges[k] - ramp, edges[k]]
        values += [turn[k - 1], turn[k]]
    gain = (10 ** (np.interp(np.arange(len(groove.audio)), points, values) / 20)).astype(np.float32)[:, None]
    return replace(groove, audio=groove.audio * gain, layers={k: v * gain for k, v in groove.layers.items()},
                   report={**groove.report, "evened_db": [round(float(x), 1) for x in turn]})


# --------------------------------------------------------------------------- the way out
def sung(vocals: np.ndarray, rate: int) -> np.ndarray:
    """Per 10 ms: is there singing? By the level of the voice stem against its own usual level."""
    mono = (vocals.mean(axis=1) if vocals.ndim == 2 else vocals).astype(np.float64)
    hop = rate // 100
    level = 10 * np.log10(np.mean(np.square(mono[:len(mono) // hop * hop].reshape(-1, hop)), axis=1) + 1e-12)
    heard = level[level > -60]
    return level > np.percentile(heard, 75) - VOICE_UNDER_DB if len(heard) else np.zeros(len(level), bool)


def voice_at(voice: np.ndarray, line_s: float) -> tuple[bool, float | None]:
    """``(does a sung sound run over the line, seconds from the end of the last one before it)``. A word that starts on the line does not run over it."""
    at = int(round(line_s * 100))
    clear = int(LINE_CLEAR_S * 100)
    before = np.flatnonzero(voice[:max(at - 1, 0)])
    if not len(before):
        return False, None
    ago = (at - int(before[-1]) - 1) / 100
    return bool(voice[max(at - clear, 0):at].any()), ago


def ways_out(vocals: np.ndarray, rate: int, grid: TempoGrid, first_bar: int, bars: int) -> list[int]:
    """The bars (counted from 0 by ``grid``) a song that comes in at ``first_bar`` can be left at: phrase lines, after ``MIN_BODY_BARS``, over which nobody sings."""
    voice = sung(vocals, rate)
    lines = range(first_bar + MIN_BODY_BARS, bars + 1, PHRASE_BARS)
    return [bar for bar in lines if not voice_at(voice, grid.time_of(bar))[0]]


def leave(ways: list[int], now: int, step: int) -> int | None:
    """The next way out after (``step`` 1) or before (-1) the bar ``now``."""
    other = [b for b in ways if (b > now if step > 0 else b < now)]
    return None if not other else min(other) if step > 0 else max(other)


CLEAR_WITHIN = 16                      # bars either way


def clear_line(vocals: np.ndarray, rate: int, grid: TempoGrid, first_bar: int, bars: int, now: int) -> tuple[int, str | None]:
    """``(the bar to hand over at, why it moved)``. ``now`` stays when nobody sings over it, and when no phrase line within ``CLEAR_WITHIN`` bars is free: the fault then stands
    for the DJ. Else the nearest free phrase line, the later one of two as near: more of the song is heard."""
    if not voice_at(sung(vocals, rate), grid.time_of(now))[0]:
        return now, None
    near = [b for b in ways_out(vocals, rate, grid, first_bar, bars) if b != now and abs(b - now) <= CLEAR_WITHIN]
    if not near:
        return now, None
    best = min(near, key=lambda b: (abs(b - now), -b))
    return best, f"a sung sound ran over bar {now}: moved to the nearest phrase line nobody sings over"


REST_S, OFF_FADE_S, OFF_BARS = 0.12, 0.05, 8      # a silence this long is a rest; the voice is faded out over this long in it; and it is off for this many bars at most


def voice_off(vocals: np.ndarray, rate: int, grid: TempoGrid, bar: int) -> tuple[float | None, str | None]:
    """``(the second the voice stops at, None)`` so that nobody sings over the line of ``bar``: the end of the last sung sound that a rest follows before it.
    ``(None, why not)`` where nobody sings over the line anyway, or where the voice does not rest within ``OFF_BARS``."""
    voice, line = sung(vocals, rate), grid.time_of(bar)
    if not voice_at(voice, line)[0]:
        return None, "nobody sings over the line"
    rest, stop = int(REST_S * 100), int(max(grid.time_of(max(bar - OFF_BARS, 0)), 0.0) * 100)
    for k in range(int(line * 100) - rest, stop, -1):
        if voice[k - 1] and not voice[k:k + rest].any():
            return k / 100, None
    return None, f"the voice does not rest in the {OFF_BARS} bars before the line"


def without_voice(mix: np.ndarray, vocals: np.ndarray, rate: int, from_s: float) -> tuple[np.ndarray, np.ndarray]:
    """``mix`` and ``vocals`` with the voice faded out from ``from_s`` on. ``vocals`` is the voice as it sounds in ``mix``."""
    a, n = int(from_s * rate), int(OFF_FADE_S * rate)
    keep = np.zeros(len(vocals) - a, np.float32)
    keep[:n] = np.linspace(1.0, 0.0, n, dtype=np.float32)[:len(keep)]
    gone = vocals[a:] * (1 - keep)[:, None]
    mix, vocals = mix.copy(), vocals.copy()
    mix[a:a + len(gone)] -= gone[:len(mix) - a]
    vocals[a:] -= gone
    return mix, vocals
