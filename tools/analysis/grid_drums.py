"""Drum hits of each song's drum stem against our beat grid and Mixxx's. Songs are named by number only.

    PYTHONPATH=src:. python tools/analysis/grid_drums.py WORK

WORK/private/tracks/NN: a product work folder per song (analysis_v2.json). WORK/private/mx: Mixxx's library after
"Analyze" on WAV files NN.wav decoded by audio_io.load (so both programs share one timeline; Mixxx's own MP3 decoding
does not). Audio stays outside git. Method and limits: docs/analysis/measurements/mixxx.md.
"""
import json, sys
from pathlib import Path
import numpy as np
from djai.lean import audio_io, grid_view, one_tempo, waveform
from djai.lean.analyze import SAMPLE_RATE, grid_of
from djai.lean.upgrade import _stem_paths, read_v1
S = Path(sys.argv[1]); P = S / "private"
from tools.analysis.mixxx_compare import mixxx_pred, mixxx_rows
mx = mixxx_rows(P / "mx/settings/mixxxdb.sqlite")
ON = 0.12

def hits(drums):
    drums = grid_view._mono(drums, SAMPLE_RATE)
    g = grid_view._Grid(waveform.split_bands(drums, SAMPLE_RATE), SAMPLE_RATE, 120.0, 0.0, len(drums) / SAMPLE_RATE)
    kicks, strong = grid_view._hits(drums, g, SAMPLE_RATE)
    k = np.array([h["time_s"] for h in kicks]); s = np.array([h["time_s"] for h in strong])
    other = s[[not len(k) or np.abs(k - t).min() > 0.04 for t in s]] if len(s) else s
    return {"kick": k, "other": other}

def against(times, beats):
    b = np.asarray(beats, float)
    if len(b) < 2 or not len(times): return None
    j = np.clip(np.searchsorted(b, times), 1, len(b) - 1)
    near = np.where(np.abs(times - b[j - 1]) <= np.abs(times - b[j]), j - 1, j)
    d = times - b[near]; per = np.median(np.diff(b)); on = np.abs(d) <= ON * per
    if on.sum() < 16: return {"n": int(on.sum()), "share": round(float(on.mean()), 2)}
    return {"n": int(on.sum()), "share": round(float(on.mean()), 2),
            "med": round(float(np.median(d[on]) * 1000), 1), "p90": round(float(np.percentile(np.abs(d[on]), 90) * 1000), 1)}

out = {}
for t in sorted((P / "tracks").glob("[0-9][0-9]")):
    n = t.name
    if not (t / "analysis_v2.json").exists() or f"{n}.wav" not in mx or mx[f"{n}.wav"][2] is None: continue
    v1 = read_v1(t)
    drums = audio_io.load(_stem_paths(v1, t)["drums"])
    dur = len(drums) / SAMPLE_RATE
    ours = json.loads((t / "analysis_v2.json").read_text())["grid"]
    m = mixxx_pred(mx[f"{n}.wav"], dur)
    h = hits(drums)
    grids = {"ours": ours["beats"], "mixxx": m["beats"]}
    if (t / "before_v2.json").exists(): grids["before"] = json.loads((t / "before_v2.json").read_text())["grid"]["beats"]
    out[n] = {"bpm": {"ours": round(ours["bpm"], 3), "mixxx": round(m["bpm"], 3)},
              **{name: {k: against(v, b) for k, v in h.items()} for name, b in grids.items()}}
    print(n, json.dumps(out[n]), flush=True)
(S / "gridwork/real_measure.json").write_text(json.dumps(out))
