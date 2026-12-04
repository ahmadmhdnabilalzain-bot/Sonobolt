"""The intro review picture (DJAI-411/419/420/421/422): what the owner and a reviewer SEE for one edit.

``render_review_png(edit_audio, rate, report, out_path, ...)`` writes one PNG built on ``waveform.render_png`` (its
optional ``overlay`` / ``lanes`` / ``bottom_panels``), and returns the data every lane was drawn from
(``review_data``), so a test, the review page (PR B) and a human can check the picture against its numbers.

Panels: the full preview and a zoom of the last 8 bars of the intro plus 4 bars after the switch, then a zoomed
spectrogram of the last 2 bars (plus 1 beat after the switch). On the waveforms:

* the Rekordbox-style 3-band waveform (``waveform``), the switch, the loop joins (``report["seams_s"]``, cyan ticks);
* DJAI-420: a translucent magenta overlay (the 4th colour) per applied effect over its exact span, and a strip with
  the effect name (``report["fx_timeline"]``: ``[{name, start_s, end_s}]`` in output time; drawn only when present);
* DJAI-421: the edit's beat grid, the kick attacks (20-150 Hz attack-rise of the drum layer if given, else of the
  output; ``analysis.attack``) marked on it, a ``bar.beat`` counter on every beat counting up to the switch (the
  switch beat is bar ``N+1``, ``N`` = the intro's bars), kicks more than ``KICK_TOL_S`` off their line in red;
* a loudness line (K-weighted, 400 ms windows, ``loudness.short_term_lufs``), a vocal lane, phrase markers after the
  switch, the original song's 3-band waveform under the edit aligned at the switch, clipping ticks (true peak above
  ``CLIP_DBTP``) and a low-band (under 150 Hz) stereo correlation lane against ``intro_qa.LOWEND_CORR_MIN``.

Report keys (all optional but ``entry_s``): ``entry_s`` the switch, ``beats`` the edit's beat times, ``bpm``,
``seams_s``, ``fx_timeline``, ``intro_bars``, ``source_t0_s`` (song time of ``source[0]``, default 0),
``switch_src_s`` (song time of the switch, default ``source_t0_s``), ``first_vocal_s`` / ``first_chorus_s`` (output
time, used when there is no analysis record). ``analysis`` (an ``analyze.py`` record) gives bar times,
``first_vocal_bar`` and ``chorus.occurrences``.

Starting values, not measured on real songs: ``KICK_TOL_S`` 20 ms (the owner's DJAI-421 number), kick search +-60 ms,
``CLIP_DBTP`` -0.3 (``intro_qa.PEAK_CEIL_DBTP``), digital silence = under -80 dBFS for 150 ms or more.

Limits: the kick attack is a signal-level rise of the 20-150 Hz energy, not a perceptual onset; a kick more than 60 ms
from its line is not found (shown as a missing kick, not flagged). With no vocal layer the vocal lane is a mid-band
(300-3400 Hz) level proxy, which also lights up for snares, pads and guitars (it says so on the picture). True peak
is a 4x polyphase estimate on blocks near full scale, not the ITU meter. The picture helps a listener; it is not a
verdict. Nothing is written but the PNG.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
from scipy.signal import butter, resample_poly, sosfilt

from . import intro_qa
from .analysis import attack, spectrum
from .loudness import short_term_lufs
from .mashup import ACTIVITY_WIN_S, vocal_activity
from .waveform import _draw_3band, _scale, compute_waveform, render_png

KICK_TOL_S = 0.020              # [owner DJAI-421] a kick this far from its beat line is flagged
KICK_SEARCH_MS = 60.0           # [mine] look this far from the line for the kick
KICK_BAND = (20.0, 150.0)
KICK_TAU_MS = 3.0               # [mine] envelope smoothing: 1 ms (the grid's value) leaves 100 Hz ripple peaks that win a +-60 ms search
LOUD_WIN_S, LOUD_HOP_S = 0.4, 0.1
LOUD_RANGE = (-40.0, -5.0)
CLIP_DBTP = intro_qa.PEAK_CEIL_DBTP
LOW_HZ = intro_qa.LOWEND_HZ
LOW_CORR_MIN = intro_qa.LOWEND_CORR_MIN
SILENCE_DB = -80.0              # [mine] digital silence (the owner heard 0.3-0.5 s before the switch)
SILENCE_MIN_S = 0.150
ZOOM_BARS_BEFORE, ZOOM_BARS_AFTER = 8, 4
SPEC_BARS = 2
PROXY_BAND = (300.0, 3400.0)
VOCAL_MERGE_S = 0.25            # [mine] active runs closer than this are one span
FX_COLOUR = "#ff2fd0"           # the 4th colour (3-band is blue / amber / white)
SEAM_COLOUR, SWITCH_COLOUR, KICK_COLOUR, BAD_COLOUR, LOUD_COLOUR = "#00e5ff", "#ff3b3b", "#35e07a", "#ff1744", "#9dff6e"
VOCAL_COLOUR, ORIG_COLOUR = "#c18bff", "#8899aa"


# --- data ---------------------------------------------------------------------------------------

def _mono(x: np.ndarray) -> np.ndarray:
    x = np.asarray(x, np.float64)
    return x.mean(axis=1) if x.ndim == 2 else x


def _spans(mask: np.ndarray, step_s: float, t0: float = 0.0) -> list[tuple[float, float]]:
    """(start, end) seconds of the runs of True in ``mask`` (one value per ``step_s``)."""
    m = np.concatenate([[False], np.asarray(mask, bool), [False]])
    d = np.diff(m.astype(np.int8))
    return [(round(t0 + a * step_s, 4), round(t0 + b * step_s, 4)) for a, b in zip(np.nonzero(d == 1)[0], np.nonzero(d == -1)[0])]


def fx_rows(fx_timeline) -> list[dict]:
    """``[{name, start_s, end_s, row}]``: overlapping effects go on separate rows of the name strip."""
    out, ends = [], []
    for e in sorted(fx_timeline or [], key=lambda e: (float(e["start_s"]), float(e["end_s"]))):
        a, b = float(e["start_s"]), float(e["end_s"])
        row = next((r for r, end in enumerate(ends) if a >= end - 1e-9), len(ends))
        if row == len(ends):
            ends.append(b)
        else:
            ends[row] = b
        out.append({"name": str(e["name"]), "start_s": round(a, 4), "end_s": round(b, 4), "row": row})
    return out


def counter_labels(beats, entry_s: float, intro_bars: int | None = None) -> dict:
    """``bar.beat`` for every beat: the beat nearest the switch is ``N+1.1`` (``N`` = ``intro_bars``, or the beats
    before the switch / 4); earlier beats count down to ``N.4``. ``ok`` says the switch lies within half a beat of a beat."""
    b = np.asarray(beats, float)
    if len(b) == 0:
        return {"labels": [], "ok": False, "bars": intro_bars or 0}
    ie = int(np.argmin(np.abs(b - entry_s)))
    n = int(intro_bars) if intro_bars else ie // 4
    period = float(np.median(np.diff(b))) if len(b) > 1 else 0.5
    labels = []
    for i, t in enumerate(b):
        o = i - ie
        bar, beat = n + 1 + o // 4, o % 4 + 1
        labels.append({"t": round(float(t), 4), "label": f"{bar}.{beat}", "bar": int(bar), "beat": int(beat), "pre_switch": bool(o < 0)})
    return {"labels": labels, "ok": bool(abs(b[ie] - entry_s) <= period / 2), "bars": n}


def kick_marks(x: np.ndarray, rate: int, beats, t_max: float) -> list[dict]:
    """The kick attack nearest each beat up to ``t_max`` (20-150 Hz rise, ``analysis.attack``); beats with no kick
    are left out. ``offset_ms`` = attack - beat line; ``flagged`` when it is beyond ``KICK_TOL_S``."""
    b = np.asarray([t for t in beats if t <= t_max], float)
    if len(b) == 0:
        return []
    i0, i1 = max(0, int((b[0] - 0.5) * rate)), min(len(x), int((t_max + 0.5) * rate))
    seg = _mono(x[i0:i1])
    t = attack.attack_times(seg, rate, b - i0 / rate, search_ms=KICK_SEARCH_MS, band=KICK_BAND,
                             tau_ms=KICK_TAU_MS) + i0 / rate
    out = []
    for beat, a in zip(b, t):
        if np.isfinite(a):
            off = float(a - beat)
            out.append({"beat_s": round(float(beat), 4), "attack_s": round(float(a), 4), "offset_ms": round(off * 1e3, 2),
                        "flagged": bool(abs(off) > KICK_TOL_S)})
    return out


def loudness_line(x: np.ndarray, rate: int) -> dict:
    t, l = short_term_lufs(x, rate, LOUD_WIN_S, LOUD_HOP_S)
    return {"win_s": LOUD_WIN_S, "t": np.round(t, 3).tolist(), "lufs": np.round(np.maximum(l, -90.0), 2).tolist()}


def vocal_lane(x: np.ndarray, rate: int, vocal: np.ndarray | None) -> dict:
    """Where the vocal is active: the edit's vocal layer when given, else a 300-3400 Hz proxy of the output."""
    if vocal is not None:
        src, sig = "edit vocal layer", _mono(vocal)
    else:
        sos = butter(4, PROXY_BAND, btype="band", fs=rate, output="sos")
        src, sig = f"mid-band proxy {PROXY_BAND[0]:.0f}-{PROXY_BAND[1]:.0f} Hz of the output (not a voice detector)", sosfilt(sos, _mono(x))
    spans: list[list[float]] = []
    for a, b in _spans(vocal_activity(sig, rate), ACTIVITY_WIN_S):
        if spans and a - spans[-1][1] < VOCAL_MERGE_S:           # a gap between syllables is not a pause
            spans[-1][1] = b
        else:
            spans.append([a, b])
    return {"source": src, "spans": [(a, b) for a, b in spans]}


def clip_ticks(x: np.ndarray, rate: int, thresh_dbtp: float = CLIP_DBTP, block: int = 2048) -> list[dict]:
    """Where the true peak (4x polyphase oversampling of the blocks within 3.5 dB of full scale) is over
    ``thresh_dbtp``: one tick per 20 ms cluster, at its loudest point."""
    x = np.asarray(x, np.float32)
    x = x[:, None] if x.ndim == 1 else x
    nb = len(x) // block
    if nb == 0:
        return []
    thr = 10 ** (thresh_dbtp / 20)
    cand = np.nonzero(np.abs(x[:nb * block]).reshape(nb, block, -1).max(axis=(1, 2)) >= 10 ** (-3.5 / 20))[0]
    hits: list[tuple[float, float]] = []
    pad = 32
    for ch in range(x.shape[1]):
        for c0 in range(0, len(cand), 256):
            idx = cand[c0:c0 + 256]
            rows = []
            for i in idx:
                s = x[max(0, i * block - pad):min(len(x), (i + 1) * block + pad), ch]
                rows.append(np.pad(s, (0, block + 2 * pad - len(s))))
            seg = resample_poly(np.stack(rows).astype(np.float64), 4, 1, axis=1)
            for r, i in enumerate(idx):
                over = np.nonzero(np.abs(seg[r]) > thr)[0]
                if len(over):
                    k = over[np.argmax(np.abs(seg[r][over]))]
                    hits.append((max(0, i * block - pad) / rate + k / (4 * rate), float(np.abs(seg[r][k]))))
    hits.sort()
    out: list[dict] = []
    for t, a in hits:
        if out and t - out[-1]["t"] < 0.020:
            if 20 * np.log10(a) > out[-1]["dbtp"]:
                out[-1].update(t=round(t, 4), dbtp=round(float(20 * np.log10(a)), 2))
        else:
            out.append({"t": round(t, 4), "dbtp": round(float(20 * np.log10(a)), 2)})
    return out


def low_corr(x: np.ndarray, rate: int, win_s: float = 0.1) -> dict:
    """Left/right correlation of the band under ``LOW_HZ`` per ``win_s`` (None where both channels are silent)."""
    x = np.asarray(x, np.float64)
    if x.ndim == 1 or x.shape[1] < 2:
        n = len(x) // int(win_s * rate)
        return {"win_s": win_s, "t": ((np.arange(n) + 0.5) * win_s).round(3).tolist(), "corr": [1.0] * n}
    sos = butter(4, LOW_HZ, btype="low", fs=rate, output="sos")
    l, r = sosfilt(sos, x[:, 0]), sosfilt(sos, x[:, 1])
    w = int(win_s * rate)
    n = len(l) // w
    l, r = l[:n * w].reshape(n, w), r[:n * w].reshape(n, w)
    ll, rr, lr = (l * l).sum(1), (r * r).sum(1), (l * r).sum(1)
    ok = np.sqrt(ll * rr) > 1e-8 * w
    c = np.where(ok, lr / np.sqrt(np.maximum(ll * rr, 1e-30)), np.nan)
    return {"win_s": win_s, "t": ((np.arange(n) + 0.5) * win_s).round(3).tolist(),
            "corr": [None if np.isnan(v) else round(float(v), 3) for v in c]}


def digital_silences(x: np.ndarray, rate: int, t_max: float) -> list[tuple[float, float]]:
    """Spans up to ``t_max`` where every sample is under ``SILENCE_DB`` for ``SILENCE_MIN_S`` or more (2 ms frames)."""
    m = np.abs(np.asarray(x[:int(t_max * rate)], np.float64))
    m = m.max(axis=1) if m.ndim == 2 else m
    f = int(0.002 * rate)
    n = len(m) // f
    quiet = m[:n * f].reshape(n, f).max(axis=1) <= 10 ** (SILENCE_DB / 20)
    return [(a, b) for a, b in _spans(quiet, f / rate) if b - a >= SILENCE_MIN_S]


def phrase_marks(report: dict, analysis: dict | None, entry_s: float, bar_s: float, duration_s: float) -> dict:
    """Phrase starts (every 8 bars, 16 marked) after the switch, the first vocal and the first chorus, in output
    time. From the analysis record's bar times when given (``source``: ``analysis``), else the edit's own tempo."""
    marks, src = [], "edit tempo (no analysis record)"
    first_vocal = report.get("first_vocal_s")
    first_chorus = report.get("first_chorus_s")
    bars = (analysis or {}).get("grid", {}).get("bars") or []
    t0 = float(report.get("source_t0_s", 0.0))
    sw = float(report.get("switch_src_s", t0))
    if len(bars) > 16:
        src = "analysis record"
        bars = np.asarray(bars, float)
        i0 = int(np.argmin(np.abs(bars - sw)))
        to_out = lambda t: entry_s + (float(t) - sw)             # noqa: E731
        for k in range(8, len(bars) - i0, 8):
            marks.append({"t": round(to_out(bars[i0 + k]), 4), "bars": k, "sixteen": bool(k % 16 == 0)})
        fv = analysis.get("first_vocal_bar")
        if fv is not None and fv < len(bars):
            first_vocal = to_out(bars[fv])
        occ = (analysis.get("chorus") or {}).get("occurrences") or []
        if occ and occ[0]["start_bar"] < len(bars):
            first_chorus = to_out(bars[occ[0]["start_bar"]])
    else:
        k = 8
        while entry_s + k * bar_s < duration_s:
            marks.append({"t": round(entry_s + k * bar_s, 4), "bars": k, "sixteen": bool(k % 16 == 0)})
            k += 8
    marks = [m for m in marks if 0 <= m["t"] <= duration_s]
    return {"source": src, "marks": marks,
            "first_vocal_s": None if first_vocal is None else round(float(first_vocal), 4),
            "first_chorus_s": None if first_chorus is None else round(float(first_chorus), 4)}


def review_data(edit_audio: np.ndarray, rate: int, report: dict, *, vocal=None, drums=None, analysis=None,
                fx_timeline=None) -> dict:
    """Every number the picture is drawn from (JSON-safe). ``vocal`` / ``drums``: the edit's own layers on the output
    time axis, or None."""
    x = np.asarray(edit_audio, np.float32)
    dur = len(x) / rate
    entry = float(report["entry_s"])
    beats = np.asarray(report.get("beats") if report.get("beats") is not None else [], float)
    if report.get("bpm"):
        bar_s = 240.0 / float(report["bpm"])
    elif len(beats) > 1:
        bar_s = 4 * float(np.median(np.diff(beats)))
    else:
        raise ValueError("report needs bpm or at least two beats")
    z0, z1 = max(0.0, entry - ZOOM_BARS_BEFORE * bar_s), min(dur, entry + ZOOM_BARS_AFTER * bar_s)
    s0, s1 = max(0.0, entry - SPEC_BARS * bar_s), min(dur, entry + bar_s / 4)
    fx = fx_rows(fx_timeline if fx_timeline is not None else report.get("fx_timeline"))
    kicks_from = "drum layer of the edit" if drums is not None else "output (low band)"
    kicks = kick_marks(drums if drums is not None else x, rate, beats, z1)
    seams = [round(float(s), 4) for s in report.get("seams_s", []) if abs(float(s) - entry) > 1e-3]
    return {"rate": rate, "duration_s": round(dur, 4), "switch_s": round(entry, 4), "bar_s": round(bar_s, 4),
            "zoom_s": [round(z0, 4), round(z1, 4)], "spectrogram_s": [round(s0, 4), round(s1, 4)],
            "fx": fx, "seams_s": seams,
            "beats": [round(float(t), 4) for t in beats if t <= z1],
            "counter": counter_labels(beats[beats <= z1 + 1e-9] if len(beats) else beats, entry, report.get("intro_bars")),
            "kicks": {"source": kicks_from, "tol_ms": KICK_TOL_S * 1e3, "marks": kicks,
                      "flagged": sum(k["flagged"] for k in kicks), "of": len(kicks)},
            "loudness": loudness_line(x, rate), "vocal": vocal_lane(x, rate, vocal),
            "phrases": phrase_marks(report, analysis, entry, bar_s, dur),
            "clipping": {"thresh_dbtp": CLIP_DBTP, "ticks": clip_ticks(x, rate)},
            "low_corr": low_corr(x, rate), "silences": digital_silences(x, rate, z1)}


# --- drawing ------------------------------------------------------------------------------------

def _clip(ax, t0, t1):
    ax.set_xlim(t0, t1)


def _interp(ax, t0, t1, tt, vv):
    m = (np.asarray(tt) >= t0) & (np.asarray(tt) <= t1)
    return np.asarray(tt)[m], np.asarray(vv, float)[m]


def render_review_png(edit_audio, rate: int, report: dict, out_path, *, source=None, vocal=None, drums=None,
                      analysis=None, fx_timeline=None, title: str | None = None, dpi: int = 100) -> dict:
    """Write the review PNG to ``out_path`` and return ``review_data`` plus ``png`` and ``geometry`` (the pixel box
    and time range of every waveform panel, for a playhead). ``source`` (frames or (frames, 2)): the original song from
    ``report["source_t0_s"]`` on; its waveform is drawn under the edit, aligned at the switch."""
    import matplotlib        # deferred: matplotlib is heavy
    matplotlib.use("Agg")
    from matplotlib.patches import Rectangle     # deferred with matplotlib
    x = np.asarray(edit_audio, np.float32)
    d = review_data(x, rate, report, vocal=vocal, drums=drums, analysis=analysis, fx_timeline=fx_timeline)
    entry, bar_s = d["switch_s"], d["bar_s"]
    wf = compute_waveform(x, rate)
    scale = _scale(wf)
    src_wf = compute_waveform(np.asarray(source, np.float32), rate) if source is not None else None
    offset = entry + float(report.get("source_t0_s", 0.0)) - float(report.get("switch_src_s", report.get("source_t0_s", 0.0)))
    cnt = {c["t"]: c for c in d["counter"]["labels"]}
    ld, lt = d["loudness"], np.asarray(d["loudness"]["t"])

    def overlay(ax, t0, t1, detail):
        for f in d["fx"]:
            if f["end_s"] > t0 and f["start_s"] < t1:
                ax.axvspan(max(f["start_s"], t0), min(f["end_s"], t1), color=FX_COLOUR, alpha=0.28, linewidth=0)
        for a, b in d["silences"]:
            if b > t0 and a < t1:
                ax.axvspan(max(a, t0), min(b, t1), facecolor="#000000", edgecolor="#888", hatch="///", alpha=0.65, linewidth=0)
                if detail:
                    ax.text((max(a, t0) + min(b, t1)) / 2, 0.0, f"digital silence {b - a:.2f} s", color="#fff", fontsize=7,
                            ha="center", va="center", bbox={"facecolor": "#222", "alpha": 0.8, "pad": 1.5, "linewidth": 0})
        for s in d["seams_s"]:
            if t0 <= s <= t1:
                ax.vlines(s, 0.62, 1.05, colors=SEAM_COLOUR, linewidth=1.6)
        ax.axvline(entry, color=SWITCH_COLOUR, linewidth=2.0)
        if t0 <= entry <= t1:
            ax.text(entry, -1.02, " SWITCH", color=SWITCH_COLOUR, fontsize=8, fontweight="bold", va="bottom")
        for m in d["phrases"]["marks"]:
            if t0 <= m["t"] <= t1:
                ax.axvline(m["t"], color="#ffd54a", linestyle=(0, (2, 3)), linewidth=1.1 if m["sixteen"] else 0.6,
                           alpha=0.9 if m["sixteen"] else 0.5)
                ax.text(m["t"], 0.88, f"+{m['bars']}", color="#ffd54a", fontsize=6, va="top")
        for key, name in (("first_vocal_s", "1st vocal"), ("first_chorus_s", "1st chorus")):
            v = d["phrases"][key]
            if v is not None and t0 <= v <= t1:
                ax.axvline(v, color=VOCAL_COLOUR if key == "first_vocal_s" else "#ff8a65", linewidth=1.3)
                ax.text(v, 0.72, " " + name, color="#fff", fontsize=7, va="top")
        ct = [c["t"] for c in d["clipping"]["ticks"] if t0 <= c["t"] <= t1]
        if ct:
            ax.plot(ct, [1.0] * len(ct), "v", color=BAD_COLOUR, markersize=5 if detail else 3, markeredgewidth=0)
        if detail:
            for t, c in cnt.items():
                if t0 <= t <= t1:
                    ax.text(t, -1.02, c["label"], color="#e0e0e0" if c["pre_switch"] else "#777", fontsize=6.5 if c["beat"] != 1 else 8,
                            fontweight="bold" if c["beat"] == 1 else "normal", ha="left", va="bottom", rotation=0)
            for k in d["kicks"]["marks"]:
                if t0 <= k["attack_s"] <= t1:
                    col = BAD_COLOUR if k["flagged"] else KICK_COLOUR
                    ax.plot([k["attack_s"]], [0.0], "D", color=col, markersize=5, markeredgecolor="#101014", markeredgewidth=0.5)
                    if k["flagged"]:
                        ax.text(k["attack_s"], 0.18, f"{k['offset_ms']:+.0f} ms", color=BAD_COLOUR, fontsize=6.5, ha="center")
        m = (lt >= t0) & (lt <= t1)
        if m.any():
            tw = ax.twinx()
            tw.plot(lt[m], np.asarray(ld["lufs"])[m], color=LOUD_COLOUR, linewidth=1.0, alpha=0.9)
            tw.set_ylim(*LOUD_RANGE)
            tw.tick_params(colors=LOUD_COLOUR, labelsize=6)
            tw.set_ylabel("LUFS (400 ms)", color=LOUD_COLOUR, fontsize=6)
            for sp in tw.spines.values():
                sp.set_visible(False)

    def fx_lane(ax, t0, t1, detail):
        ax.tick_params(labelbottom=False)
        rows = max([f["row"] for f in d["fx"]] + [0]) + 1
        ax.set_ylim(rows, 0)
        ax.set_yticks([])
        ax.set_ylabel("effects", color="#aaa", fontsize=6, rotation=0, ha="right", va="center")
        for f in d["fx"]:
            if f["end_s"] > t0 and f["start_s"] < t1:
                a, b = max(f["start_s"], t0), min(f["end_s"], t1)
                ax.add_patch(Rectangle((a, f["row"] + 0.08), b - a, 0.84, facecolor=FX_COLOUR, alpha=0.55, linewidth=0))
                if (b - a) > 0.012 * (t1 - t0):
                    ax.text((a + b) / 2, f["row"] + 0.5, f["name"], color="#fff", fontsize=6.5, ha="center", va="center", clip_on=True)
                else:
                    ax.text(b, f["row"] + 0.5, " " + f["name"], color="#fff", fontsize=6.5, va="center")

    def vocal_lane_draw(ax, t0, t1, detail):
        ax.tick_params(labelbottom=False)
        ax.set_ylim(0, 1)
        ax.set_yticks([])
        ax.set_ylabel("vocal", color=VOCAL_COLOUR, fontsize=6, rotation=0, ha="right", va="center")
        for a, b in d["vocal"]["spans"]:
            if b > t0 and a < t1:
                ax.axvspan(max(a, t0), min(b, t1), ymin=0.15, ymax=0.85, color=VOCAL_COLOUR, alpha=0.85, linewidth=0)
        ax.axvline(entry, color=SWITCH_COLOUR, linewidth=1.0)
        if not detail:
            ax.text(0.995, 0.5, d["vocal"]["source"], transform=ax.transAxes, color="#bbb", fontsize=6, ha="right", va="center")

    def corr_lane(ax, t0, t1, detail):
        ax.tick_params(labelbottom=False)
        tt, vv = _interp(ax, t0, t1, d["low_corr"]["t"], [np.nan if v is None else v for v in d["low_corr"]["corr"]])
        ax.set_ylim(-1.05, 1.05)
        ax.set_yticks([-1, 0, 1])
        ax.set_ylabel(f"L/R <{LOW_HZ:.0f} Hz", color="#aaa", fontsize=6, rotation=0, ha="right", va="center")
        ax.axhline(LOW_CORR_MIN, color="#ffb300", linewidth=0.7, linestyle="--")
        if len(tt):
            ax.plot(tt, vv, color="#7fd4ff", linewidth=0.9)
        ax.axvline(entry, color=SWITCH_COLOUR, linewidth=1.0)

    def orig_lane(ax, t0, t1, detail):
        ax.set_ylim(-1.05, 1.05)
        ax.set_yticks([])
        ax.set_ylabel("original", color=ORIG_COLOUR, fontsize=6, rotation=0, ha="right", va="center")
        ax.axvline(entry, color=SWITCH_COLOUR, linewidth=1.0)
        if src_wf is None:
            ax.text(0.5, 0.5, "no original given", transform=ax.transAxes, color="#777", fontsize=7, ha="center")
            return
        lvl = src_wf.levels["detail" if detail else "overview"]
        t = lvl.times(src_wf.rate) + offset
        a, b = np.searchsorted(t, t0) - 1, np.searchsorted(t, t1) + 1
        a = max(a, 0)
        if b <= a:
            return
        sub = type(lvl)(name=lvl.name, cols_per_s=lvl.cols_per_s, starts=lvl.starts[a:b],
                        rms={k: v[a:b] for k, v in lvl.rms.items()}, peak={k: v[a:b] for k, v in lvl.peak.items()})
        _draw_3band(ax, t[a:b], sub, scale, 0.6)
        ax.set_xlim(t0, t1)

    def spectro(ax):
        s0, s1 = d["spectrogram_s"]
        seg = x[int(s0 * rate):int(s1 * rate)]
        strip = spectrum.build_strip(seg, rate, n_bands=64, fps=100, n_fft=2048)
        if strip.get("status") != "ok":
            ax.text(0.5, 0.5, "spectrogram: " + strip.get("reason", "unavailable"), transform=ax.transAxes, color="#aaa", ha="center")
            return
        ax.imshow(strip["data"].T, origin="lower", aspect="auto", cmap="magma",
                  extent=[s0, s0 + strip["data"].shape[0] / strip["fps"], 0, strip["data"].shape[1]])
        ed = strip["edges_hz"]
        ticks = sorted({int(np.argmin(np.abs(np.asarray(ed) - q))) for q in (100, 300, 1000, 3000, 10000)})
        ax.set_yticks(ticks)
        ax.set_yticklabels([f"{ed[i]:.0f} Hz" for i in ticks], fontsize=6)
        ax.axvline(entry, color="#fff", linewidth=1.4)
        for t in d["beats"]:
            if s0 <= t <= s1:
                ax.axvline(t, color="#fff", alpha=0.25, linewidth=0.5)
        ax.set_xlim(s0, s1)
        ax.set_title(f"last {SPEC_BARS} bars before the switch (+1 beat), 64 bands, 100 frames/s", color="#ccc", fontsize=8, loc="left")

    k = d["kicks"]
    head = title or "intro review"
    sub = (f"switch {entry:.2f} s | kicks {k['of'] - k['flagged']}/{k['of']} within {KICK_TOL_S * 1e3:.0f} ms of the line "
           f"({k['source']}) | clip ticks {len(d['clipping']['ticks'])} (> {CLIP_DBTP:g} dBTP) | vocal lane: {d['vocal']['source']} "
           f"| phrases from {d['phrases']['source']}")
    lanes = [("fx", 0.55, fx_lane), ("vocal", 0.3, vocal_lane_draw), ("corr", 0.6, corr_lane), ("original", 1.3, orig_lane)]
    geom: list[dict] = []

    def after_layout(fig, axes):
        per = 2 + len(lanes)
        w, h = fig.get_size_inches() * dpi
        box = lambda ax: ax.get_position()                                      # noqa: E731
        rows = [(0.0, d["duration_s"], axes[0], axes[per - 1]), (*d["zoom_s"], axes[per], axes[2 * per - 1]),
                (*d["spectrogram_s"], axes[2 * per + 0], axes[2 * per + 0])]
        for t0, t1, top, bottom in rows:
            bt, bb = box(top), box(bottom)
            geom.append({"t0": float(t0), "t1": float(t1), "left_px": round(float(bt.x0 * w), 1),
                         "right_px": round(float(bt.x1 * w), 1), "top_px": round(float((1 - bt.y1) * h), 1),
                         "bottom_px": round(float((1 - bb.y0) * h), 1)})
        d["geometry"] = {"width_px": int(round(w)), "height_px": int(round(h)), "panels": geom,
                         "note": "panels: full preview, zoom, spectrogram; top/bottom span the waveform and its lanes"}

    path = render_png(wf, out_path, beats=d["beats"], zooms=[tuple(d["zoom_s"])], title=head + "\n" + sub, scale=scale,
                      overlay=overlay, lanes=lanes, bottom_panels=[(1.4, spectro)], dpi=dpi, after_layout=after_layout)
    d["png"] = str(path)
    return d


def render_edit_review(edit, report: dict, out_path, *, source=None, **kw) -> dict:
    """``render_review_png`` for an ``intro_qa.Edit`` and a build report: the edit supplies the audio, beats, tempo, switch
    and loop seams; ``report`` may add ``fx_timeline``, ``intro_bars`` and the analysis keys. ``source`` defaults to the edit's own."""
    rep = {"entry_s": edit.entry_s, "beats": list(edit.beats), "bpm": edit.bpm,
           "seams_s": [s for s in edit.splices_s if abs(s - edit.entry_s) > 1e-3], **{k: v for k, v in report.items()
                                                                                   if k in ("fx_timeline", "intro_bars", "source_t0_s", "switch_src_s", "first_vocal_s", "first_chorus_s")}}
    return render_review_png(edit.audio, edit.rate, rep, out_path, source=edit.source if source is None else source, **kw)
