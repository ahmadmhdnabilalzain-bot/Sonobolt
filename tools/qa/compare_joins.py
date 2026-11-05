"""Per-join table of two renders: technique, critic rating, and the study's measures from each deck's own signal.

    python tools/qa/compare_joins.py OUT_OLD OUT_NEW

Exit bass: both decks below 150 Hz in the last 2 bars before the handover, dB against the outgoing deck's p90 bar (the study
read a bass stem off the whole mix, so the next song's bass counts). Deck exit: the outgoing deck alone. Entry bass: the
incoming deck below 150 Hz in the first 2 bars after the zone, dB against its own p90 bar. Below 150 Hz means kicks count:
compare with the study's stem figures only roughly. Zone spread: p90 - p10 of the overlap bars across joins. Numbers only:
nobody listened to any of this.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfiltfilt

SR_DECIMATE = 8      # 44.1 kHz / 8 is plenty under 150 Hz
COMPLAINT_CODES = ("landing_dip", "handover_swell", "seam_level_step", "fx_burst_loud", "fx_dominant", "bed_drums_unclean", "width_jump",
                   "bridge_foreign_kit", "bridge_riff_clash", "beat_jump_at_cut")


def _deck(out: Path, sp: dict) -> np.ndarray:
    return np.load(out / sp["track"], mmap_mode="r")


def _low_bars(x: np.ndarray, off: int, edges: np.ndarray, rate: int) -> np.ndarray:
    """dB per bar of the deck below 150 Hz; edges in output frames."""
    lo = sosfiltfilt(butter(4, 150.0, "low", fs=rate, output="sos"), np.asarray(x, np.float64))
    out = []
    for a, b in zip(edges, edges[1:]):
        s = lo[max(0, a - off):max(0, b - off)]      # a few frames of a deck aligned early are not a bar of it
        out.append(10 * np.log10(np.sum(s ** 2) / max(1, b - a) + 1e-12))
    return np.array(out)


def rows(out: Path) -> list[dict]:
    rep = json.loads((out / "mix_report.json").read_text(encoding="utf-8"))
    crit = json.loads((out / "critique.json").read_text(encoding="utf-8")) if (out / "critique.json").exists() else {}
    spans = json.loads((out / "deck_spans.json").read_text(encoding="utf-8"))
    rate = int(spans["rate"])
    bounds = (np.asarray(rep["bar_bounds_s"]) * rate).astype(np.int64)
    judged = {j["name"]: j for j in (crit.get("transitions") or {}).get("joins") or []}
    ex = {e["deck"]: e for e in rep["events"] if e.get("event") == "exit_after_chorus2"}
    tech = rep.get("transitions") or []
    names = rep.get("join_techniques") or [t.get("technique", t["transition"]) for t in tech]
    res = []
    sp = spans["decks"]
    for k, t in enumerate(tech):
        a, b = sp[k], sp[k + 1]
        h = float(ex[a["name"]]["output_s"])
        z0 = float(ex[a["name"]]["overlap_start_s"])
        gh = int(np.searchsorted(bounds, h * rate - 200))
        xa, xb = _deck(out, a), _deck(out, b)
        la = _low_bars(xa, a["offset_frames"], bounds[max(0, gh - 24):gh + 1], rate)
        lb = _low_bars(xb, b["offset_frames"], bounds[gh:gh + 25], rate)
        ref_a, ref_b = np.nanpercentile(la, 90), np.nanpercentile(lb, 90)
        under = _low_bars(xb, b["offset_frames"], bounds[max(0, gh - 2):gh + 1], rate)     # the next song under the last 2 bars
        both = 10 * np.log10(np.mean(10 ** (la[-2:] / 10)) + np.mean(10 ** (np.nan_to_num(under, nan=-120.0) / 10)))
        j = judged.get(f"{a['name']} -> {b['name']}", {})
        finds = [f for f in crit.get("findings") or [] if f.get("code") in COMPLAINT_CODES and f.get("time_s") is not None
                 and h - 30 <= f["time_s"] <= h + 40]
        res.append({"join": f"{a['name']}>{b['name']}", "technique": names[k], "rating": j.get("rating"),
                    "exit_bass_db": round(float(both - ref_a), 1), "deck_exit_db": round(float(np.nanmean(la[-2:]) - ref_a), 1), "entry_bass_db": round(float(np.nanmean(lb[:2]) - ref_b), 1),
                    "zone_bars": round((h - z0) / max(1e-6, (bounds[gh] - bounds[gh - 1]) / rate)),
                    "dims": {k2: v["rating"] for k2, v in (j.get("dimensions") or {}).items() if v.get("rating") is not None},
                    "findings": sorted({f["code"] for f in finds})})
    return res


def main() -> None:
    old, new = (rows(Path(p)) for p in sys.argv[1:3])
    print("join | old technique rating exit entry | new technique rating exit entry zone | critic faults old -> new")
    for a, b in zip(old, new):
        print(f"{b['join']} | {a['technique']} {a['rating']} {a['exit_bass_db']} {a['entry_bass_db']} | {b['technique']} {b['rating']} "
              f"{b['exit_bass_db']} {b['entry_bass_db']} {b['zone_bars']} | {','.join(a['findings']) or '-'} -> {','.join(b['findings']) or '-'}")
    for name, r in (("old", old), ("new", new)):
        z = np.array([x["zone_bars"] for x in r], float)
        cuts = float(np.mean(z == 0))
        fams = {}
        for x in r:
            fams[x["technique"]] = fams.get(x["technique"], 0) + 1
        print(f"{name}: zone spread {np.percentile(z, 90) - np.percentile(z, 10):.1f} bars, cut share {100 * cuts:.0f} %, "
              f"largest family {100 * max(fams.values()) / len(r):.0f} %, exit bass median {np.median([x['exit_bass_db'] for x in r]):.1f}, "
              f"entry bass median {np.median([x['entry_bass_db'] for x in r]):.1f}, worst join {min((x['rating'] or 0) for x in r)}")


if __name__ == "__main__":
    main()
