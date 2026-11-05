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
* tail spill: in the fill's region, the effect adds more than 6 dB to the 20-150 ms
  after the downbeat. The next bar alone can't say that: a song's own hit on a new
  section (a crash on the chorus) is 10 dB over the bar after it with no effect at all.
  What the music does without the effect (``_added_after_one``):
  - riser / echo (summed into the mix after the decks), with deck signals: the mix minus
    the decks at their fitted gain, exactly;
  - a fill written into its deck, with the song's aligned stems (``--work``): how far the
    deck's first span over the next bar exceeds the same two spans of the stems;
  - no stems, or no block to find them by (outro sweep): over the song's loudest other
    downbeat in that band, confidence at most 0.6; this misses a ring softer than the song
    gets elsewhere, and calls a hit the song plays only once a ring;
  - a riser ending on a bridge's first beat (no deck holds the bridge): over the next
    bar of the bridge, confidence at most 0.6.

* vocal in the window: a carried pickup word (djedit carries the first word
  before the downbeat from the vocal stem) or an incoming vocal sits in the
  same window and is not in the reference bars, so the estimate hears it as
  "fill". When a deck's ``vocal_tracks`` stem sings there (mean level >= its
  p95 - 20 dB and >= 6 dB above the same window 1-2 bars earlier) -- or,
  without stems, the join carried a pickup (``pickup_frames``) -- the window is
  marked ``vocal_in_window`` and the dominant / tail-spill verdicts (which the
  vocal inflates) are not issued; the audibility verdicts still are (a vocal
  can only make a fill look louder).

* burst (``fills.burst_db``, join effects only): the effect's last 0.5 s, 2-8 kHz, over the 2 bars before it, > 9 dB
  (0.4 -> 0.8 at 15). Audibility compares with the same window of the bars before and dominance is full-band, so
  neither hears an effect that pokes out as a hard burst in the ear's most sensitive band. Owner's notes, 5 Nov 2026:
  37 -> 40 "sweep felt loud" measured 11.8 dB, the fine 31 -> 34 and 36 -> 37 at 0.8 and 5.3. Provisional: 3 joins.

* monotony (DJAI-090, ``_monotony``): the type of effect on each join, and separately of
  the fill on each song's cue (``intro->`` joins; a kind counts as its drum, so
  ``clap_roll+sweep`` is a ``clap_roll``), counted from the report (no audio estimate): the
  same type back to back, or on more than half of them. Two lists because they alternate
  in time, and one merged list would never repeat. Non-blocking unless a long set really
  does it all the way through.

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
AFTER_ONE_S = (0.02, 0.15)
ESTIMATED_CONFIDENCE = 0.6
MONOTONY_SHARE = 0.5    # one effect type on more than this share of the joins (>= 3 of them)
MONOTONY_LONG_SET = 5   # joins from which the whole set doing it may block (severity > 0.5)
BURST_DB = 9.0


def _bands(x: np.ndarray, phone: bool) -> np.ndarray:
    if phone:
        x = F.phone_speaker(x, SR)
    return F._band_power(x, SR)


def _region_power(x: np.ndarray, lo: float, hi: float, rate: int = SR) -> float:
    if len(x) < 64:
        return 0.0
    from .common import band
    return float(np.mean(np.square(band(x, rate, lo, hi), dtype=np.float64)))


def _estimate(ctx, end: float, win: float, bar: float):
    # one frame count from each start: two ends rounded apart differ by a frame from one
    # window to the next, and dropped a reference bar (or all of them) for it
    n = int(round(win * SR))

    def frames(t: float) -> np.ndarray:
        a = int(round(t * SR))
        return ctx.mono[a:a + n] if a >= 0 else np.zeros(0, np.float32)
    w = frames(end - win)
    refs = [r for r in (frames(end - k * bar - win) for k in (1, 2)) if len(r) == n]
    if not refs or len(w) != n or n < 256:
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


def _source_excess(ctx, loc: dict, lo: float, hi: float) -> float | None:
    """The song's own downbeat: dB of the span after the block's first bar line over the same
    span one played bar later, in the song's aligned stems (None: no stems, or no block in the source)."""
    from .stream import WavFrames
    seg = loc.get("segment") or {}
    t, t1 = seg.get("src_start_s"), seg.get("src_end_s")
    bars = (seg.get("src_end_bar") or 0) - (seg.get("src_start_bar") or 0)
    if t is None or t1 is None or bars <= 0:
        return None
    for q in ctx.track_dirs(loc["deck"]):
        stems = [WavFrames(p) for p in sorted((q / "stems" / "aligned").glob("*.wav"))]
        if not stems:
            continue
        rate = stems[0].rate

        def power(t0: float) -> float:
            a, b = int((t0 + AFTER_ONE_S[0]) * rate), int((t0 + AFTER_ONE_S[1]) * rate)
            return _region_power(sum(x[a:b] for x in stems).mean(axis=1), lo, hi, rate)
        # a half-time deck plays one native bar as two output bars
        a, r = power(t), power(t + (t1 - t) / bars / ctx.timeline.native_bar_scale(loc["deck_index"], seg["out_start_bar"]))
        return float(db(a) - db(r)) if a > 0 and r > 0 else None
    return None


def _added_after_one(ctx, loc: dict, end: float, bar: float, lo: float, hi: float, fx_ends: list[float]) -> dict:
    """What the effect adds, in dB over the music without it, 20-150 ms after the one (module
    doc): ``added_db``, ``method`` and, where the music is estimated, ``confidence``."""
    from .stream import rows
    tl = ctx.timeline
    t0, t1 = end + AFTER_ONE_S[0], end + AFTER_ONE_S[1]
    stems = ctx.deck_tracks is not None
    in_bridge = any(s.get("bridge_bars") and s["overlap_start_s"] - 1e-3 <= end < s["handover_s"] for s in tl.seams)
    if loc.get("master") and in_bridge:
        a, r = _region_power(ctx.seg(t0, t1), lo, hi), _region_power(ctx.seg(t0 + bar, t1 + bar), lo, hi)
        return {"added_db": float(db(a) - db(r)) if a > 0 and r > 0 else 0.0, "method": "next bar of the bridge",
                "confidence": ESTIMATED_CONFIDENCE}
    if loc.get("master") and stems:
        i0, i1 = int(t0 * ctx.rate), int(t1 * ctx.rate)
        mix = np.asarray(ctx.audio[i0:i1], np.float64).mean(axis=1)
        decks = sum(np.asarray(rows(ctx.deck_tracks, k, i0, i1), np.float64) for k in range(len(tl.decks)))
        g = float(mix @ decks) / max(float(decks @ decks), 1e-20)         # master rides and limiter
        pd = g * g * _region_power(decks, lo, hi, ctx.rate)
        pr = _region_power(mix - g * decks, lo, hi, ctx.rate)
        return {"added_db": float(db(pd + pr) - db(pd)), "method": "mix minus decks"}
    k = loc["deck_index"]

    own = _source_excess(ctx, loc, lo, hi) if stems else None

    def power(a: float, b: float) -> float:
        if not stems:
            return _region_power(ctx.seg(a, b), lo, hi)
        return _region_power(np.asarray(ctx.deck_signal(k, a, b), np.float64), lo, hi, ctx.rate)
    a, r = power(t0, t1), power(t0 + bar, t1 + bar)
    if a <= 0 or r <= 0:
        return {"added_db": 0.0, "method": "no signal"}
    raw = float(db(a) - db(r))
    if own is not None:
        return {"added_db": raw - own, "method": "deck vs the song's stems", "song_own_excess_db": round(own, 2)}
    if raw > SPILL_DB:            # (the next bar is one of the song's downbeats: this can only lower it)
        d = tl.decks[k]
        span = (d["enter_s"], d["end_s"]) if stems else d["solo_s"]
        for t in tl.downbeats_between(*span):
            if all(abs(t - x) > 0.1 for x in fx_ends):
                r = max(r, power(t + AFTER_ONE_S[0], t + AFTER_ONE_S[1]))
    return {"added_db": float(db(a) - db(r)), "method": "song's loudest other downbeat",
            "confidence": ESTIMATED_CONFIDENCE}


def _locations(ctx) -> list[dict]:
    tl = ctx.timeline
    locs = []
    names = [d["name"] for d in tl.decks]
    for e in ctx.report.get("events", []):
        if e.get("event") == "echo_out_and_riser":
            end = float(e["output_s"]) + float(e.get("bar_s", 0))
            locs.append({"kind": f"riser ({e.get('riser')}) + echo-out", "end_s": end,
                         "length_s": float(e.get("bar_s", 2.0)), "sweep": True, "deck": e["deck"],
                         "master": True,          # summed into the mix after the decks; the next song plays on
                         "deck_index": min(names.index(e["deck"]) + 1, len(names) - 1),
                         "fix_param": "fx.sweep_for level (mix_last_bar) / mix.RISER_PEAK_REL"})
    for j in tl.joins:
        f = j.get("fill") or {}
        if j["kind"] == "song->outro":
            bar = tl.bar_len(int(tl.bar_at(j["time_s"])) - 1)
            locs.append({"kind": "outro sweep", "end_s": j["time_s"], "length_s": bar / 2, "sweep": True,
                         "deck": j["deck"], "deck_index": j["deck_index"], "fix_param": "fx.sweep_for level (outro_start)"})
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
                     "fill": f, "deck_index": j["deck_index"], "segment": j.get("segment"),
                     "fix_param": "fills level_db (choose_fill / place_join_fill)",
                     "pickup_frames": int((j.get("join") or {}).get("pickup_frames") or 0)})
    return sorted(locs, key=lambda x: x["end_s"])


def _monotony(ctx) -> list[Finding]:
    """The same effect type back to back, or on too many joins (read from the report's
    join events, which hold the effect actually placed; a preset counts as its family),
    and the same for the fill on each song's cue."""
    from ..transition_fx import effect_type
    events = ctx.report.get("events", [])
    ev = sorted((e for e in events if e.get("event") == "echo_out_and_riser"), key=lambda e: float(e["output_s"]))
    entered = {e["deck"]: float(e["output_s"]) for e in events if e.get("event") == "enter"}
    cues = [{"deck": t.get("name"), "output_s": entered.get(t.get("name")), "riser": j["fill"]["kind"].split("+")[0]}
            for t in ctx.report.get("tracks") or [] for j in (t.get("djedit") or {}).get("joins") or []
            if str(j.get("kind", "")).startswith("intro->") and (j.get("fill") or {}).get("kind")]
    return (_repeats(ctx, ev, "joins", "transition effect", "transition_fx.RULES / plan_transitions", effect_type)
            + _repeats(ctx, cues, "cues", "cue fill", "djedit cue_fill_avoid / fills.choose_fill", effect_type))


def _repeats(ctx, ev: list[dict], unit: str, what: str, param: str, effect_type) -> list[Finding]:
    """The monotony rule on one list of effects, in set order."""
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
    ctx.notes.append(f"FX variety: {n} {unit}, {len(set(types))} effect types ({', '.join(types)}); "
                     f"most used {top} x{types.count(top)}; {len(runs)} back-to-back run(s).")
    out = []
    for k, m in runs:
        e = ev[k + 1]
        out.append(Finding(
            "fx", "fx_monotony", e["output_s"] if e["output_s"] is None else float(e["output_s"]),
            ramp(m, 2, 5, 0.2, 0.6),
            f"{types[k]} on {m} {unit} in a row",
            f"The same kind of {what} ({types[k]}) on {m} {unit} back to back gets boring; "
            "a producer would change it.",
            {"type": types[k], "joins_in_a_row": m, "types": types, "effect": what},
            {"param": param}, {"fx": types[k]}, confidence=1.0))
    share = types.count(top) / n
    if types.count(top) >= 3 and share > MONOTONY_SHARE:
        sev = ramp(share, MONOTONY_SHARE, 1.0, 0.2, 0.7)
        out.append(Finding(
            "fx", "fx_monotony", None, sev if n >= MONOTONY_LONG_SET else min(sev, 0.4),
            f"{top} on {types.count(top)} of {n} {unit}",
            f"{types.count(top)} of the {n} {unit} use the same kind of {what} ({top}): the set needs "
            "more variety (other sweeps, rolls, a reverse).",
            {"type": top, "share": round(share, 3), "joins": n, "types": types, "effect": what},
            {"param": param}, {"fx": top}, confidence=1.0))
    return out


def critique(ctx) -> list[Finding]:
    tl = ctx.timeline
    out: list[Finding] = _monotony(ctx)
    ctx.fx_measures = []
    locs = _locations(ctx)
    fx_ends = [x["end_s"] for x in locs]
    for loc in locs:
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
        burst = F.burst_db(ctx.mono, int(end * SR), int(bar * SR), SR) if loc.get("master") else None
        if burst is not None:
            m["burst_db"] = round(burst, 2)
            if burst > BURST_DB:
                seam = next((s for s in tl.seams if s["out"] == loc["deck"]), {})
                out.append(Finding(
                    "fx", "fx_burst_loud", end - 0.5, ramp(burst, BURST_DB, 15.0, 0.4, 0.8),
                    f"{loc['kind']} bursts out",
                    f"Its last half second is {burst:.1f} dB over the bars before it at 2-8 kHz: the effect jumps "
                    "out of the mix instead of leading into the next song.",
                    {**est, "burst_db": round(burst, 2)},
                    {"action": "lower_fill_level", "delta_db": -float(burst - BURST_DB + 2.0), **fix},
                    {**where, "out": seam.get("out"), "in": seam.get("in")}))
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
            added = _added_after_one(ctx, loc, end, bar, lo, hi, fx_ends)
            m["effect_added_db"], m["spill_method"] = round(added["added_db"], 2), added["method"]
            if added["added_db"] > SPILL_DB and snr >= 0 and not voc:
                out.append(Finding(
                    "fx", "fx_tail_spill", end, ramp(added["added_db"], SPILL_DB, 15.0, 0.3, 0.7),
                    f"{loc['kind']} spills past the one",
                    f"In the effect's band it adds {added['added_db']:.0f} dB to the first 150 ms after the "
                    f"downbeat ({added['method']}): the tail hangs over the new section instead of ending "
                    "on the one.",
                    {**est, **added, "post_downbeat_excess_db": round(spill, 2)},
                    {"action": "cut_fx_tail", "param": "fx end frame / tail fade", **fix}, where,
                    confidence=min(conf, added.get("confidence", conf))))
    return out
