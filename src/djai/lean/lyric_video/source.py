"""Where the words come from: ``listen`` (this audio only) or ``reference`` (cached LRCLIB lines, timed on this audio).

``listen`` reads only Whisper's words for the audio. It reads no lyric database, no file tag and no title, so a song with
no lyrics supplied is treated the same as any other: what it shows is what was heard, minus what was doubtful.

Confidence, measured on the 10 JamendoLyrics songs (word annotations; about 3,370 words; thresholds fitted on the same
songs, no held-out set). A Whisper word counts as right if the annotated word is within 1.5 s:
    p >= 0.95: 95% right; 0.80-0.95: 85%; 0.60-0.80: 73%; under 0.60: about 55%.
Hiding p < ``WORD_MIN_P`` keeps 85% of the words at 93% right, so about 1 word in 14 on screen is still wrong. A line that
would lose more than ``LINE_MAX_HIDDEN`` of its words goes entirely, since a line full of holes reads as a mistake.
Limits: the p is Whisper's, not a probability that the word is right. Songs unlike those (whispered, dialect, Arabic,
dense rap) can do worse, and nobody has measured them here.

Word times: ``align.refine_starts`` on the vocal stem when there is one, Whisper's own (corrected for its early bias) when
not. See the Progress log for what each measures against people's marks.
"""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

import numpy as np

from ..lyrics import clean_asr_words
from ..structure.tokens import MATCH_SIM, TokenSim, tokenize
from .align import VocalTrack, refine_ends, refine_starts
from .script import direction, display_word
from .timeline import Line, Word

WORD_MIN_P = 0.80
LINE_MAX_HIDDEN = 0.34
LINE_MAX_WORDS = 9       # a screen holds a phrase: longer lines split at their longest pause
LINE_MAX_CHARS = 44
PAUSE_S = 0.5
WORD_BIAS_S = 0.08
REF_MIN_COVERAGE = 0.2   # as ``structure.build``: a reference matching less than this is another edit
REF_UNTIMED_CONF = 0.45
LINE_MIN_CONF = 0.4


def asr_file(track_dir: Path) -> dict | None:
    for name in ("asr_mvsep.json", "asr.json"):
        p = Path(track_dir) / name
        if p.is_file():
            return json.loads(p.read_text(encoding="utf-8"))
    return None


def _split(words: list[dict]) -> list[list[dict]]:
    """Words of one sung line into screen phrases, cut at the longest pause until each fits."""
    text = sum(len(w["word"]) + 1 for w in words)
    if len(words) <= LINE_MAX_WORDS and text <= LINE_MAX_CHARS or len(words) < 2:
        return [words]
    mid = len(words) // 2
    gaps = [(words[i]["start"] - words[i - 1]["end"] - 0.01 * abs(i - mid), i) for i in range(1, len(words))]
    cut = max(gaps)[1]
    return _split(words[:cut]) + _split(words[cut:])


def phrase_groups(words: list[dict], env: tuple | None = None) -> list[list[dict]]:
    """Cleaned words grouped into sung lines by ``structure.asr_lines.pseudo_lines``; each line's first word carries its
    calibrated ``onset``."""
    from ..structure.asr_lines import pseudo_lines
    lines = pseudo_lines(words, env=env)
    starts = [float(ln["asr_onset"]) for ln in lines]
    groups: list[list[dict]] = [[] for _ in lines]
    for w in words:
        k = int(np.searchsorted(starts, w["start"], side="right")) - 1
        if k >= 0:
            groups[k].append(dict(w))
    for ln, g in zip(lines, groups):
        if g:
            g[0]["onset"] = float(ln["onset"])
    return [g for g in groups if g]


def listen_lines(words: list[dict], counts: Counter, env: tuple | None = None,
                 track: VocalTrack | None = None) -> list[Line]:
    """Song-time lines from Whisper's words alone, doubtful words hidden. ``track``: the vocal to measure onsets on."""
    cleaned, info = clean_asr_words(words, env)
    counts["words_heard"] += len(words)
    counts["hidden_asr_artefact"] += len(words) - len(cleaned)
    if track is not None and cleaned:
        onsets, measured = refine_starts([w["start"] for w in cleaned], [w["end"] for w in cleaned], track)
        ends = refine_ends(onsets, [w["end"] for w in cleaned], track)
        counts["onsets_measured"] += sum(measured)
        counts["onsets_estimated"] += len(measured) - sum(measured)
        for w, on, e in zip(cleaned, onsets, ends):
            w["onset_measured"], w["end_measured"] = on, e
    out = []
    for group in phrase_groups(cleaned, env):
        for phrase in _split(group):
            texts = [display_word(w["word"]) for w in phrase]
            sure = [w for w, t in zip(phrase, texts) if w.get("p", 1.0) >= WORD_MIN_P and t]
            hidden = len(phrase) - len(sure)
            if not sure or hidden / len(phrase) > LINE_MAX_HIDDEN:
                counts["hidden_low_confidence_line_words"] += len(phrase)
                counts["lines_hidden_low_confidence"] += 1
                continue
            counts["hidden_low_confidence_words"] += hidden
            ws = []
            for w in sure:
                start = w.get("onset_measured", w.get("onset", w["start"] + WORD_BIAS_S))
                end = w.get("end_measured", max(w["end"], start + 0.05))
                ws.append(Word(display_word(w["word"]), float(start), float(end), float(w.get("p", 1.0))))
            for a, b in zip(ws, ws[1:]):
                a.end = min(a.end, max(b.start, a.start + 0.02))
            out.append(Line(words=ws, conf=float(np.mean([w.conf for w in ws]))))
    return out


def reference_song_lines(ref_lines: list[dict], words: list[dict], duration: float | None,
                         counts: Counter) -> tuple[list[Line], dict]:
    """Song-time lines from reference text, timed on this file's Whisper words. Text in parentheses (backing vocals) is
    shown only if it was heard. Words not heard get an interpolated time and no emphasis of their own."""
    from ..structure.alignment import align_lines
    aligned, info = align_lines(ref_lines, words, duration)
    if info["coverage"] < REF_MIN_COVERAGE:
        return [], info
    sim = TokenSim()
    cleaned, _ = clean_asr_words(words)
    out = []
    for ln in aligned:
        if ln.get("onset") is None or ln.get("source") is None or ln.get("end") is None:
            counts["lines_hidden_untimed"] += 1
            continue
        conf = float(ln.get("match_ratio") or 0.0) if ln["source"] == "asr" else REF_UNTIMED_CONF
        if conf < LINE_MIN_CONF and ln["source"] != "asr" or conf < 0.25:
            counts["lines_hidden_low_confidence"] += 1
            continue
        heard = [w for w in cleaned if ln["onset"] - 0.4 <= w["start"] <= ln["end"] + 0.4]
        raw = ln["text"].split()
        times: list[tuple[float, float, float] | None] = []
        j = 0
        for token in raw:
            toks = tokenize(token)
            hit = None
            for k in range(j, min(j + 6, len(heard))):
                if toks and any(sim(toks[0], t) >= MATCH_SIM for t in tokenize(heard[k]["word"])):
                    hit = k
                    break
            if hit is None:
                times.append(None)
            else:
                times.append((heard[hit]["start"] + WORD_BIAS_S, heard[hit]["end"], float(heard[hit].get("p", 1.0))))
                j = hit + 1
        ws = _interpolate(raw, times, float(ln["onset"]), float(ln["end"]))
        if ws:
            for phrase in _split_words(ws):
                out.append(Line(words=phrase, conf=conf))
    return out, info


def refine_lines(lines: list[Line], track: VocalTrack) -> None:
    """Measured onsets for the words that were heard, in place. Interpolated words keep their place between them."""
    words = [w for ln in lines for w in ln.words if w.timed]
    if not words:
        return
    onsets, _ = refine_starts([w.start - WORD_BIAS_S for w in words], [w.end for w in words], track)
    for w, on in zip(words, onsets):
        w.start = on
    for ln in lines:
        for a, b in zip(ln.words, ln.words[1:]):
            b.start = max(b.start, a.start + 0.02)
            a.end = min(a.end, b.start)


def _interpolate(raw: list[str], times: list, onset: float, end: float) -> list[Word]:
    """Words in order; those not heard are spaced by length between their heard neighbours."""
    out: list[Word] = []
    depth = 0
    n = len(raw)
    i = 0
    while i < n:
        token = raw[i]
        opens = token.startswith("(")
        if opens or depth:
            depth += token.count("(") - token.count(")")
            if times[i] is None:           # backing vocal not heard: not shown
                i += 1
                continue
        text = display_word(token.strip("()"))
        if not text:
            i += 1
            continue
        if times[i] is not None:
            s, e, p = times[i]
            out.append(Word(text, s, e, p, True))
        else:
            k = i + 1
            while k < n and times[k] is None:
                k += 1
            a = out[-1].end if out else onset
            b = times[k][0] if k < n else end
            span = max(b - a, 0.05 * (k - i))
            total = sum(len(raw[m]) + 1 for m in range(i, k))
            cur = a
            for m in range(i, k):
                d = span * (len(raw[m]) + 1) / total
                t = display_word(raw[m].strip("()"))
                if t:
                    out.append(Word(t, cur, cur + d, 0.5, False))
                cur += d
            i = k
            continue
        i += 1
    if out:
        out[0].start = onset if not out[0].timed or abs(out[0].start - onset) < 0.6 else out[0].start
    for a, b in zip(out, out[1:]):
        b.start = max(b.start, a.start + 0.02)
        a.end = min(a.end, b.start) if b.start > a.start else a.end
    return out


def _split_words(ws: list[Word]) -> list[list[Word]]:
    text = sum(len(w.text) + 1 for w in ws)
    if len(ws) <= LINE_MAX_WORDS and text <= LINE_MAX_CHARS or len(ws) < 2:
        return [ws]
    mid = len(ws) // 2
    cut = max((ws[i].start - ws[i - 1].end - 0.01 * abs(i - mid), i) for i in range(1, len(ws)))[1]
    return _split_words(ws[:cut]) + _split_words(ws[cut:])


def detect_language(audio: np.ndarray, model, *, rate: int = 16000, windows: int = 3) -> dict:
    """Whisper's language probabilities, averaged over the loudest 30 s windows of the vocal stem (the whole clip when
    shorter). ``confidence`` is that mean for the winner. It is the model's own number, not a measured accuracy."""
    win = 30 * rate
    n = len(audio) // win
    if n == 0:
        chunks = [audio]
    else:
        energy = [float(np.mean(audio[i * win:(i + 1) * win] ** 2)) for i in range(n)]
        chunks = [audio[i * win:(i + 1) * win] for i in np.argsort(energy)[::-1][:windows]]
    totals: dict[str, float] = {}
    for c in chunks:
        _, _, all_probs = model.detect_language(c)
        for lang, p in all_probs:
            totals[lang] = totals.get(lang, 0.0) + float(p)
    ranked = sorted(totals.items(), key=lambda x: -x[1])
    k = len(chunks)
    return {"language": ranked[0][0], "confidence": round(ranked[0][1] / k, 4),
            "runner_up": ranked[1][0] if len(ranked) > 1 else None,
            "runner_up_confidence": round(ranked[1][1] / k, 4) if len(ranked) > 1 else None,
            "windows": k, "method": "whisper detect_language, mean over the loudest windows of the vocal stem"}


_RTL_WORD = re.compile(r"[֐-ࣿ]")


def script_summary(lines: list[Line]) -> dict:
    """What the shown words are written in: a language says nothing about the script Whisper chose."""
    words = [w.text for ln in lines for w in ln.words]
    rtl = sum(1 for t in words if _RTL_WORD.search(t))
    return {"words": len(words), "rtl_share": round(rtl / len(words), 3) if words else None,
            "direction": direction(" ".join(words)) if words else None}
