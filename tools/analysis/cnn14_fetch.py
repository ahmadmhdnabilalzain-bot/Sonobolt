#!/usr/bin/env python3
"""Fetch the PANNs Cnn14 checkpoint, build the model directory `tagger.py` expects, and put it in a PRIVATE draft release.

Runs on a GitHub-hosted runner (`.github/workflows/cnn14-fetch.yml`, dispatched by hand), never in Git: the weights go only
to the draft release `djai-private-models`. Fails closed at every step:

  * the checkpoint must match the size and MD5 that `tagger.py` pins (`CHECKPOINT_BYTES`, `CHECKPOINT_MD5`) or it is moved
    to `.bad` and nothing is built;
  * `labels.csv` must have exactly the 527 AudioSet rows, `ontology.json` must be a JSON list;
  * the finished directory must pass `tagger.installed_manifest` (every asset's size and SHA-256 against the manifest);
  * the destination must be outside any git work tree; the release must already be a draft or is created as one, and a
    published (public) release of that name is refused.

Licences: the checkpoint is CC-BY-4.0 (Zenodo 3987831, notice in third_party/panns-cnn14/NOTICE.md); `labels.csv` is
the class list of the MIT-licensed audioset_tagging_cnn repo at the commit `tagger.py` cites; `ontology.json` is Google's
AudioSet ontology, which Google publishes under CC BY-SA 4.0. `tagger.ASSETS` requires the file although nothing reads
it; it is fetched unaltered, stays in the private directory and is never redistributed here.

Limits: `labels.csv` and `ontology.json` are not pinned by hash (their published hashes were not available when this was
written); their SHA-256 is written to the manifest and printed, so a later change is visible and can be pinned.
Standard library plus the repo's `djai.lean.tagger` (no torch needed). Usage:
  PYTHONPATH=src python tools/analysis/cnn14_fetch.py --dest "$RUNNER_TEMP/cnn14" --upload
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import shutil
import subprocess
import sys
import tarfile
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from tools.analysis.fetch_open_data import Refused, fetch_file, inside_git_worktree  # noqa: E402

from djai.lean import tagger  # noqa: E402

REPO = "ahmadmhdnabilalzain-bot/Sonobolt"
RELEASE = "djai-private-models"
ASSET = "panns-cnn14-model.tar.gz"
CHECKPOINT_URL = "https://zenodo.org/records/3987831/files/Cnn14_mAP%3D0.431.pth?download=1"
_AUDIOSET_CNN = "https://raw.githubusercontent.com/qiuqiangkong/audioset_tagging_cnn/d2f4b8c18eab44737fcc0de1248ae21eb43f6aa4"
LABELS_URL = f"{_AUDIOSET_CNN}/metadata/class_labels_indices.csv"
ONTOLOGY_URL = "https://raw.githubusercontent.com/audioset/ontology/master/ontology.json"
LICENSE_MIT = HERE.parents[1] / "third_party" / "panns-cnn14" / "LICENSE.MIT"


def http_get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "cnn14-fetch"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read()


def check_labels(data: bytes) -> None:
    rows = list(csv.DictReader(io.StringIO(data.decode("utf-8"))))
    if len(rows) != tagger.CLASSES or [int(r["index"]) for r in rows] != list(range(tagger.CLASSES)) \
            or not all(r.get("display_name") for r in rows):
        raise Refused(f"labels.csv is not the {tagger.CLASSES} ordered AudioSet rows")


def check_ontology(data: bytes) -> None:
    if not isinstance(json.loads(data.decode("utf-8")), list):
        raise Refused("ontology.json is not a JSON list")


def build_model_dir(dest: Path, get=http_get, fetch=fetch_file) -> dict:
    """Download and verify everything into ``dest`` and return the manifest. Raises ``Refused`` on any mismatch."""
    dest.mkdir(parents=True, exist_ok=True)
    fetch({"url": CHECKPOINT_URL, "name": "checkpoint.pth", "size": tagger.CHECKPOINT_BYTES, "md5": tagger.CHECKPOINT_MD5}, dest)
    labels, ontology = get(LABELS_URL), get(ONTOLOGY_URL)
    check_labels(labels)
    check_ontology(ontology)
    (dest / "labels.csv").write_bytes(labels)
    (dest / "ontology.json").write_bytes(ontology)
    shutil.copyfile(LICENSE_MIT, dest / "LICENSE.MIT")
    assets = {}
    for name in tagger.ASSETS:
        f = dest / name
        assets[name] = {"bytes": f.stat().st_size, "sha256": hashlib.sha256(f.read_bytes()).hexdigest()}
    manifest = {"checkpoint_publisher_md5": tagger.CHECKPOINT_MD5, "classes": tagger.CLASSES, "assets": assets,
                "sources": {"checkpoint": CHECKPOINT_URL, "labels": LABELS_URL, "ontology": ONTOLOGY_URL}}
    (dest / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    if tagger.installed_manifest(dest) is None:        # raises if any asset disagrees with the manifest
        raise Refused("the built directory did not pass tagger.installed_manifest")
    return manifest


def ensure_draft(tag: str, run=subprocess.run) -> None:
    """The release must be a draft (private). Creates it as a draft when absent; a published release is refused."""
    r = run(["gh", "release", "view", tag, "-R", REPO, "--json", "isDraft", "-q", ".isDraft"], capture_output=True, text=True)
    if r.returncode == 0:
        if r.stdout.strip() != "true":
            raise Refused(f"release {tag} is published, not a draft: refusing to upload weights")
        return
    c = run(["gh", "release", "create", tag, "-R", REPO, "--draft", "--title", tag,
             "--notes", "Private model files. Never in Git."], capture_output=True, text=True)
    if c.returncode != 0:
        raise Refused(f"could not create the draft release {tag}")


def upload(dest: Path, tag: str = RELEASE, run=subprocess.run) -> str:
    ensure_draft(tag, run)
    archive = dest.parent / ASSET
    with tarfile.open(archive, "w:gz") as tar:
        for name in (*tagger.ASSETS, "manifest.json"):
            tar.add(dest / name, arcname=name)
    r = run(["gh", "release", "upload", tag, str(archive), "--clobber", "-R", REPO], capture_output=True, text=True)
    if r.returncode != 0:
        raise Refused(f"upload to {tag} failed (exit {r.returncode})")
    return f"{tag}/{ASSET}"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dest", required=True, type=Path, help="model directory to build (outside any git work tree)")
    ap.add_argument("--upload", action="store_true", help=f"upload the directory to the private draft release {RELEASE}")
    a = ap.parse_args(argv)
    try:
        if inside_git_worktree(a.dest):
            raise Refused("destination is inside a git work tree")
        manifest = build_model_dir(a.dest)
        print("verified:", json.dumps({k: v["sha256"] for k, v in manifest["assets"].items()}, indent=1))
        if a.upload:
            print("uploaded:", upload(a.dest))
    except Refused as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    except OSError as e:
        print(f"FAILED: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
