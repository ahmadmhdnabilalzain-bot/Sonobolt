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

The rules above are ``label_phrases``. The later engine for DJAI-491 is further down: ``audio_features`` ->
``analyze_phrases`` (change evidence -> phrases on the 4-bar lattice -> repeat groups -> names, mood, fills),
measured in docs/analysis/measurements/sections.md. It has not been compared with rekordbox.
"""
from __future__ import annotations

import numpy as np

from .grid import Grid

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


# ---------------------------------------------------------------- bar-lattice novelty and drops (PR-6, study 8.6)
LOW_COLLAPSE_DB = 9.0     # a bar is "low-energy" when its low band is this far under the track's loud level
DROP_RETURN_DB = 3.0      # ... and the low band is back within this of the loud level on the drop bar
BUILD_LENGTHS = (2, 4, 8, 16)   # builds are written in these bar counts; the start snaps up to one of them


def novelty_boundaries(bar_db, low_db, *, phrase_bars: int = 4, bias: float = 1.35, min_gap: int = 4,
                       thresh: float = 2.0) -> dict:
    """Section boundary candidates (bar indices) from level change, snapped to the bar lattice.

    Bar k scores the change of the next two bars against the previous two, as the sum of the absolute full-band and low-band dB change. The score is multiplied by
    ``bias`` on the song's 4-bar lattice (the phase ``k % phrase_bars`` whose scores sum highest), so a jump
    one bar off the lattice is pulled onto it by the stronger lattice neighbour. Peaks are taken greedily,
    strongest first, at least ``min_gap`` bars apart and at least ``thresh`` dB. A heuristic ranking, not a
    probability. Returns ``{"bars": [...], "phase": p, "score": {bar: score}}``."""
    mix = np.asarray(bar_db, float)
    low = np.asarray(low_db, float)
    n = len(mix)
    if n < 3:
        return {"bars": [], "phase": 0, "score": {}}
    low = np.maximum(low, float(np.percentile(low, 75)) - 12.0)   # below that the band is silent: its noise is no change
    raw = np.zeros(n)
    for k in range(2, n - 1):                   # both windows hold two bars; the ends are never boundaries
        a, b = k - 2, k + 2
        raw[k] = abs(mix[k:b].mean() - mix[a:k].mean()) + abs(low[k:b].mean() - low[a:k].mean())
    phase = int(np.argmax([raw[p::phrase_bars].sum() for p in range(phrase_bars)]))
    score = raw * np.where(np.arange(n) % phrase_bars == phase, bias, 1.0)
    picked: list[int] = []
    for k in np.argsort(-score, kind="stable"):
        k = int(k)
        if k < 1 or score[k] < thresh:
            continue
        if all(abs(k - p) >= min_gap for p in picked):
            picked.append(k)
    picked.sort()
    return {"bars": picked, "phase": phase, "score": {k: round(float(score[k]), 3) for k in picked}}


def _build_window(rise: np.ndarray, pre: int) -> int:
    """Length (bars, one of ``BUILD_LENGTHS``) of the build at the end of a ``pre``-bar low-energy stretch.
    ``rise`` is the riser/snare-roll feature of those bars; the build starts at the last bar still near its
    floor and the length snaps up to a customary 2/4/8/16."""
    lo, hi = float(rise.min()), float(rise.max())
    if hi - lo < 1e-9:
        return min(pre, BUILD_LENGTHS[0])
    near = np.flatnonzero(rise <= lo + 0.2 * (hi - lo))
    near = near[near < len(rise) - 1]
    raw = pre - (int(near[-1]) + 1 if len(near) else 0)       # bars after the last one still at the floor
    snapped = next((L for L in BUILD_LENGTHS if L >= raw), BUILD_LENGTHS[-1])
    return min(snapped, pre)


def find_drops(mix_db, low_db, high_db, hit_rate, phrase_lines, *, beats_per_bar: int = 4,
               max_pre: int = 16, min_pre: int = 2, long_pre: int = 4) -> list[dict]:
    """Drops of a (mostly instrumental) track: a bass-and-kick return after a low-energy build, on a phrase line.

    Rule (a stated heuristic, from the PR-6 spec and study 8.6; thresholds are first values, not tuned):
    * ``low_ref`` = 75th percentile of the low-band dB; a bar is *low-energy* when its low band is
      ``LOW_COLLAPSE_DB`` under it (kick and bass gone);
    * a drop at bar j needs >= ``min_pre`` low-energy bars right before it, the low band back within
      ``DROP_RETURN_DB`` of ``low_ref`` on bar j and still on bar j+1, and j on a phrase line (a return one bar
      off a line is pulled onto it; two or more bars off is not a drop);
    * build evidence in the low-energy stretch: *snare roll* (hits per beat in the last bar >= 2 and >= 1.5x
      the earlier bars) or *riser* (high band >= 4 dB above its earlier minimum). Without either the stretch
      must be >= ``long_pre`` bars, otherwise it is a dropout, not a build.
    The countdown starts eight beats before the drop (``countdown_start_bar``). Low-band return cannot tell kick
    from bass (three-band input); that is a stated limit. Returns
    ``[{bar, snapped_from, pre_bars, build_bars, riser, snare_roll, jump_db, countdown_start_bar, score, reason}]``."""
    mix, low, high = (np.asarray(a, float) for a in (mix_db, low_db, high_db))
    hits = np.asarray(hit_rate, float)
    n = len(low)
    if n < 4:
        return []
    ref = float(np.percentile(low, 75))
    collapsed = low <= ref - LOW_COLLAPSE_DB
    lines = sorted(int(b) for b in phrase_lines)
    out: list[dict] = []
    for j in range(min_pre, n):
        if collapsed[j] or low[j] < ref - DROP_RETURN_DB or not collapsed[j - 1]:
            continue
        if j + 1 < n and low[j + 1] < ref - DROP_RETURN_DB:
            continue                                   # a one-bar stab, not a returned groove
        pre = 0
        while pre < max_pre and j - pre - 1 >= 0 and collapsed[j - pre - 1]:
            pre += 1
        if pre < min_pre:
            continue
        near = [b for b in lines if abs(b - j) <= 1]
        if j not in lines:
            if not near:
                continue
            at = min(near, key=lambda b: (abs(b - j), b))
        else:
            at = j
        i0 = j - pre
        win = slice(i0, j)
        hr, hd = hits[win], high[win]
        roll = len(hr) >= 2 and hr[-1] >= 2.0 and hr[-1] >= 1.5 * float(hr[:-1].mean())
        riser = len(hd) >= 2 and hd[-1] - float(hd[:-1].min()) >= 4.0
        if not (roll or riser) and pre < long_pre:
            continue
        rise = np.zeros(pre)
        if pre >= 2:
            def norm(x):
                span = float(x.max() - x.min())
                return (x - x.min()) / span if span > 1e-9 else np.zeros_like(x)
            rise = np.maximum(norm(hr) if roll else np.zeros(pre), norm(hd) if riser else np.zeros(pre))
        build = _build_window(rise, pre) if (roll or riser) else 0
        jump = float(low[j] - low[j - 1])
        score = 0.45 + (0.2 if (roll or riser) else 0.0) + (0.1 if roll and riser else 0.0) \
            + (0.1 if pre >= long_pre else 0.0) + (0.1 if jump >= 2 * LOW_COLLAPSE_DB else 0.0)
        cd = max(0, at - int(np.ceil(8 / max(1, beats_per_bar))))
        evid = ("snare roll + riser" if roll and riser else "snare roll" if roll else "riser" if riser
                else f"no riser, {pre}-bar low-energy stretch")
        out.append({"bar": int(at), "snapped_from": int(j) if at != j else None, "pre_bars": int(pre),
                    "build_bars": int(build), "riser": bool(riser), "snare_roll": bool(roll),
                    "jump_db": round(jump, 1), "countdown_start_bar": int(cd), "score": round(min(score, 0.95), 2),
                    "reason": f"low band back +{jump:.0f} dB after {pre} low-energy bars ({evid}); heuristic"})
    return out


def phrase_mood(vocal_share: float, alternations: int, has_drop: bool, repeat_score: float) -> tuple[str, str]:
    """Track-level phrase vocabulary, the rekordbox idea (PSSI mood HIGH/MID/LOW), as a stated heuristic.

    * ``high`` (dance: Intro / Up / Down / Chorus / Outro): a drop was found, or little singing
      (``vocal_share`` < 0.25 of the bars) and >= 2 low-energy blocks of >= 4 bars inside the track;
    * ``mid``: sung (>= 0.25) with a repeated block (``repeat_score``, the share of bars in choruses, >= 0.25);
    * ``low``: everything else (a sung piece without much repetition).
    How rekordbox picks its mood is not known; this is not compared to it. Returns ``(mood, reason)``."""
    if has_drop:
        return "high", "a drop was found (bass and kick return after a low-energy build)"
    if vocal_share < 0.25 and alternations >= 2:
        return "high", f"{vocal_share:.0%} of bars sung and {alternations} low-energy blocks of >= 4 bars"
    if vocal_share >= 0.25 and repeat_score >= 0.25:
        return "mid", f"{vocal_share:.0%} of bars sung, {repeat_score:.0%} of bars in repeated chorus blocks"
    return "low", f"{vocal_share:.0%} of bars sung, {repeat_score:.0%} in repeated blocks, no drop"


# ---------------------------------------------------------------- per-bar features for the phrase engine (DJAI-491)
STEPS = 16                                   # rhythm pattern resolution per bar
BAND_EDGES_HZ = (150.0, 2500.0)
SILENT_DB = -80.0


def _stft_power(x: np.ndarray, n_fft: int, hop: int) -> np.ndarray:
    """Power spectrogram, frames x bins, frame i centred on sample i * hop."""
    y = np.pad(np.asarray(x, np.float32), (n_fft // 2, n_fft // 2))
    frames = np.lib.stride_tricks.sliding_window_view(y, n_fft)[::hop]
    win = np.hanning(n_fft).astype(np.float32)
    out = np.empty((len(frames), n_fft // 2 + 1), np.float32)
    for i in range(0, len(frames), 512):
        out[i:i + 512] = np.abs(np.fft.rfft(frames[i:i + 512] * win, axis=1)) ** 2
    return out


def _spans(values: np.ndarray, rate: float, edges: np.ndarray) -> np.ndarray:
    """Mean of ``values`` (frames at ``rate`` per second, first axis) between consecutive ``edges`` (seconds)."""
    values = np.asarray(values, float)
    m = len(values)
    out = np.zeros((len(edges) - 1,) + values.shape[1:])
    idx = np.clip(np.round(np.asarray(edges) * rate).astype(int), 0, m)
    for k in range(len(out)):
        a = min(idx[k], m - 1)
        out[k] = values[a:max(idx[k + 1], a + 1)].mean(axis=0)
    return out


def _sub_edges(bars: np.ndarray, per: int) -> np.ndarray:
    """Every bar cut into ``per`` equal parts: ``(n * per + 1,)`` times."""
    return np.append(np.concatenate([np.linspace(a, b, per + 1)[:-1] for a, b in zip(bars, bars[1:])]), bars[-1])


def rhythm_pattern(envelopes: np.ndarray, rate: float, bars: np.ndarray) -> np.ndarray:
    """``(n_bars, bands, STEPS)`` attack strength (summed envelope rise) on every sixteenth of every bar.
    ``envelopes`` is ``(frames, bands)`` amplitude at ``rate`` frames per second."""
    env = np.asarray(envelopes, float)
    rise = np.maximum(np.diff(env, axis=0, prepend=env[:1]), 0.0)
    total = np.vstack([np.zeros(env.shape[1]), np.cumsum(rise, axis=0)])
    edges = _sub_edges(np.asarray(bars, float), STEPS)
    # a sixteenth is centred on its grid position: an attack a few ms early still counts on its step
    half = 0.5 * np.median(np.diff(edges))
    idx = np.clip(np.round((edges - half) * rate).astype(int), 0, len(env))
    steps = total[idx[1:]] - total[idx[:-1]]
    return steps.reshape(len(bars) - 1, STEPS, env.shape[1]).transpose(0, 2, 1)


def _db(power) -> np.ndarray:
    return np.maximum(10 * np.log10(np.asarray(power, float) + 1e-12), SILENT_DB)


def audio_features(x: np.ndarray, rate: int, bars, *, beats_per_bar: int = 4, stems: dict | None = None) -> dict:
    """Per-bar features from audio: ``mix_db``/``low_db``/``mid_db``/``high_db``, a 16-step ``pattern`` per band,
    beat-wise ``chroma`` (n x 12*beats) and ``timbre`` (12 cepstral coefficients of 24 log-spaced bands).
    ``stems`` (name -> mono audio at ``rate``; ``vocals``, ``drums``, ``bass``, anything else) is optional and adds
    ``vocal`` (share of each bar with singing or talk), ``drums_db``, ``bass_db`` and ``music_db`` (all but vocals).
    ``bars`` are downbeat times (n + 1 values for n bars)."""
    x = np.asarray(x, np.float32)
    x = x.mean(axis=1) if x.ndim == 2 else x
    bars = np.asarray(bars, float)
    n = len(bars) - 1
    bpb = max(1, int(beats_per_bar))

    # rhythm and band levels: ~16 ms hop
    hop = max(1, int(round(rate * 0.016)))
    n_fft = 1 << int(np.ceil(np.log2(hop * 3)))
    p = _stft_power(x, n_fft, hop) / n_fft
    f = np.fft.rfftfreq(n_fft, 1.0 / rate)
    lo, hi = BAND_EDGES_HZ
    bands = np.stack([p[:, f < lo].sum(1), p[:, (f >= lo) & (f < hi)].sum(1), p[:, f >= hi].sum(1)], axis=1)
    fps = rate / hop
    level = _spans(bands, fps, bars)
    out = {"mix_db": _db(level.sum(1)), "low_db": _db(level[:, 0]), "mid_db": _db(level[:, 1]),
           "high_db": _db(level[:, 2]), "pattern": rhythm_pattern(np.sqrt(bands), fps, bars)}
    del p

    # harmony and timbre: ~64 ms hop, ~256 ms window
    hop = max(1, int(round(rate * 0.064)))
    n_fft = 1 << int(np.round(np.log2(rate * 0.256)))
    p = _stft_power(x, n_fft, hop) / n_fft
    f = np.fft.rfftfreq(n_fft, 1.0 / rate)
    fps = rate / hop
    use = (f >= 55.0) & (f <= 2100.0)
    pc = np.round(12 * np.log2(f[use] / 440.0) + 69).astype(int) % 12
    to_pc = np.zeros((len(pc), 12), np.float32)
    to_pc[np.arange(len(pc)), pc] = 1.0
    chroma = _spans(np.sqrt(p[:, use]) @ to_pc, fps, _sub_edges(bars, bpb))
    chroma /= np.linalg.norm(chroma, axis=1, keepdims=True) + 1e-9
    out["chroma"] = chroma.reshape(n, 12 * bpb)
    edges = np.geomspace(60.0, min(rate / 2.0, 8000.0), 26)
    bank = np.maximum(0.0, np.minimum((f[:, None] - edges[:-2]) / (edges[1:-1] - edges[:-2]),
                                      (edges[2:] - f[:, None]) / (edges[2:] - edges[1:-1]))).astype(np.float32)
    mel = _db(_spans(p @ bank, fps, bars))
    mel = np.maximum(mel, mel.max() - 60.0) if mel.size else mel
    k = np.arange(1, 13)[:, None] * (np.arange(24)[None, :] + 0.5)
    out["timbre"] = mel @ np.cos(np.pi * k / 24).T / 24.0

    if stems:
        rest = None
        for name, s in stems.items():
            if s is None:
                continue
            s = np.asarray(s, np.float32)
            s = s.mean(axis=1) if s.ndim == 2 else s
            db = _db(_spans(s.astype(float) ** 2, rate, bars))
            if name == "vocals":
                short = _db(_spans(s.astype(float) ** 2, rate, _sub_edges(bars, STEPS)))
                loud = float(np.percentile(short, 95))
                gate = max(loud - 25.0, -55.0)
                out["vocal"] = (short > gate).reshape(n, STEPS).mean(axis=1)
                continue
            if name in ("drums", "bass"):
                out[f"{name}_db"] = db
            power = 10 ** (db / 10)
            rest = power if rest is None else rest + power
        if rest is not None:
            out["music_db"] = _db(rest)
    return out


# ---------------------------------------------------------------- boundary evidence
def _window_change(v: np.ndarray, w: int, how: str) -> np.ndarray:
    """Change at every bar line k (0..n) between the ``w`` bars before and after it (fewer at the ends).

    ``abs``: mean absolute difference of the window means (levels, activity, timbre);
    ``cos``: 1 - cosine of the window means (rhythm pattern, chroma content);
    ``ssm``: checkerboard kernel on the bar self-similarity: similarity inside the two windows minus across them,
    so a chord loop that simply goes round scores near zero and a new block of material scores high."""
    n = len(v)
    out = np.zeros(n + 1)
    sim = None
    if how == "ssm":
        u = v / (np.linalg.norm(v, axis=1, keepdims=True) + 1e-9)
        sim = u @ u.T
    for k in range(1, n):
        a, b = slice(max(0, k - w), k), slice(k, min(n, k + w))
        if how == "ssm":
            inside = []
            for s in (a, b):
                m = sim[s, s]
                inside.append((m.sum() - np.trace(m)) / (m.size - len(m)) if len(m) > 1 else 1.0)
            out[k] = max(0.0, 0.5 * (inside[0] + inside[1]) - float(sim[a, b].mean()))
            continue
        ma, mb = v[a].mean(axis=0), v[b].mean(axis=0)
        if how == "abs":
            out[k] = float(np.mean(np.abs(ma - mb)))
        else:
            na, nb = np.linalg.norm(ma), np.linalg.norm(mb)
            out[k] = 1.0 - float(np.dot(ma, mb) / (na * nb)) if na > 1e-9 and nb > 1e-9 else float(na + nb > 1e-9)
    return out


def _levels(feat: dict) -> np.ndarray:
    lv = np.stack([np.asarray(feat[k], float) for k in ("mix_db", "low_db", "mid_db", "high_db")], axis=1)
    return np.maximum(lv, lv.max(axis=0, keepdims=True) - 36.0)      # deep silence is not extra "change"


def _pattern_vec(feat: dict) -> np.ndarray:
    pat = np.asarray(feat["pattern"], float)
    scale = np.percentile(pat.sum(axis=2), 90, axis=0) + 1e-9
    return (pat / scale[None, :, None]).reshape(len(pat), -1)


def change_features(feat: dict) -> dict:
    """Named change curves at every bar line 0..n (0 and n are zero). Each is scaled by its own 92nd percentile in
    the song (with a floor, so a song that never changes stays near zero) and clipped at 2."""
    lv, pat = _levels(feat), _pattern_vec(feat)
    raw = {"level1": (_window_change(lv, 1, "abs"), 3.0), "level4": (_window_change(lv, 4, "abs"), 3.0),
           "low2": (_window_change(lv[:, 1:2], 2, "abs"), 6.0),
           "rhythm2": (_window_change(pat, 2, "cos"), 0.12), "rhythm4": (_window_change(pat, 4, "cos"), 0.12),
           "density2": (_window_change(pat.reshape(len(pat), -1, STEPS).sum(axis=2), 2, "abs"), 0.25)}
    if feat.get("chroma") is not None:
        ch = np.asarray(feat["chroma"], float)
        bar12 = ch.reshape(len(ch), -1, 12).mean(axis=1)
        raw["harmony4"] = (_window_change(ch, 4, "ssm"), 0.08)
        raw["harmony8"] = (_window_change(bar12, 8, "cos"), 0.04)
    if feat.get("timbre") is not None:
        t = np.asarray(feat["timbre"], float)
        t = t / (t.std(axis=0, keepdims=True) + 0.5)
        raw["timbre1"] = (_window_change(t, 1, "abs"), 0.6)
        raw["timbre4"] = (_window_change(t, 4, "abs"), 0.6)
    for name, floor, key in (("vocal2", 0.35, "vocal"), ("bass2", 8.0, "bass_db"), ("drums2", 8.0, "drums_db")):
        if feat.get(key) is not None:
            v = np.asarray(feat[key], float)[:, None]
            if key != "vocal":
                v = np.maximum(v, v.max() - 36.0)
            raw[name] = (_window_change(v, 2, "abs"), floor)
    out = {}
    for name, (c, floor) in raw.items():
        ref = max(float(np.percentile(c[1:-1], 92)) if len(c) > 2 else 0.0, floor)
        out[name] = np.clip(c / ref, 0.0, 2.0)
    return out


def _sharp(c: np.ndarray) -> np.ndarray:
    """How far each value stands above its larger neighbour (locates a change to the bar)."""
    left = np.concatenate([[0.0], c[:-1]])
    right = np.concatenate([c[1:], [0.0]])
    return np.maximum(c - np.maximum(left, right), 0.0)


def boundary_design(feat: dict) -> tuple[list[str], np.ndarray]:
    """Feature matrix ``(n + 1, f)`` the boundary weights apply to: every change curve and its peak sharpness."""
    ch = change_features(feat)
    names = list(ch)
    cols = [ch[k] for k in names] + [_sharp(ch[k]) for k in names]
    return names + [f"{k}_peak" for k in names], np.stack(cols, axis=1)


# ---------------------------------------------------------------- segmentation on the phrase lattice
MIN_PHRASE, MAX_PHRASE = 2, 16
LENGTH_COST = {4: 0.0, 8: 0.0, 16: 0.0, 12: 0.0, 2: 1.0, 6: 0.5, 10: 0.5, 14: 0.5}   # any other length: ODD_COST
ODD_COST = 1.5


def segment_bars(evidence, *, forced=(), max_len: int = MAX_PHRASE, min_len: int = MIN_PHRASE,
                 cost_scale: float = 1.0) -> list[int]:
    """Boundaries ``[0, ..., n]`` maximising the summed ``evidence`` (log-odds at bar lines 0..n; positive means
    "more likely a boundary than not") minus ``cost_scale`` x the length cost of every phrase. Phrases of 4, 8, 12
    and 16 bars are free, other even lengths cost a little and odd ones more, so a line is only placed off the
    4-bar lattice when the change there is clear. ``forced`` bar lines are always boundaries."""
    s = np.asarray(evidence, float)
    n = len(s) - 1
    if n < 1:
        return [0]
    fixed = sorted({int(b) for b in forced if 0 < int(b) < n} | {0, n})
    out = [0]
    for lo, hi in zip(fixed, fixed[1:]):
        best = {lo: 0.0}
        prev: dict[int, int] = {}
        for b in range(lo + 1, hi + 1):
            gain = s[b] if b < hi else 0.0
            top = None
            for a in range(max(lo, b - max_len), b):
                length = b - a
                if a not in best or (length < min_len and hi - lo >= min_len):
                    continue
                cost = LENGTH_COST.get(length, ODD_COST) * cost_scale
                if a == 0 or b == n:
                    cost *= 0.5                      # a pickup at the start and a cut ending are ordinary
                v = best[a] + gain - cost
                if top is None or v > top:
                    top, prev[b] = v, a
            if top is not None:
                best[b] = top
        cuts = [hi]
        while cuts[-1] != lo and cuts[-1] in prev:
            cuts.append(prev[cuts[-1]])
        out += sorted(cuts)[1:] if cuts[-1] == lo else [hi]
    return sorted(set(out))


def lattice_phase(evidence, unit: int = 4) -> int:
    """The bar (mod ``unit``) on which the song's phrase lines fall, from the positive evidence."""
    s = np.maximum(np.asarray(evidence, float), 0.0)
    return int(np.argmax([s[p::unit].sum() for p in range(unit)])) if len(s) else 0


def boundary_evidence(feat: dict, *, phase_bonus: float | None = None) -> tuple[np.ndarray, int]:
    """``(log-odds at bar lines 0..n, 4-bar phase)``. Weights are fitted on the AAM development songs (synthetic,
    CC BY 4.0, doi 10.5281/zenodo.5794629); one set for audio features, one for level and rhythm only."""
    names, x = boundary_design(feat)
    model = BOUNDARY_WEIGHTS["audio" if feat.get("chroma") is not None else "bands"]
    w = model["weights"]
    z = model["bias"] + sum((x[:, i] * w.get(k, 0.0) for i, k in enumerate(names)), np.zeros(len(x)))
    for k in ("vocal2", "bass2", "drums2", "vocal2_peak", "bass2_peak", "drums2_peak"):   # stems, not fitted
        if k in names:
            z = z + STEM_WEIGHT * x[:, names.index(k)]
    z[0] = z[-1] = 0.0
    n = len(z) - 1
    odds = z - model["threshold"]
    phase = lattice_phase(np.where(np.arange(n + 1) % n == 0, 0.0, odds + 1.5)) if n else 0
    bonus = model["phase_bonus"] if phase_bonus is None else phase_bonus
    k = np.arange(n + 1)
    odds = odds + bonus * (((k - phase) % 4 == 0).astype(float) - 0.25)
    odds[0] = odds[-1] = 0.0
    return odds, phase


STEM_WEIGHT = 0.6                              # per stem change curve: chosen by hand, no open stem data was used
BOUNDARY_WEIGHTS: dict = {
    "audio": {"weights": {"level1": 1.443, "rhythm2": 1.489, "density2": 1.134, "timbre1": 1.235, "level1_peak":
        0.918, "rhythm2_peak": 2.352, "rhythm4_peak": 1.648, "density2_peak": 0.643, "timbre1_peak": 0.613}, "bias":
        -6.124, "threshold": -1.0, "phase_bonus": 0.6, "cost": 1.0},
    "bands": {"weights": {"level1": 1.895, "rhythm2": 1.526, "rhythm4": 0.157, "density2": 0.826, "level1_peak":
        1.017, "rhythm2_peak": 1.763, "rhythm4_peak": 1.501}, "bias": -5.284, "threshold": -1.5, "phase_bonus": 0.3,
        "cost": 1.5},
}


# ---------------------------------------------------------------- repeats, fills, mood, labels
MIN_PULSE = 0.35              # rhythm similarity to the song's beat under which a bar has no steady beat yet
FILL_CHANGE = 0.45            # share of a beat's attacks that differ from the bars before it, for a fill
GROUP_THRESHOLD = {"audio": 0.55, "bands": 0.4}
LYRIC_NAMES = {"verse": "Verse", "chorus": "Chorus", "postchorus": "Chorus", "post_chorus": "Chorus",
               "prechorus": "Up", "pre_chorus": "Up", "bridge": "Bridge", "intro": "Intro", "outro": "Outro"}
MIN_LYRIC_CONFIDENCE = 0.45


def group_phrases(feat: dict, bounds: list[int], threshold: float | None = None) -> list[int]:
    """A repeat id per phrase ``bounds[i]..bounds[i+1]`` (ids in order of first appearance): phrases whose
    harmony, timbre, level and rhythm are close enough (average linkage). With audio features the chord loop and
    the instrument colour decide; without them only band levels and rhythm can."""
    kind = "audio" if feat.get("chroma") is not None else "bands"
    lv, pat = _levels(feat), _pattern_vec(feat)
    spans = list(zip(bounds, bounds[1:]))
    n = len(spans)
    if not n:
        return []

    def mean(v):
        return np.stack([v[a:b].mean(axis=0) for a, b in spans])

    def unit(v):
        return v / (np.linalg.norm(v, axis=1, keepdims=True) + 1e-9)

    level = mean(lv)
    rhythm = unit(mean(pat))
    d = np.abs(level[:, None] - level[None]).mean(axis=2) / 6.0 + (1.0 - rhythm @ rhythm.T) / 0.3
    if kind == "audio":
        ch = np.asarray(feat["chroma"], float)
        chroma = mean(ch.reshape(len(ch), -1, 12).mean(axis=1))
        chroma = unit(chroma - chroma.mean(axis=1, keepdims=True))
        t = np.asarray(feat["timbre"], float)
        timbre = mean(t / (t.std(axis=0, keepdims=True) + 0.5))
        d = 0.5 * d + (1.0 - chroma @ chroma.T) / 0.5 + np.abs(timbre[:, None] - timbre[None]).mean(axis=2) / 0.6
        d = d / 2.0
    else:
        d = d / 1.5
    limit = GROUP_THRESHOLD[kind] if threshold is None else threshold
    members = [[i] for i in range(n)]
    while len(members) > 1:
        best = min(((float(d[np.ix_(a, b)].mean()), i, j) for i, a in enumerate(members)
                    for j, b in enumerate(members) if i < j))
        if best[0] > limit:
            break
        _, i, j = best
        members[i] += members.pop(j)
    ids = [0] * n
    for g, m in enumerate(sorted(members, key=min)):
        for i in m:
            ids[i] = g
    return ids


def pattern_fill(pattern, end_bar: int, beats_per_bar: int = 4) -> dict | None:
    """The drum break at the end of the phrase that ends before ``end_bar``: the beats from which the last bar stops
    playing the pattern of the (up to three) bars before it, to its end. ``fill`` when attacks are added or moved,
    ``break`` when they fall away. Needs a steady pattern before it (else nothing can be called a change).
    Returns ``{bar, start_beat, beats, kind, score}`` (``start_beat`` 0-based in ``bar``) or None; heuristic."""
    pat = np.asarray(pattern, float)
    last = end_bar - 1
    if last < 2 or last >= len(pat) or STEPS % beats_per_bar:
        return None
    scale = np.percentile(pat.sum(axis=2), 90, axis=0) / STEPS + 1e-9
    prev = pat[max(0, last - 3):last] / scale[None, :, None]
    base = np.median(prev, axis=0)
    cur = pat[last] / scale[:, None]
    size = STEPS // beats_per_bar
    typical = float(base.sum()) / beats_per_bar
    if typical < 1.0:
        return None

    def change(v):
        return np.array([np.abs(v[:, b * size:(b + 1) * size] - base[:, b * size:(b + 1) * size]).sum()
                         / max(typical, float(v[:, b * size:(b + 1) * size].sum())) for b in range(beats_per_bar)])

    own = change(cur)
    usual = np.max([change(v) for v in prev], axis=0)
    hit = (own >= FILL_CHANGE) & (own >= 1.5 * usual)
    if not hit[-1]:
        return None
    start = beats_per_bar - 1
    while start > 0 and hit[start - 1]:
        start -= 1
    attacks = float(cur[:, start * size:].sum()) / max(1e-9, float(base[:, start * size:].sum()))
    score = min(0.9, 0.35 + 0.4 * float(own[start:].mean()))
    return {"bar": int(last), "start_beat": int(start), "beats": int(beats_per_bar - start),
            "kind": "break" if attacks < 0.6 else "fill", "score": round(score, 2)}


def _four_on_floor(pattern, beats_per_bar: int) -> float:
    """Share of bars with a low-band attack on every beat and little between them."""
    low = np.asarray(pattern, float)[:, 0, :]
    if STEPS % beats_per_bar:
        return 0.0
    size = STEPS // beats_per_bar
    on = low[:, ::size]
    ref = np.percentile(low.max(axis=1), 75) + 1e-9
    steady = (on >= 0.35 * ref).all(axis=1) & (on.sum(axis=1) >= 0.45 * (low.sum(axis=1) + 1e-9))
    return float(steady.mean()) if len(low) else 0.0


def pulse_per_bar(feat: dict) -> np.ndarray:
    """How much each bar's rhythm is the song's own beat (cosine with the median pattern of the fuller half of the
    bars). Speech, a film scene or a free opening over an extrapolated grid scores low."""
    pat = _pattern_vec(feat)
    mix = np.asarray(feat["mix_db"], float)
    ref = np.median(pat[mix >= np.median(mix)], axis=0)
    norm = np.linalg.norm(pat, axis=1) * np.linalg.norm(ref)
    return (pat @ ref) / (norm + 1e-9)


def analyze_phrases(feat: dict, *, bars=None, beats_per_bar: int = 4, lyrics_sections: list | None = None,
                    verse1_bar: int | None = None, vocals_present: bool | None = None, forced=(),
                    downbeats=None) -> dict:
    """Phrases of one song in the rekordbox names, from per-bar features (``audio_features``, or levels and
    ``pattern`` alone).

    ``lyrics_sections`` (``{label, start_bar, end_bar, confidence}``, e.g. ``song_map(...)["sections"]``) wins over
    energy wherever its confidence is at least ``MIN_LYRIC_CONFIDENCE``; ``verse1_bar`` makes everything before it
    that is not itself a chorus an Intro (a film scene or talk is never a Verse). ``vocals_present`` False states
    that the song has no singing; None means unknown (then taken from ``feat['vocal']`` when stems were given).
    ``downbeats`` gives the beat index of every bar line (default ``bar * beats_per_bar``).

    Returns ``{"phrases": [...], "mood", "mood_reason", "phase", "boundaries"}``; each phrase has ``label``,
    ``start_bar``, ``start_beat``, ``end_bar``, ``end_beat``, ``bars``, ``score`` (heuristic ranking, not a
    probability), ``reason``, ``uncertain``, ``sung`` (True / False / None unknown), ``repeat_id`` and, when the
    drums break before the next phrase, ``fill`` (``bar``, ``start_beat``, ``beats``, ``kind``, ``score``)."""
    mix = np.asarray(feat["mix_db"], float)
    n = len(mix)
    if n < 1:
        return {"phrases": [], "mood": "low", "mood_reason": "no bars", "phase": 0, "boundaries": [0]}
    beat_of = (lambda k: int(downbeats[k])) if downbeats is not None else (lambda k: int(k * beats_per_bar))

    lyr = []
    for s in lyrics_sections or []:
        a, b = max(0, int(s["start_bar"])), min(n, int(s["end_bar"]))
        name = LYRIC_NAMES.get(str(s.get("label")))
        if name and b > a and float(s.get("confidence", 1.0) or 0.0) >= MIN_LYRIC_CONFIDENCE:
            lyr.append((a, b, name))
    vocal = None if feat.get("vocal") is None else np.asarray(feat["vocal"], float)
    if vocals_present is None:
        if any(name in ("Verse", "Chorus") for _, _, name in lyr) or verse1_bar is not None:
            vocals_present = True
        elif vocal is not None:
            vocals_present = bool((vocal >= 0.25).sum() >= 4)

    pulse = pulse_per_bar(feat)
    music = 0
    steady = pulse >= MIN_PULSE
    while music < n - 1 and not (steady[music] and steady[music + 1]):
        music += 1
    if music >= n - 1:
        music = 0                                        # no beat anywhere: not an opening scene
    must = {int(b) for b in forced} | {a for a, _, _ in lyr} | {b for _, b, _ in lyr}
    if feat.get("music_db") is not None:                 # stems say exactly where anything but a voice begins
        md = np.asarray(feat["music_db"], float)
        first = int(np.argmax(md >= float(np.percentile(md, 95)) - 30.0))
        if first >= 2 and vocal is not None and float(vocal[:first].mean()) >= 0.25:
            music = first
    if music >= 2 and vocal is not None and float(vocal[:music].mean()) >= 0.25:
        must.add(music)                                  # a voice before the beat: cut where the music starts
    if verse1_bar is not None:
        must.add(int(verse1_bar))

    odds, phase = boundary_evidence(feat)
    kind = "audio" if feat.get("chroma") is not None else "bands"
    bounds = segment_bars(odds, forced=must, cost_scale=BOUNDARY_WEIGHTS[kind]["cost"])
    ids = group_phrases(feat, bounds)
    spans = list(zip(bounds, bounds[1:]))

    low = np.asarray(feat["low_db"], float)
    low_ref = float(np.percentile(low, 75))
    body = float(np.median(mix[low > low_ref - LOW_COLLAPSE_DB])) if (low > low_ref - LOW_COLLAPSE_DB).any() \
        else float(np.median(mix))
    pat = np.asarray(feat["pattern"], float)
    density = pat[:, 1:, :].sum(axis=(1, 2))
    full_density = float(np.percentile(density, 75)) + 1e-9
    stats = []
    for a, b in spans:
        e = b - 1 if b - a > 3 else b                     # the last bar may hold a fill: it is not the trend
        h = max(a + 1, (a + e) // 2)
        stats.append({
            "level": float(mix[a:b].mean()), "low": float(low[a:b].mean()),
            "rise": float(mix[h:e].mean() - mix[a:h].mean()) if e > h else 0.0,
            "busier": float((density[h:e].mean() - density[a:h].mean()) / full_density) if e > h else 0.0,
            "pulse": float(pulse[a:b].mean()),
            "vocal": None if vocal is None else float(vocal[a:b].mean())})
    for s in stats:
        s["down"] = s["low"] <= low_ref - LOW_COLLAPSE_DB or s["level"] <= body - 4.0
        s["full"] = not s["down"] and s["level"] >= body - 1.0

    floor = _four_on_floor(pat, beats_per_bar)
    share = 0.0 if vocals_present is False else (float((vocal >= 0.25).mean()) if vocal is not None else None)
    if share is None:
        share = float(sum(b - a for a, b, name in lyr if name in ("Verse", "Chorus", "Bridge")) / n) if lyr \
            else 1.0 if vocals_present else 0.0
    count = {g: ids.count(g) for g in set(ids)}
    repeated = sum(b - a for (a, b), g in zip(spans, ids) if count[g] >= 2) / n
    downs = sum(1 for i, s in enumerate(stats) if s["down"] and 0 < i < len(spans) - 1 and spans[i][1] - spans[i][0] >= 4)
    drop = any(stats[i]["full"] and stats[i - 1]["down"] and stats[i]["low"] - stats[i - 1]["low"] >= LOW_COLLAPSE_DB
               and stats[i - 1]["rise"] >= 1.0 for i in range(1, len(spans)))
    if floor >= (0.6 if vocals_present is False else 0.9) and share < 0.25:     # unknown singing: be sure
        mood, mood_reason = "high", f"kick on every beat in {floor:.0%} of bars, little or no singing known"
    elif drop and share < 0.5:
        mood, mood_reason = "high", "a drop: the bass returns after a rising passage without it"
    else:
        mood, mood_reason = phrase_mood(share, downs, False, repeated)
    if mood == "low" and share < 0.25:
        mood_reason = "little or no singing known, no drop and no steady four-on-floor kick"

    # a sung or mid-tempo song has quiet verses; only a dance track calls a merely quieter phrase a breakdown
    quiet_db = 4.0 if mood == "high" else 8.0
    loud = float(np.percentile(mix, 80))
    for s in stats:
        s["down"] = s["low"] <= low_ref - LOW_COLLAPSE_DB or s["level"] <= body - quiet_db
        s["full"] = not s["down"] and s["level"] >= (loud - 1.5 if mood == "high" else body - 1.0)

    # the fullest repeated group is the chorus candidate
    groups = {g: float(np.mean([stats[i]["level"] for i, x in enumerate(ids) if x == g and 0 < i < len(ids) - 1] or
                               [-120.0])) for g in count}
    cands = [g for g in count if sum(1 for i, x in enumerate(ids) if x == g and 0 < i < len(ids) - 1) >= 2]
    chorus_group = max(cands, key=lambda g: groups[g]) if cands else None
    if chorus_group is not None and groups[chorus_group] < body - 0.5:
        chorus_group = None

    def covered(a, b):
        best, ov = None, 0
        for x, y, name in lyr:
            o = min(b, y) - max(a, x)
            if o > ov:
                best, ov = name, o
        return best if ov * 2 >= b - a else None

    last = len(spans) - 1
    labels: list[list] = []
    for i, ((a, b), s) in enumerate(zip(spans, stats)):
        unsure: list[str] = []
        score = 0.5
        sung = False if vocals_present is False else None if s["vocal"] is None else s["vocal"] >= 0.25
        next_full = i < last and stats[i + 1]["full"]
        rising = s["rise"] >= 1.5 or s["busier"] >= 0.25
        next_full = i < last and stats[i + 1]["full"]
        rising = s["rise"] >= 1.5 or s["busier"] >= 0.25
        opening = bool(labels) and labels[-1][0] == "Intro" and not (next_full and rising) \
            and (s["down"] or (b - a < 4 and not s["full"])) and (vocals_present is not True or sung is False)
        if i == 0 or (music >= 2 and b <= music) or opening:
            label, why, score = "Intro", "start of the track", 0.8
            if music >= 2 and b <= music:
                why = "no steady beat yet: talk, a scene or a free opening before the music"
                if s["vocal"] is not None and s["vocal"] >= 0.25:
                    sung, score = None, 0.6
                    unsure.append("a voice before the music: not taken for a verse")
        elif i == last and n > 8:
            label, why = "Outro", "end of the track"
            score = 0.8 if s["level"] <= body - 2.0 or s["rise"] <= -1.0 else 0.55
            if s["full"] and b - a >= 8:
                unsure.append("the track ends at full level")
        elif s["down"]:
            if next_full and rising:
                label, why, score = "Up", "quiet or bass-less and rising into a full phrase", 0.6
            elif all(t["down"] or t["level"] <= body - 2.0 for t in stats[i:]):
                label, why, score = "Outro", "the level falls and does not come back", 0.55
            else:
                label, why, score = "Down", "bass or level taken out", 0.65
        elif next_full and rising and b - a <= 8 and s["level"] <= stats[i + 1]["level"] - 1.0:
            label, why, score = "Up", "builds into a fuller phrase", 0.55
        elif mood == "high":
            if s["full"]:
                label, why, score = "Chorus", "full phrase of a dance track (drop); no singing claimed", 0.6
            else:
                label, why, score = "Down", "thinner than the full phrases", 0.45
                unsure.append("neither full nor clearly broken down")
        elif ids[i] == chorus_group and s["level"] >= groups[chorus_group] - 2.0:
            if vocals_present:
                label, why, score = "Chorus", "the fullest music that comes back", 0.6
                if sung is False:
                    unsure.append("no singing heard in this repeat")
            else:
                label, why, score = "Verse", "the fullest music that comes back; no singing established", 0.4
                unsure.append("no chorus is claimed without singing")
        elif count[ids[i]] >= 2 and ids[i] != chorus_group:
            label, why, score = "Verse", "music that comes back, not the fullest", 0.5
        elif any(x[0] == "Chorus" for x in labels) or i > last * 0.55:
            label, why, score = "Bridge", "appears once, late in the song", 0.45
        else:
            label, why, score = "Verse", "appears once, before any repeat", 0.35
            unsure.append("heard once only")

        named = covered(a, b)
        if named is None and verse1_bar is not None and b <= int(verse1_bar) and label in ("Verse", "Chorus"):
            named, label, why, score = None, "Intro", "before the first verse of the lyrics", 0.7
            sung = None
        if named is not None:
            if named != label and {named, label} != {"Up", "Verse"} and not (mood == "high" and label == "Chorus"):
                unsure.append(f"lyrics say {named}, the music alone says {label}")
            label, why, score = named, "lyric repetition" + (f"; {why}" if named == label else ""), 0.75
            if named in ("Verse", "Chorus", "Bridge"):
                sung = True
        elif label == "Verse" and verse1_bar is not None and b <= int(verse1_bar):
            label, why, score, sung = "Intro", "before the first verse of the lyrics", 0.7, None
        labels.append([label, why, score, unsure, sung])

    out = []
    for i, ((a, b), (label, why, score, unsure, sung)) in enumerate(zip(spans, labels)):
        line = 1.0 / (1.0 + float(np.exp(-odds[a]))) if 0 < a < n else 1.0
        if a and a not in must and line < 0.2:
            unsure = unsure + ["weak change at its first bar: placed by phrase length"]
        p = {"label": label, "start_bar": int(a), "start_beat": beat_of(a), "end_bar": int(b),
             "end_beat": beat_of(b), "bars": int(b - a), "score": round(float(min(0.95, score * (0.7 + 0.3 * line))), 3),
             "reason": why + ("; " + "; ".join(unsure) if unsure else ""), "uncertain": bool(unsure),
             "sung": None if sung is None else bool(sung), "repeat_id": int(ids[i])}
        if b < n:
            fill = pattern_fill(pat, b, beats_per_bar)
            if fill:
                p["fill"] = fill
        out.append(p)
    return {"phrases": out, "mood": mood, "mood_reason": mood_reason, "phase": int(phase), "boundaries": bounds}
