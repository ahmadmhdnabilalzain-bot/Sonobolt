"""Eight-bar instrumental intro from the song's own stems (DJAI-011..016).

Donor: a 4-bar phrase, phrase-aligned to the chorus grid, chosen for strong
and steady same-song drums, little vocal bleed and bar-to-bar rhythmic
repetition. It is repeated twice (DJAI-012) via ``intro_audio.make_intro``,
which keeps the song's own drums + bass, restrains the OTHER midband by at most
6 dB and adds a final-bar roll/lift made from the same song's drums
(DJAI-014/025). The intro hands over to the original song at its first
sustained vocal bar with no gap (DJAI-015/016); a vocal pickup in the bar
before the cue is carried over from the vocal stem only.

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


def _rms_db(x: np.ndarray) -> float:
    return float(10 * np.log10(np.mean(x.astype(np.float64) ** 2) + 1e-12))


def _onset_env(drums: np.ndarray, rate: int, hop: int = 441) -> np.ndarray:
    m = drums.mean(axis=1).astype(np.float64)
    n = len(m) // hop
    e = np.sqrt(np.mean(m[:n * hop].reshape(n, hop) ** 2, axis=1))
    return np.maximum(np.diff(e, prepend=e[:1]), 0)


def select_donor(stems: dict, grid: Grid, rate: int, *, phase_bar: int = 0,
                 exclude_before_bar: int = 0, cue_bar: int | None = None) -> dict:
    """Pick the best 4-bar donor phrase. Returns bar index + frame offsets."""
    bars = grid.bars
    drums, vocals = stems["drums"], stems["vocals"]
    nb = len(bars) - 1
    scores = []
    for k in range(exclude_before_bar, nb - 4):
        if (k - phase_bar) % 4:
            continue
        frames = [int(round(bars[k + q] * rate)) for q in range(5)]
        d_db = [_rms_db(drums[a:b]) for a, b in zip(frames, frames[1:])]
        v_db = _rms_db(vocals[frames[0]:frames[-1]])
        # rhythmic repetition: correlation of drum onset envelopes bar to bar
        envs = [_onset_env(drums[a:b], rate) for a, b in zip(frames, frames[1:])]
        m = min(len(e) for e in envs)
        envs = [e[:m] / (np.linalg.norm(e[:m]) + 1e-9) for e in envs]
        rep = float(np.mean([envs[i] @ envs[j] for i in range(4) for j in range(i + 1, 4)]))
        scores.append({"bar": k, "frames": frames, "drum_db": float(np.mean(d_db)),
                       "drum_spread_db": float(np.ptp(d_db)), "vocal_db": v_db,
                       "repetition": rep})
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
    for s in scores:
        s["vocal_rel_db"] = s["vocal_db"] - vocal_p95
        s["score"] = (2.0 * s["repetition"]
                      - 0.15 * max(0.0, top_drum - s["drum_db"])   # want strong drums
                      - 0.2 * s["drum_spread_db"]                   # steady across bars
                      - 0.12 * max(0.0, s["vocal_rel_db"] + 25)     # little vocal bleed
                      + 3.0 * s["harmonic_fit"])                   # chords lead into the cue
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
    best = max(scores, key=lambda s: s["score"])
    return {"bar": best["bar"], "frames": best["frames"], "candidates": len(scores),
            "metrics": {k: best[k] for k in ("drum_db", "drum_spread_db", "vocal_db", "vocal_rel_db",
                                             "repetition", "harmonic_fit", "score", "pre_cue")}}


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


def prepare_track(mix: np.ndarray, stems: dict, grid: Grid, cue_bar: int, rate: int,
                  *, donor_phase_bar: int = 0, pickup_frames: int | None = None) -> tuple[dict, dict]:
    """Return prepared PCM (intro + original from cue) and its timeline info.

    ``pickup_frames`` overrides the energy-based vocal pickup detection (frames of
    vocal stem before the cue carried over the intro's last bar; DJ edits pass the
    pickup derived from the section's first word)."""
    donor = select_donor(stems, grid, rate, phase_bar=donor_phase_bar, cue_bar=cue_bar)
    a, b = donor["frames"][0], donor["frames"][-1]
    offsets = [f - a for f in donor["frames"]]
    # if the only usable loop bars carry loud singing, keep drums + bass and pull the
    # OTHER stem (melody instruments, where separation leakage lives) down 9 dB
    other = stems["other"][a:b]
    if donor["metrics"]["vocal_rel_db"] > -8:
        other = other * np.float32(10 ** (-9 / 20))
        donor["other_reduced_db"] = -9.0
    base, effect, info = make_intro(stems["drums"][a:b], stems["bass"][a:b], other, rate, offsets)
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
    bed_gain_db = float(np.clip(ref_db - _rms_db(base), -15.0, 9.0))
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
    }
    return {"mix": pcm, "vocals": vocal_track.astype(np.float32)}, timeline


def source_bar_to_prepared(timeline: dict, source_bar: int) -> int:
    """Prepared-timeline bar index for a source bar at/after the cue."""
    k = source_bar - timeline["cue_bar_source"]
    if k < 0:
        raise ValueError("Source bar precedes the intro cue")
    return 8 + k
