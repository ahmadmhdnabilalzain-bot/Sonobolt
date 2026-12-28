"""Is a song in major or minor at all, and do the notes of two songs go together when one is not?

The Camelot wheel knows major and minor keys only. Many Arabic songs stand in modes with a note half-way between two
semitones (rast, bayati, saba, sikah, huzam) or in one like hijaz: a wheel key for them is wrong, and so is every count of
steps from it. ``of`` reads the pitches of a song's parts and says which case it is; ``fit`` holds the notes of two songs
against each other, with the decks' ``key`` moves; ``key_moves`` offers only a move after which the notes fit better.

Method. Every 46 ms the peaks of the spectrum (186 ms, 150 to 2200 Hz) are read; overtones of a lower peak are dropped; a pitch
counts when it stands still for three frames, or swings evenly round one pitch (a singer's vibrato). The pitches of voice and
melody make one circle of 1200 cents. Then:

* tuning: where the twelve semitones would have to stand to catch the most pitch;
* quarter tones: the best of six quarter-tone scales is laid on the circle, and its half-way notes must hold ``QUARTER_SHARE`` of
  all pitch and at least ``QUARTER_CLEAR`` of what lies there and on the semitones beside it. A singer who slides or a blue
  third leaves the semitones beside it full; a real quarter-tone scale leaves them empty;
* hijaz: the notes a semitone and a major third above the tonic, and nearly nothing between them;
* tonic: the note of the scale with the most bass, melody and ends of phrases.

Limits. The numbers were set on made-up songs and checked on open recordings (``docs/analysis/measurements/mode.md``): no song of
the owner's was used. Pitches too loose to stand on any scale (a crowd, a shout, a slack singer alone) give "not sure", not a mode.
The name of the maqam is not given: songs a fourth or a step apart share the same notes, and only the tonic tells them apart.
Quarter tones that only a slack singer sings, over instruments that leave them out, are missed about one time in three: the song
then gets its wheel key as before. A song that turns to another mode is read as a whole. Nothing here was judged by ear.

``kept(folder)`` measures a song folder once.
``python -m djai.lean.booth.mode SONG_FOLDER ...`` prints one line a song, by number, without its title.
"""
from __future__ import annotations

import json
import os
import sys
from collections.abc import Iterable, Mapping
from pathlib import Path

import numpy as np

from ..energy import to_rate
from .song import DeckSong, load

NAME, VERSION = "mode.json", 1                # raise the version when the numbers change: old files are measured again
NOTES = ("C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B")
MAJOR_MINOR, QUARTER, HIJAZ, UNSURE = "major or minor", "quarter-tone mode", "hijaz", "not sure"
UNREAD = "too little to read"                 # nothing speaks against the key such a song was given
RATE, WINDOW, HOP = 22050, 4096, 1024
LOW_HZ, BASS_LOW_HZ, HIGH_HZ = 150.0, 40.0, 2200.0      # under 150 Hz the body of a guitar and a drum's tone read as notes
PEAK_SHARE, QUIET_SHARE = 0.06, 0.03                    # of the frame's loudest peak; of the part's loud frames
STEADY_CENTS, SWING_CENTS, DRIFT_CENTS = 12.0, 45.0, 25.0
OVERTONE_CENTS = 30.0
GAP_S = 0.3                                             # silence that ends a phrase
MOST_AT_ONCE = 5                                        # pitches at a time: 345 recordings held 4.5 at most; more is noise or clicks
MIN_PITCHES = 200                                       # steady pitches: fewer tell nothing (about 9 s of notes)
BIN, BINS = 5, 240                                      # cents
SPREAD = 20.0                                           # cents a note may stand beside its place
SEMITONE_SCALES = {"major": (0, 200, 400, 500, 700, 900, 1100), "minor": (0, 200, 300, 500, 700, 800, 1000),
                   "harmonic minor": (0, 200, 300, 500, 700, 800, 1100)}
QUARTER_SCALES = {"rast": (0, 200, 350, 500, 700, 900, 1050), "rast, low seventh": (0, 200, 350, 500, 700, 900, 1000),
                  "bayati": (0, 150, 300, 500, 700, 800, 1000), "bayati, high sixth": (0, 150, 300, 500, 700, 850, 1000),
                  "saba": (0, 150, 300, 400, 700, 800, 1000), "huzam": (0, 150, 350, 450, 750, 850, 1050)}
HIJAZ_SCALE = (0, 100, 400, 500, 700, 800, 1000)
STANDS = 0.60               # a scale must catch this much of the pitch; evenly spread pitch gives 0.5
QUARTER_CLEAR, QUARTER_SHARE = 0.50, 0.03
SURE_CLEAR, SURE_SHARE = 0.70, 0.05         # under these "probably": the wrong calls on Western recordings lay here
DOUBT_CLEAR, DOUBT_SHARE = 0.42, 0.02
HALF_WAY_DEAR = 3.0
HIJAZ_NOTE = 0.025          # the least its second and third hold
HIJAZ_GAP = 0.35            # the two notes inside hijaz's wide step, against the notes at its sides
BASS_WEIGHT, ENDS_WEIGHT = 1.0, 1.0
TONIC_CLEAR = 1.25
IN_USE = 0.05               # a note that holds this much of a song's pitch belongs to it
MIN_NOTES = 4               # fewer different notes are a chant or a held tone, not a quarter-tone scale
NOTE_SHARE = 0.03           # a note of the song's list holds this much
GOES, RUBS = 0.75, 0.60     # ``fit`` of made-up major and minor songs: one wheel step 0.83, two 0.75, three 0.59, four 0.49
GAIN = 0.10                 # a ``key`` move must better the fit by this much to be offered
MOVES = (-1, 1, -2, 2, -3, 3)


# ------------------------------------------------------------------------------------------------- pitches of a part
def _peaks(x: np.ndarray, low: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Frame, pitch in cents (C = 0 of every octave, A = 440 Hz) and magnitude of the spectral peaks."""
    frames = np.lib.stride_tricks.sliding_window_view(x, WINDOW)[::HOP]
    top, window = int(HIGH_HZ * WINDOW / RATE) + 2, np.hanning(WINDOW).astype(np.float32)
    mag = np.empty((len(frames), top), np.float32)
    for a in range(0, len(frames), 512):
        mag[a:a + 512] = np.abs(np.fft.rfft(frames[a:a + 512] * window, axis=1))[:, :top]
    first = int(low * WINDOW / RATE)
    loudest, here = mag.max(1, keepdims=True), mag[:, first:-1]
    peak = ((here > mag[:, first - 1:-2]) & (here >= mag[:, first + 1:]) & (here > PEAK_SHARE * loudest)
            & (loudest > QUIET_SHARE * np.percentile(loudest, 95)))
    frame, k = np.nonzero(peak)
    k += first
    left, mid, right = (np.log(mag[frame, k + d] + 1e-9) for d in (-1, 0, 1))
    k = k + np.clip(0.5 * (left - right) / (left - 2 * mid + right - 1e-12), -0.5, 0.5)
    return frame, 6900 + 1200 * np.log2(k * RATE / WINDOW / 440), mag[frame, np.round(k).astype(int)]


def _no_overtones(frame: np.ndarray, cents: np.ndarray, mag: np.ndarray) -> np.ndarray:
    """True for peaks that are not an overtone of a lower one of the same frame."""
    keep, harmonics = np.ones(len(frame), bool), 1200 * np.log2(np.arange(2, 17))
    edges = np.flatnonzero(np.diff(frame, prepend=-1, append=-1))
    for a, b in zip(edges, edges[1:]):
        over = cents[a:b, None] - cents[None, a:b]
        overtone = (np.abs(over[..., None] - harmonics).min(-1) < OVERTONE_CENTS) & (mag[None, a:b] > 0.15 * mag[a:b, None])
        keep[a:b] = ~overtone.any(1)
    return keep


def pitches(x: np.ndarray, rate: int, low: float = LOW_HZ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The pitches a part holds: frame, cents, weight. Slides, shouts and drums mostly fall out."""
    x = np.asarray(x, np.float32)
    x = to_rate(x.mean(1) if x.ndim == 2 else x, rate)
    nothing = np.zeros(0, int), np.zeros(0), np.zeros(0)
    if len(x) < WINDOW or not np.any(np.abs(x) > 1e-6):
        return nothing
    frame, cents, mag = _peaks(x, BASS_LOW_HZ)               # low notes are read to know their overtones, then left out
    keep = _no_overtones(frame, cents, mag) & (cents >= 6900 + 1200 * np.log2(low / 440))
    frame, cents, mag = frame[keep], cents[keep], mag[keep]
    if len(frame) < 5:
        return nothing
    place = frame * 1e5 + cents

    def carried_on(k: np.ndarray, step: int) -> np.ndarray:
        """The peak one frame on (or back) that goes on from peak ``k``; -1 where it stops."""
        want = place[k] + step * 1e5
        j = np.clip(np.searchsorted(place, want), 1, len(place) - 1)
        j = np.where(np.abs(place[j - 1] - want) < np.abs(place[j] - want), j - 1, j)
        return np.where((k >= 0) & (np.abs(place[j] - want) < SWING_CENTS), j, -1)

    here = np.arange(len(frame))
    back, on = carried_on(here, -1), carried_on(here, 1)
    back2, on2 = carried_on(back, -1), carried_on(on, 1)
    held = (back >= 0) & (on >= 0)
    flat = held & (np.abs(cents[back] - cents) < STEADY_CENTS) & (np.abs(cents[on] - cents) < STEADY_CENTS)
    swing = (held & (back2 >= 0) & (on2 >= 0) & ~flat
             & (np.abs(cents[back] + cents[back2] - cents[on] - cents[on2]) < 2 * DRIFT_CENTS))
    middle = (cents[back2] / 2 + cents[back] + cents + cents[on] + cents[on2] / 2) / 4
    use = flat | swing
    return frame[use], np.where(swing, middle, cents)[use], np.sqrt(mag[use])


# ------------------------------------------------------------------------------------------------- the circle of cents
def _circle(cents: np.ndarray, weight: np.ndarray) -> np.ndarray:
    """Share of the pitch in every ``BIN`` cents of the octave."""
    h = np.bincount(np.round(cents / BIN).astype(int) % BINS, weight, BINS)
    return h / h.sum() if h.sum() > 0 else h


def _near(circle: np.ndarray) -> np.ndarray:
    """Share of the pitch that stands at each place of the octave, or beside it within a singer's reach."""
    away = np.minimum(np.arange(BINS), BINS - np.arange(BINS)) * BIN
    return np.real(np.fft.ifft(np.fft.fft(circle) * np.fft.fft(np.exp(-0.5 * (away / SPREAD) ** 2))))


def _odd_ones(scale: tuple[int, ...]) -> list[int]:
    """The notes between the semitones. Huzam's first note is one itself: there the odd ones out are the others."""
    half = [c for c in scale if c % 100]
    return half if len(half) <= len(scale) / 2 else [c for c in scale if not c % 100]


def _best(near: np.ndarray, scales: Mapping[str, tuple[int, ...]]) -> tuple[float, tuple[int, ...], int]:
    """``(share caught, scale, place of its first note in cents)``. A scale with an empty note scores a little less, and much less
    when that note is a half-way one: a quarter-tone scale is only laid where its quarter tones are played."""
    found = []
    for scale in scales.values():
        notes = np.stack([np.roll(near, -c // BIN) for c in scale])
        dear = np.array([[HALF_WAY_DEAR if c in _odd_ones(scale) else 0.5] for c in scale])
        score = notes.sum(0) - (dear * np.clip(QUARTER_SHARE - notes, 0, None)).sum(0)
        k = int(score.argmax())
        found.append((float(score[k]), scale, k * BIN))
    return max(found)


def _semitones(near: np.ndarray) -> tuple[float, int]:
    """``(share on the best twelve semitones, their offset from A = 440 Hz in cents, -50 to 45)``."""
    share, k = max((float(near[k::100 // BIN].sum()), k) for k in range(100 // BIN))
    return share, (k * BIN + 50) % 100 - 50


def _quarters(near: np.ndarray, scale: tuple[int, ...], place: int) -> tuple[float, float]:
    """``(how alone the half-way notes of the scale stand, their share of all pitch)``."""
    at = [(place + c) // BIN % BINS for c in _odd_ones(scale)]
    own = near[at]
    beside = np.maximum(near[[(k - 50 // BIN) % BINS for k in at]], near[[(k + 50 // BIN) % BINS for k in at]])
    return float((own * own / (own + beside + 1e-9)).sum() / (own.sum() + 1e-9)), float(own.sum())


# ------------------------------------------------------------------------------------------------- the mode of a song
def _phrase_ends(frame: np.ndarray, cents: np.ndarray, weight: np.ndarray) -> np.ndarray:
    """Circle of the pitches held just before the part falls silent."""
    gap = int(GAP_S * RATE / HOP)
    edges = np.unique(frame)
    last = edges[np.diff(edges, append=edges[-1] + 10 * gap) > gap] if len(edges) else edges
    use = np.zeros(len(frame), bool)
    for k in last:
        use |= (frame > k - gap) & (frame <= k)
    return _circle(cents[use], weight[use])


def _tonic(scale: tuple[int, ...], place: int, melody: np.ndarray, bass: np.ndarray, ends: np.ndarray) -> tuple[int, bool]:
    """``(tonic in cents, sure)``: the note of the scale with the most bass, melody and ends of phrases."""
    at = [(place + c) // BIN % BINS for c in scale]
    score = _near(melody)[at] + BASS_WEIGHT * _near(bass)[at] + ENDS_WEIGHT * _near(ends)[at]
    order = np.argsort(score)[::-1]
    return at[order[0]] * BIN, bool(score[order[0]] > TONIC_CLEAR * score[order[1]])


def of(parts: Mapping[str, np.ndarray], rate: int) -> dict:
    """The mode of a song from its parts ``vocals``, ``other`` and ``bass`` (or ``mix`` alone), JSON-able.

    ``kind``: ``major or minor`` (the wheel applies; which key it is, ``estimate_key`` says), ``quarter-tone mode``, ``hijaz``, or
    ``not sure`` with ``why``, or ``too little to read``. ``tonic``, ``notes`` (those in use): cents above C at A = 440 Hz.
    ``clear`` and ``share``: how alone the half-way notes stand and how much of the pitch they hold. ``stands``: share of the
    pitch the scale catches. A voice too loose to stand on a scale (rap, shouts) is left out when the melody alone does."""
    tunes = {k: pitches(parts[k], rate) for k in ("vocals", "other", "mix") if k in parts}
    tunes = {k: t for k, t in tunes.items() if 0 < len(t[0]) <= MOST_AT_ONCE * len(np.unique(t[0]))}
    bass = _circle(*pitches(parts["bass"], rate, BASS_LOW_HZ)[1:]) if "bass" in parts else np.zeros(BINS)
    found = _judge(list(tunes.values()), bass)
    if found["kind"] not in (UNSURE, UNREAD) or len(tunes) < 2:
        return found
    alone = {k: _judge([t], bass) for k, t in tunes.items()}
    if "circle" in found:                 # doubt on a few half-way notes: one part that holds them clearly settles it
        clear = next((m for m in alone.values() if m["kind"] == QUARTER), None)
        numbers = {k: v for k, v in found.items() if k != "why"}
        return numbers | {k: clear[k] for k in ("kind", "tonic", "tonic_sure", "notes")} if clear else found
    return {**alone["other"], "without_voice": True} if alone["other"]["kind"] not in (UNSURE, UNREAD) else found


def _judge(tunes: list[tuple[np.ndarray, np.ndarray, np.ndarray]], bass: np.ndarray) -> dict:
    count = sum(len(f) for f, _, _ in tunes)
    if count < MIN_PITCHES:
        return {"kind": UNREAD, "pitches": count}
    melody = _circle(np.concatenate([c for _, c, _ in tunes]), np.concatenate([w / w.sum() for _, _, w in tunes]))
    ends = np.sum([_phrase_ends(*t) for t in tunes], axis=0) / len(tunes)
    near = _near(melody)
    grid, tuning = _semitones(near)
    caught, scale, place = _best(near, QUARTER_SCALES)
    clear, share = _quarters(near, scale, place)
    out = {"pitches": count, "clear": round(clear, 2), "share": round(share, 3), "stands": round(max(grid, caught), 2),
           "tuning_cents": tuning, "circle": _stored(melody)}
    if max(grid, caught) < STANDS:
        return {"kind": UNSURE, "why": "the pitches are too loose to stand on a scale", **{k: v for k, v in out.items() if k != "circle"}}
    kind = MAJOR_MINOR
    if clear >= DOUBT_CLEAR and share >= DOUBT_SHARE:
        if clear < QUARTER_CLEAR or share < QUARTER_SHARE:
            return {"kind": UNSURE, "why": "some notes stand between two semitones", **out}
        kind = QUARTER
    elif stand := _hijaz(near, melody, bass, ends):
        kind, scale, place = HIJAZ, HIJAZ_SCALE, stand[0]
    out |= {"kind": kind, "notes": _in_use(near, tuning)}
    if kind != MAJOR_MINOR and len(out["notes"]) < MIN_NOTES:
        return {**out, "kind": UNSURE, "why": "too few different notes"}
    if kind != MAJOR_MINOR:
        out["tonic"], out["tonic_sure"] = _tonic(scale, place, melody, bass, ends)
    return out


def _in_use(near: np.ndarray, tuning: int) -> list[int]:
    """The notes the song uses, to the nearest quarter tone of its own tuning, in cents."""
    at = [(tuning + 50 * k) // BIN % BINS for k in range(24)]
    held = near[at]
    return [at[k] * BIN for k in range(24) if held[k] >= NOTE_SHARE and held[k] >= held[k - 1] and held[k] > held[(k + 1) % 24]]


def _hijaz(near: np.ndarray, melody: np.ndarray, bass: np.ndarray, ends: np.ndarray) -> tuple[int] | None:
    """``(tonic,)`` when the song stands on hijaz: its wide step is there with nearly nothing inside, and its tonic is home.
    The same seven notes with their home a fourth higher are harmonic minor, which the wheel knows."""
    _, scale, place = _best(near, {"hijaz": HIJAZ_SCALE})
    home, sure = _tonic(scale, place, melody, bass, ends)
    second, whole, minor_third, third = (near[(place + c) // BIN % BINS] for c in (100, 200, 300, 400))
    step = min(second, third) > HIJAZ_NOTE and max(whole, minor_third) < HIJAZ_GAP * min(second, third)
    return (place,) if sure and home == place and step else None


def _stored(circle: np.ndarray) -> list[float]:
    """The circle in steps of ten cents, thousandths of all pitch."""
    return np.round(1000 * circle.reshape(-1, 2).sum(1), 1).tolist()


# ------------------------------------------------------------------------------------------------- two songs together
def fit(one: Mapping, two: Mapping, move_one: float = 0.0, move_two: float = 0.0) -> float | None:
    """Share of the pitch of each song that stands on a note the other one uses too, 0 to 1 (the weaker of the two sides), after
    each deck's ``key`` move in semitones. None when a song has no pitches to compare."""
    if not one.get("circle") or not two.get("circle"):
        return None
    sides = []
    places, stored = np.arange(BINS) * BIN, np.arange(BINS // 2) * 2 * BIN + BIN / 2
    circles = [np.interp(places - 100 * move, stored, np.asarray(m["circle"], float), period=1200)
               for m, move in ((one, move_one), (two, move_two))]
    a, b = (c / c.sum() for c in circles)
    for mine, other in ((a, b), (b, a)):
        sides.append(float((mine * np.clip(_near(other) / IN_USE, 0, 1)).sum()))
    return round(min(sides), 2)


def verdict(value: float | None) -> str:
    """The fit in words. The two borders stand where one and three steps on the wheel stand for major and minor songs."""
    if value is None:
        return "their notes cannot be compared"
    say = "their notes go together" if value >= GOES else "some of their notes rub" if value >= RUBS else "their notes clash"
    return f"{say} (fit {value:.2f})"


def key_moves(moved: Mapping, other: Mapping, now: float = 0.0, other_move: float = 0.0,
              moves: Iterable[float] = MOVES) -> list[tuple[float, float]]:
    """``(move, fit)`` of the ``key`` moves of a deck that bring its notes nearer to the other's, best first. Empty when none does:
    a semitone move cannot put a quarter tone right."""
    before = fit(moved, other, now, other_move)
    if before is None:
        return []
    found = [(move, fit(moved, other, move, other_move)) for move in moves if move != now]
    return sorted(((m, f) for m, f in found if f >= max(before + GAIN, RUBS)), key=lambda x: (-x[1], abs(x[0])))


# ------------------------------------------------------------------------------------------------- one song in words
def on_wheel(m: Mapping | None) -> bool:
    """False when the song has no place on the Camelot wheel, or none that is sure. A song never read, or with too few held notes to
    read, counts as on it: its key is as sure as it was."""
    return not m or m["kind"] in (MAJOR_MINOR, UNREAD)


def note(cents: float) -> str:
    """The note at a place of the octave, to the nearest quarter tone: ``E half-flat``."""
    k = int(round(cents / 50)) % 24
    if k % 2 == 0:
        return NOTES[k // 2]
    above, below = NOTES[(k + 1) // 2 % 12], NOTES[k // 2]
    return f"{above} half-flat" if len(above) == 1 else f"{below} half-sharp"


def tuning_apart(one: Mapping | None, two: Mapping | None, move_one: float = 0.0, move_two: float = 0.0) -> float | None:
    """How many cents the second song's semitones stand above the first's (-50 to 50), after the decks' ``key`` moves: the wheel cannot
    see it. ``None`` when a tuning was not read. Both are readings of the whole song, to about 5 cents at best."""
    if not one or not two or "tuning_cents" not in one or "tuning_cents" not in two:
        return None
    apart = two["tuning_cents"] + 100 * move_two - one["tuning_cents"] - 100 * move_one
    return round((apart + 50) % 100 - 50, 1)


def named(m: Mapping, move: float = 0.0) -> str:
    """What stands where a key would stand, for a song that is not on the wheel, after the deck's ``key`` move."""
    if m["kind"] == UNSURE:
        return f"no sure key: {m['why']}; do not count wheel steps"
    kind = "neither major nor minor (like hijaz)" if m["kind"] == HIJAZ else (
        QUARTER if m["clear"] >= SURE_CLEAR and m["share"] >= SURE_SHARE else f"probably a {QUARTER}")
    in_tune = 100 * move - m["tuning_cents"]
    return (f"{kind}, tonic {note(m['tonic'] + in_tune)}{'' if m['tonic_sure'] else ' (not sure)'}, wheel does not apply; "
            f"notes {' '.join(note(c + in_tune).replace(' half-', '-half-') for c in _from(m['notes'], m['tonic']))}")


def said(m: Mapping | None) -> str:
    """``named`` for a song that is not on the wheel, nothing for one that is."""
    return "" if on_wheel(m) else named(m)


def matches(modes: Mapping[str, Mapping]) -> list[str]:
    """One line a pair of songs of which at least one is off the wheel: do their notes go together, and does a ``key`` move help."""
    lines, songs = [], sorted(modes.items())
    for i, (a, one) in enumerate(songs):
        for b, two in songs[i + 1:]:
            value = fit(one, two)
            if value is None or (on_wheel(one) and on_wheel(two)):
                continue
            better = key_moves(two, one) if value < GOES else []
            helps = f'; better with "key": {better[0][0]:g} on {b} ({better[0][1]:.2f})' if better else ""
            lines.append(f"{a} with {b}: {verdict(value)}{helps}")
    return lines


def _from(notes: Iterable[int], tonic: int) -> list[int]:
    return sorted(notes, key=lambda c: (c - tonic + 25) % 1200)


def read(song: DeckSong) -> dict:
    """``of`` a song on a deck, all of it."""
    return of({k: song.read(k, 0, len(song.audio[k])) for k in ("vocals", "other", "bass")}, song.rate)


def kept(folder: str | Path) -> dict:
    """The mode of a song folder, measured once and kept in its ``mode.json``; again when a part changes."""
    path = Path(folder) / NAME
    parts = [(Path(folder) / f"{k}.npy").stat() for k in ("vocals", "other", "bass")]
    stamp = [VERSION, *([p.st_mtime_ns, p.st_size] for p in parts)]
    try:
        found = json.loads(path.read_text(encoding="utf-8"))
        if found["of"] == stamp:
            return found["mode"]
    except (OSError, ValueError, KeyError, TypeError):
        pass
    found = read(load(folder))
    part = path.with_suffix(f".{os.getpid()}.part")          # two rehearsals may measure the same song at once
    try:
        part.write_text(json.dumps({"of": stamp, "mode": found}), encoding="utf-8")
        part.replace(path)
    except OSError:                                          # a folder that cannot be written is measured again next time
        pass
    return found


def main(argv: list[str] | None = None) -> int:
    for k, folder in enumerate(sys.argv[1:] if argv is None else argv, 1):
        m = kept(folder)
        numbers = " ".join(f"{name} {m[name]}" for name in ("clear", "share", "stands", "tuning_cents", "pitches") if name in m)
        print(f"song {k}: {m['kind'] if on_wheel(m) else named(m)} | {numbers}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
