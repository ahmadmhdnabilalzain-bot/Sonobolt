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


def stem_at(parts, t0: float, t1: float, keys=("drums",)) -> tuple[float, dict]:
    """The excerpt covering [t0, t1] (song seconds): (its offset, its stems)."""
    for off, st in parts:
        if off <= t0 and t1 <= off + len(st["drums"]) / SR:
            return off, st
    raise ValueError(f"no stem excerpt covers {t0:.1f}-{t1:.1f} s")


def sung(parts) -> list[tuple[float, float]]:
    iv = []
    for off, st in parts:
        iv += [(a + off, b + off) for a, b in C.vocal_intervals(st["vocals"])]
    return sorted(iv)


def local_grid(audio: np.ndarray, t0: float, t1: float) -> dict:
    """``fit_grid`` on [t0, t1] (song seconds): a constant-tempo grid fitted where the bridge uses the song."""
    g = fit_grid(audio[int(t0 * SR):int(t1 * SR)], SR, seconds=t1 - t0)
    g["downbeat"] += t0
    return g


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


def pick_landing(g: dict, iv) -> dict:
    """B's landing: the first downbeat where B sings; a first onset in the beat before a downbeat (a pickup) lands on that
    downbeat, any other onset on the downbeat before it."""
    beat = g["period"]
    first = next(a for a, b in iv if b - a >= 0.5)
    bar = 4 * beat
    k = np.floor((first - g["downbeat"]) / bar)
    d = g["downbeat"] + k * bar
    if first - d >= 3 * beat:                   # a pickup on beat 4
        d += bar
    return dict(landing=round(float(d), 4), first_vocal=round(float(first), 3), pickup=bool(first < d))


def _mp3(out: Path, name: str, audio: np.ndarray) -> None:
    with tempfile.TemporaryDirectory() as d:
        wav = Path(d) / "x.wav"
        save_wav(wav, np.asarray(audio, np.float32))
        encode_mp3(wav, out / f"{name}.mp3", "192k")


def judge_bridge(br: BB.Bridge, a_audio, b_audio, b_vocal_song: float) -> dict:
    p, tm = br.plan, br.plan.tmap
    g = br.gains["master"]
    parts = {k: v * g for k, v in br.parts.items()}
    voices = {k: v * g for k, v in br.voices.items()}
    refs = dict(a=BB.place(a_audio, p.a_offset, p.n) * br.gains["a"] * g, b=BB.place(b_audio, p.b_offset, p.n) * br.gains["b"] * g)
    u_land = (p.layin_bars + p.bridge_bars) * BB.BPB
    planned = sorted({(round(h.t, 5), h.voice) for h in br.hits if h.t <= p.t_land + 0.01})
    ctx = BJ.Context(a_bpm=p.a_bpm, b_bpm=p.b_bpm, t_layin=float(tm.time_of(0)), t_bar0=p.t_bar0,
                     t_ride_end=float(tm.time_of(p.ride_start_beat + p.ride_beats)), t_b_in=p.t_b_in, t_land=p.t_land,
                     planned=planned, grid16=list(tm.time_of(np.arange(0, u_land + 0.01, 0.25))),
                     beat_times=list(tm.time_of(np.arange(0, u_land + 1))), b_vocal_onset=b_vocal_song - p.b_offset,
                     playback_ratio=br.report["playback_ratio"],
                     stroke_speeds=br.scratch.stroke_speeds if br.scratch else None,
                     scratch_onsets=br.scratch.onsets if br.scratch else None)
    return BJ.judge(br.audio.astype(np.float64), parts, voices, refs, ctx, strict=True)


def render_pair(out: Path, inputs: Path, cache: Path, name: str, spec: dict) -> dict:
    priv = out / "private" / name
    priv.mkdir(parents=True, exist_ok=True)
    a_audio = load(inputs / f"{spec['a']}.mp3").astype(np.float64)
    b_audio = load(inputs / f"{spec['b']}.mp3").astype(np.float64)
    ast, bst = load_stems(cache, spec["a_stems"]), load_stems(cache, spec["b_stems"])
    a_lo = min(o for o, _ in ast)
    a_hi = max(o + len(s["drums"]) / SR for o, s in ast)
    ga = local_grid(a_audio, max(0.0, spec["a_exit_est"] - 40.0), spec["a_exit_est"] + 10.0)
    gb = local_grid(b_audio, 0.0, 90.0)
    a_iv, b_iv = sung(ast), sung(bst)
    off0, st0 = stem_at(ast, spec["a_exit_est"] - 12.0, spec["a_exit_est"])
    d_a, ga["snap"] = BB.snap_grid(ga["bpm"], ga["downbeat"] - off0, st0["drums"])
    ga["downbeat"] = d_a + off0
    off1, st1 = stem_at(bst, 1.0, 20.0)
    d_b, gb["snap"] = BB.snap_grid(gb["bpm"], gb["downbeat"] - off1, st1["drums"])
    gb["downbeat"] = d_b + off1
    ex = pick_exit(ga, [(x, y) for x, y in a_iv if a_lo <= x <= a_hi], spec["a_exit_est"])
    t_exit = ex["chosen"]
    ld = pick_landing(gb, b_iv)
    # kits: A from its chorus's last bars, B from the bars after its landing (else its intro)
    bar_a, bar_b = 4 * ga["period"], 4 * gb["period"]
    off, st = stem_at(ast, t_exit - 4 * bar_a, t_exit)
    kit_a = BB.kit_from_stem(st["drums"], ga["bpm"], ga["downbeat"] - off, "A", span=(t_exit - 4 * bar_a - off, t_exit - off))
    b_end = max(o + len(s["drums"]) / SR for o, s in bst)
    k0 = ld["landing"]
    k1 = min(b_end - 0.5, k0 + 8 * bar_b)
    if k1 - k0 < 2 * bar_b:
        k0, k1 = max(0.0, k1 - 8 * bar_b), k1
    off_b, st_b = stem_at(bst, k0, k1)
    kit_b = BB.kit_from_stem(st_b["drums"], gb["bpm"], gb["downbeat"] - off_b, "B", span=(k0 - off_b, k1 - off_b))
    BB.complete(kit_a, kit_b)
    BB.complete(kit_b, kit_a)
    # A's last beat, vocal + melody stems (no drums: L03 "only loop a sonically empty section")
    beat_a = ga["period"]
    i0 = int((t_exit - beat_a - off) * SR)
    last = (st["vocals"] + st["melody"])[i0:i0 + int(1.25 * beat_a * SR)]
    plan = BB.plan_bridge(ga["bpm"], t_exit, gb["bpm"], ld["landing"])
    results, rows = {}, {}
    variants = [("bridge", True), ("bridge_noscratch", False)]
    for vname, with_scratch in variants:
        br = BB.render_bridge(a_audio, last, kit_a, b_audio, kit_b, plan, kit_b.hits.get("kick") if with_scratch else None)
        res = judge_bridge(br, a_audio, b_audio, ld["first_vocal"])
        meta = dict(pair=name, variant=vname, A=dict(file=spec["a"], grid=ga, exit=ex), B=dict(file=spec["b"], grid=gb,
                    landing=ld), report=br.report, judge=res)
        (priv / f"{vname}.json").write_text(json.dumps(J._py(meta), indent=1, default=str))
        _mp3(priv, vname, br.audio)
        rows[vname] = dict(verdict=res["verdict"], failed=res["failed_blocking"], advisory=res["failed_advisory"],
                           reasons=res["reasons"])
        print(f"{name} {vname}: {res['verdict']} failed={res['failed_blocking']} advisory={res['failed_advisory']}",
              flush=True)
        for r in res["reasons"]:
            print("   ", r[:300], flush=True)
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
    run(a.out, a.inputs, a.cache, a.pairs)


if __name__ == "__main__":
    main()
