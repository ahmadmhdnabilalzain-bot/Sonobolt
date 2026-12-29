"""Each song remade as booth/deck.py does; its own kicks against the remade grid, and the source against the analysis
grid. Songs by number.

    PYTHONPATH=src:. python tools/analysis/booth_grid.py WORK/private 30 26 ...
"""
import json, sys
from pathlib import Path
import numpy as np
from djai.lean import audio_io, grid_view, groove_build, one_tempo
from djai.lean.analyze import SAMPLE_RATE
from djai.lean.booth import kicks as booth_kicks
from djai.lean.grid import estimate_beats
from djai.lean.upgrade import _stem_paths, read_v1
P = Path(sys.argv.pop(1))                  # WORK/private, as tools/analysis/grid_drums.py
got = {}
orig = one_tempo.render
def spy(arrays, out_t, beat_t, rate, straight):
    got.update(out_t=np.array(out_t), beat_t=np.array(beat_t), straight=bool(straight))
    return orig(arrays, out_t, beat_t, rate, straight)
one_tempo.render = spy

def figures(k, beats, bpb=4):
    b = np.asarray(beats, float)
    j = np.clip(np.searchsorted(b, k), 1, len(b) - 1)
    j = np.where(np.abs(k - b[j - 1]) <= np.abs(k - b[j]), j - 1, j)
    d = (k - b[j]) * 1000
    on = np.abs(d) <= 0.12 * np.median(np.diff(b)) * 1000
    d, j = d[on], j[on]
    if len(d) < 16:
        return {"n": int(len(d))}
    med = float(np.median(d))
    out = {"n": int(len(d)), "share": round(float(on.mean()), 2), "med": round(med, 1), "p90": round(float(np.percentile(np.abs(d), 90)), 1)}
    for bars in (8, 16, 32):
        block = j // (bars * bpb)
        m = [(float(np.median(d[block == x])), int(x)) for x in np.unique(block) if (block == x).sum() >= 4]
        if m:
            worst = max(m, key=lambda v: abs(v[0] - med))
            out[f"d{bars}"] = (round(worst[0] - med, 1), int(worst[1] * bars))     # worst block against the song, from bar
    return out

def source_kicks(n):
    t = P / "tracks" / n
    return grid_view.hit_times(audio_io.load(_stem_paths(read_v1(t), t)["drums"]), SAMPLE_RATE)[0]

out = json.loads((P / "remade.json").read_text()) if (P / "remade.json").exists() else {}
for n in sys.argv[1:]:
    if n in out: continue
    d = P / n
    files = groove_build.find_stems(d) or {"drums": d / "drums.flac", "bass": d / "bass.flac", "other": d / "melody.flac", "vocals": d / "vocals.flac"}
    mix, stems = groove_build.load_audio(d / "song.mp3", files)
    stems = groove_build.level_stems(mix, stems, [], [])
    times, downs = estimate_beats(str(d / "song.mp3"))
    song = one_tempo.remake(mix, stems, times, downs, SAMPLE_RATE)
    drums = song.stems["drums"]
    beat = 60.0 / song.bpm
    grid = np.arange(song.beat0 / song.rate % beat, len(drums) / song.rate, beat)
    mine = grid_view.hit_times(drums, song.rate)[0]
    theirs = booth_kicks.times(drums.mean(axis=1), song.rate) / song.rate
    np.savez_compressed(P / "remade" / f"{n}.npz", drums=(np.clip(drums, -1, 1) * 32767).astype(np.int16), out_t=got["out_t"], beat_t=got["beat_t"], bpm=song.bpm, beat0=song.beat0, rate=song.rate)
    a = json.loads((P / "tracks" / n / "analysis_v2.json").read_text())["grid"]
    r = song.report
    out[n] = {"bpm": song.bpm, "straight": got["straight"], "confidence": r.get("confidence"), "reasons": r.get("reasons"),
              "native": r.get("native_bpm"), "drift_corr": (r.get("drift_correction") or {}).get("applied"),
              "remade": figures(mine, grid), "remade_boothkicks": figures(theirs, grid), "source": figures(source_kicks(n), a["beats"])}
    (P / "remade.json").write_text(json.dumps(out))
    print(n, json.dumps({k: v for k, v in out[n].items() if k != "reasons"}), flush=True)
