"""compare(): how a clip differs from reference recordings, in interpretable statistics plus an embedding similarity.

Two layers, both reported:

* interpretable statistics (tempo, key relation, loudness, dynamics, band balance, spectral centre, bandwidth, onset
  density, noise floor, stereo width, vocal share): the clip's value against the median of the references, with the
  biggest differences written as sentences;
* similarity: always the spectral-shape distance (a plain dB number from mean log-mel curves), and the Cnn14
  embedding cosine when the local tagger is installed.

With few references the spread cannot be estimated, so a difference is reported when it exceeds a stated practical
size (``PRACTICAL``) and, with three or more references, also stands out from their spread (|z| >= 1.5).
"""
from __future__ import annotations

import logging
import math
from pathlib import Path

import numpy as np

from . import calib, classes, measure, rhythm, semantic, vocab, timeline as tl
from .audio import Clip, HearError, load_clip
from .words import hz, join_words, jsonable, octaves_words, r

log = logging.getLogger(__name__)

AUDIO_SUFFIXES = {".wav", ".flac", ".mp3", ".ogg", ".m4a", ".aac", ".opus", ".aif", ".aiff"}
MAX_REFS = 50
N_MELS = 48

# stat -> (practical size of a difference worth reporting, minimum spread used for z, unit)
PRACTICAL = {
    "lufs": (1.5, 1.0, "LU"), "lra_lu": (3.0, 1.5, "LU"), "crest_db": (3.0, 1.5, "dB"), "plr_db": (3.0, 1.5, "dB"),
    "spectral_centre_octaves": (0.5, 0.25, "octaves"), "bandwidth_octaves": (0.5, 0.25, "octaves"),
    "onsets_per_s_log2": (0.5, 0.25, "doublings"), "bpm": (6.0, 3.0, "BPM"), "noise_floor_dbfs": (8.0, 4.0, "dB"),
    "side_to_mid_db": (6.0, 3.0, "dB"), "vocal_share": (0.4, 0.2, "share"),
    **{f"band_{n}": (6.0, 3.0, "dB") for n, _, _ in measure.BANDS},
}

METHODS = {
    "differences": {
        "method": "clip statistic minus the median of the references; z = difference / max(1.4826 x MAD, a per-statistic "
                  "floor); reported when the difference is at least the PRACTICAL size and, with 3+ references, |z| >= 1.5",
        "limits": "with one or two references there is no spread, only the practical-size rule. Statistics describe the "
                  "whole clip, so a sparse intro and a full chorus average together"},
    "spectral_shape_distance_db": {
        "method": "RMS over 48 mel bands (30 Hz-16 kHz) of the difference between the clips' mean log-mel curves, each "
                  "with its own average level removed",
        "limits": "loudness is removed on purpose; a pure tilt difference dominates it; it says nothing about rhythm "
                  "or melody"},
    "embedding_cosine": {
        "method": "cosine of the mean PANNs Cnn14 2048-d clip embeddings (up to 6 windows each), local model",
        "limits": "Cnn14 was trained to label AudioSet classes, not to compare songs; read it as 'sounds like the same "
                  "kind of thing', not as musical similarity. Absent when the tagger is not installed"},
    "typicality": {
        "method": "the clip's spectral-shape distance to the references' median curve, as a percentile among the "
                  "references' own leave-one-out distances",
        "limits": "needs 3+ references; a percentile near 100 means the clip is further out than almost any reference"},
}


def collect_refs(refs) -> list:
    """Normalise the reference argument: a directory, a path, a Clip, an (array, rate) pair or a list of those."""
    if isinstance(refs, tuple) and len(refs) == 2 and not isinstance(refs[0], (str, Path, Clip)):
        refs = [refs]                                   # a single (array, rate) pair
    if isinstance(refs, (str, Path)):
        refs = [refs]
    flat = []
    for ref in list(refs):
        if isinstance(ref, (str, Path)) and Path(ref).is_dir():
            flat += sorted(f for f in Path(ref).iterdir() if f.suffix.lower() in AUDIO_SUFFIXES)
        else:
            flat.append(ref)
    refs = flat
    if not refs:
        raise HearError("compare needs at least one reference.")
    if len(refs) > MAX_REFS:
        raise HearError(f"At most {MAX_REFS} references.")
    return refs


def _load_ref(ref, i: int, names: bool) -> Clip:
    return load_clip(ref, names=names, label=f"ref{i + 1}")


def mel_curves(clip: Clip) -> tuple[np.ndarray, np.ndarray]:
    """(mean dB per mel band with its own mean removed, std dB per band) over the active frames."""
    import librosa     # deferred: librosa is heavy
    sp = measure.spectro(clip)
    fb = librosa.filters.mel(sr=clip.rate, n_fft=2048, n_mels=N_MELS, fmin=30.0, fmax=16000.0)
    mel = sp["power"].astype(np.float64) @ fb.T
    e = mel.sum(axis=1)
    act = e > e.max() * 1e-5
    db = 10 * np.log10(mel[act] + 1e-12)
    mean = db.mean(axis=0)
    return mean - mean.mean(), db.std(axis=0)


def statistics(clip: Clip, tagger_model=None, with_tags: bool = True) -> dict:
    """The comparable numbers of one clip (None where a field cannot be read)."""
    m = measure.measure_all(clip)
    rh = rhythm.analyse(clip)
    onsets = tl._onset_times(clip)
    s = {"lufs": m["loudness"]["integrated_lufs"], "lra_lu": m["loudness"]["lra_lu"],
         "crest_db": m["dynamics"]["crest_db"], "plr_db": m["dynamics"]["plr_db"],
         "bpm": rh["bpm"], "side_to_mid_db": max(m["stereo"]["side_to_mid_db"], -60.0),
         "onsets_per_s_log2": float(np.log2(max(len(onsets) / clip.duration, 0.05))),
         "noise_floor_dbfs": max(m["noise_floor"]["quiet_frames_dbfs"], -100.0) if m["noise_floor"]["informative"] else None}
    c, bw = m["balance"]["spectral_centre_hz"], m["balance"]["bandwidth_hz"]
    s["spectral_centre_octaves"] = float(np.log2(c)) if c else None
    s["bandwidth_octaves"] = float(np.log2(bw)) if bw else None
    for b in m["balance"]["bands"]:
        s[f"band_{b['name']}"] = max(b["share_db"], measure.EMPTY_SHARE_DB)      # below this a band is empty: no ranking inside it
    s["vocal_share"] = None
    if with_tags:
        ok, _ = classes.available() if tagger_model is None else (True, None)
        if ok:
            labels = classes.label_names(tagger_model)
            sc = classes.tag_clip(clip, tagger_model)["scores"]
            s["vocal_share"] = float((classes.vocal_curve(sc, labels) >= classes.VOCAL_AT).mean())
    return s


def _label(stat: str) -> str:
    return {"lufs": "loudness", "lra_lu": "loudness range", "crest_db": "crest factor", "plr_db": "peak-to-loudness ratio",
            "spectral_centre_octaves": "spectral centre", "bandwidth_octaves": "bandwidth", "bpm": "tempo",
            "onsets_per_s_log2": "onset density", "noise_floor_dbfs": "quiet-frame level",
            "side_to_mid_db": "stereo width", "vocal_share": "vocals"}.get(stat, stat.replace("band_", "").replace("_", "-"))


def _words(stat: str, ours: float, ref: float, d: float) -> str:
    if stat == "spectral_centre_octaves":
        return (f"ours sits {octaves_words(d)} in spectral centre ({hz(2 ** ours)} against {hz(2 ** ref)} "
                f"in the references)")
    if stat == "bandwidth_octaves":
        return (f"ours stops {octaves_words(d)} ({hz(2 ** ours)} against {hz(2 ** ref)})")
    if stat == "lufs":
        return f"ours is {abs(d):.1f} LU {'louder' if d > 0 else 'quieter'} ({ours:.1f} against {ref:.1f} LUFS)"
    if stat == "bpm":
        return f"ours is {abs(d):.0f} BPM {'faster' if d > 0 else 'slower'} ({ours:.0f} against {ref:.0f})"
    if stat == "onsets_per_s_log2":
        return f"ours has {2 ** abs(d):.1f}x {'more' if d > 0 else 'fewer'} note onsets per second"
    if stat == "vocal_share":
        return f"ours has vocals in {ours * 100:.0f}% of windows, the references in {ref * 100:.0f}%"
    if stat.startswith("band_") and ours <= measure.EMPTY_SHARE_DB + 0.01:
        return f"ours has nothing in the {_label(stat)} band where the references hold {ref:.0f} dB of share"
    if stat.startswith("band_"):
        return (f"ours has {abs(d):.0f} dB {'more' if d > 0 else 'less'} {_label(stat)} "
                f"(share {ours:.0f} dB against {ref:.0f} dB of the total)")
    if stat == "noise_floor_dbfs":
        return f"ours has a {'higher' if d > 0 else 'lower'} noise floor ({ours:.0f} against {ref:.0f} dBFS)"
    if stat == "side_to_mid_db":
        return f"ours is {'wider' if d > 0 else 'narrower'} in stereo ({ours:.0f} against {ref:.0f} dB side-to-mid)"
    unit = PRACTICAL[stat][2]
    return f"ours has a {'higher' if d > 0 else 'lower'} {_label(stat)} ({ours:.1f} against {ref:.1f} {unit})"


def _group_bands(rows: list[dict]) -> list[dict]:
    """Several band differences in one direction read better as one sentence; the parts stay under ``parts``."""
    bands = [x for x in rows if x["stat"].startswith("band_")]
    rest = [x for x in rows if not x["stat"].startswith("band_")]
    for sign, word in ((1, "more"), (-1, "less")):
        part = [x for x in bands if (x["difference"] > 0) == (sign > 0)]
        if len(part) < 2:
            rest += part
            continue
        mags = [abs(x["difference"]) for x in part]
        names = join_words([x["label"] for x in part])
        empty = [x for x in part if "nothing in" in x["words"]]
        words = (f"ours has {min(mags):.0f}-{max(mags):.0f} dB {word} in {names}" if not empty else
                 f"ours has {min(mags):.0f}-{max(mags):.0f} dB {word} in {names} (nothing at all in "
                 f"{join_words([x['label'] for x in empty])})")
        rest.append({"stat": "bands", "label": "band balance", "ours": None, "reference_median": None,
                     "difference": r(max(mags) * sign, 1), "unit": "dB", "z": None,
                     "references_with_value": part[0]["references_with_value"], "words": words,
                     "parts": [{k: v for k, v in x.items() if k != "_rank"} for x in part],
                     "_rank": max(x["_rank"] for x in part)})
    return rest


def differences(ours: dict, refs: list[dict]) -> list[dict]:
    rows = []
    for stat, (practical, floor, unit) in PRACTICAL.items():
        mine = ours.get(stat)
        vals = [x[stat] for x in refs if x.get(stat) is not None]
        if mine is None or not vals:
            continue
        med = float(np.median(vals))
        d = float(mine) - med
        if stat == "bpm" and (abs(math.log2(max(mine, 1e-6) / max(med, 1e-6))) < 0.1 or
                              abs(abs(math.log2(max(mine, 1e-6) / max(med, 1e-6))) - 1) < 0.1):
            continue                                           # same tempo, or half/double time of it
        spread = max(1.4826 * float(np.median(np.abs(np.array(vals) - med))), floor)
        z = d / spread
        if abs(d) < practical or (len(vals) >= 3 and abs(z) < 1.5):
            continue
        rows.append({"stat": stat, "label": _label(stat), "ours": r(mine, 2), "reference_median": r(med, 2),
                     "difference": r(d, 2), "unit": unit, "z": r(z, 1), "references_with_value": len(vals),
                     "words": _words(stat, float(mine), med, d), "_rank": min(abs(d) / practical, 4.0)})
    rows = _group_bands(rows)
    rows.sort(key=lambda x: -x["_rank"])
    for x in rows:
        x["words"] = x["words"][0].upper() + x["words"][1:]
        x.pop("_rank")
    return rows


def compare(clip, refs, *, tags: bool = True, tagger_model=None, embed_model=None, top: int = 6,
            rate: int | None = None, names: bool = False, words: bool = True, start: float | None = None,
            end: float | None = None) -> dict:
    """Compare ``clip`` (path or array) with ``refs`` (paths, a directory, clips or (array, rate) pairs).

    ``words`` adds ``clap``: CLAP embedding similarity to every reference, typicality against the reference set and what
    the clip and the references read as; named under ``unavailable`` when the text-audio model is not installed.
    """
    ours_clip = load_clip(clip, rate, start=start, end=end, names=names)
    ref_clips = [_load_ref(x, i, names) for i, x in enumerate(collect_refs(refs))]
    unavailable = []
    s_ours = statistics(ours_clip, tagger_model, tags)
    s_refs = [statistics(c, tagger_model, tags) for c in ref_clips]
    diffs = differences(s_ours, s_refs)
    if s_ours.get("vocal_share") is None:
        unavailable.append({"field": "vocal_share", "why": "tags are off or the local tagger is not installed"})

    # key relation to the most common reference key
    key_note = None
    try:
        k0 = rhythm.key_of(ours_clip)
        rels = [(c.name, rhythm.key_of(c)) for c in ref_clips]
        modal = max(set(k["camelot"] for _, k in rels if k["camelot"]), key=[k["camelot"] for _, k in rels].count,
                    default=None)
        if modal and k0["camelot"]:
            from ..setplan import camelot_relation
            rel = camelot_relation(k0["camelot"], modal)
            key_note = {"ours": k0["camelot"], "references_most_common": modal, "relation": rel}
            if rel.startswith("clash"):
                diffs.append({"stat": "key", "label": "key", "ours": k0["camelot"], "reference_median": modal,
                              "difference": None, "unit": "camelot", "z": None, "references_with_value": len(rels),
                              "words": f"Ours is in {k0['camelot']} and the references mostly in {modal}: a key clash "
                                       f"({rel})."})
    except Exception as exc:
        log.warning("key comparison failed: %s", exc)
        unavailable.append({"field": "key relation", "why": "the key estimate failed on this audio"})

    # similarity
    mine_curve = mel_curves(ours_clip)[0]
    ref_curves = [mel_curves(c)[0] for c in ref_clips]
    emb_o = classes.embed_clip(ours_clip, model=embed_model) if tags else None
    emb_r = [classes.embed_clip(c, model=embed_model) for c in ref_clips] if emb_o is not None else []
    rows = []
    for i, c in enumerate(ref_clips):
        zs = []
        for stat, (practical, floor, _) in PRACTICAL.items():
            a, b = s_ours.get(stat), s_refs[i].get(stat)
            if a is not None and b is not None:
                zs.append(min(abs(a - b) / practical, 5.0))
        row = {"name": c.name, "spectral_shape_distance_db": r(float(np.sqrt(np.mean((mine_curve - ref_curves[i]) ** 2))), 2),
               "difference_in_practical_units": r(float(np.mean(zs)) if zs else None, 2),
               "embedding_cosine": r(float(emb_o @ emb_r[i]), 3) if emb_o is not None else None}
        rows.append(row)
    if emb_o is None:
        unavailable.append({"field": "embedding_cosine", "why": classes.available()[1] or "tags were switched off"})
    rows_sorted = sorted(rows, key=lambda x: x["spectral_shape_distance_db"])
    typ = None
    if len(ref_clips) >= 3:
        med_curve = np.median(np.vstack(ref_curves), axis=0)
        d_ours = float(np.sqrt(np.mean((mine_curve - med_curve) ** 2)))
        loo = []
        for i in range(len(ref_curves)):
            others = np.median(np.vstack([c for j, c in enumerate(ref_curves) if j != i]), axis=0)
            loo.append(float(np.sqrt(np.mean((ref_curves[i] - others) ** 2))))
        pct = float(np.mean(np.array(loo) <= d_ours) * 100)
        typ = {"distance_to_reference_median_db": r(d_ours, 2), "percentile_among_references": r(pct, 0),
               "reading": "further out than " + f"{pct:.0f}% of the references" if pct >= 50 else
                          f"within the spread of the references ({pct:.0f}th percentile)"}
    clap_block = None
    if words:
        ok, why = semantic.available()
        if ok:
            clap_block = _clap_block(ours_clip, ref_clips, top)
            for row, c in zip(rows, clap_block.pop("per_ref_cosine")):
                row["clap_cosine"] = c
        else:
            unavailable.append({"field": "clap (similarity, typicality, readings)", "why": why})
    out = {"kind": "compare", "clip": {"name": ours_clip.name, "duration_s": r(ours_clip.duration, 2)},
           "references": {"count": len(ref_clips), "names": [c.name for c in ref_clips]},
           "statistics": {"ours": jsonable(s_ours), "reference_median": jsonable(
               {k: float(np.median([x[k] for x in s_refs if x.get(k) is not None]))
                for k in s_ours if any(x.get(k) is not None for x in s_refs)})},
           "differences": diffs, "key": key_note, "per_reference": rows, "nearest": [x["name"] for x in rows_sorted[:3]],
           "typicality": typ, "unavailable": unavailable, "methods": METHODS}
    if clap_block:
        out["clap"] = clap_block
        out["methods"] = {**METHODS, "clap_typicality": CLAP_METHOD}
    out["summary"] = summary(out, top)
    return out


CLAP_METHOD = {
    "method": "mean CLAP embedding (up to six 10 s windows) of the clip and of each reference; typicality = the mean cosine "
              "of the clip to its k nearest references against the same number for each reference to its own k nearest "
              "neighbours (z, percentile); readings = calibrated description tags of the clip and of the references' mean",
    "limits": "needs 3+ references; at or above z -1 fits the set, below -2 is an outlier; the model was not trained on "
              "DJ sets, so 'unlike the references' means unlike in how a general audio model hears them"}


def _clap_block(ours: Clip, refs: list, top: int) -> dict:
    ea = semantic.embedding(ours)
    R = np.vstack([semantic.embedding(c) for c in refs])
    cos = R @ ea
    order = np.argsort(-cos)
    block = {"per_ref_cosine": [r(float(x), 3) for x in cos],
             "nearest": [{"name": refs[i].name, "cosine": r(float(cos[i]), 3)} for i in order[:3]],
             "typicality": calib.typicality(ea, R, min(5, max(1, len(refs) - 1)))}
    mean = R.mean(axis=0)
    mean /= max(np.linalg.norm(mean), 1e-12)
    mine = semantic.tags(ea, 3, ours.duration < vocab.ONE_SHOT_MAX_S)
    theirs = semantic.tags(mean, 3, all(c.duration < vocab.ONE_SHOT_MAX_S for c in refs))
    block["ours_reads_as"] = [{k: t[k] for k in ("description", "z", "verdict")} for t in mine["top"][:3]]
    block["references_read_as"] = [{k: t[k] for k in ("description", "z", "verdict")} for t in theirs["top"][:3]]
    block["faults_in_ours"] = [{k: t[k] for k in ("description", "z", "verdict")} for t in mine["faults"][:3]
                              if t["key"] not in {f["key"] for f in theirs["faults"]}]
    return block


def summary(c: dict, top: int = 6) -> str:
    n = c["references"]["count"]
    s = f"Compared with {n} reference{'s' if n != 1 else ''}."
    d = c["differences"][:top]
    if d:
        s += " Biggest differences: " + " ".join(x["words"].rstrip(".") + "." for x in d)
    else:
        s += " No statistic differs by more than its practical size."
    if c["typicality"]:
        s += f" Spectral shape is {c['typicality']['reading']}."
    s += f" Closest by spectral shape: {c['nearest'][0]}."
    cos = [x["embedding_cosine"] for x in c["per_reference"] if x["embedding_cosine"] is not None]
    if cos:
        s += f" Embedding cosine to the references: {min(cos):.2f} to {max(cos):.2f}."
    cl = c.get("clap")
    if cl:
        t = cl["typicality"]
        if t.get("available"):
            s += (f" CLAP typicality z {t['z']:+.1f} ({t['percentile']:.0f}th percentile of how close the references are "
                  f"to each other): {t['reading']}.")
        if cl["ours_reads_as"] and cl["references_read_as"]:
            s += (f" Ours reads as {cl['ours_reads_as'][0]['description']}; the references read as "
                  f"{cl['references_read_as'][0]['description']}.")
        if cl["faults_in_ours"]:
            s += " Production readings only in ours: " + join_words([f"{x['description']} (z {x['z']:+.1f})"
                                                                     for x in cl["faults_in_ours"]]) + "."
    return s
