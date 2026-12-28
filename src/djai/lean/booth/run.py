"""Plays a score to a file, has the finished audio checked, and writes what the DJ reads next (DJAI-549, 556).

``run(score, songs_dir, out)`` writes ``mix.wav`` (24-bit), ``mix.flac``, ``mix.cue`` (where each play comes in; songs by
number), ``mix.mp3`` (320 kbit/s, under the same true-peak ceiling once
decoded), ``receipt.json`` (``docs/BOOTH-INTERFACE.md``) and
``next_question.txt``: the findings, every scratch's receipt and the sheets of the songs, as text, so that the score can be
revised. ``songs_dir`` holds one folder per song number (``booth.deck``).

Exit status: 0 every check judged and passed; ``REFUSED`` the score cannot be played; ``NEEDS_ATTENTION`` the mix was made
but a check failed or could not be judged, or a scratch was refused or did not measure up. Not judged never counts as passed.

Limits: the checks are ``booth.check``'s, and they are measurements: none says the mix is good.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

from .. import audio_io
from ..groove_types import Check
from .marks import grid_marks
from . import censor, chains, cues, check_score, closelook, crossfader, engine, placing, soundshot, tuning, wordtimes, glance, heard, library, mode, score as booth_score, sections, sheet, shelf, song as deck_song, sounds

REFUSED, NEEDS_ATTENTION = 1, 2
MP3_TRIES = 4           # an MP3 overshoots its source's peaks: turn the whole file down by the excess and encode again


def _true_peak_db(x: np.ndarray) -> float:
    return float(20 * np.log10(max(np.abs(resample_poly(np.asarray(x, np.float64), 4, 1, axis=0)).max(), 1e-12)))


def write_audio(audio: np.ndarray, rate: int, out: Path) -> Check:
    """``mix.wav``, ``mix.flac`` and ``mix.mp3`` in ``out``; the check reads the decoded MP3's true peak against the ceiling."""
    sf.write(str(out / "mix.wav"), audio, rate, subtype="PCM_24")
    sf.write(str(out / "mix.flac"), audio, rate, subtype="PCM_24")
    ceiling, gain_db = engine.CEILING_DBTP, 0.0
    for attempt in range(MP3_TRIES):
        source, decoded = out / "mp3_source.wav", out / "mp3_decoded.wav"
        audio_io.save_wav(source, audio * np.float32(10 ** (gain_db / 20)), rate)
        audio_io.encode_mp3(source, out / "mix.mp3")
        audio_io.decode_to_wav(out / "mix.mp3", decoded)
        peak = _true_peak_db(sf.read(str(decoded), dtype="float32")[0])
        source.unlink()
        decoded.unlink()
        if peak <= ceiling or attempt == MP3_TRIES - 1:
            break
        gain_db -= peak - ceiling + 0.1
    turned = f", turned down {-gain_db:.1f} dB for it" if gain_db else ""
    return Check("mp3_true_peak", peak <= ceiling, round(peak, 2), ceiling,
                 f"the MP3 peaks at {peak:.2f} dBTP once decoded{turned}")


def cue_sheet(score: dict, rate: int) -> str:
    """One track per play, at the time it comes in (minutes:seconds:75ths, as cue sheets count)."""
    tempo = booth_score.tempo_map(score, rate)
    lines = ['TITLE "mix"', 'FILE "mix.wav" WAVE']
    for k, play in enumerate(sorted(score.get("plays", []), key=lambda p: p["at"]), 1):
        n = int(booth_score.frame(tempo, play["at"]) / rate * 75)
        lines += [f"  TRACK {k:02d} AUDIO", f'    TITLE "song {play["song"]}"', f"    INDEX 01 {n // 4500:02d}:{n // 75 % 60:02d}:{n % 75:02d}"]
    return "\n".join(lines) + "\n"


def load_songs(score: dict, songs_dir: Path) -> dict:
    try:
        score = chains.expand(score, songs_dir)         # a drop or a rise may take a song nothing else does
    except (KeyError, TypeError, ValueError, IndexError):
        pass                                            # said by whoever checks the score
    wanted = {p.get("song") for p in score.get("plays", [])} | {s.get("song") for s in (*score.get("scratches", []), *score.get("shots", []))}
    return {no: deck_song.load(songs_dir / no) for no in sorted(x for x in wanted if isinstance(x, str))
            if (songs_dir / no / "song.json").is_file()}


def _previous(out: Path) -> str | None:
    try:
        return json.loads((out / "receipt.json").read_text(encoding="utf-8")).get("version")
    except (OSError, ValueError):
        return None


def word_times(songs_dir: Path, songs) -> dict:
    """``{song: {"words", "lines"}}`` in seconds, for every song that has ``words.json``; lines from its sections file."""
    out = {}
    for no in songs:
        try:
            words = wordtimes.measured(songs_dir / no)              # their edges as heard in the voice, to cut on
            read = sections.read(songs_dir / no) if words else None
        except (OSError, ValueError, KeyError):
            continue
        if words:
            out[no] = {"words": [(float(w["start"]), float(w["end"])) for w in words],
                       "lines": [(float(x["start_s"]), float(x["end_s"])) for s in (read or {}).get("sections", [])
                                 for x in s["lines"]]}
    return out


def _faults(receipt: dict) -> list[str]:
    """Every finding of one receipt that did not pass, in words."""
    if receipt.get("refused"):
        return [f"refused: {receipt['refused']['reason']}"]
    return [f"{'NOT JUDGED' if not c['judged'] else 'FAILED'} {c['name']}"
            + (f", bar {c['bar']}" if c.get("bar") else "") + f": {c['why']}"
            for c in receipt.get("measured", []) if not c["advisory"] and not (c["judged"] and c["passed"])]


def findings(receipt: dict) -> str:
    """What the checks and the booth say about the last score, as text."""
    lines = ["WHAT THE CHECK FOUND IN YOUR MIX"]
    lines += [f"- {x}" for x in _faults(receipt)] or ["- every check was judged and passed"]
    lines += [f"- kicks: {c['why']}" for c in receipt.get("measured", []) if c["name"] == "kick_offset"]
    for note in receipt.get("differs", []):
        lines.append(f"- you should know: {note}")
    for s in receipt.get("scratches", []):
        head = f"SCRATCH {s['scratch']} at mix bar {s['at']:g}"
        lines += ["", head] + [f"- {x}" for x in _faults(s)] + [f"- played differently: {d}" for d in s.get("differs", [])]
    if seen := receipt.get("glance"):
        lines += ["", seen["text"]]
    return "\n".join(lines)


def hand_over(score: dict, songs_dir: Path, receipt: dict) -> str:
    """The text of the DJ's next question: what was found, then the sheets of the songs he used."""
    lines = [findings(receipt), "", "THE SONGS"]
    keys, modes = {}, {}
    for no, song in sorted(load_songs(score, songs_dir).items()):
        try:
            record = json.loads((songs_dir / no / "song.json").read_text(encoding="utf-8"))
            measured = json.loads((songs_dir / no / "sheet.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            lines.append(f"SONG {no}: no sheet")
            continue
        modes[no] = song.mode
        keys[no] = measured.get("key", {}).get("camelot") if mode.on_wheel(song.mode) else None
        sure = f"grid confidence {record.get('confidence')}" if record.get("confidence") else ""
        lines += ["", sheet.text(measured, sections.listed(songs_dir / no) or record.get("sections") or [], about=sure,
                                 off_wheel=mode.said(song.mode))]
        lines += [mark] if (mark := grid_marks(songs_dir / no)) else []
        if words := sections.text(songs_dir / no):
            lines += ["", words]
        lines += ["", heard.text(songs_dir / no)]
        lines += ["", sounds.text(songs_dir / no)]
    if matches := sheet.key_matches(keys):
        lines += ["", "KEYS THAT GO TOGETHER (from estimated keys)", *matches]
    if matches := mode.matches(modes):
        lines += ["", "SONGS THAT ARE NOT IN MAJOR OR MINOR, BESIDE THE OTHERS (their notes compared)", *matches]
    if listed := library.rows(songs_dir):                   # he picks the next song himself, so he reads them all
        lines += ["", library.text(listed, library.playing(score, listed))]
    return "\n".join(lines) + "\n"


def run(score: dict, songs_dir: str | Path, out: str | Path) -> int:
    songs_dir, out = Path(songs_dir), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    receipt = {"asked": score, "did": None, "differs": [], "refused": None, "measured": [], "scratches": [], "version": None,
               "previous": _previous(out)}
    try:
        score, refused = chains.expand(score, songs_dir), []     # before the songs are read: a drop may take another one
    except (KeyError, TypeError, ValueError, IndexError) as exc:
        refused = [f"effects: {exc}"]
    songs = load_songs(score, songs_dir)
    refused, said = refused or crossfader.problems(score), []
    if not refused:
        try:
            score, songs = soundshot.expand(score, songs)       # a sound called by name is a shot like any other
        except (KeyError, TypeError, ValueError) as exc:
            refused = [str(exc)]
    cued: list[str] = []
    if not refused:
        try:
            score, cued = cues.apply(score, songs)            # a cue written as a rule becomes a place
        except (KeyError, TypeError, ValueError) as exc:
            refused = [str(exc)]
    if not refused:
        score = crossfader.expand(score)              # before the checks, so that they read what is played
        refused, said = booth_score.check(score, songs, next(iter(songs.values())).rate) if songs else (
            ["no song of this score has a folder"], [])
    status = REFUSED
    if refused:
        receipt["refused"] = {"reason": "; ".join(refused), "rule": "score", "nearest": None}
    else:
        score = tuning.apply(booth_score.own_tempo(score), songs)             # every song at the mix's one tuning
        said = [*cued, *censor.said(score, songs), *said, *tuning.lines(score, songs), *placing.warnings(score, songs)]
        rendered = engine.render(score, songs, cache=out / "cache")
        mp3 = write_audio(rendered.audio, next(iter(songs.values())).rate, out)
        (out / "mix.cue").write_text(cue_sheet(score, next(iter(songs.values())).rate), encoding="utf-8")
        receipt.update(did=score, differs=said, scratches=rendered.receipts,
                       version=hashlib.sha1(rendered.audio.tobytes()).hexdigest()[:12])
        checks = check_score.check_score(score, songs, rendered, cache=out / "cache", words=word_times(songs_dir, songs))
        receipt["measured"] = [asdict(c) for c in (*checks, mp3)]
        for seen_scratch in rendered.receipts:                  # each scratch on its own, close up
            if not seen_scratch.get("refused"):
                close = closelook.look(score, songs, seen_scratch["scratch"] - 1, cache=out / "cache")
                seen_scratch["measured"] += close
                seen_scratch["differs"] += [c["why"] for c in close if c["name"] == "scratch_pattern" and c["advisory"]]
        status = NEEDS_ATTENTION if any(_faults(r) for r in (receipt, *rendered.receipts)) else 0
        receipt["glance"] = glance.look(score, songs, rendered, cache=out / "cache")
        shelf.note_played(songs_dir, score, out)
    (out / "receipt.json").write_text(json.dumps(receipt, indent=1, default=float), encoding="utf-8")
    (out / "next_question.txt").write_text(hand_over(score, songs_dir, receipt), encoding="utf-8")
    return status
