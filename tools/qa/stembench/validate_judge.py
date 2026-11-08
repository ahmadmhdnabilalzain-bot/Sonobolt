"""Validation table for the full-range stem judge (``djai.lean.ears.stemcheck_full``, METHOD-REVERSE J4).

Builds separations of bench songs whose true stems are known, reads each with the judge's leak measure and with
truth mode, and writes, per stem layout and leak pair, the Spearman correlation between the two across all
separations. The judge counts a pair only where rho >= 0.6 (``stemcheck_full.validated``).

    python tools/qa/stembench/validate_judge.py [OUT.json] [--songs 4] [--dur 30]

Default OUT is the judge's own ``stemcheck_validation.json``. Synthetic songs only (code-synthesised kit, formant
voice, an 808-style sub bass added here): a pair that tracks truth here is not shown to track it on real
recordings. Rebuild it on MUSDB18-HQ clips (truth plus each model's estimates) once those are measured.
"""
from __future__ import annotations

import argparse
import json
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from scipy.signal import istft, stft

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench as B  # noqa: E402

from djai.lean.ears import stemcheck_full as F  # noqa: E402

RATE = B.RATE


def with_bass(song: dict, f0: float = 42.0, level_db: float = -3.0) -> dict:
    """The song plus an 808-style ``bass`` stem: a 42 Hz sine on every half bar with a 5 ms rise and 0.5 s decay,
    almost all below 60 Hz, ``level_db`` re the melody. The mix is rebuilt so the stems still sum to it."""
    n = len(song["mix"])
    beat = 60.0 / song["bpm"]
    t = np.arange(n) / RATE
    ph = t % (2 * beat)
    y = np.sin(2 * np.pi * f0 * t) * np.minimum(ph / 0.005, 1.0) * np.exp(-ph / 0.5)
    m = song["stems"]["melody"]
    y *= np.sqrt(np.mean(m ** 2) / (np.mean(y ** 2) + 1e-20)) * 10 ** (level_db / 20)
    st = {**song["stems"], "bass": np.column_stack((y, y)).astype(np.float32)}
    return {**song, "stems": st, "mix": sum(st.values()).astype(np.float32)}


def projection_debleed(st: dict, mix, target="drums", ref="vocals", k: float = 1.0, lo: float = 150.0) -> dict:
    """METHOD-REVERSE 5.3: in octave bands from ``lo`` (no de-bleed below 150 Hz) and 2 s blocks, subtract alpha x
    ref from target, alpha = clip(k Re<A, B> / <B, B>, 0, 1); the melody takes the difference so the stems still
    sum to the mix. ``k`` = 1 is the filter as specified; ``k`` > 1 over-subtracts."""
    n = 4096
    A = stft(st[target], RATE, nperseg=n, noverlap=n * 3 // 4, axis=0)[2]
    R = stft(st[ref], RATE, nperseg=n, noverlap=n * 3 // 4, axis=0)[2]
    out = A.copy()
    edges = np.unique(np.round(lo * 2.0 ** np.arange(0, 8) * n / RATE).astype(int))
    blk = int(2.0 * RATE / (n // 4))
    for a, b in zip(edges[:-1], edges[1:]):
        for t in range(0, A.shape[-1], blk):
            sa, sr = A[a:b, ..., t:t + blk], R[a:b, ..., t:t + blk]
            al = np.clip(k * np.sum((sa * np.conj(sr)).real) / (np.sum(np.abs(sr) ** 2) + 1e-20), 0.0, 1.0)
            out[a:b, ..., t:t + blk] = sa - al * sr
    y = np.asarray(istft(out, RATE, nperseg=n, noverlap=n * 3 // 4, freq_axis=0, time_axis=-1)[1])
    y = y.T if y.ndim == 2 and y.shape[0] == 2 else y
    d = np.zeros_like(st[target])
    d[:min(len(d), len(y))] = y[:len(d)]
    res = {**st, target: d.astype(np.float32)}
    res["melody"] = (mix - sum(v for k_, v in res.items() if k_ != "melody")).astype(np.float32)
    return res


def separations(song: dict, seed: int) -> list[tuple[str, dict]]:
    """Truth, oracle-mask separations at three leak amounts, the de-bleed as specified and over-subtracting, and
    three single injections at random pairs and levels (so each pair's level varies on its own)."""
    T, X = song["stems"], song["mix"]
    rng = np.random.default_rng(seed)
    out = [("truth", T)]
    for lk in (0.05, 0.12, 0.25):
        out.append((f"mask {lk}", B.mask_separator(T, X, leak=lk)))
    m = B.mask_separator(T, X, leak=0.12)
    out += [("mask 0.12 debleed k1", projection_debleed(m, X)), ("mask 0.12 debleed k2", projection_debleed(m, X, k=2.0))]
    names = list(T)
    for _ in range(3):
        s, d = rng.choice(names, 2, replace=False)
        lvl = float(rng.uniform(-40, -15))
        out.append((f"inject {s}>{d} {lvl:.0f}", B.inject(T, str(s), str(d), lvl)))
    return out


def three_stem(st: dict) -> dict:
    return {"drums": st["drums"], "vocals": st["vocals"], "melody": st["melody"] + st["bass"]}


def _song_items(args) -> list[tuple[dict, dict]]:
    i, dur = args
    song = with_bass(B.build_song(i, dur=dur, lib=None))
    out = []
    for name, est in separations(song, i):
        for lay, e, t in (("4", est, song["stems"]), ("3", three_stem(est), three_stem(song["stems"]))):
            it = {"layout": lay, "judge": F.leaks(e, RATE), "truth": F.truth_scores(e, t, RATE)}
            row = {"song": i, "separation": name, "layout": lay,
                   "judge_db": {p: round(v["re_stem_db"], 1) for p, v in it["judge"].items()},
                   "truth_db": {p: round(it["truth"][p.split("_in_")[1]]["interference_db"][p.split("_in_")[0]], 1)
                                for p in it["judge"]}}
            out.append((it, row))
        print(f"song {i}: {name}", flush=True)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("out", nargs="?", default=str(F.VALIDATION_FILE))
    ap.add_argument("--songs", type=int, default=4)
    ap.add_argument("--dur", type=float, default=30.0)
    a = ap.parse_args(argv)
    with Pool(a.songs) as pool:                       # one process per song; results in song order
        done = [x for per in pool.map(_song_items, [(i, a.dur) for i in range(a.songs)]) for x in per]
    table = {**F.validation_table([it for it, _ in done]),
             "source": f"tools/qa/stembench/validate_judge.py: {a.songs} synthetic bench songs of {a.dur:.0f} s with an "
                       "808-style bass, 9 separations each (truth, oracle masks, de-bleed, injections). Synthetic only.",
             "items": [row for _, row in done]}
    Path(a.out).write_text(json.dumps(table, indent=1), encoding="utf-8")
    for lay, ps in table["pairs"].items():
        print(lay, {p: v["rho"] for p, v in ps.items()})
    return 0


if __name__ == "__main__":
    sys.exit(main())
