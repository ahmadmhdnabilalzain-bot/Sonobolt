"""Genre family and rhythm pattern of a song, plus the DJ rules for it (DJAI-083, 116, 127).

Local only. Independent readings, joined by the table in ``genre_rules.json``:

* **Rhythm** (rule-based, no model): drum-stem onsets in three bands (low = kick/dum/808,
  mid = snare/tek, high = hats/shakers) are folded onto a 16-step bar from the song's own
  downbeats and correlated with the step templates in the table (dembow, maqsoum, four on
  the floor...). A template score is a Pearson correlation, not a probability.
* **Language** (optional): the language Whisper already found in the song's analysis. A weak hint
  for Arabic and Latin, which the tags alone miss.
* **Tags** (optional): PANNs Cnn14 AudioSet scores over six 10 s windows. Checkpoint CC-BY-4.0,
  Zenodo 3987831, run by ``tagger``. Without torch or the checkpoint
  the family comes from rhythm and tempo alone and ``tags_used`` is False.

``family_score`` is a weighted sum of hand-set weights: a ranking number, not a probability.
AudioSet has no reggaeton, trap, amapiano or maqsoum class: those lean on the templates.
Measured accuracy and the classes our 40 songs never exercised: docs/PROGRESS.md.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.ndimage import maximum_filter1d
from scipy.signal import find_peaks, stft

from . import tagger, vote
from .analysis import metadata
from .genre_fit import calibrate, head as fit_head, tag_prior
from .genre_fit.measure import class_manifest
from .ears.common import resample, to_mono

RULES_PATH = Path(__file__).with_name("genre_rules.json")
RATE = 22050
HOP = 128
STEPS = 16
STEP_TOL_S = 0.023
BANDS_HZ = {"low": (25.0, 150.0), "mid": (180.0, 2500.0), "high": (5000.0, 11000.0)}
QUIET_BAR_DB = -35.0          # a bar this far below the loudest bars counts as drumless
TAG_WINDOWS = 6
TAG_WINDOW_S = 10.0
TAG_RATE = 32000
_TAGGER = None


def rules() -> dict:
    return json.loads(RULES_PATH.read_text(encoding="utf-8"))


def _flatten(band: np.ndarray) -> np.ndarray:
    """Remove a band's mean: only its shape over the bar may count, not how loud the band is."""
    return band - band.mean()


def _template(row: dict) -> np.ndarray:
    """``"x...o..."`` per band into one 48-value vector: x = 1, o = 0.5, . = 0."""
    value = {"x": 1.0, "o": 0.5, ".": 0.0}
    return np.concatenate([_flatten(np.array([value[c] for c in row[band]])) for band in BANDS_HZ])


def onset_lanes(y: np.ndarray) -> dict[str, np.ndarray]:
    """Half-wave rectified log-energy rise per band, at HOP / RATE seconds per frame."""
    freq, _, spec = stft(y, RATE, nperseg=1024, noverlap=1024 - HOP, boundary=None, padded=False)
    power = np.abs(spec) ** 2
    lanes = {}
    for band, (lo, hi) in BANDS_HZ.items():
        energy = power[(freq >= lo) & (freq < hi)].sum(axis=0)
        loud = np.log1p(1000.0 * energy / max(float(np.percentile(energy, 99)), 1e-12))
        lanes[band] = np.maximum(np.diff(loud, prepend=loud[:1]), 0.0)
    return lanes


def _regular_bars(downbeats) -> np.ndarray:
    """Bars as [start, end] rows, dropping the ones a wrong downbeat made too long or short."""
    d = np.asarray(downbeats, float)
    if len(d) < 3:
        return np.empty((0, 2))
    bars = np.column_stack((d[:-1], d[1:]))
    length = bars[:, 1] - bars[:, 0]
    return bars[np.abs(length - np.median(length)) < 0.1 * np.median(length)]


def rhythm_features(drums: np.ndarray, rate: int, downbeats) -> dict:
    """Mean onset strength per bar step in each band, hat density and drum presence."""
    # ponytail: one average over the whole song, so a song that changes groove reads as its main
    # one or as unclear; fold per section when a planner needs per-section patterns.
    bars = _regular_bars(downbeats)
    if not len(bars):
        return {"bars": 0, "presence": 0.0, "bpm": 0.0, "hat_per_beat_p90": 0.0,
                "steps": {b: [0.0] * STEPS for b in BANDS_HZ}}
    y = resample(to_mono(drums), rate, RATE)
    lanes = onset_lanes(y)
    hop_s = HOP / RATE
    position = bars[:, 0, None] + (bars[:, 1] - bars[:, 0])[:, None] * (np.arange(STEPS) / STEPS)
    index = np.clip(np.round(position / hop_s).astype(int), 0, len(lanes["low"]) - 1)
    edges = np.clip(np.round(bars * RATE).astype(int), 0, len(y))
    level = 10 * np.log10(np.array([np.mean(y[a:b] ** 2) if b > a else 0.0 for a, b in edges]) + 1e-12)
    active = level > np.percentile(level, 95) + QUIET_BAR_DB
    width = 2 * int(round(STEP_TOL_S / hop_s)) + 1
    steps = {band: maximum_filter1d(lane, width)[index[active]].mean(axis=0) for band, lane in lanes.items()}
    peaks, _ = find_peaks(lanes["high"], height=0.25 * float(np.percentile(lanes["high"], 99.5)),
                          distance=max(1, int(0.03 / hop_s)))
    per_bar = np.histogram(peaks * hop_s, bins=np.r_[bars[:, 0], bars[-1, 1]])[0]
    return {"bars": int(len(bars)), "presence": round(float(active.mean()), 3),
            "bpm": round(float(240.0 / np.median(bars[:, 1] - bars[:, 0])), 2),
            "hat_per_beat_p90": round(float(np.percentile(per_bar[active], 90) / 4.0), 2),
            "steps": {b: [round(float(v), 4) for v in s] for b, s in steps.items()}}


def match_rhythm(features: dict, table: dict | None = None) -> dict:
    """Best template over the four beat rotations (the bar phase can be off by a beat)."""
    table = table or rules()["rhythms"]
    bands = [np.asarray(features["steps"][b], float) for b in BANDS_HZ]
    if features["presence"] < table["sparse"]["presence_below"] or max(b.max() for b in bands) <= 0:
        return {"pattern": "sparse", "score": 1.0, "margin": 0.0, "rotation": 0, "scores": {}}
    bands = [b / max(float(b.max()), 1e-9) for b in bands]
    scores, rotations = {}, {}
    for name, row in table.items():
        if "low" not in row:
            continue
        template = _template(row)
        correlations = [float(np.corrcoef(np.concatenate([_flatten(np.roll(b, -r)) for b in bands]), template)[0, 1])
                        for r in (0, 4, 8, 12)]
        rotations[name] = 4 * int(np.argmax(correlations))
        lo, hi = row["bpm"]
        scores[name] = round(max(correlations) - (0.0 if lo <= features["bpm"] <= hi else row.get("off_tempo_penalty", 0.0)), 3)
    order = sorted(scores, key=lambda n: (-scores[n], n))
    contrast = max(1.0 - float(b.mean()) for b in bands)     # bands are scaled to a peak of 1
    clear = scores[order[0]] >= table["sparse"]["unclear_below"] and contrast >= table["sparse"]["flat_below"]
    pattern = order[0] if clear else "unclear"
    return {"pattern": pattern, "score": scores[order[0]], "margin": round(scores[order[0]] - scores[order[1]], 3),
            "rotation": rotations[order[0]], "scores": scores}


def _relative_tags(tags: dict, table: dict) -> dict:
    """Family-relevant tag scores re the song's strongest one. Cnn14 rarely passes 0.3 on a genre
    label and its scale differs per label, so the order inside a song says more than the level.
    A song whose best genre label is weak gets proportionally less say."""
    labels = {label for fam in table["families"].values() for label in fam["tags"]}
    top = max((tags.get(label, 0.0) for label in labels), default=0.0)
    if top <= 0:
        return {}
    strength = min(1.0, top / table["weights"]["tag_full_at"])
    return {label: strength * tags.get(label, 0.0) / top for label in labels}


LIKELY_MARGIN = calibrate.DEFAULT["likely_margin"]     # hand-set score gaps, provisional, see docs/analysis/measurements/genre.md
STRONG_RHYTHM = 0.6     # without tags the template match itself must be this good for more than "unsure"


def fit_config() -> dict:
    """Optional fitted parts, from the environment (a path or a number each); unset means today's behaviour.
    ``DJAI_GENRE_HEAD``: embedding head JSON (a trained artefact from the private release);
    ``DJAI_GENRE_THRESHOLDS``: fitted certainty margins; ``DJAI_GENRE_TAG_WEIGHT``: weight of the file's genre tag
    as a prior, 0 to ``tag_prior.MAX_WEIGHT`` (default 0)."""
    return {"genre_head": os.environ.get(fit_head.ENV_PATH), "thresholds": os.environ.get("DJAI_GENRE_THRESHOLDS"),
            "tag_weight": float(os.environ.get("DJAI_GENRE_TAG_WEIGHT") or 0.0)}


def _thresholds(classes: list[str], fused: bool) -> dict:
    return calibrate.load_thresholds(fit_config()["thresholds"], class_manifest(classes)["sha256"], "fused" if fused else "rules")


def certainty(margin: float, ranked: list[str], scores: dict, *, tags_used: bool, pattern: str,
              rhythm_score: float = 0.0, thresholds: dict | None = None) -> dict:
    """How sure the family call is, in plain words. ``margin`` is the best family score minus the second
    one: a heuristic gap between hand-set scores, not a probability. Without audio tags the call
    stays "unsure" unless the drum pattern is a strong match: rhythm alone cannot tell rock from pop or soul.
    The two margins are the hand-set 0.30 / 0.15 unless ``thresholds`` (fitted, ``genre_fit.calibrate``) are given.
    Families with no open labelled audio (arabic, amapiano, reggaeton, afrobeats) never get above "Probably"."""
    level = calibrate.word_for(margin, thresholds or calibrate.DEFAULT, ranked[0])
    capped = ""
    if level != "unsure" and not tags_used and (pattern in ("sparse", "unclear") or rhythm_score < STRONG_RHYTHM):
        level, capped = "unsure", " (no audio tags and the drum pattern is not a strong match)"
    close = [f for f in ranked[1:3] if scores[ranked[0]] - scores[f] < LIKELY_MARGIN]
    words = {"clear": "Fairly sure", "likely": "Probably", "unsure": "Not sure"}[level]
    text = f"{words}: best guess {ranked[0].replace('_', ' ')}"
    if close:
        text += "; " + " and ".join(f.replace("_", " ") for f in close) + " scored almost the same"
    if not tags_used:
        text += "; read from the drum pattern and tempo only, no audio tags"
    text += f"{capped}. A heuristic ranking, not a measured chance"
    return {"level": level, "text": text, "margin": round(margin, 3), "margin_kind": "heuristic",
            "close_alternatives": close}


def classify(features: dict, tags: dict | None = None, table: dict | None = None, *, tag_text: str | None = None,
             embeddings: np.ndarray | None = None) -> dict:
    """Rank the families from rhythm, tempo, sung language and (when given) AudioSet tags.
    The weights and each family's evidence are in the table.

    Optional, all off unless configured (``fit_config``): ``tag_text`` (the file's genre tag) adds a weak prior of weight
    ``DJAI_GENRE_TAG_WEIGHT`` (default 0, never above ``tag_prior.MAX_WEIGHT``); ``embeddings`` (per-window Cnn14
    vectors) go through the head at ``DJAI_GENRE_HEAD`` and are fused with the rule scores. Without a configured head
    and weight the result is the rule layer's own."""
    table = table or rules()
    config = fit_config()
    rhythm = match_rhythm(features, table["rhythms"])
    w = table["weights"]
    bpm = features["bpm"]
    language = features.get("language")
    relative = _relative_tags(tags, table) if tags else {}
    ranked = {}
    for name, fam in table["families"].items():
        total = w["rhythm"] * fam["rhythm"].get(rhythm["pattern"], 0.0) * float(np.clip(rhythm["score"], 0.0, 1.0))
        lo, hi = fam["bpm"]
        total += w["tempo"] * float(lo <= bpm <= hi or lo <= 2 * bpm <= hi or lo <= bpm / 2 <= hi)
        total += w["tags"] * max(k * relative.get(label, 0.0) for label, k in fam["tags"].items())
        total += w["language"] * fam.get("language", {}).get(language, 0.0)
        ranked[name] = round(total, 3)
    if tag_text and config["tag_weight"] > 0:
        ranked = tag_prior.apply_prior(ranked, tag_prior.weak_prior(tag_text, list(ranked)), config["tag_weight"])
    families = list(table["families"])
    head = _head(families) if embeddings is not None else None
    if head is not None:
        fused = fit_head.predict_family(ranked, families, head, embeddings)
        if fused["head_used"]:
            ranked = {f: round(v, 3) for f, v in fused["scores"].items()}
    order = sorted(ranked, key=lambda f: (-ranked[f], f))      # equal scores: alphabetical, so the call is stable
    margin = ranked[order[0]] - ranked[order[1]]
    head_used = head is not None and fused["head_used"]
    return {"family": order[0], "family_score": ranked[order[0]], "head_used": head_used,
            "margin": round(margin, 3), "margin_kind": "heuristic score gap, not a probability",
            "certainty": certainty(margin, order, ranked, tags_used=bool(tags), pattern=rhythm["pattern"],
                                   rhythm_score=rhythm["score"], thresholds=_thresholds(families, head_used)),
            "alternatives": order[1:3], "rhythm": rhythm, "bpm": round(bpm, 1), "tags_used": bool(tags),
            "scores": ranked, "rules": table["families"][order[0]]["dj"],
            "method": "hand-set weights over template correlation, tempo range, sung language and AudioSet tag scores"
                      + ("; fused with an embedding head" if head_used else ""),
            "limits": "family_score is a ranking number, not a probability; see docs/PROGRESS.md"}


_HEADS: dict[str, fit_head.Head] = {}


def _head(families: list[str]) -> fit_head.Head | None:
    """The configured head (loaded once per path), or None. A configured path that is wrong raises: a head the owner
    asked for is never silently skipped."""
    path = fit_config()["genre_head"]
    if not path:
        return None
    if path not in _HEADS:
        _HEADS[path] = fit_head.load_head(path)
    if not set(_HEADS[path].classes) <= set(families):
        raise ValueError(f"head {path} has classes the rule table lacks: {sorted(set(_HEADS[path].classes) - set(families))}")
    return _HEADS[path]


def _panns_dir() -> Path:
    return Path(os.environ.get("DJAI_PANNS_DIR", tagger.MODEL_ROOT))


def tagger_available() -> bool:
    try:
        # deferred: torch is optional and heavy, only its availability is probed here
        import torch  # noqa: F401
    except ImportError:
        return False
    return (_panns_dir() / "checkpoint.pth").is_file()


def tag_windows(x: np.ndarray, rate: int) -> tuple[list[np.ndarray], list[np.ndarray]]:
    """Per-window Cnn14 scores (527 each) and fc1 embeddings (2048 each) over TAG_WINDOWS 10 s windows,
    evenly spaced from 10 % to 90 % of the song's free span, so the whole song is sampled, not only its start."""
    global _TAGGER
    if _TAGGER is None:
        _TAGGER = tagger.Cnn14Inference(_panns_dir())
    y = resample(to_mono(x), rate, TAG_RATE)
    width = int(TAG_WINDOW_S * TAG_RATE)
    span = max(0, len(y) - width)
    starts = np.linspace(0.1 * span, 0.9 * span, TAG_WINDOWS).astype(int)
    out = [_TAGGER.embed(y[s:s + width]) for s in starts]
    return [o[0] for o in out], [o[1] for o in out]


def _named(scores: np.ndarray, floor: float = 0.005) -> dict[str, float]:
    return {row["display_name"]: round(float(p), 4) for row, p in zip(_TAGGER.labels, scores) if p >= floor}


def tag_scores(x: np.ndarray, rate: int) -> dict[str, float]:
    """Mean Cnn14 score per label over TAG_WINDOWS 10 s windows across the song."""
    return _named(np.mean(tag_windows(x, rate)[0], axis=0))


def classify_windows(features: dict, window_tags: list[dict], table: dict | None = None, *, tag_text: str | None = None,
                     embeddings: np.ndarray | None = None) -> dict:
    """``classify`` on the mean of the windows' tags, plus ``vote``: each window classified on its own and the
    families voted with ``vote.vote``. ``vote["agreement"]`` is the share of windows whose own best family is the
    voted one; ``vote["certainty"]`` is clear / likely / unclear and ``vote["label"]`` is None when unclear.
    A heuristic share of windows, not a probability; the rhythm and tempo evidence is the same in every window."""
    table = table or rules()
    labels = sorted({k for w in window_tags for k in w})
    mean = {k: sum(w.get(k, 0.0) for w in window_tags) / len(window_tags) for k in labels}
    out = classify(features, mean, table, tag_text=tag_text, embeddings=embeddings)
    out["vote"] = vote.vote([classify(features, w, table)["scores"] for w in window_tags])
    return out


def bar_starts(beats, downbeats, grid_bpm: float, beats_per_bar: int) -> np.ndarray:
    """Every fourth grid beat from the first downbeat. The raw downbeats skip bars and the raw beats
    can run at twice the refined grid tempo, so the stride comes from the grid. Not 4/4: no bars,
    since the templates are 16 steps (the song then reads as ``sparse``)."""
    beats = np.asarray(beats, float)
    if beats_per_bar != 4 or len(beats) < 8 or grid_bpm <= 0:
        return np.empty(0)
    per_grid_beat = max(1, round((60.0 / float(np.median(np.diff(beats)))) / grid_bpm))
    first = int(np.searchsorted(beats, downbeats[0])) if len(downbeats) else 0
    return beats[first::4 * per_grid_beat]


def _sound(track: Path, relative: str) -> tuple[np.ndarray, int]:
    return sf.read(str(track.parent.parent / relative.replace(chr(92), "/")), dtype="float32", always_2d=True)


def rhythm_of_track(track_dir: str | Path) -> dict:
    """Rhythm features and sung language of an analysed song in ``work/tracks/NN``."""
    track = Path(track_dir)
    analysis = json.loads((track / "analysis.json").read_text(encoding="utf-8"))
    beats = json.loads((track / "beats.json").read_text(encoding="utf-8"))
    grid = analysis["grid_v2"]
    drums, rate = _sound(track, analysis["stems"]["paths"]["drums"])
    bars = bar_starts(beats["beats"], beats["downbeats"], grid["bpm"], grid["beats_per_bar"])
    features = rhythm_features(drums, rate, bars)
    features["bpm"] = round(float(grid["bpm"]), 2)
    features["language"] = (analysis.get("lyrics") or {}).get("language")
    return features


def track_features(track_dir: str | Path, *, use_tags: bool = True) -> tuple[dict, dict | None]:
    track = Path(track_dir)
    tags = None
    if use_tags and tagger_available():
        analysis = json.loads((track / "analysis.json").read_text(encoding="utf-8"))
        tags = tag_scores(*_sound(track, analysis["source"]["path"]))
    return rhythm_of_track(track), tags


def detect_track(track_dir: str | Path, *, use_tags: bool = True) -> dict:
    track = Path(track_dir)
    if use_tags and tagger_available():
        analysis = json.loads((track / "analysis.json").read_text(encoding="utf-8"))
        scores, embeddings = tag_windows(*_sound(track, analysis["source"]["path"]))      # one forward pass for both
        tag_text = metadata.read_genre_tag(track.parent.parent / analysis["source"]["path"].replace(chr(92), "/")) \
            if fit_config()["tag_weight"] > 0 else None
        return classify_windows(rhythm_of_track(track), [_named(w) for w in scores], tag_text=tag_text,
                                embeddings=np.stack(embeddings))
    return classify(rhythm_of_track(track), None)


def main() -> None:
    ap = argparse.ArgumentParser(prog="python -m djai.lean.genre", description=__doc__.splitlines()[0])
    ap.add_argument("track_dir", help="analysed song dir (analysis.json, beats.json, stems)")
    ap.add_argument("--no-tags", action="store_true", help="rhythm and tempo only, no model")
    a = ap.parse_args()
    print(json.dumps(detect_track(a.track_dir, use_tags=not a.no_tags), indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
