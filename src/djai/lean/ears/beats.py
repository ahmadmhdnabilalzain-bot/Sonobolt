"""Critic 1 -- beat alignment in overlaps and tempo-ramp smoothness.

Flam (two decks' hits not together)
-----------------------------------
* With ``deck_tracks.npy`` (exact): per overlap bar, cross-correlate the two
  decks' 1 ms attack envelopes within +-70 ms; the lag of the peak is the
  offset (sign: + = incoming late). Median over bars 1..N-1 (bar N is the
  fade/echo/riser bar).
* Mix only (fallback): fold the mix's attack envelope over every beat of
  overlap bars 1..N-1 (beat grid from the plan). Two decks out of step give
  a *double peak* around the beat; its separation is the flam. A song that
  is flammed on its own (layered claps) is excused when its solo bars show the
  same double peak. Supporting evidence: the onset phase of the outgoing
  song's last solo bars vs. the incoming song's first solo bars.

Threshold: >= 10 ms is reported (task brief; 10-20 ms is where onset
asynchrony stops fusing into one hit and starts to sound "flammed"/smeared --
Hirsh 1959; Rasch 1979 on ensemble asynchrony ~30-50 ms being clearly
audible). Severity 0.3 at 10 ms -> 1.0 at 35 ms (a DJ "train wreck").

Tempo
-----
Bar-to-bar steps in ``tempo_per_global_bar`` above 1 % (tempo JND for
music is ~1-4 %; a planned 16-bar ramp moves ~0.03-0.06 %/bar), and any
tempo change inside an overlap (both decks must hold the meet tempo).
Audio check: onset phase (vs the plan grid) in consecutive 4-bar windows of
each song's solo part; a jump > 20 ms between windows means the beat slipped.
"""
from __future__ import annotations

import numpy as np

from .common import ENV_RATE, Finding, attack_env, fold, peaks_of, prominence_confidence, ramp, smooth

FLAM_MS = 10.0
FLAM_HARD_MS = 35.0
MAX_LAG_MS = 70.0
SECOND_PEAK_MIN = 0.30      # double-peak ratio counted as a flam
TEMPO_STEP = 0.01
SLIP_MS = 20.0


def _phase(profile: np.ndarray, half: int):
    p = smooth(profile, 3)
    i = int(np.argmax(p))
    prom = float(p[i] / (np.mean(p) + 1e-9))
    return i - half, prom


def _double(profile: np.ndarray, half: int):
    """(separation ms, second/first ratio, first offset ms) of the two strongest
    peaks within +-MAX_LAG_MS of the beat."""
    p = smooth(profile, 3)
    lo, hi = half - int(MAX_LAG_MS), half + int(MAX_LAG_MS) + 1
    w = p[lo:hi].copy()
    pk = peaks_of(w, min_sep=6, k=2)
    if len(pk) < 2:
        return 0.0, 0.0, (pk[0][0] + lo - half) if pk else 0.0
    (i1, v1), (i2, v2) = pk
    # a real second peak needs a dip between the two
    a, b = sorted((i1, i2))
    dip = float(w[a:b + 1].min())
    if dip > 0.8 * v2:
        return 0.0, 0.0, i1 + lo - half
    return float(abs(i2 - i1)), float(v2 / (v1 + 1e-12)), float(i1 + lo - half)


def _xcorr_lag(a: np.ndarray, b: np.ndarray, max_lag: int):
    """Lag (samples, + = b late) maximising the normalised cross-correlation."""
    a = a - a.mean()
    b = b - b.mean()
    den = np.sqrt((a * a).sum() * (b * b).sum()) + 1e-12
    best, lag = -1.0, 0
    for k in range(-max_lag, max_lag + 1):
        if k >= 0:
            c = float((a[:len(a) - k] * b[k:]).sum())
        else:
            c = float((a[-k:] * b[:len(b) + k]).sum())
        if c > best:
            best, lag = c, k
    return lag, best / den


def hf_env(ctx) -> np.ndarray:
    """2-9 kHz attack envelope (hats, snares, claps, kick clicks), cached on ctx: on real
    mixes its beat phase is stable to ~2 ms per song, unlike full-band or kick-band flux."""
    if getattr(ctx, "_hf_env", None) is None:
        ctx._hf_env = ctx.attack("hf")
    return ctx._hf_env


def window_phases(ctx, env, t0: float, t1: float, bars: int = 4):
    """[(t, phase_ms, prominence)] for consecutive ``bars``-bar windows in [t0, t1)."""
    tl = ctx.timeline
    half = int(0.08 * ENV_RATE)
    out = []
    g = int(np.ceil(tl.bar_at(t0) - 1e-6))
    while tl.bar_time(g + bars) <= t1 + 1e-6 and g + bars < len(tl.bounds):
        ph, prom = _phase(fold(env, tl.beats_between(tl.bar_time(g), tl.bar_time(g + bars)), 0.08), half)
        out.append((tl.bar_time(g), ph, prom))
        g += bars
    return out


def deck_phase(ctx, env, k: int, which: str = "all") -> tuple[float | None, int]:
    """Median beat phase (ms, onset vs plan grid) of deck ``k``'s solo part: all of it,
    its first 8 bars or its last 8 bars."""
    tl = ctx.timeline
    a, b = tl.decks[k]["solo_s"]
    if which == "first":
        b = min(b, tl.bar_time(tl.bar_at(a) + 8))
    elif which == "last":
        a = max(a, tl.bar_time(tl.bar_at(b) - 8))
    w = [p for _, p, pr in window_phases(ctx, env, a, b) if pr >= PROM_MIN]
    return (float(np.median(w)) if w else None), len(w)


PROM_MIN = 2.5


def critique(ctx, env: np.ndarray | None = None) -> list[Finding]:
    tl = ctx.timeline
    out: list[Finding] = []
    env = hf_env(ctx)
    half = int(0.08 * ENV_RATE)
    for s in tl.seams:
        g, ov = s["global_bar"], s["overlap_bars"]
        t_a, t_b = tl.bar_time(g), tl.bar_time(g + ov - 1)
        prof = fold(env, tl.beats_between(t_a, t_b), 0.08)
        sep, ratio, _ = _double(prof, half)
        p_out = fold(env, tl.beats_between(tl.bar_time(max(0, g - 8)), t_a), 0.08)
        p_in = fold(env, tl.beats_between(tl.bar_time(g + ov), tl.bar_time(g + ov + 8)), 0.08)
        base = [_double(p, half)[1] for p in (p_out, p_in)]
        ph_out, n_out = deck_phase(ctx, env, s["out_index"], "last")
        ph_in, n_in = deck_phase(ctx, env, s["in_index"], "first")
        if ph_out is None:
            ph_out, n_out = deck_phase(ctx, env, s["out_index"])
        if ph_in is None:
            ph_in, n_in = deck_phase(ctx, env, s["in_index"])
        per_bar = []
        for k in range(ov - 1):
            bb = tl.beats_between(tl.bar_time(g + k), tl.bar_time(g + k + 1))
            sk, rk, _ = _double(fold(env, bb, 0.08), half)
            per_bar.append(round(sk, 1) if rk >= SECOND_PEAK_MIN else 0.0)
        ev = {"method": "mix-only: 2-9 kHz beat phase of each song next to the seam",
              "outgoing_phase_ms": ph_out, "incoming_phase_ms": ph_in,
              "phase_windows": [n_out, n_in],
              "overlap_double_peak_ms": round(sep, 1), "overlap_second_peak_ratio": round(ratio, 3),
              "solo_second_peak_ratios": [round(x, 3) for x in base],
              "per_bar_double_peak_ms": per_bar, "bars_measured": ov - 1}
        flam, late, conf = 0.0, 0.0, 0.0
        if ph_out is not None and ph_in is not None:
            late = ph_in - ph_out
            # transient-shape bias between songs: a few ms; one phase window is thin evidence
            flam, conf = abs(late), 0.7 * float(np.clip(min(n_out, n_in) / 2.0, 0.5, 1.0))
        # double peak only counts where both songs are clean on their own
        if ratio >= 0.5 and max(base) < SECOND_PEAK_MIN and sep > flam:
            flam, conf = sep, float(np.clip(ratio / 0.6, 0.6, 1.0))
            ev["method"] = "mix-only: double peak of the beat-folded 2-9 kHz attack profile"
        a = ctx.deck_signal(s["out_index"], t_a, t_b)
        b = ctx.deck_signal(s["in_index"], t_a, t_b)
        if a is not None and b is not None and len(a) > ctx.rate and len(b) > ctx.rate:
            lags, cors = [], []
            n = min(len(a), len(b))
            ea = attack_env(a[:n], ctx.rate, lo=2000.0, hi=9000.0)
            eb = attack_env(b[:n], ctx.rate, lo=2000.0, hi=9000.0)
            for k in range(ov - 1):
                x0 = int((tl.bar_time(g + k) - t_a) * ENV_RATE)
                x1 = int((tl.bar_time(g + k + 1) - t_a) * ENV_RATE)
                if x1 - x0 < 200 or ea[x0:x1].max() <= 0 or eb[x0:x1].max() <= 0:
                    continue
                lag, c = _xcorr_lag(ea[x0:x1], eb[x0:x1], int(MAX_LAG_MS))
                if c > 0.2:
                    lags.append(lag)
                    cors.append(c)
            if lags:
                late = float(np.median(lags))
                ev.update(method="per-deck cross-correlation (deck_tracks.npy)",
                          per_bar_lag_ms=lags, median_lag_ms=late,
                          median_correlation=round(float(np.median(cors)), 3))
                flam = abs(late)
                conf = float(np.clip(np.median(cors) / 0.5, 0.5, 1.0))
        s["beat_alignment"] = {**ev, "flam_ms": round(flam, 1)}
        if flam >= FLAM_MS:
            sev = ramp(flam, FLAM_MS, FLAM_HARD_MS, 0.3, 1.0)
            who = ("the incoming song is late" if late > 0 else "the incoming song is early") if late else \
                "one deck lags the other"
            out.append(Finding(
                "beats", "flam", t_a, sev,
                f"Flam in transition {s['index'] + 1} ({s['out']} -> {s['in']})",
                f"The hits of the two songs don't land together in the overlap: about {flam:.0f} ms "
                f"apart ({who}). It sounds like a flam / sloppy beatmatch. Shift the incoming deck by "
                f"{-late:+.0f} ms (or re-check its grid/cue).",
                ev, {"action": "nudge_incoming", "param": "deck.offset_ms", "deck": s["in"],
                     "value_ms": -float(late) if late else -flam},
                {"seam": s["index"], "out": s["out"], "in": s["in"]}, confidence=conf))
    # ---- tempo plan: judge the DJ's pitch moves, not the songs' own tempo changes
    out += _tempo_plan(tl)
    # ---- beat slips inside each song's solo part
    for d in tl.decks:
        a, b = d["solo_s"]
        joins = [j["time_s"] for j in tl.joins if j["deck_index"] == d["index"]]
        prev = None
        for ta, ph, prom in window_phases(ctx, env, a, b):
            if prom < PROM_MIN:
                prev = None
                continue
            tb = ta + 4 * tl.bar_len(int(tl.bar_at(ta)))
            if prev is not None:
                jump = ph - prev[1]
                at_join = any(prev[0] <= t <= tb for t in joins)
                if abs(jump) > SLIP_MS and not at_join:
                    out.append(Finding(
                        "beats", "beat_slip", ta, ramp(abs(jump), SLIP_MS, 50, 0.3, 0.7),
                        f"Beat slips in {d['name']}",
                        f"The groove shifts {jump:+.0f} ms against the bar grid around here; the "
                        "warp or grid of this song is off, so overlaps/joins after it can flam.",
                        {"phase_before_ms": prev[1], "phase_after_ms": ph},
                        {"action": "regrid_song", "param": "grid (beats.json)", "deck": d["name"]},
                        {"deck": d["name"]}, confidence=0.6 * prominence_confidence(prev[2], prom, lo=0.5)))
            prev = (ta, ph, prom)
    return out


def _tempo_plan(tl) -> list[Finding]:
    """Tempo-step and overlap-hold checks on the DJ's pitch ratio.

    ``tempo_ratio_per_global_bar`` (1 = native) is what the DJ moves; the bar tempo
    (what is heard) also carries each song's own recorded tempo changes (preserved
    by the mixer), which are not mixing errors. A jump is the DJ's when the heard
    tempo AND the ratio both step > ``TEMPO_STEP`` in one bar; a heard step with a
    steady ratio is the song's own tempo change, reported as info (0.1, no revise
    action); a ratio wobble under a steady heard tempo is the mixer straightening
    the song's own bar-to-bar drift (inaudible, not reported). Inside an overlap
    the heard tempo must hold: it may only move with the ratio moving too. Older reports
    without the ratio: tempo steps outside the overlaps are taken as the song's own
    (the DJ ramps only around transitions), steps inside them are judged."""
    out: list[Finding] = []
    tempo = np.asarray(tl.tempo, float)
    if len(tempo) < 2:
        return out
    rep = tl.report
    rel = np.abs(np.diff(tempo)) / np.maximum(tempo[:-1], 1e-6)
    if any(j.get("mode") not in (None, "direct") for j in rep.get("tempo_frames") or []):
        # half/double-time frame switch ("regions"): a 2x step in the bar tempo is the
        # same real tempo counted in the other frame, not a jump
        q = tempo[1:] / np.maximum(tempo[:-1], 1e-6)
        rel = np.where((np.abs(q - 2.0) < 0.02) | (np.abs(q - 0.5) < 0.005), 0.0, rel)
    ratio = rep.get("tempo_ratio_per_global_bar")
    ratio = np.asarray(ratio, float) if ratio else None
    in_overlap = np.zeros(len(tempo), bool)
    for s in tl.seams:
        in_overlap[s["global_bar"]:s["global_bar"] + s["overlap_bars"]] = True
    if ratio is not None and len(ratio) >= 2:
        n = min(len(ratio), len(tempo))
        rr = np.zeros(len(rel))
        rr[:n - 1] = np.abs(np.diff(ratio[:n])) / np.maximum(ratio[:n - 1], 1e-6)
        dj = (rr > TEMPO_STEP) & (rel > TEMPO_STEP)
        song = (rel > TEMPO_STEP) & ~dj
        basis = "tempo_ratio_per_global_bar"
    else:
        rr = rel
        edge = in_overlap[:-1] | in_overlap[1:]
        dj = (rel > TEMPO_STEP) & edge
        song = (rel > TEMPO_STEP) & ~edge
        basis = "bar tempo inside overlaps (no tempo_ratio_per_global_bar in the report)"
    for s in tl.seams:      # a bridge's tempo moves by plan: ``bridgecheck`` judges it, not this rule
        if s.get("bridge_bars"):
            song[max(0, s["global_bar"] - s["bridge_bars"] - 1):s["global_bar"]] = False
    for g in np.nonzero(dj)[0][:10]:
        out.append(Finding(
            "beats", "tempo_step", tl.bar_time(g + 1), ramp(rr[g], TEMPO_STEP, 0.03, 0.3, 0.9),
            f"Tempo jump at bar {g + 1}",
            f"The DJ's pitch jumps {100 * rr[g]:.1f} % from one bar to the next "
            f"({tempo[g]:.2f} -> {tempo[g + 1]:.2f} BPM); ramps should be gradual (16 bars).",
            {"bar": int(g + 1), "from_bpm": float(tempo[g]), "to_bpm": float(tempo[g + 1]),
             "step_pct": 100 * float(rr[g]), "basis": basis},
            {"action": "lengthen_ramp", "param": "mix.plan(ramp)", "value": 16}))
    for g in np.nonzero(song)[0][:10]:
        out.append(Finding(
            "beats", "song_tempo_change", tl.bar_time(g + 1), 0.1,
            f"Song's own tempo change at bar {g + 1}",
            f"The song itself changes tempo here ({tempo[g]:.2f} -> {tempo[g + 1]:.2f} BPM); the mix "
            "keeps it, as recorded (info).",
            {"bar": int(g + 1), "from_bpm": float(tempo[g]), "to_bpm": float(tempo[g + 1]), "basis": basis},
            {}, {}, confidence=1.0))
    for s in tl.seams:
        a, b = s["global_bar"], s["global_bar"] + s["overlap_bars"]
        seg = ratio[a:b] if ratio is not None else tempo[a:b]
        heard = tempo[a:b]
        moved = float(np.ptp(seg)) if len(seg) else 0.0
        heard_moved = float(np.ptp(heard)) / max(float(np.mean(heard)), 1e-6) if len(heard) else 0.0
        if len(seg) and heard_moved > 1e-3 and moved > (1e-4 if ratio is not None else 1e-3):
            out.append(Finding(
                "beats", "tempo_change_in_overlap", s["overlap_start_s"], 0.6,
                f"Tempo moves inside transition {s['index'] + 1}",
                "Both decks must sit at one meet tempo for the whole overlap; here the "
                + (f"DJ's pitch ratio moves by {100 * moved:.2f} %" if ratio is not None
                   else f"tempo changes by {moved:.2f} BPM") + " inside it.",
                {"overlap_tempi": [float(x) for x in tempo[a:b]], "basis": basis,
                 **({"overlap_ratios": [float(x) for x in seg]} if ratio is not None else {})},
                {"action": "hold_meet_tempo", "param": "deck.info.tempo_hold_bar"},
                {"seam": s["index"]}))
    return out
