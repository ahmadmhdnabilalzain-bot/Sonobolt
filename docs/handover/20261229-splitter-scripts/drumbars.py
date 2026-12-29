"""Drum-part level per bar of the song part against the middle bar, by the check's own walk. Numbers only."""
import sys, tempfile
import numpy as np
from djai.lean.song_check import sheet, plain, __main__ as cli
S = "/tmp/claude-0/s/838170113327/scratchpad/liwa"
real = sheet._drums_play; got = {}
def grab(drums, walk):
    got.update(drums=drums, walk=walk); return real(drums, walk)
sheet._drums_play = grab
for n, d in (("111", "ROUND24/111/build"), ("97", "OUT20/97"), ("69", "ROUND23/69/build"), ("113", "OUT20/113")):
    got.clear(); sys.argv = ["song_check", f"{S}/{d}", "--out", tempfile.mkdtemp(dir=S), "--no-tracker"]
    try: cli.main()
    except SystemExit: pass
    D, W = got["drums"], got["walk"]
    lv = np.array([10 * np.log10(np.mean(np.square(D[max(int(t * plain.RATE), 0):max(int((t + l) * plain.RATE), 1)], dtype=np.float64)) + 1e-12) for _, t, l, _ in W]); rel = lv - np.median(lv)
    near = sorted(((round(float(v), 1), 9 + k) for k, v in enumerate(rel) if -25 <= v <= -4), reverse=True)
    print(f"DRUMS {n}: {len(rel)} bars from 9 | above -4 dB: {int((rel > -4).sum())} | under -25 dB: {int((rel < -25).sum())} | between, as (dB, bar): {near}")
