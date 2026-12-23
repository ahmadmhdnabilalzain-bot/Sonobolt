"""Bar-snapped sections from timed lines, or from the analysis chorus when no lyrics are usable."""
from __future__ import annotations

from collections import Counter

import numpy as np

from ..sections import is_instrumental
from .bars import PICKUP_BEATS, _beat, _phrase_end, bar_position, snap_start
from .chorus import _chorus_tails, chorus_lines, line_classes, title_hook
from .labels import _blocks, _label_blocks
from .reference import REF_KIND_LABEL

SPREAD_ASR = True
FAMILY_CHORUS = True


def _line_levels(lines: list[dict], mix_db: list[float] | None, bars: np.ndarray, bpb: int) -> list[float | None] | None:
    """Mix level (dB) at each line's onset."""
    if mix_db is None:
        return None
    loud = []
    for ln in lines:
        k = bar_position(ln["onset"], bars, bpb)[0]
        loud.append(float(mix_db[k]) if 0 <= k < len(mix_db) else None)
    return loud


def _chorus_mask(lines: list[dict], cls: list[int], loud, asr_lines: bool, title: str | None, hook_info: dict | None,
                 ref_sections: list[dict] | None, warnings: list[str]) -> tuple[list[bool], list | None, set]:
    """Which lines are chorus: published labels when given, else repetition (the ASR family on ASR lines),
    then the title-hook rule. Returns (mask, published (kind, opens section) per line or None, former chorus classes)."""
    S, cinfo = chorus_lines(cls, loud, [len(ln.get("class_tokens") or ln.get("tokens") or []) for ln in lines],
                            spread=asr_lines and SPREAD_ASR)
    is_ch = [c in S for c in cls]
    if asr_lines and FAMILY_CHORUS and any(ln.get("rep_chorus") for ln in lines):
        is_ch = [bool(ln.get("rep_chorus")) for ln in lines]      # DJAI-078: most repeated block (repeat_family)
    ref_kind = None
    if ref_sections:
        by_idx = {}
        for sec in ref_sections:
            for i in range(sec["lines"][0], sec["lines"][1] + 1):
                by_idx[i] = (sec["kind"], i == sec["lines"][0])
        ref_kind = [by_idx.get(ln.get("ref_index"), ("verse", False)) for ln in lines]
        is_ch = [k == "chorus" for k, _ in ref_kind]
    mask, hinfo = (title_hook(lines, cls, loud, is_ch, title) if title and ref_kind is None
                   else (None, {"applied": False}))
    old_ch_cls = set()
    if mask is not None:
        old_ch_cls = set(hinfo["old_chorus_classes"])
        is_ch = mask
        warnings.append(f"title hook rule ({hinfo['rule']}): chorus = {hinfo['lines']}-line block "
                        f"x{hinfo['occurrences']} ({hinfo['reason']})")
    if hook_info is not None:
        hook_info.update(hinfo)
    if loud and any(is_ch) and not all(is_ch):
        lc = [x for x, f in zip(loud, is_ch) if f and x is not None]
        lv = [x for x, f in zip(loud, is_ch) if not f and x is not None]
        if lc and lv and np.median(lc) <= np.median(lv) + 0.5:
            warnings.append(f"chorus lines not louder than other lines ({np.median(lc):.1f} vs "
                            f"{np.median(lv):.1f} dB): repetition-only labels, check by ear")
    return is_ch, ref_kind, old_ch_cls


def _split_former_chorus(blocks: list[dict], cls: list[int], old_ch_cls: set) -> list[dict]:
    """The former repetition chorus is the title hook's companion block: runs of its lines become post-chorus."""
    split = []
    for b in blocks:
        if b["chorus"]:
            split.append(b)
            continue
        runs, cur = [], None             # runs of old-chorus-class lines (>= 2) vs other lines
        for i in range(b["first"], b["last"] + 1):
            m = cls[i] in old_ch_cls
            if cur is None or m != cur[2]:
                cur = [i, i, m]
                runs.append(cur)
            else:
                cur[1] = i
        merged = []
        for r in runs:                   # a 1-line run joins its neighbour
            if merged and (r[1] - r[0] < 1 or merged[-1][1] - merged[-1][0] < 1) and not (
                    r[2] and merged[-1][2] is False and r[1] - r[0] >= 1 and merged[-1][1] - merged[-1][0] >= 1):
                merged[-1] = [merged[-1][0], r[1], r[2] if r[1] - r[0] >= merged[-1][1] - merged[-1][0] else merged[-1][2]]
            else:
                merged.append(list(r))
        for k, (f, l, m) in enumerate(merged):
            nb_ = {**b, "first": f, "last": l, "gap_before": b["gap_before"] if k == 0 else False}
            if m:
                nb_["label"] = "postchorus"
            split.append(nb_)
    return split


def _first_word_times(blocks: list[dict], lines: list[dict], bars: np.ndarray, refine) -> None:
    """First-word time of each block; the vocal-stem onset may move it by <= 0.8 s."""
    for b in blocks:
        ln = lines[b["first"]]
        b["t0"], b["t0_source"] = ln["onset"], ln["source"]
        # after an instrumental gap Whisper often starts the first word early: look further ahead
        wide = 1.3 if b["gap_before"] else 0.8
        if ln.get("calibrated"):                   # ASR-only lines: onset already calibrated (DJAI-078)
            b["t0_source"] = ln.get("onset_rule", ln["source"])
            continue
        r = refine(ln["onset"], after=wide) if refine is not None else None
        if r is not None and abs(r - ln["onset"]) <= wide:
            kd = int(np.searchsorted(bars, ln["onset"], side="right"))      # next downbeat after the ASR onset
            crosses = r > ln["onset"] and kd < len(bars) and ln["onset"] < bars[kd] <= r
            if crosses:      # never move a pickup past the downbeat: the earlier word start is kept (DJAI-066)
                b["vocal_onset_s"] = float(r)
            else:
                b["t0"], b["t0_source"] = float(r), f"{ln['source']}+vocal_onset"


def _snap_blocks(blocks: list[dict], bars: np.ndarray, bpb: int, pickup_beats: float, warnings: list[str]) -> list[dict]:
    """Start bar of each block, with the phrase phase taken from the unambiguous starts."""
    snaps = [snap_start(b["t0"], bars, bpb, None, pickup_beats) for b in blocks]
    conf = [s["bar"] % 4 for s, b in zip(snaps, blocks) if s["confident"] and b["label"] in ("chorus", "verse")]
    phase = Counter(conf).most_common(1)[0][0] if conf else None
    snaps = [snap_start(b["t0"], bars, bpb, phase, pickup_beats) for b in blocks]
    beat3 = sum(1 for s in snaps if 1.75 <= s["beat"] - 1 < 2.5)
    if len(snaps) >= 4 and beat3 >= 0.4 * len(snaps):
        warnings.append(f"grid half-bar phase suspect: {beat3}/{len(snaps)} section first words land on beat 3")
    return snaps


def _section_records(blocks: list[dict], snaps: list[dict], lines: list[dict], warnings: list[str]) -> list[dict]:
    """One section per block; a section snapped onto (or before) its predecessor's bar joins it."""
    secs = []
    for b, s in zip(blocks, snaps):
        first = lines[b["first"]]
        mr = first.get("match_ratio", 0.0)
        c = (0.55 + 0.45 * min(1.0, mr * 1.5)) if first["source"] == "asr" else 0.35
        if first.get("suspect"):
            c *= 0.6
        lyric_conf = c
        c *= 1.0 if s["confident"] else 0.6
        secs.append({"label": b["label"], "start_bar": int(s["bar"]), "first_word_s": float(b["t0"]),
                     "lyric_conf": round(float(lyric_conf), 3),
                     "onset_source": b["t0_source"],
                     "pickup": bool(s["pickup"]), "first_word_beat": round(float(s["beat"]), 2),
                     "snap_rule": s["rule"], "confidence": round(float(c), 2),
                     "lines": [b["first"], b["last"]],
                     "last_word_end_s": float(max(lines[i]["end"] for i in range(b["first"], b["last"] + 1))),
                     "gap_before": bool(b["gap_before"]), "post": bool(b.get("post")),
                     "verse_rule": bool(b.get("verse_rule"))})
    kept = []
    for s in secs:
        if kept and s["start_bar"] <= kept[-1]["start_bar"]:
            warnings.append(f"{s['label']} at {s['first_word_s']:.1f}s merged into {kept[-1]['label']} "
                            f"at bar {kept[-1]['start_bar']}")
            kept[-1]["lines"][1] = s["lines"][1]
            kept[-1]["last_word_end_s"] = max(kept[-1]["last_word_end_s"], s["last_word_end_s"])
            continue
        kept.append(s)
    return kept


def _section_ends(secs: list[dict], bars: np.ndarray, nb: int) -> list[dict]:
    """End bars, post-chorus joins, instrumental gaps and the leading intro."""
    out = []
    for i, s in enumerate(secs):
        nxt = secs[i + 1]["start_bar"] if i + 1 < len(secs) else nb
        gap = i + 1 < len(secs) and secs[i + 1]["gap_before"]
        if gap or i + 1 == len(secs):
            end = _phrase_end(s["start_bar"], s["last_word_end_s"], bars, nxt)
        else:
            end = nxt
        s["end_bar"] = int(max(end, s["start_bar"] + 1))
        # a post-chorus hook joins its chorus while the whole stays <= 16 bars
        if (s.get("post") and out and out[-1]["label"] == "chorus" and out[-1]["end_bar"] == s["start_bar"]
                and s["end_bar"] - out[-1]["start_bar"] <= 16):
            out[-1]["end_bar"] = s["end_bar"]
            out[-1]["last_word_end_s"] = s["last_word_end_s"]
            out[-1]["lines"][1] = s["lines"][1]
        else:
            if s.get("post") and s.get("verse_rule"):      # sung again right after the chorus, too long to join it
                s["label"] = "postchorus"
            out.append(s)
        if s["end_bar"] < nxt:
            out.append({"label": "inst" if i + 1 < len(secs) else "outro", "start_bar": s["end_bar"],
                        "end_bar": int(nxt), "first_word_s": None, "pickup": False, "confidence": 0.8,
                        "first_word_beat": None, "snap_rule": "gap"})
    if out and out[0]["start_bar"] > 0:
        if out[0]["label"] == "intro":
            out[0]["start_bar"] = 0
        else:
            out.insert(0, {"label": "intro", "start_bar": 0, "end_bar": out[0]["start_bar"], "first_word_s": None,
                           "pickup": False, "confidence": 0.9, "first_word_beat": None, "snap_rule": "start"})
    return out


def _chorus_phrase_sanity(out: list[dict], bars: np.ndarray, bpb: int, nb: int, warnings: list[str]) -> list[dict]:
    """A chorus 1-2 bars past a 4-bar phrase whose words are over by then ends on the phrase;
    the spare bars become ``inst``."""
    fixed = []
    for s in out:
        L = s["end_bar"] - s["start_bar"]
        if s["label"] == "chorus" and L > 4 and L % 4 in (1, 2):
            e = s["start_bar"] + 4 * (L // 4)
            half = _beat(bars, e, bpb) * 0.5
            if s.get("last_word_end_s", 1e9) <= bars[min(e, nb)] + half:
                fixed.append({**s, "end_bar": e})
                fixed.append({"label": "inst", "start_bar": e, "end_bar": s["end_bar"], "first_word_s": None,
                              "pickup": False, "confidence": 0.6, "first_word_beat": None,
                              "snap_rule": "phrase_tail"})
                continue
        if s["label"] == "chorus" and L % 4:
            warnings.append(f"chorus at bar {s['start_bar']} is {L} bars (not a 4-bar multiple)")
        fixed.append(s)
    return fixed


def sections_from_lines(lines: list[dict], bars: np.ndarray, bpb: int, *,
                        mix_db: list[float] | None = None, analysis_chorus: list[dict] | None = None,
                        pickup_beats: float = PICKUP_BEATS, refine=None,
                        title: str | None = None, hook_info: dict | None = None,
                        ref_sections: list[dict] | None = None) -> tuple[list[dict], list[str]]:
    """Label + bar-snap lyric sections. ``refine``: optional t -> vocal onset;
    ``title``: song title for the title-hook rule (``title_hook``); ``ref_sections``:
    published section labels on the reference line indices (``lyrics_ref.load_section_reference``,
    [{"kind", "lines": [first, last]}]) - when given they decide the labels (strongest evidence)."""
    warnings: list[str] = []
    lines = [ln for ln in lines if ln.get("onset") is not None]
    nb = len(bars) - 1
    bar_period = float(np.median(np.diff(bars)))
    if not lines:
        return [], ["no timed lyric lines"]
    asr_lines = all("cls" in ln for ln in lines)          # ASR-only pseudo lines (classes from repeats)
    cls = [ln["cls"] for ln in lines] if asr_lines else line_classes(lines)
    loud = _line_levels(lines, mix_db, bars, bpb)
    is_ch, ref_kind, old_ch_cls = _chorus_mask(lines, cls, loud, asr_lines, title, hook_info, ref_sections, warnings)
    if ref_kind is None:
        is_ch = _chorus_tails(lines, is_ch, cls, bar_period)
    split_at = {i for i, (k, first) in enumerate(ref_kind) if first} if ref_kind else None
    blocks = _blocks(lines, is_ch, cls, bars, bar_period, split_at)
    if ref_kind is not None:
        for b in blocks:
            k = ref_kind[b["first"]][0]
            b["label"] = REF_KIND_LABEL.get(k, "verse")
    else:
        blocks = _label_blocks(blocks, lines, cls, is_ch, bars, nb, bar_period)
    if old_ch_cls:
        blocks = _split_former_chorus(blocks, cls, old_ch_cls)
    _first_word_times(blocks, lines, bars, refine)
    snaps = _snap_blocks(blocks, bars, bpb, pickup_beats, warnings)
    secs = _section_records(blocks, snaps, lines, warnings)
    out = _section_ends(secs, bars, nb)
    out = _chorus_phrase_sanity(out, bars, bpb, nb, warnings)
    counters: Counter = Counter()
    for s in out:
        s["index"] = counters[s["label"]]
        counters[s["label"]] += 1
        s["start_s"] = float(bars[min(s["start_bar"], nb)])
    return out, warnings


def sections_from_analysis(record: dict) -> tuple[list[dict], list[str]]:
    bars = np.asarray(record["grid"]["bars"])
    nb = len(bars) - 1
    occ = sorted(record.get("chorus", {}).get("occurrences", []), key=lambda o: o["start_bar"])
    unsung = is_instrumental(record)
    cue = None if unsung else int(record.get("first_vocal_bar", 0))
    secs = []
    pos = 0
    if occ and cue is not None and cue >= occ[0]["start_bar"]:
        cue = None
    for o in occ:
        if pos < o["start_bar"]:
            lab = "verse" if (cue is not None and pos <= cue < o["start_bar"]) or pos > 0 else "intro"
            if lab == "verse" and cue is not None and pos < cue:
                secs.append({"label": "intro", "start_bar": pos, "end_bar": cue})
                pos = cue
            if unsung and pos > 0:
                lab = "inst"
            secs.append({"label": lab, "start_bar": pos, "end_bar": o["start_bar"]})
        secs.append({"label": "chorus", "start_bar": o["start_bar"], "end_bar": o["end_bar"]})
        pos = o["end_bar"]
    if pos < nb:
        secs.append({"label": "outro", "start_bar": pos, "end_bar": nb})
    counters: Counter = Counter()
    for s in secs:
        s.update(index=counters[s["label"]], start_s=float(bars[min(s["start_bar"], nb)]), first_word_s=None,
                 pickup=False, confidence=0.3, first_word_beat=None, snap_rule="analysis")
        counters[s["label"]] += 1
    return secs, ["structure from analysis.json chorus heuristic (no usable lyrics)"]
