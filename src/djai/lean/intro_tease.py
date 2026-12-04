"""Intros v2, PR-3: the melody tease (docs/products/INTROS-V2.md section 12; ledger DJAI-390..393).

The drum intro of PR-2 gets, on its last bars, one short motif of the song's own melody ("other") stem: a stab or pluck,
high-passed and low-passed so it sounds like a distant teaser, then the full song enters. This module only decides and
builds the tease *layer* (a stereo array on the intro's time axis); ``intro_render`` adds it to the loop and
``intro_qa.check_tease`` gates it. Pure functions on arrays; nothing is read from or written to disk.

Steps (owner's spec of 4 Dec, DJAI-390..393):

1. **Source** (``choose_source``): every 1-bar window of the melody stem on the drum-attack downbeat grid is measured:
   vocal-stem energy (must be near zero), crest factor and rhythmic gaps (stab/pluck against pad), spectral flatness of the
   high band (separation artefacts). The best stab wins; with none, the turnaround bar before Chorus 1 (sections from the
   analysis record, no new section detector); with none of those, the tease falls back.
2. **Fallbacks, each with its reason** (``plan_tease``): ``dense_pads``, ``separation_artefacts``,
   ``no_vocal_free_window``, and ``redrum_not_built`` (the track opens on its own riff: the "Re-Drum" edit, drums placed
   under the original opening, is **not built**; the tease is refused for that song and ``--tease drums`` gives PR-2's
   intro). When the melody fails but the key is known: a one-beat root-note stab cut from the bass stem (synthesised only if
   no bass note of the key can be cut).
3. **Sound** (``process``): high-pass 200 Hz 24 dB/oct, bell -2.5 dB at 350 Hz, low-pass 12 dB/oct swept per bar, level
   under the melody stem's own chorus level, a tempo-synced stereo delay; the slice runs 200 ms past the bar line and that
   overhang fades out exponentially (never a hard cut).
4. **Arrangement** (``arrangement``): 8- and 16-bar tables, with the genre rules of the existing family key.

Every number marked [proposal] is mine: a starting value chosen on the synthetic fixtures of ``intro_fixtures``
(``melody=`` layers), not measured on real songs. Heuristic scores are not probabilities. Implemented and tested on
synthetic stems only; measured on no real song; listening accepted: none (DJAI-352).

Reused, not copied (DJAI-368): ``fades.declick``, ``hear.probes.peaking`` (the RBJ bell), ``ears.common.band_sos`` (the
Butterworth sections every filter here uses), ``mashup.vocal_activity`` frame size, ``setplan.PITCHES`` for the key.
"""
from __future__ import annotations

import numpy as np
from scipy.signal import sosfilt, welch

from . import fades
from .ears.common import band_sos, to_mono
from .hear.probes import peaking

TEASES = ("drums", "tease")                  # the customer control; "tease" is the default (DJAI-393)

# ---- source selection [proposal unless tagged] -----------------------------------------------------------------
LEVEL_MIN_DB = -45.0       # melody bar mean-square level (dBFS) under this: nothing plays in that bar
VOCAL_MAX_DB = -50.0       # vocal-stem bar level over the window plus its overhang: "near zero" (separation bleed allowed)
VOCAL_FRAME_DB = -42.0     # and no 50 ms frame of the vocal stem over this
FRAME_S = 0.010            # frame of the crest/gap measurements
GAP_DB = 20.0              # a frame this far under the bar's loudest frame is a gap
CREST_STAB_DB = 12.0       # peak over RMS of a stab/pluck bar (a sustained chord measures about 3-8 dB)
GAP_STAB = 0.30            # share of gap frames of a stab/pluck bar (a pad has none)
PAD_CREST_DB = 10.0        # under this crest AND flat RMS: a dense pad
PAD_FLAT_DB = 2.0          # std of the frame levels (those within 40 dB of the loudest) under this: flat
HF_BAND = (6000.0, 16000.0)
HF_FLAT_MAX = 0.5          # spectral flatness (geometric / arithmetic mean of the PSD) of the high band over this ...
HF_SHARE_MIN_DB = -40.0    # ... when that band holds at least this much of the window's energy: separation artefacts
RIFF_REL_DB = -6.0         # a melody bar within this of the stem's median active bar, on the first groove bar: a riff
OVERHANG_PENALTY = 0.5     # score minus this x (the next bar's first 200 ms peak / this bar's peak)

# ---- sound ---------------------------------------------------------------------------------------------------
OVERHANG_S = 0.2           # [owner 150-250 ms, my pick] slice past the bar line
OVERHANG_END_DB = -40.0    # [proposal] the exponential fade reaches this over the overhang
LEAD_S = 0.006             # the slice starts this long before the downbeat attack so the 5 ms declick ends before it
HPF_HZ = 200.0             # [owner] 24 dB/oct = 4th-order Butterworth
BELL = (350.0, -2.5, 1.0)  # [owner] Hz, dB; Q [proposal]
LPF_ORDER = 2              # [owner] 12 dB/oct
LEVEL_UNDER_CHORUS_DB = -5.0   # [owner] 8-bar tease level under the melody stem's own chorus level
DELAY_WET, DELAY_FEEDBACK, DELAY_TAPS = 0.2, 0.3, 6   # [owner] 20 % wet send, 30 % feedback; tap count [proposal]
LOW_QA_HZ, LOW_QA_DB = 180.0, -30.0                   # [owner] the tease holds under this much below 180 Hz

# ---- root-note alternative -----------------------------------------------------------------------------------
ROOT_DB = -10.0            # [owner] under the bass stem's own beat-1 level
ROOT_LPF_HZ = 500.0        # [proposal] "low-passed"
ROOT_PITCH_BAND = (30.0, 400.0)
KEY_MIN_CONFIDENCE = 0.03  # [proposal] synthesis only: ``setplan.estimate_key`` best-minus-second correlation margin
SYNTH_MIDI_BASE = 36       # C2: the tonic is synthesised in this octave
SYNTH_DECAY_S = 0.25

# ---- bass blend (DJAI-395): the bass stem as its own layer ---------------------------------------------------
BASS_LATE_GAIN = 0.5       # [owner, 4 Dec update] bass/808 stem at 50 % alongside the drums on the last 4 bars
BASS_EARLY_GAIN = 0.4      # PR-2's ``intro_loop.BASS_BLEND``: the earlier bars, only when the family/customer wants bass
BASS_LATE_BARS = 4         # bars 5-8 of an 8-bar intro, bars 13-16 of 16

# ---- genre rules by the existing family key (genre_rules.json) -----------------------------------------------
HOUSE_FAMILIES = ("house", "techno")
LOOP_FAMILIES = ("hip_hop", "trap", "rnb")
PLUCK_FAMILIES = ("pop", "reggaeton", "afrobeats")


# ======================================================================================= arrangement
DEFAULT_8 = ((4, 1500.0, -6.0), (5, 1500.0, -6.0), (6, 3500.0, -4.0), (7, 6000.0, -2.0))   # [owner, 4 Dec update]


def arrangement(n_bars: int, family: str | None) -> dict:
    """The tease plan for an ``n_bars`` intro (8 or 16): ``hits`` = ``(bar, lpf_hz, level_db)`` with ``bar`` the 0-based
    intro bar whose beat 1 carries the motif and ``level_db`` under the melody stem's chorus level. Default [owner, with
    the update of 4 Dec]: 8 bars: bars 5-6 LPF 1.5 kHz at -6 dB, bar 7 3.5 kHz at -4 dB, bar 8 6 kHz at -2 dB (muted on
    beat 4 by the loop's mute; this replaces the flat -5 dB); 16 bars: bars 9-12 1.8 kHz -6 dB, bars 13-16
    6 kHz -3 dB (bar 16 carries the stab on beat 1 and is muted on beat 4 by the loop's mute). Genre rules (families of
    ``genre_rules.json``): house/techno every 2 bars with a dotted-1/8 delay; hip-hop/trap/rnb a filtered 2-bar loop
    (LPF 1.5 kHz, -5 dB) over the last 4 bars; pop/reggaeton/afrobeats the pluck on the 3 bars before the last
    (bars 5-7 of 8) with the default's first three levels. A 16-bar intro uses the last 8 bars for the loop and pluck rules
    [proposal: the owner's text gives bar numbers for 8]."""
    if n_bars not in (8, 16):
        raise ValueError(f"an intro has 8 or 16 bars, not {n_bars}")
    if n_bars == 8:
        default = list(DEFAULT_8)
    else:
        default = [(b, 1800.0, -6.0) for b in range(8, 12)] + [(b, 6000.0, -3.0) for b in range(12, 16)]
    out = {"rule": "default", "hits": default, "delay_dotted": False, "motif_bars": 1}
    if family in HOUSE_FAMILIES:
        out.update(rule="house_techno", hits=[h for h in default if (h[0] - default[0][0]) % 2 == 0], delay_dotted=True)
    elif family in LOOP_FAMILIES:
        last = n_bars - 4
        out.update(rule="loop_hiphop", hits=[(b, 1500.0, -5.0) for b in range(last, n_bars)], motif_bars=2)
    elif family in PLUCK_FAMILIES:
        s = n_bars - 4
        out.update(rule="pluck_pop", hits=[(s + i, lpf, db) for i, (_, lpf, db) in enumerate(DEFAULT_8[:3])])
    return out


# ======================================================================================= measurements
def _ms_db(x: np.ndarray) -> float:
    return float(10 * np.log10(np.mean(np.square(x, dtype=np.float64)) + 1e-12)) if len(x) else -120.0


def _frames_db(x: np.ndarray, rate: int, frame_s: float = FRAME_S) -> np.ndarray:
    f = max(1, int(round(frame_s * rate)))
    n = len(x) // f
    if n == 0:
        return np.array([_ms_db(x)])
    return 10 * np.log10(np.mean(np.square(x[:n * f].astype(np.float64)).reshape(n, f), axis=1) + 1e-12)


def hf_flatness(x: np.ndarray, rate: int) -> dict:
    """Flatness (0..1; 1 = white) of the 6-16 kHz Welch PSD of ``x`` and that band's share of the energy, dB. A noisy
    stem (separation artefacts, hi-hat bleed) is flat; a plucked chord has almost nothing up there, so the share is
    read first: flatness only counts when the band holds at least ``HF_SHARE_MIN_DB`` of the energy."""
    f, p = welch(np.asarray(x, np.float64), rate, nperseg=min(2048, max(256, len(x))))
    sel = (f >= HF_BAND[0]) & (f <= min(HF_BAND[1], 0.45 * rate))
    if not sel.any() or p.sum() <= 0:
        return {"flatness": 0.0, "share_db": -120.0, "artefacts": False}
    q = p[sel] + 1e-30
    flat = float(np.exp(np.mean(np.log(q))) / np.mean(q))
    share = float(10 * np.log10(p[sel].sum() / p.sum() + 1e-30))
    return {"flatness": round(flat, 4), "share_db": round(share, 2),
            "artefacts": bool(flat > HF_FLAT_MAX and share >= HF_SHARE_MIN_DB)}


def bar_stats(other: np.ndarray, vocals: np.ndarray, rate: int, grid: np.ndarray) -> list[dict]:
    """One row per bar of the downbeat ``grid`` (attack times, s): melody level, crest factor, gap share, flatness of the
    frame levels, the vocal stem's level over the bar plus the overhang, and how loud the next 200 ms are against the bar.
    ``eligible`` = the melody plays and the vocal is near zero; ``pad_like`` = low crest and flat RMS; ``stab_like`` =
    high crest and rhythmic gaps; ``score`` ranks stab-like bars (crest over 20 dB plus gap share minus the overhang
    penalty)."""
    m, v = to_mono(other), to_mono(vocals)
    ov = int(OVERHANG_S * rate)
    rows = []
    for b in range(len(grid) - 1):
        a, e = int(round(grid[b] * rate)), int(round(grid[b + 1] * rate))
        if e + ov > len(m):
            break
        x, nxt = m[a:e], m[e:e + ov]
        db = _ms_db(x)
        peak = float(np.abs(x).max()) if len(x) else 0.0
        crest = 20 * np.log10(peak / (np.sqrt(np.mean(np.square(x, dtype=np.float64))) + 1e-12) + 1e-12) if peak else 0.0
        fr = _frames_db(x, rate)
        top = float(fr.max())
        gap = float(np.mean(fr < top - GAP_DB))
        act = fr[fr > top - 40.0]
        flat = float(np.std(act)) if len(act) > 1 else 0.0
        vw = v[a:e + ov]
        v_db = _ms_db(vw)
        v_fr = float(_frames_db(vw, rate, 0.05).max())
        tail = float(np.abs(nxt).max() / (peak + 1e-12)) if peak else 0.0
        active = db > LEVEL_MIN_DB
        pad = active and crest < PAD_CREST_DB and flat < PAD_FLAT_DB
        stab = active and crest >= CREST_STAB_DB and gap >= GAP_STAB
        free = v_db <= VOCAL_MAX_DB and v_fr <= VOCAL_FRAME_DB
        rows.append({"bar": b, "start_s": float(grid[b]), "end_s": float(grid[b + 1]), "level_db": round(db, 2),
                     "crest_db": round(float(crest), 2), "gap_share": round(gap, 3), "flat_db": round(flat, 2),
                     "vocal_db": round(v_db, 2), "vocal_frame_db": round(v_fr, 2), "overhang_ratio": round(tail, 3),
                     "eligible": bool(active and free), "pad_like": bool(pad), "stab_like": bool(stab),
                     "score": round(float(crest) / 20.0 + gap - OVERHANG_PENALTY * min(tail, 1.0), 4) if stab else None})
    return rows


CHORUS_BARS = 4            # [proposal] the chorus level is read over this many bars from where chorus 1 starts
PRE_CHORUS_BARS = 8        # [proposal] the pre-chorus pluck is looked for this many bars before chorus 1


def _bar_s(rows: list[dict]) -> float:
    return float(np.median([r["end_s"] - r["start_s"] for r in rows])) if rows else 0.0


def chorus_level_db(other: np.ndarray, rate: int, rows: list[dict], sections: dict | None) -> dict:
    """The melody stem's own chorus level (mean-square dB): over ``CHORUS_BARS`` bars from ``sections["chorus1_s"]`` (the
    analysis record's first chorus, as ``intro_render.find_sections`` reads it), else (no sections, or silence there) the
    90th percentile of the bar levels that play [proposal; ``source`` says which]."""
    m = to_mono(other)
    c1 = (sections or {}).get("chorus1_s")
    if c1 is not None and rows:
        a, b = int(c1 * rate), int((c1 + CHORUS_BARS * _bar_s(rows)) * rate)
        if b - a > rate // 2 and _ms_db(m[a:b]) > LEVEL_MIN_DB:
            return {"db": _ms_db(m[a:b]), "source": "chorus_1_from_record", "section": [c1, b / rate]}
    lv = [r["level_db"] for r in rows if r["level_db"] > LEVEL_MIN_DB]
    return {"db": float(np.percentile(lv, 90)) if lv else None, "source": "p90_active_bars", "section": None}


def turnaround_bar(rows: list[dict], sections: dict | None) -> int | None:
    """The bar just before chorus 1 starts (its end is ``sections["chorus1_s"]``), or None."""
    c1 = (sections or {}).get("chorus1_s")
    if c1 is None or not rows:
        return None
    ends = np.array([r["end_s"] for r in rows])
    i = int(np.argmin(np.abs(ends - c1)))
    return i if abs(ends[i] - c1) < 0.5 * (rows[i]["end_s"] - rows[i]["start_s"]) else None


def choose_source(rows: list[dict], sections: dict | None, family: str | None, first_bar: int,
                  other: np.ndarray, rate: int) -> dict:
    """Pick the window or say why none. ``status``: ``ok`` (``bar``, ``motif_bars``, ``how``) or ``fallback`` with
    ``reason`` in redrum_not_built, no_vocal_free_window, dense_pads, separation_artefacts."""
    if not rows:
        return {"status": "fallback", "reason": "no_vocal_free_window", "detail": "no bar to measure"}
    active = [r["level_db"] for r in rows if r["level_db"] > LEVEL_MIN_DB]
    med = float(np.median(active)) if active else None
    if first_bar < len(rows):                                   # (d) the song opens on its own riff
        r0 = rows[first_bar]
        if r0["eligible"] and not r0["pad_like"] and med is not None and r0["level_db"] >= med + RIFF_REL_DB:
            return {"status": "fallback", "reason": "redrum_not_built", "riff_bar": first_bar,
                    "riff_db": r0["level_db"], "median_db": med,
                    "detail": f"bar {first_bar} carries the melody ({r0['level_db']:.1f} dB, median {med:.1f}): the song "
                              "opens on its own riff; the drums go under it (`redrum_audio`) or the intro falls back to drums"}
    free = [r for r in rows if r["eligible"]]
    if not free:
        return {"status": "fallback", "reason": "no_vocal_free_window",
                "detail": "no bar has the melody playing with the vocal stem near zero"}
    pool = free
    c1 = (sections or {}).get("chorus1_s")
    if family in PLUCK_FAMILIES and c1 is not None:             # the pre-chorus pluck: the bars just before chorus 1
        lo = c1 - PRE_CHORUS_BARS * _bar_s(rows)
        pool = [r for r in free if lo - 1e-3 <= r["start_s"] < c1] or free
    stabs = [r for r in pool if r["stab_like"]]
    how = "scan"
    if stabs:
        pick = max(stabs, key=lambda r: r["score"])
    else:
        t = turnaround_bar(rows, sections)
        pick = rows[t] if t is not None and rows[t]["eligible"] and not rows[t]["pad_like"] else None
        how = "turnaround_before_chorus_1"
        if pick is None:
            best = max(free, key=lambda r: r["crest_db"])
            return {"status": "fallback", "reason": "dense_pads",
                    "detail": f"no stab-like bar (best crest {best['crest_db']:.1f} dB, need {CREST_STAB_DB:g}); "
                              "no usable turnaround bar before Chorus 1"}
    a, e = int(round(pick["start_s"] * rate)), int(round(pick["end_s"] * rate + OVERHANG_S * rate))
    art = hf_flatness(to_mono(other)[a:e], rate)
    if art["artefacts"]:
        return {"status": "fallback", "reason": "separation_artefacts",
                "detail": f"high-band flatness {art['flatness']} with {art['share_db']} dB of the energy up there"}
    motif = 1
    if family in LOOP_FAMILIES and pick["bar"] + 1 < len(rows) and rows[pick["bar"] + 1]["eligible"]:
        motif = 2
    return {"status": "ok", "bar": pick["bar"], "motif_bars": motif, "how": how, "row": pick, "hf": art}


# ======================================================================================= sound
def _lowpass(x: np.ndarray, rate: int, hz: float) -> np.ndarray:
    return sosfilt(band_sos(rate, None, hz, order=LPF_ORDER), x, axis=0)


def delay_stereo(x: np.ndarray, rate: int, delay_s: float, wet: float = DELAY_WET, feedback: float = DELAY_FEEDBACK,
                 taps: int = DELAY_TAPS) -> np.ndarray:
    """Tempo-synced ping-pong: ``x`` dry plus a ``wet`` send of its mono sum repeating every ``delay_s``, each repeat
    ``feedback`` of the one before, alternating right and left. Longer than ``x`` by ``taps * delay_s``."""
    d = int(round(delay_s * rate))
    out = np.zeros((len(x) + taps * d, 2), np.float32)
    out[:len(x)] = x
    mono = x.mean(axis=1)
    for k in range(1, taps + 1):
        out[k * d:k * d + len(x), k % 2] += wet * feedback ** (k - 1) * mono
    return out


def cut_with_tail(stem: np.ndarray, rate: int, start_s: float, end_s: float) -> np.ndarray:
    """The slice of ``stem`` from just before the downbeat attack ``start_s`` to ``end_s`` plus ``OVERHANG_S``. The
    overhang is faded out exponentially to ``OVERHANG_END_DB`` and, when a new hit begins inside it, cut 3 ms before that
    hit; the slice never ends in a hard cut at the bar line (the end gets ``fades.declick`` last)."""
    a = max(0, int(round((start_s - LEAD_S) * rate)))
    e = int(round(end_s * rate))
    n_ov = int(round(OVERHANG_S * rate))
    x = np.array(stem[a:e + n_ov], np.float32)
    ov = x[e - a:]
    if len(ov):
        body = x[:e - a]
        peak = float(np.abs(body).max()) if len(body) else 0.0
        ref = float(np.abs(body[-int(0.005 * rate):]).max()) if len(body) else 0.0    # what still rings at the bar line
        # a new hit = the overhang jumps over both half the bar's peak and 4x what was ringing (a sustained note is no hit)
        hit = np.flatnonzero(np.abs(ov).max(axis=1) > max(0.5 * peak, 4.0 * ref)) if peak > 0 else []
        keep = len(ov) if not len(hit) else max(0, int(hit[0]) - int(0.003 * rate))
        env = 10 ** (OVERHANG_END_DB * np.arange(len(ov)) / max(n_ov, 1) / 20.0)
        ov = ov * env[:, None].astype(np.float32)
        x = np.concatenate([body, ov[:keep]])
    return fades.declick(x, rate)


def process(x: np.ndarray, rate: int, lpf_hz: float) -> np.ndarray:
    """High-pass 200 Hz (24 dB/oct), bell -2.5 dB at 350 Hz, low-pass at ``lpf_hz`` (12 dB/oct). The 800 Hz-3.5 kHz core is
    untouched (the low-pass is above it for the hits at 1.5 kHz and over: those cut the core's top by design [owner])."""
    y = sosfilt(band_sos(rate, HPF_HZ, None, order=4), np.asarray(x, np.float64), axis=0)
    y = np.stack([peaking(y[:, c], rate, *BELL) for c in range(y.shape[1])], axis=1)   # ``peaking`` filters one channel
    return _lowpass(y, rate, lpf_hz).astype(np.float32)


def _scale_to(x: np.ndarray, nominal: int, target_db: float) -> np.ndarray:
    """Scale ``x`` so that its first ``nominal`` frames (the motif, without the overhang) have mean-square level ``target_db``."""
    cur = _ms_db(x[:nominal])
    return x * np.float32(10 ** ((target_db - cur) / 20.0))


def _place(layer: np.ndarray, x: np.ndarray, at: int, stop: int, rate: int) -> None:
    """Add ``x`` at sample ``at``, cut at ``stop`` (the intro's end); a cut is a 3 ms fade."""
    n = min(len(x), stop - at)
    if n <= 0:
        return
    seg = np.array(x[:n], copy=True)
    if n < len(x):
        k = min(n, int(0.003 * rate))
        seg[-k:] *= np.linspace(1.0, 0.0, k, dtype=np.float32)[:, None]
    layer[at:at + n] += seg


# ======================================================================================= bass blend
def bass_gains(n_bars: int, early: bool) -> list[float]:
    """Gain of the bass stem per intro bar: ``BASS_LATE_GAIN`` on the last 4 bars; before them ``BASS_EARLY_GAIN`` when the
    family or the customer asked for the bass layer (``early``), else silence."""
    return [BASS_LATE_GAIN if b >= n_bars - BASS_LATE_BARS else (BASS_EARLY_GAIN if early else 0.0) for b in range(n_bars)]


def bass_envelope(frames: int, pre: int, period: int, gains: list[float], rate: int) -> np.ndarray:
    """Per-sample gain of the bass layer: ``gains[b]`` on intro bar ``b`` (bar ``b`` starts at ``pre + b * period / 4``).
    A change of gain is a ``fades.SPLICE_MS`` equal-gain ramp that ends ``fades.SPLICE_LEAD_MS`` before the bar's
    downbeat, as every splice of the intro does (no step inside a bass note)."""
    env = np.zeros(frames, np.float32)
    bar = period / 4.0
    n = max(1, int(round(fades.SPLICE_MS * 1e-3 * rate)))
    lead = int(round(fades.SPLICE_LEAD_MS * 1e-3 * rate))
    ends = [max(0, pre + int(round(b * bar)) - lead) for b in range(len(gains))] + [frames]
    ramp = fades.crossfade_gains(n, 1.0)[1]
    prev = 0.0
    for b, g in enumerate(gains):
        env[ends[b]:ends[b + 1]] = g
        if g != prev and ends[b] - n >= 0:
            env[ends[b] - n:ends[b]] = prev + (g - prev) * ramp
        prev = g
    return env


# ======================================================================================= root-note alternative
def _pitch_class(x: np.ndarray, rate: int) -> int | None:
    """Pitch class (C = 0) of the strongest partial between 30 and 400 Hz, from one Hann-windowed FFT."""
    if len(x) < 256 or _ms_db(x) < LEVEL_MIN_DB:
        return None
    n = 1 << 16
    sp = np.abs(np.fft.rfft(x * np.hanning(len(x)), n))
    f = np.fft.rfftfreq(n, 1 / rate)
    sel = (f >= ROOT_PITCH_BAND[0]) & (f <= ROOT_PITCH_BAND[1])
    return int(round(69 + 12 * np.log2(f[sel][np.argmax(sp[sel])] / 440.0))) % 12


def root_stab(bass: np.ndarray, vocals: np.ndarray, rate: int, grid: np.ndarray, key: dict | None) -> dict:
    """A one-beat root-note stab: the beat-1 slice of a bar of the bass stem whose note is the key's tonic (vocal-free),
    else a synthesised tonic. ``status`` ok (``audio`` mono-in-stereo with tail, ``level_db``, ``source``) or
    ``fallback`` (``no_key``, ``key_unsure``). The bass cut is tried first, synthesis only if it fails (owner)."""
    from .setplan import PITCHES            # deferred: setplan pulls the energy/timbre modules
    if not key or key.get("tonic") not in PITCHES:
        return {"status": "fallback", "reason": "no_key"}
    tonic = PITCHES.index(key["tonic"])
    bm, vm = to_mono(bass), to_mono(vocals)
    ov = int(OVERHANG_S * rate)
    cands, lv_all = [], []
    for b in range(len(grid) - 1):
        a = int(round(grid[b] * rate))
        beat = int(round((grid[b + 1] - grid[b]) / 4 * rate))
        if a + beat + ov > len(bm):
            break
        seg = bm[a:a + beat]
        db = _ms_db(seg)
        if db <= LEVEL_MIN_DB:
            continue
        lv_all.append(db)
        free = _ms_db(vm[a:a + beat + ov]) <= VOCAL_MAX_DB
        if free and _pitch_class(seg, rate) == tonic:
            cands.append((db, b, a, beat))
    if cands:
        db, b, a, beat = max(cands)                      # the loudest clean beat 1 on the tonic
        t0 = grid[b]
        x = cut_with_tail(bass, rate, t0, t0 + beat / rate)
        x = _lowpass(np.asarray(x, np.float64), rate, ROOT_LPF_HZ).astype(np.float32)
        level = float(np.median(lv_all)) + ROOT_DB
        return {"status": "ok", "audio": _scale_to(x, min(beat, len(x)), level), "level_db": level, "beat": beat,
                "source": {"how": "bass_cut", "bar": b, "tonic": key["tonic"]},
                "vocal": np.asarray(vocals[max(0, a - int(LEAD_S * rate)):a + beat + ov])}
    if float(key.get("confidence", 0.0)) < KEY_MIN_CONFIDENCE:
        return {"status": "fallback", "reason": "key_unsure",
                "detail": f"no bass note on the tonic and key confidence {key.get('confidence')} < {KEY_MIN_CONFIDENCE}"}
    beat = int(round((grid[1] - grid[0]) / 4 * rate))
    n = beat + ov
    t = np.arange(n) / rate
    hz = 440.0 * 2 ** ((SYNTH_MIDI_BASE + tonic - 69) / 12)
    env = np.minimum(t / 0.005, 1.0) * np.exp(-t / SYNTH_DECAY_S)
    s = (np.sin(2 * np.pi * hz * t) * env).astype(np.float32)
    s[beat:] *= (10 ** (OVERHANG_END_DB * np.arange(n - beat) / ov / 20.0)).astype(np.float32)
    x = fades.declick(np.repeat(s[:, None], 2, axis=1), rate)
    level = (float(np.median(lv_all)) if lv_all else -30.0) + ROOT_DB
    return {"status": "ok", "audio": _scale_to(x, beat, level), "level_db": level, "beat": beat,
            "source": {"how": "synth", "tonic": key["tonic"], "hz": round(hz, 2)}, "vocal": None}


# ======================================================================================= the layer
def plan_tease(stems: dict, rate: int, grid: np.ndarray, plan: dict, geometry: dict, *, family: str | None,
               sections: dict | None = None, key=None) -> dict:
    """Decide and build the tease layer for one intro.

    ``stems``: ``other`` (the melody stem), ``vocals``, ``bass``. ``grid``: drum-attack downbeats from B0
    (``intro_loop.downbeat_grid``). ``plan``: the ``plan_anchor`` dict (bars, ``b_groove_bar``). ``geometry``: where the
    intro's bars are: ``pre`` (pre-roll frames), ``period`` (4 bars, frames), ``entry`` (frames, the song's first sample),
    ``beat`` (frames). ``key``: a ``setplan.estimate_key`` dict, or a callable returning one (called only when the melody
    tease failed), or None.

    Returns ``{"status": "used", "layer", "vocal", "low_exempt", ...}`` or ``{"status": "fallback", "reason", ...}``
    (drums + bass only; ``reason`` names why) or ``{"status": "fallback", "reason": "redrum_not_built", "detail"}`` (the track opens on its own riff: the drums intro)."""
    n_bars = plan["intro"]["bars"]
    rows = bar_stats(stems["other"], stems["vocals"], rate, grid)
    src = choose_source(rows, sections, family, plan["b_groove_bar"], stems["other"], rate)
    rep = {"requested": "tease", "melody": {k: v for k, v in src.items() if k not in ("row",)}}
    if src.get("reason") == "redrum_not_built":
        return {**rep, "status": "fallback", "reason": "redrum_not_built", "detail": src["detail"]}
    arr = arrangement(n_bars, family)
    bar_f = geometry["period"] / 4.0
    entry = geometry["entry"]
    layer = np.zeros((entry, 2), np.float32)
    last = np.zeros((entry, 2), np.float32)        # the hit on the last bar, apart: the scratch may take that bar
    delay_s = 60.0 / (240.0 / plan["bar_s"]) / 2.0 * (1.5 if arr["delay_dotted"] else 1.0)
    if src["status"] == "ok":
        ch = chorus_level_db(stems["other"], rate, rows, sections)
        rep["chorus_level"] = ch
        m_bars = src["motif_bars"]
        t0, t1 = grid[src["bar"]], grid[min(src["bar"] + m_bars, len(grid) - 1)]
        raw = cut_with_tail(stems["other"], rate, t0, t1)
        nominal = int(round((t1 - t0) * rate)) + int(round(LEAD_S * rate))
        hits = arr["hits"]
        for i, (bar, lpf, db) in enumerate(hits):
            if m_bars == 2 and (bar - hits[0][0]) % 2:
                continue                                     # a 2-bar motif plays every second bar of the 4-bar loop
            y = process(raw, rate, lpf)
            y = _scale_to(y, min(nominal, len(y)), ch["db"] + db)
            y = delay_stereo(y, rate, delay_s)
            at = geometry["pre"] + int(round(bar * bar_f)) - int(round(LEAD_S * rate))
            _place(last if bar == n_bars - 1 else layer, y, at, entry, rate)
        rep.update(status="used", mode="melody", layer=layer, last=last, low_exempt=False,
                   vocal=np.asarray(stems["vocals"][int(max(0, t0 - LEAD_S) * rate):int((t1 + OVERHANG_S) * rate)]),
                   source={"bar": src["bar"], "motif_bars": m_bars, "how": src["how"], "crest_db": src["row"]["crest_db"],
                           "gap_share": src["row"]["gap_share"], "vocal_db": src["row"]["vocal_db"],
                           "start_s": round(t0, 4), "end_s": round(t1, 4), "hf": src["hf"]},
                   arrangement={"rule": arr["rule"], "hits": hits, "delay_s": round(delay_s, 4),
                                "delay_dotted": arr["delay_dotted"]},
                   tail={"overhang_ms": OVERHANG_S * 1000, "fade_end_db": OVERHANG_END_DB})
        return rep
    # the melody tease failed: the root-note stab if the key is known, else drums + bass only
    k = key() if callable(key) else key
    root = root_stab(stems["bass"], stems["vocals"], rate, grid, k)
    rep["root_note"] = {"status": root["status"], "reason": root.get("reason")}
    if root["status"] != "ok":
        return {**rep, "status": "fallback", "reason": src["reason"], "detail": src["detail"]}
    first = n_bars - 4                                       # beat 1 of bars 5-8 (the last 4 bars of a 16-bar intro)
    for bar in range(first, n_bars):
        at = geometry["pre"] + int(round(bar * bar_f))
        _place(last if bar == n_bars - 1 else layer, root["audio"], at - int(round(LEAD_S * rate)), entry, rate)
    rep.update(status="used", mode="root_note", layer=layer, last=last, low_exempt=True, vocal=root["vocal"],
               source={**root["source"], "level_db": round(root["level_db"], 2), "reason_melody_failed": src["reason"]},
               arrangement={"rule": "root_note", "bars": list(range(first, n_bars)), "beat": 1},
               tail={"overhang_ms": OVERHANG_S * 1000, "fade_end_db": OVERHANG_END_DB})
    return rep


# ======================================================================================= Re-Drum
# The song opens on its own riff, so there is no room for a drum intro before it: the drum loop goes UNDER the song's
# original opening bars instead. The edit is the song from B_groove with the loop added over its first N bars; the loop
# stops on the entry bar's downbeat (the same 8 ms equal-gain fade that ends 7.5 ms before the attack as every splice
# here) and the song after that is the source, sample for sample. No Transition Energy FX and no mute: the song's own
# opening is what plays. Built by ``redrum_audio``; ``intro_render`` decides when to call it (plan_tease says
# ``redrum_not_built`` with the riff numbers) and runs ``intro_qa.validate`` on it like on any edit.
REDRUM_UNDER_BODY_LU = 0.5     # [mine] opening + drums land this far under the body: the louder end of the QA band (-2.5..+0.5 LU), as the riff already fills the mids and the drums are what lowers the mud ratio
REDRUM_GAIN_DB = (-30.0, 9.0)  # [mine] the loop's gain against its own level in the mix
REDRUM_STEP_DB = 0.5           # [mine] resolution of the gain search
REDRUM_TOO_LOUD_LU = 1.0       # [mine] the opening alone already over the target by this much: the drums do not fit


def redrum_audio(mix: np.ndarray, loop: np.ndarray, rate: int, *, g: int, pre: int, entry: int, body: np.ndarray,
                 source_peak: float) -> dict:
    """The song with ``loop`` (the drum stem's loop, ``entry`` frames long, its first attack ``pre`` frames in, at the
    stem's own level) added under its first N bars. ``g``: the sample of the song's first groove attack in ``mix``;
    the file starts ``pre`` frames before it (as every edit does) and ``entry`` is where the loop ends, so the song's own
    audio runs unchanged from ``entry`` on. ``body``: the song's first 16 bars from the entry (the loudness reference).

    The loop gain is searched in ``REDRUM_STEP_DB`` steps over ``REDRUM_GAIN_DB``: the opening plus drums is put
    ``REDRUM_UNDER_BODY_LU`` under the body's integrated LUFS (the intro target of ``intro_loop.loop_level_gain``) without
    the sample peak passing the source's. If the bare opening is already over the target by ``REDRUM_TOO_LOUD_LU`` the
    result is ``status="refused"``, ``reason="redrum_opening_too_loud"``. Returns ``audio``, ``gain_db``, ``intro_lufs``,
    ``body_lufs``, ``limited_by_peak`` and the fade's ``fade_end`` frame."""
    from . import intro_loop
    from .loudness import _lufs
    n = len(mix) - g + pre
    if n <= entry + int(rate):
        return {"status": "refused", "reason": "redrum_song_too_short"}       # no song left after the opening
    song = intro_loop.place(mix, n, g - pre)
    lead = int(round(fades.SPLICE_LEAD_MS * 1e-3 * rate))
    nf = max(1, int(round(fades.SPLICE_MS * 1e-3 * rate)))
    end = entry - lead
    w = np.zeros(n, np.float32)
    w[:end - nf] = 1.0
    w[end - nf:end] = fades.crossfade_gains(nf, 1.0)[0]          # the loop leaves 7.5 ms before the entry attack
    drums = np.zeros((n, 2), np.float32)
    drums[:entry] = loop[:entry]
    drums *= w[:, None]
    out = {"status": "refused", "reason": None, "fade_end": end}
    lb = _lufs(body, rate)
    if lb is None:
        return {**out, "reason": "level_unmeasurable"}
    target = lb - REDRUM_UNDER_BODY_LU
    bare = _lufs(song[pre:entry], rate)
    if bare is not None and bare > target + REDRUM_TOO_LOUD_LU:
        return {**out, "reason": "redrum_opening_too_loud", "intro_lufs": round(bare, 2), "body_lufs": round(lb, 2)}
    steps = np.arange(REDRUM_GAIN_DB[0], REDRUM_GAIN_DB[1] + 1e-9, REDRUM_STEP_DB)

    def mixed(i: int) -> tuple[np.ndarray, float | None]:
        y = song + drums * np.float32(10 ** (steps[i] / 20.0))
        return y, _lufs(y[pre:entry], rate)

    lo_i, hi_i = 0, len(steps) - 1               # LUFS rises with the gain: the loudest step that stays at the target
    while lo_i < hi_i:
        mid = (lo_i + hi_i + 1) // 2
        li = mixed(mid)[1]
        if li is not None and li <= target:
            lo_i = mid
        else:
            hi_i = mid - 1
    i = lo_i
    limited = False
    while i > 0 and float(np.abs(mixed(i)[0]).max()) > source_peak:     # never over the source's own sample peak
        i -= 1
        limited = True
    y, li = mixed(i)
    if li is None:
        return {**out, "reason": "level_unmeasurable"}
    return {"status": "ok", "reason": None, "audio": y.astype(np.float32), "gain_db": float(steps[i]), "intro_lufs": li,
            "body_lufs": lb, "target_lufs": target, "limited_by_peak": limited, "fade_end": end}


REDRUM_MIN_BARS = 4            # [mine] an opening shorter than one loop is not worth a Re-Drum edit


def redrum_span(bg: int, n_bars: int) -> int | None:
    """How many bars of the original opening get the drums: the opening is the ``bg`` bars before the groove enters, the
    edit uses its last ``min(n_bars, bg)`` bars rounded down to whole 4-bar loops. None when that is under
    ``REDRUM_MIN_BARS`` (``redrum_opening_short``)."""
    k = (min(n_bars, bg) // 4) * 4
    return k if k >= REDRUM_MIN_BARS else None


def redrum_build(mix: np.ndarray, drums: np.ndarray, rate: int, *, window: tuple[float, float], grid: np.ndarray,
                 bg: int, bars: int, source_peak: float) -> dict:
    """The whole Re-Drum edit. The song's own opening, the last ``bars`` bars before the groove enters at bar ``bg``, is kept
    (a club edit would skip it) and the drum loop goes under it; the groove then plays as in the source, so the entry is the
    groove's own downbeat and the song after it is the source, sample for sample. The drums never overlap the song's own
    drums: they stop 7.5 ms before the entry attack.

    ``window``: ``(start_s, end_s)`` of the attack-placed 4-bar drum window ``intro_loop.pick_loop`` chose; ``grid``:
    ``intro_loop.downbeat_grid`` (attack-placed downbeats from B0, s). The opening has no kick to place downbeats on, so its
    bars are the groove's own bar length (a fit over the 8 bars after ``bg``) counted back from the entry; loop copy ``r``
    sits on the opening's bar ``4r``, and its seam is ``fades.splice_at`` (as ``intro_loop.render_loop``).

    Returns ``status="ok"`` with ``audio`` and the arguments of ``intro_qa.Edit`` (``bpm``, ``beats``, ``entry_s``,
    ``splices_s``, ``source``) plus ``gain_db``/``intro_lufs``/``body_lufs``/``limited_by_peak``/``bars``/``start_s``, or
    ``status="refused"`` with ``reason`` (redrum_opening_short, redrum_opening_too_loud, redrum_song_too_short,
    level_unmeasurable)."""
    from . import intro_loop
    grid = np.asarray(grid, float)
    bars = redrum_span(bg, bars) or 0
    if bars < REDRUM_MIN_BARS or bg + 1 >= len(grid):
        return {"status": "refused", "reason": "redrum_opening_short"}
    last = min(len(grid) - 1, bg + 8)
    bar_s = float(np.polyfit(np.arange(last - bg + 1), grid[bg:last + 1], 1)[0])
    att = intro_loop.attack_near(to_mono(mix), rate, float(grid[bg]))     # the entry attack as the validator sees it (the mix)
    t_in = float(grid[bg]) if att is None else att
    opening = t_in + (np.arange(-bars, 1)) * bar_s                # downbeats of the opening, the last one is the entry
    pre = int(round(intro_loop.PREROLL_S * rate))
    t0 = float(opening[0])
    g = int(round(t0 * rate))
    entry = pre + int(round((opening[-1] - t0) * rate))
    a0 = int(round(window[0] * rate))
    out = intro_loop.place(drums, entry, a0 - pre)
    seams = []
    for r in range(1, bars // intro_loop.BARS_PER_WINDOW):
        at = pre + int(round((opening[intro_loop.BARS_PER_WINDOW * r] - t0) * rate))
        out = fades.splice_at(out, intro_loop.place(drums, entry, a0 - at), rate, at / rate)
        seams.append(at / rate)
    k = int(round(intro_loop.FADE_IN_S * rate))
    out[:k] *= np.linspace(0.0, 1.0, k, endpoint=False, dtype=np.float32)[:, None]
    body_end = int(round(grid[min(len(grid) - 1, bg + intro_loop.BODY_BARS)] * rate))
    body = mix[int(round(t_in * rate)):body_end]
    rd = redrum_audio(mix, out, rate, g=g, pre=pre, entry=entry, body=body, source_peak=source_peak)
    if rd["status"] != "ok":
        return rd
    times = np.concatenate([opening[:-1], grid[bg:] + (t_in - grid[bg])])
    beats = intro_loop.beats_from_downbeats(times) - (g - pre) / rate
    return {**rd, "bpm": 240.0 / bar_s, "beats": beats, "entry_s": entry / rate, "splices_s": seams + [entry / rate],
            "source": intro_loop.place(mix, len(rd["audio"]), g - pre), "entry": entry, "g": g, "pre": pre, "bars": bars, "start_s": t0}
