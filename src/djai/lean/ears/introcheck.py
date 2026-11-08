"""Critic 6 -- generated-intro quality: vocal bleed, loop seam, level into the song.

Sources (best first): the prepared deck arrays the CLI pages to disk
(``decks/NN_<name>_mix.npy`` + ``_vocals.npy``, prepared timeline), else
``prepared_N_<name>.wav`` (no vocal stem), else -- for the first song only,
whose intro plays alone -- the mix itself; otherwise only the numbers the
renderer reported (``quality.bed_vocal_bleed_db`` / ``intro_join_db``).

* **Vocal in the intro**: (a) the deck's own vocal array (``decks/*_vocals.npy``)
  inside the intro before its last beat (a carried pickup is intended): > -30 dB
  re the sung body's p95 = the vocal enters early (0.3..0.7). The bed is built
  without the vocal stem, so this array cannot see *bleed*; (b) bleed risk =
  the donor bars' vocal-stem level re the drums (``donor_metrics.vocal_rel_db``)
  as heard through the bed the renderer actually built (``bed_policy`` of the
  track / its donor metrics, ``intro.select_donor``): ``drums_bass`` has no
  OTHER stem, where the leak lives -> not flagged; ``other_down`` pulls OTHER
  down ``intro.OTHER_DOWN_DB`` (12 dB), so the effective risk is that much
  lower; ``full`` (or no policy: older renders) as measured. Effective risk
  >= -15 dB singing (0.5), -25..-15 dB faint (0.2). Leakage of a vocal into
  the OTHER stem is typically 15-25 dB under it, so donor bars below -25 dB
  leave nothing audible. A direct bleed measurement needs a vocal separation
  pass on the intro audio (not run here: CPU budget).
* **Loop seam**: the intro is a 4-bar donor played twice. At the bar-4 seam:
  broadband level jump -- RMS of the 30 ms after vs the 30 ms before the
  exact bar-line frame, at the deck's own rate (as ``intro.loop_seam``) -- vs
  the median jump at the other bar lines (> 6 dB more = audible seam; windows
  are anchored on the bar-line sample, not on a fixed 10 ms grid, so identical
  loop content scores the same at every bar line), a 4 kHz high-passed peak > 10 dB above the
  other bar lines (click), and bar-to-bar similarity (log-mel, bar k vs k+4;
  < 0.85 = the "loop" is not a clean repeat).
* **Level into the song**: loudness of intro bars 5-8 vs the first 4 bars of
  the song. The vocal arriving makes +1..+4 LU natural; > +6 LU = intro too
  thin (the song "jumps" in), < -2 LU = intro louder than the song (deflates).
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import soundfile as sf

from .. import SAMPLE_RATE
from ..intro import drum_vocal_coupling
from .common import SR, Finding, band, db, power_env, ramp, resample, to_mono
from .stream import WavFrames

BLEED_LOUD_DB = -15.0      # donor vocal stem re drums
BLEED_FAINT_DB = -25.0
SEAM_JUMP_DB = 6.0
SEAM_CLICK_DB = 10.0
EDGE_S = 0.03              # level-jump window either side of a bar line (= intro.EDGE_S)
OTHER_DOWN_DB = -12.0      # = intro.OTHER_DOWN_DB (the "other_down" bed)
COUPLING_DIRTY = 0.3       # |drum_vocal_coupling|: 35 (owner: not clean) 0.40, 34 (fine) 0.04; provisional, 2 songs


def _edge_db(x: np.ndarray, f: int, n: int, after: bool) -> float:
    seg = x[f:f + n] if after else x[max(0, f - n):f]
    return float(10 * np.log10(np.mean(np.square(seg, dtype=np.float64)) + 1e-12)) if len(seg) else -120.0


def seam_jumps(x: np.ndarray, rate: int, bar_s: float, lines=range(1, 8)) -> dict:
    """|level after - level before| (dB, 30 ms RMS) at the exact frame of each bar line
    ``i * bar_s`` of mono ``x``."""
    n = max(1, int(EDGE_S * rate))
    out = {}
    for i in lines:
        f = int(round(i * bar_s * rate))
        out[i] = (abs(_edge_db(x, f, n, True) - _edge_db(x, f, n, False))
                  if n <= f <= len(x) - n else 0.0)
    return out


def bed_policy(track: dict) -> str | None:
    return track.get("bed_policy") or (track.get("donor_metrics") or {}).get("bed_policy")


def effective_bleed_db(risk: float, policy: str | None) -> float | None:
    """Donor vocal level re the drums as it reaches the bed: None = no OTHER stem."""
    if policy == "drums_bass":
        return None
    return risk + (OTHER_DOWN_DB if policy == "other_down" else 0.0)


def _source(ctx, k: int):
    d = ctx.timeline.decks[k]
    name = d["name"]
    dd = ctx.out_dir / "decks"
    mix = voc = None
    for f in sorted(dd.glob(f"{k + 1:02d}_{name}_mix.npy")) if dd.exists() else []:
        mix = np.load(f, mmap_mode="r")
        vf = Path(str(f).replace("_mix.npy", "_vocals.npy"))
        voc = np.load(vf, mmap_mode="r") if vf.exists() else None
        return mix, voc, SAMPLE_RATE, "decks/*.npy (prepared timeline)"
    p = ctx.out_dir / f"prepared_{k + 1}_{name}.wav"
    if p.exists():
        x = WavFrames(p, stereo=False)          # slices are partial reads
        return x, None, x.rate, p.name
    return None, None, None, None


def _intro_span(ctx, k: int):
    """(start_s, end_s) of the intro on the prepared timeline."""
    d = ctx.timeline.decks[k]
    segs = ((d["track"].get("djedit") or {}).get("plan") or {}).get("segments") or []
    for s in segs:
        if s.get("kind") == "intro":
            return float(s["out_start_s"]), float(s["out_end_s"])
    bpm = d["bpm"] or 120.0
    return 0.0, 8 * 60.0 * ctx.timeline.bpb / bpm


def _bar_features(x: np.ndarray, bars: list[float]):
    import librosa  # deferred: librosa is heavy and only this path needs it
    m = librosa.feature.melspectrogram(y=x.astype(np.float32), sr=SR, n_fft=1024, hop_length=256,
                                       n_mels=40)
    lm = np.log10(m + 1e-8)
    fps = SR / 256
    feats = []
    for a, b in zip(bars[:-1], bars[1:]):
        seg = lm[:, int(a * fps):int(b * fps)]
        if seg.shape[1] < 8:
            return None
        idx = np.linspace(0, seg.shape[1] - 1, 32).astype(int)
        v = seg[:, idx].ravel()
        feats.append((v - v.mean()) / (v.std() + 1e-9))
    return feats


def _donor_coupling(ctx, track: dict) -> float | None:
    """``intro.drum_vocal_coupling`` of the donor bars, from the song's aligned stems (``--work``), else the
    number the render reported (None: neither)."""
    bar = track.get("donor_bar")
    for q in ctx.track_dirs(track.get("name")) if bar is not None else []:
        rec, dr, vo = q / "analysis.json", q / "stems" / "aligned" / "drums.wav", q / "stems" / "aligned" / "vocals.wav"
        if not (rec.exists() and dr.exists() and vo.exists()):
            continue
        bars = (json.loads(rec.read_text(encoding="utf-8")).get("grid") or {}).get("bars") or []
        if len(bars) < bar + 5:
            continue
        rate = sf.info(str(dr)).samplerate
        a, b = int(bars[bar] * rate), int(bars[bar + 4] * rate)
        F = [int(bars[bar + i] * rate) - a for i in range(5)]
        d, _ = sf.read(str(dr), start=a, stop=b, dtype="float32", always_2d=True)
        v, _ = sf.read(str(vo), start=a, stop=b, dtype="float32", always_2d=True)
        return drum_vocal_coupling(d.mean(axis=1), v.mean(axis=1), F, rate)
    return (track.get("donor_metrics") or {}).get("drum_vocal_coupling")


def critique(ctx) -> list[Finding]:
    tl = ctx.timeline
    out: list[Finding] = []
    ctx.intro_measures = []
    for k, d in enumerate(tl.decks):
        name = d["name"]
        q = d["track"].get("quality") or {}
        meas = {"deck": name}
        mix, voc, rate, src = _source(ctx, k)
        a, b = _intro_span(ctx, k)
        bar = (b - a) / 8
        beat = bar / tl.bpb
        x = xn = None
        if mix is not None:
            xn = to_mono(np.asarray(mix[int(a * rate):int((b + 4 * bar) * rate)]))
            x = resample(xn, rate, SR)
        elif k == 0:
            x = xn = ctx.seg(0.0, b + 4 * bar)
            rate = SR
            src = "mix (first song's intro plays alone)"
        meas["source"] = src
        # in output time, for timestamps
        t_out = d["enter_s"] if k == 0 else tl.prepared_bar_time(k, 0)
        t_bar = lambda n: tl.prepared_bar_time(k, n)        # native intro bar n in output time
        where = {"deck": name, "part": "intro"}
        # ---- vocal in the intro: (a) the deck's vocal stem sounding before the last beat
        # (the bed itself has no vocal stem, so this is a vocal entering too early);
        # (b) bleed risk from the donor bars (vocal stem level there re the drums)
        if voc is not None:
            vi = to_mono(np.asarray(voc[int(a * rate):int((b - beat) * rate)]))
            vb = to_mono(np.asarray(voc[int(b * rate):int(min(len(voc), (b + 60) * rate))]))
            ei, eb = db(power_env(vi, rate, 0.05)), db(power_env(vb, rate, 0.05))
            if ei.size and eb.size and np.any(eb > -80):
                early = float(np.percentile(ei, 95) - np.percentile(eb[eb > -80], 95))
                meas["intro_vocal_stem_db"] = round(early, 1)
                if early > -30.0:
                    out.append(Finding(
                        "intro", "intro_vocal_early", t_out, ramp(early, -30.0, -10.0, 0.3, 0.7),
                        f"Vocal sounds inside {name}'s intro",
                        f"The song's vocal is already audible in the intro ({early:.0f} dB re the sung "
                        "part) before its last beat: under the outgoing song that is two vocals.",
                        meas.copy(), {"action": "mute_intro_vocal", "param": "intro pickup window <= 1 beat",
                                      "deck": name}, where))
        risk = (d["track"].get("donor_metrics") or {}).get("vocal_rel_db", q.get("bed_vocal_bleed_db"))
        if risk is not None:
            risk = float(risk)
            policy = bed_policy(d["track"])
            eff = effective_bleed_db(risk, policy)
            meas["donor_vocal_rel_db"] = round(risk, 1)
            if policy:
                meas["bed_policy"] = policy
                meas["bed_vocal_rel_db"] = round(eff, 1) if eff is not None else None
            if eff is not None and eff >= BLEED_FAINT_DB:
                loud = eff >= BLEED_LOUD_DB
                bed_note = (f" (OTHER is already {-OTHER_DOWN_DB:.0f} dB down in this bed: "
                            f"{eff:.0f} dB effective)" if policy == "other_down" else "")
                out.append(Finding(
                    "intro", "intro_vocal_bleed", t_out, 0.5 if loud else 0.2,
                    f"{'Ghost-vocal risk' if loud else 'Possible faint vocal residue'} in {name}'s intro",
                    f"The donor bars of the intro bed contain singing {risk:.0f} dB re the drums{bed_note}; "
                    "stem separation leaks part of it into OTHER/drums, so the 'instrumental' intro may carry "
                    f"{'an audible' if loud else 'a faint'} ghost vocal. Prefer a donor bar without vocals "
                    "(vocal_rel_db < -30 dB) or lower OTHER in the bed (drums + bass only).",
                    meas.copy(), {"action": "choose_other_donor", "param": "intro_audio donor bar / OTHER level",
                                  "deck": name}, where))
        # ---- the drums are all there is in a sung donor's bed: do they follow the singer who was cut out?
        if bed_policy(d["track"]) in ("drums_bass", "other_down"):
            coupling = _donor_coupling(ctx, d["track"])
            if coupling is not None:
                meas["drum_vocal_coupling"] = round(coupling, 3)
                if abs(coupling) > COUPLING_DIRTY:
                    out.append(Finding(
                        "intro", "bed_drums_unclean", t_out, ramp(abs(coupling), COUPLING_DIRTY, 0.6, 0.4, 0.8),
                        f"{name}'s drum loop isn't clean",
                        f"In the donor bars the top of the drum stem moves with the vocal stem (correlation "
                        f"{coupling:+.2f} after what repeats bar to bar is taken out): the separator left the singer's "
                        "shape in the drums, and the bed plays them with nothing to hide it. Pick bars where they "
                        "don't, or get a cleaner separation.",
                        meas.copy(), {"action": "choose_other_donor", "param": "intro.select_donor / stems", "deck": name},
                        where))
        if x is None or len(x) < int((b - a + 2 * bar) * SR):
            ctx.intro_measures.append(meas)
            continue
        bars = [i * bar for i in range(13)]
        # ---- loop seam (level steps at the exact bar-line frames, deck rate)
        jumps = seam_jumps(xn, rate, bar)
        meas["bar_line_jumps_db"] = [round(jumps[i], 2) for i in range(1, 8)]
        others = [v for i, v in jumps.items() if i != 4]
        seam_j = jumps[4] - float(np.median(others))
        hp = band(x, SR, 4000.0, None, order=2)
        w = int(0.003 * SR)

        def pk(t):
            c = int(t * SR)
            return float(np.abs(hp[max(0, c - w):c + w]).max()) if c + w < len(hp) else 0.0
        seam_click = 20 * np.log10((pk(bars[4]) + 1e-9) / (max(pk(bars[i]) for i in (1, 2, 3, 5, 6, 7)) + 1e-9))
        feats = _bar_features(x, bars[:9])
        if feats:
            sims = [float(np.dot(feats[i], feats[i + 4]) / len(feats[i])) for i in range(4)]
            meas["loop_copy_similarity"] = round(float(np.mean(sims)), 3)
        meas.update(seam_jump_excess_db=round(seam_j, 2), seam_click_db=round(float(seam_click), 1))
        if seam_click > SEAM_CLICK_DB:
            out.append(Finding(
                "intro", "intro_loop_click", t_bar(4), ramp(seam_click, SEAM_CLICK_DB, 25, 0.4, 0.9),
                f"Click at {name}'s intro loop point",
                f"Where the 4-bar loop repeats there is a click {seam_click:.0f} dB above the other bar "
                "lines: the loop edges don't meet at a zero crossing / need a short crossfade.",
                meas.copy(), {"action": "crossfade_loop_seam", "param": "intro_audio loop crossfade",
                              "deck": name}, where))
        elif seam_j > SEAM_JUMP_DB:
            out.append(Finding(
                "intro", "intro_loop_seam", t_bar(4), ramp(seam_j, SEAM_JUMP_DB, 15, 0.3, 0.6),
                f"Audible loop seam in {name}'s intro",
                f"The level jumps {seam_j:.0f} dB more at the loop point than at the other bar lines: "
                "you can hear the loop restart.", meas.copy(),
                {"action": "choose_other_donor", "param": "intro_audio donor bar", "deck": name}, where))
        # ---- level into the song
        def lufs(seg):
            p = np.mean(np.square(band(seg, SR, 60.0, None, order=2), dtype=np.float64))
            return float(db(p))
        li = lufs(x[int(bars[4] * SR):int((bars[8] - beat) * SR)])
        ls = lufs(x[int(bars[8] * SR):int(bars[12] * SR)])
        step = ls - li
        meas["song_minus_intro_db"] = round(step, 2)
        if step > 6.0 or step < -2.0:
            thin = step > 6.0
            out.append(Finding(
                "intro", "intro_level_mismatch", t_bar(8),
                ramp(step if thin else -step, 6.0 if thin else 2.0, 10.0 if thin else 6.0, 0.3, 0.7),
                f"{name}'s intro {'too thin' if thin else 'louder than the song'}",
                (f"The song comes in {step:.1f} dB above its own intro: the intro sounds thin and the "
                 "song jumps in. Bring the intro bed up (more OTHER / drums)."
                 if thin else
                 f"The intro is {-step:.1f} dB louder than the song it introduces: the song deflates "
                 "when the vocal arrives. Pull the bed down."),
                meas.copy(), {"action": "adjust_intro_gain", "param": "intro_audio bed gain", "deck": name,
                              "delta_db": float(np.clip(step - 2.0, -6, 6))}, where))
        ctx.intro_measures.append(meas)
    return out
