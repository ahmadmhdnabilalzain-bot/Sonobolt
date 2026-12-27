"""After the sections exist: level and breakdown rules, cue picks and the self-check summary."""
from __future__ import annotations

from collections import Counter

import numpy as np

from ..lyrics import drop_hallucinations
from .bars import PICKUP_BEATS, _beat

VOCAL_VERSE_MIN_BARS = 8
QUIET_DB = 10.0           # a bar this far below the song body (median mix level) is quiet
SILENT_DB = 15.0          # ... this far below is near-silence (sparse stomp / a cappella / fade)
LYRIC_LABELS = ("verse", "chorus", "prechorus", "bridge", "postchorus")
BREAKDOWN_DRUMS_DB = 10.0  # chorus lines over drums this far below the song's choruses are a breakdown ...
BREAKDOWN_MIN_BARS = 4     # ... for at least this long, with a full chorus left after them


def pick_cues(sections: list[dict]) -> tuple[dict | None, list[dict], dict | None]:
    verse1 = next((s for s in sections if s["label"] == "verse" and not (s.get("qa") or {}).get("quiet")),
                  None) or next((s for s in sections if s["label"] == "verse"), None)
    choruses = [s for s in sections if s["label"] == "chorus"]
    mix = None
    heads = [c for c in choruses if c.get("split_of") is None]          # not the tail of a split chorus
    heads = [c for c in heads if not (c.get("qa") or {}).get("quiet")] or heads
    heads = heads or choruses
    full = [c for c in heads if c["end_bar"] - c["start_bar"] >= 8] or heads   # full choruses first
    if verse1 is not None:
        after = [c for c in heads if c["start_bar"] > verse1["start_bar"]]
        # the chorus after verse 1: a full (>= 8 bar) one among the next two, else the first one of
        # >= 4 bars (DJAI-077b: 4-bar choruses are real - 25, 27 - not a reason to jump to the last)
        mix = next((c for c in after[:2] if c["end_bar"] - c["start_bar"] >= 8), None) or \
            next((c for c in after if c["end_bar"] - c["start_bar"] >= 4), None) or \
            next((c for c in full if c["start_bar"] > verse1["start_bar"]), None)
    elif full:
        mix = full[1] if len(full) > 1 else full[0]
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


def opening_prechorus_is_verse(sections: list[dict]) -> tuple[list[dict], list[str]]:
    """The song's first sung block cannot be a pre-chorus: with no verse before chorus 1 it is verse 1. Needs no
    loudness; ``index`` is renumbered per label."""
    out, warn = list(sections), []
    lyr = [i for i, x in enumerate(out) if x["label"] in LYRIC_LABELS]
    first_ch = next((i for i in lyr if out[i]["label"] == "chorus"), None)
    if (lyr and out[lyr[0]]["label"] == "prechorus" and first_ch is not None and lyr[0] < first_ch
            and not any(out[i]["label"] == "verse" for i in lyr if i < first_ch)):
        i = lyr[0]
        warn.append(f"prechorus {out[i]['start_bar']} opens the singing (no verse before chorus 1): verse")
        out[i] = {**out[i], "label": "verse", "qa": {**(out[i].get("qa") or {}), "relabelled_from": "prechorus"}}
        counters: Counter = Counter()
        for k, s in enumerate(out):
            out[k] = {**s, "index": counters[s["label"]]}
            counters[s["label"]] += 1
    return out, warn


def level_check_sections(sections: list[dict], record: dict) -> tuple[list[dict], list[str]]:
    """Sections must start where the music is (DJAI-065). With the body level =
    median bar mix level (``analysis.json`` bars.mix_db) between the first and the
    last lyric section:

    * opening: lyric sections before the first full-level one that are mostly
      quiet (>= 50 % of bars ``QUIET_DB`` under the body) or open with >= 2
      near-silent bars (``SILENT_DB`` under) are ``intro`` (a sparse stomp /
      a cappella opening is not the song's chorus or verse 1);
    * ending: mostly quiet lyric sections after the last full-level chorus are ``outro``;
    * elsewhere a verse/chorus opening with >= 2 near-silent bars starts at its
      first audible bar (the silent bars join the section before);
    * remaining mostly quiet lyric sections get ``qa.quiet`` and are skipped as
      verse 1 / mix chorus (``pick_cues``)."""
    db = np.asarray(record.get("bars", {}).get("mix_db") or [], float)
    lyr = [i for i, s in enumerate(sections) if s["label"] in LYRIC_LABELS]
    if len(db) == 0 or not lyr:
        return sections, []
    a0, a1 = sections[lyr[0]]["start_bar"], min(len(db), sections[lyr[-1]]["end_bar"])
    if a1 <= a0:
        return sections, []
    body = float(np.median(db[a0:a1]))
    warn = []

    def stats(s):
        seg = db[s["start_bar"]:min(len(db), s["end_bar"])]
        if not len(seg):
            return 0.0, 0
        silent = seg < body - SILENT_DB
        lead = int(np.argmax(~silent)) if (~silent).any() else len(seg)
        return float(np.mean(seg < body - QUIET_DB)), lead

    out = [dict(s) for s in sections]
    loud = [i for i in lyr if stats(out[i])[0] < 0.5 and stats(out[i])[1] < 2]
    first_loud = loud[0] if loud else None
    last_loud_ch = max((i for i in loud if out[i]["label"] == "chorus"), default=None)
    for i in lyr:
        s = out[i]
        q, lead = stats(s)
        tag = None
        if first_loud is not None and i < first_loud and (q >= 0.5 or lead >= 2):
            tag = "intro"
        elif last_loud_ch is not None and i > last_loud_ch and q >= 0.5:
            tag = "outro"
        if tag:
            warn.append(f"{s['label']} {s['start_bar']}-{s['end_bar']} is {q:.0%} quiet "
                        f"(body {body:.1f} dB): relabelled {tag}")
            out[i] = {**s, "label": tag, "qa": {**(s.get("qa") or {}), "quiet": round(q, 2),
                                               "relabelled_from": s["label"]}}
            continue
        if lead >= 2 and s["label"] in ("verse", "chorus") and lead < s["end_bar"] - s["start_bar"]:
            new0 = s["start_bar"] + lead
            warn.append(f"{s['label']} {s['start_bar']} opens with {lead} near-silent bars: starts at {new0}")
            if i > 0:
                out[i - 1] = {**out[i - 1], "end_bar": new0}
            out[i] = {**s, "start_bar": new0, "moved_from": s["start_bar"], "start_rule": "first_audible_bar"}
        if q >= 0.5:
            out[i] = {**out[i], "qa": {**(out[i].get("qa") or {}), "quiet": round(q, 2)}}
    out, opened = opening_prechorus_is_verse(out)
    warn += opened
    merged = []                                     # neighbouring intros / outros join
    for s in out:
        if merged and s["label"] in ("intro", "outro") and merged[-1]["label"] == s["label"]:
            merged[-1] = {**merged[-1], "end_bar": s["end_bar"]}
            continue
        merged.append(s)
    if merged and merged[0]["label"] != "intro" and merged[0]["start_bar"] > 0:
        merged.insert(0, {"label": "intro", "start_bar": 0, "end_bar": merged[0]["start_bar"],
                          "first_word_s": None, "pickup": False, "confidence": 0.9,
                          "first_word_beat": None, "snap_rule": "start"})
    counters: Counter = Counter()
    bars = np.asarray(record["grid"]["bars"], float)
    for s in merged:
        s["index"] = counters[s["label"]]
        counters[s["label"]] += 1
        s["start_s"] = float(bars[min(s["start_bar"], len(bars) - 1)])
    return merged, warn


def split_breakdowns(sections: list[dict], features: dict | None, bars: np.ndarray) -> tuple[list[dict], list[str]]:
    """A later chorus that opens with its words over a stripped band (06: drums 16 dB down)
    is a breakdown; the chorus starts where the drums come back, when >= 8 bars remain.
    Chorus 1 is exempt: a first chorus building up is the same chorus."""
    drums = np.asarray(((features or {}).get("db") or {}).get("drums") or [], float)
    ch = [s for s in sections if s["label"] == "chorus"]
    if not len(drums) or len(ch) < 2:
        return sections, []
    body = float(np.median(np.concatenate([drums[s["start_bar"]:s["end_bar"]] for s in ch])))
    out, warn = [], []
    for s in sections:
        lead = 0
        if s["label"] == "chorus" and s is not ch[0]:
            seg = drums[s["start_bar"]:s["end_bar"]] < body - BREAKDOWN_DRUMS_DB
            lead = int(np.argmin(seg)) if len(seg) and not seg.all() else 0
        new0 = s["start_bar"] + lead
        if lead < BREAKDOWN_MIN_BARS or s["end_bar"] - new0 < 8:
            out.append(s)
            continue
        warn.append(f"chorus {s['start_bar']} opens with a {lead}-bar breakdown (drums down): chorus starts at {new0}")
        out.append({"label": "bridge", "start_bar": s["start_bar"], "end_bar": new0, "first_word_s": s.get("first_word_s"),
                    "pickup": s.get("pickup", False), "confidence": s.get("confidence", 0.5), "first_word_beat": s.get("first_word_beat"),
                    "snap_rule": "breakdown", "start_s": float(bars[s["start_bar"]]), "qa": {"note": "chorus words over a stripped band"}})
        out.append({**s, "start_bar": new0, "start_s": float(bars[new0]), "moved_from": s["start_bar"], "start_rule": "after_breakdown",
                    "first_word_s": None, "pickup": False, "first_word_beat": None})
    counters: Counter = Counter()
    for s in out:
        s["index"] = counters[s["label"]]
        counters[s["label"]] += 1
    return out, warn


def vocal_gap_verses(sections: list[dict], record: dict) -> tuple[list[dict], list[str]]:
    """Songs whose reference lyrics hold only the hook (e.g. 30): an ``inst`` gap
    of >= 8 bars between two choruses that is >= 60 % vocal-active
    (``analysis.json`` bars.vocal_active) was sung without reference lines -> a
    ``verse`` (``snap_rule = vocal_activity``, no first word), only when the song
    has no lyric verse at all."""
    if any(s["label"] == "verse" for s in sections):
        return sections, []
    va = np.asarray(record.get("bars", {}).get("vocal_active") or [], float)
    out, warn = [], []
    for i, s in enumerate(sections):
        prev_ch = any(x["label"] == "chorus" for x in sections[:i])
        next_ch = any(x["label"] == "chorus" for x in sections[i + 1:])
        a, b = s["start_bar"], s["end_bar"]
        if (s["label"] == "inst" and prev_ch and next_ch and b - a >= VOCAL_VERSE_MIN_BARS and len(va) >= b
                and va[a:b].mean() >= 0.6):
            s = {**s, "label": "verse", "snap_rule": "vocal_activity", "confidence": 0.4,
                 "qa": {**(s.get("qa") or {}), "note": "sung, no reference lines (vocal stem activity)"}}
            warn.append(f"bars {a}-{b}: vocal-active gap between choruses labelled verse (no reference lines)")
        out.append(s)
    counters: Counter = Counter()
    for s in out:
        s["index"] = counters[s["label"]]
        counters[s["label"]] += 1
    return out, warn


def structure_qa(st: dict, phrase_qa: dict) -> dict:
    """Self-check summary: per lyric section phrase-aligned / repeat-consistent /
    lyric-aligned, chorus lengths, overall confidence and status."""
    rows = []
    for s in st["sections"]:
        q = s.get("qa") or {}
        if s.get("first_word_s") is None and s["label"] not in ("chorus", "verse"):
            continue
        rows.append({"label": s["label"], "index": s.get("index"), "start_bar": s["start_bar"],
                     "end_bar": s["end_bar"], "confidence": s.get("confidence"),
                     "phrase_aligned": q.get("phrase_aligned"), "lyric_aligned": q.get("lyric_aligned"),
                     "first_word": q.get("first_word"), "repeat_consistent": q.get("repeat_consistent"),
                     "length_ok": q.get("length_ok"), "moved_from": s.get("moved_from")})
    key = [st.get("verse1")] + list(st.get("choruses") or [])
    key = [k for k in key if k]
    conf = round(float(np.mean([k.get("confidence") or 0.0 for k in key])), 2) if key else 0.0
    flags = list(phrase_qa.get("flags", []))
    if st.get("mix_chorus") is None:
        flags.append("no mix chorus")
    bad = [r for r in rows if r["label"] in ("verse", "chorus") and (r["phrase_aligned"] is False or
                                                                     r["repeat_consistent"] is False or
                                                                     r["length_ok"] is False)]
    status = "ok" if phrase_qa.get("applied") and not bad and conf >= 0.6 else "check"
    return {"status": status, "confidence": conf, "phrase": phrase_qa, "sections": rows, "flags": flags}
