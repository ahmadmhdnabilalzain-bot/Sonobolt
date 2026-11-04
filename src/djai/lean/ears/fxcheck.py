"""Critic 5 -- FX and fills: audible but not dominant, end on the one, no tail spill.

Fills are never stored separately in the render, so the critic estimates them
from the mix: the window just before the downbeat (last half beat for rolls,
last beat for sweeps/risers, >= 120 ms) is compared with the *same* window one
and two bars earlier (music repeats bar to bar; the fill does not).
Per critical band (300 Hz - 7.7 kHz, ``fills.BARK_EDGES``):
fill = max(window - mean(reference), 0). Then exactly the placement-time rule
of ``fills.audibility``: region SNR (best 3 adjacent bands holding >= 5 % of
the fill) and full-band fill-vs-music, both direct and through
``fills.phone_speaker`` (300 Hz - 8 kHz).

* inaudible: region SNR < 0 dB on either playback (0.4 -> 0.8 at -10 dB);
  barely audible: 0..5 dB (``fills.AUDIBLE_TARGET_DB``), 0.2;
* dominant: full-band fill > ``fills.FULLBAND_MAX_DB`` + 3 dB re the music;
* tail spill: in the fill's region, the mix 20-150 ms after the downbeat
  more than 6 dB above the same span one bar later.

* vocal in the window: a carried pickup word (djedit carries the first word
  before the downbeat from the vocal stem) or an incoming vocal sits in the
  same window and is not in the reference bars, so the estimate hears it as
  "fill". When a deck's ``vocal_tracks`` stem sings there (mean level >= its
  p95 - 20 dB and >= 6 dB above the same window 1-2 bars earlier) -- or,
  without stems, the join carried a pickup (``pickup_frames``) -- the window is
  marked ``vocal_in_window`` and the dominant / tail-spill verdicts (which the
  vocal inflates) are not issued; the audibility verdicts still are (a vocal
  can only make a fill look louder).

* monotony (DJAI-090, ``_monotony``): the type of effect on each join, counted from
  the report (no audio estimate): the same type back to back, or on more than half of
  the joins. Non-blocking unless a long set really does it all the way through.

Locations: ``echo_out_and_riser`` events (riser over the outgoing last bar),
DJ-edit join fills (``djedit.joins[].fill``), and the outro sweep.
Limits: the reference assumes the previous bars are musically similar.
Confidence 0.8 when the two references agree, 0.6 when they disagree by > 4 dB
in the fill region.
"""
from __future__ import annotations

import numpy as np

from .. import fills as F
from .common import SR, Finding, db, ramp

SPILL_DB = 6.0
MONOTONY_SHARE = 0.5    # one effect type on more than this share of the joins (>= 3 of them)
MONOTONY_LONG_SET = 5   # joins from which the whole set doing it may block (severity > 0.5)


def _bands(x: np.ndarray, phone: bool) -> np.ndarray:
    if phone:
        x = F.phone_speaker(x, SR)
    return F._band_power(x, SR)


def _region_power(x: np.ndarray, lo: float, hi: float) -> float:
    if len(x) < 64:
        return 0.0
    from .common import band
    return float(np.mean(np.square(band(x, SR, lo, hi), dtype=np.float64)))


def _estimate(ctx, end: float, win: float, bar: float):
    w = ctx.seg(end - win, end)
    refs = [ctx.seg(end - k * bar - win, end - k * bar) for k in (1, 2)]
    refs = [r for r in refs if len(r) == len(w)]
    if not refs or len(w) < 256:
        return None
    res = {}
    for tag, phone in (("", False), ("phone_", True)):
        pw = _bands(w, phone)
        pr = [_bands(r, phone) for r in refs]
        pm = np.mean(pr, axis=0)
        pf = np.maximum(pw - pm, 0.0)
        if pf.sum() <= 0:
            snr, reg = -30.0, (F.BARK_EDGES[0], F.BARK_EDGES[3])
        else:
            snr, reg = F._region(pf, pm)
        res[f"{tag}region_snr_db"] = round(float(snr), 2)
        res[f"{tag}region_hz"] = [float(reg[0]), float(reg[1])]
        res[f"{tag}fullband_db"] = round(float(db(pf.sum()) - db(pm.sum())), 2)
        if not tag:
            i = list(F.BARK_EDGES).index(reg[0])
            k = F.REGION_BANDS
            res["ref_disagreement_db"] = (round(float(abs(db(pr[0][i:i + k].sum()) - db(pr[1][i:i + k].sum()))), 2)
                                          if len(pr) > 1 else 0.0)
    return res


def _vocal_in_window(ctx, end: float, win: float, bar: float) -> list[dict] | None:
    """Decks whose vocal stem sings in [end - win, end] but not in the same window one
    or two bars earlier (None: no vocal stems)."""
    if ctx.vocals is None:
        return None
    from .phrase import _deck_vocal_ref
    refs = ctx.__dict__.setdefault("_vocal_p95", {})
    hits = []

    def lvl(k, t0, t1):
        v = ctx.deck_signal(k, t0, t1, kind="vocal")
        return float(db(np.mean(np.square(v, dtype=np.float64)))) if v is not None and len(v) else -120.0
    for k, d in enumerate(ctx.timeline.decks):
        if d["enter_s"] > end or d["end_s"] < end - win:
            continue
        if k not in refs:
            refs[k] = _deck_vocal_ref(ctx, k)
        if refs[k] is None:
            continue
        here = lvl(k, end - win, end) - refs[k]
        before = max(lvl(k, end - m * bar - win, end - m * bar) for m in (1, 2)) - refs[k]
        if here >= -20.0 and here - before >= 6.0:
            hits.append({"deck": d["name"], "vocal_db_re_p95": round(here, 1),
                         "vs_ref_bars_db": round(here - before, 1)})
    return hits


def _locations(ctx) -> list[dict]:
    tl = ctx.timeline
    locs = []
    for e in ctx.report.get("events", []):
        if e.get("event") == "echo_out_and_riser":
            end = float(e["output_s"]) + float(e.get("bar_s", 0))
            locs.append({"kind": f"riser ({e.get('riser')}) + echo-out", "end_s": end,
                         "length_s": float(e.get("bar_s", 2.0)), "sweep": True, "deck": e["deck"],
                         "fix_param": "fx.sweep_for level (mix_last_bar) / mix.RISER_PEAK_REL"})
    for j in tl.joins:
        f = j.get("fill") or {}
        if j["kind"] == "song->outro":
            bar = tl.bar_len(int(tl.bar_at(j["time_s"])) - 1)
            locs.append({"kind": "outro sweep", "end_s": j["time_s"], "length_s": bar / 2, "sweep": True,
                         "deck": j["deck"], "fix_param": "fx.sweep_for level (outro_start)"})
            continue
        if not f or f.get("start_frame") is None or f.get("end_frame") is None:
            continue
        d = tl.decks[j["deck_index"]]
        prep_bar = 60.0 * tl.bpb / (d["bpm"] or 120.0)        # one native bar, prepared seconds
        kb = float(j.get("prepared_bar", 8)) - 1                  # the native bar the fill sits in
        scale = tl.bar_len(int(tl.bar_at(j["time_s"])) - 1) * tl.native_bar_scale(j["deck_index"], kb) / prep_bar
        from .. import SAMPLE_RATE
        length = (f["end_frame"] - f["start_frame"]) / SAMPLE_RATE * scale
        kind = f.get("kind") or f.get("source") or "fill"
        locs.append({"kind": f"{kind} fill ({j['kind']})", "end_s": j["time_s"], "length_s": length,
                     "sweep": "sweep" in str(kind) and "roll" not in str(kind), "deck": j["deck"],
                     "fill": f, "fix_param": "fills level_db (choose_fill / place_join_fill)",
                     "pickup_frames": int((j.get("join") or {}).get("pickup_frames") or 0)})
    return sorted(locs, key=lambda x: x["end_s"])


def _monotony(ctx) -> list[Finding]:
    """The same effect type back to back, or on too many joins (read from the report's
    join events, which hold the effect actually placed; a preset counts as its family)."""
    from ..transition_fx import effect_type
    ev = sorted((e for e in ctx.report.get("events", []) if e.get("event") == "echo_out_and_riser"),
                key=lambda e: float(e["output_s"]))
    types = [effect_type(e.get("riser")) for e in ev]
    if len(types) < 2:
        return []
    n = len(types)
    top = max(sorted(set(types)), key=types.count)
    runs: list[tuple[int, int]] = []          # (first join, joins) of each repeat
    k = 0
    while k < n:
        j = k
        while j + 1 < n and types[j + 1] == types[k]:
            j += 1
        if j > k:
            runs.append((k, j - k + 1))
        k = j + 1
    ctx.notes.append(f"FX variety: {n} joins, {len(set(types))} effect types ({', '.join(types)}); "
                     f"most used {top} x{types.count(top)}; {len(runs)} back-to-back run(s).")
    out = []
    for k, m in runs:
        e = ev[k + 1]
        out.append(Finding(
            "fx", "fx_monotony", float(e["output_s"]), ramp(m, 2, 5, 0.2, 0.6),
            f"{types[k]} on {m} joins in a row",
            f"The same kind of transition effect ({types[k]}) on {m} joins back to back gets boring; "
            "a producer would change it.",
            {"type": types[k], "joins_in_a_row": m, "types": types},
            {"param": "transition_fx.RULES / plan_transitions"}, {"fx": types[k]}, confidence=1.0))
    share = types.count(top) / n
    if types.count(top) >= 3 and share > MONOTONY_SHARE:
        sev = ramp(share, MONOTONY_SHARE, 1.0, 0.2, 0.7)
        out.append(Finding(
            "fx", "fx_monotony", None, sev if n >= MONOTONY_LONG_SET else min(sev, 0.4),
            f"{top} on {types.count(top)} of {n} joins",
            f"{types.count(top)} of the {n} joins use the same kind of effect ({top}): the set needs "
            "more variety (other sweeps, rolls, a reverse).",
            {"type": top, "share": round(share, 3), "joins": n, "types": types},
            {"param": "transition_fx.RULES / plan_transitions"}, {"fx": top}, confidence=1.0))
    return out


def critique(ctx) -> list[Finding]:
    tl = ctx.timeline
    out: list[Finding] = _monotony(ctx)
    ctx.fx_measures = []
    for loc in _locations(ctx):
        end = loc["end_s"]
        bar = tl.bar_len(int(tl.bar_at(end - 1e-3)))
        beat = bar / tl.bpb
        win = min(loc["length_s"], beat * (1.0 if loc["sweep"] else 0.5))
        win = max(win, F.AUDIT_MIN_S)
        est = _estimate(ctx, end, win, bar)
        if est is None:
            continue
        snr = min(est["region_snr_db"], est["phone_region_snr_db"])
        # the fill is estimated by subtracting the bars before: 0.8 when both reference bars
        # agree (the music repeats, the subtraction holds), 0.6 when they disagree by > 4 dB.
        # Calibrated on set28c ("fills inaudible", calibration.json).
        conf = 0.6 if est.get("ref_disagreement_db", 0) > 4.0 else 0.8
        where = {"deck": loc["deck"], "fx": loc["kind"]}
        fix = {"param": loc["fix_param"], "deck": loc["deck"], "end_s": end}
        m = {"kind": loc["kind"], "end_s": round(end, 3), **est}
        ctx.fx_measures.append(m)
        voc = _vocal_in_window(ctx, end, win, bar)
        if voc is None and loc.get("pickup_frames"):
            voc = [{"deck": loc["deck"], "source": "djedit join pickup_frames",
                    "pickup_frames": loc["pickup_frames"]}]
        if voc:
            m["vocal_in_window"] = voc
            est = {**est, "vocal_in_window": voc}
        if snr < 0:
            out.append(Finding(
                "fx", "fx_inaudible", end - win, ramp(-snr, 0.0, 10.0, 0.4, 0.8),
                f"{loc['kind']} is inaudible",
                f"The {loc['kind']} before this downbeat is buried: {snr:.1f} dB against the music in "
                f"its own band ({est['region_hz'][0]:.0f}-{est['region_hz'][1]:.0f} Hz), worse on a "
                "phone. Raise it until it pokes through (target +5 dB in its band) but stays under "
                "the music overall.", est, {"action": "raise_fill_level", "delta_db": float(5.0 - snr), **fix},
                where, confidence=conf))
        elif snr < F.AUDIBLE_TARGET_DB:
            out.append(Finding(
                "fx", "fx_barely_audible", end - win, 0.2, f"{loc['kind']} is barely audible",
                f"Only {snr:.1f} dB above the music in its band; a phone speaker will lose it.",
                est, {"action": "raise_fill_level", "delta_db": float(F.AUDIBLE_TARGET_DB - snr), **fix}, where, confidence=conf))
        fb = max(est["fullband_db"], est["phone_fullband_db"])
        if fb > F.FULLBAND_MAX_DB + 3.0 and not voc:
            out.append(Finding(
                "fx", "fx_dominant", end - win, ramp(fb, F.FULLBAND_MAX_DB + 3.0, 6.0, 0.3, 0.7),
                f"{loc['kind']} is too loud",
                f"The effect is {fb:+.1f} dB against the music full-band: it dominates instead of "
                "flavouring the join.", est,
                {"action": "lower_fill_level", "delta_db": -float(fb - F.FULLBAND_MAX_DB), **fix}, where, confidence=conf))
        # ---- spill past the downbeat
        lo, hi = est["region_hz"]
        a = _region_power(ctx.seg(end + 0.02, end + 0.15), lo, hi)
        r = _region_power(ctx.seg(end + bar + 0.02, end + bar + 0.15), lo, hi)
        if a > 0 and r > 0:
            spill = float(db(a) - db(r))
            m["post_downbeat_excess_db"] = round(spill, 2)
            if spill > SPILL_DB and snr >= 0 and not voc:
                out.append(Finding(
                    "fx", "fx_tail_spill", end, ramp(spill, SPILL_DB, 15.0, 0.3, 0.7),
                    f"{loc['kind']} spills past the one",
                    f"In the effect's band the first 150 ms after the downbeat are {spill:.0f} dB above "
                    "the next bar: the tail hangs over the new section instead of ending on the one.",
                    {**est, "post_downbeat_excess_db": round(spill, 2)},
                    {"action": "cut_fx_tail", "param": "fx end frame / tail fade", **fix}, where, confidence=conf))
    return out
