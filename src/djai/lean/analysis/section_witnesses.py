"""What speaks for a section boundary at a bar line, and what a part between two boundaries is like: the numbers
``section_finder`` weighs. Witnesses are the sung lines (pauses, pickups, blocks of lines that return), the arrangement
(which stems play), and change and sameness in harmony, colour and level.

Nothing here decides; a missing source (no words, no stems) gives zeros.
"""
from __future__ import annotations

from collections import Counter

import numpy as np

from .. import phrases
from ..sections import _bigrams, _dice
from ..textkey import tokens

SAME_WORDS = 0.6          # word-pair overlap at which two sung parts are "nearly word for word"
PRE_MAX_BARS = 8
RULE_WORDS = (0.4, SAME_WORDS)
RULE_KINDS = ("chorus", "verse", "pre_chorus", "bridge")
SAME_LINE = 0.6           # 1 - edit distance / length at which two sung lines are "the same line"
RUN_LINE = 0.5            # ... and at which a run of lines stays a returning block
PICKUP_BEATS = 2.0        # a line starting this far before a bar line and running over it belongs to that bar
LINE_GAP_BEATS = 1.0      # a pause this long ends a line
LINE_MAX_BARS = 2.0       # longer lines are cut at their longest pause

BOUNDARY_NAMES = ("change", "novel4", "novel8", "novel16", "arrange", "jump", "voice", "gap", "crossed", "repeat_start",
                  "repeat_end", "repeat_change", "on4", "on8")
PART_NAMES = ("sung", "voiced", "again", "times", "new_words", "same_music", "twin", "loud", "drums", "bass", "rise",
              "low_gone", "busier", "where", "first", "last", "before_voice", "after_voice", "length", "next_again",
              "next_louder", "prev_again", "prev_sung", "next_sung", "again_first", "chorus_before",
              *(f"rule_{k}_{int(100 * t)}" for t in RULE_WORDS for k in RULE_KINDS),
              "group_parts", "group_sung", "parts")


# ------------------------------------------------------------------ the sung lines
def _bar_of(t: float, bars: np.ndarray) -> int:
    return int(np.clip(np.searchsorted(bars, t, side="right") - 1, 0, len(bars) - 2))


def _split(line: list[dict], longest: float) -> list[list[dict]]:
    if len(line) < 4 or line[-1]["end"] - line[0]["start"] <= longest:
        return [line]
    gaps = [line[i]["start"] - line[i - 1]["end"] for i in range(2, len(line) - 1)]
    if not gaps:
        return [line]
    mid = (line[0]["start"] + line[-1]["end"]) / 2
    best = max(range(2, len(line) - 1), key=lambda i: (round(gaps[i - 2], 2), -abs(line[i]["start"] - mid)))
    return _split(line[:best], longest) + _split(line[best:], longest)


def sung_lines(words: list[dict], bars: np.ndarray, beats_per_bar: int = 4) -> list[dict]:
    """``[{"text", "bar", "stop", "gap", "start", "end"}]``: the words cut into lines at pauses. ``bar`` is the bar the
    line belongs to (a pickup goes to the bar it leads into), ``stop`` the first bar after it, ``gap`` the pause before
    it in bars."""
    bar_s = float(np.median(np.diff(bars)))
    beat = bar_s / max(1, beats_per_bar)
    found = sorted((w for w in words if tokens(str(w["word"]))), key=lambda w: w["start"])
    raw: list[list[dict]] = []
    for w in found:
        if raw and w["start"] - raw[-1][-1]["end"] < LINE_GAP_BEATS * beat:
            raw[-1].append(w)
        else:
            raw.append([w])
    out: list[dict] = []
    before = float(bars[0])
    for line in (part for whole in raw for part in _split(whole, LINE_MAX_BARS * bar_s)):
        start, end = float(line[0]["start"]), float(line[-1]["end"])
        bar = _bar_of(start, bars)
        if bar + 1 < len(bars) - 1 and bars[bar + 1] - start <= PICKUP_BEATS * beat \
                and end - bars[bar + 1] > bars[bar + 1] - start:
            bar += 1
        stop = max(bar + 1, _bar_of(end - 0.5 * beat, bars) + 1)
        out.append({"text": " ".join(t for w in line for t in tokens(str(w["word"]))), "bar": bar, "stop": stop,
                    "gap": max(0.0, start - before) / bar_s, "start": start, "end": end})
        before = end
    return out


def alike(a: str, b: str) -> float:
    """``1 - edit distance / longer length``: forgives a transcription's slips."""
    if not a or not b:
        return 0.0
    if len(a) < len(b):
        a, b = b, a
    if len(b) < 0.4 * len(a):
        return 0.0
    other = np.frombuffer(b.encode("utf-32-le"), np.uint32)
    row = np.arange(len(b) + 1)
    index = np.arange(len(b) + 1)
    for i, c in enumerate(a, 1):
        step = np.minimum(row[1:] + 1, row[:-1] + (other != ord(c)))
        row = np.minimum.accumulate(np.concatenate([[i], step]) - index) + index
    return 1.0 - float(row[-1]) / len(a)


def line_likeness(lines: list[dict]) -> np.ndarray:
    n = len(lines)
    out = np.zeros((n, n))
    for i in range(n):
        for j in range(i + 1, n):
            out[i, j] = out[j, i] = alike(lines[i]["text"], lines[j]["text"])
    return out


def returning_blocks(lines: list[dict], like: np.ndarray, n_bars: int) -> tuple[np.ndarray, np.ndarray]:
    """``(start, stop)`` strength per bar line 0..n: runs of two or more lines that come again, line for line."""
    start, stop = np.zeros(n_bars + 1), np.zeros(n_bars + 1)
    n = len(lines)
    for d in range(2, n):
        i = 0
        while i < n - d:
            j = i
            while j < n - d and j - i < d and like[j, j + d] >= RUN_LINE:
                j += 1
            if j - i >= 2:
                strength = float(np.mean([like[x, x + d] for x in range(i, j)])) * min(1.0, (j - i) / 4 + 0.5)
                for first, last in ((i, j - 1), (i + d, j - 1 + d)):
                    k = lines[first]["bar"]
                    start[k] = max(start[k], strength)
                    k = min(n_bars, lines[last]["stop"])
                    stop[k] = max(stop[k], strength)
            i = max(j, i + 1)
    return start, stop


# ------------------------------------------------------------------ the bars
def _unit(v: np.ndarray) -> np.ndarray:
    return v / (np.linalg.norm(v, axis=1, keepdims=True) + 1e-9)


def bar_music(feat: dict) -> np.ndarray:
    """A vector per bar for "the same music": harmony and colour of the backing (the mix without stems) and the levels."""
    chroma = np.asarray(feat.get("inst_chroma", feat["chroma"]), float)
    chroma = chroma.reshape(len(chroma), -1, 12).mean(axis=1)
    chroma = _unit(chroma - chroma.mean(axis=1, keepdims=True))
    timbre = np.asarray(feat.get("inst_timbre", feat["timbre"]), float)
    timbre = _unit((timbre - timbre.mean(axis=0)) / (timbre.std(axis=0) + 0.5))
    level = phrases._levels(feat)
    level = _unit(np.clip((level - level.mean(axis=0)) / 6.0, -3, 3) + 1e-6)
    return np.concatenate([chroma, timbre, 0.7 * level], axis=1) / np.sqrt(2.49)


def presence(feat: dict) -> dict[str, np.ndarray]:
    """0..1 per bar for each stem that is there: how much it plays (its level under its own loud level, 24 dB = gone)."""
    out = {}
    for name, key in (("voice", "voice_db"), ("drums", "drums_db"), ("bass", "bass_db"), ("other", "other_db")):
        if feat.get(key) is not None:
            v = np.asarray(feat[key], float)
            out[name] = np.clip(1.0 + (v - np.percentile(v, 90)) / 24.0, 0.0, 1.0)
    if feat.get("vocal") is not None:
        out["voice"] = np.asarray(feat["vocal"], float)
    return out


def _novelty(sim: np.ndarray, w: int) -> np.ndarray:
    """Checkerboard kernel of ``w`` bars each side at every bar line, 0..1 within the song."""
    n = len(sim)
    out = np.zeros(n + 1)
    for k in range(1, n):
        a, b = slice(max(0, k - w), k), slice(k, min(n, k + w))
        out[k] = max(0.0, 0.5 * (sim[a, a].mean() + sim[b, b].mean()) - sim[a, b].mean())
    return out / max(float(out.max()), 0.1)


def _step(v: np.ndarray, w: int) -> np.ndarray:
    """``|mean of the w bars after - mean of the w bars before|`` at every bar line (0 at the two ends)."""
    n = len(v)
    out = np.zeros(n + 1)
    for k in range(1, n):
        out[k] = float(np.abs(v[k:k + w].mean(axis=0) - v[max(0, k - w):k].mean(axis=0)).mean())
    return out


def phase_of(evidence: np.ndarray) -> int:
    return phrases.lattice_phase(np.asarray(evidence, float), 4)


def look(feat: dict, bars: np.ndarray, words: list[dict] | None = None, beats_per_bar: int = 4) -> dict:
    """Everything the choice of boundaries and names needs: ``x`` (bar lines x ``BOUNDARY_NAMES``, five times over: ``with_context``) and what
    ``part_features`` reads."""
    n = len(bars) - 1
    music = bar_music(feat)
    sim = music @ music.T
    odds, _ = phrases.boundary_evidence(feat)
    change = np.clip(np.asarray(odds, float) / 4.0, -1.5, 1.5)
    stems = presence(feat)
    arrange = sum((_step(v, 2) for v in stems.values()), np.zeros(n + 1))
    if not stems:
        arrange = _step(phrases._levels(feat) / 12.0, 2)
    mix = np.maximum(np.asarray(feat["mix_db"], float), np.max(feat["mix_db"]) - 36.0)
    jump = np.clip(_step(mix, 4) / 8.0, 0.0, 2.0)
    voice = stems.get("voice", np.zeros(n))

    lines = sung_lines(words, bars, beats_per_bar) if words else []
    like = line_likeness(lines)
    gap, crossed = np.zeros(n + 1), np.zeros(n + 1)
    for line in lines:
        gap[line["bar"]] = max(gap[line["bar"]], min(line["gap"], 2.0))
        crossed[line["bar"] + 1:min(line["stop"], n)] = 1.0
    start, stop = returning_blocks(lines, like, n)
    times, sung = np.zeros(n), np.zeros(n)
    for i, line in enumerate(lines):
        a, b = line["bar"], min(n, line["stop"])
        sung[a:b] = 1.0
        times[a:b] = np.maximum(times[a:b], float((like[i] >= SAME_LINE).sum()))
    repeat_change = np.clip(_step(np.minimum(times, 4.0) / 2.0, 4), 0.0, 1.5)

    x = np.zeros((n + 1, len(BOUNDARY_NAMES)))
    columns = {"change": change, "novel4": _novelty(sim, 4), "novel8": _novelty(sim, 8), "novel16": _novelty(sim, 16),
               "arrange": arrange, "jump": jump, "voice": _step(voice, 2), "gap": gap, "crossed": crossed,
               "repeat_start": start, "repeat_end": stop, "repeat_change": repeat_change}
    for name, column in columns.items():
        x[:, BOUNDARY_NAMES.index(name)] = column
    phase = phase_of(np.maximum(change, 0) + columns["novel8"] + 0.5 * gap + start)
    k = np.arange(n + 1)
    x[:, BOUNDARY_NAMES.index("on4")] = (k - phase) % 4 == 0
    x[:, BOUNDARY_NAMES.index("on8")] = [(j - phase) % 8 == 0 for j in k]
    x[0] = x[-1] = 0.0
    return {"x": with_context(x), "n": n, "sim": sim, "music": music, "lines": lines, "like": like, "stems": stems, "sung": sung,
            "times": times, "feat": feat, "has_words": bool(lines), "beats_per_bar": beats_per_bar}


CONTEXT_BARS = (4, 8, 16)     # a line is also judged beside the lines this many bars before and after it


def _shift(x: np.ndarray, k: int) -> np.ndarray:
    out = np.zeros_like(x)
    if abs(k) < len(x):
        out[max(0, k):len(x) + min(0, k)] = x[max(0, -k):len(x) - max(0, k)]
    return out


def with_context(x: np.ndarray) -> np.ndarray:
    """Each witness, how far it stands above its neighbour lines, and its mean at the lines 4, 8 and 16 bars away
    (sections come in phrases, so a change there speaks for one here)."""
    out = [x, x - np.maximum(_shift(x, 1), _shift(x, -1))]
    out += [(_shift(x, k) + _shift(x, -k)) / 2 for k in CONTEXT_BARS]
    out = np.concatenate(out, axis=1)
    out[0] = out[-1] = 0.0
    return out


# ------------------------------------------------------------------ rules on word blocks that return
def _families(pairs: list[Counter], sung: list[bool], same: float = SAME_WORDS) -> list[int | None]:
    """An id per sung segment whose words return nearly word for word in another; None otherwise."""
    out: list[int | None] = [None] * len(pairs)
    for i in range(len(pairs)):
        for j in range(i + 1, len(pairs)):
            if sung[i] and sung[j] and _dice(pairs[i], pairs[j]) >= same:
                family = out[i] if out[i] is not None else out[j] if out[j] is not None else i
                old = {out[i], out[j]} - {None, family}
                out = [family if x in old else x for x in out]
                out[i] = out[j] = family
    return out


def name_sung(spans: list[tuple[int, int]], groups: list[int], families: list[int | None], sung: list[bool],
              loud: list[float]) -> list[str | None]:
    """Names for the sung segments from the words and the music; None where no rule fires (and for unsung ones)."""
    names: list[str | None] = [None] * len(spans)
    members = {f: [i for i, x in enumerate(families) if x == f] for f in set(families) - {None}}
    # a returning block that always leads straight into another returning block, and is shorter and no louder: pre-chorus
    pre = set()
    for f, own in members.items():
        after = {families[i + 1] if i + 1 < len(spans) else None for i in own}
        if len(after) == 1 and (nxt := after.pop()) is not None and nxt != f \
                and all(spans[i][1] - spans[i][0] <= PRE_MAX_BARS for i in own) \
                and np.mean([loud[i] for i in own]) <= np.mean([loud[i] for i in members[nxt]]):
            pre.add(f)
    chorus_groups = set()
    for f, own in members.items():
        # the same words with the same music: at least two of the returns share a music group
        if f not in pre and Counter(groups[i] for i in own).most_common(1)[0][1] >= 2:
            for i in own:
                names[i] = "chorus"
                chorus_groups.add(groups[i])
    for f in pre:
        if chorus_groups:
            for i in members[f]:
                names[i] = "pre_chorus"
    for g in set(groups):
        verses = [i for i, x in enumerate(groups) if x == g and sung[i] and families[i] is None]
        if len(verses) >= 2 and g not in chorus_groups:        # the same music with other words
            for i in verses:
                names[i] = "verse"
    choruses = [i for i, x in enumerate(names) if x == "chorus"]
    if choruses:
        for i, x in enumerate(names):
            if x is not None or not sung[i] or families[i] is not None:
                continue
            if groups.count(groups[i]) == 1 and sum(c < i for c in choruses) >= 2:
                names[i] = "bridge"
            elif i < choruses[0] and i + 1 in choruses:        # one verse only, before the first chorus
                names[i] = "verse"
    return names


def rule_features(seen: dict, bounds: list[int]) -> np.ndarray:
    """What the plain rules say of each part (``name_sung`` at two strictnesses of "the same words"), and how many parts
    share its music: ``(parts x the last names of PART_NAMES)``."""
    feat, spans = seen["feat"], list(zip(bounds, bounds[1:]))
    groups = phrases.group_phrases(feat, bounds)
    pairs = [_bigrams([t for v in seen["lines"] if a <= v["bar"] < b for t in v["text"].split()]) for a, b in spans]
    sung = [bool(seen["sung"][a:b].mean() >= 0.25) for a, b in spans]
    mix = np.asarray(feat["mix_db"], float)
    loud = [float(np.median(mix[a:b])) for a, b in spans]
    out = np.zeros((len(spans), len(RULE_WORDS) * len(RULE_KINDS) + 3))
    for t, same in enumerate(RULE_WORDS):
        for p, name in enumerate(name_sung(spans, groups, _families(pairs, sung, same), sung, loud)):
            if name:
                out[p, t * len(RULE_KINDS) + RULE_KINDS.index(name)] = 1.0
    for p, g in enumerate(groups):
        others = sum(sung[i] for i, x in enumerate(groups) if x == g and i != p)
        out[p, -3:] = groups.count(g) / 4.0, others / 3.0, len(spans) / 15.0
    return out


# ------------------------------------------------------------------ the parts between the boundaries
def part_features(seen: dict, bounds: list[int]) -> np.ndarray:
    """``(parts x PART_NAMES)`` for the parts ``bounds[i]..bounds[i + 1]``."""
    feat, lines, like, stems, n = seen["feat"], seen["lines"], seen["like"], seen["stems"], seen["n"]
    spans = list(zip(bounds, bounds[1:]))
    m = len(spans)
    mix = np.asarray(feat["mix_db"], float)
    low = np.asarray(feat["low_db"], float)
    high = np.asarray(feat["high_db"], float)
    hits = np.asarray(feat.get("hit_rate", np.zeros(n)), float)
    gone = low <= np.percentile(low, 75) - phrases.LOW_COLLAPSE_DB
    voiced = stems.get("voice")
    has_voice = seen["sung"] if seen["has_words"] else (voiced > 0.2).astype(float) if voiced is not None else np.zeros(n)
    where = np.flatnonzero(has_voice)
    drums = stems.get("drums", np.clip(1.0 + (low - np.percentile(low, 90)) / 24.0, 0, 1))
    bass = stems.get("bass", np.clip(1.0 + (low - np.percentile(low, 90)) / 24.0, 0, 1))
    loud = np.array([np.median(mix[a:b]) for a, b in spans])
    mean = _unit(np.stack([seen["music"][a:b].mean(axis=0) for a, b in spans]))
    twin = mean @ mean.T
    np.fill_diagonal(twin, -1.0)

    # which lines each part holds, and which other parts hold the same lines
    own = [[i for i, v in enumerate(lines) if a <= v["bar"] < b] for a, b in spans]
    again, times, partners = np.zeros(m), np.zeros(m), [set() for _ in range(m)]
    home = {i: p for p, held in enumerate(own) for i in held}
    for p, held in enumerate(own):
        if not held:
            continue
        weight = np.array([len(lines[i]["text"]) for i in held], float)
        others = [[j for j in np.flatnonzero(like[i] >= SAME_LINE) if home.get(int(j), p) != p] for i in held]
        again[p] = float(np.dot(weight, [bool(o) for o in others]) / weight.sum())
        counts = [len({home[int(j)] for j in o}) for o in others]
        times[p] = float(np.dot(weight, np.minimum(counts, 4)) / weight.sum()) / 4.0
        for o in others:
            partners[p].update(home[int(j)] for j in o)
    sung = np.array([float(seen["sung"][a:b].mean()) for a, b in spans])
    big = again * sung
    out = np.zeros((m, len(PART_NAMES)))
    rules = rule_features(seen, bounds)
    for p, (a, b) in enumerate(spans):
        half = (a + b) // 2
        v = {"sung": sung[p],
             "voiced": float(voiced[a:b].mean()) if voiced is not None else sung[p],
             "again": again[p], "times": times[p], "new_words": sung[p] * (1.0 - again[p]),
             "same_music": max((float(twin[p, q]) for q in partners[p]), default=0.0),
             "twin": float(twin[p].max()) if m > 1 else 0.0,
             "loud": float((mix < loud[p]).mean()),
             "drums": float(drums[a:b].mean()), "bass": float(bass[a:b].mean()),
             "rise": float(np.clip((high[half:b].mean() - high[a:half].mean()) / 6.0, -2, 2)) if b - a > 1 else 0.0,
             "low_gone": float(gone[a:b].mean()),
             "busier": float(np.clip(hits[a:b].mean() - np.median(hits), -2, 2)),
             "where": a / n, "first": p == 0, "last": p == m - 1,
             "before_voice": bool(len(where)) and b <= where[0] + 1,
             "after_voice": bool(len(where)) and a >= where[-1],
             "length": float(np.clip(np.log2(max(1, b - a) / 8.0), -3, 2)),
             "next_again": big[p + 1] if p + 1 < m else 0.0,
             "next_louder": float(np.clip((loud[p + 1] - loud[p]) / 6.0, -2, 2)) if p + 1 < m else 0.0,
             "prev_again": big[p - 1] if p else 0.0,
             "prev_sung": sung[p - 1] if p else 0.0,
             "next_sung": sung[p + 1] if p + 1 < m else 0.0,
             "again_first": again[p] * (not any(q < p for q in partners[p])),
             "chorus_before": min(2, int((big[:p] > 0.5).sum())) / 2.0}
        out[p, :len(v)] = [float(v[name]) for name in PART_NAMES[:len(v)]]
    out[:, -rules.shape[1]:] = rules
    return out
