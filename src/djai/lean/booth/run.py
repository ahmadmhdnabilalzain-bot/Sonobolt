"""Plays a score to a file, has the finished audio checked, and writes what the DJ reads next (DJAI-549, 556).

``run(score, songs_dir, out)`` writes ``mix.wav``, ``receipt.json`` (``docs/BOOTH-INTERFACE.md``) and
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

from .. import audio_io
from . import check_score, engine, score as booth_score, sheet, song as deck_song

REFUSED, NEEDS_ATTENTION = 1, 2


def load_songs(score: dict, songs_dir: Path) -> dict:
    wanted = {p.get("song") for p in score.get("plays", [])} | {s.get("song") for s in score.get("scratches", [])}
    return {no: deck_song.load(songs_dir / no) for no in sorted(x for x in wanted if isinstance(x, str))
            if (songs_dir / no / "song.json").is_file()}


def _previous(out: Path) -> str | None:
    try:
        return json.loads((out / "receipt.json").read_text(encoding="utf-8")).get("version")
    except (OSError, ValueError):
        return None


def _faults(receipt: dict) -> list[str]:
    """Every finding of one receipt that did not pass, in words."""
    if receipt.get("refused"):
        return [f"refused: {receipt['refused']['reason']}"]
    return [f"{'NOT JUDGED' if not c['judged'] else 'FAILED'} {c['name']}"
            + (f", bar {c['bar']}" if c.get("bar") else "") + f": {c['why']}"
            for c in receipt.get("measured", []) if not c["advisory"] and not (c["judged"] and c["passed"])]


def hand_over(score: dict, songs_dir: Path, receipt: dict) -> str:
    """The text of the DJ's next question: what was found, then the sheets of the songs he used."""
    lines = ["WHAT THE CHECK FOUND IN YOUR MIX"]
    lines += [f"- {x}" for x in _faults(receipt)] or ["- every check was judged and passed"]
    for note in receipt.get("differs", []):
        lines.append(f"- you should know: {note}")
    for s in receipt.get("scratches", []):
        head = f"SCRATCH {s['scratch']} at mix bar {s['at']:g}"
        lines += ["", head] + [f"- {x}" for x in _faults(s)] + [f"- played differently: {d}" for d in s.get("differs", [])]
    lines += ["", "THE SONGS"]
    for no in sorted(load_songs(score, songs_dir)):
        try:
            record = json.loads((songs_dir / no / "song.json").read_text(encoding="utf-8"))
            measured = json.loads((songs_dir / no / "sheet.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            lines.append(f"SONG {no}: no sheet")
            continue
        sure = f"grid confidence {record.get('confidence')}" if record.get("confidence") else ""
        lines += ["", sheet.text(measured, record.get("sections") or [], about=sure)]
    return "\n".join(lines) + "\n"


def run(score: dict, songs_dir: str | Path, out: str | Path) -> int:
    songs_dir, out = Path(songs_dir), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    receipt = {"asked": score, "did": None, "differs": [], "refused": None, "measured": [], "scratches": [], "version": None,
               "previous": _previous(out)}
    songs = load_songs(score, songs_dir)
    refused, said = booth_score.check(score, songs, next(iter(songs.values())).rate) if songs else (
        ["no song of this score has a folder"], [])
    status = REFUSED
    if refused:
        receipt["refused"] = {"reason": "; ".join(refused), "rule": "score", "nearest": None}
    else:
        rendered = engine.render(score, songs, cache=out / "cache")
        audio_io.save_wav(out / "mix.wav", rendered.audio, next(iter(songs.values())).rate)
        receipt.update(did=score, differs=said, scratches=rendered.receipts,
                       version=hashlib.sha1(rendered.audio.tobytes()).hexdigest()[:12])
        checks = check_score.check_score(score, songs, rendered, cache=out / "cache")
        receipt["measured"] = [asdict(c) for c in checks]
        status = NEEDS_ATTENTION if any(_faults(r) for r in (receipt, *rendered.receipts)) else 0
    (out / "receipt.json").write_text(json.dumps(receipt, indent=1, default=float), encoding="utf-8")
    (out / "next_question.txt").write_text(hand_over(score, songs_dir, receipt), encoding="utf-8")
    return status
