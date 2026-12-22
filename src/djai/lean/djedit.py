"""DJ edit format (record-pool style edits) for DJ trim mixes.

Every song is rebuilt from blocks cut exactly on the one (downbeat), sample-accurate:

    [8-bar intro from the song's own stems]      (intro.prepare_track; cue = next block)
    -> [one full chorus, copied]                 (chorus_copy: a clean chorus occurrence)
    -> [original audio from verse 1's downbeat through the chorus that follows verse 1]
                                                 (body; that chorus is the "mix chorus")

and the mix goes out in the last 8 bars of the mix chorus (the next song's intro
overlaps them; ``mix.plan``/``mix.render`` unchanged). When the song itself starts
with its chorus (chorus before verse 1) nothing is pasted: intro -> original from
chorus 1, and the mix chorus is the next chorus.

Joins
-----
* Every block starts on a source grid downbeat and lands on an output downbeat
  exactly (integer frames, no resampling); block-to-block joins use an 8 ms
  equal-power crossfade that *ends* on the downbeat, so the new block's first
  transient plays at full level and the old block is gone at the one.
* Pickups: a section whose first word starts before its downbeat (by any amount)
  keeps that word -- its vocal stem is carried over the end of the preceding block
  from ``PICKUP_PREROLL_S`` (0.15 s) before the word's ASR start (never into the
  previous word), at most one bar; a longer lead-in moves the cut one bar earlier
  instead. The preceding block's own vocal is ducked over 60 ms before the pickup.
* Word tails: the last word of the copied chorus is not chopped -- its vocal stem
  continues over the join for up to half a beat with an equal-power fade (stopped
  before the next word of the original and the next block's first word). When the
  line runs straight on past the cut (no room for a tail, e.g. the next section's
  pickup at the end of the copy) the vocal stops in the gap before that line instead.
  A word of the *previous* line that is still sounding at a block's first downbeat
  (e.g. "...in my head" landing on the chorus one), with the words running on from
  it without a phrase gap, is muted from the block start (and in the join's pre-roll)
  up to the vocal gap before the block's own first word, because the listener did
  not hear that line. Words after that gap are never muted. Vocal sounding across
  the one that the ASR has no word for enters with an ``ENTRY_FADE_S`` ramp.
* Fills: the intro -> first block join keeps the intro's own drum roll/lift
  (``intro_audio.make_intro``); every block-to-block join gets a fill ending on
  the downbeat from ``fills.py`` (``choose_fill``/``make_fill``/``place_fill``)
  when present, else a half-bar ``fx.sweep_for('intro_end')`` cue.

* Fill levels are judged the way a listener hears them: what the fill adds over
  the same span one and two bars earlier (``fills.novelty_audibility``), at up
  to ``fills.JOIN_FULLBAND_MAX_DB`` full band (a little more room than inside a
  phrase, still under the music).
* Chorus copy -> verse (energy falls by nature): when the verse's first 2 bars
  are > ``CARRY_MIN_DROP_DB`` under the chorus's last 2, the chorus's last groove
  bar of drums (its penultimate bar, high-passed at 150 Hz so the verse keeps one
  kick) keeps playing under the verse's first bar at ``CARRY_DB``, fading out
  across it -- the chorus energy rides into the downbeat and eases off (real song
  audio, no gain change on the verse), placed beat by beat on the verse's
  own beats (tempo-curve grids jitter ~0.3 % bar to bar). A drop over
  ``VERSE_LIFT_MIN_DROP_DB`` (the full copied chorus vs a quiet verse, up to 10 LU)
  also gets a gentle verse fader lift (``verse_lift``: gain only, <= 3 dB, back to
  0 dB by the verse's bar 8, never over the edit's own peak).
* ``overrides`` (revise loop, ``render_edit``/``build_edit_deck``): ``fill_db``
  (raise/lower join fills: target and level, negative also lowers the cap),
  ``carry_db``/``carry_bars`` (force/strengthen the drum carry), the intro's
  ``donor_exclude``/``intro_gain_db``/``intro_other_db``/``loop_xfade_beats``, and
  ``cue_fill_avoid`` (set by ``cli.render_songs``: the previous song's cue fill kind,
  not repeated back to back, DJAI-090).

Duration budget (DJAI-075): no song is heard longer than ``MAX_PLAY_S`` (120 s, from
its intro entering under the previous song to the end of its mix chorus;
``plan_edit(max_play_s=...)``, per deck ``overrides['max_play_s']``, None = off).
``plan_edit`` picks the richest variant that fits: ``full`` -> ``verse_trim`` (verse 1
from its first line in 8-bar phrases, cut on the one to a later section start leading
into the mix chorus) -> ``skip_verse`` (copy -> post-chorus/hook/drop or another
high-energy block / a non-verse lead-in -> mix chorus) -> ``mix_chorus_only`` (intro ->
mix chorus; 16-bar mix choruses still mix out in their last 8 bars). Ties go to the
plan with a lead-in, clean cuts, then ``bar_energy``. ``EditPlan.edit_variant`` /
``played_s`` and ``deck.info['edit_variant'|'played_s']`` record the choice.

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

from .fades import correlation, crossfade_gains, declick
from .grid import Grid, played_bpm
from .intro import prepare_track
from .loudness import rms_db
from .lyrics import normalize
from .sections import is_instrumental

INTRO_BARS = 8
MIX_WINDOW_BARS = 8
MIN_CHORUS_BARS = 8
XFADE_S = 0.008            # equal-power crossfade at block joins, ending on the downbeat
FADE_IN_S = 0.003          # intro -> first block (as intro.prepare_track)
END_FADE_BARS = 2          # the last song without an outro bed fades out over this many bars to its mix chorus's end
PICKUP_PREROLL_S = 0.15    # vocal carried before a pickup word's ASR start: ASR starts run late of
                           # the consonant onset ('S' of "Say", "Si"); bounded by the previous word's end
PREROLL_GAP_S = 0.02       # ... the carry starts at least this long after the previous word ends
DUCK_S = 0.06              # outgoing vocal fade before an incoming pickup
MUTE_FADE_S = 0.015        # fade back in after a muted previous-line tail
VOCAL_TAIL_BEATS = 0.5     # outgoing word tail carried across a join
ENTRY_FADE_S = 0.05        # vocal ramp when a block's one falls inside singing the ASR has no word for
DOWNBEAT_TOL_S = 0.02      # a word starting within 20 ms before the one is "on" it
STRADDLE_S = 0.06          # ...or within 60 ms after it
PHRASE_GAP_S = 0.25        # a gap this long between words separates two lines
VOCAL_FLOOR_MIN_DB = -60.0 # vocal-stem activity floor never below this (silent stems)
JOIN_TARGET_MARGIN_DB = 1.5  # aim join fills this far over fills.AUDIBLE_TARGET_DB: the mix's tempo
                             # ramps, trims and limiter cost ~1.5 dB of measured novelty (v5..revise_b)
CARRY_MIN_DROP_DB = 3.0    # chorus copy -> verse: carry the chorus drums when the level falls more
CARRY_DB = -4.0            # carried chorus drums (high-passed) under the verse's first bar
CARRY_BARS = 1             # ... fading out over the last carried bar
CARRY_HP_HZ = 150.0        # no second kick/bass under the verse's own
VERSE_LIFT_MIN_DROP_DB = 6.0   # chorus copy -> verse: a bigger level drop also gets a gentle lift
VERSE_LIFT_MAX_DB = 3.0        # verse fader lift (gain only), held 2 bars, back to 0 dB by bar 8,
VERSE_LIFT_BARS = (2, 8)       # never above the edit's own peak elsewhere
# DJAI-075: in a DJ mix no song is heard longer than this (intro entering under the
# previous song -> gone after its own handover); per deck ``overrides['max_play_s']``
MAX_PLAY_S = 120.0
PLAY_TOL_S = 0.25              # grid rounding allowance on the budget
EDIT_VARIANTS = ("full", "verse_trim", "skip_verse", "mix_chorus_only")   # order of preference
TRIM_BLOCK_BARS = 8            # verse 1 is shortened by whole 8-bar phrases from its first line
HIGH_LABELS = ("postchorus", "hook", "drop")
LABEL_PRIOR_DB = {"chorus": 3.0, "postchorus": 2.0, "hook": 2.0, "drop": 2.0, "prechorus": 1.0,
                  "verse": 0.0, "inst": -0.5, "instrumental": -0.5, "bridge": -1.0,
                  "intro": -2.0, "outro": -2.0}
X_ENERGY_MARGIN_DB = 1.0       # another block counts as high-energy within this of the mix chorus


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


def pick_mix_chorus(verse1: dict | None, choruses: list[dict]) -> dict | None:
    """The chorus that follows verse 1; without a verse before chorus 1, the next chorus."""
    if not choruses:
        return None
    first = choruses[0]
    if verse1 is not None and verse1["start_bar"] < first["start_bar"]:
        after = [c for c in choruses if c["start_bar"] > verse1["start_bar"]]
        return after[0] if after else choruses[-1]
    later = [c for c in choruses if c["start_bar"] > first["start_bar"]]
    return later[0] if later else first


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
            "mix_chorus": pick_mix_chorus(verse1, choruses), "warnings": warnings}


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
    mixc = ok(st.get("mix_chorus"))
    if mixc is None:
        mixc = pick_mix_chorus(verse1, choruses)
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
    kind: str                       # intro | chorus_copy | body
    src_start_bar: int | None       # source bars [start, end); None for the generated intro
    src_end_bar: int | None         # body: end of the mix chorus (audio plays on as release)
    out_start_bar: int
    out_end_bar: int
    label: str = ""
    pickup_s: float = 0.0           # vocal lead-in carried before the first downbeat
    first_word_s: float | None = None
    tail_mute_until_s: float | None = None   # previous line's word muted after the one


@dataclass
class EditPlan:
    segments: list[Segment]
    paste: bool
    cue_bar: int                    # source bar the intro hands over to
    mix_chorus: dict                # {"start_bar", "end_bar"} (source)
    copy_of: dict | None            # source chorus that was copied
    exit_out_bar: int               # output bar where the mix-out window ends
    window_out_bars: tuple[int, int]
    tempo_hold_out_bar: int         # output bar of the mix chorus start
    warnings: list[str] = field(default_factory=list)
    structure_source: str = ""
    edit_variant: str = "full"      # EDIT_VARIANTS (DJAI-075 duration budget)
    played_s: float = 0.0           # seconds heard in the mix (edit_played_s)
    budget_s: float | None = None
    full_played_s: float = 0.0      # what the full plan would have played
    skipped_bars: list[int] = field(default_factory=list)   # source bars of [start, mix chorus) left out

    def to_json(self) -> dict:
        d = asdict(self)
        d["window_out_bars"] = list(self.window_out_bars)
        return d


def choose_copy(choruses: list[dict], mixc: dict) -> dict:
    """Clean chorus to paste: same length as the mix chorus (the edit keeps its
    phrase lengths), then highest confidence, then the mix chorus itself, then the
    earliest."""
    L = mixc["end_bar"] - mixc["start_bar"]

    def key(c):
        conf = c.get("confidence")
        return ((c["end_bar"] - c["start_bar"]) == L,
                round(float(conf), 1) if conf is not None else 0.0,
                c["start_bar"] == mixc["start_bar"], -c["start_bar"])
    return max(choruses, key=key)


def full_choruses(choruses: list[dict]) -> list[dict]:
    """Choruses of at least ``MIN_CHORUS_BARS`` (shorter hook snippets, e.g. a 4-bar
    vocal tag in the intro, neither count as 'the song starts with its chorus' nor
    get pasted); all of them when none is that long."""
    full = [c for c in choruses if c["end_bar"] - c["start_bar"] >= MIN_CHORUS_BARS]
    return full or list(choruses)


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


def _lab(sec: dict | None) -> str:
    """Normalised section label ('Post-Chorus' -> 'postchorus')."""
    return "".join(ch for ch in str((sec or {}).get("label") or "").lower() if ch.isalnum())


def _all_sections(structure: dict, choruses: list[dict], verse1: dict | None) -> list[dict]:
    """Every section of the structure (choruses and verse 1 included), one per start bar."""
    by: dict[int, dict] = {}
    for s in [*(structure.get("sections") or []), *choruses, *([verse1] if verse1 else [])]:
        try:
            k = int(s["start_bar"])
            int(s["end_bar"])
        except (KeyError, TypeError, ValueError):
            continue
        # choruses / verse 1 (the edit's own records) win over a plain sections entry
        if k not in by or s is verse1 or s in choruses:
            by[k] = s
    return [by[k] for k in sorted(by)]


def bar_energy(analysis: dict | None, sections: list[dict], nb: int) -> np.ndarray:
    """Heuristic per-bar energy (dB-like): the bar's ``bars.mix_db`` relative to the
    song's 90th percentile (clipped to [-12, +3]) plus a label prior
    (``LABEL_PRIOR_DB``: chorus > post-chorus/hook/drop > pre-chorus > verse > inst >
    bridge > intro/outro). Without ``mix_db`` only the prior counts. A ranking aid for
    choosing blocks, not a loudness measurement."""
    e = np.zeros(nb)
    db = ((analysis or {}).get("bars") or {}).get("mix_db") if isinstance(analysis, dict) else None
    if db is not None and len(db):
        x = np.asarray([np.nan if v is None else float(v) for v in db[:nb]], float)
        if np.isfinite(x).any():
            x = np.clip(x - np.nanpercentile(x, 90), -12.0, 3.0)
            e[:len(x)] = np.where(np.isfinite(x), x, -12.0)
    prior = np.zeros(nb)
    for s in sorted(sections, key=lambda s: s["start_bar"]):
        a, b = max(0, int(s["start_bar"])), min(nb, int(s["end_bar"]))
        prior[a:b] = LABEL_PRIOR_DB.get(_lab(s), 0.0)
    return e + prior


def _build_segments(blocks: list[tuple], bars: np.ndarray, bar_s: float,
                    words: list[dict]) -> tuple[list[Segment], list[str]]:
    """Intro + one Segment per (kind, label, section, start_bar, end_bar) block: the
    block's first word (snapped to the ASR), its pickup lead-in (a lead-in over one bar
    moves the cut a bar earlier) and a previous-line tail to mute."""
    warnings = []
    segs = [Segment("intro", None, None, 0, INTRO_BARS, label="8-bar intro (own stems)")]
    out = INTRO_BARS
    for kind, label, sec, s, e in blocks:
        start_s = float(bars[s])
        fw = snap_to_words(words, (sec or {}).get("first_word_s"))
        if sec is not None and int(sec.get("start_bar", s)) != s:
            fw = None           # a block not starting at its section's start: no section first word
        lead = _lead_in(fw, start_s, words)
        if lead > bar_s:
            # never chop the first word: a lead-in longer than a bar moves the cut back a bar
            warnings.append(f"{label}: first word {lead:.2f} s before bar {s}; cut moved to bar {s - 1}")
            s -= 1
            start_s = float(bars[s])
            lead = min(_lead_in(fw, start_s, words), bar_s)
        tail, fw = _tail_until(words, start_s, fw, bar_s)
        segs.append(Segment(kind, int(s), int(e), out, out + (e - s), label=label, pickup_s=round(lead, 4),
                            first_word_s=fw, tail_mute_until_s=tail))
        out += e - s
    return segs, warnings


def edit_played_s(segs: list[Segment], bars: np.ndarray, bar_s: float) -> float:
    """Seconds a song is heard in the mix (DJAI-075): from its intro entering under the
    previous song (output bar 0) to the end of its mix chorus, where it is gone after
    the handover -- at the song's own tempo (the mix plays it at the pair's midpoint
    tempo, <= 10 BPM away, so a few % either way)."""
    return float(INTRO_BARS * bar_s + sum(float(bars[s.src_end_bar] - bars[s.src_start_bar])
                                          for s in segs if s.kind != "intro"))


def _word_across(words: list[dict], t: float) -> bool:
    """A sung word still sounding across time ``t`` (a cut there chops it)."""
    return any(w["start"] < t - DOWNBEAT_TOL_S and w["end"] > t + 0.1 for w in words)


@dataclass
class _Anchors:
    """The chorus / verse 1 choices a plan is built around (``_resolve_anchors``)."""
    choruses: list[dict]
    verse1: dict | None
    mixc: dict                      # the chorus the mix goes out in
    mixs: int                       # ... its start bar
    mix_end: int                    # ... its end bar, clamped to the grid
    paste: bool                     # a chorus copy opens the edit (verse 1 comes before chorus 1)
    copy: dict | None
    warnings: list[str]


@dataclass
class _PlanCtx(_Anchors):
    """Everything the candidate generator and the evaluator share."""
    words: list[dict]
    bars: np.ndarray
    bar_s: float
    secs: list[dict]
    by_start: dict[int, dict]
    energy: np.ndarray
    lead: list[tuple]               # the chorus-copy block (empty without a paste)
    full: list[tuple]               # the untrimmed plan
    B0: int                         # first source bar of the head block
    head_sec: dict
    head_min: int
    head_name: str

    @property
    def nb(self) -> int:
        return len(self.bars)

    def sec_at(self, b: int) -> dict | None:
        inside = [s for s in self.secs if s["start_bar"] <= b < s["end_bar"]]
        return inside[-1] if inside else None

    def final(self, p: int) -> tuple:
        """The block from bar ``p`` through the mix chorus."""
        sec = self.by_start.get(p, self.mixc if p == self.mixs else None)
        lbl = "mix chorus" if p == self.mixs else f"{_block_name(sec, p)} -> mix chorus"
        return ("body", lbl, sec, p, self.mix_end)

    def head(self, H: int) -> tuple:
        """Verse 1 (or chorus 1) from its first line up to bar ``H``."""
        return ("head", f"{self.head_name} bars {self.B0}-{H}", self.head_sec, self.B0, H)


def _block_name(sec: dict | None, b: int) -> str:
    return f"{(sec or {}).get('label', 'bar')} @{b}"


def _resolve_anchors(structure: dict, nb: int) -> _Anchors:
    """Pick the mix chorus, the chorus to paste and whether the edit pastes one."""
    all_ch = sorted(structure.get("choruses") or [], key=lambda c: c["start_bar"])
    if not all_ch:
        raise ValueError("DJ edit needs at least one chorus (structure has none)")
    choruses = full_choruses(all_ch)
    warnings = list(structure.get("warnings") or [])
    if len(choruses) < len(all_ch):
        warnings.append("ignored short chorus snippets: " + ", ".join(
            f"{c['start_bar']}-{c['end_bar']}" for c in all_ch if c not in choruses))
    verse1 = structure.get("verse1")
    mixc = structure.get("mix_chorus")
    if mixc is None or not any(c["start_bar"] == mixc["start_bar"] for c in choruses):
        mixc = pick_mix_chorus(verse1, choruses)
    paste = verse1 is not None and verse1["start_bar"] < choruses[0]["start_bar"]
    if paste and mixc["start_bar"] < verse1["start_bar"]:
        warnings.append("mix chorus before verse 1 in structure: using the chorus after verse 1")
        mixc = pick_mix_chorus(verse1, choruses)
    if not paste:
        first = choruses[0]
        if mixc["start_bar"] <= first["start_bar"]:
            later = [c for c in choruses if c["start_bar"] > first["start_bar"]]
            if later:
                mixc = later[0]
            else:
                warnings.append("song starts with its only chorus: the mix goes out in chorus 1")
                mixc = first
    mix_end = int(min(mixc["end_bar"], nb - 1))
    if mix_end < mixc["end_bar"]:
        warnings.append(f"mix chorus end bar {mixc['end_bar']} beyond the grid; clamped to {mix_end}")
    mixs = int(mixc["start_bar"])
    copy = choose_copy(choruses, mixc) if paste else None
    return _Anchors(choruses, verse1, mixc, mixs, mix_end, paste, copy, warnings)


def _plan_context(structure: dict, analysis: dict | None, grid: Grid, words: list[dict]) -> _PlanCtx:
    """Anchors + sections + bar energy + the head block (verse 1 after a pasted chorus,
    else chorus 1) and the untrimmed ``full`` plan."""
    bars = grid.bars
    nb = len(bars)
    a = _resolve_anchors(structure, nb)
    secs = _all_sections(structure, a.choruses, a.verse1)
    by_start = {int(s["start_bar"]): s for s in secs}
    energy = bar_energy(analysis, secs, nb)
    lead = []
    if a.paste:
        copy, verse1 = a.copy, a.verse1
        lead = [("chorus_copy", f"chorus {copy.get('index', '?')} (copy)", copy,
                 int(copy["start_bar"]), int(copy["end_bar"]))]
        B0, head_sec = int(verse1["start_bar"]), verse1
        head_min = min(B0 + TRIM_BLOCK_BARS, int(verse1["end_bar"]), a.mixs)
        full = lead + [("body", "verse 1 -> mix chorus", verse1, B0, a.mix_end)]
    else:
        first = a.choruses[0]
        B0, head_sec = int(first["start_bar"]), first
        head_min = int(min(first["end_bar"], a.mixs))
        full = [("body", "chorus 1 -> mix chorus", first, B0, a.mix_end)]
    return _PlanCtx(**vars(a), words=words, bars=bars, bar_s=float(grid.bar_period), secs=secs,
                    by_start=by_start, energy=energy, lead=lead, full=full, B0=B0, head_sec=head_sec,
                    head_min=head_min, head_name="verse 1" if a.paste else "chorus 1")


def _head_ends_and_entries(ctx: _PlanCtx) -> tuple[list[int], list[int]]:
    """(bars the head block may end on, bars the final block may start on)."""
    B0, mixs = ctx.B0, ctx.mixs
    entries = sorted({int(s["start_bar"]) for s in ctx.secs
                      if B0 < s["start_bar"] < mixs and _lab(s) not in ("outro", "intro")} | {mixs})
    # head ends: whole 8-bar phrases counted from each section's first line, or the
    # section's end (never a few bars into the next section)
    heads = {ctx.head_min}
    for s in ctx.secs:
        a0, e0 = int(s["start_bar"]), int(min(s["end_bar"], mixs))
        if e0 <= B0 or a0 >= mixs:
            continue
        heads |= set(range(a0 + TRIM_BLOCK_BARS, e0, TRIM_BLOCK_BARS)) | {e0}
    heads = sorted(h for h in heads if ctx.head_min <= h < mixs and h > B0)
    return heads, entries


def _high_energy_candidates(ctx: _PlanCtx) -> list[list[tuple]]:
    """copy (or chorus 1) -> a high-energy block -> mix chorus."""
    mixs, mix_end, energy = ctx.mixs, ctx.mix_end, ctx.energy
    ch_e = float(np.mean(energy[mixs:mix_end])) if mix_end > mixs else 0.0
    pre = ctx.lead if ctx.paste else [ctx.head(ctx.head_min)] if ctx.head_min > ctx.B0 else []
    cands = []
    for s in ctx.secs:
        a, b = int(s["start_bar"]), int(s["end_bar"])
        lab = _lab(s)
        if not 4 <= b - a <= 16 or b > ctx.nb - 1 or not pre:
            continue
        if (a < mix_end and b > mixs) or b == mixs:   # overlaps the mix chorus / is a lead-in entry
            continue
        if lab in ("chorus", "prechorus", "verse", "intro", "outro", "bridge"):
            continue
        if lab not in HIGH_LABELS and float(np.mean(energy[a:b])) < ch_e - X_ENERGY_MARGIN_DB:
            continue
        if any(blk[3] < b and a < blk[4] for blk in pre):
            continue
        cands.append(pre + [("block", f"{_block_name(s, a)} (high-energy block)", s, a, b), ctx.final(mixs)])
    return cands


def _trimmed_candidates(ctx: _PlanCtx) -> list[list[tuple]]:
    """Plans shorter than ``full``: a trimmed head then a final block, no verse at all,
    or a high-energy block between the copy and the mix chorus."""
    heads, entries = _head_ends_and_entries(ctx)
    cands = []
    for H in heads:
        for p in entries:
            if p > H:
                cands.append(ctx.lead + [ctx.head(H), ctx.final(p)])
    if ctx.paste:
        # skip verse 1 entirely: a non-verse section start leading into the chorus
        for p in entries:
            if p == ctx.mixs or _lab(ctx.by_start.get(p)) != "verse":
                cands.append(ctx.lead + [ctx.final(p)])
    return cands + _high_energy_candidates(ctx)


def _candidate_plans(ctx: _PlanCtx) -> list[list[tuple]]:
    """``full`` first (the evaluator tests it by identity), the trimmed plans, and the
    mix chorus alone last."""
    cands: list[list[tuple]] = [ctx.full]
    if ctx.B0 < ctx.mixs:
        cands += _trimmed_candidates(ctx)
    cands.append([("body", "mix chorus", ctx.mixc, ctx.mixs, ctx.mix_end)])
    return cands


def _is_redundant_chorus_pair(ctx: _PlanCtx, blocks: list[tuple]) -> bool:
    """A whole chorus cut straight into a 16-bar mix chorus: 32 bars of one chorus, the
    copy is redundant (mix_chorus_only covers it)."""
    last = blocks[-1]
    if len(blocks) >= 2 and last[3] == ctx.mixs and blocks[-2][4] != ctx.mixs and ctx.mix_end - ctx.mixs >= 16:
        _, _, psec, ps0, pe0 = blocks[-2]
        return (_lab(psec) == "chorus" and ps0 == int(psec["start_bar"])
                and pe0 == int(psec["end_bar"]))
    return False


def _evaluate_blocks(ctx: _PlanCtx, blocks: list[tuple], region: set[int], verse_bars: set[int]) -> dict | None:
    """Segments, played seconds and the ranking inputs of one candidate; None when it is
    redundant or plays verse bars without verse 1's first line."""
    if _is_redundant_chorus_pair(ctx, blocks):
        return None
    last = blocks[-1]
    played = set()
    for _, _, _, s, e in blocks:
        played |= set(range(s, e))
    played_r = played & region
    if ctx.paste and played_r & verse_bars and not any(k == "head" for k, *_ in blocks) \
            and blocks is not ctx.full:
        return None         # verse bars without verse 1's first line
    if blocks is ctx.full:
        variant = "full"
    elif len(blocks) == 1:
        variant = "mix_chorus_only"
    elif verse_bars and not (played_r & verse_bars):
        variant = "skip_verse"
    else:
        variant = "verse_trim"
    bars = ctx.bars
    segs, w = _build_segments(blocks, bars, ctx.bar_s, ctx.words)
    ps = edit_played_s(segs, bars, ctx.bar_s)
    src = [b for _, _, _, s, e in blocks for b in range(s, e) if 0 <= b < ctx.nb]
    cuts = [float(bars[blocks[i][4]]) for i in range(len(blocks) - 1)
            if blocks[i][4] != blocks[i + 1][3]]
    return {"variant": variant, "blocks": blocks, "segs": segs, "warnings": w,
            "played_s": ps, "lead_in": last[3] < ctx.mixs,
            "clean": not any(_word_across(ctx.words, t) for t in cuts),
            "energy": float(np.mean(ctx.energy[src])) if src else 0.0,
            "skipped": sorted(region - played_r)}


def _evaluate_candidates(ctx: _PlanCtx, cands: list[list[tuple]]) -> list[dict]:
    region = set(range(ctx.B0, ctx.mixs))
    verse_bars = {b for b in region if _lab(ctx.sec_at(b)) == "verse"}
    seen, evals = set(), []
    for blocks in cands:
        key = tuple((k, s, e) for k, _, _, s, e in blocks)
        if key in seen:
            continue
        seen.add(key)
        ev = _evaluate_blocks(ctx, blocks, region, verse_bars)
        if ev is not None:
            evals.append(ev)
    return evals


def _choose_best(evals: list[dict], budget: float | None, bar_s: float) -> tuple[dict, bool]:
    """(richest evaluated plan within the budget, whether any plan fits it); the shortest
    plan when none does."""
    if budget is None:
        return evals[0], True
    level = {v: i for i, v in enumerate(EDIT_VARIANTS)}
    ok = [e for e in evals if e["played_s"] <= budget + PLAY_TOL_S]
    pool = ok or [min(evals, key=lambda e: e["played_s"])]
    best = min(pool, key=lambda e: (level[e["variant"]], -round(e["played_s"] / (4 * bar_s)),
                                    not e["lead_in"], not e["clean"], -e["energy"]))
    return best, bool(ok)


def _budget_warnings(best: dict, full_ev: dict, fits: bool, budget: float | None) -> list[str]:
    warnings = []
    if best is not full_ev:
        runs = []
        for b in best["skipped"]:
            if runs and b == runs[-1][1]:
                runs[-1][1] = b + 1
            else:
                runs.append([b, b + 1])
        warnings.append(f"DJAI-075: full edit {full_ev['played_s']:.0f} s > {budget:.0f} s budget; "
                        f"{best['variant']} ({best['played_s']:.0f} s), skipped source bars "
                        + (", ".join(f"{a}-{b}" for a, b in runs) or "-"))
    if not fits:
        warnings.append(f"DJAI-075: no plan fits {budget:.0f} s; shortest ({best['played_s']:.0f} s) used")
    return warnings


def _make_edit_plan(ctx: _PlanCtx, structure: dict, best: dict, full_ev: dict, budget: float | None) -> EditPlan:
    """The EditPlan of the chosen candidate, with its mix-out window in output bars."""
    segs, warnings, mixs, mix_end = best["segs"], ctx.warnings, ctx.mixs, ctx.mix_end
    body = segs[-1]
    exit_out = body.out_end_bar
    hold = body.out_start_bar + (mixs - body.src_start_bar)
    if mix_end - mixs < MIX_WINDOW_BARS:
        warnings.append(f"mix chorus is {mix_end - mixs} bars: the 8-bar mix-out window "
                        "starts before it")
    used_copy = any(s.kind == "chorus_copy" for s in segs)
    copy, mixc = ctx.copy, ctx.mixc
    return EditPlan(segments=segs, paste=used_copy, cue_bar=int(segs[1].src_start_bar),
                    mix_chorus={"start_bar": mixs, "end_bar": mix_end, "index": mixc.get("index")},
                    copy_of=({"start_bar": int(copy["start_bar"]), "end_bar": int(copy["end_bar"]),
                              "index": copy.get("index")} if copy and used_copy else None),
                    exit_out_bar=int(exit_out),
                    window_out_bars=(int(exit_out - MIX_WINDOW_BARS), int(exit_out)),
                    tempo_hold_out_bar=int(hold), warnings=warnings,
                    structure_source=str(structure.get("_loaded_from") or structure.get("source") or ""),
                    edit_variant=best["variant"], played_s=round(best["played_s"], 2),
                    budget_s=budget, full_played_s=round(full_ev["played_s"], 2),
                    skipped_bars=[int(b) for b in best["skipped"]])


def plan_edit(structure: dict, analysis: dict | None, grid: Grid, *,
              words: list[dict] | None = None, max_play_s: float | None = MAX_PLAY_S) -> EditPlan:
    """Ordered blocks with source bar ranges and the mix-out window in output bars.

    ``max_play_s`` (DJAI-075, default ``MAX_PLAY_S`` = 120 s; None or <= 0: no limit):
    the longest a song may be heard (``edit_played_s``). The richest variant that fits
    is chosen, in order of preference (``EDIT_VARIANTS``):

    1. ``full``: intro -> chorus copy -> verse 1 .. mix chorus.
    2. ``verse_trim``: verse 1 from its first line for whole 8-bar blocks (or up to a
       section start), then a cut on the one to a later section start that leads into
       the mix chorus (pre-chorus / instrumental lead-in; else the mix chorus itself).
       Without a paste (song starting with its chorus) chorus 1 plays whole first.
    3. ``skip_verse``: no verse bar: intro -> chorus copy -> [a post-chorus / hook /
       drop or another high-energy block, or a non-verse section start leading into
       the chorus] -> mix chorus. A chorus followed straight by a 16-bar mix chorus is
       redundant (32 bars of one chorus) and is not offered.
    4. ``mix_chorus_only``: intro -> mix chorus (16-bar mix choruses still mix out in
       their last 8 bars).

    Within a level: the longest plan (4-bar steps), then a lead-in before the chorus,
    then cuts that chop no held word, then the highest ``bar_energy``. When nothing
    fits the shortest plan is used with a warning. Every block starts on a section's
    first line (structure.json) except the head block, which is verse 1/chorus 1
    itself; cuts are on source downbeats; pickups are carried by ``render_edit``."""
    ctx = _plan_context(structure, analysis, grid, words or [])
    evals = _evaluate_candidates(ctx, _candidate_plans(ctx))
    budget = float(max_play_s) if max_play_s and max_play_s > 0 else None
    full_ev = evals[0]
    best, fits = _choose_best(evals, budget, ctx.bar_s)
    ctx.warnings += best["warnings"]
    ctx.warnings += _budget_warnings(best, full_ev, fits, budget)
    return _make_edit_plan(ctx, structure, best, full_ev, budget)


# --------------------------------------------------------------------------- #
# render
# --------------------------------------------------------------------------- #

def _rms_db_frames(x: np.ndarray, win: int) -> np.ndarray:
    m = x.mean(axis=1).astype(np.float64) if x.ndim == 2 else x.astype(np.float64)
    n = len(m) // win
    if n == 0:
        return np.full(1, -120.0)
    return 10 * np.log10(np.mean(m[:n * win].reshape(n, win) ** 2, axis=1) + 1e-12)


def _bar_beat_idx(grid: Grid, k: int):
    """Beat indices of bar ``k`` (``Grid.bar_beats`` when the grid has it: bars at a
    re-barred phase shift can hold 3, 5 or 6 beats), else ``beats_per_bar`` from the
    first downbeat; None outside the grid."""
    try:
        if hasattr(grid, "bar_beats"):
            return np.asarray(grid.bar_beats(int(k)))
        i0 = grid.bar_beat_index + int(k) * grid.beats_per_bar
        return np.arange(i0, i0 + grid.beats_per_bar)
    except (IndexError, TypeError):
        return None


def _rdb(x: np.ndarray) -> float:
    x = np.asarray(x)
    return rms_db(x) if x.size else -120.0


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


def _lead_out_cut(voc: np.ndarray, words: list[dict], end: int, bar_s: float, rate: int) -> int:
    """Frame to silence a block's vocal from when its line runs on past the cut with no
    room for a tail: the gap before that line when it started within the last bar (the
    next section's pickup), else before the word sounding at the cut, else (no word
    there: the next word's early onset) the gap since the last word."""
    e = end / rate
    t0, pickup = first_word(words, e, bar_s)
    if not pickup:
        last = [w for w in words if w["start"] < e - DOWNBEAT_TOL_S]
        t0 = last[-1]["start"] if last and last[-1]["end"] > e - STRADDLE_S else e
    prev = [w["end"] for w in words if w["start"] < t0 - DOWNBEAT_TOL_S]
    lo = max(prev[-1] if prev else 0.0, e - bar_s)
    return _quietest(voc, int(lo * rate), min(end, int((t0 + 0.05) * rate)), rate)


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


def carry_drums(out_m: np.ndarray, drums: np.ndarray, J: int, groove: tuple[int, int], bar_len: int,
                rate: int, *, gain_db: float = CARRY_DB, bars: int = CARRY_BARS,
                src_beats: list[int] | None = None, dst_beats: list[int] | None = None) -> dict:
    """Add the chorus's groove-bar drums (source frames ``groove``) high-passed at
    ``CARRY_HP_HZ`` from output frame ``J`` for ``bars`` bars, full until the last
    bar, which fades out (cosine) to zero (in place).

    ``src_beats`` (source frames of the groove bar's beats + its end) and
    ``dst_beats`` (offsets from ``J`` of the target bar's beats + its end): each
    beat is placed on the target beat (2 ms edge fades), so a tempo-curve grid's
    bar-to-bar jitter does not smear the carried hits against the verse's own."""
    from scipy.signal import butter, sosfiltfilt    # deferred: scipy is heavy, only the drum carry needs it

    a, b = groove
    L = min(b - a, bar_len)
    bars = int(max(1, bars))
    if L <= 0 or J >= len(out_m):
        return {"applied": False}
    pad = min(a, 2048)
    hp = sosfiltfilt(butter(2, CARRY_HP_HZ, "high", fs=rate, output="sos"),
                     drums[a - pad:b].astype(np.float64), axis=0)[pad:]
    if src_beats and dst_beats and len(src_beats) == len(dst_beats) >= 2:
        L = int(dst_beats[-1])
        one = np.zeros((L, 2))
        e = max(2, int(0.002 * rate))
        for q in range(len(src_beats) - 1):
            s0, s1 = src_beats[q] - a, src_beats[q + 1] - a
            d0, d1 = int(dst_beats[q]), int(dst_beats[q + 1])
            m = min(s1 - s0, d1 - d0, len(hp) - s0)
            if m <= 2 * e:
                continue
            piece = hp[s0:s0 + m].copy()
            piece[:e] *= np.linspace(0, 1, e)[:, None]
            piece[-e:] *= np.linspace(1, 0, e)[:, None]
            one[d0:d0 + m] += piece
        hp = one
    n = min(L * bars, len(out_m) - J)
    seg = np.tile(hp[:L], (bars, 1))[:n]
    env = np.ones(n)
    f0 = L * (bars - 1)
    if f0 < n:
        env[f0:] = np.cos(np.linspace(0, np.pi / 2, n - f0)) ** 2
    out_m[J:J + n] += (seg * env[:, None] * 10 ** (gain_db / 20)).astype(out_m.dtype)
    return {"applied": True, "gain_db": float(gain_db), "bars": bars, "src_frames": [int(a), int(a + L)],
            "hp_hz": CARRY_HP_HZ}


def verse_lift(out_m: np.ndarray, out_v: np.ndarray, J: int, bar_len: int, drop_db: float,
               rate: int) -> dict:
    """Gentle fader lift of the verse after a chorus copy that drops more than
    ``VERSE_LIFT_MIN_DROP_DB`` (the full copied chorus can sit ~10 LU over the
    verse): up to ``VERSE_LIFT_MAX_DB`` (1.5 dB at the threshold, full at +1.5 dB
    over it), applied to the whole mix (vocals included, gain only) from the verse's
    downbeat, held ``VERSE_LIFT_BARS[0]`` bars and eased back to 0 dB by bar
    ``VERSE_LIFT_BARS[1]``; capped so the lifted bars never peak above the rest of
    the edit (the song's peak trim is unchanged)."""
    hold, back = VERSE_LIFT_BARS
    e = min(len(out_m), J + back * bar_len)
    if e - J < bar_len:
        return {"applied": False}
    lift = float(min(VERSE_LIFT_MAX_DB, drop_db - VERSE_LIFT_MIN_DROP_DB + 1.5))
    rest = max(float(np.abs(out_m[:J]).max(initial=0.0)), float(np.abs(out_m[e:]).max(initial=0.0)))
    pk = float(np.abs(out_m[J:e]).max(initial=0.0))
    cap = 20 * np.log10(rest / pk) if pk > 0 and rest > 0 else 0.0
    lift = float(np.clip(min(lift, cap), 0.0, VERSE_LIFT_MAX_DB))
    if lift < 0.1:
        return {"applied": False, "drop_db": round(drop_db, 2), "peak_cap_db": round(cap, 2)}
    G = 10 ** (lift / 20)
    g = np.full(e - J, G, np.float32)
    h = min(e - J, hold * bar_len)
    g[h:] = 1 + (G - 1) * (0.5 + 0.5 * np.cos(np.linspace(0, np.pi, e - J - h))).astype(np.float32)
    out_m[J:e] *= g[:, None]
    out_v[J:e] *= g[:, None]
    return {"applied": True, "lift_db": round(lift, 2), "drop_db": round(drop_db, 2),
            "hold_bars": hold, "back_by_bar": back, "peak_cap_db": round(cap, 2)}


@dataclass
class _RenderState:
    """What the render steps share: inputs, the output buffers and the join log."""
    mix: np.ndarray
    stems: dict
    grid: Grid
    rate: int
    words: list[dict]
    seed: int
    fills: bool
    ov: dict                        # per-deck revise-loop overrides
    segs: list[Segment]             # the plan's blocks after the intro
    voc: np.ndarray
    bars: np.ndarray
    bar_len: int
    beat: int
    floor: float                    # vocal-stem activity floor (dB)
    out_m: np.ndarray | None = None
    out_v: np.ndarray | None = None
    spans: list[tuple[int, int]] = field(default_factory=list)   # source frames [a, b) of each block
    offs: list[int] = field(default_factory=list)                # output frame of each block's one
    joins: list[dict] = field(default_factory=list)
    mute_notes: dict[int, dict] = field(default_factory=dict)
    prev_fill: str | None = None    # no join repeats the kind of the join before it (DJAI-090)


def _pickup_frames(rc: _RenderState, k: int) -> tuple[int, bool]:
    """Pickup frames for block k (0 when the vocal stem is silent there)."""
    s = rc.segs[k]
    a = _f(rc.bars, s.src_start_bar, rc.rate)
    P = int(min(round(s.pickup_s * rc.rate), rc.bar_len, a))
    if P and float(_rms_db_frames(rc.voc[a - P:a], int(0.02 * rc.rate)).max()) <= rc.floor:
        return 0, True
    return P, False


def _render_intro(rc: _RenderState) -> tuple[dict, dict, int, bool]:
    """The 8-bar intro from the song's own stems, handing over to the first block:
    (intro pcm, its timeline, the first block's pickup frames, pickup dropped as silent)."""
    s0 = rc.segs[0]
    p0, p0_silent = _pickup_frames(rc, 0)
    ov = rc.ov
    intro_ov = {k: ov[k] for k in ("donor_exclude", "intro_gain_db", "intro_other_db", "loop_xfade_beats")
                if k in ov}
    pcm0, tl = prepare_track(rc.mix, rc.stems, rc.grid, s0.src_start_bar, rc.rate,
                             donor_phase_bar=s0.src_start_bar, pickup_frames=p0,
                             **({"overrides": intro_ov} if intro_ov else {}))
    return pcm0, tl, p0, p0_silent


def _alloc_output(rc: _RenderState, pcm0: dict, plen: int) -> None:
    """Block spans in the source, the output buffers and the intro written into them."""
    for k, s in enumerate(rc.segs):
        a = _f(rc.bars, s.src_start_bar, rc.rate)
        b = len(rc.mix) if k == len(rc.segs) - 1 else _f(rc.bars, s.src_end_bar, rc.rate)
        rc.spans.append((a, b))
    total = plen + sum(b - a for a, b in rc.spans)
    rc.out_m = np.zeros((total, 2), np.float32)
    rc.out_v = np.zeros((total, 2), np.float32)
    rc.out_m[:plen] = pcm0["mix"][:plen]
    rc.out_v[:plen] = pcm0["vocals"][:plen]


def _copy_source_blocks(rc: _RenderState, plen: int) -> None:
    """Each block's source audio after the intro, and the 3 ms fade-in of the first."""
    o = plen
    for a, b in rc.spans:
        rc.out_m[o:o + b - a] = rc.mix[a:b]
        rc.out_v[o:o + b - a] = rc.voc[a:b]
        rc.offs.append(o)
        o += b - a
    fin = int(FADE_IN_S * rc.rate)
    r = np.linspace(0, 1, fin, dtype=np.float32)[:, None]
    rc.out_m[rc.offs[0]:rc.offs[0] + fin] *= r
    rc.out_v[rc.offs[0]:rc.offs[0] + fin] *= r


def _cue_join(rc: _RenderState, tl: dict, p0: int, p0_silent: bool) -> None:
    """Log the intro -> first block join and lay the cue fill over the intro's own roll."""
    s0, ov = rc.segs[0], rc.ov
    rc.joins.append({"kind": f"intro->{s0.kind}", "out_frame": int(rc.offs[0]), "src_bar": int(s0.src_start_bar),
                     "src_frame": int(rc.spans[0][0]), "pickup_frames": int(tl["pickup_frames"]),
                     **({"pickup_dropped_silent": True} if p0_silent else {}),
                     "fill": {"source": "intro roll/lift (intro_audio.make_intro)"}})
    if rc.fills:
        # the intro already ends in its own drum roll/lift; add the fill bank's
        # intro_end fill on top when fills.py is present (no fx fallback here)
        f0 = place_join_fill(rc.out_m, rc.offs[0], rc.bar_len, rc.grid.beats_per_bar, rc.rate, float(rc.grid.bpm),
                             rc.seed, context="intro_end", energy=0.6, fallback=False,
                             fill_db=float(ov.get("fill_db", 0.0)), avoid=ov.get("cue_fill_avoid"))
        rc.prev_fill = f0.get("kind")
        if f0.get("source"):
            rc.joins[0]["fill"] = {**f0, "plus": "intro roll/lift (intro_audio.make_intro)"}
        elif f0.get("fills_error"):
            rc.joins[0]["fill"]["fills_error"] = f0["fills_error"]


def _mute_block_starts(rc: _RenderState) -> None:
    """Previous-line word tails at block starts: mute the vocal up to the gap before the
    block's own first word (or ramp it in when singing crosses the one with no word)."""
    voc, rate, floor = rc.voc, rc.rate, rc.floor
    for k, s in enumerate(rc.segs):
        a = rc.spans[k][0]
        if s.tail_mute_until_s is None:
            # sung across the one with no word for the ASR to mute, and no pickup: no splice
            e = int(ENTRY_FADE_S * rate)
            if not s.pickup_s and a >= e and float(_rms_db_frames(voc[a - e:a], e).max()) > floor:
                _vocal_gain(rc.out_m, rc.out_v, rc.offs[k], np.linspace(0, 1, e, dtype=np.float32))
                rc.mute_notes[k] = {"entry_fade_s": ENTRY_FADE_S}
            continue
        t_end = int(round(s.tail_mute_until_s * rate))
        fw = int(round((s.first_word_s if s.first_word_s is not None else s.tail_mute_until_s) * rate))
        cut = _quietest(voc, min(t_end, fw) - int(0.15 * rate), fw + int(0.05 * rate), rate)
        cut = max(a + 1, min(cut, fw))
        L = cut - a
        nf = min(int(MUTE_FADE_S * rate), L)
        # vocal silent from the block's one, back to full exactly at `cut`
        g = np.concatenate((np.zeros(L - nf, np.float32), np.linspace(0, 1, nf, dtype=np.float32)))
        _vocal_gain(rc.out_m, rc.out_v, rc.offs[k], g)
        rc.mute_notes[k] = {"muted_tail_s": round(L / rate, 3)}
    rc.joins[0].update(rc.mute_notes.get(0, {}))


def _outgoing_tail_frames(rc: _RenderState, k: int, n: int, info: dict) -> int:
    """Frames of the outgoing word tail carried across join ``k`` (0: none). Without
    room for a tail the line is stopped in the gap before it (``lead_out_muted_s``)."""
    voc, rate, words, floor = rc.voc, rc.rate, rc.words, rc.floor
    J, a, prev_end = rc.offs[k], rc.spans[k][0], rc.spans[k - 1][1]
    act = _rms_db_frames(voc[prev_end - int(0.05 * rate):prev_end], int(0.05 * rate))
    if float(act.max()) <= floor:
        return 0
    T = int(VOCAL_TAIL_BEATS * rc.beat)
    nxt = [w["start"] for w in words if w["start"] >= prev_end / rate - DOWNBEAT_TOL_S]
    if nxt:
        T = min(T, int((nxt[0] - prev_end / rate - 0.02) * rate))
    if T < DUCK_S * rate:
        # no room for a tail: the line runs on past the cut, stop in the gap before it
        L = prev_end - _lead_out_cut(voc, words, prev_end, float(rc.grid.bar_period), rate)
        nf = min(int(MUTE_FADE_S * rate), L)
        _vocal_gain(rc.out_m, rc.out_v, J - L, np.concatenate((np.linspace(1, 0, nf, dtype=np.float32),
                                                               np.zeros(L - nf, np.float32))))
        info["lead_out_muted_s"] = round(L / rate, 3)
        T = 0
    # one lead at a time: the tail is gone before the incoming block's first word
    own = [w["start"] for w in words
           if w["start"] >= max(a / rate, rc.segs[k].first_word_s or 0.0) - DOWNBEAT_TOL_S]
    if own:
        T = min(T, int((own[0] - a / rate - 0.02) * rate))
    return T if T > n else 0


def _stitch_seam(rc: _RenderState, k: int, P: int, T: int, n: int) -> None:
    """Crossfade into block k ending on its downbeat (``fades.crossfade_gains``: equal-power for uncorrelated material,
    equal-gain for the coherent splice a seam inside one song usually is, the correlation measured on the seam), the incoming pickup
    vocal (``P`` frames) and the outgoing word tail (``T`` frames) laid over it."""
    out_m, out_v, voc, mix = rc.out_m, rc.out_v, rc.voc, rc.mix
    J, a, prev_end = rc.offs[k], rc.spans[k][0], rc.spans[k - 1][1]
    if P:
        d = int(DUCK_S * rc.rate)
        g = np.concatenate((np.linspace(1, 0, d, dtype=np.float32), np.zeros(P, np.float32)))
        _vocal_gain(out_m, out_v, J - P - d, g)
    # equal-power crossfade ending on the downbeat; the outgoing vocal keeps
    # sounding when its tail is carried, the incoming pre-roll is instrumental
    # when its pickup vocal is overlaid separately
    old_m, old_v = out_m[J - n:J].copy(), out_v[J - n:J].copy()
    # (also when the block's start is muted: that vocal must not blip in the pre-roll)
    no_pre = P or k in rc.mute_notes
    pre_v = np.zeros_like(old_v) if no_pre else voc[a - n:a]
    pre_m = mix[a - n:a] - (voc[a - n:a] if no_pre else 0)
    g_out, g_in = crossfade_gains(n, correlation(old_m, pre_m))
    fo, fi = g_out.astype(np.float32)[:, None], g_in.astype(np.float32)[:, None]
    if T:
        out_m[J - n:J] = (old_m - old_v) * fo + old_v + pre_m * fi
        out_v[J - n:J] = old_v + pre_v * fi
    else:
        out_m[J - n:J] = old_m * fo + pre_m * fi
        out_v[J - n:J] = old_v * fo + pre_v * fi
    if P:
        pk = voc[a - P:a].astype(np.float32, copy=True)
        h = min(128, P)
        pk[:h] *= (0.5 - 0.5 * np.cos(np.linspace(0, np.pi, h)))[:, None].astype(np.float32)
        out_m[J - P:J] += pk
        out_v[J - P:J] += pk
    if T:
        tail = voc[prev_end:prev_end + T].astype(np.float32, copy=True)
        tail *= np.cos(np.linspace(0, np.pi / 2, len(tail))).astype(np.float32)[:, None]
        out_m[J:J + len(tail)] += tail
        out_v[J:J + len(tail)] += tail


def _carry_chorus_into_verse(rc: _RenderState, k: int, info: dict) -> None:
    """Join after a chorus copy: the chorus energy rides into the verse's downbeat
    (drum carry) and a big level drop gets a gentle fader lift."""
    segs, bars, rate, ov, grid = rc.segs, rc.bars, rc.rate, rc.ov, rc.grid
    out_m, J, bar_len = rc.out_m, rc.offs[k], rc.bar_len
    e_bar = segs[k - 1].src_end_bar
    s_bar = segs[k].src_start_bar
    if not (segs[k - 1].kind == "chorus_copy" and e_bar - 2 >= segs[k - 1].src_start_bar
            and s_bar + 1 < len(bars)):
        return
    # the chorus energy rides into the verse's downbeat and eases off; the
    # carried bar must be as long as the verse bar it plays under (tempo curve)
    groove = (_f(bars, e_bar - 2, rate), _f(bars, e_bar - 1, rate))
    target_len = _f(bars, s_bar + 1, rate) - _f(bars, s_bar, rate)
    # beat-by-beat placement (the grid may follow a tempo curve)
    # beats from the grid's own downbeats: re-barred songs have 3/5/6-beat bars
    # at phase shifts; the carry needs a groove bar and a verse bar of equal beats
    bt = np.asarray(grid.beats, float)
    src_beats = dst_beats = None
    ib0, ib1 = _bar_beat_idx(grid, e_bar - 2), _bar_beat_idx(grid, s_bar)
    if (ib0 is not None and ib1 is not None and len(ib0) == len(ib1) >= 2
            and ib0[-1] + 1 < len(bt) and ib1[-1] + 1 < len(bt)):
        src_beats = [int(round(bt[q] * rate)) for q in list(ib0) + [ib0[-1] + 1]]
        t0 = int(round(bt[ib1[0]] * rate))
        dst_beats = [int(round(bt[q] * rate)) - t0 for q in list(ib1) + [ib1[-1] + 1]]
    same_tempo = (src_beats is not None
                  or abs((groove[1] - groove[0]) - target_len) <= 0.003 * target_len)
    drop = _rdb(out_m[max(0, J - 2 * bar_len):J]) - _rdb(out_m[J:J + 2 * bar_len])
    info["level_drop_db"] = round(drop, 2)
    if (drop > CARRY_MIN_DROP_DB or "carry_db" in ov) and same_tempo:
        info["drum_carry"] = carry_drums(out_m, rc.stems["drums"], J, groove, bar_len, rate,
                                         gain_db=float(ov.get("carry_db", CARRY_DB)),
                                         bars=int(ov.get("carry_bars", CARRY_BARS)),
                                         src_beats=src_beats, dst_beats=dst_beats)
    if drop > VERSE_LIFT_MIN_DROP_DB and not ov.get("verse_lift") is False:
        info["verse_lift"] = verse_lift(out_m, rc.out_v, J, bar_len, drop, rate)


def _place_seam_fill(rc: _RenderState, k: int, info: dict) -> None:
    """The fill ending on join k's downbeat; a repeat of the previous kind beats a fill
    nobody hears."""
    J, out_m, ov = rc.offs[k], rc.out_m, rc.ov

    def _fill(avoid):
        return place_join_fill(out_m, J, rc.bar_len, rc.grid.beats_per_bar, rc.rate, float(rc.grid.bpm),
                               rc.seed + 17 * k, fill_db=float(ov.get("fill_db", 0.0)), avoid=avoid)
    dry = np.array(out_m[max(0, J - rc.bar_len):J])
    info["fill"] = _fill(rc.prev_fill)
    if rc.prev_fill and not info["fill"].get("audible"):
        # a repeat beats a fill nobody hears (song 34: tom fill -17.8 dB, snare roll +9 dB)
        out_m[max(0, J - rc.bar_len):J] = dry
        info["fill"] = _fill(None)
    rc.prev_fill = info["fill"].get("kind")


def _join_blocks(rc: _RenderState) -> None:
    """Stitch every block onto the one before it and log the join."""
    n = int(XFADE_S * rc.rate)
    segs = rc.segs
    for k in range(1, len(segs)):
        J = rc.offs[k]
        P, silent = _pickup_frames(rc, k)
        info = {"kind": f"{segs[k - 1].kind}->{segs[k].kind}", "out_frame": int(J),
                "src_bar": int(segs[k].src_start_bar), "src_frame": int(rc.spans[k][0]),
                "prev_src_end_bar": int(segs[k - 1].src_end_bar), "pickup_frames": P,
                **({"pickup_dropped_silent": True} if silent else {})}
        info.update(rc.mute_notes.get(k, {}))
        # outgoing word tail carried across the join (only without an incoming pickup)
        T = 0 if P else _outgoing_tail_frames(rc, k, n, info)
        _stitch_seam(rc, k, P, T, n)
        info["vocal_tail_frames"] = int(T)
        _carry_chorus_into_verse(rc, k, info)
        if rc.fills:
            _place_seam_fill(rc, k, info)
        rc.joins.append(info)


def _prepared_timeline(rc: _RenderState, tl: dict, ep: EditPlan) -> dict:
    """The intro's timeline extended with the blocks' bar frames, the plan and the joins
    in output seconds (shaped like ``intro.prepare_track``)."""
    bars, rate, offs, spans = rc.bars, rc.rate, rc.offs, rc.spans
    bf = list(tl["bar_frames"][:INTRO_BARS])
    for k, s in enumerate(rc.segs):
        a, b = spans[k]
        last = len(bars) - 1 if k == len(rc.segs) - 1 else s.src_end_bar - 1
        for j in range(s.src_start_bar, last + 1):
            fr = offs[k] + _f(bars, j, rate) - a
            if fr - offs[k] < b - a:
                bf.append(fr)
    # output seconds for the report
    ej = ep.to_json()
    for sj in ej["segments"]:
        i0, i1 = sj["out_start_bar"], sj["out_end_bar"]
        sj["out_start_s"] = round(bf[i0] / rate, 3) if i0 < len(bf) else None
        sj["out_end_s"] = round(bf[i1] / rate, 3) if i1 < len(bf) else round(len(rc.out_m) / rate, 3)
        if sj["src_start_bar"] is not None:
            sj["src_start_s"] = round(float(bars[sj["src_start_bar"]]), 3)
            sj["src_end_s"] = round(float(bars[min(sj["src_end_bar"], len(bars) - 1)]), 3)
    for jn in rc.joins:
        jn["out_s"] = round(jn["out_frame"] / rate, 4)
        # source-grid rounding of the cut (the join itself is an exact frame)
        jn["src_grid_err_ms"] = round((jn["src_frame"] / rate - float(bars[jn["src_bar"]])) * 1000, 4)
    tl = dict(tl)
    tl.update(bar_frames=bf, cue_bar_source=int(rc.segs[0].src_start_bar), edit=_py(ej), joins=_py(rc.joins),
              segment_out_frames=[int(x) for x in offs], segment_src_frames=[list(map(int, s)) for s in spans])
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
                words: list[dict] | None = None, seed: int = 0, fills: bool = True,
                overrides: dict | None = None) -> tuple[dict, dict]:
    """Render the edit. Returns ({"mix", "vocals"}, timeline) shaped like
    ``intro.prepare_track`` (bar_frames, prefix_frames, pickup_frames, donor, bed...)
    plus ``edit`` (plan with output seconds) and ``joins``."""
    voc = stems["vocals"]
    bar_len = int(round(grid.bar_period * rate))
    rc = _RenderState(mix=mix, stems=stems, grid=grid, rate=rate, words=words or [], seed=seed, fills=fills,
                      ov=overrides or {}, segs=[s for s in ep.segments if s.kind != "intro"], voc=voc,
                      bars=grid.bars, bar_len=bar_len, beat=bar_len // grid.beats_per_bar,
                      floor=_vocal_floor_db(voc))
    pcm0, tl, p0, p0_silent = _render_intro(rc)
    plen = tl["prefix_frames"]
    _alloc_output(rc, pcm0, plen)
    del pcm0
    _copy_source_blocks(rc, plen)
    _cue_join(rc, tl, p0, p0_silent)
    _mute_block_starts(rc)
    _join_blocks(rc)
    # a clip edge that is not already at zero gets the 5 ms ramp (the intro's first frame, the release's last)
    return {"mix": declick(rc.out_m, rate), "vocals": declick(rc.out_v, rate)}, _prepared_timeline(rc, tl, ep)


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
    pcm, tl = render_edit(mix, stems, grid, ep, rate, words=words, seed=zlib.crc32(name.encode()),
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
                      "edit_variant": ep.edit_variant, "played_s": ep.played_s,
                      "max_play_s": ep.budget_s,
                      "words_prepared_s": words_prepared_s(words, tl, rate)})
    if tl.get("bed_other_prefix") is not None:
        deck.intro_other = tl["bed_other_prefix"]
    deck.entry_bass = entry_bass_of(stems, tl["segment_out_frames"][0], tl["segment_src_frames"][0], bars)
    deck.info["djedit"] = {"plan": tl["edit"], "joins": tl["joins"], "first_words": checks,
                           "structure_source": ep.structure_source, "warnings": list(ep.warnings),
                           "first_word_out_s": first_w, "edit_variant": ep.edit_variant,
                           "played_s": ep.played_s, "max_play_s": ep.budget_s,
                           "full_played_s": ep.full_played_s}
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
