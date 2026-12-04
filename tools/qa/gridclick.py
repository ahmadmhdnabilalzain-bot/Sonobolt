"""Dev check: write a click track of a track's analysed grid, to listen to or to read back.

    python tools/qa/gridclick.py WORK_DIR OUT_DIR [--audio SRC] [--lead-ms 51.2]

WORK_DIR holds ``analysis.json`` (its ``grid``). The WAV goes to OUT_DIR (never into the repo, never over an
input): clicks only, or with ``--audio`` the source mixed under the clicks. Bar 1 is the louder, higher click.
Numbers and sound only; nobody has accepted this grid by ear (DJAI-352).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from djai.lean import SAMPLE_RATE, audio_io
from djai.lean.analysis import gridclick
from djai.lean.grid import Grid


def main(argv: list[str] | None = None) -> Path:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("work")
    ap.add_argument("out")
    ap.add_argument("--audio", help="source audio to mix under the clicks")
    ap.add_argument("--lead-ms", type=float, default=0.0, help="playback lead to add (timeline.playback_lead_ms)")
    a = ap.parse_args(argv)
    work, out = Path(a.work), Path(a.out)
    g = Grid.from_json(json.loads((work / "analysis.json").read_text())["grid"])
    out.mkdir(parents=True, exist_ok=True)
    kw = {"downbeat_beat_index": g.downbeat_beats().tolist(), "lead_ms": a.lead_ms}
    if a.audio:
        mix = gridclick.mix_over(audio_io.load(a.audio, SAMPLE_RATE), SAMPLE_RATE, g.beats, **kw)
        dest = out / f"{work.name}_click_mix.wav"
        audio_io.save_wav(dest, mix, SAMPLE_RATE)
        return dest
    return gridclick.write_wav(out / f"{work.name}_click.wav", g.beats, SAMPLE_RATE, g.duration, **kw)


if __name__ == "__main__":
    print(main())
