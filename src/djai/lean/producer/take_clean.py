"""What of the song's old drums is left in a take, and where a clean repeat of it stands.

``judge`` is the one verdict on a take, for whoever offers, places or checks one. The take is read at the song's own tempo,
before any stretch (a stretched take reads 0 % with the drums still in it), through its track's own filters. The reading of
the wave is ``checks._leak``; the limits are here: those of the check's ``old_drums``, ``old_drums_quiet`` and ``flam``
rows. The level under the drums is taken against the take alone, not against a remix, which is the stricter way."""
from __future__ import annotations

import math

import librosa
import numpy as np
from scipy.signal import butter, sosfilt

READ_BARS = 4                    # a shorter take is laid end to end up to this, so the check's reading has its 8 hits
LONGEST_BARS = 32                # ... and further, up to this, where few hits reach above the check's 150 Hz
SAME_NOTES = 0.7                 # the pitch classes of two places, sixteenth by sixteenth, this alike: the same music
HOOK_CUT = 170                   # Hz: the high-pass a recorded hook is played through (the styles' manuals)
LOW_CUT = 250                    # Hz: a high-pass here takes an old kick out of a take that is wanted for what lies above
NOT_READ = "not read"
OK, UNSURE, FAULT = "ok", "unsure", "fault"
# a reading is at fault, or unsure, when its share of the take is over the first number and it lies over the second (dB)
LIMITS = {False: ((0.02, -24.0), (0.01, -32.0)), True: ((0.35, -30.0), (0.18, -40.0))}    # False: the take, True: its quiet places
FLAM_S = (0.012, 0.06)           # an old hit this far beside a new one is heard as a flam
FLAMS_AT_FAULT = 8
FILTERS = ("eq", "tilt")         # the desk's devices that change what of the drums is left; level and drive do not count


def grade(share: float, under_db: float, quiet: bool) -> str:
    """The verdict on one reading; ``quiet``: the reading of the take's quiet places."""
    fault, unsure = LIMITS[quiet]
    return FAULT if share > fault[0] and under_db > fault[1] else UNSURE if share > unsure[0] and under_db > unsure[1] else OK


def _worst(states) -> str:
    return max(states, key=(OK, NOT_READ, UNSURE, FAULT).index)


def measure(take: np.ndarray, drums: np.ndarray, rate: int, bpm: float) -> dict:
    """``{"state": "ok" | "unsure" | "fault" | "not read", "share", "quiet_share", "under_db", "hits_per_bar"}`` of a mono
    take against the song's drum part at the same place. ``hits_per_bar``: old hits that stand in it, 0 where it is "ok".
    ``_old``: where old hits stand that can make a flam, in seconds of the take."""
    from . import checks                 # deferred: ``checks`` may take this module in

    full, quiet = (checks._leak(take, drums, take, rate, only) for only in (False, True))
    states = [grade(x[0], x[1], only) for x, only in ((full, False), (quiet, True)) if x]
    if states:
        state = _worst(states)
    else:
        state = NOT_READ if len(checks._strikes(drums, rate)) else OK                # no strike there: nothing to be left
    found = full or quiet
    bars = len(take) / rate * bpm / 240.0
    heard = full is not None and full[0] > LIMITS[False][1][0] and full[1] > LIMITS[False][1][1]
    return {"state": state, "share": None if full is None else round(full[0], 4),
            "quiet_share": None if quiet is None else round(quiet[0], 4), "under_db": None if found is None else round(found[1], 1),
            "hits_per_bar": 0 if state == OK else None if found is None else round(len(found[3]) / bars, 1),
            "_old": full[3] + full[2] if heard else np.zeros(0)}


def _filtered(x: np.ndarray, filters, rate: int) -> np.ndarray:
    """A mono take through those of ``filters`` (a score track's "strip") that change its sound's make-up."""
    if wanted := [d for d in filters if d["kind"] in FILTERS]:
        from .devices import run, strip

        both = np.stack([x, x], 1)
        for d in wanted:
            both = run(strip(d["kind"], **{k: v for k, v in d.items() if k not in ("kind", "why")}), both)
        x = both[:, 0]
    return x


def judge(material, part: str, start: float, end: float, filters=(), played=(), bpm: float | None = None) -> dict:
    """The verdict on song bars ``start`` to ``end`` of a part as a take.

    ``filters``: the "strip" of the take's track; its ``eq`` and ``tilt`` are applied. ``played``: where the new kicks and
    snares fall under it, as places in SONG bars; ``bpm``: the remix's, which sets how wide a gap is in time.

    ``{"state", "share", "quiet_share", "under_db", "hits_per_bar", "flams"}``. The take is read as filtered, and again with
    a further ``HOOK_CUT`` high-pass, and the worse counts: the reading turns from 0 to some percent with little (under 60 %
    of the drum hits agreeing reads as 0)."""
    none = {"share": None, "quiet_share": None, "under_db": None, "hits_per_bar": None, "flams": 0}
    if "drums" not in material.parts:
        return {"state": NOT_READ, **none}
    x, d = (material.take(p, start, end, material.bpm).mean(axis=1) for p in (part, "drums"))
    x = _filtered(x, filters, material.rate)
    low = sosfilt(butter(2, HOOK_CUT, "highpass", fs=material.rate, output="sos"), x).astype(np.float32)
    new = (np.asarray(played, float) - start) * 240.0 / material.bpm                  # seconds from the take's start
    times = max(1, math.ceil(READ_BARS / (end - start) - 1e-9))
    while True:                          # the same sound over and over: more hits to read, the answer is the take's own
        read = [measure(np.tile(y, times), np.tile(d, times), material.rate, material.bpm) for y in (x, low)]
        got = max(read, key=lambda r: ((OK, NOT_READ, UNSURE, FAULT).index(r["state"]), r["share"] or 0))
        if got["state"] != NOT_READ or times * (end - start) >= LONGEST_BARS:
            break
        times *= 2
    old = max((r.pop("_old", np.zeros(0)) for r in read), key=len)
    gaps = [float(np.abs(new - at).min()) * material.bpm / (bpm or material.bpm) for at in old if at < len(x) / material.rate
            ] if len(new) else []
    flams = sum(FLAM_S[0] < gap < FLAM_S[1] for gap in gaps)
    got = {k: v for k, v in got.items() if k != "_old"}
    got["state"] = _worst([got["state"], FAULT if flams >= FLAMS_AT_FAULT else UNSURE if flams else OK])
    return {**got, "flams": flams}


def take_drums(material, part: str, a: float, b: float, highpass: float | None = None) -> dict:
    """``judge`` of song bars ``a`` to ``b`` of a part through the ``highpass`` (Hz, as the desk's ``eq``) its track will
    have, where that is known."""
    return judge(material, part, a, b, filters=[{"kind": "eq", "highpass": highpass}] if highpass else [])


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
    if take_drums(material, part, a, b, highpass)["state"] == OK:
        return a, b
    mine = _notes(material, part, a, b)
    clean = [(got["share"] or 0.0, span) for span in repeats(material, a, b)
             if (got := take_drums(material, part, *span, highpass=highpass))["state"] == OK
             and _alike(mine, _notes(material, part, *span)) >= SAME_NOTES]
    return min(clean)[1] if clean else None
