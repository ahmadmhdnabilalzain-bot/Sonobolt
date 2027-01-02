"""How much the notes of a lead move: read of one recording, numbers only (DJAI-683).

    python tools/ops/lead_motion.py FILE START END BPM [--alone FILE2]

``START`` and ``END`` are the drop in seconds; ``START`` is a downbeat. It prints JSON with numbers only: no name, no path.
Two places are read, both between 500 Hz and 8 kHz:

- ``drop``: the drop itself.
- ``alone``: the bars of the whole file where a lead stands alone or nearly (breaks, the ends of builds): little under
  200 Hz beside the drop (12 dB or more under it), not silent (within 20 dB of it), and no more attacks than the drop has.

What is read, each a median with its quartiles:

- ``note_level_db``, ``note_brightness_oct``: how far level (95th less 5th percentile of 40 ms frames) and brightness (the
  spectrum's centre, in octaves) move inside one note, from 60 ms after its attack to the next attack.
- ``repeat_db``, ``repeat_brightness_oct``: how much two notes at the same place of the loop differ: third octaves, dB,
  and centre, one loop apart. The loop (1, 2, 4 or 8 bars) is the one whose repeats lie closest. ``repeat_same_share`` is
  the share of pairs under 0.25 dB apart: a part that stands still. Only slots whose strongest line has the same pitch
  (3 %) are paired, so that a stretch shorter than the tune does not set one note against another; under 8 pairs, no figure.
- ``top_against_level``: dB the share of 2 to 8 kHz rises for each dB a note is louder, and ``top_spread_db`` (90th less
  10th percentile of that share): how the top moves with playing strength, as far as a level stands for strength.

Limits: a full mix is all its parts. Hats, claps and the singer sit in this band and move every figure; two notes at one
place of a loop differ by them too; a figure of one sound read in a mix is not that sound's. Read your own render both in
full mix and alone (``--alone``) before comparing with anybody's. Nothing here is heard.
"""
from __future__ import annotations

import argparse
import json
import sys

import numpy as np
from scipy.signal import butter, resample_poly, sosfiltfilt

RATE = 44100
LOW_HZ, HIGH_HZ = 500.0, 8000.0
THIRDS = 500.0 * 2.0 ** ((np.arange(12) + 0.5) / 3.0)        # the centres of twelve third octaves, 500 Hz to 8 kHz
HOP, WIN = 441, 1764                                          # 10 ms and 40 ms


def load(path: str) -> np.ndarray:
    """The file in mono at 44.1 kHz."""
    import soundfile as sf

    try:
        audio, rate = sf.read(path, dtype="float32", always_2d=True)
        audio = audio.mean(axis=1)
    except sf.LibsndfileError:
        import librosa

        audio, rate = librosa.load(path, sr=None, mono=True)
    if rate != RATE:
        g = int(np.gcd(rate, RATE))
        audio = resample_poly(audio, RATE // g, rate // g)
    return np.asarray(audio, np.float64)


def frames_of(x: np.ndarray) -> np.ndarray:
    """``(frames, bins)``: the power spectrum of each 40 ms frame, one every 10 ms."""
    if len(x) < WIN:
        x = np.pad(x, (0, WIN - len(x)))
    cut = np.lib.stride_tricks.sliding_window_view(x, WIN)[::HOP]
    return np.abs(np.fft.rfft(cut * np.hanning(WIN), 4096, axis=1)) ** 2


HZ = np.fft.rfftfreq(4096, 1 / RATE)
BAND = (HZ >= LOW_HZ) & (HZ < HIGH_HZ)
TOP = (HZ >= 2000.0) & (HZ < HIGH_HZ)
IN_THIRD = np.stack([(HZ >= c * 2 ** (-1 / 6)) & (HZ < c * 2 ** (1 / 6)) for c in THIRDS]).astype(float)


def db(power):
    return 10 * np.log10(np.asarray(power) + 1e-12)


def centre(power: np.ndarray) -> np.ndarray:
    """The spectrum's centre in octaves, of one or many power spectra, inside the band."""
    p = power[..., BAND]
    return np.log2((p * HZ[BAND]).sum(axis=-1) / (p.sum(axis=-1) + 1e-20) + 1.0)


def attacks(spec: np.ndarray) -> np.ndarray:
    """Frames where a note or a stroke begins in the band: peaks of the rise of the third-octave levels."""
    if len(spec) < 3:
        return np.array([], int)
    levels = db(spec @ IN_THIRD.T)
    levels = np.maximum(levels, levels.max() - 50.0)
    rise = np.maximum(levels[1:] - levels[:-1], 0.0).mean(axis=1)
    rise = np.concatenate([[levels[0].mean() - levels.max(axis=1).max() + 50.0], rise])
    floor = np.median(rise) + 1.0
    found, last = [], -8
    for i in range(len(rise)):
        here = rise[max(i - 3, 0): i + 4]
        if rise[i] > floor and rise[i] >= here.max() and i - last >= 8:          # 80 ms apart at least
            found.append(i)
            last = i
    return np.array(found, int)


def _spread_of(values: list) -> list | None:
    """``[25th percentile, median, 75th]``; None where nothing was read."""
    return [round(float(v), 3) for v in np.percentile(values, (25, 50, 75))] if len(values) else None


def within(spec: np.ndarray, starts: np.ndarray) -> tuple[list, list, list]:
    """Per note: how far its level and its centre move, and ``(level dB, top share dB)`` of it."""
    moves_level, moves_bright, strength = [], [], []
    loud = db(spec[:, BAND].sum(axis=1))
    ceiling = float(loud.max()) if len(loud) else 0.0
    for k, at in enumerate(starts):
        end = int(starts[k + 1]) if k + 1 < len(starts) else len(spec)
        end = min(end, at + 200)
        if end - at < 4 or loud[at:end].max() < ceiling - 35.0:
            continue
        whole = spec[at:end].sum(axis=0)
        strength.append((float(db(whole[BAND].sum() / (end - at))), float(db(whole[TOP].sum() / (whole[BAND].sum() + 1e-20)))))
        held = spec[at + 6:end - 1]
        level = loud[at + 6:end - 1]
        there = level > ceiling - 45.0
        if there.sum() >= 5:
            moves_level.append(float(np.percentile(level[there], 95) - np.percentile(level[there], 5)))
            c = centre(held[there])
            moves_bright.append(float(np.percentile(c, 95) - np.percentile(c, 5)))
    return moves_level, moves_bright, strength


def repeats(x: np.ndarray, bpm: float) -> dict:
    """Sixteenth by sixteenth, each slot against the one a loop later, for loops of 1, 2, 4 and 8 bars: the closest."""
    step = RATE * 60.0 / bpm / 4.0
    count = int(len(x) / step + 1e-6)
    slots = []
    for i in range(count):
        a, b = int(round(i * step)), int(round((i + 1) * step))
        spec = frames_of(x[a:b]).mean(axis=0)
        slots.append((db(spec @ IN_THIRD.T), float(centre(spec)), float(db(spec[BAND].sum())), float(HZ[BAND][np.argmax(spec[BAND])])))
    if not slots:
        return {}
    ceiling = max(s[2] for s in slots)
    best = None
    for bars in (1, 2, 4, 8):
        gap = 16 * bars
        pairs = [(a, b) for a, b in zip(slots, slots[gap:]) if min(a[2], b[2]) > ceiling - 30.0 and abs(a[3] - b[3]) <= 0.03 * a[3]]
        if len(pairs) < 8:
            continue
        apart = [float(np.mean(np.abs(np.maximum(a[0], ceiling - 45) - np.maximum(b[0], ceiling - 45)))) for a, b in pairs]
        bright = [abs(a[1] - b[1]) for a, b in pairs]
        if best is None or np.median(apart) < best[0]:
            best = (float(np.median(apart)), bars, apart, bright)
    if best is None:
        return {}
    _, bars, apart, bright = best
    return {"loop_bars": bars, "repeat_db": _spread_of(apart), "repeat_brightness_oct": _spread_of(bright),
            "repeat_same_share": round(float(np.mean(np.array(apart) < 0.25)), 3), "repeat_pairs": len(apart)}


def read(stretches: list[np.ndarray], bpm: float) -> dict:
    """The figures of one place, which may be several stretches of the file (each read for itself, then pooled)."""
    level, bright, strength, looped = [], [], [], []
    for x in stretches:
        band = sosfiltfilt(butter(4, [LOW_HZ, HIGH_HZ], "bandpass", fs=RATE, output="sos"), x) if len(x) > 64 else x
        spec = frames_of(band)
        a, b, c = within(spec, attacks(spec))
        level += a
        bright += b
        strength += c
        found = repeats(band, bpm)
        if found:
            looped.append(found)
    out = {"seconds": round(sum(len(x) for x in stretches) / RATE, 1), "notes": len(strength),
           "note_level_db": _spread_of(level), "note_brightness_oct": _spread_of(bright)}
    if looped:
        out |= max(looped, key=lambda r: r["repeat_pairs"])
    if len(strength) >= 8:
        loud, top = np.array(strength).T
        keep = loud > loud.max() - 25.0
        if keep.sum() >= 8 and np.ptp(loud[keep]) > 0.5:
            out["top_against_level"] = round(float(np.polyfit(loud[keep], top[keep], 1)[0]), 3)
        if keep.sum() >= 8:
            out["top_spread_db"] = round(float(np.percentile(top[keep], 90) - np.percentile(top[keep], 10)), 2)
    return out


def alone_bars(x: np.ndarray, start: float, end: float, bpm: float) -> list[np.ndarray]:
    """Runs of bars where a lead stands alone or nearly, on the drop's bar grid; bars of the drop itself never."""
    bar = RATE * 240.0 / bpm
    low = sosfiltfilt(butter(4, 200.0, "lowpass", fs=RATE, output="sos"), x)
    first = int(round(start * RATE)) % int(round(bar))
    edges = [(int(first + i * bar), int(first + (i + 1) * bar)) for i in range(int((len(x) - first) / bar))]
    told = []
    for a, b in edges:
        spec = frames_of(x[a:b])
        told.append((float(db(np.mean(low[a:b] ** 2))), float(db(np.mean(x[a:b] ** 2))), len(attacks(spec)),
                     a >= start * RATE - bar / 2 and b <= end * RATE + bar / 2))
    drop = [t for t in told if t[3]]
    if not drop:
        return []
    low_there, level_there = np.median([t[0] for t in drop]), np.median([t[1] for t in drop])
    most = np.median([t[2] for t in drop])
    picked = [(a, b) for (a, b), t in zip(edges, told)
              if not t[3] and t[0] <= low_there - 12.0 and t[1] >= level_there - 20.0 and t[2] <= most]
    runs: list[list[int]] = []
    for a, b in picked:
        if runs and abs(a - runs[-1][1]) <= 1:
            runs[-1][1] = b
        else:
            runs.append([a, b])
    return [x[a:b] for a, b in runs]


def motion(x: np.ndarray, start: float, end: float, bpm: float) -> dict:
    drop = x[int(round(start * RATE)):int(round(end * RATE))]
    quiet = alone_bars(x, start, end, bpm)
    return {"drop": read([drop], bpm), "alone": read(quiet, bpm) | {"bars": int(round(sum(len(q) for q in quiet) / (RATE * 240.0 / bpm)))}}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("file")
    parser.add_argument("start", type=float)
    parser.add_argument("end", type=float)
    parser.add_argument("bpm", type=float)
    parser.add_argument("--alone", help="the lead alone, same length and clock as FILE: its drop is read too")
    args = parser.parse_args(argv)
    if not (0 <= args.start < args.end and 60 <= args.bpm <= 200):
        parser.error("START is before END, both in seconds; BPM is 60 to 200")
    try:
        out = motion(load(args.file), args.start, args.end, args.bpm)
        if args.alone:
            out["lead_alone"] = read([load(args.alone)[int(round(args.start * RATE)):int(round(args.end * RATE))]], args.bpm)
    except (OSError, RuntimeError) as wrong:
        print(json.dumps({"error": type(wrong).__name__}))          # no path: it may hold a name
        return 1
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
