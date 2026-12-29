"""The DJ names the parts of songs the reader has already read: nothing is split or heard again (DJAI-569).

    DJAI_LYRICS_DJ_NAMES=on DJAI_DJ_MODEL=... python -m djai.lean.structure.dj_again SONG_FOLDER...

Reads each folder's ``structure.json`` (the reader's, made with the DJ off), its grid and stems, and writes
``structure-dj.json`` beside it: the same borders and lines, his names. Songs sung in Arabic go to him too, with the
brief's extra rules: this is how they are judged (the reader itself keeps the classifier's names for them). Which way in:
``dj_doors``. The new record keeps what the call cost under ``dj``. Both files hold lyric text.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import dj_names
from .folder import FILE, _section, capped, folder_borders, heard_parts, language_of_text, load_folder
from .parts import Line, Part, certainty
from .tokens import tokenize

OUT = "structure-dj.json"


def rename(folder: Path, namer: dj_names.Namer) -> str | None:
    """Writes ``OUT`` in ``folder``; returns why not, or None."""
    record = json.loads((folder / FILE).read_text(encoding="utf-8"))
    if record.get("song") is None:
        return "no published text matched this recording: he is not asked"
    if any("named by the DJ" in s["why"] for s in record["sections"]):
        return "already named by him: the classifier's record is needed"
    finder = folder_borders(folder)
    if finder is None:
        return "a stem is missing, or borders from the music are switched off"
    rows, lines, parts = [], [], []
    for section in record["sections"]:
        first = len(rows)
        for row in section["lines"]:
            rows.append(row)
            lines.append(Line(" ".join(tokenize(row["text"])), row["start_s"], row["end_s"], row["certainty"],
                              row.get("stanza")))
        parts.append(Part(section["label"], section["start_bar"], section["end_bar"], tuple(range(first, len(rows))),
                          section["first_word_s"], section["certainty"], tuple(section["why"])))
    words = [{"start": w["start_s"], "end": w["end_s"], "word": w["w"]} for r in rows for w in r["words"]]
    music = finder(words)                                   # for each bar's level and voice; the borders stay
    said_over = [Part(p.label, p.start_bar, p.end_bar, p.lines, p.first_word_s,
                      certainty([rows[i]["certainty"] for i in p.lines]), p.why) for p in parts]
    arabic = language_of_text(" ".join(r["text"] for r in rows)) == "ar"
    _, grid, _ = load_folder(folder)
    named, his = namer(said_over, parts, lines, grid, heard_parts(parts, lines, music), arabic=arabic)
    if not his:
        return "he did not name the parts"
    count: dict[str, int] = {}
    out = []
    for before, part in zip(record["sections"], named):
        part = capped(part, rows)
        label = "chorus" if part.label == "postchorus" else part.label
        count[label] = count.get(label, 0) + 1
        out.append({**before, **_section(part, count[label], grid, rows)})       # keeps the section's key
    record["sections"] = out
    record["dj"] = namer.cost
    (folder / OUT).write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")
    return None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m djai.lean.structure.dj_again", description=__doc__.split("\n")[0])
    ap.add_argument("folders", type=Path, nargs="+")
    a = ap.parse_args(argv)
    missed = 0
    for folder in a.folders:
        namer = dj_names.of_folder(folder)
        if namer is None:
            why = f"the step is not available ({dj_names.SWITCH}=on, {dj_names.MODEL}, the way in and the stems)"
        elif not (folder / FILE).is_file():
            why = f"no {FILE}"
        else:
            why = rename(folder, namer)
        missed += why is not None
        cost = f", ${namer.cost['usd']}" if namer and namer.cost else ""
        print(f"{folder.name}: {why or 'written ' + OUT}{cost}")
    return 1 if missed else 0


if __name__ == "__main__":
    raise SystemExit(main())
