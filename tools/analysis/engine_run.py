"""Analyse ONE audio file with the engine in this checkout and write ``prediction.json``.

    python -m tools.analysis.engine_run --audio FILE --work DIR --cache DIR [--asr-model NAME]

The steps are the product's order flow (``djai.lean.web.engine``): analyze (stems, beats, grid, lyrics), upgrade
(tempo map, voted beat 1) and promote, structure, profile (key), then ``analysis_record.json``. Differences, both on
purpose: structure runs offline (no reference-lyrics request leaves the machine), and the two slow steps that the
analysis code rarely changes (stem separation, speech recognition) are cached by audio hash so a re-run after a grid or
key change is quick. A failing step is recorded; what was made before it is still scored.

``--work`` is wiped on each run. One file per process keeps memory flat and lets the caller run several at once.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import logging
import shutil
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENGINE_DIR = ROOT / "src" / "djai"
DEFAULT_ASR = "large-v3-turbo"
VOCAL_LINE_GAP_S = 1.0
TOO_SHORT = "Track too short for chorus search"
SHORT_NOTE = "short_file_no_chorus_search"
log = logging.getLogger("tools.analysis.engine_run")


def file_sha(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def engine_fingerprint(engine_dir: Path = ENGINE_DIR) -> str:
    """Hash of every engine source and data file (uncommitted edits included)."""
    h = hashlib.sha256()
    for f in sorted(engine_dir.rglob("*")):
        if f.is_file() and f.suffix in (".py", ".json", ".txt"):
            h.update(f.relative_to(engine_dir).as_posix().encode() + b"\0" + f.read_bytes() + b"\0")
    return h.hexdigest()[:16]


def vocal_spans(words: list[dict], gap_s: float = VOCAL_LINE_GAP_S) -> list[list[float]]:
    """The engine's vocal positions: its timed words, merged into lines when less than ``gap_s`` apart."""
    out: list[list[float]] = []
    for w in sorted(words, key=lambda w: w["start_s"]):
        if out and w["start_s"] - out[-1][1] < gap_s:
            out[-1][1] = max(out[-1][1], w["end_s"])
        else:
            out.append([w["start_s"], w["end_s"]])
    return out


def prediction_from_record(record: dict) -> dict:
    from . import cases
    from .records import predictions

    p = predictions(record)
    lyrics = record.get("lyrics") or {}
    out = cases.empty_prediction()
    out.update(bpm=p["bpm"], beats=p["beats"], downbeats=p["downbeats"],
               key=p["key_traditional"] or p["key_camelot"],
               sections=[[s, label] for s, label, _ in p["sections"]] if p["sections"] else None,
               vocal_spans=vocal_spans(lyrics["words"]) if isinstance(lyrics.get("words"), list) else None)
    return out


class _Steps:
    """Run named steps, timing each and keeping the error of a failed one."""

    def __init__(self):
        self.seconds: dict[str, float] = {}
        self.errors: dict[str, str] = {}

    def run(self, name, fn):
        t = time.monotonic()
        try:
            return fn()
        except Exception as exc:                      # noqa: BLE001 - a failed step is a result, not a crash
            log.error("step %s failed:\n%s", name, traceback.format_exc())
            self.errors[name] = f"{type(exc).__name__}: {exc}"[:400]
            return None
        finally:
            self.seconds[name] = round(time.monotonic() - t, 1)


def _asr_key(audio_sha: str, model: str) -> str:
    code = file_sha(ENGINE_DIR / "lean" / "lyrics.py")[:8]
    return f"{audio_sha}-{model.replace('/', '_')}-{code}.json"


def _analyze(audio: Path, track: Path, cache: Path, asr_model: str) -> None:
    from djai.lean.analyze import analyze, separate

    sha = file_sha(audio)
    stems = separate(audio, cache / "stems" / sha)
    asr_cache = cache / "asr" / _asr_key(sha, asr_model)
    track.mkdir(parents=True, exist_ok=True)
    if asr_cache.exists():
        shutil.copy(asr_cache, track / "asr.json")
    try:
        analyze(audio, track, asr_model=asr_model, given_stems=stems)
    finally:                                      # keep the transcript even when a later part of analyze fails
        if not asr_cache.exists() and (track / "asr.json").exists():
            asr_cache.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(track / "asr.json", asr_cache)


@contextlib.contextmanager
def _without_chorus_search():
    """The engine refuses files under about 23 bars because the chorus search has too little to compare
    (``sections.find_choruses``). Public excerpt sets are that short, so the harness skips ONLY that search."""
    from djai.lean import analyze as module

    original = module.mix_points
    module.mix_points = lambda *a, **k: {"occurrences": [], "evidence": None}
    try:
        yield
    finally:
        module.mix_points = original


def _analyze_any_length(audio: Path, track: Path, cache: Path, asr_model: str, notes: list[str]) -> None:
    try:
        _analyze(audio, track, cache, asr_model)
    except ValueError as exc:
        if str(exc) != TOO_SHORT:
            raise
        notes.append(SHORT_NOTE)
        with _without_chorus_search():
            _analyze(audio, track, cache, asr_model)


def run_engine(audio: Path, work: Path, cache: Path, asr_model: str = DEFAULT_ASR) -> dict:
    """The full analysis of one file. Returns {"prediction", "seconds", "errors", "notes"}."""
    from djai.lean import setplan
    from djai.lean.analysis import record as analysis_record
    from djai.lean.structure import run_track
    from djai.lean.upgrade import promote_v2, upgrade_analysis

    if work.exists():
        shutil.rmtree(work)
    track = work / "tracks" / "01"                       # setplan.song_profile wants a numbered folder
    steps, notes = _Steps(), []
    steps.run("analyze", lambda: _analyze_any_length(audio, track, cache, asr_model, notes))
    if "analyze" not in steps.errors:
        steps.run("upgrade", lambda: promote_v2(track, upgrade_analysis(track, mix_path=audio)))
        steps.run("structure", lambda: run_track(track, offline=True))
        steps.run("profile", lambda: setplan.song_profile("01", work))
    record = steps.run("record", lambda: analysis_record.assemble(track, audio_path=audio))
    prediction = prediction_from_record(record) if record else None
    if record:
        (track / "analysis_record.json").write_text(json.dumps(record), encoding="utf-8")
    return {"prediction": prediction, "seconds": steps.seconds, "errors": steps.errors, "notes": notes}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--audio", type=Path, required=True)
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--cache", type=Path, required=True)
    ap.add_argument("--asr-model", default=DEFAULT_ASR)
    ap.add_argument("--out", type=Path, required=True, help="where to write the result JSON")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    sys.path.insert(0, str(ROOT / "src"))
    result = run_engine(args.audio, args.work, args.cache, args.asr_model)
    result["fingerprint"] = engine_fingerprint()
    result["audio_sha256"] = file_sha(args.audio)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    tmp = args.out.with_suffix(".tmp")
    tmp.write_text(json.dumps(result), encoding="utf-8")
    tmp.replace(args.out)                                # a half-written result must not look finished
    return 0


if __name__ == "__main__":
    sys.exit(main())
