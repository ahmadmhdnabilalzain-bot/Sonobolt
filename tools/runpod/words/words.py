"""Word times for vocal stems (``NN.flac``), with the engine's own transcriber (``djai.lean.lyrics.transcribe``).

    python tools/runpod/words/words.py IN_DIR OUT_DIR [--device cuda] [--deadline EPOCH] [--seconds S] [--limit N]

Writes ``NN-words.json`` per song and ``batch.json``. Times are on the ORIGINAL song's clock (the engine transcribes its
remade copy during a build). Words are estimates; on a GPU the model runs in float16, on the CPU in int8, so the two can
differ. Nothing printed holds a word, a title or an error message: the run log is public.
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
import time
from pathlib import Path


def use_gpu() -> None:
    """``lyrics.load_model`` asks for the CPU; here the same calls load on the GPU."""
    import faster_whisper

    real = faster_whisper.WhisperModel

    def on_gpu(size, device="cpu", compute_type="int8", **kw):
        return real(size, device="cuda", compute_type="float16", **kw)

    faster_whisper.WhisperModel = on_gpu


def run(songs: list[Path], out: Path, transcribe, *, device: str, deadline: float | None, now=time.time) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    report = {"device": device, "done": [], "failed": [], "remaining": [], "seconds": {}}
    longest = 0.0
    for path in songs:
        n = int(path.stem)
        if deadline is not None and now() + 1.5 * longest >= deadline:        # a song that would be cut off is not begun
            report["remaining"].append(n)
            continue
        t0 = now()
        try:
            got = transcribe(path)
        except Exception as exc:     # noqa: BLE001 - one song must not lose the others; the type only, the log is public
            print(f"song {n}: failed ({type(exc).__name__})", flush=True)
            report["failed"].append(n)
            continue
        took = round(now() - t0, 1)
        longest = max(longest, took)
        record = {"song": n, "device": device, "compute": "float16" if device == "cuda" else "int8",
                  "clock": "original song", **{k: got[k] for k in ("model", "language", "words")}}
        (out / f"{n:02d}-words.json").write_text(json.dumps(record, ensure_ascii=False), encoding="utf-8")
        report["done"].append(n)
        report["seconds"][n] = took
        print(f"song {n}: {len(got['words'])} words in {took} s", flush=True)
    (out / "batch.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    return report


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("in_dir", type=Path)
    ap.add_argument("out_dir", type=Path)
    ap.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    ap.add_argument("--deadline", type=float, default=None)
    ap.add_argument("--seconds", type=float, default=None, help="rehearsal: only the start of each song")
    ap.add_argument("--limit", type=int, default=None)
    a = ap.parse_args(argv)
    songs = sorted(a.in_dir.glob("*.flac"), key=lambda p: int(p.stem))[: a.limit]
    if not songs:
        print("no vocal stems in the inputs", flush=True)
        return 1
    if a.device == "cuda":
        use_gpu()
    from djai.lean import audio_io, lyrics

    def transcribe(path: Path) -> dict:
        if a.seconds is None:
            return lyrics.transcribe(str(path))
        with tempfile.TemporaryDirectory() as tmp:
            short = Path(tmp) / "short.wav"
            audio_io.save_wav(short, audio_io.load(path, rate=16000)[: int(a.seconds * 16000)], 16000)
            return lyrics.transcribe(str(short))

    report = run(songs, a.out_dir, transcribe, device=a.device, deadline=a.deadline)
    print(f"done {len(report['done'])}, failed {len(report['failed'])}, remaining {len(report['remaining'])}", flush=True)
    return 1 if report["failed"] or not report["done"] else 0


if __name__ == "__main__":
    sys.exit(main())
