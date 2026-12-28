"""The exam from the command line (``tools/dj_exam/README.md``).

    python -m tools.dj_exam.run sit   --bank B --form A --arm pool --pool-rev REV --out OUT.json      (DJAI_MIND_MODEL)
    python -m tools.dj_exam.run phone --bank B --form A --out exam.html
    python -m tools.dj_exam.run score --bank B --form A OUT.json OTHER.json
"""
from __future__ import annotations

import argparse
import json
import os
import tempfile
from pathlib import Path

from djai.lean import knowledge

from . import arms, bank, phone, score

REPO = Path(__file__).resolve().parents[2]


def closed_book(results: list[dict]) -> str:
    """The line every sitting carries. It is true by construction: ``arms.read_stream`` stops a run that breaks it."""
    return f"closed book: {len(results)} answers, 0 tools, 0 web requests"


def sit(args, ask: arms.Ask | None = None) -> None:
    """One arm takes one form. Refuses to overwrite: a second sitting of a form is a new file, not a better score."""
    if Path(args.out).exists():
        raise SystemExit(f"{args.out} exists")
    items = [i for i in bank.load(args.bank) if i["form"] == args.form]
    ask = ask or arms.cli_ask(args.model)
    with tempfile.TemporaryDirectory() as folder:
        commit = arms.use_pool(args.pool_rev, REPO, Path(folder))
        cited = sorted({e.source for e in knowledge.pool()})
        results = [arms.ARMS[args.arm](item, ask) for item in items]
    Path(args.out).write_text(json.dumps({"form": args.form, "arm": args.arm, "model": args.model, "pool_commit": commit,
                                          "bank_sha256": bank.seal(args.bank), "pool_sources": cited,
                                          "closed_book": closed_book(results),
                                          "results": results}, indent=1), encoding="utf-8")
    print(f"{args.arm} {args.form}: {len(results)} items, {sum(r['requests'] for r in results)} requests")
    print(closed_book(results))


def report(args) -> dict:
    """Marks every sitting on the same items; a plain line from the phone page (no ``results``) is marked too."""
    items = [i for i in bank.load(args.bank) if i["form"] == args.form]
    sheets = {Path(p).name: json.loads(Path(p).read_text(encoding="utf-8")) for p in args.sheets}
    cited: set[str] = set()
    for name, sheet in sheets.items():
        if sheet["form"] != args.form or sheet.get("bank_sha256", bank.seal(args.bank)) != bank.seal(args.bank):
            raise SystemExit(f"{name}: another form or bank")
        cited |= set(sheet.get("pool_sources", ()))
    items, dropped = score.independent(items, cited)
    marks, out = {}, {"form": args.form, "items": len(items), "dropped": dropped, "chance": len(items) / 4,
                      "longest_choice": score.longest_choice(items), "takers": {}, "pairs": {}}
    for name, sheet in sheets.items():
        results = sheet.get("results")
        answers = {r["id"]: r["choice"] for r in results} if results is not None else sheet["answers"]
        marks[name] = score.mark(items, answers)
        out["takers"][name] = {"right": sum(marks[name].values()), "pool_commit": sheet.get("pool_commit")}
        if sheet.get("arm") == "pool":
            out["takers"][name]["support"] = score.support(results, marks[name])
    names = list(marks)
    for k, first in enumerate(names):
        for second in names[k + 1:]:
            out["pairs"][f"{first} vs {second}"] = score.compare(marks[first], marks[second])
    return out


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="dj_exam")
    parser.add_argument("step", choices=("sit", "phone", "score"))
    parser.add_argument("sheets", nargs="*")
    parser.add_argument("--bank", type=Path, required=True)
    parser.add_argument("--form", required=True)
    parser.add_argument("--arm", choices=tuple(arms.ARMS))
    parser.add_argument("--pool-rev")
    parser.add_argument("--model", default=os.environ.get("DJAI_MIND_MODEL"),
                        help="the pinned full model id (DJAI-542), or DJAI_MIND_MODEL; never an alias")
    parser.add_argument("--out")
    args = parser.parse_args(argv)
    if args.step == "sit":
        if not (args.arm and args.pool_rev and args.model and args.out):
            parser.error("sit needs --arm, --pool-rev, --out and --model or DJAI_MIND_MODEL")
        sit(args)
    elif args.step == "phone":
        Path(args.out).write_text(phone.page(bank.load(args.bank), args.form), encoding="utf-8")
    else:
        print(json.dumps(report(args), indent=1))


if __name__ == "__main__":
    main()
