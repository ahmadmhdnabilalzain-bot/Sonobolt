"""Which of the four kinds of change (DJAI-646) two songs allow, read from what is kept beside them. Nothing is played.

    python -m djai.lean.booth.kinds SONGS_FOLDER [--leave-out 04,05,...] [--right 01,02,...] [--json OUT] [--score FILE [--mix FILE]]

A refused kind is not the end (DJAI-656): when the songs and their order are given, ``across`` names the gaps of a pair and two ways to cross it,
by their number in ``knowledge/ways.md``. It never comes back empty. A song whose grid is known to be
wrong is left out of everything (``--leave-out``): it is repaired first. A grid that only calls itself unsure is a doubt, unless it is in ``--right``.

``--score`` adds every rule on that score (``review``).

For every ordered pair, one song into the next, each kind comes out possible, possible with a doubt, or refused, with the reasons:

* ``blend``: tempos at most ``BLEND_BPM`` apart (DJAI-304; half and double count, the two meet half way), the same metre, kicks and snares that
  share their strong places, notes that go together within a ``key`` move of one semitone, and an opening of the next song: eight bars with
  drums and hardly any voice in its first half, or four such bars anywhere, from which an intro is built (a doubt until it is). The old
  song may sing: the regular transition runs the intro under its chorus (DJAI-521);
* ``scratched_change``: a blend, and a clean word, snare or stab in the next song;
* ``vocal_loop``: grid, tempo and metre as for a blend; a line of the leaving voice that fills one or two bars and has air on both sides; an
  intro to run it over; its held notes clash on no more than ``pairs.CLASH_MOST``;
* ``word_change``: the last word of a line here is the first word of a line there, in one known language; with a blend that is possible
  too, or else only as a clean cut, which nothing here can judge.

The output holds song numbers, bars and reasons, never a title or a word.

Limits: all of it rests on readings (grid, key, metre, drums, words) that state theirs; a doubt is a reading that is missing or weak.
``SHARED`` and ``AIR_S`` are our own lines, tried on made-up songs only. "Possible" says that nothing measured forbids it. It does not say that
the change is good; no ear has judged one pair of these.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

import numpy as np

from ..reason.words import content_word
from ..setplan import camelot_distance
from . import heard, library, mode, pairs, preflight, review, sections, sheet, song as deck_song, sounds, tuning

KINDS = ("blend", "scratched_change", "vocal_loop", "word_change")
SHARED = 0.5            # of the strong places of the drum pattern that has fewer
STRONG = 0.5            # a sixteenth is strong when hit in this share of the bars with drums
AIR_S = 0.12            # silence a phrase needs before and after it to be looped
MOVES = (0, 1, -1)      # semitones on the next song
BLEND_BPM = 10.0        # DJAI-304
BUILD = 4               # bars without voice from which an intro can be built (way 6A)
SCRATCHED = ("word", "snare", "stab")
MEET = 0.13             # two tempos this far apart may still meet half way (way 1B); beyond FAR even a voice alone does not lead over
FAR = 0.30
ENERGY = 0.25           # of ``heard``'s estimate between 0 and 1: our own line


def _strong(steps: dict) -> set[tuple[str, int]]:
    """``{(kick or snare, sixteenth)}`` hit in most bars that have drums."""
    bars = [k for k in range(len(steps["kick"])) if steps["kick"][k] or steps["snare"][k]]
    count = Counter((role, place) for role in ("kick", "snare") for k in bars for place in steps[role][k])
    return {hit for hit, n in count.items() if n >= STRONG * len(bars)} if len(bars) >= 4 else set()


def _phrases(lines: list[dict], song) -> list[tuple[float, int]]:
    """``(song bar, bars)`` of the lines that can be looped: one or two bars long, air before and after."""
    out, bar_s = [], 4 * 60.0 / song.bpm
    for k, line in enumerate(lines):
        before = lines[k - 1]["end_s"] if k else -1e9
        after = lines[k + 1]["start_s"] if k + 1 < len(lines) else 1e9
        length = line["end_s"] - line["start_s"]
        for bars in (1, 2):
            if (bars - 1) * bar_s < length <= bars * bar_s - AIR_S and line["start_s"] - before >= AIR_S and after - line["end_s"] >= AIR_S:
                out.append((1 + (line["start_s"] - song.beat0 / song.rate) / bar_s, bars))
    return out


def _openings(measured: dict, points: dict) -> tuple[list[int], bool]:
    """``(bars the next song can come in on, whether an intro has to be built from them)``."""
    if points["in"]:
        return points["in"], False
    drums, sung = (measured.get("steps") or {}).get("drums") or [], measured.get("sung") or []
    clean = [b + 1 for b in range(0, min(len(drums), len(sung)) - BUILD + 1, BUILD)
             if np.mean(drums[b:b + BUILD]) >= pairs.DRUMS_FROM and "".join(sung[b:b + BUILD]).count("x") <= pairs.VOICE_SHARE * 4 * BUILD]
    return clean[:pairs.POINTS], bool(clean)


def _notes_of(folder: Path, song) -> dict:
    """``pairs.notes`` of a song, kept in its folder: it takes most of the time."""
    stamp = json.dumps([pairs.VERSION, song.bpm, song.beat0, *([f.stat().st_mtime_ns, f.stat().st_size] for k in ("vocals", "bass", "other")
                                                               if (f := folder / f"{k}.npy").is_file())])
    try:
        with np.load(folder / "notes_read.npz") as kept:
            if str(kept["of"]) == stamp:
                return {k: kept[k] for k in ("voice", "chord", "bass")}
    except (OSError, ValueError, KeyError):
        pass
    found = pairs.notes(song)
    try:
        np.savez_compressed(folder / "notes_read.npz", of=stamp, **found)
    except OSError:
        pass
    return found


def facts(folder: str | Path) -> dict:
    """What the kinds are decided on, for one song. In memory only: ``ends`` and ``starts`` hold words."""
    folder = Path(folder)
    song = deck_song.load(folder)
    record = json.loads((folder / "song.json").read_text(encoding="utf-8"))
    measured = json.loads((folder / "sheet.json").read_text(encoding="utf-8")) if (folder / "sheet.json").is_file() else {}
    found, read = heard.heard(folder), sections.read(folder)
    parts = (read or {"sections": record.get("sections") or []})["sections"]
    lines = sorted((x for s in (read or {}).get("sections", []) for x in s["lines"]), key=lambda x: x["start_s"])
    key = library.key_of(record, measured, song.mode)
    points = pairs.points(record, measured, parts)
    into, build = _openings(measured, points)
    out_of = [b for b in pairs.phrase_starts(song.bars, parts) if b > song.bars / 2][-pairs.POINTS:]
    out = {"no": record["no"], "grid": record.get("confidence"), "bpm": song.bpm, "metre": found.get("metre"), "strong": _strong(found["steps"]),
           "mode": song.mode, "camelot": key["camelot"], "key_weak": key["key_weak"], "tuning": tuning.reading(song),
           "points": {"in": into, "out": out_of}, "build": build, "phrases": _phrases(lines, song), "notes": _notes_of(folder, song),
           "clean": any(s["kind"] in SCRATCHED and s["before_db"] <= sounds.CLEAN_DB for s in sounds.find(folder)["sounds"]),
           "energy": (found.get("energy") or {}).get("energy"), "language": preflight.language(folder)[0], "ends": {}, "starts": {}}
    bar_s = 4 * 60.0 / song.bpm
    for line in lines:
        words = line.get("words") or []
        for side, at in (("ends", -1), ("starts", 0)):
            if words and (word := content_word(words[at]["w"], out["language"])):
                out[side].setdefault(word, round(1 + (words[at]["start_s"] - song.beat0 / song.rate) / bar_s, 2))
    return out


def _tempo(a: dict, b: dict) -> tuple[float, float]:
    """``(times the next song's bars count, how far it is pulled)`` in the relation that pulls it least."""
    return min(((k, a["bpm"] / (b["bpm"] * k) - 1) for k in (1.0, 2.0, 0.5)), key=lambda x: abs(x[1]))


def _bpm_apart(a: dict, b: dict) -> float:
    return abs(a["bpm"] - b["bpm"] * _tempo(a, b)[0])


def _common(a: dict, b: dict, right: frozenset[str] | set[str]) -> tuple[list[str], list[str]]:
    """What forbids any change on the beat, and what is in doubt."""
    no, doubt = [], []
    if any(s["grid"] in (None, "low") and s["no"] not in right for s in (a, b)):
        doubt.append("grid calls itself unsure")
    if _bpm_apart(a, b) > BLEND_BPM + 1e-9:
        no.append("tempos too far apart")
    if a["metre"] and b["metre"] and a["metre"] != b["metre"]:
        no.append("another metre")
    elif not a["metre"] or not b["metre"]:
        doubt.append("metre not known")
    if a["tuning"] is None or b["tuning"] is None:
        doubt.append("tuning not sure")
    return no, doubt


def _notes(a: dict, b: dict) -> tuple[str | None, str | None, int]:
    """``(why not, doubt, key move of the next song)``."""
    if a["camelot"] and b["camelot"] and mode.on_wheel(a["mode"]) and mode.on_wheel(b["mode"]):
        steps = {k: camelot_distance(a["camelot"], sheet.shifted(b["camelot"], k)) for k in MOVES}
        move = min(MOVES, key=lambda k: (steps[k] > 1, abs(k), steps[k]))
        return ("keys rub" if steps[move] > 1 else None), ("a key is a weak estimate" if a["key_weak"] or b["key_weak"] else None), move
    fits = {k: mode.fit(a["mode"], b["mode"], 0, k) for k in MOVES}
    if any(v is None for v in fits.values()):
        return None, "notes not readable", 0
    move = max(MOVES, key=lambda k: (fits[k] >= mode.GOES and k == 0, fits[k]))
    return ("notes rub" if fits[move] < mode.RUBS else None), ("notes may rub" if mode.RUBS <= fits[move] < mode.GOES else None), move


def _loop(a: dict, b: dict) -> tuple[str | None, str | None, list | None]:
    """``(why not, doubt, [bar of the phrase, its bars, bar it runs over])`` for the least clashing phrase over the next intro."""
    if not a["phrases"]:
        return "no line that can be looped", None, None
    if not b["points"]["in"]:
        return "no bars to run it over", None, None
    best, silent = None, None
    for bar, bars in a["phrases"]:
        first = round((bar - 1) * 8)
        held = pairs._held(a["notes"]["voice"][max(first, 0):first + bars * 8])
        for on in b["points"]["in"]:
            chord, bass = (b["notes"][k][(on - 1) * 4:(on - 1 + bars) * 4] for k in ("chord", "bass"))
            if len(chord) < bars * 4 or len(held) < bars * 8:
                continue
            if held.sum() < pairs.HELD_LEAST / 4:
                silent = silent or [round(bar, 2), bars, on]
                continue
            clash = float((held * pairs._worth(chord, bass)[1]).sum() / held.sum())
            if best is None or clash < best[0]:
                best = (clash, [round(bar, 2), bars, on])
    if best and best[0] <= pairs.CLASH_MOST:
        return None, None, best[1]
    if silent:
        return None, "the phrase is spoken or rapped: its notes cannot be judged", silent
    return ("every phrase clashes with the intro" if best else "no phrase fits the intro"), None, None


def pair(a: dict, b: dict, right: frozenset[str] | set[str] = frozenset()) -> dict[str, dict]:
    """``{kind: {"no": [reasons], "doubt": [reasons], ...places}}`` for ``a`` into ``b``. ``right``: songs whose grid was checked,
    whatever it says of itself. An empty ``no``: nothing measured forbids it."""
    no, doubt = _common(a, b, right)
    rub, unsure, move = _notes(a, b)
    out = {k: {"no": list(no), "doubt": list(doubt)} for k in KINDS}
    blend = out["blend"]
    if a["strong"] and b["strong"] and _tempo(a, b)[0] == 1:
        if len(a["strong"] & b["strong"]) < SHARED * min(len(a["strong"]), len(b["strong"])):
            blend["no"].append("rhythms do not belong together")
    else:
        blend["doubt"].append("rhythms not compared")
    blend["no"] += [rub] if rub else []
    blend["doubt"] += [unsure] if unsure else []
    for song, side, what in ((a, "out", "no phrase to go out of"), (b, "in", "no bars to open with")):
        if not song["points"][side]:
            blend["no"].append(what)
    if b["build"]:
        blend["doubt"].append("an intro has to be built")
    if not blend["no"]:
        blend |= {"out_of": a["points"]["out"], "into": b["points"]["in"], "key": move, "pull": round(100 * _tempo(a, b)[1], 1)}
    out["scratched_change"] = {**blend, "no": blend["no"] + ([] if b["clean"] else ["no clean sound to scratch"]), "doubt": list(blend["doubt"])}
    loop = out["vocal_loop"]
    why, unsure, place = _loop(a, b)
    loop["no"] += [why] if why else []
    loop["doubt"] += [unsure] if unsure else []
    if not loop["no"]:
        loop["place"] = place
    word = out["word_change"]
    word["no"], word["doubt"] = [], list(blend["doubt"])
    if not a["language"] or not b["language"]:
        word["no"].append("a language is not known")
    elif a["language"].lower() != b["language"].lower():
        word["no"].append("two languages")
    shared = sorted((a["ends"][w], b["starts"][w]) for w in a["ends"].keys() & b["starts"].keys())
    if not shared:
        word["no"].append("no word ends a line here and starts one there")
    if not word["no"]:
        word["places"] = [list(x) for x in shared]
        word["doubt"] += ["only as a clean cut, which nothing here judges"] if blend["no"] else []
    return out


def across(a: dict, b: dict, right: frozenset[str] | set[str] = frozenset()) -> dict:
    """How to get from ``a`` to ``b`` when both are given: ``{"first": grids to check, "gaps": [...], "ways": [first, second]}``, the ways as
    they are numbered in ``knowledge/ways.md``."""
    found = pair(a, b, right)
    check = [s["no"] for s in (a, b) if s["grid"] in (None, "low") and s["no"] not in right]
    pull = abs(_tempo(a, b)[1])
    reasons = {r for k in ("blend", "vocal_loop") for r in found[k]["no"]}
    tempo, metre = "tempos too far apart" in reasons, "another metre" in reasons
    rhythm, notes = "rhythms do not belong together" in reasons, bool(reasons & {"keys rub", "notes rub"})
    door = bool(reasons & {"no phrase to go out of", "no bars to open with"})
    lift = (b["energy"] - a["energy"]) if a["energy"] is not None and b["energy"] is not None else 0.0
    gaps = [name for name, on in (("tempo", tempo), ("metre", metre), ("rhythm", rhythm), ("notes", notes), ("no way in or out", door),
                                  ("energy up", lift >= ENERGY), ("energy down", lift <= -ENERGY)) if on]
    bare = bool(b["points"]["in"])                                    # a phrase with drums and hardly any voice: a floor that stands alone
    if metre:
        ways = ["5A", "5B"]
    elif sum((tempo, rhythm, notes)) >= 2:
        ways = ["9A", "9B"] if bare else ["9B", "2A"]
    elif lift <= -ENERGY:
        ways = ["8B", "2A"] if tempo or rhythm else ["8A", "8B"]
    elif lift >= ENERGY:
        ways = ["8D", "1A"] if tempo or rhythm else ["8C", "8D"]
    elif tempo:
        ways = ["1A", "1B"] if pull <= MEET else ["2A", "2B"] if pull > FAR else ["1A", "10B"] if b["clean"] else ["1A", "2A"]
    elif rhythm:
        ways = ["3A", "3B"] if a["phrases"] else ["3B", "2A"]
    elif notes:
        ways = ["4A", "4B"]
    elif door:
        ways = ["6A", "6B"] if bare else ["6B", "6A"]
    else:
        ways = ["blend", "10A"] if b["clean"] else ["blend", "6B"]
    return {"first": check, "gaps": gaps, "ways": ways}


def crate(songs_dir: str | Path, wrong: frozenset[str] | set[str] = frozenset(), right: frozenset[str] | set[str] = frozenset()) -> dict:
    """``{songs, left_out, pairs: {"01>02": pair}}`` of every playable song but the ``wrong`` ones, whose grid is repaired first."""
    read, left_out = [], {}
    for no, folder in pairs._songs(Path(songs_dir)).items():
        if no in wrong:
            left_out[no] = "grid to repair"
            continue
        try:
            read.append(facts(folder))
        except (OSError, ValueError, KeyError) as exc:
            left_out[no] = type(exc).__name__                         # the text of an error may hold a path with a title
    return {"songs": [s["no"] for s in read], "left_out": left_out,
            "pairs": {f"{a['no']}>{b['no']}": pair(a, b, right) | {"across": across(a, b, right)} for a in read for b in read if a is not b}}


def text(found: dict) -> str:
    """Counts of each kind and why the others are refused; then the pairs without a doubt."""
    total = len(found["pairs"])
    lines = [f"{len(found['songs'])} songs, {total} ordered pairs; left out: {', '.join(f'{k} ({v})' for k, v in found['left_out'].items()) or 'none'}"]
    for kind in KINDS:
        each = {name: p[kind] for name, p in found["pairs"].items()}
        clear = [n for n, k in each.items() if not k["no"] and not k["doubt"]]
        unsure = sum(not k["no"] and bool(k["doubt"]) for k in each.values())
        lines.append(f"\n{kind}: possible {len(clear)}, possible with a doubt {unsure}, refused {total - len(clear) - unsure}")
        for word, side in (("refused, a pair may have several reasons", "no"), ("in doubt", "doubt")):
            why = Counter(r for k in each.values() if side == "no" or not k["no"] for r in k[side])
            if why:
                lines.append(f"  {word}: " + ", ".join(f"{r} {n}" for r, n in why.most_common()))
        if clear:
            lines.append("  pairs: " + " ".join(clear))
    ways = [p["across"] for p in found["pairs"].values()]
    lines.append(f"\nWAYS ACROSS, when the songs and their order are given (none is without one): check a grid first {sum(bool(w['first']) for w in ways)}")
    for name, key in (("gaps", "gaps"), ("first way", "ways")):
        count = Counter(g for w in ways for g in (w[key] or ["none"] if key == "gaps" else w[key][:1]))
        lines.append(f"  {name}: " + ", ".join(f"{g} {n}" for g, n in count.most_common()))
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Which kinds of change every pair of songs allows. Plays nothing, prints no title and no word.")
    parser.add_argument("songs", type=Path)
    parser.add_argument("--leave-out", default="", help="numbers of the songs whose grid is known to be wrong: no pair with them")
    parser.add_argument("--right", default="", help="numbers of the songs whose grid was checked and is right, whatever it says of itself")
    parser.add_argument("--score", type=Path, help="run every rule on this score too")
    parser.add_argument("--mix", type=Path, help="with --score: its finished file, to judge whether its changes are carried")
    parser.add_argument("--json", type=Path)
    a = parser.parse_args(argv)
    found = crate(a.songs, *({x.strip() for x in given.split(",") if x.strip()} for given in (a.leave_out, a.right)))
    if a.json:
        a.json.write_text(json.dumps(found, indent=1), encoding="utf-8")
    print(text(found))
    if a.score:
        print("\n" + review.text(json.loads(a.score.read_text(encoding="utf-8")), a.songs, a.mix))
    return 0


if __name__ == "__main__":
    np.seterr(divide="ignore", invalid="ignore")
    raise SystemExit(main())
