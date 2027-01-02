"""Bar lines a build's map moves and the drummer does not, over many songs: one line of numbers for each.

    python tools/ops/map_moves.py NUMBER DRUMS MAP [NUMBER DRUMS MAP ...]

``DRUMS``: the recording's drums part. ``MAP``: a build's ``_qa.json``, or a file with ``{"source_map": [[song second,
recording second] a bar line]}``. The rule is ``djai.lean.uneven.moves``. Exit 1 where a song could not be read. No title
and no path is printed.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from djai.lean import audio_io, uneven  # noqa: E402


def line(number: str, drums: str, told: str) -> str:
    read = json.loads(Path(told).read_text(encoding="utf-8"))
    clock = read["source_map"] if "source_map" in read else read["one_tempo"]["source_map"]
    found = uneven.moves(audio_io.load(drums).mean(axis=1), audio_io.SAMPLE_RATE, clock)
    rows = "".join(f"; song bar {r['song_bar']}: map {r['map_ms']:.0f} ms, drummer {r['hits_ms']:.0f} ms"
                   + (f", around {', '.join(map(str, r['around']))}" if r["around"] else "") for r in found["off"])
    return f"{number} {found['verdict']}, {found['read']} of {len(clock)} bar lines read{rows}"


def main(argv: list[str]) -> int:
    if not argv or len(argv) % 3:
        print(__doc__)
        return 2
    failed = 0
    for number, drums, told in zip(argv[::3], argv[1::3], argv[2::3], strict=True):
        try:
            print(line(number, drums, told), flush=True)
        except Exception as exc:  # noqa: BLE001 - one song unread does not stop the rest, and it is said
            print(f"{number} not read ({type(exc).__name__})", flush=True)
            failed = 1
    return failed


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
