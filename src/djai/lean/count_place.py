"""Does the count lie where the music turns? Bass notes, chord changes, sung lines, melody and drums, folded on the sixteenths of the beat (DJAI-660, 662).

A grid laid by the loudest drum strokes sits beside the count wherever those strokes are played off the beat, by a sixteenth or by half a beat, and stays steady all the same: every
reading of single bars passes it. The harmony does not follow the drums. ``read`` tells for each part on which of the four sixteenth places of our beat its events fall, over the
song and by ``BLOCK`` bars:

* "off": the bass, the chords AND the chords read without the bass all speak for the same other place, in every block that can be read; or the chords, read both ways, lie on our
  beat but turn on another beat of the bar than its first (``CARRIES`` times as often, more often in every block). ``sixteenths`` is the move of the count that puts them on the beat.
* "on": the chords or the bass speak for our beat and none for another place. "split": they speak for different places, or not in every block. "not known": neither speaks.

``chooses`` says whether the build may move the count by itself: "off", beat 1 then carries the chords, and the low drum does not clearly hold our beat; for a move of whole beats, that
the reading of beat 1 (``beat_one``) hears harmony and bass begin the bar on that same beat.
A melody or sung lines that clearly keep to another place than the bass make it "split". Chords are read with the bass and without it, for an early bass takes the first reading along.

Limits: 4/4. A song whose chords and bass are pushed ahead of the beat all through looks the same as a wrong count, which is why a low drum that holds the beat stops the build (the
sheet still names it). The limits are chosen from the shares told of six real songs (29 December 2026), two to be moved and four that must stay; they are no proof for others.
Method of the events: ``tools/analysis/folds_per_sixteenth.py`` of the set-order branch, read here on the song's own clock.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np
from scipy.signal import butter, sosfiltfilt

BEATS, PLACES, BLOCK = 4, 4, 16
VERBS = {"bass": "the bass falls", "chords": "the chords fall"}
RATE, HOP = 22050, 256
CHORDS = ("chords", "chords without bass")
MIN_EVENTS = {"bass": 40, "chords": 12, "chords without bass": 12}
MIN_IN_BLOCK = {"bass": 12, "chords": 5, "chords without bass": 5}
MIN_AGAINST = {"lines": 8, "melody": 40, "low drum": 40}
SPEAKS, TIMES = 0.40, 1.5          # share of the fullest place; another place than the beat must hold this many times what the beat holds
HOLDS = 2.0                       # another part holds our beat when it falls there this many times as often as on the other place
CARRIES, HALF_WAY = 1.5, 0.8       # beat 1 against beats 2 and 4, and against beat 3, in chord changes
SILENCE_S, SUNG_S = 0.24, 0.2
LEAST_BLOCKS, BLOCKS_AGREE = 3, 2 / 3   # the witness for beat 1 needs this many blocks, and this share of them on one beat
MOVES = {0: (0,), 1: (1,), 2: (2, -2), 3: (-1,)}      # sixteenths the count moves by, for each place in the beat
SAYS = ("on the beat", "a sixteenth after it", "half a beat beside it", "a sixteenth before it")


@dataclass(frozen=True)
class Part:
    n: int
    share: tuple[float, ...]                 # of the four sixteenth places of the beat, the beat first
    beats: tuple[tuple[int, ...], ...]       # events by place and beat of the bar
    blocks: tuple[tuple, ...]                # first bar (from 1), events, shares, and how many fall on beats 1 2 3 4


@dataclass(frozen=True)
class Place:
    state: str                               # "on" | "off" | "split" | "not known"
    sixteenths: int                          # the count should come this much later (minus: earlier)
    chooses: bool
    why: str
    parts: dict[str, Part]

    def as_dict(self) -> dict:
        return asdict(self)


def _mono(x: np.ndarray, rate: int) -> np.ndarray:
    import librosa
    mono = np.asarray(x.mean(axis=1) if x.ndim == 2 else x, np.float32)
    return librosa.resample(mono, orig_sr=rate, target_sr=RATE) if rate != RATE else mono


def _starts(x: np.ndarray) -> np.ndarray:
    import librosa
    if not np.any(np.abs(x) > 1e-4):
        return np.zeros(0)
    env = librosa.onset.onset_strength(y=x, sr=RATE, hop_length=HOP)
    at = librosa.onset.onset_detect(onset_envelope=env, sr=RATE, hop_length=HOP, delta=0.07, wait=5)
    long = int(0.08 * RATE)
    level = np.array([np.sqrt(np.mean(x[a * HOP:a * HOP + long] ** 2) + 1e-20) for a in at])
    return at[level > 10 ** (-25 / 20) * np.percentile(level, 95)] * HOP / RATE if len(at) else np.zeros(0)


def _chords(x: np.ndarray, beat_s: float) -> np.ndarray:
    """Where the notes sounding change most: the beat after against the beat before."""
    import librosa
    if not np.any(np.abs(x) > 1e-4):
        return np.zeros(0)
    chroma, side = librosa.feature.chroma_cqt(y=x, sr=RATE, hop_length=HOP), int(beat_s * RATE / HOP)
    total = np.cumsum(np.pad(chroma, ((0, 0), (1, 0))), axis=1)
    mid = np.arange(side, chroma.shape[1] - side)
    before, after = total[:, mid] - total[:, mid - side], total[:, mid + side] - total[:, mid]
    turn = np.zeros(chroma.shape[1])
    turn[mid] = 1 - (before * after).sum(axis=0) / (np.linalg.norm(before, axis=0) * np.linalg.norm(after, axis=0) + 1e-9)
    peaks = librosa.util.peak_pick(turn, pre_max=side, post_max=side, pre_avg=2 * side, post_avg=2 * side, delta=0.01, wait=2 * side)
    return peaks[turn[peaks] >= np.percentile(turn[peaks], 50)] * HOP / RATE if len(peaks) else np.zeros(0)


def _lines(x: np.ndarray) -> np.ndarray:
    """Where the voice comes in after a silence and stays."""
    step = int(0.02 * RATE)
    level = 20 * np.log10(np.sqrt(np.mean(x[:len(x) // step * step].reshape(-1, step) ** 2, axis=1)) + 1e-9)
    if not len(level) or level.max() < -60:
        return np.zeros(0)
    on, quiet, held = level > np.percentile(level, 95) - 25, int(round(SILENCE_S / 0.02)), int(round(SUNG_S / 0.02))
    return np.array([i for i in range(quiet, len(on) - held) if on[i] and not on[i - quiet:i].any() and on[i:i + held].mean() > 0.6], float) * step / RATE


def events(stems: dict[str, np.ndarray], rate: int, beat_s: float) -> dict[str, np.ndarray]:
    """Seconds of every event, part by part."""
    x = {k: _mono(stems[k], rate) for k in ("drums", "bass", "vocals", "other") if k in stems}
    found = {}
    if "bass" in x:
        found["bass"] = _starts(x["bass"])
    if "bass" in x and "other" in x:
        found["chords"] = _chords(x["bass"] + x["other"], beat_s)
    if "other" in x:
        found["chords without bass"] = _chords(x["other"], beat_s)
    if "vocals" in x:
        found["lines"] = _lines(x["vocals"])
    if "other" in x:
        found["melody"] = _starts(x["other"])
    if "drums" in x:
        for name, hz, kind in (("low drum", 150, "lowpass"), ("high drum", 2500, "highpass")):
            found[name] = _starts(sosfiltfilt(butter(4, hz, kind, fs=RATE, output="sos"), x["drums"]).astype(np.float32))
    return found


def fold(times: np.ndarray, line_s: np.ndarray) -> Part:
    """``line_s``: the second of every bar line, one more than there are bars."""
    steps = PLACES * BEATS
    bar = np.searchsorted(line_s, times, side="right") - 1
    inside = (bar >= 0) & (bar < len(line_s) - 1)
    times, bar = np.asarray(times)[inside], bar[inside]
    at = np.round((times - line_s[bar]) / np.diff(line_s)[bar] * steps).astype(int)
    bar, at = bar + at // steps, at % steps

    def shares(x: np.ndarray) -> tuple[float, ...]:
        return tuple(round(float(v), 3) for v in np.bincount(x % PLACES, minlength=PLACES) / max(len(x), 1))
    counts = np.bincount(at, minlength=steps).reshape(BEATS, PLACES).T
    blocks = tuple((first + 1, int(here.sum()), shares(at[here]), tuple(int(v) for v in np.bincount(at[here], minlength=steps)[::PLACES])) for first in range(0, len(line_s) - 1, BLOCK) if (here := (bar >= first) & (bar < first + BLOCK)).any())
    return Part(len(at), shares(at), tuple(tuple(int(v) for v in row) for row in counts), blocks)


def _speaks(name: str, part: Part | None) -> int | None:
    """The place this part's events fall on, None where it leans to none."""
    if part is None or part.n < MIN_EVENTS[name]:
        return None
    place = int(np.argmax(part.share))
    return place if part.share[place] >= SPEAKS and (place == 0 or part.share[place] >= TIMES * part.share[0]) else None


def speaks_for_our_beat(place: dict | None) -> bool:
    """Do the bass AND the chords, read with the bass and without it, each keep to our beat, and nothing speak against it?
    ``place``: ``Place.as_dict``. Stricter than ``state`` "on", which the bass or the chords alone can give."""
    if not place or place.get("state") != "on":
        return False
    parts = place.get("parts") or {}
    return all((p := parts.get(name)) and p["n"] >= MIN_EVENTS[name] and int(np.argmax(p["share"])) == 0 and p["share"][0] >= SPEAKS
               for name in ("bass", *CHORDS))


def _everywhere(name: str, part: Part, place: int) -> list[int]:
    """First bars of the blocks that do not lean the same way."""
    return [bar for bar, n, share, *_ in part.blocks if n >= MIN_IN_BLOCK[name] and share[place] <= share[0]]


def _carried(chords: Part, place: int) -> int | None:
    """The move after which beat 1 carries the chords; None where no small one does it."""
    for move in MOVES[place]:
        on = np.roll(chords.beats[place], -((move - place) // PLACES))
        if on[0] >= CARRIES * max(on[1], on[3]) and on[0] >= HALF_WAY * on[2]:
            return move
    return None


def _turns_on(parts: dict[str, Part]) -> int | None:
    """The beat of the bar (from 0) the chords turn on where that is not its first, by both readings of them and in every block; else None."""
    found = set()
    for name in CHORDS:
        on = parts[name].beats[0]
        best = int(np.argmax(on))
        others = [n for k, n in enumerate(on) if k != best]
        if best == 0 or on[best] < CARRIES * max(others) or any(sum(at) >= MIN_IN_BLOCK[name] and at[best] <= at[0] for *_, at in parts[name].blocks):
            return None
        found.add(best)
    return found.pop() if len(found) == 1 else None


def judge(parts: dict[str, Part], one: dict | None = None) -> Place:
    """``one``: the build's reading of beat 1 (``report["beat_one"]``)."""
    chords, bass = parts.get("chords"), parts.get("bass")
    says = {name: _speaks(name, parts.get(name)) for name in (*CHORDS, "bass")}
    if len(both := {says[name] for name in CHORDS}) > 1:                   # one witness only when both readings of it say the same
        says["chords"] = None if None in both else -1
    del says[CHORDS[1]]
    if says["chords"] == -1:
        return Place("split", 0, False, "the chords fall in one place with the bass and in another without it", parts)
    spoken = {p for p in says.values() if p is not None}

    def answer(state: str, why: str, sixteenths: int = 0, chooses: bool = False) -> Place:
        return Place(state, sixteenths, chooses, why, parts)
    if not spoken:
        return answer("not known", "neither the bass notes nor the chord changes keep to one place in the beat")
    if spoken == {0}:
        beat = _turns_on(parts) if says["chords"] == 0 else None
        if beat is not None:
            first = (one or {}).get("first_choices") or {}
            agreed = all(first.get(k) == beat for k in ("harmony", "bass")) and not ((one or {}).get("known") and one.get("shift_beats") != beat)
            return answer("off", f"the chords turn on beat {beat + 1} of our bar, in every block" + ("" if agreed else "; harmony and bass do not both begin the bar there, by the reading of beat 1"),
                          PLACES * beat, agreed)
        return answer("on", "; ".join(f"{VERBS[k]} on our beat" if p == 0 else f"no one place for the {k}" for k, p in says.items()))
    if len(spoken) > 1 or None in says.values():
        return answer("split", "; ".join(f"{VERBS[k]} {SAYS[p]}" if p is not None else f"no one place for the {k}" for k, p in says.items()))
    place = spoken.pop()
    if odd := sorted({*_everywhere("chords", chords, place), *_everywhere(CHORDS[1], parts[CHORDS[1]], place), *_everywhere("bass", bass, place)}):
        return answer("split", f"the bass and the chords fall {SAYS[place]}, but not in the blocks from bar {', '.join(map(str, odd))}")
    others = {name: part for name, least in MIN_AGAINST.items() if (part := parts.get(name)) is not None and part.n >= least}
    elsewhere = {name: int(np.argmax(part.share)) for name, part in others.items() if name != "low drum" and max(part.share) >= max(SPEAKS, HOLDS * part.share[place])}
    if elsewhere:                                         # a bass that comes early takes the chords read with it along: these do not follow it
        return answer("split", f"the bass and the chords fall {SAYS[place]}, but " + " and ".join(f"the {name} {SAYS[p]}" for name, p in elsewhere.items()))
    low = others.get("low drum")
    move, held = _carried(chords, place), low is not None and low.share[0] >= max(SPEAKS, HOLDS * low.share[place])
    why = f"the bass and the chords fall {SAYS[place]}, in every block" + ("; the low drum holds our beat" if held else "") + ("" if move is not None else "; moved there, beat 1 would not carry the chords")
    return answer("off", why, MOVES[place][0] if move is None else move, move is not None and not held)


def turns_against(place: dict, beat: int) -> str | None:
    """Do the chords clearly turn on another beat of our bar than ``beat`` (from 0)? ``place``: ``Place.as_dict``. Either
    reading of them is enough, for it only ever stops a move of beat 1."""
    for name in CHORDS:
        part = (place.get("parts") or {}).get(name)
        if not part or part["n"] < MIN_EVENTS[name]:
            continue
        on = part["beats"][0]
        best = int(np.argmax(on))
        if best != beat and on[best] >= CARRIES * max(n for k, n in enumerate(on) if k != best):
            return f"the {name} turn on beat {best + 1} of our bar, not on beat {beat + 1}"
    return None


def block_witness(place: dict) -> tuple[int, str] | None:
    """The beat of our bar (from 0) the chords change on, block by block over the whole song, by both readings of them: a
    witness for beat 1 that does not rest on the song's totals. A block speaks for the beat that carries ``CARRIES`` times
    the changes of the next; ``BLOCKS_AGREE`` of all readable blocks must speak for one beat, ``LEAST_BLOCKS`` at least.
    None otherwise. ``place``: ``Place.as_dict``. Limit: a song whose chords change on beats 1 and 3 alike gives none."""
    found, told = set(), []
    for name in CHORDS:
        blocks = [at for *_, at in ((place.get("parts") or {}).get(name) or {}).get("blocks", ()) if sum(at) >= MIN_IN_BLOCK[name]]
        if len(blocks) < LEAST_BLOCKS:
            return None
        clear = [int(np.argmax(at)) for at in blocks if max(at) >= CARRIES * sorted(at)[-2]]
        beat = max(range(BEATS), key=clear.count)
        if clear.count(beat) < BLOCKS_AGREE * len(blocks):
            return None
        found.add(beat)
        told.append(f"{clear.count(beat)} of {len(blocks)}")
    if len(found) != 1:
        return None
    beat = found.pop()
    return beat, f"the chords change on beat {beat + 1} of our bar in {' and '.join(told)} blocks of {BLOCK} bars (with the bass and without it)"


def read(stems: dict[str, np.ndarray], rate: int, line_s: np.ndarray, one: dict | None = None) -> Place:
    """``stems`` of a song at its tempo, ``line_s`` its bar lines on the same clock."""
    line_s = np.asarray(line_s, float)
    beat_s = float(np.median(np.diff(line_s))) / BEATS
    return judge({k: fold(v, line_s) for k, v in events(stems, rate, beat_s).items()}, one)
