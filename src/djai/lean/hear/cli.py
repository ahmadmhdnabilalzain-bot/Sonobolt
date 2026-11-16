"""Command line: ``python -m djai.lean.hear describe|timeline|compare|realness|find ...``.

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
        s.add_argument("--out", help="also write the JSON to this file")
        s.add_argument("--compact", action="store_true", help="single-line JSON")
        s.add_argument("--names", action="store_true", help="show file names in the output (off by default: a file name "
                       "can be a song title, and results may be passed to a language model)")

    d = sub.add_parser("describe", help="tempo, key, loudness, spectrum, sound classes, vocals, genre, energy")
    common(d)
    d.add_argument("--no-tags", action="store_true", help="skip the tagger (faster; sound classes left out)")
    d.add_argument("--no-events", action="store_true", help="skip the event scan")
    d.add_argument("--no-energy", action="store_true", help="skip the energy model (saves about 10 s per song)")
    d.add_argument("--start", type=float)
    d.add_argument("--end", type=float)

    t = sub.add_parser("timeline", help="per bar or per N seconds: level, energy, what plays, drops, breaks, vocals")
    common(t)
    t.add_argument("--per", choices=("bar", "seconds"), default="bar")
    t.add_argument("--window", type=float, default=4.0, dest="window_s", help="seconds per window when --per seconds")
    t.add_argument("--no-tags", action="store_true")
    t.add_argument("--start", type=float)
    t.add_argument("--end", type=float)

    c = sub.add_parser("compare", help="how this clip differs from reference recordings")
    common(c)
    c.add_argument("--refs", nargs="+", required=True, help="reference files, or one directory of them")
    c.add_argument("--no-tags", action="store_true")
    c.add_argument("--top", type=int, default=6)

    r = sub.add_parser("realness", help="HEURISTIC: does it read as recorded or as made in code")
    common(r)
    r.add_argument("--start", type=float)
    r.add_argument("--end", type=float)

    f = sub.add_parser("find", help="which clip matches a text description")
    common(f, audio=False)
    f.add_argument("query", help="what to look for, e.g. 'a kick drum'")
    f.add_argument("clips", nargs="+", help="clips to rank")
    f.add_argument("--top", type=int, default=5)
    return p


def _params(a: argparse.Namespace) -> dict:
    if a.op == "describe":
        return {"audio": a.audio, "tags": not a.no_tags, "events": not a.no_events, "energy": not a.no_energy,
                "start": a.start, "end": a.end}
    if a.op == "timeline":
        return {"audio": a.audio, "per": a.per, "window_s": a.window_s, "tags": not a.no_tags, "start": a.start,
                "end": a.end}
    if a.op == "compare":
        refs = a.refs[0] if len(a.refs) == 1 else a.refs
        return {"audio": a.audio, "refs": refs, "tags": not a.no_tags, "top": a.top}
    if a.op == "realness":
        return {"audio": a.audio, "start": a.start, "end": a.end}
    return {"text": a.query, "clips": a.clips, "top": a.top}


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
    print(result["summary"] if a.text and not failed else text)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
