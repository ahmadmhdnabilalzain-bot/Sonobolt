"""Before a song change is played: eight plain questions, answered in writing, beside what was measured (DJAI-644, 645).

``changes(score, songs_dir)`` finds every play that brings another song in and gives, as the decks are set: tuning apart in cents, keys,
tempo of both and what the mix asks of them, rhythm and metre, language. ``problems`` says what stands in the way:

* a question that was not answered;
* songs tuned ``APART`` cents apart or more: the key wheel says nothing about that, and a small ``key`` move mends it;
* a change that would not work without its scratch or its shared word;
* a word link between two languages, or between songs whose language nobody knows: a translation is not a word link.

Limits: ``APART`` is our own line (harmony.fine-tuning), nobody has heard it. The tuning is one reading of a whole song. Rhythm names are
often "not known"; a language is read from the words' small words where it is not noted. The answers are his: that he wrote one does not
make it true, the passage is still played, checked and put beside the reference.
"""
from __future__ import annotations

import json
from pathlib import Path

from ..reason.words import language_of
from ..setplan import camelot_distance
from . import check_score, heard, mode, notes, score as booth_score, sections, song as deck_song

APART = 25.0            # cents
QUESTIONS = {"tuning": "how many cents apart are the two as you play them, and what did you do about it?",
             "key": "do their notes go together where both sound?",
             "tempo": "how far is each song from its own tempo, and does the pulse carry on?",
             "groove": "do the two rhythms belong together, and whose drums carry the change?",
             "energy": "does the energy hold or rise through the change, or fall on purpose?",
             "low_end": "who holds the low end at every moment of it?",
             "phrase": "do both sides stand on a phrase, and does no line get cut?",
             "words": "does every word you use sit on its own beat, the one it has in its song? \"none\" when you use none",
             "bare": "would this change work with no scratch and no word link at all? Begin with yes or no"}
MANUAL = ("THE PRE-FLIGHT, for EVERY change of song, before any trick\n\nAnswer in writing, in \"preflight\", one object for each play that "
          "brings another song in: {\"into\": the play's id, and your answer to each of these}:\n"
          + "\n".join(f"- \"{name}\": {q}" for name, q in QUESTIONS.items())
          + f"\nIf the last answer is no, choose another song or another place; no trick saves it. Songs tuned {APART:g} cents apart or more are "
            "not played together as they are, whatever the key wheel says: \"key\" takes parts of a semitone. A word link is the same word in "
            "the same language; a translation is not one. The booth measures tuning, keys and tempos of your changes and tells you.")


def language(folder: Path) -> tuple[str | None, str]:
    """``(language, where it comes from)``."""
    if noted := notes.read(folder).get("language"):
        return str(noted), "noted"
    found = language_of([str(w.get("word", "")) for w in sections.words_of(folder) or []])
    return found, "read from its words" if found else "not known"


def _came_from(plays: list[dict], into: dict) -> dict | None:
    """The play of another song that ``into`` takes over from: of those that sound at its start or ended there, the latest to begin."""
    before = [p for p in plays if p is not into and p["song"] != into["song"] and p["at"] < into["at"] <= p["at"] + p["bars"] + 1e-6]
    return max(before, key=lambda p: p["at"], default=None)


def _key_at(play: dict, song, bar: float) -> str | None:
    known = [code for at, code in check_score.deck_keys(play, song) if at <= bar + 1e-9]
    return known[-1] if known else None


def changes(score: dict, songs_dir: str | Path, first: float = 1, to: float = float("inf")) -> list[dict]:
    """The facts of every change of song that begins in mix bars [first, to)."""
    songs_dir, loaded, out = Path(songs_dir), {}, []
    plays = sorted((p for p in score.get("plays", []) if isinstance(p, dict) and {"id", "song", "at", "bars", "from"} <= p.keys()),
                   key=lambda p: p["at"])

    def song(no: str):
        if no not in loaded:
            loaded[no] = deck_song.load(songs_dir / no) if (songs_dir / no / "song.json").is_file() else None
        return loaded[no]

    for into in plays:
        gone = _came_from(plays, into)
        if gone is None or not first <= into["at"] < to or not song(gone["song"]) or not song(into["song"]):
            continue
        one, two = song(gone["song"]), song(into["song"])
        moves = [float(p.get("key") or 0) for p in (gone, into)]
        keys = [_key_at(p, s, into["at"]) for p, s in ((gone, one), (into, two))]
        line = [(float(b), float(v)) for b, v in score["tempo"]]
        bpm = booth_score._line(line, into["at"])
        left = booth_score._line(line, min(into["at"], gone["at"] + gone["bars"] - 0.25))     # a song that is gone does not follow a jump
        found = [heard.heard(songs_dir / p["song"]) for p in (gone, into)]
        out.append({"into": into["id"], "out_of": gone["id"], "at": into["at"], "songs": [gone["song"], into["song"]],
                    "tuning": mode.tuning_apart(one.mode, two.mode, *moves), "key_now": moves[1],
                    "keys": keys, "wheel": camelot_distance(*keys) if all(keys) else None,
                    "notes": None if all(keys) else mode.verdict(mode.fit(one.mode, two.mode, *moves)),
                    "bpm": [one.bpm, two.bpm], "mix_bpm": bpm,
                    "speed": [100 * (v / (s.bpm * float(p.get("time", 1))) - 1) for v, s, p in ((left, one, gone), (bpm, two, into))],
                    "rhythm": [(f.get("rhythm") or ["not known"])[0] for f in found], "metre": [f.get("metre") or "not known" for f in found],
                    "language": [language(songs_dir / p["song"]) for p in (gone, into)]})
    return out


def _retuned(fact: dict) -> str:
    return f"\"key\": {round(fact['key_now'] - fact['tuning'] / 100, 2):g} on {fact['into']} puts it in tune"


def problems(answers, facts: list[dict], *, word_link: bool = False) -> list[str]:
    """What stands in the way of these changes, in words. ``word_link``: a shared word is used to change on."""
    given = {a["into"]: a for a in answers if isinstance(a, dict) and isinstance(a.get("into"), str)} if isinstance(answers, list) else {}
    out = []
    for f in facts:
        name, mine = f"{f['out_of']} into {f['into']} at bar {f['at']:g}", given.get(f["into"], {})
        if missing := [q for q in QUESTIONS if not str(mine.get(q) or "").strip()]:
            out.append(f"{name}: not answered: {', '.join(missing)}")
        elif not str(mine["bare"]).strip().lower().startswith("yes"):
            out.append(f"{name}: you say yourself that it does not work without scratch and word link: choose another song or another place")
        if f["tuning"] is not None and abs(f["tuning"]) >= APART:
            wheel = " The wheel calls it a match; it cannot see tuning." if f["wheel"] is not None and f["wheel"] <= 1 else ""
            out.append(f"{name}: song {f['songs'][1]} stands {abs(f['tuning']):g} cents {'above' if f['tuning'] > 0 else 'below'} song "
                       f"{f['songs'][0]}: out of tune with it.{wheel} {_retuned(f)}")
        if word_link:
            (one, _), (two, _) = f["language"]
            if not one or not two:
                out.append(f"{name}: a word link needs the language of both songs, and it is not known for song {f['songs'][0 if not one else 1]}")
            elif one.strip().lower() != two.strip().lower():
                out.append(f"{name}: no word link: song {f['songs'][0]} is {one}, song {f['songs'][1]} is {two}. A translation is not the same word")
    return out


def text(facts: list[dict], wrong: list[str]) -> str:
    """The facts and what is wrong, for him; nothing when no song changes."""
    if not facts and not wrong:
        return ""
    lines = ["PRE-FLIGHT OF YOUR SONG CHANGES, measured (readings; your ears and answers come on top)"]
    for f in facts:
        apart = "not read" if f["tuning"] is None else f"{f['tuning']:+g} cents"
        keys = f"keys {f['keys'][0]} and {f['keys'][1]}, {f['wheel']} on the wheel" if f["wheel"] is not None else f"notes: {f['notes']}"
        lines.append(f"- {f['out_of']} into {f['into']} at bar {f['at']:g} (song {f['songs'][0]} to {f['songs'][1]}): tuning {apart}; {keys}; own tempos "
                     f"{f['bpm'][0]:g} and {f['bpm'][1]:g}, the mix at {f['mix_bpm']:g} (moved {f['speed'][0]:+.0f} % and {f['speed'][1]:+.0f} %); rhythm "
                     f"{f['rhythm'][0]} / {f['rhythm'][1]}; metre {f['metre'][0]} / {f['metre'][1]}; language "
                     + " / ".join(f"{name or 'not known'}" + (f" ({how})" if name else "") for name, how in f["language"]))
    lines += [f"STOP: {w}" for w in wrong] or ["Nothing here stands in the way."]
    return "\n".join(lines)


def tunings(songs_dir: Path, numbers: list[str]) -> str:
    """Every song's tuning, for choosing songs: the wheel does not show it."""
    read = {no: deck_song.load(songs_dir / no).mode.get("tuning_cents") for no in numbers}
    return ("TUNING, cents above (+) or below (-) A = 440 Hz (one reading of the whole song). The key wheel does not see it: "
            f"{APART:g} cents or more between two songs is out of tune, and part of a semitone on \"key\" mends it: "
            + ", ".join(f"{no} {'not read' if v is None else f'{v:+d}'}" for no, v in read.items()))


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="The measured half of the pre-flight for a score's song changes.")
    parser.add_argument("score", type=Path)
    parser.add_argument("songs", type=Path)
    a = parser.parse_args(argv)
    score = json.loads(a.score.read_text(encoding="utf-8"))
    facts = changes(score, a.songs)
    asked = [{"into": f["into"], **{q: "yes" for q in QUESTIONS}} for f in facts]         # only the measured faults are of interest here
    wrong = problems(asked, facts)
    print(text(facts, wrong))
    return 2 if wrong else 0


if __name__ == "__main__":
    raise SystemExit(main())
