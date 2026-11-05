"""Study full DJ sets: find the transitions and write their numbers to a local JSON.

    python tools/qa/study_mixes.py SET.mp3 [SET2.wav ...] --out DIR_OUTSIDE_GIT/study.json
        [--tracks N] [--tracklist TIMES.txt]

``--tracks N``: the set has N songs. ``--tracklist``: one start time per line, ``mm:ss`` or ``h:mm:ss`` first; the
rest of each line (a name) is ignored and never stored; it applies to every set given, so pass one set with it.
Without either, peaks are kept by height.

Output: numbers only, under a content hash, never audio, names, lyrics or file names. The tool refuses a path
inside a git work tree. Measure names match ``ears/standards.json`` so the ``percentiles`` can become ranges in
``ears/reference_transitions.json`` once a person has read them.

Method. Boundaries: Foote novelty (checkerboard kernel, half width 30 s) on log-mel plus chroma at one frame per
second. Overlap: each second's band powers are fitted (non-negative least squares) as a mix of two profiles,
40-80 s before and after the boundary; the overlap is where both weigh more than 2 % of their peak power.
Tempo: librosa's beat tracker either side. Bars assume 4/4, with beat one taken from the strongest low-band
accent over four beats, and its contrast is reported.

Limits. Human annotators of real sets disagree by about 9 s (Kim et al. 2020), so a boundary is a neighbourhood. Slow
blends between similar songs have weak novelty, and a change inside one song can read as a boundary; without a
tracklist expect both errors. The overlap fit assumes each song's tone colour holds steady for over a minute; on our own short DJ edits it
was off by up to 5x (66 s against a true 13 s), so read overlap numbers as rough until checked on real sets. The beat tracker makes octave errors,
which ``tempo_move_pct`` tolerates and ``bpm_before`` does not. The phrase count is a
guess without structure analysis. There is no vocal separation here, so who sings is not measured: ``harmonic_share``
is only harmonic energy over total. Loads each set into memory (about 300 MB an hour).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

import librosa
import numpy as np
from scipy.optimize import nnls
from scipy.signal import find_peaks

from djai.lean.ears.common import SR, _py, short_term_lufs
from djai.lean.ears.transition_judge import BANDS, _cos, _tempo_gap, band_path, energy_path, note_profile, sound_likeness

KERNEL_S = 30
MIN_TRACK_S = 60
PROFILE_S = (40, 80)
OVERLAP_SHARE = 0.02                  # of each profile's peak power: about 17 dB down, audible under the other song
MEASURES = ("seconds_overlap", "overlap_bars", "tempo_move_pct", "dip_lu", "bulge_lu", "rise_lu", "fall_lu", "net_step_lu",
            "notes_shared", "sound_like_out", "sound_like_in")


def outside_git(path: Path) -> bool:
    folder = path.resolve().parent
    while not folder.exists():
        folder = folder.parent
    try:
        r = subprocess.run(["git", "-C", str(folder), "rev-parse", "--is-inside-work-tree"], capture_output=True, text=True)
    except OSError:
        return True
    return r.stdout.strip() != "true"


def frames_per_second(y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(mel power, chroma) per second: (40, n), (12, n)."""
    S = np.abs(librosa.stft(y, n_fft=2048, hop_length=SR // 4)) ** 2
    mel = librosa.feature.melspectrogram(S=S, sr=SR, n_mels=40)
    chroma = librosa.feature.chroma_stft(S=S, sr=SR, n_chroma=12)
    n = mel.shape[1] // 4
    return (mel[:, :n * 4].reshape(40, n, 4).mean(axis=2), chroma[:, :n * 4].reshape(12, n, 4).mean(axis=2))


def novelty(mel: np.ndarray, chroma: np.ndarray) -> np.ndarray:
    f = np.vstack((librosa.power_to_db(mel + 1e-10) / 20.0, chroma / (chroma.sum(axis=0, keepdims=True) + 1e-9) * 3.0))
    f = f - f.mean(axis=1, keepdims=True)
    f /= np.linalg.norm(f, axis=0, keepdims=True) + 1e-9
    n, k = f.shape[1], KERNEL_S
    nov = np.zeros(n)
    c = np.cumsum(np.hstack((np.zeros((f.shape[0], 1)), f)), axis=1)          # sums of each side, quick to slide
    for t in range(k, n - k):
        a, b = c[:, t] - c[:, t - k], c[:, t + k] - c[:, t]
        nov[t] = 1.0 - _cos(a, b)
    return nov


def boundaries(nov: np.ndarray, tracks: int | None = None, times: list[float] | None = None) -> list[float]:
    if times:                                       # a tracklist is rough: take the strongest change near each time
        return [max(range(max(0, int(t) - 30), min(len(nov), int(t) + 31)), key=lambda i: nov[i]) * 1.0 for t in times]
    peaks, props = find_peaks(nov, distance=MIN_TRACK_S, height=0.0)
    inside = (peaks > 2 * KERNEL_S) & (peaks < len(nov) - 2 * KERNEL_S)     # the kernel's edge reads as a peak
    peaks, props = peaks[inside], {"peak_heights": props["peak_heights"][inside]}
    if tracks:
        keep = np.argsort(props["peak_heights"])[-(tracks - 1):] if tracks > 1 else []
        return sorted(float(peaks[i]) for i in keep)
    h = props["peak_heights"]
    edge = float(np.median(nov[nov > 0]) + 1.5 * (np.percentile(nov[nov > 0], 75) - np.median(nov[nov > 0]))) if (nov > 0).any() else 0.0
    return sorted(float(p) for p, v in zip(peaks, h) if v >= edge)


def overlap_span(mel: np.ndarray, t: float) -> tuple[float, float, list, list]:
    """Where both songs weigh in around boundary ``t``: (start s, end s, weights before, weights after)."""
    n = mel.shape[1]
    t = int(t)
    A = mel[:, max(0, t - PROFILE_S[1]):max(1, t - PROFILE_S[0])]
    B = mel[:, min(n - 1, t + PROFILE_S[0]):min(n, t + PROFILE_S[1])]
    if A.shape[1] < 5 or B.shape[1] < 5:
        return float(t), float(t), [], []
    p = np.stack((A.mean(axis=1), B.mean(axis=1)), axis=1)
    p /= np.linalg.norm(p, axis=0, keepdims=True) + 1e-12
    lo, hi = max(0, t - PROFILE_S[0]), min(n, t + PROFILE_S[0])
    w = np.array([nnls(p, mel[:, i])[0] for i in range(lo, hi)]).T
    w = np.apply_along_axis(lambda v: np.convolve(v, np.ones(5) / 5, mode="same"), 1, w)
    both = (w[0] > OVERLAP_SHARE * w[0].max()) & (w[1] > OVERLAP_SHARE * w[1].max())
    idx = np.flatnonzero(both)
    if not len(idx):
        return float(t), float(t), w[0].tolist(), w[1].tolist()
    runs = np.split(idx, np.flatnonzero(np.diff(idx) > 1) + 1)           # the run nearest the boundary
    run = min(runs, key=lambda r: min(abs(r[0] + lo - t), abs(r[-1] + lo - t)))
    return float(run[0] + lo), float(run[-1] + lo + 1), w[0].tolist(), w[1].tolist()


def bar_grid(y: np.ndarray) -> dict:
    """Tempo and estimated downbeats of a passage (4/4 assumed). Times in seconds from its start."""
    if len(y) < SR * 8:
        return {}
    tempo, beats = librosa.beat.beat_track(y=y, sr=SR, units="time")
    beats = np.asarray(beats)
    if len(beats) < 8:
        return {}
    low = librosa.onset.onset_strength(y=librosa.effects.preemphasis(y, coef=-0.97), sr=SR, hop_length=512)
    strength = low[np.clip((beats * SR / 512).astype(int), 0, len(low) - 1)]
    fold = np.array([strength[i::4].mean() for i in range(4)])
    i = int(np.argmax(fold))
    return {"bpm": round(float(np.atleast_1d(tempo)[0]), 2), "beats": beats, "downbeats": beats[i::4],
            "beat_one_contrast": round(float(fold[i] / (fold.mean() + 1e-9)), 3)}


def harmonic_share(y: np.ndarray) -> float | None:
    if len(y) < SR:
        return None
    h, p = librosa.effects.hpss(y)
    e = float(np.sum(h ** 2) + np.sum(p ** 2))
    return round(float(np.sum(h ** 2)) / e, 3) if e > 0 else None


def band_envelope(y: np.ndarray, hop_s: float = 2.0) -> dict:
    """dB per band every ``hop_s`` seconds, against that band's own median: how each band moves."""
    out = {}
    S = np.abs(librosa.stft(y, n_fft=2048, hop_length=int(hop_s * SR))) ** 2
    fq = librosa.fft_frequencies(sr=SR, n_fft=2048)
    for name, lo, hi in BANDS:
        v = 10 * np.log10(S[(fq >= lo) & (fq < hi)].sum(axis=0) + 1e-12)
        out[name] = np.round(v - np.median(v), 1).tolist()
    return out


def study_transition(y: np.ndarray, mel: np.ndarray, t: float) -> dict:
    a, b, _, _ = overlap_span(mel, t)
    wing = PROFILE_S[0] * SR
    i0, i1 = max(0, int(a * SR) - wing), min(len(y), int(b * SR) + wing)
    pre, join, post = y[i0:int(a * SR)], y[int(a * SR):int(b * SR)], y[int(b * SR):i1]
    if len(join) < SR:                              # a hard cut: read the sides against a short window around it
        c = int(t * SR)
        join = y[max(0, c - SR):c + SR]
    g0, g1 = bar_grid(pre), bar_grid(post)
    m = {"boundary_s": round(t, 1), "overlap_start_s": a, "overlap_end_s": b, "seconds_overlap": b - a}
    tt, ll = short_term_lufs(y[i0:i1], SR, win_s=3.0, hop_s=0.5)
    m.update(energy_path(tt + i0 / SR, ll, a, b))
    m.update(band_path(pre, join, post))
    m.update(sound_likeness(pre, join, post))
    m["band_envelope_2s"] = band_envelope(y[i0:i1])
    m["harmonic_share"] = {"before": harmonic_share(pre), "join": harmonic_share(join), "after": harmonic_share(post)}
    na, nb = note_profile(pre), note_profile(post)
    if na is not None and nb is not None:
        m["notes_shared"] = round(_cos(na, nb), 3)
    if g0 and g1:
        m["bpm_before"], m["bpm_after"] = g0["bpm"], g1["bpm"]
        m["tempo_move_pct"] = round(_tempo_gap(g1["bpm"] / max(g0["bpm"], 1.0)), 2)
    if g0:
        bar = 240.0 / max(g0["bpm"], 1.0)
        bars = (b - a) / bar
        m["overlap_bars"] = round(bars, 2)
        m["overlap_on_4_bar_count"] = bool(abs(bars - 4 * round(bars / 4)) <= 0.5) and b > a
        # where the overlap starts against the bars before it: a downbeat grid carried forward
        dist = ((a - i0 / SR) - g0["downbeats"][-1]) % bar
        m["start_beats_from_downbeat"] = round(min(dist, bar - dist) / (bar / 4), 2)
        m["beat_one_contrast"] = g0["beat_one_contrast"]
    return m


def study_mix(path: Path, tracks: int | None = None, times: list[float] | None = None, y: np.ndarray | None = None) -> dict:
    h = hashlib.sha256()
    if y is None:
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        y, _ = librosa.load(path, sr=SR, mono=True)
    else:
        h.update(np.asarray(y).tobytes())
    y = np.asarray(y, np.float32)
    mel, chroma = frames_per_second(y)
    found = boundaries(novelty(mel, chroma), tracks, times)
    return {"id": h.hexdigest()[:16], "duration_s": round(len(y) / SR, 1),
            "boundary_source": "tracklist" if times else "track count" if tracks else "novelty height",
            "transitions": [_py(study_transition(y, mel, t)) for t in found]}


def percentiles(mixes: list[dict]) -> dict:
    out = {}
    for name in MEASURES:
        v = [t[name] for m in mixes for t in m["transitions"] if isinstance(t.get(name), (int, float))]
        if v:
            out[name] = {"n": len(v), **{f"p{p}": round(float(np.percentile(v, p)), 3) for p in (10, 50, 90)}}
    return out


def parse_times(text: str) -> list[float]:
    out = []
    for line in text.splitlines():
        m = re.match(r"\s*(?:(\d+):)?(\d+):(\d+(?:\.\d+)?)", line)
        if m:
            out.append(int(m[1] or 0) * 3600 + int(m[2]) * 60 + float(m[3]))
    return out[1:] if out and out[0] < 1.0 else out          # the first song's start is no transition


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("mixes", nargs="+", type=Path)
    ap.add_argument("--out", type=Path, required=True, help="local JSON, outside any git work tree")
    ap.add_argument("--tracks", type=int)
    ap.add_argument("--tracklist", type=Path)
    a = ap.parse_args(argv)
    if not outside_git(a.out):
        ap.error(f"{a.out} is inside a git work tree: study numbers stay local")
    times = parse_times(a.tracklist.read_text(encoding="utf-8")) if a.tracklist else None
    mixes = [study_mix(p, a.tracks, times) for p in a.mixes]
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps({"tool": "study_mixes", "version": 1, "limits": __doc__.split("Limits. ")[1].strip(),
                                 "mixes": mixes, "percentiles": percentiles(mixes)}, indent=1), encoding="utf-8")
    print(f"{sum(len(m['transitions']) for m in mixes)} transitions from {len(mixes)} set(s) -> {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
