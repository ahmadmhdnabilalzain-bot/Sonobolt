"""The product's full beat-grid path (analyze -> upgrade_analysis) on synth_hard, against Mixxx.

    PYTHONPATH=src:. python -m tools.analysis.grid_full WORK            # WORK as for mixxx_compare

Our splitter's stems are cached under WORK/results/cache/stems (the figures up to 28 Dec 2026 were made with an
earlier separator's stems); speech recognition is skipped (an empty transcript is given:
words only move bar 1, never the beats). Prints offset, drift and beat F at 20 ms per song and pooled, then a trap
test: every song's detections and drum hits are stretched to a tempo that is not round, and wrong snaps are counted.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np

from djai.lean.analysis import beat_grid as BG
from djai.lean.analyze import analyze, separate
from djai.lean.grid import Grid
from djai.lean.upgrade import upgrade_analysis

from . import scoring as S
from .mixxx_compare import mixxx_pred, mixxx_rows

TRAPS = (0.0, 0.01, 0.02, 0.03, 0.04, 0.05, 0.1, 0.3, 0.5)     # BPM above the song's round tempo
SHOWN = ("grid_offset_ms", "grid_drift_ms", "beat_f20")


def track(case: dict, root: Path) -> Path:
    audio = root / "data" / case["audio"]
    out = root / "gridwork/tracks" / case["id"]
    out.mkdir(parents=True, exist_ok=True)
    if not (out / "asr.json").exists():
        (out / "asr.json").write_text(json.dumps({"words": [], "model": None, "language": None,
                                                  "language_probability": None}))
    if not (out / "analysis.json").exists():
        sha = hashlib.sha256(audio.read_bytes()).hexdigest()
        analyze(audio, out, given_stems=separate(audio, root / "results/cache/stems" / sha))
    upgrade_analysis(out, mix_path=audio, force=True, waveform=False)
    return out


def traps(done: list[tuple[dict, Path]]) -> None:
    for minutes in (None, 3, 4.5, 6):                          # None: the file's own length
        for delta in TRAPS:
            applied = wrong = n = 0
            worst = 0.0
            for case, out in done:
                if not case.get("bpm"):
                    continue
                true = case["bpm"] + delta
                stretch = case["bpm"] / true
                det = np.array(json.loads((out / "beats.json").read_text())["beats"])
                o = json.loads((out / "drum_onsets.json").read_text())
                on, st = np.array(o["times"]), np.array(o["strengths"])
                on = on[st >= np.percentile(st, 50)]
                if minutes:                        # the same song repeated on its own beat, to the wanted length
                    beat = 60.0 / case["bpm"]
                    step = round((det[-1] - det[0] + beat) / beat) * beat
                    reps = int(np.ceil(minutes * 60 / step))
                    det = np.concatenate([det + i * step for i in range(reps)])
                    on = np.concatenate([on + i * step for i in range(reps)])
                    det, on = det[det <= minutes * 60], on[on <= minutes * 60]
                det = np.round(det * stretch / 0.02) * 0.02            # back into tracker frames
                period, _ = BG.fit_line(det, 60 / true)
                grid = Grid(beats=np.arange(det[0], det[-1], period), bar_beat_index=0, beats_per_bar=4,
                            bpm=60 / period, regular=True, drift_s=0.0, duration=float(det[-1] + 0.5))
                new, info = BG.round_tempo(grid, det, onsets=on * stretch)
                n += 1
                applied += info["applied"]
                if info["applied"] and abs(new.bpm - true) > 0.005:
                    wrong += 1
                    worst = max(worst, abs(new.bpm - true) / true * float(det[-1] - det[0]) * 1000)
            print(f"length {minutes or 'own'} min, true = round + {delta:4.2f} BPM: snapped {applied:2d}/{n}, "
                  f"wrong {wrong:2d}, worst end error {worst:4.1f} ms", flush=True)


def main(root: Path) -> None:
    mx = mixxx_rows(root / "mx/settings/mixxxdb.sqlite")
    rows, done = [], []
    for f in sorted((root / "data/cases/synth_hard").glob("*.json")):
        case = json.loads(f.read_text())
        out = track(case, root)
        done.append((case, out))
        g = json.loads((out / "analysis_v2.json").read_text())["grid"]
        ours = S.score(case, {"bpm": g["bpm"], "beats": g["beats"]}, {"bpm", "beats"})
        ref = S.score(case, mixxx_pred(mx[f"synth_hard--{Path(case['audio']).name}"], case["duration_s"]),
                      {"bpm", "beats"})
        rows.append((case["split"], ours, ref))
        print(case["id"], case["split"], " ".join(
            f"{k} {ours[k]:.3f}/{ref[k]:.3f}" for k in SHOWN if ours.get(k) is not None), flush=True)
    for split in ("tune", "heldout", None):
        sel = [(a, b) for s, a, b in rows if split in (None, s)]
        a, b = S.aggregate([x for x, _ in sel]), S.aggregate([y for _, y in sel])
        print(split or "all", len(sel), " | ".join(f"{k} {a[k]['value']:.3f}/{b[k]['value']:.3f}" for k in SHOWN))
    traps(done)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
