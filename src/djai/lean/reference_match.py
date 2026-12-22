"""A finished file beside the owner's 40 reference intros (DJAI-495): information for the QA report, never a verdict.

``compare`` takes audio, not a file. It mixes to mono and resamples to ``MEASURE_RATE`` (22.05 kHz), the rate the
references were measured at, then reads levels per bar of 4 beats from beat 1. Level is the mean square in dB; a range
of bars is the energy mean of its bars. Overall loudness and peak are deliberately not compared: our files follow
-14 LUFS / -1 dBTP on purpose (DJAI-496).

``python -m djai.lean.reference_match <folder>`` prints one table from the ``*_qa.json`` files under ``<folder>``.

Limits: a range is the references' 10th to 90th percentile, so about one in five good references is itself outside any
single one. The band filters run forwards only (as in ``file_check``). Outside a range is not a fault, and inside every
range is not a listening verdict.
"""

from __future__ import annotations

import argparse
import json
import math
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.signal import butter, resample_poly, sosfilt

from .groove_types import BEATS

MEASURE_RATE = 22050
# name: (order, type, cutoff Hz) of the Butterworth filter a band is read through
BANDS = {"full": (2, "highpass", 60.0), "low": (4, "lowpass", 120.0), "high": (4, "highpass", 5000.0)}
NEXT_BARS = 8  # the length of the song windows the intro is compared with
FULLEST_WITHIN_BARS = 40  # the fullest window after the intro is looked for in the first this many bars of the file
SILENT_DB = -100.0  # at or under this a stretch holds nothing to compare
LENGTH_SLACK_S = 0.01  # a last bar this much short still counts: decoders round the length


@dataclass(frozen=True)
class Reference:
    low: float  # 10th percentile
    median: float
    high: float  # 90th percentile
    what: str  # the owner's words for the measure
    upper_only: bool = False  # only too much is a difference


# Measured on the owner's 40 reference intros on 22 Dec 2026 at 22.05 kHz mono; p10 to p90, so about one in five good
# references is itself outside any single range.
REFERENCES = {
    "intro_vs_next": Reference(-2.84, -0.52, 0.77, "The intro's level against the 8 bars after it"),
    "intro_vs_fullest": Reference(-3.84, -2.16, -0.56, "The intro's level against the song's fullest 8 bars"),
    "uneven": Reference(0.05, 0.50, 1.93, "The most uneven of the intro's first bars", upper_only=True),
    "last_bar": Reference(-1.21, 0.60, 1.82, "The intro's last bar against its first bars"),
    "low_vs_next": Reference(-1.91, 0.07, 7.67, "The intro's bass against the 8 bars after it"),
    "high_vs_next": Reference(-5.11, -1.83, 0.03, "The intro's highs against the 8 bars after it"),
    "low_share": Reference(-1.64, 0.71, 2.41, "The bass within the intro's own sound"),
    "high_share": Reference(-23.19, -17.04, -12.49, "The highs within the intro's own sound"),
}


class Unmeasurable(ValueError):
    """Why a value cannot be measured, as words that finish "... cannot be measured: "."""


# ---------------------------------------------------------------- levels


def _db(power: float) -> float:
    return max(10.0 * math.log10(power), SILENT_DB) if power > 0.0 else SILENT_DB


def _mono(audio: np.ndarray, rate: int) -> np.ndarray:
    """``(frames,)`` or ``(frames, channels)`` at ``rate`` -> the mean of the channels at ``MEASURE_RATE``."""
    x = np.asarray(audio, np.float64)
    if x.ndim == 2:
        x = x.mean(axis=1)
    if x.ndim != 1 or not len(x):
        raise Unmeasurable("there is no audio")
    if not np.isfinite(x).all():
        raise Unmeasurable("the audio holds values that are not numbers")
    if rate == MEASURE_RATE:
        return x
    common = math.gcd(int(rate), MEASURE_RATE)
    return resample_poly(x, MEASURE_RATE // common, int(rate) // common)


def bar_powers(audio: np.ndarray, rate: int, bpm: float, first_beat_s: float) -> dict[str, np.ndarray]:
    """``{band: mean square of every whole bar from beat 1}``."""
    if not (math.isfinite(bpm) and bpm > 0.0 and math.isfinite(first_beat_s) and first_beat_s >= 0.0 and rate > 0):
        raise Unmeasurable("the tempo, beat 1 or sample rate is not usable")
    x = _mono(audio, rate)
    bar_s = BEATS * 60.0 / bpm
    bars = max(0, int((len(x) / MEASURE_RATE + LENGTH_SLACK_S - first_beat_s) / bar_s))
    lines = [min(len(x), int(round((first_beat_s + i * bar_s) * MEASURE_RATE))) for i in range(bars + 1)]
    out = {}
    for band, (order, kind, cutoff) in BANDS.items():
        y = sosfilt(butter(order, cutoff, kind, fs=MEASURE_RATE, output="sos"), x)
        out[band] = np.array([np.mean(y[a:b] ** 2) for a, b in zip(lines, lines[1:])])
    return out


def _level(powers: np.ndarray, start: int, stop: int) -> float:
    """Energy mean in dB of bars ``start`` to ``stop - 1``."""
    if stop > len(powers):
        raise Unmeasurable(f"the file has {len(powers)} whole bars and {stop} are needed")
    level = _db(float(powers[start:stop].mean()))
    if level <= SILENT_DB:
        raise Unmeasurable(f"bars {start + 1} to {stop} are silent")
    return level


# ---------------------------------------------------------------- the measures


def _against_next(powers: dict, intro: int, band: str) -> float:
    return _level(powers[band], 0, intro) - _level(powers[band], intro, intro + NEXT_BARS)


def _against_fullest(powers: dict, intro: int) -> float:
    full = powers["full"]
    own = _level(full, 0, intro)
    last = min(len(full), FULLEST_WITHIN_BARS) - NEXT_BARS
    if last < intro:
        raise Unmeasurable(f"the file has {len(full)} whole bars and {intro + NEXT_BARS} are needed")
    return own - max(_level(full, i, i + NEXT_BARS) for i in range(intro, last + 1))


def _first_bars(powers: dict, intro: int) -> np.ndarray:
    """Each bar of the intro in dB, after checking the intro is there and not silent."""
    _level(powers["full"], 0, intro)
    return np.array([_db(float(p)) for p in powers["full"][:intro]])


def _uneven(powers: dict, intro: int) -> float:
    body = _first_bars(powers, intro)[:-2]
    return float(np.abs(body - np.median(body)).max())


def _last_bar(powers: dict, intro: int) -> float:
    bars = _first_bars(powers, intro)
    return float(bars[-1] - np.median(bars[:-2]))


def _share(powers: dict, intro: int, band: str) -> float:
    return _level(powers[band], 0, intro) - _level(powers["full"], 0, intro)


MEASURES = {
    "intro_vs_next": lambda p, n: _against_next(p, n, "full"),
    "intro_vs_fullest": _against_fullest,
    "uneven": _uneven,
    "last_bar": _last_bar,
    "low_vs_next": lambda p, n: _against_next(p, n, "low"),
    "high_vs_next": lambda p, n: _against_next(p, n, "high"),
    "low_share": lambda p, n: _share(p, n, "low"),
    "high_share": lambda p, n: _share(p, n, "high"),
}


def _sentence(ref: Reference, value: float, inside: bool) -> str:
    if ref.upper_only:
        verdict = "within" if inside else "more than"
        return f"{ref.what} is {value:.1f} dB off, {verdict} your references' limit of {ref.high:.1f} dB."
    verdict = "inside" if inside else "below" if value < ref.low else "above"
    return (f"{ref.what} is {value:+.1f} dB, {verdict} your references' range of {ref.low:+.1f} to {ref.high:+.1f} dB "
            f"(typical {ref.median:+.1f}).")


def _row(ref: Reference, value: float | None, why_not: str | None = None) -> dict:
    """One measure as it goes into the report. The value is judged as it is shown, to 0.01 dB."""
    row = {"value": None, "low": ref.low, "median": ref.median, "high": ref.high, "inside": None}
    if value is None:
        return {**row, "why": f"{ref.what} cannot be measured: {why_not}."}
    value = round(float(value), 2)
    inside = value <= ref.high and (ref.upper_only or value >= ref.low)
    return {**row, "value": value, "inside": inside, "why": _sentence(ref, value, inside)}


def _summary(measures: dict) -> dict:
    outside = [name for name, row in measures.items() if row["inside"] is False]
    missing = [name for name, row in measures.items() if row["inside"] is None]
    return {"inside": len(measures) - len(outside) - len(missing), "measured": len(measures) - len(missing),
            "outside": outside, "not_measured": missing}


def compare(audio: np.ndarray, rate: int, bpm: float, first_beat_s: float, intro_bars: int = 8) -> dict:
    """``audio`` of a finished file -> ``{measured_at_hz, measures: {name: {value, low, median, high, inside, why}},
    summary: {inside, measured, outside, not_measured}}``. ``inside`` is None where the value cannot be measured.
    """
    powers, why_all = None, None
    try:
        if intro_bars < 3:
            raise Unmeasurable(f"an intro of {intro_bars} bars is too short to compare")
        powers = bar_powers(audio, rate, bpm, first_beat_s)
    except Unmeasurable as exc:
        why_all = str(exc)
    measures = {}
    for name, measure in MEASURES.items():
        ref = REFERENCES[name]
        if powers is None:
            measures[name] = _row(ref, None, why_all)
            continue
        try:
            measures[name] = _row(ref, measure(powers, intro_bars))
        except Unmeasurable as exc:
            measures[name] = _row(ref, None, str(exc))
    return {"measured_at_hz": MEASURE_RATE, "measures": measures, "summary": _summary(measures)}


# ---------------------------------------------------------------- the table


def _number(path: Path, report: dict) -> str:
    """The song's number in its batch. Only digits are ever returned: names hold titles and artists."""
    output = report.get("output") or {}
    for name in (output.get("name"), report.get("song"), path.name):
        found = re.match(r"\s*(\d{1,3})\s*(?:[-_.]|$)", str(name or ""))  # "NN - ...", not "7 Rings"
        if found:
            return f"{int(found.group(1)):02d}"
    return "?"


def _table_row(path: Path) -> tuple[str, str, str]:
    """``(number, inside count, what is outside)`` of one report file."""
    try:
        report = json.loads(path.read_text(encoding="utf-8"))
        number = _number(path, report)
        result = report.get("reference_match")
        if not result:
            return number, "-", "no comparison in this report"
        if "error" in result:
            return number, "-", f"comparison failed: {result['error'].split(':')[0]}"  # the kind only, no file names
        summary, measures = result["summary"], result["measures"]
        outside = ", ".join(f"{name} {measures[name]['value']:+.2f}" for name in summary["outside"])
        return number, f"{summary['inside']}/{summary['measured']}", outside or "-"
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        return _number(path, {}), "-", f"unreadable report: {type(exc).__name__}"


def table(folder: Path) -> str:
    rows = sorted(_table_row(path) for path in folder.rglob("*_qa.json"))
    if not rows:
        return "no *_qa.json files found"
    lines = [("song", "inside", "outside the references (dB)"), *rows]
    return "\n".join(f"{number:<6}{count:<8}{outside}" for number, count, outside in lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m djai.lean.reference_match",
                                     description="How finished songs compare with the reference intros.")
    parser.add_argument("folder", type=Path, help="folder holding the *_qa.json reports")
    args = parser.parse_args(argv)
    if not args.folder.is_dir():
        parser.error("that folder does not exist")
    print(table(args.folder))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
