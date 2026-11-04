"""Does the learned ear separate better from worse? (DJAI-127)

python tools/qa/learned_ear_eval.py OUT.json --work WORK_DIR --mix NAME [--mix NAME ...] --songs 31,32,...

Scores, with the same 10 s windows the critic uses: the critic's solo and transition windows of
each mix (``--learned``, ``write=False`` so nothing in the render dir changes), several windows of
each original master (control, should score high), and the same master windows after known damage
(a bad control: the model must drop on these or it has no ear at all). The stats are read from OUT.json.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfiltfilt

from djai.lean.ears import learned
from djai.lean.ears.report import critique

WINDOW_FRACTIONS = (0.25, 0.5, 0.75)
CLIP_GAIN = 20.0
LOWPASS_HZ = 2500.0


def _window(path: Path, centre_fraction: float, offset_s: float = 0.0) -> tuple[np.ndarray, int]:
    info = sf.info(str(path))
    start = int((info.duration * centre_fraction + offset_s - learned.WINDOW_S / 2) * info.samplerate)
    x, rate = sf.read(str(path), start=start, frames=int(learned.WINDOW_S * info.samplerate), always_2d=True)
    return x.astype(np.float32), rate


def _clip(x):
    return np.clip(x * CLIP_GAIN, -1.0, 1.0)


def _lowpass(x, rate):
    return sosfiltfilt(butter(4, LOWPASS_HZ, "low", fs=rate, output="sos"), x, axis=0).astype(np.float32)


def _clash(a, b):
    """Two songs summed with no beat match, level match or EQ: a train wreck."""
    n = min(len(a), len(b))
    return np.clip(0.7 * (a[:n] + b[:n]), -1.0, 1.0)


def controls(work: Path, songs: list[str]) -> list[dict]:
    rows = []
    for i, song in enumerate(songs):
        path = work / "inputs" / f"{song}.mp3"
        other = work / "inputs" / f"{songs[(i + 3) % len(songs)]}.mp3"
        for fraction in WINDOW_FRACTIONS:
            x, rate = _window(path, fraction)
            y, _ = _window(other, fraction, offset_s=0.37)
            for kind, audio in (("master", x), ("clipped", _clip(x)), ("lowpass", _lowpass(x, rate)),
                                ("clash", _clash(x, y))):
                rows.append({"kind": kind, "song": song, "fraction": fraction, **learned.score(audio, rate)})
        print(song, flush=True)
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--work", required=True)
    ap.add_argument("--mix", action="append", default=[])
    ap.add_argument("--songs", required=True)
    a = ap.parse_args()
    work = Path(a.work)
    result = {"mixes": {}}
    for name in a.mix:
        t0 = time.time()
        rep = critique(work / "out" / name, work_dirs=[str(work / "tracks")], use_learned=True, write=False)
        result["mixes"][name] = {"score": rep["score"], "verdict": rep["verdict"], "duration_s": rep["duration_s"],
                                 "timing_s": rep["timing_s"], "errors": rep["errors"], "elapsed_s": time.time() - t0,
                                 "transitions": rep["sub_scores"]["transitions"], "learned": rep["measures"]["learned"],
                                 "learned_findings": [f for f in rep["findings"] if f["critic"] == "learned"]}
        print(name, rep["score"], rep["timing_s"], flush=True)
        Path(a.out).write_text(json.dumps(result, indent=1))
    t0 = time.time()
    result["controls"] = controls(work, a.songs.split(","))
    result["controls_elapsed_s"] = time.time() - t0
    Path(a.out).write_text(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
