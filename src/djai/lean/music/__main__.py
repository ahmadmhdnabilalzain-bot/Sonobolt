"""python -m djai.lean.music tracks/NN [--out FILE]: analyse one track and write its JSON (no lyrics)."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import analyze_track


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("track", type=Path)
    ap.add_argument("--out", type=Path, help="default: <work>/out/music_<NN>.json")
    args = ap.parse_args()
    if not (args.track / "analysis.json").is_file():
        raise SystemExit(f"{args.track}: no analysis.json")
    res = analyze_track(args.track)
    out = args.out or args.track.resolve().parent.parent / "out" / f"music_{args.track.name}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res), encoding="utf-8")
    best = res["hook"]["best"]
    print(json.dumps({"track": res["track"], "key": res["key"]["key"], "key_changes": res["key"]["key_changes"],
                      "hook": {k: best[k] for k in ("start_bar", "end_bar", "hook_score")} if best else None,
                      "riff_bars": (res["melody"]["riff"] or {}).get("coverage_bars"), "out": str(out)}))


if __name__ == "__main__":
    main()
