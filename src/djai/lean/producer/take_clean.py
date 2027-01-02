"""What of the song's old drums is left in a take, read as the check reads it, and where a clean repeat of it stands.

The reading is ``checks._leak`` and the grading is the check's own ``old_drums`` and ``old_drums_quiet`` rows, so that what
is offered here is not refused there. One difference: the check reads the take as it was rendered into the remix, with its
strip and under the other parts; here the take stands alone, at the song's own tempo."""
from __future__ import annotations

import math
from types import SimpleNamespace

import librosa
import numpy as np
from scipy.signal import butter, sosfilt

from . import checks

READ_BARS = 4                    # a shorter take is laid end to end up to this, so the check's reading has its 8 hits
LONGEST_BARS = 32                # ... and further, up to this, where few hits reach above the check's 150 Hz
SAME_NOTES = 0.7                 # the pitch classes of two places, sixteenth by sixteenth, this alike: the same music
HOOK_CUT = 170                   # Hz: the high-pass a recorded hook is played through (the styles' manuals)
LOW_CUT = 250                    # Hz: a high-pass here takes an old kick out of a take that is wanted for what lies above
NOT_READ = "not read"


def _graded(found: tuple | None, quiet: bool) -> str | None:
    """The check's own verdict on one reading."""
    if found is None:
        return None
    share, under, late, hits = found
    one = SimpleNamespace(_takes={("left", quiet): [(share, under, 1, {"name": "take"}, {}, late, hits)]}, takes=[], score={},
                          tracks=lambda wanted: [], material=None)
    return (checks._old_drums_quiet if quiet else checks._old_drums)(one).state


def measure(take: np.ndarray, drums: np.ndarray, rate: int, bpm: float) -> dict:
    """``{"state": "ok" | "unsure" | "fault" | "not read", "share", "quiet_share", "under_db", "hits_per_bar"}`` of a mono
    take against the song's drum part at the same place. ``hits_per_bar``: old hits that stand in it, 0 where it is "ok"."""
    full, quiet = (checks._leak(take, drums, take, rate, only) for only in (False, True))
    states = [s for s in (_graded(full, False), _graded(quiet, True)) if s]
    if states:
        state = next((s for s in (checks.FAULT, checks.UNSURE) if s in states), checks.OK)
    else:
        state = NOT_READ if len(checks._strikes(drums, rate)) else checks.OK          # no strike there: nothing to be left
    found = full or quiet
    bars = len(take) / rate * bpm / 240.0
    return {"state": state, "share": None if full is None else round(full[0], 4),
            "quiet_share": None if quiet is None else round(quiet[0], 4), "under_db": None if found is None else round(found[1], 1),
            "hits_per_bar": 0 if state == checks.OK else None if found is None else round(len(found[3]) / bars, 1)}


def take_drums(material, part: str, a: float, b: float, highpass: float | None = None) -> dict:
    """``measure`` of song bars ``a`` to ``b`` of a part, through the ``highpass`` (Hz, as the desk's ``eq``) its track will
    have: what lies low in a take is not in the remix. Where that is not said, raw and through ``HOOK_CUT`` are both read and
    the worse counts, as the check's reading turns from 0 to some percent with little (under 60 % of hits agreeing is 0)."""
    if highpass is None:
        read = [take_drums(material, part, a, b, hz) for hz in (0, HOOK_CUT)]
        return max(read, key=lambda x: ((checks.OK, NOT_READ, checks.UNSURE, checks.FAULT).index(x["state"]), x["share"] or 0))
    if "drums" not in material.parts:
        return {"state": NOT_READ, "share": None, "quiet_share": None, "under_db": None, "hits_per_bar": None}
    x, d = (material.take(p, a, b, material.bpm).mean(axis=1) for p in (part, "drums"))
    if highpass > 0:
        x = sosfilt(butter(2, highpass, "highpass", fs=material.rate, output="sos"), x).astype(np.float32)
    times = max(1, math.ceil(READ_BARS / (b - a) - 1e-9))
    while True:                          # the same sound over and over: more hits to read, the answer is the take's own
        got = measure(np.tile(x, times), np.tile(d, times), material.rate, material.bpm)
        if got["state"] != NOT_READ or times * (b - a) >= LONGEST_BARS:
            return got
        times *= 2


def _notes(material, part: str, a: float, b: float) -> np.ndarray:
    """Twelve pitch classes for every sixteenth of the take, each row about its own mean."""
    x = librosa.resample(material.take(part, a, b, material.bpm).mean(axis=1), orig_sr=material.rate, target_sr=22050)
    found = librosa.feature.chroma_cqt(y=x, sr=22050, hop_length=512)
    edges = np.linspace(0, found.shape[1], max(int(round((b - a) * 16)), 1) + 1).astype(int)
    rows = np.stack([found[:, i:max(j, i + 1)].mean(axis=1) for i, j in zip(edges, edges[1:])])
    return rows - rows.mean(axis=1, keepdims=True)


def _alike(p: np.ndarray, q: np.ndarray) -> float:
    return float(np.mean((p * q).sum(axis=1) / (np.linalg.norm(p, axis=1) * np.linalg.norm(q, axis=1) + 1e-9)))


def repeats(material, a: float, b: float) -> list[tuple[float, float]]:
    """Places that may hold what bars ``a`` to ``b`` hold: the same sung line, the same pass of the hook's figure, or bars
    that sound alike. Whether one does is read from its notes (``clean_take``)."""
    starts: list[float] = []
    for line in material.lyrics["lines"]:
        mine = next((x for x, y in line["places"] if x - 0.5 <= a < y), None)
        if mine is not None:
            starts += [x + a - mine for x, _ in line["places"]]
    figure = material.figure or {}
    mine = next((w for w in figure.get("where", []) if w <= a < w + figure["bars"]), None)
    if mine is not None:
        starts += [w + a - mine for w in figure["where"]]
    group = dict(material.bar_groups)
    bars = range(math.floor(a), math.ceil(b - 1e-9))
    for k in group:
        away = k - bars.start
        if all(j in group and group.get(j + away) == group[j] for j in bars):
            starts.append(a + away)
    size, found = b - a, []
    for x in sorted({round(float(a + round(x - a)), 3) for x in starts}):   # whole bars away: the place in the bar stays
        if x != round(float(a), 3) and x >= 1 and x + size <= material.bars + 1 + 1e-9:
            found.append((x, round(x + size, 3)))
    return found


def clean_take(material, part: str, a: float, b: float, highpass: float | None = None) -> tuple[float, float] | None:
    """``(a, b)`` itself where its old drums are under the check's limit, else the cleanest place with the same notes that
    is, else None: then no recording of it is to be offered."""
    if take_drums(material, part, a, b, highpass)["state"] == checks.OK:
        return a, b
    mine = _notes(material, part, a, b)
    clean = [(got["share"] or 0.0, span) for span in repeats(material, a, b)
             if (got := take_drums(material, part, *span, highpass=highpass))["state"] == checks.OK
             and _alike(mine, _notes(material, part, *span)) >= SAME_NOTES]
    return min(clean)[1] if clean else None
