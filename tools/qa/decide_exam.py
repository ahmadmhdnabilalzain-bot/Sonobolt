"""One build with the deciding step, for an exam of it: what it read, planned, heard and chose.

    PYTHONPATH=src python tools/qa/decide_exam.py SONG STEMS OUT [--number N] [--no-knowledge] [--send-alternatives]

The build's first version is SENT to the listening model, so run it on a real song only when the owner has heard that
build (DJAI-476). Other versions of a real song are not sent unless ``--send-alternatives`` is given: a comparison is then
"not heard" and the code's version stays. ``--no-knowledge`` withholds the pool from the model (it is still asked to plan
and to rank), for the with/without comparison of DJAI-524. The final listen of the finished file is off. Prints ids and
numbers; the full record is in the build's QA report. ``DJAI_EAR_AUDIT=0`` sends nothing at all.
"""
from __future__ import annotations

import argparse
import json
import types
from pathlib import Path

from djai.lean import decide, groove_build, knowledge


def withhold_alternatives(build) -> None:
    def refuse(one, two):
        raise decide.NotHeard("another version of a real song is sent only with --send-alternatives")
    build.compare_edits = refuse


def withhold_knowledge(pool) -> None:
    """An empty pool: nothing to name or open, one placeholder so that the ranking is still asked."""
    pool.catalogue = lambda *stages: ""
    pool.entries = lambda ids, limit=12: ([], list(ids))
    pool.look_up = lambda *a, **k: [types.SimpleNamespace(id="none")]
    pool.brief = lambda found: "(nothing is available)"


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("song", type=Path)
    ap.add_argument("stems", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--number", type=int)
    ap.add_argument("--no-knowledge", action="store_true")
    ap.add_argument("--send-alternatives", action="store_true")
    args = ap.parse_args(argv)
    if not args.send_alternatives:
        withhold_alternatives(groove_build)
    if args.no_knowledge:
        withhold_knowledge(knowledge)
    rep = groove_build.build_song(args.song, args.stems, args.out, number=args.number, listen=False, decide=True)
    made = rep.get("decision", {})
    print(json.dumps({"status": rep["status"], "deliver": rep.get("deliver"), "outcome": made.get("outcome"),
                      "knowledge": made.get("knowledge"), "plan": made.get("plan"), "ranking": made.get("ranking")}))


if __name__ == "__main__":
    main()
