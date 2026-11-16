"""Command line: ``python -m djai.lean.hear describe|timeline|compare|realness|find|match|rank|ab|parity|perceive|judge|stems ...``.

JSON goes to stdout (one document), or only the plain-English summary with ``--text``. A failure is one JSON error
document on stdout and exit code 1, so an agent can parse every outcome. Audio stays on this machine.
"""
from __future__ import annotations

import argparse
import json
import sys

from . import api


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m djai.lean.hear", description="Listen to audio and say what is in it.")
    sub = p.add_subparsers(dest="op", required=True)

    def common(s, audio=True):
        if audio:
            s.add_argument("audio", help="audio file (any format FFmpeg reads)")
        s.add_argument("--text", action="store_true", help="print only the plain-English summary")
        s.add_argument("--both", action="store_true", help="print the summary paragraph first, then the JSON")
        s.add_argument("--out", help="also write the JSON to this file")
        s.add_argument("--compact", action="store_true", help="single-line JSON")
        s.add_argument("--names", action="store_true", help="show file names in the output (off by default: a file name "
                       "can be a song title, and results may be passed to a language model)")

    d = sub.add_parser("describe", help="tempo, key, loudness, spectrum, sound classes, vocals, genre, energy")
    common(d)
    d.add_argument("--no-tags", action="store_true", help="skip the tagger (faster; sound classes left out)")
    d.add_argument("--no-events", action="store_true", help="skip the event scan")
    d.add_argument("--no-energy", action="store_true", help="skip the energy model (saves about 10 s per song)")
    d.add_argument("--no-words", action="store_true", help="skip the text-audio model (no calibrated descriptions)")
    d.add_argument("--start", type=float)
    d.add_argument("--end", type=float)

    t = sub.add_parser("timeline", help="per bar or per N seconds: level, energy, what plays, drops, breaks, vocals")
    common(t)
    t.add_argument("--per", choices=("bar", "seconds"), default="bar")
    t.add_argument("--window", type=float, default=4.0, dest="window_s", help="seconds per window when --per seconds")
    t.add_argument("--no-tags", action="store_true")
    t.add_argument("--detail", action="store_true", help="add sound events, sections and a loudness curve")
    t.add_argument("--cut", type=float, action="append", dest="cuts", help="a cue time in seconds (repeat); implies --detail")
    t.add_argument("--no-words", action="store_true")
    t.add_argument("--start", type=float)
    t.add_argument("--end", type=float)

    c = sub.add_parser("compare", help="how this clip differs from reference recordings")
    common(c)
    c.add_argument("--refs", nargs="+", required=True, help="reference files, or one directory of them")
    c.add_argument("--no-tags", action="store_true")
    c.add_argument("--no-words", action="store_true")
    c.add_argument("--start", type=float, help="judge only from this time of the clip (s)")
    c.add_argument("--end", type=float)
    c.add_argument("--top", type=int, default=6)

    r = sub.add_parser("realness", help="HEURISTIC: does it read as recorded or as made in code")
    common(r)
    r.add_argument("--start", type=float)
    r.add_argument("--end", type=float)
    r.add_argument("--no-words", action="store_true", help="measurements only (no CLAP head)")

    pe = sub.add_parser("perceive", help="HEURISTIC: what learned models (Audiobox Aesthetics, Cnn14) hear, per window")
    common(pe)
    pe.add_argument("--windows", type=int, default=6, help="number of evenly spaced 10 s windows")
    pe.add_argument("--hop", type=float, help="instead: a 10 s window every HOP seconds")
    pe.add_argument("--start", type=float)
    pe.add_argument("--end", type=float)

    j = sub.add_parser("judge", help="HEURISTIC: how far from the reference DJs' level; per join with --join")
    common(j)
    j.add_argument("--join", type=float, action="append", dest="joins", help="a join time in seconds (repeat)")
    j.add_argument("--windows", type=int, default=6)
    j.add_argument("--start", type=float)
    j.add_argument("--end", type=float)

    s = sub.add_parser("stems", help="HEURISTIC: bleed, artefacts and usability of separated stems")
    common(s)
    s.add_argument("--stem", action="append", required=True, metavar="NAME=FILE",
                   help="a separated stem, e.g. vocals=v.wav (repeat; names: vocals, drums, bass, melody)")
    s.add_argument("--truth", action="append", metavar="NAME=FILE", help="a true stem, same names (optional)")
    s.add_argument("--start", type=float)
    s.add_argument("--end", type=float)

    f = sub.add_parser("find", help="which clip matches a text description, or with --in the best moments in one recording")
    common(f, audio=False)
    f.add_argument("query", help="what to look for, e.g. 'a kick drum'")
    f.add_argument("clips", nargs="*", help="clips to rank (leave out with --in)")
    f.add_argument("--in", dest="inside", help="search inside this one recording and return start/end trims")
    f.add_argument("--kind", choices=("auto", "event", "texture"), default="auto")
    f.add_argument("--win", type=float)
    f.add_argument("--hop", type=float)
    f.add_argument("--start", type=float)
    f.add_argument("--end", type=float)
    f.add_argument("--top", type=int, default=5)

    m = sub.add_parser("match", help="calibrated match of one or several descriptions against a clip")
    common(m)
    m.add_argument("query", nargs="+", help="one or more descriptions")
    m.add_argument("--alts", nargs="+", help="alternative descriptions for a forced choice")
    m.add_argument("--start", type=float)
    m.add_argument("--end", type=float)

    rk = sub.add_parser("rank", help="rank clips by one description (calibrated z)")
    common(rk, audio=False)
    rk.add_argument("query")
    rk.add_argument("clips", nargs="+")
    rk.add_argument("--top", type=int)

    ab = sub.add_parser("ab", help="A/B two clips: closer to a description or references, and how B differs from A")
    common(ab, audio=False)
    ab.add_argument("a")
    ab.add_argument("b")
    ab.add_argument("--query")
    ab.add_argument("--refs", nargs="+")
    ab.add_argument("--a-range", type=float, nargs=2, metavar=("START", "END"))
    ab.add_argument("--b-range", type=float, nargs=2, metavar=("START", "END"))

    dr = sub.add_parser("doctor", help="what is installed and usable here (models, calibration)")
    common(dr, audio=False)

    pa = sub.add_parser("parity", help="run every earshot-parity check on fixed fixtures and print equal/weaker/missing")
    common(pa, audio=False)
    pa.add_argument("--fixtures", help="folder with private fixtures (see docs/hear/PARITY.md); synthetic ones if omitted")
    return p


def _params(a: argparse.Namespace) -> dict:
    if a.op == "describe":
        return {"audio": a.audio, "tags": not a.no_tags, "events": not a.no_events, "energy": not a.no_energy,
                "start": a.start, "end": a.end, "words": not a.no_words}
    if a.op == "timeline":
        return {"audio": a.audio, "per": a.per, "window_s": a.window_s, "tags": not a.no_tags, "start": a.start,
                "end": a.end, "detail": a.detail or None, "cuts": a.cuts, "words": not a.no_words}
    if a.op == "compare":
        refs = a.refs[0] if len(a.refs) == 1 else a.refs
        return {"audio": a.audio, "refs": refs, "tags": not a.no_tags, "top": a.top, "words": not a.no_words,
                "start": a.start, "end": a.end}
    if a.op == "realness":
        return {"audio": a.audio, "start": a.start, "end": a.end, "words": not a.no_words}
    if a.op == "perceive":
        return {"audio": a.audio, "windows": a.windows, "hop": a.hop, "start": a.start, "end": a.end}
    if a.op == "judge":
        return {"audio": a.audio, "joins": a.joins, "windows": a.windows, "start": a.start, "end": a.end}
    if a.op == "stems":
        return {"audio": a.audio, "stems": _pairs(a.stem), "truth": _pairs(a.truth) if a.truth else None,
                "start": a.start, "end": a.end}
    if a.op == "match":
        return {"audio": a.audio, "query": a.query, "alts": a.alts, "start": a.start, "end": a.end}
    if a.op == "rank":
        return {"query": a.query, "clips": a.clips, "top": a.top}
    if a.op == "ab":
        return {"a": a.a, "b": a.b, "query": a.query, "refs": a.refs,
                "a_range": list(a.a_range) if a.a_range else None, "b_range": list(a.b_range) if a.b_range else None}
    if a.op == "parity":
        return {"fixtures": a.fixtures}
    if a.op == "doctor":
        return {}
    if a.inside:
        return {"text": a.query, "audio": a.inside, "kind": a.kind, "win": a.win, "hop": a.hop, "start": a.start,
                "end": a.end, "top": a.top}
    return {"text": a.query, "clips": a.clips, "top": a.top}


def _pairs(items: list[str]) -> dict:
    out = {}
    for x in items:
        name, sep, path = x.partition("=")
        if not sep or not name or not path:
            raise SystemExit("--stem and --truth take NAME=FILE")
        out[name.strip().lower()] = path
    return out


def _clean(params: dict, names: bool) -> dict:
    out = {k: v for k, v in params.items() if v is not None}
    if names:
        out["names"] = True
    return out


def main(argv: list[str] | None = None) -> int:
    a = _parser().parse_args(argv)
    params = _clean(_params(a), a.names)
    result = api.handle(a.op, params)
    failed = "error" in result
    text = json.dumps(result, indent=None if a.compact else 2, ensure_ascii=False)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            fh.write(text + "\n")
    if a.both and not failed:
        print(result["summary"] + "\n")
        print(text)
    else:
        print(result["summary"] if a.text and not failed else text)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
