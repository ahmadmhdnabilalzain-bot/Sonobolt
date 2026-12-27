"""Critic 4 -- levels and dynamics.

* **Seam steps**: EBU R128 short-term loudness (3 s, ungated, every 0.25 s).
  Outgoing level = median over the last ~8 s of its solo part; incoming =
  median over the first ~10 s after the handover. |step| > 1.5 LU is reported
  (task brief; ~1 LU is the loudness JND and EBU R128's broadcast tolerance),
  0.3 at 1.5 LU -> 0.9 at 5 LU. Overlap bulge (> +2 LU over the outgoing solo)
  and dip (< -3 LU) too.
* **Incoming audibility in the overlap** (DJAI-055 "I don't hear the second
  song"): deck envelopes, incoming vs outgoing full-band level in overlap bars
  1-4; more than 8 dB under = buried (0.3 at 8 dB -> 0.8 at 14 dB). Calibrated
  on the DJ's set28c verdict "incoming song hard to hear" (``calibration.json``;
  the seams he heard sit 8-13 dB under). Between 8 and 10 dB the seam loudness
  must agree: if the overlap is >= 1.5 LU louder than the outgoing solo, the
  incoming audibly adds to the mix and is not reported.
* **After the handover** (the owner's notes of 5 Nov 2026; blends only, ``_after_handover``). All three thresholds
  sit between his bad joins and his fine ones (31 -> 34, 36 -> 37), which are very few: provisional.
  - *Swell*: bars 5-8 after the handover vs bars 1-4, with a seam ride on that deck, > 3 LU (0.3 -> 0.9 at 6). The
    seam step's first 10 s can't see a ride coming back after them. Measured 5.1 LU on both 39 -> 31 and 34 -> 36
    ("volume increased after the transition"), 0.5 and -0.7 on the fine ones. A song's own lift with no ride is
    not reported: a chorus may lift.
  - *Landing dip*: 1 s loudness, lowest of [-2, +3] s around the handover under the median of [-8, -2] s, > 1.75 LU
    (0.3 -> 0.8 at 5). "A small drop in loudness when the 2nd song came in" measured 2.1, the fine ones 0.4 and 1.4.
  - *Width jump*: side level of bars 1-4 after the handover over the outgoing solo, > 7 dB (0.4 -> 0.8 at 12). "Felt
    louder once the transition finished" (40 -> 35) measured no LU step and +9.1 dB, the fine ones +2.8 and +5.5.
* **Joins inside a song** (DJ-edit): 3 s before vs after; > 3 LU drop.
* **Per-song loudness vs the set**: integrated loudness of each song's solo
  part of the finished mix vs the median; > 1.5 LU.
* **True peak** (4x oversampled) above the report's ceiling (+0.2 dB slack).
* **Limiter activity** (``master.limiter``): max gain reduction > 3 dB or > 25 %
  of the time limited -- mastering practice: 1-2 dB of brickwall reduction is
  transparent, beyond ~3-4 dB on dense material transients flatten and the
  mix pumps. Also PLR (true peak - integrated loudness) < 6 dB (the floor of the EDM band).
* **Whole mix too quiet**: integrated more than 13 LU under the report's ceiling, i.e. below -19 LUFS at the
  -6 dBTP ceiling: the quietest correct master there is a live/organic one at PLR 12 (owner decision 3 Dec 2026,
  ``mastering.py``: ceiling -6 dBTP, PLR 6-8 EDM / 8-12 organic, so -14 LUFS is normal and -12 LUFS is loud).
* **Dead air**: 0.4 s windows below -55 dBFS RMS inside the mix (0.9);
  holes: short-term loudness > 10 LU below the surrounding 10 s for < 3 s.
* **Energy flow** (DJAI-071): per-song energy 0..1 from ``energy.json``
  (``energy.score_features``) when the analysis dirs are found, else a mix
  proxy (loudness + onset density + brightness of each solo part, scaled to
  the set). A drop > 0.15 from one song to the next is reported.
"""
from __future__ import annotations

import json

import numpy as np
from scipy.ndimage import median_filter

from .. import energy
from ..standard_level import TARGET_LUFS
from .common import ENV_RATE, SR, Finding, db, ramp, short_term_lufs
from .stream import true_peak_db           # = levels.true_peak_db, read chunk by chunk

SEAM_LU = 1.5
JOIN_LU = 3.0
SONG_LU = 1.5
GR_DB = 3.0
GR_FRACTION = 0.25
DEAD_DBFS = -55.0
ENDING_S = 3.0             # near silence with nothing after it is the last song's own ending, up to this long
TARGET_SLACK_LU = 0.5            # a file this near the published loudness is at it
QUIET_BELOW_CEILING_LU = 13.0   # the quietest correct master: PLR 12 (organic band) plus 1 LU of slack
PLR_FLOOR_DB = 6.0              # the EDM band's floor (mastering.PLR_EDM)
ENERGY_DROP = 0.15
BURIED_DB = 8.0
SWELL_LU = 3.0
LANDING_LU = 1.75
WIDTH_JUMP_DB = 7.0


def _median_in(t, v, a, b):
    m = (t >= a) & (t <= b) & np.isfinite(v) & (v > -70)
    return float(np.median(v[m])) if m.sum() >= 3 else None


def _side_db(x: np.ndarray) -> float | None:
    p = float(np.mean(np.square(0.5 * (x[:, 0].astype(np.float64) - x[:, 1])))) if len(x) else 0.0
    return float(db(p)) if p > 1e-12 else None


def _after_handover(ctx, s: dict, where: dict, name: str) -> list[Finding]:
    """Swell, landing dip and width jump at one blend (module doc)."""
    tl = ctx.timeline
    h, g = s["handover_s"], s["global_bar"] + s["overlap_bars"]
    t4, t8 = tl.bar_time(g + 4), tl.bar_time(g + 8)
    out: list[Finding] = []

    def lufs(a: float, b: float) -> float | None:
        v = short_term_lufs(ctx.seg(a, b, mono=False), ctx.rate, win_s=b - a)[1]
        return float(v[0]) if len(v) else None
    a, b = lufs(h, t4), lufs(t4, t8) if t8 < ctx.duration else None
    ride = next((r for r in ctx.report.get("seam_ride") or [] if r.get("from") == s["out"] and r.get("to") == s["in"]), {})
    if a is not None and b is not None:
        swell = b - a
        s["measures"]["swell_lu"] = round(swell, 2)
        if swell > SWELL_LU and ride.get("applied"):
            out.append(Finding(
                "levels", "handover_swell", t4, ramp(swell, SWELL_LU, 6.0, 0.3, 0.9),
                f"Volume climbs after {name}",
                f"Bars 5-8 after the handover are {swell:.1f} LU over bars 1-4, with the seam ride "
                f"({ride.get('gain_db')} dB) coming back: the level step isn't gone, only moved past the "
                "transition, where it reads as someone turning the song up.",
                {"bars_1_4_lufs": round(a, 2), "bars_5_8_lufs": round(b, 2), "swell_lu": round(swell, 2),
                 "seam_ride_db": ride.get("gain_db"), "back_at_bar": ride.get("back_at_bar_after_handover")},
                {"action": "slow_seam_ride", "param": "mix.seams SEAM_RIDE_BACK_DB_PER_BAR", "deck": s["in"]}, where))
    t, v = short_term_lufs(ctx.seg(h - 8.0, h + 3.0, mono=False), ctx.rate, win_s=1.0)
    t = np.asarray(t) + h - 8.0
    before, around = v[t <= h - 2.0], v[t > h - 2.0]
    if len(before) >= 3 and len(around) >= 3:
        dip = float(np.median(before) - around.min())
        s["measures"]["landing_dip_lu"] = round(dip, 2)
        if dip > LANDING_LU:
            out.append(Finding(
                "levels", "landing_dip", float(t[t > h - 2.0][int(np.argmin(around))]), ramp(dip, LANDING_LU, 5.0, 0.3, 0.8),
                f"Level sags into the next song at {name}",
                f"The level falls {dip:.1f} LU in the seconds around the handover: the outgoing song leaves and "
                "the incoming one isn't there yet, just where the next song should land.",
                {"before_lufs": round(float(np.median(before)), 2), "lowest_lufs": round(float(around.min()), 2),
                 "seam_ride_db": ride.get("gain_db")},
                {"action": "ride_over_overlap", "param": "mix.seams seam_ride ramp", "deck": s["in"]}, where))
    so, si = _side_db(ctx.seg(s["overlap_start_s"] - 8.0, s["overlap_start_s"], mono=False)), _side_db(ctx.seg(h, t4, mono=False))
    if so is not None and si is not None:
        jump = si - so
        s["measures"]["side_jump_db"] = round(jump, 2)
        if jump > WIDTH_JUMP_DB:
            out.append(Finding(
                "levels", "width_jump", h, ramp(jump, WIDTH_JUMP_DB, 12.0, 0.4, 0.8),
                f"Song opens up wide at {name}",
                f"The side channel jumps {jump:.1f} dB after the handover: the song seems louder and bigger "
                "even where the loudness meter doesn't move.",
                {"outgoing_side_db": round(so, 2), "incoming_side_db": round(si, 2), "side_jump_db": round(jump, 2)},
                {"action": "ride_width", "param": "mix.seams width_ride", "deck": s["in"]}, where))
    return out


def critique(ctx, env: np.ndarray | None = None) -> list[Finding]:
    tl = ctx.timeline
    out: list[Finding] = []
    gm = ctx.measures()          # streamed whole-mix measures (stream.measure)
    t_st, st = gm.st_times, gm.st_lufs          # short_term_lufs of the 22.05 kHz stereo mix
    ctx.loudness_curve = (t_st, st)
    half = 1.5            # centre of a 3 s window must be this far inside a region
    for s in tl.seams:
        where = {"seam": s["index"], "out": s["out"], "in": s["in"]}
        name = f"transition {s['index'] + 1} ({s['out']} -> {s['in']})"
        a = _median_in(t_st, st, s["overlap_start_s"] - 8.0, s["overlap_start_s"] - half)
        b = _median_in(t_st, st, s["handover_s"] + half, s["handover_s"] + 10.0)
        o = _median_in(t_st, st, s["overlap_start_s"] + half, s["handover_s"] - half)
        s.setdefault("measures", {}).update(outgoing_lufs=a, incoming_lufs=b, overlap_lufs=o)
        if a is not None and b is not None:
            step = b - a
            s["measures"]["step_lu"] = round(step, 2)
            if abs(step) > SEAM_LU:
                quiet = step < 0
                out.append(Finding(
                    "levels", "seam_level_step", s["handover_s"], ramp(abs(step), SEAM_LU, 5.0, 0.3, 0.9),
                    f"{'Incoming song drops in level' if quiet else 'Incoming song jumps out'} at {name}",
                    (f"The incoming song comes in {-step:.1f} LU quieter than the outgoing one was: the "
                     "floor feels the energy sag. Raise its channel trim."
                     if quiet else
                     f"The incoming song is {step:.1f} LU louder than the outgoing one: it jumps out. "
                     "Lower its channel trim."),
                    {"outgoing_st_lufs": round(a, 2), "incoming_st_lufs": round(b, 2), "step_lu": round(step, 2)},
                    {"action": "adjust_trim", "param": "deck.trim_db", "deck": s["in"],
                     "delta_db": float(np.clip(-step, -6, 6))},
                    where))
            if o is not None and o - a > 2.0:
                out.append(Finding(
                    "levels", "overlap_bulge", s["overlap_start_s"], ramp(o - a, 2.0, 5.0, 0.25, 0.6),
                    f"Overlap gets louder in {name}",
                    f"While both songs play the mix is {o - a:.1f} LU louder than the outgoing song alone: "
                    "the transition bulges instead of flowing.",
                    {"overlap_st_lufs": round(o, 2), "outgoing_st_lufs": round(a, 2)},
                    {"action": "lower_intro_ride", "param": "mix intro fader boost", "delta_db": -(o - a - 1.0)},
                    where))
            elif o is not None and o - a < -3.0:
                out.append(Finding(
                    "levels", "overlap_dip", s["overlap_start_s"], ramp(a - o, 3.0, 8.0, 0.25, 0.6),
                    f"Level dips in {name}", f"The overlap is {a - o:.1f} LU quieter than the song before it.",
                    {"overlap_st_lufs": round(o, 2), "outgoing_st_lufs": round(a, 2)},
                    {"action": "raise_intro_ride", "param": "mix intro fader boost", "delta_db": a - o - 1.0},
                    where))
        if s["overlap_bars"]:
            out += _after_handover(ctx, s, where, name)
        # incoming intro audible under the outgoing song?
        ea, eb = ctx.deck_env(s["out_index"], "full_db"), ctx.deck_env(s["in_index"], "full_db")
        if ea is not None and eb is not None:
            t0, t4 = tl.bar_time(s["global_bar"]), tl.bar_time(s["global_bar"] + s["overlap_bars"] // 2)
            ma = (ea[0] >= t0) & (ea[0] <= t4)
            mb = (eb[0] >= t0) & (eb[0] <= t4)
            if ma.sum() > 5 and mb.sum() > 5:
                diff = float(db(np.mean(10 ** (eb[1][mb] / 10))) - db(np.mean(10 ** (ea[1][ma] / 10))))
                s["measures"]["incoming_vs_outgoing_bars1_4_db"] = round(diff, 2)
                adds = (o - a) if (o is not None and a is not None) else None
                s["measures"]["overlap_minus_outgoing_lu"] = round(adds, 2) if adds is not None else None
                if diff < -BURIED_DB and not (diff > -10.0 and adds is not None and adds >= 1.5):
                    out.append(Finding(
                        "levels", "incoming_buried", t0, ramp(-diff, BURIED_DB, 14.0, 0.3, 0.8),
                        f"Incoming intro buried in {name}",
                        f"In overlap bars 1-4 the incoming intro is {-diff:.0f} dB under the outgoing "
                        "song: the crowd doesn't hear the next song arrive. Ride its fader up.",
                        {"incoming_minus_outgoing_db": round(diff, 2)},
                        {"action": "raise_intro_ride", "param": "mix intro fader boost (max 9 dB)",
                         "delta_db": float(min(9.0, -diff - 6.0))}, where))
    # ---- joins inside a song
    for j in tl.joins:
        if j.get("handover") or j["kind"] == "handover":
            continue
        a = _median_in(t_st, st, j["time_s"] - 4.0, j["time_s"] - half)
        b = _median_in(t_st, st, j["time_s"] + half, j["time_s"] + 5.0)
        if a is not None and b is not None and a - b > JOIN_LU:
            out.append(Finding(
                "levels", "join_energy_drop", j["time_s"], ramp(a - b, JOIN_LU, 8.0, 0.2, 0.6),
                f"Energy drop at {j['kind']} in {j['deck']}",
                f"The level falls {a - b:.1f} LU across this edit join; if it isn't a deliberate "
                "breakdown it sounds like the song deflates.",
                {"before_st_lufs": round(a, 2), "after_st_lufs": round(b, 2)},
                {"action": "smooth_join_level", "param": "intro bed level",
                 "deck": j["deck"]}, {"deck": j["deck"], "join": j["kind"]}))
    # ---- per-song loudness vs the set
    songs = {}
    for d, l in zip(tl.decks, gm.song_lufs):      # pyloudnorm on each solo part (> 3 s)
        if l is not None:
            songs[d["name"]] = l
    if len(songs) >= 2:
        med = float(np.median(list(songs.values())))
        for name, l in songs.items():
            dev = l - med
            if abs(dev) > SONG_LU:
                d = next(x for x in tl.decks if x["name"] == name)
                out.append(Finding(
                    "levels", "song_loudness", d["solo_s"][0], ramp(abs(dev), SONG_LU, 4.0, 0.3, 0.8),
                    f"{name} is {'louder' if dev > 0 else 'quieter'} than the rest of the set",
                    f"{name} plays at {l:.1f} LUFS vs the set's {med:.1f}: {abs(dev):.1f} LU "
                    f"{'hotter' if dev > 0 else 'softer'}; no song should dominate.",
                    {"song_lufs": round(l, 2), "set_median_lufs": round(med, 2), "deviation_lu": round(dev, 2)},
                    {"action": "adjust_trim", "param": "deck.trim_db", "deck": name,
                     "delta_db": float(np.clip(-dev, -6, 6))}, {"deck": name}))
    ctx.song_lufs = songs
    # ---- true peak, limiter, PLR
    master = ctx.report.get("master") or {}
    ceiling = float(master.get("ceiling_dbtp", -1.0))
    tp = true_peak_db(ctx.audio)
    integ = gm.integrated_lufs
    ctx.master_measures = {"true_peak_dbtp": round(tp, 2), "integrated_lufs": integ,
                           "plr_db": round(tp - integ, 2) if integ is not None else None}
    if tp > ceiling + 0.2:
        out.append(Finding(
            "levels", "true_peak_over", None, ramp(tp - ceiling, 0.2, 2.0, 0.4, 1.0),
            "Peaks over the ceiling",
            f"True peak {tp:.2f} dBTP is over the {ceiling:.1f} dBTP ceiling: risk of clipping on "
            "conversion/streaming.", {"true_peak_dbtp": round(tp, 2), "ceiling_dbtp": ceiling},
            {"action": "lower_master", "param": "levels.MASTER_CEILING_DBTP / master gain",
             "delta_db": -(tp - ceiling + 0.1)}))
    mp3_tp = master.get("mp3_true_peak_dbtp")
    lim = master.get("limiter") or {}
    unfixed = bool(lim.get("ceiling_exceeded"))      # the render's own check failed
    if mp3_tp is not None and (mp3_tp > ceiling + 0.2 or unfixed):
        out.append(Finding(
            "levels", "true_peak_over_mp3", None, 1.0 if unfixed else ramp(mp3_tp - ceiling, 0.2, 2.0, 0.3, 0.8),
            "MP3 peaks over the ceiling", f"The MP3 peaks at {mp3_tp:.2f} dBTP (ceiling {ceiling:.1f})"
            + (" after the local gain rides: the render could not bring it under." if unfixed else "."),
            {"mp3_true_peak_dbtp": mp3_tp}, {"action": "lower_master", "param": "master gain",
                                             "delta_db": -(mp3_tp - ceiling + 0.1)}))
    gr, frac = float(lim.get("max_gain_reduction_db") or 0.0), float(lim.get("fraction_limited") or 0.0)
    if gr > GR_DB or frac > GR_FRACTION:
        sev = max(ramp(gr, GR_DB, 9.0, 0.3, 0.9), ramp(frac, GR_FRACTION, 0.9, 0.2, 0.7))
        out.append(Finding(
            "levels", "limiter_squash", None, sev, "Master limiter is working too hard",
            f"The brickwall takes up to {gr:.1f} dB off and is active {100 * frac:.0f} % of the time "
            f"(input peaks {lim.get('input_true_peak_dbtp')} dBTP): kicks lose punch and the mix "
            "pumps. Feed it less: lower the song trims/loudness target by about "
            f"{max(1.0, gr - 1.5):.1f} dB (peak-match songs, DJAI-068) instead of limiting.",
            {"max_gain_reduction_db": gr, "fraction_limited": frac,
             "input_true_peak_dbtp": lim.get("input_true_peak_dbtp"),
             "plr_db": ctx.master_measures["plr_db"]},
            {"action": "reduce_pre_limiter_gain", "param": "cli loudness target / deck.trim_db (all)",
             "delta_db": -float(max(1.0, gr - 1.5))}))
    quiet = quiet_limit(ceiling)
    if integ is not None and integ < quiet:
        out.append(Finding(
            "levels", "mix_too_quiet", None, ramp(quiet - integ, 0.0, 6.0, 0.25, 0.45),
            "The whole mix is quiet",
            f"Integrated loudness {integ:.1f} LUFS with a {ceiling:.1f} dBTP ceiling: more than "
            f"{QUIET_BELOW_CEILING_LU:g} LU under it, quieter than any master in the PLR 6-12 dB bands "
            "(about -14 LUFS is normal at -6 dBTP). Bring the songs up and let the mastering limiter catch the peaks.",
            {"integrated_lufs": round(integ, 2), "true_peak_dbtp": round(tp, 2)},
            {"action": "raise_pre_limiter_gain", "param": "deck.trim_db (all) / levels.SONG_PEAK_DBTP",
             "delta_db": float(min(6.0, quiet + 2.0 - integ))}))
    plr = ctx.master_measures["plr_db"]
    if plr is not None and plr < PLR_FLOOR_DB and not (gr > GR_DB):
        out.append(Finding(
            "levels", "low_plr", None, ramp(PLR_FLOOR_DB - plr, 0.0, 3.0, 0.2, 0.5), "Mix sounds squashed",
            f"Peak-to-loudness ratio {plr:.1f} dB: very dense, little punch left.",
            {"plr_db": plr}, {"action": "reduce_pre_limiter_gain", "param": "deck.trim_db (all)",
                              "delta_db": -(PLR_FLOOR_DB - plr)}))
    # ---- dead air and holes
    p = db(gm.dead_air_power)                   # power_env(mono, SR, 0.4, 0.1)
    t = np.arange(len(p)) * 0.1 + 0.2
    silent = p < DEAD_DBFS
    for run in dead_runs(p, t, ctx.duration)[:5]:
        a, b = t[run[0]] - 0.2, t[run[1]] + 0.2
        out.append(Finding(
            "levels", "dead_air", a, 0.9, "Dead air",
            f"{b - a:.1f} s of near silence ({p[run[0]:run[1] + 1].max():.0f} dBFS) in the middle of "
            "the mix -- a gap between songs or a muted block.",
            {"start_s": round(a, 2), "end_s": round(b, 2)},
            {"action": "close_gap", "param": "overlap / deck spans", "time_s": a}))
    if len(st) > 80:
        loc = median_filter(st, size=41, mode="nearest")
        hole = (st < loc - 10.0) & (t_st > 2) & (t_st < ctx.duration - 2)
        for run in _runs(hole)[:5]:
            dur = (run[1] - run[0] + 1) * 0.25
            if dur < 3.0 and not silent[int(np.clip(t_st[run[0]] * 10, 0, len(silent) - 1))]:
                out.append(Finding(
                    "levels", "level_hole", float(t_st[run[0]]), 0.5, "Sudden hole in the level",
                    f"The level drops {float(loc[run[0]] - st[run[0]]):.0f} LU for {dur:.1f} s and comes back.",
                    {"depth_lu": round(float(loc[run[0]] - st[run[0]]), 1), "duration_s": dur},
                    {"action": "inspect_block", "param": "djedit segment / fade", "time_s": float(t_st[run[0]])}))
    out += _energy_flow(ctx, env)
    return out


def quiet_limit(ceiling_dbtp: float) -> float:
    """The loudness under which a whole mix is too quiet for its peak ceiling. A mix at the published loudness
    (DJAI-496) is as loud as it should be, whatever room its peaks leave."""
    return min(ceiling_dbtp - QUIET_BELOW_CEILING_LU, TARGET_LUFS - TARGET_SLACK_LU)


def dead_runs(level_db: np.ndarray, t: np.ndarray, duration: float) -> list[tuple[int, int]]:
    """Stretches of near silence inside the mix. One that nothing sounds after is the last song's own fade, not a gap,
    unless it lasts ``ENDING_S`` or more."""
    runs = _runs((level_db < DEAD_DBFS) & (t > 0.5) & (t < duration - 0.5))
    return [(a, b) for a, b in runs if (level_db[b + 1:] >= DEAD_DBFS).any() or t[b] - t[a] >= ENDING_S]


def _runs(mask: np.ndarray) -> list[tuple[int, int]]:
    idx = np.nonzero(mask)[0]
    if not idx.size:
        return []
    br = np.nonzero(np.diff(idx) > 1)[0]
    starts = np.concatenate(([idx[0]], idx[br + 1]))
    ends = np.concatenate((idx[br], [idx[-1]]))
    return list(zip(starts.tolist(), ends.tolist()))


def _energy_flow(ctx, env) -> list[Finding]:
    tl = ctx.timeline
    if len(tl.decks) < 2:
        return []
    vals, src = [], []
    for d in tl.decks:
        e = None
        for q in ctx.track_dirs(d["name"]):
            f = q / "energy.json"
            if f.exists():
                try:
                    e = float(energy.score_features(json.loads(f.read_text())["features"])["energy"])
                except Exception:   # noqa: BLE001 - a broken cache must not stop the review
                    e = None
                if e is not None:
                    break
        vals.append(e)
        src.append("energy.json" if e is not None else None)
    if any(v is None for v in vals):
        # mix proxy: loudness, onset density, brightness of each solo part
        if env is None:
            env = ctx.attack("full")
        feats = []
        t_st, st = ctx.loudness_curve
        for d in tl.decks:
            a, b = d["solo_s"]
            l = _median_in(t_st, st, a + 1.5, b - 1.5) or -30.0
            e = env[int(a * ENV_RATE):int(b * ENV_RATE)]
            thr = np.percentile(e, 99) * 0.3 if e.size else 0
            dens = float(np.sum((e[1:-1] > thr) & (e[1:-1] >= e[:-2]) & (e[1:-1] > e[2:])) / max(b - a, 1))
            i0, i1 = int(max(0, a) * SR), int(min(ctx.duration, b) * SR)
            x = ctx.mono[i0:max(i0, min(i1, i0 + SR * 30))]      # first 30 s of ctx.seg(a, b)
            spec = np.abs(np.fft.rfft(x)) ** 2
            f = np.fft.rfftfreq(len(x), 1 / SR)
            cen = float((spec * f).sum() / (spec.sum() + 1e-12))
            feats.append((l, dens, cen))
        F = np.array(feats)
        z = (F - F.mean(axis=0)) / (F.std(axis=0) + 1e-9)
        score = z @ np.array([0.5, 0.35, 0.15])
        prox = 0.5 + 0.15 * score
        vals = [v if v is not None else float(np.clip(p, 0, 1)) for v, p in zip(vals, prox)]
        src = [s or "mix proxy" for s in src]
    ctx.energy_flow = [{"deck": d["name"], "energy": round(v, 3), "source": s}
                       for d, v, s in zip(tl.decks, vals, src)]
    out = []
    for s in tl.seams:
        a, b = vals[s["out_index"]], vals[s["in_index"]]
        drop = a - b
        proxy = "mix proxy" in (src[s["out_index"]], src[s["in_index"]])
        if drop > ENERGY_DROP:
            sev = ramp(drop, ENERGY_DROP, 0.4, 0.3, 0.8)
            out.append(Finding(
                "levels", "energy_drop", s["handover_s"], sev,
                f"Vibe drops from {s['out']} to {s['in']}",
                f"Energy {a:.2f} -> {b:.2f}: the next song is clearly calmer than the one it follows "
                "(DJAI-071); in a build-up set this kills the floor. Move it later or pick a stronger "
                "entry section.",
                {"outgoing_energy": a, "incoming_energy": b, "drop": round(drop, 3),
                 "source": [src[s["out_index"]], src[s["in_index"]]]},
                {"action": "reorder", "param": "setplan order / energy-jump rule", "deck": s["in"]},
                {"seam": s["index"], "out": s["out"], "in": s["in"]}, confidence=0.48 if proxy else 0.8))
    return out
