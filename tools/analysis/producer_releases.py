"""The middle and the range of released recordings, for the producer's standards. Only numbers leave: no name, no number
of a song.

    python tools/analysis/producer_releases.py FOLDER OUT.json [--jobs 4]

FOLDER holds finished recordings (mp3, flac, wav). Of each one the loud quarter of its 8 second windows (hop 4 s, at least
three) is measured with ``producer/passage.py`` and the middle window value is the recording's figure; ``lufs`` is the
loudness of those windows and ``song_lufs`` of the whole. OUT gets the 10th, 50th and 90th percentile over recordings.
Limits: compressed sources; whatever was released, well mastered or not; loud windows stand for "the drop or the chorus".
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from math import gcd
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

from djai.lean.producer import passage
from djai.lean.producer.render_mix import loudness

RATE = 44100
NAMES = ("slope_db_oct", "sub_db", "low_mid_db", "peak_over_average_db", "low_side_db", "correlation", "mono_loss_db", "lufs", "song_lufs")


def one(path: str) -> dict | None:
    x, rate = sf.read(path, dtype="float32", always_2d=True)
    x = np.repeat(x[:, :1], 2, axis=1) if x.shape[1] == 1 else x[:, :2]
    if rate != RATE:
        x = resample_poly(x, RATE // gcd(RATE, rate), rate // gcd(RATE, rate), axis=0).astype(np.float32)
    size, hop = 8 * RATE, 4 * RATE
    starts = list(range(0, max(len(x) - size, 0) + 1, hop))
    loud = sorted(starts, key=lambda a: -float(np.mean(np.square(x[a:a + size]))))[:max(len(starts) // 4, 3)]
    got = [f for a in loud if (f := passage.figures(x[a:a + size], RATE))]
    if not got:
        return None
    out = {k: float(np.median([f[k] for f in got])) for k in NAMES if k in got[0]}
    out["lufs"] = float(np.median([v for a in loud if (v := loudness(x[a:a + size], RATE)) is not None]))
    out["song_lufs"] = loudness(x, RATE)
    out["thirds_db"] = np.median([f["thirds_db"] for f in got], axis=0).tolist()
    return out


def spread(values) -> list[float]:
    return [round(float(v), 2) for v in np.percentile(values, (10, 50, 90), axis=0).T.tolist()]


def summary(songs: list[dict]) -> dict:
    third = np.array([s["thirds_db"] for s in songs])
    return {"what": "released recordings, loud passages; numbers only (tools/analysis/producer_releases.py)",
            "recordings": len(songs), "percentiles": [10, 50, 90],
            "figures": {k: spread([s[k] for s in songs]) for k in NAMES},
            "centres_hz": [round(c) for c in passage.CENTRES],
            "thirds_db": [spread(third[:, i]) for i in range(third.shape[1])]}


def main(argv: list[str]) -> int:
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("folder")
    a.add_argument("out")
    a.add_argument("--jobs", type=int, default=4)
    args = a.parse_args(argv)
    files = sorted(str(p) for p in Path(args.folder).iterdir() if p.suffix.lower() in (".mp3", ".flac", ".wav"))
    with ProcessPoolExecutor(args.jobs) as pool:
        songs = [s for s in pool.map(one, files) if s]
    Path(args.out).write_text(json.dumps(summary(songs), indent=1) + "\n", encoding="utf-8")
    print(f"{len(songs)} of {len(files)} recordings measured")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
