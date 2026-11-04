"""Calibrate ``ears.stemcheck`` on the bench's truth stems: truth must pass, known leakage at
measured levels must read back at that level, known artefacts must be flagged.

    python tools/qa/stembench/calibrate.py BENCH_DIR [--json results.json] [--songs 4]
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench as B  # noqa: E402

from djai.lean.ears import stemcheck as C  # noqa: E402

LEVELS = (-45, -35, -30, -25, -20)


def conditions(song: dict):
    st, mix = song["stems"], song["mix"]
    yield "truth", st, mix
    yield "truth no-asr", st, mix
    yield "leak vocals>drums -30 no-asr", B.inject(st, "vocals", "drums", -30), mix
    yield "leak drums>vocals -25 no-asr", B.inject(st, "drums", "vocals", -25), mix
    for src, dst in (("vocals", "drums"), ("melody", "drums"), ("vocals", "melody"), ("drums", "melody"),
                     ("drums", "vocals"), ("melody", "vocals")):
        for lv in LEVELS:
            yield f"leak {src}>{dst} {lv}", B.inject(st, src, dst, lv), mix
    for lv in (-40, -30, -25, -20):
        yield f"scrambled vocals>drums {lv}", B.inject(st, "vocals", "drums", lv, scramble=True), mix
    for lk in (0.0, 0.01, 0.03, 0.1, 0.2):
        yield f"mask leak {lk}", B.mask_separator(st, mix, lk), mix
    yield "mask 2048", B.mask_separator(st, mix, 0.0, 2048), mix
    yield "mask 8192", B.mask_separator(st, mix, 0.0, 8192), mix
    for lag in (22, 44, 220, 1105):
        yield f"lag vocals {lag}", {**st, "vocals": np.roll(st["vocals"], lag, axis=0)}, mix
    yield "lag all 1105", {k: np.roll(v, 1105, axis=0) for k, v in st.items()}, mix
    for g in (-20, -10, -3):                                 # the melody's share is lost from the sum
        yield f"sum lost melody x{g}dB", {**st, "melody": st["melody"] * 10 ** (g / 20)}, mix
    yield "musical noise vocals", {**st, "vocals": B.musical_noise(st["vocals"])}, mix
    yield "musical noise vocals heavy", {**st, "vocals": B.musical_noise(st["vocals"], 0.85, floor_db=-20)}, mix
    yield "chopped 0.25", {**st, "drums": B.chop_hits(st["drums"], 0.25)}, mix
    yield "chopped 0.75", {**st, "drums": B.chop_hits(st["drums"], 0.75)}, mix
    yield "pre-echo 8192", {**st, "drums": B.pre_echo(st["drums"])}, mix
    yield "pre-echo 2048", {**st, "drums": B.pre_echo(st["drums"], 2048)}, mix
    yield "gated vocals", {**st, "vocals": B.gate(st["vocals"])}, mix
    yield "gated melody", {**st, "melody": B.gate(st["melody"], -8.0)}, mix


def row(nums, rep):
    lk = nums["leak"]
    return {
        "verdict": rep["verdict"], "score": rep["score"], "codes": sorted({f["code"] for f in rep["findings"]}),
        "worst": rep["findings"][0]["code"] if rep["findings"] else None,
        "sum": nums["sum"]["residual_db"], "lag": nums["alignment"]["sum_lag"], "lag_v": nums["alignment"]["stem_lag"]["vocals"],
        **{k: v["re_stem_db"] for k, v in lk.items()},
        "ridge_vd": nums["ridge"]["vocals_in_drums"]["contrast_db"], "ridge_vm": nums["ridge"]["vocals_in_melody"]["contrast_db"],
        "sust": nums["drums_tonal"]["sustained_db"], "gap_ton": nums["drums_tonal"]["gap_tonal_db"],
        "suvu": nums["drums_sung_vs_unsung"]["delta_db"], "m_hit": nums["melody_hit_db"], "v_hit": nums["vocal_hit_db"],
        "floor": nums["vocal_floor"]["floor_db"], "chop": nums["chopped"]["share"],
        "pre": nums["pre_echo"]["rise_db"], "pre_m": nums["pre_echo"]["mix_rise_db"],
        "gate_v": nums["gating"]["vocals"]["steps_per_min"], "gate_m": nums["gating"]["melody"]["steps_per_min"],
        "gap_voice": nums["drums_tonal"]["gap_voice_band_db"], "mn_v": nums["musical_noise"]["vocals"]["spottiness_db"],
        "mn_m": nums["musical_noise"]["melody"]["spottiness_db"], "mn_x": nums["musical_noise"]["mix"]["spottiness_db"],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("bench")
    ap.add_argument("--json")
    ap.add_argument("--songs", type=int, default=4)
    ap.add_argument("--only", default="", help="substring filter on condition names")
    a = ap.parse_args()
    out = {}
    for i in range(a.songs):
        song = B.load_song(Path(a.bench) / f"song{i}")
        for name, st, mix in conditions(song):
            if a.only and a.only not in name:
                continue
            t0 = time.time()
            words = None if name.endswith("no-asr") else song["words"]
            nums = C.measure(mix, st["drums"], st["vocals"], st["melody"], song["rate"], words)
            rep = C.report_of(nums)
            r = row(rep["numbers"], rep)
            r.update(B.score(song["stems"], st))
            out.setdefault(name, {})[f"song{i}"] = r
            print(f"song{i} {name:32s} {rep['verdict']:6s} {rep['score']:4} {time.time() - t0:4.1f}s {r['codes']}", flush=True)
            if a.json:
                Path(a.json).write_text(json.dumps(out, indent=0))


if __name__ == "__main__":
    main()
