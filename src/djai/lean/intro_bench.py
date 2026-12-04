"""Real-track runner for the five intro edge cases (INTROS-V2 plan 8.4, PR-0): prints a pass/fail table.

    python -m djai.lean.intro_bench --inputs WORK/inputs [--out WORK/intro-bench] [--cases 1,4] [--fetch]

Songs are named only by their address in ``docs/SETUP.md`` section 6 (release ``djai-private-playlist24-inputs-20261015``,
asset ``NN-<64 hex>.mp3``); ``--inputs`` holds them under that name or the ``NN.mp3`` name SETUP.md tells you to use.
``--fetch`` downloads a missing one with ``gh`` (the owner's login). **Private audio never runs in CI**: the runner
refuses when ``CI`` or ``GITHUB_ACTIONS`` is set. Nothing is written to Git; the table and the QA PNGs go to ``--out``.

What it measures today (existing code only): the tracker's beats, attack-refined (``analysis.attack``), their BPM, the
share with a usable attack and the beat-timing spread about a local line (the ``live_drift`` measure). The criteria of
plan 8.4 that need PR-1 (start class, ``B_groove``, ``has_dj_intro``) print ``needs PR-1``, so the first table is a table
of what cannot be judged yet. Candidates were picked from titles by the plan's author and are unverified: the first
candidate of a case that satisfies its criterion is the pick; with none, the case is synthetic-only.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

from . import SAMPLE_RATE, audio_io
from .analysis import attack, gridaudit
from .intro_qa import GRID_WINDOW_S, KICK_BAND

RELEASE = "djai-private-playlist24-inputs-20261015"
REPO = "ahmadmhdnabilalzain-bot/Sonobolt"
DRIFT_STD_MS = 5.0        # plan 7.1 / T5: a window with beat-timing std at or above this is `live_drift`
DRIFT_WINDOW = 16         # beats per window of the spread measure
MIN_USABLE = 0.90

# case -> candidates (first = pick, then backup), as NN-<sha256 of the asset name>. Titles-based guesses, unverified.
CASES = {
    1: ("clean 4/4 house", ["30-87184f57f336287374289bb6bee725c1fc6ed61547867dbe9e4aabc0e29426fd",
                            "22-931686d67d04e3f60b33bce1e5846f31019aa5e9647a1e6e9d1812a5e36eb37c"]),
    2: ("2-beat vocal pickup", ["16-2c77520cfa5ff937999a81132a90a6b6aadef3d7b54bcd569d3c2b15f354e169",
                                "06-5d31a5ddbff4e4b70b9181941715312f2ed0787b983cc25f5f152468725c1d30"]),
    3: ("15 s skit or pad", ["05-d0a3cd7fc93187991266b6244c0b408fa0444950fd17179f43a9b196f0f7fb23",
                             "27-e050dc7fc9c1764ebe6fd57f6f5b969917bc4d6f5675497ce8a58acc84282e12"]),
    4: ("live funk with drift", ["26-b242b8f98e34edebca73e1b524a468a44b33f95235e25585ae7002f447deb385",
                                 "27-e050dc7fc9c1764ebe6fd57f6f5b969917bc4d6f5675497ce8a58acc84282e12"]),
    5: ("already has a 16-bar DJ intro", []),         # no candidate: synthetic-only unless the runner finds one
}


def measure_beats(x: np.ndarray, rate: int, beats: np.ndarray) -> dict:
    """BPM, usable-attack share and beat-timing spread of a tracker's ``beats`` on the first ``GRID_WINDOW_S`` of ``x``.

    ``spread_ms`` is the median over windows of ``DRIFT_WINDOW`` beats of the standard deviation of the attack-refined
    beat times about the window's own line: a steady drum machine reads near 0, a human drummer several ms. A
    heuristic spread, not a probability; it needs the tracker to be on the right beats."""
    b = np.asarray(beats, float)
    b = b[b <= GRID_WINDOW_S]
    t = attack.attack_times(x[:int((GRID_WINDOW_S + 0.5) * rate)], rate, b, band=KICK_BAND)
    ok = np.isfinite(t)
    out = {"n_beats": int(len(b)), "usable_share": round(float(ok.mean()), 3) if len(b) else 0.0, "bpm": None,
           "spread_ms": None, "grid_qa_ok_share": None}
    if len(b) < DRIFT_WINDOW or ok.sum() < DRIFT_WINDOW:
        return out
    out["bpm"] = round(60.0 / float(np.median(np.diff(t[ok]) / np.maximum(np.diff(np.flatnonzero(ok)), 1))), 2)
    stds = []
    for a in range(0, len(t) - DRIFT_WINDOW + 1, DRIFT_WINDOW // 2):
        idx = np.arange(a, a + DRIFT_WINDOW)
        w = ok[idx]
        if w.sum() >= DRIFT_WINDOW * 0.75:
            line = np.polyfit(idx[w], t[idx][w], 1)
            stds.append(float(np.std(t[idx][w] - np.polyval(line, idx[w]))))
    out["spread_ms"] = round(float(np.median(stds)) * 1000, 2) if stds else None
    try:
        out["grid_qa_ok_share"] = gridaudit.audit(x[:int(GRID_WINDOW_S * rate)], rate, t[ok])["summary"]["ok_share"]
    except Exception:       # the witness must not stop the table
        pass
    return out


def verdict(case: int, m: dict) -> tuple[str, str]:
    """(PASS | FAIL | needs PR-1, reason) of one candidate against its case criterion (plan 8.4)."""
    if m["bpm"] is None or m["usable_share"] < MIN_USABLE:
        return "FAIL", f"cannot judge the grid ({m['usable_share'] * 100:.0f} % usable attacks)"
    if case == 1:
        if not 118 <= m["bpm"] <= 132:
            return "FAIL", f"BPM {m['bpm']} is outside 118-132"
        return "needs PR-1", "BPM and grid fit; start class `clean` and B_groove == B0 are PR-1's"
    if case == 4:
        if m["spread_ms"] is None or m["spread_ms"] < DRIFT_STD_MS:
            return "FAIL", f"beat spread {m['spread_ms']} ms is under {DRIFT_STD_MS:g} ms"
        return "PASS", f"beat spread {m['spread_ms']} ms >= {DRIFT_STD_MS:g} ms (live_drift)"
    return "needs PR-1", {2: "start class `pickup`", 3: "B_groove - B0 >= 12 s", 5: "has_dj_intro"}[case] + " needs PR-1"


def locate(inputs: Path, name: str, fetch: bool) -> Path | None:
    nn = name.split("-")[0]
    for cand in (inputs / f"{name}.mp3", inputs / f"{nn}.mp3"):
        if cand.exists():
            return cand
    if fetch:
        inputs.mkdir(parents=True, exist_ok=True)
        r = subprocess.run(["gh", "release", "download", RELEASE, "-R", REPO, "-p", f"{name}.mp3", "-D", str(inputs)],
                           capture_output=True, text=True)
        if r.returncode == 0 and (inputs / f"{name}.mp3").exists():
            return inputs / f"{name}.mp3"
    return None


def run(inputs: Path, cases: list[int], fetch: bool = False, tracker=None) -> list[dict]:
    """One row per case. ``tracker(path) -> beats`` defaults to Beat This (``grid.estimate_beats``)."""
    if tracker is None:
        from .grid import estimate_beats      # deferred: needs the rhythm install (torch, beat-this)

        def tracker(p):
            return estimate_beats(str(p))[0]
    rows = []
    for c in cases:
        title, names = CASES[c]
        if not names:
            rows.append({"case": c, "title": title, "song": "-", "verdict": "synthetic-only",
                         "reason": "no candidate; the synthetic fixture is the only layer"})
            continue
        for name in names:
            path = locate(inputs, name, fetch)
            if path is None:
                rows.append({"case": c, "title": title, "song": name[:11], "verdict": "not available",
                             "reason": f"{name}.mp3 not in {inputs}"})
                continue
            try:
                x = audio_io.load(path, SAMPLE_RATE)
                m = measure_beats(x, SAMPLE_RATE, tracker(path))
            except Exception as exc:           # a missing tracker or a bad file is a row, not a crash
                rows.append({"case": c, "title": title, "song": name[:11], "verdict": "error",
                             "reason": f"{type(exc).__name__}: {exc}"})
                continue
            v, why = verdict(c, m)
            rows.append({"case": c, "title": title, "song": name[:11], "verdict": v, "reason": why, **m})
            if v in ("PASS", "needs PR-1"):
                break                           # the first candidate that fits is the pick
    return rows


def table(rows: list[dict]) -> str:
    head = ["case", "title", "song", "BPM", "usable", "spread ms", "verdict", "reason"]
    lines = [" | ".join(head), " | ".join("---" for _ in head)]
    for r in rows:
        lines.append(" | ".join(str(v) for v in (
            r["case"], r["title"], r["song"], r.get("bpm", "-"), r.get("usable_share", "-"), r.get("spread_ms", "-"),
            r["verdict"], r["reason"])))
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--inputs", required=True, help="folder with the private inputs (never inside the clone)")
    ap.add_argument("--out", default=None, help="folder for the table (default: print only)")
    ap.add_argument("--cases", default="1,2,3,4,5")
    ap.add_argument("--fetch", action="store_true", help="download a missing song with gh (needs the owner's login)")
    a = ap.parse_args(argv)
    if os.environ.get("CI") or os.environ.get("GITHUB_ACTIONS"):
        print("refused: private audio does not run in CI", file=sys.stderr)
        return 2
    rows = run(Path(a.inputs), [int(c) for c in a.cases.split(",")], a.fetch)
    text = table(rows)
    print(text)
    if a.out:
        Path(a.out).mkdir(parents=True, exist_ok=True)
        (Path(a.out) / "intro_bench.md").write_text(text + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
