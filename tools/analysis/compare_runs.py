"""Put two scoreboard runs side by side and list the songs that got worse.

    python -m tools.analysis.compare_runs OLD/scoreboard.json NEW/scoreboard.json [--old-name A --new-name B]

Both runs must cover the same songs; scoring is whatever produced the two files. Prints markdown: the values for all
songs, the held-out songs and each dataset as "old -> new", then every song with a metric that got worse by at least the
margin in ``MARGINS`` (tune and held-out marked). The margins only decide what is listed; they accept or reject nothing.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import scoring as S

ENGINE = "engine"
LOWER_IS_BETTER = frozenset({"tempo_half_double", "grid_offset_ms", "grid_drift_ms", "vocal_false_s"})
# metric -> smallest change for one song that is listed: 0.02 for rates (scores of 0..1), milliseconds, seconds
MARGINS = {name: {"rate": 0.02, "ms": 3.0, "sec": 1.0}[kind] for name, (_, kind) in S.METRICS.items()}


def loss(metric: str, old: float, new: float) -> float:
    """How much worse ``new`` is than ``old`` (positive = worse). Offsets and drifts are compared by size."""
    if S.METRICS[metric][1] == "ms":
        old, new = abs(old), abs(new)
    return new - old if metric in LOWER_IS_BETTER else old - new


def worse(old: list[dict], new: list[dict]) -> list[dict]:
    """One entry per song and metric that lost at least its margin, or lost its value altogether."""
    before = {(s["dataset"], s["id"]): s for s in old}
    after = {(s["dataset"], s["id"]): s for s in new}
    if before.keys() != after.keys():
        raise ValueError(f"the runs cover different songs: {sorted(before.keys() ^ after.keys())[:5]}")
    out = []
    for key in sorted(before):
        a, b = before[key]["scores"], after[key]["scores"]
        for metric in S.METRICS:
            x, y = a.get(metric), b.get(metric)
            if x is None:
                continue
            if y is None or loss(metric, x, y) >= MARGINS[metric] - 1e-9:
                out.append({"dataset": key[0], "id": key[1], "split": before[key]["split"],
                            "metric": metric, "old": x, "new": y})
    return out


def _value(metric: str, value: float | None) -> str:
    if value is None:
        return "–"
    kind = S.METRICS[metric][1]
    return f"{100 * value:.1f}" if kind == "rate" else f"{value:.1f}"


def side_by_side(old: dict, new: dict, old_name: str, new_name: str) -> str:
    a, b = old["programs"][ENGINE], new["programs"][ENGINE]
    cols = ["all", "split:heldout", *sorted({s["dataset"] for s in b["songs"]})]
    lines = [f"Each cell is `{old_name} -> {new_name}` (songs counted). Rates are in percent.", "",
             "| metric | " + " | ".join(c.replace("split:", "") for c in cols) + " |", "|" + "---|" * (len(cols) + 1)]
    for metric, (label, _) in S.METRICS.items():
        cells = []
        for c in cols:
            x, y = (p["groups"].get(c, {}).get("metrics", {}).get(metric) for p in (a, b))
            if not (x and y) or (x["value"] is None and y["value"] is None):
                cells.append("–")
            else:
                cells.append(f"{_value(metric, x['value'])} -> {_value(metric, y['value'])} ({y['n']})")
        lines.append(f"| {label} | " + " | ".join(cells) + " |")
    rows = worse(a["songs"], b["songs"])
    songs = {(r["dataset"], r["id"]) for r in rows}
    lines += ["", f"### Songs that got worse on at least one metric ({len(songs)} of {len(b['songs'])})", "",
              "Listed from " + ", ".join(f"{S.METRICS[m][0]}: {MARGINS[m]:g}" for m in ("beat_f70", "grid_offset_ms",
                                                                                       "vocal_false_s"))
              + " (same margins for metrics of the same kind).", "",
              "| song | split | metric | old | new |", "|---|---|---|---|---|"]
    lines += [f"| {r['dataset']}/{r['id']} | {r['split']} | {S.METRICS[r['metric']][0]} | "
              f"{_value(r['metric'], r['old'])} | {_value(r['metric'], r['new'])} |" for r in rows]
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("old", type=Path)
    ap.add_argument("new", type=Path)
    ap.add_argument("--old-name", default="old")
    ap.add_argument("--new-name", default="new")
    args = ap.parse_args(argv)
    old, new = (json.loads(p.read_text(encoding="utf-8")) for p in (args.old, args.new))
    sys.stdout.write(side_by_side(old, new, args.old_name, args.new_name))
    return 0


if __name__ == "__main__":
    sys.exit(main())
