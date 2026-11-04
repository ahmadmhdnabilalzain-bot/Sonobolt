"""Producer checks against a reference profile (DJAI-116, batch 1).

Numbers only: ``reference_profile.json`` holds aggregate percentiles over mastered
commercial songs (no titles, lyrics, audio or per-song rows). The sample is one
person's playlist, so a finding says "outside this playlist's usual range", not
"wrong": it is a percentile-band comparison, not a probability and not a taste
judgement. The bands are per region: ``overall`` (one value per song), ``verse``
and ``chorus`` (one value per section instance, pooled over the songs).

``measure`` is the one measurement, used for the profile and for the mix:

* tonal balance: mean power in 1/3-octave bands and seven areas, dB re the region's
  K-weighted energy, so level and limiter gain do not move it;
* loudness: short-term LUFS (3 s), median and p95;
* crest: median over 1 s windows of sample peak minus RMS;
* width: side / (mid + side) power per band. ``corr`` = (M - S) / (M + S) (the L/R
  correlation for balanced channels; 1 - 2 x side ratio over the region); ``corr_floor``
  is its lowest value held for 4 s. A mono sum loses 10 log10(M / (M + S)) dB of a band;
* low end: 20-120 Hz power re the 120 Hz-16 kHz power;
* harshness: 2-6 kHz area, and p95 over loud frames of 2-6 kHz re 200 Hz-2 kHz;
* resonance: the largest narrow peak at 2-6 kHz (1/12-octave average re 1-octave);
* sibilance: on the vocal stem, p97 over active frames of 5-10 kHz re the vocal's
  200 Hz-4 kHz mean. Stems are separated, so bleed can move it.

A finding needs a value past the p5/p95 edge by a per-check line (``MIN_Z``). The edge alone
flags nearly every real song, since each song has dozens of chances to land in a 10 % tail;
the control on the mastered songs set each line. Everything past the edge is still listed in
``measures.reference``. Confidence is measurement reliability against this band; severity x
confidence is not a probability.

Limits: section labels come from ``structure.json`` (lyrics + phrase lattice) and can
be wrong; the sample is 30 songs from one listener, so p5/p95 sit near the sample's
extremes and no genre or tempo split is possible; a song's own character can sit
outside the band with nothing wrong. DJ-edit joins inside a song are covered by the
sections either side; only the seam overlaps are measured as joins.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from .common import Finding, db, k_filters, k_weight, ramp

PROFILE_PATH = Path(__file__).with_name("reference_profile.json")
PERCENTILES = (5, 10, 25, 50, 75, 90, 95)
SECTION_LABELS = ("verse", "chorus")
MIN_REGION_S = 8.0
# Reporting line per code, in units of (p95 - p50) past the band edge: the lowest line at which
# at most about 10 % of the 40 control songs are flagged (leave-one-out on 1-30, held out 31-40).
# 0 = the p5/p95 edge itself. The edge everywhere would flag 37 of the 40.
MIN_Z = {"thin_low_end": 0.0, "wide_low_end": 0.0, "no_chorus_lift": 0.0, "boomy_low_end": 0.25, "resonance_peak": 0.25,
         "sibilance": 0.25, "harshness": 0.5, "over_compressed": 0.5, "stereo_width": 1.0, "tonal_balance": 1.0}
BLOCKING_CODES: frozenset[str] = frozenset({"mono_collapse"})   # physics, not taste; the rest stays advisory
CORR_WINDOW_S = 4.0            # mastered songs hold anti-phase moments up to about 2 s (control run)
COLLAPSE_CORR = -0.7           # a mono sum loses 8 dB; the worst of the 40 mastered songs held -0.50
COLLAPSE_BANDS = ("low", "low_mid", "mid")
NFFT, HOP = 8192, 4096
THIRD_OCTAVES = [round(1000.0 * 2 ** (k / 3), 1) for k in range(-16, 13)]      # 25 Hz .. 16 kHz
AREAS = {"sub": (20, 50), "bass": (50, 120), "low_mid": (120, 500), "mid": (500, 2000),
         "presence": (2000, 6000), "brilliance": (6000, 12000), "air": (12000, 16000)}
WIDTH_BANDS = {"low": (20, 120), "low_mid": (120, 500), "mid": (500, 2000),
               "high_mid": (2000, 6000), "high": (6000, 16000)}


def _bin_mask(freqs: np.ndarray, lo: float, hi: float) -> np.ndarray:
    return (freqs >= lo) & (freqs < hi)


def _frames(x: np.ndarray, rate: int):
    """Mean mid and side power spectra, plus per-frame power per named band."""
    freqs = np.fft.rfftfreq(NFFT, 1.0 / rate)
    win = np.hanning(NFFT).astype(np.float32)
    norm = float((win ** 2).sum())
    root_half = np.float32(np.sqrt(0.5))
    masks = {**{f"w_{k}": _bin_mask(freqs, *v) for k, v in WIDTH_BANDS.items()},
             "presence": _bin_mask(freqs, 2000, 6000), "body": _bin_mask(freqs, 200, 2000)}
    starts = np.arange(0, max(1, len(x) - NFFT + 1), HOP)
    sum_m, sum_s = np.zeros(len(freqs)), np.zeros(len(freqs))
    fm = {k: np.zeros(len(starts)) for k in masks}
    fs = {k: np.zeros(len(starts)) for k in masks}
    for i in range(0, len(starts), 256):          # batches: a long song stays small in memory
        idx = starts[i:i + 256][:, None] + np.arange(NFFT)
        idx = np.minimum(idx, len(x) - 1)
        pm = np.abs(np.fft.rfft((x[idx, 0] + x[idx, 1]) * root_half * win, axis=1)) ** 2 / norm
        ps = np.abs(np.fft.rfft((x[idx, 0] - x[idx, 1]) * root_half * win, axis=1)) ** 2 / norm
        sum_m += pm.sum(axis=0)
        sum_s += ps.sum(axis=0)
        for k, msk in masks.items():
            fm[k][i:i + 256] = pm[:, msk].sum(axis=1)
            fs[k][i:i + 256] = ps[:, msk].sum(axis=1)
    return freqs, sum_m / len(starts), sum_s / len(starts), fm, fs


def short_term(x: np.ndarray, rate: int, win_s: float = 3.0, hop_s: float = 0.25) -> np.ndarray:
    """``common.short_term_lufs`` of (frames, 2) audio chunk by chunk: the critics stream
    (DJAI-064), and that one holds several float64 copies of the whole region."""
    h, w = int(hop_s * rate), int(win_s * rate)
    zi: list = [None] * len(k_filters(rate))
    blocks = []
    for i in range(0, len(x), h):
        y = k_weight(x[i:i + h], rate, zi)
        blocks.append(float(np.sum(y * y)))
    k = w // h
    count = max(1, (len(x) - w) // h + 1)
    c = np.concatenate(([0.0], np.cumsum(blocks)))
    return -0.691 + db((c[np.minimum(np.arange(count) + k, len(blocks))] - c[np.arange(count)]) / w)


def _moving(v: np.ndarray, k: int) -> np.ndarray:
    return np.convolve(v, np.ones(k) / k, mode="same") if len(v) >= k else v


def corr_floor(fm: np.ndarray, fs: np.ndarray, rate: int) -> tuple[float, float]:
    """(lowest sustained corr, seconds into the region): (M - S) / (M + S) over 4 s,
    among windows within 10 dB of the band's own p95 (the band must really be playing)."""
    k = max(1, int(round(CORR_WINDOW_S * rate / HOP)))
    m, s = _moving(fm, k), _moving(fs, k)
    tot = m + s
    active = tot > max(np.percentile(tot, 95) * 0.1, 1e-9)
    if not active.any():
        return 1.0, 0.0
    c = np.where(active, (m - s) / np.maximum(tot, 1e-12), 1.0)
    i = int(np.argmin(c))
    return float(c[i]), float(i * HOP / rate)


def _resonance(freqs: np.ndarray, power: np.ndarray) -> tuple[float, float]:
    """(dB, Hz) of the largest narrow peak at 2-6 kHz: 1/12-octave vs 1-octave average."""
    grid = 1000.0 * 2 ** (np.arange(0, 3.5, 1 / 48))
    c = np.concatenate(([0.0], np.cumsum(power)))

    def avg(width_oct: float) -> np.ndarray:
        a = np.searchsorted(freqs, grid * 2 ** (-width_oct / 2))
        b = np.maximum(a + 1, np.searchsorted(freqs, grid * 2 ** (width_oct / 2)))
        return (c[np.minimum(b, len(power))] - c[a]) / (b - a)

    prom = db(avg(1 / 12)) - db(avg(1.0))
    m = (grid >= 2000) & (grid <= 6000)
    i = int(np.argmax(prom[m]))
    return float(prom[m][i]), float(grid[m][i])


def _sibilance(vocal: np.ndarray, rate: int) -> tuple[float | None, float | None]:
    """(dB, seconds into the region of the worst frame) on a mono vocal stem; None when
    there is too little singing."""
    n, hop = 1024, 512
    v = np.asarray(vocal, np.float32)
    if len(v) < n * 8:
        return None, None
    starts = np.arange(0, len(v) - n, hop)
    win = np.hanning(n).astype(np.float32)
    freqs = np.fft.rfftfreq(n, 1.0 / rate)
    hi, body = _bin_mask(freqs, 5000, 10000), _bin_mask(freqs, 200, 4000)
    p_hi, p_body = np.zeros(len(starts)), np.zeros(len(starts))
    for i in range(0, len(starts), 4096):
        idx = starts[i:i + 4096][:, None] + np.arange(n)
        p = np.abs(np.fft.rfft(v[idx] * win, axis=1)) ** 2
        p_hi[i:i + 4096], p_body[i:i + 4096] = p[:, hi].sum(axis=1), p[:, body].sum(axis=1)
    tot = p_hi + p_body
    active = tot > max(np.percentile(tot, 95) * 1e-3, 1e-7)
    if active.sum() < 40:                         # about half a second of singing
        return None, None
    ref = float(np.mean(p_body[active]))
    val = db(p_hi[active] / max(ref, 1e-12))
    worst = np.nonzero(active)[0][int(np.argmax(val))]
    return float(np.percentile(val, 97)), float(starts[worst] / rate)


def measure(x: np.ndarray, rate: int, vocal: np.ndarray | None = None) -> dict:
    """All numbers of one region. Keys starting with ``_`` are diagnostics for findings
    (times, frequencies) and never enter the profile."""
    x = np.asarray(x, np.float32)
    if x.ndim == 1:
        x = np.stack((x, x), axis=1)
    freqs, m, s, fm, fs = _frames(x, rate)
    power = m + s
    st = short_term(x, rate)
    st = st[st > -70.0] if (st > -70.0).any() else st
    energy = float(db(np.mean(10 ** (st / 10))))

    def rel(lo, hi):
        return float(db(power[_bin_mask(freqs, lo, hi)].sum())) - energy

    tonal = [rel(f * 2 ** (-1 / 6), f * 2 ** (1 / 6)) for f in THIRD_OCTAVES]
    w = int(rate)
    crests = []
    for i in range(0, max(1, len(x) - w + 1), w):
        c = x[i:i + w]
        rms = float(np.mean(np.square(c, dtype=np.float64)))
        if rms > 1e-5:                            # above -50 dBFS
            crests.append(float(db(float(np.max(np.abs(c))) ** 2)) - float(db(rms)))
    side_ratio, floor, floor_at = {}, {}, {}
    for k, (lo, hi) in WIDTH_BANDS.items():
        msk = _bin_mask(freqs, lo, hi)
        side_ratio[k] = float(s[msk].sum() / max(power[msk].sum(), 1e-12))
        floor[k], floor_at[k] = corr_floor(fm[f"w_{k}"], fs[f"w_{k}"], rate)
    tot_p, tot_b = fm["presence"] + fs["presence"], fm["body"] + fs["body"]
    act = (tot_p + tot_b) > max(np.percentile(tot_p + tot_b, 95) * 0.1, 1e-9)    # loud frames: a hat alone is not harsh
    harsh = db(tot_p[act] / np.maximum(tot_b[act], 1e-12)) if act.any() else np.zeros(1)
    res_db, res_hz = _resonance(freqs, power)
    sib, sib_at = _sibilance(vocal, rate) if vocal is not None else (None, None)
    low = power[_bin_mask(freqs, 20, 120)].sum() / max(power[_bin_mask(freqs, 120, 16000)].sum(), 1e-12)
    return {"tonal_db": tonal, "areas_db": {k: rel(*v) for k, v in AREAS.items()},
            "lufs_median": float(np.median(st)), "lufs_p95": float(np.percentile(st, 95)),
            "crest_db": float(np.median(crests)) if crests else 0.0,
            "side_ratio": side_ratio, "corr_floor": floor, "low_ratio_db": float(db(low)),
            "harsh_p95_db": float(np.percentile(harsh, 95)), "resonance_db": res_db,
            "sibilance_db": sib, "_resonance_hz": res_hz, "_sibilance_at_s": sib_at, "_corr_floor_at_s": floor_at}


# --------------------------------------------------------------------------- song structure
def load_sections(track_dir: str | Path) -> list[dict]:
    """Verse and chorus instances (seconds, bars) of a song, from structure + grid."""
    q = Path(track_dir)
    try:
        st = json.loads((q / "structure.json").read_text(encoding="utf-8"))
        grid = json.loads((q / "analysis.json").read_text(encoding="utf-8"))["grid"]
    except (OSError, KeyError, ValueError):
        return []
    bars = np.asarray(grid.get("bars") or [], float)
    out = []
    for s in st.get("sections") or []:
        a, b = int(s["start_bar"]), int(s["end_bar"])
        if s.get("label") not in SECTION_LABELS or len(bars) == 0 or a >= len(bars):
            continue
        t1 = float(bars[b]) if b < len(bars) else float(grid.get("duration") or bars[-1])
        out.append({"label": s["label"], "index": s.get("index", 0), "start_bar": a, "end_bar": b,
                    "t0": float(bars[a]), "t1": t1})
    return out


def _vocal_stem(track_dir: Path, rate: int) -> np.ndarray | None:
    from ..audio_io import load
    q = Path(track_dir) / "stems"
    for p in (q / "mvsep" / "vocals.wav", q / "aligned" / "vocals.wav",
              q / "htdemucs" / Path(track_dir).name / "vocals.wav"):
        if p.exists():
            return load(p, rate).mean(axis=1)
    return None


def measure_song(audio_path: str | Path, track_dir: str | Path, rate: int = 44100) -> dict:
    """``{"overall": measures, "sections": [{label, t0, t1, measures}], "chorus_lift_lu": x}``."""
    from ..audio_io import load
    x = load(audio_path, rate)
    v = _vocal_stem(Path(track_dir), rate)
    out = {"overall": measure(x, rate, v), "sections": [], "chorus_lift_lu": None}
    by = {k: [] for k in SECTION_LABELS}
    for s in load_sections(track_dir):
        a, b = int(s["t0"] * rate), int(min(s["t1"], len(x) / rate) * rate)
        if (b - a) / rate < MIN_REGION_S:
            continue
        m = measure(x[a:b], rate, v[a:b] if v is not None else None)
        out["sections"].append({**s, "measures": m})
        by[s["label"]].append(m["lufs_median"])
    if by["verse"] and by["chorus"]:
        out["chorus_lift_lu"] = float(np.median(by["chorus"]) - np.median(by["verse"]))
    return out


# --------------------------------------------------------------------------- profile
def _public(m: dict) -> dict:
    return {k: v for k, v in m.items() if not k.startswith("_")}


def _pct(values: list) -> list:
    return [round(float(p), 2) for p in np.percentile(np.asarray(values, float), PERCENTILES, axis=0)]


def _agg(ms: list[dict]) -> dict:
    """Percentiles of each metric over the given measures (no per-song row survives)."""
    out: dict = {"n": len(ms)}
    for k, v in _public(ms[0]).items():
        if isinstance(v, dict):
            out[k] = {b: _pct([m[k][b] for m in ms]) for b in v}
        elif isinstance(v, list):
            out[k] = [_pct([m[k][i] for m in ms]) for i in range(len(v))]
        else:
            vals = [m[k] for m in ms if m.get(k) is not None]
            out[k] = _pct(vals) if vals else None
    return out


def build_profile(songs: list[dict]) -> dict:
    """Aggregate ``measure_song`` results into the stored, numbers-only profile."""
    regions = {"overall": _agg([s["overall"] for s in songs])}
    for label in SECTION_LABELS:
        ms = [x["measures"] for s in songs for x in s["sections"] if x["label"] == label]
        if ms:
            regions[label] = _agg(ms)
    lifts = [s["chorus_lift_lu"] for s in songs if s.get("chorus_lift_lu") is not None]
    return {"version": 1,
            "about": "Aggregate percentiles only: no audio, titles, lyrics or per-song values. "
                     "Sample: one person's playlist of mastered commercial songs, so 'outside the band' "
                     "means unusual for this playlist, not wrong. No genre or tempo split.",
            "sample": {"n_songs": len(songs), "source": "one person's playlist", "sections_pooled": True},
            "percentiles": list(PERCENTILES), "third_octaves_hz": THIRD_OCTAVES,
            "areas_hz": AREAS, "width_bands_hz": WIDTH_BANDS, "regions": regions,
            "song": {"chorus_lift_lu": _pct(lifts) if lifts else None, "chorus_lift_n": len(lifts)}}


def load_profile(path: str | Path | None = None) -> dict:
    return json.loads(Path(path or PROFILE_PATH).read_text(encoding="utf-8"))


# --------------------------------------------------------------------------- checks
# metric path, side ("hi"/"lo"), finding code, critic, confidence, short description.
# Confidence is measurement reliability against a one-playlist band, not a probability:
# 0.6 for whole-spectrum measures, 0.5 where a song's arrangement moves the number
# (resonance, section contrast), 0.4 for the separated-stem sibilance estimate.
CHECKS = (
    (("areas_db", "low_mid"), "hi", "tonal_balance", "reference", 0.6, "low-mids (120-500 Hz) heavy"),
    (("areas_db", "low_mid"), "lo", "tonal_balance", "reference", 0.6, "low-mids (120-500 Hz) thin"),
    (("areas_db", "mid"), "hi", "tonal_balance", "reference", 0.6, "mids (500 Hz-2 kHz) forward"),
    (("areas_db", "mid"), "lo", "tonal_balance", "reference", 0.6, "mids (500 Hz-2 kHz) scooped"),
    (("areas_db", "presence"), "lo", "tonal_balance", "reference", 0.6, "presence (2-6 kHz) dull"),
    (("areas_db", "brilliance"), "hi", "tonal_balance", "reference", 0.6, "highs (6-12 kHz) bright"),
    (("areas_db", "brilliance"), "lo", "tonal_balance", "reference", 0.6, "highs (6-12 kHz) dark"),
    (("areas_db", "presence"), "hi", "harshness", "tone", 0.6, "2-6 kHz area high"),
    (("harsh_p95_db",), "hi", "harshness", "tone", 0.6, "2-6 kHz peaks over the body"),
    (("resonance_db",), "hi", "resonance_peak", "tone", 0.5, "narrow peak at 2-6 kHz"),
    (("sibilance_db",), "hi", "sibilance", "tone", 0.4, "vocal esses (5-10 kHz)"),
    (("low_ratio_db",), "lo", "thin_low_end", "tone", 0.6, "little under 120 Hz"),
    (("low_ratio_db",), "hi", "boomy_low_end", "tone", 0.6, "too much under 120 Hz"),
    (("side_ratio", "low"), "hi", "wide_low_end", "stereo", 0.7, "bass (under 120 Hz) not mono"),
    (("side_ratio", "low_mid"), "hi", "stereo_width", "stereo", 0.6, "120-500 Hz wide"),
    (("side_ratio", "mid"), "hi", "stereo_width", "stereo", 0.6, "500 Hz-2 kHz wide"),
    (("side_ratio", "high_mid"), "hi", "stereo_width", "stereo", 0.6, "2-6 kHz wide"),
    (("crest_db",), "lo", "over_compressed", "dynamics", 0.6, "crest low"),
)


def _value(d: dict | None, path: tuple):
    for k in path:
        d = None if d is None else d.get(k)
    return d


def exceedances(m: dict, ref_region: dict) -> list[dict]:
    """Every metric of ``m`` outside its p5..p95 band: ``z`` is how far outside, in units
    of the distance from p50 to that band edge (0 = on the edge, 1 = twice as far from p50)."""
    out = []
    for path, side, code, critic, conf, what in CHECKS:
        v, band = _value(m, path), _value(ref_region, path)
        if v is None or band is None:
            continue
        lo, mid, hi = band[0], band[3], band[6]
        edge, past = (hi, v - hi) if side == "hi" else (lo, lo - v)
        if past > 0:
            out.append({"code": code, "critic": critic, "confidence": conf, "what": what,
                        "metric": ".".join(path), "side": side, "value": round(float(v), 3),
                        "band_p5": lo, "band_p50": mid, "band_p95": hi,
                        "z": round(float(past / max(abs(edge - mid), 0.1)), 3)})
    return out


def _fix(code: str, e: dict, m: dict, deck: str | None) -> dict:
    """Revise hint where the remedy is obvious. The engine has no per-deck EQ yet, so these
    name the wanted change; ``revise_loop`` reports them as having no engine parameter."""
    past = abs(e["value"] - (e["band_p95"] if e["side"] == "hi" else e["band_p5"]))
    base = {"deck": deck} if deck else {}
    if code == "harshness":
        return {"action": "eq_cut", "param": "deck EQ (not built)", "hz": 3500.0, "value_db": -round(past, 1), **base}
    if code == "resonance_peak":
        return {"action": "eq_notch", "param": "deck EQ (not built)", "hz": round(m["_resonance_hz"]),
                "value_db": -round(past, 1), **base}
    if code == "boomy_low_end":
        return {"action": "eq_cut", "param": "deck EQ (not built)", "hz": 80.0, "value_db": -round(past, 1), **base}
    if code == "wide_low_end":
        return {"action": "mono_below", "param": "deck bass mono (not built)", "hz": 120.0, **base}
    if code == "sibilance":
        return {"action": "deess", "param": "vocal de-esser (not built)", "hz": 7000.0, "value_db": -round(past, 1), **base}
    return {}


NOTES = {
    "tonal_balance": "The tonal balance sits outside what this playlist usually does: {what}. Worth an EQ look "
                     "if it is not the song's own character.",
    "harshness": "The 2-6 kHz range is hotter than this playlist usually is ({what}): on a phone or in a club this "
                 "reads as harsh. A gentle cut around 3.5 kHz would calm it.",
    "resonance_peak": "A narrow peak stands out near {hz:.0f} Hz, more than this playlist usually has: it can ring. "
                      "A narrow cut there would fix it.",
    "sibilance": "The vocal's esses are stronger than this playlist usually has (measured on the separated "
                 "vocal, so bleed can move it). A de-esser around 7 kHz would soften them.",
    "thin_low_end": "There is less under 120 Hz than this playlist usually has: it may sound thin next to other songs.",
    "boomy_low_end": "There is more under 120 Hz than this playlist usually has: it may sound boomy and mask the kick.",
    "wide_low_end": "The bass has more side signal than this playlist usually has; club systems and phones sum the "
                    "low end to mono, so some of it can vanish. Keep it mono under 120 Hz.",
    "stereo_width": "The stereo image is unusual for this playlist: {what}.",
    "over_compressed": "The crest factor is lower than this playlist usually has: transients are flattened and the "
                       "passage has little punch.",
}
TITLES = {"tonal_balance": "Tonal balance off", "harshness": "Harsh upper mids", "resonance_peak": "Resonance peak",
          "sibilance": "Strong sibilance", "thin_low_end": "Thin low end", "boomy_low_end": "Boomy low end",
          "wide_low_end": "Low end not mono", "stereo_width": "Unusual stereo width",
          "over_compressed": "Over-compressed"}


def severity_of(z: float, code: str) -> float:
    """0.25 at the code's reporting line (``MIN_Z``), 0.6 once 1.5 x (p50 to edge) further out."""
    return ramp(z, MIN_Z[code], MIN_Z[code] + 1.5, 0.25, 0.6)


def findings_for(regions: list[dict], profile: dict) -> tuple[list[Finding], list[dict]]:
    """One finding per (item, code), the worst region's, with the others in its evidence.
    A region: ``{item, where, name, label, t0, deck, measures}``. Returns (findings,
    per-region distances), the distance being dB or ratio past the band, signed, per area."""
    worst: dict = {}
    rows = []
    for r in regions:
        m, ref = r["measures"], profile["regions"].get(r["label"]) or profile["regions"]["overall"]
        hits = exceedances(m, ref)
        low_there = m["low_ratio_db"] >= (ref.get("low_ratio_db") or [-99.0] * 3)[2]
        rows.append({"name": r["name"], "t0_s": round(r["t0"], 2), "t1_s": round(r["t1"], 2), "label": r["label"],
                     "outside": {e["metric"]: round(e["value"] - (e["band_p95"] if e["side"] == "hi" else e["band_p5"]), 2)
                                 for e in hits}})
        for e in hits:
            stripped = (e["code"] == "thin_low_end" and r["label"] != "overall") or (e["code"] == "wide_low_end" and not low_there)
            if e["z"] < MIN_Z[e["code"]] or stripped:
                continue         # a section that drops its bass on purpose is arrangement, not a thin mix
            k = (r["item"], e["code"])
            worst.setdefault(k, []).append((e, r))
    out = []
    for (item, code), hits in worst.items():
        hits.sort(key=lambda h: -h[0]["z"])
        e, r = hits[0]
        m = r["measures"]
        at = {"sibilance": m.get("_sibilance_at_s")}.get(code)
        ev = {k: e[k] for k in ("metric", "value", "band_p5", "band_p50", "band_p95", "z")}
        ev.update(region=r["name"], also=[f"{h[1]['name']}: {h[0]['metric']} {h[0]['value']}" for h in hits[1:6]],
                  regions_outside=len({h[1]["name"] for h in hits}),
                  reference="aggregate percentiles of one person's playlist")
        if code == "resonance_peak":
            ev["hz"] = round(m["_resonance_hz"])
        note = NOTES[code].format(what=e["what"], hz=m.get("_resonance_hz") or 0.0)
        out.append(Finding(e["critic"], code, r["t0"] + (at or 0.0), severity_of(e["z"], code),
                           f"{TITLES[code]}: {r['name']}", note, ev, _fix(code, e, m, r.get("deck")),
                           r["where"], confidence=e["confidence"]))
    return out, rows


def mono_collapse(regions: list[dict], profile: dict) -> list[Finding]:
    """Sustained cancellation when summed to mono: corr held for 4 s below both the
    reference band's p5 and ``COLLAPSE_CORR``. Physics rather than taste, so it does not
    need a song to be typical; one finding per (item, band)."""
    worst: dict = {}
    for r in regions:
        floor, at = r["measures"]["corr_floor"], r["measures"]["_corr_floor_at_s"]
        ref = (profile["regions"].get(r["label"]) or profile["regions"]["overall"])["corr_floor"]
        for b in COLLAPSE_BANDS:
            c, limit = floor[b], min(COLLAPSE_CORR, ref[b][0])
            if c < limit and ((r["item"], b) not in worst or c < worst[(r["item"], b)][0]):
                worst[(r["item"], b)] = (c, limit, ref[b][0], at[b], r)
    out = []
    for (_, b), (c, limit, p5, t, r) in worst.items():
        loss = float(db((1 + c) / 2))
        lo, hi = WIDTH_BANDS[b]
        out.append(Finding(
            "stereo", "mono_collapse", r["t0"] + t, ramp(-loss, -float(db((1 + limit) / 2)), 12.0, 0.4, 1.0),
            f"Collapses in mono: {r['name']}",
            f"Around here {lo}-{hi} Hz is out of phase between left and right: summed to mono (phone, club) "
            f"that band loses about {-loss:.0f} dB for at least {CORR_WINDOW_S} s. Check for a flipped or "
            "delayed channel on what plays here.",
            {"band_hz": [lo, hi], "corr_held": round(c, 3), "mono_loss_db": round(loss, 1), "limit": round(limit, 3),
             "reference_floor_p5": p5, "region": r["name"]},
            {"action": "fix_phase", "param": "deck / FX stereo processing", "time_s": r["t0"] + t,
             **({"deck": r["deck"]} if r.get("deck") else {})},
            r["where"], confidence=0.9))
    return out


def chorus_lift(name: str, where: dict, t: float, verses: list[float], choruses: list[float],
                profile: dict) -> list[Finding]:
    """Median short-term loudness of the choruses minus the verses against the reference's
    p5. Loudness only: a chorus can also lift by width or density, so it stays a hint."""
    band = (profile.get("song") or {}).get("chorus_lift_lu")
    if not band or not verses or not choruses:
        return []
    lift = float(np.median(choruses) - np.median(verses))
    z = (band[0] - lift) / max(band[3] - band[0], 0.1)
    if lift >= band[0] or z < MIN_Z["no_chorus_lift"]:
        return []
    return [Finding("dynamics", "no_chorus_lift", t, severity_of(z, "no_chorus_lift"), f"Chorus does not lift: {name}",
                    f"The chorus is {lift:+.1f} LU against the verse here; this playlist's songs usually go "
                    f"{band[3]:+.1f} LU (5th percentile {band[0]:+.1f}). Loudness only: width or density may still lift it.",
                    {"lift_lu": round(lift, 2), "band_p5": band[0], "band_p50": band[3], "band_p95": band[6],
                     "reference": "aggregate percentiles of one person's playlist"},
                    {}, where, confidence=0.5)]


# --------------------------------------------------------------------------- regions
def _deck_regions(ctx, i: int) -> list[dict]:
    """Solo parts of deck ``i``: the whole song, then its verses and choruses."""
    tl = ctx.timeline
    d = tl.decks[i]
    name = d["name"]
    a, b = d["solo_s"]
    if d["first_prepared_bar"] < 8:              # the generated 8-bar intro is not the song
        a = max(a, tl.prepared_bar_time(i, 8))
    base = {"item": f"deck:{name}", "where": {"deck": name}, "deck": name, "deck_index": i}
    out = [{**base, "label": "overall", "name": f"song {name}", "t0": a, "t1": b}] if b - a >= MIN_REGION_S else []
    segs = ((d["track"].get("djedit") or {}).get("plan") or {}).get("segments") or []
    secs = next((s for s in (load_sections(q) for q in ctx.track_dirs(name)) if s), [])
    for seg in segs:
        sa, sb = seg.get("src_start_bar"), seg.get("src_end_bar")
        if sa is None or sb is None:
            continue
        for s in secs:
            x, y = max(sa, s["start_bar"]), min(sb, s["end_bar"])
            if y <= x:
                continue
            t0 = max(a, tl.prepared_bar_time(i, seg["out_start_bar"] + x - sa))
            t1 = min(b, tl.prepared_bar_time(i, seg["out_start_bar"] + y - sa))
            if t1 - t0 >= MIN_REGION_S:
                out.append({**base, "label": s["label"], "name": f"{name} {s['label']} {s['index'] + 1}",
                            "t0": t0, "t1": t1})
    return out


def critique(ctx, profile: dict | None = None) -> list[Finding]:
    """Producer checks on a rendered mix: song sections and seams against the profile."""
    try:
        profile = profile or load_profile()
    except OSError:
        ctx.notes.append("producer checks: no reference_profile.json, not run")
        return []
    tl = ctx.timeline
    regions = [r for i in range(len(tl.decks)) for r in _deck_regions(ctx, i)]
    for s in tl.seams:
        if s["handover_s"] - s["overlap_start_s"] >= MIN_REGION_S:
            kind = "bridge" if s.get("bridge_bars") else "transition"
            regions.append({"item": f"seam:{s['index']}", "label": "overall", "t0": s["overlap_start_s"],
                            "t1": s["handover_s"], "name": f"{kind} {s['index'] + 1} ({s['out']} -> {s['in']})",
                            "where": {"seam": s["index"], "out": s["out"], "in": s["in"]}})
    for r in regions:
        a, b = int(r["t0"] * ctx.rate), int(r["t1"] * ctx.rate)
        v = ctx.deck_signal(r["deck_index"], r["t0"], r["t1"], kind="vocal") if "deck_index" in r else None
        r["measures"] = measure(np.asarray(ctx.audio[a:b], np.float32), ctx.rate, v)
    out, rows = findings_for(regions, profile)
    out += mono_collapse(regions, profile)
    for d in tl.decks:
        mine = [r for r in regions if r.get("deck") == d["name"]]
        v = [r["measures"]["lufs_median"] for r in mine if r["label"] == "verse"]
        c = [r["measures"]["lufs_median"] for r in mine if r["label"] == "chorus"]
        t = next((r["t0"] for r in mine if r["label"] == "chorus"), d["enter_s"])
        lift = chorus_lift(f"song {d['name']}", {"deck": d["name"]}, t, v, c, profile)
        ride = next((x for x in ctx.report.get("seam_ride") or [] if x.get("to") == d["name"] and x.get("applied")), None)
        for f in lift:          # the level match at the seam holds a song down for its first bars
            if ride and ride.get("gain_db", 0.0) < 0:
                f.evidence["seam_ride_db"] = ride["gain_db"]
                f.note += (f" The seam's level match holds this song {-ride['gain_db']:.1f} dB down for its first "
                           f"{ride.get('back_at_bar_after_handover')} bars after the handover, over this chorus.")
                f.fix = {"action": "shorten_seam_ride", "param": "mix seam ride hold bars", "deck": d["name"]}
        out += lift
    songs = [r["measures"]["lufs_median"] for r in regions if "deck" in r and r["label"] == "overall"]
    ref = profile["regions"]["overall"]["lufs_median"]
    if songs and float(np.median(songs)) < ref[0]:
        med = float(np.median(songs))
        out.append(Finding("reference", "below_reference_loudness", None, 0.3, "Mix quieter than the reference",
                           f"The songs play at a median {med:.1f} LUFS short-term; this playlist's songs run "
                           f"{ref[0]:.1f} to {ref[6]:.1f}. Part of this is the set's fixed peak target, so it is one "
                           "note for the mix, not one per section.",
                           {"median_st_lufs": round(med, 2), "band_p5": ref[0], "band_p95": ref[6]},
                           {"action": "raise_pre_limiter_gain", "param": "deck.trim_db (all) / levels.SONG_PEAK_DBTP"},
                           confidence=0.9))
    ctx.reference_rows = rows
    return out


def findings_of_song(song: dict, profile: dict) -> list[Finding]:
    """Song-level checks from ``measure_song`` numbers (times are the song's seconds)."""
    regions = [{"item": "song", "where": {}, "label": "overall", "name": "whole song", "t0": 0.0, "t1": 0.0,
                "measures": song["overall"]}]
    for s in song["sections"]:
        regions.append({"item": "song", "where": {}, "label": s["label"], "name": f"{s['label']} {s['index'] + 1}",
                        "t0": s["t0"], "t1": s["t1"], "measures": s["measures"]})
    out, _ = findings_for(regions, profile)
    out += mono_collapse(regions, profile)
    v = [s["measures"]["lufs_median"] for s in song["sections"] if s["label"] == "verse"]
    c = [s["measures"]["lufs_median"] for s in song["sections"] if s["label"] == "chorus"]
    t = next((s["t0"] for s in song["sections"] if s["label"] == "chorus"), 0.0)
    return out + chorus_lift("this song", {}, t, v, c, profile)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m djai.lean.ears.reference")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="measure mastered songs and write the aggregate profile")
    b.add_argument("--work", required=True, help="dir holding inputs/NN.mp3 and tracks/NN/")
    b.add_argument("--first", type=int, default=1)
    b.add_argument("--last", type=int, default=30)
    b.add_argument("--out", default=str(PROFILE_PATH))
    s = sub.add_parser("song", help="song-level checks on one mastered file (the control)")
    s.add_argument("audio")
    s.add_argument("track_dir")
    a = ap.parse_args(argv)
    if a.cmd == "build":
        w = Path(a.work)
        songs = [measure_song(w / "inputs" / f"{n:02d}.mp3", w / "tracks" / f"{n:02d}")
                 for n in range(a.first, a.last + 1)]
        Path(a.out).write_text(json.dumps(build_profile(songs), indent=1) + "\n", encoding="utf-8")
        return 0
    for f in findings_of_song(measure_song(a.audio, a.track_dir), load_profile()):
        d = f.to_dict()
        print(f"{d.get('timestamp', '-'):>8} sev {d['severity']:.2f} conf {d['confidence']:.2f} {d['code']:<18} {d['title']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
