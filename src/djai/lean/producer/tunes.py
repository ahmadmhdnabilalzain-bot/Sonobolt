"""The singer's tunes as notes, so that a synth can play them and the song is still known at once (DJAI-683).

``read(song, sections, words, coarse)`` gives ``hook`` (what returns most, sits in the chorus, is sung strongest) and
``verse`` (the next line that is not the hook), each also as ``<name>_raw``. The instrument's own hook is ``anchors.figure``.

A ``Tune``: ``bars``, ``notes`` ``[bar, step, length, pitch, velocity]`` as a score writes a clip, ``from`` (the song bar it
was read at), ``where`` (the song bars of all its returns), ``sure`` (0 to 1, a weighted count of the evidence in ``basis``,
not a probability) and ``part``.

**Method.** pYIN on the separated voice (20-cent states), each frame then refined on the YIN difference function. Notes:
runs of sound cut at dips of the level, then into stretches of one pitch; ornaments and wide vibrato under 90 ms go into
the note beside them. Starts and ends move half-way to the nearest sixteenth, or triplet where that is clearly nearer.
Pitches are written relative to the song's tuning (read on the instruments) and keep their cents; ``notes`` set each to the
song's own scale as measured (never to semitones) where one of its notes is near, ``_raw`` leaves them as sung.

**Limits.** One line only: doubled or answering voices read as whichever is louder, and what the separator left of other
instruments or of reverb can read as notes. Rap and speech give no tune worth the name. A hook sung only once is not found
as one. Nothing here was judged by ear.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace

import numpy as np
from scipy.ndimage import gaussian_filter1d, median_filter

from ..booth.song import BEATS

VERSION = 6
SR, HOP, FRAME = 16000, 160, 1024          # voice: 10 ms a step
FMIN, FMAX = 65.4, 1046.5                  # C2 to C6
GATE_DB, FLOOR_DB = 30.0, -55.0            # sung only this far under the loud frames, and never under the floor
REFINE_CENTS = 40.0                        # the refined pitch may not leave pYIN's by more
BRIDGE_S = 0.03                            # unsounding gap inside a note (a consonant)
DIP_DB, DIP_REACH_S = 9.0, 0.15            # a level dip this deep starts the same pitch again
SPLIT_COST = 3.0                           # squared semitones times 10 ms frames a new note must save
ORNAMENT_S, SHORTEST_S = 0.09, 0.07
SAME_CENTS = 30.0                          # neighbours this close, with no dip between, are one note
TRIPLET_MARGIN = 0.03                      # beats a triplet place must beat the sixteenth by
QUANTISE = 0.5                             # how far a note's start and end move to that place: the singer's feel stays
SCALE_SHARE = 0.025                        # a note of the song's scale holds this much of the sung time
SNAP_CENTS = 50.0
LINE_SR = 22050
SAME_PITCH = 0.8                           # semitones: two steps of two passages carry the same note
WITNESS_VOICED, WITNESS_DB = 0.6, 12.0     # a return is surely sung: this voiced, this near the middle sung level
SAME_LINE = 0.5                            # share of sounding steps that must, for one passage to be a return of another
COVER = 0.3                                # a passage with less singing than this is no sung tune
STEPS = BEATS * 4                          # sixteenths a bar
# when a sung note is surely read (measured on made singing with known notes: kept about 80 % of the notes read, 97 % right)
SURE_AGREE = 0.8                           # share of its frames in which the second reading hears the same pitch
SURE_S = 0.12                              # shorter notes are read wrong more often than right
SURE_UNDER_DB = 6.0                        # further under the loud notes: mostly what the separator left of the band
SAME_HOOK = 0.6                            # a return this alike may be read as the whole line in the usual telling's place
# a looped piece of the singer: the share of its notes that must pass every test for an instrument to double it
LOOP_SURE = 0.9
ONSET_OUT, END_OUT = 0.2, 0.1              # of a note, left out before its pitch is judged: the way into a syllable and out of it
SLIDE_ST = 0.6                             # a steady part whose first and last third lie further apart is a slide
# when a sung line may be played by an instrument: this share of its notes comes back in a return it was not made from
OFFER_SHARE = 0.9
LEAST_NOTES = 6                            # a line made from the returns with fewer notes than this is no line
NEAR_BEATS, NEAR_ST = 0.5, 0.5             # the same note in another return: within an eighth and 50 cents
NOTE_NAMES = ("C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B")
NATURAL = {0, 2, 4, 5, 7, 9, 11}


class Tune(dict):
    """A read tune; every key is also an attribute (``from_`` for ``from``)."""

    def __getattr__(self, name: str):
        try:
            return self[name.rstrip("_")]
        except KeyError as exc:
            raise AttributeError(name) from exc


@dataclass
class Note:
    start: float        # seconds
    end: float
    pitch: float        # MIDI with fractions, A = 440
    level: float        # dB


# ------------------------------------------------------------------------------------------------- pitch tracks
def _frame_db(x: np.ndarray, hop: int, frame: int) -> np.ndarray:
    """RMS in dB of frames centred every ``hop``."""
    power = np.concatenate([[0.0], np.cumsum(np.pad(x.astype(np.float64), frame // 2) ** 2)])
    at = np.arange(len(x) // hop + 1) * hop
    return 10 * np.log10(np.maximum(power[np.minimum(at + frame, len(power) - 1)] - power[at], 0) / frame + 1e-12)


def _sounding(db: np.ndarray) -> np.ndarray:
    heard = db[db > FLOOR_DB]
    return db > max(np.percentile(heard, 95) - GATE_DB, FLOOR_DB) if len(heard) else np.zeros(len(db), bool)


def _spans(on: np.ndarray, bridge: int) -> list[tuple[int, int]]:
    """``[a, b)`` of the runs of True, gaps of up to ``bridge`` closed."""
    edges = np.flatnonzero(np.diff(np.concatenate([[0], on.astype(np.int8), [0]])))
    out: list[tuple[int, int]] = []
    for a, b in zip(edges[::2], edges[1::2]):
        if out and a - out[-1][1] <= bridge:
            out[-1] = (out[-1][0], int(b))
        else:
            out.append((int(a), int(b)))
    return out


def _refined(x: np.ndarray, centre: int, hz: float) -> float:
    """``hz`` read finer: the dip of the YIN difference function beside its lag, by a parabola."""
    lag = SR / hz
    lags = np.arange(max(2, int(lag) - 3), int(lag) + 5)
    a = max(0, centre - FRAME // 2)
    if a + FRAME + lags[-1] >= len(x):
        return hz
    window = x[a:a + FRAME]
    d = np.array([np.dot(e := window - x[a + k:a + k + FRAME], e) for k in lags])
    k = int(d.argmin())
    if not 0 < k < len(d) - 1:
        return hz
    left, mid, right = d[k - 1:k + 2]
    best = lags[k] + 0.5 * (left - right) / (left - 2 * mid + right + 1e-12)
    return SR / best if abs(1200 * np.log2(lag / best)) <= REFINE_CENTS else hz


def pitch_track(x: np.ndarray, rate: int) -> tuple[np.ndarray, np.ndarray, float]:
    """``(midi per frame, NaN where nothing is sung; dB per frame; seconds a frame)`` of one voice."""
    import librosa      # deferred: slow to import

    x = np.asarray(x, np.float32)
    x = librosa.resample(x.mean(1) if x.ndim == 2 else x, orig_sr=rate, target_sr=SR, res_type="soxr_hq")
    db = _frame_db(x, HOP, FRAME)
    on = _sounding(db)
    midi = np.full(len(db), np.nan)
    for a, b in _spans(on, 30):                       # pYIN is slow: only where something sounds
        a, b = max(0, a - 10), min(len(db), b + 10)
        piece = x[a * HOP:b * HOP]
        if len(piece) < FRAME:
            continue
        f0, voiced, _ = librosa.pyin(piece, fmin=FMIN, fmax=FMAX, sr=SR, frame_length=FRAME, hop_length=HOP,
                                     resolution=0.2, max_transition_rate=20, center=True)
        for k in np.flatnonzero(voiced):
            if a + k < len(db) and on[a + k]:
                midi[a + k] = 69 + 12 * np.log2(_refined(x, (a + k) * HOP, float(f0[k])) / 440)
    return midi, db, HOP / SR


def second_reading(x: np.ndarray, rate: int, times: Sequence[float]) -> np.ndarray:
    """The MIDI pitch heard at each of ``times`` (seconds) by the sum of a pitch's partials less what lies between them:
    a reading that shares nothing with ``pitch_track``'s, to say where that one can be believed."""
    from scipy.signal import resample_poly

    mono = np.asarray(x, np.float64)
    mono = mono.mean(axis=1) if mono.ndim == 2 else mono
    sr, win, n_fft = 22050, 2048, 8192
    y = np.pad(resample_poly(mono, sr, rate), (win // 2, win))
    starts = np.clip((np.asarray(times, float) * sr).astype(int), 0, len(y) - win)
    mag = np.sqrt(np.abs(np.fft.rfft(np.stack([y[a:a + win] for a in starts]) * np.hanning(win), n_fft)))
    cand = 440 * 2 ** ((np.arange(36, 86, 0.1) - 69) / 12)
    cand = cand[(cand >= 70) & (cand <= 1100)]
    score = np.zeros((len(starts), len(cand)))
    for k in range(1, 9):
        for sign, hz, weight in ((1, k * cand, 0.84 ** (k - 1)), (-1, (k - 0.5) * cand, 0.5 * 0.84 ** (k - 1))):
            at = hz * n_fft / sr
            i = np.clip(at.astype(int), 0, mag.shape[1] - 2)
            part = at - i
            score += sign * weight * (mag[:, i] * (1 - part) + mag[:, i + 1] * part)
    return 69 + 12 * np.log2(cand[score.argmax(axis=1)] / 440)


def _apart(a, b):
    """Semitones between two pitches, whole octaves aside."""
    return np.abs((a - b + 6) % 12 - 6)


def sure_notes(x: np.ndarray, rate: int, midi: np.ndarray, step: float, notes: Sequence[Note], loud: float) -> list[bool]:
    """Which of ``notes`` are surely read. ``midi``, ``step``: the ``pitch_track`` of ``x`` they come from; ``loud``: the
    level of the voice's loud notes (dB)."""
    spans = []
    for n in notes:
        a = int(n.start / step)
        b = max(int(n.end / step), a + 1)
        spans.append(np.flatnonzero(np.isfinite(midi[a:b])) + a)
    wanted = sorted({int(k) for here in spans for k in here})
    heard = dict(zip(wanted, second_reading(x, rate, [k * step for k in wanted]))) if wanted else {}
    out = []
    for n, here in zip(notes, spans):
        agree = float(np.mean([_apart(heard[int(k)], n.pitch) < 0.6 for k in here])) if len(here) else 0.0
        out.append(bool(agree >= SURE_AGREE and n.end - n.start >= SURE_S - 1e-9 and n.level >= loud - SURE_UNDER_DB))
    return out


def sure_line(tune) -> Tune | None:
    """The sung line an instrument may play (``offer``, decided when the tune was read), with its ``kind`` and ``share``; None
    where no line of it holds, and then the singer is looped instead."""
    if not (offered := tune.get("offered")):
        return None
    return Tune({**tune, "notes": offered["notes"], "from": offered["from"], "kind": offered["kind"], "share": offered["share"],
                 "sure_notes": [True] * len(offered["notes"])})


def loop_notes(x: np.ndarray, rate: int, start_s: float, end_s: float, beat_s: float, degrees: Sequence[int], cents: float) -> dict:
    """The notes of a short looped piece of one voice, ``x`` from ``start_s`` to ``end_s``.

    ``{"state": "sure" | "not sure", "share", "read", "notes"}``. ``notes``: ``[[bar, step, sixteenths, pitch, velocity]]``
    from the piece's start on its own grid (so at any tempo), pitches over the song's tuning (``cents``) on the notes of its
    scale (``degrees``); the words "not sure" where under ``LOOP_SURE`` of the ``read`` notes pass. A note passes where the
    second reading hears its steady part too, it does not slide there, it lies on the scale, and it is long and loud enough
    to be told."""
    begin = max(start_s - 0.5, 0.0)
    piece = np.asarray(x)[int(begin * rate):int((end_s + 0.5) * rate)]
    midi, db, step = pitch_track(piece, rate)
    first, last = start_s - begin, end_s - begin
    # a note the piece cuts into counts for the part of it that is inside
    notes = [replace(n, start=max(n.start, first), end=min(n.end, last)) for n in notes_of(midi, db, step)
             if min(n.end, last) - max(n.start, first) >= min(SURE_S, beat_s / 4)]
    none = {"state": "not sure", "share": 0.0, "read": len(notes), "notes": "not sure"}
    if not notes:
        return none
    loud = float(np.percentile([n.level for n in notes], 90))
    passed = []
    for n in notes:
        a, b = int(n.start / step), max(int(n.end / step), int(n.start / step) + 1)
        core = np.flatnonzero(np.isfinite(midi[a + int(ONSET_OUT * (b - a)):b - int(END_OUT * (b - a))])) + a + int(ONSET_OUT * (b - a))
        if len(core) < 3:
            passed.append(False)
            continue
        heard = second_reading(piece, rate, core * step)
        third = len(core) // 3
        pitch = n.pitch - cents / 100
        passed.append(bool(np.mean(_apart(heard, n.pitch) < 0.6) >= SURE_AGREE
                           and abs(np.median(midi[core[:third]]) - np.median(midi[core[-third:]])) <= SLIDE_ST
                           and any(abs((d - pitch * 100 + 600) % 1200 - 600) <= SNAP_CENTS for d in degrees)
                           and n.end - n.start >= SURE_S - 1e-9 and n.level >= loud - SURE_UNDER_DB))
    share = round(sum(passed) / len(passed), 2)
    if share < LOOP_SURE:
        return {**none, "share": share}
    six, whole = beat_s / 4, int(round((end_s - start_s) / (beat_s / 4)))
    at = [min(max(int(round((n.start - first) / six)), 0), whole - 1) for n in notes]
    rows = []
    for k, (n, ok) in enumerate(zip(notes, passed)):
        if not ok:
            continue
        room = (at[k + 1] if k + 1 < len(at) and at[k + 1] > at[k] else whole) - at[k]
        long = max(min(int(round((n.end - n.start) / six)), room), 1)
        rows.append([at[k] // STEPS + 1, at[k] % STEPS + 1, long, named(snapped(n.pitch - cents / 100, degrees)),
                     round(float(np.clip(0.85 + (n.level - loud) / 40, 0.35, 1.0)), 2)])
    return {"state": "sure", "share": share, "read": len(notes), "notes": rows}


# ------------------------------------------------------------------------------------------------- the line to play
# A "telling" is one time the passage is sung: its notes as (beat from its start, beats long, MIDI).
def _comes(note: tuple, telling: Sequence[tuple]) -> bool:
    return any(abs(at - note[0]) <= NEAR_BEATS and _apart(pitch, note[2]) <= NEAR_ST for at, _, pitch in telling)


def share_back(line: Sequence[tuple], others: Sequence[Sequence[tuple]]) -> float:
    """The share of a line's notes that come back in other tellings; 0 where there is nothing to hold it against."""
    return float(np.mean([_comes(n, other) for other in others for n in line])) if line and others else 0.0


def left_out(build, tellings: list, against: list | None = None) -> float:
    """A way of making a line, measured on what it was not made from: the line of all tellings but one against that one,
    over all of them. ``against``: all each telling sings, where the lines are made from less."""
    got = total = 0
    for k, held in enumerate(against or tellings):
        line = build(tellings[:k] + tellings[k + 1:])
        got, total = got + sum(_comes(n, held) for n in line), total + len(line)
    return got / total if total else 0.0


def _voted(tellings: list, least: int) -> list[tuple]:
    """The notes that at least ``least`` tellings sing at the same place, one at a place."""
    found = []
    for at, _, pitch in (n for telling in tellings for n in telling):
        votes = [min(mine, key=lambda n: abs(n[0] - at)) for telling in tellings
                 if (mine := [n for n in telling if abs(n[0] - at) <= NEAR_BEATS and _apart(n[2], pitch) <= NEAR_ST])]
        if len(votes) >= least:
            found.append((len(votes), float(np.median([n[0] for n in votes])), float(np.median([n[1] for n in votes])),
                          float(pitch + np.median([(n[2] - pitch + 6) % 12 - 6 for n in votes]))))
    line: list[tuple] = []
    for _, at, long, pitch in sorted(found, key=lambda n: (-n[0], n[1])):
        if not any(abs(at - a) < 0.24 or (abs(at - a) <= NEAR_BEATS and _apart(pitch, p) <= NEAR_ST) for a, _, p in line):
            line.append((at, long, pitch))
    return sorted(line)


def majority(tellings: list) -> list[tuple]:
    """Each note the pitch most tellings sing at that place."""
    return _voted(tellings, len(tellings) // 2 + 1)


def skeleton(tellings: list) -> list[tuple]:
    """Only the notes every telling keeps (all but one, of four and more), each held up to the next."""
    line = _voted(tellings, len(tellings) - (len(tellings) >= 4))
    return [(at, line[k + 1][0] - at if k + 1 < len(line) else long, pitch) for k, (at, long, pitch) in enumerate(line)]


def _ends_and_top(line: Sequence[tuple]) -> list[tuple]:
    return [line[0], line[-1], max(line, key=lambda n: n[2])] if line else []


def offer(tellings: list, sure: list, own: int, candidates: Sequence[int] | None = None, heard: list | None = None) -> dict | None:
    """The line an instrument may play, ``{"kind", "line", "share", "at"}``, or None: the first of

    * ``whole``: one telling's surely read notes (``sure``, a telling each), its beginning, top and end among them
      (``heard``: every note read of each telling, where that is more than ``tellings``), tried for ``candidates``;
    * ``majority``, ``skeleton``: made from all tellings, three or more, ``LEAST_NOTES`` long at least, the skeleton with
      the majority's beginning, top and end;

    that has ``OFFER_SHARE`` of its notes back in a telling it was not made from (back: sung there at all, at that place and
    pitch). ``own``: the telling the tune was read at."""
    if len(tellings) < 2:
        return None
    best = None
    for k in [own] if candidates is None else candidates:
        line = sure[k]
        if not line or not all(_comes(n, line) for n in _ends_and_top((heard or tellings)[k])):
            continue
        share = share_back(line, (heard or tellings)[:k] + (heard or tellings)[k + 1:])
        if share >= OFFER_SHARE and (best is None or share > best["share"]):
            best = {"kind": "whole", "line": list(line), "share": share, "at": k}
    if best or len(tellings) < 3:
        return best
    consensus = _ends_and_top(majority(tellings))
    for kind, build in (("majority", majority), ("skeleton", skeleton)):
        line = build(tellings)
        if len(line) >= LEAST_NOTES and all(_comes(n, line) for n in consensus):
            share = left_out(build, tellings, heard)
            if share >= OFFER_SHARE:
                return {"kind": kind, "line": line, "share": share, "at": own}
    return None


# ------------------------------------------------------------------------------------------------- notes
def _cut(pitch: np.ndarray, cost: float) -> list[tuple[int, int]]:
    """``[a, b)`` stretches of one pitch: the cut with the least squared error plus ``cost`` a note."""
    n = len(pitch)
    s1, s2 = np.concatenate([[0], np.cumsum(pitch)]), np.concatenate([[0], np.cumsum(pitch ** 2)])
    best, came = np.full(n + 1, np.inf), np.zeros(n + 1, int)
    best[0] = 0.0
    for b in range(1, n + 1):
        a = np.arange(b)
        err = s2[b] - s2[a] - (s1[b] - s1[a]) ** 2 / (b - a)
        total = best[:b] + err + cost
        came[b] = int(total.argmin())
        best[b] = total[came[b]]
    out, b = [], n
    while b:
        out.append((int(came[b]), b))
        b = int(came[b])
    return out[::-1]


def _dips(db: np.ndarray, reach: int) -> list[int]:
    """Frames where the level falls ``DIP_DB`` under what stands on both sides: the same pitch begins again."""
    out: list[int] = []
    for m in range(3, len(db) - 3):
        if db[m] <= db[m - 1] and db[m] < db[m + 1] and (not out or m - out[-1] > reach) and \
                db[m] <= min(db[max(0, m - reach):m].max(), db[m + 1:m + 1 + reach].max()) - DIP_DB:
            out.append(m)
    return out


def _centre(values: np.ndarray) -> float:
    """The pitch of a note: the middle of it, past the slide that leads in; a vibrato averages out."""
    n = len(values)
    core = values[n // 4:max(n - n // 10, n // 4 + 1)] if n >= 12 else values
    low, high = np.percentile(core, (10, 90))
    return float(core[(core >= low - 1e-9) & (core <= high + 1e-9)].mean())


def notes_of(midi: np.ndarray, db: np.ndarray, step: float) -> list[Note]:
    midi = midi.copy()
    sung = np.isfinite(midi)
    if sung.any():                                        # a jump of an octave and back is the tracker's
        around = median_filter(np.interp(np.arange(len(midi)), np.flatnonzero(sung), midi[sung]), int(0.8 / step) | 1)
        off = midi - around
        midi = np.where(np.abs(np.abs(off) - 12) < 0.8, midi - 12 * np.sign(off), midi)
    out: list[Note] = []
    for a, b in _spans(np.isfinite(midi), int(round(BRIDGE_S / step))):
        run = midi[a:b]
        here = np.isfinite(run)
        run = np.interp(np.arange(len(run)), np.flatnonzero(here), run[here])
        cuts = [0, *_dips(db[a:b], int(DIP_REACH_S / step)), b - a]
        for u, v in zip(cuts, cuts[1:]):
            piece = median_filter(run[u:v], min(5, v - u))
            parts = _cut(piece, SPLIT_COST * 0.01 / step)
            parts = _joined(parts, run[u:v], step)
            for s, e in parts:
                if (e - s) * step >= SHORTEST_S:
                    out.append(Note((a + u + s) * step, (a + u + e) * step, _centre(run[u + s:u + e]),
                                    float(np.percentile(db[a + u + s:a + u + e], 90))))
    return out


def _joined(parts: list[tuple[int, int]], pitch: np.ndarray, step: float) -> list[tuple[int, int]]:
    """Ornaments into the note beside them, then neighbours of one pitch into one."""
    parts = list(parts)
    while len(parts) > 1:
        k = min(range(len(parts)), key=lambda i: parts[i][1] - parts[i][0])
        if (parts[k][1] - parts[k][0]) * step >= ORNAMENT_S:
            break
        mine = np.median(pitch[slice(*parts[k])])
        beside = [i for i in (k - 1, k + 1) if 0 <= i < len(parts)]
        to = min(beside, key=lambda i: abs(np.median(pitch[slice(*parts[i])]) - mine))
        a, b = sorted((k, to))
        parts[a:b + 1] = [(parts[a][0], parts[b][1])]
    out = [parts[0]]
    for a, b in parts[1:]:
        if abs(_centre(pitch[a:b]) - _centre(pitch[slice(*out[-1])])) * 100 < SAME_CENTS:
            out[-1] = (out[-1][0], b)
        else:
            out.append((a, b))
    return out


# ------------------------------------------------------------------------------------------------- tuning, scale, grid
def tuning(x: np.ndarray, rate: int, coarse: float) -> int:
    """Cents ``x`` stands from A = 440. Read on a quarter-tone circle, so half-way notes do not bend it; ``coarse`` (the
    whole song's reading) says which of the two semitone grids."""
    import librosa

    x = np.asarray(x, np.float32)
    x = librosa.resample(x.mean(1) if x.ndim == 2 else x, orig_sr=rate, target_sr=LINE_SR, res_type="soxr_hq")
    if not np.any(np.abs(x) > 1e-3):
        return int(round(coarse))
    fine = librosa.estimate_tuning(y=x, sr=LINE_SR, bins_per_octave=24) * 50
    return int(round(min((fine + 50 * k for k in range(-2, 3)), key=lambda c: abs(c - coarse))))


def scale_of(notes: Sequence[Note], cents: float = 0) -> list[int]:
    """The notes the tunes stand on, in cents over C of the song's own tuning: the peaks of how long each pitch is sung."""
    if not notes:
        return []
    weight = np.array([n.end - n.start for n in notes])
    at = np.round([n.pitch * 100 - cents for n in notes]).astype(int) % 1200
    held = np.bincount(at, weight, 1200) / weight.sum()
    smooth = gaussian_filter1d(held, 18, mode="wrap")
    peaks = np.flatnonzero((smooth > np.roll(smooth, 1)) & (smooth >= np.roll(smooth, -1)) & (smooth > 0))
    return [int(p) for p in peaks if held[np.arange(p - 35, p + 36) % 1200].sum() >= SCALE_SHARE]


def snapped(pitch: float, degrees: Sequence[int]) -> float:
    """``pitch`` (MIDI, in the song's tuning) on the nearest note of the scale, as it is when none is near."""
    away = [((d - pitch * 100 + 600) % 1200) - 600 for d in degrees]
    near = min(away, key=abs, default=SNAP_CENTS + 1)
    return pitch + near / 100 if abs(near) <= SNAP_CENTS else pitch


def on_grid(beat: float) -> float:
    """The sixteenth nearest to ``beat``, or the triplet place where that is clearly nearer."""
    sixteenth = round(beat * 4) / 4
    triplet = round(beat * 3) / 3
    return triplet if abs(beat - triplet) + TRIPLET_MARGIN < abs(beat - sixteenth) else sixteenth


def named(midi: float) -> str:
    """"E4", "E4-50": the note and how far from it, as a score writes it. A half-way note is named from the natural one."""
    cents = int(round(midi * 100))
    near = (cents + 50) // 100
    if abs(cents - near * 100) > 35:
        other = near + (1 if cents > near * 100 else -1)
        if near % 12 not in NATURAL and other % 12 in NATURAL:
            near = other
    off = cents - near * 100
    return f"{NOTE_NAMES[near % 12]}{near // 12 - 1}" + (f"{off:+d}" if abs(off) >= 5 else "")


# ------------------------------------------------------------------------------------------------- which passage
def _steps(midi: np.ndarray, step: float, beat0_s: float, beat_s: float, bars: int) -> np.ndarray:
    """One pitch a sixteenth of the song, NaN where it mostly does not sound."""
    edges = np.clip(np.round((beat0_s + np.arange(bars * STEPS + 1) * beat_s / 4) / step).astype(int), 0, len(midi))
    out = np.full(bars * STEPS, np.nan)
    for k, (a, b) in enumerate(zip(edges[:-1], edges[1:])):
        here = midi[a:b][np.isfinite(midi[a:b])]
        if len(here) and len(here) >= 0.4 * (b - a):
            out[k] = np.median(here)
    return out


def _alike(a: np.ndarray, b: np.ndarray) -> float:
    """Share of the sounding sixteenths of two passages that carry the same note (any octave), a sixteenth of slack."""
    best = 0.0
    for shift in (0, -1, 1):
        x, y = (a[shift:], b[:len(b) - shift]) if shift >= 0 else (a[:shift], b[-shift:])
        either = np.isfinite(x) | np.isfinite(y)
        if either.sum() < 4:
            continue
        with np.errstate(invalid="ignore"):
            off = np.abs((x - y + 6) % 12 - 6)
            best = max(best, float((off <= SAME_PITCH).sum() / either.sum()))
    return best


def _returns(line: np.ndarray, start: int, length: int, allowed: np.ndarray) -> list[int]:
    """Bars (from 0) where passage ``(start, length)`` comes, itself included, none overlapping."""
    mine = line[start * STEPS:(start + length) * STEPS]
    bars, out, j = len(line) // STEPS, [start], 0
    while j + length <= bars:
        if (j + length <= start or j >= start + length) and allowed[j] and \
                _alike(mine, line[j * STEPS:(j + length) * STEPS]) >= SAME_LINE:
            out.append(j)
            j += length
        else:
            j += 1
    return sorted(out)


def _typical(line: np.ndarray, found: dict) -> dict:
    """The passage read at the return that is most like the others: the cleanest telling of it."""
    size = found["bars"] * STEPS

    def like(a: int) -> float:
        return sum(_alike(line[a * STEPS:][:size], line[b * STEPS:][:size]) for b in found["where"] if b != a)

    return {**found, "start": max(found["where"], key=lambda w: (round(like(w), 3), w == found["start"]))}


def closeness(line: np.ndarray, start: int, length: int, where: list[int]) -> list[float]:
    """How alike each of the other returns is to the passage at ``start`` (bars from 0)."""
    mine = line[start * STEPS:(start + length) * STEPS]
    return [_alike(mine, line[w * STEPS:(w + length) * STEPS]) for w in where if w != start]


def most_sung(sung: list, length: int = 2) -> dict | None:
    """``{"bars": length, "where": [...]}``: the passage of ``length`` bars that is sung most often, by its pitches alone
    (``sung``: one a sixteenth, None where nobody sings; bars from 1). None where nothing is sung twice."""
    line = np.array([np.nan if v is None else v for v in sung], float)
    bars, best = len(line) // STEPS, None
    for a in range(bars - length + 1):
        seg = line[a * STEPS:(a + length) * STEPS]
        if np.isfinite(seg).mean() < 0.4:
            continue
        score = [_alike(seg, line[b * STEPS:(b + length) * STEPS]) for b in range(bars - length + 1)]
        where, after = [], 0
        for b, s in enumerate(score):
            # a start a bar early still matches by half: the later bar is the start where it matches better
            if b >= after and (b == a or abs(b - a) >= length) and s >= SAME_LINE and s >= max(score[b + 1:b + 2], default=0.0):
                where.append(b + 1)
                after = b + length
        if len(where) > 1 and (best is None or len(where) > len(best)):
            best = where
    return {"bars": length, "where": best} if best else None


def witnessed(returning: dict, sung: list, level_db: list) -> list[int]:
    """The returns of a passage (``most_sung``) that are surely sung and no leak of another instrument: voiced in at
    least ``WITNESS_VOICED`` of it, and within ``WITNESS_DB`` of the song's middle sung level. ``level_db``: the voice
    stem's level a sixteenth."""
    size = returning["bars"] * STEPS
    on = np.array([v is not None for v in sung], bool)
    level = np.asarray(level_db, float)[:len(on)]
    if not on.any():
        return []
    middle, out = float(np.median(level[on])), []
    for w in returning["where"]:
        a = (w - 1) * STEPS
        voiced = on[a:a + size]
        if voiced.sum() >= WITNESS_VOICED * size and abs(float(np.median(level[a:a + size][voiced])) - middle) <= WITNESS_DB:
            out.append(w)
    return out


def repeat_worth(alike: list[float]) -> float:
    """0 to 1: three returns that match well. One that barely passes for the same line counts a third of one."""
    return min(sum(float(np.clip((a - 0.4) / 0.3, 0, 1)) for a in alike), 3.0) / 3


def _aligned(bar: int, sections: list[dict]) -> float:
    """1 on a section's first bar or a multiple of four after it, where phrases begin."""
    into = bar + 1 - max((s["from"] for s in sections if s["from"] <= bar + 1), default=1)
    return 1.0 if into % 4 == 0 else 0.5 if into % 2 == 0 else 0.0


def _in_kind(bar: int, length: int, sections: list[dict], kind: str) -> float:
    inside = [any(s["kind"] == kind and s["from"] <= bar + 1 + k < s["to"] for s in sections) for k in range(length)]
    return float(np.mean(inside))


def _repeated_words(words: list[dict]) -> tuple[np.ndarray, np.ndarray]:
    """``(bar from 0 of every three words in a row, whether those three come again)``."""
    said = ["".join(c for c in w["word"].lower() if c.isalnum()) for w in words]
    grams = [tuple(said[i:i + 3]) for i in range(len(said) - 2)]
    count: dict = {}
    for g in grams:
        count[g] = count.get(g, 0) + 1
    return np.array([int(words[i]["from"] - 1) for i in range(len(grams))], int), np.array([count[g] > 1 for g in grams], bool)


def _loud(notes: list[Note], a: float, b: float) -> float:
    """0.5 is as loud as the song's notes usually are, 1 about 6 dB over."""
    here = [n.level for n in notes if a <= n.start < b]
    if not here:
        return 0.0
    return float(np.clip(0.5 + (np.mean(here) - np.median([n.level for n in notes])) / 12, 0, 1))


def _sung_passages(line, notes, sections, words, beat0_s, beat_s) -> list[dict]:
    bars = len(line) // STEPS
    word_bar, again = _repeated_words(words)
    out = []
    for length in (4, 8, 2):
        for s in range(bars - length + 1):
            here = line[s * STEPS:(s + length) * STEPS]
            cover = float(np.isfinite(here).mean())
            if cover < COVER:
                continue
            where = _returns(line, s, length, np.ones(bars, bool))
            chorus = _in_kind(s, length, sections, "chorus")
            mine = (word_bar >= s) & (word_bar < s + length)
            repeated = float(again[mine].mean()) if mine.any() else 0.0
            loud = _loud(notes, beat0_s + s * BEATS * beat_s, beat0_s + (s + length) * BEATS * beat_s)
            alike = closeness(line, s, length, where)
            value = (0.35 * repeat_worth(alike) + 0.2 * chorus + 0.15 * repeated + 0.15 * loud + 0.15 * _aligned(s, sections)
                     - (0.1 if np.isfinite(here[0]) and s and np.isfinite(line[s * STEPS - 1]) else 0.0)
                     - (0.1 if length == 2 else 0.0))             # two bars are alike by chance more often
            why = [f"comes {len(where)} times, {np.mean(alike):.0%} alike" if alike else "sung once"]
            why += [f"{chorus:.0%} in a chorus"] if chorus else []
            why += ["its words come back"] if repeated > 0.5 else []
            why += ["sung strongly"] if loud > 0.6 else []
            out.append({"start": s, "bars": length, "where": where, "value": value, "chorus": chorus, "basis": ", ".join(why),
                        "cover": cover})
    return out


def _best(passages: list[dict]) -> dict | None:
    """The strongest; four bars unless another length is clearly stronger."""
    if not passages:
        return None
    return max(passages, key=lambda p: (round(p["value"] + (0.03 if p["bars"] == 4 else 0.0), 3), p["cover"], -p["start"]))


# ------------------------------------------------------------------------------------------------- the tune of a passage
def _on_beats(notes: list[Note], beat0_s: float, beat_s: float) -> list[tuple[float, float, Note]]:
    """``(beat, beats long, note)`` on the beats of the song, quantised by ``QUANTISE``; no two at once."""
    out: list[list] = []
    for n in notes:
        a, b = ((x := (t - beat0_s) / beat_s) + QUANTISE * (on_grid(x) - x) for t in (n.start, n.end))
        b = max(b, a + 0.125)
        if out and a < out[-1][1]:
            if a - out[-1][0] < 0.125:                    # both land on one place: the longer note keeps it
                if n.end - n.start > out[-1][2].end - out[-1][2].start:
                    out[-1] = [out[-1][0], b, n]
                continue
            out[-1][1] = a
        out.append([a, b, n])
    return [(a, b - a, n) for a, b, n in out]


def _clip(timed, start: int, length: int, pitch_of, loud: float, kept: list | None = None) -> list[list]:
    first, span = start * BEATS, length * BEATS
    lead = 0.125                                          # a note this little before the bar line is on it
    here = [(max(a - first, 0.0), d, n) for a, d, n in timed if first - lead <= a < first + span - lead]
    here += [(0.0, a + d - first, n) for a, d, n in timed if a < first - lead and a + d > first + lead]      # held over
    # a pickup sung just before the bar line closes the clip, where its end is free, so that a loop leads into itself
    end = max((a + d for a, d, _ in here), default=0.0)
    here += [(span + a - first, min(d, first - a), n) for a, d, n in timed if first - 1 <= a < first - lead and span + a - first >= end]
    out = []
    for at, long, n in sorted(here, key=lambda x: x[0]):
        if kept is not None:
            kept.append(n)
        velocity = float(np.clip(0.85 + (n.level - loud) / 40, 0.35, 1.0))
        out.append([int(at // BEATS) + 1, round(at % BEATS * 4 + 1, 2), round(max(min(long, span - at) * 4, 0.5), 2),
                    named(pitch_of(n)), round(velocity, 2)])
    return out


def _tune(found: dict, part: str, timed, cents: int, degrees: list[int], loud: float, sure) -> dict[str, Tune]:
    own = {"snapped": lambda n: snapped(n.pitch - cents / 100, degrees), "raw": lambda n: n.pitch - cents / 100}
    made = {}
    for kind, pitch_of in own.items():
        used: list[Note] = []
        rows = _clip(timed, found["start"], found["bars"], pitch_of, loud, used)
        made[kind] = Tune({"bars": found["bars"], "notes": rows, "sure_notes": sure(used),
                           "from": found["start"] + 1, "where": [w + 1 for w in found["where"]],
                           "sure": round(float(np.clip(found["value"], 0, 1)), 2), "basis": found["basis"], "part": part})
    return made


def _offered(made: dict, usual: dict, line: np.ndarray, timed, loud: float, sure, cents: int, degrees: list[int]) -> None:
    """Writes the line that may be played (or None) into both twins of a read tune."""
    where, length = usual["where"], usual["bars"]
    own = where.index(usual["start"])
    sung = [[(a - w * BEATS, d, n) for a, d, n in timed if w * BEATS - 0.125 <= a < (w + length) * BEATS - 0.125] for w in where]
    flat = lambda rows: [(a, d, n.pitch) for a, d, n in rows]
    firm = [[r for r in rows if r[2].end - r[2].start >= SURE_S - 1e-9 and r[2].level >= loud - SURE_UNDER_DB] for rows in sung]
    near = [k for k, w in enumerate(where) if k == own or closeness(line, usual["start"], length, [w])[0] >= SAME_HOOK]
    flags = sure([n for k in near for _, _, n in sung[k]])
    surely = [[] for _ in where]
    for k in near:
        surely[k] = [(a, d, n.pitch) for (a, d, n), ok in zip(sung[k], flags) if ok]
        flags = flags[len(sung[k]):]
    got = offer([flat(rows) for rows in firm], surely, own, near, [flat(rows) for rows in sung])
    for kind, pitch_of in (("snapped", lambda n: snapped(n.pitch - cents / 100, degrees)), ("raw", lambda n: n.pitch - cents / 100)):
        made[kind]["offered"] = None if got is None else {
            "kind": got["kind"], "share": round(got["share"], 2), "from": where[got["at"]] + 1,
            "notes": _clip([(a, d, Note(0.0, 0.0, p, loud)) for a, d, p in got["line"]], 0, length, pitch_of, loud)}


def read(song, sections: list[dict], words: list[dict], coarse: float) -> dict:
    """What the singer gives: ``{"tunes", "cents", "range", "pitched", "degrees", "sung"}`` of a booth song. The tunes are
    ``hook`` and ``verse`` (each with ``_raw``); ``sung``: one pitch a sixteenth, None where none; bars count from 1."""
    beat_s = 60.0 / song.bpm
    beat0_s = song.beat0 / song.rate
    n = len(song.audio["vocals"])
    midi, db, step = pitch_track(song.read("vocals", 0, n), song.rate)
    voice = notes_of(midi, db, step)
    # the instruments hold the tuning far steadier than a singer: the voice is asked only where there are none
    backing = song.read("other", 0, len(song.audio["other"]))
    if "bass" in song.audio:
        backing = backing + song.read("bass", 0, len(backing))
    cents = tuning(backing if np.abs(backing).max(initial=0) > 1e-3 else song.read("vocals", 0, n), song.rate, coarse)
    degrees = scale_of(voice, cents)
    sung = _steps(midi, step, beat0_s, beat_s, song.bars)

    passages = _sung_passages(sung, voice, sections, words, beat0_s, beat_s)
    hook = _best(passages)
    verse = None
    if hook:
        mine = sung[hook["start"] * STEPS:(hook["start"] + hook["bars"]) * STEPS]
        taken = {b + k for b in hook["where"] for k in range(hook["bars"])}
        others = [p for p in passages if not taken & set(range(p["start"], p["start"] + p["bars"]))
                  and _alike(mine[:p["bars"] * STEPS], sung[p["start"] * STEPS:][:min(len(mine), p["bars"] * STEPS)]) < SAME_LINE]
        inside = [p for p in others if _in_kind(p["start"], p["bars"], sections, "verse") >= 0.75]
        verse = _best(inside or [p for p in others if not p["chorus"]])

    tunes = {}
    timed = _on_beats(voice, beat0_s, beat_s)
    vocals = song.read("vocals", 0, n)

    def sure(notes: list[Note]) -> list[bool]:
        return sure_notes(vocals, song.rate, midi, step, notes, loud)
    loud = float(np.percentile([x.level for x in voice], 90)) if voice else 0.0
    for name, passage in (("hook", hook), ("verse", verse)):
        if passage:
            usual = _typical(sung, passage)
            made = _tune(usual, "voice", timed, cents, degrees, loud, sure)
            if name == "hook":
                _offered(made, usual, sung, timed, loud, sure, cents, degrees)
            if made["snapped"]["notes"]:
                tunes[name], tunes[f"{name}_raw"] = made["snapped"], made["raw"]
    spread = []
    if voice:
        pitches = np.repeat([x.pitch - cents / 100 for x in voice], [max(1, int((x.end - x.start) * 20)) for x in voice])
        spread = [named(round(float(p) * 2) / 2) for p in np.percentile(pitches, (2, 98))]
    return {"tunes": tunes, "cents": cents, "range": spread, "pitched": "".join("x" if v else "." for v in np.isfinite(sung)),
            "degrees": degrees, "sung": [round(float(v), 2) if np.isfinite(v) else None for v in sung]}


def said(tunes: dict) -> list[str]:
    """The tunes as the producer reads them."""
    out = []
    for name, t in tunes.items():
        if name.endswith("_raw") or (name == "sung" and t == tunes.get("hook")):      # one line is not told twice
            continue
        out.append(f"  {name} ({t['part']}, {t['bars']} bars, read at song bar {t['from']}; at bars "
                   f"{', '.join(map(str, t['where']))}; sure {t['sure']:g}: {t['basis']})")
        for bar in range(1, t["bars"] + 1):
            here = [f"{n[3]}@{n[1]:g}/{n[2]:g}" for n in t["notes"] if n[0] == bar]
            out.append(f"    bar {bar}: {' '.join(here) or '-'}")
    if out:
        out.append("  (<name>_raw: the same notes as sung, not set to the song's scale)")
    return out
