"""Stem judge, full range and stereo, with a truth mode (docs/stems/METHOD-REVERSE.md section 6, J1 to J4).

``check_full(mix, stems, rate, words=None, refs=None, truth=None)`` -> report with ``score_full`` (this judge) and
``score`` (the old judge, ``stemcheck.check``, unchanged, on the same input, so earlier numbers stay comparable).
``check_windows(...)``: the same on three windows, with their mean and spread. ``truth_scores(est, true, rate)``:
SDR, SI-SDR, bleedless/fullness-style and per-source interference against true stems.

What changes against ``stemcheck`` (each a stated rule, METHOD-REVERSE section 6):

* **Range** (J3). Leaks are read from 30 Hz to 16 kHz at 44.1 kHz (old: 60 Hz to 8 kHz at 22.05 kHz), so the
  808 and sub-kick band and cymbal or sibilance leak count. Per-band levels are reported below 150 Hz, 150 Hz
  to 2 kHz and above 2 kHz.
* **Stereo** (J3). Each stem is read on L, R and side (old: the mono mid only, where a side-only leak cancels);
  the finding uses the worst of the three, each re the stem's mean channel power.
* **Bass** (J3). A ``bass`` stem, when given, is judged like the others: 12 pairs instead of 6.
* **Not gameable by a projection de-bleed** (J2). See ``leak``.
* **Independent reference** (J2). ``refs={"vocals": ...}``: an estimate from a model that is not in the product
  path, used in place of our own stem as the reference for that source.
* **Truth gate** (J4). A leak pair counts in ``score_full`` only where its reading tracks truth on the
  validation set (``stemcheck_validation.json``, Spearman rho >= 0.6 over at least 10 separations, see
  ``VALIDATION_RHO``). Other pairs are reported as unvalidated and carry no finding.
* **Three windows** (J4): ``check_windows`` reads three windows and reports their mean, minimum and spread.

How ``score_full`` relates to ``score``: the same formula (``report.score_of``: 10 x prod(1 - 0.35 (sev x conf)^2)),
the same warn/fail lines and severity map (``stemcheck.THRESHOLDS``, ``_sev``), the same 0.8 confidence for a
leak, and the same non-leak findings (sum, timing, ridges, partials, floor, hits, gating, noise), taken from the
old judge's own numbers. Only the six leak findings are replaced, by this module's leak readings on the
validated pairs. So the two agree when a leak lives in 60 Hz to 8 kHz in the mid channel and was not
over-subtracted; ``score_full`` is lower where a leak sits below 60 Hz, above 8 kHz, in the side channel, in
the bass stem, or under a de-bleed that over-subtracted; it can be higher where a pair is unvalidated.
Both are heuristic scales, not probabilities, and neither has been checked by listening.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from scipy.signal import stft

from .. import SAMPLE_RATE
from . import stemcheck as old
from .common import Finding, resample
from .report import score_of

SR = 44100
N_FFT, HOP = 4096, 1024              # 93 ms / 23 ms, the old judge's resolution at twice its rate
FPS = SR / HOP
EDGES_HZ = (30, 60, 100, 150, 250, 400, 650, 1000, 1600, 2500, 4000, 6300, 10000, 16000)   # >= 3 bins each
BANDS = {"below_150": (30, 150), "150_to_2k": (150, 2000), "above_2k": (2000, 16000)}
GROUP_S = 2.0                        # shortest group of frames; a band's group is longer until it has GROUP_CELLS
GROUP_CELLS = 8192                   # cells, so a narrow low band averages tonal coincidence as a wide one does
# Chance level: the reference shifted in time by 32 shifts drawn once from 5 to 300 frames (0.1 to 7 s) with a
# fixed seed, so every run reads the same. A band and group counts only what exceeds the 75th percentile of the 32
# chance readings, not their mean. Two reasons: (1) in-key parts and tuned kicks share partials, and in a band of 3
# bins below 100 Hz that coincidence has few independent cells; on the bench's true stems the median left two pairs
# up to 2 dB over the warn line, the 75th percentile kept every pair at least 4 dB under it (tests); (2) a stem
# holding copies of the source at some of these delays raises the chance level only at those shifts, and the 75th
# percentile is set by the other shifts: on the bench, copies at 5 of the 32 delays moved a -24 dB leak by 0.5 dB,
# at 7 by 1.3 dB (the old judge's 4 fixed shifts and their mean let 4 copies hide it by about 10 dB). Cost, stated: a looped source repeats inside its own shifted copies, so its leak reads low; a -20 dB
# 808 leak (one note every half bar) reads about -24 dB. That bias is toward clean, so truth mode stays the check.
SHIFTS = tuple(int(x) for x in np.sort(np.random.default_rng(20261108).choice(np.arange(5, 301), 32, replace=False)))
CHANCE_Q = 75
ORDER = ("drums", "bass", "vocals", "melody")
VALIDATION_RHO = 0.6                 # J4; the reason is in ``validated``
VALIDATION_MIN_N = 10
VALIDATION_FILE = Path(__file__).with_name("stemcheck_validation.json")
OLD_LEAKS = ("vocals_in_drums", "melody_in_drums", "vocals_in_melody", "drums_in_melody", "drums_in_vocals",
             "melody_in_vocals")


def _db(p, floor=1e-14):
    return 10.0 * np.log10(np.maximum(p, floor))


def _stereo(x, rate):
    x = resample(np.asarray(x, np.float32), rate, SR)
    return np.column_stack((x, x)) if x.ndim == 1 else x[:, :2]


def _tf(x):
    return stft(np.asarray(x, np.float32), SR, nperseg=N_FFT, noverlap=N_FFT - HOP, boundary=None, padded=False)[2]


def _channels(x) -> dict:
    """STFTs of L, R, side and mid of a (frames, 2) signal."""
    L, R = _tf(x[:, 0]), _tf(x[:, 1])
    return {"L": L, "R": R, "S": (L - R) / 2, "M": (L + R) / 2}


_EDGES = np.round(np.array(EDGES_HZ) * N_FFT / SR).astype(int)
def _group_frames(b: int) -> int:
    """Frames per group in band ``b``: at least ``GROUP_S``, and long enough for ``GROUP_CELLS`` cells. Rule: an
    independent source must read as chance. In-key parts share partials at almost the same frequency and stay in
    phase for seconds, which the squared sum (see ``leak``) counts; longer groups let it average out. Measured on the
    bench's true stems (exactly in tune, the worst case), 2 s groups of >= 8192 cells read about 17 dB lower
    chance than 0.5 s groups of >= 2048, and every leak and de-bleed case the same within 1 dB. A 3-bin band at
    30 Hz therefore takes the whole window as one group."""
    return max(int(GROUP_S * FPS), int(np.ceil(GROUP_CELLS / (_EDGES[b + 1] - _EDGES[b]))))


def _band_group(c) -> list:
    """Per band of ``EDGES_HZ``: sums of a (bins, frames) array over the band, per group of ``_group_frames``."""
    return [np.add.reduceat(c[lo:hi].sum(axis=0), np.arange(0, c.shape[1], _group_frames(b)))
            for b, (lo, hi) in enumerate(zip(_EDGES[:-1], _EDGES[1:]))]


def _explained(A, PA, Rf, PR, floor) -> list:
    """Power of A explained by R per band and group: |sum of A R*|^2 / sum |R|^2 over the cells where R is the louder
    of the two. The magnitude of the complex sum, so neither its sign nor its phase can hide it (see ``leak``)."""
    sel = (PR > PA) & (PR > floor)
    return [np.abs(c) ** 2 / (p + 1e-20) for c, p in zip(_band_group(A * np.conj(Rf) * sel), _band_group(PR * sel))]


def leak(target: dict, ref_mid, denom: float) -> dict:
    """How much of a source (``ref_mid``, its reference's mid-channel STFT) is inside a stem (``target``: its L, R,
    side STFTs), as a level re ``denom`` (the stem's mean channel power), worst channel, with per-band levels.

    The statistic: per band and group, the magnitude of the complex sum of A R*, squared, minus the chance level
    (``SHIFTS``). Never clipped, never only the real part, so a sign-flipped copy of the source and a copy turned
    by any angle both count. The old ``coherent_leak`` squared the real part clipped at zero: an over-subtracting
    de-bleed read as no leak, and a 90 degree Hilbert turn of the stem hid a -24 dB leak as -50 dB.

    What a projection de-bleed (METHOD-REVERSE 5.3; J2) can still do to it, stated plainly. The de-bleed subtracts
    alpha x reference per band and block. A de-bleed fitted to this judge's own bands, groups and cell selection (or
    finer) nulls this reading whether it removes leak or the stem's own content: measured on oracle-mask stems, a
    leak truth reads at -31 dB read as -43 dB. In a trial, reading it again on a second band grid offset by half a
    band moved such a case by 0.5 dB, so no second grid is used. No reading taken from our own stems can rule this out: truth mode
    and an independent reference (``refs``) are the checks, and the reason a lever counts only when truth agrees."""
    ref_mid = ref_mid[:_EDGES[-1]]                       # nothing above 16 kHz is read
    PR = np.abs(ref_mid) ** 2
    floor = np.percentile(PR, 99.9) * 1e-5
    by = {}
    for ch in ("L", "R", "S"):
        A = target[ch][:_EDGES[-1]]
        PA = np.abs(A) ** 2
        e = _explained(A, PA, ref_mid, PR, floor)
        nulls = [_explained(A, PA, np.roll(ref_mid, s, axis=1), np.roll(PR, s, axis=1), floor) for s in SHIFTS]
        by[ch] = [eb - np.percentile([nl[b] for nl in nulls], CHANCE_Q, axis=0) for b, eb in enumerate(e)]
    tot = {ch: sum(float(v.sum()) for v in w) for ch, w in by.items()}
    worst = max(tot, key=tot.get)
    w = by[worst]
    bands = {}
    for name, (lo, hi) in BANDS.items():
        bands[name] = _db(max(sum(float(w[k].sum()) for k in range(len(w)) if lo <= EDGES_HZ[k] < hi), 0.0) / denom, 1e-9)
    b = int(np.argmax([v.sum() for v in w]))
    return {"re_stem_db": _db(max(tot[worst], 0.0) / denom, 1e-9),
            "by_channel_db": {ch: _db(max(v, 0.0) / denom, 1e-9) for ch, v in tot.items()},
            "by_band_db": bands, "worst_channel": {"L": "left", "R": "right", "S": "side"}[worst],
            "time_s": float(np.argmax(w[b]) * _group_frames(b) / FPS)}


def _layout(stems: dict) -> dict:
    """drums, vocals, (bass), melody = the rest. Without a bass stem the bass stays in the melody."""
    rest = [v for k, v in stems.items() if k not in ("drums", "vocals", "bass")]
    out = {"drums": stems["drums"], "vocals": stems["vocals"], "melody": sum(rest)}
    if "bass" in stems:
        out["bass"] = stems["bass"]
    return {k: out[k] for k in ORDER if k in out}


def leaks(stems: dict, rate: int = SAMPLE_RATE, refs: dict | None = None) -> dict:
    """Every ordered pair ``{src}_in_{dst}``. ``refs``: independent estimates of a source, used as its reference."""
    st = _layout(stems)
    n = min(len(v) for v in st.values())
    X = {k: _channels(_stereo(v[:n], rate)) for k, v in st.items()}
    refm = {k: _channels(_stereo(np.asarray(refs[k])[:n], rate))["M"] if refs and k in refs else X[k]["M"] for k in st}
    out = {}
    for dst in st:
        denom = float(np.mean([np.sum(np.abs(X[dst][c]) ** 2) for c in ("L", "R")])) + 1e-20
        for src in st:
            if src != dst:
                out[f"{src}_in_{dst}"] = {**leak(X[dst], refm[src], denom),
                                          "reference": "independent" if refs and src in refs else "own"}
    return out


# --------------------------------------------------------------------------- truth mode (J1)
def _mel_db(x):
    import librosa
    S = np.concatenate([np.abs(_tf(x[:, c])) ** 2 for c in range(2)], axis=1)
    return _db(librosa.filters.mel(sr=SR, n_fft=N_FFT, n_mels=256) @ S, 1e-10)


def bleed_full(est, ref) -> dict:
    """Bleedless and fullness in the style MVSEP/MSST publish: mel power in dB, estimate minus truth, both floored
    80 dB under the truth's peak; bleedless = 100 / (1 + mean of the positive differences), fullness = 100 / (1 +
    mean size of the negative ones). Re-implemented from their description, not their code, so compare these only
    with each other, not with published numbers. 100 = no excess (bleedless) or nothing missing (fullness)."""
    r, e = _mel_db(ref), _mel_db(est)
    top = r.max() - 80.0
    d = np.maximum(e, top) - np.maximum(r, top)
    pos, neg = d[d > 0], -d[d < 0]
    return {"bleedless": 100.0 / (1.0 + (float(pos.mean()) if pos.size else 0.0)),
            "fullness": 100.0 / (1.0 + (float(neg.mean()) if neg.size else 0.0))}


def truth_scores(est: dict, true: dict, rate: int = SAMPLE_RATE, block_s: float = 2.0) -> dict:
    """Per stem against true stems in the same layout (J1).

    * ``sdr_db``: global SDR as MDX and MVSEP report it, one number over the whole clip and both channels
      (10 log10 of truth power over error power); not museval's BSS Eval SDR (framewise, distortion filter,
      median over frames), so do not compare it with SiSEC tables. ``si_sdr_db``: scale-invariant, the same way.
    * ``bleedless``, ``fullness``: see ``bleed_full``.
    * ``interference_db[src]``: power of the true ``src`` inside this estimate, re the estimate. Per channel (L, R),
      ``EDGES_HZ`` band and ``block_s`` block, the estimate is fitted by complex least squares on all true stems
      (a band-and-block stand-in for BSS Eval's projection), and ``src``'s fitted part is counted. Truth is not
      ours, so no de-bleed of our stems can move this except by really removing the source.
    * ``missing_db``: the true stem's power the estimate does not reproduce (|1 - a|^2 of its own fitted gain), re
      the true stem: the loss term SDR mixes in with interference. Both levels are over 30 Hz to 16 kHz."""
    keys = [k for k in est if k in true]
    n = min(len(v) for v in (*[est[k] for k in keys], *[true[k] for k in keys]))
    E = {k: _stereo(np.asarray(est[k])[:n], rate) for k in keys}
    T = {k: _stereo(np.asarray(true[k])[:n], rate) for k in true}
    blk = max(1, int(block_s * FPS))
    out = {}
    src_names = list(T)
    TS = {c: np.stack([_tf(T[k][:, c]) for k in src_names]) for c in range(2)}   # sources x bins x frames
    for k in keys:
        e, t = E[k].astype(np.float64), T[k].astype(np.float64)
        a = np.sum(e * t) / (np.sum(t * t) + 1e-20)
        interf = {s: 0.0 for s in src_names}
        band_i = {s: dict.fromkeys(BANDS, 0.0) for s in src_names}
        miss = 0.0
        pe = 0.0
        for c in range(2):
            Y = _tf(E[k][:, c])
            pe += float(np.sum(np.abs(Y[_EDGES[0]:_EDGES[-1]]) ** 2))
            S = TS[c]
            for b in range(len(EDGES_HZ) - 1):
                lo, hi = _EDGES[b], _EDGES[b + 1]
                for f0 in range(0, Y.shape[1], blk):
                    y = Y[lo:hi, f0:f0 + blk].ravel()
                    M = S[:, lo:hi, f0:f0 + blk].reshape(len(src_names), -1)
                    G = M.conj() @ M.T
                    co = np.linalg.solve(G + 1e-9 * (np.trace(G).real / len(G) + 1e-20) * np.eye(len(G)), M.conj() @ y)
                    pw = np.abs(co) ** 2 * np.sum(np.abs(M) ** 2, axis=1)
                    j = src_names.index(k)
                    miss += float(np.abs(1 - co[j]) ** 2 * np.sum(np.abs(M[j]) ** 2))
                    for i, s in enumerate(src_names):
                        if s != k:
                            interf[s] += float(pw[i])
                            for name, (blo, bhi) in BANDS.items():
                                if blo <= EDGES_HZ[b] < bhi:
                                    band_i[s][name] += float(pw[i])
        pt = float(sum(np.sum(np.abs(TS[c][src_names.index(k), _EDGES[0]:_EDGES[-1]]) ** 2) for c in range(2))) + 1e-20
        out[k] = {"sdr_db": float(_db(np.sum(t * t), 1e-20) - _db(np.sum((e - t) ** 2), 1e-20)),
                  "si_sdr_db": float(_db(np.sum((a * t) ** 2), 1e-20) - _db(np.sum((e - a * t) ** 2), 1e-20)),
                  **bleed_full(E[k], T[k]),
                  "interference_db": {s: _db(v / (pe + 1e-20), 1e-12) for s, v in interf.items() if s != k},
                  "interference_by_band_db": {s: {b: _db(v / (pe + 1e-20), 1e-12) for b, v in d.items()}
                                              for s, d in band_i.items() if s != k},
                  "missing_db": _db(miss / pt, 1e-12)}
    return out


# --------------------------------------------------------------------------- truth gate (J4)
def load_validation(path=VALIDATION_FILE) -> dict:
    """The validation table. Missing or unreadable is an error, never an empty table: an empty table would silently
    turn every leak finding off and leave a clean-looking score."""
    try:
        tab = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise RuntimeError(f"stem judge validation table {path} is missing or unreadable ({e}); rebuild it with "
                           "tools/qa/stembench/validate_judge.py") from e
    if not isinstance(tab, dict) or not isinstance(tab.get("pairs"), dict):
        raise RuntimeError(f"stem judge validation table {path} has no 'pairs'; rebuild it")
    return tab


def validated(table: dict, layout: str, pair: str) -> bool:
    """A pair is believed where its judge reading ranks separations as truth does: Spearman rho >= 0.6 over at least
    10 separations of the validation set. Why 0.6: it is METHOD-REVERSE's J4 line; at rho = 0.6 Kendall's tau is
    about 0.42, so about 29 % of the pairs of separations are still ordered against truth, which is the most
    disagreement a score that decides between models can carry; and at n = 20 it is significant at p < 0.01, so
    it is not luck. Below 10 separations no rho is believed."""
    row = ((table.get("pairs") or {}).get(layout) or {}).get(pair) or {}
    return row.get("rho") is not None and row["rho"] >= VALIDATION_RHO and row.get("n", 0) >= VALIDATION_MIN_N


def spearman(x, y) -> float | None:
    x, y = np.asarray(x, float), np.asarray(y, float)
    if len(x) < 3 or np.ptp(x) == 0 or np.ptp(y) == 0:
        return None
    rx, ry = (np.argsort(np.argsort(v, kind="stable"), kind="stable").astype(float) for v in (x, y))
    return float(np.corrcoef(rx, ry)[0, 1])


def validation_table(items: list[dict]) -> dict:
    """``items``: dicts {"layout": "3" | "4", "judge": leaks(...), "truth": truth_scores(...)}. Per layout and pair,
    Spearman of the judge's level against truth's interference of the same source in the same stem."""
    pairs: dict = {}
    for lay in sorted({it["layout"] for it in items}):
        rows = [it for it in items if it["layout"] == lay]
        pairs[lay] = {}
        for p in rows[0]["judge"]:
            src, dst = p.split("_in_")
            x = [it["judge"][p]["re_stem_db"] for it in rows]
            y = [it["truth"][dst]["interference_db"][src] for it in rows]
            r = spearman(x, y)
            pairs[lay][p] = {"rho": None if r is None else round(r, 3), "n": len(rows)}
    return {"threshold_rho": VALIDATION_RHO, "min_n": VALIDATION_MIN_N, "pairs": pairs}


# --------------------------------------------------------------------------- judgement
def _limits_db(dst: str) -> tuple[float, float]:
    """The old lines by where the leak lands: drums play solo in intros, so nothing masks a leak into them; bass,
    vocals and melody play under or over other music (the old judge's reason, extended to bass)."""
    return old.THRESHOLDS["vocals_in_drums_db"] if dst == "drums" else old.THRESHOLDS["vocals_in_melody_db"]


def judge_full(old_nums: dict, lk: dict, layout: str, table: dict) -> list[Finding]:
    F = [f for f in old.judge(old_nums) if f.code not in OLD_LEAKS]
    for p, v in lk.items():
        if not validated(table, layout, p):
            continue
        src, dst = p.split("_in_")
        s = old._sev(v["re_stem_db"], *_limits_db(dst))
        if s > 0:
            top = max(v["by_band_db"], key=v["by_band_db"].get)
            F.append(Finding("stems", p, v["time_s"], s, f"{src.capitalize()} in the {dst} stem",
                             f"{src.capitalize()} is in the {dst} stem at {v['re_stem_db']:.0f} dB re the {dst} "
                             f"(worst channel: {v['worst_channel']}; most of it {top.replace('_', ' ')} Hz).",
                             {f"{p}_db": old._r(v["re_stem_db"]), "by_band_db": {k: old._r(x) for k, x in v["by_band_db"].items()},
                              "reference": v["reference"]}, confidence=0.8))
    return F


LIMITS = [
    "Heuristic scales, not probabilities; thresholds from the old judge (synthetic bench), not listening tests.",
    "Without refs, leak is read against our own stems: a de-bleed fitted to this judge's own bands, groups and cell "
    "selection still nulls it (measured: a leak truth reads at -31 dB read as -43 dB). Truth mode or an independent "
    "reference is the check.",
    "A stem that holds copies of the source at many of the 32 chance delays raises the chance level and hides part "
    "of a leak (bench: 5 copies 0.5 dB, 7 copies 1.3 dB); the delays are fixed (seeded) so results repeat.",
    "A looped source repeats inside the time-shifted chance reference, so its leak reads low (bench: a -20 dB 808 "
    "leak reads about -24 dB).",
    "A leak pair counts only where the validation table says it tracks truth; that table is synthetic "
    "(tools/qa/stembench/validate_judge.py) until it is rebuilt on MUSDB18-HQ clips.",
    "The reference is the source's mid channel: a source that exists only in its own side channel is not read.",
    "The non-leak findings are the old judge's (mono mid, 22.05 kHz).",
]


def check_full(mix, stems: dict, rate: int = SAMPLE_RATE, words=None, refs: dict | None = None,
               truth: dict | None = None, table: dict | None = None) -> dict:
    """``stems``: drums, vocals, optional bass, and the rest (summed into melody). ``truth``: true stems in the same
    layout (adds ``truth``). ``table``: validation table (default ``stemcheck_validation.json``)."""
    table = load_validation() if table is None else table
    st = _layout(stems)
    layout = "4" if "bass" in st else "3"
    mel_old = st["melody"] + st["bass"] if "bass" in st else st["melody"]
    nums = old.measure(mix, st["drums"], st["vocals"], mel_old, rate, words)
    old_rep = old.report_of(nums)
    lk = leaks(st, rate, refs)
    fd = sorted((f.to_dict() for f in judge_full(nums, lk, layout, table)), key=lambda d: -d["effective_severity"])
    sf = score_of(fd)
    block = any(d["effective_severity"] >= 0.5 for d in fd)
    rep = {"verdict": "pass" if sf >= 8.0 and not block else ("reject" if sf < 4.0 else "revise"),
           "score_full": sf, "score": old_rep["score"], "layout": layout, "findings": fd,
           "leak": old._clean({p: {**v, "validated": validated(table, layout, p)} for p, v in lk.items()}),
           "old": {"verdict": old_rep["verdict"], "leak": old_rep["numbers"]["leak"]},
           "limits": LIMITS}
    if truth is not None:
        tl = _layout(truth)
        rep["truth"] = old._clean(truth_scores(st, tl, rate))
    return rep


def check_windows(mix, stems: dict, rate: int = SAMPLE_RATE, words=None, n: int = 3, dur_s: float = 60.0, **kw) -> dict:
    """``n`` evenly spaced windows of ``dur_s`` (overlapping when the song is short), each judged by ``check_full``.
    One window per genre mixes up song and genre (songs vary by 2 to 3 dB within a genre); the spread says how much."""
    total = min(len(mix), *(len(v) for v in stems.values()))
    w = min(total, int(dur_s * rate))
    reps = []
    for a in np.linspace(0, total - w, n).astype(int):
        cut = lambda d: None if d is None else {k: np.asarray(v)[a:a + w] for k, v in d.items()}  # noqa: E731
        ws = None if words is None else [{"start": x["start"] - a / rate, "end": x["end"] - a / rate}
                                         for x in words if x["end"] > a / rate and x["start"] < (a + w) / rate]
        reps.append({"start_s": a / rate, **check_full(np.asarray(mix)[a:a + w], cut(stems), rate, ws,
                                                        cut(kw.get("refs")), cut(kw.get("truth")), kw.get("table"))})
    sc = [r["score_full"] for r in reps]
    return {"windows": reps, "score_full_mean": round(float(np.mean(sc)), 2), "score_full_min": min(sc),
            "score_full_spread": round(max(sc) - min(sc), 2), "score_mean": round(float(np.mean([r["score"] for r in reps])), 2)}
