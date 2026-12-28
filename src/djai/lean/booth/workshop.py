"""What the DJ may have made for him before he writes his mix: drums from the drum machine, our own made sounds as a
sample bank, and a copy of a song with its grid put right. Each becomes a song folder of its own in the songs folder, so a
score takes it like any song. A song that is already there is never written over: the grid is moved on a copy.

Limits: the drums and sounds are plain synthesis that nobody has listened to; a moved grid is his guess until it is checked.
"""
from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

from . import bank, deck, drummachine

AT_ONCE = 4
NAME = re.compile(r"[A-Za-z0-9_-]{1,24}")
FIELDS = {"drums": {"drums", "bpm", "style", "bars", "swing"}, "sounds": {"sounds", "bpm", "part"},
          "grid": {"grid", "as", "shift_beats", "shift_ms", "tempo"}}


def manual() -> str:
    """What he is told he can ask for."""
    return f"""THE WORKSHOP: what you can have made before you write. Answer with
{{"make": [ ... ]}}   # 1 to {AT_ONCE} of these; it costs one of your rehearsal turns, and the new songs are then in your list
- drums to play under a mix, loop, cut shots from or scratch:
  {{"drums": "NAME", "bpm": 112, "style": "maqsum", "bars": 16, "swing": 0.5}}
  styles: {", ".join(drummachine.STYLES)}. Or write your own as "style": {{"dum": "x.......x.......", ...}}, 16 steps a bar,
  "x" a hit, "X" a hard one, "." none, of {", ".join(drummachine.KIT)}. Give it the tempo of your mix there.
- sounds of our own, one a bar (a sample bank): {{"sounds": "NAME", "bpm": 120, "part": "voice"}}
  in it: {", ".join(n for n, _ in bank.made_sounds())}. Cue bar 1 is the first, bar 2 the next, and so on. "part" is
  {", ".join(bank.BANK_PARTS)}: what you then take it as. Drums of the drum machine are its "beat".
- a song whose grid sits wrong, put right on a copy: {{"grid": "12", "as": "NAME", "shift_beats": 1, "shift_ms": -20,
  "tempo": "half" or "double"}}  # give only what is needed; + moves bar 1 later
A NAME is new, up to 24 letters, digits, - or _. None of this has been judged by ear."""


def _one(wish: dict, songs: Path) -> str:
    kind = next((k for k in FIELDS if k in wish), None) if isinstance(wish, dict) else None
    if not kind:
        raise ValueError(f"ask for one of {', '.join(FIELDS)}")
    if extra := set(wish) - FIELDS[kind]:
        raise ValueError(f"unknown {sorted(extra)}; {kind} takes {', '.join(sorted(FIELDS[kind]))}")
    name = str(wish.get("as" if kind == "grid" else kind, ""))
    if not NAME.fullmatch(name):
        raise ValueError("a NAME is up to 24 letters, digits, - or _")
    if (songs / name).exists():
        raise ValueError(f"{name} is taken: give it a new name")
    if kind == "drums":
        bars = int(wish.get("bars", 16))
        if not 1 <= bars <= 64 or not 50 <= float(wish["bpm"]) <= 200:
            raise ValueError("bars are 1 to 64, bpm 50 to 200")
        drummachine.make(songs, name, float(wish["bpm"]), wish["style"], bars=bars, swing=float(wish.get("swing", 0.5)))
        return f"made {name}: {bars} bars of drums at {float(wish['bpm']):g} BPM"
    if kind == "sounds":
        part = wish.get("part", "voice")
        if part not in bank.BANK_PARTS or not 50 <= float(wish.get("bpm", 120)) <= 200:
            raise ValueError(f"part is one of {', '.join(bank.BANK_PARTS)}, bpm 50 to 200")
        sounds = bank.made_sounds()
        bank.bank(songs, name, sounds, bpm=float(wish.get("bpm", 120)), part=part)
        return f"made {name}: a bank of {', '.join(n for n, _ in sounds)}, as {part}"
    source = str(wish["grid"])
    if not NAME.fullmatch(source) or not (songs / source / "song.json").is_file():
        raise ValueError(f"no song {source}")
    shutil.copytree(songs / source, songs / name)
    try:
        record = json.loads((songs / name / "song.json").read_text(encoding="utf-8"))
        (songs / name / "song.json").write_text(json.dumps({**record, "no": name}), encoding="utf-8")
        record = deck.fix(songs / name, int(wish.get("shift_beats", 0)), wish.get("tempo"), float(wish.get("shift_ms", 0)))
    except Exception:
        shutil.rmtree(songs / name)
        raise
    return f"made {name}: song {source} with its grid moved, {record['bpm']:g} BPM, {record['bars']} bars; {source} is as it was"


def make(wishes: list, songs_dir: str | Path) -> str:
    """Each wish made or refused in words; one that fails does not stop the others."""
    out = []
    for k, wish in enumerate(wishes[:AT_ONCE], 1):
        try:
            out.append(f"{k}. {_one(wish, Path(songs_dir))}")
        except (KeyError, TypeError, ValueError, AttributeError, OSError) as exc:
            out.append(f"{k}. NOT MADE: {type(exc).__name__}: {exc}")
    if len(wishes) > AT_ONCE:
        out.append(f"Only the first {AT_ONCE} were made.")
    return "THE WORKSHOP\n" + "\n".join(out)
