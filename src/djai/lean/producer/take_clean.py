"""What of the song's old drums is left in a take, and where a clean repeat of it stands.

``judge`` is the one verdict on a take, for whoever offers, places or checks one. The take is read at the song's own tempo,
before any stretch (a stretched take reads 0 % with the drums still in it), through its track's own filters. Whether it is
refused is ``checks.old_heard``, the check's one reading by what can be heard; how much of the take the drums are
(``checks._leak``) is told beside it and counts the flams. The take stands alone, not in a remix, which is the stricter way."""
from __future__ import annotations

import functools
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path

import librosa
import numpy as np
from scipy.signal import butter, sosfilt

READ_BARS = 4                    # a shorter take is laid end to end up to this, so the leftover reading has its 8 hits
LEAST_HITS = 8                   # under 7 hits the check's test of their phase cannot be passed, so nothing would be found
SAME_NOTES = 0.7                 # the pitch classes of two places, sixteenth by sixteenth, this alike: the same music
HOOK_CUT = 170                   # Hz: the high-pass a recorded hook is played through (the styles' manuals)
LOW_CUT = 250                    # Hz: a high-pass here takes an old kick out of a take that is wanted for what lies above
NOT_READ = "not read"
KEPT = "takes.json"              # the readings of a song's takes, in its folder
VOICE_CUTS = (120, 180)          # Hz: the high-passes a failing take of the singer is tried through
OK, UNSURE, FAULT = "ok", "unsure", "fault"
SHORT_LIMITS = ((0.02, -24.0), (0.01, -32.0))       # share and dB under: at fault, unsure (a take too short for old_heard)
FLAM_READ = (0.01, -32.0)        # old hits count towards a flam where they are this share of the take and no further under (dB)
FLAM_S = (0.012, 0.06)           # an old hit this far beside a new one is heard as a flam
FLAMS_AT_FAULT = 8
FILTERS = ("eq", "tilt")         # the desk's devices that change what of the drums is left; level and drive do not count


def _worst(states) -> str:
    return max(states, key=(OK, NOT_READ, UNSURE, FAULT).index)


def measure(take: np.ndarray, drums: np.ndarray, rate: int) -> dict:
    """``{"share", "quiet_share", "under_db"}`` of a mono take against the song's drum part at the same place (None where
    it cannot be read). ``_old``: where old hits stand that can make a flam, in seconds of the take."""
    from . import checks                 # deferred: ``checks`` may take this module in

    full, quiet = (checks._leak(take, drums, take, rate, only) for only in (False, True))
    found = full or quiet
    heard = full is not None and full[0] > FLAM_READ[0] and full[1] > FLAM_READ[1]
    return {"share": None if full is None else round(full[0], 4), "quiet_share": None if quiet is None else round(quiet[0], 4),
            "under_db": None if found is None else round(found[1], 1), "_old": full[3] + full[2] if heard else np.zeros(0)}


def _filtered(x: np.ndarray, filters, rate: int) -> np.ndarray:
    """A mono take through those of ``filters`` (a score track's "strip") that change its sound's make-up."""
    if wanted := [d for d in filters if d["kind"] in FILTERS]:
        from .devices import run, strip

        both = np.stack([x, x], 1)
        for d in wanted:
            both = run(strip(d["kind"], **{k: v for k, v in d.items() if k not in ("kind", "why")}), both)
        x = both[:, 0]
    return x


def _by_share(reads: list) -> str:
    """The verdict where there are too few hits for ``checks.old_heard``: how much of the take the drums are."""
    found = [(x["share"], x["under_db"]) for x in reads if x["share"] is not None]
    if not found:
        return NOT_READ
    for state, (share, under) in zip((FAULT, UNSURE), SHORT_LIMITS):
        if any(s > share and u is not None and u > under for s, u in found):
            return state
    return OK


@functools.lru_cache(maxsize=1)
def _reader() -> str:
    """Which reader made a kept reading: the source of this module and of what it reads with."""
    names = (__name__, f"{__package__}.checks", f"{__package__}.voice", f"{__package__}.devices_tone")
    found = [spec.origin for n in names if (spec := importlib.util.find_spec(n))]
    return hashlib.sha256(b"".join(Path(f).read_bytes() for f in found)).hexdigest()[:16]


def _stamp(material) -> list | None:
    """What a kept reading holds for: the reader, the grid and tempo, and the song's part files; None where there is no
    song folder to keep it in."""
    folder, song = getattr(material, "folder", None), getattr(material, "song", None)
    if folder is None or song is None or not Path(folder).is_dir():
        return None
    files = sorted([*Path(folder).glob("*.npy"), Path(folder) / "song.json"])
    return [_reader(), material.bpm, song.beat0, *([f.name, f.stat().st_size, f.stat().st_mtime_ns] for f in files if f.is_file())]


def _kept(folder, stamp: list) -> dict:
    try:
        held = json.loads((Path(folder) / KEPT).read_text(encoding="utf-8"))
        return held["read"] if held["of"] == stamp else {}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def judge(material, part: str, start: float, end: float, filters=(), played=(), bpm: float | None = None) -> dict:
    """``_judge``, kept in the song's folder (``KEPT``) for whoever asks next: a run's stages are processes of their own."""
    asked = (part, start, end, filters, played, bpm)
    if (stamp := _stamp(material)) is None:
        return _judge(material, *asked)
    key = json.dumps([part, round(float(start), 4), round(float(end), 4), [{k: v for k, v in d.items() if k != "why"} for d in filters],
                      [round(float(x), 4) for x in played], bpm], sort_keys=True)
    if (got := _kept(material.folder, stamp).get(key)) is not None:
        return got
    got = json.loads(json.dumps(_judge(material, *asked), default=float))
    path = Path(material.folder) / KEPT
    part_file = path.with_name(f"{KEPT}.{os.getpid()}.part")
    try:                                 # what others wrote meanwhile is kept; a folder that cannot be written is read again
        part_file.write_text(json.dumps({"of": stamp, "read": {**_kept(material.folder, stamp), key: got}}), encoding="utf-8")
        part_file.replace(path)
    except OSError:
        pass
    return got


def _judge(material, part: str, start: float, end: float, filters=(), played=(), bpm: float | None = None) -> dict:
    """The verdict on song bars ``start`` to ``end`` of a part as a take.

    ``filters``: the "strip" of the take's track; its ``eq`` and ``tilt`` are applied. ``played``: where the new kicks and
    snares fall under it, as places in SONG bars; ``bpm``: the remix's, which sets how wide a gap is in time.

    ``{"state", "share", "quiet_share", "under_db", "worst_db", "hits_per_bar", "flams"}``. ``state``: what the check can
    hear (``checks.old_heard``; by the share where under ``LEAST_HITS`` drum hits fall in the take), or worse where flams
    are counted; ``worst_db``: the loudest old hit against the rest of the
    take; ``hits_per_bar``: old hits that are heard; ``share``: of the take at the drum hits, read as filtered and again with
    a further ``HOOK_CUT`` high-pass, the more counting (it turns from 0 to some percent with little)."""
    from . import checks                 # deferred, as in ``measure``

    none = {"share": None, "quiet_share": None, "under_db": None, "worst_db": None, "hits_per_bar": None, "flams": 0}
    if "drums" not in material.parts:
        return {"state": NOT_READ, **none}
    x, d = (material.take(p, start, end, material.bpm).mean(axis=1) for p in (part, "drums"))
    x = _filtered(x, filters, material.rate)
    hits = checks._strikes(d, material.rate)
    low = sosfilt(butter(2, HOOK_CUT, "highpass", fs=material.rate, output="sos"), x).astype(np.float32)
    new = (np.asarray(played, float) - start) * 240.0 / material.bpm                  # seconds from the take's start
    wide = max(1, math.ceil(READ_BARS / (end - start) - 1e-9))
    read = [measure(np.tile(y, wide), np.tile(d, wide), material.rate) for y in (x, low)]
    old = max((r.pop("_old", np.zeros(0)) for r in read), key=len)
    gaps = [float(np.abs(new - at).min()) * material.bpm / (bpm or material.bpm) for at in old if at < len(x) / material.rate
            ] if len(new) else []
    flams = sum(FLAM_S[0] < gap < FLAM_S[1] for gap in gaps)
    most = max(read, key=lambda r: r["share"] or 0)
    # the check's test of the hits' phase cannot be passed by under 7 hits, and copies of a take laid end to end would make
    # chance look like agreement: a take with fewer is judged by its share
    if 0 < len(hits) < LEAST_HITS:
        state = _by_share(read)
        heard = {"state": state, "worst_db": None, "at": list(hits) if state in (FAULT, UNSURE) else []}
    else:
        heard = checks.old_heard(x, d, x, rate=material.rate, bar_s=240.0 / material.bpm)
    state = _worst([heard["state"], FAULT if flams >= FLAMS_AT_FAULT else UNSURE if flams else OK])
    return {**most, "state": state, "worst_db": heard["worst_db"], "flams": flams,
            "hits_per_bar": 0 if state == OK else round(len(heard["at"]) / (end - start), 1)}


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


def voice_take(material, a: float, b: float) -> dict:
    """The singer's take of song bars ``a`` to ``b`` as it may be played: ``{"take": (a, b) | None, "highpass", "why"}``.
    A take the check refuses is first cleaned (a high-pass of ``VOICE_CUTS``) and read again, then another return of the
    same line is taken, else the take is None: the line is left out, if the lines kept still allow it."""
    if take_drums(material, "voice", a, b)["state"] != FAULT:
        return {"take": (a, b), "highpass": None, "why": "as recorded"}
    for hz in VOICE_CUTS:
        if take_drums(material, "voice", a, b, hz)["state"] != FAULT:
            return {"take": (a, b), "highpass": hz, "why": f"its old drums are not heard through a {hz} Hz high-pass"}
    mine = _notes(material, "voice", a, b)
    found = [(got.get("worst_db") or -99.0, span) for span in repeats(material, a, b)
             if (got := take_drums(material, "voice", *span))["state"] != FAULT
             and _alike(mine, _notes(material, "voice", *span)) >= SAME_NOTES]
    if found:
        x, y = min(found)[1]
        return {"take": (x, y), "highpass": None, "why": f"the same line sung again at bars {x:g}-{y:g}: bars {a:g}-{b:g} hold old drums"}
    return {"take": None, "highpass": None, "why": f"bars {a:g}-{b:g} hold old drums and no return is clean: leave the line out"}


def clean_take(material, part: str, a: float, b: float, highpass: float | None = None) -> tuple[float, float] | None:
    """``(a, b)`` itself where its old drums are under the check's limit, else the cleanest place with the same notes that
    is, else None: then no recording of it is to be offered."""
    if take_drums(material, part, a, b, highpass)["state"] == OK:
        return a, b
    mine = _notes(material, part, a, b)
    clean = [(-99.0 if got.get("worst_db") is None else got["worst_db"], span) for span in repeats(material, a, b)
             if (got := take_drums(material, part, *span, highpass=highpass))["state"] == OK
             and _alike(mine, _notes(material, part, *span)) >= SAME_NOTES]
    return min(clean)[1] if clean else None
