"""Is our beat in the wrong place, or does the singer start beside it? (lead's task, 2 January 2027)

    /opt/djai/bin/python tools/grid/pickup.py WORK ROWS_DIR NUMBER [NUMBER ...]

THE RULE, written before the six songs it is for (62 84 90 103 115 134) were read with it:

1. Places: where singing begins after a beat of rest (the sheet's ``lines_on_beat`` definition), on the recording's voice
   part, placed on the bars of the scan's kept map. Fewer than 8: "not known".
2. Each place goes to the nearest sixteenth of its beat: on the beat, a sixteenth after, half a beat beside, a sixteenth
   before. The singing speaks for an offset only where one of the four holds 2/3 of the places. Where none does the
   starts are spread: "singer" (their way of singing, no sign of a moved count).
3. The one offset is on the beat: "on".
4. The one offset is beside the beat. Read bass notes, chord changes and low drum strokes the same way (``count_place``).
   "moved" (our beat is in the wrong place) where at least two of the three, each with enough events, themselves fall on
   that offset (40 % of theirs and 1.5 times what they put on our beat).
   Else "singer" where chords and bass keep to our beat (chords twice as often on it as half a beat beside, bass more
   often: gate B's ``f43a15bb``). Else "not known".

A move by whole beats leaves every sixteenth place as it was: NOT read by this (neither by ``lines_on_beat``).
CONTROLS, also fixed before: six songs with a clean map must not read "moved"; the same six with our beat shifted half a
beat on purpose must read "moved", or the rule cannot see a moved count and that is the finding.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

MIN_PLACES, ONE_OFFSET = 8, 2 / 3
SPEAKS, TIMES = 0.40, 1.5
MIN_EVENTS = {"bass": 40, "chords": 12, "low drum": 40}
PARTS = tuple(MIN_EVENTS)
NAMES = ("on the beat", "a sixteenth after", "half a beat beside", "a sixteenth before")


def offset(beats: list[float]) -> tuple[int | None, list[float]]:
    """``(the sixteenth place that holds 2/3 of the starts or None, the four shares)``; ``beats``: places in beats."""
    at = np.bincount(np.round(np.asarray(beats, float) * 4).astype(int) % 4, minlength=4) / max(len(beats), 1)
    best = int(np.argmax(at))
    return (best if at[best] >= ONE_OFFSET else None), [round(float(v), 2) for v in at]


def verdict(beats: list[float], parts: dict[str, tuple[int, tuple[float, ...]]]) -> tuple[str, str]:
    """``parts``: ``{"bass" | "chords" | "low drum": (events, shares of the four places)}``. The rule of this file."""
    if len(beats) < MIN_PLACES:
        return "not known", f"only {len(beats)} places where singing begins"
    place, shares = offset(beats)
    said = f"starts {shares}"
    if place is None:
        return "singer", said + ": spread, no one offset"
    if place == 0:
        return "on", said + ": on our beat"
    enough = {name: share for name, (n, share) in parts.items() if n >= MIN_EVENTS[name]}
    with_it = [name for name, share in enough.items() if share[place] >= SPEAKS and share[place] >= TIMES * share[0]]
    if len(with_it) >= 2:
        return "moved", said + f": {NAMES[place]}, and so do {' and '.join(with_it)}"
    chords, bass = enough.get("chords"), enough.get("bass")
    if chords and bass and chords[0] > 0 and chords[0] >= 2 * chords[2] and bass[0] > bass[2]:
        return "singer", said + f": {NAMES[place]}, while chords and bass keep to our beat"
    return "not known", said + f": {NAMES[place]}, and the parts neither keep our beat nor two of them move with it"


def read(work: Path, number: int, source_map: list, shift_beats: float = 0.0) -> dict:
    """The starts and the parts of the recording's own files on the kept map; ``shift_beats``: our beat moved on purpose."""
    from djai.lean import SAMPLE_RATE, count_place, groove_build, song_repair
    from djai.lean.song_check import sheet

    clock = np.asarray(source_map, float)
    song_s, line_s = clock[:, 0], clock[:, 1]
    line_s = line_s + shift_beats * float(np.median(np.diff(line_s))) / 4
    _, stems = groove_build.load_audio(work / "in" / f"S{number}.mp3", groove_build.find_stems(work / "stems" / f"S{number}"))
    beat_s = float(np.median(np.diff(line_s))) / 4
    voice = song_repair.sung(stems["vocals"], SAMPLE_RATE)
    rest = int(sheet.REST_BEATS * 100 * float(np.median(np.diff(song_s))) / 4)
    beats = []
    for k in np.flatnonzero(voice[1:] & ~voice[:-1]):
        at = (int(k) + 1) / 100
        bar = int(np.searchsorted(line_s, at, side="right")) - 1
        if k > rest and not voice[k + 1 - rest:k + 1].any() and 0 <= bar < len(line_s) - 1:
            beats.append(4 * (bar + (at - line_s[bar]) / (line_s[bar + 1] - line_s[bar])))
    found = count_place.events(stems, SAMPLE_RATE, beat_s)
    parts = {name: count_place.fold(found[name], line_s) for name in PARTS if name in found}
    parts = {name: (p.n, p.share) for name, p in parts.items()}
    state, why = verdict(beats, parts)
    return {"n": number, "shift_beats": shift_beats, "places": len(beats), "verdict": state, "why": why,
            "parts": {name: [n, [round(v, 2) for v in share]] for name, (n, share) in parts.items()}}


def main(argv: list[str]) -> int:
    if len(argv) < 3:
        print(__doc__)
        return 2
    work, rows = Path(argv[0]).resolve(), Path(argv[1])
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import scan_songs
    scan_songs.engine_of(work / "tree/src")
    for number in map(int, argv[2:]):
        clock = json.loads((rows / f"{number}.jsonl").read_text().splitlines()[-1])["source_map"]
        if not (work / "in" / f"S{number}.mp3").is_file():
            import subprocess
            subprocess.run([sys.executable, "-c", scan_songs.FETCH, str(scan_songs.ROOT / "tools/ops"), str(work), str(number)],
                           check=True, capture_output=True)
        for shift in (0.0, 0.5):
            try:
                print(json.dumps(read(work, number, clock, shift)), flush=True)
            except Exception as exc:  # noqa: BLE001 - a title could stand in the error's text, so only its kind
                print(json.dumps({"n": number, "shift_beats": shift, "error": type(exc).__name__}), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
