"""Reading a song from zero for the producer (DJAI-713, row 11): what beside the tunes he must know before the first edit.

    python -m djai.lean.producer.reading RECORDING OUT NO [--stems DIR] [--no-sections]

One command: our own splitter when no parts are given, the booth's song folder (one exact tempo, parts, sections, words),
every reading of ``material``, and ``OUT/NO/material.txt``, which is what the producer reads.

Here: ``beat_line`` (where kick, hats and melody stand against the grid, the places where one slips, the swing of each
sixteenth between the beats),
``off_ms`` (how far a passage taken from such a place stands off), ``bass_line`` (the song's bass at 12 or 16 steps a
bar, rests kept, sure or not bar by bar), ``peak`` (the loudest and highest sung passage with words that come back),
``dips`` (bars where the energy falls), ``best_loop`` and ``hook_choice`` (a first and a second thing to build on, with why).

**Method.** A stroke is a steep rise of the level in a band (kick 30 to 150 Hz, hats above 6 kHz, melody 700 to 6000 Hz).
Its place is held against the grid; the place most stretches of a part agree on is its zero, so a band's delay cancels.
Swing is how late each sixteenth between the beats comes against the beats around it. The bass is read with pYIN on the bass part.

**Limits.** All of it reads the splitter's parts, leftovers included. A slip is called from 10 ms over four bars; shorter or
smaller ones pass. The bass part misses what the kick covers; a note under a kick may read as a rest. "Peak" is a measure of
loudness, height and returning words, not of feeling. Nothing was judged by ear.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from scipy.ndimage import uniform_filter1d
from scipy.signal import butter, find_peaks, sosfiltfilt

from .. import one_tempo
from ..booth import kicks
from ..booth.song import BEATS
from . import tunes

BANDS = {"kick": ("drums", 30, 150), "hats": ("drums", 6000, 16000), "melody": ("other", 700, 6000)}
STROKE_DB, STROKE_GAP_MS = 6.0, 60
STRONG = 0.3                 # of the strong strokes' rise: a weaker one does not place a beat
NEAR = 0.35                  # of a sixteenth: a stroke farther from every place of the grid is not held against it
SLIP_MS = 10.0
SLIP_SPREAD_MS = 12.0        # the middle half of a window's strokes must lie this close for the window to say anything
WINDOW_BARS, WINDOW_STROKES, SLIP_WINDOWS = 2, 4, 2
PLACES = {1: "e", 2: "and", 3: "a"}          # the sixteenths between the beats
SWING_STROKES = 20
BASS_SR, BASS_HOP, BASS_FRAME = 4000, 40, 512        # 10 ms a step
BASS_LOW, BASS_HIGH = 29.0, 350.0
BASS_GATE_DB = 24.0
TWELVE = 0.75                # twelve steps a bar only when its onsets lie this much nearer than to sixteen
DIP_DB, DIP_AROUND = 4.0, 8
GRID_REACH_MS = 60.0         # a drum hit farther from a beat is no hit on that beat
GRID_HITS, GRID_SPREAD_MS, GRID_DRIFT_MS = 16, 12.0, 10.0      # to move the grid: so many hits, this close, this steady
GRID_MOVES_MS = (1.0, 40.0)  # smaller is no move, larger is another fault than a late or early grid
PEAK_BARS = 4
RECORD_VOICE, PART_VOICE = 0.15, 0.5   # share of the take's time with voice: under it the bars pass as the instruments' own
PART_AGREE = 0.85


def _mono(song, part: str) -> np.ndarray:
    return song.read(part, 0, len(song.audio[part] if part in song.audio else song.audio["mix"])).mean(axis=1)


# ------------------------------------------------------------------------------------------------- strokes and the beat line
def stroke_curve(x: np.ndarray, rate: int, low: float, high: float) -> np.ndarray:
    """How steeply the level of a band rises, in dB over 8 ms, one value a millisecond."""
    sos = butter(4, [low, min(high, rate / 2 * 0.98)], "bandpass", fs=rate, output="sos")
    env = uniform_filter1d(np.abs(sosfiltfilt(sos, x.astype(np.float64))), max(int(0.004 * rate), 1))
    at = (np.arange(int(len(x) * 1000 / rate)) * rate / 1000).astype(int)
    e = env[at]
    level = 20 * np.log10(e + 0.01 * np.percentile(e, 99) + 1e-9)        # 40 dB under the loud places is the floor
    out = np.zeros(len(level))
    out[4:-4] = np.maximum(level[8:] - level[:-8], 0)
    return out


def _offsets(song, part: str) -> tuple[np.ndarray, np.ndarray]:
    """``(sixteenth of the grid from bar 1, ms the stroke stands after it)`` of the clear strokes of a part."""
    stem, low, high = BANDS[part]
    if stem not in song.audio:
        return np.zeros(0, int), np.zeros(0)
    curve = stroke_curve(_mono(song, stem), song.rate, low, high)
    at, found = find_peaks(curve, height=STROKE_DB, distance=STROKE_GAP_MS)
    if not len(at):
        return np.zeros(0, int), np.zeros(0)
    rise = found["peak_heights"]
    at = at[rise >= STRONG * np.percentile(rise, 90)]
    step = 15000.0 / song.bpm                                            # ms a sixteenth
    u = (at - 1000.0 * song.beat0 / song.rate) / step
    off = (u - np.round(u)) * step
    use = (np.abs(off) < NEAR * step) & (u > -NEAR) & (u < song.bars * BEATS * 4)
    return np.round(u[use]).astype(int), off[use]


def _usual(values: list[float]) -> float:
    """The place most windows agree on, the earlier one on a tie: a slip over half a song must not become the rule."""
    v = np.asarray(values)
    near = [int((np.abs(v - x) <= 5.0).sum()) for x in v]
    return float(np.median(v[np.abs(v - v[int(np.argmax(near))]) <= 5.0]))


def beat_line(song) -> dict:
    """Where the parts stand against the grid. ``slips``: ``{"part", "from", "to", "ms"}`` (bars from 1, ``to`` not
    included, minus: early), from the strokes on the beats; ``swing``: ``{"e", "and", "a"}``, how late each sixteenth
    between the beats comes against the beats (minus: early); ``offsets``: ``{part: [[bar, ms], ...]}`` every two bars."""
    size = WINDOW_BARS * BEATS * 4
    slips, offsets, between = [], {}, {p: [] for p in PLACES}
    for part in BANDS:
        k, off = _offsets(song, part)
        place = k % 4
        counts = np.bincount(place, minlength=4)
        if counts.max(initial=0) < 16:
            continue
        on = place == (0 if counts[0] >= 16 else int(counts.argmax()))     # the beats, unless the part never hits them
        rows = []
        for bar in range(0, song.bars, WINDOW_BARS):
            there = (k >= bar * BEATS * 4) & (k < bar * BEATS * 4 + size)
            here = off[on & there]
            if len(here) >= WINDOW_STROKES:
                middle = float(np.median(here))
                if part != "kick" and counts[0] >= 16:
                    for p in PLACES:
                        between[p].extend(off[(place == p) & there] - middle)      # against its neighbours: a slip cancels
                if np.subtract(*np.percentile(here, [75, 25])) <= SLIP_SPREAD_MS:
                    rows.append([bar + 1, middle])
        if not rows:
            continue
        usual = _usual([ms for _, ms in rows])
        rows = [[bar, round(ms - usual, 1)] for bar, ms in rows]
        offsets[part] = rows
        run: list = []
        for bar, ms in [*rows, [None, 0.0]]:
            if run and (bar != run[-1][0] + WINDOW_BARS or abs(ms) < SLIP_MS or (ms < 0) != (run[-1][1] < 0)):
                if len(run) >= SLIP_WINDOWS:
                    slips.append({"part": part, "from": run[0][0], "to": min(run[-1][0] + WINDOW_BARS, song.bars + 1),
                                  "ms": round(float(np.median([m for _, m in run])), 1)})
                run = []
            if bar is not None and abs(ms) >= SLIP_MS:
                run.append([bar, ms])
    swing = {name: round(float(np.median(between[p])), 1) for p, name in PLACES.items() if len(between[p]) >= SWING_STROKES}
    return {"slips": slips, "swing": swing, "offsets": offsets}


def _slipped(line: dict, bar: float, bars: float) -> dict[str, float]:
    return {s["part"]: s["ms"] for s in line["slips"] if s["from"] < bar + bars and bar < s["to"]}


def off_ms(line: dict, bar: float, bars: float) -> float:
    """How far the recording stands from the grid at song bars ``bar`` to ``bar + bars`` (minus: early), where two parts
    slip the same way (within ``SLIP_MS``); else 0. To place a take from there on the grid, move it by minus this."""
    here = sorted(_slipped(line, bar, bars).values())
    pairs = [(a + b) / 2 for a, b in zip(here, here[1:]) if b - a <= SLIP_MS and (a < 0) == (b < 0)]
    return round(float(np.median(pairs)), 1) if pairs else 0.0


def off_note(line: dict, bar: float, bars: float) -> str:
    """What to say where something moves but no two parts agree; "" otherwise."""
    here = _slipped(line, bar, bars)
    if not here or off_ms(line, bar, bars):
        return ""
    return "unsure: only the " + " and the ".join(f"{part} ({ms:+.0f} ms)" for part, ms in sorted(here.items())) + " move here"


# ------------------------------------------------------------------------------------------------- the grid itself
def grid_fit(song) -> dict:
    """Where the record's own kicks (else its other drum hits) lie against the grid's beats: ``{"shift_ms", "hits",
    "spread_ms", "drift_ms", "by", "applied", "why"}``. ``shift_ms`` plus: the record is later than the grid. The kicks are
    read by ``booth.kicks.times``, the rule that reads a rendered kick too, so what the rule adds cancels. Applied only
    where the hits lie close together and do not drift."""
    beat_ms = 60000.0 / song.bpm
    first_ms = 1000.0 * song.beat0 / song.rate
    found = {"shift_ms": 0.0, "hits": 0, "spread_ms": None, "drift_ms": None, "by": "none", "applied": False, "why": "no drum hits on the beats"}
    if "drums" not in song.audio:
        return found
    drums = _mono(song, "drums")
    need = kicks.least(kicks.low_loud(drums, song.rate), kicks.low_loud(_mono(song, "mix"), song.rate))
    for by, hits in (("kicks", lambda: kicks.times(drums, song.rate, need)), ("drum hits", lambda: one_tempo.drum_hits(np.stack([drums, drums], 1), song.rate) * song.rate)):
        if np.abs(drums).max(initial=0.0) < 1e-4:
            break
        at = np.sort(np.asarray(hits(), float)) * 1000.0 / song.rate - first_ms
        off = at - np.round(at / beat_ms) * beat_ms
        off = off[np.abs(off) <= GRID_REACH_MS]
        if len(off) < GRID_HITS:
            continue
        quarter = len(off) // 4
        shift = float(np.median(off))
        spread = float(np.subtract(*np.percentile(off, [75, 25])))
        drift = float(np.median(off[-quarter:]) - np.median(off[:quarter]))
        found.update(shift_ms=round(shift, 1), hits=int(len(off)), spread_ms=round(spread, 1), drift_ms=round(drift, 1), by=by)
        if abs(drift) > GRID_DRIFT_MS:
            found["why"] = f"they drift {drift:+.0f} ms over the song: one number does not cure that"
        elif spread > GRID_SPREAD_MS:
            found["why"] = f"their spread is {spread:.0f} ms: not one place"
        elif not GRID_MOVES_MS[0] <= abs(shift) <= GRID_MOVES_MS[1]:
            found["why"] = "the grid lies on them" if abs(shift) < GRID_MOVES_MS[0] else "too far off to be a late or early grid"
        else:
            found.update(applied=True, why="the grid is moved onto them")
        return found
    return found


# ------------------------------------------------------------------------------------------------- the bass line
def bass_line(song, cents: float) -> dict:
    """``{"steps": 16 or 12, "bars": [{"bar", "cells", "sure"}]}``. A cell: a note name, "-" the note before goes on,
    "." rest, "?" something sounds without a pitch."""
    import librosa

    x = librosa.resample(_mono(song, "bass"), orig_sr=song.rate, target_sr=BASS_SR, res_type="soxr_hq")
    db = tunes._frame_db(x, BASS_HOP, 200)
    heard = db[db > tunes.FLOOR_DB]
    gate = max(float(np.percentile(heard, 95)) - BASS_GATE_DB, tunes.FLOOR_DB) if len(heard) else 0.0
    on = db > gate
    if not on.any():
        return {"steps": 16, "bars": [{"bar": k + 1, "cells": ["."] * 16, "sure": "sure"} for k in range(song.bars)]}
    f0, voiced, _ = librosa.pyin(x, fmin=BASS_LOW, fmax=BASS_HIGH, sr=BASS_SR, frame_length=BASS_FRAME, hop_length=BASS_HOP,
                                 resolution=0.2, center=True)
    n = min(len(db), len(f0))
    midi = np.where(voiced[:n] & on[:n], 69 + 12 * np.log2(np.nan_to_num(f0[:n], nan=440.0) / 440), np.nan)
    db, on = db[:n], on[:n]
    rise = np.zeros(n, bool)
    rise[3:] = (db[3:] - db[:-3] > 5) & on[3:]
    starts = np.flatnonzero(rise[1:] & ~rise[:-1]) + 1
    beat = 60.0 / song.bpm
    beat0 = song.beat0 / song.rate
    places = (starts * BASS_HOP / BASS_SR - beat0) / beat
    miss = {per: float(np.mean(np.abs(places * per - np.round(places * per)))) if len(places) else 0.0 for per in (4, 3)}
    per_beat = 3 if miss[3] < TWELVE * miss[4] else 4
    steps = per_beat * BEATS
    out, before = [], None
    for bar in range(song.bars):
        cells, unclear, sounding, pitched, top = [], 0, 0, 0, -200.0
        for k in range(steps):
            a = int(round((beat0 + (bar * BEATS + k / per_beat) * beat) * BASS_SR / BASS_HOP))
            b = int(round((beat0 + (bar * BEATS + (k + 1) / per_beat) * beat) * BASS_SR / BASS_HOP))
            a, b = min(max(a, 0), n - 1), min(max(b, a + 1), n)
            top = max(top, float(db[a:b].max()))
            if on[a:b].mean() < 0.5:
                cells.append(".")
                before = None
                continue
            sounding += 1
            core = midi[min(a + 2, b - 1):b]
            core = core[np.isfinite(core)]
            if len(core) < 0.3 * (b - a):
                cells.append("?")
                unclear += 1
                continue
            pitched += 1
            pitch = round(float(np.median(core) - cents / 100) * 2) / 2
            again = rise[max(a - 3, 0):a + 4].any()
            cells.append("-" if before is not None and abs(pitch - before) < 0.7 and not again else tunes.named(pitch))
            before = pitch
        sure = (unclear == 0 and pitched >= 0.7 * sounding) if sounding else top < gate - 3
        out.append({"bar": bar + 1, "cells": cells, "sure": "sure" if sure else "unsure"})
    return {"steps": steps, "bars": out}


# ------------------------------------------------------------------------------------------------- peak, dips, choices
def _bar_db(song, part: str, gate_db: float | None = None) -> np.ndarray:
    """Level of each bar; with ``gate_db`` only its sounding 50 ms frames count, and NaN where none does."""
    x = _mono(song, part).astype(np.float64)
    out = []
    for k in range(song.bars):
        a, b = (max(0, min(len(x), int(round(song.at(k + 1 + j))))) for j in (0, 1))
        power = x[a:b] ** 2
        if gate_db is not None and len(power):
            hop = max(int(0.05 * song.rate), 1)
            frames = np.add.reduceat(power, np.arange(0, len(power), hop)) / hop
            power = frames[10 * np.log10(frames + 1e-12) > gate_db]
        out.append(10 * np.log10(power.mean() + 1e-12) if len(power) else np.nan)
    return np.array(out)


def _bar_pitch(song) -> np.ndarray:
    """The middle pitch of the voice in each bar, NaN where it does not sound."""
    import librosa

    x = librosa.resample(_mono(song, "vocals"), orig_sr=song.rate, target_sr=16000, res_type="soxr_hq")
    f0 = librosa.yin(x, fmin=80, fmax=1000, sr=16000, frame_length=1024, hop_length=320)
    midi = 69 + 12 * np.log2(f0 / 440)
    db = tunes._frame_db(x, 320, 1024)[:len(midi)]
    on = tunes._sounding(db)
    out = []
    for k in range(song.bars):
        a, b = (int(round(song.at(k + 1 + j) / song.rate * 50)) for j in (0, 1))
        here = midi[a:b][on[a:b]]
        out.append(float(np.median(here)) if len(here) >= 10 else np.nan)
    return np.array(out)


def peak(song, words: list[dict], sections: list[dict]) -> dict | None:
    """The song's emotional peak: ``{"from", "to", "why"}``, the four bars where the voice is loudest and highest and its
    words come back. None where nothing is sung."""
    loud = _bar_db(song, "vocals", -45.0)
    high = _bar_pitch(song)
    sung = np.isfinite(loud) & np.isfinite(high)
    if not sung.any():
        return None
    word_bar, again = tunes._repeated_words(words)
    usual_loud, usual_high = float(np.median(loud[sung])), float(np.median(high[sung]))
    spread_loud, spread_high = float(np.std(loud[sung])) + 1.0, float(np.std(high[sung])) + 1.0
    best = None
    for a in range(0, max(song.bars - PEAK_BARS, 0) + 1):
        here = sung[a:a + PEAK_BARS]
        if here.mean() < 0.5:
            continue
        up = float(np.mean(loud[a:a + PEAK_BARS][here])) - usual_loud
        above = float(np.mean(high[a:a + PEAK_BARS][here])) - usual_high
        mine = (word_bar >= a) & (word_bar < a + PEAK_BARS)
        back = float(again[mine].mean()) if mine.any() else 0.0
        value = up / spread_loud + above / spread_high + back + here.mean() + (0.25 if a % 2 == 0 else 0.0)
        if best is None or value > best[0]:
            level = "at its usual level" if abs(up) < 1 else f"{'loud' if up > 0 else 'soft'} ({up:+.0f} dB on the song's usual)"
            why = [f"voice {level}", f"{above:+.0f} semitones on its usual height"]
            why += ["its words come back"] if back > 0.5 else []
            best = (value, {"from": a + 1, "to": a + 1 + PEAK_BARS, "why": ", ".join(why)})
    return best[1] if best else None


def dips(song) -> list[dict]:
    """``[{"from", "to", "db"}]``: bars that fall ``DIP_DB`` or more under the bars around them."""
    db = _bar_db(song, "mix")
    out: list[dict] = []
    for k in range(1, song.bars - 2):
        around = np.concatenate([db[max(k - DIP_AROUND, 0):k], db[k + 1:k + 1 + DIP_AROUND]])
        under = float(db[k] - np.median(around))
        if under <= -DIP_DB:
            if out and out[-1]["to"] == k + 1:
                out[-1].update(to=k + 2, db=round(min(out[-1]["db"], under), 1))
            else:
                out.append({"from": k + 1, "to": k + 2, "db": round(under, 1)})
    return out


def best_loop(loops: list[dict]) -> dict | None:
    """The singer's loop to build on: two bars, sung again, quiet before its first syllable, ending on a rest."""
    two = [x for x in loops if x["bars"] == 2] or list(loops)
    if not two:
        return None
    tests = (lambda x: len(x["where"]) > 1 and x["clean_start"] and x["clean_end"],
             lambda x: x["clean_start"] and x["clean_end"],
             lambda x: x["clean_start"],
             lambda x: True)
    for k, good in enumerate(tests):
        if found := [x for x in two if good(x)]:
            top = max(found, key=lambda x: (len(x["where"]), x["strength"]))
            why = ("sung again, starts after quiet and ends on a rest", "clean edges but sung only once",
                   "clean start only", "no phrase with clean edges")[k]
            return {**top, "state": "sure" if k == 0 else "unsure", "why": why}
    return None


def _sure_part(figure: dict) -> dict | None:
    """One bar of an unsure figure whose own notes the passes agree on: three notes and two pitches at least."""
    for bar in range(1, figure["bars"] + 1):
        mine = [(n, p[4]) for n, p in zip(figure["notes"], figure["pitches"]) if n[0] == bar]
        if len(mine) >= 3 and len({n[3] for n, _ in mine}) >= 2 and float(np.mean([a for _, a in mine])) >= PART_AGREE:
            return {"what": "part", "of_figure": bar, "bars": [figure["take"][0] + bar - 1, figure["take"][0] + bar],
                    "notes": [[1, *n[1:]] for n, _ in mine],
                    "why": f"bar {bar} of the figure alone: its notes are agreed by {np.mean([a for _, a in mine]):.0%} of the passes"}
    return None


def hook_choice(figure: dict | None, sung: dict | None, loops: list[dict]) -> dict:
    """``{"first", "second", "why", "order"}``: everything the producer may build on, in a fixed order, the sure first. An
    unsure song still ends in something good and never in a made-up tune: the record's own bars as audio with no notes read,
    then the singer's line, then a shorter part of the figure that is sure, then his best loop, then the song's peak."""
    sure = bool(figure) and figure["state"] == "sure"
    alone = bool(figure) and figure["take_voice"] <= PART_VOICE                  # some pass without the singer over it
    order: list[dict] = []
    if sure:
        order.append({"what": "riff", "bars": figure["take"], "why": "the instrument's own figure is sure"})
    elif figure and figure["take_voice"] < RECORD_VOICE:
        order.append({"what": "recording", "bars": figure["take"],
                      "why": "the record's own bars as audio, no notes read: they are free of the singer"})
    if sung:
        order.append({"what": "sung", "bars": [sung["from"], sung["from"] + sung["bars"]], "why": "the singer's own line that returns most"})
    if not sure and alone and (part := _sure_part(figure)):
        order.append(part)
    if loop := best_loop(loops):
        order.append({"what": "loop", "bars": [loop["bar"], loop["bar"] + loop["bars"]], "why": f"the singer's best loop: {loop['why']}"})
    order.append({"what": "peak", "why": "the song's loudest and highest sung passage, as recorded"})
    if sure:
        why = "the instrument's own figure is sure"
    else:
        why = "the instrument figure is not sure: " + "; ".join(figure.get("why") or ["its passes agree too little"]) if figure \
            else "no instrument figure returns three times"
    return {"first": order[0]["what"], "second": order[1]["what"] if len(order) > 1 else "peak", "why": why, "order": order}


# ------------------------------------------------------------------------------------------------- one command
def from_recording(recording: str | Path, out: str | Path, no: str, stems: str | Path | None = None,
                   sections: bool = True) -> Path:
    """A bare recording to a complete song folder ``out/no`` with ``material.txt``. ``stems``: parts already split."""
    from .. import splitter
    from ..booth import deck
    from . import material

    out = Path(out)
    if stems is None:
        split = out / f"{no}-split"
        splitter.mega(Path(recording), split, log=print)
        stems = split / splitter.FOLDER / "mega"
    folder = deck.make(recording, stems, out, no, sections=sections)
    (folder / "material.txt").write_text(material.load(folder).text(), encoding="utf-8")
    return folder


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="djai.lean.producer.reading", description="a recording to a complete song folder")
    ap.add_argument("recording")
    ap.add_argument("out")
    ap.add_argument("no")
    ap.add_argument("--stems", help="folder with the parts, where they are split already")
    ap.add_argument("--no-sections", action="store_true", help="do not hear the words")
    a = ap.parse_args(argv)
    folder = from_recording(a.recording, a.out, a.no, a.stems, not a.no_sections)
    print(json.dumps({"folder": str(folder), "reads": str(folder / "material.txt")}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
