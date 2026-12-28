"""Where to come into and go out of a song, and whose voice sits well over whose music (DJAI-576).

``points`` reads the sheet and the sections of one song. ``over`` rates each song's voice over every other song's bass and
melody. The ratings are kept beside the songs and worked out again when a song folder has changed.

Both sides start on a phrase of the song's own grid (``phrase_starts``): every 8 bars from each section's start, or from
bar 1 where no sections are known. The voice also has to start a line there.

The rating reads the voice's held notes (the same note for a beat), moved by the key move, against the bass and chord of
the other song at that beat. A chord or bass note counts 1; a note a semitone from a chord note (in any octave) that is not
one itself, or a tritone over the bass, clashes and counts 0; any other note counts 0.5. From the mean a little is taken
for the key move and the tempo change, and the clashing share counts against the rest once more. A pair that clashes on
more than ``CLASH_MOST`` of the held notes is not listed. Only tempos within ``mashup.TEMPO_TOL`` are offered; half and
double time are not.

Limits: the notes are estimates from the parts, and a rapped or spoken voice has too few held ones to be rated. The mix
points are a rule (phrase starts with drums and hardly any voice). The rating is a hand-set number from 0 to 1, not a
probability, and nobody's ears have checked it.

Measured on 25 real songs' separated parts: ``docs/BOOTH-PAIRS.md``. In short: the rating throws out wrong keys and only
weakly tells partners apart, so it is a gate, never shown, and the list is ordered by the smallest change to the songs.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from .. import mashup
from . import sections as section_file
from .song import load

PHRASE = 8                  # bars
DRUMS_FROM = 4              # mean sheet step of the drums over the phrase
VOICE_SHARE = 0.25          # of its beats: more is too much voice for a mix point, less too little for a voice to lend
POINTS = 3
BEST = 3                    # pairs listed for a voice
WORTH = 0.55                # a score under this is not listed
VERSION = 4
CLASH_MOST = 0.2            # of the voice's held time
HELD_LEAST = 8              # held eighths in a phrase, under which the voice is not rated
KEY_MOVES = (-2, -1, 0, 1, 2)
KEY_COST = 0.02             # a semitone moved
TEMPO_COST = 0.1            # at the tempo limit
CHORD_FROM = 0.35           # a note belongs to the chord from this share of the strongest
NOTE_RATE = 11025
MIDI = np.arange(36, 85)    # C2 to C6


def phrase_starts(bars: int, sections: list[dict] = ()) -> list[int]:
    """Bars (from 1) where a whole phrase of the song's own grid starts."""
    spans = [(int(s["start_bar"]), int(s["end_bar"])) for s in sections] or [(0, bars)]
    return sorted({b + 1 for a, z in spans for b in range(a, z, PHRASE) if 0 <= b and b + PHRASE <= bars})


def points(record: dict, sheet: dict, sections: list[dict] = ()) -> dict:
    """``{"in": [bar], "out": [bar], "why": {"in"|"out": reason}}``, bars from 1: phrase starts with drums and hardly any
    voice, on the first half of the song for coming in and the second for going out. ``why`` says why a side is empty."""
    steps, sung, bars = (sheet.get("steps") or {}).get("drums"), sheet.get("sung"), int(record["bars"])
    if not steps or not sung:
        return {"in": [], "out": [], "why": {"in": "the song sheet was not measured", "out": "the song sheet was not measured"}}
    starts = phrase_starts(bars, sections)
    out: dict = {"why": {}}
    for side, half in (("in", [b for b in starts if b <= bars / 2 + 1]), ("out", [b for b in starts if b > bars / 2])):
        quiet = [b for b in half if "".join(sung[b - 1:b - 1 + PHRASE]).count("x") <= VOICE_SHARE * 4 * PHRASE]
        good = [b for b in quiet if np.mean(steps[b - 1:b - 1 + PHRASE]) >= DRUMS_FROM]
        out[side] = good[:POINTS] if side == "in" else good[-POINTS:]
        if not good:
            where = "first" if side == "in" else "second"
            out["why"][side] = (f"no whole phrase of {PHRASE} bars in the {where} half" if not half else
                                f"the voice is in every phrase of the {where} half" if not quiet else
                                f"no drums in the phrases without voice of the {where} half")
    return out


def line_starts(sheet: dict, starts: list[int]) -> list[int]:
    """Of the phrase ``starts``, those where a line of the voice begins (a pickup before the bar line is allowed) and the
    voice goes on for enough of the phrase to be worth lending."""
    sung = sheet.get("sung") or []
    return [b for b in starts if b - 1 + PHRASE <= len(sung) and "x" in sung[b - 1][:2]
            and (b == 1 or sung[b - 2][1:3] == "..")
            and "".join(sung[b - 1:b - 1 + PHRASE]).count("x") >= VOICE_SHARE * 4 * PHRASE]


def _songs(songs_dir: Path) -> dict[str, Path]:
    """The folders that are songs: a drum machine's or a sample bank's is left out."""
    return {p.name: p for p in sorted(songs_dir.iterdir()) if (p / "song.json").is_file() and not (p / "made.json").is_file()}


def _stamp(folder: Path) -> list:
    files = [folder / name for name in ("song.json", "sheet.json", "structure.json", "vocals.npy", "bass.npy", "other.npy")]
    return [[f.stat().st_mtime_ns, f.stat().st_size] for f in files if f.is_file()]


def _strength(x: np.ndarray, rate: int) -> np.ndarray:
    """How much each note of ``MIDI`` sounds in ``x``: its partials summed, so a harmonic is not taken for the note."""
    size = 1 << 15
    spec = np.abs(np.fft.rfft(x * np.hanning(len(x)), size))
    hz = 440.0 * 2 ** ((MIDI - 69) / 12)
    out = np.zeros(len(MIDI))
    for k, weight in ((1, 1.0), (2, 0.5), (3, 0.33), (4, 0.25)):
        at = np.clip(np.round(hz * k * size / rate).astype(int), 1, len(spec) - 2)
        out += weight * np.maximum.reduce([spec[at - 1], spec[at], spec[at + 1]])
    out[spec[np.clip(np.round(hz * size / rate).astype(int), 1, len(spec) - 2)] < 0.2 * spec.max()] = 0.0     # no root, no note
    return out


def notes(song) -> dict:
    """``voice``: the note (0 to 11, -1 none) of every eighth; ``chord``: 12 flags a beat; ``bass``: the bass note a beat."""
    from scipy.signal import resample_poly

    beats = song.bars * 4
    parts = {name: resample_poly(np.asarray(song.audio[name], np.float32).mean(1) * song.scale, 1, song.rate // NOTE_RATE)
             for name in ("vocals", "bass", "other")}
    beat = 60.0 / song.bpm * NOTE_RATE
    start = song.beat0 / song.rate * NOTE_RATE

    def piece(name, a, b):
        return parts[name][int(start + a * beat):int(start + b * beat)]

    voice = np.full(beats * 2, -1)
    loud = np.sqrt(np.mean(parts["vocals"] ** 2) + 1e-12)
    for k in range(beats * 2):
        x = piece("vocals", k / 2, k / 2 + 0.5)
        if len(x) > 256 and np.sqrt(np.mean(x ** 2)) > max(0.5 * loud, 0.003):
            found = _strength(x, NOTE_RATE)
            if found.max() > 0:
                voice[k] = MIDI[int(np.argmax(found))] % 12
    chord, bass = np.zeros((beats, 12), bool), np.full(beats, -1)
    for k in range(beats):
        low, high = piece("bass", k, k + 1), piece("other", k, k + 1)
        if len(low) > 256 and np.abs(low).max() > 0.003:
            found = _strength(low, NOTE_RATE)
            if found.max() > 0:
                bass[k] = MIDI[int(np.argmax(found))] % 12
                chord[k, bass[k]] = True
        if len(high) > 256 and np.abs(high).max() > 0.003:
            found = _strength(high, NOTE_RATE)
            by_note = np.array([found[MIDI % 12 == pc].max() for pc in range(12)])
            if by_note.max() > 0:
                chord[k] |= by_note >= CHORD_FROM * by_note.max()
    return {"voice": voice, "chord": chord, "bass": bass}


def _held(voice: np.ndarray) -> np.ndarray:
    """``(n, 12)``: a one where an eighth holds its note into the next or out of the last."""
    same = (voice[1:] == voice[:-1]) & (voice[1:] >= 0)
    held = np.r_[False, same] | np.r_[same, False]
    out = np.zeros((len(voice), 12))
    out[np.flatnonzero(held), voice[held]] = 1
    return out


def _worth(chord: np.ndarray, bass: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """``(eighths, 12)`` twice: what each note counts there, and whether it clashes."""
    near = np.roll(chord, 1, 1) | np.roll(chord, -1, 1)
    over_bass = (np.arange(12)[None, :] - bass[:, None]) % 12
    bad = ~chord & (near | ((bass[:, None] >= 0) & (over_bass == 6)))
    good = np.where(chord, 1.0, np.where(bad, 0.0, 0.5))
    good[~chord.any(1)] = 0.5            # nothing sounds there: neither right nor wrong
    return np.repeat(good, 2, 0), np.repeat(bad, 2, 0).astype(float)


def by_change(m: dict) -> tuple:
    """The order pairs are listed in: those that clash last, then the smallest change to the songs."""
    return m["clash"] > CLASH_MOST, abs(m["key"]), abs(m["tempo"]), m["clash"]


def _rate(voice: list[tuple[int, np.ndarray]], music: dict[str, list], bpm: float, key_moves) -> list[dict]:
    """For each other song the place of the voice's phrases that asks the smallest key move and still passes, the better
    rated one among equals; where none passes, the best rated. ``voice``: ``(bar, held (64, 12))``;
    ``music``: number -> ``(bpm, [(bar, counts (64, 12), clashes (64, 12))])``."""
    out = []
    moved = np.stack([np.roll(h, k, 1).ravel() for _, h in voice for k in key_moves])
    total = np.repeat([h.sum() for _, h in voice], len(key_moves))
    for no, (their_bpm, places) in music.items():
        change = bpm / their_bpm - 1              # of the music, to meet the voice
        if not places or abs(change) > mashup.TEMPO_TOL + 1e-9:
            continue
        fit = moved @ np.stack([g.ravel() for _, g, _ in places]).T / total[:, None]
        wrong = moved @ np.stack([b.ravel() for _, _, b in places]).T / total[:, None]
        cost = KEY_COST * np.tile(np.abs(key_moves), len(voice))[:, None] + TEMPO_COST * abs(change) / mashup.TEMPO_TOL
        score = np.clip(fit - cost, 0, 1) * (1 - wrong)
        passes = (wrong <= CLASH_MOST) & (score >= WORTH)
        rank = np.where(passes, 10 - np.tile(np.abs(key_moves), len(voice))[:, None] + 0.5 * score, score - 2 * (wrong > CLASH_MOST))
        v, p = np.unravel_index(np.argmax(rank), rank.shape)
        out.append({"over": no, "bar": voice[v // len(key_moves)][0], "on": places[p][0], "bars": PHRASE,
                    "key": int(key_moves[v % len(key_moves)]), "tempo": round(100 * change, 1),
                    "clash": round(float(wrong[v, p]), 2), "score": round(float(score[v, p]), 2)})
    return sorted(out, key=by_change)


def _facts(sheet: dict, bar: int) -> dict:
    """What a DJ weighs himself about the phrase from ``bar``: how loud it is and on how many beats it is sung."""
    loud, sung = (sheet.get("loud_db") or [])[bar - 1:bar - 1 + PHRASE], "".join((sheet.get("sung") or [])[bar - 1:bar - 1 + PHRASE])
    return {"loud_db": round(float(np.mean(loud)), 1) if loud else None, "sung": round(sung.count("x") / len(sung), 2) if sung else None}


def _read(folder: Path) -> tuple[float, list, list, str | None, dict]:
    """``(bpm, voice phrases, music phrases, why the voice is not rated, the sheet)`` of one song."""
    song = load(folder)
    record = json.loads((folder / "song.json").read_text(encoding="utf-8"))
    sheet = json.loads((folder / "sheet.json").read_text(encoding="utf-8"))
    found = section_file.read(folder) or {"sections": record.get("sections") or []}
    starts = phrase_starts(song.bars, found["sections"])
    read = notes(song)
    voice, music = [], []
    for b in line_starts(sheet, starts):
        held = _held(read["voice"][(b - 1) * 8:(b - 1 + PHRASE) * 8])
        if held.sum() >= HELD_LEAST:
            voice.append((b, held))
    for b in starts:
        chord, bass = read["chord"][(b - 1) * 4:(b - 1 + PHRASE) * 4], read["bass"][(b - 1) * 4:(b - 1 + PHRASE) * 4]
        if len(chord) == PHRASE * 4 and chord.any(1).mean() >= 0.5:
            music.append((b, *_worth(chord, bass)))
    why = None
    if not voice:
        why = ("no line of the voice starts on a phrase start" if not line_starts(sheet, starts) else
               "the voice holds too few notes to judge the key (rapped or spoken)")
    return song.bpm, voice, music, why, sheet


def _work(songs_dir: Path, key_moves: tuple, every: bool) -> dict:
    songs = _songs(songs_dir)
    stamps = {no: _stamp(folder) for no, folder in songs.items()}
    kept_file = songs_dir / "pairs.json"
    asked = [VERSION, list(key_moves), every]
    try:
        kept = json.loads(kept_file.read_text(encoding="utf-8"))
        if kept["version"] == asked and kept["stamps"] == stamps:
            return kept
    except (OSError, ValueError, KeyError):
        pass
    read = {}
    for no, folder in songs.items():
        try:
            read[no] = _read(folder)
        except (OSError, ValueError, KeyError):       # a half made song has no pairs
            continue
    over_, why = {}, {}
    for no, (bpm, voice, _, reason, sheet) in read.items():
        music = {n: (r[0], r[2]) for n, r in read.items() if n != no}
        ranked = _rate(voice, music, bpm, key_moves) if voice else []
        if not every:
            ranked = [m for m in ranked if m["clash"] <= CLASH_MOST and m["score"] >= WORTH][:BEST]
        for m in ranked:
            m["voice"], m["music"] = _facts(sheet, m["bar"]), _facts(read[m["over"]][4], m["on"])
        over_[no] = ranked
        if not ranked:
            why[no] = reason or f"no other song within {mashup.TEMPO_TOL:.0%} of its tempo takes it without a clash"
    kept = {"version": asked, "stamps": stamps, "over": over_, "why": why}
    try:
        kept_file.write_text(json.dumps(kept), encoding="utf-8")
    except OSError:          # a folder that cannot be written is worked out again next time
        pass
    return kept


def over(songs_dir: str | Path, *, key_moves: tuple = KEY_MOVES, every: bool = False) -> dict[str, list[dict]]:
    """For each song: where its voice passes over another song, the smallest change to the songs first:
    ``{"over": number, "bar": bar of the voice, "on": bar of the other, "bars", "key": semitones for the voice,
    "tempo": % the other's tempo changes to meet it, "clash": share of held notes, "voice"/"music": the phrase's
    ``loud_db`` and ``sung`` share, "score": only the gate of the list, not a ranking}``. Bars from 1.
    ``every``: all pairs within the tempo limit, those that clash too much after the others."""
    return _work(Path(songs_dir), key_moves, every)["over"]


def not_rated(songs_dir: str | Path) -> dict[str, str]:
    """For each song with no pair listed: why."""
    return _work(Path(songs_dir), KEY_MOVES, False)["why"]
