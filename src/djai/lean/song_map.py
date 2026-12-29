"""Section map of one song for the V3 intro engine: verse 1, chorus 1, verse 2, chorus 2 with bar numbers (DJAI-483).

``song_map(audio_path, vocals_path, bar_starts_s, ...)`` returns a JSON-able dict. It never raises and never returns
lyric text. The matching itself is ``structure.build_structure`` (lyrics aligned to the words heard in this file, names
from repeated lines); this module gathers its inputs, refuses lyrics that do not belong to the file, and says how far
each name can be trusted.

Bar numbers are 0-based indices into ``bar_starts_s`` (the same count as ``groove_types`` ``entry_bar``);
``end_bar`` is the first bar after the section.

Result::

    source          "lyrics+words" | "words only" | "none"
    sections        [{label, index, start_bar, end_bar, first_word_s, confidence, level, evidence}]
    verse1_bar, verse2_bar, chorus1_bar, chorus2_bar   start bar or None; chorus_bars: every chorus start
    verse1_confidence                                  0..1 or None
    first_word_bar  bar of the first word heard, named or not
    first_line      where the lyrics begin in this file, the first time they are sung and not the clearest, matched by text alone: the first of two consecutive lines with
                    real words (not only oh, yeah, woo) that were both heard: {at: its start in bars (fractional),
                    s: in seconds}; None without matched lyrics or such a pair. It stands in for a missing verse1_bar.
    fit             the lyric file's times fitted to this file by one constant offset: {offset_s, agreeing: lines that
                    agree on it, matched: lines heard}; None when too few agree (then nothing below it is known)
    timed_lines     every lyric line with its time in this file through that offset, also those not heard:
                    [{s, at: bars (fractional), words: real words (0 for a called-out line: one word, names, the
                    title), tokens: all words, heard}], in order; [] without a fit
    unmatched_words [[start_s, end_s], ...] of every word heard (not an interjection) that is part of no lyric line:
                    talk, a film scene, ad-libs; None without matched lyrics. Times only, never the words.
    lyrics          {status, matched_share}            never the text
    warnings        exact reasons, in order

Method of ``confidence``: the structure package's timing score of the section's first word (how much of the line was
heard, whether the word sits on a bar line) times a factor for the name (``NAME_*`` below: a chorus sung once, no
repeated chorus, no lyrics, few lines matched). ``level`` is high (>= 0.70), medium (>= 0.45) or low. It is a
heuristic score, not a probability, and the factors are chosen by hand, not measured.

Limits: names rest on repeated words, so a chorus that never repeats is not found and a pre-chorus sung before every
chorus may be counted into it. LRCLIB and the transcription are both estimates. Bars are not re-phased to 4- or 8-bar
phrases here (``structure.phrase_snap`` needs drum and bass stems), so a start may be one bar off the phrase line.
Loudness never removes a section: a quiet, drumless verse 1 stays verse 1 (DJAI-481).

The call ``groove_build`` should make (not wired here), once per song, after ``one_tempo.remake`` and before
``groove_loop`` chooses a loop. All times must be on the REMADE song's timeline, so write ``song.mix`` and
``song.stems["vocals"]`` into the work directory first and leave ``words`` unset (or transcribe those files)::

    result = song_map(mix_wav, vocals_wav, [song.at(k) / song.rate for k in range(song.bars)],
                      title=song.report.get("title", ""), artist=song.report.get("artist", ""),
                      duration_s=original_length_s)

``original_length_s`` is the length of the file as delivered (before ``one_tempo``): the lookup and the edition check
compare it with the length of published editions. An untagged file has no title, so nothing is looked up.

and then, with ``result["verse1_bar"]``:

* level of verse 1 high or medium: it is where verse 1 starts. No candidate may cut, move or skip it (DJAI-481), and
  ``sung_from`` / the entry must not lie after it. A chorus before it stays where it is (DJAI-482).
* level low, or ``verse1_bar`` None: keep today's fallback, the first sustained sung phrase of the vocal stem.

In both cases put ``result`` in ``song.report["song_map"]`` and report which of the two was used (INTROS-V3,
"Opening and verse 1", rule 1).

Command line, for a folder of songs with stems in ``STEMS/<song file name>/vocals.*``::

    python -m djai.lean.song_map SONGS_DIR --stems STEMS_DIR [--json OUT_DIR] [--model large-v3-turbo]
"""
from __future__ import annotations

import argparse
import json
import logging
import re
from pathlib import Path

import numpy as np

from . import lyrics_ref
from .lyrics import drop_hallucinations
from .structure import (MATCH_SIM, TokenSim, align_lines, bar_position, build_structure, clean_words, tokenize,
                        vocal_envelope)

log = logging.getLogger("djai.lean.song_map")     # not __name__: under python -m that is __main__

VERSION = 1
MIN_MATCHED_SHARE = 0.4    # fewer of the lyric lines heard in this file: another song or edition, lyrics refused
SILENT_VOCAL_DB = -50.0    # vocal stem whose loud level (95th percentile, mean square) is under this has no singing
LEVEL_RATE = 8000          # enough for a level per bar
NAME_ONCE = 0.5            # the chorus is sung only once, so neither it nor the verses are told apart by repetition
NAME_WORDS_ONLY = 0.65     # no lyrics: lines are cut from the transcription (never "high")
NAME_PARTLY_MATCHED = 0.65 # under PARTLY_SHARE of the lyric lines heard (never "high")
PARTLY_SHARE = 0.6
NAME_NOT_LOUDER = 0.8      # the repeated lines are not louder than the others
NAME_GRID_SHORT = 0.5      # more than OUTSIDE_SHARE of the words fall outside the bar grid
OUTSIDE_SHARE = 0.1
MIN_MATCHED_LINES = 3      # lyrics need this many lines heard, whatever their share
EARLY_WORDS = 6            # this many words sung before "verse 1", outside a chorus: it may not be verse 1
EARLY_LINES = 2            # ... or this many opening lyric lines that were found nowhere in the file
DOUBTED = 0.4              # the most a doubted verse 1 can score ("low")
HIGH, MEDIUM = 0.7, 0.45
_SYLLABLE = re.compile(r"^(o+h*|a+h*|u+h*|e+h+|h?e+y+a*|h+u+h+|h+m*|m+h*|wh?o+a*h*|w+o+w*|wo+|ye+a*h*|ya+h*|yo+|a+y+e*|"
                       r"na+h+|(la|na|da)+|اه+|آه+|اوه+|لا+)$")
LINE_WORDS = 2             # a line needs this many real words to count; two such lines in a row are sung lyric
NAME_WORDS = 3             # a line of up to this many words, all capitalised, is taken for called names
LINE_PAIR_S = 12.0         # ... and the second starts this soon after the first ends
LINE_HEARD = 0.5           # ... when this share of its words was heard, and close together
FIT_TOL_S = 1.0            # heard time minus lyric time: lines this close agree on the offset
NEAR_S = 6.0               # a heard line this close to its fitted time is where it says
FIT_MIN_LINES = 8          # this many agreeing lines (or half of those heard) make the offset trustworthy
FIT_GROUP_LINES = 4        # an edit leaves groups with their own offset: the earliest of this size places the opening
PAIR_GAP_S = 2.0           # two words further apart than this are not one phrase
_NAMED_BY_LINES = ("verse", "prechorus", "chorus", "postchorus", "bridge")


def song_map(audio_path: str | Path, vocals_path: str | Path, bar_starts_s, *, title: str = "", artist: str = "",
             duration_s: float | None = None, words: list[dict] | None = None, lyrics: dict | None = None,
             beats_per_bar: int = 4, model_size: str = "large-v3-turbo") -> dict:
    """See the module doc. ``words``: transcribed words ``[{"start", "end", "word", "p"}]`` of this audio, None to
    transcribe the vocal stem here. ``lyrics``: a ready ``lyrics_ref`` record, None to ask LRCLIB (only title, artist
    and duration are sent; ``DJAI_LYRICS_REF=off`` forbids it)."""
    result = _empty()
    try:
        _fill(result, Path(audio_path), Path(vocals_path), bar_starts_s, title or "", artist or "", duration_s,
              words, lyrics, int(beats_per_bar), model_size)
    except Exception as exc:  # the engine falls back; only the type, a message could quote lyric text
        result.update(_empty(), warnings=[*result["warnings"], f"section map failed: {type(exc).__name__}"])
    return result


def _empty() -> dict:
    return {"version": VERSION, "source": "none", "sections": [], "verse1_bar": None, "verse2_bar": None,
            "chorus1_bar": None, "chorus2_bar": None, "chorus_bars": [], "verse1_confidence": None,
            "first_word_bar": None, "fit": None, "timed_lines": [], "unmatched_words": None, "first_line": None,
            "lyrics": {"status": "not looked up", "matched_share": None}, "warnings": []}


# ---------------------------------------------------------------- inputs
def _bar_edges(bar_starts_s) -> np.ndarray | None:
    """Bar start times plus the closing line of the last bar."""
    starts = np.asarray(bar_starts_s if bar_starts_s is not None else [], float)
    if starts.ndim != 1 or len(starts) < 2 or not np.isfinite(starts).all() or np.any(np.diff(starts) <= 0):
        return None
    return np.append(starts, starts[-1] + np.median(np.diff(starts)))


def _per_bar(power: np.ndarray, rate: float, edges: np.ndarray) -> np.ndarray:
    """dB of the mean of ``power`` (samples or frames at ``rate`` per second) in every bar."""
    out = np.full(len(edges) - 1, -120.0)
    for k, (a, b) in enumerate(zip(edges[:-1], edges[1:])):
        seg = power[max(0, int(a * rate)):max(0, int(b * rate))]
        if len(seg):
            out[k] = 10 * np.log10(np.mean(seg) + 1e-12)
    return out


def _mix_levels(audio_path: Path, edges: np.ndarray, warnings: list[str]) -> list[float] | None:
    try:
        from .audio_io import load  # deferred: audio_io imports soundfile; a map with ready words needs no audio

        mono = load(audio_path, rate=LEVEL_RATE).mean(axis=1)
    except Exception as exc:
        warnings.append(f"mix levels not read ({type(exc).__name__}): a quiet pre-chorus may be counted into the chorus")
        return None
    return _per_bar(mono.astype(np.float64) ** 2, LEVEL_RATE, edges).round(2).tolist()


def _transcribe(vocals_path: Path, model_size: str, warnings: list[str]) -> list[dict]:
    if not vocals_path.is_file():
        warnings.append("no words: the vocal stem file is missing")
        return []
    try:
        from .lyrics import transcribe  # deferred: its module is light, faster-whisper itself is not

        return transcribe(str(vocals_path), model_size=model_size)["words"]
    except Exception as exc:
        warnings.append(f"no words: transcription failed ({type(exc).__name__})")
        return []


def _lookup(title: str, artist: str, duration_s: float | None) -> tuple[dict | None, str]:
    """(LRCLIB record or None, why there is none)."""
    if not lyrics_ref.lookup_allowed():
        return None, "lookup off (DJAI_LYRICS_REF)"
    if not title.strip():
        return None, "no title to look up"
    try:
        found = lyrics_ref.search_lrclib(title, artist, duration_s, timeout=lyrics_ref.request_timeout())
        best = lyrics_ref.best_candidate(found, duration_s, lyrics_ref.clean_title(title), artist)
    except Exception as exc:  # offline, timed out, provider error
        return None, f"lookup failed ({type(exc).__name__})"
    if best is None:
        return None, "no match on LRCLIB (title, artist and length)"
    return {**best, "found": True, "provider": "lrclib", "synced": bool(best.get("syncedLyrics"))}, "found"


def _accept(ref: dict, words: list[dict], title: str,
            duration_s: float | None) -> tuple[dict | None, str, float | None, list[dict]]:
    """(record to use or None, status, share of its lines heard, its lines placed in this file)."""
    lines = lyrics_ref.reference_lines(ref)
    if not lines:
        return None, "no lyric lines in the record", None, []
    length = ref.get("duration")
    if length and duration_s and abs(float(length) - duration_s) > lyrics_ref.DURATION_TOL_S:
        return None, f"refused: lyrics are for a {float(length):.0f} s edition, the file is {duration_s:.0f} s", None, []
    placed, info = align_lines(lines, words, duration_s)
    if info.get("rejected"):
        return None, f"refused: the words do not match this file (text similarity {info['dice']:.2f})", 0.0, []
    if "dice" not in info:      # the wrong-song check needs some text on both sides
        return None, "refused: too few words heard to check the lyrics against this file", None, []
    share = round(float(info["coverage"]), 2)
    if share < MIN_MATCHED_SHARE:
        return None, f"refused: only {share:.0%} of the lyric lines were heard in this file", share, []
    if info["matched_lines"] < MIN_MATCHED_LINES:
        return None, f"refused: only {info['matched_lines']} lyric lines were heard in this file", share, []
    return {**ref, "trackName": ref.get("trackName") or title}, "matched", share, placed


def _real(tokens: list[str]) -> list[str]:
    return [t for t in tokens if not _SYLLABLE.match(t)]


def _shout(line: dict, text: str, names: set[str]) -> bool:
    """A called-out line, not a sung one: one word (repeated or not), a short line of capitalised words only (names), or
    nothing but words of the song's title and artists."""
    spoken = [w for w in re.findall(r"[^\W\d_]+", text) if w[0].isalpha()]
    named = 0 < len(spoken) <= NAME_WORDS and all(w[0].isupper() for w in spoken)
    return len(set(line["real"])) < 2 or named or set(line["real"]) <= names


def _lyric_hits(lines: list[dict], heard: list[dict]) -> set[int]:
    """How many of the ``heard`` words belong to a pair of consecutive words that some lyric line also has in a row (or
    are a one-word line). A single common word proves nothing; a sung line gives many pairs."""
    sim = TokenSim()
    pairs = [(a, b) for line in lines for a, b in zip(line["real"], line["real"][1:])]
    singles = [line["real"][0] for line in lines if len(line["real"]) == 1]
    hits: set[int] = set()
    for i, (x, y) in enumerate(zip(heard, heard[1:])):
        if y["start"] - x["end"] <= PAIR_GAP_S and any(
                sim(a, x["tok"]) >= MATCH_SIM and sim(b, y["tok"]) >= MATCH_SIM for a, b in pairs):
            hits |= {i, i + 1}
    hits |= {i for i, w in enumerate(heard) if any(len(a) > 3 and sim(a, w["tok"]) >= MATCH_SIM for a in singles)}
    return hits


def _placed_by_text(lyrics: dict, words: list[dict], duration: float | None, title: str = "") -> list[dict]:
    """The lines with real words, aligned again without their times: a published file's times can belong to another cut
    (a music video with a long scene in front)."""
    ref = [r for r in lyrics_ref.reference_lines(lyrics) if tokenize(r.get("text", ""))]
    texts = [{"t": None, "text": r["text"]} for r in ref]
    placed, _ = align_lines(texts, words, duration, gate=None)
    for line, r in zip(placed, ref):
        line["real"], line["lyric_t"] = _real(line["tokens"]), r.get("t")
        names = set(tokenize(" ".join([title, lyrics.get("trackName") or "", lyrics.get("artistName") or ""])))
        line["shout"] = _shout(line, r["text"], names)
    for line in placed:
        if not line["real"]:
            line["source"] = None
    return placed


def _sung(line: dict) -> bool:
    """A line with real words that was clearly heard, in one place."""
    return (line.get("source") == "asr" and len(line["real"]) >= LINE_WORDS and not line.get("shout")
            and line["n_matched"] >= max(2, LINE_HEARD * len(line["tokens"]))
            and line["w_last"] - line["w_first"] <= len(line["tokens"]) + 2)


def _first_of_two(lines: list[dict]) -> int | None:
    """Index of the first of two consecutive sung lines: called-out words, alone or once, are not where a song's
    lyrics begin."""
    return next((i for i, (a, b) in enumerate(zip(lines, lines[1:]))
                 if _sung(a) and _sung(b) and 0.0 <= b["onset"] - a["end"] <= LINE_PAIR_S), None)


def _first_line(lines: list[dict], i: int, edges: np.ndarray, bpb: int) -> dict:
    """``result["first_line"]``, see the module doc."""
    bar, beat = bar_position(lines[i]["onset"], edges, bpb)
    return {"at": round(max(bar + beat / bpb, 0.0), 3), "s": round(float(lines[i]["onset"]), 2)}


def _opening(lyrics: dict, words: list[dict], lines: list[dict], duration: float | None, title: str) -> tuple[list[dict], int] | None:
    """``(lines, index)`` of the first two sung lines in the file. ``lines`` puts every published line in one place, the best heard one, and a verse that comes back
    clearer later takes its first singing away: so the words before the place found are matched again on their own, until nothing earlier is there."""
    at, found = _first_of_two(lines), None
    while at is not None:
        found = lines, at
        before = [w for w in words if float(w["end"]) <= lines[at]["onset"] + 0.05]
        if len(before) < 2 * LINE_WORDS:
            break
        lines = _placed_by_text(lyrics, before, duration, title)
        at = _first_of_two(lines)
    return found


def _sung_opening(result: dict, start: int, second: float) -> None:
    """Lines are sung from bar ``start`` in what the map calls no singing: that part of it is a verse. Names and numbers of the verses follow."""
    home = next((s for s in result["sections"] if s["start_bar"] <= start < s["end_bar"]), None)
    if home is None or home["label"] in _NAMED_BY_LINES:
        return
    sung = {**home, "label": "verse", "start_bar": start, "first_word_s": round(second, 3), "confidence": MEDIUM, "level": _level(MEDIUM),
            "evidence": {**home["evidence"], "name_from": "opening lines matched on their own", "doubts": ["the same lines are heard more clearly later in the song"]}}
    at = result["sections"].index(home)
    kept = [{**home, "end_bar": start}] if start > home["start_bar"] else []
    result["sections"][at:at + 1] = [*kept, sung]
    verses = [s for s in result["sections"] if s["label"] == "verse"]
    for k, s in enumerate(verses):                          # counted from 0 like every part
        s["index"] = k
    result.update(verse1_bar=verses[0]["start_bar"], verse1_confidence=verses[0]["confidence"])
    result["warnings"].append(f"the opening lines are sung from bar {start} on, in a part first taken for no singing")


def _heard_well(line: dict) -> bool:
    return (line.get("source") == "asr" and line["n_matched"] >= max(2, LINE_HEARD * len(line["tokens"]))
            and line["w_last"] - line["w_first"] <= len(line["tokens"]) + 2)


def _fit_offset(lines: list[dict]) -> dict | None:
    """``result["fit"]``: the offset most heard lines agree on. A file that was cut or lengthened has several; the group
    nearest the start is the one that says where the opening lines are."""
    left = sorted((line["onset"], line["onset"] - line["lyric_t"]) for line in lines
                  if _heard_well(line) and line.get("lyric_t") is not None)
    matched, groups = len(left), []
    while left:
        centre = max(left, key=lambda p: sum(abs(q[1] - p[1]) <= FIT_TOL_S for q in left))[1]
        groups.append([p for p in left if abs(p[1] - centre) <= FIT_TOL_S])
        left = [p for p in left if abs(p[1] - centre) > FIT_TOL_S]
    if not groups:
        return None
    best = max(groups, key=len)
    big = [g for g in groups if len(g) >= FIT_GROUP_LINES]
    enough = len(best) >= FIT_MIN_LINES or (len(best) >= 3 and 2 * len(best) >= matched)
    if not enough and len(big) < 2:
        return None
    chosen = min(big, key=lambda g: g[0][0]) if big else best
    return {"offset_s": round(float(np.median([p[1] for p in chosen])), 2), "agreeing": len(chosen), "matched": matched}


def _timed_lines(lines: list[dict], offset: float, edges: np.ndarray, bpb: int) -> list[dict]:
    out = []
    for line in lines:
        if line.get("lyric_t") is None or line["lyric_t"] + offset < 0.0:
            continue
        t = line["lyric_t"] + offset
        if _heard_well(line) and abs(line["onset"] - t) <= NEAR_S:
            t = line["onset"]                        # the words heard are more exact than one offset for the file
        bar, beat = bar_position(t, edges, bpb)
        long = sum(len(k) > 1 for k in line["tokens"])  # the "s" of "let's" is no word
        out.append({"s": round(float(t), 2), "at": round(max(bar + beat / bpb, 0.0), 3),
                    "words": 0 if line["shout"] else len(line["real"]), "tokens": long,
                    "heard": bool(_heard_well(line))})
    return out


def _unmatched_words(lines: list[dict], words: list[dict]) -> list[list[float]]:
    heard = [w for w in clean_words(words) if _real([w["tok"]])]
    hits = _lyric_hits([line for line in lines if line["real"]], heard)
    return [[round(float(w["start"]), 2), round(float(w["end"]), 2)] for i, w in enumerate(heard) if i not in hits]


# ---------------------------------------------------------------- the map
def _fill(result: dict, audio_path: Path, vocals_path: Path, bar_starts_s, title: str, artist: str,
          duration_s: float | None, words: list[dict] | None, lyrics: dict | None, bpb: int, model_size: str) -> None:
    warnings = result["warnings"]
    edges = _bar_edges(bar_starts_s)
    if edges is None:
        warnings.append("no beat grid: at least two increasing bar start times are needed")
        return
    duration = float(duration_s) if duration_s else None
    env = vocal_envelope(vocals_path)
    if env is None:
        warnings.append("vocal stem not read: no onset refinement")
    elif words is None and float(np.percentile(env[0], 95)) < SILENT_VOCAL_DB:
        warnings.append("instrumental: the vocal stem is silent")
        return
    if words is None:
        words = _transcribe(vocals_path, model_size, warnings)
    if not words:
        warnings.append("no words heard: an instrumental, or the transcription gave nothing")
        return
    first = min(float(w["start"]) for w in words)
    result["first_word_bar"] = max(0, bar_position(first, edges, bpb)[0])

    status = "given"
    if lyrics is None:
        lyrics, status = _lookup(title, artist, duration)
    elif not lyrics.get("found"):
        lyrics, status = None, "the given record holds no match"
    share, placed = None, []
    if lyrics is not None:
        lyrics, status, share, placed = _accept(lyrics, words, title, duration)
    result["lyrics"] = {"status": status, "matched_share": share}
    if lyrics is None:
        warnings.append(f"lyrics: {status}")

    record = {"grid": {"bars": edges.tolist(), "beats_per_bar": bpb},
              "source": {"duration_s": duration or float(edges[-1])}, "bars": {}}
    mix_db = _mix_levels(audio_path, edges, warnings)
    if mix_db is not None:
        record["bars"]["mix_db"] = mix_db
    if env is not None:
        voc_db = _per_bar(10 ** (env[0] / 10), 1 / env[1], edges)
        record["bars"]["vocal_active"] = ((voc_db > np.percentile(voc_db, 95) - 15) & (voc_db > -45)).tolist()
    built = build_structure(record, words, lyrics, vocal_env=env, level_check=False)
    warnings += [f"structure: {w}" for w in built["warnings"]
                 if w != "structure from analysis.json chorus heuristic (no usable lyrics)"]
    if built["source"] == "fallback_analysis":      # no lyric lines and nothing repeats: there is nothing to name
        result["source"] = "words only"
        warnings.append("sections not named: no lyrics matched and no repeated lines in the words heard")
        return
    result["source"] = "lyrics+words" if built["source"] == "lrclib+asr" else "words only"
    beat = float(np.median(np.diff(edges))) / bpb
    heard = np.array([float(w["start"]) for w in drop_hallucinations(words) if w.get("p", 1.0) >= 0.5])
    outside = int(np.sum((heard < edges[0] - beat) | (heard >= edges[-1])))
    short = len(heard) > 0 and outside > OUTSIDE_SHARE * len(heard)
    if short:
        warnings.append(f"the bar grid does not cover the singing: {outside} of {len(heard)} words lie outside it")
    _name_sections(result, built, share, short)
    unplaced = next((i for i, ln in enumerate(placed) if ln["onset"] is not None), len(placed))
    _cues(result, heard, edges, beat, unplaced)
    if lyrics is not None:
        lines = _placed_by_text(lyrics, words, duration, title)
        if opening := _opening(lyrics, words, lines, duration, title):
            result["first_line"] = _first_line(*opening, edges, bpb)
            if opening[0] is not lines:
                _sung_opening(result, int(result["first_line"]["at"] + 0.06), result["first_line"]["s"])
        result["unmatched_words"] = _unmatched_words(lines, words)
        result["fit"] = _fit_offset(lines)
        if result["fit"]:
            result["timed_lines"] = _timed_lines(lines, result["fit"]["offset_s"], edges, bpb)
        if result["verse1_bar"] is None and result["first_line"]:
            result["verse1_bar"], result["verse1_confidence"] = int(result["first_line"]["at"] + 0.06), MEDIUM
            result["warnings"].append("verse 1 not found by name: taken from the first two lyric lines heard")


def _name_sections(result: dict, built: dict, share: float | None, grid_short: bool) -> None:
    choruses = sum(s["label"] == "chorus" for s in built["sections"])
    quiet_chorus = any("chorus lines not louder" in w for w in built["warnings"])
    factor, doubts = 1.0, []
    if result["source"] == "words only":
        factor, doubts = NAME_WORDS_ONLY, ["no lyrics, lines cut from the transcription"]
    elif share is not None and share < PARTLY_SHARE:
        factor, doubts = NAME_PARTLY_MATCHED, ["only part of the lyric lines heard"]
    if choruses < 2:
        factor *= NAME_ONCE
        doubts.append("chorus sung only once" if choruses else "no repeated chorus")
    if quiet_chorus:
        factor *= NAME_NOT_LOUDER
        doubts.append("repeated lines not louder than the others")
    if grid_short:
        factor *= NAME_GRID_SHORT
        doubts.append("the bar grid does not cover the singing")

    for s in built["sections"]:
        named = s["label"] in _NAMED_BY_LINES and s.get("first_word_s") is not None
        confidence = round(float(s.get("confidence") or 0.0) * (factor if named else 1.0), 2)
        first = s.get("first_word_s")
        evidence = {"name_from": "repeated lines" if named else "no lines in these bars",
                    "doubts": list(doubts) if named else [], "start_rule": s.get("snap_rule"),
                    "first_word_beat": s.get("first_word_beat"), "word_timing": s.get("onset_source")}
        result["sections"].append(
            {"label": s["label"], "index": int(s["index"]), "start_bar": int(s["start_bar"]),
             "end_bar": int(s["end_bar"]), "first_word_s": None if first is None else round(float(first), 3),
             "confidence": confidence, "level": _level(confidence), "evidence": evidence})


def _level(confidence: float) -> str:
    return "high" if confidence >= HIGH else "medium" if confidence >= MEDIUM else "low"


def _doubt_verse1(result: dict, v1: dict, heard: np.ndarray, edges: np.ndarray, beat: float, unplaced: int) -> None:
    """A short or unheard first verse makes a later one look like verse 1: say so and score it low."""
    start = edges[min(v1["start_bar"], len(edges) - 1)]
    if v1["first_word_s"] is not None:
        start = min(start, v1["first_word_s"])
    early = heard < start - 0.5 * beat
    for s in result["sections"]:
        if s["label"] == "chorus":
            early &= ~((heard >= edges[s["start_bar"]] - beat) & (heard < edges[s["end_bar"]]))
    reasons = []
    if int(early.sum()) >= EARLY_WORDS:
        reasons.append(f"{int(early.sum())} words are sung before it outside any chorus")
    if unplaced >= EARLY_LINES:
        reasons.append(f"{unplaced} opening lyric lines were not found in the file")
    if reasons:
        v1["confidence"] = min(v1["confidence"], DOUBTED)
        v1["level"] = _level(v1["confidence"])
        v1["evidence"]["doubts"] += reasons
        result["warnings"].append(f"verse 1 may be earlier than bar {v1['start_bar']}: {'; '.join(reasons)}")


def _cues(result: dict, heard: np.ndarray, edges: np.ndarray, beat: float, unplaced: int) -> None:
    sections = result["sections"]
    choruses = [s for s in sections if s["label"] == "chorus"]
    verses = [s for s in sections if s["label"] == "verse"]
    result["chorus_bars"] = [s["start_bar"] for s in choruses]
    for name, s in zip(("chorus1", "chorus2"), choruses):
        result[f"{name}_bar"] = s["start_bar"]
    if not verses:
        result["warnings"].append("no verse 1 found")
        return
    v1 = verses[0]
    _doubt_verse1(result, v1, heard, edges, beat, unplaced)
    result.update(verse1_bar=v1["start_bar"], verse1_confidence=v1["confidence"])
    if v1["level"] == "low":
        result["warnings"].append(f"verse 1 at bar {v1['start_bar']} is uncertain (confidence {v1['confidence']})")
    # verse 2 is the first verse after the chorus that follows verse 1, not the second half of verse 1
    chorus = next((c for c in choruses if c["start_bar"] > v1["start_bar"]), None)
    after = [v for v in verses[1:] if chorus is not None and v["start_bar"] > chorus["start_bar"]]
    if after:
        result["verse2_bar"] = after[0]["start_bar"]


# ---------------------------------------------------------------- command line
def _words_file(stems: Path) -> list[dict] | None:
    """Words transcribed earlier for this song (``words.json`` / ``asr.json``), else None."""
    for name in ("words.json", "asr.json"):
        path = stems / name
        if path.is_file():
            data = json.loads(path.read_text(encoding="utf-8"))
            return data["words"] if isinstance(data, dict) else data
    return None


def _map_file(song: Path, stems: Path, model_size: str) -> dict:
    from .grid import estimate_beats  # deferred: the beat tracker needs torch

    _, downbeats = estimate_beats(str(song))
    tags = lyrics_ref.ffprobe_tags(song)
    title, artist = tags.get("title", ""), tags.get("artist", "")
    if not title:  # "07 - Artist - Title.mp3"
        parts = [p.strip() for p in song.stem.split(" - ") if not p.strip().isdigit()]
        artist, title = artist or (parts[0] if len(parts) > 1 else ""), parts[-1] if parts else ""
    vocals = next((p for p in sorted(stems.glob("*")) if p.stem.lower() == "vocals"), stems / "vocals.wav")
    return song_map(song, vocals, downbeats, title=title, artist=artist, duration_s=tags.get("duration"),
                    words=_words_file(stems), model_size=model_size)


def format_table(rows: list[tuple[str, dict]]) -> str:
    """One line per song: cue bars, verse 1 level, every section as ``label start-end``, then the warnings."""
    def bar(value) -> str:
        return "-" if value is None else str(value)

    width = max([len(name) for name, _ in rows] + [4])
    out = [f"{'song':<{width}}  {'source':<12}  {'V1':>4} {'C1':>4} {'V2':>4} {'C2':>4}  V1 trust  sections"]
    for name, m in rows:
        v1 = m["verse1_confidence"]
        sections = " ".join(f"{s['label']} {s['start_bar']}-{s['end_bar']}" for s in m["sections"]) or "-"
        out.append(f"{name:<{width}}  {m['source']:<12}  {bar(m['verse1_bar']):>4} {bar(m['chorus1_bar']):>4} "
                   f"{bar(m['verse2_bar']):>4} {bar(m['chorus2_bar']):>4}  "
                   f"{'-' if v1 is None else _level(v1):<8}  {sections}")
        out += [f"    ! {w}" for w in m["warnings"]]
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m djai.lean.song_map",
                                 description="Verse / chorus bar numbers of every song in a folder. No lyric text.")
    ap.add_argument("songs", type=Path, help="folder of audio files (or one file)")
    ap.add_argument("--stems", type=Path, required=True, help="folder with <song file name>/vocals.*")
    ap.add_argument("--json", type=Path, help="also write <song>_map.json here")
    ap.add_argument("--model", default="large-v3-turbo", help="faster-whisper model size")
    a = ap.parse_args(argv)
    audio = {".mp3", ".wav", ".flac", ".m4a", ".aac", ".ogg", ".opus", ".aiff", ".aif"}
    songs = [a.songs] if a.songs.is_file() else sorted(p for p in a.songs.glob("*") if p.suffix.lower() in audio)
    if not songs:
        ap.error(f"no audio files in {a.songs}")
    rows, rc = [], 0
    for song in songs:
        try:
            m = _map_file(song, a.stems / song.stem, a.model)
            if a.json:
                a.json.mkdir(parents=True, exist_ok=True)
                (a.json / f"{song.stem}_map.json").write_text(json.dumps(m, indent=1, ensure_ascii=False),
                                                              encoding="utf-8")
            rows.append((song.stem, m))
        except Exception as exc:  # one broken song must not stop the folder
            log.error("%s: %s", song.name, type(exc).__name__)   # no message: it could quote words
            rc = 1
    if rows:
        print(format_table(rows))
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
