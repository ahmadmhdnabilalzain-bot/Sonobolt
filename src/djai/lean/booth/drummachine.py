"""A drum machine as a song folder (DJAI-576): a written pattern made into drums at the mix's tempo, to play under a mix,
to swap for a song's drums (turn that song's ``drums`` off), to loop, to cut shots from or to scratch.

A pattern is 16 steps a bar for each of kick, snare, clap, hat, open, dum, tek: ``x`` a hit, ``X`` a hard one, ``.`` none.

    python -m djai.lean.booth.drummachine SONGS_DIR NAME --bpm 124 --style house [--bars 16] [--swing 0.55]

Limits: the drums are plain synthesis, not recordings; how they sound has not been judged.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfilt

from .. import SAMPLE_RATE
from .bank import levelled, write_folder
from .song import BEATS

STEPS = 16
# set on two real songs, whose drums at the booth's level lay at -25 and -22 dB over whole bars with peaks of -8 and -5
DRUMS_DB, DRUMS_PEAK_DB = -20.0, -3.0
STYLES = {
    "house": {"kick": "x...x...x...x...", "clap": "....x.......x...", "open": "..x...x...x...x."},
    "techno": {"kick": "X...X...X...X...", "hat": "..x...x...x...x.", "clap": "....x.......x..."},
    "boombap": {"kick": "X.........x.....", "snare": "....X.......X...", "hat": "x.x.x.x.x.x.x.x."},
    "trap": {"kick": "X......x..x.....", "clap": "........X.......", "hat": "x.x.x.x.x.xxx.x."},
    "breaks": {"kick": "x.x.......xx....", "snare": "....x..x.x..x..x", "hat": "x.x.x.x.x.x.x.x."},
    "dnb": {"kick": "X.........x.....", "snare": "....X.......X...", "hat": "x.x.x.x.x.x.x.x."},
    "dembow": {"kick": "X...x...x...x...", "snare": "...x..x....x..x."},
    "maqsum": {"dum": "X.......x.......", "tek": "..x...x.....x...", "hat": "x.x.x.x.x.x.x.x."},
}
KIT = ("kick", "snare", "clap", "hat", "open", "dum", "tek")


def hit(name: str) -> np.ndarray:
    """One drum, mono, peak at most 0.8."""
    rng = np.random.default_rng(KIT.index(name))

    def t(seconds):
        return np.arange(int(seconds * SAMPLE_RATE)) / SAMPLE_RATE

    def noise(seconds, low, high):
        sos = butter(2, (low, high), "bandpass", fs=SAMPLE_RATE, output="sos")
        return sosfilt(sos, rng.standard_normal(int(seconds * SAMPLE_RATE)))

    def sweep(seconds, start, end, fall):
        x = t(seconds)
        return np.sin(2 * np.pi * (end * x + (start - end) / fall * (1 - np.exp(-fall * x))))

    if name == "kick":
        x = sweep(0.3, 160, 50, 30) * np.exp(-12 * t(0.3))
    elif name == "snare":
        x = (0.6 * noise(0.2, 1200, 8000) + 0.6 * sweep(0.2, 240, 180, 40)) * np.exp(-22 * t(0.2))
    elif name == "clap":
        x = noise(0.2, 900, 3500) * (np.exp(-18 * t(0.2)) + sum((np.abs(t(0.2) - k * 0.012) < 0.002) for k in range(3)))
    elif name in ("hat", "open"):
        seconds = 0.05 if name == "hat" else 0.25
        x = 0.5 * noise(seconds, 7000, 16000) * np.exp(-(70 if name == "hat" else 14) * t(seconds))
    elif name == "dum":
        x = sweep(0.35, 140, 85, 25) * np.exp(-9 * t(0.35))
    else:
        x = (0.5 * sweep(0.1, 900, 700, 60) + 0.5 * noise(0.1, 2500, 7000)) * np.exp(-45 * t(0.1))
    fade = np.minimum(1.0, np.arange(len(x))[::-1] / (0.004 * SAMPLE_RATE))
    return 0.8 * x * fade / max(np.abs(x).max(), 1e-9)


def render(pattern: dict[str, str], bpm: float, bars: int, swing: float = 0.5) -> np.ndarray:
    """``(frames, 2)``, whole bars. ``swing``: where the second sixteenth of each pair falls, 0.5 (straight) to 0.75."""
    if not pattern or set(pattern) - set(KIT):
        raise ValueError(f"a pattern has lanes of {', '.join(KIT)}")
    if any(len(row) != STEPS or set(row) - set("xX.") for row in pattern.values()):
        raise ValueError(f"a lane is {STEPS} steps of x, X or .")
    if not 0.5 <= swing <= 0.75:
        raise ValueError("swing is from 0.5 to 0.75")
    if not 1 <= bars <= 256 or not 40 <= bpm <= 220:
        raise ValueError("bars from 1 to 256, bpm from 40 to 220")
    bar = BEATS * 60.0 / bpm * SAMPLE_RATE
    out = np.zeros(int(round(bars * bar)))
    for name, row in pattern.items():
        sound = hit(name)
        for k in range(bars * STEPS):
            mark = row[k % STEPS]
            if mark == ".":
                continue
            late = (2 * swing - 1) if k % 2 else 0.0
            at = int(round((k + late) * bar / STEPS))
            n = min(len(sound), len(out) - at)
            out[at:at + n] += sound[:n] * (1.0 if mark == "X" else 0.7)
    out /= max(1.0, np.abs(out).max())
    return np.repeat(out[:, None], 2, axis=1)


def make(songs_dir: str | Path, no: str, bpm: float, style: str | dict, *, bars: int = 16, swing: float = 0.5) -> Path:
    pattern = STYLES.get(style) if isinstance(style, str) else style
    if pattern is None:
        raise ValueError(f"style is one of {', '.join(STYLES)}, or a pattern")
    name = style if isinstance(style, str) else "written pattern"
    audio = levelled(render(pattern, bpm, bars, swing), DRUMS_DB, DRUMS_PEAK_DB)
    return write_folder(songs_dir, no, bpm, "drums", audio, f"drum machine {no}: {name}", [(0, bars, name)])


def main(argv=None) -> None:
    import argparse
    import logging

    ap = argparse.ArgumentParser(prog="djai.lean.booth.drummachine")
    ap.add_argument("songs")
    ap.add_argument("name")
    ap.add_argument("--bpm", type=float, required=True)
    ap.add_argument("--style", choices=tuple(STYLES), required=True)
    ap.add_argument("--bars", type=int, default=16)
    ap.add_argument("--swing", type=float, default=0.5)
    a = ap.parse_args(argv)
    try:
        folder = make(a.songs, a.name, a.bpm, a.style, bars=a.bars, swing=a.swing)
    except ValueError as exc:
        ap.error(str(exc))
    logging.getLogger(__name__).warning("drums written: %s", folder)


if __name__ == "__main__":
    main()
