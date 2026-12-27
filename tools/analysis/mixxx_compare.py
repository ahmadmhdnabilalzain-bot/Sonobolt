"""Mixxx against the engine's stem-free stages (tempo, beats, bar 1, key) on the same files, scored by scoring.py.

    PYTHONPATH=src:. python -m tools.analysis.mixxx_compare WORK

WORK/data: a case set (prepare_data.py, synth_hard.py). WORK/mx/settings/mixxxdb.sqlite: Mixxx's library after
"Analyze" on copies of the same audio named <dataset>--<file>. Writes WORK/cmpwork/compare.json and prints the table.
Method and limits: docs/analysis/measurements/mixxx.md.
"""
import glob, json, sqlite3, struct, sys
from pathlib import Path
import numpy as np
from tools.analysis import scoring as S
from djai.lean import audio_io, setplan
from djai.lean.analyze import choose_tempo_level, SAMPLE_RATE
from djai.lean.grid import build_grid, estimate_beats


def varint(b, i):
    n = s = 0
    while True:
        c = b[i]; i += 1; n |= (c & 127) << s; s += 7
        if c < 128: return n, i

def fields(b):
    i = 0
    while i < len(b):
        t, i = varint(b, i)
        w = t & 7
        if w == 0: v, i = varint(b, i)
        elif w == 1: v, i = b[i:i+8], i + 8
        elif w == 2:
            n, i = varint(b, i); v, i = b[i:i+n], i + n
        else: v, i = b[i:i+4], i + 4
        yield t >> 3, v

def mixxx_rows(db):
    q = ("select l.location, x.bpm, x.key, x.beats, x.beats_version, x.samplerate from library x "
         "join track_locations l on l.id = x.location")
    return {Path(r[0]).name: r[1:] for r in sqlite3.connect(db).execute(q)}

def mixxx_pred(row, duration):
    bpm, key, blob, version, rate = row
    if version.startswith("BeatGrid"):
        f = dict(fields(blob))
        tempo = struct.unpack("<d", dict(fields(f[1]))[1])[0]
        first = dict(fields(f[2])).get(1, 0) / rate
        step = 60.0 / tempo
        beats = list(np.arange(first % step, duration, step))
    else:
        beats = [dict(fields(v)).get(1, 0) / rate for k, v in fields(blob) if k == 1]
    k = key.replace("♯", "#").replace("♭", "b")
    k = (k[:-1] + " minor") if k.endswith("m") else (k + " major")
    return {"bpm": bpm, "beats": beats, "key": k}

def engine_pred(path, duration):
    mix = audio_io.load(path)
    b, d = estimate_beats(str(path))
    raw = choose_tempo_level({"beats": b.tolist(), "downbeats": d.tolist()}, mix, SAMPLE_RATE)
    try:
        g = build_grid(np.array(raw["beats"]), np.array(raw["downbeats"]), duration, min_bar_s=raw["tempo_level"]["min_bar_s"])
        idx = g.downbeat_index if g.downbeat_index is not None else range(g.bar_beat_index, len(g.beats), g.beats_per_bar)
        bpm, beats, down = g.bpm, list(map(float, g.beats)), [float(g.beats[i]) for i in idx]
    except ValueError as e:
        print("  grid failed", path.name, e); bpm, beats, down = None, [], []
    est = setplan.estimate_key(mix, SAMPLE_RATE)
    key = est.get("key") or est.get("name")
    if key and " " not in key:
        key = f"{key} {est['mode']}"
    return {"bpm": bpm, "beats": beats, "downbeats": down, "key": key}, est

def main(root: Path):
    DATA = root / "data"
    mx = mixxx_rows(root / "mx/settings/mixxxdb.sqlite")
    rows = {}
    for f in sorted(glob.glob(str(DATA / "cases/*/*.json"))):
        case = json.load(open(f)); path = DATA / case["audio"]; dur = case["duration_s"]
        name = f"{case['dataset']}--{path.name}"
        m = mixxx_pred(mx[name], dur)
        e, est = engine_pred(path, dur)
        if not rows: print("key estimate:", sorted(est), "->", e["key"], "| truth", case.get("key"), "| mixxx", m["key"], flush=True)
        rows[name] = {"dataset": case["dataset"], "split": case["split"],
                      "mixxx": S.score(case, m, {"bpm", "beats", "key"}),
                      "engine": S.score(case, e, {"bpm", "beats", "downbeats", "key"})}
    (root / "cmpwork/compare.json").write_text(json.dumps(rows, indent=1))
    for ds in ("synth_hard", "groove", "all"):
        sel = [r for r in rows.values() if ds in ("all", r["dataset"])]
        for split in (None, "heldout"):
            s = [r for r in sel if split in (None, r["split"])]
            a, b = S.aggregate([r["engine"] for r in s]), S.aggregate([r["mixxx"] for r in s])
            print(f"== {ds} {split or 'all'} ({len(s)} files): metric engine / mixxx (n)")
            for k in a:
                fmt = lambda x: "-" if x is None or x["value"] is None else (f"{x['value']:.1f} ms" if k.endswith("_ms") else f"{100*x['value']:.1f}")
                print(f"  {k:18} {fmt(a[k]):>9} / {fmt(b.get(k)):>9}  ({a[k]['n']})")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
