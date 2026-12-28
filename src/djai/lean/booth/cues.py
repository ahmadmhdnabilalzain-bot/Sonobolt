"""A cue written as a rule instead of a place: ``"cue": "onset"`` on a scratch makes its ``cue_bar`` the earliest place to
look from, and the cue lands on the first clean onset of that part at or after it, so that one score holds on a song whose
words the writer has not seen.

Clean: the 20 ms before are ``BEFORE_DB`` under what follows, and the sound holds long enough for a hand (``scratch.BODY_MIN_S``).

Limits: an onset is a rise of level; nothing here knows a word from a shout or a drum's leak, and no ear has judged it.
"""
from __future__ import annotations

import numpy as np

from .. import scratch as S
from . import sounds

LOOK_BARS, BEFORE_DB = 8, 12.0


def _rms_db(x: np.ndarray) -> float:
    return float(10 * np.log10(np.mean(np.square(x, dtype=np.float64)) + 1e-12)) if len(x) else -120.0


def first_onset(song, part: str, from_bar: float) -> float | None:
    """The song bar of the first clean onset at or after ``from_bar`` (within ``LOOK_BARS``), or None."""
    from . import turntable      # deferred: the engine imports this module

    rate = song.rate
    per_bar = song.at(from_bar + 1) - song.at(from_bar)
    start = int(round(song.at(from_bar)))
    lead = int(0.1 * rate)
    x = np.asarray(song.read(part, start - lead, start + int(LOOK_BARS * per_bar) + rate), np.float64)
    mono = x.mean(axis=1)
    for ms in sounds._onsets(sounds._envelope(mono, rate)):
        a = int(ms * sounds.HOP_S * rate)
        if a < lead or a - lead > LOOK_BARS * per_bar:
            continue
        after = mono[a:a + int(0.05 * rate)]
        if np.abs(after).max(initial=0.0) <= 1e-4 or _rms_db(mono[max(a - int(0.022 * rate), 0):a - int(0.002 * rate)]) > \
                _rms_db(after) - BEFORE_DB:
            continue
        if turntable.body_s(x, a, rate, 0.15)[1] < S.BODY_MIN_S:
            continue
        return from_bar + (a - lead) / per_bar
    return None


def apply(score: dict, songs: dict) -> tuple[dict, list[str]]:
    """The score with every cue rule written as a place, and a line for each. ``ValueError`` when none can be found."""
    scratches, said = [], []
    for k, item in enumerate(score.get("scratches", [])):
        if "cue" in item:
            if item["cue"] != "onset" or item.get("song") not in songs:
                raise ValueError(f'scratch {k + 1}: "cue" takes "onset", on a song of this score')
            place = first_onset(songs[item["song"]], item["part"], float(item["cue_bar"]))
            if place is None:
                raise ValueError(f"scratch {k + 1}: no clean onset in the {LOOK_BARS} bars from song bar {item['cue_bar']}")
            said.append(f"scratch {k + 1}: its cue is the first clean onset from song bar {item['cue_bar']}: {place:.4f}")
            item = {key: v for key, v in item.items() if key != "cue"} | {"cue_bar": round(place, 5)}
        scratches.append(item)
    return ({**score, "scratches": scratches} if said else score), said
