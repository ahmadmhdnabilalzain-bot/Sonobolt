"""ASR-only lines (no reference lyrics; DJAI-078): tokens, line starts, classes, chorus mask."""
from __future__ import annotations

import re
from collections import Counter
from difflib import SequenceMatcher

import numpy as np

from ..lyrics import drop_hallucinations
from .chorus import line_classes
from .onsets import calibrated_onset, onset_refiner
from .repeats import repeat_alignments, repeat_family
from .tokens import tokenize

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
HEAD_LINE_SIM = 0.5       # token similarity of two lines that open chorus occurrences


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


def asr_tokens(words: list[dict], env: tuple | None = None) -> tuple[list[dict], dict]:
    """Folded tokens of the cleaned Whisper words (``lyrics.clean_asr_words``) with
    line-start cues (capitalised word - not "I" -, sentence end before, pause) and
    vocable runs collapsed to one token."""
    from ..lyrics import clean_asr_words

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


def _position_groups(n: int, al: list[dict]) -> list[int]:
    """Union-find over the aligned token pairs (mismatches included): the group of every token."""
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
    return [find(k) for k in range(n)]


def _line_spans(toks: list[dict], al: list[dict], max_words: int) -> list[tuple[int, int]]:
    """Token spans of the lines: DP cues, decided by vote inside a position group, long lines cut."""
    n = len(toks)
    gid = _position_groups(n, al)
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

    return [s for a, b in spans for s in cut(a, b)]


def _timed_lines(toks: list[dict], spans: list[tuple[int, int]], env: tuple | None) -> list[dict]:
    """One line record per span, its onset calibrated."""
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
    return lines


def _assign_classes(lines: list[dict], spans: list[tuple[int, int]], al: list[dict], n: int) -> int:
    """Set ``cls``: lines aligned into each other, or with matching text, are one class. Returns the class count."""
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
    return len(ids)


def _mark_repeat_chorus(lines: list[dict], spans: list[tuple[int, int]], toks: list[dict], al: list[dict]) -> dict | None:
    """Set ``rep_chorus`` from the most repeated block. Returns that family or None."""
    fam = repeat_family(toks, al)
    if fam is not None:
        occ_of = []
        for ln, (a, b) in zip(lines, spans):
            hits = [oi for oi, (x, y) in enumerate(fam["occurrences"]) for k in range(a, b) if x <= k <= y]
            ln["rep_chorus"] = len(hits) >= 0.5 * (b - a)
            occ_of.append(Counter(hits).most_common(1)[0][0] if ln["rep_chorus"] else None)
        _trim_prechorus(lines, occ_of, fam)
        _extend_chorus_heads(lines)
    return fam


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
    spans = _line_spans(toks, al, max_words)
    lines = _timed_lines(toks, spans, env)
    n_classes = _assign_classes(lines, spans, al, n)
    fam = _mark_repeat_chorus(lines, spans, toks, al)
    if info is not None:
        info.update(repeats=len(al), lines=len(lines), classes=n_classes,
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
