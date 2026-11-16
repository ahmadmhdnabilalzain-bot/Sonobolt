"""Calibrate the analyser's SP2 line and SP3's momentary-dip length (src/djai/lean/ears/spectrum.py, DJAI-295).

What the lines must do: a genuinely full mix passes, the v1 bridge the owner heard as a hole fails.

* POSITIVES (must pass): the owner's playlist songs carrying on as themselves. Every song is cut into windows of
  ``REF_S`` (8 s) reference + 8 s after it, every 10 s from 20 s in to 20 s before its end; each window is judged exactly
  as a transition would be (``spectrum.sp2_share``: the largest SP2 line that window still passes; ``spectrum.sp3_dip_s``:
  its longest momentary dip more than 3 LU under its reference). A song's own section changes (a breakdown after a
  chorus) are in there too, so the low tail of the share is not all "full mix": the line is set from a percentile.
* NEGATIVES (must fail): the v1 bridges without scratches (``research/bridge/demos-v1/private/<pair>/bridge_noscratch``),
  judged from their take-over to B's 1, as the bridge judge does.

Line = the ``PCT``-th percentile of the positives' share (choice: 5 %, so 95 % of real windows pass), kept only if it is
over every negative's share by ``MARGIN``; the dip length = the positives' ``DIP_PCT``-th percentile. Writes
``src/djai/lean/ears/spectrum_calibration.json``. Audio never enters Git (DJAI-037): inputs are read from outside it.

  PYTHONPATH=src python tools/qa/spectrum_calibrate.py INPUTS_DIR V1_PRIVATE_DIR [--out src/djai/lean/ears/spectrum_calibration.json]
"""
from __future__ import annotations

import argparse
import datetime
import json
from pathlib import Path

import numpy as np

PCT, DIP_PCT, MARGIN = 5.0, 95.0, 0.05
STEP_S, SPAN_S, EDGE_S = 10.0, 8.0, 20.0


def song_windows(x: np.ndarray, sp) -> list[dict]:
    a = sp.analyse(x)
    dur = len(x) / sp.SR
    rows = []
    t = EDGE_S
    while t + sp.REF_S + SPAN_S <= dur - EDGE_S:
        ref = (a.t >= t) & (a.t < t + sp.REF_S)
        span = (a.t >= t + sp.REF_S) & (a.t <= t + sp.REF_S + SPAN_S)
        s_ref = float(np.median(a.short_lufs[ref]))
        rows.append(dict(t=t, share=sp.sp2_share(a, ref, span), dip_s=sp.sp3_dip_s(a, s_ref, span),
                         drops=sp.sp1_drop_db(a, ref, span),
                         occ_ref=float(np.mean(a.occupancy[ref])),
                         steady=bool(np.all(np.abs(a.short_lufs[span] - s_ref) <= sp.SP3_S_LU))))
        t += STEP_S
    return rows


def main(argv=None) -> dict:
    from djai.lean.audio_io import load
    from djai.lean.ears import spectrum as sp

    ap = argparse.ArgumentParser()
    ap.add_argument("inputs", type=Path, help="folder of the playlist songs (songNN.mp3)")
    ap.add_argument("v1", type=Path, help="v1 demos' private folder: <pair>/bridge_noscratch.mp3 + .json")
    ap.add_argument("--out", type=Path, default=Path(sp.__file__).with_name("spectrum_calibration.json"))
    a = ap.parse_args(argv)
    pos = []
    songs = sorted(a.inputs.glob("song*.mp3"))
    for f in songs:
        for r in song_windows(load(f).astype(np.float64), sp):
            pos.append(dict(r, song=f.stem))
    neg = []
    for pair in sorted(p for p in a.v1.iterdir() if (p / "bridge_noscratch.mp3").exists()):
        meta = json.loads((pair / "bridge_noscratch.json").read_text())
        rep = meta["report"]
        t0, t1 = float(rep["takeover"]["from_s"]), float(rep["times"]["landing"])
        an = sp.analyse(load(pair / "bridge_noscratch.mp3").astype(np.float64))
        ref = (an.t >= t0 - sp.REF_S) & (an.t < t0)
        span = (an.t >= t0) & (an.t <= t1)
        s_ref = float(np.median(an.short_lufs[ref]))
        neg.append(dict(pair=pair.name, share=sp.sp2_share(an, ref, span), dip_s=sp.sp3_dip_s(an, s_ref, span)))
    # a genuinely full mix holds its level: the positives are the windows whose short-term stays within SP3's +-1 LU of
    # their reference (a song's own breakdown or build is not what a bridge must match)
    steady = [r for r in pos if r["steady"]]
    share = np.array([r["share"] for r in steady])
    dips = np.array([r["dip_s"] for r in steady])
    line = float(np.percentile(share, PCT))
    worst_neg = max(r["share"] for r in neg) if neg else 0.0
    ok = line >= worst_neg + MARGIN
    max_dip = float(np.percentile(dips, DIP_PCT))
    drops = {g: np.array([r["drops"][g] for r in steady]) for g in sp.GROUPS}
    out = dict(
        made=datetime.date.today().isoformat(), tool="tools/qa/spectrum_calibrate.py",
        method=f"positives: {len(songs)} playlist songs, {len(steady)} steady windows of {len(pos)} ({sp.REF_S:g} s reference + "
               f"{SPAN_S:g} s after, every {STEP_S:g} s; steady = short-term within +-{sp.SP3_S_LU:g} LU of the reference "
               "throughout); negatives: the v1 bridges (no scratch) from the take-over to B's 1",
        all_windows=dict(sp2_p5=round(float(np.percentile([r["share"] for r in pos], PCT)), 3),
                         sp3_dip_p95_s=round(float(np.percentile([r["dip_s"] for r in pos], DIP_PCT)), 2)),
        limits="steady windows still hold the songs' own sparse bars, so the line is a percentile, not a minimum; two "
               "negatives only; a passing window means the written rule holds, not that it sounds full",
        sp2=dict(line=round(line, 3) if ok else round(worst_neg + MARGIN, 3), percentile=PCT, margin=MARGIN,
                 positives={f"p{p:g}": round(float(np.percentile(share, p)), 3) for p in (1, 5, 10, 25, 50)},
                 positives_failing_at_line=round(float(np.mean(share < (line if ok else worst_neg + MARGIN))), 3),
                 negatives=[dict(pair=r["pair"], share=round(r["share"], 3)) for r in neg],
                 note="share = the largest line a window still passes (spectrum.sp2_share)" + (
                     "" if ok else "; the percentile sat under a negative: the line was raised over it")),
        sp1=dict(line_db={g: round(max(sp.SP1_DB, float(np.percentile(v, DIP_PCT))), 1) for g, v in drops.items()},
                 percentile=DIP_PCT, floor_db=sp.SP1_DB,
                 positives={g: {f"p{p:g}": round(float(np.percentile(v, p)), 1) for p in (50, 90, 95)} for g, v in drops.items()},
                 note="per band group: the deepest drop lasting 1 s (spectrum.sp1_drop_db); line = max(DJAI-295's 6 dB, the "
                      "steady windows' 95th percentile): only the sub (and air when over 6) gets a wider line"),
        sp3_momentary=dict(max_dip_s=round(max_dip, 2), percentile=DIP_PCT,
                           positives={f"p{p:g}": round(float(np.percentile(dips, p)), 2) for p in (50, 90, 95, 99)},
                           negatives=[dict(pair=r["pair"], dip_s=round(r["dip_s"], 2)) for r in neg],
                           note="the longest run of momentary loudness > 3 LU under the reference (spectrum.sp3_dip_s)"),
    )
    a.out.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))
    return out


if __name__ == "__main__":
    main()
