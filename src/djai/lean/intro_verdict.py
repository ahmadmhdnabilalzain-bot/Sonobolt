"""A code-owned verdict per intro render (DJAI-427 to DJAI-433): "the code should check, not the agent".

``verdict(review)`` takes the dict ``intro_review.review_data`` returns (the numbers the review picture is drawn from)
and answers every picture-review rubric item that those numbers can measure with a named check:
``{"pass", "failed", "notes", "unmeasured", "last_bar_pass", "checks": {id: {"passed", "scope", "status", "measured",
"limit", "rubric", "where", "text"}}}``.

Rules:
- ``passed`` is the raw measurement: True or False, or None with ``reason: "not measured"`` when a number the check needs is
  missing from the review. What it *does* is set by ``scope`` and ``status`` (owner, DJAI-444):
  ``scope`` ``intro`` = a defect in the intro we generate or its join (can fail the song); ``source`` = a property of the
  original recording (noise floor, DC offset, a gap or peak in the untouched song body, the original's first transient):
  never a failure, reported as a note with the exact measurement; ``advisory`` = loudness (DJAI-435): a note, never a failure.
  ``status`` is ``pass``, ``fail`` (intro scope, ``passed`` False) or ``note`` (a source or advisory miss, or a number that
  was not measured: "not measured" is a note, not a failure).
- ``pass`` is True when no check has status ``fail`` and at least one check was measured (an empty review passes nothing).
  The last bar matters most (owner, DJAI-432): its checks carry ``"priority": "last_bar"``; ``last_bar_pass`` reports them
  on their own (no last-bar intro failure).
- Every ``fail`` and ``note`` carries ``text``: the check, the measured value, the limit, the time and the bar.beat in plain
  words (DJAI-437). A timing error above 25 ms that is still inside its 50 ms limit is a note on a passing check.
- Every limit is tagged ``[owner DJAI-xxx]`` when the owner stated it, ``[mine]`` when it is an estimate. The numbers
  underneath are heuristics measured on the rendered audio, not probabilities. A pass means "none of these measured flags
  fired", not "listening accepted" (DJAI-433 keeps the listening step).
- The fake-WAV / high-frequency ceiling check is dropped (DJAI-431: the product delivers MP3).

``python -m djai.lean.intro_verdict <out_dir>`` reads every ``*_review.json`` in the folder, prints a table and writes
``verdicts.json``; exit code 1 when any song fails. ``--recompute`` rebuilds the numbers from ``*_edit.wav`` and
``*_qa.json`` for renders whose review JSON holds only the page stub (the grid there is the QA plan's tempo anchored at
the switch, so the kick-grid numbers are approximate).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

NOT_MEASURED = "not measured"

# --- limits -------------------------------------------------------------------------------------------------------
KICK_TOL_MS = 50.0  # [owner DJAI-445] a kick this far off its grid line is off the grid (was 20 ms, DJAI-428/421)
TIMING_NOTE_MS = 25.0  # [owner DJAI-445] a measured timing error above this is an advisory note, never a failure
KICK_FLAGGED_SHARE_MAX = 0.10  # [mine] share of kicks allowed beyond the tolerance (the owner gave 20 ms, not a share)
KICK_MIN_FOUND = 4  # [mine] fewer kicks than this cannot judge a grid
INTRO_BARS = (8, 16)  # [owner DJAI-428] an 8 or 16 bar phrase
FIRST_BAR_BELOW_MAIN_DB = (
    3.0  # [mine] first-bar loudness this far under the main part = stripped start
)
FALSE_DROP_DB = 3.0  # [mine] main part at least this far above the intro (same limit as intro_review)
SLAM_LU = 6.0  # [mine] short-term loudness jump over the switch above this = a slam
SLAM_WIN_S = 1.0  # [mine] window each side of the switch
CLIP_DBTP_MAX = -1.0  # [owner DJAI-428/447] a true peak of the intro over this is clipping: one rule, -1 dBTP, same as intro_qa.PEAK_CEIL_DBTP
CLIP_TICKS_MAX = 0  # [mine] no tick allowed
DEAD_AIR_MAX_S = (
    0.05  # [owner DJAI-447] silence in our intro is limited to 50 ms (was 0.1 s)
)
SILENT_HOLE_MAX = (
    0  # [owner DJAI-427] no silent hole before or after the switch (zoom window)
)
CLICK_MAX = 0  # [owner DJAI-429] no click or pop at the loop joins and the seam
PHASE_LOSS_MIN_DB = (
    -3.0
)  # [mine] mono sum of the low band may lose at most this against the mean channel
LEAD_IN_REQUIRED = (
    True  # [owner DJAI-429] the first kick keeps its pre-transient lead-in
)
DC_MAX_DBFS = -50.0  # [mine] DC offset per channel under this
NOISE_FLOOR_MAX_DBFS = (
    -60.0
)  # [mine] level between kicks under this (no hiss filling the gaps)
LOW_DIFF_MAX_DB = (
    3.0  # [mine] left/right low-band level difference (intro_review's ONE_SIDED_DB)
)
LOW_CORR_MIN = 0.85  # [owner intro_qa.LOWEND_CORR_MIN] left/right low-band correlation; DJAI-430 asks only "not negative"
BEAT4_PEAK_MAX_DBFS = (
    -1.0
)  # [owner DJAI-432] beat 4 under this: headroom for beat 1 of the original
FIRST_TRANSIENT_MAX_MS = 50.0  # [owner DJAI-445] the original's first transient within 50 ms of the grid line (was 10 ms, DJAI-432); a note either way (DJAI-444)

_LAST_BAR = "last_bar"

# scope of each check (DJAI-444, DJAI-435): "intro" can fail; "source" and "advisory" are notes with the exact measurement.
_SCOPE = {
    "stripped_start": "advisory",
    "energy_ramp": "advisory",
    "loudness_slam": "advisory",  # loudness (DJAI-435)
    "dc_offset": "source",
    "noise_floor": "source",
    "lb_first_transient": "source",  # measure the original (DJAI-444)
}  # silent_hole and clipping split by time


def _g(d, *path):
    """``d[path[0]][path[1]]...`` or None when any step is missing."""
    for k in path:
        if isinstance(d, dict) and k in d:
            d = d[k]
        else:
            return None
    return d


def _at(r: dict, t) -> str:
    """``12.345 s (bar 5 beat 2)`` for output time ``t`` in review ``r`` (DJAI-437); just the seconds when the review has no switch."""
    from .intro_qa import where_text

    sw, bar = _g(r, "switch_s"), _g(r, "bar_s")
    if not _num(t):
        return "time not recorded"
    if not _num(sw) or not _num(bar) or bar <= 0:
        return f"{float(t):.3f} s"
    return where_text(float(t), float(sw), float(bar))


def _num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v == v


def _res(
    passed,
    measured,
    limit,
    rubric,
    *,
    priority: str | None = None,
    note: str | None = None,
    scope: str | None = None,
) -> dict:
    out = {"passed": passed, "measured": measured, "limit": limit, "rubric": rubric}
    if scope:
        out["scope"] = scope
    if passed is None:
        out["reason"] = NOT_MEASURED
    if priority:
        out["priority"] = priority
    if note:
        out["note"] = note
    return out


def _mean_window(t, v, a: float, b: float):
    vals = [x for tt, x in zip(t, v) if a <= tt < b and _num(x) and x > -70]
    return sum(vals) / len(vals) if vals else None


def _loud(review: dict):
    t, v = _g(review, "loudness", "t"), _g(review, "loudness", "lufs")
    return (
        (t, v)
        if isinstance(t, list) and isinstance(v, list) and t and len(t) == len(v)
        else (None, None)
    )


# --- the checks ---------------------------------------------------------------------------------------------------


def _grid_kicks(r: dict) -> dict:
    lim = (
        f"at most {KICK_FLAGGED_SHARE_MAX:.0%} of kicks beyond {KICK_TOL_MS:g} ms from their grid line "
        f"[owner DJAI-445 for 50 ms; share limit mine], at least {KICK_MIN_FOUND} kicks found"
    )
    fl, of = _g(r, "kicks", "flagged"), _g(r, "kicks", "of")
    if not _num(fl) or not _num(of) or of < KICK_MIN_FOUND:
        return _res(
            None, {"flagged": fl, "of": of}, lim, "DJAI-428 1 (beat grid on the kicks)"
        )
    share = fl / of
    m = {"flagged": fl, "of": of, "share": round(share, 3)}
    marks = [
        k
        for k in (_g(r, "kicks", "marks") or [])
        if isinstance(k, dict) and _num(k.get("offset_ms"))
    ]
    note = None
    if marks:
        worst = max(marks, key=lambda k: abs(k["offset_ms"]))
        m["max_abs_offset_ms"] = round(abs(worst["offset_ms"]), 2)
        m["worst_kick_s"] = worst.get("attack_s", worst.get("beat_s"))
        if abs(worst["offset_ms"]) > TIMING_NOTE_MS:
            note = (
                f"advisory: the worst kick is {worst['offset_ms']:+.1f} ms off its grid line at "
                f"{_at(r, m['worst_kick_s'])} (above {TIMING_NOTE_MS:g} ms; the failure limit is {KICK_TOL_MS:g} ms)"
            )
    return _res(
        share <= KICK_FLAGGED_SHARE_MAX,
        m,
        lim,
        "DJAI-428 1 (beat grid on the kicks)",
        note=note,
    )


def _intro_length(r: dict) -> dict:
    lim = f"a whole {INTRO_BARS[0]} or {INTRO_BARS[1]} bars, 32 or 64 beats [owner DJAI-428]"
    v = _g(r, "intro", "whole_8_or_16")
    m = {"bars": _g(r, "intro", "bars"), "beats": _g(r, "intro", "beats")}
    return _res(
        None if v is None else bool(v), m, lim, "DJAI-428 1 (odd phrase lengths)"
    )


def _stripped_start(r: dict) -> dict:
    lim = f"bar 1 at least {FIRST_BAR_BELOW_MAIN_DB:g} LU under the main part [mine; the owner asked for a stripped start, DJAI-428]"
    t, v = _loud(r)
    main, bar = _g(r, "mix", "level", "main_lufs"), _g(r, "bar_s")
    if t is None or not _num(main) or not _num(bar) or bar <= 0:
        return _res(None, None, lim, "DJAI-428 1 (stripped back start)")
    first = _mean_window(t, v, 0.0, float(bar))
    if first is None:
        return _res(None, None, lim, "DJAI-428 1 (stripped back start)")
    return _res(
        first <= main - FIRST_BAR_BELOW_MAIN_DB,
        {"bar1_lufs": round(first, 2), "main_lufs": main},
        lim,
        "DJAI-428 1 (stripped back start)",
    )


def _bass_gradual(r: dict) -> dict:
    lim = "bar 1 low band not within 6 dB of the loudest bar (a gradual entrance) [mine, intro_review BASS_BLOCK_DB; owner DJAI-428 asks gradual]"
    v = _g(r, "intro", "bass_block")
    return _res(
        None if v is None else not bool(v),
        {"bass_block": v, "bass_db_per_bar": _g(r, "intro", "bass_db_per_bar")},
        lim,
        "DJAI-428 2 (too much red early on)",
    )


def _energy_ramp(r: dict) -> dict:
    lim = f"main part at least {FALSE_DROP_DB:g} LU above the intro [mine]"
    ramp = _g(r, "mix", "level", "ramp_db")
    return _res(
        None if not _num(ramp) else ramp >= FALSE_DROP_DB,
        {"ramp_db": ramp},
        lim,
        "DJAI-428 2 (sudden volume spikes) / DJAI-430 3 (false drop intro)",
    )


def _loudness_slam(r: dict) -> dict:
    lim = f"short-term loudness {SLAM_WIN_S:g} s after the switch at most {SLAM_LU:g} LU over the {SLAM_WIN_S:g} s before [mine]"
    t, v = _loud(r)
    sw = _g(r, "switch_s")
    if t is None or not _num(sw):
        return _res(None, None, lim, "DJAI-428 2 (sudden volume spikes)")
    before, after = (
        _mean_window(t, v, sw - SLAM_WIN_S, sw),
        _mean_window(t, v, sw, sw + SLAM_WIN_S),
    )
    if before is None or after is None:
        return _res(None, None, lim, "DJAI-428 2 (sudden volume spikes)")
    jump = after - before
    return _res(
        jump <= SLAM_LU,
        {"jump_lu": round(jump, 2)},
        lim,
        "DJAI-428 2 (sudden volume spikes)",
    )


def _clipping(r: dict) -> dict:
    lim = (
        f"{CLIP_TICKS_MAX} true-peak ticks over {CLIP_DBTP_MAX:g} dBTP in the intro we generate (before the switch) "
        "[owner DJAI-428/447; count mine]; a tick in the untouched song body is a note"
    )
    ticks, thr = _g(r, "clipping", "ticks"), _g(r, "clipping", "thresh_dbtp")
    if not isinstance(ticks, list) or not _num(thr):
        return _res(None, {"thresh_dbtp": thr}, lim, "DJAI-428 3 (brickwall clipping)")
    if (
        thr > CLIP_DBTP_MAX + 1e-9
    ):  # an older review recorded only the ticks above a looser threshold
        return _res(
            None,
            {"thresh_dbtp": thr},
            lim,
            "DJAI-428 3 (brickwall clipping)",
            note=f"the review recorded ticks only above {thr:g} dBTP, the limit is {CLIP_DBTP_MAX:g} dBTP",
        )
    sw = _g(r, "switch_s")
    ticks = (
        [c for c in ticks if isinstance(c, dict) and _num(c.get("t"))]
        if ticks and isinstance(ticks[0], dict)
        else ticks
    )
    intro = [c for c in ticks if not _num(sw) or not isinstance(c, dict) or c["t"] < sw]
    body = [c for c in ticks if c not in intro]
    m = {
        "ticks_over": len(ticks),
        "intro_ticks_over": len(intro),
        "body_ticks_over": len(body),
        "thresh_dbtp": thr,
    }
    first = (
        (intro or body)[0]
        if (intro or body) and isinstance((intro or body)[0], dict)
        else None
    )
    if first is not None:
        m["first_t"] = first["t"]
        m["first_dbtp"] = first.get("dbtp")
    return _res(
        len(intro) <= CLIP_TICKS_MAX,
        m,
        lim,
        "DJAI-428 3 (brickwall clipping)",
        scope="intro" if intro or not body else "source",
        note=None
        if intro or not body
        else f"{len(body)} tick(s) over {CLIP_DBTP_MAX:g} dBTP in the untouched song body (original recording)",
    )


def _dead_air(r: dict) -> dict:
    lim = f"first sound within {DEAD_AIR_MAX_S:g} s of the start [owner DJAI-447: silence in our intro at most 50 ms]"
    v = _g(r, "intro", "dead_air_s")
    return _res(
        None if not _num(v) else v <= DEAD_AIR_MAX_S,
        {"dead_air_s": v},
        lim,
        "DJAI-428 3 (dead air at the start)",
    )


def _silent_hole(r: dict) -> dict:
    lim = (
        f"{SILENT_HOLE_MAX} digital silences of 150 ms or more in the intro we generate (before the switch) [owner DJAI-427, DJAI-447]; "
        "a gap inside the untouched song body is a note [owner DJAI-444]"
    )
    s = _g(r, "silences")
    if not isinstance(s, list):
        return _res(
            None,
            {"silences": s},
            lim,
            "DJAI-427 (no silent hole before or after the switch)",
        )
    sw = _g(r, "switch_s")
    pairs = [
        x
        for x in s
        if isinstance(x, (list, tuple)) and len(x) == 2 and _num(x[0]) and _num(x[1])
    ]
    intro = [x for x in pairs if not _num(sw) or x[0] < sw]
    body = [x for x in pairs if x not in intro]
    m = {"silences": s, "intro_silences": len(intro), "body_silences": len(body)}
    if intro or body:
        a0, b0 = (intro or body)[0]
        m["first_start_s"], m["first_length_s"] = a0, round(b0 - a0, 3)
    return _res(
        len(intro) <= SILENT_HOLE_MAX,
        m,
        lim,
        "DJAI-427 (no silent hole before or after the switch)",
        scope="intro" if intro or not body else "source",
        note=None
        if intro or not body
        else f"{len(body)} silent gap(s) in the untouched song body (original recording)",
    )


def _seam_clicks(r: dict) -> dict:
    lim = f"{CLICK_MAX} sample-jump clicks at the loop joins and the switch [owner DJAI-429]"
    c = _g(r, "seam", "click_count")
    return _res(
        None if not _num(c) else c <= CLICK_MAX,
        {"click_count": c},
        lim,
        "DJAI-429 1 (zero-crossing clicks and pops)",
    )


def _phase_cancel(r: dict) -> dict:
    lim = f"mono sum of the low band loses at most {-PHASE_LOSS_MIN_DB:g} dB against the channels [mine]"
    v = _g(r, "seam", "mono_low_loss_db")
    return _res(
        None if not _num(v) else v >= PHASE_LOSS_MIN_DB,
        {"mono_low_loss_db": v},
        lim,
        "DJAI-429 1 (phase cancellation)",
    )


def _lead_in(r: dict) -> dict:
    lim = "the first kick keeps a pre-transient lead-in [owner DJAI-429]"
    v = _g(r, "seam", "first_kick", "lead_in")
    return _res(
        None if v is None else bool(v) == LEAD_IN_REQUIRED,
        {"lead_in": v},
        lim,
        "DJAI-429 2 (pre-transient gap)",
    )


def _double_downbeat(r: dict) -> dict:
    lim = "one downbeat at the switch, not two attacks within a 1/16 note [owner DJAI-429]"
    v = _g(r, "seam", "double_downbeat", "double")
    return _res(
        None if v is None else not bool(v),
        {"double": v, "min_gap_ms": _g(r, "seam", "double_downbeat", "min_gap_ms")},
        lim,
        "DJAI-429 2 (double-downbeat clashes)",
    )


def _dc_offset(r: dict) -> dict:
    lim = f"DC offset under {DC_MAX_DBFS:g} dBFS per channel [mine]"
    v = _g(r, "seam", "dc_db")
    if not isinstance(v, list) or not v or not all(_num(x) for x in v):
        return _res(None, v, lim, "DJAI-429 3 (DC offset)")
    return _res(max(v) <= DC_MAX_DBFS, {"dc_db": v}, lim, "DJAI-429 3 (DC offset)")


def _noise_floor(r: dict) -> dict:
    lim = f"level between kicks under {NOISE_FLOOR_MAX_DBFS:g} dBFS [mine]"
    v = _g(r, "seam", "noise_floor_db")
    return _res(
        None if not _num(v) else v <= NOISE_FLOOR_MAX_DBFS,
        {"noise_floor_db": v},
        lim,
        "DJAI-429 3 (over-compressed sausage: noise between kicks)",
    )


def _low_one_sided(r: dict) -> dict:
    lim = f"left/right low-band level difference at most {LOW_DIFF_MAX_DB:g} dB [mine; owner DJAI-430 asks mono bass]"
    v = _g(r, "mix", "low_lr", "diff_db")
    return _res(
        None if not _num(v) else abs(v) <= LOW_DIFF_MAX_DB,
        {"diff_db": v},
        lim,
        "DJAI-430 1 (asymmetrical left/right bass)",
    )


def _low_phase(r: dict) -> dict:
    lim = f"left/right low-band correlation at least {LOW_CORR_MIN:g} [owner intro_qa.LOWEND_CORR_MIN; DJAI-430 asks not negative]"
    v = _g(r, "mix", "low_lr", "corr")
    return _res(
        None if not _num(v) else v >= LOW_CORR_MIN,
        {"corr": v},
        lim,
        "DJAI-430 1 (out-of-phase stereo)",
    )


def _sub_rumble(r: dict) -> dict:
    lim = "sub-30 Hz level in the gaps not within 20 dB of its level at the kicks (no rolling hills) [owner DJAI-430; 20 dB mine]"
    v = _g(r, "mix", "sub30", "hills")
    return _res(
        None if v is None else not bool(v),
        {"hills": v, "sub30_db": _g(r, "mix", "sub30", "db")},
        lim,
        "DJAI-430 2 (sub-bass rumble)",
    )


def _turnaround(r: dict) -> dict:
    lim = "the last 2 bars differ from bar 1 by at least 1 dB in some band [mine; owner DJAI-430 asks a visibly distinct turnaround]"
    v = _g(r, "mix", "last_bars", "identical")
    return _res(
        None if v is None else not bool(v),
        {"identical": v, "band_change_db": _g(r, "mix", "last_bars", "band_change_db")},
        lim,
        "DJAI-430 3 (missing turnaround markers)",
    )


def _lb_shape(r: dict) -> dict:
    lim = "kind is riser or drum drop, not flat [owner DJAI-432]"
    k = _g(r, "last_bar", "kind")
    return _res(
        None if not isinstance(k, str) else not k.startswith("flat"),
        {"kind": k, "hf_slope_db_per_beat": _g(r, "last_bar", "hf_slope_db_per_beat")},
        lim,
        "DJAI-432 1 (drum drop or riser shape)",
        priority=_LAST_BAR,
    )


def _lb_headroom(r: dict) -> dict:
    lim = f"beat 4 peak under {BEAT4_PEAK_MAX_DBFS:g} dBFS [owner DJAI-432]"
    v = _g(r, "last_bar", "beat4_peak_dbfs")
    return _res(
        None if not _num(v) else v < BEAT4_PEAK_MAX_DBFS,
        {
            "beat4_peak_dbfs": v,
            "beat1_original_dbfs": _g(r, "last_bar", "beat1_original_dbfs"),
        },
        lim,
        "DJAI-432 2 (brickwall slam, no headroom)",
        priority=_LAST_BAR,
    )


def _lb_tail(r: dict) -> dict:
    lim = "the tail is not still within 20 dB of the beat-4 peak in the last 10 ms (cut-off at the bar line) [mine; owner DJAI-432 asks no slice at the line]"
    v = _g(r, "last_bar", "tail", "crosses_line")
    return _res(
        None if v is None else not bool(v),
        {"crosses_line": v, "db_at_line": _g(r, "last_bar", "tail", "db_at_line")},
        lim,
        "DJAI-432 2 (cut-off delay or reverb tails)",
        priority=_LAST_BAR,
    )


def _lb_bass_vocal(r: dict) -> dict:
    lim = "bass on beat 4 at least 3 dB under the vocal pickup (or no pickup) [mine; owner DJAI-432 asks the bass to duck]"
    bv = _g(r, "last_bar", "bass_vs_vocal")
    if not isinstance(bv, dict) or "flag" not in bv:
        return _res(
            None, None, lim, "DJAI-432 2 (clashing vocal pickups)", priority=_LAST_BAR
        )
    return _res(
        not bool(bv["flag"]),
        {"bass_minus_vocal_db": bv.get("bass_minus_vocal_db")},
        lim,
        "DJAI-432 2 (clashing vocal pickups)",
        priority=_LAST_BAR,
    )


def _lb_first_transient(r: dict) -> dict:
    lim = (
        f"the original's first transient within {FIRST_TRANSIENT_MAX_MS:g} ms of the grid line, one spike [owner DJAI-445 for 50 ms, DJAI-432]; "
        "it is the original recording, so a miss is a note [owner DJAI-444]"
    )
    ft = _g(r, "last_bar", "first_transient")
    if not isinstance(ft, dict) or "flag" not in ft:
        return _res(
            None,
            None,
            lim,
            "DJAI-432 3 (micro-gap or overlap at the splice)",
            priority=_LAST_BAR,
        )
    off = ft.get("offset_ms")
    note = None
    if not bool(ft["flag"]) and _num(off) and abs(off) > TIMING_NOTE_MS:
        note = (
            f"advisory: the original's first transient is {off:+.1f} ms from the grid line (above {TIMING_NOTE_MS:g} ms; "
            f"the limit is {FIRST_TRANSIENT_MAX_MS:g} ms)"
        )
    return _res(
        not bool(ft["flag"]),
        {
            "offset_ms": off,
            "attacks": ft.get("attacks"),
            "kind": ft.get("kind"),
        },
        lim,
        "DJAI-432 3 (micro-gap or overlap at the splice)",
        priority=_LAST_BAR,
        note=note,
    )


CHECKS = {
    "grid_kicks": _grid_kicks,
    "intro_length": _intro_length,
    "stripped_start": _stripped_start,
    "bass_gradual": _bass_gradual,
    "energy_ramp": _energy_ramp,
    "loudness_slam": _loudness_slam,
    "clipping": _clipping,
    "dead_air": _dead_air,
    "silent_hole": _silent_hole,
    "seam_clicks": _seam_clicks,
    "phase_cancel": _phase_cancel,
    "lead_in": _lead_in,
    "double_downbeat": _double_downbeat,
    "dc_offset": _dc_offset,
    "noise_floor": _noise_floor,
    "low_one_sided": _low_one_sided,
    "low_phase": _low_phase,
    "sub_rumble": _sub_rumble,
    "turnaround": _turnaround,
    "lb_shape": _lb_shape,
    "lb_headroom": _lb_headroom,
    "lb_tail": _lb_tail,
    "lb_bass_vs_vocal": _lb_bass_vocal,
    "lb_first_transient": _lb_first_transient,
}


def _where(cid: str, r: dict, res: dict) -> str:
    """Where in the output the check looked: the time and bar.beat of the offending spot when the review records it, else
    the span it measured (DJAI-437)."""
    sw, bar = _g(r, "switch_s"), _g(r, "bar_s")
    m = res.get("measured") if isinstance(res.get("measured"), dict) else {}
    if not _num(sw) or not _num(bar):
        return "time not recorded in the review"
    whole = f"the whole intro, {_at(r, 0.0)} to {_at(r, sw)}"
    if cid == "grid_kicks":
        return (
            f"worst kick at {_at(r, m['worst_kick_s'])}"
            if _num(m.get("worst_kick_s"))
            else whole
        )
    if cid in ("stripped_start", "bass_gradual", "dead_air", "lead_in"):
        return f"bar 1, {_at(r, 0.0)}"
    if cid in (
        "intro_length",
        "energy_ramp",
        "loudness_slam",
        "double_downbeat",
        "lb_first_transient",
    ):
        return f"the switch, {_at(r, sw)}"
    if cid == "clipping":
        return (
            f"first tick at {_at(r, m['first_t'])}" if _num(m.get("first_t")) else whole
        )
    if cid == "silent_hole":
        return (
            f"first silence at {_at(r, m['first_start_s'])}"
            if _num(m.get("first_start_s"))
            else whole
        )
    if cid == "seam_clicks":
        bad = [
            c["t"]
            for c in (_g(r, "seam", "clicks") or [])
            if isinstance(c, dict) and c.get("click") and _num(c.get("t"))
        ]
        return (
            f"click at {_at(r, bad[0])}"
            if bad
            else f"the loop joins and the switch ({_at(r, sw)})"
        )
    if cid == "turnaround":
        return f"the last 2 bars, from {_at(r, sw - 2 * bar)}"
    if cid == "lb_headroom":
        return f"beat 4 of the last bar, {_at(r, sw - bar / 4)}"
    if cid.startswith("lb_"):
        return f"the last bar, from {_at(r, sw - bar)}"
    return whole


def _fmt_measured(m) -> str:
    if isinstance(m, dict):
        return (
            ", ".join(
                f"{k} {v}"
                for k, v in m.items()
                if k not in ("silences", "bass_db_per_bar")
            )
            or "nothing recorded"
        )
    return "nothing recorded" if m is None else str(m)


def _describe(cid: str, r: dict, res: dict) -> str:
    """The plain-words reason (DJAI-437): the check, what was measured, the limit, where, and the scope."""
    scope = res["scope"]
    head = {"fail": "FAILED", "note": "note", "pass": "passed"}[res["status"]]
    if res["passed"] is None:
        body = f"not measured ({res.get('note') or 'a number the check needs is missing from the review'})"
    else:
        body = f"measured {_fmt_measured(res['measured'])}; limit {res['limit']}"
        if res.get("note"):
            body += f"; {res['note']}"
    tail = {
        "source": " This is the original recording, not our intro: a note, never a failure.",
        "advisory": " Loudness is advisory: a note, never a failure.",
    }.get(scope, "")
    return f"{cid} {head} ({scope}): {body}; where: {res['where']}.{tail}"


def verdict(review: dict) -> dict:
    """The code's verdict on one render's review numbers (see the module docstring)."""
    review = review if isinstance(review, dict) else {}
    checks = {}
    for cid, fn in CHECKS.items():
        try:
            res = fn(review)
        except (
            TypeError,
            ValueError,
            KeyError,
            ZeroDivisionError,
        ) as exc:  # a malformed number is unmeasured, not a pass
            res = {**_res(None, None, "", "n/a"), "error": type(exc).__name__}
        res.setdefault("scope", _SCOPE.get(cid, "intro"))
        if res["passed"] is True:
            res["status"] = "pass"
        elif res["passed"] is False and res["scope"] == "intro":
            res["status"] = "fail"
        else:  # a source or advisory miss, or a number that was not measured: a note (DJAI-444)
            res["status"] = "note"
        try:
            res["where"] = _where(cid, review, res)
        except (TypeError, ValueError, KeyError):
            res["where"] = "time not recorded in the review"
        res["text"] = (
            _describe(cid, review, res)
            if res["status"] != "pass" or res.get("note")
            else ""
        )
        checks[cid] = res
    failed = [c for c, v in checks.items() if v["status"] == "fail"]
    unmeasured = [c for c, v in checks.items() if v["passed"] is None]
    advisory = [
        c
        for c, v in checks.items()
        if v["scope"] == "advisory" and v["passed"] is False
    ]
    notes = [
        {"check": c, "scope": v["scope"], "text": v["text"]}
        for c, v in checks.items()
        if v["text"] and v["status"] != "fail"
    ]
    lb = [c for c, v in checks.items() if v.get("priority") == _LAST_BAR]
    return {
        "pass": not failed and len(unmeasured) < len(checks),
        "failed": failed,
        "advisory": advisory,
        "notes": notes,
        "unmeasured": unmeasured,
        "last_bar_pass": not any(c in failed for c in lb),
        "last_bar_failed": [c for c in lb if c in failed],
        "reasons": [checks[c]["text"] for c in failed],
        "checks": checks,
    }


# --- folder entry -------------------------------------------------------------------------------------------------


def recompute_review(folder: Path, stem: str) -> dict | None:
    """Rebuild ``review_data`` from ``<stem>_edit.wav`` and ``<stem>_qa.json`` (the plan's bpm and switch time). The beat
    grid is the plan's tempo anchored at the switch (approximate: the render's own re-tracked beats are not on disk) and the
    loop joins are unknown, so the kick-grid and click numbers are estimates. None when a file is missing.
    """
    wav, qa = folder / f"{stem}_edit.wav", folder / f"{stem}_qa.json"
    if not wav.is_file() or not qa.is_file():
        return None
    import numpy as np
    import soundfile as sf

    from . import intro_review

    plan = json.loads(qa.read_text()).get("plan") or {}
    entry, bpm = plan.get("entry_s"), plan.get("bpm")
    if not entry or not bpm:
        return None
    x, rate = sf.read(str(wav), dtype="float32", always_2d=True)
    x = x[: int((float(entry) + intro_review.MAIN_S + 2.0) * rate)]
    per = 60.0 / float(bpm)
    beats = np.arange(float(entry) - int(float(entry) / per) * per, len(x) / rate, per)
    rep = {
        "entry_s": float(entry),
        "beats": beats.tolist(),
        "bpm": float(bpm),
        "seams_s": [],
    }
    return json.loads(json.dumps(intro_review.review_data(x, rate, rep), default=float))


def load_review(path: Path, recompute: bool = False) -> dict:
    """The review numbers for ``<stem>_review.json``: the file itself when it holds them, else ``<stem>_review_data.json``,
    else (``recompute``) rebuilt from the edit audio, else the stub as is (every check unmeasured).
    """
    stem = path.name[: -len("_review.json")]
    d = json.loads(path.read_text())
    if "intro" in d or "last_bar" in d:
        return d
    side = path.with_name(stem + "_review_data.json")
    if side.is_file():
        return json.loads(side.read_text())
    if recompute:
        r = recompute_review(path.parent, stem)
        if r is not None:
            return r
    return d


def verdict_folder(folder: str | Path, recompute: bool = False) -> dict:
    folder = Path(folder)
    out = {}
    for p in sorted(folder.glob("*_review.json")):
        stem = p.name[: -len("_review.json")]
        out[stem] = verdict(load_review(p, recompute))
    return out


def format_table(res: dict) -> str:
    rows = [f"{'song':<22} {'verdict':<7} {'last bar':<8} failed / notes"]
    for song, v in res.items():
        rows.append(
            f"{song:<22} {'PASS' if v['pass'] else 'FAIL':<7} {'ok' if v['last_bar_pass'] else 'FAIL':<8} "
            f"{','.join(v['failed']) or '-'}"
            + (f" / notes: {len(v['notes'])}" if v["notes"] else "")
        )
        rows += [f"    {t}" for t in v["reasons"]]
        rows += [f"    {n['text']}" for n in v["notes"]]
    n_pass = sum(v["pass"] for v in res.values())
    rows.append(f"{n_pass} PASS, {len(res) - n_pass} FAIL of {len(res)}")
    return "\n".join(rows)


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    recompute = "--recompute" in args
    args = [a for a in args if a != "--recompute"]
    if len(args) != 1:
        print(
            "usage: python -m djai.lean.intro_verdict [--recompute] <out_dir>",
            file=sys.stderr,
        )
        return 2
    folder = Path(args[0])
    res = verdict_folder(folder, recompute)
    (folder / "verdicts.json").write_text(json.dumps(res, indent=1))
    print(format_table(res))
    return 0 if res and all(v["pass"] for v in res.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
