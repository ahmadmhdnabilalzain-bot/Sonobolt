"""Set planning: per-song key/energy profiles and a song order for a DJ set.

DJ rules encoded here (user requirements, playlist #24 work):

* **BPM is a hard constraint.** Adjacent songs are blendable only when their
  tempos are at most ``MAX_BPM_GAP`` (10) BPM apart; the mixer meets at the
  midpoint (``mix.plan``). Half/double time counts as compatible (83 vs 166 has
  a gap of 0 in the doubled frame), but note that ``mix.plan`` itself compares
  raw BPMs, so a half/double pair needs the slower deck treated in double time
  before rendering.
* **Key** compatibility on the Camelot wheel (same key, ±1 number, relative
  major/minor) is preferred, not required.
* **Energy** usually builds from low to high with the highest song last;
  client requests are supported through ``energy_shape`` (``build``,
  ``descend``, ``peak_middle``, ``as_given``) and fixed ``start``/``end`` songs.

Everything here is heuristic. The key estimate is a chroma/key-profile
correlation (Krumhansl–Kessler by default) whose "confidence" is only the
margin between the best and second-best key correlation; the energy score is a
weighted sum of normalised audio descriptors, not a probability or a
perceptual measurement.
"""
from __future__ import annotations

import argparse
import json
import math
import subprocess
from pathlib import Path

import numpy as np

ANALYSIS_RATE = 22050          # all profile analysis runs at 22.05 kHz mono
MAX_BPM_GAP = 10.0             # blend limit (mix.plan max_tempo_gap_bpm)
PROFILE_VERSION = 1
PITCHES = ("C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B")

# Key profiles, index 0 = tonic. Krumhansl & Kessler (1982) probe-tone ratings;
# Temperley (1999, "What's key for key?") revised profiles.
KEY_PROFILES = {
    "krumhansl": (
        np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88]),
        np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17]),
    ),
    "temperley": (
        np.array([5.0, 2.0, 3.5, 2.0, 4.5, 4.0, 2.0, 4.5, 2.0, 3.5, 1.5, 4.0]),
        np.array([5.0, 2.0, 3.5, 4.5, 2.0, 4.0, 2.0, 4.5, 3.5, 2.0, 1.5, 4.0]),
    ),
}

# ---------------------------------------------------------------- Camelot

def camelot_code(tonic_pc: int, mode: str) -> str:
    """Camelot code of a key: C major = 8B, A minor = 8A, G major = 9B ..."""
    pc = int(tonic_pc) % 12
    if mode == "minor":
        pc = (pc + 3) % 12              # relative major shares the number
    num = (8 + 7 * pc) % 12 or 12
    return f"{num}{'A' if mode == 'minor' else 'B'}"


def parse_camelot(code) -> tuple[int, str]:
    if isinstance(code, (tuple, list)):
        return int(code[0]), str(code[1]).upper()
    s = str(code).strip().upper()
    num, letter = int(s[:-1]), s[-1]
    if not 1 <= num <= 12 or letter not in "AB":
        raise ValueError(f"not a Camelot code: {code!r}")
    return num, letter


def camelot_distance(a, b) -> int:
    """Steps on the Camelot wheel: circular number distance (0..6) plus 1 when
    the letter (minor A / major B) differs. same = 0, ±1 or relative = 1,
    diagonal (±1 and A/B switch) = 2, ..."""
    (na, la), (nb, lb) = parse_camelot(a), parse_camelot(b)
    d = abs(na - nb) % 12
    return min(d, 12 - d) + (la != lb)


def camelot_relation(a, b) -> str:
    """'same', 'adjacent' (±1, same letter), 'relative' (same number, A<->B),
    'diagonal' (±1 with A<->B), otherwise 'clash+N' (N wheel steps)."""
    (na, la), (nb, lb) = parse_camelot(a), parse_camelot(b)
    d = abs(na - nb) % 12
    d = min(d, 12 - d)
    if d == 0:
        return "same" if la == lb else "relative"
    if d == 1:
        return "adjacent" if la == lb else "diagonal"
    return f"clash+{camelot_distance(a, b)}"


KEY_RELATION_SCORE = {"same": 1.0, "adjacent": 0.85, "relative": 0.8, "diagonal": 0.4}


# ---------------------------------------------------------------- audio helpers

def _mono(x: np.ndarray) -> np.ndarray:
    x = np.asarray(x, dtype=np.float32)
    return x.mean(axis=1) if x.ndim == 2 else x


def _to_rate(x: np.ndarray, rate: int, target: int = ANALYSIS_RATE) -> np.ndarray:
    if rate == target:
        return x
    from scipy.signal import resample_poly
    g = math.gcd(int(rate), int(target))
    return resample_poly(x, target // g, int(rate) // g).astype(np.float32)


def _db(x: float) -> float:
    return float(10 * np.log10(x + 1e-12))


# ---------------------------------------------------------------- key

def estimate_key(stems_or_mix, rate: int, *, profile: str = "krumhansl",
                 hop_length: int = 2048) -> dict:
    """Estimate the global key from a CQT chromagram.

    ``stems_or_mix``: either a dict of stems (``other`` + ``bass`` are summed
    when present — the harmonic stems, without drums/vocal vibrato) or a mix
    array (frames,) / (frames, channels). The time-summed chroma is Pearson-
    correlated with the 24 rotations of the major/minor ``profile``.

    ``confidence`` = best minus second-best correlation. It is a heuristic margin
    (relative major/minor and fifth neighbours are inherently close), not a
    probability.
    """
    import librosa

    if isinstance(stems_or_mix, dict):
        parts = [stems_or_mix[k] for k in ("other", "bass") if k in stems_or_mix]
        if not parts:
            parts = list(stems_or_mix.values())
        n = min(len(p) for p in parts)
        y = sum(_mono(p)[:n] for p in parts)
    else:
        y = _mono(stems_or_mix)
    y = _to_rate(np.asarray(y, np.float32), rate)
    chroma = librosa.feature.chroma_cqt(y=y, sr=ANALYSIS_RATE, hop_length=max(512, hop_length),
                                        bins_per_octave=36, norm=None)
    vec = chroma.sum(axis=1)
    if not np.any(vec > 0):
        return {"key": None, "tonic": None, "mode": None, "camelot": None, "confidence": 0.0,
                "correlation": 0.0, "runner_up": None, "method": "silent input"}
    major, minor = KEY_PROFILES[profile]
    scores = []
    for mode, prof in (("major", major), ("minor", minor)):
        for t in range(12):
            scores.append((float(np.corrcoef(vec, np.roll(prof, t))[0, 1]), t, mode))
    scores.sort(key=lambda s: -s[0])
    (r1, t1, m1), (r2, t2, m2) = scores[0], scores[1]
    return {"key": f"{PITCHES[t1]} {m1}", "tonic": PITCHES[t1], "mode": m1,
            "camelot": camelot_code(t1, m1), "confidence": round(r1 - r2, 4),
            "correlation": round(r1, 4),
            "runner_up": {"key": f"{PITCHES[t2]} {m2}", "camelot": camelot_code(t2, m2),
                          "correlation": round(r2, 4)},
            "chroma": [round(float(v), 4) for v in vec / vec.max()],
            "method": f"chroma_cqt (36 bins/oct, hop {max(512, hop_length)}) x {profile} profiles; "
                      "confidence = best-minus-second correlation margin (heuristic)"}


# ---------------------------------------------------------------- energy

# Fixed normalisation ranges (component value -> 0..1, clipped). Fixed rather than
# set-relative so a song's score does not change with the rest of the playlist.
ENERGY_RANGES = {
    "loudness_lufs": (-20.0, -8.0),     # integrated loudness of the played section
    "onset_rate": (1.0, 7.0),           # drum-stem onsets per second
    "centroid_hz": (1500.0, 2900.0),    # RMS-weighted mean spectral centroid of the mix
    "bpm": (80.0, 130.0),               # grid tempo (half-time feel not modelled)
    "chorus_lift_db": (0.0, 5.0),       # median chorus bar level minus verse bar level
}
ENERGY_WEIGHTS = {"loudness_lufs": 0.30, "onset_rate": 0.25, "centroid_hz": 0.15,
                  "bpm": 0.20, "chorus_lift_db": 0.10}


def energy_score(components: dict) -> tuple[float, dict]:
    """Weighted sum of clipped, linearly normalised components (weights sum to 1).
    A missing component is dropped and the remaining weights renormalised."""
    norm, total, wsum = {}, 0.0, 0.0
    for k, w in ENERGY_WEIGHTS.items():
        v = components.get(k)
        if v is None or not np.isfinite(v):
            continue
        lo, hi = ENERGY_RANGES[k]
        norm[k] = float(np.clip((v - lo) / (hi - lo), 0.0, 1.0))
        total += w * norm[k]
        wsum += w
    return (round(total / wsum, 4) if wsum else 0.0), {k: round(v, 3) for k, v in norm.items()}


def played_section(record: dict) -> tuple[int, int]:
    """Bars a set actually plays: first vocal bar -> end of chorus 2 (or the last
    detected chorus; the song's last bar when none)."""
    nbars = len(record["grid"]["bars"])
    first = int(record.get("first_vocal_bar") or 0)
    occ = record.get("chorus", {}).get("occurrences") or []
    end = occ[min(1, len(occ) - 1)]["end_bar"] if occ else nbars - 1
    end = int(min(max(end, first + 1), nbars - 1))
    return first, end


def chorus_lift_db(record: dict) -> float | None:
    first, end = played_section(record)
    mix_db = np.asarray(record["bars"]["mix_db"], float)
    active = np.asarray(record["bars"].get("vocal_active", [1] * len(mix_db)), bool)
    chorus = np.zeros(len(mix_db), bool)
    for o in record.get("chorus", {}).get("occurrences") or []:
        chorus[o["start_bar"]:o["end_bar"]] = True
    span = np.zeros(len(mix_db), bool)
    span[first:end] = True
    ch = mix_db[span & chorus]
    verse = mix_db[span & ~chorus & active]
    if len(verse) < 4:
        verse = mix_db[span & ~chorus]
    if len(ch) == 0 or len(verse) == 0:
        return None
    return float(np.median(ch) - np.median(verse))


def estimate_energy(record: dict, mix: np.ndarray, stems: dict, rate: int) -> dict:
    """Energy score (0..1) of the played section plus its components.

    ``mix`` and ``stems`` must already be cut to the played section (first vocal
    bar -> end of chorus 2) at sample rate ``rate`` (stereo or mono).

    Components and weights (``ENERGY_WEIGHTS``): integrated loudness 0.30
    (BS.1770 via pyloudnorm, partly reflects mastering era), drum-stem onset
    rate 0.25, spectral centroid 0.15, BPM 0.20, chorus-vs-verse lift 0.10.
    Heuristic: no perceptual or listener validation.
    """
    import librosa
    import pyloudnorm

    m = np.asarray(mix, np.float32)
    m2 = m if m.ndim == 2 else m[:, None]
    m2 = np.stack([_to_rate(m2[:, c], rate) for c in range(m2.shape[1])], axis=1)
    lufs = float(pyloudnorm.Meter(ANALYSIS_RATE).integrated_loudness(m2.astype(np.float64)))
    y = m2.mean(axis=1)
    seconds = len(y) / ANALYSIS_RATE

    hop = 1024
    S = np.abs(librosa.stft(y, n_fft=2048, hop_length=hop))
    cent = librosa.feature.spectral_centroid(S=S, sr=ANALYSIS_RATE)[0]
    rms = librosa.feature.rms(S=S, frame_length=2048)[0]
    centroid = float(np.sum(cent * rms) / (np.sum(rms) + 1e-12))
    mix_rms = float(np.sqrt(np.mean(y.astype(np.float64) ** 2)))

    onset_rate, drums_rel = None, None
    if stems and "drums" in stems:
        d = _to_rate(_mono(stems["drums"]), rate)
        dhop = 512
        env = librosa.onset.onset_strength(y=d, sr=ANALYSIS_RATE, hop_length=dhop)
        on = librosa.onset.onset_detect(onset_envelope=env, sr=ANALYSIS_RATE, hop_length=dhop)
        frame_rms = librosa.feature.rms(y=d, frame_length=2048, hop_length=dhop)[0]
        gate = mix_rms * 10 ** (-30 / 20)          # ignore separation bleed 30 dB below the mix
        on = [i for i in on if i < len(frame_rms) and frame_rms[i] > gate]
        onset_rate = len(on) / max(seconds, 1e-6)
        drums_rel = _db(float(np.mean(d.astype(np.float64) ** 2))) - _db(mix_rms ** 2)

    comps = {"loudness_lufs": round(lufs, 2),
             "onset_rate": None if onset_rate is None else round(onset_rate, 3),
             "centroid_hz": round(centroid, 1),
             "bpm": round(float(record["grid"]["bpm"]), 2),
             "chorus_lift_db": None if (lift := chorus_lift_db(record)) is None else round(lift, 2)}
    score, norm = energy_score(comps)
    return {"energy": score, "components": comps, "normalised": norm,
            "extra": {"drums_rel_db": None if drums_rel is None else round(drums_rel, 2),
                      "section_s": round(seconds, 2)},
            "weights": ENERGY_WEIGHTS, "ranges": ENERGY_RANGES,
            "method": "heuristic weighted sum of normalised descriptors, not a probability"}


# ---------------------------------------------------------------- song profile

def _title(nn: str, work: Path) -> str:
    p = work / "inputs" / "playlist24-inputs.json"
    try:
        for f in json.loads(p.read_text())["files"]:
            if int(f["order"]) == int(nn):
                name = Path(f["filename"]).stem
                head, _, rest = name.partition(". ")
                return rest if head.isdigit() and rest else name
    except (OSError, ValueError, KeyError):
        pass
    return str(nn)


def _resolve(p: str, work: Path) -> Path:
    q = Path(p)
    return q if q.is_absolute() else work / q


def _read_section(path: Path, t0: float, t1: float) -> tuple[np.ndarray, int]:
    """Read [t0, t1) seconds. WAV via soundfile (partial read); anything else via
    FFmpeg decoded straight to 22.05 kHz stereo."""
    if path.suffix.lower() == ".wav":
        import soundfile as sf
        info = sf.info(str(path))
        a, b = int(t0 * info.samplerate), int(t1 * info.samplerate)
        x, sr = sf.read(str(path), start=a, stop=b, dtype="float32", always_2d=True)
        return x, sr
    cmd = ["ffmpeg", "-v", "error", "-ss", f"{t0:.4f}", "-t", f"{t1 - t0:.4f}", "-i", str(path),
           "-f", "f32le", "-acodec", "pcm_f32le", "-ac", "2", "-ar", str(ANALYSIS_RATE), "-"]
    raw = subprocess.run(cmd, check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype="<f4").reshape(-1, 2).copy(), ANALYSIS_RATE


def song_profile(nn, work_dir: str | Path = "/home/claude/work", *, force: bool = False) -> dict:
    """Profile of analysed song ``nn`` (key, energy, BPM), cached as
    ``work_dir/tracks/<NN>/profile.json`` (recomputed when the source hash or
    ``PROFILE_VERSION`` changes, or with ``force``)."""
    work = Path(work_dir)
    nn = f"{int(nn):02d}"
    tdir = work / "tracks" / nn
    record = json.loads((tdir / "analysis.json").read_text())
    cache = tdir / "profile.json"
    sha = record["source"]["sha256"]
    if cache.exists() and not force:
        prof = json.loads(cache.read_text())
        if prof.get("version") == PROFILE_VERSION and prof.get("source_sha256") == sha:
            # cheap: re-derive the score so weight/range edits need no audio pass
            prof["energy"], prof["normalised"] = energy_score(prof["components"])
            return prof
    bars = record["grid"]["bars"]
    first, end = played_section(record)
    t0, t1 = float(bars[first]), float(bars[end])
    if t1 - t0 < 60:                       # key needs enough material; extend short sections
        t1 = min(float(record["source"]["duration_s"]), t0 + 60)
    paths = record["stems"]["paths"]
    stems, srate = {}, None
    for k in ("drums", "bass", "other"):
        x, srate = _read_section(_resolve(paths[k], work), t0, t1)
        stems[k] = _to_rate(_mono(x), srate)
    mix, mrate = _read_section(_resolve(record["source"]["path"], work), t0, t1)
    key = estimate_key({"other": stems["other"], "bass": stems["bass"]}, ANALYSIS_RATE)
    en = estimate_energy(record, mix, stems, mrate)
    prof = {"id": nn, "title": _title(nn, work), "bpm": round(float(record["grid"]["bpm"]), 2),
            "key": key["key"], "camelot": key["camelot"], "key_conf": key["confidence"],
            "energy": en["energy"], "components": en["components"],
            "normalised": en["normalised"], "extra": en["extra"],
            "key_detail": {k: key[k] for k in ("correlation", "runner_up", "method")},
            "section": {"first_bar": first, "end_bar": end, "start_s": round(t0, 3),
                        "end_s": round(t1, 3)},
            "version": PROFILE_VERSION, "source_sha256": sha,
            "limits": ["Key: chroma/profile correlation on other+bass stems of the played section; "
                       "key_conf is a correlation margin, not a probability.",
                       "Energy: weighted heuristic of loudness, drum onset rate, brightness, BPM, "
                       "chorus lift; not listener-validated."]}
    cache.write_text(json.dumps(prof, indent=1, ensure_ascii=False))
    return prof


# ---------------------------------------------------------------- transitions

ALLOW_HALF_DOUBLE = False


def bpm_gap(a: float, b: float) -> tuple[float, str]:
    """Smallest tempo gap allowing half/double time: compares b with a, 2a, a/2.
    The gap is measured in the faster frame (|2a - b|, not |a - b/2|), the
    conservative choice. Returns (gap, 'direct' | 'double' | 'half')."""
    options = [(abs(a - b), "direct")]
    if ALLOW_HALF_DOUBLE:      # off until mix.plan can render half/double-time blends
        options += [(abs(2 * a - b), "double"), (abs(a - 2 * b), "half")]
    return min(options, key=lambda o: (o[0], o[1] != "direct"))


def bpm_feasible(a: float, b: float, max_gap: float = MAX_BPM_GAP) -> bool:
    return bpm_gap(a, b)[0] <= max_gap + 1e-9


def _energy_term(step: float, direction: int) -> float:
    """1 for the preferred energy step, falling off otherwise.
    direction +1 (build): 0..+0.12 ideal, drops cost 1 per 0.15, big jumps mildly.
    direction -1 (descend): mirror image. 0: similar energy preferred."""
    if direction == 0:
        return max(0.0, 1.0 - abs(step) / 0.3)
    x = direction * step
    if x < 0:
        return max(0.0, 1.0 + x / 0.15)
    if x <= 0.12:
        return 1.0
    return max(0.3, 1.0 - (x - 0.12) / 0.4)


TRANSITION_WEIGHTS = {"bpm": 0.40, "key": 0.35, "energy": 0.25}


def transition_score(a: dict, b: dict, direction: int = 1) -> dict:
    """Score of blending profile ``a`` into ``b`` (0..1 when feasible).

    bpm: 1 - gap/10 (half/double pairs -0.1, they need a half-time blend);
    key: Camelot relation (same 1, adjacent .85, relative .8, diagonal .4, else 0),
    pulled toward 0.5 when either key confidence < 0.05 (or unknown);
    energy: ``_energy_term`` for the step b - a in ``direction``.
    An infeasible pair (> 10 BPM even with half/double) has feasible=False and
    score -inf.
    """
    gap, mode = bpm_gap(float(a["bpm"]), float(b["bpm"]))
    feasible = gap <= MAX_BPM_GAP + 1e-9
    s_bpm = max(0.0, 1.0 - gap / MAX_BPM_GAP) - (0.1 if mode != "direct" else 0.0)
    ca, cb = a.get("camelot"), b.get("camelot")
    if ca and cb:
        rel, dist = camelot_relation(ca, cb), camelot_distance(ca, cb)
        s_key = KEY_RELATION_SCORE.get(rel, 0.0)
        conf = min(float(a.get("key_conf") or 0.0), float(b.get("key_conf") or 0.0))
        s_key = 0.5 + min(1.0, conf / 0.05) * (s_key - 0.5)
    else:
        rel, dist, s_key = "unknown", None, 0.5
    step = float(b["energy"]) - float(a["energy"])
    s_en = _energy_term(step, direction)
    w = TRANSITION_WEIGHTS
    score = w["bpm"] * s_bpm + w["key"] * s_key + w["energy"] * s_en if feasible else -math.inf
    return {"from": a["id"], "to": b["id"], "bpm_a": a["bpm"], "bpm_b": b["bpm"],
            "bpm_gap": round(gap, 2), "bpm_mode": mode, "meet_bpm": None if not feasible else
            round((float(a["bpm"]) * (2 if mode == "double" else 1) +
                   float(b["bpm"]) * (2 if mode == "half" else 1)) / 2, 2),
            "feasible": feasible, "camelot_a": ca, "camelot_b": cb, "camelot_relation": rel,
            "camelot_distance": dist, "energy_a": a["energy"], "energy_b": b["energy"],
            "energy_step": round(step, 3),
            "parts": {"bpm": round(s_bpm, 3), "key": round(s_key, 3), "energy": round(s_en, 3)},
            "score": score if not feasible else round(score, 4)}


# ---------------------------------------------------------------- ordering

SHAPES = ("build", "descend", "peak_middle", "as_given")
SHAPE_WEIGHT = 2.0      # cost per unit |energy - positional target energy|
BREAK_PENALTY = 100.0   # per infeasible joint (dominates every other term)


def _targets(energies: list[float], shape: str) -> tuple[list[float], list[int]]:
    """Positional target energies and per-position transition direction (index k
    = direction of the transition INTO position k)."""
    e = sorted(energies)
    n = len(e)
    if shape == "build":
        return e, [1] * n
    if shape == "descend":
        return e[::-1], [-1] * n
    if shape == "peak_middle":
        left, right = [], []
        for i, v in enumerate(e):
            (left if i % 2 == 0 else right).append(v)
        t = left + right[::-1]
        peak = int(np.argmax(t))
        return t, [1 if k <= peak else -1 for k in range(n)]
    return list(energies), [0] * n


class _Problem:
    def __init__(self, profiles: list[dict], shape: str):
        self.p = profiles
        self.n = len(profiles)
        self.target, self.dirs = _targets([float(x["energy"]) for x in profiles], shape)
        self.trans = {}
        for d in set(self.dirs):
            m = [[0.0] * self.n for _ in range(self.n)]
            for i in range(self.n):
                for j in range(self.n):
                    if i != j:
                        s = transition_score(profiles[i], profiles[j], d)["score"]
                        m[i][j] = s if s != -math.inf else -BREAK_PENALTY
            self.trans[d] = m
        self.pos = [[-SHAPE_WEIGHT * abs(float(profiles[j]["energy"]) - self.target[k])
                     for k in range(self.n)] for j in range(self.n)]

    def edge(self, i: int, j: int, k: int) -> float:       # transition into position k
        return self.trans[self.dirs[k]][i][j]

    def objective(self, order: list[int]) -> float:
        s = sum(self.pos[j][k] for k, j in enumerate(order))
        return s + sum(self.edge(order[k - 1], order[k], k) for k in range(1, len(order)))


def _solve_dp(pr: _Problem, start: int | None, end: int | None) -> list[int]:
    n = pr.n
    full = (1 << n) - 1
    NEG = -math.inf
    dp = [[NEG] * n for _ in range(1 << n)]
    par = [[-1] * n for _ in range(1 << n)]
    for j in range(n):
        if (start is None or j == start) and (end is None or j != end or n == 1):
            dp[1 << j][j] = pr.pos[j][0]
    pop = [bin(m).count("1") for m in range(1 << n)]
    for mask in range(1, full + 1):
        row = dp[mask]
        k = pop[mask]
        if k >= n:
            continue
        for j in range(n):
            v = row[j]
            if v == NEG:
                continue
            for x in range(n):
                if mask >> x & 1:
                    continue
                if end is not None and x == end and k != n - 1:
                    continue
                nv = v + pr.edge(j, x, k) + pr.pos[x][k]
                nm = mask | (1 << x)
                if nv > dp[nm][x]:
                    dp[nm][x] = nv
                    par[nm][x] = j
    ends = [end] if end is not None else range(n)
    last = max(ends, key=lambda j: (dp[full][j], -j))
    order, mask = [], full
    while last != -1:
        order.append(last)
        prev = par[mask][last]
        mask ^= 1 << last
        last = prev
    return order[::-1]


def _beam(pr: _Problem, starts: list[int], end: int | None, width: int) -> list[int]:
    """Beam search over partial orders, keeping the best ``width`` (deduplicated
    by (set, last song) like the DP); ties broken by the order itself."""
    n = pr.n
    beam = {(1 << j, j): (pr.pos[j][0], (j,)) for j in starts}
    for k in range(1, n):
        nxt = {}
        for (mask, last), (val, order) in beam.items():
            for x in range(n):
                if mask >> x & 1 or (end is not None and x == end and k != n - 1):
                    continue
                v = val + pr.edge(last, x, k) + pr.pos[x][k]
                key = (mask | 1 << x, x)
                if key not in nxt or (v, order) > (nxt[key][0], nxt[key][1]):
                    nxt[key] = (v, order + (x,))
        beam = dict(sorted(nxt.items(), key=lambda kv: (-kv[1][0], kv[1][1]))[:width])
    return list(max(beam.values(), key=lambda vo: (vo[0], [-i for i in vo[1]]))[1])


def _improve(pr: _Problem, o: list[int], ok) -> tuple[list[int], float]:
    """Best-improvement 2-opt (segment reversal) + or-opt (move a block of 1-3,
    forward or reversed) until no move improves the objective."""
    n = len(o)
    val = pr.objective(o)
    while True:
        best_c, best_v = None, val + 1e-9
        for i in range(n - 1):
            for j in range(i + 1, n):
                c = o[:i] + o[i:j + 1][::-1] + o[j + 1:]
                if ok(c) and (v := pr.objective(c)) > best_v:
                    best_c, best_v = c, v
        for L in (1, 2, 3):
            for i in range(n - L + 1):
                rest = o[:i] + o[i + L:]
                for blk in ((o[i:i + L], o[i:i + L][::-1]) if L > 1 else (o[i:i + 1],)):
                    for p in range(len(rest) + 1):
                        c = rest[:p] + blk + rest[p:]
                        if c != o and ok(c) and (v := pr.objective(c)) > best_v:
                            best_c, best_v = c, v
        if best_c is None:
            return o, val
        o, val = best_c, best_v


def _solve_local(pr: _Problem, start: int | None, end: int | None, *,
                 beam_width: int = 400, kicks: int = 60, seed: int = 0) -> list[int]:
    """Greedy seeds (every allowed start) + a beam-search seed, each polished by
    ``_improve``; then iterated local search: ``kicks`` deterministic random
    double-bridge perturbations of the incumbent, kept when they end better.
    Seeded RNG, so the result is reproducible; still not guaranteed optimal."""
    n = pr.n

    def ok(o):
        return (start is None or o[0] == start) and (end is None or o[-1] == end)

    def greedy(first):
        order, left = [first], set(range(n)) - {first}
        while left:
            k = len(order)
            cand = [x for x in sorted(left) if not (end is not None and x == end and len(left) > 1)]
            nxt = max(cand, key=lambda x: (pr.edge(order[-1], x, k) + pr.pos[x][k], -x))
            order.append(nxt)
            left.discard(nxt)
        return order

    starts = [start] if start is not None else [j for j in range(n) if j != end or n == 1]
    seeds = sorted((greedy(s) for s in starts), key=lambda o: -pr.objective(o))[:3]
    seeds.append(_beam(pr, starts, end, width=beam_width))
    best, best_val = None, -math.inf
    for o in seeds:
        o, val = _improve(pr, o, ok)
        if val > best_val:
            best, best_val = o, val
    rng = np.random.default_rng(seed)
    lo, hi = (1 if start is not None else 0), (n - 1 if end is not None else n)
    if hi - lo >= 4:
        for _ in range(kicks):
            a, b, c = sorted(rng.choice(np.arange(lo + 1, hi), size=3, replace=False).tolist())
            o = best[:a] + best[b:c] + best[a:b] + best[c:]      # double bridge
            o, val = _improve(pr, o, ok)
            if val > best_val + 1e-9:
                best, best_val = o, val
    return best


def _solve(profiles: list[dict], shape: str, start, end) -> tuple[list[int], str]:
    ids = [p["id"] for p in profiles]
    si = ids.index(start) if start is not None else None
    ei = ids.index(end) if end is not None else None
    if shape == "as_given":
        return list(range(len(profiles))), "as_given"
    pr = _Problem(profiles, shape)
    if pr.n <= 12:
        return _solve_dp(pr, si, ei), "dp_subsets"
    return _solve_local(pr, si, ei), "greedy+beam seeds, 2-opt/or-opt, iterated (60 kicks)"


def _split(order: list[dict]) -> list[list[dict]]:
    segs = [[order[0]]]
    for a, b in zip(order, order[1:]):
        if bpm_feasible(a["bpm"], b["bpm"]):
            segs[-1].append(b)
        else:
            segs.append([b])
    return segs


def _reason(p: dict, chain: list[dict], everyone: list[dict], start, end) -> str:
    partners = [q for q in everyone if q is not p and bpm_feasible(p["bpm"], q["bpm"])]
    if not partners:
        near = min((q for q in everyone if q is not p), key=lambda q: bpm_gap(p["bpm"], q["bpm"])[0])
        g, mode = bpm_gap(p["bpm"], near["bpm"])
        return (f"no song within {MAX_BPM_GAP:g} BPM (incl. half/double); nearest {near['id']} "
                f"({near['bpm']:g} BPM, gap {g:.1f} {mode})")
    in_chain = [q["id"] for q in partners if q in chain]
    if not in_chain:
        return ("tempo-compatible only with songs outside the chosen chain: "
                + ", ".join(q["id"] for q in partners))
    fixed = " or the fixed start/end" if start is not None or end is not None else ""
    return (f"compatible with {', '.join(in_chain)} but cannot be inserted without a "
            f">{MAX_BPM_GAP:g} BPM jump{fixed}")


def plan_order(profiles: list[dict], *, energy_shape: str = "build", start: str | None = None,
               end: str | None = None, require_feasible: bool = True) -> dict:
    """Order songs to maximise the summed transition score plus an energy-shape term.

    Objective = sum of ``transition_score`` (direction from the shape) minus
    ``SHAPE_WEIGHT`` x |energy - positional target| per song, where the targets
    are the set's own energies sorted for the shape (ascending for 'build', so
    the highest-energy song goes last), minus ``BREAK_PENALTY`` per >10 BPM
    joint. Exact DP over subsets for <= 12 songs; otherwise greedy seeds +
    2-opt/or-opt local search (deterministic, not guaranteed optimal).
    'as_given' keeps the input order and only scores it.

    When the set cannot be chained without a >10 BPM jump: with
    ``require_feasible`` the returned ``order`` is the best feasible chain (the
    one holding the fixed start/end song if given, else the longest), re-planned
    on its own; the other chains are in ``segments`` and every song outside
    ``order`` is listed in ``unplaced`` with a reason. Without it, ``order``
    holds every song and the infeasible joints are flagged (hard cuts).
    """
    if energy_shape not in SHAPES:
        raise ValueError(f"energy_shape must be one of {SHAPES}")
    profiles = list(profiles)
    if not profiles:
        return {"order": [], "transitions": [], "segments": [], "unplaced": [], "total_score": 0.0}
    ids = [p["id"] for p in profiles]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate song ids")
    for s in (start, end):
        if s is not None and s not in ids:
            raise ValueError(f"fixed song {s!r} not in the set")
    if start is not None and start == end and len(profiles) > 1:
        raise ValueError("start and end must differ")
    by_id = {p["id"]: p for p in profiles}
    idx, method = _solve(profiles, energy_shape, start, end)
    full = [profiles[i] for i in idx]
    segs = _split(full)
    notes = []
    chosen = full
    if len(segs) > 1 and require_feasible:
        def rank(seg):
            has = sum(x is not None and any(p["id"] == x for p in seg) for x in (start, end))
            return (has, len(seg), -segs.index(seg))
        chosen = max(segs, key=rank)
        cids = {p["id"] for p in chosen}
        s2 = start if start in cids else None
        e2 = end if end in cids else None
        for name, fixed in (("start", start), ("end", end)):
            if fixed is not None and fixed not in cids:
                notes.append(f"fixed {name} {fixed} could not be kept in a feasible chain")
        if energy_shape != "as_given":
            sub = [p for p in profiles if p["id"] in cids]
            sidx, method = _solve(sub, energy_shape, s2, e2)
            chosen = [sub[i] for i in sidx]
            if len(_split(chosen)) > 1:        # fixed endpoints forced a break inside the chain
                parts = _split(chosen)
                chosen = max(parts, key=lambda s: (any(p["id"] in (s2, e2) for p in s), len(s)))
    order_ids = [p["id"] for p in chosen]
    if energy_shape == "as_given":
        dirs = [0] * len(chosen)
    else:
        _, dirs = _targets([float(p["energy"]) for p in chosen], energy_shape)
    transitions = [transition_score(a, b, dirs[k + 1]) for k, (a, b) in enumerate(zip(chosen, chosen[1:]))]
    unplaced = [{"id": p["id"], "title": p.get("title"), "bpm": p["bpm"],
                 "reason": _reason(p, chosen, profiles, start, end)}
                for p in profiles if p["id"] not in order_ids] if require_feasible else []
    tsum = sum(t["score"] for t in transitions if t["feasible"])
    if energy_shape == "as_given":
        shape_pen = 0.0
    else:
        tg, _ = _targets([float(p["energy"]) for p in chosen], energy_shape)
        shape_pen = sum(SHAPE_WEIGHT * abs(float(p["energy"]) - tg[k]) for k, p in enumerate(chosen))
    breaks = sum(not t["feasible"] for t in transitions)
    return {"order": order_ids, "titles": [by_id[i].get("title") for i in order_ids],
            "energy_shape": energy_shape, "method": method, "start": start, "end": end,
            "feasible": len(segs) == 1, "breaks": breaks,
            "transitions": transitions,
            "segments": [[p["id"] for p in s] for s in segs],
            "unplaced": unplaced,
            "transition_score_sum": round(tsum, 4), "shape_penalty": round(shape_pen, 4),
            "total_score": round(tsum - shape_pen - BREAK_PENALTY * breaks, 4),
            "notes": notes + ["Heuristic: scores rank options; they do not certify a musical result.",
                              "Half/double-time joints need the mixer to blend in the doubled "
                              "frame; mix.plan compares raw BPMs."]}


# ---------------------------------------------------------------- CLI

def profile_table(profiles: list[dict]) -> str:
    rows = ["| id | title | bpm | key | camelot | key_conf | energy | LUFS | onsets/s | centroid Hz | lift dB |",
            "| --- | --- | ---: | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for p in profiles:
        c = p["components"]
        rows.append(f"| {p['id']} | {p['title']} | {p['bpm']:.1f} | {p['key']} | {p['camelot']} | "
                    f"{p['key_conf']:.3f} | {p['energy']:.3f} | {c['loudness_lufs']} | "
                    f"{c['onset_rate']} | {c['centroid_hz']:.0f} | {c['chorus_lift_db']} |")
    return "\n".join(rows)


def order_table(plan: dict, profiles: list[dict]) -> str:
    by = {p["id"]: p for p in profiles}
    rows = ["| # | id | title | bpm | camelot | energy | from prev: BPM gap | key relation | energy step | score |",
            "| ---: | --- | --- | ---: | --- | ---: | --- | --- | ---: | ---: |"]
    for k, i in enumerate(plan["order"]):
        p = by[i]
        if k == 0:
            tail = "| | | | |"
        else:
            t = plan["transitions"][k - 1]
            gap = f"{t['bpm_gap']:.1f}" + ("" if t["bpm_mode"] == "direct" else f" ({t['bpm_mode']})")
            sc = "BREAK" if not t["feasible"] else f"{t['score']:.3f}"
            tail = f"| {gap} | {t['camelot_relation']} | {t['energy_step']:+.3f} | {sc} |"
        rows.append(f"| {k + 1} | {i} | {p['title']} | {p['bpm']:.1f} | {p['camelot']} | "
                    f"{p['energy']:.3f} {tail}")
    out = "\n".join(rows)
    out += f"\n\nTotal score {plan['total_score']} (transitions {plan['transition_score_sum']}, " \
           f"shape penalty {plan['shape_penalty']}; method {plan['method']})."
    if len(plan["segments"]) > 1:
        out += "\n\nFeasible chains (split at >10 BPM joints): " + \
               " / ".join(" ".join(s) for s in plan["segments"])
    for u in plan["unplaced"]:
        out += f"\n* Unplaced {u['id']} {u['title']} ({u['bpm']:g} BPM): {u['reason']}"
    return out


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="python -m djai.lean.setplan",
                                 description="Profile analysed songs and propose a set order.")
    ap.add_argument("--work", default="/home/claude/work")
    ap.add_argument("--songs", nargs="*", help="song numbers (default: every analysed song)")
    ap.add_argument("--shape", choices=SHAPES, default="build")
    ap.add_argument("--start")
    ap.add_argument("--end")
    ap.add_argument("--allow-infeasible", action="store_true",
                    help="keep every song, flagging >10 BPM joints as hard cuts")
    ap.add_argument("--force", action="store_true", help="recompute cached profiles")
    ap.add_argument("--out", help="also write the tables as Markdown to this path")
    args = ap.parse_args(argv)
    work = Path(args.work)
    songs = args.songs or sorted(p.parent.name for p in (work / "tracks").glob("*/analysis.json"))
    profiles = []
    for s in songs:
        nn = f"{int(s):02d}"
        if not (work / "tracks" / nn / "analysis.json").exists():
            print(f"skip {nn}: no analysis.json")
            continue
        profiles.append(song_profile(nn, work, force=args.force))
    norm = lambda x: None if x is None else f"{int(x):02d}"
    plan = plan_order(profiles, energy_shape=args.shape, start=norm(args.start), end=norm(args.end),
                      require_feasible=not args.allow_infeasible)
    text = (f"## Song profiles ({len(profiles)} songs)\n\n{profile_table(profiles)}\n\n"
            f"## Proposed order (shape: {args.shape})\n\n{order_table(plan, profiles)}\n")
    print(text)
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(text)


if __name__ == "__main__":
    main()
