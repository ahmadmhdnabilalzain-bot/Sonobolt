"""Keeps an approved intro sample for sample and lets the mended song follow from the next bar (DJAI-538).

A new build of a song may mend what follows its intro and, by a step that reads the whole song, change the intro's samples
a little. This puts the approved audio back up to the bar line after the intro and the mended file after it. It refuses
where the two do not lie alike in time and level at the join, or where bar 1 has moved. Not part of the customer path: it
needs an earlier, approved file.

    python -m djai.lean.intro_join APPROVED MENDED OUT --bpm 110 --bar1 0.173 [--mended-bar1 0.173] [--bars 8]
"""
from __future__ import annotations

import argparse
import logging
from pathlib import Path

import numpy as np
import soundfile as sf

BEATS = 4
BAR1_S = 0.002             # bar 1 of the two files may differ by this much
FADE_S = 0.005
AROUND_S = 0.25            # either side of the join, where the two files are compared
LAG_S = 0.005              # searched for a time shift; any found is a refusal
MAX_LEVEL_DB, MAX_RESIDUAL_DB = 0.5, -26.0        # the difference of the two, against the approved file there


def join(approved: np.ndarray, mended: np.ndarray, rate: int, bpm: float, bar1_s: float, mended_bar1_s: float,
         bars: int = 8) -> tuple[np.ndarray, dict]:
    """``(joined audio, what was measured)``; raises ``ValueError`` where the two do not fit."""
    if abs(bar1_s - mended_bar1_s) > BAR1_S:
        raise ValueError(f"bar 1 moved by {1000 * (mended_bar1_s - bar1_s):+.1f} ms: not joined")
    at = int(round((bar1_s + bars * BEATS * 60.0 / bpm) * rate))
    half, reach, fade = int(AROUND_S * rate), int(LAG_S * rate), int(FADE_S * rate)
    if at - half - reach < 0 or at + half + reach > min(len(approved), len(mended)):
        raise ValueError("a file ends at or before the join")
    old = approved[at - half : at + half].astype(float)
    scores = [float(np.sum(old * mended[at - half + k : at + half + k])) for k in range(-reach, reach + 1)]
    lag = int(np.argmax(scores)) - reach if max(scores) > 0 else 0
    new = mended[at - half : at + half].astype(float)
    power = float(np.mean(old**2)) + 1e-12
    level = 10 * np.log10((float(np.mean(new**2)) + 1e-12) / power)
    residual = 10 * np.log10((float(np.mean((new - old) ** 2)) + 1e-12) / power)
    found = {"join_sample": at, "lag_samples": lag, "level_db": round(float(level), 2),
             "residual_db": round(float(residual), 1)}
    if abs(lag) > 1 or abs(level) > MAX_LEVEL_DB or residual > MAX_RESIDUAL_DB:
        raise ValueError(f"the two files differ at the join ({found}): not joined")
    ramp = np.linspace(0.0, 1.0, fade, endpoint=False)
    ramp = ramp[:, None] if approved.ndim == 2 else ramp
    out = np.concatenate((approved[:at], mended[at:])).astype(approved.dtype)
    # the fade lies after the bar line, so every sample of the intro is the approved one
    out[at : at + fade] = (approved[at : at + fade] * (1 - ramp) + mended[at : at + fade] * ramp).astype(approved.dtype)
    return out, found


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="djai.lean.intro_join", description=__doc__.splitlines()[0])
    for name in ("approved", "mended", "out"):
        ap.add_argument(name, type=Path)
    ap.add_argument("--bpm", type=float, required=True)
    ap.add_argument("--bar1", type=float, required=True, help="seconds of bar 1 in the approved file")
    ap.add_argument("--mended-bar1", type=float, default=None, help="the same in the mended file, if it differs")
    ap.add_argument("--bars", type=int, default=8)
    a = ap.parse_args(argv)
    old, rate = sf.read(a.approved, dtype="float32", always_2d=True)
    new, new_rate = sf.read(a.mended, dtype="float32", always_2d=True)
    if rate != new_rate:
        ap.error(f"the files have different sample rates ({rate}, {new_rate})")
    try:
        out, found = join(old, new, rate, a.bpm, a.bar1, a.bar1 if a.mended_bar1 is None else a.mended_bar1, a.bars)
    except ValueError as exc:
        ap.error(str(exc))
    sf.write(a.out, out, rate, subtype="FLOAT")
    logging.getLogger(__name__).warning("joined: %s", found)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
