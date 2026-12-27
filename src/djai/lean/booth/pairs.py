"""Where to come into and go out of a song, and whose voice sits well over whose music (DJAI-576).

``points`` reads the sheet and the sections of one song. ``over`` runs the mashup scorer (``lean.mashup``) over every song
folder: each song's voice against every other song's bass and melody. Both are kept beside the songs and worked out again
when a song folder has changed.

The scorer averages a bar, so one wrong note hides among right ones. ``clash`` reads the notes themselves: the voice's
held notes (longer than half a beat), moved by the key move, against the bass and chord of the other song at that beat.
A note a semitone from a chord note (in any octave) that is not one itself, or a tritone over the bass, clashes. A pair
that clashes on more than ``CLASH_MOST`` of the held notes is not listed, and clashes count against the score of the rest.

Limits: the notes are estimates from the parts (a rapped or spoken voice has none). The mix points are a rule (phrase starts with drums and hardly any voice). The mashup score is a hand-set heuristic
from 0 to 1, not a probability; it has not been compared with anyone's ears, and it takes a major seventh against a chord
for nearly as good as a chord note.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from .. import mashup
from .song import load

PHRASE = 8                  # bars
DRUMS_FROM = 4              # mean sheet step of the drums over the phrase
VOICE_SHARE = 0.25          # of its beats, at the most
POINTS = 3
BEST = 3                    # pairs listed for a voice
WORTH = 0.3                 # a score under this is not listed
VERSION = 2
CLASH_MOST = 0.2            # of the voice's held time
CHORD_FROM = 0.35           # a note belongs to the chord from this share of the strongest
NOTE_RATE = 11025
MIDI = np.arange(36, 85)    # C2 to C6


def points(record: dict, sheet: dict, sections: list[dict] = ()) -> dict:
    """``{"in": [bar], "out": [bar]}``, bars from 1: starts of ``PHRASE`` bars with drums and hardly any voice, on the
    first half of the song for coming in and the second for going out."""
    steps, sung, bars = (sheet.get("steps") or {}).get("drums"), sheet.get("sung"), int(record["bars"])
    if not steps or not sung:
        return {"in": [], "out": []}
    starts = sorted({1 + k for k in range(0, bars, PHRASE)} | {int(s["start_bar"]) + 1 for s in sections})
    good = []
    for b in starts:
        beats = "".join(sung[b - 1:b - 1 + PHRASE])
        if b + PHRASE - 1 <= bars and np.mean(steps[b - 1:b - 1 + PHRASE]) >= DRUMS_FROM and \
                beats.count("x") <= VOICE_SHARE * len(beats):
            good.append(b)
    return {"in": [b for b in good if b <= bars / 2 + 1][:POINTS], "out": [b for b in good if b > bars / 2][-POINTS:]}


def _songs(songs_dir: Path) -> dict[str, Path]:
    """The folders that are songs: a drum machine's or a sample bank's is left out."""
    return {p.name: p for p in sorted(songs_dir.iterdir()) if (p / "song.json").is_file() and not (p / "made.json").is_file()}


def _stamp(folder: Path) -> list:
    files = [folder / name for name in ("song.json", "vocals.npy")]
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


def clash(voice: dict, music: dict, bar: int, on: int, bars: int, key: int) -> float:
    """Share of the voice's held notes, from its bar ``bar`` (0-based) over the music from bar ``on``, that clash."""
    held = wrong = 0
    sung = voice["voice"][bar * 8:(bar + bars) * 8]
    for k, v in enumerate(sung):
        if v < 0 or not ((k > 0 and sung[k - 1] == v) or (k + 1 < len(sung) and sung[k + 1] == v)):
            continue
        beat = on * 4 + k // 2
        if beat >= len(music["bass"]):
            break
        note, chord, bass = (v + key) % 12, music["chord"][beat], music["bass"][beat]
        held += 1
        wrong += bool(not chord[note] and (chord[(note + 1) % 12] or chord[(note - 1) % 12]) or
                      (bass >= 0 and (note - bass) % 12 == 6))
    return wrong / held if held else 0.0


def _track(folder: Path) -> mashup.MashupTrack:
    song = load(folder)
    stems = {name: np.asarray(song.audio[name], np.float32).mean(1) * song.scale for name in ("vocals", "bass", "other", "drums")}
    return mashup.analyse(folder.name, stems, song.rate, song.bpm, downbeat_s=song.beat0 / song.rate)


def over(songs_dir: str | Path, *, key_moves: tuple = (-2, -1, 0, 1, 2), every: bool = False) -> dict[str, list[dict]]:
    """For each song: where its voice sits best over another song, best first:
    ``{"over": number, "bar": bar of the voice, "on": bar of the other, "bars", "key": semitones for the voice,
    "speed": of the other to meet it, "clash": share of held notes, "score"}``. Bars from 1. ``every``: the pairs that
    clash too much are listed as well, after the others."""
    songs_dir = Path(songs_dir)
    songs = _songs(songs_dir)
    stamps = {no: _stamp(folder) for no, folder in songs.items()}
    kept_file = songs_dir / "pairs.json"
    asked = [VERSION, list(key_moves), every]
    try:
        kept = json.loads(kept_file.read_text(encoding="utf-8"))
        if kept["version"] == asked and kept["stamps"] == stamps:
            return kept["over"]
    except (OSError, ValueError, KeyError):
        pass
    tracks, read = {}, {}
    for no, folder in songs.items():
        try:
            tracks[no], read[no] = _track(folder), notes(load(folder))
        except (OSError, ValueError, KeyError):       # a song too short or half made has no pairs
            continue
    out = {}
    for no, voice in tracks.items():
        others = [t for n, t in tracks.items() if n != no]
        found = mashup.rank_pairs(voice, others, bars=PHRASE, key_shifts=key_moves, top=None) if others else []
        places: dict[str, dict] = {}
        for c in found:              # the best place for each other song, clashes counted
            wrong = clash(read[no], read[c.inst_track], c.vocal_bar, c.inst_bar, c.bars, c.key_shift)
            entry = {"over": c.inst_track, "bar": c.vocal_bar + 1, "on": c.inst_bar + 1, "bars": c.bars, "key": c.key_shift,
                     "speed": round(c.tempo_ratio, 3), "clash": round(wrong, 2), "score": round(c.score * (1 - wrong) ** 2, 2)}
            rank = (wrong > CLASH_MOST, -entry["score"], wrong)
            if c.inst_track not in places or rank < places[c.inst_track][0]:
                places[c.inst_track] = (rank, entry)
        ranked = [e for rank, e in sorted(places.values(), key=lambda p: p[0])
                  if every or (not rank[0] and e["score"] >= WORTH)]
        out[no] = ranked if every else ranked[:BEST]
    try:
        kept_file.write_text(json.dumps({"version": asked, "stamps": stamps, "over": out}), encoding="utf-8")
    except OSError:          # a folder that cannot be written is worked out again next time
        pass
    return out
