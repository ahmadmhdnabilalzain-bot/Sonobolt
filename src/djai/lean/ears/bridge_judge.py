"""The bridge judge: one rendered BPM-gap bridge (``bridge_beat.render_bridge``) in, per-rule pass/fail with the measured
values out, and a PASS / FAIL verdict, in the scratch judge's style (``scratch_judge``): blocking rules decide, advisory
rules are reported, "not_checked" fails a blocking rule in strict mode.

What it is: computable checks of the owner's bars for the bridge (DJAI-285: no hard jump the ear notices, the ride's rate
inside the lessons, key lock, A prepared by a filter sweep and echo, B's part on the 1, scratches audible but not harsh,
no clicks, no clipping, mono-safe lows) measured on the rendered layers. What it is not: an ear. PASS says the written
rules hold; it does not say it sounds good. Rule L1 (listening) is always "not_checked" and says so.

Rules (thresholds: research/bridge/DESIGN.md; "choice" = mine, not taught):
  BR1  ride rate, measured from the beat's own hits          BR6  levels: no hole, no jump
  BR2  beat continuity: every hit, no gap, no flam            BR7  true peak and clipping
  BR3  tempo at both ends, songs' hits on the beat's grid      BR8  clicks per layer
  BR4  B on the 1                                              BR9  mono-safe lows of the bridge's own layers
  BR5  A prepared: filter sweep and echo                       BR10 key lock (no layer resampled), declared
  SC1-SC5 the scratch layer: level, audible strokes, hand strokes, not harsh, golden gap; SC6 strokes on the grid (adv.)
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

import numpy as np
from scipy.signal import butter, sosfiltfilt

from . import scratch_judge as J

SR = 44100
RATE_MEAN = (1.6, 4.0)         # BR1: BPM/s, the lessons' measured means (L06 1.6 ... L09 4)
RATE_PEAK_MAX = 4.5            # BR1: the lessons' 4 BPM/s plus 0.5 for the attack detector's jitter (choice)
HIT_TOL_MS = 6.0               # BR2: a planned hit is found when an attack of its voice is this close (choice)
GAP_BEATS = 1.05               # BR2: no silence in the beat longer than one (local) beat
FLAM_MS = (8.0, 40.0)          # BR2: two attacks this far apart in one band are a flam (scratch judge: 12-40; stricter)
TEMPO_TOL = 0.003              # BR3: +-0.3 % of A's / B's tempo at the ends
GRID_MS = 10.0                 # BR3: median distance of the songs' own hits to the beat's 16ths
LAND_MS = 15.0                 # BR4: B's first kick at the 1
LOWS_RETURN_DB = 6.0           # BR4: B's lows step up at least this much on the 1
SWEEP_DB = 12.0                # BR5: A's lows over its last 2 beats under their level 4 bars earlier
ECHO_MIN_DB = -30.0            # BR5: A's echo in the ride's first bar, re A's level
LOUD_HOLE_LU = 6.0             # BR6: no 3 s window more than this under the songs' level (choice)
LOUD_JUMP_LU = 4.0             # BR6: no change bigger than this between windows 1 s apart (choice)
TRUE_PEAK_MAX = -0.95          # BR7: the master's ceiling is -1 dBTP
SIDE_DB = -20.0                # BR9: side under mid below 150 Hz
SCRATCH_LU = (-5.0, 5.0)       # SC1: the scratch judge's provisional R10b window (DJAI-283)
HARSH_DB = 6.0                 # SC4: scratch over music at 2.5-6 kHz, p90 over strokes (choice)
HARSH_BAND = (2500.0, 6000.0)
GOLDEN_MS = 20.0               # SC5 (scratch judge R7)
STROKE_GRID_MS = 15.0          # SC6


@dataclass
class Context:
    a_bpm: float
    b_bpm: float
    t_layin: float                 # clip time of the first lay-in bar
    t_bar0: float                  # A's chorus end = the ride's start
    t_ride_end: float
    t_b_in: float                  # B's intro starts to come in
    t_land: float                  # B's vocal bar, the 1
    planned: list[tuple[float, str]]   # (time, voice) of every beat hit
    grid16: list[float]            # the tempo map's 16ths from the lay-in to the landing (clip seconds)
    beat_times: list[float]        # the tempo map's beats over the same span
    b_vocal_onset: float | None = None
    playback_ratio: dict = field(default_factory=dict)
    stroke_speeds: list[dict] | None = None
    scratch_onsets: list[float] | None = None


@dataclass
class Rule:
    id: str
    title: str
    blocking: bool
    status: str
    measured: dict = field(default_factory=dict)
    threshold: str = ""
    note: str = ""


def _m(x):
    return J.mono(x)


def _band(x, lo, hi, sr=SR):
    sos = butter(4, [lo, hi], btype="band", fs=sr, output="sos") if hi else butter(4, lo, btype="high", fs=sr, output="sos")
    return sosfiltfilt(sos, _m(x))


def _rms_db(x):
    x = np.asarray(x, np.float64)
    return float(10 * np.log10(np.mean(x ** 2) + 1e-20)) if x.size else -200.0


def _seg(x, t0, t1, sr=SR):
    return np.asarray(x)[max(0, int(t0 * sr)):max(0, int(t1 * sr))]


def _att(x, sr=SR, **kw):
    return [a["t"] for a in J.attacks(x, sr, **kw)]


def measured_tempo(times: np.ndarray, beat_times: np.ndarray, tol_s: float = HIT_TOL_MS / 1000) -> tuple[np.ndarray, np.ndarray]:
    """(mid time, BPM) for each pair of consecutive map beats both matched by an attack within ``tol_s``."""
    times = np.asarray(times, float)
    if times.size == 0:
        return np.zeros(0), np.zeros(0)
    found = []
    for b in beat_times:
        j = int(np.argmin(np.abs(times - b)))
        found.append(times[j] if abs(times[j] - b) <= tol_s else np.nan)
    found = np.array(found)
    ok = ~np.isnan(found[:-1]) & ~np.isnan(found[1:])
    d = np.diff(found)
    return ((found[:-1] + found[1:]) / 2)[ok], (60.0 / d)[ok]


def rate_curve(t: np.ndarray, bpm: np.ndarray, window_beats: int = 4) -> np.ndarray:
    """d(BPM)/dt from a least-squares line over ``window_beats`` consecutive measured beats (centred)."""
    out = np.full(len(t), np.nan)
    h = window_beats // 2
    for i in range(len(t)):
        a, b = max(0, i - h), min(len(t), i + h + 1)
        if b - a >= 3 and t[b - 1] - t[a] > 0:
            out[i] = np.polyfit(t[a:b], bpm[a:b], 1)[0]
    return out


def judge(mix: np.ndarray, parts: dict[str, np.ndarray], voices: dict[str, np.ndarray], refs: dict[str, np.ndarray],
          ctx: Context, *, strict: bool = True, sr: int = SR) -> dict:
    """``parts``: the layers at their mix level (a, a_fx, beat, b, scratch, scratch_wet), times the master gain;
    ``voices``: the beat's voices (kick, snare, hat), same gain; ``refs``: A and B unedited at the same placement and gain
    ("a", "b") for the click and grid checks. Times are clip seconds."""
    rules: list[Rule] = []

    def add(rid, title, blocking, status, measured=None, threshold="", note=""):
        rules.append(Rule(rid, title, blocking, status, J._py(measured or {}), threshold, note))

    beat = _m(parts["beat"])
    # ---- BR2 every planned hit, per voice; then the tempo from them (BR1)
    found_t, missing = [], []
    det = {v: np.array(_att(voices[v], sr, rise_db=9.0, rise_ms=15.0, floor_rel_db=-40.0, min_gap_ms=40.0,
                            smooth_ms=J.PERC_SMOOTH_MS if v == "kick" else None)) for v in voices}
    for t, v in ctx.planned:
        d = det.get(v, np.zeros(0))
        if d.size and np.min(np.abs(d - t)) <= HIT_TOL_MS / 1000:
            found_t.append(d[np.argmin(np.abs(d - t))])
        else:
            missing.append(round(t, 3))
    span = (ctx.t_layin, ctx.t_land)
    on = np.array(sorted(t for t in found_t if span[0] <= t <= span[1]))
    beat_s = np.asarray(ctx.beat_times, float)
    local = np.interp(on[:-1], beat_s[:-1], np.diff(beat_s)) if on.size > 1 else np.zeros(0)
    gaps = [(round(on[i], 3), round(on[i + 1] - on[i], 3)) for i in range(len(on) - 1) if on[i + 1] - on[i] > GAP_BEATS * local[i]]
    # flams: the beat against both songs, kick band and snare band
    songs = _m(parts["a"]) + _m(parts["b"]) + _m(parts.get("a_fx", np.zeros_like(parts["a"])))
    flams = []
    for (lo, hi), v in (((30.0, 150.0), "kick"), ((1000.0, 5000.0), "snare")):
        bt = np.array(_att(_band(voices[v], lo, hi, sr), sr, rise_db=9.0, rise_ms=20.0, floor_rel_db=-30.0,
                           smooth_ms=J.PERC_SMOOTH_MS if v == "kick" else None))
        st = np.array(_att(_band(songs, lo, hi, sr), sr, rise_db=9.0, rise_ms=20.0, floor_rel_db=-30.0,
                           smooth_ms=J.PERC_SMOOTH_MS if v == "kick" else None))
        for t in bt:
            if st.size and span[0] - 1 <= t <= span[1] + 1:
                d = np.min(np.abs(st - t)) * 1000
                if FLAM_MS[0] <= d <= FLAM_MS[1]:
                    flams.append(dict(t=round(float(t), 3), band=v, ms=round(float(d), 1)))
    add("BR2", "beat continuity: every hit sounds, no gap, no flam", True,
        "pass" if not missing and not gaps and not flams else "fail",
        dict(planned=len(ctx.planned), missing=len(missing), missing_at=missing[:8], gaps=gaps[:8], flams=flams[:8]),
        f"0 missing (+-{HIT_TOL_MS:g} ms per voice), no gap > {GAP_BEATS:g} beat, no {FLAM_MS[0]:g}-{FLAM_MS[1]:g} ms pair")
    # ---- BR1 the ride's rate from the measured hits on the beats
    tt, bb = measured_tempo(np.array(sorted(found_t)), beat_s)
    rc = rate_curve(tt, bb)
    ride = (tt >= ctx.t_bar0) & (tt <= ctx.t_ride_end)
    if ride.sum() >= 3:
        r_peak = float(np.nanmax(np.abs(rc[ride])))
        r_mean = abs(ctx.b_bpm - ctx.a_bpm) / (ctx.t_ride_end - ctx.t_bar0)
        ok = RATE_MEAN[0] <= r_mean <= RATE_MEAN[1] and r_peak <= RATE_PEAK_MAX
        add("BR1", "ride rate inside the lessons (measured from the beat's hits)", True, "pass" if ok else "fail",
            dict(mean_bpm_s=r_mean, peak_bpm_s=r_peak, ride_s=ctx.t_ride_end - ctx.t_bar0, beats_measured=int(ride.sum())),
            f"mean {RATE_MEAN[0]:g}-{RATE_MEAN[1]:g} BPM/s, peak <= {RATE_PEAK_MAX:g} BPM/s",
            "mean over the ride's span; peak from 4-beat least-squares slopes of the measured beat tempo")
    else:
        add("BR1", "ride rate inside the lessons (measured from the beat's hits)", True, "fail",
            dict(beats_measured=int(ride.sum())), note="too few beats with hits in the ride to measure")
    # ---- BR3 both ends, and the songs' own hits on the beat's grid
    lay = (tt < ctx.t_bar0 - 0.1)
    hold = (tt > ctx.t_ride_end + 0.1) & (tt < ctx.t_land)
    ea = float(np.median(bb[lay]) / ctx.a_bpm - 1) if lay.any() else None
    eb = float(np.median(bb[hold]) / ctx.b_bpm - 1) if hold.any() else None
    g16 = np.asarray(ctx.grid16, float)

    def grid_dev(x, t0, t1):
        # the songs' snare/hat band (1-8 kHz), unsmoothed: sharp attacks (the smoothed kick detector times kicks ~10 ms
        # late, measured on these songs)
        a = np.array(_att(_band(x, 1000.0, 8000.0, sr), sr, rise_db=9.0, rise_ms=15.0, floor_rel_db=-20.0))
        a = a[(a >= t0) & (a <= t1)]
        if not a.size:
            return None, 0
        return float(np.median([np.min(np.abs(g16 - t)) for t in a]) * 1000), int(a.size)

    da, na = grid_dev(refs["a"], ctx.t_layin, ctx.t_bar0)
    db_, nb = grid_dev(refs["b"], ctx.t_b_in, ctx.t_land)
    ok = (ea is not None and abs(ea) <= TEMPO_TOL and eb is not None and abs(eb) <= TEMPO_TOL and da is not None
          and da <= GRID_MS and (db_ is None or db_ <= GRID_MS))
    add("BR3", "tempo = A's at the start and B's at the end; the songs' own hits on the beat's grid", True,
        "pass" if ok else "fail",
        dict(layin_tempo_error=ea, hold_tempo_error=eb, a_hits_to_grid_ms=da, a_hits=na, b_hits_to_grid_ms=db_, b_hits=nb),
        f"|error| <= {100 * TEMPO_TOL:g} %, median hit-to-16th <= {GRID_MS:g} ms (songs' 1-8 kHz attacks)",
        "B's intro has no hits there (only its tempo is checked)" if db_ is None else "")
    # ---- BR4 B on the 1
    b_low = _band(refs["b"], 30.0, 150.0, sr)
    ba = np.array(_att(b_low, sr, rise_db=9.0, rise_ms=25.0, floor_rel_db=-20.0, smooth_ms=J.PERC_SMOOTH_MS))
    near = ba[(ba >= ctx.t_land - 0.06) & (ba <= ctx.t_land + 0.3)] if ba.size else ba
    land_ms = float((near[0] - ctx.t_land) * 1000) if near.size else None
    bar_b = 240.0 / ctx.b_bpm
    bp_low = _band(parts["b"], 30.0, 150.0, sr)
    step = _rms_db(_seg(bp_low, ctx.t_land, ctx.t_land + bar_b)) - _rms_db(_seg(bp_low, ctx.t_land - bar_b, ctx.t_land - 0.02))
    after = max(_rms_db(_seg(voices["kick"], ctx.t_land + 0.01, ctx.t_land + bar_b)),
                _rms_db(_seg(voices["snare"], ctx.t_land + 0.01, ctx.t_land + bar_b)))
    peak_k = _rms_db(_seg(voices["kick"], ctx.t_bar0, ctx.t_land)) if np.any(voices["kick"]) else 0.0
    voc = None if ctx.b_vocal_onset is None else float(ctx.b_vocal_onset - ctx.t_land)
    beat_b = 60.0 / ctx.b_bpm
    ok = (land_ms is not None and abs(land_ms) <= LAND_MS and step >= LOWS_RETURN_DB and after <= peak_k - 50
          and voc is not None and -beat_b <= voc <= beat_b)
    add("BR4", "B lands on the 1: its kick on the 1, its lows in, the beat's kick and snare out, its vocal there", True,
        "pass" if ok else "fail",
        dict(b_first_kick_ms=land_ms, b_lows_step_db=step, beat_after_1_db=after - peak_k, b_vocal_from_1_s=voc),
        f"kick within {LAND_MS:g} ms, lows +{LOWS_RETURN_DB:g} dB, beat >= 50 dB down, vocal within one beat")
    # ---- BR5 A prepared: the sweep and the echo
    bar_a = 240.0 / ctx.a_bpm
    a_low = _band(parts["a"], 30.0, 150.0, sr)
    sweep = _rms_db(_seg(a_low, ctx.t_bar0 - bar_a / 2, ctx.t_bar0 - 0.02)) - _rms_db(_seg(a_low, ctx.t_layin, ctx.t_layin + bar_a))
    a_lvl = _rms_db(_seg(_m(parts["a"]), ctx.t_layin, ctx.t_bar0))
    fx = _m(parts.get("a_fx", np.zeros_like(parts["a"])))
    echo1 = _rms_db(_seg(fx, ctx.t_bar0, ctx.t_bar0 + bar_a)) - a_lvl
    echo_b = _rms_db(_seg(fx, ctx.t_b_in + 2 * bar_b, ctx.t_land)) - a_lvl
    add("BR5", "A prepared: its lows swept out before the 1, its echo carries into the ride", True,
        "pass" if sweep <= -SWEEP_DB and echo1 >= ECHO_MIN_DB else "fail",
        dict(a_lows_last_2_beats_db=sweep, echo_first_ride_bar_db=echo1, echo_under_b_db=echo_b),
        f"lows <= -{SWEEP_DB:g} dB, echo >= {ECHO_MIN_DB:g} dB re A")
    # ---- BR6 levels: short-term loudness
    win, hop = 3.0, 0.5
    starts = np.arange(0.0, len(mix) / sr - win, hop)
    st = np.array([J.k_loudness(_seg(mix, s, s + win), sr) for s in starts])
    mid = starts + win / 2
    pre = st[(mid < ctx.t_layin) & np.isfinite(st)]
    post = st[(mid > ctx.t_land + win / 2) & np.isfinite(st)]
    ref = float(np.median(np.concatenate([pre, post]))) if (pre.size + post.size) else float(np.nanmedian(st))
    inside = (mid >= ctx.t_layin) & (mid <= ctx.t_land + win / 2)
    hole = float(np.nanmin(st[inside]) - ref) if inside.any() else 0.0
    jumps = np.abs(st[2:] - st[:-2])
    jump = float(np.nanmax(jumps)) if jumps.size else 0.0
    jump_at = float(mid[2:][np.nanargmax(jumps)]) if jumps.size else None
    add("BR6", "levels: no hole in the bridge, no jump the ear notices", True,
        "pass" if hole >= -LOUD_HOLE_LU and jump <= LOUD_JUMP_LU else "fail",
        dict(songs_ref_lufs=ref, lowest_in_bridge_lu=hole, largest_1s_change_lu=jump, at_s=jump_at,
             curve=[(round(float(m_), 1), round(float(v), 1)) for m_, v in zip(mid[::4], st[::4])]),
        f"no 3 s window < -{LOUD_HOLE_LU:g} LU re the songs, no change > {LOUD_JUMP_LU:g} LU in 1 s")
    # ---- BR7 peaks
    tp = J.true_peak_db(mix)
    clipped = int(np.sum(np.abs(mix) >= 0.999))
    add("BR7", "no clipping, true peak under the ceiling", True, "pass" if tp <= TRUE_PEAK_MAX and clipped == 0 else "fail",
        dict(true_peak_dbtp=tp, clipped_samples=clipped), f"<= {TRUE_PEAK_MAX:g} dBTP, 0 clipped")
    # ---- BR8 clicks per layer
    clicks = {}
    for k in ("a", "b"):
        clicks[k] = [round(t, 3) for t in J.new_clicks(parts[k], refs[k], sr)]
    hits_t = np.array(sorted(t for t, _ in ctx.planned))
    clicks["beat"] = [round(t, 3) for t in J.click_spikes(beat, sr)
                      if not hits_t.size or np.min(np.abs(hits_t - t)) > 0.008]
    no_fx = mix - parts.get("a_fx", 0)
    clicks["a_fx"] = [round(t, 3) for t in J.new_clicks(mix, no_fx, sr)]
    if "scratch" in parts:
        sc = parts["scratch"] + parts.get("scratch_wet", 0)
        clicks["scratch"] = [round(t, 3) for t in J.new_clicks(mix, mix - sc, sr)]
    n_cl = sum(len(v) for v in clicks.values())
    add("BR8", "no clicks: none of the layers adds a click its source does not have", True, "pass" if n_cl == 0 else "fail",
        dict(clicks={k: v[:6] for k, v in clicks.items()}, total=n_cl),
        "0 (scratch judge's click detector: 4 kHz high-pass, second difference, 12 dB over the 6 ms around)")
    # ---- BR9 mono-safe lows of the bridge's own layers
    own = sum(parts[k] for k in ("beat", "a_fx", "scratch", "scratch_wet") if k in parts)
    lo = sosfiltfilt(butter(4, 150.0, fs=sr, output="sos"), own, axis=0)
    i0, i1 = int(ctx.t_layin * sr), int(ctx.t_land * sr)
    mid_db = _rms_db((lo[i0:i1, 0] + lo[i0:i1, 1]) / 2)
    side_db = _rms_db((lo[i0:i1, 0] - lo[i0:i1, 1]) / 2)
    lm = sosfiltfilt(butter(4, 150.0, fs=sr, output="sos"), mix, axis=0)
    mix_side = _rms_db((lm[i0:i1, 0] - lm[i0:i1, 1]) / 2) - _rms_db((lm[i0:i1, 0] + lm[i0:i1, 1]) / 2)
    add("BR9", "mono-safe lows: the bridge's own layers carry no side signal under 150 Hz", True,
        "pass" if side_db - mid_db <= SIDE_DB else "fail",
        dict(side_minus_mid_db=side_db - mid_db, mix_side_minus_mid_db=mix_side),
        f"side <= {SIDE_DB:g} dB re mid", "the songs' own lows are theirs (mix value reported, not judged)")
    # ---- BR10 key lock
    pr = ctx.playback_ratio
    add("BR10", "key lock: no song or loop resampled (no chipmunk)", True,
        "not_checked" if not pr else ("pass" if all(abs(v - 1.0) < 1e-9 for v in pr.values()) else "fail"),
        dict(playback_ratio=pr), "every layer at ratio 1.0", "declared by the renderer: songs placed, hits placed, "
        "loop repeats re-triggered and cut (never resampled)")
    # ---- the scratch layer
    if "scratch" in parts:
        dry = _m(parts["scratch"])
        sc = parts["scratch"] + parts.get("scratch_wet", 0)
        music = mix - sc
        span_s = J.audible_span(dry, sr=sr)
        if span_s is None:
            add("SC1", "scratch level", True, "fail", note="no audible scratch")
        else:
            l_s = J.k_loudness(_seg(sc, *span_s), sr)
            l_m = J.k_loudness(_seg(music, *span_s), sr)
            lk = l_s - l_m
            add("SC1", "scratch level: audible against the music, K-weighted", True,
                "pass" if SCRATCH_LU[0] <= lk <= SCRATCH_LU[1] else "fail", dict(scratch_minus_music_lu=lk, span_s=span_s),
                f"{SCRATCH_LU[0]:+g}..{SCRATCH_LU[1]:+g} LU (scratch judge R10b, provisional, DJAI-283)")
        segs = stroke_segments(dry, sr)
        margins, harsh = [], []
        for a, b in segs:
            i0_, i1_ = int(a * sr), int(b * sr)
            ds, ms_ = third_octave_db(dry[i0_:i1_], sr), third_octave_db(_m(music)[i0_:i1_], sr)
            margins.append(float(np.max(ds - ms_)))
            hs = _rms_db(_band(dry[i0_:i1_], *HARSH_BAND, sr)) if i1_ - i0_ > 64 else -200
            hm = _rms_db(_band(_m(music)[i0_:i1_], *HARSH_BAND, sr)) if i1_ - i0_ > 64 else -200
            harsh.append(hs - hm)
        add("SC2", "scratch audible: every stroke stands out of the music in some band", True,
            "pass" if segs and min(margins) >= 3.0 else "fail",
            dict(strokes=len(segs), worst_margin_db=min(margins) if margins else None,
                 median_margin_db=float(np.median(margins)) if margins else None),
            ">= 3 dB in one 1/3-octave band, 200 Hz-8 kHz (scratch judge R32)")
        if ctx.stroke_speeds is None:
            add("SC3", "each stroke is a hand movement", True, "not_checked", note="no stroke speeds")
        else:
            bad = [s for s in ctx.stroke_speeds if s["peak"] - s["min"] < 0.5 or s["peak"] < 1.3]
            add("SC3", "each stroke is a hand movement (its speed sweeps)", True,
                "pass" if ctx.stroke_speeds and not bad else "fail",
                dict(strokes=len(ctx.stroke_speeds), flat=len(bad)), "sweep >= 0.5x, peak >= 1.3x (scratch judge R33)")
        hp90 = float(np.percentile(harsh, 90)) if harsh else None
        add("SC4", "not harsh: the scratch does not dominate the music at 2.5-6 kHz", True,
            "pass" if hp90 is not None and hp90 <= HARSH_DB else "fail", dict(p90_db=hp90),
            f"p90 over strokes <= +{HARSH_DB:g} dB (choice)")
        tail = _seg(dry, ctx.t_land - GOLDEN_MS / 1000, ctx.t_land)
        quiet = _rms_db(tail) <= _rms_db(dry[np.abs(dry) > 0]) - 50 if np.any(dry) else True
        last = span_s[1] if span_s else None
        add("SC5", "golden gap: the scratch is silent before B's 1", True, "pass" if quiet else "fail",
            dict(last_audible_s=last, gap_ms=None if last is None else (ctx.t_land - last) * 1000),
            f">= {GOLDEN_MS:g} ms silent (scratch judge R7)")
        a_t = _att(dry, sr, smooth_ms=J.PERC_SMOOTH_MS)
        dev = [float(np.min(np.abs(g16 - t)) * 1000) for t in a_t if span[0] <= t <= span[1]]
        add("SC6", "the scratch's struck attacks on the beat's 16ths", False,
            "pass" if dev and np.median(dev) <= STROKE_GRID_MS else ("fail" if dev else "not_checked"),
            dict(attacks=len(dev), median_ms=float(np.median(dev)) if dev else None), f"median <= {STROKE_GRID_MS:g} ms")
    add("L1", "listening: it sounds smooth and lively to the owner", False, "not_checked",
        note="no rule replaces his ear; never reported as passed")
    return _verdict(rules, strict)


def stroke_segments(x: np.ndarray, sr: int = SR, rel_db: float = -20.0, gap_ms: float = 20.0,
                    min_ms: float = 15.0) -> list[tuple[float, float]]:
    """Strokes: runs of 5 ms frames within ``rel_db`` of the loudest frame, split by gaps >= ``gap_ms`` (as the scratch
    judge's R32 helper on the prototype branch)."""
    f = J.frames_db(x, 0.005, sr)
    on = f >= f.max() + rel_db
    out, start, last = [], None, None
    for i, v in enumerate(on):
        if v:
            if start is None:
                start = i
            elif (i - last) * 5.0 >= gap_ms:
                out.append((start, last + 1))
                start = i
            last = i
    if start is not None:
        out.append((start, last + 1))
    return [(a * 0.005, b * 0.005) for a, b in out if (b - a) * 5.0 >= min_ms]


def third_octave_db(x: np.ndarray, sr: int = SR, lo: float = 200.0, hi: float = 8000.0) -> np.ndarray:
    y = _m(x)
    n = max(len(y), 2048)
    P = np.abs(np.fft.rfft(y * np.hanning(len(y)), n)) ** 2 if len(y) else np.zeros(n // 2 + 1)
    f = np.fft.rfftfreq(n, 1 / sr)
    c = 1000.0 * 2 ** (np.arange(-15, 14) / 3)
    c = c[(c >= lo) & (c <= hi)]
    return np.array([J.db(P[(f >= k / 2 ** (1 / 6)) & (f < k * 2 ** (1 / 6))].sum() + 1e-20) for k in c])


def _verdict(rules: list[Rule], strict: bool) -> dict:
    failed = [r.id for r in rules if r.blocking and r.status == "fail"]
    missing = [r.id for r in rules if r.blocking and r.status == "not_checked"]
    verdict = "FAIL" if failed or (strict and missing) else "PASS"
    reasons = [f"{r.id} {r.title}: {J._brief(r)}" for r in rules if r.status == "fail"]
    if strict and missing:
        reasons.append("strict: not checked: " + ", ".join(missing))
    return dict(verdict=verdict, failed_blocking=failed, failed_advisory=[r.id for r in rules if not r.blocking and
                                                                           r.status == "fail"],
                not_checked=[r.id for r in rules if r.status == "not_checked"], reasons=reasons,
                rules=[asdict(r) for r in rules],
                note="computable rules only; L1 (his ear) is never checked here")
