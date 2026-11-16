"""find(): which of these clips matches a text description?

Two routes.

1. A registered text-to-audio embedding backend (``models.register_backend``): cosine between the text and each clip.
   NONE IS INSTALLED YET. The LAION CLAP checkpoints carry an Apache-2.0 licence on their Hugging Face cards, but
   their training audio is unreleased and the authors call the music checkpoints a temporary release used "at your
   own risk" (docs/research/earshot-LESSONS.md). Adopting one is the owner's decision; the interface is ready.
2. The default: the AudioSet vocabulary of the local Cnn14 tagger. The query's words are matched against the 527
   class names (with a few DJ synonyms) and each clip is scored by the highest matching class. This answers
   "does this clip contain a kick drum / singing / a crowd", not free text like "dark rolling bassline".

Scores are never probabilities. Cosines are comparable only within one query. Tagger scores are uncalibrated.
"""
from __future__ import annotations

import re

import numpy as np

from . import classes, models
from .audio import load_clip
from .words import join_words, r

SYNONYMS = {
    "kick": ["Bass drum"], "kicks": ["Bass drum"], "snare": ["Snare drum"], "hat": ["Hi-hat"], "hats": ["Hi-hat"],
    "hihat": ["Hi-hat"], "clap": ["Clapping"], "claps": ["Clapping"], "vocal": ["Singing"], "vocals": ["Singing"],
    "singer": ["Singing"], "sing": ["Singing"], "voice": ["Speech", "Singing"], "rap": ["Rapping"],
    "808": ["Bass drum", "Drum machine"], "synth": ["Synthesizer"], "crowd": ["Crowd", "Cheering"],
    "scratch": ["Scratching (performance technique)"], "scratching": ["Scratching (performance technique)"],
    "drums": ["Drum kit", "Drum"], "guitar": ["Guitar"], "piano": ["Piano"], "strings": ["String section"],
    "horns": ["Brass instrument"], "siren": ["Siren"], "riser": ["Whoosh, swoosh, swish"],
    "whoosh": ["Whoosh, swoosh, swish"], "airhorn": ["Air horn, truck horn"],
}
STOP = {"the", "a", "an", "of", "and", "with", "in", "on", "at", "to", "some", "sound", "sounds", "that", "like", "is",
        "are", "for", "from", "music", "track", "song", "over", "under", "into", "any", "which", "has", "have"}

METHODS = {
    "vocabulary": {
        "method": "query words (and a short DJ synonym list) matched to AudioSet class names; each clip scored by its "
                  "highest matching class, mean over up to 6 windows of the local Cnn14 tagger",
        "limits": "527 fixed classes only; a word with no class is reported under unmatched_words and ignored; "
                  "scores are uncalibrated sigmoids, not probabilities"},
    "embedding": {
        "method": "cosine between the text embedding and the clip embedding of a registered backend",
        "limits": "no backend is installed; comparable only within one query; not a probability"},
}


def match_labels(text: str, labels: list[str]) -> tuple[list[int], list[str]]:
    """Indices of AudioSet classes the text names, and the words that matched nothing."""
    low = text.lower()
    words = [w for w in re.findall(r"[a-z0-9]+", low) if w not in STOP and len(w) > 1]
    by_name = {n.lower(): i for i, n in enumerate(labels)}
    hit: set[int] = set()
    for name, i in by_name.items():                       # whole class name inside the query ("hi-hat", "drum kit")
        if len(name) > 3 and re.search(r"(?<![a-z0-9])" + re.escape(name) + r"(?![a-z0-9])", low):
            hit.add(i)
    unmatched = []
    for w in words:
        found = False
        for syn in SYNONYMS.get(w, []):
            if syn.lower() in by_name:
                hit.add(by_name[syn.lower()])
                found = True
        for name, i in by_name.items():                   # a class whose own words include the query word
            if w in re.findall(r"[a-z0-9]+", name):
                hit.add(i)
                found = True
        if not found and not any(w in re.findall(r"[a-z0-9]+", labels[i].lower()) for i in hit):
            unmatched.append(w)
    return sorted(hit), sorted(set(unmatched))


def _not_available(text: str, why: str) -> dict:
    return {"kind": "find", "query": text, "available": False, "reason": why, "results": [],
            "how_to_enable": "Install the PANNs Cnn14 checkpoint (docs/SETUP.md) for the vocabulary route, or register a "
                             "text-to-audio backend with djai.lean.hear.models.register_backend once the owner has "
                             "cleared one.",
            "methods": METHODS,
            "summary": f"Text matching is not available: {why}."}


def find(text: str, clips, *, backend=None, top: int = 5, tagger_model=None, names: bool = False,
         calibrated: bool = True) -> dict:
    """Rank ``clips`` (paths, arrays as (array, rate), or Clips) against ``text``.

    Route order: an explicit ``backend``; else the calibrated CLAP route (``match.rank``) when the CLAP weights and their
    calibration are installed; else the AudioSet vocabulary route. To find moments inside ONE recording use
    ``moments.find_moments``.
    """
    if not isinstance(text, str) or not text.strip():
        raise ValueError("find needs a text query.")
    if len(text) > 300:
        raise ValueError("The query is limited to 300 characters.")
    loaded = [load_clip(c, names=names, label=f"clip{i + 1}") for i, c in enumerate(clips)]
    if not loaded:
        raise ValueError("find needs at least one clip.")
    if backend is None and tagger_model is None and calibrated:
        from . import match, semantic
        if semantic.available()[0]:
            res = match.rank(loaded, text, top=top, names=names)
            res.update(kind="find", route="clap-calibrated")
            return res
    if backend is not None:
        be = models.backend(backend) if isinstance(backend, str) else backend
        t = np.asarray(be.embed_text([text]), np.float64)[0]
        a = np.asarray(be.embed_audio(loaded), np.float64)
        sims = a @ (t / max(np.linalg.norm(t), 1e-12)) / np.maximum(np.linalg.norm(a, axis=1), 1e-12)
        order = np.argsort(-sims)[:top]
        res = [{"rank": k + 1, "name": loaded[i].name, "score": r(float(sims[i]), 3), "index": int(i)}
               for k, i in enumerate(order)]
        return {"kind": "find", "query": text, "available": True, "route": f"embedding:{be.name}",
                "licence_of_backend": be.licence, "results": res, "methods": METHODS,
                "summary": f"Best match for '{text}': {res[0]['name']} (cosine {res[0]['score']}; "
                           "not a probability, comparable only within this query)."}
    ok, why = classes.available() if tagger_model is None else (True, None)
    if not ok:
        return _not_available(text, why)
    labels = classes.label_names(tagger_model)
    idx, unmatched = match_labels(text, labels)
    if not idx:
        out = _not_available(text, "no AudioSet class name matches these words")
        out["unmatched_words"] = unmatched
        return out
    rows = []
    for i, c in enumerate(loaded):
        mean = classes.tag_clip(c, tagger_model)["scores"].mean(axis=0)
        j = idx[int(np.argmax(mean[idx]))]
        rows.append({"index": i, "name": c.name, "score": r(float(mean[j]), 3), "best_class": labels[j]})
    rows.sort(key=lambda x: -x["score"])
    for k, row in enumerate(rows[:top]):
        row["rank"] = k + 1
    s = (f"Matched {join_words([labels[i] for i in idx[:6]])} from your words; best clip: {rows[0]['name']} "
         f"(tagger score {rows[0]['score']}, uncalibrated)")
    if unmatched:
        s += f"; ignored words with no class: {join_words(unmatched)}"
    return {"kind": "find", "query": text, "available": True, "route": "audioset-vocabulary",
            "matched_classes": [labels[i] for i in idx], "unmatched_words": unmatched, "results": rows[:top],
            "methods": METHODS, "summary": s + "."}
