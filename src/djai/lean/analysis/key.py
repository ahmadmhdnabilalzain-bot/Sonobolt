"""Record block `key` (PR-4, docs/analysis/ANALYSIS-SPEC.md, section 3).

Camelot and Open Key codes, traditional name with a fixed spelling rule, the runner-up, a margin and a
certainty word (heuristics, never probabilities), an ambiguity flag, whether major/minor fits at all
(`mode_status`), the tuning offset and key changes with bar positions. The estimator is `setplan.estimate_key`,
which runs `key_model` (fitted weights; accuracy in docs/analysis/measurements/key.md).

Spelling rule (`SPELLING`): the spelling with the fewest accidentals in its key signature. Major:
C Db D Eb E F F# G Ab A Bb B. Minor: C C# D D# E F F# G G# A Bb B. Where flats and sharps tie (six each)
sharps win: F# major, D# minor.

`build(ctx)` reads `profile.json` (written by `setplan.song_profile`, which already ran `estimate_key` on
the played section) and touches audio only through `ctx.audio_loader`, when one is given. `from_estimate` and
`estimate` are the pure parts.

Second method (BUILD-LIST 38, finding 349 K1): `estimate_edm` is an independent key estimate beside the
primary one: a long-window STFT peak chroma, a tuning-offset estimate that is applied before folding to pitch
classes, EDM-oriented hand-built profiles (tonic and fifth heavy, flat-seventh minor) and a bass chroma whose
weight is 0. It is reported as `key.second_method` with `key.method_agreement` (same / relative / fifth /
diagonal / other). The two methods are NOT voted together: the primary fields never change because of it.
"""
from __future__ import annotations

import numpy as np

from .key_notation import to_open_key
from .schema import status_block

MAJOR_NAMES = ("C", "Db", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B")
MINOR_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "Bb", "B")
SPELLING = {"major": MAJOR_NAMES, "minor": MINOR_NAMES}

# runner-up within this margin AND a relative or fifth-neighbour key => ambiguous. A chosen constant, not
# calibrated (see the measurement note).
AMBIGUOUS_MARGIN = 0.10
# margin below LOW => "low", from HIGH => "high"; chosen on the tuning half of the labelled audio
CERTAINTY_LOW, CERTAINTY_HIGH = 0.20, 0.60
METHOD = ("tuning-corrected peak chroma, bass chroma and triad votes x fitted weights on OTHER+BASS stems, "
          "played section; margin = how far the best key leads the second (heuristic, not a probability)")


def camelot_from_key(tonic_pc: int, mode: str) -> str:
    pc = int(tonic_pc) % 12
    if mode == "minor":
        pc = (pc + 3) % 12              # relative major shares the number
    return f"{(8 + 7 * pc) % 12 or 12}{'A' if mode == 'minor' else 'B'}"


def key_from_camelot(code: str) -> tuple[int, str]:
    """Inverse of `camelot_from_key`: (tonic pitch class, mode)."""
    s = str(code).strip().upper()
    num, letter = int(s[:-1]), s[-1]
    if not 1 <= num <= 12 or letter not in "AB":
        raise ValueError(f"not a Camelot code: {code!r}")
    pc = 0
    for cand in range(12):
        if camelot_from_key(cand, "major") == f"{num}B":
            pc = cand
            break
    if letter == "A":
        return (pc - 3) % 12, "minor"
    return pc, "major"


def traditional_name(tonic_pc: int, mode: str) -> str:
    return f"{SPELLING[mode][int(tonic_pc) % 12]} {mode}"


def _relation(a: str, b: str) -> str:
    na, la, nb, lb = int(a[:-1]), a[-1], int(b[:-1]), b[-1]
    d = min(abs(na - nb) % 12, 12 - abs(na - nb) % 12)
    if d == 0:
        return "same" if la == lb else "relative"
    if d == 1:
        return "fifth" if la == lb else "diagonal"
    return "other"


def certainty_of(margin: float) -> str:
    return "low" if margin < CERTAINTY_LOW else ("high" if margin >= CERTAINTY_HIGH else "medium")


def open_key_of(camelot: str) -> str:
    return to_open_key(*key_from_camelot(camelot))


def mode_fields(evidence: dict) -> dict:
    """`mode_status` for the block: 'uncertain' means only the tonic should be relied on."""
    out = {"mode_status": "clear" if evidence["certain"] else "uncertain", "mode_evidence": evidence}
    if not evidence["certain"]:
        out["mode_note"] = ("neither major nor minor fits well (" + ", ".join(evidence["reasons"])
                            + "); rely on the tonic, the code shown is the nearer of the two")
    return out


def describe(camelot: str) -> dict:
    pc, mode = key_from_camelot(camelot)
    return {"camelot": camelot_from_key(pc, mode), "traditional": traditional_name(pc, mode),
            "tonic": SPELLING[mode][pc], "mode": mode}


def from_estimate(est: dict) -> dict:
    """Record block from a `setplan.estimate_key` result (or the same fields out of `profile.json`)."""
    camelot = est.get("camelot")
    if not camelot:
        return status_block("not_run", "no key estimate (silent or missing input)")
    base = describe(camelot)
    margin = float(est.get("confidence", est.get("key_conf", 0.0)) or 0.0)
    ru = est.get("runner_up") or None
    runner, ambiguous = None, False
    if ru and ru.get("camelot"):
        rel = _relation(base["camelot"], ru["camelot"])
        runner = {**describe(ru["camelot"]), "open_key": open_key_of(ru["camelot"]), "relation": rel}
        ambiguous = rel in ("relative", "fifth") and margin < AMBIGUOUS_MARGIN
    out = {**base, "open_key": open_key_of(camelot), "enharmonic": base["traditional"],
           "margin": round(margin, 4), "certainty": certainty_of(margin), "runner_up": runner,
           "ambiguous": ambiguous, "changes": [], "method": METHOD}
    if est.get("tuning_cents") is not None:
        out["tuning_cents"] = est["tuning_cents"]
    if est.get("mode_evidence"):
        out.update(mode_fields(est["mode_evidence"]))
    return out


def estimate(stems_or_mix, rate: int) -> dict:
    """Run `setplan.estimate_key` and return the record block."""
    from ..setplan import estimate_key
    return from_estimate(estimate_key(stems_or_mix, rate))


def _harmonic_sum(stems_or_mix, rate: int) -> np.ndarray:
    """The signal `estimate_key` listens to: other+bass of a stems dict (else every stem), or the mix."""
    from .. import energy as en
    from ..audio_io import to_mono
    if isinstance(stems_or_mix, dict):
        parts = [stems_or_mix[k] for k in ("other", "bass") if k in stems_or_mix] or list(stems_or_mix.values())
        n = min(len(p) for p in parts)
        y = sum(to_mono(p)[:n] for p in parts)
    else:
        y = to_mono(stems_or_mix)
    return en.to_rate(np.asarray(y, np.float32), rate)


def key_changes(segments: list[dict], bars=None) -> list[dict]:
    """Change points between `key_model.key_track` segments, each at the nearest bar line when bars are known."""
    bars = np.asarray(bars if bars is not None else [], float)
    rows = []
    for prev, seg in zip(segments, segments[1:]):
        code = camelot_from_key(seg["tonic"], seg["mode"])
        row = {"at_s": seg["start_s"], "camelot": code, "open_key": open_key_of(code),
               "traditional": traditional_name(seg["tonic"], seg["mode"]),
               "from_camelot": camelot_from_key(prev["tonic"], prev["mode"])}
        if len(bars):
            i = int(np.argmin(np.abs(bars - seg["start_s"])))
            row.update({"bar": i, "bar_s": round(float(bars[i]), 3)})
        rows.append(row)
    return rows


def whole_song(loader, dur_s: float, camelot: str, bars=None) -> dict:
    """Fields that need the whole song: tuning, major/minor fit of the reported key, key changes."""
    from . import key_model as km
    try:
        y = _harmonic_sum(*loader(0.0, float(dur_s)))
        if not np.any(np.abs(y) > 1e-6):
            return {}
        blocks = km.blocks_of(km.spectral_peaks(y))
        summary = km.pool(blocks)
        if summary is None:
            return {}
        return {**mode_fields(km.mode_evidence(summary, blocks, *key_from_camelot(camelot))),
                "tuning_cents": round(float(blocks["tuning_cents"]), 1),
                "changes": key_changes(km.key_track(blocks), bars)}
    except Exception as exc:                        # extra fields must not break the primary key
        return {"changes_error": f"{type(exc).__name__}: {exc}"}


WINDOW_S = 30.0
MIN_SPAN_S = 10.0
SECTION_NOTE = ("per-span estimate on short audio: chroma is thin (about 30 s), margins are low and "
                "'ambiguous' fires often; a heuristic for change detection, not a second key")


def spans_for(structure: dict | None, duration_s: float | None) -> tuple[str, list[tuple[float, float]]]:
    """('sections', spans) from structure.json sections that carry start_s/end_s, else ('fixed_30s', windows)."""
    secs = [(float(x["start_s"]), float(x["end_s"])) for x in ((structure or {}).get("sections") or [])
            if isinstance(x, dict) and isinstance(x.get("start_s"), (int, float))
            and isinstance(x.get("end_s"), (int, float)) and x["end_s"] - x["start_s"] >= MIN_SPAN_S]
    if secs:
        return "sections", secs
    n, out, t = float(duration_s or 0.0), [], 0.0
    while t < n:
        end = min(t + WINDOW_S, n)
        if end - t >= MIN_SPAN_S or not out:
            out.append((t, end))
        t += WINDOW_S
    return "fixed_30s", [(a, b) for a, b in out if b - a >= MIN_SPAN_S]


def section_keys(loader, spans, basis: str) -> dict:
    """Key per span. ``loader(start_s, end_s) -> (stems_or_mix, rate)``. Spans with no key are skipped.
    Returns the fields to merge into the key block."""
    rows = []
    for a, b in spans:
        blk = estimate(*loader(a, b))
        if blk.get("status"):
            continue
        rows.append({"start": round(a, 3), "end": round(b, 3), "camelot": blk["camelot"],
                     "traditional": blk["traditional"], "margin": blk["margin"], "ambiguous": blk["ambiguous"]})
    return {"section_keys": rows, "section_keys_basis": basis, "section_keys_note": SECTION_NOTE}


# ---------------------------------------------------------------- second method (EDM profiles, tuning, bass 0)
EDM_FFT = 16384                 # 0.74 s at 22.05 kHz, 1.35 Hz bins: resolves semitones down to about 100 Hz
EDM_HOP = 4096
EDM_FMIN, EDM_FMAX = 60.0, 3500.0
EDM_BASS_MIDI = 48              # peaks below C3 go to the bass chroma
EDM_BASS_WEIGHT = 0.0           # finding 349 C6: bass chroma hurt on dance music, so it is computed and ignored
EDM_MAX_SECONDS = 240.0         # longer audio is cut to the middle 240 s (cost bound)
EDM_PEAK_FLOOR = 0.03           # a peak counts above this share of its frame's strongest bin
EDM_MIN_TUNING_STRENGTH = 0.25  # below this resultant length the tuning estimate is not trusted and not applied
# Scale-degree weights, index = semitones above the tonic. Hand-built from dance-music practice (strong tonic and
# fifth, minor with natural seventh, a weak leading tone), NOT fitted to labelled songs; none exist yet.
EDM_MAJOR = np.array([1.00, 0.08, 0.45, 0.08, 0.60, 0.40, 0.08, 0.80, 0.08, 0.40, 0.12, 0.30])
EDM_MINOR = np.array([1.00, 0.08, 0.42, 0.60, 0.08, 0.42, 0.08, 0.80, 0.30, 0.08, 0.45, 0.15])
METHOD_EDM = ("STFT 16384/hop 4096 peak chroma (cos^2 spread, ln(1+10c/max), L1) x hand-built EDM profiles; "
              "tuning offset estimated from peak deviations and removed; bass chroma weight 0; "
              "harmonic stems (other+bass+0.5 vocals) or, for a mix, a median-filter harmonic mask; "
              "margin = best minus second Pearson correlation (heuristic, not a probability)")
EDM_NOTE = ("second opinion only: not voted with the primary key; profiles are hand-built and unvalidated on "
            "labelled songs; a same-tonic mode flip and relative-key swaps are its main failure modes")


def _harmonic_signal(stems_or_mix, rate: int) -> np.ndarray:
    from .. import energy as en
    from ..audio_io import to_mono
    if isinstance(stems_or_mix, dict):
        parts = [(stems_or_mix[k], w) for k, w in (("other", 1.0), ("bass", 1.0), ("vocals", 0.5)) if k in stems_or_mix]
        if not parts:
            parts = [(v, 1.0) for k, v in stems_or_mix.items() if k != "drums"] or [(v, 1.0) for v in stems_or_mix.values()]
        n = min(len(p) for p, _ in parts)
        y = sum(w * to_mono(p)[:n] for p, w in parts)
    else:
        y = to_mono(stems_or_mix)
    y = en.to_rate(np.asarray(y, np.float32), rate)
    cap = int(EDM_MAX_SECONDS * 22050)
    if len(y) > cap:
        lo = (len(y) - cap) // 2
        y = y[lo:lo + cap]
    return y


def _stft_mag(y: np.ndarray) -> np.ndarray:
    """(bins, frames) magnitude, Hann, zero-padded tail; only the bins up to EDM_FMAX are kept."""
    if len(y) < EDM_FFT:
        y = np.pad(y, (0, EDM_FFT - len(y)))
    n = 1 + (len(y) - EDM_FFT) // EDM_HOP
    idx = np.arange(EDM_FFT)[None, :] + EDM_HOP * np.arange(n)[:, None]
    spec = np.abs(np.fft.rfft(y[idx] * np.hanning(EDM_FFT)[None, :], axis=1))
    top = int(EDM_FMAX / (22050 / EDM_FFT)) + 2
    return spec[:, :top].T.astype(np.float64)


def _harmonic_mask(mag: np.ndarray, width: int = 17) -> np.ndarray:
    """Keep what is steady in time more than what is steady in frequency (median filters, soft-free mask)."""
    from numpy.lib.stride_tricks import sliding_window_view as swv

    def med(a, axis):
        pad = [(0, 0), (0, 0)]
        pad[axis] = (width // 2, width // 2)
        return np.median(swv(np.pad(a, pad, mode="edge"), width, axis=axis), axis=-1)
    harm, perc = med(mag, 1), med(mag, 0)
    return mag * (harm >= perc)


def _peaks(mag: np.ndarray):
    """Interpolated spectral peaks: (frame, frequency Hz, magnitude) arrays."""
    df = 22050 / EDM_FFT
    lo, hi = max(2, int(EDM_FMIN / df)), mag.shape[0] - 2
    c = mag[lo:hi]
    a, b = mag[lo - 1:hi - 1], mag[lo + 1:hi + 1]
    is_peak = (c > a) & (c >= b) & (c > EDM_PEAK_FLOOR * mag.max(axis=0, keepdims=True))
    k, f = np.nonzero(is_peak)
    k = k + lo
    la, lc, lb = (np.log(mag[k - 1, f] + 1e-12), np.log(mag[k, f] + 1e-12), np.log(mag[k + 1, f] + 1e-12))
    denom = la - 2 * lc + lb
    off = np.where(np.abs(denom) > 1e-12, 0.5 * (la - lb) / denom, 0.0)
    return f, (k + np.clip(off, -0.5, 0.5)) * df, mag[k, f]


def tuning_offset(midi: np.ndarray, weight: np.ndarray) -> tuple[float, float]:
    """(offset in semitones within +-0.5, strength 0-1): magnitude-weighted circular mean of the peaks' distance
    from the nearest A440 semitone. Strength is the resultant length: 1 = all peaks agree, 0 = spread evenly."""
    if len(midi) == 0 or weight.sum() <= 0:
        return 0.0, 0.0
    ang = 2 * np.pi * (midi - np.round(midi))
    z = (weight * np.exp(1j * ang)).sum() / weight.sum()
    return float(np.angle(z) / (2 * np.pi)), float(abs(z))


def edm_chroma(mag: np.ndarray, bass_weight: float = EDM_BASS_WEIGHT) -> tuple[np.ndarray, float, float]:
    """(12-bin chroma, tuning offset in cents applied, tuning strength)."""
    _, freq, w = _peaks(mag)
    if len(freq) == 0:
        return np.zeros(12), 0.0, 0.0
    midi = 69.0 + 12.0 * np.log2(freq / 440.0)
    off, strength = tuning_offset(midi, w)
    applied = off if strength >= EDM_MIN_TUNING_STRENGTH else 0.0
    m = midi - applied
    near = np.round(m)
    weight = w * np.cos(np.pi * (m - near)) ** 2
    pc = near.astype(int) % 12
    bass = m < EDM_BASS_MIDI
    main = np.bincount(pc[~bass], weights=weight[~bass], minlength=12)
    low = np.bincount(pc[bass], weights=weight[bass], minlength=12)
    c = main + bass_weight * low
    if c.max() <= 0:
        return np.zeros(12), 100 * applied, strength
    c = np.log1p(10.0 * c / c.max())
    return c / c.sum(), 100 * applied, strength


def estimate_edm(stems_or_mix, rate: int, bass_weight: float = EDM_BASS_WEIGHT) -> dict:
    """The second key method; a record sub-block, or a `not_run` marker for silent input."""
    y = _harmonic_signal(stems_or_mix, rate)
    if len(y) == 0 or not np.any(np.abs(y) > 1e-6):
        return status_block("not_run", "silent or empty input")
    mag = _stft_mag(y)
    if not isinstance(stems_or_mix, dict):
        mag = _harmonic_mask(mag)
    chroma, cents, strength = edm_chroma(mag, bass_weight)
    if not np.any(chroma > 0):
        return status_block("not_run", "no spectral peaks above the floor")
    scores = []
    for mode, prof in (("major", EDM_MAJOR), ("minor", EDM_MINOR)):
        for t in range(12):
            scores.append((float(np.corrcoef(chroma, np.roll(prof, t))[0, 1]), t, mode))
    scores.sort(key=lambda r: -r[0])
    (r1, t1, m1), (r2, t2, m2) = scores[0], scores[1]
    base = describe(camelot_from_key(t1, m1))
    ru = {**describe(camelot_from_key(t2, m2)), "correlation": round(r2, 4)}
    return {**base, "margin": round(r1 - r2, 4), "correlation": round(r1, 4), "runner_up": ru,
            "tuning_cents": round(cents, 1), "tuning_strength": round(strength, 3),
            "bass_weight": float(bass_weight), "method": METHOD_EDM, "note": EDM_NOTE}


def method_agreement(primary_camelot: str, second_camelot: str) -> dict:
    """Do the two methods name the same key? `relation` is the Camelot relation of the second to the first."""
    rel = _relation(primary_camelot, second_camelot)
    return {"agrees": rel == "same", "relation": rel, "voted": False}


def key_segments(music_key: dict | None) -> list[dict]:
    """Key strip rows from `music.json["key"]["segments"]` (`music.chords.decode_key`): bar spans with a Camelot code
    and a traditional name. Bars, not seconds; empty when the music analysis did not run or carries no segments."""
    rows = []
    for seg in ((music_key or {}).get("segments") or []):
        camelot = seg.get("camelot") if isinstance(seg, dict) else None
        if not (isinstance(camelot, str) and isinstance(seg.get("start_bar"), int) and isinstance(seg.get("end_bar"), int)):
            continue
        try:
            rows.append({"start_bar": seg["start_bar"], "end_bar": seg["end_bar"], **{
                k: v for k, v in describe(camelot).items() if k in ("camelot", "traditional")}})
        except ValueError:
            continue
    return rows


def second_opinion(loader, dur_s: float | None, primary_camelot: str) -> dict:
    """Fields to merge into the key block: `second_method` and `method_agreement` (omitted if no audio)."""
    if loader is None or not dur_s:
        return {}
    try:
        blk = estimate_edm(*loader(0.0, float(dur_s)))
    except Exception as exc:                        # a broken second method must not break the primary key
        return {"second_method": status_block("failed", f"{type(exc).__name__}: {exc}")}
    if blk.get("status"):
        return {"second_method": blk}
    return {"second_method": blk, "tuning_cents": blk["tuning_cents"],
            "method_agreement": method_agreement(primary_camelot, blk["camelot"])}


def build(ctx) -> dict:
    prof = ((getattr(ctx, "caches", None) or {})).get("profile")
    if not prof:
        return status_block("not_run", "profile.json missing")
    detail = prof.get("key_detail") or {}
    block = from_estimate({"camelot": prof.get("camelot"), "key_conf": prof.get("key_conf"),
                           "runner_up": detail.get("runner_up")})
    loader = getattr(ctx, "audio_loader", None)
    if loader is not None and "status" not in block:
        caches = ctx.caches or {}
        dur = ((caches.get("analysis") or {}).get("source") or {}).get("duration_s")
        basis, spans = spans_for(caches.get("structure"), dur)
        if spans:
            block.update(section_keys(loader, spans, basis))
        if dur:
            bars = ((caches.get("analysis") or {}).get("grid") or {}).get("bars")
            block.update(whole_song(loader, dur, block["camelot"], bars))
        block.update(second_opinion(loader, dur, block["camelot"]))
    segs = key_segments(((ctx.caches or {}).get("music") or {}).get("key"))
    if segs and "status" not in block:
        block["key_segments"] = segs
        block["key_segments_note"] = "bar spans from the chord-model key track (music.json); the global key above is unchanged"
    return block
