"""Song structure (verse 1, every chorus) from reference lyrics aligned to this file.

Why: the "DJ edit" format is [8-bar instrumental intro] -> [one full chorus] ->
[verse 1 ... through the chorus that follows verse 1], mixed out in the last 8
bars of that chorus. That needs the exact bar of the first word of verse 1 and
of every chorus, on the downbeat of the section's first line.

Method
------
1. Reference lines: LRCLIB synced lyrics (``lyrics_ref``), cached per track.
2. Alignment: reference tokens vs this file's Whisper words (semi-global
   Needleman-Wunsch, fuzzy token similarity on accent/Arabic-folded tokens,
   free end gaps so other edits/versions align). A second pass adds a soft
   prior on the local LRCLIB->file offset (rolling median of pass-1 line
   offsets) so repeated choruses cannot be swapped. Each line's onset is its
   first matched Whisper word (or an unmatched Whisper word just before it);
   unmatched lines get LRCLIB time + local offset.
3. Sections from line repetition: lines are clustered by fuzzy text identity;
   the most repeated multi-line pattern seeds the chorus line set, which is
   grown by lines that always follow it (chorus tails) and by leading lines
   that are as loud as the chorus (else they are a pre-chorus). Chorus
   occurrences are maximal runs of chorus lines (double choruses split at the
   restart of the chorus' first line). Non-chorus runs are verses (pre-chorus /
   bridge / intro by position); vocal gaps >= 2 bars become ``inst``.
4. Bars: a section starts at the downbeat at/just before its first word;
   a word in the last half beat before a downbeat is a pickup (section starts at
   that downbeat). A word on beats 2..4 is ambiguous and is decided by the
   song's 4-bar phrase phase (mode of the unambiguous starts). Lyric sections
   end at the next section start; before an instrumental gap they end on the
   4-bar phrase that covers the last word.

5. Phrase-consistent starts (DJAI-063, ``phrase_snap``; needs the per-bar
   band features of ``load_or_compute_features``): a section starts on the
   phrase downbeat ("one") even when its first word is a pickup or comes on
   beat 2-3. The phrase lattice (``phrases.phrase_lattice``: 4-bar grid that
   shifts phase only where the evidence beats a penalty) comes from the band
   -- chroma/MFCC checkerboard novelty of other+bass, drum/bass/other/mix level
   steps located at beat resolution -- plus confident lyric starts; vocals are
   left out (they carry the pickups). Each lyric section picks a start among
   {bar of the first word (late entry, word before beat 4: ``MAX_LATE_BEATS``),
   next bar (pickup, word <= ``MAX_PICKUP_BEATS`` = 1.5 beats early -- a longer
   lead means the line starts in the earlier bar), 1-2 instrumental bars earlier,
   and for choruses a one-line lead-in before it}; band evidence never moves a
   start later than that, scored by lattice phase x its clarity, boundary strength,
   local peak and a lyric prior; chorus occurrences are chosen jointly with a
   bar self-similarity consistency term. A one-line pre-chorus absorbed as lead-in
   disappears. Chorus ends: 8 or 16 bars (12 / 4 / 20 / 24 at a cost), longer
   ones split 16 + rest. Every section gets ``qa`` (phrase_aligned + clarity,
   lyric relation of the first word, repeat_consistent, length_ok) and
   ``candidates``; ``structure["qa"]`` summarises (status, confidence, flags).

6. Chorus boundaries vs published labels (DJAI-077; 30-song comparison with
   [Verse]/[Pre-Chorus]/[Chorus] labels from lyrics / chord-sheet sites,
   ``work/structure_reference.json``): a line that always precedes the chorus joins
   it only when it is a short call (<= ``LEAD_MAX_TOKENS`` words, one line) - longer
   ones are the pre-chorus; a suffix of ONE repeated hook line no longer trims the
   chorus' opening lines; equal loudness steps cut at the earliest line; chorus
   blocks that sing under half of a >= 4-class chorus before the first / after the
   last full chorus (and lone hook lines opening / closing the song) are intro /
   outro hooks; in verse-refrain songs whose repetition chorus opens on the
   stanza-closing title line, the chorus is the title-free block sung right after
   the stanzas (``title_hook`` rule ``after_refrain``). Published labels cached in
   ``<track>/section_ref.json`` (``lyrics_ref.load_section_reference``, offline,
   same LRCLIB id + line count) decide the labels when present.

7. Chorus end for mixing (DJAI-077b, ``chorus_end``): the downbeat where the next
   section starts - the next lyric section's start when it follows the words
   (any length: 4/8/9/12/16 ...), else the first 4-bar phrase end after the last
   chorus word (2-beat spill allowed) with a band change (boundary strength >= half
   the strongest candidate); 8/16 preference only without band evidence; no 16 +
   rest length split. Sections carry ``ref_lines`` (LRCLIB line span).

8. ASR-only structure (DJAI-078; no LRCLIB lines - the normal case for client
   uploads): ``pseudo_lines`` cleans Whisper words (``lyrics.clean_asr_words``:
   loops, isolated low-p / sign-off utterances, words without vocal-stem level;
   vocable runs = one token), finds the song's repeated passages by iterated local
   self-alignment of the tokens (``repeat_alignments``), cuts lines consistently in
   every occurrence of a repeated passage, classes lines by alignment + text, and
   marks the chorus = the most repeated block (``repeat_family``; pre-chorus lines
   sung before only some choruses are trimmed). Line onsets are calibrated
   (``calibrated_onset``). A line doubled inside one block (a bridge) no longer makes
   a post-chorus (both paths). Measured (``work/newcorpus/tools/eval_struct.py``, 10
   annotated songs 31-40, 28 reference chorus runs): hit 21 -> 26, exact start 14 ->
   21, start and end 8 -> 19, false choruses 2 -> 0; 01-30 run without references
   (``run_track(use_reference=False)`` vs published labels): start+-1 28 -> 54 %,
   both+-1 11 -> 33 %, missed 23 -> 13, false 14 -> 10; the LRCLIB path on 01-30 is
   unchanged on those labels (one false chorus fewer).

9. Remaining failures (4 Nov 2026; rule by rule in the functions named):
   * the user's rule "a verse will never be repeated" (DJAI-088, ``_repeat_label``): a plain block
     mostly sung again is chorus / pre-chorus / bridge, not a verse; the first block sung stays verse 1;
   * words the reference does not hold count (``splice_unreferenced``): other edits, tails;
   * a chorus' varied last lines join it (``_chorus_tails``), a last chorus sung in pieces is one
     chorus (``_join_chorus_fragments``), a later chorus opening over stripped drums starts where the
     drums return (``split_breakdowns``);
   * starts: a word on beat 4 is a pickup even for the original bar, also when the line before is
     still sung in that bar; a lead-in is short (``LEADIN_MAX_TOKENS``); a pickup completing the chorus
     before it to 8/16 bars also applies to verse 1; lines sung once leave a chorus occurrence head
     with 2 occurrences too (``_trim_prechorus``); misheard first lines join (``_extend_chorus_heads``).

Limits: Whisper word times are estimates (~0.1-0.3 s); LRCLIB is crowd-sourced;
repetition labelling cannot tell a pre-chorus from a chorus without loudness;
the bar grid (``analysis.json``) is taken as given - a wrong half-bar phase
shows up as section starts on beat 3 (warned, not corrected here). The phrase
lattice is a heuristic on band evidence: flat arrangements give low clarity
(lyric timing then decides) and mid-song tempo / phase shifts (28, 29) are
flagged, not re-barred; no human-labelled section starts exist to measure it.
"""
from __future__ import annotations

import argparse
import json
import logging
import re
import sys
import unicodedata
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

import numpy as np

from .lyrics import drop_hallucinations, normalize
from .lyrics_ref import fetch_reference, load_section_reference, reference_lines

log = logging.getLogger("djai.lean.structure")     # not __name__: under python -m that is __main__

VERSION = 1               # schema version (unchanged: DJAI-063 only adds fields: qa, start_rule, ...)
METHOD = "lyrics+phrase_lattice"   # DJAI-063: phrase-consistent starts; "lyrics" without audio features
MATCH_SIM = 0.72          # token similarity counted as a match
PICKUP_BEATS = 0.5        # pickup window before a downbeat
INST_GAP_BARS = 2.0       # vocal gap that becomes an instrumental section
LEAD_RULE = True
LEAD_MAX_TOKENS = 2       # DJAI-077: only a short call ("Monday") that always precedes the chorus joins it
LEAD_MAX_LINES = 1        # (longer lead lines are a pre-chorus: 21, 24, 23, 25 vs published labels)
SUFFIX_MIN_CLASSES = 2
HOOK_PART = 0.5           # chorus block with fewer of the chorus' line classes = hook mention (intro/outro)
FRAGMENT_GAP_BARS = 4.0   # a last chorus sung in pieces: pieces this close ...
FRAGMENT_MIN_BARS = 8.0   # ... singing this long are one chorus
VERSE_REPEAT_PART = 0.6   # a block with this share of its lines sung again is not a verse (DJAI-088)
VERSE_REPEAT_POST = 0.5   # ... sung straight on from a chorus: half is enough
VERSE_RULE_POST_LINES = 8 # ... and it is a short block, not the next verse with its pre-chorus
TAIL_MAX_LINES = 2        # chorus tail: at most this many lines right after a chorus ...
TAIL_VOCAB = 0.6          # ... with this share of their words from the chorus (varied last lines)
# published section kinds (``lyrics_ref.section_kind``) -> structure labels
REF_KIND_LABEL = {"verse": "verse", "prechorus": "prechorus", "chorus": "chorus", "postchorus": "postchorus",
                  "bridge": "bridge", "intro": "intro", "outro": "outro", "refrain": "verse", "inst": "verse",
                  "other": "verse"}


# ---------------------------------------------------------------- tokens
def fold(token: str) -> str:
    """``lyrics.normalize`` + accent strip + Arabic letter-variant folding."""
    t = normalize(token)
    t = unicodedata.normalize("NFKD", t)
    t = "".join(c for c in t if not unicodedata.combining(c))
    for a, b in (("ة", "ه"), ("ى", "ي"), ("ؤ", "و"), ("ئ", "ي"), ("ء", "")):
        t = t.replace(a, b)
    return t


_SPLIT = re.compile(r"[^\w]+", re.UNICODE)


def tokenize(text: str, strip_parens: bool = False) -> list[str]:
    if strip_parens:
        text = re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", text)
    return [f for f in (fold(p) for p in _SPLIT.split(text or "")) if f]


class TokenSim:
    def __init__(self):
        self.cache: dict[tuple[str, str], float] = {}

    def __call__(self, a: str, b: str) -> float:
        if a == b:
            return 1.0
        if min(len(a), len(b)) <= 2:
            return 0.0
        key = (a, b) if a < b else (b, a)
        s = self.cache.get(key)
        if s is None:
            s = SequenceMatcher(None, a, b).ratio()
            self.cache[key] = s
        return s


def clean_words(words: list[dict], min_prob: float = 0.1) -> list[dict]:
    """Whisper words, hallucinations dropped, split into folded tokens (one entry
    per token, sharing the word's times)."""
    out = []
    for i, w in enumerate(drop_hallucinations(words)):
        if w.get("p", 1.0) < min_prob:
            continue
        for tok in tokenize(w["word"]):
            out.append({"tok": tok, "start": float(w["start"]), "end": float(w["end"]),
                        "p": float(w.get("p", 1.0)), "wid": i})
    return out


# ---------------------------------------------------------------- alignment
def _align(ref_tok: list[str], w_tok: list[str], w_p: np.ndarray, sim: TokenSim,
           prior: np.ndarray | None = None, gap_ref: float = 0.5, gap_w: float = 0.4,
           sub: float = -1.0) -> list[tuple[int, int, float]]:
    """Semi-global alignment (free end gaps). Returns diagonal pairs (i, j, sim)."""
    n, m = len(ref_tok), len(w_tok)
    if n == 0 or m == 0:
        return []
    rv = {t: k for k, t in enumerate(dict.fromkeys(ref_tok))}
    wv = {t: k for k, t in enumerate(dict.fromkeys(w_tok))}
    V = np.array([[sim(a, b) for b in wv] for a in rv]) if rv and wv else np.zeros((0, 0))
    S = V[np.array([rv[t] for t in ref_tok])][:, np.array([wv[t] for t in w_tok])]
    M = np.where(S >= MATCH_SIM, 2.0 * S + 0.5 * w_p[None, :], sub)
    if prior is not None:
        M = M - np.where(S >= MATCH_SIM, prior, 0.0)
    H = np.zeros((n + 1, m + 1))
    P = np.zeros((n + 1, m + 1), np.int8)      # 0 diag, 1 up (ref gap), 2 left (w gap), 3 start
    P[0, :] = 3
    P[:, 0] = 3
    ar = np.arange(m + 1) * gap_w
    for i in range(1, n + 1):
        diag = H[i - 1, :-1] + M[i - 1]
        up = H[i - 1, 1:] - gap_ref
        A = np.empty(m + 1)
        A[0] = 0.0
        A[1:] = np.maximum(diag, up)
        pa = np.empty(m + 1, np.int8)
        pa[0] = 3
        pa[1:] = np.where(diag >= up, 0, 1)
        Hrow = np.maximum.accumulate(A + ar) - ar
        H[i] = Hrow
        P[i] = np.where(Hrow > A + 1e-12, 2, pa)
    # free trailing gaps: best end on last row or last column
    i_end, j_end = n, int(np.argmax(H[n]))
    if H[:, m].max() > H[n, j_end]:
        i_end, j_end = int(np.argmax(H[:, m])), m
    pairs = []
    i, j = i_end, j_end
    while i > 0 and j > 0:
        p = P[i, j]
        if p == 3:
            break
        if p == 0:
            pairs.append((i - 1, j - 1, float(S[i - 1, j - 1])))
            i, j = i - 1, j - 1
        elif p == 1:
            i -= 1
        else:
            j -= 1
    pairs.reverse()
    return pairs


def _line_results(lines: list[dict], tok_line: list[int], pairs, wtok: list[dict]) -> list[dict]:
    by_line: dict[int, list] = {}
    for i, j, s in pairs:
        by_line.setdefault(tok_line[i], []).append((i, j, s))
    first_tok = {}
    for i, li in enumerate(tok_line):
        first_tok.setdefault(li, i)
    out = []
    prev_end_j = -1
    for li, ln in enumerate(lines):
        n_tok = len(ln["tokens"])
        ps = by_line.get(li, [])
        true = [p for p in ps if p[2] >= MATCH_SIM]
        need = 1 if n_tok <= 2 else 2
        res = {"n_tokens": n_tok, "n_matched": len(true), "onset": None, "end": None,
               "w_first": None, "w_last": None, "source": None}
        if len(true) >= need and len(true) / max(n_tok, 1) >= 0.25:
            fi, fj, _ = true[0]
            lead = fi - first_tok[li]                   # unmatched leading ref tokens
            t_first = wtok[fj]["start"]
            lo = t_first - (0.45 * lead + 0.25) if lead else t_first
            j0 = fj
            if lead:   # leading ref tokens unmatched: take an earlier Whisper word sung there
                for j in range(max(prev_end_j + 1, fj - 2 * lead - 1, 0), fj):
                    if wtok[j]["start"] >= lo:
                        j0 = j
                        break
            lj = true[-1][1]
            res.update(onset=wtok[j0]["start"], end=wtok[lj]["end"], w_first=j0, w_last=lj,
                       source="asr", match_ratio=len(true) / n_tok,
                       first_word_dur=wtok[j0]["end"] - wtok[j0]["start"])
            prev_end_j = lj
        out.append(res)
    return out


def _local_offset(lines: list[dict], res: list[dict]):
    pts = [(ln["t"], r["onset"] - ln["t"]) for ln, r in zip(lines, res)
           if r["onset"] is not None and ln.get("t") is not None]
    if len(pts) < 3:
        return None, pts
    pts.sort()
    t = np.array([p[0] for p in pts])
    d = np.array([p[1] for p in pts])
    k = 3
    med = np.array([np.median(d[max(0, i - k):i + k + 1]) for i in range(len(d))])
    return (lambda x: np.interp(x, t, med)), pts


def _time_only_offset(lines: list[dict], wtok: list[dict], span: float = 20.0) -> float:
    """Offset maximising reference line times landing on Whisper word starts."""
    lt = np.array([ln["t"] for ln in lines if ln.get("t") is not None])
    ws = np.array(sorted({w["start"] for w in wtok}))
    if len(lt) == 0 or len(ws) == 0:
        return 0.0
    best, best_off = -1, 0.0
    for off in np.arange(-span, span + 1e-9, 0.05):
        x = lt + off
        k = np.clip(np.searchsorted(ws, x), 1, len(ws) - 1)
        d = np.minimum(np.abs(ws[k] - x), np.abs(ws[k - 1] - x))
        score = int(np.sum(d < 0.3)) - 0.001 * abs(off)
        if score > best:
            best, best_off = score, float(off)
    return best_off


def _monotonic(res: list[dict]) -> None:
    """Keep the heaviest increasing chain of matched-line onsets; the rest lose
    their ASR timing (a line matched to a repeat elsewhere in the song)."""
    idx = [i for i, r in enumerate(res) if r["onset"] is not None]
    if len(idx) < 2:
        return
    on = [res[i]["onset"] for i in idx]
    wgt = [res[i]["n_matched"] for i in idx]
    best = list(wgt)
    prev = [-1] * len(idx)
    for a in range(len(idx)):
        for b in range(a):
            if on[b] < on[a] and best[b] + wgt[a] > best[a]:
                best[a], prev[a] = best[b] + wgt[a], b
    k = int(np.argmax(best))
    keep = set()
    while k >= 0:
        keep.add(idx[k])
        k = prev[k]
    for i in idx:
        if i not in keep:
            res[i].update(onset=None, end=None, source=None, n_matched=0, match_ratio=0.0)


def _fill_unmatched(lines: list[dict], duration: float | None) -> None:
    """Time unmatched lines (and weakly matched lines that disagree with the
    LRCLIB expectation by > 0.8 s) from LRCLIB time + local offset, clipped
    between the neighbouring timed lines; lines that do not fit (another edit's
    arrangement) stay untimed."""
    for ln in lines:
        if (ln["source"] == "asr" and ln.get("t_expected") is not None and ln["match_ratio"] < 0.75
                and abs(ln["onset"] - ln["t_expected"]) > 0.8):
            ln.update(onset=None, source=None, asr_onset=ln["onset"])
    timed = [i for i, ln in enumerate(lines) if ln["source"] == "asr"]
    for i, ln in enumerate(lines):
        if ln["onset"] is not None or ln.get("t_expected") is None:
            continue
        prv = max((j for j in timed if j < i), default=None)
        nxt = min((j for j in timed if j > i), default=None)
        t = ln["t_expected"]
        lo = lines[prv]["end"] if prv is not None else 0.0
        hi = lines[nxt]["onset"] if nxt is not None else (duration or float("inf"))
        if not (0.0 <= t < (duration or float("inf"))) or hi - lo < 0.5:
            continue
        ln["onset"] = float(min(max(t, lo), hi - 0.3))
        ln["end"] = None
        ln["source"] = "ref_offset"


def align_lines(ref: list[dict], words: list[dict], duration: float | None = None) -> tuple[list[dict], dict]:
    """Give every reference lyric line an onset in THIS file.

    ``ref``: [{"t": seconds|None, "text": str}] (empty text = gap marker, dropped);
    ``words``: Whisper words [{"start","end","word","p"}].
    Returns (lines, info); each line has text tokens, ``t_ref``, ``onset``,
    ``end``, ``source`` ("asr" | "ref_offset" | None), ``n_matched``."""
    lines = []
    for r in ref:
        toks = tokenize(r.get("text", ""))
        if toks:
            lines.append({"ref_index": len(lines), "t": r.get("t"), "text": r["text"], "tokens": toks,
                          "class_tokens": tokenize(r["text"], strip_parens=True) or toks})
    wtok = clean_words(words)
    ref_tok, tok_line = [], []
    for li, ln in enumerate(lines):
        ref_tok += ln["tokens"]
        tok_line += [li] * len(ln["tokens"])
    sim = TokenSim()
    w_t = [w["tok"] for w in wtok]
    w_p = np.array([w["p"] for w in wtok]) if wtok else np.zeros(0)
    pairs = _align(ref_tok, w_t, w_p, sim)
    res = _line_results(lines, tok_line, pairs, wtok)
    offset_fn, pts = _local_offset(lines, res)
    passes = 1
    if offset_fn is not None and wtok:
        rt = np.array([lines[li]["t"] if lines[li]["t"] is not None else np.nan for li in tok_line])
        wt = np.array([w["start"] for w in wtok])
        exp = rt + offset_fn(np.nan_to_num(rt))
        dev = np.abs(wt[None, :] - exp[:, None])
        prior = np.nan_to_num(np.clip((dev - 3.0) / 3.0, 0.0, 2.0), nan=0.0)
        pairs = _align(ref_tok, w_t, w_p, sim, prior=prior)
        res = _line_results(lines, tok_line, pairs, wtok)
        offset_fn, pts = _local_offset(lines, res)
        passes = 2
    global_off = float(np.median([p[1] for p in pts])) if pts else None
    if global_off is None and any(ln["t"] is not None for ln in lines):
        global_off = _time_only_offset(lines, wtok)
    _monotonic(res)
    for ln, r in zip(lines, res):
        ln.update({k: r[k] for k in ("onset", "end", "source", "n_matched", "w_first", "w_last")})
        ln["match_ratio"] = r.get("match_ratio", 0.0)
        ln["t_ref"] = ln.pop("t")
        if ln["t_ref"] is not None:
            off = float(offset_fn(ln["t_ref"])) if offset_fn else global_off
            ln["t_expected"] = ln["t_ref"] + (off or 0.0)
            if ln["onset"] is not None and abs(ln["onset"] - ln["t_expected"]) > 4.0:
                ln["suspect"] = True
    _fill_unmatched(lines, duration)
    # end times of lines without ASR evidence: next onset or +3 s
    for k, ln in enumerate(lines):
        if ln["end"] is None and ln["onset"] is not None:
            nxt = next((x["onset"] for x in lines[k + 1:] if x["onset"] is not None), ln["onset"] + 3.0)
            ln["end"] = max(ln["onset"] + 0.3, min(nxt, ln["onset"] + 3.0))
    matched = sum(1 for ln in lines if ln["source"] == "asr")
    info = {"lines": len(lines), "matched_lines": matched,
            "coverage": matched / len(lines) if lines else 0.0,
            "offset_s": global_off, "passes": passes, "asr_tokens": len(wtok)}
    return lines, info


# ---------------------------------------------------------------- repetition
def line_classes(lines: list[dict], threshold: float = 0.75) -> list[int]:
    n = len(lines)
    parent = list(range(n))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    toks = [ln["class_tokens"] for ln in lines]
    for i in range(n):
        for j in range(i + 1, n):
            a, b = toks[i], toks[j]
            if not a or not b or min(len(a), len(b)) / max(len(a), len(b)) < 0.5:
                continue
            if a == b or SequenceMatcher(None, a, b).ratio() >= threshold or \
                    SequenceMatcher(None, " ".join(a), " ".join(b)).ratio() >= 0.85:
                parent[find(j)] = find(i)
    roots = [find(i) for i in range(n)]
    ids = {r: k for k, r in enumerate(dict.fromkeys(roots))}
    return [ids[r] for r in roots]


def _occurrences(c: list[int], pat: tuple) -> list[int]:
    L, out, i = len(pat), [], 0
    while i + L <= len(c):
        if tuple(c[i:i + L]) == pat:
            out.append(i)
            i += L
        else:
            i += 1
    return out


def _spread(occ: list[int], L: int) -> int:
    """Occurrences counted once per run of back-to-back repeats (a hook looped inside one section)."""
    return sum(1 for k, o in enumerate(occ) if k == 0 or o != occ[k - 1] + L)


def best_pattern(c: list[int], max_len: int = 16, spread: bool = False) -> tuple | None:
    """Most repeated multi-line pattern, scored by occurrences x distinct lines
    (a single line sung over and over is a hook, not a whole chorus); ties ->
    more occurrences, then longer. ``spread`` (ASR-only lines, DJAI-078): back-to-back
    occurrences count once in the score (a 2-line prayer looped 4x inside the bridge
    is not the chorus sung in 3 places)."""
    best, key = None, (0, 0, 0)
    n = len(c)
    for L in range(2, min(max_len, n // 2) + 1):
        seen = set()
        for i in range(n - L + 1):
            pat = tuple(c[i:i + L])
            if pat in seen:
                continue
            seen.add(pat)
            oc = _occurrences(c, pat)
            occ = len(oc)
            k = ((_spread(oc, L) if spread else occ) * len(set(pat)), occ, L)
            if occ >= 2 and k > key:
                best, key = pat, k
    return best


def chorus_lines(c: list[int], loud: list[float | None] | None = None,
                 ntok: list[int] | None = None, spread: bool = False) -> tuple[set, dict]:
    """Classes that make up the chorus. ``loud``: per-line mix level (dB) or None;
    ``ntok``: tokens per line (short shouted calls that open a chorus stay in it);
    ``spread``: see ``best_pattern``."""
    pat = best_pattern(c, spread=spread)
    if pat is None:
        return set(), {"pattern": None}
    occ0 = len(_occurrences(c, pat))
    occ_full = _occurrences(c, pat)
    opens_with_call = False
    for j in range(1, len(pat) - 1):     # a prefix missing before some chorus is a pre-chorus candidate
        # (a suffix of one repeated line - "give me everything tonight" x4 - is a hook, not evidence)
        if len(set(pat[j:])) >= SUFFIX_MIN_CLASSES and len(_occurrences(c, pat[j:])) > occ0:
            # ... but a pair of short calls right before the cut ("Exit light / Enter night",
            # <= 2 words each) opens the chorus: it starts at them, no lead lines added (DJAI-066)
            j2 = j
            while ntok is not None and j2 > 0 and j - j2 < 2 and all(ntok[o + j2 - 1] <= 2 for o in occ_full):
                j2 -= 1
            if j - j2 < 2:                # one short word is not a call pair: plain trim
                j2 = j
            pat = pat[j2:]
            opens_with_call = j2 < j
            break
    if loud is not None and len(pat) >= 4:   # a quieter leading part of the pattern is a pre-chorus
        occ = _occurrences(c, pat)
        best_j, best_step = None, 3.0
        for j in range(2, len(pat) // 2 + 1):     # >= 2 lines: one quieter opening line (sung before
            pre = [loud[o + k] for o in occ for k in range(j) if loud[o + k] is not None]   # the drop) stays
            post = [loud[o + k] for o in occ for k in range(j, len(pat)) if loud[o + k] is not None]
            step = float(np.median(post) - np.median(pre)) if pre and post else 0.0
            if step >= 3.0 and (best_j is None or step > best_step):     # equal steps: earliest cut
                best_j, best_step = j, step
        if best_j is not None and len(pat) - best_j >= 2:
            pat = pat[best_j:]
    S = set(pat)
    count = Counter(c)
    info = {"pattern_len": len(pat), "pattern_occ": len(_occurrences(c, pat)), "added_tail": [],
            "added_lead": [], "prechorus_classes": []}
    changed = True
    while changed:                       # tails: every occurrence right after a chorus line
        changed = False
        for x in sorted(set(c) - S):
            pos = [i for i, v in enumerate(c) if v == x]
            if (sum(i > 0 and c[i - 1] in S for i in pos) >= 2      # after >= 2 chorus lines (doubled tails count once)
                    and all(i > 0 and (c[i - 1] in S or c[i - 1] == x) for i in pos)
                    and len(info["added_tail"]) < max(2, len(pat) // 2)):
                S.add(x)
                info["added_tail"].append(x)
                changed = True
    core_loud = [loud[i] for i, v in enumerate(c) if v in S and loud and loud[i] is not None]
    ref_loud = float(np.median(core_loud)) if core_loud else None
    changed = LEAD_RULE
    changed = changed and not opens_with_call      # the calls already mark the chorus start
    while changed:                       # leads: every occurrence right before a chorus line
        changed = False
        for x in sorted(set(c) - S):
            pos = [i for i, v in enumerate(c) if v == x]
            if count[x] >= 2 and all(i + 1 < len(c) and c[i + 1] in S for i in pos):
                lv = [loud[i] for i in pos if loud and loud[i] is not None]
                short = ntok is None or all(ntok[i] <= LEAD_MAX_TOKENS for i in pos)
                if (ref_loud is not None and lv and float(np.median(lv)) >= ref_loud - 1.5 and short
                        and len(info["added_lead"]) < LEAD_MAX_LINES):
                    S.add(x)
                    info["added_lead"].append(x)
                    changed = True
                elif x not in info["prechorus_classes"]:
                    info["prechorus_classes"].append(x)
    return S, info


# ---------------------------------------------------------------- bars
def _beat(bars: np.ndarray, k: int, bpb: int) -> float:
    if 0 <= k < len(bars) - 1:
        return float(bars[k + 1] - bars[k]) / bpb
    return float(np.median(np.diff(bars))) / bpb


def bar_position(t: float, bars: np.ndarray, bpb: int) -> tuple[int, float]:
    """(bar index whose downbeat is at/before t, beats after that downbeat)."""
    k = int(np.searchsorted(bars, t, side="right")) - 1
    if k < 0:
        return -1, (t - bars[0]) / _beat(bars, 0, bpb)
    return k, (t - bars[k]) / _beat(bars, k, bpb)


def snap_start(t: float, bars: np.ndarray, bpb: int, phase: int | None = None,
               pickup_beats: float = PICKUP_BEATS) -> dict:
    """Section start bar for a first word at ``t`` (see module doc)."""
    k, beats = bar_position(t, bars, bpb)
    last = len(bars) - 2
    if k < 0:
        b0 = -beats
        return {"bar": 0, "pickup": b0 <= pickup_beats, "beat": 1 + beats, "rule": "before_grid",
                "confident": b0 <= pickup_beats}
    if beats < 1.0 or k >= last:
        return {"bar": min(k, last), "pickup": False, "beat": 1 + beats, "rule": "beat1", "confident": True}
    before = bpb - beats
    if before <= pickup_beats:
        return {"bar": k + 1, "pickup": True, "beat": 1 - before, "rule": "pickup", "confident": True}
    # beats 2..(bpb - pickup): late entry (k) or long pickup (k + 1)
    choice = k if beats < bpb / 2 else k + 1
    rule = "nearest"
    if phase is not None:
        ok = [b for b in (k, k + 1) if (b - phase) % 4 == 0]
        if len(ok) == 1:
            choice, rule = ok[0], "phrase"
    return {"bar": choice, "pickup": choice == k + 1, "beat": 1 + beats if choice == k else 1 - before,
            "rule": rule, "confident": False}


def _bar_of_end(t: float, bars: np.ndarray) -> int:
    """Index of the first bar that starts after the word ending at ``t``."""
    return int(np.searchsorted(bars, t - 1e-6, side="right"))


def _phrase_end(start: int, last_word_end: float, bars: np.ndarray, limit: int) -> int:
    need = max(1, _bar_of_end(last_word_end, bars) - start)
    for unit in (8, 4):
        e = start + unit * int(np.ceil(need / unit))
        if e <= limit and e - start - need < unit / 2 + 2:
            return e
    return min(limit, start + need)


# ---------------------------------------------------------------- vocal-stem onsets
def vocal_envelope(path: str | Path, hop_s: float = 0.01) -> tuple[np.ndarray, float] | None:
    """10 ms mean-square envelope (dB) of the vocal stem, streamed (low memory)."""
    try:
        import soundfile as sf

        sr = sf.info(str(path)).samplerate
        hop = int(sr * hop_s)
        parts = []
        for blk in sf.blocks(str(path), blocksize=hop * 2000, dtype="float32", always_2d=True):
            m = blk.mean(axis=1)
            n = len(m) // hop
            parts.append(np.mean(m[:n * hop].reshape(n, hop) ** 2, axis=1))
        e = np.convolve(np.concatenate(parts), np.ones(3) / 3, mode="same")
        return 10 * np.log10(e + 1e-10), hop_s
    except Exception:
        return None


def onset_refiner(env: np.ndarray, hop: float, before: float = 1.2, after: float = 0.8,
                  quiet_s: float = 0.35, rise_db: float = 15.0):
    """Callable t -> vocal-stem onset near t, or None. An onset counts only where
    the stem was quiet (below half-way between floor and peak, in dB) for
    ``quiet_s`` before and stays loud for 100 ms - i.e. a line entering after a
    breath / instrumental gap. Limits: backing vocals or reverb tails filling the
    gap hide the onset (then None)."""
    q = max(1, int(quiet_s / hop))

    def refine(t: float, after: float = after) -> float | None:
        i0, i1 = max(0, int((t - before) / hop)), min(len(env), int((t + after) / hop))
        if i1 - i0 < 20:
            return None
        seg = env[i0:i1]
        floor = float(np.percentile(env[max(0, i0 - int(2 / hop)):i1], 10))
        peak = float(np.percentile(seg, 95))
        if peak - floor < rise_db:
            return None
        above = seg > floor + 0.5 * (peak - floor)
        cands = [j for j in range(q, len(seg) - 10) if above[j:j + 10].all() and not above[j - q:j].any()]
        if not cands:
            return None
        j = min(cands, key=lambda j: abs((i0 + j) * hop - t))
        return (i0 + j) * hop

    return refine


# ---------------------------------------------------------------- sections
def _blocks(lines: list[dict], is_chorus: list[bool], cls: list[int], bars: np.ndarray,
            bar_period: float, split_at: set | None = None) -> list[dict]:
    """Group consecutive lines into lyric blocks (chorus runs / non-chorus runs),
    split at vocal gaps >= INST_GAP_BARS (and at the line positions ``split_at``:
    labelled reference section starts)."""
    blocks = []
    cur = None
    for i, ln in enumerate(lines):
        if ln["onset"] is None:
            continue
        gap = cur is not None and ln["onset"] - lines[cur["last"]]["end"] >= INST_GAP_BARS * bar_period
        if cur is None or gap or is_chorus[i] != cur["chorus"] or (split_at and i in split_at):
            cur = {"chorus": is_chorus[i], "first": i, "last": i, "gap_before": bool(gap) or cur is None}
            blocks.append(cur)
        else:
            cur["last"] = i
    if split_at:                       # labelled reference: keep its sections as they are
        return blocks
    # absorb a single non-chorus line sandwiched inside a chorus run (variation)
    merged = []
    for b in blocks:
        if (len(merged) >= 2 and merged[-1]["chorus"] is False and merged[-2]["chorus"] and b["chorus"]
                and merged[-1]["last"] == merged[-1]["first"] and not merged[-1]["gap_before"]
                and not b["gap_before"]):
            mid = merged.pop()
            merged[-1]["last"] = b["last"]
            del mid
            continue
        merged.append(b)
    blocks = merged
    # split double choruses at the restart of the chorus' usual first class
    ch = [b for b in blocks if b["chorus"]]
    if ch:
        lens = [b["last"] - b["first"] + 1 for b in ch]
        typ = float(np.median(lens))
        head = Counter(cls[b["first"]] for b in ch).most_common(1)[0][0]
        out = []
        for b in blocks:
            if b["chorus"] and b["last"] - b["first"] + 1 >= 1.7 * typ and typ >= 2:
                start = b["first"]
                for i in range(b["first"] + 1, b["last"] + 1):
                    if cls[i] == head and i - start >= 0.6 * typ and b["last"] - i + 1 >= 0.6 * typ:
                        out.append({**b, "first": start, "last": i - 1})
                        start = i
                        b = {**b, "gap_before": False}
                out.append({**b, "first": start, "last": b["last"]})
            else:
                out.append(b)
        blocks = out
    return blocks


TITLE_STOP = {"i", "you", "me", "my", "the", "a", "an", "of", "to", "in", "on", "it", "is", "and", "feat",
              "ft", "le", "la", "les", "de", "el", "y", "mi", "tu", "je", "me"}


def title_tokens(title: str | None) -> list[str]:
    """Content words of the song title (``lyrics_ref.clean_title``), folded."""
    from .lyrics_ref import clean_title

    toks = [t for t in tokenize(clean_title(title or "")) if t not in TITLE_STOP]
    return list(dict.fromkeys(toks))


def _has_title(ln: dict, tt: list[str]) -> bool:
    if not tt:
        return False
    toks = set(ln.get("class_tokens") or ln.get("tokens") or [])
    return sum(t in toks for t in tt) >= max(1, int(np.ceil(0.6 * len(tt))))


def title_hook(lines: list[dict], cls: list[int], loud: list[float | None] | None, is_ch: list[bool],
               title: str | None) -> tuple[list[bool] | None, dict]:
    """DJ-edit chorus for songs without a clear chorus (DJAI-064). Two rules:

    * **verse-refrain** (>= 3 stanzas ending on a title line, e.g. "... and nothing
      else matters"; used when repetition found no chorus or its 'chorus' covers
      >= 70 % of the sung lines): chorus = the stanza (run of lines through a title
      line) that recurs most often (ties: louder); the other stanzas are verses.
    * **title block** (repetition found no chorus, or its chorus has no title line
      and a title block is at least as loud, median line level >= chorus - 1 dB):
      chorus = the repeated line pattern (2..12 lines, >= 2 occurrences) holding a
      title line that covers the most lines (ties: louder, then the rotation that
      starts on a title line); the former chorus becomes ``postchorus``.

    Returns (chorus mask over the lines, info) or (None, info) when the
    repetition chorus stands (a chorus that holds the title, like 30)."""
    tt = title_tokens(title)
    n = len(lines)
    info = {"title_tokens": tt, "applied": False}
    if not tt or n < 4:
        return None, info
    tl_ = [_has_title(ln, tt) for ln in lines]

    def lv(idx):
        v = [loud[i] for i in idx if loud and loud[i] is not None]
        return float(np.median(v)) if v else 0.0

    ch_idx = [i for i in range(n) if is_ch[i]]
    covers_all = bool(ch_idx) and len(ch_idx) >= 0.7 * n
    # verse-refrain
    stanzas, start = [], 0
    for i in range(n):
        if tl_[i]:
            if i - start >= 1:
                stanzas.append((start, i))
            start = i + 1
    refrain_like = sum(tl_) <= 0.35 * n and stanzas and np.mean([b - a + 1 for a, b in stanzas]) >= 3
    head_pos = [i for i in range(n) if ch_idx and cls[i] == cls[ch_idx[0]]]
    closes = sum(1 for p in head_pos if p + 1 >= n or not is_ch[p + 1])      # head line ends a stanza
    if len(stanzas) >= 3 and refrain_like and ch_idx and tl_[ch_idx[0]] and len(head_pos) >= 4 and closes >= 2:
        # DJAI-077: the repetition chorus opens on the stanza-closing title line -> it is a refrain
        # line, not the chorus. Chorus = the repeated title-free block sung right after a stanza
        # ends (27: "Never cared for ..." - the published [Chorus]), at least as loud as the song.
        cnt = Counter(cls)
        best = None
        for L in range(2, min(8, n // 2) + 1):
            for i in range(1, n - L + 1):
                pat = tuple(cls[i:i + L])
                if any(tl_[i + k] for k in range(L)):
                    continue
                occ = _occurrences(cls, pat)
                if len(occ) < 2 or not all(o > 0 and tl_[o - 1] for o in occ):
                    continue
                key = (len(occ), round(lv([o + k for o in occ for k in range(L)]), 1), L)
                if best is None or key > best[0]:          # most occurrences, then louder, then longer
                    best = (key, pat)
        if best is not None and best[0][1] >= lv(range(n)):
            key, pat = best
            mask = [False] * n
            for i in range(1, n):
                if tl_[i - 1] and cls[i] == pat[0]:
                    j = i
                    while j < n and not tl_[j] and (cls[j] in pat or cnt[cls[j]] == 1):
                        mask[j] = True
                        j += 1
            return mask, {**info, "applied": True, "rule": "after_refrain", "stanzas": len(stanzas),
                          "occurrences": int(sum(1 for i in range(1, n) if mask[i] and not mask[i - 1])),
                          "lines": len(pat), "level_db": key[1],
                          "reason": "the repetition chorus opens on the stanza-closing title line",
                          "old_chorus_classes": []}
    if len(stanzas) >= 3 and refrain_like and (not ch_idx or covers_all):
        groups: dict = {}
        for a, b in stanzas:
            groups.setdefault(tuple(cls[a:a + 2]), []).append((a, b))
        rep = [(len(g), round(lv([i for a, b in g for i in range(a, b + 1)]), 1), k) for k, g in groups.items()
               if len(g) >= 2]
        if rep:
            occ_n, level, k = max(rep)
            mask = [False] * n
            for a, b in groups[k]:
                for i in range(a, b + 1):
                    mask[i] = True
            return mask, {**info, "applied": True, "rule": "verse_refrain", "stanzas": len(stanzas),
                          "occurrences": occ_n, "lines": int(np.mean([b - a + 1 for a, b in groups[k]])),
                          "level_db": level, "reason": "every stanza ends on the title line",
                          "old_chorus_classes": []}
    if ch_idx and any(tl_[i] for i in ch_idx):
        return None, {**info, "note": "repetition chorus holds the title"}
    best = None
    for L in range(2, min(12, n // 2) + 1):
        seen = set()
        for i in range(n - L + 1):
            pat = tuple(cls[i:i + L])
            if pat in seen:
                continue
            seen.add(pat)
            occ = _occurrences(cls, pat)
            if len(occ) < 2:
                continue
            idx = [o + k for o in occ for k in range(L)]
            if not any(tl_[j] for j in idx):
                continue
            key = (L * len(occ), round(lv(idx), 1), tl_[occ[0]], -occ[0])
            if best is None or key > best[0]:
                best = (key, pat, occ)
    reason = "no repetition chorus" if not ch_idx else "chorus has no title line"
    if best is None:
        return None, {**info, "reason": reason, "note": "no repeated block with the title"}
    key, pat, occ = best
    if ch_idx and key[1] < lv(ch_idx) - 1.0:
        return None, {**info, "reason": reason, "note": "title block quieter than the chorus"}
    mask = [False] * n
    for o in occ:
        for k in range(len(pat)):
            mask[o + k] = True
    return mask, {**info, "applied": True, "rule": "title_block", "reason": reason, "lines": len(pat),
                  "occurrences": len(occ), "level_db": key[1],
                  "old_chorus_classes": sorted({cls[i] for i in ch_idx})}


def _chorus_tails(lines: list[dict], is_ch: list[bool], cls: list[int], bar_period: float) -> list[bool]:
    """Last lines of a chorus often vary its words ("... you played it, you played it"): up to
    ``TAIL_MAX_LINES`` lines sung once, straight on from a chorus, with >= ``TAIL_VOCAB`` of
    their words from the chorus join it (lines sung again are a post-chorus or the next block)."""
    count = Counter(cls)
    vocab = {t for ln, f in zip(lines, is_ch) if f for t in ln.get("class_tokens") or ()}
    out = list(is_ch)
    for i in range(1, len(lines)):
        if out[i] or not out[i - 1] or count[cls[i]] > 1 or lines[i]["onset"] - lines[i - 1]["end"] >= bar_period:
            continue
        if i >= TAIL_MAX_LINES and all(out[i - 1 - k] and not is_ch[i - 1 - k] for k in range(TAIL_MAX_LINES)):
            continue
        toks = lines[i].get("class_tokens") or []
        if len(toks) >= 2 and sum(t in vocab for t in toks) >= TAIL_VOCAB * len(toks):
            out[i] = True
    return out


def _repeat_label(b: dict, lines: list[dict], cls: list[int], count: Counter, pre_cls: set,
                  prev_ch: bool, next_ch: bool, later_ch: bool = False) -> str | None:
    """The user's rule (DJAI-088): "a verse will never be repeated" - only the chorus or the
    pre-chorus right before it repeats. A plain block that is sung again is therefore no verse:
    pre-chorus words sung away from a chorus (03) stay pre-chorus, a pattern repeated only inside
    a block with a chorus still to come is a bridge (09), anything else is chorus.
    Not applied right before a chorus (repeated lines there are the pre-chorus, the rest of the
    block its verse), to a block opening on a line sung once (a verse running into its pre-chorus)
    nor to a long block after a chorus (the next verse). None: it may be a verse."""
    nl = b["last"] - b["first"] + 1
    if nl < 2 or next_ch or count[cls[b["first"]]] < 2 or (prev_ch and nl > VERSE_RULE_POST_LINES):
        return None
    need = VERSE_REPEAT_POST if prev_ch else VERSE_REPEAT_PART
    idx = range(b["first"], b["last"] + 1)
    own = {cls[i] for i in idx}
    if _sung_again(b, lines, cls, count) < need:
        return None
    if len(own & pre_cls) >= 0.5 * len(own):
        return "prechorus"
    if _sung_again(b, lines, cls, count, pre_cls) < need:
        return None
    inb = Counter(cls[i] for i in idx)
    outside = sum(count[cls[i]] > inb[cls[i]] for i in idx) / nl
    return "bridge" if later_ch and outside < need else "chorus"


def _sung_again(b: dict, lines: list[dict], cls: list[int], count: Counter, skip: frozenset | set = frozenset()) -> float:
    """Share of a block's lines sung again: on a line outside the block, or inside it as a
    repeated pattern of >= 2 different lines (one line doubled inside a bridge is not a
    repeat; vocables and the classes ``skip`` don't count)."""
    c = cls[b["first"]:b["last"] + 1]
    inb = Counter(c)
    again = {k for k, x in enumerate(c) if count[x] > inb[x]}
    for L in range(2, len(c) // 2 + 1):
        for k in range(len(c) - L + 1):
            pat = tuple(c[k:k + L])
            occ = _occurrences(c, pat)
            if len(set(pat)) >= 2 and len(occ) >= 2:
                again.update(o + j for o in occ for j in range(L))
    return sum(not lines[b["first"] + k].get("vocable") and c[k] not in skip for k in again) / len(c)


def _full_chorus(b: dict, cls: list[int], core: set) -> bool:
    return len({cls[i] for i in range(b["first"], b["last"] + 1)} & core) > HOOK_PART * len(core)


def _join_chorus_fragments(blocks: list[dict], lines: list[dict], cls: list[int], is_ch: list[bool],
                           bar_period: float) -> list[dict]:
    """A last chorus sung in pieces with instrumental bars between them (40): the chorus
    fragments after the last full chorus are one chorus when they keep singing for at
    least ``FRAGMENT_MIN_BARS``, each piece within ``FRAGMENT_GAP_BARS`` of the one before.
    Anything shorter stays an outro hook mention (16, 26)."""
    core = {cls[i] for i, f in enumerate(is_ch) if f}
    full = [k for k, b in enumerate(blocks) if b["chorus"] and _full_chorus(b, cls, core)]
    if len(core) < 4 or len(full) < 2 or full[-1] + 2 >= len(blocks):
        return blocks
    tail = blocks[full[-1] + 1:]
    if not all(b["chorus"] for b in tail) or any(
            lines[b["first"]]["onset"] - lines[a["last"]]["end"] > FRAGMENT_GAP_BARS * bar_period
            for a, b in zip(tail, tail[1:])):
        return blocks
    if lines[tail[-1]["last"]]["end"] - lines[tail[0]["first"]]["onset"] < FRAGMENT_MIN_BARS * bar_period:
        return blocks
    return blocks[:full[-1] + 1] + [{**tail[0], "last": tail[-1]["last"], "fragments": True}]


def _label_blocks(blocks: list[dict], lines: list[dict], cls: list[int], is_ch: list[bool], bars: np.ndarray,
                  nb: int, bar_period: float) -> list[dict]:
    """Heuristic block labels from repetition (no labelled reference): hook mentions,
    pre-/post-chorus splits, verse / pre-chorus / bridge / intro by position."""
    blocks = _join_chorus_fragments(blocks, lines, cls, is_ch, bar_period)
    # single-line "chorus" blocks are hook mentions, not choruses
    single = []
    for k, b in enumerate(blocks):
        if b["chorus"] and b["last"] == b["first"]:
            b["chorus"] = False
            single.append(k)
    ch_k = [k for k, b in enumerate(blocks) if b["chorus"]]
    sset = set(single)
    for k in single:                      # a lone hook line opening the song / in its trailing hook lines
        if ch_k and ((k < ch_k[0] and all(j in sset for j in range(k))) or
                     (k > ch_k[-1] and all(j in sset for j in range(k, len(blocks))))):
            blocks[k]["hook"] = True
    # ... and so are blocks that sing under half of a >= 4-class chorus before the first / after
    # the last full chorus (intro / outro hook repeats; DJAI-077: 16, 26 vs published labels)
    core = {cls[i] for i, f in enumerate(is_ch) if f}
    if len(core) >= 4:
        full = [k for k, b in enumerate(blocks) if b["chorus"] and _full_chorus(b, cls, core)]
        for k, b in enumerate(blocks):
            if b["chorus"] and len(full) >= 2 and k not in full and (k < full[0] or k > full[-1]) \
                    and not b.get("fragments"):
                b["chorus"] = False
                b["hook"] = True
    merged = []
    for b in blocks:                      # re-join plain blocks split only by a demoted hook line
        if (merged and not b["chorus"] and not merged[-1]["chorus"] and not b["gap_before"]
                and not b.get("hook") and not merged[-1].get("hook")):
            merged[-1]["last"] = b["last"]
        else:
            merged.append(dict(b))
    blocks = merged
    count = Counter(cls)
    rep = [count[c] >= 2 for c in cls]

    # split repeated heads (post-chorus) / tails (pre-chorus) off mostly-unique plain blocks
    split = []
    for bi, b in enumerate(blocks):
        prev_ch = bi > 0 and blocks[bi - 1]["chorus"] and not b["gap_before"]
        next_ch = bi + 1 < len(blocks) and blocks[bi + 1]["chorus"] and not blocks[bi + 1]["gap_before"]
        if b["chorus"] or b.get("hook"):
            split.append(b)
            continue
        f, l = b["first"], b["last"]
        inb = Counter(cls[i] for i in range(f, l + 1))
        rep_b = {i: count[cls[i]] > inb[cls[i]] for i in range(f, l + 1)}   # sung outside this block too
        h = f
        while prev_ch and h <= l and rep_b[h]:
            h += 1
        t = l
        while next_ch and t >= h and rep_b[t]:
            t -= 1
        parts = []
        if prev_ch and h - f >= 2 and h <= l:
            parts.append({**b, "first": f, "last": h - 1, "kind": "post"})
        else:
            h = f
        if next_ch and l - t >= 2 and t >= h:
            parts.append({**b, "first": h, "last": t, "gap_before": b["gap_before"] if h == f else False})
            parts.append({**b, "first": t + 1, "last": l, "gap_before": False, "kind": "pre"})
        else:
            parts.append({**b, "first": h, "last": l, "gap_before": b["gap_before"] if h == f else False})
        split += [p for p in parts if p["first"] <= p["last"]]
    blocks = split

    # classes sung right before a chorus somewhere: such material is pre-chorus, not post-chorus
    pre_cls = set()
    for bi, b in enumerate(blocks[:-1]):
        if not b["chorus"] and blocks[bi + 1]["chorus"] and not blocks[bi + 1]["gap_before"]:
            pre_cls |= {cls[i] for i in range(b["first"], b["last"] + 1)}
    # labels
    n_ch_seen = 0
    verse_lines = None
    first_ch = next((i for i, b in enumerate(blocks) if b["chorus"]), None)
    for bi, b in enumerate(blocks):
        nl = b["last"] - b["first"] + 1
        if b["chorus"]:
            b["label"] = "chorus"
            n_ch_seen += 1
            continue
        if b.get("hook"):                          # intro / outro hook repeat (see above)
            b["label"] = "intro" if not n_ch_seen else "outro"
            continue
        r = np.mean(rep[b["first"]:b["last"] + 1])
        prev_ch = bi > 0 and blocks[bi - 1]["chorus"] and not b["gap_before"]
        next_ch = bi + 1 < len(blocks) and blocks[bi + 1]["chorus"] and not blocks[bi + 1]["gap_before"]
        span_bars = ((lines[blocks[bi + 1]["first"]]["onset"] if bi + 1 < len(blocks) else lines[b["last"]]["end"])
                     - lines[b["first"]]["onset"]) / bar_period
        own = {cls[i] for i in range(b["first"], b["last"] + 1)}
        # DJAI-078: repeated = sung again OUTSIDE this block (a line doubled inside a bridge -
        # "how could you throw it all away" x2 - is not a post-chorus)
        r_out = np.mean([count[cls[i]] > sum(1 for k in range(b["first"], b["last"] + 1) if cls[k] == cls[i])
                         for i in range(b["first"], b["last"] + 1)])
        if (b.get("kind") == "post" or (r >= 0.6 and r_out >= 0.6 and prev_ch and n_ch_seen and nl <= 6)) \
                and not own & pre_cls:
            b["label"], b["chorus"], b["post"] = "chorus", True, True
        elif (b.get("kind") == "pre" or (r >= 0.6 and next_ch)) and span_bars <= 8.5:
            b["label"] = "prechorus"
        elif (bi == 0 and nl <= 2 and first_ch == 2 and blocks[1]["last"] - blocks[1]["first"] <= 1
              and any(not x["chorus"] and x["last"] - x["first"] >= 2 for x in blocks[2:])):
            b["label"] = "intro"                   # ad-lib, then a one-line lead block, then the chorus
        elif (bi == 0 and first_ch == 1 and (nl <= 2 or (
                nl <= 8 and span_bars <= 8.5 and lines[b["first"]]["onset"] < bars[min(4, nb)] and any(
                    not x["chorus"] and x["last"] - x["first"] + 1 >= nl for x in blocks[2:])))
              and any(not x["chorus"] and x["last"] - x["first"] >= 2 for x in blocks[2:])):
            # vocal intro / ad-lib: <= 2 lines, or <= 8 bars sung from the very start straight into the chorus
            b["label"] = "intro"
        elif n_ch_seen >= 2 and verse_lines and nl < 0.6 * verse_lines and next_ch and r < 0.6:
            b["label"] = "bridge"
        elif (verse_lines or n_ch_seen) and (repeat := _repeat_label(   # the first block sung is verse 1
                b, lines, cls, count, pre_cls, prev_ch,
                next_ch or (bi + 2 < len(blocks) and blocks[bi + 2]["chorus"] and not blocks[bi + 1]["gap_before"]
                            and {cls[i] for i in range(blocks[bi + 1]["first"], blocks[bi + 1]["last"] + 1)} <= pre_cls),
                any(x["chorus"] for x in blocks[bi + 1:]))) is not None:
            b["label"] = repeat                    # DJAI-088: a verse is never repeated
            if repeat == "chorus":
                b["chorus"], b["post"], b["verse_rule"] = True, prev_ch, True
                n_ch_seen += 1
        else:
            b["label"] = "verse"
            verse_lines = verse_lines or nl

    hook_in = [bi for bi, b in enumerate(blocks) if b.get("hook") and b["label"] == "intro"]
    if hook_in and sum(b["last"] - b["first"] + 1 for b in blocks[:hook_in[-1]]) <= 4:
        for b in blocks[:hook_in[-1]]:           # ad-libs before an intro hook are intro too
            b["label"] = "intro"
    return blocks


def sections_from_lines(lines: list[dict], bars: np.ndarray, bpb: int, *,
                        mix_db: list[float] | None = None, analysis_chorus: list[dict] | None = None,
                        pickup_beats: float = PICKUP_BEATS, refine=None,
                        title: str | None = None, hook_info: dict | None = None,
                        ref_sections: list[dict] | None = None) -> tuple[list[dict], list[str]]:
    """Label + bar-snap lyric sections. ``refine``: optional t -> vocal onset;
    ``title``: song title for the title-hook rule (``title_hook``); ``ref_sections``:
    published section labels on the reference line indices (``lyrics_ref.load_section_reference``,
    [{"kind", "lines": [first, last]}]) - when given they decide the labels (strongest evidence)."""
    warnings: list[str] = []
    lines = [ln for ln in lines if ln.get("onset") is not None]
    nb = len(bars) - 1
    bar_period = float(np.median(np.diff(bars)))
    if not lines:
        return [], ["no timed lyric lines"]
    asr_lines = all("cls" in ln for ln in lines)          # ASR-only pseudo lines (classes from repeats)
    cls = [ln["cls"] for ln in lines] if asr_lines else line_classes(lines)
    loud = None
    if mix_db is not None:
        loud = []
        for ln in lines:
            k = bar_position(ln["onset"], bars, bpb)[0]
            loud.append(float(mix_db[k]) if 0 <= k < len(mix_db) else None)
    S, cinfo = chorus_lines(cls, loud, [len(ln.get("class_tokens") or ln.get("tokens") or []) for ln in lines],
                            spread=asr_lines and SPREAD_ASR)
    is_ch = [c in S for c in cls]
    if asr_lines and FAMILY_CHORUS and any(ln.get("rep_chorus") for ln in lines):
        is_ch = [bool(ln.get("rep_chorus")) for ln in lines]      # DJAI-078: most repeated block (repeat_family)
    ref_kind = None
    if ref_sections:
        by_idx = {}
        for sec in ref_sections:
            for i in range(sec["lines"][0], sec["lines"][1] + 1):
                by_idx[i] = (sec["kind"], i == sec["lines"][0])
        ref_kind = [by_idx.get(ln.get("ref_index"), ("verse", False)) for ln in lines]
        is_ch = [k == "chorus" for k, _ in ref_kind]
    mask, hinfo = (title_hook(lines, cls, loud, is_ch, title) if title and ref_kind is None
                   else (None, {"applied": False}))
    old_ch_cls = set()
    if mask is not None:
        old_ch_cls = set(hinfo["old_chorus_classes"])
        is_ch = mask
        warnings.append(f"title hook rule ({hinfo['rule']}): chorus = {hinfo['lines']}-line block "
                        f"x{hinfo['occurrences']} ({hinfo['reason']})")
    if hook_info is not None:
        hook_info.update(hinfo)
    if loud and any(is_ch) and not all(is_ch):
        lc = [x for x, f in zip(loud, is_ch) if f and x is not None]
        lv = [x for x, f in zip(loud, is_ch) if not f and x is not None]
        if lc and lv and np.median(lc) <= np.median(lv) + 0.5:
            warnings.append(f"chorus lines not louder than other lines ({np.median(lc):.1f} vs "
                            f"{np.median(lv):.1f} dB): repetition-only labels, check by ear")
    if ref_kind is None:
        is_ch = _chorus_tails(lines, is_ch, cls, bar_period)
    split_at = {i for i, (k, first) in enumerate(ref_kind) if first} if ref_kind else None
    blocks = _blocks(lines, is_ch, cls, bars, bar_period, split_at)
    if ref_kind is not None:
        for b in blocks:
            k = ref_kind[b["first"]][0]
            b["label"] = REF_KIND_LABEL.get(k, "verse")
    else:
        blocks = _label_blocks(blocks, lines, cls, is_ch, bars, nb, bar_period)
    if old_ch_cls:                       # the former repetition chorus is the hook's companion block
        split = []
        for b in blocks:
            if b["chorus"]:
                split.append(b)
                continue
            runs, cur = [], None             # runs of old-chorus-class lines (>= 2) vs other lines
            for i in range(b["first"], b["last"] + 1):
                m = cls[i] in old_ch_cls
                if cur is None or m != cur[2]:
                    cur = [i, i, m]
                    runs.append(cur)
                else:
                    cur[1] = i
            merged = []
            for r in runs:                   # a 1-line run joins its neighbour
                if merged and (r[1] - r[0] < 1 or merged[-1][1] - merged[-1][0] < 1) and not (
                        r[2] and merged[-1][2] is False and r[1] - r[0] >= 1 and merged[-1][1] - merged[-1][0] >= 1):
                    merged[-1] = [merged[-1][0], r[1], r[2] if r[1] - r[0] >= merged[-1][1] - merged[-1][0] else merged[-1][2]]
                else:
                    merged.append(list(r))
            for k, (f, l, m) in enumerate(merged):
                nb_ = {**b, "first": f, "last": l, "gap_before": b["gap_before"] if k == 0 else False}
                if m:
                    nb_["label"] = "postchorus"
                split.append(nb_)
        blocks = split
    # first-word time of each section; the vocal-stem onset may move it by <= 0.8 s
    for b in blocks:
        ln = lines[b["first"]]
        b["t0"], b["t0_source"] = ln["onset"], ln["source"]
        # after an instrumental gap Whisper often starts the first word early: look further ahead
        wide = 1.3 if b["gap_before"] else 0.8
        if ln.get("calibrated"):                   # ASR-only lines: onset already calibrated (DJAI-078)
            b["t0_source"] = ln.get("onset_rule", ln["source"])
            continue
        r = refine(ln["onset"], after=wide) if refine is not None else None
        if r is not None and abs(r - ln["onset"]) <= wide:
            kd = int(np.searchsorted(bars, ln["onset"], side="right"))      # next downbeat after the ASR onset
            crosses = r > ln["onset"] and kd < len(bars) and ln["onset"] < bars[kd] <= r
            if crosses:      # never move a pickup past the downbeat: the earlier word start is kept (DJAI-066)
                b["vocal_onset_s"] = float(r)
            else:
                b["t0"], b["t0_source"] = float(r), f"{ln['source']}+vocal_onset"
    # phrase phase from unambiguous starts
    snaps = [snap_start(b["t0"], bars, bpb, None, pickup_beats) for b in blocks]
    conf = [s["bar"] % 4 for s, b in zip(snaps, blocks) if s["confident"] and b["label"] in ("chorus", "verse")]
    phase = Counter(conf).most_common(1)[0][0] if conf else None
    snaps = [snap_start(b["t0"], bars, bpb, phase, pickup_beats) for b in blocks]
    beat3 = sum(1 for s in snaps if 1.75 <= s["beat"] - 1 < 2.5)
    if len(snaps) >= 4 and beat3 >= 0.4 * len(snaps):
        warnings.append(f"grid half-bar phase suspect: {beat3}/{len(snaps)} section first words land on beat 3")

    secs = []
    for b, s in zip(blocks, snaps):
        first = lines[b["first"]]
        mr = first.get("match_ratio", 0.0)
        c = (0.55 + 0.45 * min(1.0, mr * 1.5)) if first["source"] == "asr" else 0.35
        if first.get("suspect"):
            c *= 0.6
        lyric_conf = c
        c *= 1.0 if s["confident"] else 0.6
        secs.append({"label": b["label"], "start_bar": int(s["bar"]), "first_word_s": float(b["t0"]),
                     "lyric_conf": round(float(lyric_conf), 3),
                     "onset_source": b["t0_source"],
                     "pickup": bool(s["pickup"]), "first_word_beat": round(float(s["beat"]), 2),
                     "snap_rule": s["rule"], "confidence": round(float(c), 2),
                     "lines": [b["first"], b["last"]],
                     "last_word_end_s": float(max(lines[i]["end"] for i in range(b["first"], b["last"] + 1))),
                     "gap_before": bool(b["gap_before"]), "post": bool(b.get("post")),
                     "verse_rule": bool(b.get("verse_rule"))})
    # monotonic starts: a section snapped onto (or before) its predecessor's bar joins it
    kept = []
    for s in secs:
        if kept and s["start_bar"] <= kept[-1]["start_bar"]:
            warnings.append(f"{s['label']} at {s['first_word_s']:.1f}s merged into {kept[-1]['label']} "
                            f"at bar {kept[-1]['start_bar']}")
            kept[-1]["lines"][1] = s["lines"][1]
            kept[-1]["last_word_end_s"] = max(kept[-1]["last_word_end_s"], s["last_word_end_s"])
            continue
        kept.append(s)
    secs = kept
    # ends, inst gaps
    out = []
    for i, s in enumerate(secs):
        nxt = secs[i + 1]["start_bar"] if i + 1 < len(secs) else nb
        gap = i + 1 < len(secs) and secs[i + 1]["gap_before"]
        if gap or i + 1 == len(secs):
            end = _phrase_end(s["start_bar"], s["last_word_end_s"], bars, nxt)
        else:
            end = nxt
        s["end_bar"] = int(max(end, s["start_bar"] + 1))
        # a post-chorus hook joins its chorus while the whole stays <= 16 bars
        if (s.get("post") and out and out[-1]["label"] == "chorus" and out[-1]["end_bar"] == s["start_bar"]
                and s["end_bar"] - out[-1]["start_bar"] <= 16):
            out[-1]["end_bar"] = s["end_bar"]
            out[-1]["last_word_end_s"] = s["last_word_end_s"]
            out[-1]["lines"][1] = s["lines"][1]
        else:
            if s.get("post") and s.get("verse_rule"):      # sung again right after the chorus, too long to join it
                s["label"] = "postchorus"
            out.append(s)
        if s["end_bar"] < nxt:
            out.append({"label": "inst" if i + 1 < len(secs) else "outro", "start_bar": s["end_bar"],
                        "end_bar": int(nxt), "first_word_s": None, "pickup": False, "confidence": 0.8,
                        "first_word_beat": None, "snap_rule": "gap"})
    if out and out[0]["start_bar"] > 0:
        if out[0]["label"] == "intro":
            out[0]["start_bar"] = 0
        else:
            out.insert(0, {"label": "intro", "start_bar": 0, "end_bar": out[0]["start_bar"], "first_word_s": None,
                           "pickup": False, "confidence": 0.9, "first_word_beat": None, "snap_rule": "start"})
    # phrase sanity on choruses: a chorus 1-2 bars past a 4-bar phrase whose words
    # are over by then ends on the phrase; the spare bars become ``inst``
    fixed = []
    for s in out:
        L = s["end_bar"] - s["start_bar"]
        if s["label"] == "chorus" and L > 4 and L % 4 in (1, 2):
            e = s["start_bar"] + 4 * (L // 4)
            half = _beat(bars, e, bpb) * 0.5
            if s.get("last_word_end_s", 1e9) <= bars[min(e, nb)] + half:
                fixed.append({**s, "end_bar": e})
                fixed.append({"label": "inst", "start_bar": e, "end_bar": s["end_bar"], "first_word_s": None,
                              "pickup": False, "confidence": 0.6, "first_word_beat": None,
                              "snap_rule": "phrase_tail"})
                continue
        if s["label"] == "chorus" and L % 4:
            warnings.append(f"chorus at bar {s['start_bar']} is {L} bars (not a 4-bar multiple)")
        fixed.append(s)
    out = fixed
    counters: Counter = Counter()
    for s in out:
        s["index"] = counters[s["label"]]
        counters[s["label"]] += 1
        s["start_s"] = float(bars[min(s["start_bar"], nb)])
    return out, warnings


# ---------------------------------------------------------------- phrase-consistent sections (DJAI-063)
LEADIN_MAX_BARS = 2.5     # a chorus lead-in (one short line) starts at most this far before the chorus line
LEADIN_MAX_TOKENS = 5     # ... on ASR lines: longer is a pre-chorus line, not a lead-in (real lyric lines may be: 12)
LATTICE_WEIGHT = 1.0      # score for a start on the phrase lattice
STRENGTH_WEIGHT = 0.3     # x boundary strength (0..1.5) at the start
LEADIN_COST = 0.35        # prior cost of starting a chorus at a lead-in line
REPEAT_WEIGHT = 0.6       # max total consistency bonus per chorus (shared over its pairs)
CHORUS_LEN_COST = {8: 0.0, 16: 0.0, 12: 0.5, 4: 0.8, 24: 0.7, 20: 0.9}


PHASE_WINDOW = 12         # bars each side for the local phrase-phase evidence
CLARITY_FULL = 0.2        # lattice phase margin at which the lattice term reaches full weight
EARLY_COSTS = {1: 0.45, 2: 0.6}   # a phrase that starts 1-2 bars before its first word (instrumental bars)
EARLY_MIN_PEAK = 0.1      # ... only at a real band boundary (peak strength)
MAX_PICKUP_BEATS = 1.5    # a first word at most this early counts as a pickup into the next bar
MAX_PICKUP_STRONG = 1.5   # ... up to this with a strong band boundary on that bar (= cap: no extension)
STRONG_PEAK = 0.3         # peak strength that counts as a strong boundary
CHORUS_TAIL_PICKUP = 2.5  # ... but a lead into the bar that completes the chorus before it to 8/16 bars
MAX_LATE_BEATS = 3.0      # a first word this late in its bar (beat 4) is a pickup to the next bar, not a late entry


def phase_clarity(strength: np.ndarray, unit: int = 4, window: int = PHASE_WINDOW) -> np.ndarray:
    """For every bar c: (E(c's phase) - best other phase) / E(c's phase), where
    E(p) = triangular-weighted boundary strength at bars = p (mod unit) within
    ``window`` bars of c. > 0: c lies on the locally strongest phrase phase;
    ~0: no clear phrase phase here; < 0: another phase is stronger."""
    s = np.asarray(strength, float)
    n = len(s)
    out = np.zeros(n)
    for c in range(n):
        lo, hi = max(0, c - window), min(n, c + window + 1)
        b = np.arange(lo, hi)
        w = 1.0 - np.abs(b - c) / (window + 1.0)
        E = np.array([np.sum((s[b] * w)[(b - c) % unit == q]) for q in range(unit)])   # q = offset from c
        mine, other = E[0], E[1:].max()
        out[c] = (mine - other) / (mine + 1e-9) if mine > 0 else -1.0
    return out


def peak_strength(strength: np.ndarray, width: int = 9) -> np.ndarray:
    """Boundary strength above its running median (``width`` bars): the steady
    bar-to-bar novelty of a busy arrangement carries no phrase information."""
    s = np.asarray(strength, float)
    h = width // 2
    med = np.array([np.median(s[max(0, i - h):i + h + 1]) for i in range(len(s))])
    return np.clip(s - med, 0.0, None)


def lattice_clarity(strength: np.ndarray, lattice_bars: list[int], unit: int = 4, pad: int = 8) -> np.ndarray:
    """Per bar c: how clearly the phrase lattice's phase holds where c is, signed.
    The lattice is split into runs of constant phase (between shifts); for the run
    containing c, E(q) = boundary strength summed over the run (+-``pad`` bars) at
    bars = q (mod unit); clarity = (E(run phase) - best other) / E(run phase).
    Bars on the run's phase get +clarity, other bars -max(clarity, 0.05)."""
    s = np.asarray(strength, float)
    n = len(s)
    lb = sorted(set(int(b) for b in lattice_bars))
    runs, start = [], lb[0] if lb else 0
    for a, b in zip(lb, lb[1:]):
        if (b - a) % unit:
            runs.append((start, b))
            start = b
    runs.append((start, n))
    out = np.zeros(n)
    for r0, r1 in runs:
        lo, hi = max(0, r0 - pad), min(n, r1 + pad)
        b = np.arange(lo, hi)
        ph = r0 % unit
        E = np.array([s[b][(b % unit) == q].sum() for q in range(unit)])
        other = max(E[q] for q in range(unit) if q != ph)
        cl = (E[ph] - other) / (E[ph] + 1e-9) if E[ph] > 0 else 0.0
        for c in range(max(0, r0 if r0 != runs[0][0] else 0), min(n, r1)):
            out[c] = cl if c % unit == ph else -max(cl, 0.05)
    return out


def _late_cost(x: float) -> float:
    """Prior cost of a start whose first word comes ``x`` beats after its downbeat."""
    return 0.0 if x < 1.0 else 0.12 * (x - 1.0)


def _pickup_cost(y: float) -> float:
    """Prior cost of a start whose first word comes ``y`` beats before its downbeat."""
    return 0.0 if y <= PICKUP_BEATS else 0.1 * (y - PICKUP_BEATS)


def _word_relation(t: float, bar: int, bars: np.ndarray, bpb: int) -> tuple[str, float]:
    """(relation, beats from the downbeat of ``bar``) for a first word at ``t``."""
    nb = len(bars) - 1
    d = (t - bars[min(max(bar, 0), nb)]) / _beat(bars, min(max(bar, 0), nb - 1), bpb)
    if -PICKUP_BEATS - 0.05 <= d < 1.0:
        return ("pickup" if d < 0 else "beat1"), d
    if d < 0:
        return ("long_pickup" if d >= -bpb else "early"), d
    return ("late_entry" if d < bpb else "late"), d


def start_candidates(t: float, bars: np.ndarray, bpb: int, *, extra_cost: float = 0.0, tag: str = "first_line",
                     max_pickup: float | None = None, strong=None):
    """Possible section starts for a first word at ``t``: the bar it falls in
    (late entry) and the next bar (pickup), with the prior cost of each.

    ``max_pickup`` (beats): the next bar is offered only when the word comes at
    most this early (``MAX_PICKUP_BEATS``; up to ``MAX_PICKUP_STRONG`` when
    ``strong(bar)`` says the band has a strong boundary there) -- a longer lead
    means the line starts in the earlier bar, which is then the section start."""
    nb = len(bars) - 1
    k, x = bar_position(t, bars, bpb)
    out = {}
    if 0 <= k < nb and (max_pickup is None or x < MAX_LATE_BEATS or k + 1 >= nb):
        out[k] = (_late_cost(x) + extra_cost, tag)          # late entry: first word on beat 1..3
    if k + 1 < nb:
        y = bpb - x if k >= 0 else 0.0
        ok = max_pickup is None or y <= max_pickup or (
            strong is not None and y <= MAX_PICKUP_STRONG and strong(k + 1))
        if ok or k < 0:
            c = _pickup_cost(y) + extra_cost if k >= 0 else extra_cost
            if k + 1 not in out or c < out[k + 1][0]:
                out[max(k + 1, 0)] = (c, tag)
    return out


def _diag_sim(S: np.ndarray, a: int, b: int, L: int) -> float:
    n = len(S)
    m = min(L, n - a, n - b)
    if m <= 0 or a < 0 or b < 0:
        return float("nan")
    return float(np.mean(S[np.arange(a, a + m), np.arange(b, b + m)]))


def _choose_joint(cands: list[dict], S: np.ndarray | None, L: int) -> list[int]:
    """Pick one start per chorus occurrence: own score + similarity consistency
    with the other occurrences (exhaustive when small, else coordinate ascent)."""
    import itertools

    keys = [sorted(c) for c in cands]
    own = [np.array([cands[i][k] for k in keys[i]]) for i in range(len(cands))]
    n = len(cands)
    if S is None or n < 2:
        return [keys[i][int(np.argmax(own[i]))] for i in range(n)]
    lam = REPEAT_WEIGHT / (n - 1)
    pair = {}
    for i in range(n):
        for j in range(i + 1, n):
            M = np.array([[_diag_sim(S, a, b, L) for b in keys[j]] for a in keys[i]])
            M = np.nan_to_num(M, nan=np.nanmin(M) if np.isfinite(M).any() else 0.0)
            # 0 at the best-matching pair of starts, down to -1 when >= 0.1 less similar:
            # small similarity differences (loops, noise) do not move a start
            pair[i, j] = np.clip((M - float(M.max())) / 0.1, -1.0, 0.0)

    def total(ch):
        v = sum(own[i][ch[i]] for i in range(n))
        return v + lam * sum(pair[i, j][ch[i], ch[j]] for i in range(n) for j in range(i + 1, n))

    sizes = [len(k) for k in keys]
    if np.prod(sizes, dtype=float) <= 20000:
        best = max(itertools.product(*[range(m) for m in sizes]), key=total)
    else:
        best = [int(np.argmax(o)) for o in own]
        for _ in range(10):
            changed = False
            for i in range(n):
                cur = total(best)
                for v in range(sizes[i]):
                    trial = list(best)
                    trial[i] = v
                    if total(trial) > cur + 1e-9:
                        best, cur, changed = trial, total(trial), True
            if not changed:
                break
    return [keys[i][best[i]] for i in range(n)]


def repeat_consistency(starts: list[int], S: np.ndarray, L: int = 8, span: int = 3) -> list[dict]:
    """For each chorus start: the shift (bars, |d| <= span) that best matches the
    other occurrences' starts on the bar self-similarity diagonal; 0 = the
    occurrences share the same internal alignment. ``margin`` = similarity at
    the chosen alignment minus the best other shift."""
    out = []
    for i, a in enumerate(starts):
        others = [b for j, b in enumerate(starts) if j != i]
        if not others:
            out.append({"best_shift": 0, "margin": None, "similarity": None})
            continue
        sims = {}
        for d in range(-span, span + 1):
            v = [_diag_sim(S, a + d, b, L) for b in others]
            v = [x for x in v if np.isfinite(x)]
            if v:
                sims[d] = float(np.mean(v))
        if 0 not in sims:
            out.append({"best_shift": 0, "margin": None, "similarity": None})
            continue
        best = max(sims, key=lambda d: (sims[d], -abs(d)))
        rest = [v for d, v in sims.items() if d != 0]
        out.append({"best_shift": int(best), "similarity": round(sims[0], 3),
                    "margin": round(sims[0] - max(rest), 3) if rest else None})
    return out


def _chorus_end(start: int, need: int, nxt: int, lattice: set) -> tuple[int, str]:
    """Chorus end: 8 or 16 bars (12 / 4 / 20 / 24 at a cost) covering its sung bars
    ``need``, never past the next section ``nxt``."""
    best = None
    for L, base in CHORUS_LEN_COST.items():
        if start + L > nxt:
            continue
        c = base + 0.6 * max(0, need - L) + 0.08 * max(0, L - need) - (0.2 if start + L in lattice else 0.0)
        if best is None or c < best[0]:
            best = (c, L)
    if best is None:
        return nxt, "next_section"
    return start + best[1], f"{best[1]}_bars"


CHORUS_SPILL_BEATS = 2.0  # a held last chorus note may run this far into the next section's bar
SPLIT_REST_BARS = None    # DJAI-077b: no length split (16 + rest) - a chorus ends where the next section starts


def chorus_end(start: int, need: int, nxt: int, strength, lattice: set) -> tuple[int, str]:
    """Chorus end for mixing (DJAI-077b): the downbeat where the next section starts.

    * next lyric section right after the words (``nxt <= start + need + 1``): its
      start, whatever the length (4/8/9/12/16 ... bars, no forced rounding);
    * an instrumental follows: the first 4-bar phrase end (from the chorus start)
      covering the words whose band boundary strength is >= half the strongest of
      those candidates - the band change after the last line's phrase;
    * no band evidence (flat strength): ``_chorus_end`` (8/16 preference)."""
    e = start + need
    if nxt <= e + 1:
        return nxt, "next_section"
    cands = [c for c in range(start + 4, min(nxt, start + 32) + 1, 4) if c >= e]
    if not cands:
        return nxt, "next_section"
    vals = [float(strength[c]) if 0 <= c < len(strength) else 0.0 for c in cands]
    mx = max(vals)
    if mx <= 1e-6:
        return _chorus_end(start, need, nxt, lattice)
    c = next(c for c, v in zip(cands, vals) if v >= 0.5 * mx)
    return c, "band_change"


def phrase_snap(sections: list[dict], lines: list[dict], bars: np.ndarray, bpb: int, feat: dict,
                *, lattice_unit: int = 4) -> tuple[list[dict], dict, list[str]]:
    """Move lyric section starts onto the song's phrase lattice (see
    ``phrases.phrase_lattice``; evidence = band novelty + level steps of the
    stems + confident lyric starts), merging a one-line chorus lead-in into its
    chorus when that puts the chorus on the lattice, placing all chorus
    occurrences consistently (bar self-similarity), and re-deriving section
    ends (choruses 8/16 bars when the lyrics allow). Returns (sections, qa,
    warnings); every section gets a ``qa`` dict."""
    from .phrases import phrase_lattice
    from .sections import bar_similarity, boundary_strength

    warnings: list[str] = []
    nb = len(bars) - 1
    if int(feat.get("nbars", -1)) != nb:
        return sections, {"applied": False, "reason": "features on another grid"}, \
            ["phrase snap skipped: features do not match the grid"]
    tl = [ln for ln in lines if ln.get("onset") is not None]
    bs = boundary_strength(feat)
    strength = np.asarray(bs["total"], float).copy()
    band = np.asarray(bs["total"], float)          # band only (no lyric anchors): chorus ends
    lyr = [s for s in sections if s.get("first_word_s") is not None and s.get("lines")]
    for s in lyr:                                      # confident lyric starts are weak anchors
        if s.get("snap_rule") in ("beat1", "pickup") and s["label"] in ("verse", "chorus"):
            strength[s["start_bar"]] += 0.4
    peaks = peak_strength(strength)
    lat = phrase_lattice(peaks, unit=lattice_unit)
    L = set(lat["bars"])
    try:
        S = bar_similarity(feat)
    except Exception:                                   # degenerate features: no consistency term
        S = None

    clar = lattice_clarity(peaks, lat["bars"], lattice_unit)

    def local_peak(c):
        nb_ = [strength[b] for b in (c - 2, c - 1, c + 1, c + 2) if 0 <= b < len(strength)]
        return max(0.0, float(strength[c]) - max(nb_)) if nb_ else 0.0

    def strong(c):
        return 0 <= c < len(peaks) and float(peaks[c]) >= STRONG_PEAK

    def score(c, cost):
        lat_term = LATTICE_WEIGHT * min(1.0, max(0.0, float(clar[c])) / CLARITY_FULL)
        return lat_term + STRENGTH_WEIGHT * min(float(strength[c]), 1.5) + 0.8 * min(local_peak(c), 0.6) - cost

    cand_info: dict[int, dict] = {}
    for si, s in enumerate(lyr):
        cand = start_candidates(s["first_word_s"], bars, bpb, max_pickup=MAX_PICKUP_BEATS, strong=strong)
        prev_ch = lyr[si - 1] if si > 0 and lyr[si - 1]["label"] == "chorus" else None
        if prev_ch is not None and s["label"] != "chorus":
            # a long lead (<= CHORUS_TAIL_PICKUP beats) into the bar that completes the preceding
            # chorus to 8/16 bars is that chorus' tail, not the start of this section
            k_fw, x_fw = bar_position(s["first_word_s"], bars, bpb)
            if (k_fw + 1 < nb and bpb - x_fw <= CHORUS_TAIL_PICKUP and k_fw + 1 not in cand
                    and (k_fw + 1 - prev_ch["start_bar"]) in (8, 16) and (k_fw - prev_ch["start_bar"]) not in (8, 16)):
                cand[k_fw + 1] = (_pickup_cost(bpb - x_fw), "chorus_tail_pickup")
        if s["label"] == "chorus" and s.get("last_word_end_s") is not None:
            # a long lead (<= CHORUS_TAIL_PICKUP beats) is still a pickup when starting a bar
            # earlier would cut the chorus' last sung line out of its 8/16 bars
            k_fw, x_fw = bar_position(s["first_word_s"], bars, bpb)
            half = 0.5 * _beat(bars, max(0, min(k_fw, nb - 1)), bpb)
            end_bar = bar_position(s["last_word_end_s"] - half, bars, bpb)[0]
            if (k_fw + 1 < nb and k_fw + 1 not in cand and bpb - x_fw <= CHORUS_TAIL_PICKUP
                    and any(k_fw + L <= end_bar < k_fw + 1 + L for L in (8, 16))):
                cand[k_fw + 1] = (_pickup_cost(bpb - x_fw), "pickup_keeps_last_line")
        if s["label"] == "chorus":                     # lead-in: the line(s) right before, <= 2.5 bars
            f0 = s["lines"][0]
            t0 = s["first_word_s"]
            bar_s = _beat(bars, max(0, min(bar_position(t0, bars, bpb)[0], nb - 1)), bpb) * bpb
            j = f0 - 1
            extra = LEADIN_COST
            while j >= 0 and tl[j]["onset"] >= t0 - LEADIN_MAX_BARS * bar_s and tl[j]["onset"] < t0 - 0.3 * bar_s:
                owner = next((p for p in lyr if p is not s and p["lines"][0] <= j <= p["lines"][1]), None)
                if owner is not None and (owner["label"] == "chorus" or (
                        j <= owner["lines"][0] and (owner["label"] == "verse" or
                                                    owner["lines"][1] - owner["lines"][0] >= 2))):
                    break           # never take a line from a chorus, nor empty a verse / a long block
                end_j = tl[j].get("end") or tl[j]["onset"]
                if t0 - end_j > 1.5 * bar_s or (tl[j].get("calibrated") and len(tl[j]["tokens"]) > LEADIN_MAX_TOKENS):
                    break                               # a gap / a whole ASR line (cut by guess): not a lead-in
                heard = tl[j].get("source") in ("asr", None)     # else timed from LRCLIB only
                for c, (cost, _) in start_candidates(tl[j]["onset"], bars, bpb, max_pickup=MAX_PICKUP_BEATS,
                                                     strong=strong, extra_cost=extra + (0.0 if heard else 0.15),
                                                     tag=f"lead_in:{j}").items():
                    if c not in cand or cost < cand[c][0]:
                        cand[c] = (cost, f"lead_in:{j}")
                extra += 0.1
                j -= 1
        # early phrase start: 1-2 instrumental bars before the first word (no earlier words in them)
        k0 = min(cand)
        prev_end = max((p.get("last_word_end_s") or 0.0 for p in lyr[:si]), default=0.0)
        for back, cost in EARLY_COSTS.items():
            c = k0 - back
            if c > 0 and c not in cand and bars[c] >= prev_end - 0.1 and peaks[c] >= EARLY_MIN_PEAK:
                cand[c] = (cost, f"early_{back}")
        k_fw, x_fw = bar_position(s["first_word_s"], bars, bpb)
        # the original start stays possible, never later than the first word's bar, and not a bar
        # whose beat 4 holds the first word (that is a pickup: MAX_LATE_BEATS)
        if s["start_bar"] not in cand and (s["start_bar"] < k_fw or (s["start_bar"] == k_fw and x_fw < MAX_LATE_BEATS)):
            cand[s["start_bar"]] = (0.25, "original")
        lo = lyr[si - 1]["start_bar"] if si > 0 else -1           # keep the neighbours' order
        lo2 = lyr[si - 2]["start_bar"] if si > 1 else -1          # ... unless the previous one is absorbed
        hi = lyr[si + 1]["start_bar"] if si + 1 < len(lyr) else nb

        def keeps_order(c, tag):
            if tag.startswith("lead_in:") and si > 0 and int(tag.split(":")[1]) <= lyr[si - 1]["lines"][0]:
                return lo2 < c < hi
            return lo < c < hi
        if k_fw + 1 in cand and k_fw in cand and prev_end > bars[k_fw] + _beat(bars, k_fw, bpb):
            del cand[k_fw]                  # the line before is still sung in this bar: the word is a pickup to the next
        cand = {c: v for c, v in cand.items() if keeps_order(c, v[1])} or {s["start_bar"]: (0.0, "original")}
        cand_info[si] = cand
    choice: dict[int, int] = {}
    for si, s in enumerate(lyr):
        if s["label"] != "chorus":
            cand = cand_info[si]
            choice[si] = max(cand, key=lambda c: (score(c, cand[c][0]), -abs(c - s["start_bar"])))
    ch_idx = [si for si, s in enumerate(lyr) if s["label"] == "chorus"]
    if ch_idx:
        own = [{c: score(c, cost) for c, (cost, _) in cand_info[si].items()} for si in ch_idx]
        picks = _choose_joint(own, S, 8)
        for si, c in zip(ch_idx, picks):
            choice[si] = c

    cand_by_id = {id(s): cand_info[si] for si, s in enumerate(lyr)}
    # apply: starts, lead-in merges
    moved = []
    drop = set()
    for si, s in enumerate(lyr):
        c = choice[si]
        cost, tag = cand_info[si][c]
        s["moved_from"] = int(s["start_bar"]) if c != s["start_bar"] else None
        s["start_rule"] = tag
        if tag.startswith("lead_in:"):
            j = int(tag.split(":")[1])
            prev = next((p for p in reversed(lyr[:si]) if p.get("lines")), None)
            if prev is not None and prev["lines"][1] >= j:
                if prev["lines"][0] >= j:            # the previous section was only the lead-in
                    drop.add(id(prev))
                    warnings.append(f"{prev['label']} line(s) {prev['lines']} merged into chorus as lead-in")
                else:
                    prev["lines"] = [prev["lines"][0], j - 1]
                    prev["last_word_end_s"] = float(max(tl[i]["end"] or tl[i]["onset"]
                                                        for i in range(prev["lines"][0], j)))
            s["lines"] = [j, s["lines"][1]]
            s["first_word_s"] = float(tl[j]["onset"])
            s["lead_in_text"] = tl[j]["text"]
        if s["moved_from"] is not None:
            moved.append(f"{s['label']} {s['moved_from']}->{c} ({tag})")
        s["start_bar"] = int(c)
    lyr = [s for s in lyr if id(s) not in drop]
    lyr.sort(key=lambda s: (s["start_bar"], s["lines"][0]))
    kept = []
    for s in lyr:                                    # monotonic starts
        if kept and s["start_bar"] <= kept[-1]["start_bar"]:
            warnings.append(f"{s['label']} snapped onto bar {s['start_bar']} of {kept[-1]['label']} "
                            f"({s.get('start_rule')}, from {s.get('moved_from')}): merged")
            kept[-1]["lines"][1] = max(kept[-1]["lines"][1], s["lines"][1])
            kept[-1]["last_word_end_s"] = max(kept[-1].get("last_word_end_s") or 0, s.get("last_word_end_s") or 0)
            continue
        kept.append(s)
    lyr = kept

    # ends + gaps
    out = []
    for i, s in enumerate(lyr):
        nxt = lyr[i + 1]["start_bar"] if i + 1 < len(lyr) else nb
        lw = s.get("last_word_end_s")
        half = 0.5 * _beat(bars, min(s["start_bar"], nb - 1), bpb)
        need = max(1, _bar_of_end((lw if lw is not None else bars[s["start_bar"]]) - half, bars) - s["start_bar"])
        gap_next = i + 1 < len(lyr) and lyr[i + 1].get("gap_before")
        if s["label"] == "chorus":
            spill = CHORUS_SPILL_BEATS * _beat(bars, min(s["start_bar"], nb - 1), bpb)
            need_c = max(1, _bar_of_end((lw if lw is not None else bars[s["start_bar"]]) - spill, bars)
                         - s["start_bar"])
            end, why = chorus_end(s["start_bar"], need_c, nxt, band, L)
        elif gap_next or i + 1 == len(lyr):
            ends = [b for b in sorted(L) if s["start_bar"] + need <= b <= nxt and b > s["start_bar"]]
            end, why = (ends[0], "lattice") if ends else (min(nxt, s["start_bar"] + need), "words")
        else:
            end, why = nxt, "next_section"
        s["end_bar"] = int(max(end, s["start_bar"] + 1))
        s["end_rule"] = why
        out.append(s)
        s["candidates"] = {int(c): [round(score(c, cost), 2), tag] for c, (cost, tag) in
                           sorted(cand_by_id.get(id(s), {}).items())}
        if (SPLIT_REST_BARS is not None and s["label"] == "chorus"
                and s["end_bar"] - s["start_bar"] - 16 >= SPLIT_REST_BARS):
            rest = {k: v for k, v in s.items() if k not in ("qa",)}       # a repeated (double) chorus
            rest.update(start_bar=s["start_bar"] + 16, first_word_s=None, start_rule="split_after_16",
                        moved_from=None, lead_in_text=None, split_of=int(s["start_bar"]))
            s["end_bar"], s["end_rule"] = s["start_bar"] + 16, "split_16"
            out.append(rest)
            warnings.append(f"chorus {s['start_bar']}-{rest['end_bar']} split into 16 + "
                            f"{rest['end_bar'] - rest['start_bar']} bars")
        if out[-1]["end_bar"] < nxt:
            out.append({"label": "inst" if i + 1 < len(lyr) else "outro", "start_bar": out[-1]["end_bar"],
                        "end_bar": int(nxt), "first_word_s": None, "pickup": False, "confidence": 0.8,
                        "first_word_beat": None, "snap_rule": "gap"})
    if out and out[0]["start_bar"] > 0:
        if out[0]["label"] == "intro":
            out[0]["start_bar"] = 0
        else:
            out.insert(0, {"label": "intro", "start_bar": 0, "end_bar": out[0]["start_bar"], "first_word_s": None,
                           "pickup": False, "confidence": 0.9, "first_word_beat": None, "snap_rule": "start"})

    # per-section QA + confidence
    ch_secs = [s for s in out if s["label"] == "chorus" and s["end_bar"] - s["start_bar"] >= 8
               and s.get("split_of") is None]          # full choruses (no snippets, no split tails)
    full = ch_secs
    Lrc = int(min(16, min((x["end_bar"] - x["start_bar"] for x in full), default=8)))
    rc = repeat_consistency([x["start_bar"] for x in ch_secs], S, max(8, Lrc)) \
        if (S is not None and len(ch_secs) > 1) else []
    rc_of = {id(s): r for s, r in zip(ch_secs, rc)}
    flags = []
    for s in out:
        cl = float(clar[min(s["start_bar"], len(clar) - 1)])
        q = {"phrase_aligned": bool(cl > 0.0), "phrase_clarity": round(cl, 3), "on_lattice": s["start_bar"] in L,
             "boundary_strength": round(float(strength[s["start_bar"]]), 3)}
        f = 1.0 if cl >= CLARITY_FULL else (0.85 if cl > 0 else (0.75 if cl > -0.1 else 0.6))
        if s.get("first_word_s") is not None:
            rel, d = _word_relation(s["first_word_s"], s["start_bar"], bars, bpb)
            q.update(first_word=rel, first_word_beats=round(d, 2),
                     lyric_aligned=rel in ("beat1", "pickup", "late_entry", "long_pickup"))
            if s.get("start_rule", "").startswith("lead_in"):
                q["lead_in"] = s.get("lead_in_text")
            f *= {"beat1": 1.0, "pickup": 1.0, "late_entry": 0.9, "long_pickup": 0.85}.get(rel, 0.5)
            s["pickup"] = d < 0
            s["first_word_beat"] = round(d, 2)
        if s["label"] == "chorus":
            Lb = s["end_bar"] - s["start_bar"]
            q["length_bars"] = Lb
            q["length_ok"] = Lb in (8, 16) or (Lb in (4, 12) and s.get("end_rule", "").endswith("_bars"))
            if Lb not in (8, 16):
                f *= 0.85 if q["length_ok"] else 0.7
                flags.append(f"chorus {s['start_bar']}-{s['end_bar']} is {Lb} bars")
            r = rc_of.get(id(s))
            if r is not None:
                q["repeat"] = r
                q["repeat_consistent"] = r["best_shift"] == 0 or (r["margin"] is not None and r["margin"] > -0.02)
                if not q["repeat_consistent"]:
                    f *= 0.75
                    flags.append(f"chorus {s['start_bar']}: other occurrences match best {r['best_shift']:+d} bars")
        if cl <= 0.0 and s.get("first_word_s") is not None and s["label"] in ("verse", "chorus"):
            flags.append(f"{s['label']} {s['start_bar']} not on the local phrase phase (clarity {cl:+.2f})")
        s["qa"] = q
        if s.get("first_word_s") is not None:
            s["confidence"] = round(float(s.get("lyric_conf", s.get("confidence", 0.5))) * f, 2)
    counters: Counter = Counter()
    for s in out:
        s["index"] = counters[s["label"]]
        counters[s["label"]] += 1
        s["start_s"] = float(bars[min(s["start_bar"], nb)])
    qa = {"applied": True, "lattice": {"unit": lattice_unit, "bars": lat["bars"], "shifts": lat["shifts"]},
          "moved": moved, "flags": flags,
          "evidence": "band chroma+MFCC novelty, drum/bass/other/mix level steps, confident lyric starts"}
    return out, qa, warnings


# ---------------------------------------------------------------- fallbacks
def pseudo_lines_pause(words: list[dict], pause: float = 0.5, max_words: int = 9) -> list[dict]:
    """Pre-DJAI-078 ASR-only "lines": Whisper words split at pauses (kept for comparison)."""
    ws = [w for w in drop_hallucinations(words) if w.get("p", 1) >= 0.3 and tokenize(w["word"])]
    lines, cur = [], []
    for w in ws:
        if cur and (w["start"] - cur[-1]["end"] > pause or len(cur) >= max_words):
            lines.append(cur)
            cur = []
        cur.append(w)
    if cur:
        lines.append(cur)
    out = []
    for ln in lines:
        text = " ".join(w["word"] for w in ln)
        toks = tokenize(text)
        out.append({"text": text, "tokens": toks, "class_tokens": toks, "t_ref": None,
                    "onset": float(ln[0]["start"]), "end": float(ln[-1]["end"]), "source": "asr",
                    "match_ratio": 1.0, "n_matched": len(toks)})
    return out


# ---------------------------------------------------------------- ASR-only lines (DJAI-078)
# Non-lexical vocables: a run of >= VOCABLE_RUN_MIN of them is ONE token ("~do", "~oh+whoa"), so a
# 50x "do-do" intro is one line (not a chorus), while a "whoa-oh" line sung in every chorus still
# repeats (and aligns, at half weight) between the lexical chorus lines.
VOCABLES = frozenset("do doo du dum da dah di dee la lah na nah oh ooh ohh oooh o ah ahh aah uh uhh mm mmm hm "
                     "hmm eh ey ay ayy yeah yeh hey whoa woah wo woo ooo ha hah ba bap ra ri ro".split())
VOCABLE_RUN_MIN = 3
VOCABLE_GAP_S = 1.0       # vocables this close belong to one run
LINE_PAUSE_S = 0.5        # a pause this long starts a line (cue)
LINE_STRONG_PAUSE_S = 1.0  # ... this long always does
LINE_MAX_TOKENS = 16
REPEAT_MIN_SCORE = 6.0    # local-alignment score (+1 per matched token, -0.9 mismatch, -1 gap) of a repeat
REPEAT_MIN_LAG_S = 4.0    # repeated segments start at least this far apart
REPEAT_MAX_ALIGN = 80
SPREAD_ASR = True
FAMILY_CHORUS = True
REPEAT_VOTE = 0.5         # share of aligned occurrences with a line-start cue that makes a line start
REPEAT_LINK = 0.5         # share of the longer line's tokens aligned into the other line that makes them one class
# line-start DP (``line_starts_dp``), fitted on 40 songs (01-30 LRCLIB lines, 31-40 annotated lines aligned
# to Whisper): line-start F1 0.63 (precision 0.62, recall 0.65) vs 0.58 for pause | capital cues
SEG_PAUSE_W = 1.0         # reward per second of pause before a start (<= 1.5 s)
SEG_CAP_W = 1.2           # capitalised word (not "I")
SEG_STOP_W = 0.8          # previous word ends a sentence (. ! ?)
SEG_COMMA_W = 0.8         # previous word ends with a comma
SEG_LINE_COST = 1.0       # cost of every line
SEG_SHORT_W = 0.5         # x tokens under SEG_MIN_TOKENS
SEG_MIN_TOKENS = 3
SEG_LONG_W = 0.3          # x tokens over SEG_OPT_TOKENS
SEG_OPT_TOKENS = 10


def asr_tokens(words: list[dict], env: tuple | None = None) -> tuple[list[dict], dict]:
    """Folded tokens of the cleaned Whisper words (``lyrics.clean_asr_words``) with
    line-start cues (capitalised word - not "I" -, sentence end before, pause) and
    vocable runs collapsed to one token."""
    from .lyrics import clean_asr_words

    ws, info = clean_asr_words(words, env)
    toks = []
    for wi, w in enumerate(ws):
        if w.get("p", 1.0) < 0.15:
            continue
        raw = w["word"].strip()
        bare = raw.lstrip("¡¿\"'([«-")
        cap = bare[:1].isupper() and not re.match(r"^I(\W|$)", bare)
        stop = bool(re.search(r"[.!?…][\"'»)\]]*$", raw))
        parts = tokenize(raw)
        for k, t in enumerate(parts):
            toks.append({"tok": t, "start": float(w["start"]), "end": float(w["end"]), "p": float(w.get("p", 1.0)),
                         "wid": wi, "cap": cap and k == 0, "stop": stop and k == len(parts) - 1,
                         "voc": t in VOCABLES, "word": raw if k == 0 else ""})
    out, i = [], 0
    while i < len(toks):
        j = i
        if toks[i]["voc"]:
            while (j + 1 < len(toks) and toks[j + 1]["voc"]
                   and toks[j + 1]["start"] - toks[j]["end"] <= VOCABLE_GAP_S):
                j += 1
        if j - i + 1 >= VOCABLE_RUN_MIN:
            run = toks[i:j + 1]
            key = "~" + "+".join(sorted({t["tok"] for t in run}))
            if out and out[-1]["tok"] == key and run[0]["start"] - out[-1]["end"] <= 2 * VOCABLE_GAP_S:
                out[-1].update(end=run[-1]["end"], n_collapsed=out[-1]["n_collapsed"] + len(run))
            else:
                out.append({**run[0], "tok": key, "end": run[-1]["end"], "voc": True, "n_collapsed": len(run),
                            "word": " ".join(t["tok"] for t in run[:6])})
            i = j + 1
            continue
        out.append({**toks[i], "voc": False, "n_collapsed": 1})
        i += 1
    info["tokens"] = len(out)
    info["vocable_runs"] = sum(1 for t in out if t["voc"])
    return out, info


def line_starts_dp(toks: list[dict], max_tokens: int = 16) -> set[int]:
    """Line segmentation of ASR tokens: maximise sum of start rewards (pause,
    capital, sentence end / comma before; vocable tokens are always their own line)
    minus per-line costs (constant, short and long lines); starts only at word starts."""
    n = len(toks)
    if n == 0:
        return set()
    rew = np.zeros(n)
    for k in range(1, n):
        t, pv = toks[k], toks[k - 1]
        if t["wid"] == pv["wid"] and not (t["voc"] or pv["voc"]):
            rew[k] = -9.0
            continue
        g = min(max(t["start"] - pv["end"], 0.0), 1.5)
        rew[k] = (SEG_PAUSE_W * g + SEG_CAP_W * t["cap"] + SEG_STOP_W * pv["stop"]
                  + SEG_COMMA_W * pv.get("word", "").endswith(",") + 5.0 * (t["voc"] or pv["voc"]))
    best = np.full(n + 1, -1e18)
    best[0] = 0.0
    back = np.zeros(n + 1, int)
    for e in range(1, n + 1):
        for L in range(1, min(max_tokens, e) + 1):
            st = e - L
            c = (best[st] + (rew[st] if st > 0 else 0.0) - SEG_LINE_COST - SEG_SHORT_W * max(0, SEG_MIN_TOKENS - L)
                 - SEG_LONG_W * max(0, L - SEG_OPT_TOKENS))
            if c > best[e]:
                best[e], back[e] = c, st
    starts, e = set(), n
    while e > 0:
        e = int(back[e])
        starts.add(e)
    return starts


def _sw_best(W: np.ndarray, blocked: np.ndarray, gap: float = 1.0):
    """Smith-Waterman (local) score matrix of the token self-similarity ``W``
    (match / mismatch scores), cells in ``blocked`` forced to 0. Returns (H, P)."""
    n = W.shape[0]
    H = np.zeros((n + 1, n + 1))
    P = np.full((n + 1, n + 1), 3, np.int8)   # 0 diag, 1 up, 2 left, 3 start
    ar = np.arange(n + 1) * gap
    for i in range(1, n + 1):
        diag = H[i - 1, :-1] + W[i - 1]
        up = H[i - 1, 1:] - gap
        A = np.zeros(n + 1)
        A[1:] = np.maximum(np.maximum(diag, up), 0.0)
        pa = np.full(n + 1, 3, np.int8)
        pa[1:] = np.where(A[1:] <= 0.0, 3, np.where(diag >= up, 0, 1))
        A[1:][blocked[i - 1]] = 0.0
        pa[1:][blocked[i - 1]] = 3
        Hrow = np.maximum.accumulate(A + ar) - ar
        Hrow[1:][blocked[i - 1]] = 0.0
        H[i] = Hrow
        P[i] = np.where(Hrow > A + 1e-12, 2, pa)
    return H, P


def repeat_alignments(toks: list[dict], sim: TokenSim | None = None) -> list[dict]:
    """Repeated token segments of the song (lyrics sung again later): iterated
    local alignments of the token sequence with itself (later segment >=
    ``REPEAT_MIN_LAG_S`` after the earlier one, segments not overlapping), each
    >= ``REPEAT_MIN_SCORE``; the rectangle of an alignment is blocked before the
    next one. Mismatched tokens on the aligned diagonal are kept as pairs (a
    misheard line between matching ones is still the same line).
    Returns [{"a": [i0, i1], "b": [j0, j1], "pairs": [(i, j, matched)], "score"}]."""
    n = len(toks)
    if n < 4:
        return []
    sim = sim or TokenSim()
    T = [t["tok"] for t in toks]
    vocab = {t: k for k, t in enumerate(dict.fromkeys(T))}
    keys = list(vocab)
    V = np.array([[sim(a, b) for b in keys] for a in keys])
    idx = np.array([vocab[t] for t in T])
    S = V[idx][:, idx]
    voc = np.array([t["voc"] for t in toks])
    st = np.array([t["start"] for t in toks])
    W = np.where(S >= MATCH_SIM, np.where(voc[:, None] & voc[None, :], 0.5, 1.0), -0.9)
    blocked = (st[None, :] - st[:, None]) < REPEAT_MIN_LAG_S
    out = []
    for _ in range(REPEAT_MAX_ALIGN):
        H, P = _sw_best(W, blocked)
        k = int(np.argmax(H))
        i, j = divmod(k, n + 1)
        score = float(H[i, j])
        if score < REPEAT_MIN_SCORE:
            break
        pairs = []
        while i > 0 and j > 0 and P[i, j] != 3:
            p = P[i, j]
            if p == 0:
                pairs.append((i - 1, j - 1, bool(S[i - 1, j - 1] >= MATCH_SIM)))
                i, j = i - 1, j - 1
            elif p == 1:
                i -= 1
            else:
                j -= 1
        pairs.reverse()
        if not pairs:
            break
        for i, j, _ in pairs:
            blocked[i, j] = True
        for piece in _split_alignment(pairs):
            piece = _extend(piece, S, n)
            a0, a1 = piece[0][0], piece[-1][0]
            b0, b1 = piece[0][1], piece[-1][1]
            blocked[a0:a1 + 1, b0:b1 + 1] = True
            sc = _piece_score(piece, voc)
            if sc >= REPEAT_MIN_SCORE:
                out.append({"a": [a0, a1], "b": [b0, b1], "pairs": piece, "score": round(sc, 2)})
    out.sort(key=lambda a: (a["a"][0], a["b"][0]))
    return out


REPEAT_BREAK = 4          # this many unmatched steps in a row end a repeated segment


def _piece_score(piece, voc) -> float:
    s = 0.0
    for k, (i, j, m) in enumerate(piece):
        s += (0.5 if voc[i] and voc[j] else 1.0) if m else -0.9
        if k:
            s -= 1.0 * (max(i - piece[k - 1][0], j - piece[k - 1][1]) - 1)
    return s


def _extend(piece: list, S: np.ndarray, n: int, max_steps: int = 4) -> list:
    """Grow an aligned piece over matching neighbour tokens (one skipped token
    allowed per step): a local alignment starts only where its score turns
    positive, so a matching first word after a mismatch ("you light / you're like
    the sun") is otherwise left out."""
    i, j = piece[0][0], piece[0][1]
    head = []
    for _ in range(max_steps):
        nxt = next(((a, b) for a, b in ((i - 1, j - 1), (i - 2, j - 1), (i - 1, j - 2))
                    if a >= 0 and S[a, b] >= MATCH_SIM), None)
        if nxt is None:
            break
        i, j = nxt
        head.insert(0, (i, j, True))
    b_start = head[0][1] if head else piece[0][1]
    i, j = piece[-1][0], piece[-1][1]
    tail = []
    for _ in range(max_steps):
        nxt = next(((a, b) for a, b in ((i + 1, j + 1), (i + 2, j + 1), (i + 1, j + 2))
                    if b < n and a < b_start and S[a, b] >= MATCH_SIM), None)
        if nxt is None:
            break
        i, j = nxt
        tail.append((i, j, True))
    out = head + piece + tail
    return out if out[-1][0] < out[0][1] else piece


def _trim_ends(r: list) -> list:
    """Drop end parts of an aligned run that hold < 3 matches after >= 2 unmatched
    steps (stray "you" / "all" matches stretching a chorus into the next line)."""
    def segs(r):
        out, cur, un = [], [], 0
        for p in r:
            step = 1 if not cur else max(p[0] - cur[-1][0], p[1] - cur[-1][1])
            un = un + step - 1 if cur else 0
            if p[2]:
                if cur and un >= 2:
                    out.append(cur)
                    cur = []
                un = 0
            else:
                un += 1
            cur.append(p)
        if cur:
            out.append(cur)
        return out
    sg = segs(r)
    while sg and sum(p[2] for p in sg[0]) < 3:
        sg = sg[1:]
    while sg and sum(p[2] for p in sg[-1]) < 3:
        sg = sg[:-1]
    r = [p for g in sg for p in g]
    while r and not r[0][2]:
        r = r[1:]
    while r and not r[-1][2]:
        r = r[:-1]
    return r


def _split_alignment(pairs):
    """Cut a local-alignment path into repeat pieces: at >= ``REPEAT_BREAK``
    unmatched steps (mismatches / gaps: a verse bridged between two choruses), and
    where the earlier side would run into the later one (a shifted self-alignment of
    chorus 1-2 onto chorus 2-3 is two repeats). Leading / trailing mismatches dropped."""
    runs, cur, miss = [], [], 0
    for k, p in enumerate(pairs):
        step = 1 if not cur else max(p[0] - cur[-1][0], p[1] - cur[-1][1])
        miss = (miss + step - 1) if cur else 0
        if not p[2]:
            miss += 1
        else:
            if cur and miss >= REPEAT_BREAK:
                runs.append(cur)
                cur = []
            miss = 0
        cur.append(p)
    if cur:
        runs.append(cur)
    out = []
    for r in runs:
        r = _trim_ends(r)
        while r:                                # non-overlapping pieces (earlier side ends before later starts)
            j0 = r[0][1]
            k = next((k for k, p in enumerate(r) if p[0] >= j0), len(r))
            out.append(r[:k])
            r = r[k:]
            while r and not r[0][2]:
                r = r[1:]
    return [p for p in out if p]


ONSET_LEAD_S = 0.25       # a line's first word really starts this long before Whisper's word END ...
ONSET_LONG_S = 0.35       # ... when Whisper made the word longer than this (it stretches it back into the pause)
ONSET_SHORT_ADD_S = 0.1   # shorter first words: Whisper start + this
ONSET_WINDOW_S = 0.35     # a vocal-stem onset this close to that estimate is the onset


def calibrated_onset(start: float, end: float, refine=None) -> tuple[float, str]:
    """First-word onset of a line from Whisper word times (DJAI-078). Measured on the
    495 annotated line starts of 31-40 (JamendoLyrics): Whisper starts a line's first
    word early (median -0.27 s; -0.6 s when it reports the word > 0.6 s long) while
    its END is close (median end - 0.2 s = truth). Estimate = end - ``ONSET_LEAD_S``
    for words > ``ONSET_LONG_S``, else start + ``ONSET_SHORT_ADD_S``; a vocal-stem
    onset (``onset_refiner``) within ``ONSET_WINDOW_S`` of it replaces it. On those 495
    lines: |error| median 0.28 -> 0.07 s, within 0.3 s 52 % -> 92 % (fitted on the same
    songs: no held-out set)."""
    est = end - ONSET_LEAD_S if end - start > ONSET_LONG_S else start + ONSET_SHORT_ADD_S
    est = float(min(max(est, start), end))
    r = refine(start, after=1.3) if refine is not None else None
    if r is not None and abs(r - est) <= ONSET_WINDOW_S:
        return float(r), "calibrated+vocal_onset"
    return est, "calibrated"


def pseudo_lines(words: list[dict], pause: float = LINE_PAUSE_S, max_words: int = LINE_MAX_TOKENS,
                 env: tuple | None = None, info: dict | None = None) -> list[dict]:
    """ASR-only "lines" (no reference lyrics; DJAI-078).

    1. Tokens: ``asr_tokens`` (artefacts, loops, isolated low-p / unsupported words
       dropped; vocable runs = one token).
    2. Repeats: ``repeat_alignments``; aligned tokens form position groups
       (union-find over the aligned pairs, mismatches included).
    3. Line starts: ``line_starts_dp`` (pause / capital / punctuation rewards, line
       length costs); inside a position group the start is decided by vote (>=
       ``REPEAT_VOTE`` of the aligned occurrences) so every occurrence of a repeated
       passage is cut the same way; a pause >= ``LINE_STRONG_PAUSE_S`` always cuts;
       lines > ``max_words`` tokens are cut at their longest pause. ``pause`` is unused
       (kept for callers of the pre-DJAI-078 signature).
    4. Onsets: ``calibrated_onset`` (Whisper word end / vocal-stem onset); ``asr_onset``
       keeps Whisper's start.
    5. Classes (``cls``): lines whose tokens are aligned into each other
       (>= ``REPEAT_LINK`` of the longer line) or whose text matches (``line_classes``).
    6. Chorus mask (``rep_chorus``): lines inside the occurrences of the most repeated
       block (``repeat_family``), minus leading pre-chorus lines (``_trim_prechorus``).

    Limits: Whisper word times are estimates; the line DP is a heuristic (line-start F1
    0.63 on 40 songs); a passage misheard everywhere it is sung does not align; a hook
    looped many times inside one section is not a chorus here; ad-libs Whisper drops
    (vocables) cannot be found."""
    toks, tinfo = asr_tokens(words, env)
    if info is not None:
        info.update(tinfo)
    n = len(toks)
    if n == 0:
        return []
    al = repeat_alignments(toks)
    parent = list(range(n))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for a in al:
        for i, j, _ in a["pairs"]:
            ri, rj = find(i), find(j)
            if ri != rj:
                parent[max(ri, rj)] = min(ri, rj)
    gid = [find(k) for k in range(n)]
    gap = [9.9] + [toks[k]["start"] - toks[k - 1]["end"] for k in range(1, n)]
    cue = [False] * n
    for k in line_starts_dp(toks):
        cue[k] = True
    members: dict[int, list[int]] = {}
    for k, g in enumerate(gid):
        members.setdefault(g, []).append(k)
    start = list(cue)
    for g, mem in members.items():
        if len(mem) >= 2:
            v = float(np.mean([cue[m] for m in mem])) >= REPEAT_VOTE
            for m in mem:
                start[m] = v or m == 0 or gap[m] >= LINE_STRONG_PAUSE_S or toks[m]["voc"] or toks[m - 1]["voc"]
    spans, s0 = [], 0
    for k in range(1, n):
        if start[k]:
            spans.append((s0, k))
            s0 = k
    spans.append((s0, n))

    def cut(a, b):
        if b - a <= max_words:
            return [(a, b)]
        k = max(range(a + 1, b), key=lambda x: (gap[x], -abs(x - (a + b) / 2)))
        return cut(a, k) + cut(k, b)

    spans = [s for a, b in spans for s in cut(a, b)]
    refine = onset_refiner(*env) if env is not None else None
    lines = []
    for a, b in spans:
        tk = toks[a:b]
        t0, src = calibrated_onset(tk[0]["start"], tk[0]["end"], refine)
        text = " ".join(t["word"] for t in tk if t["word"]) or " ".join(t["tok"] for t in tk)
        toks_l = [t["tok"] for t in tk]
        lines.append({"text": text, "tokens": toks_l, "class_tokens": toks_l, "t_ref": None,
                      "onset": t0, "asr_onset": float(tk[0]["start"]), "onset_rule": src, "calibrated": True,
                      "end": float(max(t["end"] for t in tk)), "source": "asr",
                      "match_ratio": 1.0, "n_matched": len(toks_l), "tok_span": [a, b],
                      "vocable": all(t["voc"] for t in tk),
                      "p_mean": round(float(np.mean([t["p"] for t in tk])), 3)})
    # classes: aligned lines + text-similar lines
    line_of = np.zeros(n, int)
    for li, (a, b) in enumerate(spans):
        line_of[a:b] = li
    par = list(range(len(lines)))

    def f2(a):
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a

    link: Counter = Counter()
    for a in al:
        for i, j, _ in a["pairs"]:
            link[(int(line_of[i]), int(line_of[j]))] += 1
    for (x, y), c in link.items():
        if x != y and c >= REPEAT_LINK * max(len(lines[x]["tokens"]), len(lines[y]["tokens"])) - 1e-9:
            rx, ry = f2(x), f2(y)
            if rx != ry:
                par[max(rx, ry)] = min(rx, ry)
    tc = line_classes(lines)
    seen: dict[int, int] = {}
    for x, c in enumerate(tc):
        if c in seen:
            rx, ry = f2(x), f2(seen[c])
            if rx != ry:
                par[max(rx, ry)] = min(rx, ry)
        else:
            seen[c] = x
    roots = [f2(x) for x in range(len(lines))]
    ids = {r: k for k, r in enumerate(dict.fromkeys(roots))}
    for ln, r in zip(lines, roots):
        ln["cls"] = ids[r]
    fam = repeat_family(toks, al)
    if fam is not None:
        occ_of = []
        for ln, (a, b) in zip(lines, spans):
            hits = [oi for oi, (x, y) in enumerate(fam["occurrences"]) for k in range(a, b) if x <= k <= y]
            ln["rep_chorus"] = len(hits) >= 0.5 * (b - a)
            occ_of.append(Counter(hits).most_common(1)[0][0] if ln["rep_chorus"] else None)
        _trim_prechorus(lines, occ_of, fam)
        _extend_chorus_heads(lines)
    if info is not None:
        info.update(repeats=len(al), lines=len(lines), classes=len(ids),
                    family=None if fam is None else {k: fam[k] for k in ("score", "times", "families")})
    return lines


def _trim_prechorus(lines: list[dict], occ_of: list, fam: dict) -> None:
    """Leading lines of a chorus occurrence whose class is sung in fewer occurrences
    than the block's core classes are a pre-chorus (sung before choruses 2 and 3,
    not before chorus 1): they leave the chorus mask. Needs >= 2 occurrences (a doubled
    chorus whose alignments overlap is one occurrence, so two can be three choruses)."""
    runs: dict[int, list[int]] = {}
    for li, oi in enumerate(occ_of):
        if oi is not None:
            runs.setdefault(oi, []).append(li)
    if len(runs) < 2:
        return
    cnt = Counter()
    for idx in runs.values():
        for c in {lines[i]["cls"] for i in idx}:
            cnt[c] += 1
    top = max(cnt.values())
    trimmed = 0
    for idx in runs.values():
        k = 0
        while k < len(idx) - 1 and cnt[lines[idx[k]]["cls"]] < top:
            k += 1
        if k and any(cnt[lines[i]["cls"]] == top for i in idx[k:]):
            for i in idx[:k]:
                lines[i]["rep_chorus"] = False
                lines[i]["prechorus_hint"] = True
            trimmed += k
    fam["prechorus_lines_trimmed"] = trimmed


def _extend_chorus_heads(lines: list[dict]) -> None:
    """A local alignment starts after a misheard first chorus line. The lines right before
    two chorus occurrences that share most of their words are that first line: they join
    the mask (31: "baila baila hasta que me enamores" heard two ways)."""
    heads = [i - 1 for i, ln in enumerate(lines) if i > 0 and ln.get("rep_chorus") and not lines[i - 1].get("rep_chorus")
             and not lines[i - 1].get("prechorus_hint")]
    for x, a in enumerate(heads):
        for b in heads[x + 1:]:
            ta, tb = lines[a]["tokens"], lines[b]["tokens"]
            if min(len(ta), len(tb)) >= 3 and SequenceMatcher(None, ta, tb).ratio() >= HEAD_LINE_SIM:
                lines[a]["rep_chorus"] = lines[b]["rep_chorus"] = True


HEAD_LINE_SIM = 0.5       # token similarity of two lines that open chorus occurrences
FAMILY_MIN_TOKENS = 6     # a repeated block shorter than this (median occurrence) is a hook, not the chorus
FAMILY_ADJ_S = 2.0        # occurrences closer than this are one (a doubled chorus)


def repeat_family(toks: list[dict], al: list[dict]) -> dict | None:
    """The chorus as a human hears it: the most repeated block of lyrics. Sides of
    the repeat alignments that overlap (>= half the shorter) are one occurrence;
    alignments link occurrences into families; a family's score = occurrences
    (back-to-back ones counted once) x median occurrence length (tokens).
    Returns the best family {"occurrences": [[tok0, tok1]], "times", "score"} or None."""
    spans = []
    for a in al:
        spans += [tuple(a["a"]), tuple(a["b"])]
    if not spans:
        return None
    m = len(spans)
    par = list(range(m))

    def f(x):
        while par[x] != x:
            par[x] = par[par[x]]
            x = par[x]
        return x

    def join(x, y):
        rx, ry = f(x), f(y)
        if rx != ry:
            par[max(rx, ry)] = min(rx, ry)

    for k in range(0, m, 2):
        join(k, k + 1)                                   # alignment edge: same family
    occ_par = list(range(m))

    def fo(x):
        while occ_par[x] != x:
            occ_par[x] = occ_par[occ_par[x]]
            x = occ_par[x]
        return x

    for x in range(m):
        for y in range(x + 1, m):
            (a0, a1), (b0, b1) = spans[x], spans[y]
            ov = min(a1, b1) - max(a0, b0) + 1
            if ov > 0 and ov >= 0.5 * min(a1 - a0 + 1, b1 - b0 + 1):
                join(x, y)
                rx, ry = fo(x), fo(y)
                if rx != ry:
                    occ_par[max(rx, ry)] = min(rx, ry)
    fams: dict[int, dict[int, list]] = {}
    for x in range(m):
        fams.setdefault(f(x), {}).setdefault(fo(x), []).append(spans[x])
    best = None
    summary = []
    for occs in fams.values():
        ext = sorted([min(s[0] for s in v), max(s[1] for s in v)] for v in occs.values())
        merged = []
        for e in ext:                                    # overlapping extents: one occurrence
            if merged and e[0] <= merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], e[1])
            else:
                merged.append(list(e))
        lens = [b - a + 1 for a, b in merged]
        spread = sum(1 for k, (a, b) in enumerate(merged)
                     if k == 0 or toks[a]["start"] - toks[merged[k - 1][1]]["end"] >= FAMILY_ADJ_S)
        med = float(np.median(lens))
        score = spread * med if len(merged) >= 2 and med >= FAMILY_MIN_TOKENS else 0.0
        times = [[round(toks[a]["start"], 2), round(toks[b]["end"], 2)] for a, b in merged]
        summary.append((round(score, 1), times))
        if score > 0 and (best is None or score > best["score"]):
            best = {"occurrences": merged, "times": times, "score": round(score, 1)}
    if best is not None:
        best["families"] = sorted(summary, reverse=True)[:4]
    return best


SPLICE_MIN_WORDS = 6      # this many sung words in a >= 2-bar gap of the reference lines are lines of their own
SPLICE_WEAK_MATCH = 0.4   # a line of untimed lyrics matched this weakly is not evidence it was sung


def splice_unreferenced(lines: list[dict], words: list[dict], env: tuple | None, bar_s: float) -> list[dict]:
    """Reference lyrics describe another edit as often as this file ("any track"): what
    Whisper hears outside the reference lines still counts. Stretches of >= ``SPLICE_MIN_WORDS``
    words in a >= 2-bar gap between lines become ASR lines (``pseudo_lines``; 37's last chorus,
    which LRCLIB does not hold); fewer words sung straight on from a line extend its end (a
    repeated tail "that you decide"). Lines of untimed lyrics matched under
    ``SPLICE_WEAK_MATCH`` lose their timing first (a stray "fire" is no line)."""
    for ln in lines:
        if ln["source"] == "asr" and ln.get("t_ref") is None and ln["match_ratio"] < SPLICE_WEAK_MATCH:
            ln.update(onset=None, end=None, source=None)
    ws = [w for w in drop_hallucinations(words) if w.get("p", 1) >= 0.3 and tokenize(w["word"])]
    timed = sorted((ln for ln in lines if ln["onset"] is not None), key=lambda ln: ln["onset"])
    new = []
    for k, ln in enumerate(timed):
        hi = timed[k + 1]["onset"] if k + 1 < len(timed) else float("inf")
        gap = [w for w in ws if ln["end"] < w["start"] < hi - 0.1]
        # sung straight on: this line's tail (vocables may open the next section: "whoa oh ..." not in the lyrics)
        while gap and gap[0]["start"] - ln["end"] <= 0.5 * bar_s and not set(tokenize(gap[0]["word"])) <= VOCABLES:
            ln["end"] = float(gap.pop(0)["end"])
        if len(gap) >= SPLICE_MIN_WORDS and gap[-1]["end"] - gap[0]["start"] >= 2 * bar_s:
            heard = pseudo_lines(gap, env=env)
            if sum(len(x["tokens"]) for x in heard) >= SPLICE_MIN_WORDS:
                new += [{k2: v for k2, v in x.items() if k2 not in ("cls", "rep_chorus", "prechorus_hint")}
                        for x in heard]
    if not new:
        return lines
    return _merge_timed(lines, new)


def _merge_timed(lines: list[dict], new: list[dict]) -> list[dict]:
    """Insert ``new`` by time; untimed reference lines stay right after their predecessor."""
    out = list(lines)
    for ln in sorted(new, key=lambda x: x["onset"]):
        k = max((i for i, x in enumerate(out) if x["onset"] is not None and x["onset"] <= ln["onset"]), default=-1)
        out.insert(k + 1, ln)
    return out


def sections_from_analysis(record: dict) -> tuple[list[dict], list[str]]:
    bars = np.asarray(record["grid"]["bars"])
    nb = len(bars) - 1
    occ = sorted(record.get("chorus", {}).get("occurrences", []), key=lambda o: o["start_bar"])
    cue = int(record.get("first_vocal_bar", 0))
    secs = []
    pos = 0
    if occ and cue >= occ[0]["start_bar"]:
        cue = None
    for o in occ:
        if pos < o["start_bar"]:
            lab = "verse" if (cue is not None and pos <= cue < o["start_bar"]) or pos > 0 else "intro"
            if lab == "verse" and cue is not None and pos < cue:
                secs.append({"label": "intro", "start_bar": pos, "end_bar": cue})
                pos = cue
            secs.append({"label": lab, "start_bar": pos, "end_bar": o["start_bar"]})
        secs.append({"label": "chorus", "start_bar": o["start_bar"], "end_bar": o["end_bar"]})
        pos = o["end_bar"]
    if pos < nb:
        secs.append({"label": "outro", "start_bar": pos, "end_bar": nb})
    counters: Counter = Counter()
    for s in secs:
        s.update(index=counters[s["label"]], start_s=float(bars[min(s["start_bar"], nb)]), first_word_s=None,
                 pickup=False, confidence=0.3, first_word_beat=None, snap_rule="analysis")
        counters[s["label"]] += 1
    return secs, ["structure from analysis.json chorus heuristic (no usable lyrics)"]


# ---------------------------------------------------------------- assembly
def pick_cues(sections: list[dict]) -> tuple[dict | None, list[dict], dict | None]:
    verse1 = next((s for s in sections if s["label"] == "verse" and not (s.get("qa") or {}).get("quiet")),
                  None) or next((s for s in sections if s["label"] == "verse"), None)
    choruses = [s for s in sections if s["label"] == "chorus"]
    mix = None
    heads = [c for c in choruses if c.get("split_of") is None]          # not the tail of a split chorus
    heads = [c for c in heads if not (c.get("qa") or {}).get("quiet")] or heads
    heads = heads or choruses
    full = [c for c in heads if c["end_bar"] - c["start_bar"] >= 8] or heads   # full choruses first
    if verse1 is not None:
        after = [c for c in heads if c["start_bar"] > verse1["start_bar"]]
        # the chorus after verse 1: a full (>= 8 bar) one among the next two, else the first one of
        # >= 4 bars (DJAI-077b: 4-bar choruses are real - 25, 27 - not a reason to jump to the last)
        mix = next((c for c in after[:2] if c["end_bar"] - c["start_bar"] >= 8), None) or \
            next((c for c in after if c["end_bar"] - c["start_bar"] >= 4), None) or \
            next((c for c in full if c["start_bar"] > verse1["start_bar"]), None)
    elif full:
        mix = full[1] if len(full) > 1 else full[0]
    return verse1, choruses, mix


def check_cues(structure: dict, words: list[dict], bars: np.ndarray, bpb: int,
               pickup_beats: float = PICKUP_BEATS) -> list[dict]:
    """Every lyric section's first word must lie in beat 1 of start_bar or in the
    pickup half beat before it; unattributed confident Whisper words in the bar
    before a start suggest the section really starts earlier."""
    out = []
    ws = [w for w in drop_hallucinations(words) if w.get("p", 1) >= 0.5]
    secs = structure["sections"]
    for i, s in enumerate(secs):
        if s.get("first_word_s") is None:
            continue
        k = s["start_bar"]
        b = _beat(bars, k, bpb)
        t0 = float(bars[min(k, len(bars) - 1)])
        d = (s["first_word_s"] - t0) / b
        if not (-pickup_beats - 0.05 <= d < 1.0):
            out.append({"label": s["label"], "index": s["index"], "start_bar": k,
                        "first_word_s": round(s["first_word_s"], 2), "beats_from_downbeat": round(d, 2),
                        "kind": "off_beat1"})
        prev_end = secs[i - 1].get("last_word_end_s") if i > 0 else None
        lo = max(t0 - bpb * b, prev_end + 0.05 if prev_end is not None else -1)
        early = [w for w in ws if lo <= w["start"] < s["first_word_s"] - 0.15]
        if len(early) >= 2 and s["label"] in ("verse", "chorus"):
            out.append({"label": s["label"], "index": s["index"], "start_bar": k,
                        "first_word_s": round(s["first_word_s"], 2), "kind": "words_before_start",
                        "n_words": len(early), "earliest_s": round(early[0]["start"], 2)})
    return out


def _load_words(track_dir: Path, record: dict) -> list[dict]:
    prefer = ["asr_mvsep.json", "asr.json"] if record.get("stems", {}).get("provider") == "MVSEP" \
        else ["asr.json", "asr_mvsep.json"]
    for name in prefer:
        p = track_dir / name
        if p.exists():
            return json.loads(p.read_text()).get("words", [])
    return []


def build_structure(record: dict, words: list[dict], ref: dict | None, *,
                    pickup_beats: float = PICKUP_BEATS, vocal_env: tuple | None = None,
                    features: dict | None = None, section_ref: dict | None = None) -> dict:
    """Pure function: analysis record + Whisper words + LRCLIB record (+ optional
    vocal-stem envelope from ``vocal_envelope``, + optional per-bar boundary
    ``features`` from ``load_or_compute_features`` -> phrase-consistent starts,
    ``phrase_snap``; + optional published section labels ``section_ref`` from
    ``lyrics_ref.load_section_reference`` -> they decide the labels) -> structure dict."""
    refine = onset_refiner(*vocal_env) if vocal_env is not None else None
    bars = np.asarray(record["grid"]["bars"], float)
    bpb = int(record["grid"]["beats_per_bar"])
    mix_db = record.get("bars", {}).get("mix_db")
    warnings: list[str] = []
    reference = None
    hook_info: dict = {"applied": False}
    sec_ref_info: dict = {"applied": False, "reason": "no published section labels"}
    sections: list[dict] = []
    source = "fallback_analysis"
    lines: list[dict] = []
    asr_info: dict | None = None
    ref_lines = reference_lines(ref) if ref else []
    if ref_lines:
        lines, info = align_lines(ref_lines, words, record["source"].get("duration_s"))
        reference = {"provider": ref.get("provider", "lrclib"), "id": ref.get("id"),
                     "track": ref.get("trackName"), "artist": ref.get("artistName"),
                     "duration": ref.get("duration"), "synced": bool(ref.get("synced", ref.get("syncedLyrics"))),
                     "matched_lines": info["matched_lines"], "lines": info["lines"],
                     "coverage": round(info["coverage"], 3), "offset_s": info["offset_s"]}
        dur = record["source"].get("duration_s")
        if ref.get("duration") and dur and abs(ref["duration"] - dur) > 5:
            warnings.append(f"reference duration {ref['duration']:.0f}s vs file {dur:.0f}s (other edit?)")
        if info["coverage"] >= 0.2 or (reference["synced"] and info["matched_lines"] >= 3):
            use_ref = section_ref is not None and len(lines) == section_ref.get("n_lines", len(lines))
            if not use_ref:
                lines = splice_unreferenced(lines, words, vocal_env, float(np.median(np.diff(bars))))
            sections, w = sections_from_lines(lines, bars, bpb, mix_db=mix_db, pickup_beats=pickup_beats,
                                              refine=refine, title=ref.get("trackName"), hook_info=hook_info,
                                              ref_sections=section_ref["sections"] if use_ref else None)
            warnings += w
            source = "lrclib+asr"
            if section_ref is not None:
                sec_ref_info = {"applied": bool(use_ref), "source": section_ref.get("source"),
                                "source_type": section_ref.get("source_type"),
                                **({} if use_ref else {"reason": "line count differs from the LRCLIB lines"})}
            snap_lines = lines
            if info["coverage"] < 0.4:
                warnings.append(f"low reference coverage {info['coverage']:.2f}: many lines timed by LRCLIB offset")
        else:
            warnings.append(f"reference coverage {info['coverage']:.2f} too low; ignoring reference")
    if not sections and words:
        asr_info: dict = {}
        lines = pseudo_lines(words, env=vocal_env, info=asr_info)
        sections, w = sections_from_lines(lines, bars, bpb, mix_db=mix_db, pickup_beats=pickup_beats,
                                              refine=refine)
        if any(s["label"] == "chorus" for s in sections):
            source = "asr_only"
            warnings += w
            snap_lines = lines
        else:
            sections = []
    phrase_qa = {"applied": False, "reason": "no audio features" if features is None else "no lyric sections"}
    if not sections:
        sections, w = sections_from_analysis(record)
        source = "fallback_analysis"
        warnings += w
    elif features is not None:
        sections, phrase_qa, w = phrase_snap(sections, snap_lines, bars, bpb, features)
        warnings += w
    if source == "lrclib+asr":                    # reference line span of every lyric section
        tl = [ln for ln in snap_lines if ln.get("onset") is not None]
        for sec in sections:
            ls = sec.get("lines")
            if ls and 0 <= ls[0] <= ls[1] < len(tl) and tl[ls[0]].get("ref_index") is not None:
                sec["ref_lines"] = [int(tl[ls[0]]["ref_index"]), int(tl[ls[1]]["ref_index"])]
    sections, w = split_breakdowns(sections, features, bars)
    warnings += w
    sections, w = vocal_gap_verses(sections, record)
    warnings += w
    sections, w = level_check_sections(sections, record)
    warnings += w
    verse1, choruses, mix = pick_cues(sections)
    if verse1 is None:
        warnings.append("no verse found")
    if not choruses:
        warnings.append("no chorus found")
    elif mix is None:
        warnings.append("no chorus after verse 1")
    if mix is not None and mix["end_bar"] - mix["start_bar"] < 8:
        warnings.append(f"mix chorus only {mix['end_bar'] - mix['start_bar']} bars")
    old = record.get("chorus", {}).get("occurrences", [])
    st = {"version": VERSION, "method": METHOD if phrase_qa.get("applied") else "lyrics",
          "source": source, "reference": reference, "sections": sections,
          "verse1": verse1, "choruses": choruses, "mix_chorus": mix, "warnings": warnings,
          "analysis_compare": {"first_vocal_bar": record.get("first_vocal_bar"),
                               "chorus_occurrences": [[o["start_bar"], o["end_bar"]] for o in old]}}
    st["cue_violations"] = check_cues(st, words, bars, bpb, pickup_beats) if words else []
    st["qa"] = structure_qa(st, phrase_qa)
    st["qa"]["title_hook"] = hook_info
    st["section_reference"] = sec_ref_info
    if asr_info is not None:
        st["asr_lines"] = asr_info
    return st


VOCAL_VERSE_MIN_BARS = 8
QUIET_DB = 10.0           # a bar this far below the song body (median mix level) is quiet
SILENT_DB = 15.0          # ... this far below is near-silence (sparse stomp / a cappella / fade)
LYRIC_LABELS = ("verse", "chorus", "prechorus", "bridge", "postchorus")


def level_check_sections(sections: list[dict], record: dict) -> tuple[list[dict], list[str]]:
    """Sections must start where the music is (DJAI-065). With the body level =
    median bar mix level (``analysis.json`` bars.mix_db) between the first and the
    last lyric section:

    * opening: lyric sections before the first full-level one that are mostly
      quiet (>= 50 % of bars ``QUIET_DB`` under the body) or open with >= 2
      near-silent bars (``SILENT_DB`` under) are ``intro`` (a sparse stomp /
      a cappella opening is not the song's chorus or verse 1);
    * ending: mostly quiet lyric sections after the last full-level chorus are ``outro``;
    * elsewhere a verse/chorus opening with >= 2 near-silent bars starts at its
      first audible bar (the silent bars join the section before);
    * remaining mostly quiet lyric sections get ``qa.quiet`` and are skipped as
      verse 1 / mix chorus (``pick_cues``)."""
    db = np.asarray(record.get("bars", {}).get("mix_db") or [], float)
    lyr = [i for i, s in enumerate(sections) if s["label"] in LYRIC_LABELS]
    if len(db) == 0 or not lyr:
        return sections, []
    a0, a1 = sections[lyr[0]]["start_bar"], min(len(db), sections[lyr[-1]]["end_bar"])
    if a1 <= a0:
        return sections, []
    body = float(np.median(db[a0:a1]))
    warn = []

    def stats(s):
        seg = db[s["start_bar"]:min(len(db), s["end_bar"])]
        if not len(seg):
            return 0.0, 0
        silent = seg < body - SILENT_DB
        lead = int(np.argmax(~silent)) if (~silent).any() else len(seg)
        return float(np.mean(seg < body - QUIET_DB)), lead

    out = [dict(s) for s in sections]
    loud = [i for i in lyr if stats(out[i])[0] < 0.5 and stats(out[i])[1] < 2]
    first_loud = loud[0] if loud else None
    last_loud_ch = max((i for i in loud if out[i]["label"] == "chorus"), default=None)
    for i in lyr:
        s = out[i]
        q, lead = stats(s)
        tag = None
        if first_loud is not None and i < first_loud and (q >= 0.5 or lead >= 2):
            tag = "intro"
        elif last_loud_ch is not None and i > last_loud_ch and q >= 0.5:
            tag = "outro"
        if tag:
            warn.append(f"{s['label']} {s['start_bar']}-{s['end_bar']} is {q:.0%} quiet "
                        f"(body {body:.1f} dB): relabelled {tag}")
            out[i] = {**s, "label": tag, "qa": {**(s.get("qa") or {}), "quiet": round(q, 2),
                                               "relabelled_from": s["label"]}}
            continue
        if lead >= 2 and s["label"] in ("verse", "chorus") and lead < s["end_bar"] - s["start_bar"]:
            new0 = s["start_bar"] + lead
            warn.append(f"{s['label']} {s['start_bar']} opens with {lead} near-silent bars: starts at {new0}")
            if i > 0:
                out[i - 1] = {**out[i - 1], "end_bar": new0}
            out[i] = {**s, "start_bar": new0, "moved_from": s["start_bar"], "start_rule": "first_audible_bar"}
        if q >= 0.5:
            out[i] = {**out[i], "qa": {**(out[i].get("qa") or {}), "quiet": round(q, 2)}}
    lyr2 = [i for i, x in enumerate(out) if x["label"] in LYRIC_LABELS]
    first_ch = next((i for i in lyr2 if out[i]["label"] == "chorus"), None)
    if (lyr2 and out[lyr2[0]]["label"] == "prechorus" and first_ch is not None and lyr2[0] < first_ch
            and not any(out[i]["label"] == "verse" for i in lyr2 if i < first_ch)):
        i = lyr2[0]                                 # the song's first sung block cannot be a pre-chorus
        warn.append(f"prechorus {out[i]['start_bar']} opens the singing (no verse before chorus 1): verse")
        out[i] = {**out[i], "label": "verse", "qa": {**(out[i].get("qa") or {}), "relabelled_from": "prechorus"}}
    merged = []                                     # neighbouring intros / outros join
    for s in out:
        if merged and s["label"] in ("intro", "outro") and merged[-1]["label"] == s["label"]:
            merged[-1] = {**merged[-1], "end_bar": s["end_bar"]}
            continue
        merged.append(s)
    if merged and merged[0]["label"] != "intro" and merged[0]["start_bar"] > 0:
        merged.insert(0, {"label": "intro", "start_bar": 0, "end_bar": merged[0]["start_bar"],
                          "first_word_s": None, "pickup": False, "confidence": 0.9,
                          "first_word_beat": None, "snap_rule": "start"})
    counters: Counter = Counter()
    bars = np.asarray(record["grid"]["bars"], float)
    for s in merged:
        s["index"] = counters[s["label"]]
        counters[s["label"]] += 1
        s["start_s"] = float(bars[min(s["start_bar"], len(bars) - 1)])
    return merged, warn


BREAKDOWN_DRUMS_DB = 10.0  # chorus lines over drums this far below the song's choruses are a breakdown ...
BREAKDOWN_MIN_BARS = 4     # ... for at least this long, with a full chorus left after them


def split_breakdowns(sections: list[dict], features: dict | None, bars: np.ndarray) -> tuple[list[dict], list[str]]:
    """A later chorus that opens with its words over a stripped band (06: drums 16 dB down)
    is a breakdown; the chorus starts where the drums come back, when >= 8 bars remain.
    Chorus 1 is exempt: a first chorus building up is the same chorus."""
    drums = np.asarray(((features or {}).get("db") or {}).get("drums") or [], float)
    ch = [s for s in sections if s["label"] == "chorus"]
    if not len(drums) or len(ch) < 2:
        return sections, []
    body = float(np.median(np.concatenate([drums[s["start_bar"]:s["end_bar"]] for s in ch])))
    out, warn = [], []
    for s in sections:
        lead = 0
        if s["label"] == "chorus" and s is not ch[0]:
            seg = drums[s["start_bar"]:s["end_bar"]] < body - BREAKDOWN_DRUMS_DB
            lead = int(np.argmin(seg)) if len(seg) and not seg.all() else 0
        new0 = s["start_bar"] + lead
        if lead < BREAKDOWN_MIN_BARS or s["end_bar"] - new0 < 8:
            out.append(s)
            continue
        warn.append(f"chorus {s['start_bar']} opens with a {lead}-bar breakdown (drums down): chorus starts at {new0}")
        out.append({"label": "bridge", "start_bar": s["start_bar"], "end_bar": new0, "first_word_s": s.get("first_word_s"),
                    "pickup": s.get("pickup", False), "confidence": s.get("confidence", 0.5), "first_word_beat": s.get("first_word_beat"),
                    "snap_rule": "breakdown", "start_s": float(bars[s["start_bar"]]), "qa": {"note": "chorus words over a stripped band"}})
        out.append({**s, "start_bar": new0, "start_s": float(bars[new0]), "moved_from": s["start_bar"], "start_rule": "after_breakdown",
                    "first_word_s": None, "pickup": False, "first_word_beat": None})
    counters: Counter = Counter()
    for s in out:
        s["index"] = counters[s["label"]]
        counters[s["label"]] += 1
    return out, warn


def vocal_gap_verses(sections: list[dict], record: dict) -> tuple[list[dict], list[str]]:
    """Songs whose reference lyrics hold only the hook (e.g. 30): an ``inst`` gap
    of >= 8 bars between two choruses that is >= 60 % vocal-active
    (``analysis.json`` bars.vocal_active) was sung without reference lines -> a
    ``verse`` (``snap_rule = vocal_activity``, no first word), only when the song
    has no lyric verse at all."""
    if any(s["label"] == "verse" for s in sections):
        return sections, []
    va = np.asarray(record.get("bars", {}).get("vocal_active") or [], float)
    out, warn = [], []
    for i, s in enumerate(sections):
        prev_ch = any(x["label"] == "chorus" for x in sections[:i])
        next_ch = any(x["label"] == "chorus" for x in sections[i + 1:])
        a, b = s["start_bar"], s["end_bar"]
        if (s["label"] == "inst" and prev_ch and next_ch and b - a >= VOCAL_VERSE_MIN_BARS and len(va) >= b
                and va[a:b].mean() >= 0.6):
            s = {**s, "label": "verse", "snap_rule": "vocal_activity", "confidence": 0.4,
                 "qa": {**(s.get("qa") or {}), "note": "sung, no reference lines (vocal stem activity)"}}
            warn.append(f"bars {a}-{b}: vocal-active gap between choruses labelled verse (no reference lines)")
        out.append(s)
    counters: Counter = Counter()
    for s in out:
        s["index"] = counters[s["label"]]
        counters[s["label"]] += 1
    return out, warn


def structure_qa(st: dict, phrase_qa: dict) -> dict:
    """Self-check summary: per lyric section phrase-aligned / repeat-consistent /
    lyric-aligned, chorus lengths, overall confidence and status."""
    rows = []
    for s in st["sections"]:
        q = s.get("qa") or {}
        if s.get("first_word_s") is None and s["label"] not in ("chorus", "verse"):
            continue
        rows.append({"label": s["label"], "index": s.get("index"), "start_bar": s["start_bar"],
                     "end_bar": s["end_bar"], "confidence": s.get("confidence"),
                     "phrase_aligned": q.get("phrase_aligned"), "lyric_aligned": q.get("lyric_aligned"),
                     "first_word": q.get("first_word"), "repeat_consistent": q.get("repeat_consistent"),
                     "length_ok": q.get("length_ok"), "moved_from": s.get("moved_from")})
    key = [st.get("verse1")] + list(st.get("choruses") or [])
    key = [k for k in key if k]
    conf = round(float(np.mean([k.get("confidence") or 0.0 for k in key])), 2) if key else 0.0
    flags = list(phrase_qa.get("flags", []))
    if st.get("mix_chorus") is None:
        flags.append("no mix chorus")
    bad = [r for r in rows if r["label"] in ("verse", "chorus") and (r["phrase_aligned"] is False or
                                                                     r["repeat_consistent"] is False or
                                                                     r["length_ok"] is False)]
    status = "ok" if phrase_qa.get("applied") and not bad and conf >= 0.6 else "check"
    return {"status": status, "confidence": conf, "phrase": phrase_qa, "sections": rows, "flags": flags}


def _public(sec: dict | None) -> dict | None:
    if sec is None:
        return None
    keep = ("label", "index", "start_bar", "end_bar", "start_s", "first_word_s", "pickup", "confidence",
            "first_word_beat", "snap_rule", "onset_source", "last_word_end_s", "start_rule", "end_rule",
            "moved_from", "lead_in_text", "split_of", "ref_lines", "candidates", "qa")
    return {k: (round(sec[k], 3) if isinstance(sec.get(k), float) else sec.get(k)) for k in keep if k in sec}


def run_track(track_dir: str | Path, *, offline: bool = False, refresh: bool = False,
              write: bool = True, vocal_onsets: bool = True, phrase: bool = True,
              section_labels: bool = True, use_reference: bool = True) -> dict:
    """``use_reference=False``: ASR-only structure (no LRCLIB lines) - the normal case
    for client uploads; used to measure that path on songs that do have a reference."""
    track_dir = Path(track_dir)
    record = json.loads((track_dir / "analysis.json").read_text())
    words = _load_words(track_dir, record)
    ref = fetch_reference(track_dir, offline=offline, refresh=refresh) if use_reference else None
    env = None
    if vocal_onsets:
        vp = Path(record.get("stems", {}).get("paths", {}).get("vocals", ""))
        for cand in ([vp] if vp.is_absolute() else [track_dir.parent.parent / vp, track_dir / vp]):
            if cand.is_file():
                env = vocal_envelope(cand)
                break
    feats = load_or_compute_features(track_dir, record) if phrase else None
    sref = load_section_reference(track_dir, ref) if (section_labels and ref) else None
    st = build_structure(record, words, ref, vocal_env=env, features=feats, section_ref=sref)
    st["bars_version"] = int(record.get("version", 1))
    st["sections"] = [_public(s) for s in st["sections"]]
    st["choruses"] = [_public(s) for s in st["choruses"]]
    st["verse1"] = _public(st["verse1"])
    st["mix_chorus"] = _public(st["mix_chorus"])
    st = json.loads(json.dumps(st, default=_json_default))          # numpy scalars -> plain JSON types
    if write:
        (track_dir / "structure.json").write_text(json.dumps(st, indent=1, ensure_ascii=False))
    return st


def _json_default(x):
    if isinstance(x, np.bool_):
        return bool(x)
    if isinstance(x, np.integer):
        return int(x)
    if isinstance(x, np.floating):
        return round(float(x), 4)
    if isinstance(x, np.ndarray):
        return x.tolist()
    raise TypeError(f"not JSON serializable: {type(x).__name__}")


FEATURES_FILE = "structure_features.json"


def load_or_compute_features(track_dir: str | Path, record: dict | None = None, *,
                             write: bool = True) -> dict | None:
    """Per-bar boundary evidence (``sections.boundary_features``) on the record's
    grid, cached in ``structure_features.json`` (recomputed when the grid's bars
    changed). None when the audio/stems cannot be found."""
    from .grid import Grid
    from .sections import boundary_features

    track_dir = Path(track_dir)
    record = record or json.loads((track_dir / "analysis.json").read_text())
    try:
        grid = Grid.from_json(record["grid"])
    except (KeyError, TypeError):                     # partial record (tests, old caches)
        return None
    bars = grid.bars
    cache = track_dir / FEATURES_FILE
    if cache.exists():
        f = json.loads(cache.read_text())
        from .sections import FEATURE_VERSION

        if (f.get("version") == FEATURE_VERSION and f.get("nbars") == len(bars) - 1
                and abs(f.get("bars_first_s", -1) - bars[0]) < 0.002
                and abs(f.get("bars_last_s", -1) - bars[-1]) < 0.002):
            return f
    try:
        from . import SAMPLE_RATE
        from .audio_io import load
        from .upgrade import _resolve, _stem_paths

        mix = load(_resolve(record["source"]["path"], track_dir))
        stems = {}
        for k, path in _stem_paths(record, track_dir).items():
            x = load(path)
            if len(x) < len(mix):
                x = np.concatenate((x, np.zeros((len(mix) - len(x), 2), np.float32)))
            stems[k] = x[:len(mix)]
    except (FileNotFoundError, KeyError, OSError, RuntimeError, TypeError, ValueError):
        return None
    f = boundary_features(mix, stems, grid, SAMPLE_RATE)
    if write:
        cache.write_text(json.dumps(f, separators=(",", ":")))
    return f


def _summary(name: str, st: dict) -> str:
    ref = st["reference"]
    v = st["verse1"]
    mc = st["mix_chorus"]
    ch = " ".join(f"{c['start_bar']}-{c['end_bar']}" for c in st["choruses"])
    return (f"{name} {st['source']:<17} cov={ref['coverage'] if ref else '-':<5} "
            f"verse1={v['start_bar'] if v else '-':<4} choruses=[{ch}] "
            f"mix={str(mc['start_bar']) + '-' + str(mc['end_bar']) if mc else '-'} "
            f"viol={len(st['cue_violations'])} warn={len(st['warnings'])}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m djai.lean.structure", description=__doc__.splitlines()[0])
    ap.add_argument("tracks", nargs="*", help="track work dirs (tracks/NN)")
    ap.add_argument("--all", metavar="DIR", help="every sub-dir of DIR that has analysis.json")
    ap.add_argument("--offline", action="store_true", help="never query LRCLIB (cache only)")
    ap.add_argument("--refresh", action="store_true", help="re-query LRCLIB, ignore cache")
    ap.add_argument("--no-section-labels", action="store_true",
                    help="ignore cached published section labels (section_ref.json): automatic detection only")
    ap.add_argument("--import-sections", metavar="JSON",
                    help="write tracks/NN/section_ref.json from a structure_reference.json first")
    a = ap.parse_args(argv)
    dirs = [Path(t) for t in a.tracks]
    if a.all:
        dirs += sorted(p for p in Path(a.all).iterdir() if (p / "analysis.json").exists())
    if a.import_sections:
        from .lyrics_ref import import_section_reference

        roots = {d.parent for d in dirs}
        for root in roots:
            print("section labels imported:", " ".join(import_section_reference(a.import_sections, root)))
    if not dirs:
        ap.error("no tracks given")
    rc = 0
    for d in dirs:
        try:
            st = run_track(d, offline=a.offline, refresh=a.refresh, section_labels=not a.no_section_labels)
            print(_summary(d.name, st))
        except Exception as e:     # one broken track must not stop a batch
            log.error("%s ERROR %r", d.name, e)
            rc = 1
    return rc


if __name__ == "__main__":
    sys.exit(main())
