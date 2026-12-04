"""Clean edit (PR-9, docs/analysis/ANALYSIS-SPEC.md): a censor-span list in the record, a renderer, a retry, checks.

Owner policy (3 Dec 2026): the customer chooses clean or explicit before generation; a clean order trims the EXACT
word only (no wider dip, no refused song); Arabic songs are always clean; a clean order is never shipped explicit.

Three layers, none of which touches the original audio:

* ``apply(ctx, lyrics)`` (called by the assembler after ``explicit.apply``) fills ``lyrics["clean"]`` with the
  **censor-span list**: ``{word, word_ids, start_s, end_s, category, action, term_id, time_source}``. It reads no
  audio and cuts nothing; it says what a render would cut.
* ``render(audio, sr, spans)`` returns an edited copy of the vocal stem, or of the full mix when there are no
  stems. ``mute`` silences ``[start, end)`` exactly; a raised-cosine fade of at most ``MAX_FADE_MS`` (5 ms) runs
  just OUTSIDE the span, so the span itself is digital silence and only the fades touch neighbouring audio.
  ``reverse`` plays the same exact span backwards, tapered inside the span. ``clean_mix`` re-sums our own stems.
* ``check_edit`` / ``clean_track`` measure the result (below) and run the retry: if the mute edit fails a check,
  the same exact spans are rendered once with ``reverse``; if that fails too, the result is ``failed`` and the
  failed-track rule of the order applies (not charged, reason shown). Nothing here ever returns the unedited audio
  as a clean version.

Checks, all computed from the original and the edited signal (``check_edit``):

1. span exactness: the edit changes nothing outside ``[start - fade, end + fade)`` (mute) or ``[start, end)``
   (reverse), bit for bit, and a mute leaves the span at exactly zero; tolerance = the fade plus one sample.
2. vocal energy inside every span dropped (mute: at least ``DROP_DB_MIN`` dB; reverse: zero-lag correlation with
   the original below ``REVERSE_CORR_MAX``), and the count of 10 ms frames above the song's own activity floor
   inside the span went to zero (mute).
3. collateral: each of the ``NEIGHBOURS`` words before and after every cut keeps at least ``COLLATERAL_MIN`` of its
   energy (the cut's own samples are left out of that energy).
4. no clicks: at the span edges the second difference (a high-pass) of the edited signal and of the removed signal
   stays within the song's own 99.9th percentile (or 1.5x the local original, whichever is larger).

Limits: these prove the signal was cut where the ASR said the word is and that the cut is technically clean. They
do not prove the listed word is gone from the sound: a word the ASR mis-timed leaks, and stems bleed. That is the
residual re-transcription check (``residual`` argument; needs an ASR, not run here). They do not prove the edit
sounds good: nobody has listened (DJAI-352). Thresholds are provisional and tuned on synthetic signals only.
"""
from __future__ import annotations

import copy

import numpy as np

from .schema import is_status_block, status_block

MAX_FADE_MS = 5.0
DEFAULT_FADE_MS = 5.0
DROP_DB_MIN = 40.0            # mute: energy inside the span must fall by at least this
REVERSE_CORR_MAX = 0.5        # reverse: |zero-lag correlation| of edited vs original inside the span
COLLATERAL_MIN = 0.95
NEIGHBOURS = 3
CLICK_FACTOR = 1.5
ACTIVITY_DB = -40.0           # a frame is "vocal active" above this level below the song's loudest frame
ACTIVITY_FRAME_MS = 10.0
METHODS = ("mute", "reverse")
_EPS = 1e-20

LIMITS = ("The censor-span times are the ASR word times (time_source 'asr'); a mis-timed word leaks or clips a "
          "neighbour. The checks prove the cut is where the record says and is technically clean, not that the "
          "word is gone from the sound or that it sounds good.",
          "A full-mix render (no stems) also removes whatever else plays inside the span.")


# ------------------------------------------------------------------ the censor-span list (record, no audio)
def censor_spans(lyrics: dict, action: str = "mute") -> list[dict]:
    """The non-destructive span list for ``lyrics`` (a block after ``explicit.apply``): word, start, end,
    category and action per cut. Times are the forced-alignment times when present, else the ASR times."""
    if action not in METHODS:
        raise ValueError(f"action must be one of {METHODS}")
    text = {w["id"]: str(w.get("text", "")) for w in lyrics.get("words") or [] if isinstance(w, dict) and "id" in w}
    out = []
    for hit in lyrics.get("explicit_spans") or []:
        a, b = hit.get("aligned_start_s"), hit.get("aligned_end_s")
        aligned = isinstance(a, (int, float)) and isinstance(b, (int, float))
        start, end = (float(a), float(b)) if aligned else (float(hit["start_s"]), float(hit["end_s"]))
        if not end > start:
            continue
        ids = list(hit.get("word_ids") or [])
        out.append({"word": " ".join(text.get(i, "") for i in ids).strip(), "word_ids": ids,
                    "start_s": round(start, 4), "end_s": round(end, 4), "category": hit.get("category"),
                    "action": action, "term_id": hit.get("term_id"),
                    "time_source": "forced_alignment" if aligned else hit.get("time_source", "asr")})
    out.sort(key=lambda s: s["start_s"])
    return out


def apply(ctx, lyrics: dict) -> dict:
    """``lyrics`` with ``clean`` filled in: the censor-span list, the method and the retry rule. Reads no audio."""
    expl = lyrics.get("explicit")
    if is_status_block(expl) or not isinstance(expl, bool):
        return {**lyrics, "clean": {**status_block("not_run", "explicit detection did not run"),
                                    "available": False}}
    base = {"method": "mute", "fade_ms": DEFAULT_FADE_MS, "retry": "reverse_once", "verified": False,
            "limits": list(LIMITS)}
    if lyrics.get("explicit_reason") == "arabic_song_clean_by_policy":
        clean = {**base, "available": True, "basis": "language_assumed_clean", "method": None, "spans": [],
                 "edited_spans": 0, "limits": ["Arabic songs are clean by policy; the track is not edited and "
                                                "English words in it are not checked."]}
    else:
        spans = censor_spans(lyrics)
        clean = {**base, "available": True, "spans": spans, "edited_spans": len(spans),
                 "basis": "censor_spans_planned" if spans else "no_listed_words_found"}
        if not spans:
            clean["method"] = None
    out = copy.deepcopy(lyrics)
    out["clean"] = clean
    return out


# ------------------------------------------------------------------ sample spans and the renderer
def _fade_samples(sr: int, fade_ms: float) -> int:
    if not 0.0 <= fade_ms <= MAX_FADE_MS:
        raise ValueError(f"fade_ms must be between 0 and {MAX_FADE_MS}")
    return int(round(fade_ms * sr / 1000.0))


def sample_spans(spans, sr: int, n: int) -> list[tuple[int, int]]:
    """Merged, sorted, clamped ``[start, end)`` sample ranges of ``spans`` (dicts with start_s/end_s)."""
    rng = []
    for s in spans:
        a = max(0, int(round(float(s["start_s"]) * sr)))
        b = min(n, int(round(float(s["end_s"]) * sr)))
        if b > a:
            rng.append((a, b))
    rng.sort()
    merged: list[list[int]] = []
    for a, b in rng:
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    return [(a, b) for a, b in merged]


def _fade_in(f: int) -> np.ndarray:
    """f gain values strictly between 0 and 1, rising (raised cosine)."""
    return 0.5 - 0.5 * np.cos(np.pi * np.arange(1, f + 1) / (f + 1))


def render(audio: np.ndarray, sr: int, spans, *, method: str = "mute", fade_ms: float = DEFAULT_FADE_MS) -> np.ndarray:
    """An edited copy of ``audio`` (n,) or (n, channels); the input is never modified.

    mute: ``[start, end)`` becomes exactly zero; the fades (<= 5 ms) lie outside it. reverse: the same span is
    played backwards, tapered inside the span. Sample positions are ``round(seconds * sr)``."""
    if method not in METHODS:
        raise ValueError(f"method must be one of {METHODS}")
    f = _fade_samples(sr, fade_ms)
    src = np.asarray(audio)
    out = src.copy()
    n = len(src)
    ranges = sample_spans(spans, sr, n)
    shape = (-1,) + (1,) * (src.ndim - 1)
    if method == "mute":
        gain = np.ones(n)
        for a, b in ranges:
            gain[a:b] = 0.0
            fa = min(f, a)
            if fa:
                gain[a - fa:a] = np.minimum(gain[a - fa:a], _fade_in(fa)[::-1])
            fb = min(f, n - b)
            if fb:
                gain[b:b + fb] = np.minimum(gain[b:b + fb], _fade_in(fb))
        hit = gain < 1.0
        out[hit] = (src[hit] * gain[hit].reshape(shape)).astype(src.dtype)
        return out
    for a, b in ranges:
        seg = src[a:b][::-1].astype(np.float64)
        fe = min(f, (b - a) // 2)
        if fe:
            w = np.ones(b - a)
            ramp = _fade_in(fe)
            w[:fe], w[b - a - fe:] = ramp, ramp[::-1]
            seg = seg * w.reshape(shape)
        out[a:b] = seg.astype(src.dtype)
    return out


def clean_mix(others, clean_vocal: np.ndarray) -> np.ndarray:
    """Our own stems re-summed: ``others`` (the stems without the vocal: a dict or list of arrays, or one array)
    plus the edited vocal, cut to the shortest length, same channel count as the vocal."""
    parts = list(others.values()) if isinstance(others, dict) else (
        list(others) if isinstance(others, (list, tuple)) else [others])
    parts = [np.asarray(p) for p in parts] + [np.asarray(clean_vocal)]
    n = min(len(p) for p in parts)
    total = np.zeros_like(parts[-1][:n], dtype=np.float64)
    for p in parts:
        total = total + p[:n].astype(np.float64)
    return total.astype(np.asarray(clean_vocal).dtype)


# ------------------------------------------------------------------ measurements
def _energy(x: np.ndarray, a: int, b: int) -> float:
    seg = np.asarray(x[a:b], dtype=np.float64)
    return float(np.sum(seg * seg))


def _energy_excluding(x: np.ndarray, a: int, b: int, holes) -> float:
    seg = np.asarray(x[a:b], dtype=np.float64)
    keep = np.ones(len(seg), bool)
    for ha, hb in holes:
        lo, hi = max(ha, a) - a, min(hb, b) - a
        if hi > lo:
            keep[lo:hi] = False
    return float(np.sum(seg[keep] ** 2))


def vocal_activity(x: np.ndarray, sr: int, *, floor_db: float = ACTIVITY_DB,
                   frame_ms: float = ACTIVITY_FRAME_MS) -> dict:
    """Per-frame activity of a vocal stem: frame length, hop (= frame), RMS per frame and the activity mask
    (frame RMS above ``floor_db`` below the loudest frame). Label-free; not a voice detector."""
    m = np.asarray(x, dtype=np.float64)
    m = m.mean(axis=1) if m.ndim == 2 else m
    h = max(1, int(round(frame_ms * sr / 1000.0)))
    nfr = len(m) // h
    rms = np.sqrt(np.mean(m[:nfr * h].reshape(nfr, h) ** 2, axis=1)) if nfr else np.zeros(0)
    peak = float(rms.max()) if nfr else 0.0
    return {"hop": h, "rms": rms, "floor": peak * 10 ** (floor_db / 20.0), "active": rms > max(peak * 10 ** (floor_db / 20.0), 1e-9)}


def _d2(x: np.ndarray) -> np.ndarray:
    m = np.asarray(x, dtype=np.float64)
    return np.abs(np.diff(m, n=2, axis=0)) if len(m) > 2 else np.zeros_like(m)


def _neighbours(words, ids, k: int) -> list[dict]:
    """The ``k`` words before the first and after the last of ``ids``, by id order, excluding flagged ids."""
    order = [w for w in words if isinstance(w, dict) and "id" in w]
    order.sort(key=lambda w: w["id"])
    idx = [i for i, w in enumerate(order) if w["id"] in ids]
    if not idx:
        return []
    before = [w for w in order[max(0, idx[0] - k):idx[0]] if w["id"] not in ids]
    after = [w for w in order[idx[-1] + 1:idx[-1] + 1 + k] if w["id"] not in ids]
    return before + after


def check_edit(original: np.ndarray, edited: np.ndarray, sr: int, spans, words=(), *, method: str = "mute",
               fade_ms: float = DEFAULT_FADE_MS, drop_db_min: float = DROP_DB_MIN,
               collateral_min: float = COLLATERAL_MIN, neighbours: int = NEIGHBOURS) -> dict:
    """Measure ``edited`` against ``original`` for the censor ``spans`` (dicts with start_s, end_s, word_ids).
    Returns ``{"ok": bool, "checks": {name: bool}, ...numbers}``; every threshold is an argument or a constant."""
    orig, edit = np.asarray(original), np.asarray(edited)
    if orig.shape != edit.shape:
        return {"ok": False, "checks": {"same_shape": False}, "reason": "edited audio changed length or channels"}
    n, f = len(orig), _fade_samples(sr, fade_ms)
    ranges = sample_spans(spans, sr, n)
    reach = f if method == "mute" else 0
    allowed = np.zeros(n, bool)
    for a, b in ranges:
        allowed[max(0, a - reach):min(n, b + reach)] = True
    diff = (orig != edit)
    diff = diff.any(axis=1) if diff.ndim == 2 else diff
    outside_changed = int(np.count_nonzero(diff & ~allowed))
    changed = np.flatnonzero(diff)
    spill = 0
    if len(changed) and ranges:
        spill = int(np.count_nonzero(diff & ~allowed))
    tol_ms = (f + 1) * 1000.0 / sr
    exact_zero = all(not np.any(edit[a:b]) for a, b in ranges) if method == "mute" else True

    per_span, drops = [], []
    for (a, b) in ranges:
        e0, e1 = _energy(orig, a, b), _energy(edit, a, b)
        item = {"start_s": a / sr, "end_s": b / sr, "energy_before": e0, "energy_after": e1}
        if e0 < 1e-12:
            item.update(drop_db=None, removed=True, note="span was silent before the edit")
        elif method == "mute":
            drop = 10 * np.log10((e0 + _EPS) / (e1 + _EPS))
            item.update(drop_db=float(drop), removed=bool(drop >= drop_db_min))
        else:
            x, y = np.asarray(orig[a:b], np.float64).ravel(), np.asarray(edit[a:b], np.float64).ravel()
            corr = float(abs(np.dot(x, y)) / (np.sqrt(np.dot(x, x) * np.dot(y, y)) + _EPS))
            item.update(correlation=corr, removed=bool(corr <= REVERSE_CORR_MAX and e1 > 0))
        per_span.append(item)
        drops.append(item["removed"])

    act_before = vocal_activity(orig, sr)
    act_after_floor = act_before["floor"]
    hop = act_before["hop"]
    after_rms = vocal_activity(edit, sr)["rms"]
    active_before = active_after = 0
    for a, b in ranges:
        lo, hi = -(-a // hop), min(len(after_rms), b // hop)        # frames wholly inside the span
        active_before += int(np.count_nonzero(act_before["active"][lo:hi]))
        active_after += int(np.count_nonzero(after_rms[lo:hi] > max(act_after_floor, 1e-9)))
    activity_ok = active_after == 0 if method == "mute" else True

    held = [(a, b) for a, b in ranges]
    ratios = []
    for sp in spans:
        for w in _neighbours(words, set(sp.get("word_ids") or []), neighbours):
            a, b = int(round(w["start_s"] * sr)), int(round(w["end_s"] * sr))
            a, b = max(0, a), min(n, b)
            e0 = _energy_excluding(orig, a, b, held)
            if b > a and e0 > 1e-12:
                ratios.append(_energy_excluding(edit, a, b, held) / e0)
    min_ratio = min(ratios) if ratios else None
    collateral_ok = all(r >= collateral_min for r in ratios)

    d2_orig = _d2(orig)
    global_limit = float(np.percentile(d2_orig, 99.9)) if d2_orig.size else 0.0
    d2_edit, d2_removed = _d2(edit), _d2(orig.astype(np.float64) - edit.astype(np.float64))
    margin = max(f, 1) + 16
    worst_edit = worst_removed = 0.0
    click_ok = True
    for a, b in ranges:
        for edge in (a, b):
            lo, hi = max(0, edge - margin), min(len(d2_edit), edge + margin)
            if hi <= lo:
                continue
            limit = max(global_limit, CLICK_FACTOR * float(d2_orig[lo:hi].max()))
            pe, pr = float(d2_edit[lo:hi].max()), float(d2_removed[lo:hi].max())
            worst_edit, worst_removed = max(worst_edit, pe / (limit + _EPS)), max(worst_removed, pr / (limit + _EPS))
            if pe > limit or pr > limit:
                click_ok = False

    checks = {"outside_untouched": outside_changed == 0, "span_exact": exact_zero and spill == 0,
              "energy_dropped": all(drops), "vocal_activity_gone": activity_ok,
              "collateral_ok": collateral_ok, "no_clicks": click_ok}
    return {"ok": all(checks.values()), "checks": checks, "method": method, "fade_ms": fade_ms,
            "span_tolerance_ms": tol_ms, "samples_changed_outside": outside_changed, "spans": per_span,
            "active_frames_before": active_before, "active_frames_after": active_after,
            "neighbour_min_energy_ratio": min_ratio, "neighbours_checked": len(ratios),
            "click_worst_ratio_edited": worst_edit, "click_worst_ratio_removed": worst_removed}


# ------------------------------------------------------------------ the whole job with the retry
def clean_track(audio: np.ndarray, sr: int, spans, words=(), *, fade_ms: float = DEFAULT_FADE_MS,
                residual=None) -> tuple[np.ndarray | None, dict]:
    """Edit ``audio`` (vocal stem, or the full mix when there are no stems) and return ``(edited, report)``.

    Mute first; if any check fails, the same exact spans are reversed once and re-checked; if that fails too,
    ``edited`` is None and ``report["status"]`` is ``failed`` (the failed-track rule: not charged, reason shown,
    never shipped explicit). ``residual(edited, spans)`` is an optional callable (a re-transcription) returning the
    spans whose word is still recognised; any left counts as a failed check. No spans: the audio is returned as is."""
    spans = list(spans)
    if not spans:
        return np.asarray(audio).copy(), {"status": "ok", "method": None, "attempts": [], "reason": "no spans to cut"}
    attempts = []
    for method in METHODS:
        edited = render(audio, sr, spans, method=method, fade_ms=fade_ms)
        rep = check_edit(audio, edited, sr, spans, words, method=method, fade_ms=fade_ms)
        if residual is not None:
            left = list(residual(edited, spans) or [])
            rep["checks"]["residual_clear"] = not left
            rep["residual_left"] = len(left)
            rep["ok"] = rep["ok"] and not left
        attempts.append({"method": method, "ok": rep["ok"], "failed_checks": [k for k, v in rep["checks"].items() if not v]})
        if rep["ok"]:
            return edited, {"status": "ok", "method": method, "retried": method != METHODS[0],
                            "attempts": attempts, "report": rep}
    return None, {"status": "failed", "method": None, "retried": True, "attempts": attempts,
                  "reason": "mute and the reverse retry both failed the checks; the track follows the failed-track rule"}
