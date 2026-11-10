"""Scratch v8 demo (DJAI-294): one pair, the main clip and the scratch alone, gated strict with the reference rules
(R37-R45) and the learned ear (R46), and the comparison table with the references.

Demo and gate work only: scratches stay OFF in customer mixes. Nobody has listened to the result.
``python -m djai.lean.scratch_demo_v8 OUT PLAYLIST_DIR CACHE_DIR PANNS_DIR [--pair pair1]``.
"""
from __future__ import annotations

import argparse
import json
import logging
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
from . import scratch_transitions as X
from . import scratch_ttm as S
from . import scratch_v8 as V8
from .audio_io import load
from .ears import scratch_judge as J
from .ears.scratch_ear import ScratchEar

log = logging.getLogger(__name__)


def b_hit(bst, b: X.Song) -> tuple[np.ndarray, dict, J.Source]:
    """B's source: its first passing vocal hit from its stems (each excerpt from 0.2 s in, so no word cut by an
    excerpt's start), else its snare/clap."""
    for off, st in bst:
        hit, info = V8.pick_vocal_hit(st["vocals"], st["drums"], t_from=0.2 if off > 0 else 0.0)
        if hit is not None:
            info["hit"]["song_time_s"] = round(off + info["hit"]["t"], 3)
            return hit, info, J.Source(kind="song_stem", label=f"song B's sung word at {info['hit']['song_time_s']} s "
                                                             "(vocal stem)", song="B")
    off, st = bst[0]
    hit, info = V8.pick_snare_hit(st["drums"], t_from=max(0.0, b.downbeat - off))
    return hit, info, J.Source(kind="song_stem", label="song B's snare/clap (drums stem)", song="B")


def render(out: Path, playlist: Path, cache: Path, panns: Path, pair: str = "pair1", seed: int = 1) -> dict:
    priv = out / "private"
    priv.mkdir(parents=True, exist_ok=True)
    spec = V5.PAIRS[pair]
    b3, b_info = V3.real_song(playlist / spec["b"], "song B")
    b, b_info["phase"] = V4.snap_downbeat(b3)
    a3, a_info = V3.real_song(playlist / spec["a"], "song A", stretch_to=b.bpm)
    a, a_info["phase"] = V4.phase_aligned(a3)
    tempo = a_info.get("stretched_by", 1.0)
    ast, bst = V5.load_stems(cache, spec["a_stems"]), V5.load_stems(cache, spec["b_stems"])
    a_iv = [(x / tempo, y / tempo) for x, y in V5.sung(ast)]
    b_iv = V5.sung(bst)
    lo, hi = V5.covered(ast)
    cands = [k for k in range(6, 80) if a.bar_start(k - 3) >= lo / tempo and a.bar_start(k + 1) <= hi / tempo]
    pick = V4.pick_bar(a, a_iv, cands, bars=1)
    bar = pick["chosen"]
    pcs = C.key_scale(load(playlist / spec["b"]).astype(np.float64))["pitch_classes"]
    hit, hinfo, decl = b_hit(bst, b)
    src = S.Source(hit, decl.label, synthetic=False)
    sf.write(str(priv / "source_hit.wav"), hit.astype(np.float32), SR, subtype="FLOAT")
    ear = ScratchEar(panns)

    def fn(t):
        return V8.scratch_in(a, bar, b, src, gain_db=t, seed=seed)
    tr, _, _, steps = V4.fit_level(fn, a, bar, b, a_iv, b_iv, pcs, decl, "reference_scratch", start=-6.0,
                                   lu_target=V8.LU_TARGET)
    ctx, cinfo = V4.clip_context(tr, a, bar, b, a_iv, b_iv, pcs, decl, "reference_scratch")
    ctx.drop, ctx.drop_bars, ctx.reference_rules = True, 1, True
    ctx.stroke_speeds = [dict(t=float(x["t"]), min=float(x["min"]), peak=float(x["peak"]), dur=float(x["dur"]))
                         for x in tr.report["stroke_speeds"]]
    cinfo["level_fit"] = steps
    layer, dry = V4.layers(tr)
    g = 10 ** (tr.report["master_gain_db"] / 20)
    a_alone = tr.parts["a"] * g
    res = G.gate_transition(lambda: G.ScratchRender(tr.audio, layer, ctx, scratch_dry=dry, label="v8", a_heard=a_alone),
                            lambda: V4.plain(tr), transition_label=f"{pair}_v8", strict=True)
    if res.judgement is not None:          # the gate has no ear argument: judge once more with it (R46) for the record
        pass
    j = J.judge(tr.audio, layer, ctx, scratch_dry=dry, a_heard=a_alone, ear=ear, strict=True)
    jc = V4.judge_context_json(ctx)
    jc.update(drop=True, drop_bars=1, stroke_speeds=ctx.stroke_speeds, vocal=ctx.vocal, reference_rules=True)
    meta = dict(pair=pair, A=dict(**a_info, final_bar_index=bar, final_bar_start_in_clip_s=round(tr.tb - a.bar(), 4)),
                B=dict(**b_info), judge_context=jc, context_info=cinfo, source=hinfo, bar_pick=pick, a_stem="v8_a.wav")
    m = V4._save(priv, "v8", tr, res, meta)
    m["judge_with_ear"] = dict(verdict=j["verdict"], failed=j["failed_blocking"], advisory=j["failed_advisory"],
                               not_checked=j["not_checked"],
                               rules={r["id"]: dict(status=r["status"], measured=r["measured"]) for r in j["rules"]})
    (priv / "v8.json").write_text(json.dumps(m, indent=1, default=J._py))
    sf.write(str(priv / "v8_a.wav"), a_alone.astype(np.float32), SR, subtype="FLOAT")
    V6.check_png(_with_bpm(tr), priv / "v8_check.png", f"{pair} v8: gate {j['verdict']}")
    log.info("%s v8 gate=%s with-ear=%s failed=%s advisory=%s", pair, res.verdict, j["verdict"], j["failed_blocking"],
             j["failed_advisory"])
    if j["verdict"] == "PASS" and res.verdict == "PASS":
        shutil.copy(priv / "v8.mp3", out / f"{pair}_v8.mp3")
        V6.solo_mp3(out, f"{pair}_v8_scratch_solo", layer, tr.report["scratch"]["span"])
    return m


def _with_bpm(tr):
    tr.report.setdefault("layer", {}).setdefault("bpm", tr.report["layer"].get("bpm"))
    return tr


def main(argv=None):
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    ap = argparse.ArgumentParser(prog="python -m djai.lean.scratch_demo_v8")
    ap.add_argument("out", type=Path)
    ap.add_argument("playlist", type=Path)
    ap.add_argument("cache", type=Path)
    ap.add_argument("panns", type=Path)
    ap.add_argument("--pair", default="pair1")
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args(argv)
    render(a.out, a.playlist, a.cache, a.panns, a.pair, a.seed)


if __name__ == "__main__":
    main()
