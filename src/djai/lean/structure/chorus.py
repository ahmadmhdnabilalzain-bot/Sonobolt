"""Chorus rules on line classes: repetition pattern, title hook, tails, fragments, the verse rule."""
from __future__ import annotations

from collections import Counter
from difflib import SequenceMatcher

import numpy as np

from .tokens import tokenize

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
TITLE_STOP = {"i", "you", "me", "my", "the", "a", "an", "of", "to", "in", "on", "it", "is", "and", "feat",
              "ft", "le", "la", "les", "de", "el", "y", "mi", "tu", "je", "me"}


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


def title_tokens(title: str | None) -> list[str]:
    """Content words of the song title (``lyrics_ref.clean_title``), folded."""
    from ..lyrics_ref import clean_title

    toks = [t for t in tokenize(clean_title(title or "")) if t not in TITLE_STOP]
    return list(dict.fromkeys(toks))


def _has_title(ln: dict, tt: list[str]) -> bool:
    if not tt:
        return False
    toks = set(ln.get("class_tokens") or ln.get("tokens") or [])
    return sum(t in toks for t in tt) >= max(1, int(np.ceil(0.6 * len(tt))))


def _level(loud: list[float | None] | None, idx) -> float:
    """Median mix level (dB) of the lines ``idx``; 0.0 without levels."""
    v = [loud[i] for i in idx if loud and loud[i] is not None]
    return float(np.median(v)) if v else 0.0


def _after_refrain_rule(cls: list[int], tl_: list[bool], loud, n_stanzas: int, info: dict) -> tuple[list[bool], dict] | None:
    """DJAI-077: the repetition chorus opens on the stanza-closing title line -> it is a refrain
    line, not the chorus. Chorus = the repeated title-free block sung right after a stanza
    ends (27: "Never cared for ..." - the published [Chorus]), at least as loud as the song."""
    n = len(cls)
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
            key = (len(occ), round(_level(loud, [o + k for o in occ for k in range(L)]), 1), L)
            if best is None or key > best[0]:          # most occurrences, then louder, then longer
                best = (key, pat)
    if best is None or best[0][1] < _level(loud, range(n)):
        return None
    key, pat = best
    mask = [False] * n
    for i in range(1, n):
        if tl_[i - 1] and cls[i] == pat[0]:
            j = i
            while j < n and not tl_[j] and (cls[j] in pat or cnt[cls[j]] == 1):
                mask[j] = True
                j += 1
    return mask, {**info, "applied": True, "rule": "after_refrain", "stanzas": n_stanzas,
                  "occurrences": int(sum(1 for i in range(1, n) if mask[i] and not mask[i - 1])),
                  "lines": len(pat), "level_db": key[1],
                  "reason": "the repetition chorus opens on the stanza-closing title line",
                  "old_chorus_classes": []}


def _verse_refrain_rule(cls: list[int], loud, stanzas: list[tuple[int, int]], info: dict) -> tuple[list[bool], dict] | None:
    """Chorus = the stanza (run of lines through a title line) that recurs most often (ties: louder)."""
    groups: dict = {}
    for a, b in stanzas:
        groups.setdefault(tuple(cls[a:a + 2]), []).append((a, b))
    rep = [(len(g), round(_level(loud, [i for a, b in g for i in range(a, b + 1)]), 1), k) for k, g in groups.items()
           if len(g) >= 2]
    if not rep:
        return None
    occ_n, level, k = max(rep)
    mask = [False] * len(cls)
    for a, b in groups[k]:
        for i in range(a, b + 1):
            mask[i] = True
    return mask, {**info, "applied": True, "rule": "verse_refrain", "stanzas": len(stanzas),
                  "occurrences": occ_n, "lines": int(np.mean([b - a + 1 for a, b in groups[k]])),
                  "level_db": level, "reason": "every stanza ends on the title line",
                  "old_chorus_classes": []}


def _title_block_rule(cls: list[int], tl_: list[bool], loud, ch_idx: list[int], info: dict) -> tuple[list[bool] | None, dict]:
    """Chorus = the repeated line pattern (2..12 lines, >= 2 occurrences) holding a title line that
    covers the most lines (ties: louder, then the rotation that starts on a title line)."""
    n = len(cls)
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
            key = (L * len(occ), round(_level(loud, idx), 1), tl_[occ[0]], -occ[0])
            if best is None or key > best[0]:
                best = (key, pat, occ)
    reason = "no repetition chorus" if not ch_idx else "chorus has no title line"
    if best is None:
        return None, {**info, "reason": reason, "note": "no repeated block with the title"}
    key, pat, occ = best
    if ch_idx and key[1] < _level(loud, ch_idx) - 1.0:
        return None, {**info, "reason": reason, "note": "title block quieter than the chorus"}
    mask = [False] * n
    for o in occ:
        for k in range(len(pat)):
            mask[o + k] = True
    return mask, {**info, "applied": True, "rule": "title_block", "reason": reason, "lines": len(pat),
                  "occurrences": len(occ), "level_db": key[1],
                  "old_chorus_classes": sorted({cls[i] for i in ch_idx})}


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
        found = _after_refrain_rule(cls, tl_, loud, len(stanzas), info)
        if found is not None:
            return found
    if len(stanzas) >= 3 and refrain_like and (not ch_idx or covers_all):
        found = _verse_refrain_rule(cls, loud, stanzas, info)
        if found is not None:
            return found
    if ch_idx and any(tl_[i] for i in ch_idx):
        return None, {**info, "note": "repetition chorus holds the title"}
    return _title_block_rule(cls, tl_, loud, ch_idx, info)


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
