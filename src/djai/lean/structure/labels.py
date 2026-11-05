"""Lines grouped into lyric blocks and labelled from repetition (no published labels)."""
from __future__ import annotations

from collections import Counter

import numpy as np

from .chorus import _full_chorus, _join_chorus_fragments, _repeat_label

INST_GAP_BARS = 2.0       # vocal gap that becomes an instrumental section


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


def _demote_hook_blocks(blocks: list[dict], cls: list[int], is_ch: list[bool]) -> list[dict]:
    """Hook mentions are no choruses: single-line "chorus" blocks, and blocks singing under half of a
    >= 4-class chorus outside the full choruses. Plain blocks split only by a demoted line re-join."""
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
    return merged


def _split_repeated_ends(blocks: list[dict], cls: list[int], count: Counter) -> list[dict]:
    """Split repeated heads (post-chorus) / tails (pre-chorus) off mostly-unique plain blocks."""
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
    return split


def _assign_labels(blocks: list[dict], lines: list[dict], cls: list[int], count: Counter, bars: np.ndarray,
                   nb: int, bar_period: float) -> None:
    """Label every block in place: chorus, hook intro / outro, then plain blocks by position and repetition."""
    rep = [count[c] >= 2 for c in cls]
    # classes sung right before a chorus somewhere: such material is pre-chorus, not post-chorus
    pre_cls = set()
    for bi, b in enumerate(blocks[:-1]):
        if not b["chorus"] and blocks[bi + 1]["chorus"] and not blocks[bi + 1]["gap_before"]:
            pre_cls |= {cls[i] for i in range(b["first"], b["last"] + 1)}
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


def _label_blocks(blocks: list[dict], lines: list[dict], cls: list[int], is_ch: list[bool], bars: np.ndarray,
                  nb: int, bar_period: float) -> list[dict]:
    """Heuristic block labels from repetition (no labelled reference): hook mentions,
    pre-/post-chorus splits, verse / pre-chorus / bridge / intro by position."""
    blocks = _join_chorus_fragments(blocks, lines, cls, is_ch, bar_period)
    blocks = _demote_hook_blocks(blocks, cls, is_ch)
    count = Counter(cls)
    blocks = _split_repeated_ends(blocks, cls, count)
    _assign_labels(blocks, lines, cls, count, bars, nb, bar_period)
    hook_in = [bi for bi, b in enumerate(blocks) if b.get("hook") and b["label"] == "intro"]
    if hook_in and sum(b["last"] - b["first"] + 1 for b in blocks[:hook_in[-1]]) <= 4:
        for b in blocks[:hook_in[-1]]:           # ad-libs before an intro hook are intro too
            b["label"] = "intro"
    return blocks
