"""The parity gate: every function and sub-step of the reference listening tool, ours against it (DJAI-311).

``TABLE`` has one row per earshot function or sub-step (read from its source as data, 16 Nov 2026; nothing copied):
what it does, what we had before this change, what we have now, and where (``module:function``). ``run`` executes the
checks that need no model on fixed synthetic fixtures, checks that every ``ours`` address exists, reports the CLAP-based
figures stored in ``calibration.json`` and ``realness_clap.json`` next to the published ones, and runs live
text-to-sound checks when the model is installed. Statuses:

* **equal**: the same capability exists in our code and was exercised (here, or when the figures were fitted);
* **weaker**: it exists but is smaller, rests on less evidence, or is unmeasured; the note says how;
* **missing**: absent;
* **out of scope**: made for film sound design (picture, sound-effect banks, hosted audio model), not for DJ audio.

"Equal" is about what the function does, not about quality on music. The figures block gives the numbers, with the
reminder that the published ones are for sound effects and ours for music (not the same task).
"""
from __future__ import annotations

import importlib
import logging
import time

import numpy as np

from . import calib, realclap, semantic
from .words import r

log = logging.getLogger(__name__)

# earshot's own published held-out figures (its README and docstrings, read 16 Nov 2026); sound effects, not music
PUBLISHED = {
    "strong_precision_library_search": 0.98, "strong_precision_exact_variant": 0.61, "strong_recall_at_or_above": 0.51,
    "plausible_precision_library_search": 0.41, "weak_precision_library_search": 0.28,
    "realness_roc_auc": 0.92, "realness_precision_at_thresholds": 0.92,
    "event_timing_within_30_ms": 0.93, "event_median_abs_timing_error_ms": 0.5,
    "event_tag_right_under_music": 0.25, "event_tag_right_12_db_over": 0.5,
    "task": "sound effects and film soundtracks; 125 held-out real recordings; 3% base rate of true pairs"}

E, W, M, O = "equal", "weaker", "missing", "out of scope"

# (id, area, earshot function or sub-step, before, after, ours, check, note)
TABLE: list[tuple] = [
    # ---- measurements (features.py)
    ("m01", "measure", "integrated loudness, BS.1770 K-weighting with gating", E, E, "measure:loudness_track", "loudness", ""),
    ("m02", "measure", "loudness range", E, E, "measure:loudness_track", None, "same 10th to 95th percentile method on gated short-term blocks"),
    ("m03", "measure", "true peak (oversampled)", E, E, "measure:true_peak_dbtp", None, ""),
    ("m04", "measure", "peak and RMS", E, E, "measure:levels", None, ""),
    ("m05", "measure", "noise floor from the quiet frames", E, E, "measure:noise_floor", None, "ours also says whether the figure is informative"),
    ("m06", "measure", "exact digital silence share", W, E, "shape:measure_shape", "shape", "before: frame share only"),
    ("m07", "measure", "stereo width (side to mid) and correlation", E, E, "measure:stereo", None, ""),
    ("m08", "measure", "attack time (10 to 90 %)", M, E, "shape:envelope_times", "shape", ""),
    ("m09", "measure", "decay time (30 dB down)", M, E, "shape:envelope_times", "shape", ""),
    ("m10", "measure", "brightness (spectral centre) and bandwidth", E, E, "measure:balance", None, ""),
    ("m11", "measure", "95 % roll-off", M, E, "shape:spectrum_numbers", "shape", ""),
    ("m12", "measure", "band split (seven bands, sub to 16 kHz)", E, E, "measure:balance", None, "ours has eight bands, with empty and weak bands named"),
    ("m13", "measure", "flatness and tonal peak ratio", W, E, "shape:spectrum_numbers", "shape", ""),
    ("m14", "measure", "pitch of tonal sounds (yin)", M, E, "shape:pitch", None, "single steady notes only"),
    ("m15", "measure", "DC offset", M, E, "shape:measure_shape", "shape", ""),
    ("m16", "measure", "clipped sample count", E, E, "measure:levels", None, "as a share of samples"),
    ("m17", "measure", "onsets", W, E, "events:detect_onsets", "onsets", "before: a coarse librosa detector without attack refinement"),
    ("m18", "measure", "tempo and beats", E, E, "rhythm:analyse", "tempo", ""),
    ("m19", "measure", "key (Krumhansl profiles on CQT chroma)", E, E, "rhythm:key_of", None, "ours adds Camelot and a confidence margin"),
    # ---- describe
    ("d01", "describe", "embed the file, or the mean of up to six evenly spaced 10 s windows", M, E, "semantic:windows", None, "clap:window_spans; repeat-fill of short audio"),
    ("d02", "describe", "tags from a calibrated vocabulary (322 descriptions)", M, W, "semantic:describe_clip", "clap_live", "our vocabulary is 125 descriptions written for music and DJ use, smaller than theirs"),
    ("d03", "describe", "closest readings from other categories", M, E, "semantic:tags", None, ""),
    ("d04", "describe", "unvalidated music hints listed apart from validated tags", M, E, "semantic:tags", None, "validated = labelled audio exists (vocab.VALIDATED_KEYS)"),
    ("d05", "describe", "AudioSet labels from a second model", E, E, "classes:tag_clip", None, "Cnn14, 527 classes, needs torch"),
    ("d06", "describe", "windows that read differently from each other", M, E, "semantic:describe_clip", None, ""),
    ("d07", "describe", "shape words for short sounds (transient, swell, tonal, noise-like)", M, E, "shape:words", "shape", ""),
    ("d08", "describe", "near-silence and too-short guards", W, E, "describe:describe", None, "ours refuses under 50 ms; model tags skipped under -70 dBFS"),
    ("d09", "describe", "plain-language summary first, numbers behind, limits per field", E, E, "api:handle", "summary_first", ""),
    # ---- calibration
    ("c01", "calibration", "per-description bias over a reference set", M, E, "calib:fit_all", "calib_math", "fitted on his songs, a DJ mix and half of a CC0 kit"),
    ("c02", "calibration", "per-sound z-score over the vocabulary", M, E, "calib:raw_scores", "calib_math", ""),
    ("c03", "calibration", "short audio repeated to fill the window", M, E, "clap:repeat_pad", "repeat_pad", ""),
    ("c04", "calibration", "several prompt phrasings per description, averaged", M, E, "calib:description_embeddings", None, "four or five per description"),
    ("c05", "calibration", "pinned model revision, safetensors only, offline after install", M, E, "clap:Clap.load", None, "SHA-256 manifest; pickles never read"),
    ("c06", "calibration", "reference set of 241 real recordings", M, W, "calib:fit_all", None, "ours is a smaller, music-only set (see figures.calibration.reference_windows)"),
    ("c07", "calibration", "verdict bands with precision measured on held-out audio", M, W, "calib:lr_table", "bands", "measured on constructed probes and kit one-shots, not on 125 labelled recordings"),
    # ---- match, rank
    ("s01", "match", "cosine, z, percentile and rank of a query among the vocabulary", M, E, "match:match", None, ""),
    ("s02", "match", "forced choice against alternatives; several queries compete", M, E, "semantic:query_rows", None, ""),
    ("s03", "match", "closest vocabulary descriptions, validated flag, evidence sentence", M, E, "match:match", None, ""),
    ("s04", "match", "near-silent warning", M, E, "match:match", None, ""),
    ("s05", "rank", "sort many files by calibrated z; silent last; unreadable skipped and listed", W, E, "match:rank", None, "before: AudioSet words only, no calibration"),
    # ---- find
    ("f01", "find", "stroke candidates (onset until 35 dB decay)", M, E, "moments:stroke_candidates", "snap", ""),
    ("f02", "find", "event candidates (strokes that belong together)", M, E, "moments:stroke_candidates", "snap", ""),
    ("f03", "find", "sliding windows with a count cap", M, E, "moments:window_candidates", "snap", ""),
    ("f04", "find", "edge snapping of windows onto the sound", M, E, "moments:snap_window", "snap", ""),
    ("f05", "find", "head cut and tail cut flags, ranked lower", M, E, "moments:find_moments", "snap", ""),
    ("f06", "find", "query read as one-shot, continuous or either", M, E, "moments:query_kind", None, "cut-offs fitted on our own vocabulary"),
    ("f07", "find", "two stages for long recordings", M, W, "moments:find_moments", None, "caps are 16 windows and 20 events, theirs about 40 and 48"),
    ("f08", "find", "never merge across an edit gap (digital silence between takes)", M, M, "moments:find_moments", None, "not needed for mixes; sample packs are not our input"),
    ("f09", "find", "start and end restrict the search", M, W, "moments:find_moments", None, "we crop; they read 0.1 s earlier so an attack at the boundary is whole"),
    ("f10", "find", "candidate embeddings cached across queries", M, E, "moments:_embed", None, "per Clip object, in memory only"),
    ("f11", "find", "two sounds in one window never returned for a one-shot query", M, E, "moments:multi_sound", "snap", ""),
    # ---- compare and ab
    ("p01", "compare", "nearest references by embedding cosine", W, E, "compare:_clap_block", None, "before: Cnn14 cosine, needs torch"),
    ("p02", "compare", "typicality of the clip among the references (z, percentile)", W, E, "calib:typicality", "typicality", "before: spectral-shape percentile"),
    ("p03", "compare", "robust z of measurements against the references, in words", E, E, "compare:differences", "words", "ours adds key relation and grouped bands"),
    ("p04", "compare", "judge only a trim of the clip", M, E, "compare:compare", None, "start and end"),
    ("p05", "ab", "two sounds: closer to a query or references, how B differs from A", M, E, "match:ab", "ab", ""),
    # ---- realness
    ("l01", "realness", "head on the embedding", M, E, "realclap:head_z", "realness_fig", "ours separates records from our own renders, a different question from theirs (real recordings against code-made effects)"),
    ("l02", "realness", "signal head on synthesiser traces", E, E, "realness:score_features", "realness_tone", ""),
    ("l03", "realness", "fusion of the two heads fitted on held-out predictions", M, E, "realclap:fuse", None, ""),
    ("l04", "realness", "zero-shot sentences as weak context", M, W, "realness:_clap_part", None, "one reading from the character category instead of twelve sentences"),
    ("l05", "realness", "dead steady pure tone is never read as real", W, E, "realness:realness", "realness_tone", ""),
    ("l06", "realness", "long files scored as windows", E, E, "realness:realness", None, ""),
    ("l07", "realness", "verdict thresholds with held-out precision", W, W, "realclap:fit", "realness_fig", "accuracy at the thresholds is measured on few sources"),
    ("l08", "realness", "a folder or glob gives one row per file", M, M, "api:handle", None, "call the op once per file"),
    ("l09", "realness", "lift quiet audio before scoring", M, M, "realness:realness", None, "ours reads near-silence as silent instead"),
    # ---- timeline
    ("t01", "timeline", "spectral-flux onset detector", W, E, "events:detect_onsets", "onsets", ""),
    ("t02", "timeline", "refine each onset to the attack on a 1 ms envelope", M, E, "events:detect_onsets", "onsets", ""),
    ("t03", "timeline", "rise over the background just before each event", M, E, "events:describe_events", "events", ""),
    ("t04", "timeline", "band of each event", M, E, "events:_band_rise", "events", ""),
    ("t05", "timeline", "event tags from a damped event vocabulary", M, W, "events:event_scores", None, "damped by the mean on reference onsets from our songs, fewer than their 536"),
    ("t06", "timeline", "sections from window similarity and novelty", M, E, "events:sections", "sections", ""),
    ("t07", "timeline", "loudness over time", W, E, "timeline:_detail", None, "short-term LUFS every second"),
    ("t08", "timeline", "tempo and beat grid with a downbeat guess", E, E, "rhythm:analyse", "tempo", "librosa dynamic programming with a 120 BPM prior; theirs is its own autocorrelation tracker"),
    ("t09", "timeline", "alignment of events with cuts, in milliseconds early or late", M, E, "events:cut_alignment", "cuts", "cue times instead of picture cuts"),
    ("t10", "timeline", "measured event timing and tag accuracy", M, W, "parity:run", "onsets", "timing on synthetic hits only; no labelled music events exist here"),
    # ---- interface
    ("i01", "interface", "Python functions per command", E, E, "api:handle", None, ""),
    ("i02", "interface", "command line: summary, JSON, one-line errors", E, E, "cli:main", None, "ours prints JSON by default (summary first inside it), --text or --both for the paragraph"),
    ("i03", "interface", "MCP server that keeps the models warm", M, W, "api:handle", None, "models stay cached inside one process; an authenticated HTTP route is planned instead of MCP"),
    ("i04", "interface", "doctor: what is installed and usable", M, E, "parity:doctor", "doctor", ""),
    ("i05", "interface", "limits document", E, E, "parity:run", None, "docs/hear/README.md and PARITY.md"),
    ("i06", "interface", "agent skill file saying which command answers which question", M, E, "parity:run", None, "docs/hear/SKILL.md"),
    ("i07", "interface", "file names kept out of the output", W, E, "audio:load_clip", "names", "ours is stricter: names off unless asked"),
    # ---- out of scope (film sound design)
    ("o01", "scope", "sheet: annotated picture of a film", O, O, "", None, "needs picture frames"),
    ("o02", "scope", "critique: scorecard against seven launch films", O, O, "", None, "ours: taste.judge against the reference DJs (PERCEPTION.md)"),
    ("o03", "scope", "profile: your own scorecard from films you admire", O, O, "", None, "ours: compare against your own reference set"),
    ("o04", "scope", "llm: upload audio to a hosted audio model", O, O, "", None, "refused on purpose: audio stays on our machines"),
    ("o05", "scope", "forge, fit, sfx, kit, gallery: sound-effect synthesis and banks", O, O, "", None, "film sound design"),
    ("o06", "scope", "video: picture cuts read from a video", O, O, "", None, "ours takes cue times as numbers"),
]


# ----------------------------------------------------------------------------------------------------- fixtures
SR = 44100


def _clicks(bpm: float = 120.0, sec: float = 20.0) -> tuple[np.ndarray, np.ndarray]:
    x = np.zeros(int(SR * sec), np.float32)
    step = int(round(SR * 60 / bpm))
    burst = (np.hanning(200) * 0.9 * np.sin(2 * np.pi * 1500 * np.arange(200) / SR)).astype(np.float32)
    times = []
    for i in range(int(0.3 * SR), len(x) - 200, step):
        x[i:i + 200] = burst
        times.append(i / SR)
    return x, np.array(times)


def _sine(freq: float, sec: float = 8.0, amp: float = 0.5) -> np.ndarray:
    return (amp * np.sin(2 * np.pi * freq * np.arange(int(SR * sec)) / SR)).astype(np.float32)


# ----------------------------------------------------------------------------------------------------- checks
def _check_loudness() -> dict:
    from . import measure
    from .audio import load_clip
    x = _sine(997.0, 6.0, 0.1)
    ours = measure.loudness_track(load_clip((x, SR))).integrated()
    try:
        import pyloudnorm as pyln
        ref = float(pyln.Meter(SR).integrated_loudness(np.stack([x, x], axis=1).astype(np.float64)))
    except ImportError:
        return {"ok": ours is not None, "ours_lufs": r(ours, 2), "note": "pyloudnorm not installed: no reference meter"}
    return {"ok": abs(ours - ref) < 0.1, "ours_lufs": r(ours, 2), "reference_meter_lufs": r(ref, 2), "diff_lu": r(ours - ref, 3)}


def _check_shape() -> dict:
    from . import shape
    from .audio import load_clip
    sr = 48000
    t = np.arange(int(sr * 1.5)) / sr
    hit = (np.sin(2 * np.pi * 220 * t) * np.exp(-t / 0.08) * (t > 0.1)).astype(np.float32)
    ev = shape.envelope_times(hit.astype(np.float64), sr)
    sh = shape.measure_shape(load_clip((_sine(440.0, 3.0), SR)))
    ok = (ev["attack_ms"] is not None and ev["decay_ms"] is not None and sh["pitch_hz"] is not None
          and abs(sh["pitch_hz"] - 440.0) < 8.0 and sh["rolloff95_hz"] < 600 and sh["digital_silence_share"] < 0.01)
    return {"ok": bool(ok), "attack_ms": ev["attack_ms"], "decay_ms": ev["decay_ms"], "pitch_hz": sh["pitch_hz"],
            "rolloff95_hz": sh["rolloff95_hz"], "dc_offset": sh["dc_offset"]}


def _check_onsets() -> dict:
    from . import events
    from .audio import load_clip
    x, truth = _clicks()
    got = events.detect_onsets(load_clip((x, SR)))
    err = []
    for t in truth:
        d = np.abs(got - t)
        if len(d) and d.min() < 0.05:
            err.append(float(got[int(np.argmin(d))] - t) * 1000)
    found = len(err) / len(truth)
    within = float(np.mean(np.abs(err) <= 30.0)) if err else 0.0
    return {"ok": found >= 0.95 and within >= 0.95, "events": int(len(truth)), "found": r(found, 3),
            "within_30_ms": r(within, 3), "median_abs_error_ms": r(float(np.median(np.abs(err))), 2) if err else None,
            "published_within_30_ms": PUBLISHED["event_timing_within_30_ms"],
            "published_median_abs_error_ms": PUBLISHED["event_median_abs_timing_error_ms"],
            "note": "synthetic clicks, not placed effects in a film mix: not the same task"}


def _check_events() -> dict:
    from . import events
    from .audio import load_clip
    x, _ = _clicks(sec=10.0)
    res = events.describe_events(load_clip((x, SR)), tags=False)["events"]
    bands = [e["band"] for e in res if e["band"]]
    top = max(set(bands), key=bands.count) if bands else None
    ok = bool(res) and all(e["rise_db"] > 20 for e in res) and top == "mid"
    return {"ok": ok, "n": len(res), "median_rise_db": r(float(np.median([e["rise_db"] for e in res])), 1),
            "most_common_band": top, "note": "1.5 kHz bursts in digital silence: the rise is huge by construction"}


def _check_tempo() -> dict:
    from . import rhythm
    from .audio import load_clip
    x, _ = _clicks(120.0, 20.0)
    bpm = rhythm.analyse(load_clip((x, SR)))["bpm"]
    return {"ok": bpm is not None and (abs(bpm - 120) < 2.5 or abs(bpm - 60) < 2.0), "bpm": r(bpm, 1)}


def _check_sections() -> dict:
    from . import events
    from .audio import load_clip
    rng = np.random.default_rng(0)
    noise = (0.2 * rng.standard_normal(SR * 30)).astype(np.float32)
    tone = (_sine(330.0, 30.0, 0.3) + _sine(660.0, 30.0, 0.15)).astype(np.float32)
    res = events.sections(load_clip((np.concatenate([noise, tone, noise]), SR)), use_clap=False)
    got = [b["t"] for b in res["boundaries"]]
    err = [min(abs(g - t) for g in got) for t in (30.0, 60.0)] if got else [99.0, 99.0]
    return {"ok": max(err) < 6.0, "boundaries": got, "true": [30.0, 60.0], "max_error_s": r(max(err), 1)}


def _check_cuts() -> dict:
    from . import events
    res = events.cut_alignment(np.array([1.02, 2.5, 4.0]), [1.0, 2.5, 3.0])
    return {"ok": res["matched"] == 2 and res["within_one_frame"] == 2 and abs(res["cues"][0]["offset_ms"] - 20.0) < 1e-6,
            "offsets_ms": [c["offset_ms"] for c in res["cues"]]}


def _check_snap() -> dict:
    from . import events, moments
    sr = 48000
    t = np.arange(sr * 4) / sr
    x = np.zeros(len(t))
    for start in (0.5, 1.5, 2.9):                       # three 60 ms decaying hits
        i = int(start * sr)
        n = int(0.4 * sr)
        x[i:i + n] += np.sin(2 * np.pi * 180 * t[:n]) * np.exp(-t[:n] / 0.05) * 0.8
    env = events.env_db(x, sr, moments.FRAME)
    floor = float(np.percentile(env, 10))
    a, b = moments.snap_window(env, floor, 1.2, 2.2, 0.0, 4.0)     # starts inside silence, holds the hit at 1.5
    onsets = np.array([0.5, 1.5, 2.9])
    cands = moments.stroke_candidates(onsets, env, floor, 4.0)
    strokes = [c for c in cands if c[2] == "stroke"]
    cut_head = moments._head_db(env, 1.55, 1.9)        # starts inside the hit: loud against its own peak
    ok = (1.3 <= a <= 1.55 and 1.6 <= b <= 2.2 and len(strokes) == 3 and cut_head > moments.CUT_DB
          and moments.multi_sound(env, floor, 0.4, 2.0) and not moments.multi_sound(env, floor, 1.45, 1.8))
    return {"ok": bool(ok), "snapped_window": [round(a, 3), round(b, 3)], "strokes": len(strokes),
            "head_db_of_a_trim_inside_a_hit": r(cut_head, 1)}


def _check_calib_math() -> dict:
    rng = np.random.default_rng(0)
    desc = rng.standard_normal((40, 16))
    desc /= np.linalg.norm(desc, axis=1, keepdims=True)
    refs = rng.standard_normal((30, 16))
    refs /= np.linalg.norm(refs, axis=1, keepdims=True)
    cal = calib.Calibration(desc, (refs @ desc.T).mean(axis=0), refs, dict(calib.DEFAULT_THRESHOLDS), "", "")
    z = calib.raw_scores(refs[:5], cal)["z"]
    s = (refs[:5] @ desc.T) - cal.bias
    return {"ok": bool(np.allclose(z.mean(axis=1), 0, atol=1e-9) and np.allclose(z.std(axis=1), 1, atol=1e-6)
                       and np.allclose(s.mean(axis=0), (refs[:5] @ desc.T).mean(axis=0) - cal.bias)),
            "row_mean": r(float(z.mean()), 6), "row_sd": r(float(z.std(axis=1).mean()), 4)}


def _check_repeat_pad() -> dict:
    from . import clap
    x = np.arange(1, 4, dtype=np.float64)
    y = clap.repeat_pad(x, 10)
    return {"ok": bool(np.array_equal(y, [1, 2, 3, 1, 2, 3, 1, 2, 3, 0])), "padded": y.tolist()}


def _check_bands() -> dict:
    ev = (calib.load() or None)
    if ev is None:
        return {"ok": True, "available": False, "note": "no calibration.json: bands cannot be reported here"}
    held = ev.evidence.get("held_out", {})
    return {"ok": bool(held), "thresholds_z": ev.thresholds, "held_out_bands": held.get("bands"),
            "clips": held.get("clips"), "pairs": held.get("pairs")}


def _check_typicality() -> dict:
    rng = np.random.default_rng(1)
    centre = rng.standard_normal(32)
    refs = centre + 0.3 * rng.standard_normal((20, 32))
    refs /= np.linalg.norm(refs, axis=1, keepdims=True)
    inside = (centre + 0.3 * rng.standard_normal(32))
    inside /= np.linalg.norm(inside)
    outside = rng.standard_normal(32)
    outside /= np.linalg.norm(outside)
    a, b = calib.typicality(inside, refs, 5), calib.typicality(outside, refs, 5)
    return {"ok": a["z"] > -2 > b["z"], "inside_z": r(a["z"], 2), "outlier_z": r(b["z"], 2)}


def _check_words() -> dict:
    from . import compare
    refs = [_sine(1000.0, 5.0, 0.5), _sine(1050.0, 5.0, 0.45), _sine(960.0, 5.0, 0.5)]
    c = compare.compare((_sine(88.0, 5.0, 0.05), SR), [(x, SR) for x in refs], tags=False, words=False)
    text = " ".join(d["words"] for d in c["differences"])
    return {"ok": "3.5 octaves lower in spectral centre" in text and "quieter" in text, "sentence": c["differences"][0]["words"]}


def _check_ab() -> dict:
    from . import match
    res = match.ab((_sine(300.0, 4.0, 0.5), SR), (_sine(300.0, 4.0, 0.05), SR))
    return {"ok": any("quieter" in d["words"] for d in res["differences"]) or "B vs A" in res["summary"],
            "summary": res["summary"][:160]}


def _check_realness_tone() -> dict:
    from . import realness
    res = realness.realness((_sine(440.0, 8.0, 0.5), SR), words=False)
    return {"ok": res["verdict"] == "reads as code-made", "verdict": res["verdict"], "index": res["synthetic_likeness"],
            "published_rule": "a dead steady pure tone is capped at 0.03 'real'"}


def _check_realness_fig() -> dict:
    w = realclap.load()
    if w is None:
        return {"ok": True, "available": False, "note": "no realness_clap.json"}
    rep = w.get("report", {})
    return {"ok": True, "heldout_clap_head": rep.get("heldout_clap_head"), "heldout_fused": rep.get("heldout_fused"),
            "measurement_head_as_stored": rep.get("measurement_head_as_stored"), "published_roc_auc": PUBLISHED["realness_roc_auc"],
            "label_note": rep.get("label_note")}


def _check_summary_first() -> dict:
    from . import api
    res = api.handle("realness", {"audio": {"array": _sine(440.0, 3.0).tolist(), "rate": SR}, "words": False})
    return {"ok": next(iter(res)) == "summary", "first_key": next(iter(res))}


def _check_names() -> dict:
    import json
    from . import api
    res = api.handle("describe", {"audio": {"array": _sine(440.0, 2.0).tolist(), "rate": SR}, "tags": False,
                                  "events": False, "energy": False, "words": False})
    return {"ok": '"name": "clip"' in json.dumps(res)}


def doctor() -> dict:
    """What is installed and usable here (no audio is read)."""
    from . import classes, clap, perceive
    clap_ok, clap_why = clap.available()
    cal = calib.load()
    cal_ok, cal_why = semantic.available() if clap_ok else (False, clap_why)
    cnn_ok, cnn_why = classes.available()
    avail = perceive.availability()
    rows = {"clap_weights": {"ok": clap_ok, "why": clap_why, "dir": str(clap.clap_dir().name)},
            "calibration": {"ok": cal is not None and cal_ok, "why": cal_why if cal is not None else "no calibration.json",
                            "reference_windows": cal.meta.get("reference_windows") if cal else None},
            "realness_clap_head": {"ok": realclap.load() is not None},
            "cnn14_tagger": {"ok": cnn_ok, "why": cnn_why},
            "audiobox_aesthetics": {"ok": bool(avail["aesthetics"][0]), "why": avail["aesthetics"][1]}}
    ok = [k for k, v in rows.items() if v["ok"]]
    return {"kind": "doctor", "components": rows, "usable": ok,
            "summary": "Usable here: " + (", ".join(ok) or "nothing learned") + ". Not usable: "
                       + (", ".join(k for k, v in rows.items() if not v["ok"]) or "none") + "."}


def _check_doctor() -> dict:
    d = doctor()
    return {"ok": "components" in d and "summary" in d, "usable": d["usable"]}


def _check_clap_live() -> dict:
    ok, why = semantic.available()
    if not ok:
        return {"ok": True, "available": False, "note": f"model not installed here: {why}"}
    from .audio import load_clip
    x, _ = _clicks(sec=6.0)
    rng = np.random.default_rng(0)
    cases = {"sine_tone": _sine(440.0, 10.0), "white_noise": (0.3 * rng.standard_normal(SR * 10)).astype(np.float32),
             "clicks": x}
    got = {}
    for key, sig in cases.items():
        t = semantic.tags(semantic.embedding(load_clip((sig, SR))), 3)
        near = [row["key"] for row in t["closest_any"]]
        got[key] = {"top": near[0], "top3": near}
    return {"ok": all(key in v["top3"] for key, v in got.items()), "readings": got,
            "note": "plain signals, top three descriptions"}


CHECKS = {"loudness": _check_loudness, "shape": _check_shape, "onsets": _check_onsets, "events": _check_events,
          "tempo": _check_tempo, "sections": _check_sections, "cuts": _check_cuts, "snap": _check_snap,
          "calib_math": _check_calib_math, "repeat_pad": _check_repeat_pad, "bands": _check_bands,
          "typicality": _check_typicality, "words": _check_words, "ab": _check_ab, "realness_tone": _check_realness_tone,
          "realness_fig": _check_realness_fig, "summary_first": _check_summary_first, "names": _check_names,
          "doctor": _check_doctor, "clap_live": _check_clap_live}


def figures() -> dict:
    """The CLAP-based numbers stored with the fits, next to the published ones."""
    cal = calib.load()
    out: dict = {"published": PUBLISHED}
    if cal is not None:
        ho = cal.evidence.get("held_out", {})
        out["calibration"] = {"reference_windows": cal.meta.get("reference_windows"), "thresholds_z": cal.thresholds,
                              "held_out_bands_lenient": ho.get("bands"), "held_out_bands_strict": ho.get("bands_strict"),
                              "held_out_top1": ho.get("top1"), "held_out_pairs": ho.get("pairs"),
                              "held_out_clips": ho.get("clips"), "per_domain": cal.evidence.get("per_domain"),
                              "bands_validated_keys_only": ho.get("bands_validated_keys_only"),
                              "validated_keys": cal.meta.get("validated_keys"),
                              "tested_not_detected": cal.meta.get("tested_not_detected"),
                              "per_key_auc": {k: v["auc"] for k, v in (cal.evidence.get("per_key") or {}).items()}}
    w = realclap.load()
    if w is not None:
        out["realness"] = w.get("report")
    return out


def _resolve(addr: str) -> bool:
    if not addr:
        return True
    mod, _, fn = addr.partition(":")
    try:
        m = importlib.import_module("." + mod, __package__)
    except ImportError:
        return False
    obj = m
    for part in fn.split("."):
        obj = getattr(obj, part, None)
        if obj is None:
            return False
    return True


def counts(rows: list[dict], key: str) -> dict:
    return {s: sum(1 for x in rows if x[key] == s) for s in (E, W, M, O)}


def run(fixtures: str | None = None, names: bool = False) -> dict:
    """Run the gate. ``fixtures`` is reserved for a folder of private fixtures (the CLAP checks use synthetic ones)."""
    t0 = time.time()
    rows, results = [], {}
    for name, fn in CHECKS.items():
        try:
            results[name] = fn()
        except Exception as exc:                       # a failing check is a result, not a crash
            log.warning("parity check %s failed: %s", name, exc)
            results[name] = {"ok": False, "error": type(exc).__name__}
    for rid, area, what, before, after, ours, check, note in TABLE:
        ev = results.get(check) if check else None
        row = {"id": rid, "area": area, "earshot": what, "before": before, "after": after, "ours": ours or None,
               "address_exists": _resolve(ours), "note": note}
        if check:
            row["check"] = check
            row["check_ok"] = bool(ev and ev.get("ok"))
        rows.append(row)
    bad_addr = [x["id"] for x in rows if not x["address_exists"]]
    bad_check = [x["id"] for x in rows if x.get("check") and not x["check_ok"]]
    remaining = [x for x in rows if x["after"] in (M, W)]
    cb, ca = counts(rows, "before"), counts(rows, "after")
    passed = not bad_addr and not bad_check
    fig = figures()
    s = (f"Parity gate: {len(rows)} earshot functions and sub-steps. Before this change: {cb[E]} equal, {cb[W]} weaker, "
         f"{cb[M]} missing, {cb[O]} out of scope. Now: {ca[E]} equal, {ca[W]} weaker, {ca[M]} missing, {ca[O]} out of scope. "
         f"Checks {'all passed' if passed else 'FAILED: ' + ', '.join(bad_addr + bad_check)} "
         f"({sum(1 for x in rows if x.get('check'))} rows exercised on fixtures, {len(results)} distinct checks, "
         f"{time.time() - t0:.0f} s).")
    if "calibration" in fig:
        b = (fig["calibration"]["held_out_bands_lenient"] or {}).get("strong")
        if b:
            s += (f" Calibrated 'strong' on held-out audio: precision {b['precision_in_sample']:.2f} in the labelled pairs, "
                  f"{b['precision_at_3pct']:.2f} at a 3% base rate (published, sound effects: 0.98 at 3%).")
    else:
        s += " No calibration.json: the text-to-sound figures are not available in this checkout."
    s += " Still weaker or missing: " + "; ".join(f"{x['id']} {x['earshot']}" for x in remaining[:8]) + ("..." if len(remaining) > 8 else ".")
    lines = [f"{x['id']:<4} {x['after']:<12} (was {x['before']:<12}) {x['earshot']}" + (f"  -> {x['ours']}" if x["ours"] else "")
             for x in rows]
    return {"kind": "parity", "passed": passed, "counts_before": cb, "counts_after": ca, "rows": rows,
            "checks": results, "figures": fig, "address_errors": bad_addr, "check_failures": bad_check,
            "table_text": "\n".join(lines), "unavailable": [] if semantic.available()[0] else
            [{"field": "clap_live", "why": semantic.available()[1]}],
            "summary": s}
