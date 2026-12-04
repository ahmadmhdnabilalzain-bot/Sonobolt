"""Record block ``lyrics``: our own ASR words with ids and times (PR-8, docs/analysis/ANALYSIS-SPEC.md).

``build(ctx)`` reads the faster-whisper words of the vocal stem that ``load_context`` already parsed
(``ctx.asr``, from ``asr.json`` / ``asr_mvsep.json``), drops known caption hallucinations
(``lyrics.drop_hallucinations``) and returns the block of the record: language, model, words
``{id, text, start_s, end_s, p, explicit, lang}``, ``explicit`` (False until ``explicit.apply`` runs),
``clean`` (a placeholder until ``clean_edit.apply`` plans the censor spans, PR-9) and the limits. Reference lyrics (LRCLIB) are never read here: the record
holds only our own ASR words (spec section 2). No ASR cache means a ``not_run`` marker, not an empty block.

Limits: the words are estimates; dialect Arabic and dense rap are weaker; an empty word list means the ASR
found nothing, which is not proof that the track is instrumental.
"""
from __future__ import annotations

from .explicit import script_lang
from .schema import status_block

LIMITS = ["ASR words are estimates; dialect Arabic and dense rap are weaker",
          "Word times come from the vocal stem and can be off by a fraction of a second"]


def _num(value):
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def _clean_words(raw) -> list[dict]:
    words = []
    for w in raw:
        if not isinstance(w, dict):
            continue
        start, end = _num(w.get("start")), _num(w.get("end"))
        text = str(w.get("word", "")).strip()
        if start is None or end is None or not text:
            continue
        words.append({"word": text, "start": start, "end": max(start, end), "p": _num(w.get("p"))})
    words.sort(key=lambda w: w["start"])
    try:
        from djai.lean.lyrics import drop_hallucinations
        words = drop_hallucinations(words)
    except ImportError:                       # numpy missing: keep the words, the caption filter is a bonus
        pass
    return words


def build(ctx) -> dict:
    asr = getattr(ctx, "asr", None)
    if not isinstance(asr, dict):
        return status_block("not_run", "no ASR words for this track")
    raw = asr.get("words")
    if not isinstance(raw, list):
        return status_block("not_run", "ASR cache holds no word list")
    language = asr.get("language") if isinstance(asr.get("language"), str) else None
    words = []
    for i, w in enumerate(_clean_words(raw)):
        p = w["p"]
        words.append({"id": i, "text": w["word"], "start_s": round(w["start"], 3), "end_s": round(w["end"], 3),
                      "p": None if p is None else round(p, 3), "explicit": False,
                      "lang": script_lang(w["word"])})
    limits = list(LIMITS)
    if not words:
        limits.append("The ASR found no words; this is not proof that the track has no vocals")
    if language not in (None, "en", "ar"):
        limits.append(f"Song language {language!r}: the explicit-word list covers English words only")
    return {"language": language, "language_probability": _num(asr.get("language_probability")),
            "model": str(asr.get("model") or "unknown"), "words": words, "explicit": False,
            "clean": {"available": False, "reason": "clean edit not planned yet (clean_edit.apply fills the censor-span list)"}, "limits": limits}
