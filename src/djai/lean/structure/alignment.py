"""Reference lyric lines aligned to this file's Whisper words (semi-global, two passes)."""
from __future__ import annotations

import numpy as np

from .. import lyrics_ref
from .tokens import MATCH_SIM, TokenSim, clean_words, tokenize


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


def align_lines(ref: list[dict], words: list[dict], duration: float | None = None,
                gate: float | None = lyrics_ref.TEXT_GATE_DICE) -> tuple[list[dict], dict]:
    """Give every reference lyric line an onset in THIS file.

    ``ref``: [{"t": seconds|None, "text": str}] (empty text = gap marker, dropped);
    ``words``: Whisper words [{"start","end","word","p"}].
    Returns (lines, info); each line has text tokens, ``t_ref``, ``onset``,
    ``end``, ``source`` ("asr" | "ref_offset" | None), ``n_matched``.

    Wrong-song guard: when ``gate`` is set and the bigram Dice between the reference text and these ASR words is
    below it (``lyrics_ref.text_gate``), nothing is aligned: ``([], info)`` with ``info["rejected"] = "text_gate"``
    and ``info["dice"]``. ``gate=None`` skips the check. Too little text on either side -> no rejection."""
    g = lyrics_ref.text_gate(ref, words, gate) if gate is not None else None
    if g is not None and not g["ok"]:
        return [], {"lines": 0, "matched_lines": 0, "coverage": 0.0, "offset_s": None, "passes": 0,
                    "asr_tokens": 0, "rejected": "text_gate", "dice": g["dice"], "flags": ["ref_rejected_text_gate"]}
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
    if g is not None and g["checked"]:
        info["dice"] = g["dice"]
    return lines, info
