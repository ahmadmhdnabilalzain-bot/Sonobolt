"""What a remix keeps, so that the song is still the song (DJAI-683): its instrument hook, the singer's loops, its lyrics.

* ``figure``: the instrument figure that returns most where nobody sings or under the choruses. Bars are held against each
  other by which pitches START in which sixteenth. The notes are read by agreement over all returns (the middle of them),
  so a fill or a leftover of the voice in one pass does not count. With it: rhythm, range, how far the passes agree, and
  the bars where the recording itself is cleanest to take.
* ``loops``: every 1, 2 and 4 bar sung phrase ranked as a loop: how often it returns (by sound), clean start and end (a
  start may lie up to a beat before the bar line), strength, how much of it sits on the chords of the hook. Faint sound in
  the voice part (maybe a leftover of another part) ranks last and is never "sure".
* ``lyric_map`` and ``kept``: the distinct lines with their places, so a plan can count what share it keeps. By the words;
  by sound where none are known, and it says which.
* ``block_sections``: sections from the levels, where no words name any.

Bars are the song's, from 1, fractions allowed; ``to`` is never included. Every ``state`` is "sure" or "unsure"; the numbers
behind it are heuristics, not probabilities, and nothing here was judged by ear.

**Limits.** Sound likeness reads the splitter's parts with their leftovers. The figure is one line: of a chord stab it gives
the strongest pitch. A figure under a singer is read only where its passes without one are too few. Whether words "make
sense alone" is not read here: a loop is marked where it starts and ends at a breath, the words are given to judge.
"""
from __future__ import annotations

import difflib
import re

import numpy as np
from scipy.ndimage import median_filter
from scipy.signal import find_peaks

from ..booth.song import BEATS
from . import reading, tunes
from .score import midi as midi_of

SR, HOP = 22050, 512
STEPS = BEATS * 4
PARTS = (("melody", "other", 48, 4), ("bass", "bass", 24, 3))       # name, stem, lowest MIDI, octaves read
PHASES = (-0.45, -0.25, -0.05)                                        # where a sixteenth's bin begins, in sixteenths
PER_OCTAVE = 36
QUIET_BAR = 0.15            # a bar with less voice than this share is one where nobody sings
SAME_FIGURE = 0.55          # cosine of what starts when: on a real song the true repeats lie over 97 of 100 other pairs
FIGURE_RETURNS = 3
SURE_RETURNS, SURE_ALIKE, SURE_AGREE = 4, 0.6, 0.7
CANDIDATES, ALONE = 6, 3    # passages of each part whose notes are read before one is chosen, and of those free of singing
ONSET_SHARE = 0.25          # of the strong starts: a weaker one is no note
NOTE_AGREE = 0.4            # a note fewer passes agree on is left out
SAME_SOUND = 0.65           # of the voice's spectrum step by step: on a real song 99 of 100 unrelated bar pairs lie under 0.6
LOOP_COVER = 0.35
FAINT = 0.05                # strength of a phrase 5 dB and more under the usual singing: maybe a leftover of another part
VOICE_UNDER_DB, VOICE_FLOOR_DB = 24.0, -55.0
BREATH_S = 0.3
KEPT_COVER = 0.8
SAME_WORDS = 0.75
TOP_LOOPS, TOP_WHOLE = 6, 4   # the best loops of a length, and beside them whole phrases that may be sung only once
BLOCK_BARS = 8


# ------------------------------------------------------------------------------------------------- the song's grid
def _mono(song, part: str, rate: int = SR) -> np.ndarray:
    import librosa

    x = song.read(part, 0, len(song.audio[part] if part in song.audio else song.audio["mix"])).mean(axis=1)
    return librosa.resample(x, orig_sr=song.rate, target_sr=rate, res_type="soxr_hq")


def _edges(song, seconds_a_frame: float, frames: int, shift: float = 0.0) -> np.ndarray:
    """Frame at the start of every sixteenth of the song, one more for the end; ``shift`` in sixteenths."""
    beat0, step = song.beat0 / song.rate, 60.0 / song.bpm / 4
    at = (beat0 + (np.arange(song.bars * STEPS + 1) + shift) * step) / seconds_a_frame
    return np.clip(np.round(at).astype(int), 0, frames)


def _per_step(x: np.ndarray, edges: np.ndarray, how=np.mean) -> np.ndarray:
    """``(rows, frames)`` -> ``(rows, sixteenths)``."""
    last = x.shape[1] - 1
    return np.stack([how(x[:, min(a, last):max(b, min(a, last) + 1)], axis=1) for a, b in zip(edges[:-1], edges[1:])], axis=1)


def _voice_levels(song) -> tuple[np.ndarray, float]:
    """``(dB every 10 ms of the voice part, the level under which it is not singing)``."""
    x = song.read("vocals", 0, len(song.audio["vocals"])).mean(axis=1)
    hop = song.rate // 100
    n = len(x) // hop
    db = 10 * np.log10((x[:n * hop].reshape(n, hop).astype(np.float64) ** 2).mean(1) + 1e-12)
    heard = db[db > VOICE_FLOOR_DB]
    return db, max(float(np.percentile(heard, 95)) - VOICE_UNDER_DB, VOICE_FLOOR_DB) if len(heard) else 0.0


def _voice_bars(song) -> np.ndarray:
    """Share of each bar in which the voice part sounds."""
    db, gate = _voice_levels(song)
    on = (db > gate).astype(float)[None]
    return _per_step(on, _edges(song, 0.01, len(db)))[0].reshape(song.bars, STEPS).mean(axis=1)


def _in_chorus(bar: int, sections: list[dict]) -> bool:
    return any(s["kind"] in ("chorus", "drop") and s["from"] <= bar + 1 < s["to"] for s in sections)


# ------------------------------------------------------------------------------------------------- the instrument's hook
def _spectra(song, stem: str, low: int, octaves: int) -> tuple[np.ndarray, list[np.ndarray]]:
    """Per sixteenth: ``(level of every third of a semitone, [how much of it starts there, one for each of PHASES])``."""
    import librosa

    x = _mono(song, stem)
    c = np.abs(librosa.cqt(x, sr=SR, hop_length=HOP, fmin=librosa.midi_to_hz(low), n_bins=PER_OCTAVE * octaves,
                           bins_per_octave=PER_OCTAVE, tuning=0.0))
    c = np.log1p(c / (np.percentile(c, 99) + 1e-9) * 20)
    rise = np.maximum(c - np.concatenate([c[:, :1], c[:, :-1]], axis=1), 0)
    # a note may start before its sixteenth, and a player or a grid a few ms off puts it on a bin's edge, where passes of
    # one figure fall to different sides: the starts are gathered three times, each bin a little earlier
    return (_per_step(c, _edges(song, HOP / SR, c.shape[1])),
            [_per_step(rise, _edges(song, HOP / SR, c.shape[1], shift), np.sum) for shift in PHASES])


def _windows(chroma: np.ndarray, bars: int, length: int) -> np.ndarray:
    """One unit vector a starting bar: what starts when over ``length`` bars; zeros where next to nothing starts."""
    x = np.stack([chroma[:, s * STEPS:(s + length) * STEPS].ravel() for s in range(bars - length + 1)])
    size = np.linalg.norm(x, axis=1)
    loud = np.percentile(np.linalg.norm(chroma, axis=0), 95) + 1e-9
    return x * ((size > 0.5 * loud * np.sqrt(2 * length)) / (size + 1e-9))[:, None]


def _repeats(sim: np.ndarray, s: int, length: int, same: float) -> list[int]:
    """Bars where passage ``s`` comes, itself included, none overlapping: the most alike are taken first."""
    out = [s]
    for j in np.argsort(-sim[s], kind="stable"):
        if sim[s, j] < same:
            break
        if all(abs(int(j) - k) >= length for k in out):
            out.append(int(j))
    return sorted(out)


def _candidates(chroma: np.ndarray, quiet: np.ndarray, chorus: np.ndarray, sections: list[dict]) -> list[dict]:
    """The passages that return most, the best first, no two on the same ground."""
    bars = len(quiet)
    found = []
    for length in (1, 2, 4):
        if bars < length * FIGURE_RETURNS:
            continue
        x = _windows(chroma, bars, length)
        sim = x @ x.T
        counts = np.array([(quiet | chorus)[s:s + length].mean() for s in range(bars - length + 1)])
        for s in range(bars - length + 1):
            if counts[s] < 1 or not x[s].any():
                continue
            where = _repeats(sim, s, length, SAME_FIGURE)
            if len(where) < FIGURE_RETURNS or sum(counts[w] for w in where) < 2:
                continue
            begins = max((sec["from"] for sec in sections if sec["from"] <= s + 1), default=1)
            alike = float(np.mean([sim[s, w] for w in where if w != s]))
            # returns under singing count half (a booth's section names are often wrong there); a longer figure must
            # explain a tenth more than a shorter one, and how alike the passes are weighs twice
            held = sum(1.0 if counts[w] >= 1 else 0.5 for w in where)
            key = (held * length * (1.0 - 0.1 * np.log2(length)) * alike ** 2, (s + 1 - begins) % length == 0, -s)
            found.append({"key": key, "start": s, "bars": length, "where": where, "alike": alike})
    # the most returning, and beside them the most returning of those that start where nobody sings: there the tune
    # stands alone and is read from the instruments themselves
    out: list[dict] = []
    ranked = sorted(found, key=lambda c: c["key"], reverse=True)
    for most, pool in ((CANDIDATES, ranked), (ALONE, [c for c in ranked if quiet[c["start"]:c["start"] + c["bars"]].all()])):
        taken = 0
        for c in pool:
            ground = {w + k for w in c["where"] for k in range(c["bars"])}
            if all(len(ground & g["ground"]) < 0.5 * len(ground) for g in out):
                out.append({**c, "ground": ground})
                taken += 1
            if taken == most:
                break
    return out


def carries(different: int, alike: float) -> bool:
    """A tune has three notes, or else its passes match closely: two notes that barely match are no figure."""
    return different >= 3 or alike >= 0.7


def _pitch_of(starts: np.ndarray, low: int) -> float | None:
    """The MIDI pitch that starts most strongly in one sixteenth (its overtones counted for it)."""
    n = len(starts)
    salience = starts.copy()
    for h, weight in ((2, 0.7), (3, 0.5), (4, 0.35)):
        shift = int(round(PER_OCTAVE * np.log2(h)))
        salience[:n - shift] += weight * starts[shift:]
    salience[starts < 0.3 * starts.max()] = 0.0                  # an overtone's place without a sound of its own is none
    k = int(salience.argmax())
    if salience[k] <= 0:
        return None
    off = 0.0
    if 0 < k < n - 1:
        left, mid, right = starts[k - 1:k + 2]
        off = float(np.clip(0.5 * (left - right) / (left - 2 * mid + right - 1e-9), -0.5, 0.5))
    return low + (k + off) * 12 / PER_OCTAVE


def gathered(pitches: list[float]) -> list[float]:
    """Each note in the octave nearest the middle one when it lies more than a fifth off: overtones make octaves unsure."""
    middle = float(np.median(pitches))
    return [p - 12 * np.round((p - middle) / 12) if abs(p - middle) > 7 else p for p in pitches]


def _consensus(level: np.ndarray, starts: np.ndarray, takes: list[int], length: int, low: int) -> list[list]:
    """``[step from 0, sixteenths long, MIDI, share of passes that agree, level]`` of the middle of the passes."""
    size = length * STEPS
    s = np.stack([starts[:, t * STEPS:t * STEPS + size] for t in takes])
    each = np.stack([level[:, t * STEPS:t * STEPS + size] for t in takes])
    c = np.median(each, axis=0)
    middle = np.median(s, axis=0)
    flux = middle.sum(axis=0)
    if flux.max() <= 0:
        return []
    strong = ONSET_SHARE * np.percentile(flux, 95)
    around = np.concatenate([[flux[-1]], flux, [flux[0]]])            # it is a loop: its ends are neighbours
    onsets = [k for k in range(size) if flux[k] > strong and flux[k] >= around[k] and flux[k] >= 0.6 * around[k + 2]]
    out = []
    for i, k in enumerate(onsets):
        # the pitch is read on what sounds at the start: the attack itself is smeared over its neighbours
        pitch = _pitch_of(c[:, k], low)
        if pitch is None:
            continue
        agree = [p is not None and abs((p - pitch + 6) % 12 - 6) <= 0.6 for p in (_pitch_of(x[:, k], low) for x in each)]
        b = int(round((pitch - low) * PER_OCTAVE / 12))
        end = onsets[i + 1] if i + 1 < len(onsets) else size
        held = next((j for j in range(k + 1, end) if c[max(b - 1, 0):b + 2, j].max() < 0.5 * c[max(b - 1, 0):b + 2, k].max()), end)
        if np.mean(agree) >= NOTE_AGREE:
            out.append([k, held - k, pitch, float(np.mean(agree)), float(flux[k])])
    return out


def _stroked(song, stem: str, low: int, octaves: int, takes: list[int], length: int) -> list[list]:
    """``[sixteenths from the start, long, MIDI, share of passes that agree, rise]``: the notes where the recording is
    struck, on the strokes its passes agree on (so the song's swing stays), each pitch by the passes' majority after it."""
    import librosa

    bar_s = BEATS * 60.0 / song.bpm
    step_ms, size_ms = 15000.0 / song.bpm, int(round(length * bar_s * 1000))
    lead = 20                                                           # ms before the bar: an early stroke counts
    x = song.read(stem, 0, len(song.audio[stem])).mean(axis=1)
    curve = reading.stroke_curve(x, song.rate, 200, 6000)
    starts = [1000.0 * song.beat0 / song.rate + w * bar_s * 1000 for w in takes]
    rows = []
    for t in starts:
        a = int(round(t)) - lead
        piece = curve[max(a, 0):max(a + size_ms + lead, 0)]
        rows.append(np.pad(piece, (max(-a, 0), max(size_ms + lead - max(-a, 0) - len(piece), 0)))[:size_ms + lead])
    middle = np.median(np.stack(rows), axis=0)
    if middle.max() <= 0:
        return []
    at, _ = find_peaks(middle, height=max(3.0, 0.15 * middle.max()), distance=int(0.45 * step_ms))
    times = [(int(k) - lead, float(middle[k])) for k in at if int(k) - lead < size_ms - 0.3 * step_ms]
    if len(times) < 2:
        return []
    low_x = _mono(song, stem)
    c = np.abs(librosa.cqt(low_x, sr=SR, hop_length=HOP, fmin=librosa.midi_to_hz(low), n_bins=PER_OCTAVE * octaves,
                           bins_per_octave=PER_OCTAVE, tuning=0.0))
    c = np.log1p(c / (np.percentile(c, 99) + 1e-9) * 20)

    def heard(ms: float, until: float) -> float | None:
        a, b = (int(round(v / 1000 * SR / HOP)) for v in (ms + 30, max(min(until, ms + 180), ms + 60)))
        return _pitch_of(c[:, a:max(b, a + 1)].mean(axis=1), low) if 0 <= a < c.shape[1] else None

    out: list[list] = []
    strongest = max(rise for _, rise in times)
    for i, (rel, rise) in enumerate(times):
        until = times[i + 1][0] if i + 1 < len(times) else size_ms
        pitches = [p for t in starts if (p := heard(t + rel, t + until)) is not None]
        if not pitches:
            continue
        classes = [int(round(p)) % 12 for p in pitches]
        most = max(sorted(set(classes)), key=classes.count)
        agreeing = [p for p, k in zip(pitches, classes) if k == most]
        pitch, agree = float(np.median(agreeing)), len(agreeing) / len(starts)
        if out and rise < 0.3 * strongest and int(round(out[-1][2])) % 12 == most:
            continue                                                    # a weak stroke on the same pitch: it is held
        if agree >= NOTE_AGREE:
            out.append([max(rel, 0) / step_ms, 0.0, pitch, agree, rise])
    for i, note in enumerate(out):
        note[1] = (out[i + 1][0] if i + 1 < len(out) else length * STEPS) - note[0]
    return out


def placed(sixteenth: float) -> tuple[int, float]:
    """``(bar from 1, step 1 to 16.99)`` of a place counted in sixteenths; rounded first, so no step reads 17."""
    bar, step = divmod(round(float(sixteenth), 2), STEPS)
    return int(bar) + 1, round(step + 1, 2)


def figure(song, sections: list[dict], cents: float, degrees: list[int]) -> dict | None:
    """The instrument figure the song is known by; None where nothing returns. See the module note."""
    voice = _voice_bars(song)
    quiet = voice < QUIET_BAR
    chorus = np.array([_in_chorus(k, sections) for k in range(song.bars)])
    best = None
    for name, stem, low, octaves in PARTS:
        if name == "bass" and best is not None:          # a bass line repeats in any song: asked only where no melody is
            break
        level, phases = _spectra(song, stem, low, octaves)
        pool = []
        for starts in phases:
            # what starts on every pitch at once is a drum left in the part, not a note
            starts = np.maximum(starts - np.median(starts, axis=0, keepdims=True), 0)
            chroma = starts.reshape(octaves, PER_OCTAVE, -1).sum(axis=0).reshape(12, PER_OCTAVE // 12, -1).sum(axis=1)
            # the middle of the sixteenths around is taken off: a hiss or a swell that starts everywhere says nothing
            chroma = np.maximum(chroma - median_filter(chroma, size=(1, 9)), 0)
            pool += [(found, starts) for found in _candidates(chroma, quiet, chorus, sections)]
        for found, starts in pool:
            length, where = found["bars"], found["where"]
            clear = [w for w in where if quiet[w:w + length].all()]
            notes = _consensus(level, starts, clear if len(clear) >= SURE_RETURNS else where, length, low)
            different = len({int(round(n[2])) % 12 for n in notes})
            if len(notes) < 2 or different < 2 or not carries(different, found["alike"]):
                continue
            agree = float(np.mean([n[3] for n in notes]))
            # a line is richer than a pulse on one or two notes; passes under the singer may be his leftover
            value = found["key"][0] * min(different, 4) / 4 * agree * (0.5 + 0.5 * len(clear) / len(where))
            if best is None or value > best["value"]:
                best = {**found, "value": value, "notes": notes, "agree": agree, "part": name, "clear": clear, "different": different,
                        "read": (stem, low, octaves)}
    if best is None:
        return None
    length, where, notes, clear = best["bars"], best["where"], best["notes"], best["clear"]
    if best["part"] == "melody":
        struck = _stroked(song, *best["read"], clear if len(clear) >= SURE_RETURNS else where, length)
        # the strokes are used when they hear as much of a line as the sixteenths did, and agree as well
        if len(struck) >= 2 and len({int(round(n[2])) % 12 for n in struck}) >= best["different"] - 1:
            notes = struck
            best["agree"] = float(np.mean([n[3] for n in struck]))
    # the pass with the least singing over it, and of those the fullest: an intro's thin telling is not what a drop lifts
    mix = reading._bar_db(song, "mix")
    take = min(clear or where, key=lambda w: (round(float(voice[w:w + length].mean()), 2), -round(float(np.nanmean(mix[w:w + length]))), w))
    # a bass line that returns is what bass lines do: it is never called the song's hook on this evidence alone
    # with the singer over every pass it may be his leftover that returns: two passes without him are asked
    sure = (best["part"] == "melody" and len(where) >= SURE_RETURNS and len(clear) >= 2 and best["alike"] >= SURE_ALIKE
            and best["agree"] >= SURE_AGREE and best["different"] >= 3)
    why = [text for failed, text in (
        (best["part"] != "melody", "only the bass repeats a figure"), (len(where) < SURE_RETURNS, f"it comes back only {len(where)} times"),
        (len(clear) < 2, "every pass but one lies under singing"), (best["alike"] < SURE_ALIKE, f"its passes are only {best['alike']:.0%} alike"),
        (best["agree"] < SURE_AGREE, f"only {best['agree']:.0%} of the passes agree on the notes"), (best["different"] < 3, "fewer than three notes"),
    ) if failed]
    loud = max(n[4] for n in notes)
    own = gathered([n[2] - cents / 100 for n in notes])
    made = [[*placed(k), round(held, 2), tunes.named(tunes.snapped(p, degrees)), round(0.5 + 0.45 * f / loud, 2)]
            for (k, held, _, _, f), p in zip(notes, own)]
    ordered = sorted(made, key=lambda n: midi_of(n[3]))
    return {"state": "sure" if sure else "unsure", "why": [] if sure else why, "part": best["part"], "bars": length, "where": [w + 1 for w in where],
            "alike": round(best["alike"], 2), "agree": round(best["agree"], 2), "notes": made,
            "raw": [[n[0], n[1], n[2], tunes.named(p), n[4]] for n, p in zip(made, own)],
            "pitches": [[n[0], n[1], n[2], round(p, 2), round(x[3], 2)] for n, x, p in zip(made, notes, own)],
            "rhythm": "".join("x" if any(int(round(n[0])) == k for n in notes) else "." for k in range(length * STEPS)),
            "range": [ordered[0][3], ordered[-1][3]], "take": [take + 1, take + 1 + length],
            "take_voice": round(float(voice[take:take + length].mean()), 2), "under_voice": len(where) - len(clear)}


# ------------------------------------------------------------------------------------------------- the singer
def _voice_steps(song, shift: float = 0.0) -> tuple[np.ndarray, np.ndarray]:
    """Per sixteenth of the voice: ``(unit spectrum of 40 bands, whether it sounds there)``; ``shift`` in sixteenths."""
    import librosa

    mel = np.log10(librosa.feature.melspectrogram(y=_mono(song, "vocals"), sr=SR, n_fft=2048, hop_length=HOP, n_mels=40,
                                                  fmin=100, fmax=8000) + 1e-6)
    db, gate = _voice_levels(song)
    on = _per_step((db > gate).astype(float)[None], _edges(song, 0.01, len(db), shift))[0] >= 0.4
    x = _per_step(mel, _edges(song, HOP / SR, mel.shape[1], shift))
    x = x - (x[:, on].mean(axis=1, keepdims=True) if on.any() else 0)
    return (x / (np.linalg.norm(x, axis=0, keepdims=True) + 1e-9) * on).astype(np.float32), on


def _sound_alike(x: np.ndarray, on: np.ndarray, a: int, b: int, n: int) -> float:
    """How alike the voice is over ``n`` sixteenths from ``a`` and from ``b``, a sixteenth of slack."""
    best = 0.0
    for slip in (0, -1, 1):
        j = b + slip
        if j < 0 or j + n > len(on):
            continue
        either = int((on[a:a + n] | on[j:j + n]).sum())
        if either >= 3:
            best = max(best, float((x[:, a:a + n] * x[:, j:j + n]).sum() / either))
    return best


def _places(x, on, start: int, n: int, bars: int) -> tuple[list[int], list[float]]:
    """Bars (from 0) whose passage at the same offset sounds like the one at sixteenth ``start``, and how alike."""
    offset = start - int(round(start / STEPS)) * STEPS
    scores = []
    for j in range(bars):
        b = j * STEPS + offset
        if b >= 0 and b + n <= len(on) and abs(b - start) >= n and (s := _sound_alike(x, on, start, b, n)) >= SAME_SOUND:
            scores.append((s, j, b))
    where, alike, taken = [int(round(start / STEPS))], [], [start]
    for s, j, b in sorted(scores, key=lambda v: (-v[0], v[1])):
        if all(abs(b - t) >= n for t in taken):
            where.append(j)
            alike.append(s)
            taken.append(b)
    return sorted(where), alike


_CHORD = re.compile(r"^([A-G][b#]?)(m(?!aj))?")
_ROOTS = {"C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5, "F#": 6, "Gb": 6, "G": 7, "G#": 8, "Ab": 8, "A": 9,
          "A#": 10, "Bb": 10, "B": 11}


def _chord_tones(chords: list, hook: dict | None) -> set[int]:
    """Pitch classes of the chords under the hook (what a drop built on it will stand on), else of the whole song's."""
    here = chords
    if hook and chords:
        a, b = hook["take"]
        before = [c for c in chords if c[0] <= a][-1:]
        here = before + [c for c in chords if a < c[0] < b]
    out: set[int] = set()
    for _, name in here:
        if found := _CHORD.match(name):
            root = _ROOTS[found.group(1)]
            out |= {root, (root + (3 if found.group(2) else 4)) % 12, (root + 7) % 12}
    return out


def loops(song, sections: list[dict], words: list[dict], chords: list, hook: dict | None, sung: np.ndarray | None = None,
          cents: float = 0) -> list[dict]:
    """The singer's phrases as loops, the best first for each length. ``sung``: one MIDI pitch a sixteenth, NaN where none."""
    x, on = _voice_steps(song)
    db, gate = _voice_levels(song)
    step_s = 60.0 / song.bpm / 4
    step_db = _per_step(db[None], _edges(song, 0.01, len(db)))[0]
    usual = float(np.median(step_db[on])) if on.any() else 0.0
    tones = _chord_tones(chords, hook)

    def quiet_at(sixteenth: int) -> bool:
        """Is the voice silent at this boundary, or does the sound only begin there?"""
        k = int(round((song.beat0 / song.rate + sixteenth * step_s) * 100))
        before = db[max(k - 6, 0):max(k - 1, 1)]
        return not len(before) or float(before.mean()) <= gate or (0 <= k < len(db) and float(before.mean()) < float(db[k:k + 6].mean()) - 12)

    def cuts_word(sixteenth: int) -> bool:
        bar = 1 + sixteenth / STEPS
        return any(w["from"] + 0.02 < bar < w["to"] - 0.02 for w in words)

    found = []
    for length in (1, 2, 4):
        n = length * STEPS
        best: list[dict] = []
        for s in range(song.bars - length + 1):
            starts = [s * STEPS + off for off in (0, -2, -4) if s * STEPS + off >= 0]
            clean = [(quiet_at(a) and not cuts_word(a), quiet_at(a + n) and not cuts_word(a + n)) for a in starts]
            a, (head, tail) = max(zip(starts, clean), key=lambda v: (sum(v[1]), -abs(v[0] - s * STEPS)))
            cover = float(on[a:a + n].mean())
            if cover < LOOP_COVER:
                continue
            where, alike = _places(x, on, a, n, song.bars)
            strength = float(np.clip(0.5 + (np.mean(step_db[a:a + n][on[a:a + n]]) - usual) / 12, 0, 1))
            fit = None
            if sung is not None and tones:
                p = sung[a:a + n][np.isfinite(sung[a:a + n])]
                fit = round(float(np.mean([min(abs((v - cents / 100 - t + 6) % 12 - 6) for t in tones) <= 0.5 for v in p])), 2) if len(p) else None
            chorus = _in_chorus(s, sections)
            value = (0.35 * tunes.repeat_worth(alike) + 0.25 * (head + tail) / 2 + 0.15 * strength + 0.1 * chorus
                     + 0.1 * min(len(alike), 3) / 3 + 0.05 * (fit or 0.0)) - (0.5 if strength < FAINT else 0.0)
            best.append({"bar": round(1 + a / STEPS, 3), "bars": length, "where": [w + 1 for w in where], "clean_start": head,
                         "clean_end": tail, "strength": round(strength, 2), "chords_fit": fit, "chorus": chorus,
                         "score": round(float(value), 3), "state": "sure" if len(where) >= 3 and head and tail and strength >= FAINT else "unsure"})
        taken: list[dict] = []
        for c in sorted(best, key=lambda c: (-c["score"], c["bar"])):
            mine = set(range(int(round(c["bar"])), int(round(c["bar"])) + length))
            if all(not mine & {w + k for w in [*t["where"], int(round(t["bar"]))] for k in range(length)} for t in taken):
                taken.append(c)
        # how often a line returns does not say whether it is the one to take: complete strong phrases are listed too
        whole = [c for c in sorted(taken[TOP_LOOPS:], key=lambda c: (-c["strength"], c["bar"])) if c["clean_start"] and c["clean_end"]]
        found += taken[:TOP_LOOPS] + whole[:TOP_WHOLE]
    return found


# ------------------------------------------------------------------------------------------------- lyrics
def sound_groups(song, spans: list) -> list[int]:
    """One number a span of the voice (song bars): spans that sound like the same line carry the same number."""
    x, on = _voice_steps(song)
    out: list[int] = []
    first: list[tuple[int, int]] = []                            # (start, sixteenths) of the first of each group
    for a, b in spans:
        start = int(round((a - 1) * STEPS))
        n = max(min(int(round((b - a) * STEPS)), len(on) - start), 1)
        scores = [(_sound_alike(x, on, start, at, min(n, m)), g) for g, (at, m) in enumerate(first) if min(n, m) >= 0.75 * max(n, m)]
        best = max(scores, default=(0.0, -1))
        if best[0] >= SAME_SOUND:
            out.append(best[1])
        else:
            out.append(len(first))
            first.append((start, n))
    return out


def _plain(text: str) -> str:
    return " ".join("".join(c for c in w if c.isalnum()) for w in text.lower().split())


def lyric_map(words: list[dict], spans: list, groups: list[int] | None = None) -> dict:
    """``{"by": "words" | "sound", "lines": [{"text", "places": [[from, to], ...]}]}``. ``spans``: one a sung line."""
    said = [" ".join(w["word"] for w in words if a - 0.125 <= w["from"] < b - 0.125) for a, b in spans]
    lines: list[dict] = []
    if any(said):
        for (a, b), text in zip(spans, said):
            if not text:
                continue
            same = next((x for x in lines if difflib.SequenceMatcher(None, _plain(x["text"]), _plain(text)).ratio() >= SAME_WORDS), None)
            if same:
                same["places"].append([a, b])
            else:
                lines.append({"text": text, "places": [[a, b]]})
        return {"by": "words", "lines": lines}
    by_group: dict[int, dict] = {}
    for (a, b), g in zip(spans, groups or range(len(spans))):
        by_group.setdefault(g, {"text": "", "places": []})["places"].append([a, b])
    return {"by": "sound", "lines": list(by_group.values())}


def kept(found: dict, ranges: list) -> tuple[float, list[dict]]:
    """``(share of the distinct lines a plan keeps, the lines it loses)``; ``ranges``: the song bars it uses."""
    def covered(a: float, b: float) -> float:
        got, at = 0.0, a
        for x, y in sorted(ranges):
            lo, hi = max(at, x), min(b, y)
            if hi > lo:
                got, at = got + hi - lo, hi
        return got / (b - a) if b > a else 0.0

    lost = [line for line in found["lines"] if not any(covered(*p) >= KEPT_COVER for p in line["places"])]
    total = len(found["lines"])
    return (1 - len(lost) / total if total else 1.0), lost


# ------------------------------------------------------------------------------------------------- sections from levels
def block_sections(song) -> list[dict]:
    """Eight-bar blocks named by what sounds in them, where no words give sections: all "unsure"."""
    voice = _voice_bars(song)
    x = _mono(song, "mix", 8000)
    edges = np.clip((((song.beat0 / song.rate) + np.arange(song.bars + 1) * BEATS * 60.0 / song.bpm) * 8000).astype(int), 0, len(x))
    db = np.array([10 * np.log10(np.mean(x[a:b] ** 2) + 1e-12) if b > a else -120.0 for a, b in zip(edges[:-1], edges[1:])])
    usual = float(np.median(db))
    out: list[dict] = []
    for a in range(0, song.bars, BLOCK_BARS):
        b = min(a + BLOCK_BARS, song.bars)
        level = float(db[a:b].mean())
        if voice[a:b].mean() > 0.25:
            kind = "chorus" if level > usual + 0.5 else "verse"
        else:
            kind = "intro" if a == 0 else "outro" if b == song.bars else "break"
        if out and out[-1]["kind"] == kind:
            out[-1].update(to=b + 1, db=round((out[-1]["db"] + level) / 2, 1))
        else:
            out.append({"name": f"{kind} {sum(s['kind'] == kind for s in out) + 1}", "kind": kind, "from": a + 1, "to": b + 1,
                        "sure": "unsure", "db": round(level, 1)})
    return out
