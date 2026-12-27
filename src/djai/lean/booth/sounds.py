"""What a DJ sees on his screen, written as facts (DJAI-565/566): the scratch sounds of a song and its cue points.

``find(folder)`` measures a song folder and keeps ``sounds.json`` in it; ``text(folder)`` is what goes next to the sheet.
Every ``bar`` is a place in the song, bars counted from 1, fine enough for a hundredth of a beat: it goes straight into a
scratch's ``cue_bar`` and a shot's ``from``.

Sounds: single words of the voice (from the heard words, their start moved to the measured attack), single kicks and snares,
stabs of the melody, held notes, single notes of the bass or melody with their pitch, bare voice lines (the rest of the song
at least 12 dB under the voice) and drum breaks (whole bars of drums with the rest 15 dB under). ``before`` is how loud the part still is in the 60 ms before the attack, against the sound
(-30 dB or lower is a clean start; it is also the leak of the separation and the tail of the sound before). ``others`` is the
rest of the song against the sound at that moment, which is what comes with it if the whole song (``"mix"``) is taken.
``note`` is the pitch it rings in, when it has one.

Cue points: starts of sections, drops, breaks, and the last bar without voice before the voice comes.

Limits: the words are a speech model's and can be wrong or half; "kick" and "snare" are told apart by where their energy
lies; nothing tells an MC's shout from another word (DJAI-155: he must not take one). All of it is measured on separated
parts and judged by no ear.

``python -m djai.lean.booth.sounds SONG_FOLDER ...``
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfiltfilt

from . import sections
from .song import BEATS, DeckSong, load

NOTES = ("C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B")
HOP_S, WIN_S = 0.001, 0.004
BEFORE_S = 0.060
RISE_DB, RISE_S = 12.0, 0.015       # an attack climbs this much this fast
FALL_DB = 25.0                      # a sound is over when it stays this far under its peak
QUIET_DB = 30.0                     # a sound this far under the part's loud ones is not offered
CLEAN_DB = -20.0                    # louder than this just before the attack: not a clean start
WORD_S = (0.08, 1.5)
QUOTA = {"word": 5, "kick": 2, "snare": 2, "stab": 2, "held": 1, "note": 2, "bare voice": 2, "drum break": 2}
STRETCHES = ("held", "bare voice", "drum break")      # read over their length: what comes before them does not matter
BARE_DB, BARE_S, BARE_GAP_S = -12.0, 1.5, 0.3
BREAK_DB = -15.0
VERSION = 2                                            # of sounds.json: an older one is measured again
PITCH_CLEAR = 0.6


def _db(x) -> np.ndarray:
    return 20 * np.log10(np.maximum(x, 1e-7))


def _envelope(x: np.ndarray, rate: int) -> np.ndarray:
    """RMS level in dB every millisecond; frame ``k`` is the ``WIN_S`` that starts at ``k`` ms."""
    win = int(WIN_S * rate)
    total = np.concatenate(([0.0], np.cumsum(np.square(x, dtype=np.float64))))
    starts = np.round(np.arange(max(len(x) - win, 0) / (HOP_S * rate)) * HOP_S * rate).astype(int)     # no drift
    return _db(np.sqrt((total[starts + win] - total[starts]) / win))


def _start(env: np.ndarray, top: int, peak: float) -> int:
    """The attack before the loud frame ``top``: after the last quiet frame; where the sound runs on from the one before,
    at the lowest point between them."""
    lo = max(top - 250, 0)
    quiet = np.flatnonzero(env[lo:top] < peak - 20)
    if len(quiet):
        return lo + int(quiet[-1]) + 1
    lo = max(top - 60, 0)
    return lo + int(np.argmin(env[lo:top + 1]))


def _onsets(env: np.ndarray) -> list[int]:
    loud = np.percentile(env, 99.5) if len(env) else -140.0
    back, out, last = int(RISE_S * 1000), [], -1000
    rise = np.zeros(len(env))
    rise[back:] = env[back:] - env[:-back]
    for k in np.flatnonzero((rise >= RISE_DB) & (env > loud - QUIET_DB)):
        if k - last > 80:
            top = k + int(np.argmax(env[k:k + 40]))
            out.append(_start(env, top, env[top]))
        last = k
    return out


def _length(env: np.ndarray, k: int, stop: int) -> int:
    """Frames of the envelope until the sound has been ``FALL_DB`` under its peak for 30 ms, or ``stop``."""
    seg = env[k:stop]
    if not len(seg):
        return 0
    low = seg < seg[:150].max() - FALL_DB
    low[:20] = False
    quiet = np.convolve(low.astype(int), np.ones(30, int), mode="valid")
    hit = np.flatnonzero(quiet == 30)
    return int(hit[0]) if len(hit) else len(seg)


def pitch(x: np.ndarray, rate: int) -> float | None:
    """Fundamental in Hz of a short stretch, 50 to 1500, by autocorrelation; None when it has no clear pitch."""
    x = np.asarray(x, np.float64)[: int(0.25 * rate)]
    x = x - x.mean() if len(x) else x
    if len(x) < int(0.04 * rate) or not np.any(x):
        return None
    n = 1 << int(np.ceil(np.log2(2 * len(x))))
    r = np.fft.irfft(np.abs(np.fft.rfft(x, n)) ** 2, n)[: len(x)]
    lo, hi = int(rate / 1500), min(int(rate / 50), len(x) // 2)
    norm = r[lo:hi] / (r[0] * (1 - np.arange(lo, hi) / len(x)) + 1e-12)          # fewer samples overlap at longer lags
    if not len(norm) or norm.max() < PITCH_CLEAR:
        return None
    for i in range(1, len(norm) - 1):               # the first peak nearly as high as the best: not an octave below
        if norm[i] >= 0.9 * norm.max() and norm[i] >= norm[i - 1] and norm[i] >= norm[i + 1]:
            a, b, c = norm[i - 1: i + 2]
            return rate / (lo + i + 0.5 * (a - c) / (a - 2 * b + c - 1e-12))
    return None


def note_name(hz: float | None) -> str | None:
    if not hz:
        return None
    midi = int(round(69 + 12 * np.log2(hz / 440.0)))
    return f"{NOTES[midi % 12]}{midi // 12 - 1}"


def heard_words(folder: Path) -> list[dict]:
    """The words of a song folder, in seconds of the voice part: ``words.json``, else what was heard when the folder was made
    (``work/words_*`` and ``gaps_*``)."""
    if (words := sections.words_of(folder)) is not None:
        return sorted(words, key=lambda w: w["start"])
    out = []
    for path in sorted((folder / "work").glob("*.json")):
        if not path.name.startswith(("words_", "gaps_")):
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        out += [w for group in (data.values() if isinstance(data, dict) else [data]) for w in group]
    return sorted(out, key=lambda w: w["start"])


class _Part:
    def __init__(self, song: DeckSong, stem: str):
        self.x = song.read(stem, 0, len(song.audio["mix"])).mean(axis=1)
        self.env = _envelope(self.x, song.rate)
        self.loud = float(np.percentile(self.env, 99.5)) if len(self.env) else -140.0


def _describe(song: DeckSong, part: _Part, rest: np.ndarray, k: int, frames: int) -> dict | None:
    """One sound that starts at envelope frame ``k`` and lasts ``frames``; None before beat 1 or when too faint."""
    rate = song.rate
    a, n = int(k * HOP_S * rate), int(frames * HOP_S * rate)
    bar = 1 + (a - song.beat0) / (BEATS * 60.0 * rate / song.bpm)
    if n <= 0 or bar < 1 or bar >= song.bars + 1:
        return None
    peak = float(part.env[k:k + min(frames, 150)].max())
    if peak < part.loud - QUIET_DB:
        return None
    before = part.env[max(k - int(BEFORE_S * 1000), 0):max(k - int(WIN_S * 1000), 0)]
    level = _db(np.sqrt(np.mean(np.square(part.x[a:a + n], dtype=np.float64))))
    others = _db(np.sqrt(np.mean(np.square(rest[a:a + n], dtype=np.float64))))
    return {"bar": round(float(bar), 4), "beats": round(n * song.bpm / 60.0 / rate, 2),
            "before_db": round(float(before.max() - peak)) if len(before) else -60,
            "others_db": round(float(others - level)), "note": note_name(pitch(part.x[a + int(0.01 * rate):a + n], rate))}


def _word_sounds(song: DeckSong, part: _Part, rest: np.ndarray, words: list[dict]) -> list[dict]:
    out, onsets = [], np.asarray(_onsets(part.env))
    for w in words:
        k, end = int(w["start"] * 1000), int(w["end"] * 1000)
        if k >= len(part.env) - 20 or not WORD_S[0] <= w["end"] - w["start"] <= WORD_S[1]:
            continue
        near = onsets[(onsets >= k - 150) & (onsets <= k + 150)] if len(onsets) else onsets
        if not len(near):
            continue                      # no attack where the model puts the word: it runs on from what came before
        k = int(near[np.argmin(np.abs(near - k))])
        found = _describe(song, part, rest, k, _length(part.env, k, max(end + 80, k + 80)))
        if found:
            out.append({"kind": "word", "part": "voice", "word": w["word"].strip(" .,!?\"'"), "sure": w.get("p"), **found})
    return out


def _drum_sounds(song: DeckSong, part: _Part, rest: np.ndarray) -> list[dict]:
    low = sosfiltfilt(butter(4, 150, "low", fs=song.rate, output="sos"), part.x)
    body = sosfiltfilt(butter(4, (150, 5000), "band", fs=song.rate, output="sos"), part.x)
    onsets, out = _onsets(part.env), []
    for k, after in zip(onsets, [*onsets[1:], len(part.env)]):
        a, b = int(k * HOP_S * song.rate), int((k * HOP_S + 0.06) * song.rate)
        total = float(np.sum(part.x[a:b] ** 2)) + 1e-12
        bottom, middle = float(np.sum(low[a:b] ** 2)) / total, float(np.sum(body[a:b] ** 2)) / total
        kind = "kick" if bottom > 0.6 else "snare" if middle > 0.1 and bottom < 0.4 else None      # a hat lies higher
        found = kind and _describe(song, part, rest, k, _length(part.env, k, min(after, k + 600)))
        if found:
            out.append({"kind": kind, "part": "drums", **found})
    return out


def _stabs(song: DeckSong, part: _Part, rest: np.ndarray) -> list[dict]:
    onsets, out, longest = _onsets(part.env), [], int(1.5 * 60000 / song.bpm)
    for k, after in zip(onsets, [*onsets[1:], len(part.env)]):
        frames = _length(part.env, k, after)
        found = 80 <= frames <= longest and _describe(song, part, rest, k, frames)
        if found:
            out.append({"kind": "stab", "part": "melody", **found})
    return out


def _held(song: DeckSong, part: _Part, rest: np.ndarray, word: str) -> list[dict]:
    """Stretches of a beat or longer on one note."""
    step = 0.05
    n, beat = int(step * song.rate), 60.0 / song.bpm
    notes = []
    for k in range(len(part.x) // n):
        piece = part.x[k * n:(k + 2) * n]
        loud = part.env[min(int(k * step * 1000), len(part.env) - 1)] > part.loud - 20
        notes.append(note_name(pitch(piece, song.rate)) if loud else None)
    out, first, onsets = [], 0, np.asarray(_onsets(part.env))
    for k in range(1, len(notes) + 1):
        if k < len(notes) and notes[k] == notes[first]:
            continue
        if notes[first] and (k - first) * step >= beat:
            begin = int(first * step * 1000)
            near = onsets[np.abs(onsets - begin) <= 150] if len(onsets) else onsets
            if len(near):                       # where the note was struck, not where its first window began
                begin = int(near[np.argmin(np.abs(near - begin))])
            found = _describe(song, part, rest, begin, int((k - first) * step * 1000))
            if found:
                out.append({"kind": "held", "part": word, **found, "note": notes[first]})
        first = k
    return out


def _notes(song: DeckSong, part: _Part, rest: np.ndarray, word: str) -> list[dict]:
    """Single notes with a pitch, a quarter beat to four beats long: what a tune can be played from."""
    onsets, out = _onsets(part.env), []
    for k, after in zip(onsets, [*onsets[1:], len(part.env)]):
        frames = _length(part.env, k, min(after, k + int(4 * 60000 / song.bpm)))
        found = frames >= int(0.25 * 60000 / song.bpm) and _describe(song, part, rest, k, frames)
        if found and found["note"]:
            out.append({"kind": "note", "part": word, **found})
    return out


def _bare_voice(song: DeckSong, part: _Part, rest: np.ndarray) -> list[dict]:
    """Lines the voice has almost to itself."""
    n = int(0.1 * song.rate)
    count = len(part.x) // n
    voice, other = (np.sqrt(np.mean(np.square(x[:count * n].reshape(count, n), dtype=np.float64), axis=1))
                    for x in (part.x, rest))
    bare = (_db(voice) > part.loud - 20) & (_db(other) - _db(voice) <= BARE_DB)
    runs, start, gap = [], None, 0
    for i, on in enumerate([*bare, *[False] * 10]):
        if on:
            start, gap = i if start is None else start, 0
        elif start is not None:
            gap += 1
            if gap > BARE_GAP_S / 0.1:
                runs.append((start, i - gap + 1))
                start = None
    out = []
    for a, b in runs:
        if (b - a) * 0.1 >= BARE_S and (found := _describe(song, part, rest, a * 100, (b - a) * 100)):
            out.append({"kind": "bare voice", "part": "voice", **found, "note": None})
    return out


def _drum_breaks(song: DeckSong, part: _Part, rest: np.ndarray) -> list[dict]:
    """Whole bars in which the drums play nearly alone, neighbours joined."""
    edges = [int(round(song.at(1 + k))) for k in range(song.bars + 1)]
    power = np.array([[_db(np.sqrt(np.mean(np.square(x[max(a, 0):b], dtype=np.float64)) + 1e-14))
                       for x in (part.x, rest)] for a, b in zip(edges, edges[1:])])
    if not len(power):
        return []
    alone = (power[:, 0] > np.percentile(power[:, 0], 90) - 6) & (power[:, 1] - power[:, 0] <= BREAK_DB)
    out, first = [], None
    for k, on in enumerate([*alone, False]):
        if on and first is None:
            first = k
        elif not on and first is not None:
            out.append({"kind": "drum break", "part": "drums", "bar": float(first + 1), "beats": float((k - first) * BEATS),
                        "before_db": -60, "note": None,
                        "others_db": round(float(power[first:k, 1].mean() - power[first:k, 0].mean()))})
            first = None
    return out


def _best(sounds: list[dict]) -> list[dict]:
    """A few of each kind, the cleanest start first; of the same word only one."""
    out, taken, words = [], dict.fromkeys(QUOTA, 0), set()

    def worth(s):       # cleaner before, surer word, a length the hand can work; a stretch: best separated, then longest
        if s["kind"] in STRETCHES[1:]:
            return s["others_db"] - s["beats"]
        return (s["before_db"] - 10 * (s.get("sure") or 0.5) + 5 * (s["kind"] == "word" and s["beats"] < 0.3))

    for s in sorted((s for s in sounds if s["before_db"] <= CLEAN_DB or s["kind"] in STRETCHES), key=worth):
        if taken[s["kind"]] >= QUOTA[s["kind"]] or (s["kind"] == "word" and s["word"].lower() in words):
            continue
        taken[s["kind"]] += 1
        words.add(s.get("word", "").lower())
        out.append(s)
    return out


def cues(record: dict, sheet: dict | None) -> list[dict]:
    """``{bar, what}`` in order. Drops, breaks and voice entries are read from the sheet's bar levels."""
    out = [{"bar": int(s["start_bar"]) + 1, "what": f"{s['label']} starts"} for s in record.get("sections") or []]
    if sheet:
        steps = sheet["steps"]
        beat = [steps["drums"][k] + steps["bass"][k] for k in range(len(steps["drums"]))]
        sung = [s.count("x") >= 2 for s in sheet["sung"]]
        for k in range(1, len(beat)):
            if beat[k] >= 12 and beat[k - 1] <= 8:
                out.append({"bar": k + 1, "what": "drop: drums and bass come in"})
            if beat[k] <= 6 and beat[k - 1] >= 12:
                out.append({"bar": k + 1, "what": "break: drums and bass leave"})
            if sung[k] and not sung[k - 1] and (k < 2 or not sung[k - 2]):
                out.append({"bar": k, "what": "last bar without voice before it comes"})
    return sorted(out, key=lambda c: c["bar"])


def find(folder: str | Path) -> dict:
    """``{grid, sounds, cues}`` of a song folder, measured and kept in ``sounds.json``."""
    folder = Path(folder)
    record = json.loads((folder / "song.json").read_text(encoding="utf-8"))
    grid = [record["bpm"], record["beat0"], record["bars"]]
    song = load(folder)
    parts = {name: _Part(song, name) for name in ("drums", "bass", "vocals", "other")}
    mix = song.read("mix", 0, len(song.audio["mix"])).mean(axis=1)

    def rest(name):
        return mix - parts[name].x

    found = (_word_sounds(song, parts["vocals"], rest("vocals"), heard_words(folder))
             + _drum_sounds(song, parts["drums"], rest("drums")) + _stabs(song, parts["other"], rest("other"))
             + _held(song, parts["vocals"], rest("vocals"), "voice") + _held(song, parts["other"], rest("other"), "melody")
             + _notes(song, parts["bass"], rest("bass"), "bass") + _notes(song, parts["other"], rest("other"), "melody")
             + _bare_voice(song, parts["vocals"], rest("vocals")) + _drum_breaks(song, parts["drums"], rest("drums")))
    sheet_file = folder / "sheet.json"
    sheet = json.loads(sheet_file.read_text(encoding="utf-8")) if sheet_file.is_file() else None
    out = {"no": record["no"], "version": VERSION, "grid": grid, "sounds": _best(found), "cues": cues(record, sheet)}
    (folder / "sounds.json").write_text(json.dumps(out), encoding="utf-8")
    return out


def _place(bar: float) -> str:
    beat = (bar - int(bar)) * BEATS + 1
    return f"bar {bar:.4f} (bar {int(bar)} beat {beat:.2f})"


def text(folder: str | Path) -> str:
    """The list as he reads it. Measured afresh when there is none yet or the grid has been put right since."""
    folder = Path(folder)
    record = json.loads((folder / "song.json").read_text(encoding="utf-8"))
    try:
        kept = json.loads((folder / "sounds.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        kept = None
    if not kept or kept.get("version") != VERSION or kept["grid"] != [record["bpm"], record["beat0"], record["bars"]]:
        kept = find(folder)
    lines = [f'SCRATCH SOUNDS OF SONG {kept["no"]}, best first in each kind ("bar" goes into cue_bar or shots from; "part" too)']
    for s in kept["sounds"]:
        name = f' "{s["word"]}"' if s.get("word") else ""
        lines.append(f"{s['kind']}{name}: part {s['part']}, {_place(s['bar'])}, {s['beats']:g} beats, {s['before_db']} dB before, "
                     f"rest of song {s['others_db']:+d} dB" + (f", rings {s['note']}" if s.get("note") else ""))
    if missing := [k for k in QUOTA if k not in {s["kind"] for s in kept["sounds"]}]:
        lines.append(f"looked for and not found clean enough: {', '.join(missing)}")
    if kept["cues"]:
        lines.append("CUE POINTS: " + "; ".join(f"bar {c['bar']} {c['what']}" for c in kept["cues"]))
    return "\n".join(lines)


def main(argv=None) -> None:
    import argparse
    import logging

    ap = argparse.ArgumentParser(prog="djai.lean.booth.sounds")
    ap.add_argument("folders", nargs="+")
    for folder in ap.parse_args(argv).folders:
        found = find(folder)
        logging.getLogger(__name__).warning("song %s: %d sounds, %d cue points", found["no"], len(found["sounds"]),
                                            len(found["cues"]))


if __name__ == "__main__":
    main()
