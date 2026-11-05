"""Repeated passages of ASR tokens: iterated local self-alignment and the most repeated family."""
from __future__ import annotations

import numpy as np

from .tokens import MATCH_SIM, TokenSim

REPEAT_MIN_SCORE = 6.0    # local-alignment score (+1 per matched token, -0.9 mismatch, -1 gap) of a repeat
REPEAT_MIN_LAG_S = 4.0    # repeated segments start at least this far apart
REPEAT_MAX_ALIGN = 80
REPEAT_BREAK = 4          # this many unmatched steps in a row end a repeated segment
FAMILY_MIN_TOKENS = 6     # a repeated block shorter than this (median occurrence) is a hook, not the chorus
FAMILY_ADJ_S = 2.0        # occurrences closer than this are one (a doubled chorus)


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
