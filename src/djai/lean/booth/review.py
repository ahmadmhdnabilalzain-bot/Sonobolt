"""Every rule that can read a score without playing it, on one score: what would refuse it today, by which rule (DJAI-644).

``rules(score, songs_dir, mix)`` gives ``[(rule, what it says)]``, in the order in which they stand in his way. The questions of the
pre-flight count as answered, so that only what is measured is left. ``mix``, a finished file of this score made earlier, adds ``carry``; nothing is
rendered here. The text holds numbers and bars; words of a song are masked.

Limits: the rehearsal's own checks (kicks, holes, clashes as played) need the sound and are not run: "nothing says no" here is not a pass.
"""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np

from . import carry, placing, preflight, run as booth_run, score as booth_score

MIX_BAR = 0.02


def entries(score: dict, songs: dict) -> list[str]:
    """For every play that sings: where its first word stands in its song's bar and where it lands in the mix's."""
    out = []
    for p in sorted(score.get("plays", []), key=lambda p: p["at"]):
        song = songs.get(p.get("song"))
        if song is None or p.get("reverse"):
            continue
        time = float(p.get("time", 1))
        inside = [bar for bar, _ in placing._words(song) if float(p["from"]) - MIX_BAR <= bar < float(p["from"]) + float(p.get("loop") or p["bars"]) / time]
        if inside:
            lands = float(p["at"]) + (inside[0] - float(p["from"])) * time
            out.append(f"play {p.get('id')} (song {p['song']}): first word at song bar {inside[0]:.2f} ({placing._beat(inside[0])}), "
                       f"lands at mix bar {lands:.2f} ({placing._beat(lands)})")
    return out


def rules(score: dict, songs_dir: str | Path, mix: str | Path | None = None) -> list[tuple[str, str]]:
    songs = booth_run.load_songs(score, Path(songs_dir))
    refused, _ = booth_score.check(score, songs) if songs else (["no song of this score has a folder"], [])
    out = [("score", x) for x in refused]
    facts = preflight.changes(score, songs_dir)
    answered = [{"into": f["into"], **{q: "yes" for q in preflight.QUESTIONS}} for f in facts]
    out += [("pre-flight", x) for x in preflight.problems(answered, facts)]
    linked = preflight.problems(answered, facts, word_link=True)
    out += [("pre-flight, if a word links them", x) for x in linked if ("pre-flight", x) not in out]
    out += [("words on their beat", re.sub(r'word ".*?"', "word", x)) for x in placing.warnings(score, songs)]
    if mix is not None:
        import soundfile as sf

        audio, rate = sf.read(str(mix), dtype="float32", always_2d=True)
        last = int(np.ceil(score["bars"])) + 1
        out += [("carried", x) for x in carry.problems(score, audio.mean(axis=1), rate, 1, last, [f["at"] for f in facts])]
    return out


def text(score: dict, songs_dir: str | Path, mix: str | Path | None = None) -> str:
    found = rules(score, songs_dir, mix)
    lines = ["THE RULES ON THIS SCORE (nothing played" + (", the finished file read)" if mix else "; without a finished file \"carried\" is not judged)")]
    lines += [f"- {rule}: {what}" for rule, what in found] or ["- nothing here says no"]
    lines += ["", preflight.text(preflight.changes(score, songs_dir), []).replace("Nothing here stands in the way.", "").rstrip(), "",
              "FIRST WORD OF EACH PLAY", *entries(score, booth_run.load_songs(score, Path(songs_dir)))]
    return "\n".join(lines)
