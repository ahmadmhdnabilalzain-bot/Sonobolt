"""Chorus occurrences from bar-level repetition (DJAI-006/047 heuristic).

Method
------
Per bar we compute (a) a 48-d beat-synchronous chroma sequence of the
harmonic stems (vocals+other+bass), (b) loudness of the full mix, (c) vocal
stem level and (d) ASR tokens. For every pair of 8-bar windows we score
chroma similarity along the diagonal plus lyric overlap (Dice on word
bigrams). Choruses are taken to be the most strongly repeated *vocal* family
with high relative loudness and repeated words — verses repeat melody but
not words, so lyric overlap is what separates them.

Limits: scores are heuristics, not probabilities. Songs whose choruses change
key, are instrumental drops, or whose ASR fails fall back to chroma+energy
only and are flagged ``evidence='chroma_energy'``. Boundaries are snapped to
bars, not verified against labelled lyrics.
"""
from __future__ import annotations

from collections import Counter
from difflib import SequenceMatcher

import numpy as np

from .grid import Grid


def bar_features(mix: np.ndarray, harmonic: np.ndarray, vocals: np.ndarray, grid: Grid,
                 rate: int) -> dict:
    import librosa     # deferred: librosa is heavy, only the feature extraction needs it

    hop = 512
    mono = harmonic.mean(axis=1)
    chroma = librosa.feature.chroma_cqt(y=mono, sr=rate, hop_length=hop)
    times = librosa.frames_to_time(np.arange(chroma.shape[1]), sr=rate, hop_length=hop)
    beats = grid.beats
    bpb = grid.beats_per_bar
    bars = grid.bars
    nbars = len(bars) - 1
    feats = np.zeros((nbars, 12 * bpb))
    dbi = grid.downbeat_beats()
    for k in range(nbars):
        b0 = int(dbi[k])                       # bars may be 3/5/6 beats at a phase shift: first bpb beats
        for q in range(min(bpb, int(dbi[k + 1]) - b0 if k + 1 < len(dbi) else bpb)):
            t0 = beats[b0 + q]
            t1 = beats[b0 + q + 1] if b0 + q + 1 < len(beats) else t0 + 60 / grid.bpm
            sel = (times >= t0) & (times < t1)
            if sel.any():
                feats[k, 12 * q:12 * q + 12] = chroma[:, sel].mean(axis=1)
    feats /= np.linalg.norm(feats, axis=1, keepdims=True) + 1e-9

    def bar_db(pcm):
        out = np.zeros(nbars)
        for k in range(nbars):
            a, b = int(bars[k] * rate), int(bars[k + 1] * rate)
            seg = pcm[a:b]
            out[k] = 10 * np.log10(np.mean(seg.astype(np.float64) ** 2) + 1e-12)
        return out

    mix_db = bar_db(mix)
    voc_db = bar_db(vocals)
    voc_ref = np.percentile(voc_db, 95)
    vocal_active = (voc_db > voc_ref - 15) & (voc_db > -45)
    return {"chroma": feats, "mix_db": mix_db, "vocal_db": voc_db,
            "vocal_active": vocal_active, "nbars": nbars}


def _bigrams(tokens: list[str]) -> Counter:
    return Counter(zip(tokens, tokens[1:]))


def _dice(a: Counter, b: Counter) -> float:
    na, nb = sum(a.values()), sum(b.values())
    if na < 3 or nb < 3:
        return 0.0
    return 2 * sum((a & b).values()) / (na + nb)


TOO_SHORT = "Track too short for chorus search"


def find_choruses(feat: dict, tokens: list[list[str]] | None, window: int = 8) -> dict:
    """Chorus occurrences. A file with fewer than ``3 * window - 1`` bars (23 for the usual 8) has too little to
    compare: the answer then holds no occurrence, ``evidence`` None and the ``reason``."""
    C = feat["chroma"]
    n = feat["nbars"]
    L = window
    starts = np.arange(0, n - L + 1)
    if len(starts) < 2 * L:
        return {"occurrences": [], "evidence": None, "window_bars": L, "length_bars": 0,
                "reason": f"{TOO_SHORT}: {n} bars, at least {3 * L - 1} needed"}
    S = C @ C.T
    diag = np.full((len(starts), len(starts)), np.nan)
    for i in starts:
        for j in starts:
            if j >= i + L // 2:
                diag[i, j] = np.mean(S[i + np.arange(L), j + np.arange(L)])
    valid = diag[~np.isnan(diag)]
    mu, sd = np.median(valid), valid.std() + 1e-9
    chroma_z = (diag - mu) / sd

    win_tokens = None
    have_lyrics = tokens is not None and sum(len(t) for t in tokens) >= 30
    if have_lyrics:
        win_tokens = [_bigrams([w for k in range(i, i + L) for w in tokens[k]]) for i in starts]
    lyr = np.zeros_like(diag)
    if have_lyrics:
        for i in starts:
            for j in starts:
                if j >= i + L // 2:
                    lyr[i, j] = _dice(win_tokens[i], win_tokens[j])
    score = chroma_z + (6.0 * lyr if have_lyrics else 0.0)
    score = np.where(np.isnan(diag), -np.inf, score)
    sym = np.maximum(score, score.T)

    mix_db = feat["mix_db"]
    energy_z = (mix_db - np.median(mix_db)) / (mix_db.std() + 1e-9)
    vocal = feat["vocal_active"].astype(float)
    thr = 2.0 if have_lyrics else 1.5

    best = None
    for i in starts:
        cand = sym[i].copy()
        occ = [int(i)]
        blocked = np.zeros(len(starts), bool)
        blocked[max(0, i - L + 1):i + L] = True
        while True:
            c = np.where(blocked, -np.inf, cand)
            j = int(np.argmax(c))
            if not np.isfinite(c[j]) or c[j] < thr:
                break
            occ.append(j)
            blocked[max(0, j - L + 1):j + L] = True
        if len(occ) < 2:
            continue
        occ.sort()
        win_energy = np.mean([energy_z[o:o + L].mean() for o in occ])
        win_vocal = np.mean([vocal[o:o + L].mean() for o in occ])
        match = np.mean([sym[a, b] for a in occ for b in occ if a < b])
        lyric_match = (np.mean([max(lyr[a, b], lyr[b, a]) for a in occ for b in occ if a < b])
                       if have_lyrics else 0.0)
        strength = (len(occ) ** 0.5) * match * (1 + 0.5 * win_energy) * (0.3 + win_vocal)
        if have_lyrics:
            strength *= 0.4 + lyric_match
        if best is None or strength > best["strength"]:
            best = {"starts": occ, "strength": float(strength), "match": float(match),
                    "energy_z": float(win_energy), "vocal_fraction": float(win_vocal),
                    "lyric_dice": float(lyric_match)}
    if best is None:
        raise ValueError(NO_REPEAT)

    # extend the common length in 4-bar steps while all occurrences keep matching
    occ = best["starts"]
    length = L
    while True:
        nxt = length + 4
        if any(o + nxt > n for o in occ):
            break
        ext = [np.mean(S[a + np.arange(length, nxt), b + np.arange(length, nxt)])
               for a in occ for b in occ if a < b]
        if np.min(ext) < mu + 1.0 * sd or any(
                feat["vocal_active"][o + length:o + nxt].mean() < 0.5 for o in occ):
            break
        if any(b - a < nxt for a, b in zip(occ, occ[1:])):
            break
        length = nxt
    best["length_bars"] = int(length)
    # adjacent windows are halves of one longer chorus
    spans: list[list[int]] = []
    for o in occ:
        # merge adjacent windows into one chorus, but never beyond 16 bars (very
        # repetitive songs would otherwise merge into one song-long "chorus")
        if spans and o <= spans[-1][1] and o + length - spans[-1][0] <= 16:
            spans[-1][1] = max(spans[-1][1], o + length)
        elif spans and o < spans[-1][1]:
            continue
        else:
            spans.append([o, o + length])
    best["occurrences"] = [{"start_bar": int(a), "end_bar": int(b)} for a, b in spans]
    best["evidence"] = "chroma_lyrics_energy" if have_lyrics else "chroma_energy"
    best["window_bars"] = L
    return best


NO_VOCAL_ENTRY = "no sustained vocal entry"     # ``vocal_entry.note`` of a song nobody sings; its first_vocal_bar is 0


def is_instrumental(record: dict) -> bool:
    """Nobody sings in this analysis record: its ``first_vocal_bar`` 0 is no cue and starts no verse."""
    return (record.get("vocal_entry") or {}).get("note") == NO_VOCAL_ENTRY


MIN_SUNG_WORDS = 30          # the word count under which the chorus search has no lyrics to go on (``find_choruses``)
NO_REPEAT = "No repeated vocal section found"


def loudest_phrases(feat: dict, anchor: int, window: int = 8) -> dict:
    """Mix points of an instrumental: the two loudest ``window``-bar phrases on the phrase grid from ``anchor``, leaving one
    phrase of lead-in when there is room. Level only: it finds the fullest part, not a sung or repeated one."""
    n = feat["nbars"]
    starts = list(range(anchor + window, n - window + 1, window)) or list(range(0, n - window + 1, window))
    if not starts:
        raise ValueError("Track too short for chorus search")
    top = sorted(sorted(starts, key=lambda s: (-float(np.mean(feat["mix_db"][s:s + window])), s))[:2])
    return {"occurrences": [{"start_bar": int(s), "end_bar": int(s + window)} for s in top],
            "evidence": "energy_only", "window_bars": window, "length_bars": window, "phrase_anchor_bar": int(anchor)}


def mix_points(feat: dict, tokens: list[list[str]], cue: int | None) -> dict:
    """``find_choruses`` + ``refine_boundaries``. ``cue`` is the first main vocal bar, None when nobody sings. A song with no
    vocal entry or too few words to search by is never refused for lacking a chorus: ``loudest_phrases`` stands in.
    A file too short to search gets ``find_choruses``' empty answer with its ``reason``: no stand-in is invented."""
    anchor = cue or 0
    unsung = cue is None or sum(len(t) for t in tokens) < MIN_SUNG_WORDS
    try:
        found = find_choruses(feat, tokens)
        if found.get("reason"):
            return found
        chorus = refine_boundaries(found, feat, tokens, phrase_anchor=anchor)
    except ValueError as exc:
        if not unsung or str(exc) != NO_REPEAT:
            raise
        return loudest_phrases(feat, anchor)
    return loudest_phrases(feat, anchor) if unsung and not chorus["occurrences"] else chorus


def _jaccard(a: list[str], b: list[str]) -> float:
    sa, sb = set(a), set(b)
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


def _fuzzy(a: list[str], b: list[str]) -> float:
    """Character-level similarity of two bars' words (ASR spelling varies
    between repeats of the same line, especially in Arabic)."""
    sa, sb = " ".join(a), " ".join(b)
    if len(sa) < 6 or len(sb) < 6:
        return 0.0
    return SequenceMatcher(None, sa, sb).ratio()


def refine_boundaries(chorus: dict, feat: dict, tokens: list[list[str]] | None,
                      phrase_anchor: int, phrase: int = 4, search: int = 4) -> dict:
    """Trim/extend each occurrence to the bars whose words (or chroma) repeat in
    another occurrence, then snap outward to the phrase grid anchored at the
    first vocal bar. Original detector spans are kept in ``raw_occurrences``."""
    occ = chorus["occurrences"]
    n = feat["nbars"]
    S = feat["chroma"] @ feat["chroma"].T
    use_lyrics = chorus["evidence"] == "chroma_lyrics_energy" and tokens is not None
    refined = []
    for i, o in enumerate(occ):
        others = [p for j, p in enumerate(occ) if j != i]
        if not others:
            refined.append(dict(o))
            continue
        lo, hi = max(0, o["start_bar"] - search), min(n, o["end_bar"] + search)
        matched = []
        for p in others:
            lag = p["start_bar"] - o["start_bar"]
            for k in range(lo, hi):
                q = k + lag
                if not (0 <= q < n):
                    continue
                if use_lyrics:
                    shared_bigram = bool(set(zip(tokens[k], tokens[k][1:]))
                                         & set(zip(tokens[q], tokens[q][1:])))
                    ok = (_jaccard(tokens[k], tokens[q]) >= 0.34 or shared_bigram
                          or (_fuzzy(tokens[k], tokens[q]) >= 0.6
                              and bool(set(tokens[k]) & set(tokens[q]))))
                else:
                    ok = S[k, q] > np.percentile(S, 90)
                if ok:
                    matched.append(k)
        if not matched:
            refined.append(dict(o))
            continue
        first, last = min(matched), max(matched)
        start = phrase_anchor + phrase * int(np.floor((first - phrase_anchor) / phrase))
        end = phrase_anchor + phrase * int(np.ceil((last + 1 - phrase_anchor) / phrase))
        if end - start < chorus["window_bars"]:
            # bar-level word matches can be sparse (ASR misses); never shrink a
            # chorus below the window the detector matched as a whole
            end = max(end, start + chorus["window_bars"], o["end_bar"])
        refined.append({"start_bar": int(max(0, start)), "end_bar": int(min(n, end)),
                        "first_matched_bar": int(first), "last_matched_bar": int(last)})
    # keep occurrences disjoint and ordered
    refined.sort(key=lambda r: r["start_bar"])
    for a, b in zip(refined, refined[1:]):
        if b["start_bar"] < a["end_bar"]:
            b["start_bar"] = a["end_bar"]
    # DJAI-054: choruses are 8 or 16 bars. Keep each occurrence's start (where its
    # words begin to repeat) and snap its length: >= 12 bars -> 16, else 8. Drop
    # fragments under 6 bars and repeats that start before the first main vocal
    # (an intro hook is not chorus 1).
    snapped = []
    for r in refined:
        L = r["end_bar"] - r["start_bar"]
        if L < 6 or r["start_bar"] < phrase_anchor:
            continue
        L = 16 if L >= 12 else 8
        r = dict(r, raw_end_bar=r["end_bar"], end_bar=min(n, r["start_bar"] + L))
        if snapped and r["start_bar"] < snapped[-1]["end_bar"]:
            continue
        snapped.append(r)
    out = dict(chorus)
    out["raw_occurrences"] = occ
    out["refined_unsnapped"] = refined
    out["occurrences"] = snapped
    out["phrase_anchor_bar"] = int(phrase_anchor)
    return out


def sustain_exit(vocals: np.ndarray, bars: np.ndarray, exit_bar: int, rate: int,
                 active_db: float, max_extra: int = 1) -> tuple[int, dict]:
    """Move an exit bar later while a held vocal note crosses it.

    If the vocal stem is still above ``active_db`` in the first 250 ms after the
    exit downbeat and falls below it before the end of that following bar, the
    sung phrase is a sustain spilling over the bar line: extend by one bar
    (up to ``max_extra``). If the vocal keeps going through the whole next bar
    it is a new phrase, and the exit stays.
    """
    win = int(0.05 * rate)
    info = {"original_exit_bar": int(exit_bar), "extended_bars": 0}
    for _ in range(max_extra):
        if exit_bar + 1 >= len(bars):
            break
        a, b = int(bars[exit_bar] * rate), int(bars[exit_bar + 1] * rate)
        seg = vocals[a:b].mean(axis=1).astype(np.float64)
        n = len(seg) // win
        db = 10 * np.log10(np.mean(seg[:n * win].reshape(n, win) ** 2, axis=1) + 1e-12)
        head = db[:5]
        if head.max() <= active_db:
            break
        quiet = np.nonzero(db < active_db - 6)[0]
        if not len(quiet) or quiet[0] * win > 0.75 * (b - a):
            break   # singing continues: a new phrase, not a sustain
        # the rest of the bar must stay quiet (no new line starting)
        if db[quiet[0]:].max() > active_db:
            break
        exit_bar += 1
        info["extended_bars"] += 1
        info["sustain_end_s"] = float(bars[exit_bar - 1] + quiet[0] * win / rate)
    info["exit_bar"] = int(exit_bar)
    return exit_bar, info


def first_vocal_bar(feat: dict, tokens: list[list[str]] | None = None, sustain: int = 4,
                    need: int = 3) -> int:
    """First bar starting the first *main* vocal (DJAI-016).

    Energy: ``need`` of ``sustain`` bars active on the vocal stem. When lyrics are
    available, the run must also contain recognised words in at least 2 of its
    bars, so wordless intro humming, breaths or ad-lib tags do not count (they stay
    in the original audio before the cue). Falls back to energy only when the ASR
    has too few words to judge.
    """
    act = feat["vocal_active"]
    have_words = tokens is not None and sum(bool(t) for t in tokens) >= 8
    first_energy = None
    for k in range(len(act) - sustain):
        if act[k] and act[k:k + sustain].sum() >= need:
            if first_energy is None:
                first_energy = k
            if not have_words:
                return int(k)
            worded = [bool(tokens[j]) for j in range(k, k + sustain)]
            if sum(worded) >= 2:
                # start at the first worded bar of the run (or k if it has words)
                return int(k if worded[0] else k + worded.index(True))
    if first_energy is not None:
        return int(first_energy)
    raise ValueError("No sustained vocal entry found")


# ---------------------------------------------------------------- phrase-boundary evidence (DJAI-063)
BOUNDARY_STEMS = ("mix", "drums", "bass", "other", "vocals")
FEATURE_VERSION = 3          # 3: variable bars (downbeat_index)


def boundary_features(mix: np.ndarray, stems: dict, grid: Grid, rate: int, sr: int = 22050) -> dict:
    """Per-bar / per-beat evidence for phrase boundaries on ``grid``.

    The band (drums, bass, other) defines the phrase grid; the vocals are kept
    out of the novelty features because singers enter on pickups and late beats
    -- exactly what the phrase grid is used to correct. Features: 48-d
    beat-synchronous chroma of other+bass, 13 MFCCs (c1..c13, bar mean) of the
    instrumental sum, and the mean-square level (dB) of every stem and the mix
    per beat (``beat_db``) and per bar (``db``). Resampled to ``sr`` mono."""
    import librosa     # deferred: librosa is heavy, only the feature extraction needs it

    def mono(x):
        x = x.mean(axis=1) if x.ndim == 2 else x
        return librosa.resample(np.asarray(x, np.float32), orig_sr=rate, target_sr=sr) if rate != sr else x

    bars = grid.bars
    nb = len(bars) - 1
    bpb = grid.beats_per_bar
    hop = 512
    band = {k: mono(stems[k]) for k in ("drums", "bass", "other") if k in stems}
    harm = sum(band[k] for k in ("other", "bass") if k in band)
    chroma = librosa.feature.chroma_cqt(y=harm, sr=sr, hop_length=hop)
    inst = sum(band.values())
    mfcc = librosa.feature.mfcc(y=inst, sr=sr, n_mfcc=14, hop_length=hop)[1:]
    del harm, inst
    times = librosa.frames_to_time(np.arange(chroma.shape[1]), sr=sr, hop_length=hop)
    beats = np.asarray(grid.beats, float)
    ch = np.zeros((nb, 12 * bpb))
    mf = np.zeros((nb, mfcc.shape[0]))
    dbi = grid.downbeat_beats()
    for k in range(nb):
        b0 = int(dbi[k])
        for q in range(min(bpb, int(dbi[k + 1]) - b0)):
            t0 = beats[b0 + q]
            t1 = beats[b0 + q + 1] if b0 + q + 1 < len(beats) else t0 + 60 / grid.bpm
            sel = (times >= t0) & (times < t1)
            if sel.any():
                ch[k, 12 * q:12 * q + 12] = chroma[:, sel].mean(axis=1)
        sel = (times >= bars[k]) & (times < bars[k + 1])
        if sel.any():
            mf[k] = mfcc[:, sel].mean(axis=1)
    edges = np.append(beats, beats[-1] + 60 / grid.bpm)
    db, beat_db = {}, {}
    for name in BOUNDARY_STEMS:
        x = band.get(name)
        if x is None:
            x = mono(mix) if name == "mix" else (mono(stems[name]) if name in stems else None)
        if x is None:
            continue
        e = np.zeros(len(beats))
        for j in range(len(beats)):
            a, b = int(edges[j] * sr), int(edges[j + 1] * sr)
            seg = np.asarray(x[a:b], np.float64)
            e[j] = np.mean(seg ** 2) if len(seg) else 0.0
        beat_db[name] = (10 * np.log10(e + 1e-12)).round(2).tolist()
        bar_e = [e[int(dbi[k]):int(dbi[k + 1])].mean() for k in range(nb)]
        db[name] = (10 * np.log10(np.asarray(bar_e) + 1e-12)).round(2).tolist()
    return {"version": FEATURE_VERSION, "nbars": nb, "bar_beat_index": int(grid.bar_beat_index),
            "downbeat_index": [int(x) for x in dbi[:nb + 1]],
            "beats_per_bar": int(bpb), "bars_first_s": round(float(bars[0]), 3),
            "bars_last_s": round(float(bars[-1]), 3),
            "chroma": ch.round(4).tolist(), "mfcc": mf.round(3).tolist(), "db": db, "beat_db": beat_db}


def _znorm_rows(x: np.ndarray) -> np.ndarray:
    x = np.asarray(x, float)
    x = x - x.mean(axis=0, keepdims=True)
    x = x / (x.std(axis=0, keepdims=True) + 1e-9)
    return x / (np.linalg.norm(x, axis=1, keepdims=True) + 1e-9)


def bar_similarity(feat: dict) -> np.ndarray:
    """Bar x bar cosine self-similarity of (beat chroma ++ z-scored MFCC), in [-1, 1]."""
    ch = np.asarray(feat["chroma"], float)
    ch = ch / (np.linalg.norm(ch, axis=1, keepdims=True) + 1e-9)
    mf = _znorm_rows(feat["mfcc"])
    x = np.hstack([ch * np.sqrt(0.6), mf * np.sqrt(0.4)])
    return x @ x.T


def _checkerboard(ssm: np.ndarray, w: int) -> np.ndarray:
    """Foote novelty at every bar start (boundary before bar b) with a w-bar kernel."""
    n = len(ssm)
    out = np.zeros(n + 1)
    for b in range(1, n):
        lo, hi = max(0, b - w), min(n, b + w)
        a, c = ssm[lo:b, lo:b], ssm[b:hi, b:hi]
        x = ssm[lo:b, b:hi]
        if a.size and c.size:
            out[b] = 0.5 * (a.mean() + c.mean()) - x.mean()
    return out


def _beat_step(db: np.ndarray, w: int) -> np.ndarray:
    """|level step| (dB) at every beat j: mean of w beats from j minus w beats before j."""
    x = np.maximum(np.asarray(db, float), -80.0)
    c = np.concatenate(([0.0], np.cumsum(x)))
    n = len(x)
    out = np.zeros(n + 1)
    for j in range(1, n):
        a, b = max(0, j - w), min(n, j + w)
        out[j] = (c[b] - c[j]) / (b - j) - (c[j] - c[a]) / (j - a)
    return np.abs(out)


def boundary_strength(feat: dict, weights: dict | None = None) -> dict:
    """Boundary evidence before each bar b (arrays of length nbars + 1):
    ``harmonic`` (chroma+MFCC checkerboard novelty of the band, 4- and 8-bar
    kernels) and per-stem level steps (|1-bar step| located at beat resolution:
    a step at the downbeat counts fully, one beat before/after half, so a fill or
    an entry on the last beat of the previous bar does not move the boundary a
    bar early); ``total`` = weighted sum, each component scaled to ~0..1 by its
    95th percentile. Vocals get weight 0 by default (pickups / late entries)."""
    n = int(feat["nbars"])
    ssm = bar_similarity(feat)
    nov = 0.5 * _checkerboard(ssm, 4) + 0.5 * _checkerboard(ssm, 8)
    comp = {"harmonic": np.clip(nov, 0, None)}
    bpb = int(feat.get("beats_per_bar", 4))
    i0 = int(feat.get("bar_beat_index", 0))
    for k, v in (feat.get("beat_db") or {}).items():
        st = _beat_step(np.asarray(v, float), bpb)
        out = np.zeros(n + 1)
        dbi = feat.get("downbeat_index")
        for b in range(1, n + 1):
            j = int(dbi[b]) if dbi and b < len(dbi) else i0 + b * bpb
            cand = [(st[j + d] if 0 <= j + d < len(st) else 0.0) * w for d, w in ((0, 1.0), (-1, 0.5), (1, 0.5))]
            out[b] = max(cand)
        comp[k] = out
    w = weights or {"harmonic": 1.0, "drums": 1.0, "bass": 0.8, "other": 0.5, "mix": 0.4, "vocals": 0.0}
    total = np.zeros(n + 1)
    for k, wk in w.items():
        if k in comp and wk:
            c = comp[k]
            s = float(np.percentile(c[1:n], 95)) if n > 2 else 1.0
            total += wk * np.clip(c / (s + 1e-9), 0, 1.5)
    comp["total"] = total / sum(wk for k, wk in w.items() if k in comp and wk)
    return comp
