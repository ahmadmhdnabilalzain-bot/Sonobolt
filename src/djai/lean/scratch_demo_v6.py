"""Scratch v6 demos: a normal blend of A into B with B's kick scratched on top by a human-like hand (DJAI-283..286).

Demo and gate work only: scratches stay OFF in customer mixes; nothing in the planner or renderer imports this.

For each song pair (the v5 pairs; songs, stems and grids as v5), ``scratch_layer.blend_scratch``:
* the blend: A's rising high-pass over its last 4 bars and an echo-out of its last beat; B's 2 bars before its drop bar
  under A, lows cut and rising; lows from one deck at a time; B's drop bar on the 1;
* the scratch layer on top: B's kick, a performance arc (relaxed quarter babies, eighth babies, a 16th zig-zag),
  minimum-jerk strokes, seeded per-stroke variation, timing humanised by a few ms on B's grid, room and echo sends;
* the level fitted to an R10b target (K-weighted scratch minus music) and judged strict, with every input. Only
  passing clips are delivered.

Delivered per pair, named by letter for a blind listen: ``pairN_blend_scratch_A`` .. ``E`` (+4, +2, 0, -2, -4 LU; A is
the loudest), ``pairN_blend_scratch_stabs`` (the same arc with the backstrokes cut, at +2 LU) and ``pairN_scratch_solo`` (the
layer alone at C, normalised to -16 LUFS). For each clip, ``private/<pair>/`` holds the judge record and stems, and
``<name>_check.png`` shows the mix over the scratch alone with the strokes marked. Nobody has listened to any of it.
``python -m djai.lean.scratch_demo_v6 OUT PLAYLIST_DIR CACHE_DIR [--pairs pair1 pair2]``.
"""
from __future__ import annotations

import logging

import argparse
import json
import shutil
from pathlib import Path

import numpy as np
import soundfile as sf

from . import SAMPLE_RATE as SR
from . import scratch_context as C
from . import scratch_demo_v3 as V3
from . import scratch_demo_v4 as V4
from . import scratch_demo_v5 as V5
from . import scratch_gate as G
from . import scratch_kick as K
from . import scratch_layer as L
from . import scratch_transitions as X
from .audio_io import load
from .ears import scratch_judge as J

log = logging.getLogger(__name__)

LADDER_LU = (4.0, 2.0, 0.0, -2.0, -4.0)    # A .. E (A loudest), inside the provisional R10b window -5..+5 LU
MIDDLE = 2
SOLO_LUFS = -16.0
VARIANT_LU = 2.0          # the stabs-only variant at step B: at C (0 LU) pair 2's quietest stroke sat 0.1 dB under R32
OVERLAP_BARS, SCRATCH_BARS = 2, 2
ANCHOR = "v5 pair2_fullaudio_stabs_comparison and pair2_kick_stabs_C, the only two he heard"


def blend_context(tr: X.Transition, a: X.Song, bar: int, b_drop: X.Song, a_iv, b_iv, pcs, decl, layer_speeds) -> J.Context:
    """The judge's context for a blend: A's sung intervals until A stops, B's from where B enters (not only after the 1),
    both in clip time; the drop flags; the stroke list."""
    ctx, info = V4.clip_context(tr, a, bar, b_drop, a_iv, b_iv, pcs, decl, "kick_arc")
    tb = tr.tb
    a0 = a.bar_start(bar + 1) - tb
    b_in = tr.report["blend"]["b_enters_clip_s"]
    ctx.vocal = C.shift_intervals(a_iv, -a0, 0.0, tb) + C.shift_intervals(b_iv, tb - b_drop.downbeat, b_in, len(tr.audio) / SR)
    ctx.percussive, ctx.drop, ctx.drop_bars = True, True, SCRATCH_BARS
    ctx.stroke_speeds = [dict(t=float(x["t"]), min=float(x["min"]), peak=float(x["peak"]), dur=float(x["dur"]))
                         for x in layer_speeds]
    info.update(vocal=ctx.vocal, sung_share_under_scratch=C.sung_share(ctx.vocal, *tr.report["scratch"]["span"]))
    return ctx, info


def drop_on_kick(b: X.Song, drop_bar: int, parts, window_ms: float = 25.0) -> tuple[X.Song, dict]:
    """B with its grid moved so the kick of its drop bar sits exactly on the 1: the nearest kick onset (drums stem,
    30-150 Hz) within ``window_ms`` of the bar's grid time. B's own playing scatters around its fitted grid (v4: median
    |deviation| 24 ms); R29 wants B's full-energy downbeat on the 1 within 10 ms."""
    t = b.bar_start(drop_bar)
    ons = [o + off for off, st in parts for o in K.kick_onsets(st["drums"])]
    near = [o for o in ons if abs(o - t) <= window_ms / 1000.0]
    if not near:
        return X.Song(b.audio, b.bpm, t, b.label), dict(applied=False)
    o = min(near, key=lambda v: abs(v - t))
    return X.Song(b.audio, b.bpm, o - drop_bar * b.bar(), b.label), dict(applied=True, shift_ms=round(1000 * (o - t), 1))


def check_png(tr: X.Transition, path: Path, title: str) -> None:
    """Self-check picture: the mix (top) over the scratch alone (bottom), 3 bars before B's 1 to 1 bar after, the strokes
    marked (cyan) and B's 1 (white)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    layer, dry = V4.layers(tr)
    bar = 240.0 / tr.report["layer"]["bpm"]
    t0, t1 = max(0.0, tr.tb - 3 * bar), tr.tb + bar
    i0, i1 = int(t0 * SR), int(t1 * SR)
    fig, ax = plt.subplots(2, 1, figsize=(13, 6), sharex=True)
    for k, (x, name) in enumerate(((tr.audio, "mix"), (dry, "scratch alone (dry)"))):
        ax[k].specgram(x[i0:i1].mean(axis=1), NFFT=2048, Fs=SR, noverlap=1792, cmap="magma", vmin=-110, xextent=(t0, t1))
        ax[k].set_ylim(0, 5000)
        ax[k].set_ylabel(f"{name}\nHz")
        for st in tr.report["stroke_speeds"]:
            ax[k].axvline(st["t"], color="cyan", lw=0.5, alpha=0.6)
        ax[k].axvline(tr.tb, color="white", lw=1.0)
    ax[0].set_title(title)
    ax[1].set_xlabel("s")
    fig.tight_layout()
    fig.savefig(path, dpi=80)
    plt.close(fig)


def solo_mp3(out: Path, name: str, layer: np.ndarray, span) -> float:
    import pyloudnorm
    seg = layer[int(span[0] * SR):int(span[1] * SR) + int(0.3 * SR)]
    lu = pyloudnorm.Meter(SR).integrated_loudness(seg)
    g = 10 ** ((SOLO_LUFS - lu) / 20)
    y = layer * g
    pk = np.abs(y).max()
    if pk > 0.89:                   # never past -1 dBFS
        y = y * 0.89 / pk
    V3._write_mp3(out, name, y)
    return float(pyloudnorm.Meter(SR).integrated_loudness(y[int(span[0] * SR):int(span[1] * SR) + int(0.3 * SR)]))


def render_pair(out: Path, playlist: Path, cache: Path, pair: str, spec: dict, seed: int = 1) -> dict:
    priv = out / "private" / pair
    priv.mkdir(parents=True, exist_ok=True)
    b3, b_info = V3.real_song(playlist / spec["b"], "song B")
    b, b_info["phase"] = V4.snap_downbeat(b3)
    a3, a_info = V3.real_song(playlist / spec["a"], "song A", stretch_to=b.bpm)
    a, a_info["phase"] = V4.phase_aligned(a3)
    tempo = a_info.get("stretched_by", 1.0)
    ast, bst = V5.load_stems(cache, spec["a_stems"]), V5.load_stems(cache, spec["b_stems"])
    a_iv_raw, b_iv = V5.sung(ast), V5.sung(bst)
    a_iv = [(x / tempo, y / tempo) for x, y in a_iv_raw]
    lo, hi = V5.covered(ast)
    cands = [k for k in range(6, 80) if a.bar_start(k - 4) >= lo / tempo and a.bar_start(k + 1) <= hi / tempo]
    pick = V4.pick_bar(a, a_iv, cands, bars=SCRATCH_BARS)
    bar = pick["chosen"]
    key = C.key_scale(load(playlist / spec["b"]).astype(np.float64))
    bk, cue = V5.first_kick_bar(b, bst)
    off, drums = V5.drums_at(bst, bk.downbeat)
    kick, kinfo = K.isolate_first_kick(drums, bk.downbeat - off)
    kinfo["cue"] = cue
    drop_bar = max(OVERLAP_BARS, cue["bar"])
    b_drop, snap = drop_on_kick(b, drop_bar, bst)
    kinfo["drop_snap"] = snap
    src = K.kick_source(kick, "song B's first kick (drums stem)")
    decl = J.Source(kind="song_stem", label="song B's first kick, isolated from B's drums stem", song="B")
    sf.write(str(priv / "kick_source.wav"), kick.astype(np.float32), SR, subtype="FLOAT")
    jobs = [(f"blend_scratch_{L_}", False, lu) for L_, lu in zip("ABCDE", LADDER_LU)]
    jobs.append(("blend_scratch_stabs", True, VARIANT_LU))
    rows = {}
    for name, stabs_only, lu in jobs:
        def fn(t, stabs_only=stabs_only):
            return L.blend_scratch(a, bar, b_drop, drop_bar, src, gain_db=t, seed=seed, bars=SCRATCH_BARS,
                                   overlap_bars=OVERLAP_BARS, stabs_only=stabs_only)
        b_ctx = X.Song(b_drop.audio, b_drop.bpm, b_drop.bar_start(drop_bar), b_drop.label)   # B's drop bar as its "beat 1"
        tr, _, _, steps = V4.fit_level(fn, a, bar, b_ctx, a_iv, b_iv, key["pitch_classes"], decl, "kick_arc",
                                       start=-6.0, lu_target=lu)
        ctx, cinfo = blend_context(tr, a, bar, b_ctx, a_iv, b_iv, key["pitch_classes"], decl, tr.report["stroke_speeds"])
        cinfo["level_fit"] = steps
        layer, dry = V4.layers(tr)
        g = 10 ** (tr.report["master_gain_db"] / 20)
        a_alone = tr.parts["a"] * g
        res = G.gate_transition(lambda: G.ScratchRender(tr.audio, layer, ctx, scratch_dry=dry, label=name, a_heard=a_alone),
                                lambda: V4.plain(tr), transition_label=f"{pair}_{name}", strict=True)
        jc = V4.judge_context_json(ctx)
        jc.update(percussive=True, drop=True, drop_bars=SCRATCH_BARS, stroke_speeds=ctx.stroke_speeds, vocal=ctx.vocal)
        meta = dict(pair=pair, A=dict(**a_info, final_bar_index=bar, final_bar_start_in_clip_s=round(tr.tb - a.bar(), 4)),
                    B=dict(**b_info, drop_bar=drop_bar, drop_bar_in_clip_s=round(tr.tb, 4)), judge_context=jc,
                    context_info=cinfo, kick=kinfo, key=key, target_lu=lu, stabs_only=stabs_only, bar_pick=pick,
                    a_stem=f"{name}_a.wav")
        m = V4._save(priv, name, tr, res, meta)
        sf.write(str(priv / f"{name}_a.wav"), a_alone.astype(np.float32), SR, subtype="FLOAT")
        check_png(tr, priv / f"{name}_check.png", f"{pair} {name}: gate {res.verdict}")
        r = m["rules"]
        rows[name] = dict(verdict=m["gate"]["verdict"], failed=m["gate"]["failed_blocking"],
                          advisory=m["gate"]["failed_advisory"], target_lu=lu,
                          r10b_lu=round(r["R10b"]["measured"]["scratch_minus_music_lu"], 2), R32=r["R32"]["measured"],
                          R33=r["R33"]["measured"], R34=r["R34"]["measured"], R28=r["R28"]["measured"],
                          R31=r["R31"]["measured"], clicks=r["R14"]["measured"]["new_clicks"],
                          true_peak=round(r["R15"]["measured"]["true_peak_dbtp"], 2),
                          master_gain_db=m["report"]["master_gain_db"])
        log.info(f"{pair} {name:22s} {rows[name]['verdict']} failed={rows[name]['failed']} advisory={rows[name]['advisory']} "
              f"R10b={rows[name]['r10b_lu']} R32={r['R32']['measured']}")
        if m["gate"]["verdict"] == "PASS":
            shutil.copy(priv / f"{name}.mp3", out / f"{pair}_{name}.mp3")
        if name == f"blend_scratch_{'ABCDE'[MIDDLE]}":     # the layer alone, normalised: its level step does not matter
            rows[name]["solo_lufs"] = solo_mp3(out, f"{pair}_scratch_solo", layer, tr.report["scratch"]["span"])
    summary = dict(pair=pair, A=a_info, B=b_info, bar=bar, drop_bar=drop_bar, bar_pick=pick, key=key, kick=kinfo,
                   a_sung_raw=a_iv_raw, b_sung=b_iv, clips=rows, anchor=ANCHOR)
    (priv / "summary.json").write_text(json.dumps(summary, indent=1, default=J._py))
    return summary


def run(out: Path, playlist: Path, cache: Path, pairs=None, seed: int = 1) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    res = {p: render_pair(out, playlist, cache, p, V5.PAIRS[p], seed) for p in (pairs or V5.PAIRS)}
    keyf = out / "private" / "KEY.json"
    key = json.loads(keyf.read_text()) if keyf.exists() else {}
    key.update({p: {n: dict(target_lu=r["target_lu"], r10b_lu=r["r10b_lu"], verdict=r["verdict"], failed=r["failed"],
                            delivered=r["verdict"] == "PASS") for n, r in s["clips"].items()} for p, s in res.items()})
    keyf.write_text(json.dumps(key, indent=1, default=J._py))
    return res


def main(argv=None):
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    ap = argparse.ArgumentParser(prog="python -m djai.lean.scratch_demo_v6")
    ap.add_argument("out", type=Path)
    ap.add_argument("playlist", type=Path)
    ap.add_argument("cache", type=Path)
    ap.add_argument("--pairs", nargs="*")
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args(argv)
    run(a.out, a.playlist, a.cache, a.pairs, a.seed)


if __name__ == "__main__":
    main()
