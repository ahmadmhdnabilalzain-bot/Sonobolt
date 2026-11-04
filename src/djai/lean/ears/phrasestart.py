"""Critic 7 -- phrase_start: does every entry start on the FIRST line of a section?

A cut can sit exactly on the downbeat and still be in the wrong phrase: the DJ
hears the song "start on the 2nd sentence" of the chorus. This critic reads the
song's own lyric lines and sections, in the song's time:

* sections: ``<track>/structure.json`` (labels, start bars), bar times from the
  track's grid (``analysis.json`` ``grid.bars``);
* lines: LRCLIB reference lines (``lyrics_ref.json``) aligned to the Whisper
  words (``asr_mvsep.json``, else ``asr.json``) with ``structure.align_lines``;
  without reference lyrics, ASR pause-split pseudo-lines (lower confidence);
* the chorus line list independently of the section labels: the most repeated
  line-class pattern (``structure.best_pattern``).

The deck's prepared timeline (DJ-edit segments ``src_start_bar``..; otherwise
the generated 8-bar intro then the song from ``cue_bar``) maps output time to
song time, so for each cut we know which song second plays first.

Findings:

* ``enters_mid_section`` -- the first line sung after an entry / DJ-edit join
  (lines from up to the carried pickup + 0.25 s before the cut count) is line
  k >= 2 of its section (structure), or line j >= 2 of a chorus occurrence
  (pattern; only when the skipped line is in the same structure section, as the
  pattern may span prechorus + chorus): the listener hears the song start
  mid-phrase. The carried pickup is the DJ-edit segment's ``pickup_s`` (else the
  join's pickup frames); a section's first line starts at the structure's
  ``first_word_s`` when it is within a bar of the Whisper onset. 0.7 (line 2) ..
  0.85 (line 3+) when the cut is into continuous singing (the skipped line
  ends < 1/2 bar before), 0.5 after a pause; confidence x0.6 when only
  ad-libs (<= 3 words / parenthesised) were skipped.
* ``chorus_copy_incomplete`` -- a DJ-edit chorus copy that starts after the
  chorus's first line or ends before its last line ends (a held last word may
  overrun the end bar by about a beat). 0.6 + 0.1 per
  missing line (max 0.85).
* ``incoming_vocal_in_overlap`` -- the incoming song already sings (beyond a
  pickup) before the handover: the transition is longer than its intro, its
  next section is in while the outgoing still plays.
* ``outgoing_into_next_section`` -- the outgoing song starts a new section's
  line during the overlap (the exit is past the section end): 0.4 at 1 bar
  before the handover -> 0.8 at 4 bars (+0.1 for a chorus); a pickup (< 1 bar)
  0.25. The DJ's "transition too long, the next chorus already came in".
* ``overlap_over_chorus`` -- the overlap covers more of the outgoing chorus
  than the DJ's rule allows. The rule: mix over the second half (last 8 bars)
  of a 16-bar chorus. Flagged when the overlap starts before the chorus's
  second half (song bars), or -- for a chorus of <= 8 bars -- covers it fully
  AND the next section is a chorus too (the hook is then only ever heard under
  the next song). 0.45.

Confidence: lines matched to ASR words 0.7, timed only from the LRC offset
0.5, ASR pseudo-lines 0.4; +0.1 when the chorus pattern agrees with the
structure's section. Limits: as good as the lyric alignment and the
structure's section labels; repeated hooks inside a verse can mislead the
pattern check.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from .. import SAMPLE_RATE
from .common import Finding, ramp

ALLOW_S = 0.25           # a line starting this much before the cut still counts as heard from its start
LOOKAHEAD_BARS = 8       # the first line must come within this many bars of the cut to be judged


def _load(p: Path):
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return None


def song(ctx, name: str) -> dict | None:
    """Lines, sections and grid of a track (cached on ctx), or None."""
    cache = ctx.__dict__.setdefault("_songs", {})
    if name in cache:
        return cache[name]
    cache[name] = None
    for q in ctx.track_dirs(name):
        st, an = _load(q / "structure.json"), _load(q / "analysis.json")
        if not st or not an or not (an.get("grid") or {}).get("bars"):
            continue
        asr = _load(q / "asr_mvsep.json") or _load(q / "asr.json") or {}
        words = asr.get("words") or []
        from ..lyrics_ref import reference_lines
        from ..structure import align_lines, best_pattern, line_classes, pseudo_lines
        ref = reference_lines(_load(q / "lyrics_ref.json"))
        if ref and words:
            lines, _ = align_lines(ref, words, (an.get("grid") or {}).get("duration"))
            src = "lrclib+asr"
        elif words:
            lines, src = pseudo_lines(words), "asr"
        else:
            continue
        lines = sorted((ln for ln in lines if ln.get("onset") is not None), key=lambda ln: ln["onset"])
        if not lines:
            continue
        bars = np.asarray(an["grid"]["bars"], float)
        secs = sorted(st.get("sections") or [], key=lambda s: s["start_bar"])
        bar_len = float(np.median(np.diff(bars))) if len(bars) > 1 else 2.0
        starts = [_bar_s(bars, s["start_bar"]) - 0.6 * bar_len for s in secs]
        for ln in lines:
            k = int(np.searchsorted(starts, ln["onset"], side="right")) - 1
            ln["section"] = k if k >= 0 else None
        for k in range(len(secs)):
            mine = [ln for ln in lines if ln["section"] == k]
            for i, ln in enumerate(mine):
                ln["pos"], ln["of"] = i + 1, len(mine)
            # the section's first line starts at the structure's first word (snapped to the
            # vocal onset): the Whisper line onset can be ~1 s early (a breath, a smeared
            # word start). Only when the two agree within a bar and the order is kept.
            fw = secs[k].get("first_word_s")
            if mine and fw is not None and abs(float(fw) - mine[0]["onset"]) <= bar_len:
                nxt = lines.index(mine[0]) + 1
                if nxt >= len(lines) or float(fw) < lines[nxt]["onset"]:
                    mine[0]["onset_asr"] = mine[0]["onset"]
                    mine[0]["onset"] = float(fw)
        cls = line_classes(lines)
        pat = best_pattern(cls)
        if pat:
            i = 0
            while i + len(pat) <= len(cls):
                if tuple(cls[i:i + len(pat)]) == pat:
                    for j in range(len(pat)):
                        lines[i + j]["chorus_pos"] = j + 1
                    i += len(pat)
                else:
                    i += 1
        for ln, c in zip(lines, cls):
            ln["cls"] = c
            ln["conf"] = 0.4 if src == "asr" else (0.7 if ln.get("source") == "asr" else 0.5)
        cache[name] = {"dir": str(q), "bars": bars, "sections": secs, "lines": lines, "source": src,
                       "pattern": list(pat) if pat else None, "bar_len": bar_len}
        break
    return cache[name]


def _bar_s(bars: np.ndarray, b: float) -> float:
    n = len(bars) - 1
    if b <= n:
        return float(np.interp(b, np.arange(len(bars)), bars))
    return float(bars[-1] + (b - n) * (bars[-1] - bars[-2]))


def _s_bar(bars: np.ndarray, t: float) -> float:
    if t <= bars[-1]:
        return float(np.interp(t, bars, np.arange(len(bars))))
    return float(len(bars) - 1 + (t - bars[-1]) / (bars[-1] - bars[-2]))


def segments(ctx, k: int) -> list[dict]:
    """Prepared-bar segments of deck k that play the song: [{p0, p1, s0}] (prepared bars
    p0..p1 play song bars from s0)."""
    t = ctx.timeline.decks[k]["track"]
    segs = ((t.get("djedit") or {}).get("plan") or {}).get("segments") or []
    out = [{"p0": float(s["out_start_bar"]), "p1": float(s["out_end_bar"]), "s0": float(s["src_start_bar"]),
            "kind": s.get("kind"), "seg": s} for s in segs if s.get("src_start_bar") is not None]
    if not segs and t.get("cue_bar") is not None:
        out = [{"p0": 8.0, "p1": 1e9, "s0": float(t["cue_bar"]), "kind": "song", "seg": {}}]
    return out


def out_to_song(ctx, k: int, t: float, sg: dict) -> float | None:
    pb = ctx.timeline.native_bar_at(k, t)
    for s in segments(ctx, k):
        if s["p0"] - 1e-6 <= pb < s["p1"]:
            return _bar_s(sg["bars"], s["s0"] + pb - s["p0"])
    return None


def song_to_out(ctx, k: int, ts: float, sg: dict, t_lo: float, t_hi: float) -> list[float]:
    """Output times (within [t_lo, t_hi]) at which deck k plays song second ``ts``."""
    sb = _s_bar(sg["bars"], ts)
    out = []
    for s in segments(ctx, k):
        pb = s["p0"] + sb - s["s0"]
        if s["p0"] - 1e-6 <= pb < s["p1"]:
            t = ctx.timeline.prepared_bar_time(k, pb)
            if t_lo <= t <= t_hi:
                out.append(t)
    return out


def _sec_name(sg, k) -> str:
    s = sg["sections"][k]
    return f"{s['label']} {int(s.get('index', 0)) + 1}"


def _pickup_s(ctx, j: dict, seg: dict | None = None) -> float:
    """Pickup carried before the cut: the DJ-edit segment's own ``pickup_s`` (the lead-in
    of its first word, kept even when the join's ``pickup_frames`` is 0, e.g. a pickup
    dropped as silent in the stem), else the join's / track's pickup frames."""
    if seg and seg.get("pickup_s") is not None:
        return float(seg["pickup_s"])
    jn = j.get("join") or {}
    fr = jn.get("pickup_frames")
    if fr is None and j["kind"] in ("intro->song",):
        fr = ctx.timeline.decks[j["deck_index"]]["track"].get("pickup_frames")
    return float(fr or 0) / SAMPLE_RATE


def critique(ctx) -> list[Finding]:
    tl = ctx.timeline
    out: list[Finding] = []
    ctx.phrase_measures = []
    have = {k: song(ctx, d["name"]) for k, d in enumerate(tl.decks)}
    missing = [d["name"] for k, d in enumerate(tl.decks) if have[k] is None]
    if missing:
        ctx.notes.append("phrase_start: no structure/lyrics for " + ", ".join(missing)
                         + " (pass the analysis dirs with --work)")
    # ---- entries: first line heard after each cut
    for j in tl.joins:
        if j["kind"] in ("song->outro", "handover"):
            continue
        k = j["deck_index"]
        sg = have.get(k)
        if sg is None:
            continue
        t = j["time_s"]
        T = out_to_song(ctx, k, t + 0.01, sg)
        if T is None:
            continue
        pb = tl.native_bar_at(k, t + 0.01)
        seg = next((s["seg"] for s in segments(ctx, k) if s["seg"] and s["p0"] - 1e-6 <= pb < s["p1"]), None)
        allow = _pickup_s(ctx, j, seg) + ALLOW_S
        heard = next((ln for ln in sg["lines"] if ln["onset"] >= T - allow), None)
        m = {"deck": j["deck"], "kind": j["kind"], "time_s": round(t, 3), "song_s": round(T, 2)}
        if heard is None or heard["onset"] > T + LOOKAHEAD_BARS * sg["bar_len"]:
            m["first_line"] = None
            ctx.phrase_measures.append(m)
            continue
        sec = heard.get("section")
        m["first_line"] = {"text": heard["text"], "song_onset_s": round(heard["onset"], 2),
                           "section": _sec_name(sg, sec) if sec is not None else None,
                           "line": heard.get("pos"), "of": heard.get("of"),
                           "chorus_line": heard.get("chorus_pos")}
        j.setdefault("measures", {})["first_line"] = m["first_line"]
        ctx.phrase_measures.append(m)
        pos, cpos = heard.get("pos") or 1, heard.get("chorus_pos")
        prev = sg["lines"][sg["lines"].index(heard) - 1] if sg["lines"].index(heard) > 0 else None
        # a chorus occurrence entered after its first line (the line before it, skipped, is in it).
        # The repetition pattern can span a prechorus + chorus: the skipped line only counts
        # when it is in the same structure section as the heard one.
        chorus_mid = bool(cpos and cpos >= 2 and prev is not None and prev.get("chorus_pos") == cpos - 1
                          and prev.get("section") is not None and prev.get("section") == sec)
        if pos >= 2 or chorus_mid:
            k_line = pos if pos >= 2 else cpos
            conf = heard["conf"] + (0.1 if (pos >= 2 and chorus_mid) else 0.0)
            sk = [ln for ln in sg["lines"] if ln.get("section") == sec and ln["onset"] < heard["onset"]]
            if sk and all(len(ln["tokens"]) <= 3 or ln["text"].strip().startswith("(") for ln in sk):
                conf *= 0.6          # only ad-libs / shouts skipped: the section may really start here
            gap = (heard["onset"] - (prev.get("end") or prev["onset"])) / sg["bar_len"] if prev else 9.0
            skipped = [ln["text"] for ln in sk][-3:]
            m["first_line"]["gap_before_bars"] = round(gap, 2)
            name = m["first_line"]["section"] or "its section"
            # cutting into continuous singing is worst; after a >= 1/2-bar pause it is a phrase start
            sev = (0.7 if k_line == 2 else 0.85) if gap < 0.5 else 0.5
            out.append(Finding(
                "phrase_start", "enters_mid_section", t, sev,
                f"{j['deck']} enters mid-section (line {k_line} of {name})",
                f"After this {'entry' if j.get('handover') else 'cut'} the first thing sung is line {k_line} of "
                f"{name} ('{heard['text']}'), not its first line"
                + (f" ('{skipped[0]}')" if skipped else "") + ": the song starts on the "
                f"{'second' if k_line == 2 else 'third or later'} sentence. Cue the block at the section's "
                "first line (its start bar, carrying the pickup).",
                {**m["first_line"], "skipped_lines": skipped, "lyrics": sg["source"],
                 "section_start_bar": sg["sections"][sec]["start_bar"] if sec is not None else None,
                 "song_cut_s": round(T, 2)},
                {"action": "move_cue_to_section_start", "param": "cue bar / djedit block src_start_bar",
                 "deck": j["deck"], "src_bar": sg["sections"][sec]["start_bar"] if sec is not None else None},
                {"deck": j["deck"], "join": j["kind"], "join_index": j.get("join_index"),
                 **({"seam": j["seam"]} if "seam" in j else {})}, confidence=min(conf, 0.9)))
    # ---- DJ-edit chorus copies: the whole chorus?
    for k, d in enumerate(tl.decks):
        sg = have.get(k)
        if sg is None:
            continue
        for s in segments(ctx, k):
            if s["kind"] != "chorus_copy":
                continue
            seg = s["seg"]
            a = _bar_s(sg["bars"], s["s0"])
            b = _bar_s(sg["bars"], s["s0"] + s["p1"] - s["p0"])
            secs = sg["sections"]
            ks = [i for i, x in enumerate(secs) if x["label"] == "chorus"
                  and abs(x["start_bar"] - s["s0"]) <= 2]
            if not ks:
                continue
            ci = ks[0]
            lines = [ln for ln in sg["lines"] if ln.get("section") == ci]
            allow = float(seg.get("pickup_s") or 0.0) + ALLOW_S
            late = [ln for ln in lines if ln["onset"] < a - allow]
            # the last word is often held past the bar line: up to ~1 beat overrun is fine
            hold = max(0.3, sg["bar_len"] / 4 + 0.05)
            early = [ln for ln in lines if ln["onset"] < b and (ln.get("end") or ln["onset"]) > b + hold
                     or ln["onset"] >= b]
            if late or early:
                miss = len(late) + len(early)
                t_out = tl.prepared_bar_time(k, s["p0"])
                out.append(Finding(
                    "phrase_start", "chorus_copy_incomplete", t_out, min(0.85, 0.6 + 0.1 * (miss - 1)),
                    f"Chorus copy in {d['name']} misses {miss} line(s) of {_sec_name(sg, ci)}",
                    ("The DJ-edit chorus copy " + ("starts after the chorus's first line" if late else "")
                     + (" and " if late and early else "") + ("ends before its last line is sung" if early else "")
                     + f": {len(lines) - miss} of {len(lines)} lines play. Copy the chorus from its first "
                     "line to the end of its last."),
                    {"chorus_lines": len(lines), "missing_start": [ln["text"] for ln in late],
                     "missing_end": [ln["text"] for ln in early], "copy_song_s": [round(a, 2), round(b, 2)],
                     "chorus_bars": [secs[ci]["start_bar"], secs[ci]["end_bar"]]},
                    {"action": "extend_chorus_copy", "param": "djedit chorus copy src bars",
                     "deck": d["name"], "src_bars": [secs[ci]["start_bar"], secs[ci]["end_bar"]]},
                    {"deck": d["name"], "segment": "chorus_copy"},
                    confidence=min(ln["conf"] for ln in lines) if lines else 0.5))
    # ---- transitions: who sings in the overlap
    for s in tl.seams:
        t0, t1 = s["overlap_start_s"], s["handover_s"]
        beat = tl.beat_s(t1)
        where = {"seam": s["index"], "out": s["out"], "in": s["in"]}
        name = f"transition {s['index'] + 1} ({s['out']} -> {s['in']})"
        sgi, sgo = have.get(s["in_index"]), have.get(s["out_index"])
        if sgi is not None:
            pk = float(tl.decks[s["in_index"]]["track"].get("pickup_frames") or 0) / SAMPLE_RATE
            early = []
            for ln in sgi["lines"]:
                for to in song_to_out(ctx, s["in_index"], ln["onset"], sgi, t0, t1 - pk - 0.5 * beat):
                    early.append((to, ln))
            if early:
                to, ln = min(early, key=lambda x: x[0])
                sec = _sec_name(sgi, ln["section"]) if ln.get("section") is not None else "a section"
                bars_early = (t1 - to) / tl.bar_len(int(tl.bar_at(t1)))
                out.append(Finding(
                    "phrase_start", "incoming_vocal_in_overlap", to, ramp(bars_early, 0.5, 4.0, 0.4, 0.8),
                    f"Next song already sings in {name}",
                    f"{s['in']}'s {sec} ('{ln['text']}') starts {bars_early:.1f} bars before the handover, "
                    "under the outgoing song: the transition is longer than the incoming intro. Shorten "
                    "the overlap or start the incoming deck later.",
                    {"line": ln["text"], "section": sec, "bars_before_handover": round(bars_early, 2),
                     "lines_in_overlap": len(early)},
                    {"action": "shorten_overlap", "param": "mix.plan(overlap) / incoming cue",
                     "bars": int(np.ceil(bars_early))}, where, confidence=ln["conf"]))
        if sgo is not None:
            sung = []
            for ln in sgo["lines"]:
                for to in song_to_out(ctx, s["out_index"], ln["onset"], sgo, t0, t1):
                    sung.append((to, ln))
            sung.sort(key=lambda x: x[0])
            T0 = out_to_song(ctx, s["out_index"], t0 + 0.01, sgo)
            first_sec = None
            if T0 is not None:
                kk = int(np.searchsorted([_bar_s(sgo["bars"], x["start_bar"]) - 0.6 * sgo["bar_len"]
                                          for x in sgo["sections"]], T0, side="right")) - 1
                first_sec = kk if kk >= 0 else None
            new = [(to, ln) for to, ln in sung if first_sec is not None and ln.get("section") is not None
                   and ln["section"] > first_sec]
            if new:
                to, ln = new[0]
                sec = _sec_name(sgo, ln["section"])
                nb = (t1 - to) / tl.bar_len(int(tl.bar_at(t1)))
                is_ch = sgo["sections"][ln["section"]]["label"] == "chorus"
                # a pickup into the next section (< 1 bar) is minor; a whole line or more is the
                # "transition too long, the next chorus already came in" complaint
                sev = 0.25 if nb < 1.0 else min(0.9, ramp(nb, 1.0, 4.0, 0.4, 0.8) + (0.1 if is_ch else 0.0))
                out.append(Finding(
                    "phrase_start", "outgoing_into_next_section", to, sev,
                    f"Outgoing song starts its {sec} inside {name}",
                    f"During the overlap {s['out']} already sings the first line of its {sec} "
                    f"('{ln['text']}') {nb:.1f} bars before the handover: the transition is too long, "
                    "the next section is in before the incoming song takes over. Exit at the section end.",
                    {"line": ln["text"], "section": sec, "bars_before_handover":
                     round((t1 - to) / tl.bar_len(int(tl.bar_at(t1))), 2)},
                    {"action": "exit_at_section_end", "param": "exit bar / overlap", "deck": s["out"]},
                    where, confidence=ln["conf"]))
            by_sec = {}
            for to, ln in sung:
                if ln.get("section") is not None and sgo["sections"][ln["section"]]["label"] == "chorus":
                    by_sec.setdefault(ln["section"], []).append(ln)
            os_bar = _s_bar(sgo["bars"], T0) if T0 is not None else None
            for sec_i, lns in by_sec.items():
                total = sum(1 for x in sgo["lines"] if x.get("section") == sec_i)
                cs = sgo["sections"][sec_i]
                c0, c1 = float(cs["start_bar"]), float(cs["end_bar"])
                L = c1 - c0
                nxt = sgo["sections"][sec_i + 1] if sec_i + 1 < len(sgo["sections"]) else None
                if os_bar is None or len(lns) < 2:
                    continue
                if L > 8.5:
                    planned = c0 + L / 2                       # the DJ mixes over the second half
                    over = os_bar < planned - 0.5
                else:
                    planned = c0
                    over = os_bar <= c0 + 0.5 and bool(nxt and nxt["label"] == "chorus")
                if over:
                    out.append(Finding(
                        "phrase_start", "overlap_over_chorus", t0, 0.45,
                        f"Transition runs over {s['out']}'s {_sec_name(sgo, sec_i)}",
                        f"The overlap starts at bar {os_bar - c0:.0f} of the outgoing {L:.0f}-bar "
                        f"{_sec_name(sgo, sec_i)} ({len(lns)} of {total} lines sung under the incoming "
                        "song): more than the planned "
                        + ("second half" if L > 8.5 else "chorus, and another chorus follows")
                        + ". Start the overlap at the chorus's second half (or shorten it).",
                        {"chorus_lines_in_overlap": len(lns), "chorus_lines": total,
                         "overlap_bars": s["overlap_bars"], "chorus_bars": [c0, c1],
                         "overlap_start_song_bar": round(os_bar, 2), "planned_from_bar": planned},
                        {"action": "shorten_overlap", "param": "mix.plan(overlap) / exit bar",
                         "bars": int(s["overlap_bars"] // 2)}, where,
                        confidence=min(x["conf"] for x in lns)))
    return out
