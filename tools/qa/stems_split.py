"""The fixed tuning / held-out split of the stems scoreboard's clips (DJAI-297), set before any number of the tuning run.

usage: python tools/qa/stems_split.py                # prints the licence-safe split and the rule for MUSDB

Rule: within each (set, genre) group, where genre is ``stems_scoreboard.genre_of`` (the scoreboard's own columns), the
tracks are ordered by sha256(SALT + track id) and alternate held-out, tune, held-out, ...; groups are taken in sorted
order and a group of odd size makes the next group start on the other side, so the halves differ by one at most. A track
is never in both halves, and all windows of one track go together. Every parameter of the tuned configuration (model
per stem, ensemble weights, band crossovers, overlap and chunk, the drums clean-up that sets the melody remainder) is
chosen on the **tune** half only; every reported number of the tuned configuration is on the **held-out** half only.
MUSDB's pop/ballad picks are made from the audio when the clips are cut (tools/stemlab/clips.py), so their side follows
from this rule once their names are known; the rule, not a list, is what is fixed.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from stems_scoreboard import genre_of  # noqa: E402

SALT = "sonobolt-stems-tune-20261116:"
TUNE, HELD_OUT = "tune", "held-out"


def _key(track: str) -> str:
    return hashlib.sha256((SALT + track).encode("utf-8")).hexdigest()


def assign(clips: list[dict]) -> dict[str, str]:
    """{track: "tune" | "held-out"} for clips with ``set`` (or ``kind``), ``genre`` and ``track``."""
    groups: dict[tuple, set] = {}
    for c in clips:
        s = c.get("set") or c.get("kind") or ""
        s = {"ref": "licence-safe"}.get(s, s)
        groups.setdefault((s, genre_of(c.get("genre", ""), c["track"])), set()).add(c["track"])
    out, first = {}, 0
    for _, tracks in sorted(groups.items()):
        for i, t in enumerate(sorted(tracks, key=_key)):
            out[t] = HELD_OUT if (i + first) % 2 == 0 else TUNE
        first = (first + len(tracks)) % 2          # odd groups hand the next group the other side: halves within one
    return out


def licence_safe_clips() -> list[dict]:
    sys.path.insert(0, str(HERE / "stembench"))
    import licence_safe as LS
    return [{"set": "licence-safe", "genre": t["genre"], "track": t["id"]} for t in LS.load_index()]


def main() -> int:
    clips = licence_safe_clips()
    side = assign(clips)
    for c in sorted(clips, key=lambda c: (genre_of(c["genre"], c["track"]), side[c["track"]], c["track"])):
        print(f"{side[c['track']]:9} {genre_of(c['genre'], c['track']):15} {c['track']}")
    print(json.dumps({s: sum(v == s for v in side.values()) for s in (TUNE, HELD_OUT)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
