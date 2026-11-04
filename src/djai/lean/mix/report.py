"""What the report says about a render: handover rows, song loudness, vocal overlap (DJAI-057, 076)."""
from __future__ import annotations

import numpy as np

from .buffer import release_pages
from .deck import INTRO_BARS, Deck, bar_scale, cue_bar, vbar

HANDOVER_TOL_MS = 1.0     # handover vs chorus end vs incoming body start (DJAI-076)


def _handover_row(hp: dict, d: Deck, first: int, local: np.ndarray, o0: int, overlap: int,
                  rate: int) -> dict:
    """One join's handover record (DJAI-076), all in output seconds.

    ``handover_s``: where the outgoing deck's release reaches 0 (its fade end; nothing
    of it -- fade, echo, riser -- sounds after it); ``outgoing_gone_measured_s``: the
    first frame from which the rendered outgoing deck is silent; ``outgoing_chorus_end_s``:
    the outgoing mix chorus's last-bar end, from the edit/exit record (native bar,
    mapped through the fast frame); ``incoming_body_start_s``: the incoming cue (native
    bar 8, its body's first line) on the grid both decks share. The incoming audio is
    then moved by ``incoming_beat_align_ms`` (hits lined up with the outgoing's, as
    measured) -- reported, not counted in the differences. Raises AssertionError
    when a chorus-end handover misses by more than ``HANDOVER_TOL_MS``."""
    od, lo, n = hp["deck"], hp["local"], hp["n"]
    ms = lambda f: round(1000.0 * f / rate, 3)
    ho = hp["o0"] + int(lo[n])
    j_ce = None if hp["ce_nat"] is None else vbar(od, hp["ce_nat"]) - hp["first"]
    ce = hp["o0"] + int(lo[j_ce]) if j_ce is not None and 0 <= j_ce < len(lo) else None
    grid0 = hp["o0"] + int(lo[n - overlap])       # incoming span start, outgoing's grid
    j_cue = cue_bar(d) - first
    body = grid0 + int(local[j_cue])
    uo = hp["units"]["out"]
    si = bar_scale(d, first)
    # the outgoing song's native bar lines through its overlap (output frames)
    lines = {hp["o0"] + int(lo[vbar(od, k) - hp["first"]])
             for k in range(len(od.bar_map) if od.bar_map else len(od.bar_frames))
             if 0 <= vbar(od, k) - hp["first"] <= n}
    hold = hp["hold_nat"]
    ch_bars = None if (hold is None or hp["ce_nat"] is None) else int(hp["ce_nat"] - hold)
    k4, k6 = hp["units"]["k4"], hp["units"]["k6"]
    row = {"from": hp["name"], "to": d.name, "rule": hp["rule"],
           "handover_s": round(ho / rate, 5),
           "outgoing_chorus_end_s": None if ce is None else round(ce / rate, 5),
           "incoming_body_start_s": round(body / rate, 5),
           "handover_minus_chorus_end_ms": None if ce is None else ms(ho - ce),
           "body_start_minus_handover_ms": ms(body - ho),
           "outgoing_gone_measured_s": round(hp["gone"] / rate, 5),
           "gone_minus_handover_ms": ms(hp["gone"] - ho),
           "incoming_beat_align_ms": ms(o0 - (hp["o0"] + int(lo[n - overlap]))),
           "overlap_fast_bars": int(overlap),
           "overlap_native_bars_out": int(overlap // uo), "overlap_native_bars_in": int(overlap // si),
           "incoming_intro_native_bars": INTRO_BARS,
           "incoming_intro_native_bars_played": int(overlap // si),
           "outgoing_chorus_native_bars": ch_bars,
           "overlap_is_outgoing_chorus_second_half": None if ch_bars is None else
           bool(2 * (overlap // uo) == ch_bars),
           "bass_swap_s": [round((hp["o0"] + hp["knob"][0]) / rate, 5), round((hp["o0"] + hp["knob"][1]) / rate, 5)],
           "bass_swap_out_native_bars_before_end": [(overlap - k4) / uo, (overlap - k6) / uo],
           "fade_echo_riser_s": [round((hp["o0"] + hp["fx"][0]) / rate, 5), round((hp["o0"] + hp["fx"][1]) / rate, 5)],
           "fx_out_native_bars": (n - int(np.searchsorted(lo, hp["fx"][0]))) / uo,
           "on_outgoing_bar_lines": bool(all(hp["o0"] + x in lines for x in (*hp["knob"], hp["fx"][0], int(lo[n])))
                                         and grid0 in lines)}
    row["ok"] = bool(row["rule"] != "chorus_end" or (
        ce is not None and abs(ho - ce) <= HANDOVER_TOL_MS * rate / 1000
        and abs(body - ho) <= HANDOVER_TOL_MS * rate / 1000
        and hp["gone"] <= ho + HANDOVER_TOL_MS * rate / 1000 and row["on_outgoing_bar_lines"]))
    if not row["ok"]:
        raise AssertionError(f"DJAI-076 handover {hp['name']}->{d.name} off the chorus end: {row}")
    return row


def song_loudness(master: np.ndarray, decks: list[Deck], p: dict, bounds: np.ndarray,
                  rate: int) -> dict:
    """Integrated loudness (BS.1770) of each song's solo part of the finished mix
    (between overlaps) -- the check that no song dominates another (DJAI-057)."""
    import pyloudnorm

    meter = pyloudnorm.Meter(rate)
    res = {}
    ov = p["overlap"]
    for i, d in enumerate(decks):
        g0 = p["starts"][i] + (ov if i > 0 else 0)
        g1 = p["starts"][i] + p["counts"][i] - (ov if i < len(decks) - 1 else 0)
        a, b = int(bounds[g0]), int(bounds[min(g1, len(bounds) - 1)])
        seg = np.array(master[a:b], np.float32)
        res[d.name] = round(float(meter.integrated_loudness(seg)), 2) if len(seg) > rate * 3 else None
        del seg
        release_pages(master)
    vals = [v for v in res.values() if v is not None]
    res["spread_lu"] = round(max(vals) - min(vals), 2) if vals else None
    return res


def vocal_overlap_spans(spans: list[tuple[int, np.ndarray]], rate: int) -> dict:
    """Pairwise vocal overlap of adjacent decks, using only their shared span."""
    total, windows = 0.0, []

    def get(x):                       # an array, or a callable loading it (long sets: two at a time)
        return np.asarray(x() if callable(x) else x, np.float32)
    loaded = ((o, get(x)) for o, x in spans)
    prev = next(loaded, None)
    for nxt in loaded:
        (oa, va), (ob, vb) = prev, nxt
        prev = nxt
        a0, a1 = max(oa, ob), min(oa + len(va), ob + len(vb))
        if a1 <= a0:
            continue
        pad = int(2 * rate)                  # context so the activity reference is the deck's own
        ref_a = va[:]
        ref_b = vb[:]
        r = vocal_overlap([np.concatenate((np.zeros(0, np.float32), x)) for x in
                           (va[a0 - oa:a1 - oa], vb[a0 - ob:a1 - ob])], rate,
                          refs=[ref_a, ref_b])
        total += r["seconds"]
        windows += [round(a0 / rate + w, 2) for w in r["windows"]]
    return {"seconds": total, "windows": windows[:50],
            "method": "50 ms vocal-stem RMS > deck p95-15 dB and > -45 dBFS on two decks"}


def vocal_overlap(tracks: list[np.ndarray], rate: int, win_s: float = 0.05,
                  refs: list[np.ndarray] | None = None) -> dict:
    """Seconds where two or more decks' vocal stems are simultaneously active.

    Activity = 50 ms RMS above (track 95th percentile - 15 dB) and above -45 dBFS.
    Stem bleed and the threshold make this an estimate, not phonation truth.
    """
    win = int(win_s * rate)
    acts = []
    for k, t in enumerate(tracks):
        n = len(t) // win
        db = 10 * np.log10(np.mean(t[:n * win].reshape(n, win).astype(np.float64) ** 2, axis=1)
                           + 1e-12)
        src = refs[k] if refs is not None else t
        m = len(src) // win
        rdb = 10 * np.log10(np.mean(src[:m * win].reshape(m, win).astype(np.float64) ** 2, axis=1)
                            + 1e-12) if m else db
        ref = np.percentile(rdb[rdb > -90], 95) if np.any(rdb > -90) else -90
        acts.append((db > ref - 15) & (db > -45))
    n = min(len(a) for a in acts)
    both = np.sum(np.stack([a[:n] for a in acts]), axis=0) >= 2
    idx = np.nonzero(both)[0]
    return {"seconds": float(both.sum() * win_s),
            "windows": [round(float(i * win_s), 2) for i in idx[:50]],
            "method": "50 ms vocal-stem RMS > p95-15 dB and > -45 dBFS on two decks"}
