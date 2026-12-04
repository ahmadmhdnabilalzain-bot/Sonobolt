"""A code-owned verdict per intro render (DJAI-427 to DJAI-433): "the code should check, not the agent".

``verdict(review)`` takes the dict ``intro_review.review_data`` returns (the numbers the review picture is drawn from)
and answers every picture-review rubric item that those numbers can measure with a named check:
``{"pass", "failed", "unmeasured", "last_bar_pass", "checks": {id: {"passed", "measured", "limit", "rubric"}}}``.

Rules:
- ``passed`` is True or False, or None with ``reason: "not measured"`` when a number the check needs is missing from the
  review. Unmeasured is never a silent pass: the song's ``pass`` needs every check measured and passed.
- The last bar matters most (owner, DJAI-432): its checks carry ``"priority": "last_bar"``, and any of them failing fails
  the song, as does any other failing check; ``last_bar_pass`` reports them on their own.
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
KICK_TOL_MS = (
    20.0  # [owner DJAI-428/421] a kick this far off its grid line is off the grid
)
KICK_FLAGGED_SHARE_MAX = 0.10  # [mine] share of kicks allowed beyond the tolerance (the owner gave 20 ms, not a share)
KICK_MIN_FOUND = 4  # [mine] fewer kicks than this cannot judge a grid
INTRO_BARS = (8, 16)  # [owner DJAI-428] an 8 or 16 bar phrase
FIRST_BAR_BELOW_MAIN_DB = (
    3.0  # [mine] first-bar loudness this far under the main part = stripped start
)
FALSE_DROP_DB = 3.0  # [mine] main part at least this far above the intro (same limit as intro_review)
SLAM_LU = 6.0  # [mine] short-term loudness jump over the switch above this = a slam
SLAM_WIN_S = 1.0  # [mine] window each side of the switch
CLIP_DBTP_MAX = -1.0  # [owner DJAI-428] a true peak over this is clipping; the owner stated "-1 dBTP" via the coordinator
CLIP_TICKS_MAX = 0  # [mine] no tick allowed
DEAD_AIR_MAX_S = 0.10  # [owner DJAI-428] "even half a second of silence throws off a DJ"; 0.1 s is [mine]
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
FIRST_TRANSIENT_MAX_MS = 10.0  # [owner DJAI-432] the original's first transient within about 10 ms of the grid line

_LAST_BAR = "last_bar"


def _g(d, *path):
    """``d[path[0]][path[1]]...`` or None when any step is missing."""
    for k in path:
        if isinstance(d, dict) and k in d:
            d = d[k]
        else:
            return None
    return d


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
) -> dict:
    out = {"passed": passed, "measured": measured, "limit": limit, "rubric": rubric}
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
        f"[owner DJAI-428/421 for 20 ms; share limit mine], at least {KICK_MIN_FOUND} kicks found"
    )
    fl, of = _g(r, "kicks", "flagged"), _g(r, "kicks", "of")
    if not _num(fl) or not _num(of) or of < KICK_MIN_FOUND:
        return _res(
            None, {"flagged": fl, "of": of}, lim, "DJAI-428 1 (beat grid on the kicks)"
        )
    share = fl / of
    return _res(
        share <= KICK_FLAGGED_SHARE_MAX,
        {"flagged": fl, "of": of, "share": round(share, 3)},
        lim,
        "DJAI-428 1 (beat grid on the kicks)",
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
        f"{CLIP_TICKS_MAX} true-peak ticks over the review's threshold ({CLIP_DBTP_MAX:g} dBTP asked by the owner via the coordinator; "
        "the review records ticks only above its own threshold, -0.3 dBTP = intro_qa PEAK_CEIL_DBTP) [owner DJAI-428; count mine]"
    )
    ticks, thr = _g(r, "clipping", "ticks"), _g(r, "clipping", "thresh_dbtp")
    if not isinstance(ticks, list) or not _num(thr):
        return _res(None, {"thresh_dbtp": thr}, lim, "DJAI-428 3 (brickwall clipping)")
    return _res(
        len(ticks) <= CLIP_TICKS_MAX,
        {"ticks_over": len(ticks), "thresh_dbtp": thr},
        lim,
        "DJAI-428 3 (brickwall clipping)",
    )


def _dead_air(r: dict) -> dict:
    lim = f"first sound within {DEAD_AIR_MAX_S:g} s of the start [owner DJAI-428 for the rule; limit mine]"
    v = _g(r, "intro", "dead_air_s")
    return _res(
        None if not _num(v) else v <= DEAD_AIR_MAX_S,
        {"dead_air_s": v},
        lim,
        "DJAI-428 3 (dead air at the start)",
    )


def _silent_hole(r: dict) -> dict:
    lim = f"{SILENT_HOLE_MAX} digital silences of 150 ms or more in the zoom window [owner DJAI-427]"
    s = _g(r, "silences")
    return _res(
        None if not isinstance(s, list) else len(s) <= SILENT_HOLE_MAX,
        {"silences": s},
        lim,
        "DJAI-427 (no silent hole before or after the switch)",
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
    lim = f"the original's first transient within {FIRST_TRANSIENT_MAX_MS:g} ms of the grid line, one spike [owner DJAI-432]"
    ft = _g(r, "last_bar", "first_transient")
    if not isinstance(ft, dict) or "flag" not in ft:
        return _res(
            None,
            None,
            lim,
            "DJAI-432 3 (micro-gap or overlap at the splice)",
            priority=_LAST_BAR,
        )
    return _res(
        not bool(ft["flag"]),
        {
            "offset_ms": ft.get("offset_ms"),
            "attacks": ft.get("attacks"),
            "kind": ft.get("kind"),
        },
        lim,
        "DJAI-432 3 (micro-gap or overlap at the splice)",
        priority=_LAST_BAR,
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


def verdict(review: dict) -> dict:
    """The code's verdict on one render's review numbers (see the module docstring)."""
    checks = {}
    for cid, fn in CHECKS.items():
        try:
            checks[cid] = fn(review if isinstance(review, dict) else {})
        except (
            TypeError,
            ValueError,
            KeyError,
            ZeroDivisionError,
        ) as exc:  # a malformed number is unmeasured, not a pass
            checks[cid] = {**_res(None, None, "", "n/a"), "error": type(exc).__name__}
    failed = [c for c, v in checks.items() if v["passed"] is False]
    unmeasured = [c for c, v in checks.items() if v["passed"] is None]
    lb = [c for c, v in checks.items() if v.get("priority") == _LAST_BAR]
    return {
        "pass": not failed and not unmeasured,
        "failed": failed,
        "unmeasured": unmeasured,
        "last_bar_pass": all(checks[c]["passed"] is True for c in lb),
        "last_bar_failed": [c for c in lb if c in failed],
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
    rows = [f"{'song':<22} {'verdict':<7} {'last bar':<8} failed / unmeasured"]
    for song, v in res.items():
        rows.append(
            f"{song:<22} {'PASS' if v['pass'] else 'FAIL':<7} {'ok' if v['last_bar_pass'] else 'FAIL':<8} "
            f"{','.join(v['failed']) or '-'}"
            + (f" / unmeasured: {len(v['unmeasured'])}" if v["unmeasured"] else "")
        )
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
