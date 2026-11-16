"""The analyser (the owner's "FabFilter-style" view, DJAI-295): per-band energy over 20 Hz-20 kHz in short windows, its
band-group lanes, loudness (EBU R128 short-term 3 s and momentary 400 ms), and three rules that say where a transition
goes empty.

* ``analyse``: 1/3-octave band levels (31 bands, 20 Hz-20 kHz) in 200 ms windows every 100 ms, smoothed over 3 windows;
  the 10-band (octave) summary; six band groups (sub 20-60, bass 60-250, low-mid 250-500, mid 500-2k, presence 2-6k,
  air 6-20k); short-term and momentary loudness (pyloudnorm's K-weighting, ungated over each window).
* ``rules``: SP1 spectral continuity (no band group more than ``SP1_DB`` under its level in the ``REF_S`` before the
  transition for longer than ``SP1_S``, except planned moves), SP2 occupancy (the share of bands within ``OCC_DB`` of the
  loudest band never under ``SP2_SHARE`` of its value before the transition, for ``SP1_S`` or longer), SP3 loudness
  continuity (short-term within ``SP3_S_LU`` of the level before; momentary never more than ``SP3_M_LU`` under it for
  longer than ``SP3_M_S``). Where a song still plays its own bars (``song``, ``song_spans``: A from the take-over to its
  last bar), its own moves are its own: each reference there is the lower of the level before and the unedited song's
  level at that moment. A failing rule names the empty band groups / bands and the time span, so a fill (a scratch in
  the presence band, a vocal in the mids, a riser in the air) can target them.
* ``plot``: a PNG like an analyser: spectrogram, the six group lanes, short-term and momentary loudness.

Calibrated (``spectrum_calibration.json``, ``tools/qa/spectrum_calibrate.py``): ``SP2_SHARE`` and ``SP3_M_S`` from
windows of the owner's 30 playlist songs (each song carrying on after its own 8 s: a genuinely full mix must pass) and
the v1 bridges the owner heard as a hole (must fail). ``SP1_DB``/``SP1_S`` and ``SP3``'s 1 and 3 LU are DJAI-295's
numbers. A measurement, not an ear: the rules say a band is empty, not that a fill would sound right. Shared: the bridge
judge uses it; any transition judge can.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfilt

SR = 44100
WIN_S, HOP_S = 0.2, 0.1
CENTRES = 1000.0 * 2.0 ** (np.arange(-17, 14) / 3.0)          # 19.7 Hz .. 16 kHz: 31 third-octave bands
OCTAVES = 1000.0 * 2.0 ** np.arange(-5, 5)                     # 31.25 Hz .. 16 kHz: the 10-band summary
GROUPS = {"sub": (20.0, 60.0), "bass": (60.0, 250.0), "low-mid": (250.0, 500.0), "mid": (500.0, 2000.0),
          "presence": (2000.0, 6000.0), "air": (6000.0, 20000.0)}
REF_S = 8.0          # the reference: the 8 s before the transition
SP1_DB, SP1_S = 6.0, 1.0
SP1_GROUP_DB: dict[str, float] = {}  # per-group lines where the calibration found real songs dip further (the sub)
OCC_DB, SP2_SHARE = 18.0, 0.70      # SP2_SHARE: replaced by the calibrated line when the calibration file is there
SP3_S_LU, SP3_M_LU = 1.0, 3.0
SP3_M_S = 0.0                        # momentary dips under -SP3_M_LU may last this long (calibrated; 0 = none at all)
FLOOR_DB = -100.0
CALIBRATION = Path(__file__).with_name("spectrum_calibration.json")
if CALIBRATION.exists():
    _cal = json.loads(CALIBRATION.read_text())
    SP2_SHARE = float(_cal["sp2"]["line"])
    SP3_M_S = float(_cal["sp3_momentary"]["max_dip_s"])
    SP1_GROUP_DB = {g: float(v) for g, v in _cal.get("sp1", {}).get("line_db", {}).items()}


@dataclass
class Analysis:
    t: np.ndarray                  # window centres (s)
    bands_db: np.ndarray           # (windows, 31) third-octave power, dB
    octaves_db: np.ndarray         # (windows, 10)
    groups_db: dict[str, np.ndarray]
    short_lufs: np.ndarray         # (windows,) 3 s short-term loudness centred on t
    momentary_lufs: np.ndarray     # (windows,) 400 ms momentary loudness centred on t
    occupancy: np.ndarray          # (windows,) share of bands within OCC_DB of the loudest


def _mono(x):
    x = np.asarray(x, np.float64)
    return x.mean(axis=1) if x.ndim == 2 else x


def _db(p):
    return 10 * np.log10(np.maximum(p, 10 ** (FLOOR_DB / 10)))


def _smooth(a: np.ndarray, k: int = 3) -> np.ndarray:
    if len(a) < k:
        return a
    w = np.ones(k) / k
    pad = np.pad(a, [(k // 2, k // 2)] + [(0, 0)] * (a.ndim - 1), mode="edge")
    return np.apply_along_axis(lambda v: np.convolve(v, w, mode="valid"), 0, pad)


def _kweight(x: np.ndarray, sr: int) -> np.ndarray:
    """K-weighting (ITU-R BS.1770: high shelf +4 dB at 1.5 kHz, high-pass 38 Hz), pyloudnorm's two filter stages applied
    along time, channel by channel, as ``pyloudnorm.Meter.integrated_loudness`` does.

    The first version called the stages' ``apply_filter`` on the whole (n, 2) array: ``scipy.signal.lfilter`` filters
    along the LAST axis, so it filtered across the two channels, not over time, and the absolute LUFS came out 3.6 LU
    off pyloudnorm's (-12.9 against -16.5 on v1 pair 2's 8 s before the bridge). ``tests/test_lean_spectrum.py`` pins
    the match."""
    import pyloudnorm
    from scipy.signal import lfilter
    m = pyloudnorm.Meter(sr)
    y = np.asarray(x, np.float64)
    y = y[:, None] if y.ndim == 1 else y
    for f in m._filters.values():
        y = f.passband_gain * lfilter(f.b, f.a, y, axis=0)
    return y


def _loudness_track(x: np.ndarray, sr: int, centres: np.ndarray, length_s: float) -> np.ndarray:
    """Ungated K-weighted loudness (LUFS) of the ``length_s`` window centred on each time: -0.691 + 10 log10(sum of
    channel mean squares), as BS.1770 for one block."""
    y = _kweight(np.stack([x, x], axis=1) if x.ndim == 1 else x, sr)
    p = np.sum(y ** 2, axis=1)
    c = np.concatenate([[0.0], np.cumsum(p)])
    h = int(length_s * sr / 2)
    out = np.empty(len(centres))
    for i, t in enumerate(centres):
        a, b = max(0, int(t * sr) - h), min(len(p), int(t * sr) + h)
        out[i] = -0.691 + 10 * np.log10(max((c[b] - c[a]) / max(b - a, 1), 1e-20)) if b > a else -np.inf
    return out


def analyse(x: np.ndarray, sr: int = SR) -> Analysis:
    """The analyser's numbers for ``x`` (mono or stereo)."""
    m = _mono(x)
    w, hop = int(WIN_S * sr), int(HOP_S * sr)
    k = max(1, 1 + (len(m) - w) // hop)
    t = (np.arange(k) * hop + w / 2) / sr
    bands = np.empty((k, len(CENTRES)))
    for j, c in enumerate(CENTRES):
        lo, hi = c / 2 ** (1 / 6), min(c * 2 ** (1 / 6), 0.49 * sr)
        y = sosfilt(butter(3, [lo, hi], btype="band", fs=sr, output="sos"), m)
        c = np.concatenate([[0.0], np.cumsum(y ** 2)])          # window means from a running sum: O(n), not O(n w)
        i = np.arange(k) * hop
        bands[:, j] = (c[i + w] - c[i]) / w
    bands = _smooth(bands)
    bdb = _db(bands)
    octs = np.stack([_db(bands[:, (CENTRES >= o / np.sqrt(2)) & (CENTRES < o * np.sqrt(2))].sum(axis=1))
                     for o in OCTAVES], axis=1)
    groups = {g: _db(bands[:, (CENTRES >= lo) & (CENTRES < hi)].sum(axis=1)) for g, (lo, hi) in GROUPS.items()}
    occ = np.mean(bdb >= bdb.max(axis=1, keepdims=True) - OCC_DB, axis=1)
    xs = np.asarray(x, np.float64)
    return Analysis(t, bdb, octs, groups, _loudness_track(xs, sr, t, 3.0), _loudness_track(xs, sr, t, 0.4), occ)


@dataclass
class Finding:
    rule: str
    status: str
    measured: dict = field(default_factory=dict)
    threshold: str = ""


def _runs(mask: np.ndarray, t: np.ndarray) -> list[tuple[float, float]]:
    out, start = [], None
    for i, v in enumerate(mask):
        if v and start is None:
            start = i
        if not v and start is not None:
            out.append((float(t[start]), float(t[i - 1])))
            start = None
    if start is not None:
        out.append((float(t[start]), float(t[-1])))
    return out


def sp2_share(a: Analysis, ref: np.ndarray, span: np.ndarray, floor: np.ndarray | None = None) -> float:
    """The largest SP2 line at which ``span`` passes: min over every ``SP1_S`` block inside it of the block's best
    (smoothed) occupancy, over the reference's mean occupancy (``floor``: a per-window reference instead, the song's own)."""
    occ_ref = float(np.mean(a.occupancy[ref])) if ref.any() else 0.0
    r = np.full(len(a.t), occ_ref) if floor is None else np.minimum(occ_ref, floor)
    q = _smooth(a.occupancy, 9) / np.maximum(r, 1e-9)
    k = int(round(SP1_S / HOP_S)) + 1
    idx = np.flatnonzero(span)
    if idx.size < k:
        return float(q[idx].max()) if idx.size else 1.0
    v = q[idx[0]:idx[-1] + 1]
    return float(min(v[i:i + k].max() for i in range(len(v) - k + 1)))


def sp1_drop_db(a: Analysis, ref: np.ndarray, span: np.ndarray) -> dict[str, float]:
    """Per band group, the deepest drop (dB, positive = under) under its reference level that lasts ``SP1_S`` inside
    ``span``: the SP1 line at which that group would just pass."""
    k = int(round(SP1_S / HOP_S)) + 1
    idx = np.flatnonzero(span)
    out = {}
    for g, lv in a.groups_db.items():
        r = 10 * np.log10(np.mean(10 ** (lv[ref] / 10)))
        v = lv[idx[0]:idx[-1] + 1] if idx.size else np.zeros(0)
        best = max((r - v[i:i + k].max() for i in range(len(v) - k + 1)), default=0.0)
        out[g] = float(max(0.0, best))
    return out


def sp3_dip_s(a: Analysis, s_ref: float, span: np.ndarray, floor: np.ndarray | None = None) -> float:
    """The longest run (s) of momentary loudness more than ``SP3_M_LU`` under ``s_ref`` (``floor``: per window, the lower
    of it and the song's own momentary) inside ``span``."""
    lim = (np.full(len(a.t), s_ref) if floor is None else np.minimum(s_ref, floor)) - SP3_M_LU
    best = run = 0
    for v in (a.momentary_lufs < lim) & span:
        run = run + 1 if v else 0
        best = max(best, run)
    return best * HOP_S


def rules(a: Analysis, t_start: float, t_end: float, planned: list[tuple[str, float, float]] = (),
          song: Analysis | None = None, song_spans: list[tuple[float, float]] = ()) -> list[Finding]:
    """SP1-SP3 over [t_start, t_end] against the ``REF_S`` before ``t_start``. ``planned``: (group, t0, t1) moves that
    are meant (the lows during a bass swap) and are not counted. ``song`` (an unedited song as placed, analysed on the
    same clip) over ``song_spans``: there each reference is the lower of the level before and the song's own. SP3's
    short-term is judged on the 3 s windows that lie inside the span (centred up to 1.5 s before ``t_end``): a window
    across ``t_end`` reads what comes after it (B's own first bar after its 1, judged by the landing rules)."""
    ref = (a.t >= t_start - REF_S) & (a.t < t_start)
    span = (a.t >= t_start) & (a.t <= t_end)
    own = np.zeros(len(a.t), bool)
    if song is not None:
        for s0, s1 in song_spans:
            own |= (a.t >= s0) & (a.t <= s1)
    out = []
    # SP1 spectral continuity, per band group
    holes = []
    for g, lv in a.groups_db.items():
        r = 10 * np.log10(np.mean(10 ** (lv[ref] / 10)))
        rr = np.where(own, np.minimum(r, song.groups_db[g]) if song is not None else r, r)
        low = span & (lv < rr - SP1_GROUP_DB.get(g, SP1_DB))
        for grp, p0, p1 in planned:
            if grp == g:
                low &= ~((a.t >= p0) & (a.t <= p1))
        for s0, s1 in _runs(low, a.t):
            if s1 - s0 >= SP1_S:
                seg = (a.t >= s0) & (a.t <= s1)
                holes.append(dict(group=g, from_s=round(s0, 2), to_s=round(s1, 2), ref_db=round(r, 1),
                                  deepest_db=round(float(lv[seg].min() - r), 1)))
    out.append(Finding("SP1", "fail" if holes else "pass", dict(empty=holes[:12], count=len(holes)),
                       f"no band group > {SP1_DB:g} dB under its level in the {REF_S:g} s before for {SP1_S:g} s or more "
                       f"(calibrated per group where real songs dip further: {SP1_GROUP_DB}; planned moves and the song's own "
                       "moves excepted)"))
    # SP2 occupancy
    occ_ref = float(np.mean(a.occupancy[ref])) if ref.any() else 0.0
    occ_line = np.where(own, np.minimum(occ_ref, _smooth(song.occupancy, 9)) if song is not None else occ_ref, occ_ref)
    occ_s = _smooth(a.occupancy, 9)          # ~1 s
    narrow = span & (occ_s < SP2_SHARE * occ_line)
    spans = [(s0, s1) for s0, s1 in _runs(narrow, a.t) if s1 - s0 >= SP1_S]
    rows = []
    ref_on = np.mean(a.bands_db[ref] >= a.bands_db[ref].max(axis=1, keepdims=True) - OCC_DB, axis=0) >= 0.5
    for s0, s1 in spans[:6]:
        seg = (a.t >= s0) & (a.t <= s1)
        on = np.mean(a.bands_db[seg] >= a.bands_db[seg].max(axis=1, keepdims=True) - OCC_DB, axis=0) >= 0.5
        lost = [f"{c:.0f}" for c, x, y in zip(CENTRES, ref_on, on) if x and not y]
        rows.append(dict(from_s=round(s0, 2), to_s=round(s1, 2), occupancy=round(float(occ_s[seg].mean()), 2),
                         empty_bands_hz=lost))
    share = sp2_share(a, ref, span, np.where(own, _smooth(song.occupancy, 9), occ_ref) if song is not None else None)
    out.append(Finding("SP2", "fail" if spans else "pass",
                       dict(ref_occupancy=round(occ_ref, 2), lowest=round(float(occ_s[span].min()), 2) if span.any() else None,
                            share_held=round(share, 3), line=SP2_SHARE, narrow=rows),
                       f"occupancy (bands within {OCC_DB:g} dB of the loudest) >= {SP2_SHARE:g} x its value before, except "
                       f"dips shorter than {SP1_S:g} s (line calibrated: spectrum_calibration.json)"))
    # SP3 loudness continuity
    s_ref = float(np.median(a.short_lufs[ref])) if ref.any() else float("nan")
    s_lo = np.where(own, np.minimum(s_ref, song.short_lufs) if song is not None else s_ref, s_ref)
    m_floor = np.where(own, song.momentary_lufs, np.inf) if song is not None else None
    inside = span & (a.t <= t_end - 1.5)          # 3 s windows wholly before t_end
    ds = a.short_lufs[inside] - s_ref
    dlo = a.short_lufs[inside] - s_lo[inside]
    ts_in = a.t[inside]
    dm = a.momentary_lufs[span] - s_ref
    ts = a.t[span]
    dip = sp3_dip_s(a, s_ref, span, m_floor)
    worst_s = float(ds[np.argmax(np.abs(ds))]) if ds.size else 0.0
    ok = bool(ds.size) and bool(np.all(ds <= SP3_S_LU)) and bool(np.all(dlo >= -SP3_S_LU)) and dip <= SP3_M_S + 1e-9
    lim = (np.minimum(s_ref, m_floor) if m_floor is not None else np.full(len(a.t), s_ref))[span] - SP3_M_LU
    out.append(Finding("SP3", "pass" if ok else "fail",
                       dict(ref_short_lufs=round(s_ref, 2), short_min_lu=round(float(ds.min()), 2) if ds.size else None,
                            short_max_lu=round(float(ds.max()), 2) if ds.size else None, worst_short_lu=round(worst_s, 2),
                            momentary_min_lu=round(float(dm.min()), 2) if dm.size else None,
                            at_s=round(float(ts[np.argmin(dm)]), 2) if dm.size else None,
                            longest_momentary_dip_s=round(dip, 2), dip_limit_s=SP3_M_S,
                            short_out_spans=[(round(a_, 2), round(b_, 2)) for a_, b_ in
                                             _runs((ds > SP3_S_LU) | (dlo < -SP3_S_LU), ts_in)][:6],
                            momentary_dips=[(round(a_, 2), round(b_, 2)) for a_, b_ in
                                            _runs(a.momentary_lufs[span] < lim, ts)][:6]),
                       f"short-term (3 s windows inside the span) within +-{SP3_S_LU:g} LU of the level before; momentary "
                       f"never > {SP3_M_LU:g} LU under it for longer than {SP3_M_S:g} s (calibrated)"))
    return out


def plot(a: Analysis, path, title: str, marks: dict[str, float] | None = None, x: np.ndarray | None = None,
         sr: int = SR) -> None:
    """Spectrogram (from ``x`` when given, else the 1/3-octave levels), the six group lanes, and the loudness curves."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(3, 1, figsize=(13, 9), sharex=True, gridspec_kw=dict(height_ratios=[3, 2, 1.5]))
    if x is not None:
        ax[0].specgram(_mono(x) + 1e-9, NFFT=4096, Fs=sr, noverlap=3072, cmap="magma", vmin=-110, scale="dB")
        ax[0].set_yscale("symlog", linthresh=200)
        ax[0].set_ylim(20, 20000)
    else:
        ax[0].imshow(a.bands_db.T, aspect="auto", origin="lower", extent=[a.t[0], a.t[-1], 0, len(CENTRES)], cmap="magma")
    ax[0].set_ylabel("Hz")
    for g, lv in a.groups_db.items():
        ax[1].plot(a.t, lv, label=g, lw=1)
    ax[1].legend(ncol=6, fontsize=8, loc="lower left")
    ax[1].set_ylabel("group dB")
    ax[2].plot(a.t, a.momentary_lufs, lw=0.6, color="0.6", label="momentary 400 ms")
    ax[2].plot(a.t, a.short_lufs, lw=1.5, color="k", label="short-term 3 s")
    ax[2].set_ylim(np.nanpercentile(a.short_lufs[np.isfinite(a.short_lufs)], 2) - 10,
                   np.nanmax(a.short_lufs[np.isfinite(a.short_lufs)]) + 4)
    ax[2].legend(fontsize=8, loc="lower left")
    ax[2].set_ylabel("LUFS")
    ax[2].set_xlabel("s")
    for name, tt in (marks or {}).items():
        for axx in ax:
            axx.axvline(tt, color="c", lw=0.8)
        ax[0].text(tt, 21000, name, color="c", fontsize=8, va="bottom")
    ax[0].set_title(title)
    fig.tight_layout()
    fig.savefig(path, dpi=80)
    plt.close(fig)
