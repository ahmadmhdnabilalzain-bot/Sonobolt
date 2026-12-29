"""The paid test of the splitter service (job splitter-bench, tools/runpod/jobs.json): the service's own code on a
24 GB card. ``--equal OUT.json``: on a 10 s clip, the four heads of the trimmed model equal the same heads of the full
53-head model (under -80 dB). Otherwise, per song: seconds whole, seconds for two 25 s windows, peak card memory,
peak level, gain, sum error, cost. Songs are named by release and order number only; no title is read into any output.

    python tools/stemtrain/jobs/splitter_bench.py IN_DIR OUT_DIR [--seconds 8]     # --seconds: rehearsal clip
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import time
import zipfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "src"))
from djai.lean.audio_io import load  # noqa: E402
from djai.lean.splitter_service import model as M, pipeline as P  # noqa: E402

SONGS = (("intro", "intro-inputs.json", 36), ("intro", "intro-inputs.json", 46), ("intro", "intro-inputs.json", 48),
         ("playlist", "playlist24-inputs.json", 21))
WINDOW_S = 25.0
RATE = 44100


def song_file(in_dir: Path, index: str, order: int) -> Path:
    """The song's file, sha256-checked against its release's index. Messages carry numbers only."""
    entry = next((f for f in json.loads((in_dir / index).read_text(encoding="utf-8"))["files"] if f["order"] == order), None)
    if entry is None:
        raise ValueError(f"song {order} is not in {index}")
    asset = entry.get("asset")
    name = asset["name"] if isinstance(asset, dict) else entry.get("file") or entry.get("name")
    path = in_dir / str(name)
    if not path.is_file():
        raise ValueError(f"song {order} of {index} is not in the inputs")
    if entry.get("sha256") and hashlib.sha256(path.read_bytes()).hexdigest() != entry["sha256"]:
        raise ValueError(f"song {order} of {index}: sha256 differs from the index")
    return path


def peak_gb(reset: bool = False):
    try:
        import torch
        if not torch.cuda.is_available():
            return None
        if reset:
            torch.cuda.reset_peak_memory_stats()
            return None
        return round(torch.cuda.max_memory_reserved() / 2 ** 30, 2)
    except ImportError:
        return None


def diff_db(a: np.ndarray, b: np.ndarray) -> float:
    return float(10 * np.log10((np.sum((a - b) ** 2) + 1e-20) / (np.sum(a ** 2) + 1e-20)))


def equal(out: Path) -> int:
    """The recipe's heads alone against the same heads with all of the config's read, same 10 s clip, with the time and
    card memory of each (10 s is one batch of chunks, so a long song needs no more of the card)."""
    import yaml
    from djai.lean import stems_local as L
    rng = np.random.default_rng(0)
    t = np.arange(10 * RATE) / RATE
    clip = 0.2 * np.sin(2 * np.pi * 110 * t) + 0.1 * np.sin(2 * np.pi * 440 * t) + 0.3 * rng.standard_normal(len(t)) * (t % 0.5 < 0.03)
    clip = np.stack([clip, 0.8 * clip], 1).astype(np.float32)
    cfg_path = L._weights_dir(L.SETTINGS) / L.file_name("mega", L.MODELS["mega"]["yaml"][0])
    class Loader(yaml.SafeLoader):
        pass
    Loader.add_constructor("tag:yaml.org,2002:python/tuple", lambda ld, n: tuple(ld.construct_sequence(n)))

    def run(sep):
        peak_gb(reset=True)
        t0 = time.perf_counter()
        got = sep.heads(clip)
        return got, round(time.perf_counter() - t0, 2), peak_gb()
    sep = M.Separator()                                      # the default recipe's heads; fetches the pinned files
    trimmed, seconds, card = run(sep)
    names = tuple(yaml.load(cfg_path.read_text(encoding="utf-8"), Loader=Loader)["training"]["instruments"])  # noqa: S506
    del sep
    full, seconds_full, card_full = run(M.Separator(names=names))
    per = {k: round(diff_db(full[k], v), 1) for k, v in trimmed.items() if np.any(full[k])}
    worst = max(per.values()) if per else 0.0
    rec = {"heads_full": len(names), "heads_recipe": len(trimmed), "difference_db": {"mix": worst}, "pass": worst < -80,
           "seconds_recipe": seconds, "seconds_full": seconds_full, "card_gb_recipe": card, "card_gb_full": card_full}
    out.write_text(json.dumps(rec, indent=1))
    print(json.dumps(rec))
    return 0 if rec["pass"] else 1


def bench(in_dir: Path, out: Path, seconds: float | None, usd_per_hr: float, songs=SONGS, sep=None) -> int:
    out.mkdir(parents=True, exist_ok=True)
    sep = sep or M.Separator()
    rows, failed = [], []
    for release, index, order in songs[:1] if seconds else songs:
        tag = f"{release}-{order:02d}"
        work = out / "_w" / tag
        try:
            mix = load(song_file(in_dir, index, order))
            if seconds:
                mix = mix[len(mix) // 3:][:round(seconds * RATE)]
            peak_gb(reset=True)
            whole = P.split(sep, mix, work / "whole")
            dur = len(mix) / RATE
            span = min(WINDOW_S, dur / 2)
            windows = [(s, s + span) for s in (0.25 * (dur - span), 0.65 * (dur - span))]
            win = [P.split(sep, mix, work / f"window{i + 1}", w) for i, w in enumerate(windows)]
            wsec = round(sum(w["seconds"] for w in win), 2)
            rows.append({"song": tag, "song_s": round(dur, 1), "whole": whole, "windows_25s": win, "windows_seconds": wsec,
                         "peak_card_gb": peak_gb(), "cost_usd_whole": round(whole["seconds"] / 3600 * usd_per_hr, 5),
                         "cost_usd_windows": round(wsec / 3600 * usd_per_hr, 5)})
            with zipfile.ZipFile(out / f"{tag}.zip", "w", zipfile.ZIP_STORED) as z:
                for f in sorted(work.rglob("*.wav")):
                    z.write(f, f.relative_to(work).as_posix())
        except Exception as e:        # noqa: BLE001 -- one song must not lose the others; the type only, never a name
            failed.append({"song": tag, "error": type(e).__name__})
        shutil.rmtree(work, ignore_errors=True)
    shutil.rmtree(out / "_w", ignore_errors=True)
    rec = {"device": sep.device, "usd_per_hr_upper_bound": usd_per_hr, "songs": rows, "failed": failed,
           "note": "cost = split seconds x price; model load and idle time are not in it"}
    (out / "splitter_bench.json").write_text(json.dumps(rec, indent=1))
    print(json.dumps(rec, indent=1))
    return 1 if failed or not rows else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("in_dir", nargs="?", type=Path)
    ap.add_argument("out_dir", nargs="?", type=Path)
    ap.add_argument("--equal", type=Path)
    ap.add_argument("--seconds", type=float)
    ap.add_argument("--usd-per-hr", type=float, default=0.82)
    a = ap.parse_args(argv)
    if a.equal:
        return equal(a.equal)
    return bench(a.in_dir, a.out_dir, a.seconds, a.usd_per_hr)


if __name__ == "__main__":
    raise SystemExit(main())
