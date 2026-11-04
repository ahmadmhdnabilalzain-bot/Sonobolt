"""Hook strength per passage: a plain 0-100 number with its parts. Not a probability.

Method: each passage gets five parts in 0-1, then a fixed weighted sum times 100:
* ``melody_repeat``: how closely the vocal contour (or, weighted down, the riff) comes back elsewhere
  in the song, within a semitone modulo the octave, on the bar grid.
* ``lyric_repeat``: how often its word trigrams occur in the whole song. Words are hashed in memory
  and never written out.
* ``vocal_prominence``: vocal level and pitch height against the song, scaled by how much is sung.
* ``energy_lift``: mix level against the song and against the 8 bars before it.
* ``position``: a soft prior that hooks are not in the first or last moments of a song.

Limits: section labels from structure.json are never read, but its boundaries may be used (and were
tuned on the same reference songs; ``windows`` needs only the bar grid). Repetition is what makes
a hook here: a striking line sung once scores low. ASR errors lower ``lyric_repeat``. A transposed
last chorus does not match its earlier melody. An instrumental hook leans on the riff and energy.

Measured: the top section lands in the labelled chorus on 15 of 20 songs (01-30) and 7 of 10 held out
(31-40). The loudest section scores 14 of 20 and 7 of 10; structure.json's own ``mix_chorus``, which
uses lyric references, 19 of 20 and 9 of 10. So this does not replace ``mix_chorus`` for finding the
chorus, and it does not beat plain loudness; use the parts, as evidence. The weights are the first
guess: a grid scored 0.85 on songs 01-30 but 0.725 leave-one-out, under the first guess's 0.775.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

import numpy as np

from .melody import STEPS_PER_BEAT, pitch_class_match

WEIGHTS = {"melody_repeat": 0.25, "lyric_repeat": 0.30, "vocal_prominence": 0.15, "energy_lift": 0.20, "position": 0.10}
MELODY_MATCH = 0.55     # share of steps in tune for a passage to count as coming back
MIN_SHARED_VOICED = 0.4 # share of the passage's sung steps both must share for the comparison to count
FULL_REPEATS = 2        # returns elsewhere that read as full repetition
RIFF_WEIGHT = 0.8       # a riff repeating counts for less than a sung melody repeating
NGRAM = 3
FULL_NGRAM_COUNT = 4    # occurrences in the song that read as full repetition
VOCAL_DB_RANGE = 12.0   # section vocal level, -6..+6 dB around the song median -> 0..1
PITCH_RANGE = 6.0       # section median pitch, -3..+3 semitones around the song median -> 0..1
ENERGY_DB_RANGE = 6.0
LIFT_BARS_BEFORE = 8
EDGE_SHARE = 0.15       # first and last share of the song where the position part falls to 0
MIN_BARS = 2
OCCURRENCE_MATCH = 0.5


@dataclass
class HookInputs:
    """Everything hook scoring reads. Plain arrays, so tests and later callers can build one directly."""
    bar_starts: np.ndarray      # first melody step of each bar, plus the end
    bar_times: np.ndarray       # time of each bar, plus the end
    melody: np.ndarray          # vocal MIDI per step, NaN unvoiced
    riff: np.ndarray            # riff MIDI per step, NaN silent
    words: list[dict]           # start seconds + word; kept in memory only
    mix_db: np.ndarray          # per bar
    vocal_db: np.ndarray        # per bar
    vocal_active: np.ndarray    # per bar, 0-1


def _tokens(word: str) -> str:
    plain = unicodedata.normalize("NFKD", word.lower())
    return re.sub(r"[\W_]+", "", "".join(c for c in plain if not unicodedata.combining(c)))


def _lyric_index(words: list[dict], bar_times: np.ndarray) -> tuple[np.ndarray, dict]:
    """(bar of each trigram, hash -> count); only hashes are kept."""
    toks = [(float(w["start"]), _tokens(str(w["word"]))) for w in words]
    toks = [(t, x) for t, x in toks if x]
    counts: dict[int, int] = {}
    bars, hashes = [], []
    for i in range(len(toks) - NGRAM + 1):
        h = hash(tuple(x for _, x in toks[i:i + NGRAM]))
        hashes.append(h)
        bars.append(np.searchsorted(bar_times, toks[i][0], side="right") - 1)
        counts[h] = counts.get(h, 0) + 1
    return np.asarray(bars, int), {"hashes": np.asarray(hashes), "counts": counts}


def _repeat(contour: np.ndarray, starts: np.ndarray, s: int, e: int) -> tuple[float, int]:
    """(0-1 repeat strength, returns found). Greedy over non-overlapping bars outside the passage."""
    a = contour[starts[s]:starts[e]]
    voiced = np.isfinite(a)
    if voiced.sum() < 4:
        return 0.0, 0
    sims = []
    n_bars = len(starts) - 1
    length = e - s
    j = 0
    while j <= n_bars - length:
        if j < e and j + length > s:
            j += 1
            continue
        b = contour[starts[j]:starts[j] + a.size]
        shared = voiced[:b.size] & np.isfinite(b)
        sim = 0.0
        if b.size == a.size and shared.sum() >= MIN_SHARED_VOICED * voiced.sum():
            sim = float(pitch_class_match(a[shared], b[shared]).mean())
        if sim >= MELODY_MATCH:
            sims.append(sim)
            j += length
        else:
            j += 1
    if not sims:
        return 0.0, 0
    return float(np.mean(sims) * min(len(sims) / FULL_REPEATS, 1.0)), len(sims)


def score_passages(passages: list[tuple[int, int]], inp: HookInputs) -> list[dict]:
    """Score ``(start_bar, end_bar)`` passages. Labels are not an input, so they cannot leak in."""
    n_bars = len(inp.bar_starts) - 1
    song_mix = float(np.mean(inp.mix_db)) if inp.mix_db.size else 0.0
    active = inp.vocal_active[:n_bars] > 0.5 if inp.vocal_active.size else np.zeros(n_bars, bool)
    song_vocal = float(np.median(inp.vocal_db[:n_bars][active])) if active.any() else 0.0
    song_pitch = float(np.nanmedian(inp.melody)) if np.isfinite(inp.melody).any() else 0.0
    trigram_bars, lyric = _lyric_index(inp.words, inp.bar_times)
    end_t = float(inp.bar_times[-1])
    out = []
    for s, e in passages:
        s, e = max(s, 0), min(e, n_bars)
        if e - s < MIN_BARS:
            continue
        vocal_rep, vocal_n = _repeat(inp.melody, inp.bar_starts, s, e)
        riff_rep, riff_n = _repeat(inp.riff, inp.bar_starts, s, e)
        grams = lyric["hashes"][(trigram_bars >= s) & (trigram_bars < e)] if trigram_bars.size else np.array([])
        lyric_rep = float(np.mean([min((lyric["counts"][g] - 1) / (FULL_NGRAM_COUNT - 1), 1.0) for g in grams])) if grams.size else 0.0
        cover = float(active[s:e].mean())
        steps = inp.melody[inp.bar_starts[s]:inp.bar_starts[e]]
        height = 0.0
        if np.isfinite(steps).any():
            height = np.clip((np.nanmedian(steps) - song_pitch) / PITCH_RANGE + 0.5, 0, 1)
        level = 0.0
        if active[s:e].any():
            level = np.clip((inp.vocal_db[s:e][active[s:e]].mean() - song_vocal) / VOCAL_DB_RANGE + 0.5, 0, 1)
        here = float(np.mean(inp.mix_db[s:e])) if inp.mix_db.size else 0.0
        before = inp.mix_db[max(s - LIFT_BARS_BEFORE, 0):s]
        vs_song = np.clip((here - song_mix) / ENERGY_DB_RANGE + 0.5, 0, 1)
        vs_before = np.clip((here - float(before.mean())) / ENERGY_DB_RANGE, 0, 1) if before.size else 0.5
        centre = (inp.bar_times[s] + inp.bar_times[e]) / 2 / end_t
        parts = {"melody_repeat": max(vocal_rep, RIFF_WEIGHT * riff_rep), "lyric_repeat": lyric_rep,
                 "vocal_prominence": cover * float(0.6 * level + 0.4 * height),
                 "energy_lift": float(0.6 * vs_song + 0.4 * vs_before),
                 "position": float(np.clip(min(centre, 1 - centre) / EDGE_SHARE, 0, 1))}
        weights = dict(WEIGHTS)
        if not lyric["hashes"].size:            # no words at all: instrumental, the other parts carry it
            weights.pop("lyric_repeat")
        total = sum(weights.values())
        score = 100 * sum(w * parts[k] for k, w in weights.items()) / total
        out.append({"start_bar": s, "end_bar": e, "start_s": round(float(inp.bar_times[s]), 3),
                    "end_s": round(float(inp.bar_times[e]), 3), "hook_score": round(float(score), 1),
                    **{k: round(float(v), 3) for k, v in parts.items()},
                    "melody_returns": vocal_n, "riff_returns": riff_n})
    return out


def windows(n_bars: int, length: int = 8, hop: int = 4) -> list[tuple[int, int]]:
    """Passages from the bar grid alone, for a pick that owes nothing to structure.json."""
    return [(s, s + length) for s in range(0, max(n_bars - length, 0) + 1, hop)]


def best_with_occurrences(scored: list[dict], inp: HookInputs) -> dict | None:
    """Top passage plus the other scored passages that sound like it, by melody or by words."""
    if not scored:
        return None
    best = max(scored, key=lambda r: r["hook_score"])
    a = inp.melody[inp.bar_starts[best["start_bar"]]:inp.bar_starts[best["end_bar"]]]
    occurrences = []
    for r in scored:
        if r is best:
            continue
        overlap = r["start_bar"] < best["end_bar"] and best["start_bar"] < r["end_bar"]
        b = inp.melody[inp.bar_starts[r["start_bar"]]:inp.bar_starts[r["end_bar"]]]
        n = min(a.size, b.size)
        shared = np.isfinite(a[:n]) & np.isfinite(b[:n])
        if not overlap and shared.sum() >= 4 and pitch_class_match(a[:n][shared], b[:n][shared]).mean() >= OCCURRENCE_MATCH:
            occurrences.append([r["start_bar"], r["end_bar"]])
    return {**best, "similar_passages": occurrences}
