"""The song sheet the DJ reads before he touches a deck: what plays in every bar, measured on the parts.

One row per bar: ``bar | drums bass voice melody, 0 to 9 | beats with voice | chord | loudness``. 9 is the loudest that part
ever is in this song, each step down is 3 dB, 0 is silent. ``xx.x`` = voice on beats 1, 2 and 4. The chord is the best of 24
major and minor triads on bass and melody, so it is an estimate; ``~`` marks a weak one.

``key_matches`` says which ``key`` move of one song puts it in a key that goes with another (same, a step round the Camelot
wheel, or relative major or minor). It rests on the estimated keys and is only as sure as they are.
"""
from __future__ import annotations

import numpy as np

from ..setplan import camelot_distance, estimate_key, parse_camelot
from .sections import named
from .song import BEATS, LETTERS, PARTS, DeckSong

NOTES = ("C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B")
VOICE_UNDER_DB = 24.0       # a beat has voice when the part is at most this far under its loud beats
CHORD_CLEAR = 0.06          # best triad over the next one (cosine)


def _beats_db(song: DeckSong, stem: str) -> np.ndarray:
    """RMS of every beat of the song, ``(bars, 4)`` in dB."""
    edges = [int(round(song.at(1 + k / BEATS))) for k in range(song.bars * BEATS + 1)]
    x = song.read(stem, edges[0], edges[-1])
    power = np.add.reduceat((x.astype(np.float64) ** 2).mean(1), np.asarray(edges[:-1]) - edges[0]) / np.diff(edges)
    return 10 * np.log10(power + 1e-12).reshape(song.bars, BEATS)


def _chords(song: DeckSong) -> list[str]:
    import librosa      # deferred: slow to import

    hop, rate = 4096, 11025
    a, b = int(song.at(1)), int(song.at(song.bars + 1))
    x = (song.read("bass", a, b) + song.read("other", a, b)).mean(1)
    chroma = librosa.feature.chroma_cqt(y=librosa.resample(x, orig_sr=song.rate, target_sr=rate, res_type="soxr_mq"), sr=rate, hop_length=hop)
    third = np.array([[k in ((r, (r + 4) % 12, (r + 7) % 12) if major else (r, (r + 3) % 12, (r + 7) % 12)) for k in range(12)]
                      for major in (1, 0) for r in range(12)], float) / np.sqrt(3)
    per_bar, out = (b - a) / song.bars / song.rate * rate / hop, []
    for k in range(song.bars):
        c = chroma[:, int(k * per_bar):max(int((k + 1) * per_bar), int(k * per_bar) + 1)].mean(1)
        s = third @ (c / (np.linalg.norm(c) + 1e-9))
        i, j = np.argsort(s)[::-1][:2]
        out.append(NOTES[i % 12] + ("" if i < 12 else "m") + ("~" if s[i] - s[j] < CHORD_CLEAR else ""))
    return out


def measure(song: DeckSong) -> dict:
    """All numbers of the sheet, JSON-able."""
    beats = {p: _beats_db(song, stem) for p, stem in PARTS.items()}
    full = _beats_db(song, "mix")
    steps = {}
    for p, db in beats.items():
        bar = 10 * np.log10((10 ** (db / 10)).mean(1))
        steps[p] = np.where(bar < -65, 0, np.clip(np.ceil(9 - (bar.max() - bar) / 3), 0, 9)).astype(int).tolist()
    voice = beats["voice"]
    sung = (voice > np.percentile(voice, 95) - VOICE_UNDER_DB) & (voice > -55)
    key = estimate_key({k: song.read(k, 0, len(song.audio["mix"])) for k in ("bass", "other")}, song.rate)
    loud = 10 * np.log10((10 ** (full / 10)).mean(1)) + song.trim_db
    return {"no": song.no, "bpm": song.bpm, "bars": song.bars, "key": {k: v for k, v in key.items() if np.isscalar(v)},
            "steps": steps, "sung": ["".join("x" if v else "." for v in row) for row in sung], "chords": _chords(song),
            "loud_db": np.round(loud, 1).tolist()}


def shifted(camelot: str, semitones: int) -> str:
    """The Camelot code after a ``key`` move: a semitone up is seven steps round the wheel."""
    number, letter = parse_camelot(camelot)
    return f"{(number - 1 + 7 * semitones) % 12 + 1}{letter}"


def key_matches(keys: dict[str, str | None]) -> list[str]:
    """One line a pair of songs: the smallest ``key`` move of the second that makes it go with the first."""
    known = sorted((no, code) for no, code in keys.items() if code)
    lines = []
    for i, (a, one) in enumerate(known):
        for b, two in known[i + 1:]:
            move = next((k for k in (0, -1, 1, -2, 2, -3, 3) if camelot_distance(one, shifted(two, k)) <= 1), None)
            lines.append(f"{a} ({one}) with {b} ({two}): " + (
                "no key move within 3 semitones makes them go together" if move is None else
                "they go together as they are" if move == 0 else
                f'play {b} with "key": {move} ({shifted(two, move)})'))
    return lines


def text(m: dict, sections: list[dict] = (), first: int = 1, last: int | None = None, about: str = "",
         off_wheel: str = "") -> str:
    """The sheet as he reads it. ``sections``: ``{label, start_bar, end_bar}`` counted from 0, as ``song_map`` gives them.
    ``off_wheel``: what stands for the key of a song that is not in major or minor (``mode.said``); then no section has one either."""
    key = off_wheel or f"key {m['key'].get('key', m['key'].get('name', '?'))} {m['key'].get('camelot', '')}"
    rows = [f"SONG {m['no']}{' | ' + about if about else ''} | {m['bpm']:g} BPM | {key} | {m['bars']} bars",
            "sections: " + (", ".join(f"{named(s)} {s['start_bar'] + 1}-{s['end_bar']}" + (f" ({s['camelot']})" if s.get("camelot") and not off_wheel else "")
                                  for s in sections) or "not known"),
            f"bar | {LETTERS} | voice | chord | dB"]
    for k in range(first - 1, min(last or m["bars"], m["bars"])):
        rows.append(f"{k + 1} | {' '.join(str(m['steps'][p][k]) for p in PARTS)} | {m['sung'][k]} | {m['chords'][k]} | {m['loud_db'][k]:g}")
    return "\n".join(rows)
