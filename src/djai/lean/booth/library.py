"""Every song of a folder of song folders, one row each: what the screen lists and what the DJ reads before he picks
(DJAI-565). What is not known is None and is said so, never guessed.

    python -m djai.lean.booth.library SONGS_DIR          # the list as text, for his first question

The level of a song needs its whole audio, so it is kept in the folder (``level.json``) and read again only when
``mix.npy`` has changed. A key marked ``~`` is a weak estimate (margin under ``setplan.KEY_SURE_MARGIN``, or none given).
"""
from __future__ import annotations

import json
from pathlib import Path

from ..setplan import KEY_SURE_MARGIN, camelot_distance
from . import sections as section_file, tuning
from . import heard, mode, notes, pairs, sheet, shelf, song as deck_song

TEMPO_NEAR = 0.06        # within 6 % counts as the same tempo, directly or at half or double time
BUSY_DRUMS = 6           # a bar counts as "with drums" from this sheet step
SUGGESTED = 5            # songs named as what could come next
ERA_YEARS = 7            # released this close together counts as one era


def _json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def key_of(record: dict, measured: dict, its_mode: dict | None = None) -> dict:
    """The one reader of a song's key: ``song.json`` first, else ``sheet.json`` (folders made before the key was in both).
    A song that is not in major or minor has no Camelot code; its ``key`` says what it is instead."""
    if said := mode.said(its_mode):
        return {"key": said, "camelot": None, "key_weak": False}
    key = record.get("key") if (record.get("key") or {}).get("camelot") else measured.get("key")
    key = key or {}
    sure = (key.get("confidence") or 0) >= KEY_SURE_MARGIN
    return {"key": key.get("key") or key.get("name"), "camelot": key.get("camelot"), "key_weak": bool(key.get("camelot")) and not sure}


def _level(folder: Path) -> float:
    """LUFS of the song's loud passages, from the cache or measured once."""
    mix = (folder / "mix.npy").stat()
    stamp = [mix.st_mtime_ns, mix.st_size]
    kept = _json(folder / "level.json")
    if kept.get("mix") == stamp:
        return kept["lufs"]
    lufs = round(deck_song.LEVEL_LUFS - deck_song.load(folder).trim_db, 1)
    try:
        (folder / "level.json").write_text(json.dumps({"mix": stamp, "lufs": lufs}), encoding="utf-8")
    except OSError:         # a folder that cannot be written is measured again next time
        pass
    return lufs


def marks_of(folder: Path, record: dict, rate: int) -> list[dict]:
    """The cue points and scratch sounds of ``sounds.json`` (``booth.sounds``), placed in seconds, in the song's order.
    A list measured on another grid than the song has now is left out, not shown in the wrong place."""
    kept = _json(folder / "sounds.json")
    if kept.get("grid") != [record["bpm"], record["beat0"], record["bars"]]:
        return []
    beat = 60.0 / record["bpm"]

    def at(bar: float) -> float:
        return record["beat0"] / rate + (bar - 1) * deck_song.BEATS * beat

    out = [{"cue": True, "name": c["what"], "part": None, "bar": round(c["bar"], 2), "at": at(c["bar"]), "length": 0.0}
           for c in kept.get("cues") or []]
    out += [{"cue": False, "name": s.get("word") or s["kind"], "part": s["part"], "bar": round(s["bar"], 2), "at": at(s["bar"]),
             "length": s["beats"] * beat} for s in kept.get("sounds") or []]
    return sorted(out, key=lambda m: m["at"])


def rows(songs_dir: str | Path) -> list[dict]:
    """One row a playable song; a broken folder is left out (``shelf.broken`` names it and why)."""
    out = []
    voices, unrated = pairs.over(songs_dir), pairs.not_rated(songs_dir)
    bad, history, kept = shelf.broken(songs_dir), shelf.played(songs_dir), shelf.partners(songs_dir)
    for folder in sorted(p for p in Path(songs_dir).iterdir() if (p / "song.json").is_file() and p.name not in bad):
        record, measured = _json(folder / "song.json"), _json(folder / "sheet.json")
        song = deck_song.load(folder)                       # the arrays are only mapped, not read
        drums = (measured.get("steps") or {}).get("drums")
        found = section_file.read(folder) or {"sections": [{**s, "certainty": None, "lines": []}
                                                           for s in record.get("sections") or []], "warnings": []}
        warnings = list(found.get("warnings") or [])
        try:
            noted = notes.read(folder)
        except ValueError:
            noted, warnings = {}, [*warnings, f"{notes.NAME} cannot be read"]
        out.append({
            "heard": {k: v for k, v in heard.heard(folder).items() if k in ("metre", "rhythm", "energy")},
            "notes": noted, "played": history.get(folder.name), "works_with": kept.get(folder.name) or [],
            "no": record["no"], "title": noted.get("title") or (found.get("song") or {}).get("title"), "bpm": record["bpm"], **key_of(record, measured, song.mode), "tuning": tuning.reading(song),
            "bars": record["bars"], "seconds": round(len(song.audio["mix"]) / song.rate, 1), "lufs": _level(folder),
            "drums": None if not drums else round(100 * sum(v >= BUSY_DRUMS for v in drums) / len(drums)),
            "confidence": record.get("confidence"), "beat0": song.beat0 / song.rate, "warnings": warnings,
            "marks": marks_of(folder, record, song.rate),
            "points": pairs.points(record, measured, found["sections"]), "over": voices.get(folder.name) or [],
            "not_rated": unrated.get(folder.name), "no_drum_part": bool(drums) and not any(drums),
            "sections": [{"label": s["label"], "number": s.get("number"), "start_bar": s["start_bar"], "end_bar": s["end_bar"],
                          "certainty": s.get("certainty"), "camelot": s.get("camelot") if mode.on_wheel(song.mode) else None, "unmatched": s.get("unmatched", False),
                          "lines": [{"text": x["text"], "at": x["start_s"], "from": x.get("from")} for x in s["lines"]]}
                         for s in found["sections"]]})
    return out


def goes(row: dict, camelot: str | None, bpm: float) -> list[str]:
    """Which of key and tempo of ``row`` go with what is playing (the screen's rule: ``booth_screen/web/list.js``)."""
    marks = []
    if camelot and row["camelot"] and camelot_distance(camelot, row["camelot"]) <= 1:
        marks.append("key")
    if any(abs(bpm / (row["bpm"] * k) - 1) <= TEMPO_NEAR for k in (1, 2, 0.5)):
        marks.append("tempo")
    return marks


def _energy(row: dict) -> tuple[str, float] | None:
    """``("noted", 1-10)`` or ``("measured", 0-1)``; two kinds are never compared."""
    if (row.get("notes") or {}).get("energy"):
        return "noted", float(row["notes"]["energy"])
    measured = (row.get("heard") or {}).get("energy")
    return ("measured", float(measured["energy"])) if measured and measured.get("energy") is not None else None


def _year(row: dict) -> int | None:
    found = str((row.get("notes") or {}).get("year") or "")[:4]
    return int(found) if found.isdigit() else None


def _facts_for(now: dict, row: dict, camelot: str | None, bpm: float) -> tuple[float, list[str]]:
    """``(points, reasons)`` of ``row`` after ``now``. Only what is known of both counts; the points are a choice, not a
    measurement, and rank what there is to say."""
    points, why = 0.0, []

    def add(worth: float, reason: str) -> None:
        nonlocal points
        points += worth
        why.append(reason)

    for mark, worth in (("tempo", 3.0), ("key", 2.0)):
        if mark in goes(row, camelot, bpm):
            add(worth, f"{mark} goes")
    a, b = _energy(now), _energy(row)
    if a and b and a[0] == b[0]:
        step = (b[1] - a[1]) / (10.0 if a[0] == "noted" else 1.0)
        if -0.05 <= step <= 0.2:
            add(1.5, "energy holds or lifts a little")
        elif step < -0.2:
            add(-1.0, "energy drops")
    rhythms = [(r.get("heard") or {}).get("rhythm") for r in (now, row)]
    if all(rhythms) and rhythms[0][0] == rhythms[1][0]:
        add(1.0, f"same rhythm ({rhythms[0][0]})")
    mine, his = now.get("notes") or {}, row.get("notes") or {}
    if mine.get("language") and mine.get("language") == his.get("language"):
        add(0.5, f"same language ({his['language']})")
    if mine.get("genre") and mine.get("genre") == his.get("genre"):
        add(0.5, f"same style ({his['genre']})")
    years = _year(now), _year(row)
    if all(years) and abs(years[0] - years[1]) <= ERA_YEARS:
        add(0.5, f"same era ({years[1]})")
    if shared := sorted(set(mine.get("labels") or []) & set(his.get("labels") or [])):
        add(0.5 * len(shared), f"labels {', '.join(shared)}")
    if mine.get("artist") and str(mine.get("artist")).casefold() == str(his.get("artist")).casefold():
        add(-2.0, "same singer again")
    if row["no"] in (now.get("works_with") or []):
        add(2.0, "has worked with it")
    if his.get("rating"):
        add(his["rating"] / 10.0, f"rated {his['rating']}")
    return points, why


def suggestions(listed: list[dict], now: tuple[dict, str | None, float]) -> list[tuple[str, list[str]]]:
    """``[(song number, reasons)]``, the best first: the songs with the most to say for coming after the one playing."""
    row_now, camelot, bpm = now
    scored = [(*_facts_for(row_now, r, camelot, bpm), r["no"]) for r in listed if r["no"] != row_now["no"]]
    return [(no, why) for points, why, no in sorted(scored, key=lambda x: (-x[0], x[2]))[:SUGGESTED] if points > 0]


def playing(score: dict, listed: list[dict]) -> tuple[dict, str | None, float] | None:
    """What plays where the score ends: the row of its song, its key as it sounds there, and the mix's tempo."""
    plays = score.get("plays") or []
    if not plays or not score.get("tempo"):
        return None
    last = max(plays, key=lambda p: p["at"] + p["bars"])
    row = next((r for r in listed if r["no"] == last["song"]), None)
    if row is None:
        return None
    move = float(last.get("key") or 0) - float(last.get("_cents", 0)) / 100  # a move between two keys is no key to compare
    camelot = sheet.shifted(row["camelot"], round(move)) if row["camelot"] and abs(move - round(move)) <= 0.25 else None
    return row, camelot, float(score["tempo"][-1][1])


def _phrase(row: dict | None, facts: dict) -> str:
    """``"07 (energy 8, -9 dB, sung 75 %)"``: the song's energy mark where one is noted, the phrase's level and voice."""
    said = [f"energy {row['notes']['energy']}"] if row and (row.get("notes") or {}).get("energy") else []
    said += [f"{facts['loud_db']:g} dB"] if facts.get("loud_db") is not None else []
    said += [f"sung {facts['sung']:.0%}"] if facts.get("sung") is not None else []
    return f"{row['no'] if row else '?'} ({', '.join(said) or 'not measured'})"


def _language(a: dict, b: dict | None) -> str:
    one, two = ((r or {}).get("notes", {}).get("language") for r in (a, b))
    if not one or not two:
        return ""
    return f" | same language ({one})" if one == two else f" | languages differ ({one}, {two})"


def text(listed: list[dict], now: tuple[dict, str | None, float] | None = None) -> str:
    head = "ALL SONGS (number | BPM | key, ~ = weak estimate | length | bars | level of loud passages | bars with drums | grid"
    out = [head + (f" | goes with song {now[0]['no']}, which plays at the end of your mix)" if now else ")")]
    for r in listed:
        key = f"{r['key'] or ''} {r['camelot']}{'~' if r['key_weak'] else ''}".strip() if r["camelot"] else r["key"] or "key not known"
        line = [r["no"] + (f" {r['title']}" if r["title"] else ""), f"{r['bpm']:g} BPM", key,
                f"{int(r['seconds'] // 60)}:{int(r['seconds'] % 60):02d}", f"{r['bars']} bars", f"{r['lufs']:g} LUFS",
                "drums not known" if r["drums"] is None else
                "drum part silent (no drums, or the stem is missing)" if r["no_drum_part"] else f"drums {r['drums']} %",
                f"grid {r['confidence'] if r['confidence'] is not None else 'not known'}"]
        if now and r["no"] != now[0]["no"]:
            line.append("goes: " + (" and ".join(goes(r, now[1], now[2])) or "no"))
        for side, head_ in (("in", "come in at bar"), ("out", "go out from bar")):
            found = r["points"][side]
            missing = "no point to come in" if side == "in" else "no point to go out"
            line.append(f"{head_} {', '.join(map(str, found))}" if found else f"{missing}: {r['points']['why'][side]}")
        noted, seen = r.get("notes") or {}, r.get("played")
        line.append(tuning.shown(r.get("tuning")))
        line += heard.facts(noted, r.get("heard") or {})
        line += [f"rating {noted['rating']}"] if "rating" in noted else []
        line += [f"labels {', '.join(noted['labels'])}"] if noted.get("labels") else []
        line += [f"note: {noted['comment']}"] if noted.get("comment") else []
        line += [f"in {seen['mixes']} mixes, last {seen['last']}"] if seen else []
        line += [f"has worked with {', '.join(r['works_with'])}"] if r.get("works_with") else []
        out.append("  " + " | ".join(line))
        out += [f"      his {said}" for said in notes.saved_text(noted)]
    if now and (ranked := suggestions(listed, now)):
        out += ["", f"COULD COME AFTER SONG {now[0]['no']}, ranked by what is known of both (a choice, not a rule; nothing "
                    "here was heard):"]
        out += [f"  {no}: {'; '.join(why)}" for no, why in ranked]
    if any(r["over"] for r in listed):
        out += ["", "VOICE OVER ANOTHER SONG'S MUSIC. \"Key will not fight\" is all the check says: the voice's held notes do not "
                "clash with the other's chords. It does not say the pair is good; weigh the facts and rehearse. Smallest change "
                "to the songs first; every voice phrase starts a line on a phrase. \"A from bar 17 over B from bar 9\": play A's "
                "voice alone from its bar 17 with B's drums, bass and melody from its bar 9, put \"key\" on A and set the mix "
                "to A's tempo:"]
        by_no = {r["no"]: r for r in listed}
        for r in listed:
            for m in r["over"]:
                out.append(f"  {r['no']} from bar {m['bar']} over {m['over']} from bar {m['on']}, {m['bars']} bars: key will not "
                           f"fight | tempo of {m['over']} {m['tempo']:+.1f} % | key {m['key']:+d} on {r['no']} | notes clashing "
                           f"{m['clash']:.0%} | {_phrase(r, m['voice'])} voice, {_phrase(by_no.get(m['over']), m['music'])} under it"
                           + _language(r, by_no.get(m["over"])))
    unrated = [f"  {r['no']}: {r['not_rated']}" for r in listed if r["not_rated"]]
    if unrated:
        out += ["", "NO VOICE PAIR:", *unrated]
    return "\n".join(out)


def main(argv=None) -> None:
    import argparse
    import sys

    ap = argparse.ArgumentParser(prog="djai.lean.booth.library")
    ap.add_argument("songs")
    songs = ap.parse_args(argv).songs
    bad = "".join(f"BROKEN, not listed: {k}: {v}\n" for k, v in shelf.broken(songs).items())
    sys.stdout.write(text(rows(songs)) + "\n" + bad)


if __name__ == "__main__":
    main()
