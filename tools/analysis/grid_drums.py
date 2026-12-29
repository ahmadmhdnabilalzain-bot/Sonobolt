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
from djai.lean.analysis import beat_grid as BG
from djai.lean.analyze import SAMPLE_RATE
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
    """Hits within ``ON`` of a beat of ``beats``: signed median, p90, shares within 10 and 20 ms, end drift (ms)."""
    b = np.asarray(beats, float)
    if len(b) < 2 or not len(times):
        return None
    j = np.clip(np.searchsorted(b, times), 1, len(b) - 1)
    near = np.where(np.abs(times - b[j - 1]) <= np.abs(times - b[j]), j - 1, j)
    d = times - b[near]
    on = np.abs(d) <= ON * np.median(np.diff(b))
    out = {"n": int(on.sum()), "share": round(float(on.mean()), 2)}
    if on.sum() < 16:
        return out
    a = np.abs(d[on])
    quarter = (times[on][-1] - times[on][0]) / 4
    first, last = d[on][times[on] <= times[on][0] + quarter], d[on][times[on] >= times[on][-1] - quarter]
    out.update(med=round(float(np.median(d[on]) * 1000), 1), p90=round(float(np.percentile(a, 90) * 1000), 1),
               w10=round(float((a <= 0.010).mean()), 3), w20=round(float((a <= 0.020).mean()), 3),
               drift=round(float((np.median(last) - np.median(first)) * 1000), 1) if min(len(first), len(last)) >= 4 else None)
    return out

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
    # the grid without the round-tempo rule (the same as the old rule's where that rule never acted)
    plain = next((f for f in (t / "before_v2.json", t / "oldrule_v2.json") if f.exists()), None)
    if plain:
        grids["no_rule"] = json.loads(plain.read_text())["grid"]["beats"]
    if (t / "oldrule_v2.json").exists():
        grids["old_rule"] = json.loads((t / "oldrule_v2.json").read_text())["grid"]["beats"]
    if (t / "guard_v2.json").exists():                 # the grid before curves had to earn their place
        grids["previous"] = json.loads((t / "guard_v2.json").read_text())["grid"]["beats"]
    record = json.loads((t / "analysis_v2.json").read_text())
    vote = record["grid_v2"]["phase_vote"]
    out[n] = {"bpm": {"ours": round(ours["bpm"], 3), "mixxx": round(m["bpm"], 3)},
              "bar1": {"verdict": vote["verdict"], "margin": vote["margin"],
                       "low_sections": sum(x["low_margin"] or x["differs"] for x in vote["sections"])},
              **{name: {k: against(v, b) for k, v in h.items()} for name, b in grids.items()}}
    print(n, json.dumps(out[n]), flush=True)
(S / "gridwork/real_measure.json").write_text(json.dumps(out))
