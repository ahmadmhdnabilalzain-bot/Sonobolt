"""Calibration against real DJ feedback (``calibration.json``).

``check(report, "set28c")`` -> for each complaint the DJ made about that set:
caught (>= ``min_count`` findings of its codes, at its seam/deck if given, with
severity x confidence >= ``report_min``), blocking (one >= ``block_min``, i.e.
it alone keeps the verdict from "pass") and the best matching finding. Misses
say which listener complaints the ears cannot yet hear. A set's ``controls`` are joins the
listener called fine: a finding of their codes there is a false alarm (``false_alarms``).
A set's ``join_ratings`` say how low a join he rejected must rate (``join_ratings`` in the result).

CLI: ``python -m djai.lean.ears.calibration SET [--report critique.json]``
(without ``--report`` the set's ``out_dir`` is critiqued, not written).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

PATH = Path(__file__).with_name("calibration.json")


def load(path: str | Path | None = None) -> dict:
    return json.loads(Path(path or PATH).read_text())


def _eff(f: dict) -> float:
    c = f.get("confidence")
    return float(f["severity"]) * (1.0 if c is None else float(c))


def _matches(f: dict, c: dict) -> bool:
    if f["code"] not in c["codes"]:
        return False
    w = f.get("where") or {}
    if c.get("seam") and not (w.get("out") == c["seam"]["out"] and w.get("in") == c["seam"]["in"]):
        return False
    if c.get("deck") and w.get("deck") != c["deck"]:
        return False
    return True


def check(report: dict, set_name: str, cal: dict | None = None) -> dict:
    cal = cal or load()
    s = cal["sets"][set_name]
    lo, hi = float(cal.get("report_min", 0.2)), float(cal.get("block_min", 0.5))
    res = []
    for c in s["complaints"]:
        m = sorted((f for f in report.get("findings", []) if _matches(f, c)), key=lambda f: -_eff(f))
        rep = [f for f in m if _eff(f) >= lo]
        best = m[0] if m else None
        res.append({"id": c["id"], "complaint": c["text"], "caught": len(rep) >= int(c.get("min_count", 1)),
                    "blocking": bool(best and _eff(best) >= hi), "matches": len(rep), "candidates": len(m),
                    "best": ({"code": best["code"], "timestamp": best.get("timestamp"),
                              "severity": best["severity"], "confidence": best.get("confidence"),
                              "effective": round(_eff(best), 3), "title": best["title"]} if best else None)})
    false_alarms = [c["id"] for c in s.get("controls", [])
                    if any(_matches(f, c) and _eff(f) >= lo for f in report.get("findings", []))]
    joins = (report.get("transitions") or {}).get("joins") or []
    ratings = []
    for e in s.get("join_ratings", []):
        j = next((j for j in joins if j.get("out") == e["out"] and j.get("in") == e["in"]), None)
        ratings.append({"id": e["id"], "rating": j["rating"] if j else None, "below": e["below"],
                        "met": bool(j and j["rating"] < float(e["below"]))})
    return {"set": set_name, "results": res, "caught": sum(r["caught"] for r in res),
            "blocking": sum(r["blocking"] for r in res), "complaints": len(res),
            "missed": [r["id"] for r in res if not r["caught"]], "false_alarms": false_alarms, "join_ratings": ratings}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m djai.lean.ears.calibration")
    ap.add_argument("set")
    ap.add_argument("--report", help="critique.json to check (default: critique the set's out_dir)")
    a = ap.parse_args(argv)
    cal = load()
    if a.report:
        rep = json.loads(Path(a.report).read_text())
    else:
        from .report import critique
        s = cal["sets"][a.set]
        rep = critique(s["out_dir"], work_dirs=s.get("work_dirs"), write=False)
    r = check(rep, a.set, cal)
    for x in r["results"]:
        b = x["best"] or {}
        print(f"{'CAUGHT' if x['caught'] else 'MISSED':<7}{' BLOCKS' if x['blocking'] else '       '} "
              f"{x['id']:<24} {x['matches']:>3} x  best {b.get('code')} {b.get('timestamp')} eff {b.get('effective')}")
    print(f"{r['caught']}/{r['complaints']} caught, {r['blocking']} blocking; missed: {r['missed']}; "
          f"false alarms: {r['false_alarms']}")
    for x in r["join_ratings"]:
        print(f"{'MET' if x['met'] else 'NOT MET':<8}{x['id']}: rated {x['rating']}, must be under {x['below']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
