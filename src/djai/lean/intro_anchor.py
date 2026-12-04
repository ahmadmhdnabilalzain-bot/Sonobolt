"""Intros v2, PR-1: where the song enters (the anchor). Plan: docs/products/INTROS-V2.md rules 1-6 and 7.5.

Pure functions on arrays. No audio is written and no stems are separated here; the caller passes the mix, the drum
and vocal stems (mono or stereo), the tracker downbeats and the genre record. PR-2 (loop, splices, FX) reads the
``plan`` dict that ``plan_anchor`` returns.

Constants carry a source tag: [owner] the owner's recipe (DJAI-371/380), [train] an existing constant in the analysis
modules, [#311] a policy taken from the archived PR #311, [mine] a starting value with no data behind it. Nothing is
tuned on real songs yet; every [mine] value is a heuristic threshold, not a probability, and the first real numbers
come from ``intros plan`` on the benchmark songs (PR-0) and the private set.

Reused, not copied (DJAI-368): ``analysis.audit.first_audible_s``, ``analysis.attack.attack_times``,
``analysis.gridaudit.band_flux``/``KICK_BAND`` and ``analysis.onset_odf`` (hit counts), ``analysis.tempo_map.
tempo_change_flags``, ``mashup.analyse`` (per-bar drum level) and ``mashup.vocal_activity``, ``intro.vocal_pickup``,
``analysis.bpm_window.priors`` (genre margin floor).
"""
from __future__ import annotations

import numpy as np

from .analysis import attack, gridaudit, onset_odf
from .analysis.audit import first_audible_s
from .analysis.bpm_window import priors
from .analysis.tempo_map import tempo_change_flags
from .ears.common import to_mono
from .intro import vocal_pickup
from .mashup import ACTIVITY_WIN_S, SILENT_DB, analyse, vocal_activity

CLEAN_TOL_S = 0.150            # [owner] |first audible - B0| <= this: clean start
PICKUP_BAR_FRACTION = 0.5      # [#311 PICKUP_BAR_FRACTION] longest pickup, in bars; longer is a lead_in
GROOVE_RATIO = 0.4             # [owner; amplitude (RMS) ratio, -7.96 dB, DJAI-380] bar drum RMS / median bar drum RMS
GROOVE_MIN_KICKS = 2           # [#311 GROOVE_MIN_KICKS] kick-band hits in a bar
GROOVE_MIN_ONSETS = 4          # [mine] or this many drum-stem onsets in a bar
GROOVE_RUN_BARS = 2            # [mine] bars b and b+1 must both qualify: one impact is not the anchor
GRID_STD_MS = 5.0              # [owner] downbeat-interval std over a window must be under this
GRID_CHECK_BARS = 8            # [owner] bars after the anchor that are checked
DOWNBEAT_SEARCH_MS = 60.0      # [mine] how far from a tracker downbeat a drum hit still counts as that downbeat's hit
GRID_MISSING_FRAC = 0.12       # [mine] share of window downbeats that may lack a drum attack (1 of 9)
GRID_RETRY_SHIFTS = 3          # [mine] when the first window fails, try it shifted by 1..3 bars before refusing
FILE_START_LEAD_S = 0.010      # [mine] full-intro output starts this long before the first audible sample
FULL_INTRO_FADE_S = 0.006      # [#311 DJAI-322] fade-in the exporter applies; ends before the first transient
DJ_INTRO_BARS = 8              # [owner] bars from the anchor that are inspected
DJ_INTRO_DRUM_RATIO = 0.5      # [owner] every one of those bars has drum RMS >= this x the median
DJ_INTRO_VOCAL_SHARE = 0.05    # [mine] vocal-active share of those bars below this (owner's unit not stated)
MAX_INTRO_S = 40.0             # [mine] a 16-bar intro longer than this becomes 8 bars
LONG_FAMILIES = ("house", "techno", "edm", "dnb", "dubstep", "amapiano")    # [owner / accepted DJAI-380] 16 bars
SHORT_FAMILIES = ("hip_hop", "pop", "reggaeton", "trap", "rnb", "rock", "metal", "ballad", "latin",
                  "afrobeats", "arabic")                                    # 8 bars


# --------------------------------------------------------------------------------------- rule 2: start class
def start_class(first_audible: float, b0: float, bar_s: float) -> str:
    """``clean``, ``pickup``, ``lead_in`` or ``grid_after_audio`` (the last is a refusal: the grid starts after
    the music does, which cannot be right)."""
    gap = b0 - first_audible
    if abs(gap) <= CLEAN_TOL_S:
        return "clean"
    if gap < 0:
        return "grid_after_audio"
    return "pickup" if gap <= PICKUP_BAR_FRACTION * bar_s else "lead_in"


# --------------------------------------------------------------------------------------- rule 3: grid check
def grid_window_check(attack_downbeats_s, *, max_missing: int | None = None) -> dict:
    """Std (ms) of the per-bar intervals between attack-placed downbeats over one window. Beat This times are
    quantised to 20 ms (``beat_grid.QUANTISATION_MS``), so the input must be attack times, never raw tracker
    downbeats; NaN marks a downbeat with no usable drum attack (a fill, a drop-out, a soft kick).

    A NaN keeps its place in the sequence: the interval between two valid downbeats ``k`` bars apart is divided by
    ``k``, so a gap never inflates the std. Up to ``max_missing`` NaNs are tolerated (default
    ``floor(GRID_MISSING_FRAC * n)``: 1 of 9 downbeats, none of 5) and at least 3 downbeats must be valid.
    ``ok`` needs that and std < ``GRID_STD_MS``. Pass ``max_missing=len(window)`` to measure without gating."""
    t = np.asarray(attack_downbeats_s, float)
    n = int(len(t))
    valid = np.flatnonzero(~np.isnan(t))
    allowed = int(GRID_MISSING_FRAC * n) if max_missing is None else int(max_missing)
    out = {"n": n, "n_valid": int(len(valid)), "std_ms": None, "limit_ms": GRID_STD_MS, "ok": False, "reason": None}
    if len(valid) < 3:
        out["reason"] = "fewer than 3 downbeats" if n < 3 else "fewer than 3 downbeats with a usable attack"
        return out
    per_bar = np.diff(t[valid]) / np.diff(valid)
    out["std_ms"] = round(float(np.std(per_bar)) * 1000, 3)
    if n - len(valid) > allowed:
        out["reason"] = f"{n - len(valid)} downbeats without a usable attack (at most {allowed})"
    else:
        out["ok"] = out["std_ms"] < GRID_STD_MS
        out["reason"] = "ok" if out["ok"] else "live_drift"
    return out


def attack_downbeats(drums: np.ndarray, rate: int, downbeats) -> np.ndarray:
    """Tracker downbeats moved onto the 10 % attack rise of the drum stem. The search is wider than the beat
    placement's +-15 ms (``DOWNBEAT_SEARCH_MS``) on purpose: a hit that is late or early by more than that is
    drift, and it must show up in the std with its real offset, not be dropped as "no attack" (a drifting drummer
    would then pass through the missing-attack tolerance). NaN only where there is no drum hit near the downbeat
    (a fill or a drop-out)."""
    return attack.attack_times(drums, rate, np.asarray(downbeats, float), search_ms=DOWNBEAT_SEARCH_MS)


# --------------------------------------------------------------------------------------- rule 4: B_groove
def hit_counts(drums: np.ndarray, rate: int, b0: float, bar_s: float, n_bars: int) -> tuple[np.ndarray, np.ndarray]:
    """``(kick_hits, drum_onsets)`` per bar from ``b0`` on a rigid grid: kick-band (20-150 Hz) onset peaks and
    all-band onset peaks of the drum stem."""
    y, r = gridaudit.to_analysis_rate(drums, rate)
    kick_fn, kick_fps = gridaudit.band_flux(y, r, gridaudit.KICK_BAND)
    all_fn, all_fps = onset_odf.odf(y, r, "flux")
    counts = []
    for fn, fps in ((kick_fn, kick_fps), (all_fn, all_fps)):
        idx, _ = onset_odf.peaks(fn, fps)
        bars = np.floor((onset_odf.peak_times(idx, fps) - b0) / bar_s).astype(int)
        counts.append(np.bincount(bars[(bars >= 0) & (bars < n_bars)], minlength=n_bars))
    kick, ons = counts
    return kick, ons


def bar_rms(drums_db: np.ndarray) -> np.ndarray:
    """Per-bar RMS amplitude from ``mashup.analyse`` ``drums_db`` (mean-square dB, so 10^(dB/20))."""
    return 10.0 ** (np.asarray(drums_db, float) / 20.0)


def groove_bar(drums_db, kick_hits, drum_onsets, *, b0_bar: int = 0) -> dict:
    """First bar ``b >= b0_bar`` such that bars ``b`` and ``b+1`` both have drum RMS >= 0.4 x the median bar drum
    RMS (amplitude ratio) and support (>= 2 kick-band hits or >= 4 drum onsets). ``{"bar": None, ...}`` when
    none qualifies."""
    rms = bar_rms(drums_db)
    med = float(np.median(rms)) if len(rms) else 0.0
    ok = (rms >= GROOVE_RATIO * med) & (rms > 10 ** (SILENT_DB / 20) * 2) & (
        (np.asarray(kick_hits) >= GROOVE_MIN_KICKS) | (np.asarray(drum_onsets) >= GROOVE_MIN_ONSETS))
    bar = None
    for b in range(max(0, b0_bar), len(ok) - GROOVE_RUN_BARS + 1):
        if ok[b:b + GROOVE_RUN_BARS].all():
            bar = b
            break
    return {"bar": bar, "median_rms": med, "threshold_rms": GROOVE_RATIO * med, "qualifying": ok.tolist()}


# --------------------------------------------------------------------------------------- 7.5: already a DJ intro
def has_dj_intro(drums_db, vocal_active, rate_frames_s: float, *, anchor_bar: int, bar_s: float) -> dict:
    """True when the first 8 bars from the anchor all have drum RMS >= 0.5 x the median bar drum RMS and fewer
    than 5 % of their 50 ms frames are vocal-active (``mashup.vocal_activity``). [owner rule; the vocal unit is
    [mine]]. ``vocal_active`` is the bool per frame of ``rate_frames_s`` seconds (0.05)."""
    rms = bar_rms(drums_db)
    seg = rms[anchor_bar:anchor_bar + DJ_INTRO_BARS]
    if len(seg) < DJ_INTRO_BARS or not len(rms):
        return {"has_dj_intro": False, "reason": "fewer than 8 bars after the anchor", "vocal_share": None}
    a = int(round(anchor_bar * bar_s / rate_frames_s))
    b = int(round((anchor_bar + DJ_INTRO_BARS) * bar_s / rate_frames_s))
    va = np.asarray(vocal_active, bool)[a:b]
    share = float(va.mean()) if len(va) else 0.0
    drums_ok = bool((seg >= DJ_INTRO_DRUM_RATIO * float(np.median(rms))).all())
    return {"has_dj_intro": drums_ok and share < DJ_INTRO_VOCAL_SHARE, "drums_every_bar": drums_ok,
            "vocal_share": round(share, 4), "reason": "ok"}


# --------------------------------------------------------------------------------------- rule 6: length
def intro_bars_for(family: str | None, margin: float | None, bpm: float) -> dict:
    """``{"bars": 8|16, "reason"}``. 16 for house/techno/edm/dnb/dubstep/amapiano when the genre margin is at least
    the floor (0.15, ``bpm_priors.json``); 8 for every other family, an unknown family, a low margin, or when 16
    bars would run past 40 s (BPM < 96)."""
    floor = priors()["genre_margin_floor"]
    if family not in LONG_FAMILIES + SHORT_FAMILIES:
        return {"bars": 8, "reason": "unknown family"}
    if margin is None or margin < floor:
        return {"bars": 8, "reason": f"genre margin under {floor}"}
    if family in SHORT_FAMILIES:
        return {"bars": 8, "reason": f"family {family}"}
    if 16 * 4 * 60.0 / bpm > MAX_INTRO_S:
        return {"bars": 8, "reason": f"16 bars at {bpm:.0f} BPM exceed {MAX_INTRO_S:g} s"}
    return {"bars": 16, "reason": f"family {family}"}


# --------------------------------------------------------------------------------------- the plan
def _pickup_before(vocals: np.ndarray, rate: int, t_s: float, bar_s: float) -> float:
    """Seconds of vocal pickup running up to ``t_s`` within the last half bar (``intro.vocal_pickup``; the song's
    own vocal floor = its 50 ms p95 - 15 dB, as ``mashup.vocal_activity``)."""
    v = np.asarray(vocals, np.float32)
    v = v if v.ndim == 2 else v[:, None]
    m = to_mono(v)
    win = int(ACTIVITY_WIN_S * rate)
    n = len(m) // win
    if n == 0:
        return 0.0
    db = 10 * np.log10(np.mean(m[:n * win].astype(np.float64).reshape(n, win) ** 2, axis=1) + 1e-12)
    ref = np.percentile(db[db > -90], 95) if np.any(db > -90) else -90.0
    floor = max(ref - 15.0, -45.0)
    frames = vocal_pickup(v, int(round(t_s * rate)), int(round(bar_s * rate)), rate, floor)
    return frames / rate


def plan_anchor(mix: np.ndarray, drums: np.ndarray, vocals: np.ndarray, rate: int, downbeats, *,
                family: str | None = None, margin: float | None = None, beats=None,
                grid_mode: str | None = None, full_intro: bool = False) -> dict:
    """Everything PR-2 needs to know about where this song enters, or the reason it is refused.

    ``downbeats``: Beat This downbeats of the mix (20 ms quantised; made on a hot-start-padded file by
    ``grid.estimate_beats``). ``beats`` (optional): all tracker beats, for ``tempo_change_flags``;
    ``grid_mode`` (optional): ``beat_grid.decide`` mode, ``dynamic`` flags ``live_drift``.
    Club edit (default): the song is entered at ``entry_s`` = the attack of ``B_groove``; a ``pickup`` span or a
    vocal pickup before ``B_groove`` goes in ``pickup_s`` for PR-2 to overlay on the last intro bar. Full intro:
    no loop; the output starts ``FILE_START_LEAD_S`` before the first audible sample.
    Refusals: ``status`` is ``refused`` with ``reason`` in silent_file, no_downbeats, grid_after_audio, no_groove,
    live_drift, tempo_change, has_dj_intro."""
    out: dict = {"status": "refused", "reason": None, "mode": "full" if full_intro else "club",
                 "method": "rules 1-6 and 7.5 of docs/products/INTROS-V2.md; thresholds are starting values, "
                           "not probabilities, not tuned on real songs", "flags": []}
    t_aud = first_audible_s(mix, rate)
    out["first_audible_s"] = t_aud
    if t_aud is None:
        out["reason"] = "silent_file"
        return out
    db = np.sort(np.asarray(downbeats, float))
    if len(db) < 4:
        out["reason"] = "no_downbeats"
        return out
    bar_s = float(np.median(np.diff(db)))
    att = attack_downbeats(drums, rate, db)
    ok0 = not np.isnan(att[0])
    b0 = float(att[0]) if ok0 else float(db[0])
    if not ok0:
        out["flags"].append("b0_unrefined")
    out.update(b0_s=b0, bar_s=bar_s, bpm=round(240.0 / bar_s, 3))
    cls = start_class(t_aud, b0, bar_s)
    out["start_class"] = cls
    if full_intro:                                    # rule 5: no loop, no splice, no FX; the song is untouched
        out.update(status="ok", reason=None, entry_s=max(0.0, t_aud - FILE_START_LEAD_S), loop=False,
                   fade_in_s=FULL_INTRO_FADE_S)
        return out
    if cls == "grid_after_audio":
        out["reason"] = cls
        return out

    n_bars = int((len(to_mono(drums)) / rate - b0) // bar_s)
    track = analyse("drums", {"drums": drums}, rate, 240.0 / bar_s, downbeat_s=b0)
    kick, ons = hit_counts(drums, rate, b0, bar_s, len(track.drums_db))
    g = groove_bar(track.drums_db, kick, ons)
    out["n_bars"] = n_bars
    if g["bar"] is None:
        out["reason"] = "no_groove"
        return out
    bg = g["bar"]
    out.update(b_groove_bar=bg, b_groove_s=b0 + bg * bar_s, groove_median_rms=g["median_rms"])
    k = int(round((out["b_groove_s"] - db[0]) / bar_s))          # tracker downbeat index of the groove bar
    chk, shift = None, 0
    for shift in range(GRID_RETRY_SHIFTS + 1):
        window = att[max(0, k) + shift:max(0, k) + shift + GRID_CHECK_BARS + 1]
        if len(window) < GRID_CHECK_BARS + 1 and shift:
            break
        res = grid_window_check(window)
        chk = chk or res                                 # the report shows the first window if none passes
        if res["ok"]:
            chk = res
            break
    out["grid_check"] = {"first_8_bars": chk, "window_shift_bars": shift if chk["ok"] else None,
                         "whole_song": grid_window_check(att, max_missing=len(att))}
    drift = []
    if not chk["ok"]:
        drift.append("live_drift")
    if grid_mode == "dynamic":
        drift.append("live_drift")
    if beats is not None:
        ev = tempo_change_flags(beats)["events"]
        lo, hi = out["b_groove_s"], out["b_groove_s"] + GRID_CHECK_BARS * bar_s
        if any(lo <= e["at_s"] <= hi for e in ev):
            drift.append("tempo_change")
    if drift:
        out["flags"].extend(sorted(set(drift)))
        out["reason"] = drift[0]                       # PR-2 may still rescue this by moving the loop window (rule 3)
        return out

    va = vocal_activity(to_mono(vocals), rate)
    dj = has_dj_intro(track.drums_db, va, ACTIVITY_WIN_S, anchor_bar=bg, bar_s=bar_s)
    out["has_dj_intro"] = dj
    if dj["has_dj_intro"]:
        out["reason"] = "has_dj_intro"
        return out
    out["intro"] = intro_bars_for(family, margin, 240.0 / bar_s)
    pickup = None
    if cls == "pickup" and bg == 0:
        pickup = (t_aud, b0)                           # the source mix [first audible, B0), unmodified
    elif bg > 0:                                       # skit/pad skipped; only a vocal pickup before B_groove stays
        p = _pickup_before(vocals, rate, out["b_groove_s"], bar_s)
        if p > 0:
            pickup = (out["b_groove_s"] - p, out["b_groove_s"])
    out.update(status="ok", reason=None, entry_s=out["b_groove_s"], loop=True, pickup_s=pickup,
               skipped_s=(0.0, out["b_groove_s"]))
    return out


# --------------------------------------------------------------------------------------- `intros plan` (no audio out)
def plan_song(song, stems_dir, *, family: str | None = None, margin: float | None = None,
              full_intro: bool = False) -> dict:
    """Run the anchor on one file: mix from ``song``, ``drums.*`` and ``vocals.*`` from ``stems_dir``, downbeats from
    Beat This (``grid.estimate_beats``, hot-start padded). Reads audio, writes none."""
    from pathlib import Path

    from . import audio_io, grid
    song, stems_dir = Path(song), Path(stems_dir)
    mix = audio_io.load(song)
    stems = {}
    for name in ("drums", "vocals"):
        found = sorted(stems_dir.glob(f"{name}.*"))
        if not found:
            return {"song": song.name, "status": "refused", "reason": "no_stems"}
        x = audio_io.load(found[0])
        stems[name] = x[:len(mix)] if len(x) >= len(mix) else np.concatenate(
            (x, np.zeros((len(mix) - len(x), 2), np.float32)))
    beats, downbeats = grid.estimate_beats(str(song))
    out = plan_anchor(mix, stems["drums"], stems["vocals"], audio_io.SAMPLE_RATE, downbeats, family=family,
                      margin=margin, beats=beats, full_intro=full_intro)
    out["song"] = song.name
    return out


def format_plan(p: dict) -> str:
    """One line per song: start class, B0, B_groove, N and the grid check. Numbers only; no claim about sound."""
    if p.get("status") != "ok":
        return f"{p.get('song', '?')}: REFUSED {p.get('reason')}"
    if p["mode"] == "full":
        return f"{p['song']}: full intro, starts {p['entry_s']:.3f} s, no loop"
    g = p["grid_check"]["first_8_bars"]
    return (f"{p['song']}: {p['start_class']}  B0 {p['b0_s']:.3f} s  B_groove bar {p['b_groove_bar']} "
            f"({p['b_groove_s']:.3f} s)  N {p['intro']['bars']}  grid std {g['std_ms']} ms "
            f"({'pass' if g['ok'] else 'FAIL'})")
