"""Record blocks ``sections`` and ``sections_status`` (PR-6, docs/analysis/ANALYSIS-SPEC.md).

One list that replaces the two older label systems (``phrases.label_phrases`` Up/Down and ``structure/``) for
output. Order of evidence per stretch of bars:

1. **Lyric repetition**: the sections of ``structure.json`` (verse, chorus, pre-chorus, post-chorus, bridge,
   and the intro/outro around the words). ``label_source`` is ``asr_repetition`` for ASR-only structure (the
   production case) and ``reference`` when development reference lyrics were used. Only used when the
   structure came from words; the chroma fallback ``fallback_analysis`` never gives a ``chorus`` here, so a
   track without vocals gets no chorus label.
2. **Energy**, for the bars lyrics do not label (instrumental stretches, instrumental tracks): per-bar levels
   of the three waveform bands (``waveform_v2.json``). Boundaries come from ``phrases.boundary_evidence`` (level
   and rhythm change; harmony and timbre too when the track's audio is at hand, and vocals, bass and drums when
   stem files are) cut into phrases of at most 16 bars by ``phrases.segment_bars``; drops from
   ``phrases.find_drops``: a drop is the low band (bass + kick) returning after >= 2 low-energy
   bars with a snare-roll or riser build before it, on a phrase line. Labels ``build`` (rekordbox "Up"),
   ``breakdown`` (rekordbox "Down"), ``drop``, ``intro``, ``outro``.
3. Otherwise ``instrumental``.

Every boundary is a bar index (``start_bar``/``end_bar``) and its time is that bar's downbeat from the grid;
the first section starts at 0.0 s and the last ends at the file's duration. Every section carries
``label_source``, ``score`` (a heuristic ranking, never a probability, ``score_kind``) and ``reason``;
``lyric_lines`` are ``structure.asr_lines.pseudo_lines`` of our own ASR words (no reference text), with
``word_ids`` = positions in the ASR cache's word list.

Every section also carries ``start_beat``/``end_beat`` (downbeat index of its bar lines) and ``uncertain`` (weak
change at its first bar, a lyric/audio clash, a low score or no rule at all).

Extra fields for cue building later: ``energy`` 1-8 and ``energy_change_db`` (relative to this track), ``lead_in_s`` (N=4 grid bars
earlier), ``qa.bar_line`` and ``qa.bar_line_cost`` (8-bar line free, 4-bar a little, else a lot; a cross-check, the lattice
phase comes from the data, never "bar 0 is beat 1"), ``sections_status.track_end_s``. ``check_invariants`` runs at the end
of the build.

Limits: the three-band waveform cannot tell kick from bass; the boundary weights are fitted on synthetic AAM
songs; the other thresholds are first values, not tuned, and the drop rule is checked on synthetic signals only (no labelled EDM drops). A track of <= 2 min often holds one
chorus: ``single_chorus_in_view`` marks that and the status becomes ``low_confidence``.
"""
from __future__ import annotations

import numpy as np

from .. import audio_io, phrases, waveform
from ..structure.asr_lines import pseudo_lines
from .schema import status_block

SHORT_TRACK_S = 130.0                   # a "2-minute" Mix track; one chorus in view at most
LYRIC_LABELS = {"verse": "verse", "chorus": "chorus", "prechorus": "pre_chorus", "postchorus": "post_chorus",
                "bridge": "bridge"}
PLAIN_LABELS = {"intro": "intro", "outro": "outro", "inst": "instrumental"}
LYRIC_SOURCES = {"asr_only": "asr_repetition", "lrclib+asr": "reference"}
QUIET_DB = 3.0                          # intro/outro are this far under the body level
FADE_DB = 4.0                           # a fade at the end of a drop that starts an outro
LINE_LEAD_S = 0.4                       # a word may start this long before its line's calibrated onset

LAST_BAR_SLACK = 0.05                    # share of a bar that may be missing at the end of a whole last bar
LEAD_IN_BARS = 4                        # lead_in_s points this many grid bars before a section start (cue lead-in)
BAR_LINE_COST = {8: 0.0, 4: 0.25, 0: 1.0}   # DJ-tools study: boundary on an 8-bar line free, 4-bar line a little, else a lot
END_FLOOR_DB = 40.0                     # the track "ends" at the last bar within this of its loudest bar

AUDIO_RATE = 16000                      # decode rate for the boundary features
STEM_NAMES = ("vocals", "drums", "bass", "other")
UNSURE_SCORE = 0.45
CONTENT_FLOOR_DB = -60
FILL_MIN_PREV_BARS = 2

EVIDENCE_WEIGHT = 0.4                   # reference-lyric evidence vs audio repetition (0.6): audio wins a one-line mismatch
EVIDENCE_MARGIN = 0.1                   # a label flips only when the weighted vote is this far from 0.5
EVIDENCE_MIN_BARS = 2                   # bars with a reference line needed before a section is judged

# rekordbox phrase names by our label, for mood HIGH (dance) and for the others (INDUSTRY-AND-DATASETS, A.2)
REKORDBOX_HIGH = {"intro": "Intro", "build": "Up", "breakdown": "Down", "drop": "Chorus", "outro": "Outro"}
REKORDBOX_OTHER = {"intro": "Intro", "verse": "Verse", "chorus": "Chorus", "bridge": "Bridge", "outro": "Outro"}


# ------------------------------------------------------------------ per-bar features
def _band_db(rms: np.ndarray, cps: float, bars: np.ndarray) -> np.ndarray:
    cs = np.concatenate([[0.0], np.cumsum(rms.astype(np.float64) ** 2)])
    idx = np.clip(np.round(bars * cps).astype(int), 0, len(rms))
    n = len(bars) - 1
    out = np.empty(n)
    for k in range(n):
        a, b = idx[k], max(idx[k + 1], idx[k] + 1)
        b = min(b, len(rms))
        out[k] = (cs[b] - cs[a]) / max(1, b - a) if b > a else 0.0
    return np.maximum(10 * np.log10(out + 1e-9), -80.0)


def _hit_cols(mid: np.ndarray, high: np.ndarray, cps: float) -> np.ndarray:
    """Waveform columns (indices) of loud transients: attacks of the smoothed (~35 ms) mid + high band envelope
    (snares, rolls) that rise by >= 30 % of the track's 99.5th-percentile rise, >= 50 ms apart. Hats and noise
    texture stay under that bar in a normal mix; a limit of the heuristic, not of the signal."""
    env = (mid + high).astype(np.float64)
    w = max(1, int(round(0.035 * cps)))
    env = np.convolve(env, np.ones(w) / w, mode="same")
    d = np.diff(env, prepend=env[0])
    top = float(np.percentile(d, 99.5)) if len(d) else 0.0
    if top <= 0:
        return np.zeros(0, int)
    gap = max(1, int(round(0.05 * cps)))
    hits, last = [], -gap
    for i in np.flatnonzero(d > 0.3 * top):
        if i - last >= gap:
            hits.append(i)
            last = int(i)
    return np.asarray(hits, int)


def _hit_rate(hits: np.ndarray, cps: float, bars: np.ndarray, per_bar: int) -> np.ndarray:
    """Loud transients per beat in every bar."""
    idx = np.round(bars * cps).astype(int)
    return np.array([np.count_nonzero((hits >= idx[k]) & (hits < idx[k + 1])) / per_bar
                     for k in range(len(bars) - 1)])


def _waveform_features(wf: dict, bars: np.ndarray, per_bar: int) -> dict:
    name = "detail" if "detail" in wf["levels"] else next(iter(wf["levels"]))
    cps = float(wf["levels"][name]["cols_per_s"])
    amp = (waveform.decode_level(wf, name) / 255.0) ** (1.0 / float(wf.get("gamma", 0.6))) * float(wf["scale"])
    low, mid, high = amp[:, 0], amp[:, 2], amp[:, 4]
    hits = _hit_cols(mid, high, cps)
    return {"hit_cols": hits, "cps": cps, "pattern": phrases.rhythm_pattern(amp[:, [0, 2, 4]], cps, bars),
            "low_db": _band_db(low, cps, bars), "mid_db": _band_db(mid, cps, bars),
            "high_db": _band_db(high, cps, bars), "hit_rate": _hit_rate(hits, cps, bars, per_bar),
            "mix_db": _band_db(np.sqrt(low ** 2 + mid ** 2 + high ** 2), cps, bars)}


# ------------------------------------------------------------------ energy labelling (no lyrics)
def _runs(mask: np.ndarray) -> list[tuple[int, int]]:
    out, i, n = [], 0, len(mask)
    while i < n:
        if mask[i]:
            j = i
            while j < n and mask[j]:
                j += 1
            out.append((i, j))
            i = j
        else:
            i += 1
    return out


def energy_segments(feat: dict, per_bar: int) -> tuple[list[dict], dict]:
    """Contiguous segments ``{start_bar, end_bar, label, score, reason, qa}`` covering bars 0..n from bar levels
    alone (see the module docstring), plus ``{"drops": [...], "novelty": {...}}``."""
    mix, low, high, hits = feat["mix_db"], feat["low_db"], feat["high_db"], feat["hit_rate"]
    n = len(mix)
    nov = phrases.novelty_boundaries(mix, low)
    lines = set(nov["bars"]) | {k for k in range(1, n) if k % 4 == nov["phase"]}
    drops = phrases.find_drops(mix, low, high, hits, lines, beats_per_bar=per_bar)
    ref = float(np.percentile(low, 75))
    collapsed = low <= ref - phrases.LOW_COLLAPSE_DB
    body = float(np.median(mix[~collapsed])) if (~collapsed).any() else float(np.median(mix))
    label: list = [None] * n
    why: list = [""] * n
    sc = [0.0] * n
    drop_at = {d["bar"]: d for d in drops}
    runs = _runs(collapsed)

    def put(a, b, lab, score, reason):
        for k in range(a, b):
            label[k], sc[k], why[k] = lab, score, reason

    for a, b in runs:
        follows_drop = b in drop_at
        if a == 0 and (b < n):
            put(a, b, "intro", 0.55, f"low band {phrases.LOW_COLLAPSE_DB:.0f}+ dB under the loud level at the start")
        elif b == n and a > 0:
            put(a, b, "outro", 0.55, "low band gone until the end")
        elif b - a >= 4 or follows_drop:
            put(a, b, "breakdown", min(0.9, 0.45 + 0.05 * (b - a)),
                f"low band {phrases.LOW_COLLAPSE_DB:.0f}+ dB under the loud level for {b - a} bars")
    # phrase boundaries: every edge a rule above needs, plus what the change evidence supports
    forced = {e for a, b in runs if label[a] is not None for e in (a, b)} | {d["bar"] for d in drops}
    forced |= {d["bar"] - d["build_bars"] for d in drops if d["build_bars"]}
    change = feat.get("audio") or feat                  # the audio's own features when the file was read
    if change.get("pattern") is not None and n >= 4:
        odds, phase = phrases.boundary_evidence(change)
        model = phrases.BOUNDARY_WEIGHTS["audio" if change.get("chroma") is not None else "bands"]
        cuts_at = phrases.segment_bars(odds, forced=forced, cost_scale=model["cost"])[1:-1]
    else:
        odds, phase, cuts_at = None, nov["phase"], nov["bars"]
    for d in drops:
        j = d["bar"]
        nxt = next((a for a, _ in runs if a > j), n)
        if d["build_bars"]:
            lab = "snare roll + riser" if d["snare_roll"] and d["riser"] else "snare roll" if d["snare_roll"] else "riser"
            put(j - d["build_bars"], j, "build", 0.5 + 0.15 * d["snare_roll"] + 0.15 * d["riser"],
                f"{lab} over the {d['build_bars']} bars before the drop at bar {j}")
        put(j, nxt, "drop", d["score"], d["reason"])
        later = [b for b in cuts_at if j + 4 <= b < nxt]
        for b in later:                                    # a fade at the end of the drop starts an outro
            if nxt == n and mix[b:].mean() <= mix[j:b].mean() - FADE_DB:
                put(b, n, None, 0.0, "")
                break
    bounds = {0, n} | {a for a, b in runs} | {b for a, b in runs} | {d["bar"] for d in drops}
    bounds |= {d["bar"] - d["build_bars"] for d in drops if d["build_bars"]} | set(cuts_at)
    edges = sorted(b for b in bounds if 0 <= b <= n)
    segs: list[dict] = []
    for a, b in zip(edges, edges[1:]):
        if b - a < 1:
            continue
        labs = {label[k] for k in range(a, b)}
        if len(labs) > 1:                                  # a forced label starts inside: cut there
            cuts = [a] + [k for k in range(a + 1, b) if label[k] != label[k - 1]] + [b]
            parts = list(zip(cuts, cuts[1:]))
        else:
            parts = [(a, b)]
        for x, y in parts:
            lab = label[x]
            if lab is None:
                m = float(mix[x:y].mean())
                if x == 0 and (m <= body - QUIET_DB or drops):
                    lab, s, r = "intro", 0.45, "start of the track, under the body level or before the first drop"
                elif segs and segs[-1]["label"] == "intro" and m <= body - QUIET_DB:
                    lab, s, r = "intro", 0.4, "the intro goes on: still under the body level"
                elif y == n and m <= body - QUIET_DB:
                    lab, s, r = "outro", 0.45, f"end of the track, {body - m:.1f} dB under the body level"
                else:
                    lab, s, r = "instrumental", 0.4, "no vocal, build, drop or breakdown rule applies"
            else:
                s, r = sc[x], why[x]
                if lab == "drop" and r and x not in drop_at:
                    r = "drop continues: low band stays at the loud level"
            segs.append({"start_bar": x, "end_bar": y, "label": lab, "score": round(float(min(s, 0.95)), 2),
                         "reason": r, "qa": {"countdown_start_bar": drop_at[x]["countdown_start_bar"]}
                         if lab == "drop" and x in drop_at else {}})
    merged: list[dict] = []
    for s in segs:                                         # a one-bar sliver joins its neighbour
        if merged and s["end_bar"] - s["start_bar"] < 2 and s["label"] == "instrumental":
            merged[-1]["end_bar"] = s["end_bar"]
        else:
            merged.append(s)
    return merged, {"drops": drops, "novelty": {"bars": [int(b) for b in cuts_at], "phase": int(phase)},
                    "odds": odds, "alternations": sum(1 for a, b in runs if a > 0 and b < n and b - a >= 4)}


def check_invariants(secs: list[dict], bars, duration: float) -> list[str]:
    """Problems with a finished section list (empty = fine): every start is a grid downbeat (the first is 0.0)
    inside the track, sections tile bars 0..n without gap or overlap, every end is a downbeat or the track end."""
    bars = np.asarray(bars, float)
    n = len(bars) - 1
    bad: list[str] = []
    prev = 0
    for i, s in enumerate(secs):
        a, b = s["start_bar"], s["end_bar"]
        if a != prev or not a < b <= n:
            bad.append(f"section {i} bars {a}-{b} do not follow bar {prev} inside 0..{n}")
        expect = 0.0 if a == 0 else float(bars[a]) if 0 <= a <= n else None
        if expect is None or abs(s["start_s"] - expect) > 1e-3 or not 0.0 <= s["start_s"] < duration:
            bad.append(f"section {i} start {s['start_s']} is not on bar {a} inside the track")
        end = duration if b >= n else float(bars[b]) if 0 <= b <= n else None
        if end is None or abs(s["end_s"] - end) > 1e-3 or s["end_s"] <= s["start_s"]:
            bad.append(f"section {i} end {s['end_s']} is not on bar {b}")
        prev = b
    if secs and prev != n:
        bad.append(f"sections end at bar {prev}, grid has {n}")
    return bad


def _energy_fields(out: list[dict], mix: np.ndarray | None) -> None:
    """``energy`` 1-8 (the section's mean bar level placed between the track's 5th and 95th percentile bar
    levels) and ``energy_change_db`` against the previous section; heuristic, relative to this track only."""
    if mix is None or len(mix) < 2:
        return
    lo, hi = float(np.percentile(mix, 5)), float(np.percentile(mix, 95))
    prev = None
    for s in out:
        m = float(mix[s["start_bar"]:s["end_bar"]].mean())
        s["energy"] = int(np.clip(1 + np.floor(8 * (m - lo) / (hi - lo)), 1, 8)) if hi - lo > 1e-6 else 4
        s["energy_change_db"] = None if prev is None else round(m - prev, 1)
        prev = m


def content_bounds(wf: dict, floor_db: float = CONTENT_FLOOR_DB) -> dict | None:
    """First and last sound of the file from the waveform: 50 ms blocks of all three bands whose level is within
    ``-floor_db`` dB of the loudest 3 s. ``floor_db`` is one of the rekordbox AutoCue steps (-36 ... -78 dB, default -60).
    Resolution: the waveform's columns (6.7 ms, 8-bit): steps are accurate to about 0.5 dB near -48 dB and worse
    below -60 dB. Returns ``{content_start_s, content_end_s, floor_db}`` or None when the file is silent."""
    name = "detail" if "detail" in wf["levels"] else next(iter(wf["levels"]))
    cps = float(wf["levels"][name]["cols_per_s"])
    amp = (waveform.decode_level(wf, name) / 255.0) ** (1.0 / float(wf.get("gamma", 0.6))) * float(wf["scale"])
    power = amp[:, 0] ** 2 + amp[:, 2] ** 2 + amp[:, 4] ** 2
    blk = max(1, int(round(0.05 * cps)))
    nb = len(power) // blk
    if nb < 1:
        return None
    bp = power[:nb * blk].reshape(nb, blk).mean(axis=1)
    win = max(1, int(round(3.0 / 0.05)))
    loud = float(np.convolve(bp, np.ones(win) / win, mode="valid").max()) if nb >= win else float(bp.mean())
    if loud <= 0:
        return None
    ok = np.flatnonzero(10 * np.log10(bp / loud + 1e-12) >= floor_db)
    if not len(ok):
        return None
    return {"content_start_s": round(float(ok[0] * blk / cps), 3),
            "content_end_s": round(float((ok[-1] + 1) * blk / cps), 3), "floor_db": floor_db}


def detect_fill(feat: dict, bars: np.ndarray, end_bar: int, per_bar: int) -> dict | None:
    """A fill at the end of the phrase that ends at ``end_bar`` (heuristic, no human labels). Compares the last bar
    with the median of the three bars before it (at least two):
    * ``drum_fill``: the last beats hold >= max(2, 2x the earlier beat rate) loud transients per beat from
      ``start_beat`` to the bar end (at most 4 beats);
    * ``riser``: else the high band is >= 4 dB above the earlier median (bar resolution, ``start_beat`` 0);
    * ``silence``: else the level is >= 12 dB under the earlier median.
    ``start_beat`` is 0-based inside the last bar; its time is that bar split into ``per_bar`` equal beats."""
    last = end_bar - 1
    if last < FILL_MIN_PREV_BARS or "hit_cols" not in feat:
        return None
    prev = slice(max(0, last - 3), last)
    base = float(np.median(feat["hit_rate"][prev]))
    cps = feat["cps"]
    t0, t1 = float(bars[last]), float(bars[last + 1])
    edges = np.linspace(t0, t1, per_bar + 1) * cps
    counts = np.array([np.count_nonzero((feat["hit_cols"] >= edges[i]) & (feat["hit_cols"] < edges[i + 1]))
                       for i in range(per_bar)], float)
    need = max(2.0, 2.0 * base)
    kind, start, score = None, 0, 0.0
    run = [b for b in range(per_bar) if (counts[b:] >= need).all()]
    if run:
        kind, start = "drum_fill", min(run)
        score = 0.5 + 0.1 * min(4.0, float(counts[start:].mean()) / need)
    else:
        rise = float(feat["high_db"][last] - np.median(feat["high_db"][prev]))
        drop = float(np.median(feat["mix_db"][prev]) - feat["mix_db"][last])
        if rise >= 4.0:
            kind, score = "riser", 0.5 + 0.05 * min(8.0, rise - 4.0)
        elif drop >= 12.0:
            kind, score = "silence", 0.5
    if kind is None:
        return None
    beats = min(4, per_bar - start)
    return {"kind": kind, "bar": int(last), "start_beat": int(start), "beats": int(beats),
            "start_s": round(t0 + (t1 - t0) * start / per_bar, 4), "score": round(min(score, 0.9), 2),
            "score_kind": "heuristic"}


def evidence_bar_kinds(evidence: dict | None, bars) -> list:
    """Per bar, the kind of the reference line sung longest in it (``chorus_candidate`` / ``verse_candidate`` /
    ``repeat``) or None, from the stored evidence lines (hashes and times, no text)."""
    n = len(bars) - 1
    out: list = [None] * max(n, 0)
    lines = (evidence or {}).get("lines") or []
    if not lines or n < 1:
        return out
    for k in range(n):
        best, ov = None, 0.0
        for ln in lines:
            o = min(ln["end_s"], bars[k + 1]) - max(ln["start_s"], bars[k])
            if o > ov:
                best, ov = ln["kind"], o
        out[k] = best
    return out


def apply_evidence(owned: list[dict], kinds: list, audio: list[tuple[int, int]]) -> list[dict]:
    """Weigh reference-lyric evidence against audio repetition for sections labelled chorus or verse.

    ``ev`` = share of the section's evidence bars that are ``chorus_candidate`` (needs >= ``EVIDENCE_MIN_BARS``);
    ``aud`` = share of its bars inside a chorus occurrence of the audio analysis (``analysis.json`` ``chorus``),
    0.5 when the audio gave none, nudged +-0.1 by ``qa.repeat_consistent``. Vote = ``EVIDENCE_WEIGHT`` * ev +
    (1 - ``EVIDENCE_WEIGHT``) * aud: chorus when >= 0.5. A label flips only when the vote is >= ``EVIDENCE_MARGIN``
    away from 0.5, so one misheard or edited line cannot override strong audio repetition (audio 1.0 and
    evidence 0.0 still vote chorus; evidence 1.0 and audio 0.0 still vote verse). Heuristic weights, not tuned.
    Returns one note per judged section."""
    notes = []
    for s in owned:
        if s["label"] not in ("chorus", "verse"):
            continue
        a, b = s["start_bar"], s["end_bar"]
        ks = [k for k in kinds[a:b] if k is not None]
        if len(ks) < EVIDENCE_MIN_BARS:
            continue
        ev = sum(1 for k in ks if k == "chorus_candidate") / len(ks)
        cover = sum(max(0, min(b, y) - max(a, x)) for x, y in audio) / max(1, b - a) if audio else 0.5
        rc = s["qa"].get("repeat_consistent")
        aud = float(np.clip(cover + (0.1 if rc is True else -0.1 if rc is False else 0.0), 0.0, 1.0))
        vote = EVIDENCE_WEIGHT * ev + (1 - EVIDENCE_WEIGHT) * aud
        want = "chorus" if vote >= 0.5 else "verse"
        ev_says = "chorus" if ev >= 0.5 else "verse"
        state = ("agrees" if ev_says == s["label"] else "kept_by_audio") if want == s["label"] else "conflict"
        note = {"start_bar": a, "label": s["label"], "evidence_chorus_share": round(ev, 2),
                "audio_chorus_share": round(aud, 2), "vote": round(vote, 2), "result": state}
        if state == "agrees":
            s["score"] = min(1.0, s["score"] + 0.1)
        elif state == "kept_by_audio":
            s["score"] = round(s["score"] * 0.85, 3)
        elif abs(vote - 0.5) >= EVIDENCE_MARGIN:
            s["qa"]["relabelled_from"] = s["label"]
            s["reason"] += f"; reference-lyric evidence and audio vote {want} ({vote:.2f})"
            s["label"], s["score"], note["result"] = want, min(s["score"], 0.5), "relabelled"
        else:
            s["score"] = round(s["score"] * 0.85, 3)
            note["result"] = "conflict_kept"
        s["qa"]["lyric_evidence"] = note["result"]
        s["qa"]["lyric_evidence_vote"] = note["vote"]
        notes.append(note)
    return notes


# ------------------------------------------------------------------ lyric lines
def lyric_lines(words: list[dict]) -> list[dict]:
    """Our own ASR words as ``pseudo_lines`` with ``word_ids`` (positions in ``words``). No reference text."""
    out, used = [], set()
    for ln in pseudo_lines(words):
        ids = [i for i, w in enumerate(words) if i not in used and ln["onset"] - LINE_LEAD_S <= float(w["start"])
               <= ln["end"] and float(w["end"]) <= ln["end"] + 0.35]
        used.update(ids)
        out.append({"start_s": round(float(ln["onset"]), 3), "end_s": round(float(ln["end"]), 3),
                    "text": str(ln["text"]), "word_ids": ids})
    return out


# ------------------------------------------------------------------ assembling
def _is_lyric_structure(structure: dict | None) -> bool:
    return bool(structure) and structure.get("source") in LYRIC_SOURCES and bool(structure.get("sections"))


def build_sections(bars, duration: float, *, feat: dict | None, structure: dict | None, lines: list[dict],
                   per_bar: int = 4, content: dict | None = None, audio_chorus: list | None = None,
                   downbeats: list | None = None) -> dict:
    """Pure core of ``build``. ``bars`` = downbeat times (n + 1 entries for n complete bars)."""
    bars = np.asarray(bars, float)
    n = len(bars) - 1
    flags: list[str] = []
    energy, info = ([], {"drops": [], "novelty": {"bars": [], "phase": 0}, "alternations": 0})
    if feat is not None and n >= 4:
        energy, info = energy_segments(feat, per_bar)
    else:
        flags.append("no_energy_features")
    use_lyrics = _is_lyric_structure(structure)
    src = LYRIC_SOURCES.get((structure or {}).get("source"), "asr_repetition")
    if structure and not use_lyrics:
        flags.append("no_vocals_no_chorus_label")

    owned: list[dict] = []                                 # lyric-labelled sections, taken from structure.json
    plain: list[tuple[int, int, str]] = []                 # structure intro / outro / inst spans (bars)
    if use_lyrics:
        for s in sorted(structure["sections"], key=lambda s: (s["start_bar"], s["end_bar"])):
            a, b = max(0, int(s["start_bar"])), min(n, int(s["end_bar"]))
            if b <= a:
                continue
            a = max(a, owned[-1]["end_bar"]) if owned else a
            if b <= a:
                continue
            if s["label"] in LYRIC_LABELS:
                q = s.get("qa") or {}
                owned.append({"start_bar": a, "end_bar": b, "label": LYRIC_LABELS[s["label"]],
                              "label_source": src, "score": float(s.get("confidence") or 0.4),
                              "reason": f"{LYRIC_LABELS[s['label']]} by lyric repetition ({structure.get('source')})",
                              "qa": {k: bool(q[k]) for k in ("phrase_aligned", "repeat_consistent")
                                     if isinstance(q.get(k), (bool, np.bool_))}})
            elif s["label"] in PLAIN_LABELS:
                plain.append((a, b, PLAIN_LABELS[s["label"]]))

    ev_notes = []
    ev = (structure or {}).get("evidence")
    if use_lyrics and isinstance(ev, dict) and ev.get("lines"):
        ev_notes = apply_evidence(owned, evidence_bar_kinds(ev, bars), audio_chorus or [])

    taken = np.zeros(max(n, 0), bool)
    for s in owned:
        taken[s["start_bar"]:s["end_bar"]] = True
    pieces: list[dict] = []
    for a, b in _runs(~taken):
        covers = [e for e in energy if e["end_bar"] > a and e["start_bar"] < b] or \
                 [{"start_bar": a, "end_bar": b, "label": "instrumental", "score": 0.3,
                   "reason": "no energy features", "qa": {}}]
        for e in covers:
            x, y = max(a, e["start_bar"]), min(b, e["end_bar"])
            if y <= x:
                continue
            lab, source, reason, score = e["label"], "energy", e["reason"], e["score"]
            inherited = next((p[2] for p in plain if p[0] <= x < p[1]), None)
            if lab in ("intro", "outro", "instrumental") and inherited:
                lab, source = inherited, src
                reason = f"{inherited} next to the sung part ({structure.get('source')}); " + e["reason"]
            pieces.append({"start_bar": x, "end_bar": y, "label": lab, "label_source": source,
                           "score": score, "reason": reason, "qa": dict(e.get("qa") or {})})
    secs = sorted(owned + pieces, key=lambda s: s["start_bar"])

    phase = int(info["novelty"].get("phase", 0))
    sung = np.zeros(max(n, 0), bool)
    for ln in lines:
        a = int(np.searchsorted(bars, ln["start_s"], side="right")) - 1
        b = int(np.searchsorted(bars, ln["end_s"], side="left"))
        sung[max(a, 0):min(max(b, a + 1), n)] = True
    vocal_share = float(sung.mean()) if n > 0 else 0.0
    ch_bars = sum(s["end_bar"] - s["start_bar"] for s in secs if s["label"] == "chorus")
    mood, mood_reason = phrases.phrase_mood(vocal_share, int(info["alternations"]), bool(info["drops"]),
                                            ch_bars / n if n else 0.0)
    if mood == "high":                                    # rekordbox's dance vocabulary has no verse / bridge
        swap = {"verse": "breakdown", "bridge": "breakdown", "pre_chorus": "build", "post_chorus": "chorus"}
        for s in secs:
            if s["label"] in swap:
                s["qa"]["relabelled_from"] = s["label"]
                s["reason"] += f"; mood high: {s['label']} reported as {swap[s['label']]}"
                s["label"] = swap[s["label"]]
    rk = REKORDBOX_HIGH if mood == "high" else REKORDBOX_OTHER
    out = []
    for s in secs:
        a, b = s["start_bar"], s["end_bar"]
        q = dict(s["qa"])
        q.setdefault("phrase_aligned", a == 0 or a % 4 == phase)
        if s["label"] in rk:
            q["rekordbox_label"] = rk[s["label"]]
        if "countdown_start_bar" in q:
            q["countdown_start_s"] = round(float(bars[q.pop("countdown_start_bar")]), 4)
        out.append({"label": s["label"], "start_s": 0.0 if a == 0 else round(float(bars[a]), 4),
                    "end_s": round(float(duration if b >= n else bars[b]), 4), "start_bar": int(a),
                    "end_bar": int(b), "bars": int(b - a), "label_source": s["label_source"],
                    "score": round(float(s["score"]), 3), "score_kind": "heuristic", "reason": s["reason"],
                    "lyric_lines": [], "qa": q})
    mix = None if feat is None else np.asarray(feat["mix_db"], float)
    _energy_fields(out, mix)
    for i, s in enumerate(out):
        s["id"] = f"s{i}"                                            # time order; stable for the same input
        fill = None
        if feat is not None and s["end_bar"] < n:
            fill = detect_fill(feat, bars, s["end_bar"], per_bar)
            if fill is None and feat.get("pattern") is not None:       # drums that change or stop without rising
                got = phrases.pattern_fill(feat["pattern"], s["end_bar"], per_bar)
                if got:
                    t0, t1 = float(bars[got["bar"]]), float(bars[got["bar"] + 1])
                    fill = {"kind": "drum_fill" if got["kind"] == "fill" else "silence", "bar": got["bar"],
                            "start_beat": got["start_beat"], "beats": got["beats"],
                            "start_s": round(t0 + (t1 - t0) * got["start_beat"] / per_bar, 4),
                            "score": got["score"], "score_kind": "heuristic"}
        if fill:
            s["fill"] = fill
    odds = info.get("odds")
    for s in out:
        a, b = s["start_bar"], s["end_bar"]
        s["start_beat"], s["end_beat"] = (int(downbeats[a]), int(downbeats[b])) \
            if downbeats is not None and len(downbeats) > n else (a * per_bar, b * per_bar)
        weak = s["label_source"] == "energy" and odds is not None and 0 < a < len(odds) - 1 and odds[a] < -1.0 \
            and s["label"] not in ("build", "drop", "breakdown")
        clash = s["qa"].get("lyric_evidence") in ("kept_by_audio", "conflict_kept", "relabelled")
        s["uncertain"] = bool(weak or clash or s["score"] < UNSURE_SCORE or s["label"] == "instrumental")
    for s in out:
        a = s["start_bar"]
        k = min(LEAD_IN_BARS, a)
        s["lead_in_bars"] = int(k)                                   # from the grid's own bar times, not a fixed BPM
        s["lead_in_s"] = 0.0 if a - k <= 0 else round(float(bars[a - k]), 4)
        rel = (a - phase) % 8 if a else 0
        line = 8 if rel == 0 else 4 if rel == 4 else 0                # lattice phase from the data, not "bar 0 is beat 1"
        s["qa"]["bar_line"] = line
        s["qa"]["bar_line_cost"] = BAR_LINE_COST[line]
    for ln in lines:
        best, ov = None, 0.0
        for s in out:
            o = min(ln["end_s"], s["end_s"]) - max(ln["start_s"], s["start_s"])
            if o > ov:
                best, ov = s, o
        if best is not None:
            best["lyric_lines"].append(ln)
    chorus = sum(1 for s in out if s["label"] == "chorus")
    if use_lyrics and chorus <= 1 and duration <= SHORT_TRACK_S:
        flags.append("single_chorus_in_view")
    qa_state = ((structure or {}).get("qa") or {}).get("status")
    if use_lyrics and isinstance(qa_state, str) and qa_state not in ("ok", "pass", "good"):
        flags.append(f"structure_qa_{qa_state}")
    status = "low_confidence" if {"single_chorus_in_view", "no_energy_features"} & set(flags) or \
        any(f.startswith("structure_qa_") for f in flags) else "ok"
    problems = check_invariants(out, bars, duration)
    if problems:
        raise ValueError("section invariants broken: " + "; ".join(problems[:3]))
    end_s = float(duration)
    if mix is not None and len(mix) and out:
        loud = np.flatnonzero(mix >= float(mix.max()) - END_FLOOR_DB)
        end_s = float(duration if loud[-1] + 1 >= n else bars[loud[-1] + 1])
    return {"sections": out,
            "sections_status": {"status": status, "flags": flags, "mood": mood, "mood_kind": "heuristic",
                                "mood_reason": mood_reason, "vocal_share": round(vocal_share, 3),
                                "track_end_s": round(end_s, 4), **({"content": content} if content else {}),
                                **({"lyric_evidence": {k: ev[k] for k in ("method", "n_lines", "chorus_found", "lines",
                                                                          "blocks") if k in ev},
                                    "lyric_evidence_judged": ev_notes} if ev_notes or (
                                    isinstance(ev, dict) and ev.get("lines")) else {}),
                                "path": "lyrics+energy" if use_lyrics else "energy",
                                "drops": [{"bar": d["bar"], "score": d["score"], "build_bars": d["build_bars"]}
                                          for d in info["drops"]],
                                "method": "structure.json lyric repetition, else energy (novelty_boundaries, "
                                          "find_drops); scores are heuristic rankings"}}


def _closed(bars: np.ndarray, duration: float) -> np.ndarray:
    """``bars`` with the line that ends the last bar, when that bar is whole: a grid lists downbeats, so the last one
    starts a bar that no line closes."""
    length = float(np.median(np.diff(bars[-5:])))
    whole = duration - bars[-1] >= length * (1 - LAST_BAR_SLACK)
    return np.append(bars, min(bars[-1] + length, duration)) if whole else bars


def _bars_of(ctx) -> tuple[np.ndarray | None, int, float | None]:
    a = ctx.caches.get("analysis") or {}
    grid = a.get("grid") or {}
    bars = grid.get("bars")
    if not isinstance(bars, list) or len(bars) < 5:
        return None, 4, None
    dur = (a.get("source") or {}).get("duration_s")
    bars = np.asarray(bars, float)
    return _closed(bars, float(dur or bars[-1])), int(grid.get("beats_per_bar") or 4), float(dur or bars[-1])


def _audio_chorus(ctx) -> list[tuple[int, int]]:
    occ = ((ctx.caches.get("analysis") or {}).get("chorus") or {}).get("occurrences") or []
    return [(int(o["start_bar"]), int(o["end_bar"])) for o in occ if isinstance(o, dict)
            and "start_bar" in o and "end_bar" in o]


def _audio_blocks(ctx, bars: np.ndarray, per_bar: int) -> dict:
    """``{"audio": phrases.audio_features(...)}`` from the track's own audio, with vocal, bass and drum curves when
    stem files sit in ``stems/`` of the work folder. {} when there is no audio path; raises on unreadable audio."""
    path = getattr(ctx, "audio_path", None)
    if path is None or not path.is_file():
        return {}
    x = audio_io.load(path, AUDIO_RATE).mean(axis=1)
    if len(x) < bars[-1] * AUDIO_RATE * 0.9:
        raise ValueError("audio is shorter than the grid")
    stems = {}
    for name in STEM_NAMES:
        p = ctx.track_dir / "stems" / f"{name}.wav"
        if p.is_file():
            stems[name] = audio_io.load(p, AUDIO_RATE).mean(axis=1)
    return {"audio": phrases.audio_features(x, AUDIO_RATE, bars, beats_per_bar=per_bar, stems=stems or None)}


def build(ctx) -> dict:
    if ctx is None:
        return {"sections": [], "sections_status": status_block("not_run", "no track context")}
    bars, per_bar, duration = _bars_of(ctx)
    if bars is None:
        return {"sections": [], "sections_status": status_block("not_run", "no bar grid in analysis.json")}
    feat = None
    wf = ctx.caches.get("waveform")
    if isinstance(wf, dict) and wf.get("levels"):
        try:
            feat = _waveform_features(wf, bars, per_bar)
        except (KeyError, ValueError, TypeError):
            feat = None
    if feat is not None:
        try:
            feat.update(_audio_blocks(ctx, bars, per_bar))
        except Exception:                                  # the sections still come from the waveform
            ctx.flags.append("audio_features_failed")
    words = (ctx.asr or {}).get("words") or []
    try:
        lines = lyric_lines(words) if words else []
    except Exception:                                      # a lyric-line failure must not drop the sections
        lines = []
        ctx.flags.append("lyric_lines_failed")
    content = None
    if isinstance(wf, dict) and wf.get("levels"):
        try:
            content = content_bounds(wf)
        except (KeyError, ValueError, TypeError):
            content = None
    return build_sections(bars, duration, feat=feat, structure=ctx.caches.get("structure"), lines=lines,
                          per_bar=per_bar, content=content, audio_chorus=_audio_chorus(ctx),
                          downbeats=((ctx.caches.get("analysis") or {}).get("grid") or {}).get("downbeat_beat_index")
                          if isinstance(((ctx.caches.get("analysis") or {}).get("grid") or {}).get(
                              "downbeat_beat_index"), list) else None)
