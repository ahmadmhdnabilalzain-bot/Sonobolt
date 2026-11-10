"""Scratch v5 demos: the kick scratch drop (DJAI-282), judged strict, as a blind level ladder.

Demo and gate work only: scratches stay OFF in customer mixes; nothing in the planner or renderer imports this.

Per song pair (A into B, A time-stretched to B's tempo, grids on the songs' own hits as in v4):
* B's first-beat kick isolated from B's drums stem (``scratch_kick.isolate_first_kick``);
* A's final bar chosen with no singing of A in its last two bars (the engine's vocal stem, ``scratch_context``);
* ``kick_drop`` with stabs (the ladder), and once at the middle level with babies and with B's FULL audio at its first
  beat instead of the kick (the comparison the owner's research asked for, labelled as such);
* each render fitted to an R10b level (K-weighted scratch minus music, LU), gated strict with every input including A
  alone (R30), and kept only on PASS; files for the owner are named by step letter, the key is private.

``python -m djai.lean.scratch_demo_v5 OUT PLAYLIST_DIR CACHE_DIR``. Nobody has listened to any of it.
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
from . import scratch_gate as G
from . import scratch_kick as K
from . import scratch_transitions as X
from . import scratch_ttm as S
from .audio_io import load
from .ears import scratch_judge as J

log = logging.getLogger(__name__)

LADDER_LU = (-7.0, -9.0, -11.0, -13.0, -14.9)   # A..E in 2 LU steps inside the judge's R10b window (-15..-6.5 LU):
#                                                  only files the strict gate passes reach the owner
MIDDLE = 2
PAIRS = {
    "pair1": dict(a="song23.mp3", b="song18.mp3",
                  a_stems=[(10.0, "A_song23_10-82.npz")], b_stems=[(0.0, "B_song18_0-22.npz")]),
    "pair2": dict(a="song18.mp3", b="song23.mp3",
                  a_stems=[(0.0, "B_song18_0-22.npz"), (22.0, "A_song18_22-90.npz")],
                  b_stems=[(0.0, "B_song23_0-14.npz"), (10.0, "A_song23_10-82.npz")]),
}


def load_stems(cache: Path, parts) -> list[tuple[float, dict]]:
    out = []
    for off, name in parts:
        d = np.load(cache / name)
        out.append((off, {k: d[k].astype(np.float64) for k in ("drums", "vocals", "melody")}))
    return out


def sung(parts) -> list[tuple[float, float]]:
    iv = []
    for off, st in parts:
        iv += [(a + off, b + off) for a, b in C.vocal_intervals(st["vocals"])]
    return sorted(iv)


def covered(parts) -> tuple[float, float]:
    return min(o for o, _ in parts), max(o + len(st["vocals"]) / SR for o, st in parts)


def drums_at(parts, t: float) -> tuple[float, np.ndarray]:
    for off, st in parts:
        if off <= t - 0.1 and t + 0.5 <= off + len(st["drums"]) / SR:
            return off, st["drums"]
    raise ValueError(f"no drums stem covers {t:.2f} s")


def first_kick_bar(b, parts, max_bars: int = 8, window_ms: float = 40.0):
    """B's cue point: its first downbeat that carries a kick (the stem's 30-150 Hz onsets). A song whose first bars have
    no kick (playlist #23 opens with percussion only; its first kick on a downbeat is bar 2) is cued, and dropped, from
    that bar, as a DJ sets the cue on the first kick."""
    ons = []
    for off, st in parts:
        ons += [t + off for t in K.kick_onsets(st["drums"])]
    for k in range(max_bars):
        t = b.bar_start(k)
        near = [o for o in ons if abs(o - t) <= window_ms / 1000.0]
        if near:
            o = min(near, key=lambda v: abs(v - t))
            if k == 0:
                return b, dict(bar=0, note="B's first beat carries a kick")
            return X.Song(b.audio, b.bpm, o, b.label), dict(bar=k, downbeat_s=round(o, 4), note=(
                f"B's first {k} bar(s) have no kick on the downbeat; cue and drop from bar {k}"))
    raise ValueError("no kick on any of B's first downbeats")


def drop_context(tr, a, bar, b, a_iv, b_iv, pcs, decl, technique):
    ctx, info = V4.clip_context(tr, a, bar, b, a_iv, b_iv, pcs, decl, technique)
    ctx.percussive, ctx.drop, ctx.drop_bars = True, True, 2
    return ctx, info


def gate(tr, ctx, label):
    layer, dry = V4.layers(tr)
    a_alone = tr.parts["a"] * 10 ** (tr.report["master_gain_db"] / 20)
    return G.gate_transition(lambda: G.ScratchRender(tr.audio, layer, ctx, scratch_dry=dry, label=label, a_heard=a_alone),
                             lambda: V4.plain(tr), transition_label=label, strict=True)


def render_pair(out: Path, playlist: Path, cache: Path, pair: str, spec: dict) -> dict:
    priv = out / "private" / pair
    priv.mkdir(parents=True, exist_ok=True)
    b3, b_info = V3.real_song(playlist / spec["b"], "song B")
    b, b_info["phase"] = V4.snap_downbeat(b3)
    a3, a_info = V3.real_song(playlist / spec["a"], "song A", stretch_to=b.bpm)
    a, a_info["phase"] = V4.phase_aligned(a3)
    tempo = a_info.get("stretched_by", 1.0)
    ast, bst = load_stems(cache, spec["a_stems"]), load_stems(cache, spec["b_stems"])
    a_iv_raw, b_iv = sung(ast), sung(bst)
    a_iv = [(x / tempo, y / tempo) for x, y in a_iv_raw]
    lo, hi = covered(ast)
    cands = [k for k in range(4, 80) if a.bar_start(k - 2) >= lo / tempo and a.bar_start(k + 1) <= hi / tempo]
    pick = V4.pick_bar(a, a_iv, cands, bars=2)
    bar = pick["chosen"]
    key = C.key_scale(load(playlist / spec["b"]).astype(np.float64))
    b, cue = first_kick_bar(b, bst)
    off, drums = drums_at(bst, b.downbeat)
    kick, kinfo = K.isolate_first_kick(drums, b.downbeat - off)
    kinfo["cue"] = cue
    kick_src = K.kick_source(kick, "song B's first-beat kick (drums stem)")
    full_src = S.from_slice(b.audio, b.downbeat, len(kick) / SR, "song B's full audio at its first beat (as long as the kick)")
    decl_kick = J.Source(kind="song_stem", label="song B's first-beat kick, isolated from B's drums stem", song="B")
    decl_full = J.Source(kind="song_stem", label="song B's full audio at its first beat", song="B")
    sf.write(str(priv / "kick_source.wav"), kick.astype(np.float32), SR, subtype="FLOAT")
    jobs = [(f"kick_stabs_{L}", "stabs", kick_src, decl_kick, lu) for L, lu in zip("ABCDE", LADDER_LU)]
    jobs += [("kick_babies", "babies", kick_src, decl_kick, LADDER_LU[MIDDLE]),
             ("fullaudio_stabs_comparison", "stabs", full_src, decl_full, LADDER_LU[MIDDLE])]
    rows = {}
    for name, pattern, src, decl, lu in jobs:
        def fn(t, pattern=pattern, src=src):
            return K.kick_drop(a, bar, b, src, pattern=pattern, gain_db=t)
        tr, ctx, cinfo, steps = V4.fit_level(fn, a, bar, b, a_iv, b_iv, key["pitch_classes"], decl, f"drop_{pattern}",
                                             start=-12.0, lu_target=lu)
        ctx, cinfo = drop_context(tr, a, bar, b, a_iv, b_iv, key["pitch_classes"], decl, f"drop_{pattern}")
        cinfo["level_fit"] = steps
        res = gate(tr, ctx, f"{pair}_{name}")
        meta = dict(pair=pair, A=dict(**a_info, final_bar_index=bar, final_bar_start_in_clip_s=round(tr.tb - a.bar(), 4)),
                    B=dict(**b_info, first_downbeat_in_clip_s=round(tr.tb, 4)), judge_context=V4.judge_context_json(ctx),
                    context_info=cinfo, kick=kinfo, key=key, target_lu=lu, pattern=pattern, bar_pick=pick)
        meta["judge_context"].update(percussive=True, drop=True, drop_bars=2)
        meta["a_stem"] = f"{name}_a.wav"
        m = V4._save(priv, name, tr, res, meta)
        layer, _ = V4.layers(tr)
        sf.write(str(priv / f"{name}_a.wav"), (tr.parts["a"] * 10 ** (tr.report["master_gain_db"] / 20)).astype(np.float32),
                 SR, subtype="FLOAT")
        rows[name] = dict(verdict=m["gate"]["verdict"], failed=m["gate"]["failed_blocking"],
                          advisory=m["gate"]["failed_advisory"], target_lu=lu,
                          r10b_lu=round(m["rules"]["R10b"]["measured"]["scratch_minus_music_lu"], 2),
                          R28=m["rules"]["R28"]["measured"], R29=m["rules"]["R29"]["measured"],
                          R30=m["rules"]["R30"]["measured"], R31=m["rules"]["R31"]["measured"],
                          clicks=m["rules"]["R14"]["measured"]["new_clicks"],
                          true_peak=round(m["rules"]["R15"]["measured"]["true_peak_dbtp"], 2),
                          master_gain_db=m["report"]["master_gain_db"], R17=m["rules"]["R17"]["measured"])
        log.info(f"{pair} {name:28s} {rows[name]['verdict']} failed={rows[name]['failed']} advisory={rows[name]['advisory']}",)
        if m["gate"]["verdict"] == "PASS":
            shutil.copy(priv / f"{name}.mp3", out / f"{pair}_{name}.mp3")
            if name == f"kick_stabs_{'ABCDE'[MIDDLE]}":
                V3._write_mp3(out, f"{pair}_kick_stabs_solo", layer)
    summary = dict(pair=pair, A=a_info, B=b_info, bar=bar, bar_pick=pick, key=key, kick=kinfo, a_sung_raw=a_iv_raw,
                   b_sung=b_iv, clips=rows)
    (priv / "summary.json").write_text(json.dumps(summary, indent=1, default=J._py))
    return summary


def run(out: Path, playlist: Path, cache: Path, pairs=None) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    res = {p: render_pair(out, playlist, cache, p, PAIRS[p]) for p in (pairs or PAIRS)}
    keyf = out / "private" / "KEY.json"
    key = json.loads(keyf.read_text()) if keyf.exists() else {}
    key.update({p: {n: dict(target_lu=r["target_lu"], r10b_lu=r["r10b_lu"], verdict=r["verdict"], failed=r["failed"],
                            delivered=r["verdict"] == "PASS") for n, r in s["clips"].items()} for p, s in res.items()})
    keyf.write_text(json.dumps(key, indent=1, default=J._py))
    return res


def main(argv=None):
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    ap = argparse.ArgumentParser(prog="python -m djai.lean.scratch_demo_v5")
    ap.add_argument("out", type=Path)
    ap.add_argument("playlist", type=Path)
    ap.add_argument("cache", type=Path)
    ap.add_argument("--pairs", nargs="*")
    a = ap.parse_args(argv)
    run(a.out, a.playlist, a.cache, a.pairs)


if __name__ == "__main__":
    main()
