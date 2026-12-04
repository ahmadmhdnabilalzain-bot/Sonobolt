"""Stem-quality gates that need no ground truth (docs/stems/COMMERCIAL-SEPARATORS.md, sections 7.4 and 7.5).

Pure numpy and scipy, no model. Everything works on the **raw outputs of a separator** (drums, bass, vocals, melody
as the model returned them), before any "melody = mix - drums - vocals" completion; on a completed layout the sum
check passes by construction. The intro builder's runtime gates import these functions (INTROS-V2 PR-2).

* **B, with a pass line given by the owner or proposed** (``check_b``): sum-to-original residual, vocal-in-drum
  envelope correlation, kick versus 808. The constants say which numbers are the owner's and which are proposed.
* **C, proxies with no fixed pass line** (``proxies_c``): the four "DJ ear test" checks as numbers. Their pass lines are
  calibrated on the true stems of the tune half (``calibrate_lines``) before any held-out number is read.

Heuristic scores, not probabilities and not listening. Arrays are (n,) or (n, channels), float, sample rate ``rate``.
"""
from __future__ import annotations

import numpy as np
from scipy.signal import butter, sosfilt

# ---- B: pass lines. OWNER = given by the owner (4 Dec 2026); PROPOSED = my choice, to be confirmed.
SUM_RESIDUAL_DBFS_MAX = -25.0       # OWNER: RMS of (sum of stems - mix) below this
LOW_BAND_HZ = 120.0                 # PROPOSED: the "low end thinning" check reads below this
LOW_BAND_DELTA_DB_MAX = 1.0         # PROPOSED: |low-band energy of the stem sum - the mix's| within this
VOCAL_DRUM_CORR_MAX = 0.15          # OWNER: 300 Hz - 3 kHz RMS-envelope correlation, vocals vs drums, below this
MID_BAND_HZ = (300.0, 3000.0)       # OWNER
ENV_WIN_S, ENV_HOP_S = 0.020, 0.010  # PROPOSED envelope framing
ACTIVE_DBFS = -60.0                 # PROPOSED: a frame counts when either stem is above this
SUB_BAND_HZ = (30.0, 120.0)         # PROPOSED sub-bass band for the kick / 808 events
SHORT_EVENT_S, LONG_EVENT_S = 0.200, 0.300   # OWNER: under 200 ms is drums, over 300 ms is bass
EVENT_SHARE_MIN = 0.80              # PROPOSED: share of an event's sub-bass energy that must sit in its own stem
EVENT_PASS_FRACTION = 0.90          # PROPOSED: share of gated events that must pass
FLIP_SWING_MAX = 0.30               # PROPOSED: share swing across one long note's tail that counts as "flipping"
EVENT_FLOOR_DBFS = -35.0            # PROPOSED: sub-bass events quieter than this are not gated
EVENT_RISE_DB = 6.0                 # PROPOSED: onset = envelope rises this much within 50 ms
EVENT_REFRACTORY_S = 0.100         # PROPOSED: no second onset this soon after one (a slow attack must not count twice)
EVENT_DECAY_DB = 20.0               # PROPOSED: an event ends when it falls this far below its peak
MIN_ACTIVE_FRAMES = 50


def mono(x: np.ndarray) -> np.ndarray:
    x = np.asarray(x, dtype=np.float64)
    return x if x.ndim == 1 else x.mean(axis=1)


def _band(x: np.ndarray, rate: int, lo: float | None, hi: float | None, order: int = 4) -> np.ndarray:
    nyq = rate / 2.0
    hi = None if hi is not None and hi >= nyq * 0.99 else hi
    if lo and hi:
        sos = butter(order, [lo / nyq, hi / nyq], btype="band", output="sos")
    elif lo:
        sos = butter(order, lo / nyq, btype="high", output="sos")
    else:
        sos = butter(order, hi / nyq, btype="low", output="sos")
    return sosfilt(sos, x)      # causal: a zero-phase filter rings before an onset and invents early events


def rms_db(x: np.ndarray) -> float:
    return float(10 * np.log10(np.mean(np.square(x)) + 1e-20))


def envelope(x: np.ndarray, rate: int, win_s: float = ENV_WIN_S, hop_s: float = ENV_HOP_S) -> np.ndarray:
    """Frame RMS (linear amplitude), one value per hop."""
    win, hop = max(1, int(round(win_s * rate))), max(1, int(round(hop_s * rate)))
    if len(x) < win:
        return np.zeros(0)
    c = np.concatenate([[0.0], np.cumsum(np.square(x))])
    starts = np.arange(0, len(x) - win + 1, hop)
    return np.sqrt((c[starts + win] - c[starts]) / win)


def _db(e: np.ndarray) -> np.ndarray:
    return 20 * np.log10(e + 1e-10)


def _fit(*xs: np.ndarray) -> list[np.ndarray]:
    n = min(len(x) for x in xs)
    return [x[:n] for x in xs]


# ----------------------------------------------------------------------------------------------- B1
def sum_residual(mix: np.ndarray, stems: dict, rate: int) -> dict:
    """Residual of (sum of the given stems) - mix: RMS in dBFS, and the stem sum's energy below ``LOW_BAND_HZ`` against
    the mix's (dB; a negative number is thinned low end, e.g. a kick or 808 cancelling between stems)."""
    m = mono(mix)
    s = sum(mono(v)[:len(m)] if len(v) >= len(m) else np.pad(mono(v), (0, len(m) - len(v))) for v in stems.values())
    resid_db = rms_db(s - m)                 # 10 log10 of the mean square = 20 log10 of the RMS, dB re full scale
    lo_s = np.sum(np.square(_band(s, rate, None, LOW_BAND_HZ)))
    lo_m = np.sum(np.square(_band(m, rate, None, LOW_BAND_HZ)))
    delta = float(10 * np.log10((lo_s + 1e-20) / (lo_m + 1e-20)))
    return {"residual_dbfs": float(resid_db), "low_band_delta_db": delta,
            "pass": bool(resid_db < SUM_RESIDUAL_DBFS_MAX and abs(delta) <= LOW_BAND_DELTA_DB_MAX)}


# ----------------------------------------------------------------------------------------------- B2
def vocal_drum_corr(vocals: np.ndarray, drums: np.ndarray, rate: int, limit: float = VOCAL_DRUM_CORR_MAX) -> dict:
    """Pearson correlation of the 300 Hz - 3 kHz RMS envelopes of the vocal and drum stems, over the frames where either
    is above ``ACTIVE_DBFS``. ``corr`` is None when there are too few active frames (e.g. an instrumental). ``limit`` is the
    owner's 0.15 unless a song has a *measured exception*: where its true stems exceed 0.15, the line is the truth value + 0.05
    (coordinator, 4 Dec); pass that value in, and record it as an exception, not a new default."""
    v = _band(mono(vocals), rate, *MID_BAND_HZ)
    d = _band(mono(drums), rate, *MID_BAND_HZ)
    ev, ed = _fit(envelope(v, rate), envelope(d, rate))
    act = (_db(ev) > ACTIVE_DBFS) | (_db(ed) > ACTIVE_DBFS)
    if act.sum() < MIN_ACTIVE_FRAMES or np.std(ev[act]) < 1e-9 or np.std(ed[act]) < 1e-9:
        return {"corr": None, "frames": int(act.sum()), "pass": None}
    c = float(np.corrcoef(ev[act], ed[act])[0, 1])
    return {"corr": c, "frames": int(act.sum()), "limit": limit, "pass": bool(c < limit)}


# ----------------------------------------------------------------------------------------------- B3
def sub_events(ref_band: np.ndarray, rate: int) -> list[dict]:
    """Sub-bass events of one band signal: ``{start, end, duration_s}`` in frames of the ``ENV_HOP_S`` grid. An onset is
    a rise of ``EVENT_RISE_DB`` within 50 ms above ``EVENT_FLOOR_DBFS``; the event ends when it falls ``EVENT_DECAY_DB``
    below its peak or at the next onset."""
    e = _db(envelope(ref_band, rate))
    if len(e) < 12:
        return []
    back = max(1, int(round(0.050 / ENV_HOP_S)))
    refr = max(back, int(round(EVENT_REFRACTORY_S / ENV_HOP_S)))
    onsets, last = [], -10**9
    for i in range(back, len(e)):
        if e[i] > EVENT_FLOOR_DBFS and e[i] - e[i - back:i].min() >= EVENT_RISE_DB and i - last > refr:
            onsets.append(i)
            last = i
    out = []
    for k, a in enumerate(onsets):
        stop = onsets[k + 1] if k + 1 < len(onsets) else len(e)
        peak = e[a:min(a + refr, stop)].max()
        j = a + 1
        while j < stop and e[j] > peak - EVENT_DECAY_DB:
            j += 1
        out.append({"start": a, "end": j, "duration_s": (j - a) * ENV_HOP_S})
    return out


def kick_808(drums: np.ndarray, bass: np.ndarray, rate: int) -> dict:
    """Short sub-bass events (under 200 ms) should sit in the drum stem, long ones (over 300 ms) in the bass stem; a
    long note whose energy swings between the stems along its tail is flagged. Reference signal for the events is the
    sum of the two stems' sub-bass band (no mix needed)."""
    d = _band(mono(drums), rate, *SUB_BAND_HZ)
    b = _band(mono(bass), rate, *SUB_BAND_HZ)
    n = min(len(d), len(b))
    d, b = d[:n], b[:n]
    hop = int(round(ENV_HOP_S * rate))
    evs = sub_events(d + b, rate)
    short_ok = short_n = long_ok = long_n = flips = 0
    rows = []
    for ev in evs:
        a, z = ev["start"] * hop, min(n, ev["end"] * hop + int(ENV_WIN_S * rate))
        ed, eb = float(np.sum(d[a:z] ** 2)), float(np.sum(b[a:z] ** 2))
        share_d = ed / (ed + eb + 1e-20)
        row = {"duration_s": ev["duration_s"], "share_drums": share_d, "kind": "middle"}
        if ev["duration_s"] < SHORT_EVENT_S:
            row["kind"] = "short"
            short_n += 1
            short_ok += share_d >= EVENT_SHARE_MIN
        elif ev["duration_s"] > LONG_EVENT_S:
            row["kind"] = "long"
            long_n += 1
            long_ok += (1 - share_d) >= EVENT_SHARE_MIN
            seg = np.array_split(np.arange(a, z), 3)
            sh = []
            for s in seg:
                if len(s):
                    x, y = float(np.sum(d[s] ** 2)), float(np.sum(b[s] ** 2))
                    sh.append(x / (x + y + 1e-20))
            row["swing"] = float(max(sh) - min(sh)) if sh else 0.0
            flips += row["swing"] > FLIP_SWING_MAX
        rows.append(row)
    gated = short_n + long_n
    frac = (short_ok + long_ok) / gated if gated else None
    return {"events": len(evs), "short": short_n, "short_ok": int(short_ok), "long": long_n, "long_ok": int(long_ok),
            "flips": int(flips), "pass_fraction": frac,
            "pass": None if frac is None else bool(frac >= EVENT_PASS_FRACTION and flips <= max(0, (1 - EVENT_PASS_FRACTION) * long_n))}


def check_b(mix: np.ndarray, est: dict, rate: int, vocal_limit: float = VOCAL_DRUM_CORR_MAX) -> dict:
    """B1 to B3 on a separator's raw outputs ``est`` = {drums, bass, vocals, melody} (any may be missing)."""
    out = {"sum": sum_residual(mix, {k: v for k, v in est.items() if k != "rhythm"}, rate)}
    out["vocal_in_drums"] = vocal_drum_corr(est["vocals"], est["drums"], rate, vocal_limit) if "vocals" in est and "drums" in est else None
    out["kick_808"] = kick_808(est["drums"], est["bass"], rate) if "drums" in est and "bass" in est else None
    return out


# ----------------------------------------------------------------------------------------------- C
def _gaps(drums_env: np.ndarray) -> np.ndarray:
    """Boolean frame mask of the inter-hit gaps of a drum envelope: 120 ms after a hit to 20 ms before the next."""
    e = _db(drums_env)
    back = max(1, int(round(0.050 / ENV_HOP_S)))
    hits = [i for i in range(back, len(e)) if e[i] > ACTIVE_DBFS and e[i] - e[i - back:i].min() >= EVENT_RISE_DB
            and (not i or e[i] >= e[i - 1]) and (i + 1 >= len(e) or e[i] >= e[i + 1])]
    mask = np.zeros(len(e), bool)
    after, before = int(round(0.120 / ENV_HOP_S)), int(round(0.020 / ENV_HOP_S))
    for k, h in enumerate(hits):
        nxt = hits[k + 1] if k + 1 < len(hits) else len(e)
        a, z = h + after, nxt - before
        if z - a >= 3:
            mask[a:z] = True
    return mask


def drum_gap_leak(drums: np.ndarray, vocals: np.ndarray, rate: int) -> dict:
    """C1, vocal syllables in the drum stem's inter-hit gaps. ``leak_db``: the drum stem's 300 Hz - 3 kHz level inside the
    gaps, dB relative to the vocal stem's level in the same gaps (higher = more leak); ``gap_corr``: correlation of the
    two envelopes inside the gaps (a syllable-shaped leak follows the vocal). Short gaps make a syllable-rate (3-8 Hz)
    modulation analysis unreliable, so this reads level and envelope shape instead."""
    d = _band(mono(drums), rate, *MID_BAND_HZ)
    v = _band(mono(vocals), rate, *MID_BAND_HZ)
    ed, ev = _fit(envelope(d, rate), envelope(v, rate))
    mask = _gaps(envelope(mono(drums), rate))[:len(ed)]
    ed, ev, mask = ed[:len(mask)], ev[:len(mask)], mask[:len(ed)]
    if mask.sum() < MIN_ACTIVE_FRAMES:
        return {"leak_db": None, "gap_corr": None, "gap_frames": int(mask.sum())}
    ld = 10 * np.log10(np.mean(ed[mask] ** 2) + 1e-20) - 10 * np.log10(np.mean(ev[mask] ** 2) + 1e-20)
    c = float(np.corrcoef(ed[mask], ev[mask])[0, 1]) if np.std(ed[mask]) > 1e-9 and np.std(ev[mask]) > 1e-9 else None
    return {"leak_db": float(ld), "gap_corr": c, "gap_frames": int(mask.sum())}


def bass_sustain(bass: np.ndarray, reference: np.ndarray, rate: int) -> dict:
    """C2, 808 sustain continuity. Long sub-bass notes (over 300 ms) are found in ``reference``'s 30-120 Hz band (the mix,
    or the true bass); inside each, the bass stem's envelope minus the reference's, in dB, should stay flat. ``dip_db``: the
    median of the per-note largest drop below that note's median offset; ``low_frac``: frames more than 6 dB under it."""
    b = _band(mono(bass), rate, *SUB_BAND_HZ)
    r = _band(mono(reference), rate, *SUB_BAND_HZ)
    n = min(len(b), len(r))
    b, r = b[:n], r[:n]
    eb, er = _db(envelope(b, rate)), _db(envelope(r, rate))
    m = min(len(eb), len(er))
    eb, er = eb[:m], er[:m]
    dips, low, tot = [], 0, 0
    for ev in sub_events(r, rate):
        if ev["duration_s"] <= LONG_EVENT_S:
            continue
        a, z = ev["start"], min(m, ev["end"])
        if z - a < 5:
            continue
        diff = eb[a:z] - er[a:z]
        k = int(round(0.050 / ENV_HOP_S))
        sm = np.convolve(diff, np.ones(k) / k, mode="same") if len(diff) >= k else diff
        off = float(np.median(sm))
        dips.append(float(off - sm.min()))
        low += int(np.sum(sm < off - 6.0))
        tot += len(sm)
    if not dips:
        return {"dip_db": None, "low_frac": None, "notes": 0}
    return {"dip_db": float(np.median(dips)), "low_frac": low / max(1, tot), "notes": len(dips)}


def vocal_hat_leak(vocals: np.ndarray, drums: np.ndarray, rate: int) -> dict:
    """C3, snare / hi-hat transients and 5-12 kHz sibilance in the vocal stem. ``onset_db``: the vocal stem's 5-12 kHz level
    within +/-20 ms of the drum stem's onsets, dB above its level elsewhere (higher = hits leak into the vocal);
    ``flux_corr``: correlation of the vocal's 5-12 kHz envelope with the drum stem's onset flux."""
    v = _band(mono(vocals), rate, 5000.0, 12000.0)
    ev = envelope(v, rate)
    dflux = np.maximum(np.diff(_db(envelope(mono(drums), rate)), prepend=-100.0), 0.0)
    n = min(len(ev), len(dflux))
    ev, dflux = ev[:n], dflux[:n]
    if n < MIN_ACTIVE_FRAMES:
        return {"onset_db": None, "flux_corr": None}
    hit = dflux >= EVENT_RISE_DB / 2
    near = np.convolve(hit.astype(float), np.ones(5), mode="same") > 0      # +/-2 frames = +/-20 ms
    if near.sum() < 5 or (~near).sum() < 5:
        return {"onset_db": None, "flux_corr": None}
    od = 10 * np.log10(np.mean(ev[near] ** 2) + 1e-20) - 10 * np.log10(np.mean(ev[~near] ** 2) + 1e-20)
    c = float(np.corrcoef(ev, dflux)[0, 1]) if np.std(ev) > 1e-12 and np.std(dflux) > 1e-9 else None
    return {"onset_db": float(od), "flux_corr": c}


def transient_ratio_db(x: np.ndarray, rate: int) -> float:
    """Positive flux of the 2-8 kHz envelope against its body, in dB: higher = sharper attacks."""
    e = envelope(_band(mono(x), rate, 2000.0, 8000.0), rate)
    if len(e) < 3:
        return float("nan")
    flux = np.maximum(np.diff(e), 0.0)
    return float(10 * np.log10((np.sum(flux ** 2) + 1e-20) / (np.sum(e ** 2) + 1e-20)))


def melody_transient_loss(melody: np.ndarray, reference: np.ndarray, rate: int) -> dict:
    """C4, melody transient loss. ``loss_db``: the reference's transient ratio minus the melody stem's (positive = the
    melody lost attacks). The reference is the mix minus the true (or separated) drums and vocals."""
    n = min(len(melody), len(reference))
    loss = transient_ratio_db(reference[:n], rate) - transient_ratio_db(melody[:n], rate)
    return {"loss_db": None if not np.isfinite(loss) else float(loss)}


def proxies_c(mix: np.ndarray, est: dict, rate: int, reference: dict | None = None) -> dict:
    """The four C proxies for one clip. ``est`` = a separator's {drums, bass, vocals, melody}. ``reference`` = the same
    layout from the true stems, where they exist (used for the bass and melody comparisons); otherwise the mix and the
    mix minus the separator's own drums and vocals."""
    m = np.asarray(mix, dtype=np.float64)
    out = {"drum_gap": None, "bass_sustain": None, "vocal_hat": None, "melody_transient": None}
    if "drums" in est and "vocals" in est:
        out["drum_gap"] = drum_gap_leak(est["drums"], est["vocals"], rate)
        out["vocal_hat"] = vocal_hat_leak(est["vocals"], est["drums"], rate)
    if "bass" in est:
        out["bass_sustain"] = bass_sustain(est["bass"], m if reference is None or reference.get("bass") is None else reference["bass"], rate)
    if "melody" in est:
        if reference is not None and reference.get("melody") is not None:
            ref_m = reference["melody"]
        elif "drums" in est and "vocals" in est:
            n = min(len(m), len(est["drums"]), len(est["vocals"]))
            ref_m = m[:n] - np.asarray(est["drums"], np.float64)[:n] - np.asarray(est["vocals"], np.float64)[:n]
        else:
            ref_m = None
        out["melody_transient"] = None if ref_m is None else melody_transient_loss(est["melody"], ref_m, rate)
    return out


# ----------------------------------------------------------------------------------------------- calibration
C_PROXY_KEYS = {"drum_gap": "leak_db", "vocal_hat": "onset_db", "bass_sustain": "dip_db", "melody_transient": "loss_db"}
LINE_QUANTILE = 0.90


def calibrate_lines(true_values: dict[str, list], quantile: float = LINE_QUANTILE) -> dict:
    """Pass lines for the C proxies from the proxies of the **true stems** of the tune half: a separated stem passes when
    its value is no worse (higher) than ``quantile`` of the true stems' values. ``true_values`` = {proxy: [value, ...]}
    (None entries are dropped). Fixed before any held-out number is read (docs/stems/TUNING.md)."""
    out = {}
    for k, vals in true_values.items():
        v = np.array([x for x in vals if x is not None and np.isfinite(x)], dtype=float)
        out[k] = {"line": float(np.quantile(v, quantile)) if len(v) else None, "n": int(len(v)), "quantile": quantile}
    return out


def passes_c(proxies: dict, lines: dict) -> dict:
    """{proxy: True/False/None} against calibrated ``lines`` (None when the value or the line is missing)."""
    res = {}
    for k, key in C_PROXY_KEYS.items():
        val = (proxies.get(k) or {}).get(key)
        line = (lines.get(k) or {}).get("line")
        res[k] = None if val is None or line is None else bool(val <= line)
    return res
