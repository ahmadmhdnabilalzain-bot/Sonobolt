"""describe(): what is this audio, in numbers an agent can reason about and one plain-English paragraph.

Fields that need a model (sound classes, vocals, the genre tag evidence) are left out when the model is absent and
named under ``unavailable``. Every field's method and limits are under ``methods``. Scores called energy, family_score
and the like are heuristic rankings; none is a probability.
"""
from __future__ import annotations

import logging

import numpy as np

from .. import energy as energy_model
from .. import genre as genre_rules
from ..setplan import KEY_SURE_MARGIN
from . import classes, measure, rhythm, semantic, shape, timeline as tl
from .audio import Clip, load_clip
from .words import clock, hz, join_words, r

log = logging.getLogger(__name__)


class _Skipped(Exception):
    pass

METHODS = {
    **measure.METHODS, **rhythm.METHODS, **classes.METHODS,
    "genre": {
        "method": "lean.genre.classify: rhythm-lane template match over a 16-step bar (here on the whole mix, because "
                  "there is no drum stem), BPM range, and AudioSet genre tags when the tagger is installed; hand-set weights",
        "limits": "family_score is a ranking number, not a probability. Mix-based rhythm lanes are less clean than "
                  "drum-stem lanes. AudioSet has no reggaeton, trap, amapiano or maqsoum class. Needs a bar grid of 8+ bars"},
    "energy": {
        "method": "lean.energy.estimate on the mix (HPSS stands in for a drum stem): ridge model over loudness, "
                  "dynamics, spectrum and rhythm descriptors, fitted to published energy values of 27 songs",
        "limits": "heuristic 0..1 score with its own confidence (capped at 0.5 without stems); not a probability and not "
                  "validated on our own songs"},
    **shape.METHODS,
    "events": tl.METHODS["events"],
    "sounds_like": {
        "method": "LAION CLAP (larger_clap_general, apache-2.0) embeds up to six 10 s windows; each of our vocabulary "
                  "descriptions is scored by cosine, corrected by its mean on reference music (bias), then z-scored "
                  "among all descriptions for this clip; bands of z carry held-out precision (calibration.json)",
        "limits": "validated only for kit one-shots, constructed probes, plain signals and one scratch reference; genre, "
                  "voices, instruments inside a mix and structure are unvalidated hints. z is not a probability"},
}


def _band_sentence(bal: dict) -> str:
    present = [b["name"].replace("_", "-") for b in bal["bands"] if b["status"] == "present"]
    s = f"Spectrum: content in {join_words(present) or 'no band'}"
    gaps = [b["name"].replace("_", "-") for b in bal["bands"] if b["status"] != "present"]
    if bal["empty_bands"]:
        s += f"; empty: {join_words([n.replace('_', '-') for n in bal['empty_bands']])}"
    weak = [n.replace("_", "-") for n in bal["weak_bands"]]
    if weak:
        s += f"; weak: {join_words(weak)}"
    if gaps and bal["bandwidth_hz"]:
        s += f" (nothing above about {hz(bal['bandwidth_hz'])})"
    return s + "."


def _genre(clip: Clip, rh: dict, tag_scores: dict | None, labels: list[str] | None) -> dict | str:
    bars = np.asarray(rh["bars"], float)
    if rh["bpm"] is None or len(bars) < 9:
        return "needs a bar grid of at least 8 bars"
    feats = genre_rules.rhythm_features(clip.mono, clip.rate, bars)
    if feats["bars"] < 4:
        return "too few regular bars for a rhythm reading"
    feats["bpm"] = float(rh["bpm"])
    res = genre_rules.classify(feats, tag_scores)
    return {"family": res["family"], "family_score": res["family_score"], "margin": res["margin"],
            "alternatives": res["alternatives"], "rhythm_pattern": res["rhythm"]["pattern"],
            "rhythm_score": res["rhythm"]["score"], "tags_used": res["tags_used"],
            "basis": "whole mix, not drum stem", "method": res["method"], "limits": res["limits"]}


def describe(src, *, tags: bool = True, events: bool = True, energy: bool = True, tagger_model=None, start: float | None = None,
             end: float | None = None, rate: int | None = None, names: bool = False, words: bool = True) -> dict:
    """Structured description plus ``summary``. ``tagger_model`` overrides the local Cnn14 (used by tests).

    ``words`` adds ``sounds_like``: calibrated descriptions from the text-audio model (``semantic``), left out and named
    under ``unavailable`` when the CLAP weights or their calibration are not installed.
    """
    clip = load_clip(src, rate, start=start, end=end, names=names)
    m = measure.measure_all(clip)
    rh = rhythm.analyse(clip)
    unavailable: list[dict] = []
    out: dict = {"kind": "describe",
                 "source": {"name": clip.name, "duration_s": r(clip.duration, 2), "sample_rate_in": clip.source_rate,
                            "channels_in": clip.source_channels, "analysis_rate": clip.rate}}
    out["tempo"] = {"bpm": r(rh["bpm"]), "alternatives_bpm": rh["bpm_alternatives"], "beats_found": int(len(rh["beats"])),
                    "regularity_ms": r(rh["regularity_ms"], 1), "pulse_clarity": r(rh["pulse_clarity"], 2),
                    "bars_found": int(len(rh["bars"])), "downbeat_confidence": r(rh["downbeat_confidence"], 2),
                    "beats_per_bar_assumed": rhythm.BEATS_PER_BAR if len(rh["bars"]) else None, "note": rh["note"]}
    if rh["bpm"] is None:
        unavailable.append({"field": "tempo, bars", "why": rh["note"]})
    try:
        out["key"] = {k: v for k, v in rhythm.key_of(clip).items() if k != "chroma"}
    except Exception as exc:                       # librosa/CQT problems must not sink the whole description
        log.warning("key estimate failed: %s", exc)
        out["key"] = None
        unavailable.append({"field": "key", "why": "the key estimate failed on this audio"})
    out["loudness"], out["dynamics"] = m["loudness"], m["dynamics"]
    try:
        out["shape"] = shape.measure_shape(clip)
    except Exception as exc:                       # odd audio must not sink the rest
        log.warning("shape measurement failed: %s", exc)
        unavailable.append({"field": "shape", "why": "the envelope measurement failed on this audio"})
    out["balance"], out["stereo"], out["noise_floor"] = m["balance"], m["stereo"], m["noise_floor"]

    tag_scores, labels, sc = None, None, None
    if tags:
        ok, why = classes.available() if tagger_model is None else (True, None)
        if ok:
            labels = classes.label_names(tagger_model)
            t = classes.tag_clip(clip, tagger_model)
            sc = t["scores"]
            summ = classes.summarise(sc, labels)
            out["sound_classes"] = summ
            vf = summ["families"].get("vocals")
            vocal_frac = float((classes.vocal_curve(sc, labels) >= classes.VOCAL_AT).mean())
            out["vocals"] = {"present": bool(vocal_frac >= 0.5 or (vf and vf["present"])),
                             "windows_with_vocals": f"{int((classes.vocal_curve(sc, labels) >= classes.VOCAL_AT).sum())}"
                                                    f" of {len(sc)}", "score": vf["score"] if vf else None}
            mean = sc.mean(axis=0)
            tag_scores = {labels[i]: round(float(mean[i]), 4) for i in range(len(labels)) if mean[i] >= 0.005}
        else:
            unavailable.append({"field": "sound_classes, vocals", "why": why})
    else:
        unavailable.append({"field": "sound_classes, vocals", "why": "tags were switched off"})

    g = _genre(clip, rh, tag_scores, labels)
    if isinstance(g, dict):
        out["genre"] = g
    else:
        unavailable.append({"field": "genre", "why": g})
    try:
        if not energy:
            raise _Skipped
        e = energy_model.estimate(clip.mono, None, clip.rate, rh["bpm"])
        out["energy"] = {"score": e["energy"], "confidence": e["confidence"], "basis": "mix only (HPSS for drums)",
                         "out_of_range": e["out_of_range"]}
    except _Skipped:
        unavailable.append({"field": "energy", "why": "switched off"})
    except Exception as exc:                       # the energy model needs librosa/pyloudnorm paths that can fail on odd audio
        log.warning("energy estimate failed: %s", exc)
        unavailable.append({"field": "energy", "why": "the energy model failed on this audio"})
    if events:
        try:
            tlr = tl.timeline(clip, per="seconds", window_s=4.0, tags=tags, tagger_model=tagger_model)
            out["notable_events"] = tlr["events"][:20]
            out["notable_events_basis"] = "timeline per 4 s window"
        except Exception as exc:
            log.warning("event scan failed: %s", exc)
            unavailable.append({"field": "notable_events", "why": "the event scan failed on this audio"})
    if words:
        ok, why = semantic.available()
        if ok and m["loudness"]["sample_peak_dbfs"] is not None and m["loudness"]["sample_peak_dbfs"] < -70.0:
            ok, why = False, "near-silent audio (peak below -70 dBFS): model descriptions of silence mean nothing"
        if ok:
            try:
                out["sounds_like"] = semantic.describe_clip(clip)
            except Exception as exc:                   # a model failure must not sink the measurements
                log.warning("text-audio description failed: %s", exc)
                unavailable.append({"field": "sounds_like", "why": "the text-audio model failed on this audio"})
        else:
            unavailable.append({"field": "sounds_like", "why": why})
    out["unavailable"] = unavailable
    out["methods"] = METHODS
    out["summary"] = summary(out)
    return out


def summary(d: dict) -> str:
    s = [f"{d['source']['duration_s']:.0f} s of audio."]
    t = d["tempo"]
    if t["bpm"]:
        alt = f" (could also be felt as {t['alternatives_bpm'][0]:g} or {t['alternatives_bpm'][1]:g})"
        s.append(f"Tempo about {t['bpm']:.0f} BPM{alt}, beat spacing varies by {t['regularity_ms']} ms."
                 if t["regularity_ms"] is not None else f"Tempo about {t['bpm']:.0f} BPM{alt}.")
    else:
        s.append("No steady pulse found.")
    if d.get("key"):
        k = d["key"]
        s.append(f"Key {k['key']} ({k['camelot']}), low confidence margin {k['confidence']}."
                 if (k["confidence"] or 0) < KEY_SURE_MARGIN else f"Key {k['key']} ({k['camelot']}), margin {k['confidence']}.")
    ld = d["loudness"]
    if ld["integrated_lufs"] is not None:
        s.append(f"Loudness {ld['integrated_lufs']:.1f} LUFS, true peak {ld['true_peak_dbtp']:.1f} dBTP"
                 + (f", loudness range {ld['lra_lu']:.1f} LU" if ld["lra_lu"] is not None else "")
                 + f"; crest {d['dynamics']['crest_db']:.1f} dB.")
    else:
        s.append(f"Too quiet or short for an integrated loudness; peak {ld['sample_peak_dbfs']:.1f} dBFS.")
    if d.get("shape") and d["source"]["duration_s"] < 2.5:
        s.append(shape.words(d["shape"]))
    s.append(_band_sentence(d["balance"]))
    sc = d.get("sound_classes")
    if sc:
        present = [f for f, v in sc["families"].items() if v["present"]]
        s.append("Sound classes present: " + (join_words(present) or "none above the 0.25 threshold")
                 + f"; top tag {sc['top_labels'][0]['label']} ({sc['top_labels'][0]['score']}).")
        v = d["vocals"]
        s.append(("Vocals: yes" if v["present"] else "Vocals: not detected") + f" ({v['windows_with_vocals']} windows).")
    g = d.get("genre")
    if g:
        s.append(f"Genre guess (a ranking, not a probability): {g['family']}, next {join_words(g['alternatives'])}.")
    sl = d.get("sounds_like")
    if sl:
        s.append(_sounds_like(sl))
    e = d.get("energy")
    if e:
        s.append(f"Energy {e['score']:.2f} of 1 (heuristic, confidence {e['confidence']:.2f}).")
    ev = d.get("notable_events") or []
    if ev:
        s.append("Notable: " + join_words([f"{clock(x['t'])} {x['kind'].replace('_', ' ')}" for x in ev[:6]]) + ".")
    if d["stereo"]["mono"]:
        s.append("The two channels are identical (mono).")
    if d["unavailable"]:
        s.append("Not available: " + join_words([f"{u['field']} ({u['why']})" for u in d["unavailable"]]) + ".")
    return " ".join(s)


def _sounds_like(sl: dict) -> str:
    """One sentence from the calibrated tags: validated readings, unvalidated hints, production readings."""
    def one(t):
        return f"{t['description']} (z {t['z']:+.1f})"

    top = [t for t in sl["top"] if t["verdict"] != "no match"][:3]
    if top:
        s = f"Reads as (calibrated, {top[0]['verdict']}): " + join_words([one(t) for t in top])
        if sl["other_readings"]:
            s += "; other readings: " + join_words([f"{one(t)} [{t['category']}]" for t in sl["other_readings"]])
    else:
        s = "No validated description stands out"
    hints = [t for t in sl["hints"] if t["verdict"] != "no match"][:3]
    if hints:
        s += (". Unvalidated hints (genre, voices, instruments in a mix; nobody has checked these): "
              + join_words([f"{one(t)} [{t['verdict']}]" for t in hints]))
    elif not top:
        close = sl["closest_any"][:2]
        s += " (closest: " + join_words([one(t) for t in close]) + "; tentative)"
    if sl["faults"]:
        s += ". Production readings: " + join_words(
            [one(t) + ("" if t["validated"] else " (not validated: a text match for this kind of fault was not "
                                                 "reliable on our damaged-copy tests)") for t in sl["faults"][:3]])
    return s + "."
