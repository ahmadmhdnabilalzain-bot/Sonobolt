"""Does a song without readable drums keep its place on the grid? Read from where its bass notes and its melody notes start (DJAI-660).

The starts of a part are folded on the sixteenth lines, ``BLOCK`` bars at a time. Where they bunch (``R``), the block has a place against the line; each block is told
against the middle of the song's own blocks, part by part: how long a sound takes to rise puts a part some 20 to 30 ms late all through, which is no fault and is not judged.

``read`` gives a ``Timing``; ``judged`` False means that neither part could time the song.

Limits: 4/4. It sees a stretch that moved against the rest of the song, not a song that sits beside the grid as a whole, and nothing under ``OK_MS``. A stretch moved
by half a sixteenth or more looks like a smaller move the other way. A player who drags one part on purpose reads as a move of that part, so a fault needs both.
The limits are chosen: on 12 made-up drumless songs (four grooves, players up to 15 ms loose) the largest reading without a move was 4.5 ms, and a stretch moved by 10 to
40 ms was read in its place within about 3 ms. On one real song that is in time the blocks lie up to 10 ms apart.

``python -m djai.lean.song_check.notes REMADE_FOLDER --entry-bar N`` reads a kept song (``remade``) and again with each block moved by 15, 25 and 40 ms. Numbers only.
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

RATE, HOP = 22050, 64
PARTS = {"bass": 0.15, "other": 0.12}            # seconds between two starts at least
NAMES = {"bass": "bass", "other": "melody"}
BLOCK, STEPS, BEATS = 16, 4, 4
MIN_STARTS, MIN_R, MIN_BLOCKS = 40, 0.4, 3
OK_MS, FAULT_MS = 12.0, 20.0
QUIET = 0.1                                      # of the part's loud level: a start softer than this is the separator's


@dataclass(frozen=True)
class Block:
    part: str
    first_bar: int                               # from 1
    starts: int
    r: float
    late_ms: float                               # against the middle of the part's blocks


@dataclass(frozen=True)
class Timing:
    judged: bool
    blocks: tuple[Block, ...]                    # those that could be read
    worst_ms: float | None = None                # the farthest block, both parts together where both read it
    worst_bar: int | None = None
    both: bool = False                           # both parts say so, the same way
    why: str = ""

    def as_dict(self) -> dict:
        return asdict(self)


def starts(x: np.ndarray, rate: int, gap_s: float) -> np.ndarray:
    """Seconds at which a note of this part starts."""
    import librosa
    mono = np.asarray(x.mean(axis=1) if x.ndim == 2 else x, np.float32)
    y = librosa.resample(mono, orig_sr=rate, target_sr=RATE) if rate != RATE else mono
    if not np.any(np.abs(y) > 1e-4):
        return np.zeros(0)
    env = librosa.onset.onset_strength(y=y, sr=RATE, hop_length=HOP)
    at = librosa.onset.onset_detect(onset_envelope=env, sr=RATE, hop_length=HOP, backtrack=False, delta=0.07, wait=int(gap_s * RATE / HOP), pre_max=10, post_max=10,
                                    pre_avg=40, post_avg=40)
    loud = librosa.feature.rms(y=y, frame_length=1024, hop_length=HOP)[0]
    at = at[loud[np.minimum(at + 8, len(loud) - 1)] > QUIET * np.percentile(loud, 90)]
    return at * HOP / RATE


def blocks(times: np.ndarray, part: str, line_s: np.ndarray) -> list[Block]:
    """``line_s``: the second of every bar line, one more than there are bars. A block ends early where the song does."""
    place = np.searchsorted(line_s, times, side="right") - 1
    inside = (place >= 0) & (place < len(line_s) - 1)
    times, place = times[inside], place[inside]
    long = np.diff(line_s)[place]
    turn = np.exp(2j * np.pi * (times - line_s[place]) / long * STEPS * BEATS)
    out = []
    for first in range(0, len(line_s) - 1, BLOCK):
        here = (place >= first) & (place < first + BLOCK)
        if here.sum() < MIN_STARTS:
            continue
        z = turn[here].mean()
        if abs(z) >= MIN_R:
            out.append((first + 1, int(here.sum()), float(abs(z)), float(np.angle(z)), float(np.median(long[here])) / (STEPS * BEATS)))
    if len(out) < MIN_BLOCKS:
        return []
    middle = np.angle(np.exp(1j * np.array([a for *_, a, _ in out])).sum())             # a first guess without a seam, then the median
    away = np.angle(np.exp(1j * (np.array([a for *_, a, _ in out]) - middle)))
    away -= np.median(away)
    return [Block(part, bar, n, round(r, 2), round(float(d / (2 * np.pi) * step * 1000), 1)) for (bar, n, r, _, step), d in zip(out, away)]


def read(stems: dict[str, np.ndarray], rate: int, line_s: np.ndarray) -> Timing:
    """``stems`` on the song's own clock, ``line_s`` its bar lines on it, from the bar the song comes in on."""
    found = [b for part, gap in PARTS.items() if part in stems for b in blocks(starts(stems[part], rate, gap), part, np.asarray(line_s, float))]
    if not found:
        return Timing(False, (), why="neither the bass nor the melody has notes that keep to the sixteenths clearly enough")
    worst, bar, both = 0.0, None, False
    for first in sorted({b.first_bar for b in found}):
        here = [b for b in found if b.first_bar == first]
        together = float(np.average([b.late_ms for b in here], weights=[b.starts * b.r ** 2 for b in here]))
        if bar is None or abs(together) > abs(worst):
            worst, bar = together, first
            both = len(here) == 2 and here[0].late_ms * here[1].late_ms > 0 and min(abs(b.late_ms) for b in here) > OK_MS
    return Timing(True, tuple(found), round(worst, 1), bar, both)


def moved(stems: dict[str, np.ndarray], rate: int, from_s: float, to_s: float, by_ms: float) -> dict[str, np.ndarray]:
    """``stems`` with one stretch played late, to see whether it is found."""
    a, b, n = int(from_s * rate), int(to_s * rate), int(by_ms / 1000 * rate)
    out = {k: v.copy() for k, v in stems.items() if k in PARTS}
    for v in out.values():
        v[a + n:b] = v[a:b - n].copy()
    return out


def main(argv: list[str] | None = None) -> int:
    from .. import remade
    ap = argparse.ArgumentParser(prog="python -m djai.lean.song_check.notes", description="Timing by notes of a kept song, and with planted moves.")
    ap.add_argument("folder", type=Path)
    ap.add_argument("--entry-bar", type=int, required=True, help="entry_bar of its _qa.json")
    args = ap.parse_args(argv)
    song = remade.load(args.folder)
    if song is None:
        ap.error("there is no kept song in this folder")
    lines = np.array([song.grid.time_of(k) for k in range(args.entry_bar, song.bars + 1)])
    plain = read(song.stems, song.rate, lines)
    print(f"judged {plain.judged}, worst {plain.worst_ms} ms in the block from bar {plain.worst_bar}, both parts {plain.both}")
    for b in plain.blocks:
        print(f"  {NAMES[b.part]} from bar {b.first_bar}: {b.starts} starts, R {b.r}, {b.late_ms:+.1f} ms")
    for first in sorted({b.first_bar for b in plain.blocks}):
        end = min(first - 1 + BLOCK, len(lines) - 1)
        for ms in (15, 25, 40):
            got = read(moved(song.stems, song.rate, lines[first - 1], lines[end], ms), song.rate, lines)
            print(f"  block from bar {first} moved {ms} ms: read {got.worst_ms} ms in the block from bar {got.worst_bar}, both parts {got.both}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
