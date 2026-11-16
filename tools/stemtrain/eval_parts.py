"""The product cascade and the fine-tuned parts on the scoreboard's songs, as rows for tools/qa/stems_scoreboard.py.

usage: PYTHONPATH=src python tools/stemtrain/eval_parts.py CLIPS OUT.jsonl [--part HEAD CKPT YAML ARCH]...

CLIPS is eval_clips.py's folder (MUSDB test clips and licence-safe windows with true stems). Arms, all through the
product's own ``stems_local.separate`` with its clean-up, bass on:
- ``cascade``: today's recipe (SYH vocals; ep_17 drums on the mix minus them; Mega53 bass);
- ``ft-<head>``: the same recipe with only that head's model replaced by the fine-tuned one, so the difference to
  ``cascade`` is the part alone (the pairing stems_scoreboard.py uses to decide the Sonobolt name);
- ``ft-melody``: every given part at once; its melody (the remainder) is compared with the cascade's.
The four stems are vocals, drums, bass and melody = mix - drums - vocals - bass. Scores: global SDR and SI-SDR (dB)
against the true stems, where the clip has that stem. Rows are appended; a rerun skips done (arm, clip) pairs.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "qa"))
from stems_heldout import Cached  # noqa: E402

from djai.lean import stems_local as L  # noqa: E402
from djai.lean.filehash import sha256_file  # noqa: E402

TRUTH = {"vocals": "vocals", "drums": "drums", "bass": "bass", "melody": "other"}
SLOT = {"drums": ("bsr4", "drums"), "bass": ("mega", "bass"), "vocals": ("syh", "vocals")}   # what each part replaces


def sdr(ref: np.ndarray, est: np.ndarray) -> float:
    return float(10 * np.log10((np.sum(ref ** 2) + 1e-9) / (np.sum((ref - est) ** 2) + 1e-9)))


def si_sdr(ref: np.ndarray, est: np.ndarray) -> float:
    out = []
    for r, e in zip(ref.T, est.T):
        a = (e @ r) / (r @ r + 1e-9)
        out.append(10 * np.log10(np.sum((a * r) ** 2) + 1e-9) - 10 * np.log10(np.sum((a * r - e) ** 2) + 1e-9))
    return float(np.mean(out))


def register(head: str, ckpt: Path, yaml_path: Path, arch: str) -> str:
    """The fine-tuned one-head model as a ``stems_local`` model pinned to the local files' hashes."""
    name = f"ft_{head}"
    L.MODELS[name] = {"heads": (head,), "chunk": L.MODELS[SLOT[head][0]]["chunk"], **({"arch": "mel"} if arch == "mel" else {}),
                      "ckpt": (Path(ckpt).resolve().as_uri(), sha256_file(ckpt)),
                      "yaml": (Path(yaml_path).resolve().as_uri(), sha256_file(yaml_path))}
    return name


def recipe(parts: dict[str, str]) -> dict:
    """The cascade with the given heads' models swapped: parts = {head: stems_local model name}."""
    base = L.RECIPES["cascade"]
    voc = parts.get("vocals", "syh")
    passes = [(voc, None), (parts.get("drums", "bsr4"), f"{voc}.vocals"), (parts.get("bass", "mega"), None)]
    return {"passes": tuple(passes), "vocals": {f"{voc}.vocals": 1.0}, "drums": f"{parts.get('drums', 'bsr4')}.drums",
            "bass": f"{parts.get('bass', 'mega')}.bass", **{k: v for k, v in base.items() if k not in ("passes", "vocals", "drums", "bass")}}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("clips", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--part", nargs=4, action="append", default=[], metavar=("HEAD", "CKPT", "YAML", "ARCH"))
    a = ap.parse_args(argv)
    meta = json.loads((a.clips / "clips.json").read_text(encoding="utf-8"))
    parts = {h: register(h, Path(c), Path(y), arch) for h, c, y, arch in a.part}
    arms = {"cascade": recipe({})}
    arms.update({f"ft-{h}": recipe({h: n}) for h, n in parts.items()})
    if len(parts) > 1:
        arms["ft-melody"] = recipe(parts)
    L.RECIPES.update(arms)
    done = set()
    if a.out.exists():
        done = {(r["model"], r["clip"]) for r in map(json.loads, a.out.read_text().splitlines())}
    for m in meta:
        d = a.clips / m["id"]
        truth = {k: sf.read(str(d / f"{f}.flac"), dtype="float32", always_2d=True)[0] for k, f in TRUTH.items()}
        loader = Cached()                       # each model pass once per clip, shared between arms
        for arm in arms:
            if (arm, m["id"]) in done:
                continue
            r = L.separate(d / "mixture.flac", a.out.parent / "stems" / m["id"] / arm, {"recipe": arm, "bass": True},
                           model_loader=loader)
            est = {k: sf.read(str(r[k]), dtype="float32", always_2d=True)[0] for k in ("drums", "vocals", "bass", "melody")}
            est["melody"] = est["melody"] - est["bass"]          # four stems: the remainder without the bass
            rows = []
            for k in ("vocals", "drums", "bass", "melody"):
                if not truth[k].any():                            # the track has no such stem
                    continue
                base = {"model": arm, "clip": m["id"], "track": m["track"], "genre": m["genre"],
                        "set": m.get("set", m.get("kind")), "stem": k}
                rows += [{**base, "metric": "sdr", "value": round(sdr(truth[k], est[k]), 3)},
                         {**base, "metric": "si_sdr", "value": round(si_sdr(truth[k], est[k]), 3)}]
            with a.out.open("a", encoding="utf-8") as f:
                f.write("".join(json.dumps(x) + "\n" for x in rows))
            print(arm, m["id"], {x["stem"]: x["value"] for x in rows if x["metric"] == "sdr"}, flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
