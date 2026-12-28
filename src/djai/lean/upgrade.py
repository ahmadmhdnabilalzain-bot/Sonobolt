"""Analysis v2 (DJAI-062): tempo-curve grid + voted beat 1 + phrases + hot cues +
3-band waveform + self-checks, written NEXT TO the v1 record.

``upgrade_analysis(work_dir)`` reads what ``analyze`` already cached in a track
work dir (``analysis.json``, ``beats.json``, ``asr_mvsep.json``/``asr.json``,
``stems/mvsep/*.wav`` or HTDemucs stems) and writes

* ``analysis_v2.json`` -- the v1 schema (``source``, ``stems``, ``grid``,
  ``grid_drum_snap``, ``lyrics``, ``bars``, ``chorus``, ``lyric_coverage``,
  ``first_vocal_bar``, ``vocal_entry``, ``limits``) recomputed on the v2 grid,
  plus ``grid_v2`` (method, tempo curve, bar confidence, phase vote, local
  phase), ``bar_offset_vs_v1`` / ``bar_map_v1_to_v2``, ``phrases``,
  ``hot_cues``, ``key``, ``waveform`` (path), ``grid_marks`` (``not_sure`` sentences, ``live_tempo``) and ``qa``
  (self-check flags);
* ``waveform_v2.json`` -- ``waveform.to_json`` with beats, bars, phrases, cues.

``upgrade_analysis`` never touches ``analysis.json``; ``promote_v2`` (or
``--promote``) then makes v2 canonical: ``analysis.json`` is backed up to
``analysis_v1.json`` and replaced by the v2 record, and ``structure.json`` bars
are remapped (backup ``structure_v1.json``). After promotion the v1 input is
read from ``analysis_v1.json`` (``read_v1``).

Grid steps: ``build_grid`` (Beat This! final0) -> ``refine_grid`` (tempo curve,
optional second tracker ``small0`` and drum-stem onsets) -> whole-grid shift
to the drum transients (``analyze.snap_grid_to_drums`` rule, without its kick
half-bar override) -> bar phase from ``downbeat.decide_phase`` (weighted vote).

Bar numbering: v2 bar ``k`` starts ``bar_offset_vs_v1["beats"]`` beats after
v1 bar ``k + bar_offset_vs_v1["bars"]``; ``bar_map_v1_to_v2[b]`` is the v2 bar
that contains v1 bar ``b``'s downbeat (``remap_bar_v1_to_v2``). With a beat
offset of 0 the map is a constant shift (normally 0).
"""
from __future__ import annotations

import argparse
import json
import logging
import os
from pathlib import Path

import numpy as np

from . import SAMPLE_RATE
from . import downbeat as D
from . import grid_view
from . import waveform as W
from .analysis import beat_grid as BG
from .analysis import attack as AT
from .analysis import downbeat_evidence as DE
from .analysis import gridaudit as GQ
from .analysis import phase_hist, tempo_acf
from .audio_io import load
from .grid import (SHIFT_MIN_BEATS, SHIFT_MIN_MARGIN, confirmed_phase_shifts, rebar)
from .grid import (Grid, assign_to_beats, bar_confidence, build_grid, drum_onsets, estimate_beats,
                   phase_segments, refine_grid, _nearest)
from .lyrics import bar_tokens
from .lyrics_ref import reference_lines
from .phrases import bar_db, label_phrases, phrase_cues
from .sections import NO_VOCAL_ENTRY, bar_features, first_vocal_bar, mix_points
from .setplan import estimate_key
from .structure.alignment import align_lines
from .structure.bars import snap_start
from .structure.features import _resolve, _stem_paths

log = logging.getLogger("djai.lean.upgrade")     # not __name__: under python -m that is __main__

QA_LIMITS = {
    "tracker_drift_ms": 20.0,      # Beat This detections vs grid, 16-bar window median
    "drum_drift_ms": 15.0,         # strong drum onsets vs grid, 16-bar window median
    "off_grid_share": 0.30,        # strong drum onsets > 0.08 beat off the 16th-note grid
    "low_confidence_share": 0.10,  # bars with confidence < 0.5
    "half_time_ratio": 0.80,       # drum flux on the "and" vs on the beat (BPM < 90)
    "pickup_beats": 0.55,          # a section's first word may start this early (structure.py)
    "lyric_cue_gain": 3,           # flag when another phase puts >= 3 more first words on beat 1
}


def snap_offset(grid: Grid, drums: np.ndarray, rate: int) -> tuple[Grid, dict]:
    """Whole-grid shift to the median offset of the strongest drum hits within
    +-80 ms (same rule as ``analyze.snap_grid_to_drums``, without the kick
    half-bar override -- the phase vote replaces it)."""
    import librosa      # deferred: librosa is heavy, only the drum-snap path needs it

    sr = 22050
    d = librosa.resample(drums.mean(axis=1), orig_sr=rate, target_sr=sr)
    env = librosa.onset.onset_strength(y=d, sr=sr, hop_length=110)
    times = np.arange(len(env)) * 110 / sr
    thr = np.percentile(env, 90)
    offs = []
    for t in grid.beats:
        lo, hi = np.searchsorted(times, t - 0.08), np.searchsorted(times, t + 0.08)
        if hi - lo >= 5 and env[lo:hi].max() >= thr:
            offs.append(times[lo + int(np.argmax(env[lo:hi]))] - t)
    info = {"drum_hits": len(offs), "applied": False}
    if len(offs) >= 50:
        off = float(np.median(offs))
        spread = float(np.subtract(*np.percentile(offs, [75, 25])))
        info.update(offset_ms=off * 1000, iqr_ms=spread * 1000)
        if spread < 0.02 and abs(off) <= 0.05:
            grid.beats = np.clip(grid.beats + off, 0, grid.duration)
            info["applied"] = True
    return grid, info


# --- v1 <-> v2 bar numbering ------------------------------------------------------------

def bar_offset_vs_v1(v1: Grid, v2: Grid) -> dict:
    """Offset of v2 downbeats against v1 downbeats: ``beats`` in (-bpb/2, bpb/2]
    (v2 beat 1 = v1 beat ``1 + beats``) and ``bars`` (v2 bar k starts in / at
    v1 bar k + bars)."""
    bpb = v2.beats_per_bar
    if v1.beats_per_bar != bpb:
        return {"beats": None, "bars": None, "note": f"meter differs (v1 {v1.beats_per_bar}, v2 {bpb})"}
    j, d = _nearest(v2.beats, v1.bars)
    per = np.gradient(v2.beats)
    ok = d < 0.25 * per[j]
    if not ok.any():
        return {"beats": None, "bars": None, "note": "no v1 downbeat near a v2 beat"}
    v1_phase = int(np.bincount(j[ok] % bpb, minlength=bpb).argmax())
    off = (v2.bar_beat_index - v1_phase) % bpb
    if off > bpb // 2:
        off -= bpb
    # v1 downbeat at or before v2 bar 0's downbeat, ``off`` beats earlier
    j0 = v2.bar_beat_index - off
    t_ref = v2.beats[j0] if 0 <= j0 < len(v2.beats) else v2.bars[0] - off * 60 / v2.bpm
    m = int(np.argmin(np.abs(v1.bars - t_ref)))
    v1_period = float(np.median(np.diff(v1.bars))) if len(v1.bars) > 1 else v1.bar_period
    if t_ref < v1.bars[0] - 0.5 * v1_period:          # before v1 bar 0: negative bar index
        m = -int(round((v1.bars[0] - t_ref) / v1_period))
    return {"beats": int(off), "bars": int(m), "v1_phase_in_v2_beats": v1_phase,
            "agreement": round(float(np.mean(j[ok] % bpb == v1_phase)), 3),
            "meaning": "v2 bar k starts `beats` beats after v1 bar k+`bars`"}


def remap_bar_v1_to_v2(v1: Grid, v2: Grid, bar_v1: int, mode: str = "contains") -> int:
    """v2 bar for a v1 bar number: ``contains`` = the v2 bar in which v1 bar
    ``bar_v1``'s downbeat falls; ``nearest`` = the v2 bar starting nearest it."""
    t = v1.bar_start(bar_v1) if 0 <= bar_v1 < len(v1.bars) or v1.regular else float(v1.bars[-1])
    bars = v2.bars
    if mode == "nearest":
        return int(np.argmin(np.abs(bars - t)))
    tol = 0.25 * 60 / v2.bpm        # same downbeat with grid jitter (tempo-curve vs constant fit)
    return int(max(0, np.searchsorted(bars, t + tol, side="right") - 1))


# --- self-checks --------------------------------------------------------------------------

def _window_drift(grid_beats: np.ndarray, det: np.ndarray, bpb: int, bars: int = 16) -> dict:
    off = det - grid_beats
    ok = np.isfinite(off)
    if ok.sum() < 16:
        return {"max_ms": None}
    base = float(np.median(off[ok]))
    worst, where, n = 0.0, None, len(grid_beats)
    step = bars * bpb
    for lo in range(0, n, step // 2):
        sel = ok[lo:lo + step]
        if sel.sum() >= step // 3:
            m = float(np.median(off[lo:lo + step][sel])) - base
            if abs(m) > abs(worst):
                worst, where = m, float(grid_beats[lo])
    return {"max_ms": round(worst * 1000, 1), "at_s": round(where, 2) if where is not None else None,
            "median_offset_ms": round(base * 1000, 1)}


def qa_checks(grid: Grid, *, raw_beats: np.ndarray, strong_onsets: np.ndarray, drums: np.ndarray,
              rate: int, vote: dict, phrases: list[dict], chorus_v1_s: list | None = None,
              chorus_v2_s: list | None = None, lyric_first_words: list | None = None,
              v1_phase: int | None = None, limits: dict = QA_LIMITS) -> dict:
    """Self-check metrics and flags ``[{code, severity, detail}]`` (heuristic
    thresholds in ``QA_LIMITS``; a flag means "look here", not "wrong")."""
    flags: list[dict] = []
    m: dict = {}
    b = np.asarray(grid.beats, float)
    bpb = grid.beats_per_bar
    per = float(np.median(np.diff(b)))

    def flag(code, sev, detail):
        flags.append({"code": code, "severity": sev, "detail": detail})

    # 1. tempo drift of the grid against the tracker and the drums
    m["tracker_drift"] = _window_drift(b, assign_to_beats(b, raw_beats), bpb)
    m["drum_drift"] = _window_drift(b, assign_to_beats(b, strong_onsets, tol=0.12), bpb)
    drum_bad = m["drum_drift"]["max_ms"] is not None and abs(m["drum_drift"]["max_ms"]) > limits["drum_drift_ms"]
    for key, lim in (("tracker_drift", limits["tracker_drift_ms"]), ("drum_drift", limits["drum_drift_ms"])):
        v = m[key]["max_ms"]
        if v is not None and abs(v) > lim:
            # the drums are the judge: tracker drift alone (drums on the grid) is information
            sev = "warn" if key == "drum_drift" or drum_bad else "info"
            flag(f"{key}", sev, f"grid {v:+.0f} ms vs {key.split('_')[0]} near {m[key]['at_s']} s")
    # 2. off-grid strong drum onsets (vs the 16th-note grid: swing, triplets, flams, wrong tempo)
    if len(strong_onsets):
        q = np.arange(4) / 4
        sixteenth = np.sort((b[:-1, None] + np.diff(b)[:, None] * q[None, :]).ravel())
        inside = (strong_onsets > b[0]) & (strong_onsets < b[-1])
        j, d = _nearest(sixteenth, strong_onsets[inside])
        share = float(np.mean(d > 0.08 * per)) if inside.any() else 0.0
        m["off_grid_share"] = round(share, 3)
        if share > limits["off_grid_share"]:
            flag("off_grid_onsets", "warn",
                 f"{share:.0%} of strong drum onsets > 0.08 beat off the 16th grid (swing/triplets or grid error)")
    # 3. beat-1 vote
    m["phase_margin"] = vote.get("margin")
    m["half_bar_margin"] = vote.get("half_bar_margin")
    if vote.get("low_margin"):
        flag("beat1_low_margin", "warn", f"phase vote margin {vote.get('margin')} < {D.LOW_MARGIN}")
    m["beat1_certainty"] = vote.get("certainty")
    if vote.get("verdict") == "uncertain":
        flag("beat1_uncertain", "warn", f"beat 1 is not sure (certainty {vote.get('certainty')}); the next best is beat "
                                        f"{vote.get('runner_up')} of the tracked beats")
    secs = vote.get("sections", [])
    low = [s for s in secs if s["low_margin"]]
    if secs and len(low) / len(secs) > 0.3:
        flag("beat1_low_margin_sections", "info", f"{len(low)}/{len(secs)} 16-bar sections have a low margin")
    sus = vote.get("shift_suspects", [])
    if sus:
        runs, cur = [], [sus[0]]
        for s in sus[1:]:
            if s["start_beat"] == cur[-1]["end_beat"] and s["phase"] == cur[-1]["phase"]:
                cur.append(s)
            else:
                runs.append(cur)
                cur = [s]
        runs.append(cur)
        for r in runs:
            strong = len(r) >= 2 or r[0]["margin"] >= 0.3
            t0 = float(b[min(r[0]["start_beat"], len(b) - 1)])
            t1 = float(b[min(r[-1]["end_beat"], len(b) - 1)])
            shift = (r[0]["phase"] - vote["phase"]) % bpb
            flag("phase_shift_suspect", "warn" if strong else "info",
                 f"{t0:.1f}-{t1:.1f} s votes beat 1 {shift} beat(s) later "
                 f"(margin {min(s['margin'] for s in r):.2f}); bar length may change here")
    # 4. phrase lengths
    odd = [p for i, p in enumerate(phrases)
           if (p["end_bar"] - p["start_bar"]) % 4 and not (i == 0 or i == len(phrases) - 1)]
    m["odd_phrases"] = [f"{p['label']} {p['start_bar']}-{p['end_bar']}" for p in odd]
    if odd:
        flag("odd_phrase_lengths", "info", ", ".join(m["odd_phrases"][:6]))
    ch = [p for p in phrases if p["label"] == "Chorus"]
    bad_ch = [p for p in ch if (p["end_bar"] - p["start_bar"]) not in (8, 16)]
    if bad_ch:
        flag("chorus_length", "info", ", ".join(f"{p['start_bar']}-{p['end_bar']}" for p in bad_ch))
    # 5. half / double time
    beats_in = b[(b > 0.1) & (b < grid.duration - 0.1)]
    mids = (beats_in[:-1] + beats_in[1:]) / 2
    fb = D.band_onset(drums, rate, beats_in, 30, 5000, mode="flux", window_s=0.02)
    fm = D.band_onset(drums, rate, mids, 30, 5000, mode="flux", window_s=0.02)
    if np.median(fb) > 0:
        r_half = float(np.median(fm) / np.median(fb))
        m["half_beat_ratio"] = round(r_half, 3)
        if r_half > limits["half_time_ratio"] and grid.bpm < 90:
            flag("half_time_suspect", "info",
                 f"drums as strong on the 'and' as on the beat ({r_half:.2f}); tempo may be {2 * grid.bpm:.1f}")
        elif r_half > 1.0:
            flag("offbeat_dominant", "info",
                 f"drums stronger on the 'and' than on the beat ({r_half:.2f}): off-beat style, or grid "
                 "half a beat off -- check by ear")
        ev, od = fb[0::2], fb[1::2]
        r_alt = float(min(np.median(ev), np.median(od)) / max(np.median(ev), np.median(od), 1e-12))
        m["alternate_beat_ratio"] = round(r_alt, 3)
        if grid.bpm > 140 and r_alt < 0.5:
            flag("double_time_suspect", "warn",
                 f"every other beat weak ({r_alt:.2f}); tempo may be {grid.bpm / 2:.1f}")
    if grid.bpm < 80 or grid.bpm > 150:
        flag("tempo_range", "info", f"{grid.bpm:.1f} BPM outside 80-150: check half/double time by ear")
    # 6. grid confidence and tempo movement
    bc = np.asarray(grid.bar_confidence or [], float)
    if len(bc):
        m["low_confidence_share"] = round(float(np.mean(bc < 0.5)), 3)
        m["mean_bar_confidence"] = round(float(bc.mean()), 3)
        if m["low_confidence_share"] > limits["low_confidence_share"]:
            flag("low_bar_confidence", "warn", f"{m['low_confidence_share']:.0%} of bars below 0.5")
    if grid.tempo_bpm:
        lo, hi = np.percentile(grid.tempo_bpm, [5, 95])
        m["tempo_p5_p95"] = [round(float(lo), 2), round(float(hi), 2)]
        if hi - lo > 2.0:
            flag("tempo_changes", "info", f"tempo moves {lo:.1f}-{hi:.1f} BPM (tempo-curve grid)")
    if bpb != 4:
        flag("meter", "info", f"{bpb} beats per bar")
    # 7. lyric cue check: structure.json section first words on beat 1 (or a short pickup)?
    if lyric_first_words:
        def viol(phase):
            n = 0
            for t in lyric_first_words:
                i = int(np.searchsorted(b, t)) - 1
                if not 0 <= i < len(b) - 1:
                    continue
                x = (i + (t - b[i]) / (b[i + 1] - b[i]) - phase) % bpb
                x = x - bpb if x >= bpb - limits["pickup_beats"] else x
                n += not (-limits["pickup_beats"] - 0.05 <= x < 1.0)
            return n
        by = {p: viol(p) for p in range(bpb)}
        cur = grid.bar_beat_index % bpb
        best = min(by, key=lambda p: (by[p], p != cur))
        m["lyric_cues"] = {"first_words": len(lyric_first_words), "violations": by[cur],
                           "violations_v1_phase": by.get(v1_phase) if v1_phase is not None else None,
                           "by_phase": by, "fewest_at_beats_later": int((best - cur) % bpb)}
        if by[best] <= by[cur] - limits["lyric_cue_gain"]:
            flag("lyric_cues_prefer_other_phase", "info",
                 f"{by[cur]}/{len(lyric_first_words)} section first words off beat 1; beat 1 "
                 f"{(best - cur) % bpb} beat(s) later would leave {by[best]} (lines may start on pickups)")
    # 8. chorus positions v1 vs v2 (seconds)
    if chorus_v1_s is not None and chorus_v2_s is not None:
        moved = [round(b2 - b1, 2) for b1, b2 in zip(chorus_v1_s, chorus_v2_s) if abs(b2 - b1) > 0.6 * per]
        if len(chorus_v1_s) != len(chorus_v2_s) or moved:
            flag("chorus_moved_vs_v1", "info",
                 f"v1 {len(chorus_v1_s)} choruses at {chorus_v1_s}, v2 {len(chorus_v2_s)} at {chorus_v2_s}")
    return {"flags": flags, "metrics": m, "limits": limits,
            "status": "warn" if any(f["severity"] == "warn" for f in flags) else "ok"}


# --- main entry point -----------------------------------------------------------------------

def ensure_second_tracker(work_dir: Path, audio: Path) -> dict | None:
    """High Precision (spec 3.1, PR-2): run Beat This ``small0`` for real and cache it as
    ``beats_small0.json`` (the file ``_load_alt`` reads). A failure (the package or its weights are missing)
    returns None and the grid is built without the second tracker; the record says so."""
    out = work_dir / "beats_small0.json"
    if out.exists():
        return json.loads(out.read_text())
    try:
        b, d = estimate_beats(str(audio), checkpoint="small0")
    except Exception as exc:        # missing package, weights or audio: precision falls back, never fails the job
        log.warning("second tracker small0 not run: %s", type(exc).__name__)
        return None
    rec = {"model": "beat_this small0 (no DBN)", "beats": b.tolist(), "downbeats": d.tolist()}
    _write_json_atomic(out, rec)
    return rec


def _load_alt(work_dir: Path, alt_beats) -> dict | None:
    if isinstance(alt_beats, dict):
        return alt_beats
    cands = [Path(alt_beats)] if alt_beats else [work_dir / "beats_small0.json"]
    for c in cands:
        if c.exists():
            d = json.loads(c.read_text())
            return d.get("small0_min", d)
    return None


def _lyric_lines(work_dir: Path, words: list[dict], duration: float) -> tuple[np.ndarray, list]:
    """Reference-lyric line onsets aligned to Whisper (``structure.align_lines``
    on ``lyrics_ref.json``) plus the section first words of ``structure.json``;
    returns (all line times, section first words)."""
    first = []
    st = work_dir / "structure.json"
    if st.exists():
        first = [float(s["first_word_s"]) for s in json.loads(st.read_text()).get("sections", [])
                 if s.get("first_word_s") is not None]
    times = list(first)
    ref = work_dir / "lyrics_ref.json"
    if ref.exists() and words:
        try:
            lines, _ = align_lines(reference_lines(json.loads(ref.read_text())), words, duration)
            times += [float(ln["onset"]) for ln in lines if ln.get("source") == "asr" and ln.get("onset") is not None]
        except Exception:                              # lyric alignment is optional evidence
            pass
    return np.unique(np.round(times, 2)), first


def _v1_phase_on(v1: Grid, v2: Grid) -> int | None:
    """v1's bar phase in v2's beat numbering (None if the meter differs)."""
    if v1.beats_per_bar != v2.beats_per_bar:
        return None
    j, d = _nearest(v2.beats, v1.bars)
    ok = d < 0.25 * np.gradient(v2.beats)[j]
    return int(np.bincount(j[ok] % v2.beats_per_bar, minlength=v2.beats_per_bar).argmax()) if ok.any() else None


def _write_json_atomic(path: Path, value, compact: bool = False) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, separators=(",", ":")) if compact else json.dumps(value, indent=1))
    os.replace(tmp, path)


def upgrade_analysis(work_dir: str | Path, *, mix_path: str | Path | None = None,
                     alt_beats: str | Path | dict | None = None, waveform: bool = True,
                     png: bool = False, force: bool = False, write: bool = True,
                     rebar_shifts: bool = True, precision: str = "high",
                     evidence_weights: dict | None = None) -> dict:
    """Write ``analysis_v2.json`` (+ ``waveform_v2.json``) for one track work dir.

    ``alt_beats``: second tracker (Beat This ``small0``) as ``{"beats", "downbeats"}``
    or a JSON path (``{"small0_min": {...}}`` accepted); default
    ``work_dir/beats_small0.json`` when present. ``precision``: ``"high"`` (default, the production path) runs
    ``small0`` when no cached or given second tracker exists; ``"fast"`` never runs it (cost comparison).
    ``evidence_weights``: weights for the section-novelty and start-of-music evidence in the bar-phase vote
    (``{"novelty": w, "start_prior": w}``); default 0, so the vote is unchanged until PR-11 measures them.
    Returns the v2 record."""
    from .analyze import refine_entry      # deferred: analyze imports this module (cycle)

    if precision not in ("fast", "high"):
        raise ValueError(f"precision must be 'fast' or 'high', got {precision!r}")
    work_dir = Path(work_dir)
    out_path = work_dir / "analysis_v2.json"
    if out_path.exists() and not force:
        return json.loads(out_path.read_text())
    v1 = read_v1(work_dir)
    rate = SAMPLE_RATE
    src = _resolve(mix_path or v1["source"]["path"], work_dir)
    mix = load(src)
    duration = len(mix) / rate
    paths = _stem_paths(v1, work_dir)
    stems = {}
    for k, p in paths.items():
        x = load(p)
        if len(x) < len(mix):
            x = np.concatenate((x, np.zeros((len(mix) - len(x), 2), np.float32)))
        stems[k] = x[:len(mix)]

    raw = json.loads((work_dir / "beats.json").read_text())
    b0, d0 = np.asarray(raw["beats"], float), np.asarray(raw["downbeats"], float)
    alt = _load_alt(work_dir, alt_beats)
    if alt is None and precision == "high":
        alt = ensure_second_tracker(work_dir, src)
    alt_b = np.asarray(alt["beats"], float) if alt else None
    alt_d = np.asarray(alt["downbeats"], float) if alt else None

    # --- grid
    on_t, on_s = drum_onsets(stems["drums"], rate)
    strong = on_t[on_s >= np.percentile(on_s, 50)] if len(on_s) else on_t
    kicks, other_hits = grid_view.hit_times(stems["drums"], rate)
    level = v1.get("tempo_level")          # absent in a record from before the level was chosen
    min_bar_s = level["min_bar_s"] if level else 1.5
    g0 = build_grid(b0, d0, duration, min_bar_s=min_bar_s)
    g, rinfo = refine_grid(g0, b0, d0, alt_beats=alt_b, onsets=strong, mode="auto", min_bar_s=min_bar_s)
    rinfo.pop("bars", None)
    g, snap = snap_offset(g, stems["drums"], rate)
    # static or dynamic, by the stability table (spec 3.3); a locked static grid is re-checked, a failure
    # turns the track dynamic (curve grid, drum snap applied again)
    snap_s = snap["offset_ms"] / 1000 if snap.get("applied") else 0.0
    g, mode = BG.decide(g0, b0, d0, g, rinfo, onsets=strong, kicks=kicks, other_hits=other_hits,
                         alt_beats=alt_b, snap_offset_s=snap_s,
                        min_bar_s=min_bar_s)
    mode["stability"]["drum_offsets_8bar_ms"] = [round(x, 2) for x in
                                                 BG.drum_offsets_by_window(g.beats, strong, g.beats_per_bar)]
    # timing reports on the final grid (reported, not applied: the grid is not moved by them)
    timing_rec = qa_rec = half_rec = None
    try:
        _, timing_rec = AT.place_on_attack(stems["drums"], rate, g.beats, mode="shift" if g.regular else "per_beat")
        qa_rec = GQ.audit(mix, rate, g.beats, g.beats_per_bar)
        half_rec = BG.half_beat_check(mix, rate, g.beats)
        mode["stability"] = BG.with_beat_support(mode["stability"], qa_rec["beat_support"])
    except Exception as exc:
        log.warning("timing reports not computed: %s", type(exc).__name__)
    (work_dir / "drum_onsets.json").write_text(      # read by analysis.bpm_window and beat_grid.crosscheck
        json.dumps({"times": np.round(on_t, 4).tolist(), "strengths": np.round(on_s, 3).tolist(),
                    "offbeat": phase_hist.offbeat_check(stems["drums"], rate, g.beats),
                    "acf": {k: v for k, v in tempo_acf.windowed(mix, rate).items() if k != "windows"}}),
        encoding="utf-8")
    asr_path = next((p for p in (work_dir / "asr_mvsep.json", work_dir / "asr.json") if p.exists()), None)
    asr = json.loads(asr_path.read_text()) if asr_path else {"words": [], "model": None, "language": None,
                                                            "language_probability": None}
    lyric_lines, first_words = _lyric_lines(work_dir, asr["words"], duration)
    extra_ev: dict = {}
    novelty_rec = start_rec = None
    try:                                      # evidence only; a failure leaves the vote exactly as before
        novelty_rec = DE.novelty_from_audio(mix, rate, g.beats, g.beats_per_bar)
        start_rec = DE.start_of_music_prior(mix, rate, g.beats, g.beats_per_bar)
        extra_ev = {"novelty": novelty_rec.pop("profile"), "start_prior": start_rec.pop("profile")}
    except Exception as exc:
        log.warning("downbeat evidence not computed: %s", type(exc).__name__)
        novelty_rec = start_rec = None
    vote = D.decide_phase(g.beats, g.beats_per_bar, rate, downbeats=d0, alt_downbeats=alt_d,
                          weights={**D.WEIGHTS, **(evidence_weights or {})}, **extra_ev,
                          lyric_lines=lyric_lines,
                          drums=stems["drums"], bass=stems.get("bass"), other=stems.get("other"),
                          vocals=stems.get("vocals"), words=asr["words"], stems=stems)
    vote.pop("_arrays", None)
    prev_phase = g.bar_beat_index % g.beats_per_bar
    g.bar_beat_index = int(vote["phase"])
    vote["beat_this_phase"] = int(prev_phase)
    # bar confidence and local Beat This phase on the final beats / phase
    det = assign_to_beats(g.beats, b0)
    alt_on = assign_to_beats(g.beats, alt_b) if alt_b is not None else None
    ons_on = assign_to_beats(g.beats, strong, tol=0.12) if len(strong) else None
    j, dd = _nearest(g.beats, d0)
    per = np.gradient(g.beats)
    down_idx = j[dd < 0.25 * per[j]]
    segs = phase_segments(down_idx, len(g.beats), g.beats_per_bar)
    g.phase_segments = segs
    # mid-song bar-phase shifts confirmed by two cues -> variable bars (DJAI-064)
    dsets = [down_idx]
    if alt_d is not None and len(alt_d):
        ja, da = _nearest(g.beats, alt_d)
        dsets.append(ja[da < 0.25 * per[ja]])
    shifts = confirmed_phase_shifts(vote, segs, len(g.beats), g.beats_per_bar,
                                    down_sets=dsets) if rebar_shifts else []
    odd_bars = []
    if shifts:
        g, odd_bars = rebar(g, shifts)
    conf = bar_confidence(g, det, down_idx, segs, alt_on, ons_on)
    g.bar_confidence = [c["confidence"] for c in conf]

    # --- v1-equivalent fields on the v2 grid
    v1_grid = Grid.from_json(v1["grid"])
    harmonic = stems["vocals"] + stems["other"] + stems["bass"]
    feat = bar_features(mix, harmonic, stems["vocals"], g, rate)
    tokens = bar_tokens(asr["words"], g.bars, vocal_active=feat["vocal_active"])
    try:
        cue = first_vocal_bar(feat, tokens)
        cue, entry = refine_entry(stems["vocals"], g, cue, rate)
        sung = cue
    except (ValueError, IndexError):
        cue, entry, sung = 0, {"note": NO_VOCAL_ENTRY}, None
    try:
        chorus = mix_points(feat, tokens, sung)
    except ValueError as e:
        chorus = {"occurrences": [], "evidence": None, "error": str(e)}
    nb = feat["nbars"]
    drum_db = bar_db(stems["drums"], g.bars[:nb + 1], rate)
    phrases = label_phrases(g.bars, feat["mix_db"], feat["vocal_active"], chorus["occurrences"], cue,
                            drum_db=drum_db, bar_confidence=g.bar_confidence, chorus_info=chorus,
                            duration=duration)
    cues = phrase_cues(phrases)
    offset = bar_offset_vs_v1(v1_grid, g)
    bar_map = [remap_bar_v1_to_v2(v1_grid, g, k) for k in range(len(v1_grid.bars))]

    # --- key (cached profile when present)
    prof = work_dir / "profile.json"
    key = None
    if prof.exists():
        p = json.loads(prof.read_text())
        if p.get("key"):
            key = {"key": p["key"], "camelot": p.get("camelot"), "confidence": p.get("key_conf"),
                   "method": "profile.json (setplan.estimate_key, on OTHER+BASS)"}
    if key is None:
        k = estimate_key({"other": stems["other"], "bass": stems["bass"]}, rate)
        key = {kk: k.get(kk) for kk in ("key", "camelot", "confidence", "method")}

    def chorus_s(occ, bars):
        return [round(float(bars[o["start_bar"]]), 2) for o in occ if o["start_bar"] < len(bars)]

    qa = qa_checks(g, raw_beats=b0, strong_onsets=strong, drums=stems["drums"], rate=rate, vote=vote,
                   phrases=phrases, chorus_v1_s=chorus_s(v1["chorus"].get("occurrences", []), v1_grid.bars),
                   chorus_v2_s=chorus_s(chorus["occurrences"], g.bars), lyric_first_words=first_words,
                   v1_phase=_v1_phase_on(v1_grid, g))
    qa["phase_changed_vs_v1"] = offset.get("beats") not in (0, None)
    unsure = BG.tempo_unsure(mode)
    if unsure:
        qa["flags"].append({"code": "tempo_not_sure", "severity": "warn", "detail": unsure})
        qa["status"] = "warn"
    for sentence in BG.grid_unsure(g, kicks):
        qa["flags"].append({"code": "grid_not_sure", "severity": "warn", "detail": sentence})
        qa["status"] = "warn"
    for sh in shifts:
        t0 = float(g.beats[min(sh["start_beat"], len(g.beats) - 1)])
        t1 = float(g.beats[min(sh["end_beat"], len(g.beats) - 1)])
        qa["flags"].append({"code": "rebarred", "severity": "info",
                            "detail": f"{t0:.1f}-{t1:.1f} s re-barred to beat 1 "
                                      f"{(sh['phase'] - vote['phase']) % g.beats_per_bar} beat(s) later "
                                      f"(vote margin {sh['vote_margin']}); odd bars {odd_bars}"})

    wf_rel = None
    if waveform:
        wf = W.compute_waveform(mix, rate)
        rec = W.to_json(wf, beats=g.beats, bars=g.bars, phrases=phrases, cues=cues["hot"],
                        meta={"bpm": round(g.bpm, 3), "key": key.get("key"), "camelot": key.get("camelot")})
        W.write_json(work_dir / "waveform_v2.json", rec)
        wf_rel = "waveform_v2.json"
        if png:
            zoom = (float(g.bars[min(cue, len(g.bars) - 1)]),
                    float(g.bars[min(cue, len(g.bars) - 1)]) + 8 * g.bar_period)
            W.render_png(wf, work_dir / "waveform_v2.png", beats=g.beats, bars=g.bars, phrases=phrases,
                         cues=cues["hot"], zooms=[zoom], bar_confidence=g.bar_confidence,
                         title=f"{work_dir.name} {g.bpm:.1f} BPM {key.get('key')}")
        del wf

    record = {
        "version": 2,
        "source": {"path": v1["source"]["path"], "sha256": v1["source"].get("sha256"), "frames": len(mix),
                   "sample_rate": rate, "duration_s": duration},
        "stems": v1["stems"],
        "grid": g.to_json(),
        "grid_drum_snap": snap,
        **({"tempo_level": level} if level else {}),
        "lyrics": {"model": asr.get("model"), "language": asr.get("language"),
                   "language_probability": asr.get("language_probability"), "words": len(asr["words"])},
        "bars": {"mix_db": feat["mix_db"].round(2).tolist(),
                 "vocal_db": feat["vocal_db"].round(2).tolist(),
                 "vocal_active": feat["vocal_active"].astype(int).tolist(),
                 "tokens": [" ".join(t) for t in tokens]},
        "chorus": chorus,
        "lyric_coverage": float(np.mean([bool(t) for t, a in zip(tokens, feat["vocal_active"]) if a]))
        if feat["vocal_active"].any() else 0.0,
        "first_vocal_bar": int(cue),
        "vocal_entry": entry,
        "grid_v2": {
            "method": g.method, "bpm": round(g.bpm, 3), "beats_per_bar": g.beats_per_bar,
            "tempo_curve_bpm": g.tempo_bpm, "tempo_p5_p95": rinfo.get("tempo_range_bpm"),
            "tempo_change_beats": rinfo.get("curve_change_points"),
            "bar_confidence": g.bar_confidence, "bar_evidence": conf,
            "phase_vote": vote, "beat_this_phase_segments": segs,
            "refine": rinfo, "second_tracker": "beat_this small0" if alt else None,
            "beat_grid": mode, "precision": precision,
            "hot_start": raw.get("hot_start"), "downbeat_evidence": novelty_rec, "start_prior": start_rec,
            "timing": timing_rec, "grid_qa": qa_rec, "half_beat": half_rec,
            "high_precision": {"second_tracker": BG.HIGH_PRECISION_TRACKER if alt else None},
            "rebar": {"shifts": shifts, "odd_bars": odd_bars,
                      "rule": "phase-vote section margin >= %.2f AND Beat This downbeat segment, >= %d beats"
                              % (SHIFT_MIN_MARGIN, SHIFT_MIN_BEATS)},
        },
        "bar_offset_vs_v1": offset,
        "bar_map_v1_to_v2": bar_map,
        "phrases": phrases,
        "hot_cues": cues,
        "key": key,
        "waveform": {"path": wf_rel, "format": "djai-waveform-3band v1"} if wf_rel else None,
        # for a screen: where not to trust the grid (empty: nothing found), and whether the tempo moves
        "grid_marks": {"not_sure": [f["detail"] for f in qa["flags"]
                                    if f["code"] in ("grid_not_sure", "tempo_not_sure")],
                       "live_tempo": g.method == "tempo_curve"},
        "qa": qa,
        "limits": v1.get("limits", []) + [
            "Beat 1 is a weighted vote (Beat This downbeats, kick, bass, harmony, vocal lines, phrase "
            "changes); its margin is a heuristic agreement score, not a probability.",
            "One bar phase per song; suspected phase shifts are flagged in qa, not re-barred.",
            "Phrase labels are a level/vocal heuristic (phrases.py), not checked against annotations.",
        ],
    }
    if write:
        _write_json_atomic(out_path, record)
    return record


# --- v2 as the canonical analysis.json -------------------------------------------------------

V1_BACKUP = "analysis_v1.json"
STRUCTURE_V1_BACKUP = "structure_v1.json"


def read_v1(work_dir: str | Path) -> dict:
    """The v1 record: ``analysis_v1.json`` when present (after ``promote_v2``),
    else ``analysis.json`` (refused when that is already v2 without a backup)."""
    work_dir = Path(work_dir)
    if (work_dir / V1_BACKUP).exists():
        return json.loads((work_dir / V1_BACKUP).read_text())
    rec = json.loads((work_dir / "analysis.json").read_text())
    if int(rec.get("version", 1)) >= 2:
        raise ValueError(f"{work_dir}/analysis.json is v2 and {V1_BACKUP} is missing")
    return rec


def _remap_bar(b: int, bar_map: list[int]) -> int:
    if 0 <= b < len(bar_map):
        return int(bar_map[b])
    if not bar_map:
        return int(b)
    return int(bar_map[-1] + (b - (len(bar_map) - 1)))      # beyond the map: constant shift


def remap_structure(st: dict, v1_grid: Grid, v2_grid: Grid, bar_map: list[int],
                    offset_beats: int | None) -> dict:
    """structure.json on v1 bars -> v2 bars. Bars go through ``bar_map_v1_to_v2``;
    when the bar phase changed (``offset_beats`` != 0) lyric sections are
    re-snapped from their first-word time (``structure.snap_start``) and the
    others go to the v2 bar starting nearest their v1 start."""
    bars2 = v2_grid.bars
    bpb = v2_grid.beats_per_bar
    nb2 = len(bars2) - 1
    resnap = offset_beats not in (0, None)
    changes = []

    def start_of(sec):
        b1 = int(sec["start_bar"])
        if not resnap:
            return _remap_bar(b1, bar_map), "bar_map"
        if sec.get("first_word_s") is not None:
            return int(snap_start(float(sec["first_word_s"]), bars2, bpb)["bar"]), "resnap_first_word"
        t = v1_grid.bar_start(min(b1, len(v1_grid.bars) - 1)) if b1 >= 0 else float(v1_grid.bars[0])
        return int(np.argmin(np.abs(bars2 - t))), "nearest_downbeat"

    secs = [dict(s) for s in st.get("sections") or []]
    for i, s in enumerate(secs):
        a, how = (0, "song_start") if i == 0 and int(s["start_bar"]) == 0 else start_of(s)
        s["_v1"] = (int(s["start_bar"]), int(s["end_bar"]))
        s["start_bar"], s["_how"] = int(min(max(a, 0), nb2 - 1)), how
    for i, s in enumerate(secs):                       # contiguous: end = next start (or mapped end)
        if i + 1 < len(secs) and s["_v1"][1] >= secs[i + 1]["_v1"][0]:
            end = secs[i + 1]["start_bar"]
        else:
            end = _remap_bar(s["_v1"][1], bar_map)
        s["end_bar"] = int(min(max(end, s["start_bar"] + 1), nb2))
        s["start_s"] = float(bars2[s["start_bar"]])
        if (s["start_bar"], s["end_bar"]) != s["_v1"]:
            changes.append({"label": s.get("label"), "index": s.get("index"), "v1": list(s["_v1"]),
                            "v2": [s["start_bar"], s["end_bar"]], "how": s["_how"]})
        del s["_v1"], s["_how"]

    def same(x):
        if x is None:
            return None
        for s in secs:
            if s.get("label") == x.get("label") and s.get("index") == x.get("index"):
                return dict(s)
        return None

    out = dict(st)
    out["sections"] = secs
    out["verse1"] = same(st.get("verse1"))
    out["choruses"] = [c for c in (same(c) for c in st.get("choruses") or []) if c]
    out["mix_chorus"] = same(st.get("mix_chorus"))
    out["bars_version"] = 2
    out["remap_v1_to_v2"] = {"offset_beats": offset_beats, "resnapped": resnap, "changes": changes}
    return out


def promote_v2(work_dir: str | Path, record: dict | None = None) -> dict:
    """Make v2 canonical in a track dir: ``analysis.json`` -> ``analysis_v1.json``
    (once), v2 content -> ``analysis.json`` (v1 schema + extras, ``version: 2``),
    and ``structure.json`` -> ``structure_v1.json`` (once) with its bars remapped
    to the v2 grid. Idempotent. Returns a short report."""
    work_dir = Path(work_dir)
    if record is None:
        record = json.loads((work_dir / "analysis_v2.json").read_text())
    cur = json.loads((work_dir / "analysis.json").read_text())
    if int(cur.get("version", 1)) < 2 and not (work_dir / V1_BACKUP).exists():
        _write_json_atomic(work_dir / V1_BACKUP, cur)
    v1 = read_v1(work_dir)
    rec = dict(record)
    g1, g2 = Grid.from_json(v1["grid"]), Grid.from_json(rec["grid"])
    rec["bar_map_v1_to_v2"] = [remap_bar_v1_to_v2(g1, g2, k) for k in range(len(g1.bars))]
    if (work_dir / "analysis_v2.json").exists():        # keep the side copy's map in step
        side = json.loads((work_dir / "analysis_v2.json").read_text())
        if side.get("bar_map_v1_to_v2") != rec["bar_map_v1_to_v2"]:
            side["bar_map_v1_to_v2"] = rec["bar_map_v1_to_v2"]
            _write_json_atomic(work_dir / "analysis_v2.json", side)
    rec["canonical"] = {"analysis_version": 2, "v1_backup": V1_BACKUP,
                        "note": "analysis.json = analysis_v2.json content (upgrade.promote_v2)"}
    _write_json_atomic(work_dir / "analysis.json", rec)
    rep = {"track": work_dir.name, "offset_beats": rec.get("bar_offset_vs_v1", {}).get("beats"),
           "structure": None}
    stp = work_dir / "structure.json"
    if stp.exists():
        st = json.loads(stp.read_text())
        # v1-bar structure (or an earlier remap of it, redone from the backup); a structure
        # built on the v2 grid (bars_version 2, no remap record) is left alone
        if int(st.get("bars_version", 1)) < 2 or "remap_v1_to_v2" in st:
            bk = work_dir / STRUCTURE_V1_BACKUP
            if int(st.get("bars_version", 1)) < 2 and not bk.exists():
                _write_json_atomic(bk, st)
            st = json.loads(bk.read_text())
            new = remap_structure(st, g1, g2, rec["bar_map_v1_to_v2"], rep["offset_beats"])
            stp.write_text(json.dumps(new, indent=1, ensure_ascii=False))
            rep["structure"] = new["remap_v1_to_v2"]
        else:
            rep["structure"] = "already on v2 bars"
    return rep


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="djai.lean.upgrade", description="write analysis_v2.json per track dir")
    ap.add_argument("dirs", nargs="+", type=Path)
    ap.add_argument("--alt-beats", default=None, help="small0 beats JSON ({dir} is replaced by the dir name)")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--no-waveform", action="store_true")
    ap.add_argument("--png", action="store_true")
    ap.add_argument("--promote", action="store_true",
                    help="make v2 canonical: analysis.json -> analysis_v1.json, v2 -> analysis.json, "
                         "structure.json bars remapped (promote_v2)")
    a = ap.parse_args(argv)
    if a.promote:
        for d in a.dirs:
            print(json.dumps(promote_v2(d)), flush=True)
        return
    for d in a.dirs:
        alt = a.alt_beats.replace("{dir}", d.name) if a.alt_beats else None
        try:
            r = upgrade_analysis(d, alt_beats=alt, force=a.force, waveform=not a.no_waveform, png=a.png)
        except Exception as e:                       # report and continue with the next track
            log.error("%s ERROR %r", d.name, e)
            continue
        v = r["grid_v2"]["phase_vote"]
        print(d.name, json.dumps({"phase": v["phase"], "margin": v["margin"],
                                  "offset_vs_v1": r["bar_offset_vs_v1"].get("beats"),
                                  "qa": [f["code"] for f in r["qa"]["flags"]]}), flush=True)


if __name__ == "__main__":
    main()
