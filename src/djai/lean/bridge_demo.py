"""Bridge beat v1 demos (DJAI-285): two playlist pairs, one ~15 BPM and one ~30 BPM apart, bridged by a beat built from
their own drum hits, judged strict before anything reaches the owner.

Demo and gate work only: nothing in the planner or renderer imports this.

Per pair: A's chorus end is the downbeat near the given estimate (a bar-loudness plateau's end, DESIGN.md) where A's
vocal stem stops singing; B's landing is the downbeat where B's vocal stem first sings (a pickup within the beat before a
downbeat lands on that downbeat). Kits from each song's drums stem (the engine's BS-Roformer 4-stem, CPU, excerpts
cached as .npz). Three renders per pair: the bridge with scratches, the same bridge without scratches (to hear what the
scratches add), and the beat alone (to hear the ride). Only renders the strict judge passes are copied to the owner's
folder; everything else stays under ``private/``.

``python -m djai.lean.bridge_demo OUT INPUTS CACHE``. Nobody has listened to any of it.
"""
from __future__ import annotations

import argparse
import json
import logging
import tempfile
from pathlib import Path

import numpy as np

from . import SAMPLE_RATE as SR
from . import bridge_beat as BB
from . import scratch_context as C
from .audio_io import encode_mp3, load, save_wav
from .ears import bridge_judge as BJ
from .ears import scratch_judge as J
from .scratch_demo_v3 import fit_grid

log = logging.getLogger(__name__)

PAIRS = {
    "pair1_15bpm": dict(a="song23", b="song12", a_exit_est=111.3,
                        a_stems=[(98.0, "song23_98-126.npz")], b_stems=[(0.0, "song12_0-40.npz")]),
    "pair2_31bpm": dict(a="song22", b="song18", a_exit_est=156.6,
                        a_stems=[(142.0, "song22_142-170.npz")],
                        b_stems=[(0.0, "B_song18_0-22.npz"), (22.0, "A_song18_22-90.npz")]),
}


def load_stems(cache: Path, parts) -> list[tuple[float, dict]]:
    out = []
    for off, name in parts:
        d = np.load(cache / name)
        out.append((off, {k: d[k].astype(np.float64) for k in ("drums", "vocals", "melody")}))
    return out


def stem_at(parts, t0: float, t1: float) -> tuple[float, dict, float, float]:
    """The excerpt covering most of [t0, t1] (song seconds): (its offset, its stems, the covered t0, t1)."""
    best = None
    for off, st in parts:
        a, b = max(t0, off), min(t1, off + len(st["drums"]) / SR)
        if b > a and (best is None or b - a > best[0]):
            best = (b - a, off, st, a, b)
    if best is None:
        raise ValueError(f"no stem excerpt covers {t0:.1f}-{t1:.1f} s")
    return best[1], best[2], best[3], best[4]


def sung(parts) -> list[tuple[float, float]]:
    iv = []
    for off, st in parts:
        iv += [(a + off, b + off) for a, b in C.vocal_intervals(st["vocals"])]
    return sorted(iv)


def downbeats(g: dict, t0: float, t1: float) -> np.ndarray:
    bar = 4 * g["period"]
    k0 = int(np.floor((t0 - g["downbeat"]) / bar))
    k1 = int(np.ceil((t1 - g["downbeat"]) / bar))
    return np.array([g["downbeat"] + k * bar for k in range(k0, k1 + 1)])


def pick_exit(g: dict, iv, est: float) -> dict:
    """A's chorus end: of the downbeats within 2 bars of ``est``, the one with the most singing in the 2 bars before it
    and the least in the beat after it (the end of a sung phrase into a gap, L01 "the gap after the chorus")."""
    beat = g["period"]
    rows = []
    for d in downbeats(g, est - 8 * beat, est + 8 * beat):
        before = C.sung_share(iv, d - 8 * beat, d)
        after = C.sung_share(iv, d, d + beat)
        rows.append(dict(t=round(float(d), 4), sung_before=round(before, 2), sung_after=round(after, 2),
                         score=round(before - 2 * after, 3)))
    best = max(rows, key=lambda r: r["score"])
    return dict(chosen=best["t"], candidates=rows)


def pick_landing(g: dict, parts) -> dict:
    """B's landing: the first downbeat of B's LEAD vocal: 50 ms frames within 6 dB of the vocal stem's 95th percentile
    for at least 1 s (the engine's activity rule at -15 dB also counts quiet intro ad-libs and stem bleed: song 18 hums
    under its intro at -37 dB from 6 s, its verse starts at -27 dB at 18 s). An entry in the second half of a bar (a
    pickup: song 12 starts its line 2.2 beats into a bar) lands on the next downbeat, any other on the downbeat before
    it."""
    iv = []
    for off, st in parts:
        iv += [(a + off, b + off) for a, b in C.vocal_intervals(st["vocals"], rel_db=-6.0) if b - a >= 1.0]
    iv.sort()
    beat = g["period"]
    first = iv[0][0]
    bar = 4 * beat
    k = np.floor((first - g["downbeat"]) / bar)
    d = g["downbeat"] + k * bar
    if first - d >= 2 * beat:                   # a pickup in the bar's second half lands on the next downbeat
        d += bar
    return dict(landing=round(float(d), 4), first_vocal=round(float(first), 3), pickup=bool(first < d),
                rule="lead vocal: within 6 dB of the stem's 95th percentile for >= 1 s")


def _mp3(out: Path, name: str, audio: np.ndarray) -> None:
    with tempfile.TemporaryDirectory() as d:
        wav = Path(d) / "x.wav"
        save_wav(wav, np.asarray(audio, np.float32))
        encode_mp3(wav, out / f"{name}.mp3", "192k")


def judge_bridge(br: BB.Bridge, a_audio, b_audio, b_vocal_song: float, a_drums=None, b_drums=None) -> dict:
    p, tm = br.plan, br.plan.tmap
    g = br.gains["master"]
    parts = {k: v * g for k, v in br.parts.items()}
    voices = {k: v * g for k, v in br.voices.items()}
    refs = dict(a=BB.place(a_audio, p.a_offset, p.n) * br.gains["a"] * g, b=BB.place(b_audio, p.b_offset, p.n) * br.gains["b"] * g)
    for k, parts_, off_ in (("a_drums", a_drums, p.a_offset), ("b_drums", b_drums, p.b_offset)):
        if parts_:
            refs[k] = sum(BB.place(st["drums"], off_ - o, p.n) for o, st in parts_)
    if "b_drums" in refs:
        refs["b_drums_heard"] = BB.low_cut_until(refs["b_drums"], p.t_land)     # B's lows are held back until the 1
    u_land = (p.layin_bars + p.bridge_bars) * BB.BPB
    planned = sorted({(round(h.attack, 5), h.voice, round(h.t, 5)) for h in br.hits if h.t <= p.t_land + 0.01})
    ctx = BJ.Context(a_bpm=p.a_bpm, b_bpm=p.b_bpm, t_layin=float(tm.time_of(0)), t_bar0=p.t_bar0,
                     t_ride_end=float(tm.time_of(p.ride_start_beat + p.ride_beats)), t_b_in=p.t_b_in, t_land=p.t_land,
                     planned=planned, grid16=list(tm.time_of(np.arange(0, u_land + 4.01, 0.25))),
                     hit_times_all=sorted(h.attack for h in br.hits),
                     beat_times=list(tm.time_of(np.arange(0, u_land + 1))), b_vocal_onset=b_vocal_song - p.b_offset,
                     playback_ratio=br.report["playback_ratio"],
                     stroke_speeds=br.scratch.stroke_speeds if br.scratch else None,
                     scratch_onsets=br.scratch.onsets if br.scratch else None)
    return BJ.judge(br.audio.astype(np.float64), parts, voices, refs, ctx, strict=True)


def prepare_pair(inputs: Path, cache: Path, spec: dict) -> dict:
    """Everything the render needs for one pair: songs, grids, A's exit, B's landing, both kits, A's last beat, the plan."""
    a_audio = load(inputs / f"{spec['a']}.mp3").astype(np.float64)
    b_audio = load(inputs / f"{spec['b']}.mp3").astype(np.float64)
    ast, bst = load_stems(cache, spec["a_stems"]), load_stems(cache, spec["b_stems"])
    a_lo = min(o for o, _ in ast)
    a_hi = max(o + len(s["drums"]) / SR for o, s in ast)
    ga = fit_grid(a_audio, SR, 150.0)
    gb = fit_grid(b_audio, SR, 90.0)
    a_iv = sung(ast)
    for g, parts, t in ((ga, ast, spec["a_exit_est"]), (gb, bst, 20.0)):
        off_, st_, _, _ = stem_at(parts, t - 20.0, t)
        bpm_, d_, g["refine"] = BB.refine_grid(g["bpm"], g["downbeat"] - off_, st_["drums"])
        d_, g["backbeat"] = BB.backbeat_phase(bpm_, d_, st_["drums"])
        g.update(bpm=bpm_, period=60.0 / bpm_, downbeat=d_ + off_)
    ex = pick_exit(ga, [(x, y) for x, y in a_iv if a_lo <= x <= a_hi], spec["a_exit_est"])
    t_exit = ex["chosen"]
    ld = pick_landing(gb, bst)
    # kits: A from its chorus's last bars, B from the bars after its landing (else its intro)
    bar_a, bar_b = 4 * ga["period"], 4 * gb["period"]
    off, st, s0, s1 = stem_at(ast, t_exit - 4 * bar_a, t_exit)
    kit_a = BB.kit_from_stem(st["drums"], ga["bpm"], ga["downbeat"] - off, "A", span=(s0 - off, s1 - off))
    b_end = max(o + len(s["drums"]) / SR for o, s in bst)
    k0 = ld["landing"]
    k1 = min(b_end - 0.5, k0 + 8 * bar_b)
    if k1 - k0 < 2 * bar_b:
        k0, k1 = max(0.0, k1 - 8 * bar_b), k1
    off_b, st_b, k0, k1 = stem_at(bst, k0, k1)
    kit_b = BB.kit_from_stem(st_b["drums"], gb["bpm"], gb["downbeat"] - off_b, "B", span=(k0 - off_b, k1 - off_b))
    BB.complete(kit_a, kit_b)
    BB.complete(kit_b, kit_a)
    # A's last beat, vocal + melody stems (no drums: L03 "only loop a sonically empty section")
    beat_a = ga["period"]
    i0 = int((t_exit - beat_a - off) * SR)
    last = (st["vocals"] + st["melody"])[i0:i0 + int(1.25 * beat_a * SR)]
    plan = BB.plan_bridge(ga["bpm"], t_exit, gb["bpm"], ld["landing"])
    # the scratch's source: B's kick on its landing downbeat (DJAI-282), cut longer than the beat's one-shot (0.35 s):
    # a 16th stroke at 2x peak runs through ~0.16 s of record, and the 0.19 s cut ran out mid-stroke (pushes peaked at 1.2x)
    from .scratch_kick import isolate_first_kick
    try:
        off_k, st_k, _, _ = stem_at(bst, ld["landing"] - 0.5, ld["landing"] + 0.5)
        b_kick, b_kick_info = isolate_first_kick(st_k["drums"], ld["landing"] - off_k, length_s=0.35)
    except ValueError as e:
        # B has no kick there (song 12's intro and verse: none in its drums stem): A's kick, cut the same way, from A's
        # last bar (DJAI-282 allows "an identical one"; it is labelled as A's)
        try:
            b_kick, b_kick_info = isolate_first_kick(st["drums"], t_exit - bar_a - off, length_s=0.35)
            b_kick_info = dict(b_kick_info, source="A's kick (B has no kick near its landing)", b_error=str(e))
        except ValueError as e2:
            b_kick, b_kick_info = None, dict(source=None, error=f"{e}; {e2}")
    from .ears.bridge_judge import voice_attacks
    b_attacks = {v: np.array(sorted(t + o for o, s_ in bst for t in voice_attacks(s_["drums"], v, floor_rel_db=-30.0)))
                 for v in ("kick", "snare", "hat")}
    return dict(b_attacks=b_attacks, b_kick=b_kick, b_kick_info=b_kick_info, a_drums=st["drums"], a_drums_off=off, a_audio=a_audio, b_audio=b_audio, ga=ga, gb=gb, ex=ex, t_exit=t_exit, ld=ld, kit_a=kit_a, kit_b=kit_b,
                last=last, plan=plan, a_stems=ast, b_stems=bst)


def render_pair(out: Path, inputs: Path, cache: Path, name: str, spec: dict) -> dict:
    priv = out / "private" / name
    priv.mkdir(parents=True, exist_ok=True)
    for old in out.glob(f"{name}_*.mp3"):          # only what THIS run's gate passes stays in the owner's folder
        old.unlink()
    P = prepare_pair(inputs, cache, spec)
    a_audio, b_audio, ga, gb, ex, t_exit, ld = (P[k] for k in ("a_audio", "b_audio", "ga", "gb", "ex", "t_exit", "ld"))
    kit_a, kit_b, last, plan = P["kit_a"], P["kit_b"], P["last"], P["plan"]
    results, rows = {}, {}
    variants = [("bridge", True), ("bridge_noscratch", False)]
    for vname, with_scratch in variants:
        br = BB.render_bridge(a_audio, last, kit_a, b_audio, kit_b, plan, P["b_kick"] if with_scratch else None,
                              a_drums=(P["a_drums_off"], P["a_drums"]), b_vocal_s=ld["first_vocal"],
                              b_attacks=P["b_attacks"])
        res = judge_bridge(br, a_audio, b_audio, ld["first_vocal"], P["a_stems"], P["b_stems"])
        meta = dict(pair=name, variant=vname, scratch_source=P["b_kick_info"], A=dict(file=spec["a"], grid=ga, exit=ex), B=dict(file=spec["b"], grid=gb,
                    landing=ld), report=br.report, judge=res)
        (priv / f"{vname}.json").write_text(json.dumps(J._py(meta), indent=1, default=str))
        _mp3(priv, vname, br.audio)
        rows[vname] = dict(verdict=res["verdict"], failed=res["failed_blocking"], advisory=res["failed_advisory"],
                           reasons=res["reasons"])
        log.info("%s %s: %s failed=%s advisory=%s", name, vname, res["verdict"], res["failed_blocking"],
                 res["failed_advisory"])
        for r in res["reasons"]:
            log.info("    %s", r[:300])
        results[vname] = br
    # the beat alone (with A's echo tail): what the ride sounds like; not a transition, so not gated
    br = results["bridge_noscratch"]
    solo = (br.parts["beat"] + br.parts["a_fx"]) * br.gains["master"]
    _mp3(priv, "beat_alone", solo)
    for vname in ("bridge", "bridge_noscratch"):
        if rows[vname]["verdict"] == "PASS":
            import shutil
            shutil.copy(priv / f"{vname}.mp3", out / f"{name}_{vname}.mp3")
    if rows["bridge"]["verdict"] == "PASS" and rows["bridge_noscratch"]["verdict"] == "PASS":
        import shutil
        shutil.copy(priv / "beat_alone.mp3", out / f"{name}_beat_alone.mp3")
    summary = dict(pair=name, a=spec["a"], b=spec["b"], a_bpm=ga["bpm"], b_bpm=gb["bpm"], plan=dict(
        method=plan.method, ride=plan.ride, t_bar0=plan.t_bar0, t_land=plan.t_land, a_exit_song_s=t_exit,
        b_landing_song_s=ld["landing"]), kits=dict(A=kit_a.report, B=kit_b.report, A_pattern=kit_a.pattern,
                                                   B_pattern=kit_b.pattern), clips=rows)
    (priv / "summary.json").write_text(json.dumps(J._py(summary), indent=1, default=str))
    return summary


def run(out: Path, inputs: Path, cache: Path, pairs=None) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    return {p: render_pair(out, inputs, cache, p, PAIRS[p]) for p in (pairs or PAIRS)}


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m djai.lean.bridge_demo")
    ap.add_argument("out", type=Path)
    ap.add_argument("inputs", type=Path)
    ap.add_argument("cache", type=Path)
    ap.add_argument("--pairs", nargs="*")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    run(a.out, a.inputs, a.cache, a.pairs)


if __name__ == "__main__":
    main()
