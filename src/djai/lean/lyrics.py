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
               vad: bool = False, window_s: float = 30.0, hop_s: float = 25.0) -> dict:
    """Transcribe in overlapping windows so one decoding failure (a hallucination
    loop, or Whisper going silent) cannot wipe out the rest of the song. Windows
    whose vocal stem is near-silent are skipped. Words in window overlaps are
    kept from the window where they are furthest from an edge."""
    from faster_whisper import WhisperModel

    from .audio_io import load

    rate = 16000
    audio = load(vocals_path, rate=rate).mean(axis=1).astype(np.float32)
    model = WhisperModel(model_size, device="cpu", compute_type="int8")
    if language is None:
        language = detect_language(model, audio)
    total = len(audio) / rate
    rms = float(np.sqrt(np.mean(audio ** 2)) + 1e-12)
    words, windows, skipped = [], [], 0
    t0 = 0.0
    while t0 < total:
        t1 = min(total, t0 + window_s)
        chunk = audio[int(t0 * rate):int(t1 * rate)]
        if np.sqrt(np.mean(chunk ** 2)) < 0.05 * rms:
            skipped += 1
        else:
            segments, info = model.transcribe(
                chunk, language=language, word_timestamps=True, vad_filter=vad, beam_size=5,
                condition_on_previous_text=False, compression_ratio_threshold=2.2,
                no_speech_threshold=0.6)
            lo = t0 + (2.5 if t0 > 0 else 0.0)
            hi = t1 - (2.5 if t1 < total else 0.0)
            for seg in segments:
                for w in seg.words or []:
                    st = t0 + float(w.start)
                    if lo <= st < hi:
                        words.append({"start": st, "end": t0 + float(w.end),
                                      "word": w.word.strip(), "p": float(w.probability)})
            windows.append([round(t0, 2), round(t1, 2)])
        if t1 >= total:
            break
        t0 += hop_s
    words.sort(key=lambda w: w["start"])
    return {"model": f"faster-whisper-{model_size}", "language": language,
            "language_probability": 1.0, "words": words,
            "windows": windows, "skipped_silent_windows": skipped}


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
                  "sous-titrage", "sous titrage", "sous-titres réalisés", "radio-canada",
                  "société radio canada", "st 501", "amara.org", "untertitel", "subtítulos", "موسيقى",
                  "music", "musique", "música")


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
            if t and not (len(out[k]) >= 3 and all(x == t for x in out[k][-3:])):
                out[k].append(t)     # (a word repeated >3x in a row is an ASR loop)
    return out
