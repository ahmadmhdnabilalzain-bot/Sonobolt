"""Mashup scorer: how well do the vocals of track A sit over the instrumental of track B?

Built in on the owner's instruction of 3 Dec 2026 ("keep the mashup built in, we might use it later").
No product calls ``rank_pairs`` yet. Mix may call ``transition_clash`` (see docs/mashup.md); it is not
wired into the Mix planner here.

Idea only, written from scratch after reading ClubCraft's ``mashup.rs`` as data (study item M14,
docs/research/OWNER-REPOS-STUDY-2-DJTOOLS.md): per-bar chroma of the vocal, bass and melody stems; a
*directional* interval table (the vocal note is judged against each instrumental note, so the same
interval can score differently above and below; semitone clashes are penalised both ways); a masking penalty where the melody is
louder than the vocal in the vocal band; a phrase score that is the average of the bars and also the
weakest four-bar stretch; the fit is *scaled* by how full the instrumental is at that place and how
strong the vocal phrase is, so a near-empty intro (where almost any vocal is "consonant") cannot win;
a cost for tempo stretch and key shift.

Method and limits (read before trusting a number):
* Every score is a hand-set heuristic on a 0..1 scale. **It is not a probability** and has not been
  fitted to listener judgements; the interval table and the weights below are starting values chosen
  from music theory and checked only on synthetic stems (tests/test_lean_mashup.py).
* Chroma comes from ``ears.common.chroma`` (STFT chroma, 80 Hz - 5 kHz, no tuning estimate), per bar,
  so a bar with two chords is averaged into one. Bass notes below about 100 Hz leave little chroma.
* Stem bleed, vocals that are mostly speech or rap, and key changes inside a bar are not modelled.
* Tempo: only a stretch within ``tempo_tolerance`` (default 6 %) of 1x, 2x or 0.5x is allowed.
* The learned re-rank is a hook only (``Reranker``); the default does nothing.

COCOLA (the optional learned re-rank), for whoever plugs it in later:
* What: "Coherence-Oriented Contrastive Learning of Musical Audio Representations", Ciranni et al.,
  ICASSP 2025. A contrastive model that embeds a 5 s clip; two clips from the same song that belong
  together (for example a vocal and its own backing) get embeddings that score high.
* Inputs: 5 s of mono audio at 16 kHz turned into a harmonic and a percussive mel spectrogram (HPSS,
  64 mel bands, 60 Hz - 7.8 kHz, dB scaled), giving a 2 x 64 x ~500 tensor; the pair score is a
  bilinear form ``x . W y`` of the two 512-number embeddings.
* Weights: the authors' public checkpoint (ClubCraft converts it to ONNX with its own export script).
  We download nothing and commit nothing: a Reranker must load them from a path outside Git, recorded
  in docs/SETUP.md.
* Licence: the code is MIT, but the training data partly includes MoisesDB, which is licensed for
  non-commercial research (per ClubCraft's README). Whether that matters for a paid product is a
  decision for the owner; until then the default is the no-op.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Protocol, Sequence, runtime_checkable

import numpy as np

from .ears.common import band, chroma, to_mono

METHOD = ("hand-set heuristic on per-bar stem chroma, 0..1, not a probability: "
          "fit = 0.65 harmony + 0.35 weakest-4-bar - 0.20 masking - 0.05 residual, "
          "x (0.15 + 0.85 placement) x (0.4 + 0.6 phrase) - tempo/key cost")

SILENT_DB = -90.0
MASK_LO_HZ, MASK_HI_HZ = 300.0, 3400.0

# Directional interval table. Index = (vocal pitch class - instrumental pitch class) mod 12, i.e. how far
# ABOVE an instrumental note the vocal note sits. Hand-set starting values (not fitted): unison, fifth,
# thirds and sixths agree; the semitone above and the tritone grind; a major seventh above a note is
# a harsh near-semitone against it (a vocal and a backing a semitone apart clash either way up).
CONSONANCE = np.array([1.0, -1.0, 0.0, 0.6, 0.7, 0.15, -0.8, 0.85, 0.35, 0.55, 0.1, -0.6])
_TABLE = np.array([[CONSONANCE[(p - q) % 12] for q in range(12)] for p in range(12)])  # [vocal p, inst q]

BASS_WEIGHT, MELODY_WEIGHT = 0.45, 0.55          # share of bass vs melody stem in the harmony the vocal meets
HARMONY_OFFSET, HARMONY_SPAN = 0.1, 0.6          # harmony01(c) = clamp((c + offset) / span)
W_HARMONY, W_WEAKEST, W_MASK, W_RESID = 0.65, 0.35, 0.20, 0.05
PRESENCE_TOP_DB, PRESENCE_FLOOR_DB = 12.0, 24.0   # a vocal bar counts fully within 12 dB of the loudest, not below -24
FULL_RANGE_DB = 24.0                              # instrumental fullness: 0 at -24 dB below its loudest bar
TEMPO_TOL = 0.06
KEY_COST, MAX_KEY_SHIFT = 0.05, 2


# ---------------------------------------------------------------------------------------- track features

@dataclass(frozen=True)
class MashupTrack:
    """Per-bar features of one song's stems. Arrays have one row per bar from ``first_bar_s``."""
    name: str
    bpm: float
    beats_per_bar: int
    first_bar_s: float
    vocal: np.ndarray            # (n, 12) sum-normalised chroma per bar, zeros when the stem is silent
    bass: np.ndarray
    other: np.ndarray
    vocal_db: np.ndarray         # (n,) mean-square level per bar, dB
    bass_db: np.ndarray
    other_db: np.ndarray
    drums_db: np.ndarray
    other_band_db: np.ndarray    # melody stem level in 300-3400 Hz, dB
    section_bars: tuple[int, ...] = ()
    gain_db: float = 0.0         # loudness-match gain the mix will apply (dB); added to every level
    # Vocal activity per 50 ms of the stem from time 0 (same rule as mix/report.py vocal_overlap); None when the
    # track was built without audio, then transition_clash falls back to whole-bar presence.
    vocal_active: np.ndarray | None = field(default=None, repr=False, compare=False)

    @property
    def bars(self) -> int:
        return len(self.vocal_db)

    @property
    def bar_s(self) -> float:
        return 60.0 / self.bpm * self.beats_per_bar

    def bar_start_s(self, bar: int) -> float:
        """Time in the source file where ``bar`` starts (for a Reranker that needs the audio)."""
        return self.first_bar_s + bar * self.bar_s


def _db(x: np.ndarray) -> float:
    ms = float(np.mean(np.square(x))) if len(x) else 0.0
    return max(SILENT_DB, 10.0 * np.log10(ms + 1e-9))


ACTIVITY_WIN_S = 0.05


def vocal_activity(vocals: np.ndarray, rate: int) -> np.ndarray:
    """bool per 50 ms: RMS above (the stem's own 95th percentile - 15 dB) and above -45 dBFS. Same rule as
    ``mix/report.py vocal_overlap``; bleed and the thresholds make it an estimate of singing, not proof."""
    win = max(1, int(ACTIVITY_WIN_S * rate))
    n = len(vocals) // win
    if n == 0:
        return np.zeros(0, bool)
    db = 10 * np.log10(np.mean(np.asarray(vocals[:n * win], np.float64).reshape(n, win) ** 2, axis=1) + 1e-12)
    ref = np.percentile(db[db > -90], 95) if np.any(db > -90) else -90.0
    return (db > ref - 15.0) & (db > -45.0)


def analyse(name: str, stems: dict[str, np.ndarray], rate: int, bpm: float, *, downbeat_s: float = 0.0,
            beats_per_bar: int = 4, section_bars: Sequence[int] = (), gain_db: float = 0.0) -> MashupTrack:
    """Cut the stems into bars and measure them. ``stems``: ``vocals``, ``bass``, ``other`` (or ``melody``)
    and optionally ``drums``, each mono or stereo at ``rate``. Beat grid (bpm, downbeat) comes from the caller."""
    get = lambda *keys: next((to_mono(stems[k]) for k in keys if k in stems), None)  # noqa: E731
    voc, bas, oth, drm = get("vocals"), get("bass"), get("other", "melody"), get("drums")
    n_samples = max((len(s) for s in (voc, bas, oth, drm) if s is not None), default=0)
    zeros = np.zeros(n_samples, np.float32)
    voc, bas, oth, drm = (zeros if s is None else s for s in (voc, bas, oth, drm))
    bar_n = 60.0 / bpm * beats_per_bar * rate
    n = int((n_samples - downbeat_s * rate) // bar_n)
    if n < 1:
        raise ValueError("stems are shorter than one bar")
    oth_band = band(oth, rate, MASK_LO_HZ, MASK_HI_HZ)
    cols = {k: [] for k in ("vocal", "bass", "other", "vocal_db", "bass_db", "other_db", "drums_db", "band_db")}
    for i in range(n):
        a = int(round(downbeat_s * rate + i * bar_n))
        b = int(round(downbeat_s * rate + (i + 1) * bar_n))
        for key, x in (("vocal", voc), ("bass", bas), ("other", oth)):
            seg = x[a:b]
            level = _db(seg)
            cols[key].append(chroma(seg, rate) if level > -60.0 else np.zeros(12))
            cols[key + "_db"].append(level)
        cols["drums_db"].append(_db(drm[a:b]))
        cols["band_db"].append(_db(oth_band[a:b]))
    arr = lambda k: np.asarray(cols[k], float)  # noqa: E731
    return MashupTrack(name, float(bpm), beats_per_bar, float(downbeat_s), arr("vocal"), arr("bass"), arr("other"),
                       arr("vocal_db"), arr("bass_db"), arr("other_db"), arr("drums_db"), arr("band_db"),
                       tuple(int(b) for b in section_bars), float(gain_db), vocal_activity(voc, rate))


# ------------------------------------------------------------------------------------- bar-level pieces

def _presence(db: np.ndarray) -> np.ndarray:
    """0..1: how clearly a stem is sounding, relative to its own loudest bar (1 within 12 dB, 0 below 24 dB)."""
    top = float(db.max()) if len(db) else SILENT_DB
    if top <= SILENT_DB + 1.0:
        return np.zeros_like(db)
    return np.clip((db - (top - PRESENCE_FLOOR_DB)) / (PRESENCE_FLOOR_DB - PRESENCE_TOP_DB), 0.0, 1.0)


def _instrumental_chroma(t: MashupTrack) -> tuple[np.ndarray, np.ndarray]:
    """(n, 12) the harmony a vocal meets in each bar (bass and melody stems blended), and which bars have any."""
    wb = np.where((t.bass.sum(1) > 0) & (t.bass_db > -50.0), BASS_WEIGHT, 0.0)
    wo = np.where((t.other.sum(1) > 0) & (t.other_db > -50.0), MELODY_WEIGHT, 0.0)
    nb = t.bass / np.maximum(t.bass.sum(1, keepdims=True), 1e-9)
    no = t.other / np.maximum(t.other.sum(1, keepdims=True), 1e-9)
    tot = wb + wo
    u = (wb[:, None] * nb + wo[:, None] * no) / np.maximum(tot, 1e-9)[:, None]
    return u, tot > 0


def harmony01(c: float | np.ndarray) -> float | np.ndarray:
    """Raw directional consonance (about -1..1) to a 0..1 harmony score. Linear, hand-set, unfitted."""
    return np.clip((c + HARMONY_OFFSET) / HARMONY_SPAN, 0.0, 1.0)


def _fullness(t: MashupTrack) -> np.ndarray:
    """(n,) 0..1 how full the instrumental is in each bar: total level of bass, melody and drums relative to
    the loudest bar (1 at the top, 0 at 24 dB below). A sparse intro scores near 0."""
    power = sum(10.0 ** (np.maximum(d, SILENT_DB) / 10.0) for d in (t.bass_db, t.other_db, t.drums_db))
    total = 10.0 * np.log10(power + 1e-9)
    return np.clip((total - (total.max() - FULL_RANGE_DB)) / FULL_RANGE_DB, 0.0, 1.0)


def _rotate(c: np.ndarray, k: int) -> np.ndarray:
    return np.roll(c, k, axis=-1)


# --------------------------------------------------------------------------------------------- ranking

@dataclass(frozen=True)
class MashupCandidate:
    """One placement of a vocal phrase over an instrumental, with every score component. Heuristic, not a probability."""
    vocal_track: str
    inst_track: str
    vocal_bar: int
    inst_bar: int
    bars: int
    key_shift: int               # semitones the vocal is moved up (negative: down)
    tempo_ratio: float           # stretch applied to the instrumental to meet the vocal's tempo grid
    score: float                 # final: heuristic, or blended with ``learned`` when a Reranker answered
    heuristic: float             # (fit x placement x phrase scaling) - cost
    fit: float
    harmony: float               # weighted mean of the per-bar harmony
    harmony_min: float           # weakest four-bar stretch
    masking: float               # 0..1, melody louder than the vocal in 300-3400 Hz
    residual_vocals: float       # 0..1, the instrumental's own vocal still audible
    placement: float             # 0..1, fullness of the instrumental under the phrase
    phrase: float                # 0..1, strength of the vocal phrase
    cost: float                  # tempo + key cost subtracted at the end
    learned: float | None = None
    per_bar: tuple[float, ...] = field(default_factory=tuple)

    def components(self) -> dict[str, float]:
        keys = ("score", "heuristic", "fit", "harmony", "harmony_min", "masking", "residual_vocals", "placement",
                "phrase", "cost")
        return {k: getattr(self, k) for k in keys}


@runtime_checkable
class Reranker(Protocol):
    """A learned second opinion on the best heuristic candidates (for example COCOLA, see the module note).

    ``rescore`` returns 0..1 (higher is a better fit) or ``None`` for "no opinion". It gets the two tracks and the
    candidate; ``MashupTrack.bar_start_s`` tells it where in each source file to cut its audio clips."""

    def rescore(self, vocal: MashupTrack, instrumental: MashupTrack, candidate: MashupCandidate) -> float | None: ...


class NoopReranker:
    """Default: no learned model, the heuristic ranking stands."""

    def rescore(self, vocal: MashupTrack, instrumental: MashupTrack, candidate: MashupCandidate) -> float | None:
        return None


def tempo_ratio(vocal_bpm: float, inst_bpm: float, tol: float = TEMPO_TOL) -> float | None:
    """Stretch to put on the instrumental so its grid meets the vocal's (1x, 2x or 0.5x), or None if beyond ``tol``."""
    ratios = [inst_bpm / (vocal_bpm * m) for m in (1.0, 2.0, 0.5)]
    r = min(ratios, key=lambda x: abs(np.log(x)))
    return float(r) if abs(r - 1.0) <= tol + 1e-9 else None


def _vocal_units(v: MashupTrack, bars: int, max_units: int) -> list[tuple[int, float]]:
    """(start bar, phrase strength 0..1) of the strongest ``bars``-long stretches that carry singing."""
    w = _presence(v.vocal_db)
    out = []
    for s in range(0, v.bars - bars + 1, max(1, bars // 2)):
        seg = w[s:s + bars]
        if seg.mean() >= 0.25:
            out.append((s, float(seg.mean())))
    out.sort(key=lambda x: -x[1])
    return out[:max_units]


def rank_pairs(vocal_track: MashupTrack, instrumental_tracks: Sequence[MashupTrack], *, bars: int = 8,
               key_shifts: Sequence[int] = tuple(range(-MAX_KEY_SHIFT, MAX_KEY_SHIFT + 1)),
               tempo_tolerance: float = TEMPO_TOL, max_units: int = 6, top: int | None = 50,
               reranker: Reranker | None = None, rerank_top: int = 20, blend: float = 0.5) -> list[MashupCandidate]:
    """Vocals of ``vocal_track`` over each of ``instrumental_tracks``: every strong vocal phrase at every
    instrumental slot (every 2 bars) and key shift, best first. Returns at most ``top`` candidates.

    Method: see the module note. ``score`` is a heuristic, not a probability. When a ``reranker`` is given its
    answer for the best ``rerank_top`` candidates is blended in: ``(1 - blend) heuristic + blend learned``."""
    units = _vocal_units(vocal_track, bars, max_units)
    v_w = _presence(vocal_track.vocal_db)
    v_peak_db = float(vocal_track.vocal_db.max()) if vocal_track.bars else SILENT_DB
    found: list[tuple[MashupCandidate, MashupTrack]] = []
    for inst in instrumental_tracks:
        ratio = tempo_ratio(vocal_track.bpm, inst.bpm, tempo_tolerance)
        if ratio is None or inst.bars < bars or not units:
            continue
        u, has_u = _instrumental_chroma(inst)
        full = _fullness(inst)
        i_peak = float(inst.vocal_db.max())
        tempo_cost = ((abs(ratio - 1.0) / max(tempo_tolerance, 0.01)) ** 2) * 0.08
        slots = sorted(set(range(0, inst.bars - bars + 1, 2)) | {b for b in inst.section_bars if b <= inst.bars - bars})
        for shift in key_shifts:
            # per-bar consonance of every vocal bar against every instrumental bar: (nv, ni)
            raw = (_rotate(vocal_track.vocal, shift) @ _TABLE) @ u.T
            hbar = np.where(has_u[None, :], harmony01(raw), 0.5)       # drums / silence only: neutral
            for vb, phrase in units:
                w = v_w[vb:vb + bars]
                if w.sum() < bars * 0.25:
                    continue
                for ib in slots:
                    h = hbar[np.arange(vb, vb + bars), np.arange(ib, ib + bars)]
                    harmony = float((w * h).sum() / w.sum())
                    weakest = harmony
                    for s in range(0, bars - 3):
                        ws = w[s:s + 4]
                        if ws.sum() > 0.5:
                            weakest = min(weakest, float((ws * h[s:s + 4]).sum() / ws.sum()))
                    m = ((inst.other_band_db[ib:ib + bars] + inst.gain_db)
                         - (vocal_track.vocal_db[vb:vb + bars] + vocal_track.gain_db) + 3.0) / 12.0
                    masking = float((w * np.clip(m, 0.0, 1.0)).sum() / w.sum())
                    r = (inst.vocal_db[ib:ib + bars] - (i_peak - 24.0)) / 12.0 if i_peak > SILENT_DB + 1 else 0 * w
                    residual = float((w * np.clip(r, 0.0, 1.0)).sum() / w.sum())
                    fit = float(np.clip(W_HARMONY * harmony + W_WEAKEST * weakest - W_MASK * masking
                                        - W_RESID * residual, 0.0, 1.0))
                    placement = float(full[ib:ib + bars].mean())
                    cost = tempo_cost + KEY_COST * abs(shift)
                    heuristic = float(np.clip(fit * (0.15 + 0.85 * placement) * (0.4 + 0.6 * phrase) - cost, 0.0, 1.0))
                    found.append((MashupCandidate(
                        vocal_track.name, inst.name, vb, ib, bars, int(shift), ratio, heuristic, heuristic, fit,
                        harmony, weakest, masking, residual, placement, phrase, cost, None,
                        tuple(float(x) for x in h)), inst))
    found.sort(key=lambda p: -p[0].heuristic)
    if reranker is not None and not isinstance(reranker, NoopReranker):
        head = []
        for cand, inst in found[:rerank_top]:
            learned = reranker.rescore(vocal_track, inst, cand)
            if learned is not None:
                learned = float(np.clip(learned, 0.0, 1.0))
                cand = replace(cand, learned=learned, score=(1 - blend) * cand.heuristic + blend * learned)
            head.append((cand, inst))
        head.sort(key=lambda p: -p[0].score)
        found = head + found[rerank_top:]
    ranked = [c for c, _ in found]
    return ranked if top is None else ranked[:top]


# --------------------------------------------------------------------------------------- transition clash

@dataclass(frozen=True)
class VocalWindow:
    """A run of time where both songs' vocals are active at once."""
    start_s: float               # seconds from the start of the overlap
    end_s: float
    out_time_s: float            # same moment in the outgoing stem file
    in_time_s: float             # same moment in the incoming stem file


@dataclass(frozen=True)
class BarClash:
    """One overlap bar. ``harmonic_*``: 0..1, how badly that song's vocal clashes with the OTHER song's
    instrumental (1 - harmony score), 0 where the vocal is silent or the other song has no pitched content."""
    bar: int                     # 0.. within the overlap
    start_s: float               # seconds from the start of the overlap
    out_bar: int
    in_bar: int
    out_vocal: float             # fraction of the bar the outgoing vocal is active
    in_vocal: float
    both_vocal_s: float          # seconds of this bar with both active
    harmonic_out_over_in: float
    harmonic_in_over_out: float
    masking: float
    clash: float                 # the worst of the above, for ranking where to duck


@dataclass(frozen=True)
class ClashReport:
    """Vocal clashes over a planned overlap between two songs. Heuristic, 0..1, not a probability."""
    vocal_overlap_s: float       # seconds both vocals are active (activity rule of mix/report.py vocal_overlap)
    vocal_on_vocal: float        # that as a fraction of the overlap
    windows: tuple[VocalWindow, ...]
    harmonic_clash: float        # worse direction: vocal-weighted mean of the per-bar harmonic clash
    harmonic_out_over_in: float
    harmonic_in_over_out: float
    vocal_masking: float         # vocal-weighted mean of the worse of: incoming melody over outgoing vocal, and back
    clash: float                 # the largest of vocal_on_vocal, harmonic_clash, vocal_masking
    flagged: bool
    worst_bar: int               # overlap bar with the largest per-bar clash
    bars: int
    overlap_s: float
    per_bar: tuple[BarClash, ...]
    reasons: tuple[str, ...]
    method: str = ("hand-set heuristic, 0..1, not a probability: 50 ms vocal activity (p95-15 dB and -45 dBFS) when the "
                   "tracks were built from audio, else whole-bar vocal level; harmonic clash = 1 - harmony score of "
                   "one vocal's bar chroma against the other song's bass+melody chroma through the directional table; "
                   "per-bar chroma only, no tuning estimate; both songs at full gain unless fade='linear'")


def _bar_windows(t: MashupTrack, bar: int, w: int) -> np.ndarray:
    """bool (w,): the vocal's activity in ``w`` equal slices of ``bar``."""
    if not 0 <= bar < t.bars:
        return np.zeros(w, bool)
    if t.vocal_active is None:
        return np.full(w, bool(_presence(t.vocal_db)[bar] >= 0.5))
    pos = t.bar_start_s(bar) + (np.arange(w) + 0.5) / w * t.bar_s
    idx = (pos / ACTIVITY_WIN_S).astype(int)
    ok = (idx >= 0) & (idx < len(t.vocal_active))
    out = np.zeros(w, bool)
    out[ok] = t.vocal_active[idx[ok]]
    return out


def transition_clash(outgoing: MashupTrack, incoming: MashupTrack, overlap_bars: int, *,
                     out_start_bar: int | None = None, in_start_bar: int = 0, fade: str = "none",
                     vocal_threshold: float = 0.25, masking_threshold: float = 0.35,
                     harmony_threshold: float = 0.5, min_overlap_s: float = 0.5) -> ClashReport:
    """Check a planned overlap of ``overlap_bars`` bars: the outgoing song from ``out_start_bar`` (default: its
    last ``overlap_bars`` bars) against the incoming song from ``in_start_bar`` (default: its first bar).

    Inputs: two ``MashupTrack`` from ``analyse(name, stems, rate, bpm, downbeat_s=...)``: stems as arrays
    (``vocals``, ``bass``, ``other``/``melody``, optional ``drums``), their sample ``rate``, the tempo and the
    time of the first bar (``downbeat_s``); bar ``n`` of a track starts at ``downbeat_s + n * 4 * 60 / bpm``.
    Bars are in each song's own grid; the two grids are laid on top of each other bar for bar.

    Reports, separately:
    * vocal-on-vocal: seconds and windows where both vocals sing (``windows``, ``vocal_overlap_s``);
    * harmonic clash: each vocal's bar chroma against the OTHER song's instrumental through the directional
      consonance table (``harmonic_out_over_in``, ``harmonic_in_over_out``), per bar in ``per_bar``;
    * vocal masking: a melody louder than the other song's vocal in 300-3400 Hz.
    ``per_bar`` lets a caller choose where to duck: sort by ``BarClash.clash``.
    ``fade="linear"`` counts a song only where its linear fade gain is at least -6 dB; ``"none"`` is the worst
    case (both at full gain). Flagged when vocal overlap reaches ``min_overlap_s`` and ``vocal_threshold`` of the
    overlap, or harmonic clash or masking reaches its threshold. Not wired into the Mix planner."""
    if overlap_bars < 1:
        raise ValueError("overlap_bars must be at least 1")
    if fade not in ("none", "linear"):
        raise ValueError("fade must be 'none' or 'linear'")
    o0 = max(0, outgoing.bars - overlap_bars) if out_start_bar is None else out_start_bar
    n = min(overlap_bars, outgoing.bars - o0, incoming.bars - in_start_bar)
    if n < 1 or o0 < 0 or in_start_bar < 0:
        raise ValueError("overlap lies outside the tracks")
    w = max(1, int(round(outgoing.bar_s / ACTIVITY_WIN_S)))
    step = outgoing.bar_s / w
    u_out, has_out = _instrumental_chroma(outgoing)
    u_in, has_in = _instrumental_chroma(incoming)
    harm = lambda v, u, ok: float(1.0 - harmony01(float((v @ _TABLE) @ u))) if v.sum() > 0 and ok else 0.0  # noqa: E731
    rows, wins, vv_s = [], [], 0.0
    both_all = []
    for j in range(n):
        ob, ib = o0 + j, in_start_bar + j
        ao, ai = _bar_windows(outgoing, ob, w), _bar_windows(incoming, ib, w)
        if fade == "linear":
            t = (j * w + np.arange(w) + 0.5) / (n * w)
            ao, ai = ao & (1 - t >= 0.5), ai & (t >= 0.5)
        both = ao & ai
        both_all.append(both)
        fo, fi = float(ao.mean()), float(ai.mean())
        ho = fo * harm(outgoing.vocal[ob], u_in[ib], has_in[ib])
        hi = fi * harm(incoming.vocal[ib], u_out[ob], has_out[ob])
        mo = fo * float(np.clip((incoming.other_band_db[ib] + incoming.gain_db - outgoing.vocal_db[ob]
                                 - outgoing.gain_db + 3.0) / 12.0, 0.0, 1.0))
        mi = fi * float(np.clip((outgoing.other_band_db[ob] + outgoing.gain_db - incoming.vocal_db[ib]
                                 - incoming.gain_db + 3.0) / 12.0, 0.0, 1.0))
        bs = float(both.sum() * step)
        rows.append(BarClash(j, j * outgoing.bar_s, ob, ib, fo, fi, bs, ho, hi, max(mo, mi),
                             max(bs / outgoing.bar_s, ho, hi, mo, mi)))
        vv_s += bs
    flat = np.concatenate(both_all)
    for a, b in _runs(flat):
        j = a // w
        x = a * step
        wins.append(VocalWindow(round(x, 3), round(b * step, 3),
                                round(outgoing.bar_start_s(o0) + x, 3),
                                round(incoming.bar_start_s(in_start_bar) + x * incoming.bar_s / outgoing.bar_s, 3)))
    fo_w = np.array([r.out_vocal for r in rows]), np.array([r.in_vocal for r in rows])

    def wmean(vals, wts):
        return float(np.sum(vals) / max(np.sum(wts), 1e-9)) if np.sum(wts) > 0 else 0.0
    h_out = wmean([r.harmonic_out_over_in for r in rows], fo_w[0])    # harm already scaled by presence
    h_in = wmean([r.harmonic_in_over_out for r in rows], fo_w[1])
    mask = wmean([r.masking for r in rows], np.maximum(fo_w[0], fo_w[1]))
    total_s = n * outgoing.bar_s
    vv = vv_s / total_s
    hc = max(h_out, h_in)
    reasons = []
    if vv_s >= min_overlap_s and vv >= vocal_threshold:
        reasons.append(f"both songs sing for {vv_s:.1f} s of the overlap ({vv:.2f} >= {vocal_threshold:.2f})")
    if hc >= harmony_threshold:
        side = "outgoing vocal over the incoming instrumental" if h_out >= h_in else \
            "incoming vocal over the outgoing instrumental"
        reasons.append(f"harmonic clash: {side} ({hc:.2f} >= {harmony_threshold:.2f})")
    if mask >= masking_threshold:
        reasons.append(f"a melody masks the other song's vocal (masking {mask:.2f} >= {masking_threshold:.2f})")
    worst = int(np.argmax([r.clash for r in rows]))
    return ClashReport(vv_s, vv, tuple(wins), hc, h_out, h_in, mask, max(vv, hc, mask), bool(reasons), worst, n,
                       total_s, tuple(rows), tuple(reasons))


def _runs(mask: np.ndarray) -> list[tuple[int, int]]:
    """[start, end) index pairs of the True runs of a bool array."""
    if not mask.any():
        return []
    d = np.diff(np.concatenate(([0], mask.astype(np.int8), [0])))
    return list(zip(np.nonzero(d == 1)[0].tolist(), np.nonzero(d == -1)[0].tolist()))
