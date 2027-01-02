"""Private: the sheet's kick and low-end lines on a finished build with its song part replaced by a remake (``remake.py``).

    PYTHONPATH=src python tools/grid/splice.py BUILD_FOLDER WORK N line|fitted

Says whether a fault of those two lines is made by the remake (the map and how it is rendered) or later (the intro, the
joining, the file). The build must be of the same map and tempo: the report's own places are used. Numbers only.
"""
import glob
import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

from djai.lean import tempo_grid
from djai.lean.song_check import engine, plain, sheet

build, work, n, which = Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
report = json.loads((build / f"S{n}_qa.json").read_text(encoding="utf-8"))
report = engine.with_origin(report, build / f"S{n}_work", work / "in" / f"S{n}.mp3", work / "stems" / f"S{n}")
grid = tempo_grid.of_report(report)
made = np.load(work / "remade" / f"S{n}_{which}.npz")
whole = np.array(plain.decode(glob.glob(str(build / "*.mp3"))[0], trimmed=True), np.float32)
# the file's bar 9 is the song's bar ``entry_bar`` + 1
bar_s = 4 * 60.0 / float(made["bpm"])
a = int(round(grid.time_of(8) * plain.RATE))
b = int(round((int(made["beat0"]) / int(made["rate"]) + int(report["entry_bar"]) * bar_s) * plain.RATE))
long = min(len(whole) - a, len(made["mix"]) - b)
whole[a:a + long] = made["mix"][b:b + long].mean(axis=1) if whole.ndim == 1 else made["mix"][b:b + long]
path = work / "remade" / f"S{n}_{which}_in_file.wav"
sf.write(path, whole, plain.RATE, subtype="FLOAT")
for line in sheet._against_source(report, str(path), grid)[0]:
    if line.name in ("kicks", "low_sixteenths"):
        print(n, which, line.name, line.state, line.value, line.says[:300], flush=True)
