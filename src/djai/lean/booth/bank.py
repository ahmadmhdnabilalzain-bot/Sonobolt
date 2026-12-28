"""Sample banks as song folders (DJAI-576): any sound file, or our own made sounds, that the DJ can scratch, hit as a shot
or play like a song, with no other door than a song has.

Every sound starts on its own bar, so ``cue_bar`` (scratch) or ``from`` (shot, play) picks it: sound 1 is bar 1, sound 2
starts on the next free bar line. ``structure.json`` names them, so the song list and the DJ's sheet say what is where.

    python -m djai.lean.booth.bank SONGS_DIR NAME [--bpm 120] FILE.wav ...     # your own files
    python -m djai.lean.booth.bank SONGS_DIR NAME --made                        # our own: ahh, stab, horn, siren, noise

Limits: a file is read as it is (no separation): all of it is the part ``--part``. The made sounds are plain synthesis,
not recordings, and nobody has listened to them.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfilt

from .. import SAMPLE_RATE, audio_io
from . import censor, sheet, song as deck_song
from .deck import SCALE, _int16
from .song import BEATS, PARTS

BANK_PARTS = ("voice", "instrumental", "beat")       # which of a song's files a bank of sounds is
MAX_SOUND_S = 30.0
HIT_DB, HIT_PEAK_DB = -18.0, -3.0      # a sound of a bank at level 0: under a song's loud passages (-13 LUFS), over its drums


def write_folder(songs_dir: str | Path, no: str, bpm: float, part: str, audio: np.ndarray, title: str,
                 names: list[tuple[int, int, str]]) -> Path:
    """``songs_dir / no``: ``audio`` (whole bars) as ``part`` and as the mix, the other parts silent. ``names``:
    ``(first bar from 0, bar after, what is there)``."""
    if part not in BANK_PARTS:
        raise ValueError(f"part is one of {', '.join(BANK_PARTS)}")
    folder = Path(songs_dir) / no
    if (folder / "song.json").is_file() and not (folder / "made.json").is_file():
        raise ValueError(f"{no} is a song's folder: choose another name")
    folder.mkdir(parents=True, exist_ok=True)
    bar = BEATS * 60.0 / bpm * SAMPLE_RATE
    bars = int(round(len(audio) / bar))
    data, _ = _int16(audio)
    stem = {"voice": "vocals", "instrumental": "other", "beat": "drums"}[part]          # where it is read from
    held = {"mix", stem} | {"voice": set(), "instrumental": {"instrumental"}, "beat": {"instrumental", "beat_bass"}}[part]
    for name in ("mix", "instrumental", "beat_bass", *PARTS.values()):
        np.save(folder / f"{name}.npy", data if name in held else np.zeros_like(data))
    record = {"no": no, "bpm": float(bpm), "beat0": 0, "bars": bars, "scale": SCALE, "key": {}, "sections": [],
              "confidence": None, "warnings": [], "clipped_samples": 0,
              "trim_db": 0.0}                # levelled here (``levelled``), not by the booth's automatic gain for songs
    (folder / "song.json").write_text(json.dumps(record), encoding="utf-8")
    (folder / "made.json").write_text(json.dumps({"by": "booth"}), encoding="utf-8")
    at = lambda k: round(k * BEATS * 60.0 / bpm, 3)
    sections = [{"label": "other", "number": i + 1, "start_bar": a, "end_bar": b, "start_s": at(a), "end_s": at(b),
                 "first_word_s": None, "certainty": "sure", "why": [],
                 "lines": [{"text": what, "start_s": at(a), "end_s": at(b), "certainty": "sure", "from": "reference",
                            "words": []}]} for i, (a, b, what) in enumerate(names)]
    (folder / "structure.json").write_text(json.dumps(
        {"version": 2, "audio_s": round(len(audio) / SAMPLE_RATE, 3), "song": {"title": title}, "sections": sections,
         "warnings": []}, ensure_ascii=False), encoding="utf-8")
    (folder / "sheet.json").write_text(json.dumps(sheet.measure(deck_song.load(folder))), encoding="utf-8")
    return folder


def levelled(x: np.ndarray, rms_db: float, peak_db: float) -> np.ndarray:
    """``x`` with the RMS of its sounding part at ``rms_db``, and no peak over ``peak_db``."""
    mono = np.abs(x).max(axis=1)
    loud = x[mono > 0.02 * mono.max()] if mono.max() > 0 else x
    rms, peak = float(np.sqrt(np.mean(loud ** 2))), float(mono.max())
    if rms <= 0:
        return x
    return x * min(10 ** (rms_db / 20) / rms, 10 ** (peak_db / 20) / peak)


def _on_bars(sounds: list[tuple[str, np.ndarray]], bpm: float) -> tuple[np.ndarray, list[tuple[int, int, str]]]:
    bar = BEATS * 60.0 / bpm * SAMPLE_RATE
    parts, names, at = [], [], 0
    for name, x in sounds:
        n = max(1, int(np.ceil(len(x) / bar - 1e-6)))
        piece = np.zeros((int(round((at + n) * bar)) - int(round(at * bar)), 2))
        piece[:len(x)] = x[:len(piece)]
        parts.append(piece)
        names.append((at, at + n, name))
        at += n
    return np.concatenate(parts), names


def _tone(hz, seconds, shape="saw"):
    t = np.arange(int(seconds * SAMPLE_RATE)) / SAMPLE_RATE
    phase = np.cumsum(np.broadcast_to(hz, t.shape)) / SAMPLE_RATE
    return 2 * (phase % 1) - 1 if shape == "saw" else np.sin(2 * np.pi * phase)


def _band(x, low, high):
    return sosfilt(butter(2, (low, high), "bandpass", fs=SAMPLE_RATE, output="sos"), x)


def _shaped(x, attack=0.004, release=0.05):
    t = np.arange(len(x)) / SAMPLE_RATE
    out = x * np.clip(t / attack, 0, 1) * np.clip((len(x) / SAMPLE_RATE - t) / release, 0, 1)
    return np.repeat((0.5 * out / max(np.abs(out).max(), 1e-9))[:, None], 2, axis=1)


def made_sounds() -> list[tuple[str, np.ndarray]]:
    """Our own: what a scratch DJ reaches for first."""
    t = np.arange(int(0.6 * SAMPLE_RATE)) / SAMPLE_RATE
    voice = _tone(140 * (1 - 0.08 * t), 0.6)
    ahh = _band(voice, 650, 850) + 0.7 * _band(voice, 1000, 1300) + 0.25 * _band(voice, 2500, 3000)
    stab = sum(_tone(f, 0.3) for f in (220.0, 261.6, 329.6, 440.0)) * np.exp(-9 * t[:int(0.3 * SAMPLE_RATE)])
    horn = _band(sum(_tone(f, 0.8) for f in (311.0, 466.0, 468.0)), 250, 4000)
    siren = _tone(600 + 300 * np.sin(2 * np.pi * 2 * np.arange(int(1.5 * SAMPLE_RATE)) / SAMPLE_RATE), 1.5, "sine")
    noise = _band(np.random.default_rng(0).standard_normal(int(0.5 * SAMPLE_RATE)), 400, 9000)
    return [(name, _shaped(x)) for name, x in (("ahh", ahh), ("stab", stab), ("horn", horn), ("siren", siren), ("noise", noise))]


def from_files(files: list[str | Path]) -> list[tuple[str, np.ndarray]]:
    out = []
    for path in files:
        x = audio_io.load(path)
        x = np.repeat(x[:, None], 2, axis=1) if x.ndim == 1 else x
        if not len(x) or len(x) > MAX_SOUND_S * SAMPLE_RATE:
            raise ValueError(f"{Path(path).name}: a sample is up to {MAX_SOUND_S:g} seconds long")
        out.append((Path(path).stem, np.asarray(x, np.float64)))
    return out


def bank(songs_dir: str | Path, no: str, sounds: list[tuple[str, np.ndarray]], *, bpm: float = 120.0,
         part: str = "voice") -> Path:
    if not sounds:
        raise ValueError("a bank needs at least one sound")
    audio, names = _on_bars([(name, levelled(x, HIT_DB, HIT_PEAK_DB)) for name, x in sounds], bpm)
    return write_folder(songs_dir, no, bpm, part, audio, f"sample bank {no}: " + ", ".join(n for _, _, n in names), names)


def main(argv=None) -> None:
    import argparse
    import logging

    ap = argparse.ArgumentParser(prog="djai.lean.booth.bank")
    ap.add_argument("songs")
    ap.add_argument("name")
    ap.add_argument("files", nargs="*")
    ap.add_argument("--made", action="store_true", help="our own sounds instead of files")
    ap.add_argument("--bpm", type=float, default=120.0)
    ap.add_argument("--part", choices=BANK_PARTS, default="voice")
    a = ap.parse_args(argv)
    try:
        for path in [] if a.made else a.files:
            censor.refuse_source(a.songs, path)
        sounds = made_sounds() if a.made else from_files(a.files)
        folder = bank(a.songs, a.name, sounds, bpm=a.bpm, part=a.part)
    except ValueError as exc:
        ap.error(str(exc))
    logging.getLogger(__name__).warning("bank written: %s", folder)


if __name__ == "__main__":
    main()
