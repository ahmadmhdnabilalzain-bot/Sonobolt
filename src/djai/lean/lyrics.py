"""Word timestamps from the separated vocal stem (faster-whisper).

Method: faster-whisper with word timestamps and VAD on the HTDemucs vocal
stem. Output words are *estimates* from this edition's audio; they are used
only as repetition evidence (which bars share the same words), not as truth.
Limits: ASR quality varies by language/model size; dialect Arabic and dense
rap are weaker; hallucinated words in quiet passages are possible (VAD and a
vocal-level gate reduce, not remove, this).
"""
from __future__ import annotations

import re
import unicodedata

import numpy as np


def transcribe(vocals_path: str, model_size: str = "large-v3-turbo", language: str | None = None,
               vad: bool = False) -> dict:
    from faster_whisper import WhisperModel

    from .audio_io import load

    audio = load(vocals_path, rate=16000).mean(axis=1).astype(np.float32)
    model = WhisperModel(model_size, device="cpu", compute_type="int8")
    if language is None:
        language = detect_language(model, audio)
    segments, info = model.transcribe(audio, language=language, word_timestamps=True,
                                      vad_filter=vad, beam_size=5,
                                      condition_on_previous_text=False)
    words = []
    for seg in segments:
        for w in seg.words or []:
            words.append({"start": float(w.start), "end": float(w.end),
                          "word": w.word.strip(), "p": float(w.probability)})
    return {"model": f"faster-whisper-{model_size}", "language": info.language,
            "language_probability": float(info.language_probability), "words": words}


def detect_language(model, audio: np.ndarray, rate: int = 16000, windows: int = 5) -> str:
    """Vote over the loudest 30 s vocal windows (the song start is often silent)."""
    win = 30 * rate
    n = len(audio) // win
    if n == 0:
        return model.detect_language(audio)[0]
    energy = [float(np.mean(audio[i * win:(i + 1) * win] ** 2)) for i in range(n)]
    votes: dict[str, float] = {}
    for i in np.argsort(energy)[::-1][:windows]:
        lang, prob, _ = model.detect_language(audio[i * win:(i + 1) * win])
        votes[lang] = votes.get(lang, 0.0) + prob
    return max(votes, key=votes.get)


_PUNCT = re.compile(r"[^\w\s]", re.UNICODE)


def normalize(word: str) -> str:
    w = unicodedata.normalize("NFKC", word).lower()
    w = _PUNCT.sub("", w)
    # Arabic: drop diacritics/tatweel, unify alef forms
    w = re.sub(r"[ً-ٟـ]", "", w)
    w = re.sub(r"[آأإ]", "ا", w)
    return w.strip()


# Whisper's well-known hallucinations on music/silence (YouTube-caption artefacts)
HALLUCINATIONS = ("اشتركوا في القناة", "اشترك في القناة", "ترجمة", "نانسي قنقر", "شكرا للمشاهدة",
                  "thanks for watching", "thank you for watching", "subscribe", "sous-titres",
                  "sous-titrage", "amara.org", "untertitel", "subtítulos", "موسيقى", "music",
                  "musique", "música")


def drop_hallucinations(words: list[dict]) -> list[dict]:
    """Remove words belonging to known caption-artefact phrases."""
    text = [normalize(w["word"]) for w in words]
    bad = np.zeros(len(words), bool)
    for phrase in HALLUCINATIONS:
        toks = [normalize(t) for t in phrase.split()]
        k = len(toks)
        for i in range(len(words) - k + 1):
            if text[i:i + k] == toks:
                bad[i:i + k] = True
    return [w for w, b in zip(words, bad) if not b]


def bar_tokens(words: list[dict], bar_times: np.ndarray, min_prob: float = 0.3,
               vocal_active: np.ndarray | None = None) -> list[list[str]]:
    """Normalized tokens whose start falls in each bar. Words in bars where the
    vocal stem is inactive are dropped (ASR hallucinates over instrumentals)."""
    out: list[list[str]] = [[] for _ in range(len(bar_times) - 1)]
    for w in drop_hallucinations(words):
        if w["p"] < min_prob:
            continue
        k = int(np.searchsorted(bar_times, w["start"], side="right")) - 1
        if 0 <= k < len(out):
            if vocal_active is not None and not vocal_active[k]:
                continue
            t = normalize(w["word"])
            if t:
                out[k].append(t)
    return out
