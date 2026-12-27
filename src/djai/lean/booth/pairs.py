"""Where to come into and go out of a song, and whose voice sits well over whose music (DJAI-576).

``points`` reads the sheet and the sections of one song. ``over`` runs the mashup scorer (``lean.mashup``) over every song
folder: each song's voice against every other song's bass and melody. Both are kept beside the songs and worked out again
when a song folder has changed.

Limits: the mix points are a rule (phrase starts with drums and hardly any voice). The mashup score is a hand-set heuristic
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
VERSION = 1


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


def _track(folder: Path) -> mashup.MashupTrack:
    song = load(folder)
    stems = {name: np.asarray(song.audio[name], np.float32).mean(1) * song.scale for name in ("vocals", "bass", "other", "drums")}
    return mashup.analyse(folder.name, stems, song.rate, song.bpm, downbeat_s=song.beat0 / song.rate)


def over(songs_dir: str | Path) -> dict[str, list[dict]]:
    """For each song: where its voice sits best over another song, best first:
    ``{"over": number, "bar": bar of the voice, "on": bar of the other, "bars", "key": semitones for the voice,
    "speed": of the other to meet it, "score"}``. Bars from 1."""
    songs_dir = Path(songs_dir)
    songs = _songs(songs_dir)
    stamps = {no: _stamp(folder) for no, folder in songs.items()}
    kept_file = songs_dir / "pairs.json"
    try:
        kept = json.loads(kept_file.read_text(encoding="utf-8"))
        if kept["version"] == VERSION and kept["stamps"] == stamps:
            return kept["over"]
    except (OSError, ValueError, KeyError):
        pass
    tracks = {}
    for no, folder in songs.items():
        try:
            tracks[no] = _track(folder)
        except (OSError, ValueError, KeyError):       # a song too short or half made has no pairs
            continue
    out = {}
    for no, voice in tracks.items():
        others = [t for n, t in tracks.items() if n != no]
        best: list = []
        for c in mashup.rank_pairs(voice, others, bars=PHRASE, top=None) if others else []:
            if c.score >= WORTH and c.inst_track not in {b["over"] for b in best}:        # one place for each other song
                best.append({"over": c.inst_track, "bar": c.vocal_bar + 1, "on": c.inst_bar + 1, "bars": c.bars,
                             "key": c.key_shift, "speed": round(c.tempo_ratio, 3), "score": round(c.score, 2)})
            if len(best) == BEST:
                break
        out[no] = best
    try:
        kept_file.write_text(json.dumps({"version": VERSION, "stamps": stamps, "over": out}), encoding="utf-8")
    except OSError:          # a folder that cannot be written is worked out again next time
        pass
    return out
