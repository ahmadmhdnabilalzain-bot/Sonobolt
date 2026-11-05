"""Eight-bar instrumental intro from the song's own stems (DJAI-011..016).

Donor: a 4-bar phrase, phrase-aligned to the chorus grid, chosen for strong
and steady same-song drums, little vocal bleed and bar-to-bar rhythmic
repetition. It is repeated twice (DJAI-012) via ``intro_audio.make_intro``,
which keeps the song's own drums + bass, restrains the OTHER midband by at most
6 dB and adds a final-bar roll/lift made from the same song's drums
(DJAI-014/025). The intro hands over to the original song at its first
sustained vocal bar with no gap (DJAI-015/016); a vocal pickup in the bar
before the cue is carried over from the vocal stem only.

Donor rules (Nov 2026, ears critique of djedit_v5): bars whose vocal stem is
within 30 dB of the song's loud singing leak a ghost vocal into OTHER/drums, so a
*clean* donor (``vocal_rel_db <= CLEAN_VOCAL_REL_DB``, drums within 9-12 dB of
the strongest) always wins over a better-scoring sung one; with no clean donor
the bed is built from drums + bass only (singing >= -15 dB) or with OTHER pulled
down 12 dB (-25..-15 dB) -- ``bed_policy``. Loop seam: candidates are also
scored on how the loop restart sounds (10 ms-scale level jump at the restart vs
the phrase's own bar lines, and bar 4 vs bar 1 level); the restart is
crossfaded equal-power over 1/16 bar from the phrase's tail into the source
audio that precedes the donor ("preroll" seam, the song's own lead-in into the
phrase) or, when the song's own lead-in is the bigger jump, the sample step is
eased away over 3 ms ("direct"). ``overrides`` (revise loop): ``donor_exclude`` (bars),
``intro_gain_db`` (bed gain delta), ``intro_other_db`` (OTHER gain), and
``loop_xfade_beats``.

Limits: donor quality, residual vocal bleed and fill suitability are measured
heuristically, not judged by ear.
"""
from __future__ import annotations

import numpy as np

from djai.intro_audio import assemble_prefix, make_intro

from .grid import Grid

# generated loops stay this far below the original song's sample peak, so that a
# loop summed with another song in an overlap does not set the master gain
BED_PEAK_MARGIN_DB = 1.5
CLEAN_VOCAL_REL_DB = -30.0     # donor bars this far below the song's loud singing are "clean"
OTHER_DOWN_VOCAL_REL_DB = -25.0   # no clean donor: above this OTHER is pulled down ...
DRUMS_ONLY_VOCAL_REL_DB = -15.0   # ... and above this the bed is drums + bass only
OTHER_DOWN_DB = -12.0
DONOR_MAX_SPREAD_DB = 6.0      # bar-to-bar drum level spread a loop may have
DONOR_MIN_REPETITION = 0.5     # bar-to-bar drum onset correlation a loop needs
DONOR_MAX_GAP_DB = 15.0        # no 0.4 s of the loop this far under its mean level (a stop/break)
DONOR_MIN_WINDOW_DBFS = -45.0  # ... nor below this absolute level (the ears' dead-air mark)
LOOP_XFADE_BEATS = 0.25        # loop restart crossfade: 1/16 bar in 4/4
EDGE_S = 0.03                  # level-jump window either side of a bar line (as ears.introcheck)
COUPLING_OK = 0.15             # |drum_vocal_coupling| up to this is no evidence (see that function)
COUPLING_WEIGHT = 5.0          # score lost per unit over it: a sung donor's drums must not breathe with the voice
COUPLING_DIRTY = 0.3           # |drum_vocal_coupling| over this reads as unclean (ears.introcheck's line): passed over while any other bar can loop


def _rms_db(x: np.ndarray) -> float:
    return float(10 * np.log10(np.mean(x.astype(np.float64) ** 2) + 1e-12))


def _onset_env(drums: np.ndarray, rate: int, hop: int = 441) -> np.ndarray:
    m = drums.mean(axis=1).astype(np.float64)
    n = len(m) // hop
    e = np.sqrt(np.mean(m[:n * hop].reshape(n, hop) ** 2, axis=1))
    return np.maximum(np.diff(e, prepend=e[:1]), 0)


def _edge_db(x: np.ndarray, f: int, n: int, after: bool) -> float:
    seg = x[f:f + n] if after else x[max(0, f - n):f]
    return float(10 * np.log10(np.mean(seg.astype(np.float64) ** 2) + 1e-12)) if len(seg) else -120.0


def _gap(seg: np.ndarray, rate: int) -> tuple[float, float]:
    """(mean minus quietest 0.4 s window dB, quietest window dBFS) of a mono span."""
    seg = np.asarray(seg, np.float64)
    w4 = int(0.4 * rate)
    nw = len(seg) // w4
    if not nw:
        return 0.0, 0.0
    wdb = 10 * np.log10(np.mean(seg[:nw * w4].reshape(nw, w4) ** 2, axis=1) + 1e-12)
    return float(np.mean(wdb) - np.min(wdb)), float(np.min(wdb))


def drum_vocal_coupling(drums: np.ndarray, vocals: np.ndarray, frames, rate: int) -> float | None:
    """Does the drum stem's top follow the singer? Correlation, -1..1, of the 3-9 kHz drum stem level, less the
    median of the same position over the other bars (what repeats is the kit), with the vocal stem's level in
    the same band, over the donor bars (mono). A separator that lets the voice into the drums reads positive;
    one that eats the hats while the voice sings reads negative. Either way the loop's top changes with a singer
    who is no longer there, which the kit alone would never do. Song 35's donor measured -0.40 (the owner: "the
    drum loop didn't feel clean"), song 34's +0.04 (fine). A heuristic from those two, not a probability."""
    from scipy.signal import stft
    F = [int(f) for f in frames]
    if len(F) < 3 or F[-1] <= F[0] or len(drums) < F[-1] or len(vocals) < F[-1]:
        return None
    a, b = F[0], F[-1]
    f, _, zd = stft(np.asarray(drums[a:b], np.float64), rate, nperseg=1024, noverlap=512)
    _, _, zv = stft(np.asarray(vocals[a:b], np.float64), rate, nperseg=1024, noverlap=512)
    m = (f >= 3000.0) & (f < 9000.0)
    nb = len(F) - 1
    L = zd.shape[1] // nb
    if L < 8:
        return None
    d = 10 * np.log10((np.abs(zd[m]) ** 2).sum(axis=0)[:L * nb] + 1e-14).reshape(nb, L)
    v = 10 * np.log10((np.abs(zv[m]) ** 2).sum(axis=0)[:L * nb] + 1e-14).ravel()
    r = (d - np.median(d, axis=0, keepdims=True)).ravel()
    if r.std() < 1e-6 or v.std() < 1e-6:
        return 0.0
    return float(np.corrcoef(r, v)[0, 1])


def loop_seam(bed: np.ndarray, frames: list[int], rate: int) -> dict:
    """How the restart of a 4-bar loop sounds, from the source bed (mono drums +
    bass + other) and the 5 bar frames of the donor.

    ``preroll_jump_db``: level step at the source's own bar line into the phrase
    (what a preroll-crossfaded seam plays); ``direct_jump_db``: phrase end ->
    phrase start; ``internal_jump_db``: median step at the phrase's own bar lines;
    ``seam_excess_db`` = the better seam minus that; ``level_step_db`` = bar 4 vs
    bar 1 level (the loop "matches across the repeat" when small)."""
    n = int(EDGE_S * rate)
    F = frames

    def jump(fb, fa):
        return abs(_edge_db(bed, fa, n, True) - _edge_db(bed, fb, n, False))
    internal = float(np.median([jump(F[q], F[q]) for q in (1, 2, 3)]))
    pre = jump(F[0], F[0]) if F[0] >= n else 1e9
    direct = jump(F[4], F[0])
    mode = "preroll" if pre <= direct else "direct"
    bar_db = [_rms_db(bed[a:b]) for a, b in zip(F, F[1:])]
    return {"mode": mode, "preroll_jump_db": round(pre, 2) if pre < 1e8 else None,
            "direct_jump_db": round(direct, 2), "internal_jump_db": round(internal, 2),
            "seam_excess_db": round(min(pre, direct) - internal, 2),
            "level_step_db": round(abs(bar_db[3] - bar_db[0]), 2)}


def clean_loops(cands: list[dict]) -> list[dict]:
    """The donors whose drums don't follow the singer, when there are any."""
    return [s for s in cands if abs(s["coupling"] or 0.0) <= COUPLING_DIRTY] or cands


def select_donor(stems: dict, grid: Grid, rate: int, *, phase_bar: int = 0,
                 exclude_before_bar: int = 0, cue_bar: int | None = None,
                 exclude_bars=None) -> dict:
    """Pick the best 4-bar donor phrase. Returns bar index + frame offsets.

    A clean donor (vocal stem <= ``CLEAN_VOCAL_REL_DB`` re the song's loud
    singing, drums within 9 dB -- else 12 dB -- of the strongest candidate) is
    always preferred; without one the least-sung candidates compete and
    ``bed_policy`` says how the bed hides the leak. ``exclude_bars``: donor bars
    the revise loop rejected."""
    bars = grid.bars
    drums, vocals = stems["drums"], stems["vocals"]
    nb = len(bars) - 1
    exclude = {int(b) for b in (exclude_bars or ())}
    rhythm = (drums + stems["bass"]).mean(axis=1)
    bed = rhythm + stems["other"].mean(axis=1)
    scores = []
    odd = set()
    if hasattr(grid, "bar_beats") and getattr(grid, "downbeat_index", None):
        d = np.asarray(grid.downbeat_beats())
        odd = {k for k in range(len(d) - 1) if d[k + 1] - d[k] != grid.beats_per_bar}
    for k in range(exclude_before_bar, nb - 4):
        if (k - phase_bar) % 4:
            continue
        if odd & set(range(k, k + 4)):
            continue          # a loop of 3/5/6-beat bars (re-barred phase shift) would not repeat
        frames = [int(round(bars[k + q] * rate)) for q in range(5)]
        d_db = [_rms_db(drums[a:b]) for a, b in zip(frames, frames[1:])]
        v_db = _rms_db(vocals[frames[0]:frames[-1]])
        # rhythmic repetition: correlation of drum onset envelopes bar to bar
        envs = [_onset_env(drums[a:b], rate) for a, b in zip(frames, frames[1:])]
        m = min(len(e) for e in envs)
        envs = [e[:m] / (np.linalg.norm(e[:m]) + 1e-9) for e in envs]
        rep = float(np.mean([envs[i] @ envs[j] for i in range(4) for j in range(i + 1, 4)]))
        # dead air inside the loop (a break, a stop): quietest 0.4 s of the bed vs its level
        # (on the full bed and on drums + bass alone: the bed a sung donor is cut down to)
        gaps = [_gap(x[frames[0]:frames[-1]], rate) for x in (bed, rhythm)]
        scores.append({"bar": k, "frames": frames, "drum_db": float(np.mean(d_db)),
                       "gap_db": gaps[0][0], "min_window_db": gaps[0][1],
                       "rhythm_gap_db": gaps[1][0], "rhythm_min_window_db": gaps[1][1],
                       "drum_spread_db": float(np.ptp(d_db)), "vocal_db": v_db,
                       "repetition": rep, "seam": loop_seam(bed, frames, rate)})
    if not scores:
        raise ValueError("No 4-bar donor candidate")
    # harmonic fit: bar-by-bar chroma of the loop vs the first 4 bars after the cue,
    # so the intro's chords lead straight into the verse the vocal enters on
    harm = None
    if cue_bar is not None and cue_bar + 4 < nb:
        import librosa
        sr = 22050
        y = librosa.resample((stems["other"] + stems["bass"]).mean(axis=1), orig_sr=rate,
                             target_sr=sr)
        C = librosa.feature.chroma_cqt(y=y, sr=sr, hop_length=1024)
        ct = np.arange(C.shape[1]) * 1024 / sr
        bar_ch = np.stack([C[:, (ct >= bars[k]) & (ct < bars[k + 1])].mean(axis=1)
                           if np.any((ct >= bars[k]) & (ct < bars[k + 1])) else np.zeros(12)
                           for k in range(nb)])
        bar_ch /= np.linalg.norm(bar_ch, axis=1, keepdims=True) + 1e-9
        harm = bar_ch
    for s in scores:
        s["harmonic_fit"] = (float(np.mean([harm[s["bar"] + q] @ harm[cue_bar + q] for q in range(4)]))
                             if harm is not None else 0.0)
    top_drum = max(s["drum_db"] for s in scores)
    # loud singing in the donor bars leaks into the OTHER/drum stems: prefer bars
    # where the voice is at least 25 dB below the song's loud vocal level
    win = int(0.05 * rate)
    m = vocals.mean(axis=1).astype(np.float64)
    nw = len(m) // win
    vocal_p95 = float(np.percentile(10 * np.log10(np.mean(m[:nw * win].reshape(nw, win) ** 2,
                                                          axis=1) + 1e-12), 95))
    dm = drums.mean(axis=1)
    for s in scores:
        s["vocal_rel_db"] = s["vocal_db"] - vocal_p95
        # only sung bars can have a singer in the drums; the cost keeps a song's many donors cheap
        c = drum_vocal_coupling(dm, m, s["frames"], rate) if s["vocal_rel_db"] > OTHER_DOWN_VOCAL_REL_DB else None
        s["coupling"] = c
        s["score"] = (2.0 * s["repetition"]
                      - COUPLING_WEIGHT * max(0.0, abs(c or 0.0) - COUPLING_OK)
                      - 0.15 * max(0.0, top_drum - s["drum_db"])   # want strong drums
                      - 0.2 * s["drum_spread_db"]                   # steady across bars
                      - 0.12 * max(0.0, s["vocal_rel_db"] + 25)     # little vocal bleed
                      + 3.0 * s["harmonic_fit"]                    # chords lead into the cue
                      # the loop restart must not jump out (ears.introcheck: > 6 dB = audible)
                      - 0.15 * max(0.0, s["seam"]["seam_excess_db"] - 3.0)
                      - 0.10 * max(0.0, s["seam"]["level_step_db"] - 2.0))
    # DJAI-054/055: prefer the song's own 4 bars right before the first vocal, so the
    # loop leads into the vocal exactly like the original (harmony, groove, fills),
    # when those bars carry real drums and no singing
    for s in scores:
        s["pre_cue"] = cue_bar is not None and s["bar"] == cue_bar - 4
        if (s["pre_cue"] and s["drum_db"] >= top_drum - 9 and s["vocal_rel_db"] <= -25
                and s["repetition"] >= 0.5):
            s["score"] += 1.5
    # the loop must run at the tempo of the bars the vocal enters on (songs can change
    # tempo, e.g. 103 -> 111 BPM): bar length within 2 % of the cue bars, else skipped
    if cue_bar is not None and cue_bar + 2 < len(bars):
        cue_len = float(np.mean(np.diff(bars[cue_bar:cue_bar + 3])))
        for s in scores:
            k = s["bar"]
            dl = float(np.mean(np.diff(bars[k:k + 5])))
            s["tempo_mismatch"] = abs(dl - cue_len) / cue_len
            if s["tempo_mismatch"] > 0.02:
                s["score"] -= 100.0
    def usable(s, margin):
        # a loop needs steady, repeating drums of real weight and no dead air -- in the
        # bed it will really be: a donor sung over loudly is cut to drums + bass
        g, w = ((s["rhythm_gap_db"], s["rhythm_min_window_db"]) if tier(s["vocal_rel_db"]) == 3
                else (s["gap_db"], s["min_window_db"]))
        return (s["drum_db"] >= top_drum - margin and s["drum_spread_db"] <= DONOR_MAX_SPREAD_DB
                and s["repetition"] >= DONOR_MIN_REPETITION and g <= DONOR_MAX_GAP_DB
                and w > DONOR_MIN_WINDOW_DBFS)

    def tier(v):
        return (0 if v <= CLEAN_VOCAL_REL_DB else 1 if v <= OTHER_DOWN_VOCAL_REL_DB else
                2 if v <= DRUMS_ONLY_VOCAL_REL_DB else 3)
    def choose(excl):
        pool = [s for s in scores if s["score"] > -50 and s["bar"] not in excl] \
            or [s for s in scores if s["bar"] not in excl] or scores
        clean = []
        for margin in (9.0, 12.0):
            clean = [s for s in pool if tier(s["vocal_rel_db"]) == 0 and usable(s, margin)]
            if clean:
                break
        if clean:
            cand = clean
        else:
            # no clean donor: the least-sung usable candidates compete (lowest bleed
            # tier first), and the bed hides what is left (bed_policy)
            ok = [s for s in pool if usable(s, 12.0)] or pool
            # a clean drum loop beats a little less singing: OTHER can come out of a sung bar, but drums that follow
            # the voice play on with nothing to hide them (36's least-sung bar reads +0.35)
            ok = clean_loops(ok)
            t = min(tier(s["vocal_rel_db"]) for s in ok)
            cand = [s for s in ok if tier(s["vocal_rel_db"]) == t]
        return max(cand, key=lambda s: s["score"]), clean
    best, clean = choose(exclude)
    ignored = False
    if exclude:
        # a rejected donor is only replaced by one at least as free of singing
        b0, c0 = choose(set())
        if tier(best["vocal_rel_db"]) > tier(b0["vocal_rel_db"]):
            best, clean, ignored = b0, c0, True
    policy = {0: "full", 1: "full", 2: "other_down", 3: "drums_bass"}[tier(best["vocal_rel_db"])]
    return {"bar": best["bar"], "frames": best["frames"], "candidates": len(scores),
            "clean_candidates": len(clean), "bed_policy": policy, "seam": best["seam"],
            "excluded": sorted(exclude), "exclude_ignored": ignored,
            "metrics": {**{k: best[k] for k in ("drum_db", "drum_spread_db", "vocal_db", "vocal_rel_db",
                                                "repetition", "harmonic_fit", "score", "pre_cue",
                                                "gap_db")},
                        "drum_vocal_coupling": None if best["coupling"] is None else round(best["coupling"], 3),
                        "clean": bool(clean), "bed_policy": policy,
                        "seam_excess_db": best["seam"]["seam_excess_db"],
                        "loop_level_step_db": best["seam"]["level_step_db"]}}


def vocal_pickup(vocals: np.ndarray, cue_frame: int, bar_frames: int, rate: int,
                 floor_db: float) -> int:
    """Frames of vocal pickup immediately before the cue (0 when none).

    Looks at the last half bar before the cue in 20 ms windows; the pickup
    starts at the earliest window above ``floor_db`` that is followed by
    continuous activity up to the cue.
    """
    win = int(0.02 * rate)
    span = bar_frames // 2
    start = max(0, cue_frame - span)
    seg = vocals[start:cue_frame].mean(axis=1).astype(np.float64)
    n = len(seg) // win
    if n == 0:
        return 0
    db = 10 * np.log10(np.mean(seg[len(seg) - n * win:].reshape(n, win) ** 2, axis=1) + 1e-12)
    active = db > floor_db
    if not active[-1]:
        return 0
    k = n - 1
    while k > 0 and active[k - 1]:
        k -= 1
    return int((n - k) * win)


def smooth_loop_seam(base: np.ndarray, seam: int, pre: np.ndarray | None, rate: int) -> dict:
    """Crossfade the loop restart at frame ``seam`` of ``base`` (in place).

    ``pre``: the processed source audio that precedes the donor's first bar
    (``len(pre)`` frames): equal-power crossfade from the phrase's tail into it,
    ending exactly on the restart, so the loop restarts the way the song itself
    enters that phrase. ``pre=None``: both sides keep their level and the sample
    step between tail and head is eased away over the head's first 3 ms (fading
    the tail to zero instead leaves the whole head value as a step: a click)."""
    if pre is not None and 0 < len(pre) <= seam:
        n = len(pre)
        th = (np.arange(n) + 0.5) / n * (np.pi / 2)
        base[seam - n:seam] = (base[seam - n:seam] * np.cos(th)[:, None]
                               + pre * np.sin(th)[:, None]).astype(base.dtype)
        return {"mode": "preroll", "frames": int(n)}
    n = min(len(base) - seam, max(2, int(0.003 * rate)))
    ease = (0.5 + 0.5 * np.cos(np.linspace(0, np.pi, n)))[:, None]
    base[seam:seam + n] += ((base[seam - 1] - base[seam]) * ease).astype(base.dtype)
    return {"mode": "direct", "frames": int(n)}


def prepare_track(mix: np.ndarray, stems: dict, grid: Grid, cue_bar: int, rate: int,
                  *, donor_phase_bar: int = 0, pickup_frames: int | None = None,
                  overrides: dict | None = None) -> tuple[dict, dict]:
    """Return prepared PCM (intro + original from cue) and its timeline info.

    ``pickup_frames`` overrides the energy-based vocal pickup detection (frames of
    vocal stem before the cue carried over the intro's last bar; DJ edits pass the
    pickup derived from the section's first word). ``overrides`` (revise loop):
    ``donor_exclude``, ``intro_gain_db``, ``intro_other_db``, ``loop_xfade_beats``."""
    ov = overrides or {}
    donor = select_donor(stems, grid, rate, phase_bar=donor_phase_bar, cue_bar=cue_bar,
                         exclude_bars=ov.get("donor_exclude"))
    a, b = donor["frames"][0], donor["frames"][-1]
    offsets = [f - a for f in donor["frames"]]
    # no clean donor: hide the leak -- drums + bass only when the bars carry loud
    # singing, OTHER (melody instruments, where separation leakage lives) pulled down
    # 12 dB for fainter singing; the revise loop may set the OTHER gain itself
    other_db = {"full": 0.0, "other_down": OTHER_DOWN_DB, "drums_bass": None}[donor["bed_policy"]]
    if "intro_other_db" in ov:
        other_db = ov["intro_other_db"]
    other_gain = 0.0 if other_db is None else float(10 ** (other_db / 20))
    other = stems["other"][a:b] * np.float32(other_gain)
    if other_gain < 1.0:
        donor["other_reduced_db"] = None if other_db is None else float(other_db)
    base, effect, info = make_intro(stems["drums"][a:b], stems["bass"][a:b], other, rate, offsets)
    # loop restart: crossfade into the song's own lead-in to the donor phrase
    bar_len0 = offsets[-1] // 4
    xf = int(round(bar_len0 * float(ov.get("loop_xfade_beats", LOOP_XFADE_BEATS)) / max(1, grid.beats_per_bar)))
    pre = None
    if donor["seam"]["mode"] == "preroll" and 0 < xf <= a:
        o_pre = stems["other"][a - xf:a].astype(np.float64) * other_gain
        mg = float(info["accompaniment_treatment"].get("mid_gain", 1.0))
        if mg < 1.0 and xf > 64:
            from djai.intro_audio import _mid_weights
            mid = np.fft.irfft(np.fft.rfft(o_pre, axis=0) * _mid_weights(xf, rate)[:, None], n=xf, axis=0)
            o_pre = o_pre - (1.0 - mg) * mid
        pre = ((stems["drums"][a - xf:a].astype(np.float64) + stems["bass"][a - xf:a] + o_pre)
               * float(info["intro_gain"])).astype(np.float32)
    info["loop_seam"] = {**smooth_loop_seam(base, offsets[-1], pre, rate), **donor["seam"]}
    # the bed's OTHER (harmonic) component on the same timeline, so a mix can take the
    # harmony out of the intro while it plays under a song in a clashing key
    # (mix.render key rule); same processing as make_intro (linear, so bed - this =
    # drums + bass + effect)
    from djai.intro_audio import restrain_accompaniment
    shaped, _ = restrain_accompaniment(other, (stems["drums"][a:b].astype(np.float64)
                                               + stems["bass"][a:b]), rate)
    ph_o = (shaped.astype(np.float64) * float(info["intro_gain"])).astype(np.float32)
    base_other = np.concatenate((ph_o, ph_o))
    pre_o = None
    if pre is not None:
        pre_o = (o_pre * float(info["intro_gain"])).astype(np.float32)
    smooth_loop_seam(base_other, offsets[-1], pre_o, rate)
    bars = grid.bars
    cue = int(round(bars[cue_bar] * rate))
    bar_len = int(round(grid.bar_period * rate))
    # DJAI-055: the intro runs at the song's full groove level -- the 75th-percentile
    # bar level of its instrumental (mix minus vocals) -- not at a soft verse opening,
    # so it is clearly heard under the outgoing chorus in a mix
    inst = mix - stems["vocals"]
    bar_db = [_rms_db(inst[int(bars[k] * rate):int(bars[k + 1] * rate)])
              for k in range(len(bars) - 1)]
    groove_db = float(np.percentile(bar_db, 75)) if bar_db else _rms_db(base)
    # ...but never more than 4 dB above the verse it leads into, so the cue does not
    # drop; in a mix the fader ride (mix.render) lifts the intro under the outgoing song
    verse = inst[cue:int(round(bars[min(cue_bar + 2, len(bars) - 1)] * rate))]
    verse_db = _rms_db(verse) if len(verse) else groove_db
    ref_db = min(groove_db, verse_db + 4.0)
    bed_gain_db = float(np.clip(ref_db - _rms_db(base) + float(ov.get("intro_gain_db", 0.0)), -15.0, 9.0))
    # ...but never let the generated bed peak above the original song, so the
    # single master gain stays set by the song itself, not by our loop
    song_peak = float(np.abs(mix).max())
    bed_peak = float(np.abs(base + effect).max())
    if bed_peak > 0:
        bed_gain_db = min(bed_gain_db, 20 * np.log10(song_peak / bed_peak) - BED_PEAK_MARGIN_DB)
    g = np.float32(10 ** (bed_gain_db / 20))
    base, effect = base * g, effect * g
    info["bed_gain_db"] = bed_gain_db
    info["bed_below_groove_db"] = groove_db - ref_db
    bar_len = int(round(grid.bar_period * rate))
    voc = stems["vocals"]
    floor = float(np.percentile(10 * np.log10(np.mean(
        voc.mean(axis=1)[:len(voc) // 882 * 882].reshape(-1, 882).astype(np.float64) ** 2,
        axis=1) + 1e-12), 95)) - 20
    pickup = (vocal_pickup(voc, cue, bar_len, rate, floor) if pickup_frames is None
              else int(max(0, min(pickup_frames, cue))))
    preroll = voc[cue - pickup:cue] if pickup else voc[:0]
    # bed plays at full level into the cue and hands over with a short fade
    # (1/16 bar) instead of fading out across its whole final bar (DJAI-052)
    prefix, pinfo = assemble_prefix(base, effect, preroll, info["final_bar_start_frame"],
                                    base_fade_frames=max(1, bar_len // 16))
    nf = max(1, bar_len // 16)
    fo = np.cos(np.linspace(0., np.pi / 2, nf)) if nf > 1 else np.zeros(1)
    fo[-1] = 0.0
    base_other *= g
    base_other[len(base_other) - nf:] *= fo[:, None].astype(np.float32)
    body = mix[cue:].copy()
    fin = int(0.003 * rate)          # 3 ms fade-in avoids a sample step at the cue
    body[:fin] *= np.linspace(0, 1, fin, dtype=np.float32)[:, None]
    pcm = np.concatenate((prefix, body)).astype(np.float32)
    vocal_track = np.concatenate((np.zeros_like(prefix), voc[cue:]))
    vocal_track[len(prefix) - pickup:len(prefix)] = preroll
    # prepared timeline: intro bars from donor offsets, then original bars from the cue
    intro_bars = list(offsets[:4]) + [o + offsets[-1] for o in offsets[:4]]
    body_bars = [len(prefix) + int(round(t * rate)) - cue for t in bars[cue_bar:]]
    timeline = {
        "bar_frames": intro_bars + body_bars,
        "intro_bars": 8, "cue_bar_source": int(cue_bar), "cue_frame_source": cue,
        "prefix_frames": len(prefix), "pickup_frames": int(pickup),
        "donor": donor, "intro_info": {k: v for k, v in info.items()
                                       if k not in ("gain_aligned_instrumental_comparison",)},
        "bed": base, "bed_effect": effect, "bed_offsets": offsets,
        "bed_drums": stems["drums"][a:b],
        "bed_other_prefix": base_other,          # OTHER part of prefix[:len(base)] (key rule)
    }
    return {"mix": pcm, "vocals": vocal_track.astype(np.float32)}, timeline


def source_bar_to_prepared(timeline: dict, source_bar: int) -> int:
    """Prepared-timeline bar index for a source bar at/after the cue."""
    k = source_bar - timeline["cue_bar_source"]
    if k < 0:
        raise ValueError("Source bar precedes the intro cue")
    return 8 + k
