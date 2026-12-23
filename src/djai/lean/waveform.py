"""Rekordbox-style three-band waveform data, PNG renderer and web export (DJAI-062).

Bands (causal 4th-order Butterworth, ``display_bands``):

* low  < 150 Hz      (kick, bass)        -- drawn blue, like Rekordbox "3Band"
* mid  150-2500 Hz   (vocals, snare body, chords) -- amber
* high > 2500 Hz     (hats, cymbals, sibilance)   -- white

The columns are filtered causally (one forward pass) so that no band shows energy before the sound that causes it:
a zero-phase (forward and backward) low-pass at 150 Hz rings up to 4 columns (27 ms) ahead of a kick, which draws
the kick left of its beat line. The price is the filter's group delay, about 3 ms in the low band (the body of a
kick builds up just after its onset) and under 1 ms in the others. Column ``i`` of a level starts at
``i / cols_per_s`` seconds (to within one sample plus the rounding of ``cols_per_s``). Times are those of the
decoded samples: an MP3 without a gapless header or a raw ADTS AAC file keeps the encoder delay (about 25 ms) in
the ffmpeg decode, and the grid measured on the same decode carries it too.

``split_bands`` is the zero-phase split (low + mid + high = input) used for timing measurements elsewhere; it is
not what the columns are made from.

Each column stores the RMS and the peak absolute sample of every band over its
time span, so a player can draw the solid body (RMS) and the transient tips
(peak) the way DJ software does. Columns are computed from the samples for
every zoom level (no resampling of a coarser level), as

* ``overview``: a fixed number of columns for the whole track (default 1200),
* ``detail``: a fixed rate (default 150 columns per second, ~6.7 ms each),
* any extra levels passed in ``levels`` (name -> columns per second).

Values are linear amplitudes (full scale = 1.0). ``to_json`` quantises them to
uint8 against one track-wide scale (so band balance is kept) with an optional
perceptual exponent and base64-encodes them interleaved per column as
``[low_rms, low_peak, mid_rms, mid_peak, high_rms, high_peak]`` -- 6 bytes per
column, ~220 kB per 4-minute track at 150 columns/s. Beats, bars, phrases and
cues are attached in seconds so a web player can draw the grid on top.

Limits: band levels are physical (filtered amplitude), not loudness-weighted;
the colours show where energy is, not what instrument plays.
"""
from __future__ import annotations

import base64
import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfilt, sosfiltfilt

BANDS = ("low", "mid", "high")
EDGES_HZ = (150.0, 2500.0)
# Rekordbox 3Band look: low = blue, mid = amber/orange, high = white
COLOURS_3BAND = {"low": "#1f6fff", "mid": "#ff9a1f", "high": "#ffffff"}
# Serato-style RGB: low = red, mid = green, high = blue
COLOURS_RGB = {"low": (1.0, 0.0, 0.0), "mid": (0.0, 1.0, 0.0), "high": (0.0, 0.4, 1.0)}


@dataclass
class WaveLevel:
    name: str
    cols_per_s: float
    starts: np.ndarray                 # sample index where each column starts
    rms: dict = field(default_factory=dict)    # band -> float32 array
    peak: dict = field(default_factory=dict)

    @property
    def n(self) -> int:
        return len(self.starts)

    def times(self, rate: int) -> np.ndarray:
        """Start time of every column (seconds)."""
        return self.starts / rate


@dataclass
class Waveform:
    rate: int
    duration: float
    levels: dict                       # name -> WaveLevel
    edges_hz: tuple = EDGES_HZ

    def level(self, name: str) -> WaveLevel:
        return self.levels[name]


def _zero_phase(sos, x: np.ndarray) -> np.ndarray:
    """Zero-phase filtering that also accepts inputs shorter than the filter's default padding (down to one
    sample, which is filtered causally: no zero-phase pass exists for a single sample)."""
    if len(x) < 2:
        return sosfilt(sos, x)
    pad = 3 * (2 * len(sos) + 1)
    return sosfiltfilt(sos, x, padlen=None if len(x) > pad else len(x) - 1)


def split_bands(x: np.ndarray, rate: int, edges=EDGES_HZ, order: int = 4) -> dict:
    """Mono signal -> {low, mid, high} zero-phase band signals (float32). ``mid`` is what the low and high bands
    leave of the input, so low + mid + high is the input (to float32 rounding) at every frequency."""
    x = np.asarray(x, np.float64)
    lo, hi = edges
    nyq = rate / 2
    low = _zero_phase(butter(order, lo / nyq, "lowpass", output="sos"), x)
    high = _zero_phase(butter(order, hi / nyq, "highpass", output="sos"), x)
    return {"low": low.astype(np.float32), "mid": (x - low - high).astype(np.float32),
            "high": high.astype(np.float32)}


def display_bands(x: np.ndarray, rate: int, edges=EDGES_HZ, order: int = 4) -> dict:
    """Mono signal -> {low, mid, high} causal band signals (float32) for drawing: every band is silent until the
    input is (see the module doc). The bands do not add back to the input; use ``split_bands`` where that matters."""
    x = np.asarray(x, np.float64)
    nyq = rate / 2
    lo, hi = (e / nyq for e in edges)
    low = sosfilt(butter(order, lo, "lowpass", output="sos"), x)
    mid = sosfilt(butter(order, lo, "highpass", output="sos"), x)
    mid = sosfilt(butter(order, hi, "lowpass", output="sos"), mid)
    high = sosfilt(butter(order, hi, "highpass", output="sos"), x)
    return {"low": low.astype(np.float32), "mid": mid.astype(np.float32), "high": high.astype(np.float32)}


def _columns(band: np.ndarray, starts: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    sq = np.add.reduceat(band.astype(np.float64) ** 2, starts)
    lengths = np.diff(np.append(starts, len(band)))
    rms = np.sqrt(sq / np.maximum(lengths, 1))
    peak = np.maximum.reduceat(np.abs(band), starts)
    return rms.astype(np.float32), peak.astype(np.float32)


def _starts_for(n_samples: int, n_cols: int) -> np.ndarray:
    n_cols = max(1, min(int(n_cols), n_samples))
    return np.unique(np.floor(np.arange(n_cols) * n_samples / n_cols).astype(np.int64))


def compute_waveform(x: np.ndarray, rate: int, *, overview_cols: int = 1200,
                     detail_cols_per_s: float = 150.0, levels: dict | None = None,
                     edges=EDGES_HZ) -> Waveform:
    """Three-band RMS + peak columns at several zoom levels for a mono or
    (frames, channels) signal."""
    x = np.asarray(x)
    mono = x.mean(axis=1) if x.ndim == 2 else x
    n = len(mono)
    if n == 0:
        raise ValueError("empty signal")
    duration = n / rate
    bands = display_bands(mono, rate, edges)
    spec = {"overview": (overview_cols / duration, overview_cols),
            "detail": (detail_cols_per_s, int(round(duration * detail_cols_per_s)))}
    for name, cps in (levels or {}).items():
        spec[name] = (float(cps), int(round(duration * cps)))
    out = {}
    for name, (cps, ncols) in spec.items():
        starts = _starts_for(n, ncols)
        lvl = WaveLevel(name=name, cols_per_s=float(len(starts) / duration), starts=starts)
        for b in BANDS:
            lvl.rms[b], lvl.peak[b] = _columns(bands[b], starts)
        out[name] = lvl
    return Waveform(rate=rate, duration=duration, levels=out, edges_hz=tuple(edges))


# --- levels and size cap (analysis record, PR-5) ----------------------------------------

OVERVIEW_COLS = 1200
DETAIL_COLS_PER_S = 150.0          # "standard detail": DJ-software resolution, 6.7 ms per column
HIGH_RES_COLS_PER_S = 300.0        # optional finer level "detail_hi", 3.3 ms per column
HIGH_RES_LEVEL = "detail_hi"
BYTES_PER_COLUMN = 6               # low/mid/high x (rms, peak), uint8
HIGH_RES_MAX_S = 600.0             # longer tracks drop the finer level (cap: 1.1 MB raw, 1.5 MB as base64 JSON)


def column_count(duration_s: float, cols_per_s: float) -> int:
    """Number of columns a level of ``cols_per_s`` has for ``duration_s`` (what ``compute_waveform`` builds)."""
    return max(1, int(round(duration_s * cols_per_s)))


def size_cap_bytes(duration_s: float, high_res: bool = False) -> int:
    """Raw (before base64) column bytes allowed for one track: overview + 150/s detail, plus 300/s when
    ``high_res``. About 216 kB for 4 min standard and 432 kB more for the finer level (1,800 B per second);
    the base64 JSON file is 4/3 of this plus a few hundred bytes of header."""
    cols = OVERVIEW_COLS + column_count(duration_s, DETAIL_COLS_PER_S)
    if high_res:
        cols += column_count(duration_s, HIGH_RES_COLS_PER_S)
    return BYTES_PER_COLUMN * cols


def payload_bytes(rec: dict) -> int:
    """Raw column bytes held by an exported record (sum over its levels)."""
    return sum(BYTES_PER_COLUMN * int(lvl["columns"]) for lvl in rec["levels"].values())


# --- export ---------------------------------------------------------------------------

def _scale(wf: Waveform) -> float:
    m = max(float(lvl.peak[b].max()) for lvl in wf.levels.values() for b in BANDS)
    return m if m > 0 else 1.0


def quantize(wf: Waveform, level: str, gamma: float = 0.6, scale: float | None = None) -> np.ndarray:
    """(n, 6) uint8 array [low_rms, low_peak, mid_rms, mid_peak, high_rms, high_peak];
    value = 255 * (amp / scale) ** gamma (gamma < 1 lifts quiet detail, as DJ
    software does)."""
    lvl = wf.levels[level]
    s = scale or _scale(wf)
    cols = []
    for b in BANDS:
        cols += [lvl.rms[b], lvl.peak[b]]
    a = np.clip(np.stack(cols, axis=1) / s, 0, 1) ** gamma
    return np.round(a * 255).astype(np.uint8)


def to_json(wf: Waveform, *, beats=None, bars=None, phrases=None, cues=None,
            gamma: float = 0.6, levels=None, meta: dict | None = None,
            playback_lead_ms: float | None = None) -> dict:
    """Compact web-player record (see module doc for the byte layout). ``playback_lead_ms`` is the lead of
    ``analysis.timeline`` (how much later a decoder that does not trim plays every event); the player adds it."""
    s = _scale(wf)
    rec = {"format": "djai-waveform-3band", "version": 1, "rate": wf.rate,
           "duration_s": round(wf.duration, 4), "bands_hz": [0, wf.edges_hz[0], wf.edges_hz[1], wf.rate / 2],
           "band_order": ["low_rms", "low_peak", "mid_rms", "mid_peak", "high_rms", "high_peak"],
           "colours": COLOURS_3BAND, "gamma": gamma, "scale": s, "encoding": "uint8-base64", "levels": {}}
    for name in (levels or wf.levels):
        lvl = wf.levels[name]
        q = quantize(wf, name, gamma, s)
        rec["levels"][name] = {"columns": lvl.n, "cols_per_s": round(lvl.cols_per_s, 8),
                               "data": base64.b64encode(q.tobytes()).decode("ascii")}
    if beats is not None:
        rec["beats"] = [round(float(t), 4) for t in beats]
    if bars is not None:
        rec["bars"] = [round(float(t), 4) for t in bars]
    if phrases is not None:
        rec["phrases"] = [{k: (round(v, 4) if isinstance(v, float) else v) for k, v in p.items()}
                          for p in phrases]
    if cues is not None:
        rec["cues"] = cues
    if playback_lead_ms is not None:
        rec["playback_lead_ms"] = round(float(playback_lead_ms), 3)
    if meta:
        rec["meta"] = meta
    return rec


def decode_level(rec: dict, level: str) -> np.ndarray:
    """Inverse of the export: (n, 6) uint8 array."""
    raw = base64.b64decode(rec["levels"][level]["data"])
    return np.frombuffer(raw, np.uint8).reshape(-1, 6)


def write_json(path: str | Path, rec: dict) -> None:
    """Compact (no whitespace) JSON for the web player; same argument order as ``audio_io.write_json``."""
    Path(path).write_text(json.dumps(rec, separators=(",", ":")))


# --- rendering ------------------------------------------------------------------------

PHRASE_COLOURS = {"Intro": "#4c9be8", "Verse": "#7fbf7f", "Chorus": "#e8574c", "Bridge": "#b07fe0",
                  "Up": "#f2c14e", "Down": "#5b6b8c", "Outro": "#4c9be8"}


def _draw_3band(ax, t, lvl: WaveLevel, scale: float, gamma: float, mode: str = "3band"):
    """Mirrored layered waveform: low body, mid on top, high innermost (3Band);
    or one envelope coloured by band balance (RGB)."""
    def g(a):
        return np.clip(a / scale, 0, 1) ** gamma

    if mode == "rgb":
        tot = sum(lvl.peak[b] for b in BANDS) + 1e-9
        rgb = sum(np.outer(lvl.peak[b] / tot, COLOURS_RGB[b]) for b in BANDS)
        rgb = rgb / (rgb.max(axis=1, keepdims=True) + 1e-9)
        h = g(np.maximum.reduce([lvl.peak[b] for b in BANDS]))
        ax.vlines(t, -h, h, colors=rgb, linewidth=max(0.3, 600 / max(len(t), 1)))
        return
    for b, alpha_peak, alpha_rms in (("low", 0.55, 1.0), ("mid", 0.6, 0.95), ("high", 0.55, 0.9)):
        c = COLOURS_3BAND[b]
        hp, hr = g(lvl.peak[b]), g(lvl.rms[b])
        ax.fill_between(t, -hp, hp, step="post", color=c, alpha=alpha_peak, linewidth=0)
        ax.fill_between(t, -hr, hr, step="post", color=c, alpha=alpha_rms, linewidth=0)


def _phrase_strip(ax, phrases, t0, t1):
    for p in phrases or []:
        a, b = max(p["start_s"], t0), min(p["end_s"], t1)
        if b <= a:
            continue
        ax.axvspan(a, b, ymin=0, ymax=1, color=PHRASE_COLOURS.get(p["label"], "#888"), alpha=0.9)
        if (b - a) > 0.03 * (t1 - t0):
            ax.text((a + b) / 2, 0.5, p["label"], ha="center", va="center", fontsize=7, color="black")
    ax.set_xlim(t0, t1)
    ax.set_yticks([])


def render_png(wf: Waveform, path: str | Path, *, beats=None, bars=None, phrases=None, cues=None,
               zooms: list[tuple[float, float]] | None = None, title: str | None = None,
               bar_numbers_every: int = 4, gamma: float = 0.6, mode: str = "3band",
               bar_confidence=None, overlay=None, lanes=None, bottom_panels=None, scale: float | None = None,
               dpi: int = 110, after_layout=None) -> Path:
    """PNG: full-track overview (phrase strip, cue markers, 16-bar lines) plus one
    detail panel per ``zooms`` window (beat lines thin, bar lines thick with bar
    numbers, phrase strip, cues). ``bar_confidence`` (one value per bar) tints
    bar lines red where the grid is uncertain.

    Optional lanes (the intro review picture, ``intro_review``; all ``None`` leaves the output as before):
    ``overlay(ax, t0, t1, detail)`` draws on top of every waveform panel; ``lanes`` is a list of
    ``(name, height, draw)`` strips under every panel's phrase strip, each ``draw(ax, t0, t1, detail)``;
    ``bottom_panels`` is a list of ``(height, draw(ax))`` panels under all of them; ``scale`` overrides the
    amplitude scale (default: the loudest peak of ``wf``); ``after_layout(fig, axes)`` is called once the layout is final,
    just before saving (for pixel positions)."""
    import matplotlib     # deferred: matplotlib is heavy, only the PNG overview needs it
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt     # deferred: same reason (matplotlib)

    zooms = list(zooms or [])
    lanes = list(lanes or [])
    bottom_panels = list(bottom_panels or [])
    n_panels = 1 + len(zooms)
    heights = []
    for _ in range(n_panels):
        heights += [3.0, 0.35] + [h for _, h, _ in lanes]
    heights += [h for h, _ in bottom_panels]
    per = 2 + len(lanes)                       # axes per panel: waveform, phrase strip, lanes
    fig_h = 2.0 + 2.6 * n_panels + (0.5 * (sum(h for _, h, _ in lanes) * n_panels + sum(h for h, _ in bottom_panels))
                                    if lanes or bottom_panels else 0.0)
    fig, axes = plt.subplots(len(heights), 1, figsize=(16, fig_h), gridspec_kw={"height_ratios": heights},
                             facecolor="#101014")
    axes = np.atleast_1d(axes)
    scale = _scale(wf) if scale is None else scale
    bars = np.asarray(bars, float) if bars is not None else None
    beats = np.asarray(beats, float) if beats is not None else None

    def deco(ax, t0, t1, detail: bool):
        ax.set_facecolor("#101014")
        ax.set_xlim(t0, t1)
        ax.set_ylim(-1.05, 1.05)
        ax.set_yticks([])
        ax.tick_params(colors="#aaa", labelsize=7)
        for s in ax.spines.values():
            s.set_visible(False)
        if detail and beats is not None:
            sel = beats[(beats >= t0) & (beats <= t1)]
            ax.vlines(sel, -1.05, 1.05, colors="#ffffff", alpha=0.18, linewidth=0.6)
        if bars is not None:
            idx = np.nonzero((bars >= t0) & (bars <= t1))[0]
            for k in idx:
                if not detail and k % 16:
                    continue
                low = bar_confidence is not None and k < len(bar_confidence) and bar_confidence[k] < 0.5
                col = "#ff3b3b" if low else "#e0e0e0"
                ax.axvline(bars[k], color=col, alpha=0.75 if detail else 0.35,
                           linewidth=1.2 if detail else 0.6)
                if detail and k % bar_numbers_every == 0:
                    ax.text(bars[k], 1.0, f" {k}", color="#e0e0e0", fontsize=7, va="top")
                if not detail:
                    ax.text(bars[k], 1.0, f" {k}", color="#888", fontsize=6, va="top")
        for c in cues or []:
            if t0 <= c["time_s"] <= t1:
                ax.axvline(c["time_s"], color=c.get("colour", "#33ff66"), linewidth=1.4)
                ax.text(c["time_s"], -1.0, f" {c.get('name', '')}", color=c.get("colour", "#33ff66"),
                        fontsize=7, va="bottom")
        ax.set_xlabel("")

    def lane_axes(base: int, t0: float, t1: float, detail: bool):
        for j, (_, _, draw) in enumerate(lanes):
            ax = axes[base + 2 + j]
            ax.set_facecolor("#16161a")
            ax.set_xlim(t0, t1)
            ax.tick_params(colors="#aaa", labelsize=6)
            for sp in ax.spines.values():
                sp.set_visible(False)
            draw(ax, t0, t1, detail)

    lvl = wf.levels["overview"]
    t = lvl.times(wf.rate)
    _draw_3band(axes[0], t, lvl, scale, gamma, mode)
    deco(axes[0], 0, wf.duration, detail=False)
    if overlay is not None:
        overlay(axes[0], 0, wf.duration, False)
    _phrase_strip(axes[1], phrases, 0, wf.duration)
    axes[1].set_facecolor("#202024")
    axes[1].tick_params(colors="#aaa", labelsize=7)
    lane_axes(0, 0, wf.duration, False)
    det = wf.levels["detail"]
    tdet = det.times(wf.rate)
    for i, (z0, z1) in enumerate(zooms):
        base = per * (1 + i)
        ax, axp = axes[base], axes[base + 1]
        a, b = np.searchsorted(tdet, z0), np.searchsorted(tdet, z1) + 1
        sub = WaveLevel(name="detail", cols_per_s=det.cols_per_s, starts=det.starts[a:b],
                        rms={k: v[a:b] for k, v in det.rms.items()},
                        peak={k: v[a:b] for k, v in det.peak.items()})
        _draw_3band(ax, tdet[a:b], sub, scale, gamma, mode)
        deco(ax, z0, z1, detail=True)
        if overlay is not None:
            overlay(ax, z0, z1, True)
        ax.set_title(f"detail {z0:.1f}-{z1:.1f} s ({det.cols_per_s:.0f} columns/s)",
                     color="#ccc", fontsize=8, loc="left")
        _phrase_strip(axp, phrases, z0, z1)
        axp.set_facecolor("#202024")
        axp.tick_params(colors="#aaa", labelsize=7)
        lane_axes(base, z0, z1, True)
    for k, (_, draw) in enumerate(bottom_panels):
        ax = axes[per * n_panels + k]
        ax.set_facecolor("#101014")
        ax.tick_params(colors="#aaa", labelsize=7)
        for sp in ax.spines.values():
            sp.set_visible(False)
        draw(ax)
    if title:
        fig.suptitle(title, color="#eee", fontsize=10, x=0.01, ha="left")
    fig.tight_layout()
    if after_layout is not None:
        after_layout(fig, axes)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=dpi, facecolor=fig.get_facecolor())
    plt.close(fig)
    return path


# --- zoom pictures (opt-in) -----------------------------------------------------------

DOWNBEAT_COLOUR = "#ff2d55"       # beat 1: red, solid, thick; a colour none of the three bands uses
BEAT_COLOUR = "#9a9aa6"           # beats 2, 3, 4: grey, thin, dashed
ZOOM_MAX_BINS = 1600              # about one bin per pixel of the plot area; denser columns are merged


def _window(lvl: WaveLevel, rate: int, t0: float, t1: float, min_bin_s: float = 0.0) -> tuple[np.ndarray, WaveLevel]:
    """Columns of ``lvl`` that overlap [t0, t1] as (edges, level): column j spans edges[j]..edges[j+1] up to the
    last, which is padded with a silent column so a "post" step plot draws it too. More than ``ZOOM_MAX_BINS``
    columns, or columns narrower than ``min_bin_s``, are merged in groups (peak = max, rms = root mean square)."""
    times = lvl.times(rate)
    a = max(int(np.searchsorted(times, t0, side="right")) - 1, 0)
    b = max(int(np.searchsorted(times, t1, side="left")), a + 1)
    group = max(-(-(b - a) // ZOOM_MAX_BINS), int(np.ceil(min_bin_s * lvl.cols_per_s)), 1)
    idx = np.arange(0, b - a, group)
    size = np.diff(np.append(idx, b - a))
    end = times[b] if b < len(times) else times[-1] + 1.0 / lvl.cols_per_s
    rms = {k: np.append(np.sqrt(np.add.reduceat(v[a:b].astype(np.float64) ** 2, idx) / size), 0.0)
           for k, v in lvl.rms.items()}
    peak = {k: np.append(np.maximum.reduceat(v[a:b], idx), 0.0) for k, v in lvl.peak.items()}
    edges = np.append(times[a:b][idx], end)
    return edges, WaveLevel(lvl.name, lvl.cols_per_s / group, edges, rms, peak)


def _zoom_figure(wf: Waveform, path: Path, level: str, t0: float, t1: float, beats: np.ndarray, bars: np.ndarray,
                 *, number_every: int, show_beats: bool, beat_numbers: bool, title: str, gamma: float) -> Path:
    import matplotlib     # deferred: matplotlib is heavy, only the pictures need it
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt     # deferred: same reason (matplotlib)

    fig, ax = plt.subplots(figsize=(16, 4.2), facecolor="#101014")
    ax.set_facecolor("#101014")
    # without beat lines (the whole track) a bin is half a bar of RMS: single hits would only draw a comb or a block
    edges, lvl = _window(wf.levels[level], wf.rate, t0, t1, 0.0 if show_beats else float(np.median(np.diff(bars))) / 2)
    if not show_beats:
        lvl.peak = lvl.rms
    _draw_3band(ax, edges, lvl, _scale(wf), gamma)
    down = np.array([len(bars) and np.abs(bars - t).min() < 1e-3 for t in beats], bool)
    if show_beats:
        ax.vlines(beats[~down], -1.05, 1.05, colors=BEAT_COLOUR, linewidth=1.0, linestyles=(0, (4, 3)), alpha=0.9)
    for k, t in enumerate(bars):
        if not t0 <= t <= t1:
            continue
        numbered = k % number_every == 0
        if show_beats or numbered:
            ax.plot([t, t], [-1.05, 1.05], color=DOWNBEAT_COLOUR, linewidth=2.2 if show_beats else 1.0,
                    alpha=0.95)
        if numbered:
            ax.text(t, 1.09, f"{k}", color=DOWNBEAT_COLOUR, fontsize=10, fontweight="bold", ha="center",
                    va="bottom", clip_on=False)
    if beat_numbers:
        first = np.flatnonzero(down)
        for i, t in enumerate(beats):
            before = first[first <= i]
            if t0 <= t <= t1 and len(before):
                ax.text(t, -1.09, f"beat {i - before[-1] + 1}", color=DOWNBEAT_COLOUR if down[i] else BEAT_COLOUR,
                        fontsize=9, ha="center", va="top", clip_on=False)
    ax.set_xlim(t0, t1)
    ax.set_ylim(-1.05, 1.05)
    ax.set_yticks([])
    ax.tick_params(colors="#aaa", labelsize=8, pad=16 if beat_numbers else 3)
    ax.set_xlabel("seconds", color="#aaa", fontsize=8)
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.set_title(title, color="#eee", fontsize=10, loc="left", pad=24)
    fig.tight_layout()
    fig.savefig(path, dpi=110, facecolor=fig.get_facecolor())
    plt.close(fig)
    return path


def render_zooms(wf: Waveform, out_dir: str | Path, beats, bars, *, bar: int = 0, title: str = "",
                 gamma: float = 0.6) -> dict:
    """Three PNGs in ``out_dir``: ``zoom_song.png`` (whole track as half-bar RMS, every 16th bar lined and numbered),
    ``zoom_16bars.png`` (the 16 bars from ``bar``, every beat drawn, every bar numbered) and ``zoom_1bar.png``
    (bar ``bar``, beats numbered 1..n). Beat 1 is a thick red line, other beats thin grey dashes. ``beats`` and
    ``bars`` are grid times in seconds; bar numbers count from 0, as in the analysis record. Returns the paths as
    ``{"song", "bars16", "bar"}``. Raises ``ValueError`` without a grid or for a bar outside it."""
    beats = np.asarray(beats, float)
    bars = np.asarray(bars, float)
    if len(bars) < 2 or len(beats) < 2:
        raise ValueError("a grid with at least two bars is needed")
    if not 0 <= bar < len(bars) - 1:
        raise ValueError(f"bar must be 0..{len(bars) - 2}")
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    last = min(bar + 16, len(bars) - 1)
    head = f"{title} | " if title else ""
    pad = 0.12 * float(np.median(np.diff(beats)))
    key = "beat 1 = red, other beats = grey dashes, bars counted from 0"
    return {
        "song": _zoom_figure(wf, out / "zoom_song.png", "detail", 0.0, wf.duration, beats, bars, number_every=16,
                             show_beats=False, beat_numbers=False, gamma=gamma,
                             title=f"{head}whole track (half-bar RMS), red line and number every 16 bars"),
        "bars16": _zoom_figure(wf, out / "zoom_16bars.png", "detail", bars[bar] - pad, bars[last] + pad, beats,
                               bars, number_every=1, show_beats=True, beat_numbers=False, gamma=gamma,
                               title=f"{head}bars {bar}-{last - 1} ({key})"),
        "bar": _zoom_figure(wf, out / "zoom_1bar.png", "detail", bars[bar] - pad, bars[bar + 1] + pad, beats, bars,
                            number_every=1, show_beats=True, beat_numbers=True, gamma=gamma,
                            title=f"{head}bar {bar} ({key})"),
    }
