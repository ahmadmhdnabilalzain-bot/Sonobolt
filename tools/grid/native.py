"""Private: by NUMBER, the UNTOUCHED song on its own best straight line: what the drift check reads on drums, beat with
bass, bass and the whole song."""
import sys
import numpy as np, soundfile as sf
from djai.lean import pulse, grid_view, audio_io
from djai.lean.analyze import SAMPLE_RATE as R
P = f"GRID_WORK/private/{sys.argv[1]}/"
load = lambda n: audio_io.load(P + n)
d, b = load("new/drums.flac"), load("new/bass.flac")
found = pulse.read(d, R, b)
beats, downs = pulse.grid(d, R, found.bpm, b)
bpm = 60 / float(beats[1] - beats[0])
print(sys.argv[1], "native bpm", round(bpm, 3), "fifths", found.parts)
for name, x in (("drums", d), ("beat_bass", load("new/beat_bass.flac")), ("bass", b), ("song", load("song.mp3"))):
    m = grid_view.measure(x, bpm=bpm, beat1_s=float(downs[0]), intro_bars=0, drums=x, rate=R)
    w = [(v["bar"] if "bar" in v else i, None if v["offset_ms"] is None else round(v["offset_ms"])) for i, v in enumerate(m["windows"])]
    print(name, "drift ms", m["drift_ms"], "| 16-bar offsets", [o for _, o in w])
