"""Do the engine's judges agree with the owner's ear? (DJAI-510)

    python -m tools.qa.verdict_exam MANIFEST.csv [--judge checks ear] [--out RESULT.json] [--only ID ...]

The manifest is private (it points at recordings) and stays out of the repository. One row per finished file he heard:
``id,file,verdict,bpm,intro_bars,fault`` with ``verdict`` ``accepted`` or ``rejected`` and ``fault`` in his words. Paths are
relative to the manifest. A judge is right when it passes what he accepted and fails what he rejected. The judge
``ear`` is the listening model, which sends audio out and costs money.

Limits: the files are the ones the rules were built on, so a good result here says that the judges have not forgotten what he
said, not that they are right on a new song. The checks read the
published file alone; a build also knows how the intro was made and forgives some of them (``groove_build.soften``). A file
may be failed for another reason than his: read the reasons. He listened on a phone speaker (DJAI-495)."""
from __future__ import annotations

import argparse
import csv
import json
from dataclasses import dataclass
from pathlib import Path

ACCEPTED, REJECTED = "accepted", "rejected"
NOT_BY_EAR = {"loudness"}      # he does not judge it (DJAI-499), and the older files were made before that step


@dataclass(frozen=True)
class Case:
    id: str
    file: Path
    verdict: str
    bpm: float
    intro_bars: int
    fault: str


def read_manifest(path: Path) -> list[Case]:
    """The cases; ``ValueError`` names a row that cannot be used."""
    cases = []
    with open(path, newline="", encoding="utf-8") as f:
        for n, row in enumerate(csv.DictReader(f), 2):
            file = path.parent / row["file"]
            if row["verdict"] not in (ACCEPTED, REJECTED):
                raise ValueError(f"line {n}: verdict {row['verdict']!r}")
            if not file.is_file():
                raise ValueError(f"line {n}: no file for {row['id']}")
            cases.append(Case(row["id"], file, row["verdict"], float(row["bpm"]), int(row["intro_bars"]), row["fault"]))
    if len({c.id for c in cases}) != len(cases):
        raise ValueError("an id stands twice")
    return cases


def judge_by_checks(case: Case) -> dict:
    """The file checks and the grid checks, on the published file alone."""
    from djai.lean import audio_io, file_check, grid_view, groove_finish

    x = audio_io.load(case.file, file_check.SAMPLE_RATE)
    checks = file_check.check(x, bpm=case.bpm, intro_bars=case.intro_bars)
    seen = grid_view.measure(x, bpm=case.bpm, beat1_s=groove_finish.PREROLL_S, intro_bars=case.intro_bars,
                             rate=file_check.SAMPLE_RATE)
    failed = [c.name for c in [*checks, *grid_view.verdict(seen)] if c.judged and not c.passed and c.name not in NOT_BY_EAR]
    return {"passes": not failed, "why": failed}


def judge_by_ear(case: Case) -> dict:
    """The listening model. ``passes`` is None when nobody heard the file."""
    from djai.lean import ear_audit

    heard = ear_audit.verify(case.file, bpm=case.bpm, intro_bars=case.intro_bars)
    passes = {"heard_ok": True, "heard_faults": False}.get(heard["status"])
    return {"passes": passes, "why": [f["type"] for f in heard["findings"]] or heard.get("reason"),
            # what the model said by itself: the verdict above also fails a file on what only code found
            "heard": [f["type"] for f in heard["findings"] if f.get("status") != "measured only"],
            "cost_usd": heard.get("cost_usd")}


def score(cases: list[Case], answers: dict[str, dict]) -> dict:
    """How often a judge agrees with him. ``missed``: he rejected it and the judge let it through. ``balanced`` is the mean
    of the two rates: 0.5 for a coin and for a judge that passes everything, None until both kinds were judged."""
    judged = [c for c in cases if answers.get(c.id, {}).get("passes") is not None]

    def ids(verdict: str, passes: bool) -> list[str]:
        return [c.id for c in judged if c.verdict == verdict and answers[c.id]["passes"] is passes]

    caught, missed = ids(REJECTED, False), ids(REJECTED, True)
    passed, false_alarm = ids(ACCEPTED, True), ids(ACCEPTED, False)
    both = (caught or missed) and (passed or false_alarm)
    balanced = round((len(caught) / len(caught + missed) + len(passed) / len(passed + false_alarm)) / 2, 3) if both else None
    return {"balanced": balanced, "caught": len(caught), "rejected": len(caught) + len(missed), "missed": missed,
            "passed": len(passed), "accepted": len(passed) + len(false_alarm), "false_alarm": false_alarm,
            "not_judged": [c.id for c in cases if c not in judged]}


JUDGES = {"checks": judge_by_checks, "ear": judge_by_ear}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("manifest", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--judge", choices=sorted(JUDGES), nargs="+", default=["checks"],
                    help="ear: the listening model (sends audio out, costs money)")
    ap.add_argument("--only", nargs="+", metavar="ID")
    args = ap.parse_args(argv)
    cases = [c for c in read_manifest(args.manifest) if not args.only or c.id in args.only]
    result = {}
    for name in args.judge:
        judge, answers = JUDGES[name], {}
        for c in cases:
            answers[c.id] = judge(c)
            print(f"{name:6} {c.id:8} he {c.verdict:8} judge {answers[c.id]['passes']!s:5} {answers[c.id]['why']} {c.fault}", flush=True)
        result[name] = {"score": score(cases, answers), "answers": answers}
        s = result[name]["score"]
        print(f"{name}: caught {s['caught']} of {s['rejected']} he rejected, passed {s['passed']} of {s['accepted']} he accepted, "
              f"balanced {s['balanced']} (0.5 is chance)")
    if args.out:
        args.out.write_text(json.dumps(result, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
