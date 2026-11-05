"""The first-run pass gate, fixed before any training (docs/OWN-STEMS-PLAN.md).

    python -m djai.lean.stems_own.evaluate WEIGHTS HELDOUT.json OUT_DIR --manifest MANIFEST

Passing needs both: our judge on held-out real songs, which reads leak and artefacts, and known-stem SDR, which reads fidelity.
Neither can stand in for the other. The judge isn't touched to reach a gate. A pass still isn't quality: the owner's ear decides.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

from ..ears import stemcheck
from . import STEMS
from .data import _sha256, load_manifest
from .infer import separate
from .train import sdr_db

JUDGE_MEAN_MIN = 8.0               # owner's bar. Same songs through BS-Roformer SW (MVSEP, private data): mean 8.52, 10 of 13 at 8 or more
KNOWN_SDR_MIN = 15.0               # dB, each of drums, vocals, melody on tools/qa/stembench. HTDemucs there: 15.3 to 17.7


def judge_song(weights, mix: Path, words: Path | None, out: Path) -> dict:
    p = separate(mix, out, weights=weights, log=lambda s: None)
    rep = stemcheck.check_files(str(mix), str(p["drums"]), str(p["vocals"]), [str(p["bass"]), str(p["other"])],
                                str(words) if words and words.exists() else None, 0.0)
    return {"score": rep["score"], "verdict": rep["verdict"], "findings": [f["code"] for f in rep["findings"]],
            "leak": {k: v["re_stem_db"] for k, v in rep["numbers"]["leak"].items()}}


def known_sdr(weights, mix: Path, truth: dict[str, Path], out: Path) -> dict:
    p = separate(mix, out, weights=weights, log=lambda s: None)
    est = {s: sf.read(p[s], dtype="float32")[0] for s in STEMS}
    est["melody"] = est["bass"] + est["other"]
    res = {}
    for s, path in truth.items():
        ref = sf.read(path, dtype="float32")[0]
        n = min(len(ref), len(est[s]))
        res[s] = round(sdr_db(est[s][:n], ref[:n]), 2)
    return res


def decide(judged: dict[str, dict], known: dict[str, dict]) -> dict:
    """Pure rule: nothing here depends on how the result looks."""
    scores = [j["score"] for j in judged.values()]
    mean_score = float(np.mean(scores))
    means = {s: float(np.mean([k[s] for k in known.values()])) for s in ("drums", "vocals", "melody")}
    return {"judge_mean": round(mean_score, 2), "songs_at_8": sum(s >= 8 for s in scores), "songs": len(scores),
            "known_sdr_mean": {k: round(v, 2) for k, v in means.items()},
            "passed": mean_score >= JUDGE_MEAN_MIN and all(v >= KNOWN_SDR_MIN for v in means.values())}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("weights")
    ap.add_argument("heldout", help='{"songs": {name: {"mix": .., "words": ..}}, "known": {name: {"mix": .., "drums": .., "vocals": .., "melody": ..}}}')
    ap.add_argument("out")
    ap.add_argument("--manifest", required=True, help="what the weights trained on: held-out audio must not be in it")
    a = ap.parse_args(argv)
    spec = json.loads(Path(a.heldout).read_text(encoding="utf-8"))
    out = Path(a.out)
    expand = lambda v: Path(os.path.expandvars(v)) if v else None    # noqa: E731
    trained = {it["sha256"] for it in load_manifest(a.manifest)}
    held = [expand(s["mix"]) for s in spec["songs"].values()] + [expand(k[x]) for k in spec["known"].values() for x in ("mix", "drums", "vocals", "melody")]
    leaked = [str(p) for p in held if _sha256(str(p)) in trained]
    if leaked:
        raise SystemExit(f"held-out audio is in the training data, so this gate would mean nothing: {leaked}")
    judged = {n: judge_song(a.weights, expand(s["mix"]), expand(s.get("words")), out / "songs" / n) for n, s in spec["songs"].items()}
    known = {n: known_sdr(a.weights, expand(k["mix"]), {s: expand(k[s]) for s in ("drums", "vocals", "melody")}, out / "known" / n)
             for n, k in spec["known"].items()}
    result = {**decide(judged, known), "judged": judged, "known": known}
    (out / "gate.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("judge_mean", "songs_at_8", "songs", "known_sdr_mean", "passed")}))
    return 0 if result["passed"] else 3


if __name__ == "__main__":
    sys.exit(main())
