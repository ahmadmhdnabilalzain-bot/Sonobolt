"""Job resplit-mega: the prepared songs through the splitter service's default recipe, 24-bit FLAC, one
``NN-song.zip`` per song, to the private draft release only: ``instrumental`` and ``beat_bass`` (what the service
delivers) and ``measuring/`` with ``vocals``, ``melody`` and the raw ``drums`` and ``bass`` heads, from which lyrics,
kicks and key are read. One common gain for all files of a song. ``batch.json`` holds numbers only.

    python tools/stemtrain/jobs/resplit.py IN_DIR OUT_DIR --songs 1,2,4 [--deadline EPOCH] [--seconds 8]"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from djai.lean.audio_io import load  # noqa: E402
from djai.lean.splitter_service import cleaning as C, model as M, pipeline as P  # noqa: E402
from splitter_bench import peak_gb, song_file  # noqa: E402

INDEX = "intro-inputs.json"


def out_of_memory(e: BaseException) -> bool:
    """A card or machine that is too small: torch's own error, Python's, or stems_local's "one chunk does not fit"."""
    while e is not None:
        if isinstance(e, MemoryError) or type(e).__name__ == "OutOfMemoryError" or "does not fit" in str(e):
            return True
        e = e.__cause__ or e.__context__
    return False


def run(in_dir: Path, out: Path, songs: list, sep, deadline: float | None = None, seconds: float | None = None) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    rows, failed, remaining, skipped, longest, stopped = [], [], [], [], 300.0, None
    for order in songs:
        target = out / f"{order:02d}-song.zip"
        if target.exists():
            skipped.append(order)
            continue
        if deadline and time.time() + longest > deadline:
            remaining.append(order)
            continue
        work, started = out / f"_{order:02d}", time.time()
        peak_gb(reset=True)
        try:
            mix = load(song_file(in_dir, INDEX, order))
            if seconds:
                mix = mix[len(mix) // 3:][:round(seconds * 44100)]
            got = P.split_span(sep, mix, measuring=True)
            files = P.delivered(got) | {f"measuring/{k}": got[k] for k in ("vocals", "melody")}
            files |= {k: v for k, v in got.items() if k.startswith("measuring/")}
            stems, gain_db, _ = C.common_gain(files)
            P.write_parts(stems, work, ext="flac")
            error = P.vocals_error_db(mix, got["vocals"], work / "instrumental.flac", gain_db)
            with zipfile.ZipFile(out / "part.tmp", "w", zipfile.ZIP_STORED) as z:
                for f in sorted(work.rglob("*.flac")):
                    z.write(f, f.relative_to(work).as_posix())
            (out / "part.tmp").replace(target)
            wall = time.time() - started
            longest = max(longest, 1.5 * wall) if longest != 300.0 else 1.5 * wall
            rows.append({"order": order, "seconds": round(len(mix) / 44100, 1), "wall_s": round(wall, 1),
                         "gain_db": round(gain_db, 6), "residual_db": round(error, 1), "peak_card_gb": peak_gb()})
            print(json.dumps(rows[-1]), flush=True)
        except Exception as e:        # noqa: BLE001 -- the type only; one song must not lose the others
            failed.append({"order": order, "error": type(e).__name__})
            if not rows and out_of_memory(e):      # it does not fit this card or machine: no later song would either
                stopped = "the first song did not fit the memory"
                remaining.extend(songs[songs.index(order) + 1:])
                break
        finally:
            shutil.rmtree(work, ignore_errors=True)
            (out / "part.tmp").unlink(missing_ok=True)
    rep = {"recipe": sep.recipe.name, "songs_asked": songs, "done": [r["order"] for r in rows], "skipped_existing": skipped,
           "remaining": remaining, "failed": failed, "per_song": rows, "stopped": stopped,
           "heads_recipe": len(sep.names)}
    (out / "batch.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    return rep


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("in_dir", type=Path)
    ap.add_argument("out_dir", type=Path)
    ap.add_argument("--songs", required=True)
    ap.add_argument("--deadline", type=float)
    ap.add_argument("--seconds", type=float)
    ap.add_argument("--recipe", default=M.DEFAULT)
    a = ap.parse_args(argv)
    rep = run(a.in_dir, a.out_dir, [int(x) for x in a.songs.split(",")], M.Separator(recipe=a.recipe), a.deadline, a.seconds)
    return 1 if rep["failed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
