"""Validate ``djai.lean.genre`` on the local songs (DJAI-127).

python tools/qa/genre_eval.py TRUTH.json --work WORK_DIR --cache CACHE.json

TRUTH: ``{"NN": {"family": "pop", "also": ["rnb"], "source": "..."}}``. For the CC songs it comes
from the corpus map's genre tags; for the private playlist it is a person's or agent's judgement
kept outside Git (titles of private inputs stay out of the repo). ``also`` lists what a reasonable
listener could call the song too. Features are cached so the table can be re-scored in a second.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from djai.lean import genre


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("truth")
    ap.add_argument("--work", required=True)
    ap.add_argument("--cache", required=True)
    ap.add_argument("--no-tags", action="store_true")
    ap.add_argument("--refresh-rhythm", action="store_true", help="recompute rhythm, keep the cached tags")
    a = ap.parse_args()
    truth = json.loads(Path(a.truth).read_text(encoding="utf-8"))
    cache_path = Path(a.cache)
    cache = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.exists() else {}
    for song in truth:
        if song not in cache:
            features, tags = genre.track_features(Path(a.work) / "tracks" / song)
            cache[song] = {"features": features, "tags": tags}
            cache_path.write_text(json.dumps(cache), encoding="utf-8")
            print("features", song, flush=True)
    if a.refresh_rhythm:
        for song in truth:
            cache[song]["features"] = genre.rhythm_of_track(Path(a.work) / "tracks" / song)
        cache_path.write_text(json.dumps(cache), encoding="utf-8")
    table = genre.rules()
    strict = lenient = 0
    groups: dict[str, list[int]] = {}
    for song, row in truth.items():
        tags = None if a.no_tags else cache[song]["tags"]
        got = genre.classify(cache[song]["features"], tags, table)
        hit = got["family"] == row["family"]
        near = hit or got["family"] in row.get("also", [])
        strict += hit
        lenient += near
        counts = groups.setdefault(row.get("group", "all"), [0, 0, 0])
        counts[0] += hit
        counts[1] += near
        counts[2] += 1
        print(f"{song} truth={row['family']:<10} also={','.join(row.get('also', [])):<22} got={got['family']:<10} "
              f"margin={got['margin']:<6} rhythm={got['rhythm']['pattern']:<15} r={got['rhythm']['score']:<6} "
              f"bpm={got['bpm']:<6} {'OK' if hit else ('near' if near else 'MISS')}")
    print(f"strict {strict}/{len(truth)}  lenient {lenient}/{len(truth)}  by group (strict, lenient, n): {groups}")


if __name__ == "__main__":
    main()
