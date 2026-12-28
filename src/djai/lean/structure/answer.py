"""One recording and one published text in, sections and timed words out: the command an examiner runs (DJAI-569).

    python -m djai.lean.structure.answer --audio F.wav --reference REF.json --out A.json [--voice V.wav]
    python -m djai.lean.structure.answer --fetch                # every pinned weight, before going offline

``REF.json``: a ``lyrics_ref`` record (``syncedLyrics`` or ``plainLyrics``). ``A.json``::

    {"match": bool,            # the text's words are sung in this recording
     "sections": [{"label": "intro|verse|chorus|break|outro|other", "start_s", "end_s", "sure": bool}],
     "words": [{"start_s", "text", "sure": bool}]}

Runs on the CPU with nothing sent anywhere. The voice is our splitter's vocal head (Mega53, DJAI-628), or ``--voice``,
a voice part already separated from the same recording. ``A.json`` holds lyric text.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import numpy as np

from .. import SAMPLE_RATE
from .acoustic import LANGUAGE_MODELS, RATE, fetch_all, fetch_language
from .folder import VERSION, analyse, bar_levels, models, text_of
from .parts import Grid

SPEECH_MODEL = "large-v3-turbo"
_LABELS = {"intro": "intro", "verse": "verse", "chorus": "chorus", "postchorus": "chorus", "instrumental": "break",
           "outro": "outro"}                  # prechorus, bridge and the rest: "other"
_SCRIPTS = {"ar": re.compile(r"[\u0600-\u06ff]"), "hi": re.compile(r"[\u0900-\u097f]")}


def language_of_text(text: str) -> str | None:
    """The language a text's script already tells: more than half its letters are Arabic or Devanagari."""
    letters = [c for c in text if c.isalpha()]
    for code, script in _SCRIPTS.items():
        if letters and sum(bool(script.match(c)) for c in letters) * 2 > len(letters):
            return code
    return None


def grid_of(downbeats: np.ndarray, seconds: float) -> Grid:
    """One tempo and bar 0 from the tracker's downbeats, carried back to the start of the file."""
    if len(downbeats) < 2:
        return Grid(0.0, 120.0, max(1, int(seconds / 2)))
    bar = float(np.median(np.diff(downbeats)))
    first = float(downbeats[0]) % bar
    return Grid(first, 240.0 / bar, max(1, int((seconds - first) / bar)))


def shape(record: dict) -> dict:
    """The record of ``folder.analyse`` in the examiner's form."""
    sections = [{"label": _LABELS.get(s["label"], "other"), "start_s": s["start_s"], "end_s": s["end_s"],
                 "sure": s["certainty"] == "sure"} for s in record["sections"]]
    words = [{"start_s": w["start_s"], "text": w["w"], "sure": line["certainty"] == "sure"}
             for s in record["sections"] for line in s["lines"] for w in line["words"]]
    return {"match": record["song"] is not None, "sections": sections,
            "words": sorted(words, key=lambda w: w["start_s"])}


def _speech():
    """(language of a voice, its words): faster-whisper, loaded when first needed."""
    loaded: list = []

    def language(voice: np.ndarray) -> str:
        from ..lyrics import detect_language, load_model

        if not loaded:
            loaded.append(load_model(SPEECH_MODEL))
        return detect_language(loaded[0], voice)

    def words(voice: np.ndarray) -> list[dict]:
        import tempfile

        import soundfile as sf

        from ..lyrics import transcribe

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "voice.wav"
            sf.write(path, voice, RATE)
            return transcribe(str(path), model_size=SPEECH_MODEL)["words"]

    return language, words


def split_voice(mix: np.ndarray) -> np.ndarray:
    """``mix``: ``(frames, 2)`` at ``SAMPLE_RATE``. The vocal head of our splitter, about five times real time on four
    CPU cores."""
    from ..splitter_service import model      # deferred: loads torch

    return model.Separator(names=("vocal",)).heads(mix)["vocal"]


def answer(audio_path: Path, reference: dict, *, weights: Path | None = None, voice_path: Path | None = None) -> dict:
    import librosa      # deferred: slow to import

    from ..audio_io import load
    from ..grid import estimate_beats

    mix = load(audio_path, SAMPLE_RATE)
    mono = mix.mean(axis=1)
    vocals = (load(voice_path, SAMPLE_RATE) if voice_path else split_voice(mix)).mean(axis=1)
    vocals = np.pad(vocals, (0, max(0, len(mono) - len(vocals))))[:len(mono)]
    voice = librosa.resample(vocals, orig_sr=SAMPLE_RATE, target_sr=RATE).astype(np.float32)
    grid = grid_of(estimate_beats(str(audio_path))[1], len(mono) / SAMPLE_RATE)
    levels = [bar_levels(mono - vocals, 1.0, SAMPLE_RATE, grid)]
    text = text_of(reference, "given")
    known = language_of_text("\n".join(text.lines)) if text else None
    heard_language, transcribe = _speech()
    hear = models((lambda v: known) if known else heard_language, weights)
    return shape(analyse(voice, grid, levels, [text] if text else [], hear, transcribe))


def fetch_weights(weights: Path | None = None) -> None:
    from beat_this.inference import File2Beats

    from ..lyrics import load_model
    from ..splitter_service import model

    fetch_all(weights)
    model.Separator(names=("vocal",))        # loading it downloads the splitter's pinned weights
    for language in LANGUAGE_MODELS:
        fetch_language(language, weights)
    load_model(SPEECH_MODEL)
    File2Beats(checkpoint_path="final0", device="cpu")          # the beat tracker's own download


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m djai.lean.structure.answer", description=__doc__.split("\n")[0])
    ap.add_argument("--audio", type=Path)
    ap.add_argument("--reference", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--weights", type=Path, help="where the pinned weights are kept")
    ap.add_argument("--fetch", action="store_true", help="download every weight and stop")
    ap.add_argument("--voice", type=Path, help="the recording's voice part, instead of separating it here")
    a = ap.parse_args(argv)
    if a.fetch:
        fetch_weights(a.weights)
        return 0
    if not (a.audio and a.reference and a.out):
        ap.error("--audio, --reference and --out are needed")
    result = answer(a.audio, json.loads(a.reference.read_text(encoding="utf-8")), weights=a.weights, voice_path=a.voice)
    a.out.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    print(f"match {result['match']}, {len(result['sections'])} sections, {len(result['words'])} words, "
          f"structure {VERSION}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
