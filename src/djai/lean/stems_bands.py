"""Band rules for the four stems (drums, bass, vocals, melody): gentle zero-phase edges whose removed energy goes to a
named stem, so drums + bass + vocals + melody still equals the mix. Design, sources and the measurement plan:
docs/stems/BANDPASS-STUDY.md (PR #333). Pure functions, numpy + scipy only, no I/O, default OFF everywhere.

Implemented here; measured: nothing; listening accepted: no. Every cutoff is an estimate to be tuned on the tune half
of the licence-safe tracks (BANDPASS-STUDY.md section 6), except the bass ceiling's *intent* which is the owner's
(3 Dec 2026: "808 or bass guitar should not have frequencies above 3k hz", "we dont do the band pass very sharply").

Method. An edge is ``scipy.signal.butter(order, fc, ..., output="sos")`` run forward and backward (``sosfiltfilt``): zero
phase, amplitude ``|H|^2 = 1 / (1 + (f/fc)^(2 order))`` for a low-pass, so ``order=2`` is 24 dB/oct with exactly the
magnitude of a Linkwitz-Riley 4, ``order=1`` is 12 dB/oct, and ``fc`` is the -6 dB point. The part an edge removes is the
complement ``x - H(x)``, never a second filter, so for ANY edge the four stems still sum to the mix to float rounding:
``s'_k = s_k - r_k + sum of the r_i sent to k``. One rule is the owner's exception: V1 (vocals below 80 Hz) is DISCARDED, not
moved ("dont move it to bass", 3 Dec 2026), so ``sum(new stems) + discarded == mix`` and ``apply_rules`` returns the part. All removals are computed from the ORIGINAL stems and then assembled, so
a part moved into a stem is not removed again by that stem's own rule.

Adaptive rules (D2 tonal sub, B2 bass ceiling per song, V3 hat leak in vocals) are off unless named; they are cruder
than the fixed edges and need their own measurement.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
from scipy.ndimage import median_filter, uniform_filter1d
from scipy.signal import butter, istft, sosfiltfilt, stft

from . import SAMPLE_RATE

STEMS = ("drums", "bass", "vocals", "melody")
DISCARD = "discard"      # a rule's destination when the removed part is thrown away: then sum(stems) + discarded == mix


@dataclass(frozen=True)
class Rule:
    """One edge: ``kind`` "hp" or "lp" at ``fc`` Hz, ``order`` per pass (effective slope 12 * order dB/oct), the removed
    part going to stem ``to`` (``DISCARD``: thrown away, returned in the report for measurement). ``origin``: "owner", "source" or "estimate" (what the cutoff rests on)."""
    id: str
    stem: str
    kind: str
    fc: float
    order: int
    to: str
    origin: str = "estimate"


# Static rules (BANDPASS-STUDY.md section 5). B1: owner ceiling (nothing above ~3 kHz in the bass stem), corner an estimate.
D1 = Rule("D1", "drums", "hp", 20.0, 2, "bass")
B1 = Rule("B1", "bass", "lp", 1200.0, 2, "melody", origin="owner (ceiling) + estimate (fc)")
V1 = Rule("V1", "vocals", "hp", 80.0, 2, DISCARD, origin="owner")
M1 = Rule("M1", "melody", "hp", 100.0, 2, "bass", origin="owner")
RULES = {r.id: r for r in (D1, B1, V1, M1)}
STATIC = ("D1", "B1", "V1", "M1")
ADAPTIVE = ("D2", "B2", "V3")

BASS_CEILING_HZ = 3000.0          # owner: no bass content above this
BASS_CEILING_MIN_DB = 24.0        # the low-pass must be at least this far down at the ceiling (design asks for 30-40)


def _sos(kind: str, fc: float, order: int, rate: int):
    if kind not in ("hp", "lp"):
        raise ValueError(f"kind {kind!r}: 'hp' or 'lp'")
    if not 0 < fc < rate / 2:
        raise ValueError(f"fc {fc} outside (0, {rate / 2})")
    if order < 1:
        raise ValueError("order must be at least 1")
    return butter(order, fc, "low" if kind == "lp" else "high", fs=rate, output="sos")


def gain_db(kind: str, fc: float, order: int, f, rate: int = SAMPLE_RATE) -> np.ndarray:
    """Gain in dB of the zero-phase edge at ``f`` Hz: ``1 / (1 + r^(2 order))`` for a low-pass and ``r^(2 order) /
    (1 + r^(2 order))`` for a high-pass, with the bilinear transform's warped ratio ``r = tan(pi f / rate) / tan(pi fc / rate)``
    (what ``scipy.signal.butter`` designs; it differs from the analog ``f / fc`` by under 0.5 dB at 3 kHz for fc 1200)."""
    r = (np.tan(np.pi * np.asarray(f, np.float64) / rate) / np.tan(np.pi * fc / rate)) ** (2 * order)
    g = 1.0 / (1.0 + r) if kind == "lp" else r / (1.0 + r)
    return 20 * np.log10(np.maximum(g, 1e-30))


def edge(x: np.ndarray, rate: int, kind: str, fc: float, order: int = 2) -> tuple[np.ndarray, np.ndarray]:
    """``(kept, removed)`` of an edge on ``x`` (frames,) or (frames, channels), float64. ``removed = x - kept`` exactly, so
    ``kept + removed == x``. Zero phase; padded by 2 / fc seconds at the ends so a low corner does not ring from the edge.
    A signal shorter than that padding is returned unchanged (nothing removed)."""
    x = np.asarray(x, np.float64)
    pad = int(2 * rate / fc) if kind == "hp" else int(rate / max(fc, 1.0))
    pad = max(pad, 16)
    if len(x) <= pad + 1:
        return x.copy(), np.zeros_like(x)
    kept = sosfiltfilt(_sos(kind, fc, order, rate), x, axis=0, padlen=pad)
    return kept, x - kept


def bass_spec(rule: Rule = B1, ceiling_hz: float = BASS_CEILING_HZ) -> dict:
    """The bass ceiling's spec for a rule: its analytic gain at the ceiling and at 4 kHz, and whether the low-pass is at
    least ``BASS_CEILING_MIN_DB`` down at ``ceiling_hz`` (the owner's 3 kHz anchor)."""
    at = float(gain_db(rule.kind, rule.fc, rule.order, ceiling_hz))
    return {"gain_db_at_ceiling": at, "gain_db_at_4k": float(gain_db(rule.kind, rule.fc, rule.order, 4000.0)),
            "ok": rule.kind == "lp" and at <= -BASS_CEILING_MIN_DB}


# --------------------------------------------------------------------------- adaptive rules (off unless named)
def _stft(x, rate, nf=2048):
    """(frames, channels) or (frames,) -> (channels, bins, hops)."""
    x = x[:, None] if x.ndim == 1 else x
    return np.stack([stft(x[:, c], fs=rate, nperseg=nf, noverlap=nf - nf // 4, boundary="zeros")[2]
                     for c in range(x.shape[1])])


def _istft(z, n, rate, nf=2048):
    y = np.stack([istft(z[c], fs=rate, nperseg=nf, noverlap=nf - nf // 4, boundary=True)[1] for c in range(len(z))], 1)
    return np.pad(y, ((0, max(0, n - len(y))), (0, 0)))[:n]


def tonal_sub(drums: np.ndarray, rate: int, lo_hz=30.0, hi_hz=150.0, frames=11, bins=9, beta=2.0) -> np.ndarray:
    """D2: the part of ``drums`` that is a held tone in ``lo_hz..hi_hz`` (an 808 tail): median-along-time ``H`` against
    median-along-frequency ``P`` (harmonic/percussive separation by median filtering), ratio ``H^2/(H^2 + (beta P)^2)``.
    Returns the part to MOVE (same shape as ``drums``); a short kick decays inside ``frames`` and stays."""
    nf = 2048
    z = _stft(drums.astype(np.float64), rate, nf)                # (c, f, t)
    a = np.sqrt((np.abs(z) ** 2).sum(0))                         # (f, t)
    h = median_filter(a, size=(1, frames), mode="nearest")
    p = median_filter(a, size=(bins, 1), mode="nearest")
    tonal = h ** 2 / (h ** 2 + (beta * p) ** 2 + 1e-20)
    fr = np.fft.rfftfreq(nf, 1 / rate)
    tonal[(fr < lo_hz) | (fr > hi_hz)] = 0.0
    kept = _istft((1 - tonal)[None] * z, len(drums), rate, nf)
    return drums - kept


def bass_ceiling_hz(bass: np.ndarray, rate: int, harmonics: int = 16, floor_hz: float = 800.0) -> float:
    """B2: this song's low-pass corner for the bass stem: ``harmonics`` x the 98th-percentile fundamental of the bass
    (strongest 25-400 Hz bin per frame), clipped to ``floor_hz..B1.fc``. NEVER above B1's corner, so never above the
    owner's 3 kHz anchor. A pure sub 808 (about 50 Hz) gets 800 Hz; a bass guitar (about 100 Hz and up) keeps B1's 1200."""
    nf = 4096
    z = np.abs(_stft(bass.mean(1) if bass.ndim == 2 else bass, rate, nf))[0]
    fr = np.fft.rfftfreq(nf, 1 / rate)
    band = (fr >= 25) & (fr <= 400)
    if z.size == 0 or not band.any():
        return B1.fc
    f0 = fr[band][np.argmax(z[band], axis=0)]
    f0 = f0[z[band].max(0) > 0.05 * z[band].max()]               # frames with a bass note, not silence
    if len(f0) == 0:
        return B1.fc
    return float(np.clip(harmonics * np.percentile(f0, 98), floor_hz, B1.fc))


def hat_leak(vocals: np.ndarray, drums: np.ndarray, rate: int, hz=6000.0, window_ms=15.0, voiced_rel=0.1) -> np.ndarray:
    """V3: the >= ``hz`` part of ``vocals`` within ``window_ms`` of a drums attack where the vocal is not voiced (its
    100-1000 Hz envelope under ``voiced_rel`` of its 95th percentile). Returns the part to MOVE to drums. Sibilants on
    the beat survive when the voicing test says there is a voice. ``attacks`` is ``stems_local.attacks``."""
    from .stems_local import attacks
    high, _ = edge(vocals, rate, "hp", hz, 2)
    body, _ = edge(edge(vocals, rate, "hp", 100.0, 2)[0], rate, "lp", 1000.0, 2)
    env = np.sqrt(np.maximum(uniform_filter1d((body ** 2).mean(1), int(0.02 * rate)), 0.0))
    voiced = env > voiced_rel * (np.percentile(env, 95) + 1e-12)
    gate = np.zeros(len(vocals))
    w = int(window_ms * rate / 1000)
    for t in attacks(drums.mean(1), rate):
        gate[max(0, t - w):t + w] = 1.0
    gate = uniform_filter1d(gate, max(1, int(0.002 * rate)), mode="nearest") * (~voiced)
    return high * gate[:, None]


# --------------------------------------------------------------------------- the one function
def apply_rules(stems: dict, rate: int = SAMPLE_RATE, rules=STATIC, adaptive=()) -> tuple[dict, dict]:
    """``stems`` {"drums", "bass", "vocals", "melody"} (frames, 2) -> (new stems, report). ``rules``: ids of ``RULES`` or
    ``Rule`` objects (an empty tuple is a no-op: the input arrays come back unchanged); ``adaptive``: any of
    ``ADAPTIVE``. Extra keys of ``stems`` (e.g. ``rhythm``) are recomputed (rhythm = drums + bass) or passed through.
    The report holds, per rule, the removed energy in dB relative to its stem and where it went, ``discarded`` (the part a
    ``DISCARD`` rule threw away: sum(new) + discarded == sum(old)), ``discarded_fraction_of_mix`` and ``sum_error`` (the
    largest |sum(new) + discarded - sum(old)| / the largest |old sum|)."""
    rules = [RULES[r] if isinstance(r, str) else r for r in rules]
    adaptive = tuple(adaptive)
    if not rules and not adaptive:
        return dict(stems), {"rules": {}, "sum_error": 0.0}
    for a in adaptive:
        if a not in ADAPTIVE:
            raise ValueError(f"adaptive rule {a!r}: one of {ADAPTIVE}")
    orig = {k: np.asarray(stems[k], np.float64) for k in STEMS}
    removed = {k: [] for k in STEMS}           # parts that stem k receives
    out = {k: v.copy() for k, v in orig.items()}
    rep = {}

    discarded = np.zeros_like(orig["drums"])

    def move(rid, src, dst, part):
        nonlocal discarded
        out[src] -= part
        if dst == DISCARD:
            discarded = discarded + part
        else:
            out[dst] += part
        e = float((part ** 2).sum()) + 1e-30
        rep[rid] = {"from": src, "to": dst,
                    "removed_db_re_stem": float(10 * np.log10(e / (float((orig[src] ** 2).sum()) + 1e-30)))}

    for r in rules:
        if r.stem not in STEMS or (r.to not in STEMS and r.to != DISCARD) or r.stem == r.to:
            raise ValueError(f"rule {r.id}: bad stem or destination")
        eff = r
        if r.id == "B1" and "B2" in adaptive:
            eff = replace(r, fc=bass_ceiling_hz(orig["bass"], rate))
        _, rem = edge(orig[r.stem], rate, eff.kind, eff.fc, eff.order)
        move(r.id, r.stem, r.to, rem)
        rep[r.id]["fc"] = eff.fc
    if "B2" in adaptive and not any(r.id == "B1" for r in rules):
        eff = replace(B1, id="B2", fc=bass_ceiling_hz(orig["bass"], rate))
        move("B2", "bass", "melody", edge(orig["bass"], rate, "lp", eff.fc, eff.order)[1])
        rep["B2"]["fc"] = eff.fc
    if "D2" in adaptive:
        move("D2", "drums", "bass", tonal_sub(orig["drums"], rate))
    if "V3" in adaptive:
        move("V3", "vocals", "drums", hat_leak(orig["vocals"], orig["drums"], rate))
    new = {k: v.astype(np.float32) for k, v in out.items()}
    for k, v in stems.items():
        if k not in STEMS:
            new[k] = (new["drums"] + new["bass"]) if k == "rhythm" else v
    tot0, tot1 = sum(orig.values()), sum(out.values())
    rep_all = {"rules": rep, "sum_error": float(np.abs(tot1 + discarded - tot0).max() / (np.abs(tot0).max() + 1e-30)),
               "discarded": discarded,        # float64, (frames, 2): sum(new stems) + discarded == sum(old stems)
               "discarded_fraction_of_mix": float((discarded ** 2).sum() / ((tot0 ** 2).sum() + 1e-30))}
    return new, rep_all


def check_sum(stems: dict, mix: np.ndarray, tol: float = 1e-6, discarded=None) -> float:
    """Largest |sum of the four stems (+ ``discarded``, the report's thrown-away part, when a rule discards) - mix| /
    largest |mix|; raises ``ValueError`` above ``tol`` (float32 stems: about
    1e-7 is rounding)."""
    err = float(np.abs(sum(np.asarray(stems[k], np.float64) for k in STEMS) + (0.0 if discarded is None else discarded) - mix).max() / (np.abs(mix).max() + 1e-30))
    if err > tol:
        raise ValueError(f"stems sum differs from the mix by {err:.2e} (limit {tol:.0e})")
    return err
