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
import time
import unicodedata

import numpy as np


DRAW_SEED = 0
MODEL_TRIES, MODEL_WAIT_S = 3, 2.0      # a broken model download is tried this often, waiting longer each time


def load_model(model_size: str):
    """The speech model, from the cache when it is there (no network at all), else downloaded. A download that breaks
    is tried again; the last error is raised."""
    from faster_whisper import WhisperModel     # deferred: faster_whisper is heavy, only transcription needs it

    def load(**kw):
        return WhisperModel(model_size, device="cpu", compute_type="int8", **kw)

    try:
        return load(local_files_only=True)
    except Exception:                           # not cached, or cached in part: the hub has to be asked
        pass
    for attempt in range(1, MODEL_TRIES):
        try:
            return load()
        except Exception:
            time.sleep(MODEL_WAIT_S * attempt)
    return load()


def transcribe(vocals_path: str, model_size: str = "large-v3-turbo", language: str | None = None,
               vad: bool = False, window_s: float = 30.0, hop_s: float = 25.0) -> dict:
    """Transcribe in overlapping windows so one decoding failure (a hallucination
    loop, or Whisper going silent) cannot wipe out the rest of the song. Windows
    whose vocal stem is near-silent are skipped. Words in window overlaps are
    kept from the window where they are furthest from an edge.

    A window the model is unsure of is decoded again by random draws. The draws start from ``DRAW_SEED``, so the same
    audio gives the same words on the same kind of processor."""
    import ctranslate2     # deferred with faster_whisper, which runs on it

    from .audio_io import load     # deferred: audio_io imports soundfile; the text helpers here are used by light modules

    rate = 16000
    audio = load(vocals_path, rate=rate).mean(axis=1).astype(np.float32)
    ctranslate2.set_random_seed(DRAW_SEED)     # before the model: its worker reads the seed when it starts
    model = load_model(model_size)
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


# Whisper's sign-off artefacts on silence / instrumentals (only dropped when sung nowhere near other words)
SIGN_OFFS = ("gracias", "muchas gracias", "thank you", "thanks", "thank you so much", "thanks for listening",
             "bye", "bye bye", "por ver el video", "gracias por ver el video", "merci", "danke", "obrigado",
             "شكرا", "you")
LOOP_DT = 0.05            # a repeat of the previous word starting <= this after it = Whisper repetition loop
ISOLATED_GAP_S = 6.0      # an utterance with no other word this close on both sides is isolated
ISOLATED_MAX_WORDS = 4
ISOLATED_MIN_P = 0.75     # ... and is kept only when Whisper is this sure of it (and it is no sign-off)
SUPPORT_DB = 30.0         # a word whose vocal-stem peak is this far under the stem's loud level is unsupported


def clean_asr_words(words: list[dict], env: tuple | None = None) -> tuple[list[dict], dict]:
    """Whisper words for ASR-only structure (DJAI-078): caption artefacts
    (``drop_hallucinations``), repetition loops (the same word again with a
    collapsed timestamp, <= ``LOOP_DT`` after the previous start), isolated short
    utterances (<= ``ISOLATED_MAX_WORDS`` words, >= ``ISOLATED_GAP_S`` from any other
    word on both sides) that are a sign-off phrase or have mean p < ``ISOLATED_MIN_P``
    (e.g. "¡Gracias!" p 0.53 over a synth pad 35 s before the singing), and - with
    ``env`` = (vocal-stem dB envelope, hop s) - words whose stem peak is more than
    ``SUPPORT_DB`` under the stem's 95th-percentile level (sung nothing there).
    Limits: steady instrument bleed in the vocal stem passes the level test (hence
    the isolation rule); a real lone ad-lib with p < 0.75 is dropped too."""
    ws = drop_hallucinations(words)
    info = {"in": len(words), "hallucination": len(words) - len(ws), "loop": 0, "isolated": 0, "unsupported": 0}
    out = []
    for w in ws:
        if out and normalize(w["word"]) == normalize(out[-1]["word"]) and w["start"] - out[-1]["start"] <= LOOP_DT:
            info["loop"] += 1
            continue
        out.append(w)
    if env is not None:
        e, hop = env
        loud = float(np.percentile(e, 95))
        kept = []
        for w in out:
            a = int(w["start"] / hop)
            b = int(max(w["end"], w["start"] + 0.2) / hop) + 1
            seg = e[max(0, a):min(len(e), b)]
            if len(seg) and float(seg.max()) < loud - SUPPORT_DB:
                info["unsupported"] += 1
                continue
            kept.append(w)
        out = kept
    # isolated utterances: groups of words separated from everything else by >= ISOLATED_GAP_S
    groups, cur = [], []
    for w in out:
        if cur and w["start"] - cur[-1]["end"] >= ISOLATED_GAP_S:
            groups.append(cur)
            cur = []
        cur.append(w)
    if cur:
        groups.append(cur)
    signoffs = {" ".join(normalize(t) for t in s.split()) for s in SIGN_OFFS}
    kept = []
    for g in groups:
        text = " ".join(t for t in (normalize(w["word"]) for w in g) if t)
        if len(g) <= ISOLATED_MAX_WORDS and len(groups) > 1 and (
                text in signoffs or float(np.mean([w.get("p", 1.0) for w in g])) < ISOLATED_MIN_P):
            info["isolated"] += len(g)
            continue
        kept += g
    info["out"] = len(kept)
    return kept, info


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
