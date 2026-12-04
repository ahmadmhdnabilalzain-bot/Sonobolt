"""Song energy estimate (0..1) from the mix and its stems, with an optional
online lookup for low-confidence songs.

Why: the first set-planner heuristic (``setplan.estimate_energy``: loudness,
drum onset rate, BPM, centroid, chorus lift) ranked "They Don't Care About Us"
(very energetic) below several calm songs and placed calm "Zina" right after it
in the playlist #24 build-up set (DJAI user report, Nov 2026).

Method (audio, fully offline)
-----------------------------
``audio_features`` measures, on the section the set plays:

* drums: onsets per beat and per second (gated against separation bleed),
  mean drum-stem onset strength (log-mel flux, level invariant), drum level
  relative to the mix and the fraction of 1 s windows where drums are present
  ("sparse drums" cue);
* low end: bass-stem level relative to the mix and the < 120 Hz energy share;
* mix: integrated loudness (BS.1770), short-term level range (3 s windows,
  p95 - p10), crest factor, spectral flux, centroid, > 5 kHz share and spectral
  flatness (noisy/distorted vs. clean/acoustic timbre);
* vocals: vocal level relative to the mix and vocal flux ("intensity");
* tempo (grid BPM).

``score_features`` z-scores them with fixed training statistics and applies a
ridge regression fitted to published Spotify-style energy values (ReccoBeats
audio-features, 0..1) of the 28 playlist #24 songs that have one
(``energy_reference.json``, not in the repo; leave-one-out Spearman in
``CALIBRATION``). The weights are a small-sample fit on one playlist; they are
not listener-validated and the score is not a probability.

Confidence (heuristic, 0..1): 1 - (largest gap between the full model and two
sub-models fitted on disjoint feature groups, rhythm/drums vs. timbre/dynamics)
/ 0.3, minus 0.15 per used feature beyond 2.5 SD of the training songs and 0.25
per missing one, capped at 0.5 without a drum stem. It is NOT validated: on the
27 calibration songs it barely tracks the out-of-sample error (Spearman ~0.1),
so treat it as "the descriptors disagree / the song is unusual", nothing more.

Online lookup (optional)
------------------------
``resolve_energy`` takes a ``provider`` (see ``EnergyProvider``). Without one
nothing touches the network. With one, songs whose confidence is below
``LOOKUP_CONFIDENCE`` are looked up by title/artist/duration; a match whose
duration is within ``MAX_DURATION_MISMATCH`` of the file is used as the energy,
otherwise the audio estimate stays. Results (hits and misses) are cached per
source sha256 in ``<work>/cache/energy_lookup/<sha256>.json`` so a later run is
offline. ``ReccoBeatsProvider`` uses the free, key-less ReccoBeats API (its
audio features are computed by ReccoBeats, not Spotify; two releases of the
same recording can differ by ~0.1).
"""
from __future__ import annotations

import json
import math
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Protocol

import numpy as np

from . import textkey
from .audio_io import to_mono

ANALYSIS_RATE = 22050
ENERGY_VERSION = 2                 # bump when audio_features changes (invalidates caches)
LOOKUP_CONFIDENCE = 0.5            # below this an online value (if available) is used
MAX_DURATION_MISMATCH = 0.08       # relative duration difference accepted for a lookup match

FEATURES = ("lufs", "st_range_db", "crest_db", "mix_flux", "centroid_hz", "hf_share",
            "flatness", "low_share", "bass_rel_db", "drum_onsets_per_beat", "drum_onset_rate",
            "drum_flux", "drums_rel_db", "drum_presence", "vocal_rel_db", "vocal_flux", "bpm")
RHYTHM = ("drum_onsets_per_beat", "drum_onset_rate", "drum_flux", "drums_rel_db",
          "drum_presence", "mix_flux", "bpm", "low_share", "bass_rel_db")
TIMBRE = ("st_range_db", "crest_db", "centroid_hz", "hf_share", "flatness",
          "vocal_rel_db", "vocal_flux")

# ---- fitted constants (see CALIBRATION; refit with fit_model) -----------------
FEATURE_MEAN = {"flatness": -1.54777, "drum_onset_rate": 3.900684, "st_range_db": 4.758666, "bpm": 106.256209, "drum_onsets_per_beat": 2.235257}
FEATURE_STD = {"flatness": 0.238467, "drum_onset_rate": 1.673928, "st_range_db": 3.310763, "bpm": 14.951249, "drum_onsets_per_beat": 0.992426}
MODEL = {
 "full": {
  "intercept": 0.733,
  "coef": {
   "flatness": 0.10279,
   "drum_onset_rate": 0.10442,
   "st_range_db": 0.07009
  }
 },
 "rhythm": {
  "intercept": 0.733,
  "coef": {
   "drum_onset_rate": -0.02136,
   "bpm": 0.0955,
   "drum_onsets_per_beat": 0.11485
  }
 },
 "timbre": {
  "intercept": 0.733,
  "coef": {
   "flatness": 0.09156
  }
 }
}
CALIBRATION = {
 "reference": "energy_reference.json (ReccoBeats energy, 27 songs: 28 with a value minus NUEVAYoL flagged suspect)",
 "n": 27,
 "alpha": 1.0,
 "kmax": 3,
 "nested_loo_spearman": 0.7985,
 "nested_loo_mae": 0.0821,
 "submodel_nested_loo_spearman": {
  "rhythm": 0.5885,
  "timbre": 0.5134
 },
 "heuristic_v1_spearman": 0.4774,
 "heuristic_v1_note": "setplan.energy_score re-derived from cached components (what the planner used for set28c); 0.464 with the values stored in profile.json",
 "in_sample_spearman": 0.8272,
 "confidence_gap_vs_abs_error_spearman": 0.087,
 "drop_threshold_note": "nested LOO MAE ~0.08 -> setplan.MAX_ENERGY_DROP = 0.10",
 "fold_selection_full": [
  [
   "drum_onset_rate",
   "flatness",
   "st_range_db"
  ],
  [
   "flatness",
   "drum_onset_rate",
   "st_range_db"
  ]
 ]
}


# ---------------------------------------------------------------- helpers

def to_rate(x: np.ndarray, rate: int, target: int = ANALYSIS_RATE) -> np.ndarray:
    if int(rate) == target:
        return np.asarray(x, np.float32)
    from scipy.signal import resample_poly      # deferred: scipy is heavy, loads only when a song is resampled
    g = math.gcd(int(rate), int(target))
    return resample_poly(x, target // g, int(rate) // g).astype(np.float32)


def power_db(power: float) -> float:
    return float(10 * np.log10(power + 1e-12))


def _power(y: np.ndarray) -> float:
    return float(np.mean(np.asarray(y, np.float64) ** 2))


def _windows_db(y: np.ndarray, win: float, hop: float) -> np.ndarray:
    w, h = int(win * ANALYSIS_RATE), int(hop * ANALYSIS_RATE)
    if len(y) < w:
        return np.array([power_db(_power(y))])
    return np.array([power_db(_power(y[i:i + w])) for i in range(0, len(y) - w + 1, h)])


# ---------------------------------------------------------------- features

def audio_features(mix, stems: dict | None, rate: int, bpm: float | None = None) -> dict:
    """Raw energy descriptors of ``mix`` (frames,) or (frames, ch) at ``rate``.

    ``stems``: optional dict with any of ``drums``/``bass``/``vocals``/``other``
    (same section and rate as the mix). Without a drum stem the percussive part
    of an HPSS split of the mix stands in; without bass/vocal stems those
    features are ``None`` (dropped and renormalised by the scorer).
    """
    import librosa      # deferred: librosa and pyloudnorm are heavy, only this path needs them
    import pyloudnorm   # deferred: see librosa above

    m = np.asarray(mix, np.float32)
    m2 = m if m.ndim == 2 else m[:, None]
    m2 = np.stack([to_rate(m2[:, c], rate) for c in range(m2.shape[1])], axis=1)
    y = m2.mean(axis=1)
    seconds = len(y) / ANALYSIS_RATE
    try:
        lufs = float(pyloudnorm.Meter(ANALYSIS_RATE).integrated_loudness(m2.astype(np.float64)))
    except ValueError:                                  # shorter than one 400 ms block
        lufs = power_db(_power(y)) - 0.7
    if not np.isfinite(lufs):
        lufs = -70.0
    p_mix = _power(y)
    st = _windows_db(y, 3.0, 1.0)
    st = st[st > st.max() - 40] if len(st) else st       # ignore digital silence
    st_range = float(np.percentile(st, 95) - np.percentile(st, 10)) if len(st) > 1 else 0.0
    crest = float(20 * np.log10((np.max(np.abs(y)) + 1e-9) / (math.sqrt(p_mix) + 1e-9)))

    hop = 512
    S = np.abs(librosa.stft(y, n_fft=2048, hop_length=hop))
    P = S ** 2
    freqs = librosa.fft_frequencies(sr=ANALYSIS_RATE, n_fft=2048)
    tot = P.sum() + 1e-12
    hf_share = float(P[freqs >= 5000].sum() / tot)
    low_share = float(P[freqs < 120].sum() / tot)
    frame_pow = P.sum(axis=0)
    loud = frame_pow > frame_pow.max() * 1e-4
    cent = librosa.feature.spectral_centroid(S=S, sr=ANALYSIS_RATE)[0]
    centroid = float(np.sum(cent * frame_pow) / (np.sum(frame_pow) + 1e-12))
    flat = librosa.feature.spectral_flatness(S=S)[0]
    flatness = float(np.mean(flat[loud])) if loud.any() else 0.0
    mel_env = librosa.onset.onset_strength(S=librosa.power_to_db(
        librosa.feature.melspectrogram(S=P, sr=ANALYSIS_RATE)), sr=ANALYSIS_RATE)
    mix_flux = float(np.mean(mel_env))

    stems = dict(stems or {})
    if "drums" in stems and stems["drums"] is not None:
        d = to_rate(to_mono(stems["drums"]), rate)[:len(y)]
        drum_src = "stem"
    else:
        d = librosa.istft(librosa.decompose.hpss(librosa.stft(y, n_fft=2048, hop_length=hop))[1],
                          hop_length=hop, length=len(y))
        drum_src = "hpss"
    p_d = _power(d)
    d_env = librosa.onset.onset_strength(y=d, sr=ANALYSIS_RATE, hop_length=hop)
    on = librosa.onset.onset_detect(onset_envelope=d_env, sr=ANALYSIS_RATE, hop_length=hop)
    d_rms = librosa.feature.rms(y=d, frame_length=2048, hop_length=hop)[0]
    gate = math.sqrt(p_mix) * 10 ** (-30 / 20)            # bleed 30 dB below the mix
    on = [i for i in on if i < len(d_rms) and d_rms[i] > gate]
    onset_rate = len(on) / max(seconds, 1e-6)
    beat_s = 60.0 / float(bpm) if bpm else None
    d_win = _windows_db(d, 1.0, 0.5)
    drum_presence = float(np.mean(d_win > power_db(p_mix) - 20)) if len(d_win) else 0.0
    feats = {"lufs": lufs, "st_range_db": st_range, "crest_db": crest, "mix_flux": mix_flux,
             "centroid_hz": centroid, "hf_share": hf_share, "flatness": flatness,
             "low_share": low_share, "bass_rel_db": None,
             "drum_onsets_per_beat": onset_rate * beat_s if beat_s else None,
             "drum_onset_rate": onset_rate, "drum_flux": float(np.mean(d_env)) if p_d > 1e-10 else 0.0,
             "drums_rel_db": max(-40.0, power_db(p_d) - power_db(p_mix)), "drum_presence": drum_presence,
             "vocal_rel_db": None, "vocal_flux": None,
             "bpm": float(bpm) if bpm else None}
    if stems.get("bass") is not None:
        b = to_rate(to_mono(stems["bass"]), rate)[:len(y)]
        feats["bass_rel_db"] = max(-40.0, power_db(_power(b)) - power_db(p_mix))
    if stems.get("vocals") is not None:
        v = to_rate(to_mono(stems["vocals"]), rate)[:len(y)]
        p_v = _power(v)
        feats["vocal_rel_db"] = max(-40.0, power_db(p_v) - power_db(p_mix))
        feats["vocal_flux"] = (float(np.mean(librosa.onset.onset_strength(y=v, sr=ANALYSIS_RATE,
                                                                          hop_length=hop)))
                               if p_v > 1e-10 else 0.0)
    out = {k: (None if v is None else round(float(v), 5)) for k, v in feats.items()}
    out["_drum_source"] = drum_src
    out["_seconds"] = round(seconds, 2)
    return out


# ---------------------------------------------------------------- scoring

LOG_FEATURES = ("hf_share", "low_share", "flatness")     # ratios: compared on a log scale


def transform(name: str, value):
    """Feature value on the scale the model uses (log10 for energy-share ratios)."""
    if value is None or not np.isfinite(value):
        return None
    return float(np.log10(max(float(value), 0.0) + 1e-6)) if name in LOG_FEATURES else float(value)


def _z(feats: dict, names) -> dict:
    z = {}
    for k in names:
        v = transform(k, feats.get(k))
        if v is None or k not in FEATURE_MEAN:
            continue
        z[k] = (v - FEATURE_MEAN[k]) / (FEATURE_STD[k] or 1.0)
    return z


def _predict(model: dict, z: dict) -> float:
    """Linear prediction; a missing feature contributes 0 (its training mean)."""
    return float(model["intercept"] + sum(c * z.get(k, 0.0) for k, c in model["coef"].items()))


def score_features(feats: dict) -> dict:
    """Energy (0..1), confidence (0..1) and per-feature contributions."""
    z = _z(feats, FEATURES)
    full = _predict(MODEL["full"], z)
    rh = _predict(MODEL["rhythm"], z)
    tb = _predict(MODEL["timbre"], z)
    energy = float(np.clip(full, 0.0, 1.0))
    disagreement = max(abs(full - rh), abs(full - tb))
    used = set(MODEL["full"]["coef"]) | set(MODEL["rhythm"]["coef"]) | set(MODEL["timbre"]["coef"])
    out_of_range = sorted(k for k, v in z.items() if k in used and abs(v) > 2.5)
    missing = sorted(k for k in used if feats.get(k) is None)
    conf = 1.0 - disagreement / 0.3 - 0.15 * len(out_of_range) - 0.25 * len(missing)
    if feats.get("_drum_source") == "hpss":
        conf = min(conf, 0.5)
    if not MODEL["full"]["coef"]:
        conf = 0.0
    contrib = {k: round(c * z.get(k, 0.0), 4) for k, c in MODEL["full"]["coef"].items()}
    return {"energy": round(energy, 4), "confidence": round(float(np.clip(conf, 0.0, 1.0)), 3),
            "raw": round(full, 4), "rhythm_model": round(rh, 4), "timbre_model": round(tb, 4),
            "out_of_range": out_of_range, "missing": missing, "contributions": contrib}


def estimate(mix, stems: dict | None, rate: int, bpm: float | None = None) -> dict:
    """``audio_features`` + ``score_features`` in one call."""
    feats = audio_features(mix, stems, rate, bpm)
    return {**score_features(feats), "features": feats, "source": "audio",
            "method": "ridge regression on z-scored stem/mix descriptors (forward-selected), "
                      "fitted to published energy values of 27 songs; heuristic, not a probability"}


# ---------------------------------------------------------------- fitting

def _spearman(a, b) -> float:
    from scipy.stats import spearmanr     # deferred: scipy is heavy, only the fitting path needs it
    return float(spearmanr(a, b).statistic)


def _design(rows, names):
    X = np.array([[transform(k, r.get(k)) if r.get(k) is not None else np.nan for k in names]
                  for r in rows], float)
    col_mean = np.nanmean(X, axis=0)
    return np.where(np.isnan(X), col_mean, X)


def _ridge_fit(X, y, alpha):
    mu, sd = X.mean(0), X.std(0)
    sd = np.where(sd > 1e-12, sd, 1.0)
    Z = (X - mu) / sd
    b0 = float(y.mean())
    w = np.linalg.solve(Z.T @ Z + alpha * np.eye(Z.shape[1]), Z.T @ (y - b0))
    return b0, w, mu, sd


def _ridge_pred(fit, X):
    b0, w, mu, sd = fit
    return b0 + ((X - mu) / sd) @ w


def _loo(X, y, alpha):
    return np.array([_ridge_pred(_ridge_fit(np.delete(X, i, 0), np.delete(y, i), alpha), X[i:i + 1])[0]
                     for i in range(len(y))])


def _forward(X, y, kmax, alpha):
    """Greedy forward selection by LOO squared error; best prefix of length <= kmax."""
    sel, best = [], (-math.inf, [])
    for _ in range(min(kmax, X.shape[1])):
        sc, j = max((-float(np.mean((_loo(X[:, sel + [j]], y, alpha) - y) ** 2)), j)
                    for j in range(X.shape[1]) if j not in sel)
        sel.append(j)
        if sc > best[0]:
            best = (sc, list(sel))
    return best[1]


def fit_model(rows: list[dict], targets: list[float], *, kmax: int = 3, alpha: float = 1.0,
              groups: dict | None = None) -> dict:
    """Fit the scorer: forward-select <= ``kmax`` features (ridge ``alpha``) for
    the full model and for the rhythm / timbre sub-models (confidence).

    ``nested_loo_*``: each song predicted by a model whose feature selection
    and fit never saw it, i.e. an out-of-sample figure for the whole procedure.
    """
    y = np.asarray(targets, float)
    groups = groups or {"full": FEATURES, "rhythm": RHYTHM, "timbre": TIMBRE}
    out = {"models": {}, "kmax": kmax, "alpha": alpha}
    for name, names in groups.items():
        names = list(names)
        X = _design(rows, names)
        nested = np.zeros(len(y))
        picks = []
        for i in range(len(y)):
            Xi, yi = np.delete(X, i, 0), np.delete(y, i)
            sel = _forward(Xi, yi, kmax, alpha)
            picks.append([names[j] for j in sel])
            nested[i] = _ridge_pred(_ridge_fit(Xi[:, sel], yi, alpha), X[i:i + 1, sel])[0]
        sel = _forward(X, y, kmax, alpha)
        b0, w, mu, sd = _ridge_fit(X[:, sel], y, alpha)
        # fold the standardisation of the selected features into FEATURE_MEAN/STD
        out["models"][name] = {
            "intercept": round(b0, 5),
            "coef": {names[j]: round(float(c), 5) for j, c in zip(sel, w)},
            "mean": {names[j]: round(float(m), 6) for j, m in zip(sel, mu)},
            "std": {names[j]: round(float(s), 6) for j, s in zip(sel, sd)},
            "nested_loo_pred": [round(float(p), 4) for p in nested],
            "nested_loo_spearman": round(_spearman(nested, y), 4),
            "nested_loo_mae": round(float(np.mean(np.abs(nested - y))), 4),
            "fold_selections": picks}
    return out


# ---------------------------------------------------------------- online lookup

class EnergyProvider(Protocol):
    name: str

    def lookup(self, title: str, artist: str | None, duration_s: float | None) -> dict | None:
        """Return {'energy': 0..1, 'danceability'?, 'url', 'match': {...}} or None."""


def _words(s: str) -> list[str]:
    """Title/artist tokens: NFKC + casefold, every script kept (Arabic, Cyrillic and CJK titles no longer vanish)."""
    return textkey.tokens(s)


def clean_title(title: str) -> str:
    """Drop '(feat. ...)', ' - Remastered 2021', ' - Original 1996' style suffixes."""
    t = re.sub(r"\s*[\(\[](feat|ft|with)\.?[^\)\]]*[\)\]]", "", title, flags=re.I)
    t = re.sub(r"\s+-\s+(remaster(ed)?|original|radio edit|single version)\b.*$", "", t, flags=re.I)
    return t.strip()


class ReccoBeatsProvider:
    """Free, key-less https://api.reccobeats.com (track search + audio-features).

    Identifies itself with an honest User-Agent; ~0.3 s between requests.
    """
    name = "reccobeats"
    base = "https://api.reccobeats.com/v1"

    def __init__(self, timeout: float = 20.0, pause: float = 0.3, pages: int = 3):
        self.timeout, self.pause, self.pages = timeout, pause, pages

    def _get(self, path: str, **params):
        url = f"{self.base}/{path}" + (("?" + urllib.parse.urlencode(params)) if params else "")
        req = urllib.request.Request(url, headers={"Accept": "application/json",
                                                   "User-Agent": "sonobolt/0.1 (energy lookup)"})
        last = None
        for attempt in range(3):
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    time.sleep(self.pause)
                    return json.load(r)
            except Exception as e:                       # network errors -> retry, then give up
                last = e
                time.sleep(1.0 + attempt)
        raise last

    def lookup(self, title, artist, duration_s):
        q = clean_title(title)
        want = _words((artist or "").split("/")[0])
        cands = []
        for page in range(self.pages):
            res = self._get("track/search", searchText=q, size=50, page=page)
            for t in res.get("content", []):
                names = set(_words(" ".join(a["name"] for a in t.get("artists", []))))
                if want and not all(w in names for w in want):
                    continue
                if set(_words(q)) - set(_words(t.get("trackTitle", ""))):
                    continue
                cands.append(t)
            if page + 1 >= res.get("totalPages", 0):
                break
        if not cands:
            return None

        def rank(t):
            dm = abs((t.get("durationMs") or 0) / 1000 - duration_s) / duration_s if duration_s else 0
            extra = len(set(_words(t["trackTitle"])) - set(_words(title)))   # remix/live words
            return (dm > MAX_DURATION_MISMATCH, extra, dm, -(t.get("popularity") or 0))
        cands.sort(key=rank)
        for t in cands[:4]:
            try:
                f = self._get(f"track/{t['id']}/audio-features")
            except Exception:
                continue
            if f.get("energy") is None:
                continue
            dur = (t.get("durationMs") or 0) / 1000
            return {"energy": float(f["energy"]), "danceability": f.get("danceability"),
                    "valence": f.get("valence"), "tempo": f.get("tempo"), "url": t.get("href"),
                    "api": f"{self.base}/track/{t['id']}/audio-features",
                    "match": {"title": t.get("trackTitle"),
                              "artists": [a["name"] for a in t.get("artists", [])],
                              "duration_s": round(dur, 1), "isrc": t.get("isrc"),
                              "duration_mismatch": (round(abs(dur - duration_s) / duration_s, 3)
                                                    if duration_s else None)}}
        return None


class StaticProvider:
    """Provider backed by a dict / reference JSON ({id or title: {'energy': ..}})."""
    name = "static"

    def __init__(self, table: dict):
        self.table = {k.lower(): v for k, v in table.items()}

    def lookup(self, title, artist, duration_s):
        v = self.table.get((title or "").lower()) or self.table.get(clean_title(title or "").lower())
        if not v or v.get("energy") is None:
            return None
        return {"energy": float(v["energy"]), "url": v.get("url"), "match": v.get("match", {})}


def cached_lookup(provider, sha256: str, cache_dir: str | Path, title: str, artist: str | None,
                  duration_s: float | None, *, refresh: bool = False) -> dict | None:
    """Look up once per source sha256; misses are cached too. ``provider`` None
    -> cache only (offline)."""
    path = Path(cache_dir) / f"{sha256}.json"
    if path.exists() and not refresh:
        rec = json.loads(path.read_text())
        return rec.get("result")
    if provider is None:
        return None
    try:
        res = provider.lookup(title, artist, duration_s)
    except Exception as e:                               # offline / API down: do not cache
        return {"error": f"{type(e).__name__}: {e}"}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"provider": provider.name, "title": title, "artist": artist,
                                "looked_up": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                                "result": res}, indent=1, ensure_ascii=False))
    return res


def resolve_energy(audio: dict, *, provider=None, sha256: str | None = None,
                   cache_dir: str | Path | None = None, title: str | None = None,
                   artist: str | None = None, duration_s: float | None = None,
                   min_confidence: float = LOOKUP_CONFIDENCE) -> dict:
    """Final energy: the audio estimate, replaced by a looked-up value when the
    audio confidence is below ``min_confidence`` and a well-matched value is
    available (from the cache, or from ``provider`` when given)."""
    out = {"energy": audio["energy"], "confidence": audio["confidence"], "source": "audio",
           "audio_energy": audio["energy"], "lookup": None}
    if audio["confidence"] >= min_confidence or not (sha256 and cache_dir and title):
        return out
    res = cached_lookup(provider, sha256, cache_dir, title, artist, duration_s)
    out["lookup"] = res
    if not res or res.get("energy") is None:
        return out
    mm = (res.get("match") or {}).get("duration_mismatch")
    if mm is not None and mm > MAX_DURATION_MISMATCH:
        out["lookup_rejected"] = f"duration mismatch {mm:.0%} > {MAX_DURATION_MISMATCH:.0%}"
        return out
    out.update(energy=round(float(res["energy"]), 4), source=f"lookup:{getattr(provider, 'name', 'cache')}",
               confidence=max(audio["confidence"], 0.7))
    return out


# ---------------------------------------------------------------- per-song (work dir)

def resolve_path(p: str, work: Path) -> Path:
    q = Path(p)
    return q if q.is_absolute() else work / q


def song_features(nn, work_dir: str | Path, *, force: bool = False) -> dict:
    """Features of the played section of analysed song ``nn`` (cached in
    ``tracks/<NN>/energy.json`` by source sha256 + ``ENERGY_VERSION``)."""
    from .setplan import _read_section, played_section     # deferred: setplan imports this module (cycle)
    work = Path(work_dir)
    nn = f"{int(nn):02d}"
    tdir = work / "tracks" / nn
    record = json.loads((tdir / "analysis.json").read_text())
    sha = record["source"]["sha256"]
    cache = tdir / "energy.json"
    if cache.exists() and not force:
        c = json.loads(cache.read_text())
        if c.get("version") == ENERGY_VERSION and c.get("source_sha256") == sha:
            return c
    bars = record["grid"]["bars"]
    first, end = played_section(record)
    t0, t1 = float(bars[first]), float(bars[end])
    if t1 - t0 < 60:
        t1 = min(float(record["source"]["duration_s"]), t0 + 60)
    stems = {}
    for k, p in (record.get("stems", {}).get("paths") or {}).items():
        path = resolve_path(p, work)
        if path.exists():
            x, sr = _read_section(path, t0, t1)
            stems[k] = to_rate(to_mono(x), sr)
    mix, mrate = _read_section(resolve_path(record["source"]["path"], work), t0, t1)
    feats = audio_features(mix, stems, mrate, float(record["grid"]["bpm"]))
    c = {"id": nn, "version": ENERGY_VERSION, "source_sha256": sha,
         "duration_s": record["source"]["duration_s"],
         "section": {"start_s": round(t0, 3), "end_s": round(t1, 3)}, "features": feats}
    cache.write_text(json.dumps(c, indent=1))
    return c


def song_energy(nn, work_dir: str | Path, *, title: str | None = None,
                artist: str | None = None, provider=None, force: bool = False,
                min_confidence: float = LOOKUP_CONFIDENCE) -> dict:
    """Audio energy of song ``nn`` + optional lookup (see ``resolve_energy``)."""
    work = Path(work_dir)
    c = song_features(nn, work, force=force)
    audio = score_features(c["features"])
    res = resolve_energy(audio, provider=provider, sha256=c["source_sha256"],
                         cache_dir=work / "cache" / "energy_lookup", title=title, artist=artist,
                         duration_s=c.get("duration_s"), min_confidence=min_confidence)
    return {**res, "audio": audio, "features": c["features"]}
