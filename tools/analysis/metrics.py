"""Scorers for the analysis record. Pure functions, standard library only.

Where a published metric exists the definition is followed and named: beat/downbeat F-measure as in mir_eval.beat
(±70 ms, beats before 5 s ignored), tempo Acc1/Acc2 as in Gouyon et al. 2006 (4 % tolerance, factors 1/3, 1/2, 1, 2, 3),
key as the MIREX weighted score (exact 1.0, fifth 0.5, relative 0.3, parallel 0.2), section boundary hit rate as in
mir_eval.segment.detection (window 0.5 s and 3 s, first boundary dropped), word error rate as Levenshtein over tokens.
Each function's docstring states what the number does not tell you; LIMITS collects the same for the note.
"""
from __future__ import annotations

import re
import statistics
import unicodedata

LIMITS = {
    "bpm": "Acc1/Acc2 use a 4 % tolerance, which is wide (about 5 BPM at 128): a grid can pass and still drift. The reference "
           "is the owner's expected BPM, one number per song; a song with a tempo change has no single right answer.",
    "bar1": "One point per song: a downbeat near the owner's bar 1 does not show the bar phase holds for the whole track. "
            "70 ms is the mir_eval beat window, not a perceptual limit.",
    "beats": "F-measure needs a full reference beat list, so it is only computed for songs where the owner marked every "
             "beat (beats.csv). Beats before 5 s are ignored, as in mir_eval. It does not penalise a grid shifted by a whole "
             "beat if the beats are dense enough to match.",
    "grid": "Stability and drift are properties of the predicted grid alone: they measure how well the beats fit a straight "
            "line, not whether they sit on the music. No labels are involved. Only songs whose record says mode=static.",
    "key": "MIREX weights are a convention, not a measure of how a DJ hears a clash. The reference is the owner's label (or a "
           "named tool's), which can itself be wrong on modal or ambiguous songs. Mixed-key songs have no single answer.",
    "sections": "Boundary hit rate only: matches start times within a window, one-to-one. Section starts are the owner's by ear "
                "and a few seconds of disagreement between listeners is normal. The first boundary (track start) is dropped. "
                "Label agreement is time-weighted and needs the track duration from the record. Predicted labels are heuristics.",
    "genre": "Top-1/top-3 over the owner's family labels. Predicted scores are hand-set weights, not probabilities. One label "
             "per song, though songs mix families. Families with few songs give noisy per-family numbers.",
    "explicit": "Spans are matched on time overlap (padded 0.2 s), not on the word spelling. Recall can only reach what the ASR "
                "wrote: a word Whisper never transcribed is a miss for the pipeline but is not the matcher's fault. The list is "
                "not exhaustive and 'clean' never means 'guaranteed clean'.",
    "wer": "Token error rate after lower-casing and removing punctuation and combining marks (so Arabic diacritics are ignored). "
           "No dialect or spelling-variant normalisation: Arabic spelling differences count as errors.",
}

# --------------------------------------------------------------------------- event matching


def match_events(ref, est, window: float) -> int:
    """Largest one-to-one matching of two sorted-or-not time lists within +-window seconds.

    Greedy left to right is optimal for points on a line with a symmetric window, so this equals the bipartite maximum
    that mir_eval computes. Returns the number of matched pairs.
    """
    r, e = sorted(ref), sorted(est)
    i = j = hits = 0
    eps = 1e-9
    while i < len(r) and j < len(e):
        d = e[j] - r[i]
        if d < -window - eps:
            j += 1
        elif d > window + eps:
            i += 1
        else:
            hits += 1
            i += 1
            j += 1
    return hits


def prf(n_hit: int, n_ref: int, n_est: int) -> dict:
    p = n_hit / n_est if n_est else 0.0
    r = n_hit / n_ref if n_ref else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return {"precision": p, "recall": r, "f": f, "n_hit": n_hit, "n_ref": n_ref, "n_est": n_est}


def event_f_measure(ref, est, window: float = 0.07, min_time: float = 0.0) -> dict:
    """Precision/recall/F of two event lists within +-window seconds; events earlier than min_time are dropped from both."""
    ref = [t for t in ref if t >= min_time]
    est = [t for t in est if t >= min_time]
    return prf(match_events(ref, est, window), len(ref), len(est))


def beat_f_measure(ref_beats, est_beats, window: float = 0.07, min_beat_time: float = 5.0) -> dict:
    """mir_eval.beat.f_measure: +-70 ms, beats before 5 s ignored. Also used for downbeats (same definition, no trim needed)."""
    return event_f_measure(ref_beats, est_beats, window, min_beat_time)


# --------------------------------------------------------------------------- tempo

_ACC2_FACTORS = (1.0, 2.0, 0.5, 3.0, 1.0 / 3.0)
_RELATION_NAME = {1.0: "exact", 2.0: "double", 0.5: "half", 3.0: "triple", 1.0 / 3.0: "third"}


def tempo_score(ref_bpm: float, est_bpm: float, tol: float = 0.04) -> dict:
    """Acc1 (est within tol of ref), Acc2 (also allowing x2, /2, x3, /3) and the octave relation.

    relation: exact | double | half | triple | third | other. 'double' means the estimate is twice the reference.
    The tolerance is relative to the target value (ref * factor), as in the ISMIR 2004 / MIREX tempo evaluation.
    """
    if ref_bpm <= 0 or est_bpm <= 0:
        raise ValueError("BPM must be positive")
    relation = "other"
    for k in _ACC2_FACTORS:
        if abs(est_bpm - k * ref_bpm) <= tol * k * ref_bpm:
            relation = _RELATION_NAME[k]
            break
    return {"acc1": relation == "exact", "acc2": relation != "other", "relation": relation,
            "error_pct": 100.0 * (est_bpm - ref_bpm) / ref_bpm}


# --------------------------------------------------------------------------- bar 1

def bar1_check(ref_bar1_s: float, est_downbeats, est_beats=(), window: float = 0.07) -> dict:
    """Is there a predicted downbeat within the window of the owner's bar 1?

    status: hit (a downbeat within the window) | beat_not_downbeat (a beat but no downbeat there: bar phase wrong) | off.
    error_ms is signed, predicted minus owner, to the nearest downbeat (None when there are none).
    """
    nearest = min(est_downbeats, key=lambda t: abs(t - ref_bar1_s), default=None)
    err = None if nearest is None else 1000.0 * (nearest - ref_bar1_s)
    if err is not None and abs(err) <= 1000.0 * window + 1e-6:
        status = "hit"
    elif any(abs(t - ref_bar1_s) <= window + 1e-9 for t in est_beats):
        status = "beat_not_downbeat"
    else:
        status = "off"
    return {"status": status, "error_ms": err}


# --------------------------------------------------------------------------- grid stability and drift

def _linfit(xs, ys):
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx if sxx else 0.0
    return slope, my - slope * mx


def static_grid_stability(beats, reported_bpm: float | None = None) -> dict:
    """How well a beat list fits one constant tempo. No labels needed.

    fit_rms_ms / fit_max_ms: residual of the best straight line t_i = t0 + i*P through the beats.
    ibi_iqr_ms: spread (inter-quartile range) of the inter-beat intervals.
    grid_bpm: 60/P of that line. bpm_gap_pct: grid_bpm against the reported BPM, if given.
    drift_ms: how far the last beat lands from a grid built from the reported BPM and the best phase, i.e. the
    cumulative slip a DJ app would show if it placed beats from (BPM, first beat). Needs reported_bpm.
    """
    b = sorted(float(t) for t in beats)
    if len(b) < 4:
        raise ValueError("need at least 4 beats")
    idx = list(range(len(b)))
    period, t0 = _linfit(idx, b)
    res = [t - (t0 + period * i) for i, t in zip(idx, b)]
    ibis = [y - x for x, y in zip(b, b[1:])]
    q = statistics.quantiles(ibis, n=4, method="inclusive") if len(ibis) >= 2 else [0, 0, 0]
    out = {
        "n_beats": len(b), "grid_bpm": 60.0 / period,
        "fit_rms_ms": 1000.0 * (sum(r * r for r in res) / len(res)) ** 0.5,
        "fit_max_ms": 1000.0 * max(abs(r) for r in res),
        "ibi_iqr_ms": 1000.0 * (q[2] - q[0]),
        "bpm_gap_pct": None, "drift_ms": None,
    }
    if reported_bpm:
        p_rep = 60.0 / reported_bpm
        slope, _ = _linfit(idx, [t - i * p_rep for i, t in zip(idx, b)])
        out["bpm_gap_pct"] = 100.0 * (out["grid_bpm"] - reported_bpm) / reported_bpm
        out["drift_ms"] = 1000.0 * slope * (len(b) - 1)
    return out


# --------------------------------------------------------------------------- key

_NOTE_PC = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
_CAMELOT_RE = re.compile(r"^(\d{1,2})([ABab])$")
_KEY_RE = re.compile(r"^([A-Ga-g])([#♯♭b]?)\s*(.*)$")
PITCH_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def camelot_to_key(code: str) -> tuple[int, str]:
    """Camelot code -> (tonic pitch class, mode). 8B = C major, 8A = A minor."""
    m = _CAMELOT_RE.match(code.strip())
    if not m or not 1 <= int(m.group(1)) <= 12:
        raise ValueError(f"not a Camelot code: {code!r}")
    num, letter = int(m.group(1)), m.group(2).upper()
    major_pc = (7 * (num - 8)) % 12          # inverse of num = 8 + 7*pc (7 is its own inverse mod 12 up to 7*7=49=1)
    return ((major_pc + 9) % 12, "minor") if letter == "A" else (major_pc, "major")


def key_to_camelot(tonic_pc: int, mode: str) -> str:
    pc = (tonic_pc + 3) % 12 if mode == "minor" else tonic_pc % 12
    return f"{(8 + 7 * pc) % 12 or 12}{'A' if mode == 'minor' else 'B'}"


def parse_key(text: str) -> tuple[int, str]:
    """'A minor', 'Am', 'F#m', 'Bb major', 'Db', '8A' -> (tonic pitch class, 'major'|'minor'). Bare tonic = major."""
    s = str(text).strip()
    if _CAMELOT_RE.match(s):
        return camelot_to_key(s)
    m = _KEY_RE.match(s)
    if not m:
        raise ValueError(f"cannot read key: {text!r}")
    letter, acc, rest = m.group(1).upper(), m.group(2), m.group(3).strip()
    if rest == "M":
        mode = "major"
    elif rest == "m" or rest.lower() in ("min", "minor"):
        mode = "minor"
    elif rest.lower() in ("", "maj", "major"):
        mode = "major"
    else:
        raise ValueError(f"cannot read key: {text!r}")
    pc = _NOTE_PC[letter] + (1 if acc in ("#", "♯") else -1 if acc in ("b", "♭") else 0)
    return pc % 12, mode


def mirex_key_score(ref, est) -> tuple[float, str]:
    """MIREX weighted key score and its category. ref/est are key strings or (pc, mode) tuples.

    exact 1.0; estimate a perfect fifth above the reference (same mode) 0.5; relative major/minor 0.3;
    parallel (same tonic, other mode) 0.2; else 0. A fifth *below* counts as 'other' here, as in mir_eval;
    camelot_class() shows both neighbours.
    """
    (rt, rm) = ref if isinstance(ref, tuple) else parse_key(ref)
    (et, em) = est if isinstance(est, tuple) else parse_key(est)
    if (rt, rm) == (et, em):
        return 1.0, "exact"
    if rm == em and (et - rt) % 12 == 7:
        return 0.5, "fifth"
    if rm == "major" and em == "minor" and (et - rt) % 12 == 9:
        return 0.3, "relative"
    if rm == "minor" and em == "major" and (et - rt) % 12 == 3:
        return 0.3, "relative"
    if rt == et and rm != em:
        return 0.2, "parallel"
    return 0.0, "other"


def camelot_class(ref, est) -> str:
    """Wheel relation of two keys: exact | neighbour (+-1 number, same letter: a fifth either way) | relative (same number,
    other letter) | diagonal (+-1 and other letter) | other."""
    a = key_to_camelot(*(ref if isinstance(ref, tuple) else parse_key(ref)))
    b = key_to_camelot(*(est if isinstance(est, tuple) else parse_key(est)))
    na, la, nb, lb = int(a[:-1]), a[-1], int(b[:-1]), b[-1]
    d = min((na - nb) % 12, (nb - na) % 12)
    if d == 0:
        return "exact" if la == lb else "relative"
    if d == 1:
        return "neighbour" if la == lb else "diagonal"
    return "other"


# --------------------------------------------------------------------------- genre

def top_k_hit(ref_family: str, ranked, k: int) -> bool:
    """ranked: list of family names, best first."""
    return ref_family.strip().lower() in [str(x).strip().lower() for x in list(ranked)[:k]]


def confusion(pairs) -> dict:
    """pairs of (reference, predicted) -> {reference: {predicted: count}}."""
    table: dict = {}
    for ref, est in pairs:
        row = table.setdefault(ref, {})
        row[est] = row.get(est, 0) + 1
    return table


# --------------------------------------------------------------------------- sections

def boundary_f_measure(ref_starts, est_starts, window: float) -> dict:
    """Section boundary hit rate (mir_eval.segment.detection with trim): the first start (track start) is dropped from both
    lists, the rest matched one-to-one within +-window seconds."""
    ref = sorted(ref_starts)[1:]
    est = sorted(est_starts)[1:]
    return prf(match_events(ref, est, window), len(ref), len(est))


def label_at(sections, t: float):
    """sections: list of (start_s, label) sorted by start. Label in force at time t (None before the first)."""
    cur = None
    for s, lab in sections:
        if s <= t:
            cur = lab
        else:
            break
    return cur


def label_agreement(ref_sections, est_sections, duration_s: float, step: float = 0.1) -> float:
    """Share of time, on a 0.1 s grid, where the predicted label equals the owner's. Sections are (start_s, label)."""
    ref, est = sorted(ref_sections), sorted(est_sections)
    n = int(duration_s / step)
    if n <= 0:
        return 0.0
    same = sum(1 for i in range(n) if label_at(ref, (i + 0.5) * step) == label_at(est, (i + 0.5) * step))
    return same / n


def label_event_prf(ref_sections, est_sections, label: str, window: float = 3.0) -> dict:
    """Start times of sections carrying one label (e.g. 'drop' or 'chorus'), matched within +-window."""
    r = [s for s, lab in ref_sections if lab == label]
    e = [s for s, lab in est_sections if lab == label]
    return prf(match_events(r, e, window), len(r), len(e))


# --------------------------------------------------------------------------- explicit words

def span_hits(ref_spans, est_spans, pad: float = 0.2) -> dict:
    """Count of (start, end) spans matched one-to-one when they overlap after padding both by `pad` seconds.

    Greedy over spans sorted by start. Returns prf counts (precision = share of predicted spans that are real,
    recall = share of the owner's spans found).
    """
    ref = sorted(ref_spans)
    est = sorted(est_spans)
    used = set()
    hit = 0
    for rs, re_ in ref:
        for j, (es, ee) in enumerate(est):
            if j in used:
                continue
            if es - pad <= re_ + pad and rs - pad <= ee + pad:
                used.add(j)
                hit += 1
                break
    return prf(hit, len(ref), len(est))


def sum_counts(items) -> dict:
    """Micro-average prf dicts (sum the counts, then recompute)."""
    n_hit = sum(i["n_hit"] for i in items)
    n_ref = sum(i["n_ref"] for i in items)
    n_est = sum(i["n_est"] for i in items)
    return prf(n_hit, n_ref, n_est)


# --------------------------------------------------------------------------- word error rate

def tokenize(text: str) -> list[str]:
    """Lower-case, drop punctuation and combining marks (Arabic tashkeel too), split on whitespace."""
    t = unicodedata.normalize("NFKD", str(text).casefold())
    t = "".join(c for c in t if not unicodedata.category(c).startswith(("P", "M", "S")))
    return t.split()


def word_error_rate(ref_text: str, hyp_text: str) -> dict:
    """(substitutions + deletions + insertions) / reference words, by Levenshtein distance over tokens."""
    r, h = tokenize(ref_text), tokenize(hyp_text)
    if not r:
        raise ValueError("empty reference")
    prev = list(range(len(h) + 1))
    for i, rw in enumerate(r, 1):
        cur = [i] + [0] * len(h)
        for j, hw in enumerate(h, 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (rw != hw))
        prev = cur
    return {"wer": prev[-1] / len(r), "errors": prev[-1], "n_ref": len(r), "n_hyp": len(h)}


def mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs) if xs else None
