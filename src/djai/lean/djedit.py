"""DJ edit format for DJ trim mixes.

A song keeps its own order (owner's rule, DJAI-482). One source block is cut exactly
on the one (downbeat), sample-accurate, behind the generated intro:

    [8-bar intro from the song's own stems]      (intro.prepare_track; cue = the body's one)
    -> [original audio from verse 1 through chorus 2]                     (body)

and the mix goes out in the last 8 bars of chorus 2 (the next song's intro overlaps
them; ``mix.plan``/``mix.render`` unchanged). No section is moved, repeated or left
out. A song that opens with its chorus starts the body there. Without a second chorus
the mix goes out in the last chorus found and the plan's warnings say why
(``chorus_two``).

The intro -> body join
----------------------
* The body starts on a source grid downbeat and lands on an output downbeat exactly
  (integer frames, no resampling).
* Pickup: when the first word starts before the downbeat (by any amount) its vocal
  stem is carried over the end of the intro from ``PICKUP_PREROLL_S`` (0.15 s) before
  the word's ASR start (never into the previous word), at most one bar; a longer
  lead-in moves the cut one bar earlier instead.
* A word of the *previous* line that is still sounding at the body's first downbeat,
  with the words running on from it without a phrase gap, is muted up to the vocal gap
  before the body's own first word, because the listener did not hear that line.
  Vocal sounding across the one that the ASR has no word for enters with an
  ``ENTRY_FADE_S`` ramp.
* Fill: the join keeps the intro's own drum roll/lift (``intro_audio.make_intro``),
  plus an ``intro_end`` fill from ``fills.py`` when present, judged by what it adds
  over the same span one and two bars earlier (``fills.novelty_audibility``), at up
  to ``fills.JOIN_FULLBAND_MAX_DB`` full band.
* ``overrides`` (revise loop, ``render_edit``/``build_edit_deck``): ``fill_db``
  (raise/lower the join fill: target and level, negative also lowers the cap), the
  intro's ``donor_exclude``/``intro_gain_db``/``intro_other_db``/``loop_xfade_beats``,
  and ``cue_fill_avoid`` (set by ``cli.render_songs``: the previous song's cue fill
  kind, not repeated back to back, DJAI-090).

Duration limit (DJAI-075): ``MAX_PLAY_S`` (120 s, from the intro entering under the
previous song to the end of chorus 2). No section is skipped to meet it: a longer
plan keeps its order, carries a warning and reports ``played_s``; the web pipeline
leaves such a song out.

Section data: ``tracks/NN/structure.json`` when present, else the same shape is
derived from ``analysis.json`` (chorus occurrences, first vocal bar, vocal entry)
plus the ASR words (see ``derive_structure``). Both are heuristic estimates.

Limits: section labels, first-word times and pickups are only as good as the
structure/ASR estimates; the musical quality of a join is not judged here.
"""
from __future__ import annotations

import json
import math
import zlib
from dataclasses import asdict, dataclass, field
from difflib import SequenceMatcher
from pathlib import Path

import numpy as np

from .fades import declick
from .grid import Grid, played_bpm
from .intro import prepare_track
from .lyrics import normalize
from .sections import is_instrumental

INTRO_BARS = 8
MIX_WINDOW_BARS = 8
MIN_CHORUS_BARS = 8
FADE_IN_S = 0.003          # intro -> first block (as intro.prepare_track)
END_FADE_BARS = 2          # the last song without an outro bed fades out over this many bars to its mix chorus's end
PICKUP_PREROLL_S = 0.15    # vocal carried before a pickup word's ASR start: ASR starts run late of
                           # the consonant onset ('S' of "Say", "Si"); bounded by the previous word's end
PREROLL_GAP_S = 0.02       # ... the carry starts at least this long after the previous word ends
MUTE_FADE_S = 0.015        # fade back in after a muted previous-line tail
ENTRY_FADE_S = 0.05        # vocal ramp when a block's one falls inside singing the ASR has no word for
DOWNBEAT_TOL_S = 0.02      # a word starting within 20 ms before the one is "on" it
STRADDLE_S = 0.06          # ...or within 60 ms after it
PHRASE_GAP_S = 0.25        # a gap this long between words separates two lines
VOCAL_FLOOR_MIN_DB = -60.0 # vocal-stem activity floor never below this (silent stems)
JOIN_TARGET_MARGIN_DB = 1.5  # aim join fills this far over fills.AUDIBLE_TARGET_DB: the mix's tempo
                             # ramps, trims and limiter cost ~1.5 dB of measured novelty (v5..revise_b)
# DJAI-075: in a DJ mix no song is heard longer than this (intro entering under the
# previous song -> gone after its own handover); per deck ``overrides['max_play_s']``
MAX_PLAY_S = 120.0
PLAY_TOL_S = 0.25              # grid rounding allowance on the budget


def _py(x):
    """JSON-safe copy (numpy scalars/arrays -> Python)."""
    if isinstance(x, dict):
        return {k: _py(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_py(v) for v in x]
    if isinstance(x, np.generic):
        return x.item()
    if isinstance(x, np.ndarray):
        return x.tolist()
    return x


def _f(bars: np.ndarray, k: int, rate: int) -> int:
    return int(round(float(bars[k]) * rate))


# --------------------------------------------------------------------------- #
# words and section data
# --------------------------------------------------------------------------- #

def load_words(work_dir: str | Path, analysis: dict | None = None) -> list[dict]:
    """ASR words of the edition (``asr_mvsep.json`` for MVSEP stems, else ``asr.json``)."""
    work_dir = Path(work_dir)
    prov = ((analysis or {}).get("stems") or {}).get("provider")
    names = ("asr_mvsep.json", "asr.json") if prov == "MVSEP" else ("asr.json", "asr_mvsep.json")
    for n in names:
        p = work_dir / n
        if p.exists():
            ws = json.loads(p.read_text()).get("words", [])
            return sorted(({"start": float(w["start"]), "end": float(max(w["end"], w["start"])),
                            "word": str(w.get("word", ""))} for w in ws), key=lambda w: w["start"])
    return []


def _norm(word: str) -> str:
    return normalize(word)


def _similar(a: str, b: str) -> bool:
    a, b = _norm(a), _norm(b)
    if not a or not b:
        return False
    return SequenceMatcher(None, a, b).ratio() >= 0.65


def _matched_elsewhere(w: dict, start_s: float, others: list[float], words: list[dict],
                       tol: float) -> bool:
    rel = w["start"] - start_s
    for o in others:
        for u in words:
            if abs((u["start"] - o) - rel) <= tol and _similar(u["word"], w["word"]):
                return True
    return False


def first_word(words: list[dict], start_s: float, bar_s: float,
               others: list[float] | None = None) -> tuple[float | None, bool]:
    """(first word time, pickup?) of a section whose downbeat is ``start_s``.

    Lead-in words (starting within one bar before the downbeat) belong to the
    section when they repeat at the same position before the other occurrences of
    that section (``others``: their downbeat times; chorus pickups), or, for a
    section without other occurrences, when they start a phrase (>= 0.25 s gap
    before) that runs into the downbeat. A word sounding at the downbeat that
    neither repeats nor starts a phrase is the previous line's tail; the
    section's first word is then the next one."""
    if not words:
        return None, False
    gap_before = {}
    for i, w in enumerate(words):
        gap_before[i] = w["start"] - words[i - 1]["end"] if i else 1e9
    pre = [i for i, w in enumerate(words) if start_s - bar_s <= w["start"] < start_s - DOWNBEAT_TOL_S]
    if others:
        tol = 0.25 * bar_s
        lead = []
        for i in reversed(pre):
            if _matched_elsewhere(words[i], start_s, others, words, tol):
                lead.insert(0, i)
            else:
                break
        # the lead-in must run into the downbeat (no long gap between it and the one)
        if lead and words[lead[-1]]["end"] >= start_s - 0.35 * bar_s:
            return words[lead[0]]["start"], True
    else:
        # phrase running into the downbeat that started within the last bar
        run = []
        for i in reversed(pre):
            run.insert(0, i)
            if gap_before[i] >= 0.25:
                break
        if run and gap_before[run[0]] >= 0.25 and words[run[-1]]["end"] >= start_s - 0.35 * bar_s:
            return words[run[0]]["start"], True
    after = [i for i, w in enumerate(words) if w["start"] >= start_s - DOWNBEAT_TOL_S]
    if not after:
        return None, False
    i = after[0]
    w = words[i]
    # a word on the one that only continues the previous line (no gap, does not repeat
    # in the other occurrences) is that line's tail: the section starts with the next word
    if (w["start"] < start_s + STRADDLE_S and gap_before[i] < 0.1 and i > 0
            and words[i - 1]["start"] < start_s - 0.3
            and not (others and _matched_elsewhere(w, start_s, others, words, 0.25 * bar_s))
            and len(after) > 1):
        return words[after[1]]["start"], False
    return w["start"], False


def _section(label: str, index: int, s: int, e: int, bars, fw, pickup, conf) -> dict:
    return {"label": label, "index": index, "start_bar": int(s), "end_bar": int(e),
            "start_s": float(bars[s]), "first_word_s": None if fw is None else float(fw),
            "pickup": bool(pickup), "confidence": conf}


def full_choruses(choruses: list[dict]) -> list[dict]:
    """Choruses of at least ``MIN_CHORUS_BARS`` (shorter hook snippets, e.g. a 4-bar
    vocal tag in the intro, do not count as a chorus); all of them when none is that long."""
    full = [c for c in choruses if c["end_bar"] - c["start_bar"] >= MIN_CHORUS_BARS]
    return full or list(choruses)


def song_start_bar(verse1: dict | None, choruses: list[dict]) -> int:
    """The bar the body starts on: verse 1, or chorus 1 when the song opens with it."""
    starts = [int(s["start_bar"]) for s in [verse1, *full_choruses(choruses)[:1]] if s]
    return min(starts)


def chorus_two(verse1: dict | None, choruses: list[dict]) -> tuple[dict | None, str | None]:
    """(the chorus the mix goes out in, None) -- the first full chorus after both chorus 1
    (back-to-back chorus blocks count as one chorus) and verse 1's start. Without one:
    (the last chorus found, why it is not a chorus 2). (None, None) without any chorus."""
    full = sorted(full_choruses(choruses), key=lambda c: c["start_bar"])
    if not full:
        return None, None
    end_of_first = full[0]["end_bar"]
    for c in full[1:]:
        gap = c["start_bar"] > end_of_first
        if gap and (verse1 is None or c["start_bar"] > verse1["start_bar"]):
            return c, None
        if not gap:
            end_of_first = max(end_of_first, c["end_bar"])
    last = full[-1]
    return last, (f"no second chorus found ({len(full)} full chorus block(s)): the song keeps its order "
                  f"and the mix goes out in the last one, bars {last['start_bar']}-{last['end_bar']}")


def derive_structure(analysis: dict, words: list[dict]) -> dict:
    """structure.json-shaped record from ``analysis.json`` (+ ASR words)."""
    bars = np.asarray(analysis["grid"]["bars"], float)
    nb = len(bars)
    bar_s = float(np.median(np.diff(bars))) if nb > 1 else 2.0
    occ = sorted(analysis.get("chorus", {}).get("occurrences", []), key=lambda o: o["start_bar"])
    starts = [float(bars[o["start_bar"]]) for o in occ]
    warnings = []
    choruses = []
    for i, o in enumerate(occ):
        s, e = int(o["start_bar"]), int(min(o["end_bar"], nb - 1))
        if e <= s:
            continue
        fw, pu = first_word(words, bars[s], bar_s, [t for j, t in enumerate(starts) if j != i])
        choruses.append(_section("chorus", len(choruses) + 1, s, e, bars, fw, pu, None))
    cue = None if is_instrumental(analysis) else analysis.get("first_vocal_bar")
    entry = analysis.get("vocal_entry") or {}
    verse1 = None
    first_ch = choruses[0]["start_bar"] if choruses else None
    if cue is not None and (first_ch is None or first_ch - cue >= 4):
        nxt = [c["start_bar"] for c in choruses if c["start_bar"] > cue]
        end = nxt[0] if nxt else nb - 1
        fw, pu = first_word(words, bars[cue], bar_s)
        on = entry.get("onset_s")
        if entry.get("pickup") and on is not None and on < bars[cue]:
            fw, pu = (on if fw is None else min(fw, on)), True
        if fw is None:
            fw = on
        verse1 = _section("verse", 1, cue, end, bars, fw, pu, None)
    elif cue is not None and first_ch is not None and cue < first_ch:
        warnings.append(f"first vocal bar {cue} only {first_ch - cue} bar(s) before chorus 1: "
                        "treated as the song starting with its chorus")
    if not choruses:
        warnings.append("no chorus occurrences in analysis.json")
    sections = sorted([s for s in [verse1, *choruses] if s], key=lambda s: s["start_bar"])
    return {"version": 1,
            "source": "analysis.json (derived: chorus.occurrences, first_vocal_bar, vocal_entry, ASR words)",
            "sections": sections, "verse1": verse1, "choruses": choruses,
            "mix_chorus": chorus_two(verse1, choruses)[0], "warnings": warnings}


def normalize_structure(st: dict, analysis: dict, words: list[dict]) -> dict:
    """Validate a structure.json record and fill missing derived fields."""
    bars = np.asarray(analysis["grid"]["bars"], float)
    nb = len(bars)
    bar_s = float(np.median(np.diff(bars))) if nb > 1 else 2.0
    warnings = list(st.get("warnings") or [])

    def ok(s):
        if not s:
            return None
        try:
            a, b = int(s["start_bar"]), int(s["end_bar"])
        except (KeyError, TypeError, ValueError):
            warnings.append(f"section without bars dropped: {s}")
            return None
        if not 0 <= a < b or a >= nb - 1:
            warnings.append(f"section {s.get('label')} {a}-{b} outside the grid dropped")
            return None
        s = dict(s, start_bar=a, end_bar=min(b, nb - 1))
        s.setdefault("start_s", float(bars[a]))
        return s

    sections = [x for x in (ok(s) for s in st.get("sections") or []) if x]
    choruses = [x for x in (ok(s) for s in st.get("choruses") or []) if x] or \
        [s for s in sections if s.get("label") == "chorus"]
    choruses.sort(key=lambda s: s["start_bar"])
    verse1 = ok(st.get("verse1")) if "verse1" in st else \
        next((s for s in sections if s.get("label") == "verse"), None)
    starts = [float(bars[c["start_bar"]]) for c in choruses]
    for i, c in enumerate(choruses):
        if c.get("first_word_s") is None:
            fw, pu = first_word(words, bars[c["start_bar"]], bar_s,
                                [t for j, t in enumerate(starts) if j != i])
            c["first_word_s"], c["pickup"] = fw, pu
    if verse1 is not None and verse1.get("first_word_s") is None:
        verse1["first_word_s"], verse1["pickup"] = first_word(words, bars[verse1["start_bar"]], bar_s)
    # always recomputed: the record's own mix_chorus may come from an older rule (chorus 1)
    mixc = chorus_two(verse1, choruses)[0]
    return {**st, "sections": sections, "verse1": verse1, "choruses": choruses,
            "mix_chorus": mixc, "warnings": warnings}


def load_structure(work_dir: str | Path, analysis: dict, words: list[dict] | None = None,
                   mode: str = "auto") -> dict:
    """``work_dir/structure.json`` when present (``mode='auto'``; required with
    ``'structure'``), else (or with ``'analysis'``) derived from analysis.json."""
    if mode not in ("auto", "structure", "analysis"):
        raise ValueError(f"unknown sections mode {mode!r}")
    words = load_words(work_dir, analysis) if words is None else words
    p = Path(work_dir) / "structure.json"
    if mode == "structure" and not p.exists():
        raise FileNotFoundError(f"{p} missing (--sections structure)")
    if p.exists() and mode != "analysis":
        st = normalize_structure(json.loads(p.read_text()), analysis, words)
        st["_loaded_from"] = str(p)
        return st
    return derive_structure(analysis, words)


# --------------------------------------------------------------------------- #
# plan
# --------------------------------------------------------------------------- #

@dataclass
class Segment:
    kind: str                       # intro | body
    src_start_bar: int | None       # source bars [start, end); None for the generated intro
    src_end_bar: int | None         # body: end of chorus 2 (audio plays on as release)
    out_start_bar: int
    out_end_bar: int
    label: str = ""
    pickup_s: float = 0.0           # vocal lead-in carried before the first downbeat
    first_word_s: float | None = None
    tail_mute_until_s: float | None = None   # previous line's word muted after the one


@dataclass
class EditPlan:
    segments: list[Segment]         # the intro, then the body
    cue_bar: int                    # source bar the intro hands over to
    mix_chorus: dict                # {"start_bar", "end_bar", "index"} (source)
    exit_out_bar: int               # output bar where the mix-out window ends
    window_out_bars: tuple[int, int]
    tempo_hold_out_bar: int         # output bar of the mix chorus start
    warnings: list[str] = field(default_factory=list)
    structure_source: str = ""
    played_s: float = 0.0           # seconds heard in the mix (edit_played_s)
    budget_s: float | None = None

    def to_json(self) -> dict:
        d = asdict(self)
        d["window_out_bars"] = list(self.window_out_bars)
        return d


def snap_to_words(words: list[dict], t: float | None, tol: float = 0.35) -> float | None:
    """Section first-word time snapped to this edition's nearest ASR word start
    (structure.json may come from another aligner); unchanged when none is near.
    A calibrated onset inside a sung word is that word (ASR starts run early): it stays,
    unless a word start is within ``STRADDLE_S``, rather than jump to the next word and
    drop the first one."""
    if t is None or not words:
        return t
    w = min(words, key=lambda w: abs(w["start"] - t))
    d = abs(w["start"] - t)
    if d > STRADDLE_S and any(u["start"] < t < u["end"] for u in words):
        return float(t)
    return float(w["start"]) if d <= tol else float(t)


def _lead_in(fw: float | None, start_s: float, words: list[dict] | None = None) -> float:
    """Vocal lead-in carried before a block's downbeat: any first word starting
    before the one is a pickup (even 0.3 beat early: its consonant would otherwise be
    cut by the join), carried from ``PICKUP_PREROLL_S`` before its ASR start, but
    never into the previous word (``PREROLL_GAP_S`` after its end)."""
    if fw is None or fw >= start_s:
        return 0.0
    pre = PICKUP_PREROLL_S
    if words:
        ends = [w["end"] for w in words if w["start"] < fw - 0.01 and w["end"] <= fw + 0.01]
        if ends:
            pre = min(pre, max(0.0, fw - max(ends) - PREROLL_GAP_S))
    return float(start_s - fw + pre)


def _tail_until(words: list[dict], start_s: float, fw: float | None,
                bar_s: float) -> tuple[float | None, float | None]:
    """(end of the previous line still sounding after the downbeat or None, the block's
    own first word). The previous line is the word reaching the one plus the words
    running on from it without a phrase gap (``PHRASE_GAP_S``); the next word is the
    block's own, also when the structure's first word lies later (another aligner, or
    vocables skipped): sung words are not muted on its say-so."""
    if fw is None or fw < start_s:          # a pickup (``_lead_in``): nothing to mute
        return None, fw
    after = [w for w in words if w["start"] >= start_s - DOWNBEAT_TOL_S]
    end = max((w["end"] for w in words if start_s - 2 * bar_s <= w["start"] < start_s - DOWNBEAT_TOL_S),
              default=-math.inf)
    tail = None
    if end >= start_s - STRADDLE_S:         # a line reaches the one
        while after and after[0]["start"] < fw - DOWNBEAT_TOL_S and after[0]["start"] - end < PHRASE_GAP_S:
            end = max(end, after.pop(0)["end"])
        tail = end if end > start_s + 0.05 else None
    own = min(fw, after[0]["start"]) if after else fw
    return (None if tail is None else min(tail, own)), own


def _body_segment(head: dict, start: int, end: int, label: str, bars: np.ndarray, bar_s: float,
                  words: list[dict]) -> tuple[Segment, list[str]]:
    """The body: its first word (snapped to the ASR), its pickup lead-in (a lead-in over
    one bar moves the cut a bar earlier) and a previous-line tail to mute."""
    warnings = []
    start_s = float(bars[start])
    fw = snap_to_words(words, head.get("first_word_s"))
    lead = _lead_in(fw, start_s, words)
    if lead > bar_s and start > 0:
        # never chop the first word: a lead-in longer than a bar moves the cut back a bar
        warnings.append(f"{label}: first word {lead:.2f} s before bar {start}; cut moved to bar {start - 1}")
        start -= 1
        start_s = float(bars[start])
        lead = min(_lead_in(fw, start_s, words), bar_s)
    tail, fw = _tail_until(words, start_s, fw, bar_s)
    return Segment("body", int(start), int(end), INTRO_BARS, INTRO_BARS + end - start, label=label,
                   pickup_s=round(lead, 4), first_word_s=fw, tail_mute_until_s=tail), warnings


def edit_played_s(segs: list[Segment], bars: np.ndarray, bar_s: float) -> float:
    """Seconds a song is heard in the mix (DJAI-075): from its intro entering under the
    previous song (output bar 0) to the end of its mix chorus, where it is gone after
    the handover -- at the song's own tempo (the mix plays it at the pair's midpoint
    tempo, <= 10 BPM away, so a few % either way)."""
    return float(INTRO_BARS * bar_s + sum(float(bars[s.src_end_bar] - bars[s.src_start_bar])
                                          for s in segs if s.kind != "intro"))


def plan_edit(structure: dict, analysis: dict | None, grid: Grid, *,
              words: list[dict] | None = None, max_play_s: float | None = MAX_PLAY_S) -> EditPlan:
    """The intro and the body with their source bar ranges, and the mix-out window in
    output bars. The body is the song as recorded from verse 1 (chorus 1 when the song
    opens with it) through chorus 2; ``analysis`` is not needed to choose it.

    ``max_play_s`` (DJAI-075, default ``MAX_PLAY_S``; None or <= 0: no limit): a longer
    plan is kept whole and warned about, never shortened by skipping a section."""
    words = words or []
    bars = grid.bars
    nb = len(bars)
    bar_s = float(grid.bar_period)
    choruses = sorted(structure.get("choruses") or [], key=lambda c: c["start_bar"])
    if not choruses:
        raise ValueError("DJ edit needs at least one chorus (structure has none)")
    warnings = list(structure.get("warnings") or [])
    full = full_choruses(choruses)
    if len(full) < len(choruses):
        warnings.append("ignored short chorus snippets: " + ", ".join(
            f"{c['start_bar']}-{c['end_bar']}" for c in choruses if c not in full))
    verse1 = structure.get("verse1")
    mixc, fallback = chorus_two(verse1, full)
    if fallback:
        warnings.append(fallback)
    mix_end = int(min(mixc["end_bar"], nb - 1))
    if mix_end < mixc["end_bar"]:
        warnings.append(f"mix chorus end bar {mixc['end_bar']} beyond the grid; clamped to {mix_end}")
    start = song_start_bar(verse1, full)
    opens_with_verse = verse1 is not None and int(verse1["start_bar"]) == start
    head = verse1 if opens_with_verse else full[0]
    label = f"{'verse 1' if opens_with_verse else 'chorus 1'} -> mix chorus"
    body, body_warnings = _body_segment(head, start, mix_end, label, bars, bar_s, words)
    warnings += body_warnings
    segs = [Segment("intro", None, None, 0, INTRO_BARS, label="8-bar intro (own stems)"), body]
    played_s = edit_played_s(segs, bars, bar_s)
    budget = float(max_play_s) if max_play_s and max_play_s > 0 else None
    if budget is not None and played_s > budget + PLAY_TOL_S:
        warnings.append(f"DJAI-075: the song plays {played_s:.0f} s, over the {budget:.0f} s limit; "
                        "no section is skipped to fit (DJAI-482)")
    mixs = int(mixc["start_bar"])
    if mix_end - mixs < MIX_WINDOW_BARS:
        warnings.append(f"mix chorus is {mix_end - mixs} bars: the 8-bar mix-out window starts before it")
    exit_out = body.out_end_bar
    return EditPlan(segments=segs, cue_bar=int(body.src_start_bar),
                    mix_chorus={"start_bar": mixs, "end_bar": mix_end, "index": mixc.get("index")},
                    exit_out_bar=int(exit_out),
                    window_out_bars=(int(exit_out - MIX_WINDOW_BARS), int(exit_out)),
                    tempo_hold_out_bar=int(body.out_start_bar + mixs - body.src_start_bar),
                    warnings=warnings,
                    structure_source=str(structure.get("_loaded_from") or structure.get("source") or ""),
                    played_s=round(played_s, 2), budget_s=budget)


# --------------------------------------------------------------------------- #
# render
# --------------------------------------------------------------------------- #

def _rms_db_frames(x: np.ndarray, win: int) -> np.ndarray:
    m = x.mean(axis=1).astype(np.float64) if x.ndim == 2 else x.astype(np.float64)
    n = len(m) // win
    if n == 0:
        return np.full(1, -120.0)
    return 10 * np.log10(np.mean(m[:n * win].reshape(n, win) ** 2, axis=1) + 1e-12)


def _vocal_floor_db(voc: np.ndarray) -> float:
    db = _rms_db_frames(voc, 882)
    return max(float(np.percentile(db, 95)) - 20.0, VOCAL_FLOOR_MIN_DB)


def _quietest(voc: np.ndarray, lo: int, hi: int, rate: int) -> int:
    """Frame of the quietest 10 ms vocal window in [lo, hi) (a gap between words)."""
    lo, hi = max(0, lo), min(len(voc), hi)
    win = int(0.01 * rate)
    if hi - lo < 2 * win:
        return hi
    db = _rms_db_frames(voc[lo:hi], win)
    return lo + int(np.argmin(db)) * win


def _vocal_gain(out_m: np.ndarray, out_v: np.ndarray, a: int, g: np.ndarray) -> None:
    """Scale the vocal component of out[a:a+len(g)] by g (instruments untouched)."""
    b = min(len(out_m), a + len(g))
    a0 = max(0, a)
    g = g[a0 - a:b - a].astype(np.float32)[:, None]
    out_m[a0:b] -= out_v[a0:b] * (1 - g)
    out_v[a0:b] *= g


def _fills_module():
    try:
        from . import fills     # deferred: optional module, absent -> the fx fallback in place_join_fill
        return fills
    except ImportError:
        return None


def place_join_fill(out_m: np.ndarray, end: int, bar_len: int, beats_per_bar: int, rate: int,
                    bpm: float, seed: int, *, context: str = "chorus_to_verse",
                    energy: float = 0.5, fallback: bool = True, fill_db: float = 0.0,
                    avoid: str | None = None) -> dict:
    """Fill ending exactly at frame ``end`` (in place): ``fills.choose_fill`` /
    ``make_fill`` / ``place_fill`` when fills.py is present, else (``fallback``) a
    half-bar ``fx.sweep_for('intro_end')`` cue.

    The level is set against what the listener expects there (the same span one
    and two bars earlier, ``fills.novelty_audibility``) with the edit-join
    full-band cap ``fills.JOIN_FULLBAND_MAX_DB``; ``fill_db`` (revise loop) raises
    the target and the floor by that much (negative: lowers them and the cap).
    ``avoid``: a fill kind not to pick (``fills.choose_fill``)."""
    from .fx import sweep_for       # deferred: fx imports scipy.signal, kept off the module import path

    ref = np.array(out_m[max(0, end - bar_len):end])
    info = {"end_frame": int(end), "context": context}
    fills = _fills_module()
    if fills is not None:
        try:
            ch = fills.choose_fill(context, bpm, energy, seed, avoid=avoid)
            f = fills.make_fill(ch.kind, 60.0 / bpm, rate, length_beats=ch.length_beats,
                                music_ref=ref, seed=seed, style=ch.style, energy=energy)
            n = len(f[0])
            expect = [np.array(out_m[end - k * bar_len - n:end - k * bar_len]) for k in (1, 2)
                      if end - k * bar_len - n >= 0]
            fd = float(fill_db)
            target = float(np.clip(fills.AUDIBLE_TARGET_DB + JOIN_TARGET_MARGIN_DB + fd, 0.0, 12.0))
            cap = getattr(fills, "JOIN_FULLBAND_MAX_DB", fills.FULLBAND_MAX_DB) + min(0.0, fd)
            kw = {"target_db": target, "fullband_max_db": cap, "expect": expect or None} \
                if hasattr(fills, "novelty_audibility") else {}
            placed = fills.place_fill(out_m, f, end, ch.level_db + fd, None, rate=rate, **kw)
            info.update(source="fills", kind=ch.kind, length_beats=ch.length_beats,
                        level_db=ch.level_db + fd, style=ch.style,
                        **{k: placed[k] for k in ("start_frame", "gain_db", "limit", "audible",
                                                  "fullband_max_db")
                           if isinstance(placed, dict) and k in placed})
            if fd:
                info["fill_db_override"] = fd
            nov = ((placed.get("audibility") or {}).get("novelty") or {}) if isinstance(placed, dict) else {}
            if nov:
                info["novelty_snr_db"] = min(nov["region_snr_db"], nov["phone_region_snr_db"])
                info["novelty_fullband_db"] = max(nov["fullband_db"], nov["phone_fullband_db"])
            return info
        except Exception as exc:          # keep rendering; record why the bank was not used
            info["fills_error"] = f"{type(exc).__name__}: {exc}"
    if not fallback:
        info["source"] = None
        return info
    for k in range(8):
        pcm, preset = sweep_for("intro_end", bar_len, rate, ref, seed=seed + 101 * k, half_bar=True,
                                beats_per_bar=beats_per_bar)
        if preset.anchor == "end":
            break
    n = min(len(pcm), end)
    out_m[end - n:end] += pcm[len(pcm) - n:]
    info.update(source="fx.sweep_for", kind=preset.name, frames=int(n))
    return info


def _pickup_frames(voc: np.ndarray, bars: np.ndarray, rate: int, seg: Segment, bar_len: int,
                   floor: float) -> tuple[int, bool]:
    """(pickup frames of the body, pickup dropped because the vocal stem is silent there)."""
    a = _f(bars, seg.src_start_bar, rate)
    P = int(min(round(seg.pickup_s * rate), bar_len, a))
    if P and float(_rms_db_frames(voc[a - P:a], int(0.02 * rate)).max()) <= floor:
        return 0, True
    return P, False


def _mute_block_start(out_m: np.ndarray, out_v: np.ndarray, off: int, voc: np.ndarray, a: int, seg: Segment,
                      rate: int, floor: float) -> dict:
    """Previous-line word tail at the body's start: mute the vocal up to the gap before the
    body's own first word (or ramp it in when singing crosses the one with no word)."""
    if seg.tail_mute_until_s is None:
        # sung across the one with no word for the ASR to mute, and no pickup: no splice
        e = int(ENTRY_FADE_S * rate)
        if not seg.pickup_s and a >= e and float(_rms_db_frames(voc[a - e:a], e).max()) > floor:
            _vocal_gain(out_m, out_v, off, np.linspace(0, 1, e, dtype=np.float32))
            return {"entry_fade_s": ENTRY_FADE_S}
        return {}
    t_end = int(round(seg.tail_mute_until_s * rate))
    fw = int(round((seg.first_word_s if seg.first_word_s is not None else seg.tail_mute_until_s) * rate))
    cut = _quietest(voc, min(t_end, fw) - int(0.15 * rate), fw + int(0.05 * rate), rate)
    cut = max(a + 1, min(cut, fw))
    L = cut - a
    nf = min(int(MUTE_FADE_S * rate), L)
    # vocal silent from the body's one, back to full exactly at `cut`
    g = np.concatenate((np.zeros(L - nf, np.float32), np.linspace(0, 1, nf, dtype=np.float32)))
    _vocal_gain(out_m, out_v, off, g)
    return {"muted_tail_s": round(L / rate, 3)}


def _prepared_timeline(tl: dict, ep: EditPlan, join: dict, bars: np.ndarray, rate: int,
                       total: int) -> dict:
    """The intro's timeline extended with the body's bar frames, the plan and the join
    in output seconds (shaped like ``intro.prepare_track``)."""
    start = ep.segments[1].src_start_bar
    off, a = join["out_frame"], join["src_frame"]
    bf = list(tl["bar_frames"][:INTRO_BARS])
    bf += [off + _f(bars, j, rate) - a for j in range(start, len(bars)) if _f(bars, j, rate) - a < total - off]
    # output seconds for the report
    ej = ep.to_json()
    for sj in ej["segments"]:
        i0, i1 = sj["out_start_bar"], sj["out_end_bar"]
        sj["out_start_s"] = round(bf[i0] / rate, 3) if i0 < len(bf) else None
        sj["out_end_s"] = round(bf[i1] / rate, 3) if i1 < len(bf) else round(total / rate, 3)
        if sj["src_start_bar"] is not None:
            sj["src_start_s"] = round(float(bars[sj["src_start_bar"]]), 3)
            sj["src_end_s"] = round(float(bars[min(sj["src_end_bar"], len(bars) - 1)]), 3)
    join["out_s"] = round(off / rate, 4)
    # source-grid rounding of the cut (the join itself is an exact frame)
    join["src_grid_err_ms"] = round((a / rate - float(bars[start])) * 1000, 4)
    tl = dict(tl)
    tl.update(bar_frames=bf, cue_bar_source=int(start), edit=_py(ej), joins=_py([join]),
              segment_out_frames=[int(off)], segment_src_frames=[[int(a), int(a + total - off)]])
    return tl


def words_prepared_s(words: list[dict], tl: dict, rate: int) -> list[tuple[float, float]]:
    """The ASR words as (start_s, end_s) on the prepared deck's own timeline (``tl``'s segment frames), for the clash guard:
    a word belongs to the block whose source frames hold its start, and a word running past the block's end is cut there.
    The generated intro has no words; a deck without ASR words gives []."""
    out = []
    for (a, b), o in zip(tl["segment_src_frames"], tl["segment_out_frames"]):
        for w in words or []:
            s, e = float(w["start"]) * rate, float(w["end"]) * rate
            if a <= s < b:
                out.append(((o + s - a) / rate, (o + min(e, b) - a) / rate))
    return sorted(out)


def render_edit(mix: np.ndarray, stems: dict, grid: Grid, ep: EditPlan, rate: int, *,
                seed: int = 0, fills: bool = True,
                overrides: dict | None = None) -> tuple[dict, dict]:
    """Render the edit. Returns ({"mix", "vocals"}, timeline) shaped like
    ``intro.prepare_track`` (bar_frames, prefix_frames, pickup_frames, donor, bed...)
    plus ``edit`` (plan with output seconds) and ``joins``."""
    ov = overrides or {}
    voc, bars = stems["vocals"], grid.bars
    bar_len = int(round(grid.bar_period * rate))
    seg = ep.segments[1]
    floor = _vocal_floor_db(voc)
    pickup, silent = _pickup_frames(voc, bars, rate, seg, bar_len, floor)
    intro_ov = {k: ov[k] for k in ("donor_exclude", "intro_gain_db", "intro_other_db", "loop_xfade_beats")
                if k in ov}
    pcm0, tl = prepare_track(mix, stems, grid, seg.src_start_bar, rate, donor_phase_bar=seg.src_start_bar,
                             pickup_frames=pickup, **({"overrides": intro_ov} if intro_ov else {}))
    off = tl["prefix_frames"]
    a = _f(bars, seg.src_start_bar, rate)
    out_m = np.concatenate((pcm0["mix"][:off], mix[a:])).astype(np.float32)
    out_v = np.concatenate((pcm0["vocals"][:off], voc[a:])).astype(np.float32)
    del pcm0
    fin = int(FADE_IN_S * rate)
    ramp = np.linspace(0, 1, fin, dtype=np.float32)[:, None]
    out_m[off:off + fin] *= ramp
    out_v[off:off + fin] *= ramp
    join = {"kind": "intro->body", "out_frame": int(off), "src_bar": int(seg.src_start_bar), "src_frame": int(a),
            "pickup_frames": int(tl["pickup_frames"]), **({"pickup_dropped_silent": True} if silent else {}),
            "fill": {"source": "intro roll/lift (intro_audio.make_intro)"}}
    if fills:
        # the intro already ends in its own drum roll/lift; add the fill bank's
        # intro_end fill on top when fills.py is present (no fx fallback here)
        f0 = place_join_fill(out_m, off, bar_len, grid.beats_per_bar, rate, float(grid.bpm), seed,
                             context="intro_end", energy=0.6, fallback=False,
                             fill_db=float(ov.get("fill_db", 0.0)), avoid=ov.get("cue_fill_avoid"))
        if f0.get("source"):
            join["fill"] = {**f0, "plus": "intro roll/lift (intro_audio.make_intro)"}
        elif f0.get("fills_error"):
            join["fill"]["fills_error"] = f0["fills_error"]
    join.update(_mute_block_start(out_m, out_v, off, voc, a, seg, rate, floor))
    total = len(out_m)
    timeline = _prepared_timeline(tl, ep, join, bars, rate, total)
    # a clip edge that is not already at zero gets the 5 ms ramp (the intro's first frame, the release's last)
    return {"mix": declick(out_m, rate), "vocals": declick(out_v, rate)}, timeline


def word_checks(ep: EditPlan, tl: dict, words: list[dict], grid: Grid, rate: int,
                vocals: np.ndarray | None = None) -> list[dict]:
    """First sung word after every join, in output time and beats from the join's one.

    ASR word start (``offset_beats``) and, with the source ``vocals`` stem, the
    first vocal onset of the block's own singing (``onset_beats``: 20 ms RMS above
    the song's p95 - 20 dB, from the carried pickup or the end of a muted tail).
    ``beat1`` = that onset (else the ASR word) is a carried pickup or lies within
    beat 1 of the block (offset < 1 beat); advisory, ASR/energy estimates. When the
    planned pickup was dropped because the vocal stem is silent before the cut and the
    measured onset is after the one, ``offset_beats`` is that onset (the ASR start was
    early; kept as ``offset_beats_asr``, ``asr_start_early``)."""
    bars = grid.bars
    beat_s = 60.0 / grid.bpm
    segs = [s for s in ep.segments if s.kind != "intro"]
    floor = _vocal_floor_db(vocals) if vocals is not None else None
    res = []
    for k, s in enumerate(segs):
        S = float(bars[s.src_start_bar])
        J = tl["segment_out_frames"][k] / rate
        jn = tl["joins"][k] if k < len(tl.get("joins", [])) else {}
        onset = None
        if vocals is not None:
            P = jn.get("pickup_frames", 0) / rate
            a = S - P if P else S + jn.get("muted_tail_s", 0.0)
            seg = vocals[int(a * rate):int((S + 2 * grid.bar_period) * rate)]
            win = int(0.02 * rate)
            db = _rms_db_frames(seg, win)
            hit = np.nonzero(db > floor)[0]
            onset = (a + hit[0] * win / rate) if len(hit) else None
        lo = S - (s.pickup_s if s.pickup_s else 0.0) - 0.05
        cand = [w for w in words if w["start"] >= lo and w["start"] < S + 2 * grid.bar_period]
        if s.tail_mute_until_s is not None:
            cand = [w for w in cand if w["start"] >= (s.first_word_s or S) - DOWNBEAT_TOL_S]
        r = {"block": s.label, "join_out_s": round(J, 3), "first_word": None}
        if onset is not None:
            r.update(onset_out_s=round(J + onset - S, 3), onset_beats=round((onset - S) / beat_s, 2))
        if cand:
            w = cand[0]
            r.update(first_word=w["word"], word_out_s=round(J + w["start"] - S, 3),
                     offset_beats=round((w["start"] - S) / beat_s, 2))
        if (jn.get("pickup_dropped_silent") and onset is not None and onset >= S - DOWNBEAT_TOL_S
                and r.get("offset_beats") is not None and r["offset_beats"] < 0):
            # the ASR start lies in vocal-stem silence before the cut (Whisper starts a
            # line early after a rest): the word is sung after the one, nothing to carry
            r.update(offset_beats_asr=r["offset_beats"], offset_beats=r["onset_beats"],
                     asr_start_early=True)
        ref = r.get("onset_beats", r.get("offset_beats"))
        r["pickup_carried"] = bool(jn.get("pickup_frames"))
        r["beat1"] = None if ref is None else bool(-grid.beats_per_bar <= ref < 1.0)
        res.append(r)
    return res


def build_edit_deck(name: str, rec: dict, mix: np.ndarray, stems: dict, grid: Grid,
                    work_dir: str | Path, *, last: bool, rate: int, outro: bool = True,
                    sections: str = "auto", overrides: dict | None = None,
                    max_play_s: float | None = MAX_PLAY_S):
    """mix.Deck for the DJ edit + its timeline (cli.build_deck, ``--style djedit``).
    ``overrides``: per-deck revise-loop parameters (see the module doc);
    ``overrides['max_play_s']`` replaces ``max_play_s`` (DJAI-075 budget, None = off).
    Every song, the last included, ends on its mix chorus: the last song with an 8-bar outro bed
    (``outro``), or else a fade-out over ``END_FADE_BARS`` bars."""
    # deferred: the mix package pulls in scipy and the whole mixer, imported when a deck is built
    from .mix import Deck, add_outro
    from .mix.deck import entry_bass_of, exit_stems_of     # deferred: same reason (mix package)

    words = load_words(work_dir, rec)
    st = load_structure(work_dir, rec, words, mode=sections)
    ov = overrides or {}
    budget = ov["max_play_s"] if "max_play_s" in ov else max_play_s
    ep = plan_edit(st, rec, grid, words=words, max_play_s=budget)
    pcm, tl = render_edit(mix, stems, grid, ep, rate, seed=zlib.crc32(name.encode()),
                          overrides=overrides)
    bars = list(tl["bar_frames"])
    bar_len = int(round(grid.bar_period * rate))
    if bars[-1] + bar_len <= len(pcm["mix"]):
        bars.append(bars[-1] + bar_len)
    if last and bars[-1] < len(pcm["mix"]):
        bars.append(len(pcm["mix"]))
    s0 = ep.segments[1]
    checks = word_checks(ep, tl, words, grid, rate, vocals=stems["vocals"])
    first_w = checks[0].get("word_out_s") if checks else None
    entry = None
    if s0.first_word_s is not None:
        entry = {"onset_s": float(s0.first_word_s), "pickup": bool(s0.pickup_s > 0),
                 "cue_bar": int(s0.src_start_bar), "source": "djedit first word"}
    deck = Deck(name=name, mix=pcm["mix"], vocals=pcm["vocals"], bar_frames=bars,
                bpm=played_bpm(bars, grid, rate), beats_per_bar=grid.beats_per_bar,
                info={"pickup_frames": tl["pickup_frames"], "cue_bar": int(s0.src_start_bar),
                      "vocal_entry": entry, "donor_bar": tl["donor"]["bar"],
                      "donor_metrics": tl["donor"]["metrics"],
                      "bed_policy": tl["donor"].get("bed_policy"),
                      "loop_seam": (tl.get("intro_info") or {}).get("loop_seam"),
                      "choruses": [{"start_bar": c["start_bar"], "end_bar": c["end_bar"]}
                                   for c in st["choruses"]],
                      "first_vocal_s": float(grid.bars[s0.src_start_bar]),
                      "tempo_hold_bar": ep.tempo_hold_out_bar, "style": "djedit",
                      "played_s": ep.played_s,
                      "max_play_s": ep.budget_s,
                      "words_prepared_s": words_prepared_s(words, tl, rate)})
    if tl.get("bed_other_prefix") is not None:
        deck.intro_other = tl["bed_other_prefix"]
    deck.entry_bass = entry_bass_of(stems, tl["segment_out_frames"][0], tl["segment_src_frames"][0], bars)
    deck.info["djedit"] = {"plan": tl["edit"], "joins": tl["joins"], "first_words": checks,
                           "structure_source": ep.structure_source, "warnings": list(ep.warnings),
                           "first_word_out_s": first_w,
                           "played_s": ep.played_s, "max_play_s": ep.budget_s}
    exit_info = {"after_chorus": ep.mix_chorus.get("index"), "source_bar": ep.mix_chorus["end_bar"],
                 "source_s": float(grid.bars[ep.mix_chorus["end_bar"]]), "style": "djedit",
                 "prepared_bar": ep.exit_out_bar, "window_out_bars": list(ep.window_out_bars),
                 "policy": "mix chorus end exact"}
    if not last:
        deck.exit_bar = ep.exit_out_bar
        deck.info["exit"] = exit_info
        deck.exit_stems = exit_stems_of(len(deck.mix), stems, tl["segment_out_frames"][-1], tl["segment_src_frames"][-1][0],
                                        bars, ep.exit_out_bar)
    else:
        exit_bar = ep.exit_out_bar
        assert exit_bar < len(deck.bar_frames), \
            f"mix chorus end bar {exit_bar} is past the deck's last bar line {len(deck.bar_frames) - 1}"
        if outro:
            # 8-bar outro from the intro bed right after the edit's mix chorus.
            # add_outro maps a source bar via the timeline's cue (8 + bar - cue); passing
            # cue_bar_source = 8 makes the "source bar" the prepared bar itself.
            add_outro(deck, {**tl, "cue_bar_source": INTRO_BARS}, exit_bar, rate)
            deck.info["exit"] = {**exit_info, "outro": True}
        else:
            _fade_out_on_chorus_end(deck, exit_bar)
            deck.info["exit"] = {**exit_info, "fade_bars": END_FADE_BARS}
    return deck, tl


def _fade_out_on_chorus_end(deck, exit_bar: int) -> None:
    """The last song with no outro bed ends on its mix chorus (the verse after it is never played): the deck is cut on
    the chorus's last bar line and fades out over the ``END_FADE_BARS`` bars before it."""
    cut = deck.bar_frames[exit_bar]
    n = cut - deck.bar_frames[exit_bar - END_FADE_BARS]
    gain = (0.5 + 0.5 * np.cos(np.linspace(0.0, np.pi, n))).astype(np.float32)[:, None]
    deck.mix, deck.vocals = deck.mix[:cut].copy(), deck.vocals[:cut].copy()
    deck.mix[cut - n:] *= gain
    deck.vocals[cut - n:] *= gain
    deck.bar_frames = deck.bar_frames[:exit_bar + 1]
    deck.exit_bar = exit_bar
