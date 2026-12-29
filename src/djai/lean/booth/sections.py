"""Sections and words of a booth song: ``structure.json`` in the song folder, and what the DJ and the screen read from it
(DJAI-565, 569).

The file, version 2 (times are seconds of the song folder's audio; bars are counted from 0, ``end_bar`` is the first bar
after)::

    {"version": 2, "audio_s": float,
     "song": {"title", "artist", "album", "edition", "certainty", "sources": [str]},        # any of them may be null
     "sections": [{"label": "intro|verse|prechorus|chorus|bridge|instrumental|outro|other", "number": 1,
                   "start_bar": int, "end_bar": int,              # the phrase, as counted when the file was written
                   "start_s": float, "end_s": float,              # the phrase again in seconds: this is what is read
                   "first_word_s": float | null,                  # may be a pickup before start_s
                   "certainty": "sure|likely|unsure", "why": [str], "camelot": str (optional),
                   "lines": [{"text", "start_s", "end_s", "certainty", "from": "reference|heard",
                              "words": [{"w", "start_s", "end_s"}]}]}],
     "warnings": [str]}

``read`` takes the bars from ``start_s`` and ``end_s`` and the grid in ``song.json``, so a grid that was put right
(``deck.fix``) needs no new file. Whoever makes the file may be replaced; this module is the one reader of it.

``build`` makes it from today's ``song_map`` and ``words.json`` (``[{"start", "end", "word", "p"}]`` or ``{"words": ...}``)::

    python -m djai.lean.booth.sections SONG_FOLDER [--title T --artist A]

Limits of ``build``: the words are a transcription ("heard"), not published lyrics, and may be wrong; the names of the
sections rest on repeated words; a phrase bar is moved off the first word's bar only where the drum and bass levels of
``sheet.json`` say so. No certainty here is a probability.
"""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

from .. import audio_io
from . import song as deck_song
from .song import BEATS

VERSION = 2
NAME = "structure.json"
LABELS = ("intro", "verse", "prechorus", "chorus", "bridge", "instrumental", "outro", "other")
SURE = {"high": "sure", "medium": "likely", "low": "unsure"}
GAP_BARS = 2                 # an instrumental this short inside or after a sung section is a gap of that section
LINE_PAUSE_S = 0.7           # without matched lyrics a line ends at a pause this long
LINE_WORDS = 12
PICKUP_BEAT = 3              # a first word on this beat or later may be a pickup into the next bar
PHRASE_STEPS = 3             # ... which it is when drums and bass change this much more there (sheet steps)
SUNG_WORDS = 3               # a section with this many words heard, or voice on this share of its beats, is sung
SUNG_SHARE = 0.25


def words_of(folder: str | Path) -> list[dict] | None:
    path = Path(folder) / "words.json"
    if not path.is_file():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    return data["words"] if isinstance(data, dict) else data


def _bar_s(record: dict, bar: float) -> float:
    return record["beat0"] / 44100 + bar * BEATS * 60.0 / record["bpm"]


def _bar_of(record: dict, t: float) -> float:
    return (t - record["beat0"] / 44100) * record["bpm"] / 60.0 / BEATS


def _phrase_bar(record: dict, steps: dict | None, start: int, first: float | None) -> int:
    """``start``, or the bar after it where the first word is a pickup and the drums and bass change there."""
    if steps is None or first is None or int(_bar_of(record, first)) != start or \
            (_bar_of(record, first) - start) * BEATS < PICKUP_BEAT - 1:
        return start

    def change(k: int) -> int:
        return sum(abs(steps[p][k] - steps[p][k - 1]) for p in ("drums", "bass")) if 0 < k < len(steps["drums"]) else 0

    return start + 1 if change(start + 1) >= change(start) + PHRASE_STEPS else start


def _lines(words: list[dict], timed: list[dict]) -> list[dict]:
    """Lines of heard words: cut where the matched lyric lines begin, or else at pauses."""
    words = sorted((w for w in words if str(w.get("word", "")).strip()), key=lambda w: w["start"])
    groups: list[tuple[list[dict], str]] = []
    taken: set[int] = set()
    if timed:
        starts = [line["s"] for line in timed] + [float("inf")]
        for line, a, b in zip(timed, starts, starts[1:]):
            inside = [i for i, w in enumerate(words) if a - 0.2 <= w["start"] < b - 0.2]
            if inside:
                groups.append(([words[i] for i in inside], "likely" if line.get("heard") else "unsure"))
                taken.update(inside)
    rest: list[dict] = []
    for i, w in enumerate(words):       # what no matched line covers (all of it without any): a line ends at a pause
        if i in taken:
            continue
        if rest and (w["start"] - rest[-1]["end"] > LINE_PAUSE_S or len(rest) >= LINE_WORDS or i - 1 in taken):
            groups.append((rest, "unsure"))
            rest = []
        rest.append(w)
    if rest:
        groups.append((rest, "unsure"))
    groups.sort(key=lambda g: g[0][0]["start"])
    return [{"text": " ".join(str(w["word"]).strip() for w in g), "start_s": round(float(g[0]["start"]), 3),
             "end_s": round(float(g[-1]["end"]), 3), "certainty": sure, "from": "heard",
             "words": [{"w": str(w["word"]).strip(), "start_s": w["start"], "end_s": w["end"]} for w in g]}
            for g, sure in groups]


def convert(record: dict, result: dict, words: list[dict], steps: dict | None = None, title: str = "",
            artist: str = "") -> dict:
    """``result`` of ``song_map`` on the song's audio (bars from ``beat0``) -> the version 2 file."""
    sections = []
    for s in result.get("sections") or []:
        label = {"inst": "instrumental", "postchorus": "chorus"}.get(s["label"], s["label"])
        first = s.get("first_word_s")
        start = _phrase_bar(record, steps, int(s["start_bar"]), first)
        why = list((s.get("evidence") or {}).get("doubts") or [])
        if start != int(s["start_bar"]):
            why.append("phrase bar taken from the change in drums and bass; the first word is a pickup")
            if sections:
                sections[-1].update(end_bar=start, end_s=round(_bar_s(record, start), 3))
        sections.append({"label": label if label in LABELS else "other", "number": int(s.get("index") or 1),
                         "start_bar": start, "end_bar": int(s["end_bar"]), "start_s": round(_bar_s(record, start), 3),
                         "end_s": round(_bar_s(record, int(s["end_bar"])), 3),
                         "first_word_s": first, "certainty": SURE.get(s.get("level"), "unsure"), "why": why, "lines": []})
    warnings = list(result.get("warnings") or [])
    lines = _lines(words, result.get("timed_lines") or [])
    half = 0.5 * BEATS * 60.0 / record["bpm"]
    for line in lines:          # a line sung as a pickup belongs to the section it leads into
        home = next((s for s in reversed(sections) if s["start_s"] <= line["start_s"] + half), None)
        (home["lines"] if home else warnings).append(line if home else "words before the first section are not listed")
    if not sections:
        warnings.append("sections not named")
    return {"version": VERSION, "audio_s": None,
            "song": {"title": title or None, "artist": artist or None, "album": None, "edition": None, "certainty": None,
                     "sources": [result.get("source") or "none"]},
            "sections": sections, "warnings": list(dict.fromkeys(warnings))}


def build(folder: str | Path, *, result: dict | None = None, words: list[dict] | None = None, title: str = "",
          artist: str = "") -> Path:
    """Writes ``structure.json``. ``result``: a ``song_map`` already run on this audio; else it is run here on the words."""
    folder = Path(folder)
    words = words if words is not None else words_of(folder)
    if not words:
        raise ValueError(f"no words for {folder.name}: words.json is missing or empty")
    record = json.loads((folder / "song.json").read_text(encoding="utf-8"))
    deck = deck_song.load(folder)
    if result is None:
        from ..song_map import song_map

        with tempfile.TemporaryDirectory() as tmp:
            mix, vocals = Path(tmp) / "mix.wav", Path(tmp) / "vocals.wav"
            for path, part in ((mix, "mix"), (vocals, "vocals")):
                audio_io.save_wav(path, deck.read(part, 0, len(deck.audio[part])), deck.rate)
            starts = [deck.at(k + 1) / deck.rate for k in range(deck.bars)]
            result = song_map(mix, vocals, starts, words=words, title=title, artist=artist)
    sheet_file = folder / "sheet.json"
    steps = json.loads(sheet_file.read_text(encoding="utf-8")).get("steps") if sheet_file.is_file() else None
    out = convert(record, result, words, steps, title, artist)
    out["audio_s"] = round(len(deck.audio["mix"]) / deck.rate, 3)
    for s in out["sections"]:
        camelot = next((p.get("camelot") for p in record.get("sections") or []
                        if p.get("start_bar") == s["start_bar"] and p.get("camelot")), None)
        if camelot:
            s["camelot"] = camelot
    path = folder / NAME
    path.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    return path


def _gaps_joined(sections: list[dict]) -> list[dict]:
    """A short instrumental in or after a sung section is listed as its gap; the file keeps the sections as made."""
    out: list[dict] = []
    for s in sections:
        before = out[-1] if out else None
        if before and s["label"] == "instrumental" and s["end_bar"] - s["start_bar"] <= GAP_BARS and \
                before["label"] not in ("instrumental", "intro"):
            before["gaps"].append((s["start_bar"], s["end_bar"]))
            before["end_bar"] = s["end_bar"]
        elif before and before["gaps"] and before["gaps"][-1][1] == s["start_bar"] and before["label"] == s["label"] and \
                before["number"] == s["number"]:
            before["end_bar"] = s["end_bar"]
            before["lines"] += s["lines"]
        else:
            out.append({**s, "gaps": [], "lines": list(s["lines"])})
    return out


def read(folder: str | Path) -> dict | None:
    """The file with its bars on today's grid and short gaps joined; None where there is no file."""
    folder = Path(folder)
    if not (folder / NAME).is_file():
        return None
    data = json.loads((folder / NAME).read_text(encoding="utf-8"))
    record = json.loads((folder / "song.json").read_text(encoding="utf-8"))
    sections = []
    for s in data.get("sections") or []:
        a, b = (int(round(_bar_of(record, s[k]))) for k in ("start_s", "end_s"))
        a, b = max(a, 0), min(b, int(record["bars"]))
        if b > a:
            sections.append({**s, "start_bar": a, "end_bar": b, "lines": s.get("lines") or []})
    sections = _gaps_joined(sections)
    words = words_of(folder) or []
    sheet_file = folder / "sheet.json"
    sung = json.loads(sheet_file.read_text(encoding="utf-8")).get("sung") if sheet_file.is_file() else None
    for s in sections:
        if s["lines"]:
            continue
        a, b = _bar_s(record, s["start_bar"]), _bar_s(record, s["end_bar"])
        beats = "".join((sung or [])[s["start_bar"]:s["end_bar"]])
        if sum(a <= w["start"] < b for w in words) >= SUNG_WORDS or (beats and beats.count("x") >= SUNG_SHARE * len(beats)):
            s.update(unmatched=True, certainty="unsure")        # singing with no words to show: never "sure"
    return {**data, "sections": sections}


def listed(folder: str | Path) -> list[dict]:
    """The sections as ``sheet.text`` takes them."""
    data = read(folder)
    return [{k: s[k] for k in ("label", "start_bar", "end_bar", "camelot", "certainty") if k in s}
            for s in (data or {}).get("sections", [])]


def named(section: dict) -> str:
    """A section's name with how sure it is: a name that is not sure never reads as a fact."""
    sure = section.get("certainty")
    if sure is None:
        return section["label"]
    return f"{section['label']}? (unsure)" if sure == "unsure" else f"{section['label']} ({sure})"


def _place(record: dict, t: float) -> str:
    beats = max(0.0, _bar_of(record, t) * BEATS)
    return f"{int(beats // BEATS) + 1}.{int(beats % BEATS) + 1}"


def _at(record: dict, t: float) -> str:
    """bar.beat.sixteenth, all from 1."""
    steps = max(0, int(round(_bar_of(record, t) * BEATS * 4)))
    return f"{steps // (BEATS * 4) + 1}.{steps % (BEATS * 4) // 4 + 1}.{steps % 4 + 1}"


def _words_at(record: dict, line: dict, heard: list[dict] | None = None) -> str:
    """The time of each word of a line, on the line below it. Where the word's edges were measured on the voice
    (``wordtimes``), they are given as song bars to the thousandth, to cue and cut on."""
    exact = [w for w in heard or [] if w.get("measured") and line["start_s"] - 0.2 <= w["start"] < line["end_s"] + 0.2]
    if exact:
        said = " ".join(f"{str(w.get('word', w.get('w', ''))).strip()} {1 + _bar_of(record, w['start']):.3f}-"
                        f"{1 + _bar_of(record, w['end']):.3f}" for w in exact)
        return f"\n      words, measured (from-to in song bars): {said}"
    said = " ".join(f"{_at(record, w['start_s'])} {w.get('w', w.get('word', '')).strip()}" for w in line.get("words") or [])
    return f"\n      words at bar.beat.sixteenth: {said}" if said else ""


def text(folder: str | Path) -> str:
    """What the DJ reads: every section with its bars, how sure it is, its first word and its lines. "" without a file."""
    data = read(folder)
    if data is None:
        return ""
    record = json.loads((Path(folder) / "song.json").read_text(encoding="utf-8"))
    from .wordtimes import measured      # deferred: it reads this module

    heard = measured(folder)
    title = (data.get("song") or {}).get("title")
    out = [f"SONG {record['no']}{' | ' + title if title else ''} | SECTIONS AND WORDS (bar.beat from 1). Words marked heard "
           "are a transcription and may be wrong: do not cut on a word from the text alone, look at the voice column."]
    out += [f"  warning: {w}" for w in data.get("warnings") or []]
    if not data["sections"]:
        out.append("  sections: not known")
    for s in data["sections"]:
        head = f"  {s['label']} {s.get('number', 1)}: bars {s['start_bar'] + 1}-{s['end_bar']}, {s.get('certainty', 'unsure')}"
        if s.get("why"):
            head += f" ({'; '.join(s['why'])})"
        if s.get("first_word_s") is not None:
            head += f"; first word {_place(record, s['first_word_s'])}"
        if s.get("unmatched"):
            head += "; sung, words not matched"
        if s["gaps"]:
            head += "; gap " + ", ".join(f"bars {a + 1}-{b}" for a, b in s["gaps"])
        out.append(head)
        out += [f"    {_place(record, line['start_s'])} | {'' if line.get('from') == 'reference' else 'heard: '}"
                f"{line['text']}{' (?)' if line.get('certainty') == 'unsure' else ''}{_words_at(record, line, heard)}" for line in s["lines"]]
    return "\n".join(out)


def by_hand(folder: str | Path, spec: str) -> list[dict]:
    """Set the sections by hand: ``"intro:1,verse:9,chorus:25"``, bars from 1, each running to the next one. They replace
    those of ``song.json``; the words of ``structure.json`` move into the section their line starts in."""
    folder = Path(folder)
    record = json.loads((folder / "song.json").read_text(encoding="utf-8"))
    marks = []
    for item in spec.split(","):
        label, _, bar = item.strip().partition(":")
        if label not in LABELS or not bar.isdigit():
            raise ValueError(f"{item!r}: write label:bar, the labels are {', '.join(LABELS)}")
        marks.append((int(bar) - 1, label))
    starts = [b for b, _ in marks]
    if not starts or starts[0] < 0 or starts != sorted(set(starts)) or starts[-1] >= record["bars"]:
        raise ValueError(f"bars rise from 1 to {record['bars']}")
    ends = [*starts[1:], record["bars"]]
    made = [{"label": label, "start_bar": a, "end_bar": z, "level": None} for (a, label), z in zip(marks, ends)]
    record["sections"] = made
    (folder / "song.json").write_text(json.dumps(record), encoding="utf-8")
    if (folder / NAME).is_file():
        data = json.loads((folder / NAME).read_text(encoding="utf-8"))
        lines = sorted((x for s in data.get("sections") or [] for x in s.get("lines") or []), key=lambda x: x["start_s"])
        half, count, out = 0.5 * BEATS * 60.0 / record["bpm"], {}, []
        for k, s in enumerate(made):
            count[s["label"]] = count.get(s["label"], 0) + 1
            a, z = _bar_s(record, s["start_bar"]), _bar_s(record, s["end_bar"])
            low = -1.0 if k == 0 else a - half
            high = float("inf") if k == len(made) - 1 else z - half
            out.append({"label": s["label"], "number": count[s["label"]], "start_bar": s["start_bar"], "end_bar": s["end_bar"],
                        "start_s": round(a, 3), "end_s": round(z, 3), "first_word_s": None, "certainty": "sure",
                        "why": ["set by hand"], "lines": [x for x in lines if low <= x["start_s"] < high]})
        data["sections"] = out
        (folder / NAME).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return made


def main(argv=None) -> None:
    import argparse
    import logging

    ap = argparse.ArgumentParser(prog="djai.lean.booth.sections")
    ap.add_argument("folder")
    ap.add_argument("--title", default="")
    ap.add_argument("--artist", default="")
    ap.add_argument("--set", metavar="intro:1,verse:9", help="set the sections by hand")
    a = ap.parse_args(argv)
    try:
        if a.set:
            logging.getLogger(__name__).warning("%d sections set", len(by_hand(a.folder, a.set)))
            return
        path = build(a.folder, title=a.title, artist=a.artist)
    except ValueError as exc:
        ap.error(str(exc))
    logging.getLogger(__name__).warning("written: %s", path)


if __name__ == "__main__":
    main()
