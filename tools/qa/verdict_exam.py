"""Do the engine's judges agree with the owner's ear? (DJAI-510)

    python -m tools.qa.verdict_exam MANIFEST.csv [--judge checks ear dj reviewer dj+reviewer] [--out RESULT.json] [--only ID ...]
    python -m tools.qa.verdict_exam MANIFEST.csv --make-manifest VERDICTS.csv --builds DIR [DIR ...]
    python -m tools.qa.verdict_exam MANIFEST.csv --judge dj dj+reviewer --plan      # count the requests, send nothing

The manifest is private (it points at recordings) and stays out of the repository. One row per finished file he heard:
``id,file,verdict,bpm,intro_bars,fault`` with ``verdict`` ``accepted`` or ``rejected`` and ``fault`` in his words. Paths are
relative to the manifest. An optional column ``song`` (any private key) marks versions of one song: each accepted one is
then also compared with each rejected one, both ways round. A judge is right when it passes what he accepted and fails what he rejected. The judge
``ear`` is the listening model, which sends audio out and costs money. So do ``dj``, the DJ's own question on the file
(``decide.QUESTION``), ``reviewer``, the reviewer's first verdict alone, and ``dj+reviewer`` (DJAI-527): both; the file
passes when the DJ would play it and the reviewer names no fault at severity 3 or more that the numbers leave standing.
``dj+reviewer`` also reports the two apart, at no further request, so that one does not hide the other. ``--references``
gives the reviewer an accepted recording to compare with, never one of the files under test. That rule
is the exam's: in a build the reviewer cannot fail a file, it asks for another version. The reviewer's brief goes without
the owner's cases, which would hand him the answer. Entry texts written from these very files may still help him: leave
such songs out with ``--only``.

``--make-manifest`` writes the manifest from a list of verdicts (columns ``id,verdict`` and optionally ``fault``; ids are
song numbers, "02" or "42b") and the folders the files were built into, whose ``_qa.json`` give the tempo and intro length.
It holds file names, so it is refused inside a Git checkout.

Limits: the files are the ones the rules were built on, so a good result here says that the judges have not forgotten what he
said, not that they are right on a new song. The checks read the
published file alone; a build also knows how the intro was made and forgives some of them (``groove_build.soften``). A file
may be failed for another reason than his: read the reasons. He listened on a phone speaker (DJAI-495)."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from dataclasses import dataclass
from functools import cache
from pathlib import Path

ACCEPTED, REJECTED = "accepted", "rejected"
REFERENCES: Path | None = None     # ``--references``, set by ``main``
UNDER_TEST: tuple = ()             # the manifest's files: never a reference
NOT_BY_EAR = {"loudness"}      # he does not judge it (DJAI-499), and the older files were made before that step


@dataclass(frozen=True)
class Case:
    id: str
    file: Path
    verdict: str
    bpm: float
    intro_bars: int
    fault: str
    song: str = ""      # versions of one song share it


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
            cases.append(Case(row["id"], file, row["verdict"], float(row["bpm"]), int(row["intro_bars"]), row["fault"], row.get("song") or ""))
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


def _clip(case: Case):
    """``(mono intro and first bars of the song as a build would send it, rate, seconds where the song starts in it)``."""
    from djai.lean import audio_io, decide, ear_audit, groove_finish

    rate = ear_audit.SAMPLE_RATE
    bar = 240.0 / case.bpm
    start = int(groove_finish.PREROLL_S * rate)
    end = start + int((case.intro_bars + decide.SONG_BARS) * bar * rate)
    return audio_io.load(case.file, rate).mean(axis=1)[start:end], rate, case.intro_bars * bar


def _ask_dj(wav, prompt: str, read) -> dict:
    from djai.lean import ear_audit

    return ear_audit.ask_gemini(ear_audit.MODEL, wav, prompt, tries=1, read=read)[0]


@cache
def judge_by_dj(case: Case) -> dict:
    """The DJ alone: his question on one file."""
    from djai.lean import decide, ear_audit

    x, rate, _ = _clip(case)
    try:
        answer = _ask_dj(ear_audit.wav_bytes(x, rate, 0.0, len(x) / rate), decide.question(case.bpm, case.intro_bars),
                         decide.read_answer)
    except ear_audit.EarUnavailable as exc:
        return {"passes": None, "why": str(exc)}
    heard = decide.opinion(answer)
    return {"passes": heard.plays, "why": heard.why, "bars": list(heard.bars)}


def _review_case(case: Case, against: Case | None = None):
    """The case as the reviewer gets it: against another version, else an accepted reference, else nothing."""
    from djai.lean import decide, reviewer

    x, rate, _ = _clip(case)
    facts = {"bpm": case.bpm, "intro bars": case.intro_bars, "bar length": f"{240.0 / case.bpm:.2f} s"}
    heard = reviewer.Case(x, rate, facts, case.intro_bars + decide.SONG_BARS,
                          against=None if against is None else _clip(against)[0])
    return heard if against is not None else reviewer.against_reference(heard, REFERENCES, exclude=UNDER_TEST)


def _verdict(case: Case, against: Case | None = None, position: int | None = None):
    from djai.lean import reviewer

    return reviewer.first_verdict(_review_case(case, against), reviewer.ask_model, symptoms=judge_by_checks(case)["why"],
                                  position=position, with_cases=False)


@cache
def judge_by_reviewer(case: Case) -> dict:
    """The reviewer's first verdict alone."""
    from djai.lean import reviewer

    try:
        seen = _verdict(case)
    except reviewer.NotHeard as exc:
        return {"passes": None, "why": str(exc)}
    heard = _review_case(case)
    faults = [f for f in seen.faults if f.severity >= reviewer.BOTHERS and reviewer.intro_claim(heard, f) is not False]
    return {"passes": not faults, "why": [f"bar {f.bar}: {f.what} ({f.severity}/5)" for f in faults],
            "faults": len(faults), "invented": list(seen.invented), "bars": list(seen.bars),
            "evidence": reviewer.SINGLE_FILE if heard.against is None else "compared with an accepted recording"}


def judge_by_both(case: Case) -> dict:
    """The DJ and the reviewer: passed only by both."""
    dj, second = judge_by_dj(case), judge_by_reviewer(case)
    if dj["passes"] is None or second["passes"] is None:
        return {"passes": None, "why": dj["why"] if dj["passes"] is None else second["why"]}
    return {"passes": dj["passes"] and second["passes"], "why": second["why"], "dj": dj["passes"],
            "reviewer": second["passes"]}


# --------------------------------------------------------------------------- two versions of one song
def pairs(cases: list[Case]) -> list[tuple[Case, Case]]:
    """``(accepted, rejected)`` of one song."""
    return [(a, r) for a in cases if a.song and a.verdict == ACCEPTED
            for r in cases if r.song == a.song and r.verdict == REJECTED]


def _both(picked: list) -> str:
    """``picked``: which recording each of the two orders preferred, "accepted", "rejected" or None for neither."""
    return {("accepted", "accepted"): "right", ("rejected", "rejected"): "wrong"}.get(tuple(picked), "undecided")


@cache
def pair_by_dj(good: Case, bad: Case) -> str | None:
    """The DJ's two-version question in both orders, both at one loudness in the song part, as a build asks it."""
    import numpy as np

    from djai.lean import decide, ear_audit, loudness

    clips = [_clip(c) for c in (good, bad)]
    levels = [loudness._lufs(x[int(switch * rate):], rate) for x, rate, switch in clips]
    gains = [0.0, 0.0] if None in levels else [min(levels) - v for v in levels]
    wavs = [ear_audit.wav_bytes(x * np.float32(10 ** (g / 20)), rate, 0.0, len(x) / rate)
            for (x, rate, _), g in zip(clips, gains)]
    picked = []
    try:
        for order, names in ((wavs, ("accepted", "rejected")), (wavs[::-1], ("rejected", "accepted"))):
            answer = _ask_dj(order, decide.compare_question(good.bpm, good.intro_bars), decide.read_choice)
            picked.append({"1": names[0], "2": names[1]}.get(str(answer["better"])))
    except ear_audit.EarUnavailable:
        return None
    return _both(picked)


@cache
def pair_by_reviewer(good: Case, bad: Case) -> str | None:
    """The reviewer's two-version question in both orders."""
    from djai.lean import reviewer

    picked = []
    try:
        for position in (1, 2):                      # ``position``: where the accepted one stands
            seen = _verdict(good, bad, position)
            picked.append({"case": "accepted", "against": "rejected"}.get(seen.better))
    except reviewer.NotHeard:
        return None
    return _both(picked)


def pair_by_both(good: Case, bad: Case) -> str | None:
    """Right when the DJ or the reviewer is right and neither is wrong, wrong the same way round."""
    results = (pair_by_dj(good, bad), pair_by_reviewer(good, bad))
    if None in results:
        return None
    found = set(results) - {"undecided"}
    return found.pop() if len(found) == 1 else "undecided"


# --------------------------------------------------------------------------- the score
def changed(cases: list[Case], alone: dict[str, dict], together: dict[str, dict]) -> dict:
    """The files judged by both whose verdict changed, to his side or away from it. ``trusted``: at least 6 to 0, or
    8 to 1; with fewer, a difference is chance."""
    right, wrong = [], []
    for c in cases:
        before, after = alone.get(c.id, {}).get("passes"), together.get(c.id, {}).get("passes")
        if before is None or after is None or before == after:
            continue
        (right if after is (c.verdict == ACCEPTED) else wrong).append(c.id)
    trusted = (len(right) >= 6 and not wrong) or (len(right) >= 8 and len(wrong) <= 1)
    return {"changed_right": right, "changed_wrong": wrong, "trusted": trusted}


def requests_needed(cases: list[Case], judges: list[str]) -> int:
    """Requests to the listening model, one try each. ``ear`` is not counted: it makes up to two per file."""
    both = "dj+reviewer" in judges
    roles = sum(both or name in judges for name in ("dj", "reviewer"))
    return roles * (len(cases) + 2 * len(pairs(cases)))


def frozen() -> dict:
    """What the answers came from, so that a later run can show that the questions did not change."""
    from djai.lean import decide, ear_audit, knowledge, reviewer

    def mark(text: str) -> str:
        return hashlib.sha256(text.encode()).hexdigest()[:12]

    return {"dj_model": ear_audit.MODEL, "reviewer_model": reviewer.model(),
            "dj_questions": mark(decide.QUESTION + decide.COMPARE_QUESTION), "reviewer_question": mark(reviewer.QUESTION),
            "pool": mark("".join(sorted(p.read_text(encoding="utf-8") for p in knowledge.FOLDER.glob("*.toml"))))}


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


JUDGES = {"checks": judge_by_checks, "ear": judge_by_ear, "dj": judge_by_dj, "reviewer": judge_by_reviewer,
          "dj+reviewer": judge_by_both}
PAIR_JUDGES = {"dj": pair_by_dj, "reviewer": pair_by_reviewer, "dj+reviewer": pair_by_both}


# --------------------------------------------------------------------------- a manifest for new verdicts
def build_reports(folders: list[Path]) -> list[tuple[Path, dict]]:
    """``(finished file, its report)`` for every ``_qa.json`` under ``folders`` that names a file which is there."""
    found = []
    for folder in folders:
        for path in sorted(folder.rglob("*_qa.json")):
            report = json.loads(path.read_text(encoding="utf-8"))
            name = (report.get("output") or {}).get("name")
            if name and (path.parent / name).is_file():
                found.append((path.parent / name, report))
    return found


def make_manifest(verdicts: Path, folders: list[Path], out: Path) -> int:
    """Write ``out`` from ``verdicts`` (``id,verdict[,fault]``) and the built files; the number of rows. ``ValueError`` names
    an id that no file, or more than one, answers to."""
    target = out.resolve().parent
    if any((p / ".git").exists() for p in (target, *target.parents)):
        raise ValueError("the manifest holds file names: write it outside a Git checkout")
    built, rows = build_reports(folders), []
    with open(verdicts, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            number, suffix = re.fullmatch(r"0*(\d+)([a-z]*)", row["id"].strip()).groups()
            wanted = re.compile(rf"\s*0*{number}{suffix}(?![0-9A-Za-z])")
            hits = {file.resolve(): report for file, report in built
                    if wanted.match(file.name) or wanted.match(str(report.get("song", "")))}
            if len(hits) != 1:
                raise ValueError(f"id {row['id']}: {len(hits)} built files answer to it")
            (file, report), = hits.items()
            if row["verdict"] not in (ACCEPTED, REJECTED):
                raise ValueError(f"id {row['id']}: verdict {row['verdict']!r}")
            rows.append({"id": row["id"].strip(), "file": str(file), "verdict": row["verdict"], "bpm": report["bpm"],
                         "intro_bars": report["intro_bars"], "fault": row.get("fault") or "", "song": number})
    with open(out, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, ["id", "file", "verdict", "bpm", "intro_bars", "fault", "song"])
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("manifest", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--judge", choices=sorted(JUDGES), nargs="+", default=["checks"],
                    help="all but checks ask the listening model (sends audio out, costs money)")
    ap.add_argument("--plan", action="store_true", help="say which files and how many requests, send nothing")
    ap.add_argument("--only", nargs="+", metavar="ID")
    ap.add_argument("--references", type=Path, help="private folder of accepted recordings for the reviewer (outside Git)")
    ap.add_argument("--make-manifest", type=Path, metavar="VERDICTS.csv", help="write MANIFEST from verdicts, then stop")
    ap.add_argument("--builds", type=Path, nargs="+", default=[], help="with --make-manifest: where the files were built")
    args = ap.parse_args(argv)
    if args.make_manifest:
        print(f"{make_manifest(args.make_manifest, args.builds, args.manifest)} rows written")
        return 0
    global REFERENCES, UNDER_TEST
    cases = [c for c in read_manifest(args.manifest) if not args.only or c.id in args.only]
    if args.references:
        from djai.lean import reviewer
        if why := reviewer.references_problem(args.references):
            ap.error(why)
    REFERENCES, UNDER_TEST = args.references, tuple(c.file for c in cases)
    if "dj+reviewer" in args.judge:                    # the two apart as well; their answers are kept, so no new request
        args.judge = list(dict.fromkeys(("dj", "reviewer", *args.judge)))
    if args.plan:
        for c in cases:
            print(f"{c.id:8} {c.verdict:8} {c.file}")
        print(f"{len(cases)} files, {len(pairs(cases))} pairs, {requests_needed(cases, args.judge)} requests")
        return 0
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
        if name in PAIR_JUDGES and pairs(cases):
            found = {f"{a.id}>{r.id}": PAIR_JUDGES[name](a, r) for a, r in pairs(cases)}
            result[name]["pairs"] = found
            said = list(found.values())
            print(f"{name}: pairs {said.count('right')} right in both orders, {said.count('undecided')} undecided, "
                  f"{said.count('wrong')} wrong, {said.count(None)} not heard")
    if any(name in PAIR_JUDGES for name in result):
        print(f"pass everything: passed all, caught none, balanced 0.5 ({len(cases)} files)")
        result["frozen"] = frozen()
    if "dj" in result and "dj+reviewer" in result:
        result["changed"] = changed(cases, result["dj"]["answers"], result["dj+reviewer"]["answers"])
        c = result["changed"]
        print(f"the reviewer changed {len(c['changed_right'])} to his side and {len(c['changed_wrong'])} away: "
              f"{'more trusted than the DJ alone' if c['trusted'] else 'not proven'}")
    if args.out:
        args.out.write_text(json.dumps(result, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
