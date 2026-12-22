"""One command: analyse a set of songs with the current engine and print how accurate it was.

    python -m tools.analysis.scoreboard --data DIR --out DIR [--datasets aam guitarset ...] [--split tune|heldout]
        [--limit N dataset=N ...] [--workers 2] [--compare librosa essentia aubio] [--score-only]

--data     a case set (see cases.py), made by prepare_data.py and synth_hard.py. Outside git.
--out      results. Re-running skips songs already analysed by the same engine code on the same audio (resumable), so
           it can be stopped and started again. Stems and speech recognition are cached in <out>/cache.
--limit    at most N songs per dataset (or per named dataset), taken alternately from tune and held-out.
--compare  also run these independent programs (test tools only, comparators.py) as extra columns, with the
           interpreter given by --compare-python (they are installed apart from the product).

Writes <out>/scoreboard.json (per song and per dataset) and <out>/scoreboard.md, and prints the markdown.
A song that fails is scored as a miss, listed in the report and analysed again on the next run.
"""
from __future__ import annotations

import argparse
import datetime
import json
import logging
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from . import cases as C
from . import engine_run as E
from . import scoring as S
from .fetch_open_data import inside_git_worktree

ENGINE = "engine"
ENGINE_PROVIDES = C.PREDICTION_KEYS
SONG_TIMEOUT_S = 3600
log = logging.getLogger("tools.analysis.scoreboard")


def parse_limits(values: list[str] | None) -> dict[str | None, int]:
    """``["12", "guitarset=24"]`` -> {None: 12, "guitarset": 24}; None is the default for unnamed datasets."""
    limits: dict[str | None, int] = {}
    for value in values or []:
        name, _, number = value.rpartition("=")
        limits[name or None] = int(number)
    return limits


def select(cases: list[dict], limits: dict[str | None, int]) -> list[dict]:
    """At most N per dataset, alternating tune and held-out in id order (stable across runs)."""
    out = []
    for ds in sorted({c["dataset"] for c in cases}):
        by_split = [sorted((c for c in cases if c["dataset"] == ds and c["split"] == s), key=lambda c: c["id"])
                    for s in C.SPLITS]
        mixed = [c for i in range(max(map(len, by_split))) for group in by_split for c in group[i:i + 1]]
        out += sorted(mixed[:limits.get(ds, limits.get(None))], key=lambda c: c["id"])
    return out


def result_path(out: Path, program: str, case: dict) -> Path:
    return out / "predictions" / program / case["dataset"] / f"{case['id']}.json"


def load_result(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def is_current(result: dict | None, fingerprint: str, audio_sha: str) -> bool:
    """Finished without error by this engine on this audio."""
    return bool(result and not result.get("errors") and result.get("fingerprint") == fingerprint
                and result.get("audio_sha256") == audio_sha)


def run_one_engine(case: dict, out: Path, threads: int, asr_model: str) -> None:
    """Run engine_run in its own process; its log goes to <out>/logs."""
    name = f"{case['dataset']}--{case['id']}"
    log_path = out / "logs" / f"{name}.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, OMP_NUM_THREADS=str(threads), MKL_NUM_THREADS=str(threads), DJAI_LYRICS_REF="off",
               PYTHONPATH=os.pathsep.join([str(E.ROOT / "src"), str(E.ROOT)]))
    cmd = [sys.executable, "-m", "tools.analysis.engine_run", "--audio", case["audio"],
           "--work", str(out / "work" / case["dataset"] / case["id"]), "--cache", str(out / "cache"),
           "--asr-model", asr_model, "--out", str(result_path(out, ENGINE, case))]
    result_path(out, ENGINE, case).unlink(missing_ok=True)          # a stale result must not survive a crash
    with log_path.open("w") as fh:
        try:
            code = subprocess.run(cmd, env=env, stdout=fh, stderr=subprocess.STDOUT, cwd=E.ROOT,
                                  timeout=SONG_TIMEOUT_S).returncode
        except subprocess.TimeoutExpired:
            code = "timeout"
    if code != 0:
        log.error("%s: engine process ended with %s, see %s", name, code, log_path)


def analyse(cases: list[dict], out: Path, workers: int, asr_model: str, fingerprint: str) -> None:
    todo = [c for c in cases
            if not is_current(load_result(result_path(out, ENGINE, c)), fingerprint, E.file_sha(c["audio"]))]
    log.info("engine %s: %d songs, %d already done", fingerprint, len(cases), len(cases) - len(todo))
    threads = max(1, (os.cpu_count() or 1) // workers)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        jobs = {pool.submit(run_one_engine, c, out, threads, asr_model): c for c in todo}
        for n, job in enumerate(as_completed(jobs), 1):
            job.result()
            log.info("%d/%d %s/%s", n, len(todo), jobs[job]["dataset"], jobs[job]["id"])


def run_comparator(python: str, program: str, audio: str) -> dict:
    """One comparison program on one file, in the interpreter that has it installed (never the engine's)."""
    cmd = [python, "-m", "tools.analysis.comparators", "--program", program, audio]
    try:
        run = subprocess.run(cmd, capture_output=True, text=True, cwd=E.ROOT, timeout=SONG_TIMEOUT_S)
        line = json.loads(run.stdout.strip().splitlines()[-1])
    except (subprocess.TimeoutExpired, ValueError, IndexError) as exc:
        return {"prediction": None, "errors": {program: type(exc).__name__}}
    if line.get("error"):
        return {"prediction": None, "errors": {program: str(line["error"])[:400]}}
    return {"prediction": line["prediction"], "errors": {}}


def compare(cases: list[dict], out: Path, programs: list[str], workers: int, python: str) -> None:
    for program in programs:
        def one(case, program=program):
            path = result_path(out, program, case)
            sha = E.file_sha(case["audio"])
            if is_current(load_result(path), "comparator", sha):
                return
            res = run_comparator(python, program, case["audio"])
            res.update(fingerprint="comparator", audio_sha256=sha)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(res), encoding="utf-8")

        log.info("comparison program %s", program)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            list(pool.map(one, cases))


def _provides(results: list[dict | None]) -> set[str]:
    """The kinds of value a program gives at all: those present on at least one song."""
    return {k for r in results if r and r.get("prediction") for k, v in r["prediction"].items() if v is not None}


def score_programs(cases: list[dict], out: Path, programs: list[str]) -> dict:
    report: dict = {"programs": {}}
    for program in programs:
        results = [load_result(result_path(out, program, c)) for c in cases]
        if program != ENGINE and not any(results):
            continue
        provides = ENGINE_PROVIDES if program == ENGINE else _provides(results)
        songs = []
        for case, res in zip(cases, results):
            pred = (res or {}).get("prediction") or C.empty_prediction()
            errors = (res or {}).get("errors", {"run": "no result"})
            songs.append({"id": case["id"], "dataset": case["dataset"], "split": case["split"],
                          "tags": case.get("tags", []), "errors": errors, "notes": (res or {}).get("notes", []),
                          "seconds": (res or {}).get("seconds"), "scores": S.score(case, pred, provides)})
        report["programs"][program] = {"songs": songs, "groups": group(songs)}
    return report


def group(songs: list[dict]) -> dict:
    """Aggregates for all songs, each split, each dataset, each dataset+split and each tag."""
    keys: dict[str, list] = {}
    for s in songs:
        for k in ["all", f"split:{s['split']}", s["dataset"], f"{s['dataset']}:{s['split']}",
                  *(f"tag:{t}" for t in s["tags"])]:
            keys.setdefault(k, []).append(s["scores"])
    return {k: {"songs": len(v), "metrics": S.aggregate(v)} for k, v in sorted(keys.items())}


def _cell(name: str, entry: dict | None) -> str:
    if not entry or entry["value"] is None:
        return "–"
    kind = S.METRICS[name][1]
    value = entry["value"]
    text = f"{100 * value:.1f} %" if kind == "rate" else f"{value:.1f}"
    return f"{text} ({entry['n']})"


def _table(head: list[str], rows: list[list[str]]) -> list[str]:
    return ["| " + " | ".join(head) + " |", "|" + "---|" * len(head), *("| " + " | ".join(r) + " |" for r in rows)]


def markdown(report: dict) -> str:
    programs = report["programs"]
    engine = programs[ENGINE]["groups"]
    datasets = sorted({s["dataset"] for s in programs[ENGINE]["songs"]})
    lines = [f"Run {report['date']}, commit `{report['commit']}`, engine fingerprint `{report['fingerprint']}`. "
             "Each cell is the value and (songs counted).", "", "### Engine, by dataset", ""]
    cols = ["all", "split:heldout", *datasets]
    rows = [[label, *(_cell(m, engine.get(c, {}).get("metrics", {}).get(m)) for c in cols)]
            for m, (label, _) in S.METRICS.items() if m in engine["all"]["metrics"]]
    lines += _table(["metric", *(c.replace("split:", "") for c in cols)], rows)
    if len(programs) > 1:
        names = list(programs)
        lines += ["", "### All songs: engine against independent programs", ""]
        lines += _table(["metric", *names], [
            [label, *(_cell(m, programs[p]["groups"]["all"]["metrics"].get(m)) for p in names)]
            for m, (label, _) in S.METRICS.items() if m in engine["all"]["metrics"]])
    short = sum(E.SHORT_NOTE in s["notes"] for s in programs[ENGINE]["songs"])
    if short:
        lines += ["", f"{short} short files were analysed without the chorus search (the engine refuses them)."]
    failed = [s for s in programs[ENGINE]["songs"] if s["errors"]]
    if failed:
        lines += ["", f"### Songs with a failed engine step ({len(failed)})", ""]
        lines += _table(["song", "step: error"], [
            [f"{s['dataset']}/{s['id']}", "; ".join(f"{k}: {v[:120]}" for k, v in s["errors"].items())]
            for s in failed])
    return "\n".join(lines) + "\n"


def commit_id(root: Path = E.ROOT) -> str:
    def git(*args):
        return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=False).stdout.strip()

    head = git("rev-parse", "--short", "HEAD") or "unknown"
    return head + ("+uncommitted engine changes" if git("status", "--porcelain", "--", "src/djai") else "")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--datasets", nargs="+")
    ap.add_argument("--split", choices=C.SPLITS)
    ap.add_argument("--limit", nargs="+", metavar="N|DATASET=N")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) // 2))
    ap.add_argument("--compare", nargs="+", default=[])
    ap.add_argument("--compare-python", default=os.environ.get("DJAI_COMPARE_PYTHON", sys.executable))
    ap.add_argument("--asr-model", default=E.DEFAULT_ASR)
    ap.add_argument("--score-only", action="store_true", help="score the results already in --out; analyse nothing")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    out = a.out.resolve()
    if inside_git_worktree(out):
        log.error("refused: --out %s is inside a git work tree (stems and audio are written there)", out)
        return 2
    chosen = select(C.load_cases(a.data, a.datasets, a.split), parse_limits(a.limit))
    if not chosen:
        log.error("no cases under %s/cases for that selection", a.data)
        return 2
    fingerprint = E.engine_fingerprint()
    if not a.score_only:
        analyse(chosen, out, a.workers, a.asr_model, fingerprint)
        compare(chosen, out, a.compare, a.workers, a.compare_python)
    report = score_programs(chosen, out, [ENGINE, *a.compare])
    report.update(date=datetime.date.today().isoformat(), commit=commit_id(), fingerprint=fingerprint,
                  asr_model=a.asr_model)
    out.mkdir(parents=True, exist_ok=True)
    (out / "scoreboard.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    text = markdown(report)
    (out / "scoreboard.md").write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
