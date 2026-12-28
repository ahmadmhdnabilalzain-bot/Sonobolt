"""One recording and one published text in, sections and timed words out: the command an examiner runs (DJAI-569).

    python -m djai.lean.structure.answer --measurement --audio F.wav --reference REF.json --out A.json
    python -m djai.lean.structure.answer --measurement --fetch                # every pinned weight, before going offline

``REF.json``: a ``lyrics_ref`` record (``syncedLyrics`` or ``plainLyrics``). ``A.json``::

    {"match": bool,            # the text's words are sung in this recording
     "sections": [{"label": "intro|verse|chorus|break|outro|other", "start_s", "end_s", "sure": bool}],
     "words": [{"start_s", "text", "sure": bool}]}

Runs on the CPU with nothing sent anywhere. It separates the voice itself, with weights that are for testing only
(``voice``): this command measures, it is not a way to prepare a customer's song. It therefore refuses to run unless
told it is a measurement, by ``--measurement`` or ``DJAI_MEASUREMENT=1``. ``A.json`` holds lyric text.
"""
from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path

import numpy as np

from .acoustic import LANGUAGE_MODELS, RATE, fetch_all, fetch_language
from .folder import VERSION, analyse, bar_levels, models, text_of
from .parts import Grid
from .voice import SEPARATION_RATE, fetch_model, separate_voice

SPEECH_MODEL = "large-v3-turbo"
REFUSAL = ("refused: this command separates the voice with HDemucs weights whose author allows scientific use only "
           "(third_party/hdemucs-musdb/NOTICE.md). Nothing that ships may use them; for a customer's song use "
           "djai.lean.structure.folder. To measure, say so: --measurement or DJAI_MEASUREMENT=1.")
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


def require_measurement(told: bool = False) -> None:
    if not (told or os.environ.get("DJAI_MEASUREMENT") == "1"):
        raise PermissionError(REFUSAL)


def answer(audio_path: Path, reference: dict, *, weights: Path | None = None, measurement: bool = False) -> dict:
    require_measurement(measurement)
    import librosa      # deferred: slow to import

    from ..grid import estimate_beats

    mix = np.atleast_2d(librosa.load(str(audio_path), sr=SEPARATION_RATE, mono=False)[0])
    mono = mix.mean(axis=0)
    vocals = separate_voice(mix, weights)
    voice = librosa.resample(vocals, orig_sr=SEPARATION_RATE, target_sr=RATE).astype(np.float32)
    grid = grid_of(estimate_beats(str(audio_path))[1], len(mono) / SEPARATION_RATE)
    levels = [bar_levels(mono - vocals, 1.0, SEPARATION_RATE, grid)]
    text = text_of(reference, "given")
    known = language_of_text("\n".join(text.lines)) if text else None
    heard_language, transcribe = _speech()
    hear = models((lambda v: known) if known else heard_language, weights)
    return shape(analyse(voice, grid, levels, [text] if text else [], hear, transcribe))


def fetch_weights(weights: Path | None = None) -> None:
    from beat_this.inference import File2Beats

    from ..lyrics import load_model

    fetch_all(weights)
    fetch_model(weights)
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
    ap.add_argument("--measurement", action="store_true", help="this run measures; no customer's song")
    a = ap.parse_args(argv)
    try:
        require_measurement(a.measurement)
    except PermissionError as exc:
        ap.error(str(exc))
    if a.fetch:
        fetch_weights(a.weights)
        return 0
    if not (a.audio and a.reference and a.out):
        ap.error("--audio, --reference and --out are needed")
    result = answer(a.audio, json.loads(a.reference.read_text(encoding="utf-8")), weights=a.weights, measurement=True)
    a.out.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    print(f"match {result['match']}, {len(result['sections'])} sections, {len(result['words'])} words, "
          f"structure {VERSION}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
