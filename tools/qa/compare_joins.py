"""Per-join table of two renders from their critiques: technique, rating, and the study's measures as the critic read them.

    python tools/qa/compare_joins.py OUT_OLD OUT_NEW

Both folders need a ``critique.json`` from the same critic, or the two columns are not comparable. Exit and entry low end:
the mix below 150 Hz, dB against its p90 bar (``ears.transition_judge.measure_study``), so kicks count and the next song's
bass counts at the exit. Zone spread: p90 - p10 of the zone bars across joins, cut share: joins with nothing overlapping.
Numbers only: nobody listened to any of this.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

FAULTS = ("landing_dip", "handover_swell", "seam_level_step", "fx_burst_loud", "fx_dominant", "bed_drums_unclean", "width_jump",
          "bridge_foreign_kit", "bridge_riff_clash", "instrumental_on_instrumental", "beat_jump_at_cut")


def rows(out: Path) -> list[dict]:
    rep = json.loads((out / "mix_report.json").read_text(encoding="utf-8"))
    crit = json.loads((out / "critique.json").read_text(encoding="utf-8"))
    joins = (crit.get("transitions") or {}).get("joins") or []
    names = rep.get("join_techniques") or [t["transition"] for t in rep.get("transitions") or []]
    res = []
    for k, j in enumerate(joins):
        st = j.get("study") or {}
        finds = [f for f in crit.get("findings") or [] if f.get("code") in FAULTS and f.get("time_s") is not None
                 and abs(f["time_s"] - j["time_s"]) < 25]
        res.append({"join": f"{j['out']}>{j['in']}", "technique": names[k] if k < len(names) else j["kind"], "rating": j["rating"],
                    "bars": j["bars"], "exit": st.get("exit_low_end_db"), "entry": st.get("entry_low_end_db"), "zone": st.get("zone_bars"),
                    "both_bass": st.get("both_bass_bars"), "kick_gap": st.get("kick_gap_bars"), "instr": (j.get("instrumental") or {}).get("bars"),
                    "findings": sorted({f["code"] for f in finds})})
    return res


def main() -> None:
    old, new = (rows(Path(p)) for p in sys.argv[1:3])
    print("join | old: technique rating exit entry | new: technique rating exit entry zone both_bass kick_gap instrumental | faults old -> new")
    for a, b in zip(old, new):
        print(f"{b['join']} | {a['technique']} {a['rating']} {a['exit']} {a['entry']} | {b['technique']} {b['rating']} {b['exit']} {b['entry']} "
              f"{b['zone']} {b['both_bass']} {b['kick_gap']} {b['instr']} | {','.join(a['findings']) or '-'} -> {','.join(b['findings']) or '-'}")
    for name, r in (("old", old), ("new", new)):
        z = np.array([x["bars"] for x in r], float)
        fams = {}
        for x in r:
            fams[x["technique"]] = fams.get(x["technique"], 0) + 1
        vals = {k: [x[k] for x in r if x[k] is not None] for k in ("exit", "entry")}
        print(f"{name}: zone spread {np.percentile(z, 90) - np.percentile(z, 10):.1f} bars, cut share {100 * float(np.mean(z == 0)):.0f} %, largest family "
              f"{100 * max(fams.values()) / len(r):.0f} %, exit low end median {np.median(vals['exit']):.1f}, entry median {np.median(vals['entry']):.1f}, "
              f"worst join {min(x['rating'] for x in r)}")


if __name__ == "__main__":
    main()
