"""A listening transcript: per bar (or per N seconds) what is playing, how loud, how energetic, and what happens.

Events are found by fixed rules on the per-window numbers (``RULES``); they say where something changes, not
whether it sounds good. Class fields (what is playing, vocal in/out) need the local tagger and are left out, with the
reason named, when it is not installed.
"""
from __future__ import annotations

import numpy as np

from . import classes, measure, rhythm
from .audio import Clip, load_clip
from .words import clock, join_words, r

RULES = {
    "silence_dbfs": -60.0,            # a window with RMS below this is silent
    "break_low_drop_db": 9.0,         # low band (20-250 Hz) falls this far below the median of the previous 4 windows
    "break_extra": "and level falls 2 dB or onset rate halves",
    "drop_low_rise_db": 6.0,          # after a break, the low band comes back this far above the previous window
    "bass_in_rise_db": 9.0,           # no break before: low band jumps this far over the median of the previous 4
    "build_centroid_ratio": 1.3,      # centre of the spectrum rises by this factor across a break
    "vocal_in": 0.30,                 # vocal-family score to start a vocal span ...
    "vocal_out": 0.15,                # ... and to end it (hysteresis), held for 2 windows
    "refractory_windows": 4,          # no second bass_in this soon after a bass_in, break or drop
    "max_tag_windows": 240,
}

METHODS = {
    "windows": {
        "method": "per bar (bar starts from rhythm.analyse: librosa beats, 4 beats per bar, low-band phase vote) or "
                  "fixed seconds; each window's loudness is the mean K-weighted power of its 100 ms sub-blocks "
                  "(LUFS, ungated), band levels are summed FFT power (2048-point Hann, 23 ms hop)",
        "limits": "bar edges are only as good as the beat tracker; a wrong downbeat shifts every bar by 1-3 beats"},
    "energy": {
        "method": "0..1 score: 0.40 loudness + 0.25 low-band level + 0.20 onset density + 0.15 spectral centre, each "
                  "mapped linearly between this clip's own 5th and 95th percentile",
        "limits": "relative to this clip only: 1.0 means the loudest part of this song, not a loud song. Hand-set "
                  "weights, not fitted to listener ratings"},
    "events": {
        "method": "rules on window numbers: " + "; ".join(f"{k} = {v}" for k, v in RULES.items()),
        "limits": "a break needs a bass drop and a level or rhythm drop; it will miss breaks that keep the bass and "
                  "will call a quiet verse a break. Thresholds are first guesses, not calibrated on listener labels"},
    "playing": {
        "method": "tagger family scores on a window centred on each bar, at least 1 s and at most 10 s wide; "
                  "'present' = 0.25 or more",
        "limits": "see sound_classes; a short window gives noisy scores. Windows beyond 240 reuse the nearest tagged one"},
}


def make_windows(clip: Clip, per: str, window_s: float) -> tuple[list[dict], str, str | None]:
    """Window list [{start, end, bar}], the per actually used, and a note when it fell back."""
    dur = clip.duration
    if per == "bar":
        rh = rhythm.analyse(clip)
        bars = np.asarray(rh["bars"], float)
        if len(bars) >= 3:
            med = float(np.median(np.diff(bars)))
            edges = list(bars) + [min(dur, bars[-1] + med)]
            if dur - bars[-1] > 0.5 * med:
                edges[-1] = dur
            wins = []
            if bars[0] > 0.5 * med:
                wins.append({"start": 0.0, "end": float(bars[0]), "bar": 0})
            for i in range(len(bars)):
                end = float(min(edges[i + 1], dur))
                if end - bars[i] > 0.25 * med:
                    wins.append({"start": float(bars[i]), "end": end, "bar": i + 1})
            return wins, "bar", None
        note = rh["note"] or "No bar grid could be built"
        per_note = f"{note} Fell back to {window_s:g} s windows."
        per = "seconds"
    else:
        per_note = None
    n = max(1, int(np.ceil(dur / window_s - 1e-9)))
    return [{"start": i * window_s, "end": min(dur, (i + 1) * window_s), "bar": None} for i in range(n)], per, per_note


class _Frames:
    """Per-frame cumulative sums so any window's band powers and centroid come out in O(1)."""

    def __init__(self, clip: Clip):
        sp = measure.spectro(clip)
        self.times, hop = sp["times"], sp["hop"]
        masks = measure.band_masks(sp["freqs"])
        p = sp["power"].astype(np.float64)
        self.names = [n for n, _, _ in measure.BANDS]
        band = np.stack([p[:, masks[n]].sum(axis=1) for n in self.names], axis=1)
        lf = np.log2(np.maximum(sp["freqs"], 1.0))
        self.cum_band = np.vstack([np.zeros(len(self.names)), np.cumsum(band, axis=0)])
        self.cum_num = np.concatenate([[0.0], np.cumsum((p[:, 1:] * lf[1:]).sum(axis=1))])
        self.cum_den = np.concatenate([[0.0], np.cumsum(p[:, 1:].sum(axis=1))])
        self.hop_s = hop / clip.rate
        x = clip.mono.astype(np.float64)
        self.cum_sq = np.concatenate([[0.0], np.cumsum(x * x)])
        self.rate = clip.rate

    def span(self, a: float, b: float) -> tuple[int, int]:
        i = int(np.searchsorted(self.times, a))
        j = int(np.searchsorted(self.times, b))
        return i, max(i + 1, j)

    def window(self, a: float, b: float) -> dict:
        i, j = self.span(a, b)
        j = min(j, len(self.cum_band) - 1)
        i = min(i, j - 1)
        band = (self.cum_band[j] - self.cum_band[i]) / (j - i)
        num, den = self.cum_num[j] - self.cum_num[i], self.cum_den[j] - self.cum_den[i]
        s, e = int(a * self.rate), max(int(a * self.rate) + 1, int(b * self.rate))
        ms = (self.cum_sq[min(e, len(self.cum_sq) - 1)] - self.cum_sq[min(s, len(self.cum_sq) - 1)]) / max(e - s, 1)
        return {"band_power": band, "centre_hz": float(2 ** (num / den)) if den > 1e-30 else None,
                "rms_dbfs": float(10 * np.log10(max(ms, 1e-18)))}


def _norm(v: np.ndarray) -> np.ndarray:
    lo, hi = np.percentile(v, 5), np.percentile(v, 95)
    return np.full_like(v, 0.5) if hi - lo < 1e-9 else np.clip((v - lo) / (hi - lo), 0.0, 1.0)


def _onset_times(clip: Clip) -> np.ndarray:
    import librosa     # deferred: librosa is heavy
    env = rhythm.onset_envelope(clip)
    frames = librosa.onset.onset_detect(onset_envelope=env, sr=rhythm.RATE, hop_length=rhythm.HOP, backtrack=False)
    return librosa.frames_to_time(frames, sr=rhythm.RATE, hop_length=rhythm.HOP)


def window_table(clip: Clip, wins: list[dict]) -> dict:
    """Numbers per window (arrays), no tagger."""
    fr = _Frames(clip)
    loud = measure.loudness_track(clip)
    onsets = _onset_times(clip)
    n = len(wins)
    lufs = np.full(n, np.nan)
    low = np.zeros(n)
    centre = np.full(n, np.nan)
    rms = np.zeros(n)
    dens = np.zeros(n)
    bands = []
    for k, w in enumerate(wins):
        a, b = w["start"], w["end"]
        info = fr.window(a, b)
        v = loud.over(a, b)
        lufs[k] = v if v is not None else np.nan
        bp = info["band_power"]
        low[k] = 10 * np.log10(max(bp[0] + bp[1], 1e-18))
        centre[k] = info["centre_hz"] if info["centre_hz"] else np.nan
        rms[k] = info["rms_dbfs"]
        dens[k] = float(((onsets >= a) & (onsets < b)).sum() / max(b - a, 1e-3))
        total = max(float(bp.sum()), 1e-30)
        bands.append(10 * np.log10(np.maximum(bp, 1e-30) / total))
    lufs_f = np.where(np.isfinite(lufs), lufs, -70.0)
    centre_f = np.where(np.isfinite(centre), centre, np.nanmedian(centre) if np.isfinite(centre).any() else 1000.0)
    energy = (0.40 * _norm(lufs_f) + 0.25 * _norm(low) + 0.20 * _norm(dens) + 0.15 * _norm(np.log2(centre_f)))
    return {"lufs": lufs, "low_end_db": low, "centre_hz": centre, "rms_dbfs": rms, "onsets_per_s": dens,
            "energy": energy, "band_share_db": np.array(bands), "band_names": fr.names}


def find_events(wins: list[dict], t: dict, vocal: np.ndarray | None, per: str) -> list[dict]:
    low, lufs, dens, centre = t["low_end_db"], t["lufs"], t["onsets_per_s"], t["centre_hz"]
    n = len(wins)
    ev: list[dict] = []

    def add(i, kind, detail, **evidence):
        ev.append({"t": round(wins[i]["start"], 2), "clock": clock(wins[i]["start"]), "bar": wins[i]["bar"],
                   "kind": kind, "detail": detail, "evidence": {k: r(v, 2) if isinstance(v, float) else v
                                                                   for k, v in evidence.items()}})

    silent = t["rms_dbfs"] < RULES["silence_dbfs"]
    i = 0
    while i < n:
        if silent[i]:
            j = i
            while j + 1 < n and silent[j + 1]:
                j += 1
            length = wins[j]["end"] - wins[i]["start"]
            if length >= 0.5:
                add(i, "silence", f"silence for {length:.1f} s", length_s=length)
            i = j + 1
        else:
            i += 1

    in_break, break_at, last_low_event = False, 0, -99
    for i in range(2, n):
        if silent[i]:
            continue
        prev = slice(max(0, i - 4), i)
        base = float(np.median(low[prev]))
        if not in_break:
            weaker = (np.isfinite(lufs[i]) and np.nanmedian(lufs[prev]) - lufs[i] >= 2.0) or \
                dens[i] <= 0.5 * float(np.median(dens[prev]))
            if base > -60.0 and base - low[i] >= RULES["break_low_drop_db"] and weaker:
                in_break, break_at, last_low_event = True, i, i
                add(i, "break", f"low end falls {base - low[i]:.0f} dB", low_drop_db=base - low[i],
                    level_change_lu=float(lufs[i] - np.nanmedian(lufs[prev])) if np.isfinite(lufs[i]) else None)
            elif low[i] - base >= RULES["bass_in_rise_db"] and i - last_low_event >= RULES["refractory_windows"]:
                last_low_event = i
                add(i, "bass_in", f"low end rises {low[i] - base:.0f} dB", low_rise_db=low[i] - base)
        else:
            if low[i] - low[i - 1] >= RULES["drop_low_rise_db"]:
                length = i - break_at
                add(i, "drop", f"low end returns (+{low[i] - low[i - 1]:.0f} dB) after a break of {length} "
                    f"{'bars' if per == 'bar' else 'windows'}", break_windows=length, low_rise_db=low[i] - low[i - 1])
                span = slice(break_at + 1, i)
                if i - break_at >= 3 and np.isfinite(centre[span]).sum() >= 2:
                    c0, c1 = np.nanmedian(centre[break_at + 1:break_at + 2]), np.nanmax(centre[span][-2:])
                    if c0 > 0 and c1 / c0 >= RULES["build_centroid_ratio"]:
                        add(break_at + 1, "build", f"the spectrum brightens {c1 / c0:.1f}x before the drop",
                            centre_ratio=float(c1 / c0))
                in_break, last_low_event = False, i
            elif i - break_at > 32:
                in_break = False
    if vocal is not None and len(vocal) == n:
        on, start = False, 0
        for i in range(n):
            if not on and vocal[i] >= RULES["vocal_in"] and (i + 1 >= n or vocal[min(i + 1, n - 1)] >= RULES["vocal_in"]):
                on, start = True, i
                add(i, "vocal_in", f"vocals come in (score {vocal[i]:.2f})", vocal_score=float(vocal[i]))
            elif on and vocal[i] < RULES["vocal_out"] and (i + 1 >= n or vocal[min(i + 1, n - 1)] < RULES["vocal_out"]):
                on = False
                add(i, "vocal_out", f"vocals leave after {i - start} windows", windows=i - start)
    ev.sort(key=lambda e: e["t"])
    return ev


def _playing(scores_row: np.ndarray, labels: list[str]) -> list[str]:
    members = classes.family_members(labels)
    found = [(float(scores_row[idx].max()), fam) for fam, idx in members.items() if idx]
    return [fam for s, fam in sorted(found, reverse=True) if s >= classes.PRESENT_AT]


def timeline(src, per: str = "bar", window_s: float = 4.0, *, tags: bool = True, tagger_model=None,
             start: float | None = None, end: float | None = None, rate: int | None = None,
             names: bool = False, detail: bool = False, cuts: list[float] | None = None, words: bool = True) -> dict:
    """The listening transcript of a clip. ``per`` is 'bar' or 'seconds'; ``window_s`` sets the seconds window.

    ``detail`` adds the fine layer of ``events``: ``sound_events`` (refined onset times, rise over the background, band,
    and with the text-audio model a calibrated tag), ``sections`` (where the sound changes character), ``loudness_curve``
    (short-term LUFS every second); ``cuts`` (cue times in seconds, implies ``detail``) adds ``cut_alignment``.
    """
    if per not in ("bar", "seconds"):
        raise ValueError("per must be 'bar' or 'seconds'")
    if not 0.5 <= window_s <= 60.0:
        raise ValueError("window_s must be between 0.5 and 60 seconds")
    clip = load_clip(src, rate, start=start, end=end, names=names)
    wins, used, note = make_windows(clip, per, window_s)
    t = window_table(clip, wins)
    unavailable, vocal, rows = [], None, None
    labels = None
    if tags:
        ok, why = classes.available() if tagger_model is None else (True, None)
        if ok:
            labels = classes.label_names(tagger_model)
            step = max(1, int(np.ceil(len(wins) / RULES["max_tag_windows"])))
            idx = list(range(0, len(wins), step))
            sc = classes.tag_spans(clip, [(wins[i]["start"], wins[i]["end"]) for i in idx], tagger_model)
            rows = np.zeros((len(wins), sc.shape[1]))
            for k, i in enumerate(idx):
                rows[i:i + step] = sc[k]
            vocal = classes.vocal_curve(rows, labels)
        else:
            unavailable.append({"field": "playing, vocals, vocal_in/vocal_out", "why": why})
    else:
        unavailable.append({"field": "playing, vocals, vocal_in/vocal_out", "why": "tags were switched off"})
    events = find_events(wins, t, vocal, used)
    out_w = []
    for k, w in enumerate(wins):
        order = np.argsort(-t["band_share_db"][k])[:3]
        row = {"index": k, "bar": w["bar"], "start": round(w["start"], 2), "end": round(w["end"], 2),
               "lufs": r(t["lufs"][k]), "energy": r(t["energy"][k], 2), "low_end_db": r(t["low_end_db"][k]),
               "centre_hz": r(t["centre_hz"][k], 0), "onsets_per_s": r(t["onsets_per_s"][k]),
               "silent": bool(t["rms_dbfs"][k] < RULES["silence_dbfs"]),
               "loudest_bands": [t["band_names"][j] for j in order],
               "empty_bands": [t["band_names"][j] for j in range(len(t["band_names"]))
                               if t["band_share_db"][k][j] < measure.EMPTY_SHARE_DB]}
        if rows is not None:
            row["playing"] = _playing(rows[k], labels)
            row["vocals"] = r(float(vocal[k]), 2)
        out_w.append(row)
    rh = rhythm.analyse(clip)
    result = {"kind": "timeline", "source": {"name": clip.name, "duration_s": r(clip.duration, 2)}, "per": used,
              "window_s": None if used == "bar" else window_s, "tempo_bpm": r(rh["bpm"]),
              "windows": out_w, "events": events, "unavailable": unavailable,
              "methods": {k: v for k, v in {**METHODS, "tempo": rhythm.METHODS["tempo.bpm"],
                                            "bars": rhythm.METHODS["bars.downbeat_phase"]}.items()}}
    if note:
        result["note"] = note
    if detail or cuts:
        _detail(clip, result, tags and words, cuts)
    result["summary"] = summary(result)
    return result


def _detail(clip: Clip, result: dict, words: bool, cuts: list[float] | None) -> None:
    """The fine layer: sound events, sections, loudness curve, cue alignment (see ``events``)."""
    from . import events as ev
    fine = ev.describe_events(clip, tags=words)
    result["sound_events"] = fine["events"]
    result["unavailable"] += fine["unavailable"]
    sec = ev.sections(clip, use_clap=words)
    result["sections"] = sec["sections"]
    result["section_boundaries"] = sec["boundaries"]
    result["unavailable"] += sec["unavailable"]
    st = measure.loudness_track(clip).short_term()
    step = 10                                           # sub-blocks are 100 ms: one point per second
    result["loudness_curve"] = {"hop_s": 1.0, "short_term_lufs": [r(float(v), 1) for v in st[::step]]}
    if cuts:
        result["cut_alignment"] = ev.cut_alignment(np.array([e["t"] for e in fine["events"]]), [float(c) for c in cuts])
    result["methods"] = {**result["methods"], **{f"detail.{k}": v for k, v in ev.METHODS.items()}}


def summary(res: dict) -> str:
    wins, ev = res["windows"], res["events"]
    unit = "bars" if res["per"] == "bar" else f"{res['window_s']:g} s windows"
    s = f"{len(wins)} {unit} over {res['source']['duration_s']:.0f} s"
    if res.get("tempo_bpm"):
        s += f" at about {res['tempo_bpm']:.0f} BPM"
    s += "."
    if res.get("note"):
        s += " " + res["note"]
    energy = [w["energy"] for w in wins if w["energy"] is not None]
    if energy:
        top = int(np.argmax(energy))
        s += f" Most energetic around {clock(wins[top]['start'])} (energy is relative to this clip)."
    if res.get("sound_events") is not None:
        se = res["sound_events"]
        s += f" {len(se)} sound events found (onsets refined to the attack)"
        tagged = [e for e in se if e.get("tag") and e["tag"]["verdict"] != "no match"]
        if tagged:
            from collections import Counter
            top = Counter(e["tag"]["key"] for e in tagged).most_common(3)
            s += "; most tagged: " + join_words([f"{k.replace('_', ' ')} x{n}" for k, n in top]) + " (hints)"
        s += "."
    if res.get("sections"):
        sc = res["sections"]
        s += f" {len(sc)} section{'s' if len(sc) != 1 else ''}"
        if len(sc) > 1:
            s += " changing at " + join_words([clock(b["t"]) for b in res["section_boundaries"][:6]])
        s += "."
    if res.get("cut_alignment"):
        ca = res["cut_alignment"]
        s += (f" {ca['within_one_frame']} of {len(ca['cues'])} cues have a sound within one frame ({ca['frame_ms']:.0f} ms)"
              + (f", median offset {ca['median_offset_ms']:+.0f} ms" if ca["median_offset_ms"] is not None else "") + ".")
    if ev:
        parts = [f"{e['clock']} {e['kind'].replace('_', ' ')}" for e in ev[:12]]
        s += " Events: " + join_words(parts) + ("." if len(ev) <= 12 else f", and {len(ev) - 12} more.")
    else:
        s += " No drop, break, silence or vocal change was found by the rules."
    return s
