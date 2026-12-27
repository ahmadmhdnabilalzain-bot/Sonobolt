"""Independent analysis programs as comparison columns of the scoreboard.

TEST TOOLS ONLY: never shipped, never a product requirement, never imported by ``src/djai``. They live in their own
virtual environment (``tools/analysis/requirements-compare.txt``); importing this module needs none of them.

    <cmpvenv>/bin/python -m tools.analysis.comparators --program librosa|essentia|aubio <audio> [<audio> ...]

prints one JSON line per file: ``{"audio", "prediction", "seconds", "error"}``. ``prediction`` has the keys of
``cases.empty_prediction()``; ``None`` = the program does not give that value (or the file failed). ``seconds`` is the
wall time of decoding and analysis (the first file of a run also pays the program's import and warm-up).

What each column gives, always with the program's default settings:

* librosa  — ``beat.beat_track``: bpm, beats. It has no key estimator, so no key.
* essentia — ``RhythmExtractor2013`` (multifeature): bpm, beats. ``KeyExtractor`` (signal templates): key.
  No pretrained TensorFlow/SVM model is used (those have non-commercial licences).
* aubio    — ``tempo``: bpm, beats. Its default silence gate drops beats that fall on (near) digital silence.

None of them gives downbeats, sections or vocal spans. All three get their samples from the same ``ffmpeg`` decode
(mono float32), so the columns do not differ by decoder and compressed formats work with the source-built aubio.
"""
from __future__ import annotations

import argparse
import importlib
import json
import os
import subprocess
import sys
import time

from tools.analysis.cases import empty_prediction

# Read from the package metadata of the versions in requirements-compare.txt.
LICENCES = {
    "librosa": {"version": "0.11.0", "licence": "ISC"},
    "essentia": {"version": "2.1b6.dev1389", "licence": "AGPL-3.0-only"},
    "aubio": {"version": "0.4.9", "licence": "GPL-3.0-or-later"},
}
PROGRAMS = tuple(LICENCES)


def _decode(audio_path: str, sr: int):
    """Mono float32 samples at ``sr``, decoded by the system ffmpeg."""
    import numpy as np

    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-i", os.path.abspath(audio_path),
           "-map", "0:a:0", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"]
    run = subprocess.run(cmd, capture_output=True, check=False)
    if run.returncode:
        raise RuntimeError(f"ffmpeg: {run.stderr.decode(errors='replace').strip()[-300:]}")
    samples = np.frombuffer(run.stdout, dtype=np.float32).copy()
    if not samples.size:
        raise RuntimeError("no audio samples")
    return samples


def _rhythm(bpm, beats) -> dict:
    bpm = float(bpm)
    return {"bpm": bpm if bpm > 0 else None, "beats": [float(t) for t in beats]}


def _librosa(audio_path: str) -> dict:
    import librosa
    import numpy as np

    sr = 22050
    tempo, beats = librosa.beat.beat_track(y=_decode(audio_path, sr), sr=sr, units="time")
    return _rhythm(np.atleast_1d(tempo)[0], beats)


def _essentia(audio_path: str) -> dict:
    import essentia
    import essentia.standard as es

    essentia.log.infoActive = False
    samples = _decode(audio_path, 44100)  # RhythmExtractor2013 expects 44.1 kHz
    bpm, beats, *_ = es.RhythmExtractor2013(method="multifeature")(samples)
    key, scale, _strength = es.KeyExtractor(sampleRate=44100)(samples)
    return {**_rhythm(bpm, beats), "key": f"{key} {scale}"}


def _aubio(audio_path: str) -> dict:
    import aubio
    import numpy as np

    sr, win, hop = 44100, 1024, 512
    samples = _decode(audio_path, sr)
    samples = np.pad(samples, (0, -samples.size % hop))
    tracker = aubio.tempo("default", win, hop, sr)
    beats = [tracker.get_last_s() for i in range(0, samples.size, hop) if tracker(samples[i:i + hop])[0]]
    return _rhythm(tracker.get_bpm(), beats)


_RUN = {"librosa": _librosa, "essentia": _essentia, "aubio": _aubio}
_MODULE = {"librosa": "librosa", "essentia": "essentia.standard", "aubio": "aubio"}


def available(program: str) -> bool:
    """True when ``program`` imports in this interpreter (and ffmpeg can be run)."""
    from shutil import which

    if program not in _RUN or which("ffmpeg") is None:
        return False
    try:
        importlib.import_module(_MODULE[program])
    except ImportError:
        return False
    return True


def predict(program: str, audio_path) -> dict:
    """The prediction of one program for one file. Raises when the program is missing or fails."""
    if program not in _RUN:
        raise ValueError(f"unknown program {program!r}; one of {PROGRAMS}")
    return {**empty_prediction(), **_RUN[program](str(audio_path))}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Run one comparison program; one JSON line per file.")
    ap.add_argument("--program", required=True, choices=PROGRAMS)
    ap.add_argument("audio", nargs="+")
    args = ap.parse_args(argv)
    # The C/C++ libraries log to stdout; keep it clean for the JSON lines.
    sys.stdout.flush()
    out = os.fdopen(os.dup(1), "w", encoding="utf-8")
    os.dup2(2, 1)
    failed = 0
    try:
        for audio in args.audio:
            start = time.perf_counter()
            prediction, error = empty_prediction(), None
            try:
                prediction = predict(args.program, audio)
            except Exception as exc:  # one bad file must not stop the run
                error, failed = f"{type(exc).__name__}: {exc}", failed + 1
            line = {"audio": audio, "prediction": prediction,
                    "seconds": round(time.perf_counter() - start, 3), "error": error}
            print(json.dumps(line, allow_nan=False), file=out, flush=True)
    finally:
        sys.stdout.flush()
        os.dup2(out.fileno(), 1)
        out.close()
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
