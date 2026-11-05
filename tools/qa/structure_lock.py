"""Lock structure results on the 40-song corpus: a hash manifest in git, no lyrics.

    structure_lock.py build OUT    rebuild into OUT (a scratch folder: it holds lyrics) and write the manifest
    structure_lock.py check OUT    rebuild into OUT and compare with the manifest; exit 1 on any difference

Every song runs ``run_track(d, offline=True, write=False)`` three ways (``MODES``): as shipped, without
published section labels (the repetition rules decide) and ASR only (the path client uploads take). A hash
covers the exact JSON text, key order included. The output has no timing-only fields, so nothing is excluded
(``fetched_at`` stays inside ``lyrics_ref.json``). ``inputs`` hashes the cached files a song reads: when another
job re-analyses a track the report says inputs changed, which is no verdict on the code.

Reads only while ``structure_features.json`` is current for the grid. A stale cache would be recomputed and
written into ``tracks/NN``, so check that first after a re-analysis. Runs 2 workers on one BLAS thread each.
"""
import hashlib
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

MANIFEST = Path(__file__).with_name("structure_lock.json")
MODES = {"default": {}, "no_labels": {"section_labels": False}, "asr_only": {"use_reference": False}}
INPUT_FILES = ("analysis.json", "asr.json", "asr_mvsep.json", "lyrics_ref.json", "section_ref.json",
               "structure_features.json")
WORKERS = 2


def output_text(st: dict) -> str:
    """The text ``run_track(write=True)`` writes."""
    return json.dumps(st, indent=1, ensure_ascii=False)


def text_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def input_hash(track_dir: Path) -> str:
    """Hash of the cached files a song reads; for the vocal stem its size and time (audio is not re-read)."""
    h = hashlib.sha256()
    for name in INPUT_FILES:
        p = track_dir / name
        h.update(name.encode() + (p.read_bytes() if p.exists() else b"<absent>"))
    record = json.loads((track_dir / "analysis.json").read_text())
    vocals = Path(record.get("stems", {}).get("paths", {}).get("vocals", ""))
    for cand in ([vocals] if vocals.is_absolute() else [track_dir.parent.parent / vocals, track_dir / vocals]):
        if cand.is_file():
            info = cand.stat()
            h.update(f"{info.st_size}:{info.st_mtime_ns}".encode())
            break
    return h.hexdigest()


def compare(locked: dict, current: dict) -> list[str]:
    """Differences between two manifests' ``songs``; empty when every result is identical."""
    out = []
    for song in sorted(set(locked) | set(current)):
        if song not in locked or song not in current:
            out.append(f"{song}: only in {'the rebuild' if song in current else 'the manifest'}")
            continue
        out += [f"{song} {mode}: result changed" for mode in MODES if locked[song][mode] != current[song][mode]]
        if locked[song]["inputs"] != current[song]["inputs"]:
            out.append(f"{song}: inputs changed since the lock (results cannot be compared)")
    return out


def rebuild_song(args: tuple[Path, Path]) -> tuple[str, dict]:
    from djai.lean.structure import run_track

    track_dir, out = args
    row = {"inputs": input_hash(track_dir)}
    for mode, kwargs in MODES.items():
        text = output_text(run_track(track_dir, offline=True, write=False, **kwargs))
        (out / f"{track_dir.name}.{mode}.json").write_text(text, encoding="utf-8")
        row[mode] = text_hash(text)
    return track_dir.name, row


def rebuild_all(out: Path) -> dict:
    tracks = Path(os.environ["DJAI_WORK"]) / "tracks"
    dirs = [d for d in sorted(tracks.iterdir()) if d.name.isdigit() and (d / "analysis.json").exists()]
    out.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(WORKERS) as pool:
        return dict(pool.map(rebuild_song, [(d, out) for d in dirs]))


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[0] not in ("build", "check"):
        print(__doc__)
        return 2
    for var in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):      # the workers inherit this
        os.environ[var] = "1"
    current = rebuild_all(Path(argv[1]))
    if argv[0] == "build":
        MANIFEST.write_text(json.dumps({"songs": current}, indent=1) + "\n", encoding="utf-8")
        print(f"locked {len(current)} songs in {MANIFEST.name}")
        return 0
    problems = compare(json.loads(MANIFEST.read_text(encoding="utf-8"))["songs"], current)
    print("\n".join(problems) if problems else f"identical: {len(current)} songs, {len(MODES)} modes")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
