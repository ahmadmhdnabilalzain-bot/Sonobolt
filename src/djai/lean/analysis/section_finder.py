"""Our own finder of song sections, from the file alone (``docs/research/SECTIONS-OWN.md``).

    python -m djai.lean.analysis.section_finder SONG [SONG ...] [--words DIR] > answers.csv

Steps, on the bar grid of ``grid.estimate_beats``:

1. per-bar features (``phrases.audio_features``: levels, rhythm, harmony, timbre);
2. boundaries where those change, on phrase lengths (``phrases.boundary_evidence``, weights fitted on synthetic AAM songs);
3. segments that sound alike are one group (``phrases.group_phrases``);
4. names. With word times: a block of words that returns nearly word for word with the same music is a chorus; the same
   music with other words is a verse; words that always lead into the chorus are the pre-chorus; a sung part unlike all
   others after two choruses is a bridge; an unsung part is intro, outro, breakdown or instrumental. A drop is named only
   where ``phrases.find_drops`` finds one. Without word times only intro, outro, build, breakdown and drop are claimed,
   from levels; a part that returns but cannot be named is ``not_sure:<letter>``.

``words``: ``[{"start", "end", "word"}]`` in seconds, as a booth song's ``words.json``; a transcription is fine.

Limits: every threshold here is a first value. None was tuned on a real song, no labelled real song exists yet, and the
word rules have only met synthetic ones. A name is a claim, not a probability; where no rule fires the answer is
``not_sure``. A wrong beat grid moves every boundary.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

from .. import audio_io, grid, phrases
from ..sections import _bigrams, _dice
from ..textkey import tokens

RATE = 22050
SAME_WORDS = 0.6          # word-pair overlap at which two sung blocks are "nearly word for word"
SUNG_SHARE = 0.25         # a segment with words or voice on this share of its bars is sung
QUIET_DB = 3.0            # intro and outro are this far under the song's body
BREAK_BARS_SHARE = 0.5    # bars with the low band gone that make a breakdown
PRE_MAX_BARS = 8
NOT_SURE = "not_sure"


def _segment_words(words: list[dict], bars: np.ndarray, a: int, b: int) -> tuple[Counter, float]:
    """Word pairs of bars ``a``..``b`` and the share of those bars that hold a word. A word belongs to the bar its middle is
    in, and a pickup (the last beat before a line) to the block it leads into."""
    pickup = (bars[a + 1] - bars[a]) / 4 if a + 1 < len(bars) else 0.0
    lo, hi = bars[a] - pickup, bars[b] - pickup
    inside = [w for w in words if lo <= (w["start"] + w["end"]) / 2 < hi]
    sung = {int(np.searchsorted(bars, (w["start"] + w["end"]) / 2 + pickup, side="right")) - 1 for w in inside}
    return _bigrams([t for w in inside for t in tokens(str(w["word"]))]), len(sung & set(range(a, b))) / max(1, b - a)


def _families(pairs: list[Counter], sung: list[bool]) -> list[int | None]:
    """An id per sung segment whose words return nearly word for word in another; None otherwise."""
    out: list[int | None] = [None] * len(pairs)
    for i in range(len(pairs)):
        for j in range(i + 1, len(pairs)):
            if sung[i] and sung[j] and _dice(pairs[i], pairs[j]) >= SAME_WORDS:
                family = out[i] if out[i] is not None else out[j] if out[j] is not None else i
                old = {out[i], out[j]} - {None, family}
                out = [family if x in old else x for x in out]
                out[i] = out[j] = family
    return out


def name_sung(spans: list[tuple[int, int]], groups: list[int], families: list[int | None], sung: list[bool],
              loud: list[float]) -> list[str | None]:
    """Names for the sung segments from the words and the music; None where no rule fires (and for unsung ones)."""
    names: list[str | None] = [None] * len(spans)
    members = {f: [i for i, x in enumerate(families) if x == f] for f in set(families) - {None}}
    # a returning block that always leads straight into another returning block, and is shorter and no louder: pre-chorus
    pre = set()
    for f, own in members.items():
        after = {families[i + 1] if i + 1 < len(spans) else None for i in own}
        if len(after) == 1 and (nxt := after.pop()) is not None and nxt != f \
                and all(spans[i][1] - spans[i][0] <= PRE_MAX_BARS for i in own) \
                and np.mean([loud[i] for i in own]) <= np.mean([loud[i] for i in members[nxt]]):
            pre.add(f)
    chorus_groups = set()
    for f, own in members.items():
        # the same words with the same music: at least two of the returns share a music group
        if f not in pre and Counter(groups[i] for i in own).most_common(1)[0][1] >= 2:
            for i in own:
                names[i] = "chorus"
                chorus_groups.add(groups[i])
    for f in pre:
        if chorus_groups:
            for i in members[f]:
                names[i] = "pre_chorus"
    for g in set(groups):
        verses = [i for i, x in enumerate(groups) if x == g and sung[i] and families[i] is None]
        if len(verses) >= 2 and g not in chorus_groups:        # the same music with other words
            for i in verses:
                names[i] = "verse"
    choruses = [i for i, x in enumerate(names) if x == "chorus"]
    if choruses:
        for i, x in enumerate(names):
            if x is not None or not sung[i] or families[i] is not None:
                continue
            if groups.count(groups[i]) == 1 and sum(c < i for c in choruses) >= 2:
                names[i] = "bridge"
            elif i < choruses[0] and i + 1 in choruses:        # one verse only, before the first chorus
                names[i] = "verse"
    return names


def name_unsung(spans, names, sung, loud, low_gone, drop_bars, build_bars, *, voice_known: bool) -> list[str | None]:
    """Intro, outro, breakdown, build, drop and instrumental, from levels. Without ``voice_known`` nothing is called
    instrumental: it may be sung."""
    body = float(np.percentile(loud, 75)) if loud else 0.0
    voiced = [i for i, v in enumerate(sung) if v]
    out = list(names)
    for i, (a, b) in enumerate(spans):
        if sung[i] or out[i] is not None:
            continue
        before = not voiced or i < voiced[0]
        after = bool(voiced) and i > voiced[-1]
        if i == 0 and (voice_known and before or loud[i] <= body - QUIET_DB):
            out[i] = "intro"
        elif i == len(spans) - 1 and (voice_known and after or loud[i] <= body - QUIET_DB):
            out[i] = "outro"
        elif any(a <= d < b for d in drop_bars):
            out[i] = "drop"
        elif any(a <= x < b for x in build_bars):
            out[i] = "build"
        elif low_gone[i] >= BREAK_BARS_SHARE:
            out[i] = "breakdown"
        elif voice_known and voiced and voiced[0] < i < voiced[-1]:
            out[i] = "instrumental"
        elif voice_known and before:
            out[i] = "intro"
        elif voice_known and after:
            out[i] = "outro"
    return out


def label(feat: dict, bars: np.ndarray, words: list[dict] | None = None, *, beats_per_bar: int = 4) -> list[dict]:
    """``[{"start_s", "end_s", "label", "group"}]`` covering the bars, from per-bar features and, if given, word times."""
    bars = np.asarray(bars, float)
    if len(bars) < 3:
        return [{"start_s": 0.0, "end_s": float(bars[-1]) if len(bars) else 0.0, "label": NOT_SURE, "group": 0}]
    odds, _ = phrases.boundary_evidence(feat)
    bounds = phrases.segment_bars(odds)
    spans = list(zip(bounds, bounds[1:]))
    groups = phrases.group_phrases(feat, bounds)
    mix, low = np.asarray(feat["mix_db"], float), np.asarray(feat["low_db"], float)
    loud = [float(np.median(mix[a:b])) for a, b in spans]
    gone = low <= np.percentile(low, 75) - phrases.LOW_COLLAPSE_DB
    low_gone = [float(gone[a:b].mean()) for a, b in spans]
    hits = np.asarray(feat.get("hit_rate", np.zeros(len(mix))), float)                     # attacks per beat, per bar
    drops = phrases.find_drops(mix, low, np.asarray(feat["high_db"], float), hits, set(bounds), beats_per_bar=beats_per_bar)
    drop_bars = [d["bar"] for d in drops]
    build_bars = [d["bar"] - 1 for d in drops]

    voice = None
    if words:
        per = [_segment_words(words, bars, a, b) for a, b in spans]
        voice = [share for _, share in per]
    elif feat.get("vocal") is not None:
        voice = [float((np.asarray(feat["vocal"])[a:b] > 0.2).mean()) for a, b in spans]
    sung = [False] * len(spans) if voice is None else [v >= SUNG_SHARE for v in voice]
    names: list[str | None] = [None] * len(spans)
    if words:
        names = name_sung(spans, groups, _families([p for p, _ in per], sung), sung, loud)
    names = name_unsung(spans, names, sung, loud, low_gone, drop_bars, build_bars, voice_known=voice is not None)

    out: list[dict] = []
    for (a, b), name, group in zip(spans, names, groups):
        letter = chr(ord("a") + group % 26)
        text = name or f"{NOT_SURE}:{letter}"
        if out and out[-1]["label"] == text and out[-1]["group"] == group:
            out[-1]["end_s"] = float(bars[b])
        else:
            out.append({"start_s": float(bars[a]), "end_s": float(bars[b]), "label": text, "group": group})
    out[0]["start_s"] = 0.0
    return out


def _hits_per_beat(x: np.ndarray, rate: int, bars: np.ndarray, beats_per_bar: int) -> np.ndarray:
    """Note and drum attacks per beat in every bar: what tells a roll before a drop."""
    import librosa     # deferred: heavy, only the feature extraction needs it

    onsets = librosa.onset.onset_detect(y=np.asarray(x, np.float32), sr=rate, units="time")
    return np.histogram(onsets, bins=bars)[0] / beats_per_bar


def find(x: np.ndarray, rate: int, downbeats, words: list[dict] | None = None, *, beats_per_bar: int = 4,
         stems: dict | None = None) -> list[dict]:
    """``label`` for audio and its downbeat times (seconds); the last part runs to the end of the audio."""
    bars = np.asarray(downbeats, float)
    duration = len(x) / rate
    bars = bars[(bars >= 0) & (bars < duration)]
    if len(bars) >= 2 and duration - bars[-1] >= 0.5 * np.median(np.diff(bars)):
        bars = np.append(bars, duration)
    elif len(bars):
        bars[-1] = duration
    if len(bars) < 3:
        return [{"start_s": 0.0, "end_s": duration, "label": NOT_SURE, "group": 0}]
    feat = phrases.audio_features(x, rate, bars, beats_per_bar=beats_per_bar, stems=stems)
    feat["hit_rate"] = _hits_per_beat(x, rate, bars, beats_per_bar)
    return label(feat, bars, words, beats_per_bar=beats_per_bar)


def find_file(path: str | Path, words: list[dict] | None = None) -> list[dict]:
    """``find`` for a file: decoded here, its beats tracked here."""
    mono = audio_io.load(path, RATE).mean(axis=1)
    beats, downbeats = grid.estimate_beats(str(path))
    per_bar = int(round(np.median(np.diff(np.searchsorted(beats, downbeats))))) if len(downbeats) > 2 else 4
    return find(mono, RATE, downbeats, words, beats_per_bar=max(1, per_bar))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("songs", nargs="+", type=Path)
    ap.add_argument("--words", type=Path, help="folder with <song stem>.json: word times")
    args = ap.parse_args(argv)
    print("track_id,start_s,label")
    for song in args.songs:
        words = None
        if args.words and (path := args.words / f"{song.stem}.json").is_file():
            data = json.loads(path.read_text(encoding="utf-8"))
            words = data["words"] if isinstance(data, dict) else data
        found = find_file(song, words)
        for part in found:
            print(f"{song.stem},{part['start_s']:.2f},{part['label']}")
        print(f"{song.stem},{found[-1]['end_s']:.2f},end")
    return 0


if __name__ == "__main__":
    sys.exit(main())
