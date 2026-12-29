"""One build with the deciding step, for an exam of it: what it read, planned, heard and chose.

    PYTHONPATH=src python tools/qa/decide_exam.py SONG STEMS OUT [--number N] [--no-knowledge] [--owner-heard] [--hear-rebuilds]

``--owner-heard``: the owner has heard this build, so it may be sent to the listening model (DJAI-476, ``owner_gate``);
``--hear-rebuilds``: the other versions compared with it may be sent too. Without the first the pool is read and a plan written from measured facts, no audio is sent
and the record says "not heard: waiting for the owner". ``--no-knowledge`` withholds the pool from the model (it is still
asked), for the with/without comparison of DJAI-524. The final listen of the finished file is off. Prints ids and numbers;
the full record is in the build's QA report. ``DJAI_EAR_AUDIT=0`` sends nothing at all, words included.
"""
from __future__ import annotations

import argparse
import json
import types
from pathlib import Path

from djai.lean import groove_build, knowledge, owner_gate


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
    for cap in ("--song-cap-usd", "--run-cap-usd"):          # without both, no audio is sent
        ap.add_argument(cap, type=float, default=0.0)
    owner_gate.add_flags(ap)
    args = ap.parse_args(argv)
    if args.no_knowledge:
        withhold_knowledge(knowledge)
    rep = groove_build.build_song(args.song, args.stems, args.out, number=args.number, listen=False, decide=True,
                                  owner_heard=args.owner_heard, hear_rebuilds=args.hear_rebuilds,
                                  song_cap_usd=args.song_cap_usd, run_cap_usd=args.run_cap_usd)
    made = rep.get("decision", {})
    print(json.dumps({"status": rep["status"], "deliver": rep.get("deliver"), "outcome": made.get("outcome"),
                      "knowledge": made.get("knowledge"), "plan": made.get("plan"), "ranking": made.get("ranking")}))


if __name__ == "__main__":
    main()
