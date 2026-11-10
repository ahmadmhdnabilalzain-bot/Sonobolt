"""Scratch v4 demos: real context for the strict gate, and licence-cleared voice sources (DJAI-256/257/263).

Demo and gate work only: scratches stay OFF in customer mixes; nothing in the planner or renderer imports this.

What v4 adds to v3 (``scratch_demo_v3``):
* Every clip goes through ``scratch_gate.gate_transition`` in STRICT mode with the inputs the engine has
  (``scratch_context``): A's and B's vocal activity from the engine's BS-Roformer vocal stem, B's key from
  ``setplan.estimate_key`` on B's whole mix, the dry scratch stem, the mix history (a demo is a mix's first transition)
  and the source declaration read from the sound's manifest.
* A's final bar is chosen so the scratched bars hold no sung vocal of A (the gap the scratch fills), on a phrase end
  (bar k with (k + 1) % 8 == 0) where one exists.
* Voice sources from the Library of Congress Citizen DJ pack (Tony Schwartz Collection: "free to use and reuse ... even
  for commercial purposes, all without asking permission"; MANIFEST-citizen-dj.json), each tuned by record speed so its
  pitch sits on a note of B's scale (a turntable changes pitch with speed; the shift is reported, at most 6 semitones).
* The v3 transitions are re-rendered (same code, same songs) and judged with the real inputs, beside the v4 ones.

``python -m djai.lean.scratch_demo_v4 OUT A.mp3 B.mp3 SOUNDS_DIR BRONXIO.mp3 [--cache DIR]``. Per clip: ``<name>.mp3``,
``<name>_scratch.wav`` (the scratch layer as heard), ``<name>_dry.wav`` (the dry scratch), ``<name>.json`` (grids, the judge
context, the gate's verdict with every rule), ``<name>.png``. Nobody has listened to any of it.
"""
from __future__ import annotations

import logging

import argparse
import inspect
import json
from pathlib import Path

import numpy as np

from . import SAMPLE_RATE as SR
from . import scratch_context as C
from . import scratch_demo as D
from . import scratch_demo_v3 as V3
from . import scratch_gate as G
from . import scratch_transitions as X
from . import scratch_ttm as S
from .audio_io import load
from .ears import scratch_judge as J

log = logging.getLogger(__name__)

A_EXCERPT = (10.0, 82.0)     # seconds of A (unstretched) separated for vocal activity (BS-Roformer on a CPU: ~15 s/s)
B_EXCERPT = (0.0, 22.0)      # seconds of B from its start
MAX_TUNE_ST = 6.0
TUNE_TOLERANCE = 0.02     # in-key chroma share within this of the best counts as as good (choice)


# ---------------------------------------------------------------- sources
def f0_median(x: np.ndarray, sr: int = SR) -> float | None:
    """Median f0 (pYIN, 70-700 Hz) of the voiced frames, or None when nothing is voiced."""
    import librosa      # deferred: only the demo tunes sources
    m = np.asarray(x, np.float64)
    m = m.mean(axis=1) if m.ndim == 2 else m
    f0, v, _ = librosa.pyin(m.astype(np.float32), fmin=70, fmax=700, sr=sr, frame_length=2048, hop_length=256)
    f = f0[v] if v is not None else np.array([])
    return float(np.median(f)) if f.size else None


def tune_shift(f0: float, pitch_classes, max_st: float = MAX_TUNE_ST) -> float:
    """Semitones (record speed) that move ``f0`` onto the nearest note of the scale ``pitch_classes`` (C = 0); 0 when
    already within 15 cents of one."""
    midi = 69 + 12 * np.log2(f0 / 440.0)
    best = None
    for k in range(int(np.floor(midi - max_st)), int(np.ceil(midi + max_st)) + 1):
        if k % 12 in pitch_classes and abs(k - midi) <= max_st:
            if best is None or abs(k - midi) < abs(best - midi):
                best = k
    if best is None:
        raise ValueError("no scale note within reach")
    d = best - midi
    return 0.0 if abs(d) < 0.15 else float(d)


def speed_shift(x: np.ndarray, semitones: float, sr: int = SR) -> np.ndarray:
    """Play ``x`` faster (or slower) by ``semitones``, as a turntable: pitch and length change together."""
    if semitones == 0:
        return np.asarray(x, np.float64)
    from scipy.signal import resample_poly
    r = 2 ** (semitones / 12)
    up, down = int(round(1000)), int(round(1000 * r))
    return resample_poly(np.asarray(x, np.float64), up, down, axis=0)


def key_fit(x: np.ndarray, pitch_classes, sr: int = SR) -> float:
    """Share of ``x``'s chroma inside the scale (the judge's R17 measure, ``scratch_judge.chroma_profile``)."""
    p = J.chroma_profile(x, sr)
    return float(p[list(pitch_classes)].sum()) if p is not None else 0.0


def best_tuning(x: np.ndarray, f0: float | None, pitch_classes, sr: int = SR, max_st: float = MAX_TUNE_ST) -> tuple[float, dict]:
    """Record-speed shift (semitones) that puts the most of ``x``'s chroma in B's scale: the f0 is first moved onto the
    equal-tempered grid (cents only), then whole semitones up to ``max_st`` either way are tried; the smallest shift within ``TUNE_TOLERANCE``
    of the best share wins. A word glides and has formants, so its median f0 alone (``tune_shift``) can leave most of its energy off the scale."""
    base = 0.0
    if f0:
        midi = 69 + 12 * np.log2(f0 / 440.0)
        base = float(round(midi) - midi)
    rows = []
    for k in range(-int(max_st), int(max_st) + 1):
        st = base + k
        if abs(st) > max_st:
            continue
        rows.append((round(key_fit(speed_shift(x, st, sr), pitch_classes, sr), 4), -abs(st), st))
    top = max(r[0] for r in rows)
    ok = [r for r in rows if r[0] >= top - TUNE_TOLERANCE]          # chroma leaks: near-ties are ties; the smallest shift
    best = max(ok, key=lambda r: (r[1], r[0]))                      # keeps the voice most natural
    return best[2], dict(tried=[(round(r[2], 2), r[0]) for r in sorted(rows, key=lambda r: r[2])], in_key_share=best[0])


def voice_source(path: Path, label: str, pitch_classes=None, sr: int = SR) -> tuple[S.Source, dict]:
    """A Citizen DJ clip as a scratch source: mono, at ``sr``, tuned onto B's scale by speed (``best_tuning``), trimmed to
    its transient."""
    import librosa
    x = load(path).astype(np.float64)          # audio_io.load resamples to the engine's rate
    m = x.mean(axis=1)
    f0 = f0_median(m, sr)
    st, fit = best_tuning(m, f0, pitch_classes, sr) if pitch_classes else (0.0, {})
    y = speed_shift(m, st, sr)
    y = S.trim_to_transient(y, sr=sr)
    info = dict(file=Path(path).name, f0_hz=round(f0, 1) if f0 else None, tuned_semitones=round(st, 2),
                tuned_f0_hz=round(f0 * 2 ** (st / 12), 1) if f0 else None,
                tuned_note=librosa.hz_to_note(f0 * 2 ** (st / 12)) if f0 else None, seconds=round(len(y) / sr, 3),
                key_fit=fit)
    return S.Source(y, label, synthetic=False), info


def _jsource(d: C.Declared) -> J.Source:
    return J.Source(kind=d.kind, label=d.label, song=d.song, licence=d.licence, synthetic=False)


# ---------------------------------------------------------------- grid phase
def onset_phase_ms(audio: np.ndarray, bpm: float, downbeat: float, seconds: tuple[float, float] = (0.0, 90.0),
                   sr: int = SR) -> dict:
    """How far the song's own struck attacks sit from its fitted 1/16 grid: the median signed deviation (ms) of the attacks
    the judge detects (``scratch_judge.attacks``, the same detector R5/R6 use) within +-60 ms of a grid line. Negative =
    the hits come before the grid (the grid is late)."""
    i0, i1 = int(seconds[0] * sr), int(seconds[1] * sr)
    t = [x["t"] + seconds[0] for x in J.attacks(audio[i0:i1], sr, floor_rel_db=-24.0)]
    d = np.array(J.grid_deviation_ms(t, bpm, downbeat)) if t else np.zeros(0)
    d = d[np.abs(d) <= 60.0]
    return dict(attacks=int(d.size), median_ms=round(float(np.median(d)), 1) if d.size else 0.0,
                abs_median_ms=round(float(np.median(np.abs(d))), 1) if d.size else 0.0)


def phase_aligned(song: X.Song) -> tuple[X.Song, dict]:
    """``song`` with its grid moved onto its own attacks (``onset_phase_ms``). v3's librosa grid sat about 24 ms after the
    hits of A (measured 10 Nov on run2: median -23.6 ms over 41 attacks), so every scratch placed on that grid flammed
    against A's drums (R6) and B's entry was cut 24 ms into its first kick."""
    ph = onset_phase_ms(song.audio, song.bpm, song.downbeat)
    if ph["attacks"] < 8:
        return song, dict(ph, applied=False)
    down = song.downbeat + ph["median_ms"] / 1000.0
    after = onset_phase_ms(song.audio, song.bpm, down)
    return X.Song(song.audio, song.bpm, down, song.label), dict(ph, applied=True, after=after)


def snap_downbeat(song: X.Song, window_ms: float = 20.0) -> tuple[X.Song, dict]:
    """B's beat 1: the grid moved onto B's own attacks (``phase_aligned``), then onto the attack nearest to that downbeat
    within ``window_ms``, so B enters on its own first hit. Nearest, not loudest: song B (playlist #18) opens with a roll
    whose loudest hit is 38 ms after the beat (measured 10 Nov; the loudest-hit rule put B's entry there)."""
    aligned, ph = phase_aligned(song)
    t0 = max(0.0, aligned.downbeat - 0.2)
    seg = aligned.audio[int(t0 * SR):int((aligned.downbeat + 0.2) * SR)]
    acts = [a["t"] + t0 for a in J.attacks(seg, SR, floor_rel_db=-24.0)]
    near = [t for t in acts if abs(t - aligned.downbeat) <= window_ms / 1000.0]
    if not near:
        return aligned, dict(ph, snap_ms=0.0)
    t = min(near, key=lambda v: abs(v - aligned.downbeat))
    return X.Song(aligned.audio, aligned.bpm, t, aligned.label), dict(ph, snap_ms=round(1000 * (t - aligned.downbeat), 1),
                                                                     downbeat_s=round(t, 4))


# ---------------------------------------------------------------- context per clip
def clip_context(tr: X.Transition, a: X.Song, a_final_bar: int, b: X.Song, a_iv_song, b_iv_song, key_pcs,
                 source: J.Source, technique: str) -> tuple[J.Context, dict]:
    """The judge's context for one rendered transition: A's sung intervals (song time) up to where A stops sounding,
    B's from its beat 1, both in clip time; B's scale; the source; an empty history (a demo's first transition)."""
    tb = tr.tb
    a0 = a.bar_start(a_final_bar + 1) - tb            # A's song time at clip 0 (B's beat 1 is A's next bar line)
    a_end = min(tr.report.get("a_cuts_s") or [tb])
    vocal = C.shift_intervals(a_iv_song, -a0, 0.0, a_end) + C.shift_intervals(b_iv_song, tb - b.downbeat, tb, len(tr.audio) / SR)
    sends = tr.report.get("sends") or {}
    ctx = J.Context(bpm_a=a.bpm, downbeat_a=tb - a.bar(), bpm_b=b.bpm, tb=tb, mode="transition", vocal=vocal,
                    source=source, technique=technique, key_b_pitch_classes=list(key_pcs), history=[],
                    sends=dict(reverb=bool(sends.get("reverb")), throw=bool(sends.get("throw"))))
    span = tr.report.get("scratch", {}).get("span")
    sung_under = C.sung_share(vocal, *span) if span else None
    return ctx, dict(a_song_time_at_clip0=round(a0, 4), a_audible_until_clip_s=round(a_end, 4), vocal=vocal,
                     sung_share_under_scratch=sung_under)


def layers(tr: X.Transition) -> tuple[np.ndarray, np.ndarray]:
    """(scratch layer as heard, dry scratch), both at the clip's master gain."""
    g = 10 ** (tr.report["master_gain_db"] / 20)
    z = np.zeros_like(tr.audio)
    layer = sum((tr.parts.get(k, z) for k in ("scratch", "throw", "scratch_reverb")), z) * g
    return layer, tr.parts["scratch"] * g


def plain(tr: X.Transition) -> np.ndarray:
    """The same transition without the scratch layer (what the gate plays on FAIL): the music parts, re-mastered."""
    music = [v for k, v in tr.parts.items() if k in ("a", "b", "music_reverb", "crash")]
    return X.master(music)[0]


def gate(tr: X.Transition, ctx: J.Context, label: str) -> G.GateResult:
    layer, dry = layers(tr)
    return G.gate_transition(lambda: G.ScratchRender(tr.audio, layer, ctx, scratch_dry=dry, label=label),
                             lambda: plain(tr), transition_label=label, strict=True)


LU_TARGET = -12.0          # scratch layer minus music, K-weighted (the judge's R10b statistic): the middle of the ladder
#                            between the clips the owner called too loud (about -6 LU) and the ones he did not hear (-19..-24
#                            LU), DJAI-281. A choice until his blind ladder answers.
NO_K_CAP = 40.0            # the transitions' K-weighted cap switched off: the fit below sets the loudness


def fit_level(fn, a: X.Song, bar: int, b: X.Song, a_iv, b_iv, pcs, decl, tech, start: float, lu_target: float = LU_TARGET,
              tries: int = 6):
    """Render ``fn(t)`` and move ``t`` (dB, linear in the scratch's gain) until the judge's R10b measure (the scratch layer's
    K-weighted loudness minus the music's) is ``lu_target`` within 0.1 LU. ``fn`` without an argument (v3 as it was) is
    rendered once. Returns the transition, its context and the steps taken. (v4's first version fitted R10 instead, the
    band p90: the owner heard no scratch at the levels it chose, DJAI-281.)"""
    steps = []
    t = start
    for _ in range(tries):
        if inspect.signature(fn).parameters:
            tr = fn(t)
        else:                       # a fixed render (v3 as it was)
            tr, t = fn(), None
        ctx, cinfo = clip_context(tr, a, bar, b, a_iv, b_iv, pcs, decl, tech)
        layer, dry = layers(tr)
        rb = next(r for r in J.judge(tr.audio, layer, ctx, scratch_dry=dry)["rules"] if r["id"] == "R10b")
        lu = rb["measured"].get("scratch_minus_music_lu")
        steps.append(dict(t=None if t is None else round(t, 2), r10b_lu=None if lu is None else round(lu, 2),
                          master_gain_db=tr.report.get("master_gain_db")))
        if t is None or lu is None or abs(lu - lu_target) <= 0.1:
            break
        t -= lu - lu_target
    return tr, ctx, cinfo, steps


# ---------------------------------------------------------------- choosing A's bar
def pick_bar(a: X.Song, a_iv, candidates, bars: int = 2, rules: X.Rules = X.Rules(), need_quiet: bool = False) -> dict:
    """The candidate bar k (A's final bar) whose last ``bars`` bars hold the least sung vocal of A; ties go to a phrase end
    ((k + 1) % 8 == 0), then to the order given. ``need_quiet``: skip bars the contrast rule calls busy."""
    rows = []
    for i, k in enumerate(candidates):
        t0, t1 = a.bar_start(k - bars + 1), a.bar_start(k + 1)
        busy = X.assess(a, k, a, rules)["busy"]
        if need_quiet and busy:
            continue
        rows.append(dict(bar=k, sung_share=round(C.sung_share(a_iv, t0, t1), 3), phrase_end=(k + 1) % 8 == 0, busy=busy,
                         order=i))
    rows.sort(key=lambda r: (r["sung_share"] > 0.0, r["sung_share"], not r["phrase_end"], r["order"]))
    return dict(chosen=rows[0]["bar"], table=rows)


# ---------------------------------------------------------------- run
def _save(out: Path, name: str, tr: X.Transition, res: G.GateResult, meta: dict) -> dict:
    import soundfile as sf
    layer, dry = layers(tr)
    V3._write_mp3(out, name, tr.audio)
    sf.write(str(out / f"{name}_scratch.wav"), layer.astype(np.float32), SR, subtype="FLOAT")
    sf.write(str(out / f"{name}_dry.wav"), dry.astype(np.float32), SR, subtype="FLOAT")
    D.spectrogram(tr.audio, out / f"{name}.png", f"{name} (v4, gate {res.verdict})", [tr.tb])
    j = res.judgement or {}
    meta = dict(meta, clip=f"{name}.mp3", scratch_stem=f"{name}_scratch.wav", scratch_dry_stem=f"{name}_dry.wav", sr=SR,
                tb_s=round(tr.tb, 4), gate=dict(verdict=res.verdict, used_scratch=res.used_scratch, score=res.score,
                                                reason=res.reason, failed_blocking=j.get("failed_blocking"),
                                                failed_advisory=j.get("failed_advisory"), not_checked=j.get("not_checked")),
                rules={r["id"]: dict(status=r["status"], measured=r["measured"], threshold=r["threshold"]) for r in
                       j.get("rules", [])},
                report={k: v for k, v in tr.report.items() if k != "drum_curve"})
    (out / f"{name}.json").write_text(json.dumps(meta, indent=1, default=J._py))
    return meta


def judge_context_json(ctx: J.Context) -> dict:
    return dict(bpm_a=ctx.bpm_a, downbeat_a=ctx.downbeat_a, bpm_b=ctx.bpm_b, tb=ctx.tb, vocal=ctx.vocal,
                key_b_pitch_classes=ctx.key_b_pitch_classes, history=ctx.history, technique=ctx.technique, sends=ctx.sends,
                tempo_ramp=ctx.tempo_ramp, source=dict(kind=ctx.source.kind, label=ctx.source.label, song=ctx.source.song,
                                                       licence=ctx.source.licence, synthetic=ctx.source.synthetic))


def analyse(a_path: Path, b_path: Path, cache: Path, settings: dict | None = None) -> dict:
    """Vocal activity of A and B and B's key, from the engine's stems on the excerpts (cached)."""
    xa = load(a_path).astype(np.float64)
    xb = load(b_path).astype(np.float64)
    ea = xa[int(A_EXCERPT[0] * SR):int(A_EXCERPT[1] * SR)]
    eb = xb[int(B_EXCERPT[0] * SR):int(B_EXCERPT[1] * SR)]
    sa = C.cached_stems(ea, cache / f"A_{Path(a_path).stem}_{A_EXCERPT[0]:g}-{A_EXCERPT[1]:g}.npz", settings=settings)
    sb = C.cached_stems(eb, cache / f"B_{Path(b_path).stem}_{B_EXCERPT[0]:g}-{B_EXCERPT[1]:g}.npz", settings=settings)
    a_iv = [(x + A_EXCERPT[0], y + A_EXCERPT[0]) for x, y in C.vocal_intervals(sa["vocals"])]
    b_iv = [(x + B_EXCERPT[0], y + B_EXCERPT[0]) for x, y in C.vocal_intervals(sb["vocals"])]
    key = C.key_scale(xb)              # the whole song's mix (the engine uses whole-song stems; see scratch_context)
    key_intro = C.key_scale(sb)        # B's separated excerpt only: reported, not used
    return dict(a_iv_raw=a_iv, b_iv=b_iv, key=key, key_on_b_excerpt_melody_stem=key_intro, a_excerpt=A_EXCERPT,
                b_excerpt=B_EXCERPT)


def run(out: Path, a_path: Path, b_path: Path, sounds: Path, bronxio: Path, cache: Path, only: list[str] | None = None,
        settings: dict | None = None, overrides: dict | None = None) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    ov = overrides or {}
    rules = X.Rules()
    an = analyse(a_path, b_path, cache, settings)
    pcs = an["key"]["pitch_classes"]
    b3, b_info = V3.real_song(b_path, "song B")
    a3, a_info = V3.real_song(a_path, "song A", stretch_to=b3.bpm)
    a3_raw, a_raw_info = V3.real_song(a_path, "song A (not stretched)")
    # v4 grids: moved onto each song's own attacks; the v3 re-renders keep v3's grids
    b, b_info["phase"] = snap_downbeat(b3)
    a, a_info["phase"] = phase_aligned(a3)
    a_raw, a_raw_info["phase"] = phase_aligned(a3_raw)
    tempo = a_info.get("stretched_by", 1.0)
    a_iv = [(x / tempo, y / tempo) for x, y in an["a_iv_raw"]]     # A's sung intervals on the stretched A
    for inf, s in ((a_info, a), (a_raw_info, a_raw)):
        inf["bpm_in_clip"] = s.bpm
    b_info.update(bpm_in_clip=b.bpm, downbeat_s=b.downbeat)
    # candidate final bars inside the separated excerpt (two bars before, one after)
    def cands(s: X.Song, scale: float):
        lo, hi = A_EXCERPT[0] / scale, A_EXCERPT[1] / scale
        return [k for k in range(4, 64) if s.bar_start(k - 2) >= lo and s.bar_start(k + 1) <= hi]
    pick2 = pick_bar(a, a_iv, cands(a, tempo), bars=2)
    pick1 = pick_bar(a, a_iv, cands(a, tempo), bars=1)
    pick_raw = pick_bar(a_raw, an["a_iv_raw"], cands(a_raw, 1.0), bars=1, need_quiet=True)
    k2, k1, kr = ov.get("bar2", pick2["chosen"]), ov.get("bar1", pick1["chosen"]), ov.get("bar_raw", pick_raw["chosen"])
    man = sounds / "MANIFEST-citizen-dj.json"
    rows = {r["name"]: r for r in json.loads(man.read_text())["clips"]}

    def cdj(name):
        src, info = voice_source(sounds / "clips" / rows[name]["file"], f"Citizen DJ '{name}' (Tony Schwartz Collection)", pcs)
        return src, info, _jsource(C.declared_from_manifest(man, name))

    first_hit = S.from_slice(b3.audio, b3.downbeat, 0.47, "song B's first 0.47 s from its downbeat (L15)")
    b_decl = J.Source(kind="song_stem", label="song B's own first hit", song="B")
    uh = V3.bronxio_uh(bronxio)
    uh_decl = J.Source(kind="licensed_recording", label="Bronxio 'uh' (freesound 239467)", licence="CC0")
    ahh, ahh_info, ahh_decl = cdj(ov.get("ahh", "ahh-uh"))
    word, word_info, word_decl = cdj(ov.get("word", "hey"))
    yeah, yeah_info, yeah_decl = cdj(ov.get("throw_word", "yeah"))
    target = ov.get("target_db", X.BAND_VS_MUSIC_DB)
    jobs = {
        # v3, re-rendered and judged with the real inputs (the bars v3 used)
        "v3r_stutter_intro": (lambda: X.stutter_intro(a3, 15, b3), a3, 15, b_decl, "L15 stutter intro", dict(source_info=None)),
        "v3r_power_in_b_first_hit": (lambda: X.phrase_in(a3, 15, b3, first_hit), a3, 15, b_decl, "phrase", {}),
        "v3r_handoff_phrase": (lambda: X.phrase_in(a3, V3.quiet_bar(a3, rules, [15, 11, 19, 7, 23, 27, 31]), b3, uh, seed=1), a3,
                               V3.quiet_bar(a3, rules, [15, 11, 19, 7, 23, 27, 31]), uh_decl, "phrase", {}),
        "v3r_throw_fade_echo_at_b": (lambda: X.throw_fade3(a3_raw, V3.quiet_bar(a3_raw, rules, [15, 11, 19, 7, 23, 27, 31]), b3, uh),
                                     a3_raw, V3.quiet_bar(a3_raw, rules, [15, 11, 19, 7, 23, 27, 31]), uh_decl, "echo_out", {}),
        # v4: a vocal-free final bar of A, Citizen DJ voices tuned to B's scale
        # stutter: t = BAND_VS_MUSIC_DB plays B's own hits at B's level (L15)
        "v4_stutter_intro": (lambda t: X.stutter_intro(a, k1, b, trim=True, gain_db=t - X.BAND_VS_MUSIC_DB), a, k1, b_decl, "L15 stutter intro", {}),
        "v4_word_hits": (lambda t: X.word_hits(a, k1, b, word, target_db=t, k_cap_db=NO_K_CAP), a, k1, word_decl, "word hits",
                         dict(source_info=word_info)),
        "v4_baby_ahh_power_in": (lambda t: X.phrase_in(a, k2, b, ahh, bars=1, seed=ov.get("seed", 0), target_db=t,
                                                           k_cap_db=NO_K_CAP), a, k2,
                                 ahh_decl, "phrase", dict(source_info=ahh_info)),
        "v4_handoff_phrase_ahh": (lambda t: X.phrase_in(a, k2, b, ahh, seed=ov.get("seed", 0) + 1, target_db=t,
                                                            k_cap_db=NO_K_CAP), a, k2,
                                  ahh_decl, "phrase", dict(source_info=ahh_info)),
        "v4_throw_fade_yeah": (lambda t: X.throw_fade3(a_raw, kr, b, yeah, target_db=t, chirp_on_grid=True,
                                                         k_cap_db=NO_K_CAP), a_raw, kr, yeah_decl, "echo_out",
                               dict(source_info=yeah_info)),
    }
    res_all = {}
    for name, (fn, song_a, bar, decl, tech, extra) in jobs.items():
        if only and name not in only:
            continue
        raw = song_a is a_raw or song_a is a3_raw
        song_b = b3 if name.startswith("v3r") else b
        iv = an["a_iv_raw"] if raw else a_iv
        tr, ctx, cinfo, levels = fit_level(fn, song_a, bar, song_b, iv, an["b_iv"], pcs, decl, tech, target,
                                           lu_target=ov.get("lu", LU_TARGET))
        cinfo["level_fit"] = levels
        res = gate(tr, ctx, name)
        meta = dict(A=dict(**(a_raw_info if raw else a_info), final_bar_index=bar,
                           final_bar_start_in_clip_s=round(tr.tb - song_a.bar(), 4)),
                    B=dict(**b_info, first_downbeat_in_clip_s=round(tr.tb, 4)),
                    judge_context=judge_context_json(ctx), context_info=cinfo, analysis=dict(
                        key=an["key"], key_on_b_excerpt_melody_stem=an["key_on_b_excerpt_melody_stem"]["key"], vocal_method=C.__doc__.split("\n\n")[0]),
                    **{k: v for k, v in extra.items() if v is not None})
        res_all[name] = _save(out, name, tr, res, meta)
        g = res_all[name]["gate"]
        log.info(f"{name:28s} {g['verdict']:5s} score={g['score']} failed={g['failed_blocking']} advisory={g['failed_advisory']}",)
    summary = dict(analysis=an, picks=dict(two_bars=pick2, one_bar=pick1, unstretched=pick_raw, used=dict(bar2=k2, bar1=k1,
                                                                                                         bar_raw=kr)),
                   A=a_info, A_unstretched=a_raw_info, B=b_info,
                   clips={k: v["gate"] for k, v in res_all.items()})
    (out / "v4_summary.json").write_text(json.dumps(summary, indent=1, default=J._py))
    return res_all


LADDER_LU = (-7.0, -9.5, -12.0, -14.5, -17.0)   # A..E: just under the quietest "too loud" clip (-6.0 LU) down 10 LU


def ladder(out: Path, a_path: Path, b_path: Path, sounds: Path, bronxio: Path, cache: Path,
           clips=("v4_baby_ahh_power_in", "v4_throw_fade_yeah"), steps=LADDER_LU, settings: dict | None = None) -> dict:
    """A blind level ladder for the owner's ear (DJAI-281): each clip at each R10b step, everything else identical (same
    render, timing, fader, bus and limiter; only the scratch channel's gain moves). Files are named by step letter only
    (A loudest .. E quietest); the letter-to-LU key and every judgement go to ``out/private`` (not for him). The middle
    step's scratch layer is also written alone (``<clip>_solo.mp3``) so he can hear what the scratch is."""
    import shutil
    private = out / "private"
    private.mkdir(parents=True, exist_ok=True)
    key, letters = {}, "ABCDEFGH"[:len(steps)]
    for lu, letter in zip(steps, letters):
        d = private / f"step_{letter}"
        res = run(d, a_path, b_path, sounds, bronxio, cache, list(clips), settings, {"lu": lu})
        for name, meta in res.items():
            f = f"{name}_{letter}.mp3"
            shutil.copy(d / f"{name}.mp3", out / f)
            r = meta["rules"]
            key[f] = dict(step=letter, target_lu=lu, r10b_lu=round(r["R10b"]["measured"]["scratch_minus_music_lu"], 2),
                          r10_db=round(r["R10"]["measured"]["scratch_p90_over_music_db"], 2), gate=meta["gate"]["verdict"],
                          failed_blocking=meta["gate"]["failed_blocking"], failed_advisory=meta["gate"]["failed_advisory"],
                          master_gain_db=meta["report"]["master_gain_db"], true_peak_dbtp=round(
                              r["R15"]["measured"]["true_peak_dbtp"], 2), new_clicks=r["R14"]["measured"]["new_clicks"])
            if letter == letters[len(letters) // 2]:
                import soundfile as sf
                layer, _ = sf.read(str(d / f"{name}_scratch.wav"), always_2d=True)
                V3._write_mp3(out, f"{name}_solo", layer)
                key[f"{name}_solo.mp3"] = dict(step=letter, what="the scratch layer alone, at that step's level")
    (private / "KEY.json").write_text(json.dumps(key, indent=1, default=J._py))
    return key


def main(argv=None):
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    ap = argparse.ArgumentParser(prog="python -m djai.lean.scratch_demo_v4")
    ap.add_argument("out", type=Path)
    ap.add_argument("a", type=Path)
    ap.add_argument("b", type=Path)
    ap.add_argument("sounds", type=Path, help="folder with MANIFEST-citizen-dj.json and clips/")
    ap.add_argument("bronxio", type=Path, help="Bronxio 239467 (CC0) for the v3 re-renders")
    ap.add_argument("--cache", type=Path, default=None)
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--weights", default=None, help="stem weights folder (default DJAI_STEM_WEIGHTS)")
    ap.add_argument("--ladder", action="store_true", help="render the blind level ladder (LADDER_LU) into OUT")
    ap.add_argument("--set", nargs="*", default=[], help="overrides key=value (bar1, bar2, bar_raw, ahh, word, throw_word, "
                                                         "seed, target_db, lu)")
    a = ap.parse_args(argv)
    ov = {}
    for kv in a.set:
        k, v = kv.split("=", 1)
        ov[k] = v if k in ("ahh", "word", "throw_word") else (float(v) if k in ("target_db", "lu") else int(v))
    st = {"weights_dir": a.weights} if a.weights else None
    if a.ladder:
        for f, v in ladder(a.out, a.a, a.b, a.sounds, a.bronxio, a.cache or a.out / "cache", settings=st).items():
            print(f, v)
        return
    run(a.out, a.a, a.b, a.sounds, a.bronxio, a.cache or a.out / "cache", a.only, st, ov)


if __name__ == "__main__":
    main()
