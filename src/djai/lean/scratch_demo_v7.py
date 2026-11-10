"""Scratch v7 demos (DJAI-287): only the fast climax, on a clean kick tuned to B, at the level the owner liked.

Demo and gate work only: scratches stay OFF in customer mixes; nothing in the planner or renderer imports this.

What changed from v6 (``scratch_demo_v6``), each from the owner's v6 verdict ("better", but):
* "too long ... annoying": the scratch is only the last 3 beats before B (``scratch_layer.climax_plan``, about 1.8 s
  at 98-100 BPM; R36 allows 2.2 s). The blend, A's filter sweep and its echo-out carry the build. The scratch's own
  echo send now rings 2 beats into B (an echo-out of the scratch).
* "doesn't sound good", "feels off key": no kick from the song's stem. The engine makes a clean battle-record style kick
  (``scratch_layer.synth_kick``) whose pitch drop lands on B's tonic in the 40-65 Hz octave. The tonic comes from
  ``setplan.estimate_key`` on B's whole mix, or from B's own bass note when the key margin is under 0.05.
* level: the main clip sits at R10b 0 LU, where v6 pair1 C "felt smooth". Variants are at +2 LU (B) and -2 LU (D).

The stroke motion, human variation, space, blend and judge context are as in v6. Every clip is gated strict before it
is copied out. ``python -m djai.lean.scratch_demo_v7 OUT PLAYLIST_DIR CACHE_DIR [--pairs pair1 pair2]``.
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
from . import scratch_demo_v6 as V6
from . import scratch_gate as G
from . import scratch_layer as L
from . import scratch_transitions as X
from . import scratch_ttm as S
from .audio_io import load
from .ears import scratch_judge as J
from .setplan import estimate_key

log = logging.getLogger(__name__)

LEVELS = {"C": 0.0, "B": 2.0, "D": -2.0}      # C is the main clip (his "felt smooth" level), B louder, D quieter
CLIMAX_BEATS = 3
SENDS_INTO_B_BEATS = 2.0
A_CARVE_HZ = 350.0       # A's low end out up to 350 Hz under the 1.8 s climax (v6: 250 Hz over 2 bars): the kick's
#                          saturated harmonics live at 150-400 Hz, where A's low mids masked pair 1's opening stroke
A_LAST_BAR_DB = -6.0     # A fades 6 dB over its last bar under the climax (v6: -3); pair 1's opening stroke sat under A's
#                          beat-2 hit at -3 (R32)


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
    pick = V4.pick_bar(a, a_iv, cands, bars=1)
    bar = pick["chosen"]
    b_mix = load(playlist / spec["b"]).astype(np.float64)
    est = estimate_key(b_mix, SR)
    bk, cue = V5.first_kick_bar(b, bst)
    drop_bar = max(V6.OVERLAP_BARS, cue["bar"])
    b_drop, snap = V6.drop_on_kick(b, drop_bar, bst)
    target = L.kick_target(est, b.audio, b_drop.bar_start(drop_bar), b_drop.bar_start(drop_bar + 4))
    kick = L.synth_kick(target["hz"], seed=seed)
    f0 = L.tail_f0(kick)
    src = S.Source(kick, f"engine-made kick tuned to {target['method']}", synthetic=True)
    decl = J.Source(kind="synth_drum", label=src.label, licence="owned", synthetic=True)
    sf.write(str(priv / "kick_source.wav"), kick.astype(np.float32), SR, subtype="FLOAT")
    pcs = C.key_scale(b_mix)["pitch_classes"]
    b_ctx = X.Song(b_drop.audio, b_drop.bpm, b_drop.bar_start(drop_bar), b_drop.label)
    rows = {}
    for letter, lu in LEVELS.items():
        name = f"v7_{letter}"

        def fn(t):
            return L.blend_scratch(a, bar, b_drop, drop_bar, src, gain_db=t, seed=seed, overlap_bars=V6.OVERLAP_BARS,
                                   beats=CLIMAX_BEATS, sends_until_beats=SENDS_INTO_B_BEATS, a_last_bar_db=A_LAST_BAR_DB,
                                   a_carve_hz=A_CARVE_HZ)
        tr, _, _, steps = V4.fit_level(fn, a, bar, b_ctx, a_iv, b_iv, pcs, decl, "kick_climax", start=-6.0, lu_target=lu)
        ctx, cinfo = V6.blend_context(tr, a, bar, b_ctx, a_iv, b_iv, pcs, decl, tr.report["stroke_speeds"])
        ctx.drop_bars = 1
        ctx.technique = "kick_climax"
        ctx.source_f0_hz, ctx.tone_targets_pc = round(f0, 3), target["targets_pc"]
        cinfo["level_fit"] = steps
        layer, dry = V4.layers(tr)
        g = 10 ** (tr.report["master_gain_db"] / 20)
        a_alone = tr.parts["a"] * g
        res = G.gate_transition(lambda: G.ScratchRender(tr.audio, layer, ctx, scratch_dry=dry, label=name, a_heard=a_alone),
                                lambda: V4.plain(tr), transition_label=f"{pair}_{name}", strict=True)
        jc = V4.judge_context_json(ctx)
        jc.update(percussive=True, drop=True, drop_bars=1, stroke_speeds=ctx.stroke_speeds, vocal=ctx.vocal,
                  source=dict(kind=decl.kind, label=decl.label, song=None, licence=decl.licence, synthetic=True))
        meta = dict(pair=pair, A=dict(**a_info, final_bar_index=bar, final_bar_start_in_clip_s=round(tr.tb - a.bar(), 4)),
                    B=dict(**b_info, drop_bar=drop_bar, drop_bar_in_clip_s=round(tr.tb, 4), drop_snap=snap),
                    judge_context=jc, context_info=cinfo, key=est, kick=dict(target=target, f0_hz=round(f0, 3)),
                    target_lu=lu, bar_pick=pick, a_stem=f"{name}_a.wav")
        m = V4._save(priv, name, tr, res, meta)
        sf.write(str(priv / f"{name}_a.wav"), a_alone.astype(np.float32), SR, subtype="FLOAT")
        V6.check_png(tr, priv / f"{name}_check.png", f"{pair} {name}: gate {res.verdict}")
        r = m["rules"]
        span = tr.report["scratch"]["span"]
        rows[name] = dict(verdict=m["gate"]["verdict"], failed=m["gate"]["failed_blocking"],
                          advisory=m["gate"]["failed_advisory"], target_lu=lu,
                          r10b_lu=round(r["R10b"]["measured"]["scratch_minus_music_lu"], 2), R32=r["R32"]["measured"],
                          R35=r["R35"]["measured"], R36=r["R36"]["measured"], R34=r["R34"]["measured"],
                          R31=r["R31"]["measured"], R28=r["R28"]["measured"], R29=r["R29"]["measured"],
                          clicks=r["R14"]["measured"]["new_clicks"], true_peak=round(r["R15"]["measured"]["true_peak_dbtp"], 2),
                          master_gain_db=m["report"]["master_gain_db"], scratch_s=round(tr.tb - span[0], 3))
        log.info(f"{pair} {name} {rows[name]['verdict']} failed={rows[name]['failed']} advisory={rows[name]['advisory']} "
              f"R10b={rows[name]['r10b_lu']} R32={r['R32']['measured']} R35={r['R35']['measured']} "
              f"R36={r['R36']['measured']}")
        if m["gate"]["verdict"] == "PASS":
            shutil.copy(priv / f"{name}.mp3", out / f"{pair}_{name}.mp3")
        if letter == "C":
            rows[name]["solo_lufs"] = V6.solo_mp3(out, f"{pair}_v7_scratch_solo", layer, span)
    summary = dict(pair=pair, A=a_info, B=b_info, bar=bar, drop_bar=drop_bar, key=est, kick_target=target,
                   kick_f0_hz=f0, clips=rows)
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
    ap = argparse.ArgumentParser(prog="python -m djai.lean.scratch_demo_v7")
    ap.add_argument("out", type=Path)
    ap.add_argument("playlist", type=Path)
    ap.add_argument("cache", type=Path)
    ap.add_argument("--pairs", nargs="*")
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args(argv)
    run(a.out, a.playlist, a.cache, a.pairs, a.seed)


if __name__ == "__main__":
    main()
