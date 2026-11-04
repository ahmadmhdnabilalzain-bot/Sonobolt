"""Rekordbox-like phrase labels per bar span (DJAI-062) -- a documented heuristic.

Labels: Intro / Verse / Chorus / Bridge / Up / Down / Outro (Rekordbox's set
without "Fill in"; Rekordbox defines Up = build-up, Down = breakdown, Bridge =
interlude, Verse = "a phrase that does not apply to other phrases").

Built only from what ``analyze`` already records: bar times, mix and vocal
level per bar, vocal activity per bar, chorus occurrences and the first vocal
bar, plus (optional) drum-stem level per bar and grid confidence per bar.

Rules, in order:

1. **Chorus** = each chorus occurrence (8/16 bars from ``sections``).
2. **Intro** = bars before the first main vocal bar (``first_vocal_bar``).
   A pre-vocal stretch longer than 16 bars whose last 8 bars are clearly louder
   (>= 3 dB) than its first 8 keeps the last phrase as **Up** when it leads
   straight into the vocal.
3. The remaining bars (from the first vocal bar on) are cut into 8-bar pieces
   on a grid that restarts after every chorus (sections start where a chorus
   ends); a remainder < 4 bars joins the piece before it.
4. Each piece is scored against the song body (median bar level between the
   first vocal and the last chorus):

   * **Down** (breakdown): >= max(3 dB, 0.75 sd) below the body level, or the
     drum stem >= 8 dB below its median while the mix stays within 6 dB;
   * **Up** (build-up): an <= 8-bar piece directly before a chorus whose second
     half is >= 1.5 dB louder than its first half, or whose drums enter / rise
     >= 4 dB, and that is still quieter than the chorus;
   * **Outro**: pieces after the last chorus that run to the end, from the
     first one that is mostly instrumental (< 40 % vocal bars) or >= 3 dB below
     the body; the final piece is always Outro when it starts after the last
     chorus;
   * **Verse**: sung pieces (>= 40 % vocal bars) before the second chorus;
   * **Bridge**: sung pieces after the second chorus has started (between later
     choruses / before the outro), and instrumental pieces at body level
     anywhere between vocals (interludes, solos).

5. Adjacent pieces with the same label merge up to 16 bars (Intro/Outro
   without limit, choruses stay separate), so long sections show as 16-bar blocks like Rekordbox's phrases.
   In a gap of >= 24 bars between later choruses, sung pieces before the last
   16 bars are Verse (verse 3), the rest Bridge.

``confidence`` (0..1) is the margin by which a rule fired, scaled by the
grid's bar confidence when given. It is a heuristic score, not a probability;
labels have not been checked against human annotations (none exist for the
30-song set) -- the stated limit.
"""
from __future__ import annotations

import numpy as np

LABELS = ("Intro", "Verse", "Chorus", "Bridge", "Up", "Down", "Outro")
CUE_COLOURS = {"Intro": "#30d5c8", "Verse": "#33ff66", "Chorus": "#ff3b3b", "Bridge": "#b07fe0",
               "Up": "#ffd21f", "Down": "#5b8cff", "Outro": "#30d5c8"}


def bar_db(pcm: np.ndarray, bars: np.ndarray, rate: int) -> np.ndarray:
    """Mean-square level (dB) of ``pcm`` between consecutive bar times."""
    x = pcm.mean(axis=1) if pcm.ndim == 2 else pcm
    out = np.zeros(max(0, len(bars) - 1))
    for k in range(len(out)):
        a, b = int(bars[k] * rate), int(bars[k + 1] * rate)
        seg = np.asarray(x[a:b], np.float64)
        out[k] = 10 * np.log10(np.mean(seg ** 2) + 1e-12) if len(seg) else -120.0
    return out


def _pieces(n: int, fixed: list[tuple[int, int]], anchor: int, phrase: int, min_len: int) -> list[list[int]]:
    """Cut every gap of [anchor, n) between the fixed (chorus) spans on a
    ``phrase``-bar grid that restarts at the gap start (a section begins where
    the previous chorus ends); a remainder < ``min_len`` joins the piece before."""
    edges = sorted(fixed)
    gaps, pos = [], anchor
    for a, b in edges:
        if a > pos:
            gaps.append((pos, a))
        pos = max(pos, b)
    if pos < n:
        gaps.append((pos, n))
    out: list[list[int]] = []
    for g0, g1 in gaps:
        cuts = list(range(g0, g1, phrase)) + [g1]
        pieces = [[a, b] for a, b in zip(cuts, cuts[1:])]
        if len(pieces) > 1 and pieces[-1][1] - pieces[-1][0] < min_len:
            tail = pieces.pop()
            pieces[-1][1] = tail[1]
        out += pieces
    return out


def label_phrases(bars: np.ndarray, mix_db: np.ndarray, vocal_active: np.ndarray,
                  choruses: list[dict], first_vocal_bar: int, *, drum_db: np.ndarray | None = None,
                  bar_confidence: list | None = None, chorus_info: dict | None = None,
                  duration: float | None = None, phrase: int = 8, min_len: int = 4,
                  max_merge: int = 16) -> list[dict]:
    """Phrase list ``[{label, start_bar, end_bar, start_s, end_s, confidence, why}]``
    covering bars 0..n (n = len(mix_db)); see the module docstring for the rules."""
    mix_db = np.asarray(mix_db, float)
    voc = np.asarray(vocal_active, float)
    n = len(mix_db)
    bars = np.asarray(bars, float)
    if n < 4:
        raise ValueError("too few bars for phrase analysis")
    end_time = float(duration if duration is not None else
                     (bars[n] if len(bars) > n else bars[-1] + np.median(np.diff(bars))))

    def t(k: int) -> float:
        if k < len(bars):
            return float(bars[k]) if k < n else min(float(bars[k]), end_time)
        return end_time

    ch = sorted(((max(0, int(c["start_bar"])), min(n, int(c["end_bar"]))) for c in choruses),
                key=lambda s: s[0])
    ch = [c for c in ch if c[1] - c[0] >= 2]
    clean = []
    for c in ch:
        if clean and c[0] < clean[-1][1]:
            c = (clean[-1][1], c[1])
            if c[1] - c[0] < 2:
                continue
        clean.append(c)
    ch = clean
    anchor = int(np.clip(first_vocal_bar, 0, n))
    if ch and ch[0][0] < anchor:
        anchor = ch[0][0]
    last_ch_end = ch[-1][1] if ch else anchor
    body = mix_db[anchor:max(last_ch_end, anchor + 1)]
    body_med = float(np.median(body)) if len(body) else float(np.median(mix_db))
    body_sd = float(np.std(body)) if len(body) > 1 else 1.0
    down_thr = max(3.0, 0.75 * body_sd)
    drum_med = float(np.median(drum_db[anchor:])) if drum_db is not None and n > anchor else None
    ch_level = float(np.mean([mix_db[a:b].mean() for a, b in ch])) if ch else body_med

    out: list[dict] = []

    def add(label, a, b, conf, why):
        out.append({"label": label, "start_bar": int(a), "end_bar": int(b), "start_s": t(a), "end_s": t(b),
                    "confidence": float(np.clip(conf, 0.05, 0.99)), "why": why})

    # 2. intro (and an Up at its end)
    if anchor > 0:
        iv = float(voc[:anchor].mean())
        conf = 0.9 - 0.5 * iv
        if anchor > 16 and mix_db[anchor - 8:anchor].mean() - mix_db[:8].mean() >= 3.0:
            add("Intro", 0, anchor - 8, conf, "before the first main vocal")
            rise = float(mix_db[anchor - 8:anchor].mean() - mix_db[:8].mean())
            add("Up", anchor - 8, anchor, 0.5 + 0.05 * rise, f"pre-vocal build, +{rise:.1f} dB vs intro start")
        else:
            add("Intro", 0, anchor, conf, "before the first main vocal")

    # 1. choruses
    c_conf = 0.6
    if chorus_info:
        if chorus_info.get("evidence") == "chroma_lyrics_energy":
            c_conf = 0.6 + 0.35 * min(1.0, 2 * float(chorus_info.get("lyric_dice", 0.0)))
        else:
            c_conf = 0.5
    for a, b in ch:
        add("Chorus", a, b, c_conf, "repeated vocal section (sections.find_choruses)")

    # 3./4. the rest
    pieces = _pieces(n, ch, anchor, phrase, min_len)
    ch_starts = [a for a, _ in ch]
    second_ch = ch_starts[1] if len(ch_starts) > 1 else None
    tail_outro = False
    for a, b in pieces:
        e = float(mix_db[a:b].mean())
        v = float(voc[a:b].mean())
        half = (a + b) // 2
        slope = float(mix_db[half:b].mean() - mix_db[a:half].mean()) if b - a >= 2 else 0.0
        d_rel = float(drum_db[a:b].mean() - drum_med) if drum_med is not None else None
        d_slope = (float(drum_db[half:b].mean() - drum_db[a:half].mean())
                   if drum_db is not None and b - a >= 2 else 0.0)
        before_chorus = b in ch_starts
        after_last = bool(ch) and a >= last_ch_end
        quiet = body_med - e
        if after_last and (tail_outro or v < 0.4 or quiet >= 3.0 or b == n):
            # a piece after the last chorus becomes Outro from the first quiet /
            # instrumental one, and the final piece always is
            tail_outro = True
            add("Outro", a, b, 0.55 + 0.3 * (1 - v) + 0.03 * max(0.0, quiet), "after the last chorus")
            continue
        if quiet >= down_thr or (d_rel is not None and d_rel <= -8.0 and quiet < 6.0):
            why = f"{quiet:.1f} dB below body" + (f", drums {d_rel:+.1f} dB" if d_rel is not None else "")
            add("Down", a, b, 0.5 + 0.08 * max(quiet - down_thr, 0) + (0.1 if d_rel is not None and d_rel <= -8 else 0),
                why)
            continue
        if before_chorus and b - a <= phrase and e < ch_level and (slope >= 1.5 or d_slope >= 4.0):
            add("Up", a, b, 0.5 + 0.07 * max(slope, d_slope / 2), f"build into chorus, +{slope:.1f} dB")
            continue
        if v >= 0.4:
            nxt = next((c for c in ch_starts if c >= b), None)
            prev_end = max((e2 for _, e2 in ch if e2 <= a), default=None)
            long_gap = nxt is not None and prev_end is not None and nxt - prev_end >= 24
            if second_ch is None or a < second_ch:
                add("Verse", a, b, 0.5 + 0.4 * v, f"sung, {v:.0%} vocal bars, before chorus 2")
            elif long_gap and b <= nxt - 16:
                # a long gap between later choruses: verse 3 first, bridge last 16 bars
                add("Verse", a, b, 0.4 + 0.3 * v, "sung, early in a long gap after chorus 2")
            else:
                add("Bridge", a, b, 0.45 + 0.2 * v, "sung, after chorus 2 has started")
        else:
            if not ch or a >= last_ch_end:
                add("Outro", a, b, 0.5, "instrumental after the vocals")
            else:
                add("Bridge", a, b, 0.5 + 0.3 * (1 - v), "instrumental interlude at body level")

    out.sort(key=lambda p: p["start_bar"])
    # 5. merge neighbours with the same (non-chorus) label
    merged: list[dict] = []
    for p in out:
        if merged and p["label"] == merged[-1]["label"] and p["label"] != "Chorus" \
                and p["start_bar"] == merged[-1]["end_bar"] \
                and (p["label"] in ("Intro", "Outro")
                     or p["end_bar"] - merged[-1]["start_bar"] <= max_merge):
            m = merged[-1]
            w0, w1 = m["end_bar"] - m["start_bar"], p["end_bar"] - p["start_bar"]
            m["confidence"] = (m["confidence"] * w0 + p["confidence"] * w1) / (w0 + w1)
            m["end_bar"], m["end_s"] = p["end_bar"], p["end_s"]
        else:
            merged.append(dict(p))
    if bar_confidence is not None and len(bar_confidence):
        bc = np.asarray(bar_confidence, float)
        for p in merged:
            seg = bc[p["start_bar"]:min(p["end_bar"], len(bc))]
            if len(seg):
                p["confidence"] *= 0.5 + 0.5 * float(seg.mean())
    for p in merged:
        p["confidence"] = round(float(p["confidence"]), 3)
    return merged


def phrases_from_record(record: dict, *, drum_db: np.ndarray | None = None,
                        bar_confidence: list | None = None) -> list[dict]:
    """``label_phrases`` on an ``analyze`` record (analysis.json)."""
    from .grid import Grid

    grid = Grid.from_json(record["grid"])
    b = record["bars"]
    return label_phrases(grid.bars, np.asarray(b["mix_db"]), np.asarray(b["vocal_active"]),
                         record["chorus"]["occurrences"], int(record["first_vocal_bar"]),
                         drum_db=drum_db, bar_confidence=bar_confidence or grid.bar_confidence,
                         chorus_info=record["chorus"], duration=record["source"]["duration_s"])


def phrase_cues(phrases: list[dict], max_hot: int = 8) -> dict:
    """DJ cue points from the phrases (Rekordbox/Lexicon-style auto cues).

    Hot cues (A..H, in time order, at most ``max_hot``): track start / first
    downbeat, first Verse, every Chorus, the first Down or Bridge, the first Up,
    Outro start. Memory cues: every phrase start. Mix-in = first downbeat of
    the track; mix-out = start of the Outro (else the last chorus end)."""
    hot = []

    def put(p, name):
        hot.append({"name": name, "time_s": round(p["start_s"], 4), "bar": p["start_bar"],
                    "label": p["label"], "colour": CUE_COLOURS.get(p["label"], "#ffffff")})

    if phrases:
        put(phrases[0], "Start")
    seen = set()
    n_ch = 0
    for p in phrases[1:]:
        lab = p["label"]
        if lab == "Chorus":
            n_ch += 1
            put(p, f"Chorus {n_ch}")
        elif lab in ("Verse", "Up", "Outro") and lab not in seen:
            put(p, lab)
            seen.add(lab)
        elif lab in ("Down", "Bridge") and "break" not in seen:
            put(p, lab)
            seen.add("break")
    hot.sort(key=lambda c: c["time_s"])
    if len(hot) > max_hot:                      # keep start, outro, choruses first
        prio = {"Start": 0, "Outro": 1}
        ranked = sorted(hot, key=lambda c: (prio.get(c["name"], 2 if c["label"] == "Chorus" else 3), c["time_s"]))
        hot = sorted(ranked[:max_hot], key=lambda c: c["time_s"])
    for i, c in enumerate(hot):
        c["slot"] = "ABCDEFGH"[i]
    memory = [{"name": p["label"], "time_s": round(p["start_s"], 4), "bar": p["start_bar"]} for p in phrases]
    outro = next((p for p in phrases if p["label"] == "Outro"), None)
    choruses = [p for p in phrases if p["label"] == "Chorus"]
    mix_out = outro["start_s"] if outro else (choruses[-1]["end_s"] if choruses else None)
    return {"hot": hot, "memory": memory,
            "mix_in_s": round(phrases[0]["start_s"], 4) if phrases else None,
            "mix_out_s": round(mix_out, 4) if mix_out is not None else None}


# ---------------------------------------------------------------- phrase lattice (DJAI-063)
LATTICE_PENALTY = {"even": 0.6, "odd": 0.9}   # cost of a 2/6/10/14-bar or an odd-length phrase


def phrase_lattice(strength, *, unit: int = 4, max_len: int = 16, penalty: dict = LATTICE_PENALTY) -> dict:
    """The song's phrase grid: boundaries (bar indices 0..n) that maximise the
    summed boundary evidence ``strength[b]`` (evidence for a phrase starting at
    bar b, b = 0..n) minus a penalty for every phrase whose length is not a
    multiple of ``unit`` bars (``even`` for 2-bar extensions, ``odd`` otherwise).

    Phrases are at most ``max_len`` bars; the first boundary may be any bar (a
    pickup / intro offset) and the last phrase may be cut by the song end, both
    free. With non-negative evidence the result is a ``unit``-bar lattice that
    only shifts phase where the evidence beats the penalty.
    Returns ``{"bars": [...], "shifts": [{bar, length}], "score"}``."""
    s = np.asarray(strength, float)
    n = len(s) - 1
    if n < 1:
        return {"bars": [0], "shifts": [], "score": 0.0}

    def pen(L):
        return 0.0 if L % unit == 0 else (penalty["even"] if L % 2 == 0 else penalty["odd"])

    best = np.full(n + 1, -np.inf)
    prev = np.full(n + 1, -1, int)
    for b in range(n + 1):
        best[b] = s[b]                                   # first boundary of the song (free head)
        for a in range(max(0, b - max_len), b):
            v = best[a] + s[b] - pen(b - a)
            if v > best[b] + 1e-12:
                best[b], prev[b] = v, a
    end = int(np.argmax(best))
    out = [end]
    while prev[out[-1]] >= 0:
        out.append(int(prev[out[-1]]))
    out.reverse()
    shifts = [{"bar": int(b), "length": int(b - a)} for a, b in zip(out, out[1:]) if (b - a) % unit]
    head = list(range(out[0] % unit, out[0], unit))                # extend at the song's ends
    tail = list(range(out[-1] + unit, n + 1, unit))
    out = head + out + tail
    return {"bars": [int(b) for b in out], "shifts": shifts, "score": round(float(best[end]), 3)}
