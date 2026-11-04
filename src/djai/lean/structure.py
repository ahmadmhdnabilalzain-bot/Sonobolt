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

Limits: Whisper word times are estimates (~0.1-0.3 s); LRCLIB is crowd-sourced;
repetition labelling cannot tell a pre-chorus from a chorus without loudness;
the bar grid (``analysis.json``) is taken as given - a wrong half-bar phase
shows up as section starts on beat 3 (warned, not corrected here).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

import numpy as np

from .lyrics import drop_hallucinations, normalize
from .lyrics_ref import fetch_reference, reference_lines

VERSION = 1
MATCH_SIM = 0.72          # token similarity counted as a match
PICKUP_BEATS = 0.5        # pickup window before a downbeat
INST_GAP_BARS = 2.0       # vocal gap that becomes an instrumental section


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
            lines.append({"t": r.get("t"), "text": r["text"], "tokens": toks,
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


def best_pattern(c: list[int], max_len: int = 16) -> tuple | None:
    """Most repeated multi-line pattern, scored by occurrences x distinct lines
    (a single line sung over and over is a hook, not a whole chorus); ties ->
    more occurrences, then longer."""
    best, key = None, (0, 0, 0)
    n = len(c)
    for L in range(2, min(max_len, n // 2) + 1):
        seen = set()
        for i in range(n - L + 1):
            pat = tuple(c[i:i + L])
            if pat in seen:
                continue
            seen.add(pat)
            occ = len(_occurrences(c, pat))
            k = (occ * len(set(pat)), occ, L)
            if occ >= 2 and k > key:
                best, key = pat, k
    return best


def chorus_lines(c: list[int], loud: list[float | None] | None = None) -> tuple[set, dict]:
    """Classes that make up the chorus. ``loud``: per-line mix level (dB) or None."""
    pat = best_pattern(c)
    if pat is None:
        return set(), {"pattern": None}
    occ0 = len(_occurrences(c, pat))
    for j in range(1, len(pat) - 1):     # a prefix missing before some chorus is a pre-chorus candidate
        if len(_occurrences(c, pat[j:])) > occ0:
            pat = pat[j:]
            break
    if loud is not None and len(pat) >= 4:   # a quieter leading part of the pattern is a pre-chorus
        occ = _occurrences(c, pat)
        best_j, best_step = None, 3.0
        for j in range(1, len(pat) // 2 + 1):
            pre = [loud[o + k] for o in occ for k in range(j) if loud[o + k] is not None]
            post = [loud[o + k] for o in occ for k in range(j, len(pat)) if loud[o + k] is not None]
            if pre and post and np.median(post) - np.median(pre) >= best_step:
                best_j, best_step = j, float(np.median(post) - np.median(pre))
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
            if (count[x] >= 2 and all(i > 0 and c[i - 1] in S for i in pos)
                    and len(info["added_tail"]) < max(2, len(pat) // 2)):
                S.add(x)
                info["added_tail"].append(x)
                changed = True
    core_loud = [loud[i] for i, v in enumerate(c) if v in S and loud and loud[i] is not None]
    ref_loud = float(np.median(core_loud)) if core_loud else None
    changed = True
    while changed:                       # leads: every occurrence right before a chorus line
        changed = False
        for x in sorted(set(c) - S):
            pos = [i for i, v in enumerate(c) if v == x]
            if count[x] >= 2 and all(i + 1 < len(c) and c[i + 1] in S for i in pos):
                lv = [loud[i] for i in pos if loud and loud[i] is not None]
                if ref_loud is not None and lv and float(np.median(lv)) >= ref_loud - 1.5:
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
            bar_period: float) -> list[dict]:
    """Group consecutive lines into lyric blocks (chorus runs / non-chorus runs),
    split at vocal gaps >= INST_GAP_BARS."""
    blocks = []
    cur = None
    for i, ln in enumerate(lines):
        if ln["onset"] is None:
            continue
        gap = cur is not None and ln["onset"] - lines[cur["last"]]["end"] >= INST_GAP_BARS * bar_period
        if cur is None or gap or is_chorus[i] != cur["chorus"]:
            cur = {"chorus": is_chorus[i], "first": i, "last": i, "gap_before": bool(gap) or cur is None}
            blocks.append(cur)
        else:
            cur["last"] = i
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


def sections_from_lines(lines: list[dict], bars: np.ndarray, bpb: int, *,
                        mix_db: list[float] | None = None, analysis_chorus: list[dict] | None = None,
                        pickup_beats: float = PICKUP_BEATS, refine=None) -> tuple[list[dict], list[str]]:
    """Label + bar-snap lyric sections. ``refine``: optional t -> vocal onset."""
    warnings: list[str] = []
    lines = [ln for ln in lines if ln.get("onset") is not None]
    nb = len(bars) - 1
    bar_period = float(np.median(np.diff(bars)))
    if not lines:
        return [], ["no timed lyric lines"]
    cls = line_classes(lines)
    loud = None
    if mix_db is not None:
        loud = []
        for ln in lines:
            k = bar_position(ln["onset"], bars, bpb)[0]
            loud.append(float(mix_db[k]) if 0 <= k < len(mix_db) else None)
    S, cinfo = chorus_lines(cls, loud)
    is_ch = [c in S for c in cls]
    if loud and any(is_ch) and not all(is_ch):
        lc = [x for x, f in zip(loud, is_ch) if f and x is not None]
        lv = [x for x, f in zip(loud, is_ch) if not f and x is not None]
        if lc and lv and np.median(lc) <= np.median(lv) + 0.5:
            warnings.append(f"chorus lines not louder than other lines ({np.median(lc):.1f} vs "
                            f"{np.median(lv):.1f} dB): repetition-only labels, check by ear")
    blocks = _blocks(lines, is_ch, cls, bars, bar_period)
    # single-line "chorus" blocks are hook mentions, not choruses
    for b in blocks:
        if b["chorus"] and b["last"] == b["first"]:
            b["chorus"] = False
    merged = []
    for b in blocks:                      # re-join plain blocks split only by a demoted hook line
        if merged and not b["chorus"] and not merged[-1]["chorus"] and not b["gap_before"]:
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
        if b["chorus"]:
            split.append(b)
            continue
        f, l = b["first"], b["last"]
        h = f
        while prev_ch and h <= l and rep[h]:
            h += 1
        t = l
        while next_ch and t >= h and rep[t]:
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
        r = np.mean(rep[b["first"]:b["last"] + 1])
        prev_ch = bi > 0 and blocks[bi - 1]["chorus"] and not b["gap_before"]
        next_ch = bi + 1 < len(blocks) and blocks[bi + 1]["chorus"] and not blocks[bi + 1]["gap_before"]
        span_bars = ((lines[blocks[bi + 1]["first"]]["onset"] if bi + 1 < len(blocks) else lines[b["last"]]["end"])
                     - lines[b["first"]]["onset"]) / bar_period
        own = {cls[i] for i in range(b["first"], b["last"] + 1)}
        if (b.get("kind") == "post" or (r >= 0.6 and prev_ch and n_ch_seen and nl <= 6)) and not own & pre_cls:
            b["label"], b["chorus"], b["post"] = "chorus", True, True
        elif (b.get("kind") == "pre" or (r >= 0.6 and next_ch)) and span_bars <= 8.5:
            b["label"] = "prechorus"
        elif (bi == 0 and first_ch == 1 and (nl <= 2 or (
                nl <= 8 and span_bars <= 8.5 and lines[b["first"]]["onset"] < bars[min(4, nb)] and any(
                    not x["chorus"] and x["last"] - x["first"] + 1 >= nl for x in blocks[2:])))
              and any(not x["chorus"] and x["last"] - x["first"] >= 2 for x in blocks[2:])):
            # vocal intro / ad-lib: <= 2 lines, or <= 8 bars sung from the very start straight into the chorus
            b["label"] = "intro"
        elif n_ch_seen >= 2 and verse_lines and nl < 0.6 * verse_lines and next_ch and r < 0.6:
            b["label"] = "bridge"
        else:
            b["label"] = "verse"
            verse_lines = verse_lines or nl

    # first-word time of each section; the vocal-stem onset may move it by <= 0.8 s
    for b in blocks:
        ln = lines[b["first"]]
        b["t0"], b["t0_source"] = ln["onset"], ln["source"]
        # after an instrumental gap Whisper often starts the first word early: look further ahead
        wide = 1.3 if b["gap_before"] else 0.8
        r = refine(ln["onset"], after=wide) if refine is not None else None
        if r is not None and abs(r - ln["onset"]) <= wide:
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
        c *= 1.0 if s["confident"] else 0.6
        if first.get("suspect"):
            c *= 0.6
        secs.append({"label": b["label"], "start_bar": int(s["bar"]), "first_word_s": float(b["t0"]),
                     "onset_source": b["t0_source"],
                     "pickup": bool(s["pickup"]), "first_word_beat": round(float(s["beat"]), 2),
                     "snap_rule": s["rule"], "confidence": round(float(c), 2),
                     "lines": [b["first"], b["last"]],
                     "last_word_end_s": float(max(lines[i]["end"] for i in range(b["first"], b["last"] + 1))),
                     "gap_before": bool(b["gap_before"]), "post": bool(b.get("post"))})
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


# ---------------------------------------------------------------- fallbacks
def pseudo_lines(words: list[dict], pause: float = 0.5, max_words: int = 9) -> list[dict]:
    """ASR-only "lines": Whisper words split at pauses (no reference lyrics)."""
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
    verse1 = next((s for s in sections if s["label"] == "verse"), None)
    choruses = [s for s in sections if s["label"] == "chorus"]
    mix = None
    if verse1 is not None:
        mix = next((c for c in choruses if c["start_bar"] > verse1["start_bar"]), None)
    elif choruses:
        mix = choruses[1] if len(choruses) > 1 else choruses[0]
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
                    pickup_beats: float = PICKUP_BEATS, vocal_env: tuple | None = None) -> dict:
    """Pure function: analysis record + Whisper words + LRCLIB record (+ optional
    vocal-stem envelope from ``vocal_envelope``) -> structure dict."""
    refine = onset_refiner(*vocal_env) if vocal_env is not None else None
    bars = np.asarray(record["grid"]["bars"], float)
    bpb = int(record["grid"]["beats_per_bar"])
    mix_db = record.get("bars", {}).get("mix_db")
    warnings: list[str] = []
    reference = None
    sections: list[dict] = []
    source = "fallback_analysis"
    lines: list[dict] = []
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
            sections, w = sections_from_lines(lines, bars, bpb, mix_db=mix_db, pickup_beats=pickup_beats,
                                              refine=refine)
            warnings += w
            source = "lrclib+asr"
            if info["coverage"] < 0.4:
                warnings.append(f"low reference coverage {info['coverage']:.2f}: many lines timed by LRCLIB offset")
        else:
            warnings.append(f"reference coverage {info['coverage']:.2f} too low; ignoring reference")
    if not sections and words:
        lines = pseudo_lines(words)
        sections, w = sections_from_lines(lines, bars, bpb, mix_db=mix_db, pickup_beats=pickup_beats,
                                              refine=refine)
        if any(s["label"] == "chorus" for s in sections):
            source = "asr_only"
            warnings += w
        else:
            sections = []
    if not sections:
        sections, w = sections_from_analysis(record)
        source = "fallback_analysis"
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
    st = {"version": VERSION, "source": source, "reference": reference, "sections": sections,
          "verse1": verse1, "choruses": choruses, "mix_chorus": mix, "warnings": warnings,
          "analysis_compare": {"first_vocal_bar": record.get("first_vocal_bar"),
                               "chorus_occurrences": [[o["start_bar"], o["end_bar"]] for o in old]}}
    st["cue_violations"] = check_cues(st, words, bars, bpb, pickup_beats) if words else []
    return st


def _public(sec: dict | None) -> dict | None:
    if sec is None:
        return None
    keep = ("label", "index", "start_bar", "end_bar", "start_s", "first_word_s", "pickup", "confidence",
            "first_word_beat", "snap_rule", "onset_source", "last_word_end_s")
    return {k: (round(sec[k], 3) if isinstance(sec.get(k), float) else sec.get(k)) for k in keep if k in sec}


def run_track(track_dir: str | Path, *, offline: bool = False, refresh: bool = False,
              write: bool = True, vocal_onsets: bool = True) -> dict:
    track_dir = Path(track_dir)
    record = json.loads((track_dir / "analysis.json").read_text())
    words = _load_words(track_dir, record)
    ref = fetch_reference(track_dir, offline=offline, refresh=refresh)
    env = None
    if vocal_onsets:
        vp = Path(record.get("stems", {}).get("paths", {}).get("vocals", ""))
        for cand in ([vp] if vp.is_absolute() else [track_dir.parent.parent / vp, track_dir / vp]):
            if cand.is_file():
                env = vocal_envelope(cand)
                break
    st = build_structure(record, words, ref, vocal_env=env)
    st["sections"] = [_public(s) for s in st["sections"]]
    st["choruses"] = [_public(s) for s in st["choruses"]]
    st["verse1"] = _public(st["verse1"])
    st["mix_chorus"] = _public(st["mix_chorus"])
    if write:
        (track_dir / "structure.json").write_text(json.dumps(st, indent=1, ensure_ascii=False))
    return st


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
    a = ap.parse_args(argv)
    dirs = [Path(t) for t in a.tracks]
    if a.all:
        dirs += sorted(p for p in Path(a.all).iterdir() if (p / "analysis.json").exists())
    if not dirs:
        ap.error("no tracks given")
    rc = 0
    for d in dirs:
        try:
            st = run_track(d, offline=a.offline, refresh=a.refresh)
            print(_summary(d.name, st))
        except Exception as e:     # one broken track must not stop a batch
            print(f"{d.name} ERROR {e!r}", file=sys.stderr)
            rc = 1
    return rc


if __name__ == "__main__":
    sys.exit(main())
