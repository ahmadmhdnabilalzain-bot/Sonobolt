"""Free CPU measurement of the mastering stage (``djai.lean.mastering``) on audio files or, with none given, on
synthetic pseudo-tracks. Prints, per file and genre family: input PLR, then true peak, integrated LUFS, max short-term
LUFS, PLR, the target band and whether the ceiling and the PLR band were met, plus the limiter's work.

    python tools/qa/measure_mastering.py [--family house|rock|...] [files ...]

Reads files only; writes nothing and never touches the originals. This is a measurement on the files given, not a
listening test."""
from __future__ import annotations

import argparse
import json
import time

import numpy as np

from djai.lean import mastering


def synthetic(secs: int = 60, rate: int = 44100) -> np.ndarray:
    rng = np.random.default_rng(0)
    n = rate * secs
    t = np.arange(n) / rate
    kick = np.sin(2 * np.pi * 55 * t) * np.exp(-((t * 2) % 1.0) * 12) * 0.9
    hat = rng.standard_normal(n) * 0.05 * np.exp(-((t * 4) % 1) * 30)
    pad = 0.12 * np.sin(2 * np.pi * 220 * t) + 0.08 * np.sin(2 * np.pi * 330 * t)
    x = (kick + hat + pad) * np.where(t > secs / 2, 1.0, 0.6)
    x = np.stack([x, 0.97 * x], 1).astype(np.float32)
    return x / np.abs(x).max() * np.float32(10 ** (-3.1 / 20))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="*")
    ap.add_argument("--family", action="append", help="genre family (repeatable); default: house, rock and unknown")
    a = ap.parse_args()
    fams = a.family or ["house", "rock", None]
    items = []
    if a.files:
        import soundfile as sf
        for f in a.files:
            x, rate = sf.read(f, dtype="float32", always_2d=True)
            items.append((f, x, rate))
    else:
        items.append(("synthetic pseudo-track (60 s)", synthetic(), 44100))
    for name, x, rate in items:
        for fam in fams:
            y = np.array(x, np.float32)
            t0 = time.time()
            r = mastering.master_buffer(y, rate, fam)
            keep = {k: r[k] for k in ("mode", "passes", "pre_gain_db", "true_peak_dbtp", "integrated_lufs",
                                      "max_short_term_lufs", "plr_db", "ceiling_met", "plr_met",
                                      "max_gain_reduction_db", "fraction_limited", "clip_count", "automated_checks_passed",
                                      "failed_checks") if k in r}
            if "spectral" in r:
                keep["spectral_max_drift_db"] = r["spectral"].get("max_abs_drift_db")
                keep["ab_peak_reduction_db"] = r["matched_loudness_ab"].get("peak_reduction_db")
                keep["transient_median_crest_change_db"] = r["transients"].get("median_crest_change_db")
                keep["limiter"] = r["limiter"]
            print(json.dumps({"file": name, "family": fam, "input": r["input"], "target": r["target"], **keep,
                              "seconds": round(time.time() - t0, 1)}))


if __name__ == "__main__":
    main()
