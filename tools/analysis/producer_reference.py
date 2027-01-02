"""How far a finished passage is from the four human remixes (DJAI-691): third octaves, width, peaks and loudness.

    python tools/analysis/producer_reference.py MIX.wav [FROM_S TO_S]

Give a full passage (a drop), not a whole song: the reference figures are medians of nine full passages. Third octaves have
centres 50 * 2^(k/3) and edges 2^(+-1/6), and are the power of both channels against all the power of the passage. Side
against mid is 10 log10 of the power of (L-R)/2 over (L+R)/2 in the band. Peak over RMS is the largest sample over the RMS.

Limits: four remixes, measured and not listened to, spread about 4 dB a band; which styles they are is not known, so a
reggaeton or amapiano mix may rightly differ. Nearer these figures is not the same as better.
"""
from __future__ import annotations

import sys

import numpy as np

SHOWN = (50, 63, 79, 100, 126, 159, 200, 252, 317, 400, 504, 635, 800, 1008, 2016, 4032, 8063, 12800)
CENTRES = tuple(50 * 2 ** (k / 3) for k in (*range(14), 16, 19, 22, 24))
MEDIAN = (-10, -6, -11, -11, -13, -14, -13, -16, -14, -16, -16, -15, -16, -18, -20, -22, -20, -25)     # dB of the whole
SPREAD = 4
SIDE = {"under_120": (20, 120, -32, -11), "2k_8k": (2000, 8000, -9, -0.5), "over_8k": (8000, 20000, None, 0)}
PEAK_RMS = (9.2, 11.6)
DROP_LUFS = (-9.5, -6.4)


def _db(v: float) -> float:
    return float(10 * np.log10(max(v, 1e-20)))


def measure(x: np.ndarray, rate: int) -> dict:
    """``x``: (frames, 2). ``bands`` (dB of the whole, as ``SHOWN``), ``under_45``, ``side`` and ``peak_rms``."""
    x = np.asarray(x, np.float64)
    hz = np.fft.rfftfreq(len(x), 1 / rate)
    both = (np.abs(np.fft.rfft(x, axis=0)) ** 2).sum(axis=1)
    mid = np.abs(np.fft.rfft((x[:, 0] + x[:, 1]) / 2)) ** 2
    side = np.abs(np.fft.rfft((x[:, 0] - x[:, 1]) / 2)) ** 2
    total = both.sum()
    within = lambda p, lo, hi: p[(hz >= lo) & (hz < hi)].sum()      # noqa: E731 - one line, used three times
    return {"bands": [_db(within(both, c * 2 ** (-1 / 6), c * 2 ** (1 / 6)) / total) for c in CENTRES],
            "under_45": _db(both[(hz > 0) & (hz < 45)].sum() / total),
            "side": {name: _db(within(side, lo, hi) / max(within(mid, lo, hi), 1e-20)) for name, (lo, hi, _, _) in SIDE.items()},
            "peak_rms": _db(float(np.max(np.abs(x))) ** 2 / max(float(np.mean(x * x)), 1e-20))}


def said(got: dict) -> str:
    """The figures against the references, as lines."""
    diff = np.array(got["bands"]) - MEDIAN
    out = [f"third octaves: rms {np.sqrt(np.mean(diff ** 2)):.1f} dB from the references, {int((np.abs(diff) > SPREAD).sum())} of "
           f"{len(diff)} more than {SPREAD} dB off", "  " + " ".join(f"{c}:{d:+.0f}" for c, d in zip(SHOWN, diff)),
           f"under 45 Hz: {got['under_45']:.0f} dB of the whole (the references have nothing there)"]
    for name, (_, _, low, high) in SIDE.items():
        v = got["side"][name]
        inside = (low is None or v >= low) and v <= high
        out.append(f"side against mid {name}: {v:.1f} dB ({'inside' if inside else 'outside'} {low if low is not None else '..'} to {high})")
    out.append(f"peak over RMS: {got['peak_rms']:.1f} dB (references {PEAK_RMS[0]} to {PEAK_RMS[1]})")
    return "\n".join(out)


def main(argv: list[str]) -> int:
    if len(argv) not in (1, 3):
        print(__doc__)
        return 2
    import soundfile as sf

    from djai.lean.producer.render_mix import loudness

    x, rate = sf.read(argv[0], dtype="float32", always_2d=True)
    if len(argv) == 3:
        x = x[int(float(argv[1]) * rate):int(float(argv[2]) * rate)]
    if x.shape[1] == 1:
        x = np.repeat(x, 2, axis=1)
    print(said(measure(x, rate)))
    print(f"loudness of this passage: {loudness(x, rate):.1f} LUFS (drops of the references {DROP_LUFS[0]} to {DROP_LUFS[1]})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
