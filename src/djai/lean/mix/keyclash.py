"""When two keys rub: the key rule for one handover and the melody's dynamic EQ (DJAI-113)."""
from __future__ import annotations

import numpy as np
from scipy.signal import istft, stft

from ..setplan import camelot_distance
from ..stretch import warp
from .deck import Deck
from .state import DeckPass, RenderState

KEY_CLASH_DISTANCE = 2    # Camelot steps from which two keys rub (relative major/minor = 1)
KEY_CLASH_OTHER_DB = -20.0   # incoming intro OTHER during a clashing overlap (strongly reduced)
KEY_CLASH_OTHER_HP_HZ = 2000.0   # ... but its top (hats, shakers, percussion) is kept,
KEY_CLASH_OTHER_HP_DB = -8.0     # high-passed at 2 kHz, 8 dB down: the song is heard arriving
KEY_CLASH_OUT_MID_DB = -4.0  # outgoing instrument mids over the last 2 overlap bars
TUNING_GAP_CENTS = 25.0   # songs tuned this far apart rub in every key: 3 of 52 songs were 19 to 38 cents off standard tuning
TUNING_GAP_DISTANCE = 3   # ... and are treated as at least this many Camelot steps apart. Both my choice, not heard yet
KEY_HARD_DISTANCE = 6     # from this Camelot distance the melody leaves the overlap; closer: graded dips
MEL_BAND_HZ = np.geomspace(150.0, 9600.0, 13)   # melody bands: half octaves over the bass crossover
MEL_NFFT = 4096           # STFT of the dynamic EQ (hop = 1/4)
MEL_MASK_DB = 6.0         # a band this far under the outgoing song is masked: nothing to tame
MEL_PEAK_DB = 6.0         # full weight this far above the melody's own median band
MEL_OUT_RANGE_DB = 30.0   # the outgoing song counts in a band within this of its strongest band
MEL_DEADBAND_DB = 1.0     # smaller dips are left alone
# key distance -> (dip per dB of collision, deepest dip): graded, heavy clash means more dip
MEL_KEY_GRADE = ((0, 0.5, 4.0), (1, 0.5, 4.0), (2, 1.0, 8.0), (3, 1.25, 10.0), (5, 1.5, 12.0))


def tuning_gap(outgoing: "Deck", incoming: "Deck") -> float | None:
    """Cents between the two songs' tunings (0 to 50: tuning is known within a semitone only); None when not measured."""
    a, b = outgoing.info.get("tuning_cents"), incoming.info.get("tuning_cents")
    if a is None or b is None:
        return None
    apart = abs(float(a) - float(b)) % 100.0
    return round(min(apart, 100.0 - apart), 1)


def key_rule(outgoing: "Deck", incoming: "Deck") -> dict:
    """Key-clash decision for one handover (see module doc)."""
    ov = incoming.info.get("overrides") or {}
    mode = str(ov.get("key_rule", "auto"))
    ka, kb = outgoing.info.get("camelot"), incoming.info.get("camelot")
    dist = None
    if ka and kb:
        try:
            dist = int(camelot_distance(ka, kb))
        except (ValueError, TypeError):
            dist = None
    camelot, gap = dist, tuning_gap(outgoing, incoming)
    if gap is not None and gap >= TUNING_GAP_CENTS:
        dist = max(dist or 0, TUNING_GAP_DISTANCE)
    apply = mode == "force" or (mode == "auto" and dist is not None and dist >= KEY_CLASH_DISTANCE)
    return {"keys": [ka, kb], "distance": dist, "camelot_distance": camelot, "tuning_gap_cents": gap, "mode": mode, "apply": bool(apply),
            "other_db": float(ov.get("clash_other_db", KEY_CLASH_OTHER_DB)),
            "other_hp_db": float(ov.get("clash_other_hp_db", KEY_CLASH_OTHER_HP_DB)),
            "other_hp_hz": KEY_CLASH_OTHER_HP_HZ,
            "hard": bool(apply and (mode == "force" or dist >= KEY_HARD_DISTANCE)),
            "outgoing_mid_db": float(ov.get("clash_mid_db", KEY_CLASH_OUT_MID_DB))}


def _mel_stft(x: np.ndarray, rate: int):
    return stft(np.asarray(x, np.float64).T, rate, nperseg=MEL_NFFT, noverlap=MEL_NFFT * 3 // 4)


def _mel_band_db(f: np.ndarray, Z: np.ndarray, spans: list[np.ndarray]) -> np.ndarray:
    """Band x bar dB (stereo power): STFT ``Z`` (channels, freqs, frames), ``spans`` = frames per bar."""
    P = np.mean(np.abs(Z) ** 2, axis=0)
    idx = [(f >= lo) & (f < hi) for lo, hi in zip(MEL_BAND_HZ, MEL_BAND_HZ[1:])]
    return 10 * np.log10(np.array([[P[m][:, s].sum(axis=0).mean() if s.any() else 0.0 for s in spans]
                                   for m in idx]) + 1e-12)


def melody_dips(mel: np.ndarray, mel_bars, outgoing: np.ndarray, out_bars, distance: int | None,
                rate: int, gain_db=0.0, off_from: int | None = None) -> tuple[np.ndarray, dict]:
    """What to take out of the melody: (signal to subtract from it, report row).

    ``mel``: the melody, stereo, with its overlap bar frames ``mel_bars``; ``gain_db``: fader
    and trim on it (per bar); ``outgoing``: the outgoing song as placed, ``out_bars`` its
    frames of the same bars. Per bar and band (dB): ``M - O + MEL_MASK_DB`` (how far the
    melody sticks out over the outgoing song, masked below 0) x weight of the band as one of
    the melody's own peaks (over its median band) x weight of the outgoing song being there
    (within ``MEL_OUT_RANGE_DB`` of its strongest band in the overlap), scaled and capped by
    the key distance (``MEL_KEY_GRADE``). The dips follow the bars (bar centres, linear) and
    ease to 0 from ``off_from`` to the last bar line; bands meet in soft triangles.

    ponytail: stationary band levels per bar, no pitch or genre model.
    """
    mel_bars = np.asarray(mel_bars, np.int64)
    n = int(mel_bars[-1])
    f, t, Zm = _mel_stft(mel[:n], rate)
    fr = t * rate
    M = _mel_band_db(f, Zm, [(fr >= a) & (fr < b) for a, b in zip(mel_bars, mel_bars[1:])]) + gain_db
    fo, to, Zo = _mel_stft(outgoing[:int(out_bars[-1])], rate)
    fro = to * rate
    O = _mel_band_db(fo, Zo, [(fro >= a) & (fro < b) for a, b in zip(out_bars, out_bars[1:])])
    peak = np.clip((M - np.median(M, axis=0)) / MEL_PEAK_DB, 0.0, 1.0)
    there = np.clip((O - (O.max() - MEL_OUT_RANGE_DB)) / 10.0, 0.0, 1.0)
    collision = np.maximum(M - O + MEL_MASK_DB, 0.0) * peak * there
    _, scale, cap = MEL_KEY_GRADE[1] if distance is None else [g for g in MEL_KEY_GRADE if g[0] <= distance][-1]
    dips = np.minimum(collision * scale, cap)
    dips[dips < MEL_DEADBAND_DB] = 0.0
    if dips.shape[1] > 2:               # a fader, not a switch
        dips = np.apply_along_axis(lambda x: np.convolve(np.pad(x, 1, mode="edge"), (0.25, 0.5, 0.25), "valid"), 1, dips)
    centre = 0.5 * (mel_bars[:-1] + mel_bars[1:])
    D = np.array([np.interp(fr, centre, d) for d in dips])
    off_from = int(mel_bars[-2]) if off_from is None else int(off_from)
    D *= np.clip((n - fr) / max(1, n - off_from), 0.0, 1.0)
    centres = np.sqrt(MEL_BAND_HZ[:-1] * MEL_BAND_HZ[1:])
    lf, c = np.log2(np.maximum(f, 1.0)), np.log2(centres)
    tri = np.array([np.interp(lf, c, np.eye(len(c))[k], left=0.0, right=0.0) for k in range(len(c))])
    gain = 10 ** (-(tri.T @ D) / 20)
    _, cut = istft(Zm * (1.0 - gain), rate, nperseg=MEL_NFFT, noverlap=MEL_NFFT * 3 // 4)
    change = 10 * np.log10(np.sum(np.abs(Zm * gain) ** 2) / max(np.sum(np.abs(Zm) ** 2), 1e-12) + 1e-12)
    return np.asarray(cut, np.float32).T[:n], {
        "band_hz": [int(round(x)) for x in centres], "key_distance": distance,
        "dip_db_by_band": [round(float(x), 1) for x in dips.max(axis=1)],
        "dip_db_by_bar": [round(float(x), 1) for x in dips.max(axis=0)],
        "max_dip_db": round(float(dips.max()), 1), "bands_dipped": int((dips.max(axis=1) > 0).sum()),
        "melody_level_change_db": round(float(change), 2),
        "collision_db_by_band": [round(float(x), 1) for x in collision.max(axis=1)],
        "melody_db_by_band": [round(float(x), 1) for x in np.median(M, axis=1)],
        "outgoing_db_by_band": [round(float(x), 1) for x in np.median(O, axis=1)],
        "method": "per bar: melody as played vs outgoing as placed, half-octave bands"}


def tame_melody(st: RenderState, dk: DeckPass) -> None:
    """Dip what collides in an incoming intro's melody, as played against the outgoing song as placed; the deck is
    warped again with the dip in (DJAI-113). Reports one ``melody_rows`` row per blend join."""
    if not dk.incoming:
        return
    i, d, kr, io, o0, local, ride, trim, src_b, u_in, out_l = (dk.i, dk.d, dk.kr, dk.io, dk.o0, dk.local, dk.ride, dk.trim,
                                                               dk.src_b, dk.u_in, dk.out_l)
    decks, rules, melody_rows, prev_tail, overlap, rate = st.decks, st.rules, st.melody_rows, st.prev_tail, dk.ov_in, st.rate
    mel_row = {"from": decks[i - 1].name, "to": d.name, "key_distance": rules[i]["distance"],
               "applied": False}
    melody_rows.append(mel_row)
    if io is None:
        mel_row["reason"] = "key rule: drums + bass intro" if kr["other_applied"] else "no melody stem"
    elif not np.any(io):
        mel_row["reason"] = "no melody in this intro bed"
    elif str((d.info.get("overrides") or {}).get("melody_eq", "auto")) == "off":
        mel_row["reason"] = "melody_eq off"
    elif prev_tail is not None and 0 <= o0 - prev_tail[0] <= len(prev_tail[1]):
        # as played: the intro fader and trim are on the melody; the outgoing deck's
        # fades, knobs and mid cut are in its tail. The dip goes in on the native
        # frames and the deck is warped again (a stretched stem would not cancel)
        bl = np.asarray(local[:overlap + 1], np.int64)
        ref = np.zeros((int(bl[-1]), 2), np.float32)
        tail = prev_tail[1][o0 - prev_tail[0]:o0 - prev_tail[0] + len(ref)]
        ref[:len(tail)] = tail
        played_db = [20 * np.log10(max(float(np.mean(ride[a:b])), 1e-6) * float(trim))
                     for a, b in zip(bl, bl[1:])]
        nb = np.asarray(src_b[:overlap + 1], np.int64)
        cut_m, row = melody_dips(io, nb, ref, bl, rules[i]["distance"], rate, np.asarray(played_db),
                                 int(nb[overlap - u_in["out"]]))
        mel_row.update(row, applied=bool(row["max_dip_db"] > 0))
        d.info["melody_eq"] = mel_row
        if mel_row["applied"]:
            src_mix = np.array(dk.src[:int(src_b[-1]) + int(rate)], np.float32)    # with what ``warp_deck`` already took out
            src_mix[:len(cut_m)] -= cut_m
            dk.m = warp(src_mix, src_b, out_l, rate)
        del cut_m, ref
