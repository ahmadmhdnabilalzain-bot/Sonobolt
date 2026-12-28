"""Upload the owner's own songs for the intro tests to a private DRAFT release and write its index (DJAI-386).

usage: python tools/stemtrain/intro_inputs.py FOLDER [--release djai-private-intro-test-inputs] [--repo OWNER/NAME] [--dry-run]

The job `stems-batch` (tools/runpod/jobs.json) reads only this release; no song that already exists in the project is used.
Every audio file directly in FOLDER (mp3, wav, flac, m4a, aac, ogg, aiff/aif) becomes one asset ``NN-<sha256[:12]>.<ext>`` and one entry
(order = its song id, original filename, sha256, bytes, asset name) of ``intro-inputs.json`` in the same release. Run it again with more
songs: files already in the index (same sha256) keep their id, new ones get the next numbers, nothing is renumbered, so the `songs`
input of a dispatch stays valid. The asset names carry no title, but the index keeps each original file name (private draft release only). The release is created as a draft when it does not exist. Never audio in Git (DJAI-037): a
FOLDER inside this repository is refused. Needs `gh` logged in with write access (the owner's own machine or a session with it).
--dry-run prints what would be uploaded and touches nothing.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

RELEASE = "djai-private-intro-test-inputs"
INDEX = "intro-inputs.json"
AUDIO_EXT = (".mp3", ".wav", ".flac", ".m4a", ".aac", ".ogg", ".aiff", ".aif")
REPO_ROOT = Path(__file__).resolve().parents[2]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def scan(folder: Path) -> list[Path]:
    """Audio files directly in the folder, by name (case-insensitive); a folder inside this repository is refused."""
    folder = folder.resolve()
    if folder == REPO_ROOT or REPO_ROOT in folder.parents:
        raise SystemExit(f"{folder} is inside the repository: audio never goes in Git (DJAI-037); use a folder outside it")
    if not folder.is_dir():
        raise SystemExit(f"{folder} is not a folder")
    files = sorted((p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in AUDIO_EXT), key=lambda p: p.name.lower())
    if not files:
        raise SystemExit(f"no audio files ({', '.join(AUDIO_EXT)}) directly in {folder}")
    return files


def build_index(existing: dict | None, files: list[Path], hashes: dict | None = None) -> tuple[dict, list[dict]]:
    """(the new index, the entries that are new). Known sha256 keep their order; new files take max order + 1 in name order."""
    entries = list((existing or {}).get("files") or [])
    known = {e["sha256"] for e in entries}
    nxt = max([e["order"] for e in entries], default=0) + 1
    new = []
    for p in files:
        digest = (hashes or {}).get(p) or sha256(p)
        if digest in known:
            continue
        known.add(digest)
        e = {"order": nxt, "filename": p.name, "sha256": digest, "bytes": p.stat().st_size,
             "asset": {"name": f"{nxt:02d}-{digest[:12]}{p.suffix.lower()}"}}
        entries.append(e)
        new.append(e)
        nxt += 1
    return {"release": RELEASE, "files": entries}, new


def gh(args: list[str], run=subprocess.run, check=True):
    return run(["gh", *args], capture_output=True, text=True, check=check)


def find_release(release: str, repo: str, run=subprocess.run, max_pages: int = 10) -> dict | None:
    """The release named `release` (tag_name or name), drafts included, by listing the repository's releases: `gh release view/download <tag>`
    does not find a draft that has no git tag. (The same rule as tools/runpod/runner.py find_release.)"""
    for page in range(1, max_pages + 1):
        r = run(["gh", "api", f"repos/{repo}/releases?per_page=100&page={page}"], capture_output=True, text=True)
        if r.returncode != 0:
            return None
        try:
            rows = json.loads(r.stdout or "[]")
        except ValueError:
            return None
        for rel in rows:
            if release in (rel.get("tag_name"), rel.get("name")):
                return rel
        if len(rows) < 100:
            return None
    return None


def existing_index(release: str, repo: str, run=subprocess.run) -> dict | None:
    """The release's current index, or None when the release or the index does not exist."""
    rel = find_release(release, repo, run)
    asset = next((a for a in (rel or {}).get("assets") or [] if a.get("name") == INDEX), None)
    if asset is None:
        return None
    r = run(["gh", "api", "-H", "Accept: application/octet-stream", f"repos/{repo}/releases/assets/{asset['id']}"], capture_output=True, text=True)
    try:
        return json.loads(r.stdout) if r.returncode == 0 else None
    except ValueError:
        return None


def release_exists(release: str, repo: str, run=subprocess.run) -> bool:
    return find_release(release, repo, run) is not None


def upload(folder: Path, release: str = RELEASE, repo: str | None = None, dry_run: bool = False, run=subprocess.run) -> dict:
    files = scan(folder)
    repo = repo or json.loads(gh(["repo", "view", "--json", "nameWithOwner"], run).stdout)["nameWithOwner"]
    have = None if dry_run and not release_exists(release, repo, run) else existing_index(release, repo, run)
    index, new = build_index(have, files)
    print(f"{len(files)} audio file(s) in {folder}; {len(new)} new, {len(files) - len(new)} already in the index; release {release}")
    for e in new:
        print(f"  song {e['order']} -> {e['asset']['name']} ({e['bytes']} bytes)")          # no file name: the log is public
    if dry_run:
        print("dry run: nothing uploaded")
        return index
    if not release_exists(release, repo, run):
        gh(["release", "create", release, "-R", repo, "--draft", "--title", release,
            "--notes", "The owner's own songs for the intro tests (DJAI-386). Private. Never in Git."], run)
    by_name = {p.name: p for p in files}
    with tempfile.TemporaryDirectory() as d:
        for e in new:                       # the asset is named for its order and hash (the index, not the asset name, keeps the original file name)
            src = by_name[e["filename"]]
            dst = Path(d) / e["asset"]["name"]
            try:
                dst.symlink_to(src.resolve())
            except OSError:                 # no symlinks (Windows without the right): copy
                import shutil
                shutil.copy2(src, dst)
            gh(["release", "upload", release, "-R", repo, str(dst)], run)
        (Path(d) / INDEX).write_text(json.dumps(index, indent=1, ensure_ascii=False), encoding="utf-8")
        gh(["release", "upload", release, "-R", repo, "--clobber", str(Path(d) / INDEX)], run)       # the index last: it lists only uploaded songs
    print(f"index now lists {len(index['files'])} song(s); the `songs` input of a stems-batch dispatch takes these numbers")
    return index


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("folder", type=Path)
    ap.add_argument("--release", default=RELEASE)
    ap.add_argument("--repo", default=None, help="OWNER/NAME (default: the repository of the current directory)")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    upload(a.folder, a.release, a.repo, a.dry_run)
    return 0


if __name__ == "__main__":
    sys.exit(main())
