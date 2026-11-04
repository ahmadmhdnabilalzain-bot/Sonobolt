"""Critic 3 -- clashes in the overlaps: two basslines, two vocals, keys, low-mid mud.

* **Two basslines** (DJAI-055/068 "never two basses"): ``deck_envelopes.npz``
  holds each deck's < 150 Hz level in the output (50 ms), power-averaged over a
  beat here. Both decks count as "bass on" when each is within 8 dB of its own
  solo p90 and within 8 dB of the other. The planned knob crossing (bars 5-6) gives about one bar of that;
  more than 1.25 bars is reported (0.3) up to 3 bars (0.9). Without envelopes:
  the mix's < 150 Hz power in overlap bars 5-7 vs the solo bars around it
  (> 3 dB more = two basses summing).
* **Two vocals**: ``vocal_tracks.npy`` per deck, the renderer's own activity
  rule (50 ms RMS > p95 - 15 dB and > -45 dBFS); > 0.5 s of both singing.
* **Key clash**: chroma (80 Hz-5 kHz) of each deck in the overlap when
  ``deck_tracks`` exists, else of the outgoing song's last 8 solo bars and
  the incoming song's first 8; Krumhansl key -> Camelot distance, plus an
  interval-dissonance score of the two chroma distributions (minor 2nds,
  tritones, major 7ths) in excess of each deck against itself.
  Camelot distance >= 2 with excess dissonance > 0.02 is reported.
* **Low-mid mud**: 200-500 Hz power in overlap bars 1-7 vs the louder of the
  two solo neighbours, and its share of the 100 Hz-8 kHz power; > 2.5 dB more
  = two full arrangements stacking up (engineer rule R6: cut the outgoing
  low-mids ~4 dB at 300 Hz).
* **Harsh melody clash** (DJAI-113): per overlap bar and half-octave band
  (300 Hz-4.8 kHz) the median of each deck's short-time band power (the median over
  a bar's frames leaves sustained notes, not drum hits). A band collides where it
  is a peak of the incoming deck (>= ``COLLIDE_PEAK_DB`` over its median band), the
  outgoing song is there too (within ``COLLIDE_OUT_RANGE_DB`` of its strongest
  band) and the incoming deck is about level with it or over it. ``melody_clash_db`` = the worst band's
  median over the bars; > ``COLLIDE_DB`` is reported, higher with key distance.
  No stem here: anything sustained in the incoming deck counts. Limits: a level
  measure, no pitch; thresholds set from renders with and without the melody, not
  validated by listening.
"""
from __future__ import annotations

import numpy as np

from .common import SR, Finding, band, camelot_distance, chroma, cross_dissonance, db, key_of, ramp

BASS_ON_DB = 8.0
BASS_GRACE_BARS = 1.25
VOCAL_S = 0.5
MUD_DB = 2.5
COLLIDE_BAND_HZ = np.geomspace(300.0, 4800.0, 9)   # melodic range; hats and shakers sit above it
COLLIDE_PEAK_DB = 2.0
COLLIDE_OUT_RANGE_DB = 25.0
COLLIDE_DB = -1.0      # the incoming peak band at least level with the outgoing song (within this)


def _common(ta, va, tb, vb):
    lo, hi = max(ta[0], tb[0]), min(ta[-1], tb[-1])
    if hi <= lo:
        return None
    t = np.arange(lo, hi, 0.05)
    return t, np.interp(t, ta, va), np.interp(t, tb, vb)


def _beat_smooth(v: np.ndarray, beat_s: float) -> np.ndarray:
    """Power-average a 50 ms dB envelope over one beat (kicks and note decays
    make the raw envelope swing 10-20 dB inside a beat)."""
    k = max(1, int(round(beat_s / 0.05)))
    p = 10 ** (np.asarray(v, np.float64) / 10)
    return 10 * np.log10(np.convolve(p, np.ones(k) / k, mode="same") + 1e-12)


def _solo_p90(ctx, k: int, which: str) -> float | None:
    e = ctx.deck_env(k, which)
    if e is None:
        return None
    t, v = e
    v = _beat_smooth(v, ctx.timeline.beat_s(float(t[len(t) // 2])))
    a, b = ctx.timeline.decks[k]["solo_s"]
    m = (t >= a) & (t <= b) & (v > -100)
    return float(np.percentile(v[m], 90)) if m.sum() > 20 else None


def _bandpow(x, lo, hi):
    return float(np.mean(np.square(band(x, SR, lo, hi), dtype=np.float64))) if len(x) else 0.0


def band_collision(a: np.ndarray, b: np.ndarray, rate: int, bars_s) -> dict | None:
    """Peak band energy collision of two output-aligned mono decks (see module doc):
    ``a`` outgoing, ``b`` incoming, ``bars_s`` bar edges in seconds from their start."""
    from scipy.signal import stft
    n = min(len(a), len(b))
    if n < 4096:
        return None
    f, t, A = stft(np.asarray(a[:n], np.float64), rate, nperseg=4096, noverlap=3072)
    B = stft(np.asarray(b[:n], np.float64), rate, nperseg=4096, noverlap=3072)[2]
    pa, pb = np.abs(A) ** 2, np.abs(B) ** 2
    edges = list(zip(bars_s, bars_s[1:]))
    idx = [(f >= lo) & (f < hi) for lo, hi in zip(COLLIDE_BAND_HZ, COLLIDE_BAND_HZ[1:])]
    sus = lambda P: db(np.array([[np.median(P[m][:, (t >= t0) & (t < t1)].sum(axis=0)) for t0, t1 in edges]
                                 for m in idx]) + 1e-12)
    da, dbk = sus(pa), sus(pb)
    over = dbk - da
    hit = (dbk >= np.median(dbk, axis=0) + COLLIDE_PEAK_DB) & (da >= da.max(axis=0) - COLLIDE_OUT_RANGE_DB)
    per_band = np.median(np.where(hit, over, -60.0), axis=1)
    k = int(np.argmax(per_band))
    return {"melody_clash_db": round(float(per_band[k]), 2),
            "band_hz": [int(COLLIDE_BAND_HZ[k]), int(COLLIDE_BAND_HZ[k + 1])],
            "bars_colliding": int((hit[k] & (over[k] > COLLIDE_DB)).sum()), "bars": len(edges)}


def critique(ctx) -> list[Finding]:
    tl = ctx.timeline
    out: list[Finding] = []
    for s in tl.seams:
        g, ov = s["global_bar"], s["overlap_bars"]
        t0, t1 = tl.bar_time(g), tl.bar_time(g + ov)
        bar = tl.bar_len(g)
        where = {"seam": s["index"], "out": s["out"], "in": s["in"]}
        name = f"transition {s['index'] + 1} ({s['out']} -> {s['in']})"
        # ---- two basslines
        ea, eb = ctx.deck_env(s["out_index"], "low_db"), ctx.deck_env(s["in_index"], "low_db")
        pa, pb = _solo_p90(ctx, s["out_index"], "low_db"), _solo_p90(ctx, s["in_index"], "low_db")
        if ea is not None and eb is not None and pa is not None and pb is not None:
            beat = tl.beat_s(t0)
            c = _common(ea[0], _beat_smooth(ea[1], beat), eb[0], _beat_smooth(eb[1], beat))
            if c is not None:
                t, va, vb = c
                m = (t >= t0) & (t <= t1 + bar)
                both = m & (va >= pa - BASS_ON_DB) & (vb >= pb - BASS_ON_DB) & (np.abs(va - vb) <= BASS_ON_DB)
                secs = float(both.sum() * 0.05)
                bars = secs / bar
                ev = {"double_bass_s": round(secs, 2), "double_bass_bars": round(bars, 2),
                      "outgoing_solo_p90_db": round(pa, 1), "incoming_solo_p90_db": round(pb, 1),
                      "method": "deck_envelopes low_db (< 150 Hz)"}
                if both.any():
                    ev["first_s"] = float(t[both][0])
                s.setdefault("measures", {})["double_bass_bars"] = round(bars, 2)
                if bars > BASS_GRACE_BARS:
                    out.append(Finding(
                        "clash", "double_bass", float(t[both][0]) if both.any() else t0,
                        ramp(bars, BASS_GRACE_BARS, 3.0, 0.3, 0.9), f"Two basslines in {name}",
                        f"Both songs' bass play at full for about {bars:.1f} bars: the low end gets "
                        "boomy and the kicks fight. Only one bass at a time -- swap the bass knobs "
                        "faster (incoming bass lower for longer, outgoing out by bar 7).",
                        ev, {"action": "tighten_bass_swap", "param": "mix.BASS_KNOB_MIN_DB / swap bars",
                             "value_db": -15.0}, where))
        else:
            lo_ov = _bandpow(ctx.seg(tl.bar_time(g + ov * 4 // 8), tl.bar_time(g + ov - 1)), 30, 150)
            lo_a = _bandpow(ctx.seg(tl.bar_time(max(0, g - 4)), t0), 30, 150)
            lo_b = _bandpow(ctx.seg(t1, tl.bar_time(g + ov + 4)), 30, 150)
            ex = float(db(lo_ov) - db(max(lo_a, lo_b, 1e-12)))
            if ex > 3.0:
                out.append(Finding(
                    "clash", "double_bass", tl.bar_time(g + ov // 2), ramp(ex, 3.0, 8.0, 0.3, 0.8),
                    f"Low end piles up in {name}",
                    f"The sub/bass in the second half of the overlap is {ex:.1f} dB above either song "
                    "alone: probably both basslines at once.",
                    {"low_excess_db": round(ex, 1), "method": "mix-only < 150 Hz power"},
                    {"action": "tighten_bass_swap", "param": "mix.BASS_KNOB_MIN_DB / swap bars"}, where, confidence=0.5))   # mix-only: low-band sum, not per deck
        # ---- two vocals
        if ctx.vocals is not None:
            from .stream import vocal_overlap      # = mix.vocal_overlap, refs as 50 ms dB rows
            va = ctx.deck_signal(s["out_index"], t0, t1 + bar, kind="vocal")
            vb = ctx.deck_signal(s["in_index"], t0, t1 + bar, kind="vocal")
            da, dbk = tl.decks[s["out_index"]], tl.decks[s["in_index"]]
            if va is not None and vb is not None and len(va) and len(vb):
                ra = ctx.deck_window_db(s["out_index"], da["enter_s"], da["end_s"], kind="vocal")
                rb = ctx.deck_window_db(s["in_index"], dbk["enter_s"], dbk["end_s"], kind="vocal")
                n = min(len(va), len(vb))
                r = vocal_overlap([va[:n], vb[:n]], ctx.rate, ref_dbs=[ra, rb])
                s.setdefault("measures", {})["vocal_overlap_s"] = r["seconds"]
                if r["seconds"] > VOCAL_S:
                    tw = t0 + (r["windows"][0] if r["windows"] else 0.0)
                    out.append(Finding(
                        "clash", "double_vocal", tw, ramp(r["seconds"], VOCAL_S, 4.0, 0.4, 1.0),
                        f"Two vocals at once in {name}",
                        f"Both songs sing together for {r['seconds']:.1f} s: the lyrics turn to "
                        "mush. Fade the outgoing vocal before the incoming one starts, or move the "
                        "incoming cue a bar later.",
                        {"seconds": r["seconds"], "windows_s": [round(t0 + w, 2) for w in r["windows"][:10]]},
                        {"action": "fade_outgoing_vocal_earlier", "param": "mix vrel / pickup fade"}, where))
        else:
            vo = ctx.report.get("vocal_overlap") or {}
            ws = [w for w in vo.get("windows", []) if t0 <= w <= t1 + bar]
            if len(ws) * 0.05 > VOCAL_S:
                out.append(Finding(
                    "clash", "double_vocal", ws[0], ramp(len(ws) * 0.05, VOCAL_S, 4.0, 0.4, 1.0),
                    f"Two vocals at once in {name}", "The render report shows both songs singing together.",
                    {"seconds": len(ws) * 0.05, "source": "mix_report.vocal_overlap"},
                    {"action": "fade_outgoing_vocal_earlier", "param": "mix vrel / pickup fade"}, where))
        # ---- key clash
        a_sig = ctx.deck_signal(s["out_index"], t0, tl.bar_time(g + ov - 1))
        b_sig = ctx.deck_signal(s["in_index"], t0, tl.bar_time(g + ov - 1))
        if a_sig is not None and b_sig is not None and len(a_sig) > ctx.rate:
            from .common import resample
            ca, cb = chroma(resample(a_sig, ctx.rate, SR), SR), chroma(resample(b_sig, ctx.rate, SR), SR)
            meth = "per-deck chroma in the overlap"
        else:
            ca = chroma(ctx.seg(tl.bar_time(max(0, g - 8)), t0), SR)
            cb = chroma(ctx.seg(t1, tl.bar_time(g + ov + 8)), SR)
            meth = "chroma of the solo bars either side of the overlap"
        if ca.any() and cb.any():
            ka, kb = key_of(ca), key_of(cb)
            dist = camelot_distance(ka["camelot"], kb["camelot"])
            excess = cross_dissonance(ca, cb) - 0.5 * (cross_dissonance(ca, ca) + cross_dissonance(cb, cb))
            ev = {"outgoing_key": ka, "incoming_key": kb, "camelot_distance": dist,
                  "excess_dissonance": round(excess, 4), "method": meth}
            s.setdefault("measures", {})["camelot_distance"] = dist
            conf = float(np.clip(min(ka["fit"], kb["fit"]) / 0.6, 0.3, 1.0))   # key-profile fit
            if meth.startswith("chroma of the solo"):
                conf *= 0.8              # neighbours, not the overlap itself
            if dist >= 2 and excess > 0.02:
                sev = (0.25 if dist == 2 else 0.45 if dist == 3 else 0.6)
                sev = max(sev, ramp(excess, 0.02, 0.08, 0.2, 0.7))
                out.append(Finding(
                    "clash", "key_clash", t0, sev, f"Keys rub in {name}",
                    f"{ka['key']} ({ka['camelot']}) against {kb['key']} ({kb['camelot']}): "
                    f"{dist} steps apart on the Camelot wheel; the harmony sours while both play. "
                    "Keep the overlap drums-only, shorten it, or pitch the incoming song.",
                    ev, {"action": "reduce_harmonic_overlap", "param": "overlap bars / incoming OTHER level",
                         "alternatives": ["mix.plan(overlap=4)", "pitch incoming +-1 semitone",
                                          "setplan reorder"]}, where, confidence=conf))
        # ---- harsh melody clash (peak band energy collision)
        if a_sig is not None and b_sig is not None and len(a_sig) > ctx.rate:
            hit = band_collision(a_sig, b_sig, ctx.rate, [tl.bar_time(g + k) - t0 for k in range(ov)])
            if hit is not None:
                s.setdefault("measures", {})["melody_clash_db"] = hit["melody_clash_db"]
                if hit["melody_clash_db"] > COLLIDE_DB:
                    dist_k = s["measures"].get("camelot_distance") or 0
                    sev = ramp(hit["melody_clash_db"], COLLIDE_DB, 8.0, 0.25, 0.7) + (0.1 if dist_k >= 2 else 0.0)
                    out.append(Finding(
                        "clash", "melody_clash", t0, min(sev, 0.8), f"Melody hits hard in {name}",
                        f"The incoming song's strong {hit['band_hz'][0]}-{hit['band_hz'][1]} Hz band sits "
                        f"{hit['melody_clash_db']:+.1f} dB against the outgoing song there for "
                        f"{hit['bars_colliding']} of {hit['bars']} bars: the melody comes in harsh. "
                        "Dip that band in the incoming melody while both play.",
                        {**hit, "camelot_distance": dist_k, "method": "per-deck sustained band power per bar"},
                        {"action": "reduce_harmonic_overlap", "param": "mix.MEL_KEY_GRADE / incoming OTHER level"},
                        where, confidence=0.5))
        # ---- low-mid mud
        seg_ov = ctx.seg(t0, tl.bar_time(g + ov - 1))
        seg_a = ctx.seg(tl.bar_time(max(0, g - 8)), t0)
        seg_b = ctx.seg(t1, tl.bar_time(g + ov + 8))
        if len(seg_ov) and len(seg_a) and len(seg_b):
            lm = [_bandpow(x, 200, 500) for x in (seg_ov, seg_a, seg_b)]
            tot = [_bandpow(x, 100, 8000) for x in (seg_ov, seg_a, seg_b)]
            ex = float(db(lm[0]) - db(max(lm[1], lm[2])))
            share = float(db(lm[0] / tot[0]) - db(max(lm[1] / tot[1], lm[2] / tot[2])))
            s.setdefault("measures", {})["lowmid_excess_db"] = round(ex, 2)
            if ex > MUD_DB:
                out.append(Finding(
                    "clash", "lowmid_mud", t0, ramp(ex, MUD_DB, 6.0, 0.25, 0.8), f"Mud in {name}",
                    f"The 200-500 Hz range is {ex:.1f} dB thicker in the overlap than either song "
                    "alone: two full arrangements stacking up, the mix gets boxy/muddy. Cut the "
                    "outgoing low-mids (~ -4 dB at 300 Hz) while both play.",
                    {"lowmid_excess_db": round(ex, 2), "lowmid_share_change_db": round(share, 2)},
                    {"action": "lowmid_cut_outgoing", "param": "daw.engineer.lowmid_cut (R6)",
                     "value_db": -4.0, "hz": 300.0}, where))
    return out
