"""Record block `key` (PR-4, docs/analysis/ANALYSIS-SPEC.md, section 3).

Camelot code, traditional name with a fixed spelling rule, a correlation margin (a heuristic, never a
probability), the runner-up and an ambiguity flag. The estimator is `setplan.estimate_key` (chroma CQT x
Krumhansl-Kessler profiles); no second method is added because none has been measured better.

Spelling rule (`SPELLING`): the spelling with the fewest accidentals in its key signature. Major:
C Db D Eb E F F# G Ab A Bb B. Minor: C C# D D# E F F# G G# A Bb B. Where flats and sharps tie (six each)
sharps win: F# major, D# minor.

`build(ctx)` reads `profile.json` (written by `setplan.song_profile`, which already ran `estimate_key` on
the played section) and does not touch audio. `from_estimate` and `estimate` are the pure parts.
"""
from __future__ import annotations

from .schema import status_block

MAJOR_NAMES = ("C", "Db", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B")
MINOR_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "Bb", "B")
SPELLING = {"major": MAJOR_NAMES, "minor": MINOR_NAMES}

# runner-up within this margin AND a relative or fifth-neighbour key => ambiguous. A chosen constant, not
# calibrated on labelled songs (none exist yet); revisit with the PR-4 measurement.
AMBIGUOUS_MARGIN = 0.10
METHOD = ("chroma_cqt 36 bins/oct x Krumhansl-Kessler profiles on OTHER+BASS stems, played section; "
          "margin = best minus second correlation (heuristic, not a probability)")


def camelot_from_key(tonic_pc: int, mode: str) -> str:
    pc = int(tonic_pc) % 12
    if mode == "minor":
        pc = (pc + 3) % 12              # relative major shares the number
    return f"{(8 + 7 * pc) % 12 or 12}{'A' if mode == 'minor' else 'B'}"


def key_from_camelot(code: str) -> tuple[int, str]:
    """Inverse of `camelot_from_key`: (tonic pitch class, mode)."""
    s = str(code).strip().upper()
    num, letter = int(s[:-1]), s[-1]
    if not 1 <= num <= 12 or letter not in "AB":
        raise ValueError(f"not a Camelot code: {code!r}")
    pc = 0
    for cand in range(12):
        if camelot_from_key(cand, "major") == f"{num}B":
            pc = cand
            break
    if letter == "A":
        return (pc - 3) % 12, "minor"
    return pc, "major"


def traditional_name(tonic_pc: int, mode: str) -> str:
    return f"{SPELLING[mode][int(tonic_pc) % 12]} {mode}"


def _relation(a: str, b: str) -> str:
    na, la, nb, lb = int(a[:-1]), a[-1], int(b[:-1]), b[-1]
    d = min(abs(na - nb) % 12, 12 - abs(na - nb) % 12)
    if d == 0:
        return "same" if la == lb else "relative"
    if d == 1:
        return "fifth" if la == lb else "diagonal"
    return "other"


def describe(camelot: str) -> dict:
    pc, mode = key_from_camelot(camelot)
    return {"camelot": camelot_from_key(pc, mode), "traditional": traditional_name(pc, mode),
            "tonic": SPELLING[mode][pc], "mode": mode}


def from_estimate(est: dict) -> dict:
    """Record block from a `setplan.estimate_key` result (or the same fields out of `profile.json`)."""
    camelot = est.get("camelot")
    if not camelot:
        return status_block("not_run", "no key estimate (silent or missing input)")
    base = describe(camelot)
    margin = float(est.get("confidence", est.get("key_conf", 0.0)) or 0.0)
    ru = est.get("runner_up") or None
    runner, ambiguous = None, False
    if ru and ru.get("camelot"):
        rel = _relation(base["camelot"], ru["camelot"])
        runner = {**describe(ru["camelot"]), "relation": rel}
        ambiguous = rel in ("relative", "fifth") and margin < AMBIGUOUS_MARGIN
    return {**base, "enharmonic": base["traditional"], "margin": round(margin, 4), "runner_up": runner,
            "ambiguous": ambiguous, "changes": [], "method": METHOD}


def estimate(stems_or_mix, rate: int) -> dict:
    """Run `setplan.estimate_key` and return the record block."""
    from ..setplan import estimate_key
    return from_estimate(estimate_key(stems_or_mix, rate))


WINDOW_S = 30.0
MIN_SPAN_S = 10.0
SECTION_NOTE = ("per-span estimate on short audio: chroma is thin (about 30 s), margins are low and "
                "'ambiguous' fires often; a heuristic for change detection, not a second key")


def spans_for(structure: dict | None, duration_s: float | None) -> tuple[str, list[tuple[float, float]]]:
    """('sections', spans) from structure.json sections that carry start_s/end_s, else ('fixed_30s', windows)."""
    secs = [(float(x["start_s"]), float(x["end_s"])) for x in ((structure or {}).get("sections") or [])
            if isinstance(x, dict) and isinstance(x.get("start_s"), (int, float))
            and isinstance(x.get("end_s"), (int, float)) and x["end_s"] - x["start_s"] >= MIN_SPAN_S]
    if secs:
        return "sections", secs
    n, out, t = float(duration_s or 0.0), [], 0.0
    while t < n:
        end = min(t + WINDOW_S, n)
        if end - t >= MIN_SPAN_S or not out:
            out.append((t, end))
        t += WINDOW_S
    return "fixed_30s", [(a, b) for a, b in out if b - a >= MIN_SPAN_S]


def section_keys(loader, spans, basis: str) -> dict:
    """Key per span. ``loader(start_s, end_s) -> (stems_or_mix, rate)``. Spans with no key are skipped.
    Returns the fields to merge into the key block."""
    rows = []
    for a, b in spans:
        blk = estimate(*loader(a, b))
        if blk.get("status"):
            continue
        rows.append({"start": round(a, 3), "end": round(b, 3), "camelot": blk["camelot"],
                     "traditional": blk["traditional"], "margin": blk["margin"], "ambiguous": blk["ambiguous"]})
    return {"section_keys": rows, "section_keys_basis": basis, "section_keys_note": SECTION_NOTE}


def build(ctx) -> dict:
    prof = ((getattr(ctx, "caches", None) or {})).get("profile")
    if not prof:
        return status_block("not_run", "profile.json missing")
    detail = prof.get("key_detail") or {}
    block = from_estimate({"camelot": prof.get("camelot"), "key_conf": prof.get("key_conf"),
                           "runner_up": detail.get("runner_up")})
    loader = getattr(ctx, "audio_loader", None)
    if loader is not None and "status" not in block:
        caches = ctx.caches or {}
        dur = ((caches.get("analysis") or {}).get("source") or {}).get("duration_s")
        basis, spans = spans_for(caches.get("structure"), dur)
        if spans:
            block.update(section_keys(loader, spans, basis))
    return block
