"""Calibrate the scratch judge (src/djai/lean/ears/scratch_judge.py) on the owner's rejected demos and on reference passages.

NEGATIVES: every v1 and v2 scratch demo (all rejected by the owner, DJAI-257, DJAI-263), re-rendered at the prototype commits
(v1 e58416ae, v2 82f4cbcc) so that the scratch-only layer is known exactly. POSITIVES: scratch-over-beat passages cut from
lesson 12 (the only lesson of L11-L15 with a beat under the scratch; separated from the beat with REPET), and Bronxio's CC0
pre-scratched loops laid over a synthesized beat. Audio never enters Git (DJAI-037): every input and output lives outside.

Usage (outside Git; paths are examples):
  git worktree add --detach /tmp/v1src e58416ae ; git worktree add --detach /tmp/v2src 82f4cbcc
  python tools/qa/scratch_judge_calibrate.py export /tmp/v1src v1 OUT/neg      # run once per version
  python tools/qa/scratch_judge_calibrate.py export /tmp/v2src v2 OUT/neg
  PYTHONPATH=src python tools/qa/scratch_judge_calibrate.py run OUT --lessons DIR_WITH_L12.wav --bronxio DIR_WITH_2394xx-hq.mp3

``export`` imports the prototype code of THAT commit (its own ``src`` first on sys.path), never the judge.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

SR = 44100


# ================================================================ export (runs against an old commit's code)
def _export(src: Path, version: str, out: Path) -> None:
    sys.path.insert(0, str(src / "src"))
    from dataclasses import replace

    from djai.lean import scratch_bus as B
    from djai.lean import scratch_demo as D
    from djai.lean import scratch_transitions as X
    from djai.lean import scratch_ttm as S

    out.mkdir(parents=True, exist_ok=True)
    bpm = D.BPM
    crackle_default = version == "v1"
    vs_beat = 1.5 if version == "v1" else -4.5

    def save(name, mix, scratch, dry, meta):
        np.savez_compressed(out / f"{version}_{name}.npz", mix=mix.astype(np.float32), scratch=scratch.astype(np.float32),
                            scratch_dry=dry.astype(np.float32))
        (out / f"{version}_{name}.json").write_text(json.dumps(meta, indent=1, default=str))

    def technique(name, pattern, crackle):
        bar = 240 / bpm
        bars = 1 + int(np.ceil(pattern.steps / 16))
        loop = D.drum_loop(bars, bpm)
        n = len(loop) + int(0.8 * SR)
        music = np.zeros((n, 2))
        music[:len(loop)] = loop
        src_ = S.synth_ahh()
        r = S.render(pattern, bpm, src_)
        off = bar
        x = np.zeros(n)
        gate = np.zeros(n)
        i = int(round(off * SR))
        x[i:i + len(r.audio)] = r.audio if r.audio.ndim == 1 else r.audio.mean(axis=1)
        gate[i:i + len(r.gate)] = r.gate
        s = B.settings(crackle_on=crackle)
        span = (off + r.windows[0][0], off + r.windows[-1][1])
        i0, i1 = int(span[0] * SR), int(span[1] * SR)
        lm = X.loudness(music[i0:i1])
        g = 0.0
        for _ in range(4):
            o = B.process(x, bpm, replace(s, crackle_on=False), gate=gate, gain_db=g, n_out=n)
            d = X.loudness(o.scratch[i0:i1]) - lm - vs_beat
            if abs(d) < 0.05:
                break
            g -= d
        o = B.process(x, bpm, s, gate=gate, gain_db=g, n_out=n)
        mrev = B.room(music, s.reverb_send) if s.reverb_on else np.zeros_like(music)
        music_heard = music * o.music_gain[:, None] + mrev
        sc = o.scratch + o.reverb + o.throw
        mix, mg = X.master([music_heard, sc])
        gl = 10 ** (mg / 20)
        save(name, mix, sc * gl, o.scratch * gl, dict(version=version, name=name, mode="passage", technique=name, bpm=bpm, downbeat0=0.0,
                                      tb=None, source=dict(kind="synthetic", label=src_.label), crackle=crackle,
                                      added_sounds=[]))

    tech = {k: f for k, f in S.TECHNIQUES.items() if k != "drop_cut"}
    for name, f in tech.items():
        technique(name, f(32), crackle_default)
        if version == "v1":
            technique(name + "_nocrackle", f(32), False)
    routine = S.concat([S.baby(8), S.forward_cut(8), S.chirp(16), S.tear(8), S.drop(8), S.chirp(4), S.tear(4), S.baby(4),
                        S.release_out(4)], name="routine")
    technique("routine_basic_five", routine, crackle_default)
    if version == "v1":
        technique("routine_basic_five_nocrackle", routine, False)

    a96 = D.song("A", 96, 8)
    a96_outro = D.song("A", 96, 8, outro_last=True)
    b96 = D.song("B", 96, 8, intro_bars=2)
    b125 = D.song("B", 125, 8, intro_bars=0)
    loop = D.drum_loop(8)
    drums = X.Song(0.7 * loop / np.abs(loop).max(), 96, 0.0, "synthetic drum loop")
    jobs = {
        "flourish_baby_release": (lambda **k: X.power_in(drums, 3, b96, from_beat=1, throw=True, **k), drums, b96, "baby"),
        "t1_power_in": (lambda **k: X.power_in(a96_outro, 7, b96, **k), a96_outro, b96, "baby"),
        "t1_power_in_busyA": (lambda **k: X.power_in(a96, 7, b96, **k), a96, b96, "cut"),
        "t2_cut_bridge_96to125": (lambda **k: X.cut_bridge(a96, 7, b125, **k), a96, b125, "transform"),
        "t3_tape_stop": (lambda **k: X.tape_stop(a96, 7, b96, **k), a96, b96, "spin_up"),
        "t4_throw_fade": (lambda **k: X.throw_fade(a96_outro, 7, b96, **k), a96_outro, b96, "chirp"),
        "t5_backspin_96to125": (lambda **k: X.backspin(a96, 7, b125, **k), a96, b125, "backspin"),
        "t5_backspin_96to96": (lambda **k: X.backspin(a96, 7, b96, **k), a96, b96, "backspin"),
    }
    variants = [("", {})]
    if version == "v1":
        variants.append(("_nocrackle", {"bus": {"crackle_on": False}}))
    for name, (fn, a, b, tech_name) in jobs.items():
        for suffix, kw in variants:
            if suffix and "backspin" in name:
                continue                      # the v1 backspin had no crackle bed: no twin
            tr = fn(**kw)
            g = 10 ** (tr.report["master_gain_db"] / 20)
            scratch_keys = ("scratch", "scratch_reverb", "throw", "crash")
            sc = sum(v for k, v in tr.parts.items() if k in scratch_keys) * g
            src = str(tr.report.get("source", ""))
            kind = "song_stem" if ("first kick" in src or "own mix" in src) else "synthetic"
            added = ["synthetic crash"] if "crash" in tr.parts else []
            context_bars = 2
            meta = dict(version=version, name=name + suffix, mode="transition", technique=tech_name, bpm_a=a.bpm,
                        bpm_b=b.bpm, downbeat0=0.0, a_final_bar_start=context_bars * a.bar(), tb=tr.tb,
                        source=dict(kind=kind, label=src, song="B" if "song B" in src else ("A" if "song A" in src else None)),
                        added_sounds=added, vocals="instrumental (synthetic songs have no vocal)",
                        a_cuts_s=tr.report.get("a_cuts_s"), sends=tr.report.get("sends"))
            save(name + suffix, tr.audio, sc, tr.parts["scratch"] * g, meta)
    print(f"exported {version} to {out}")



# ================================================================ run (uses the judge on this branch)
def _ctx_from_meta(meta: dict):
    from djai.lean.ears import scratch_judge as J
    src = meta.get("source") or {}
    # the prototype's songs A and B are themselves synthesized in code, so "the song's own audio" is synthetic too
    source = J.Source(kind=src.get("kind", "unknown"), label=src.get("label", ""), song=src.get("song"),
                      synthetic=src.get("kind") in ("synthetic", "song_stem"))
    added = [J.Source(kind="synthetic", label=a, synthetic=True) for a in meta.get("added_sounds", [])]
    if meta["mode"] == "passage":
        return J.Context(bpm_a=meta["bpm"], downbeat_a=meta.get("downbeat0", 0.0), mode="passage", vocal=[],
                         source=source, added_sounds=added, technique=meta.get("technique", ""))
    return J.Context(bpm_a=meta["bpm_a"], bpm_b=meta["bpm_b"], downbeat_a=0.0, tb=meta["tb"], mode="transition", vocal=[],
                     source=source, added_sounds=added, technique=meta.get("technique", ""), history=[],
                     sends=meta.get("sends"), tempo_ramp=abs(meta["bpm_a"] - meta["bpm_b"]) > 0.01 and
                     meta.get("technique") == "transform")


def _negatives(neg_dir: Path):
    for j in sorted(neg_dir.glob("v*_*.json")):
        meta = json.loads(j.read_text())
        d = np.load(j.with_suffix(".npz"))
        yield meta["version"] + "_" + meta["name"], d["mix"], d["scratch"], d["scratch_dry"], _ctx_from_meta(meta), meta


def repet(y: np.ndarray, period_s: float, sr: int = SR, n_fft: int = 2048, hop: int = 512):
    """REPET (Rafii & Pardo 2013): the repeating part of a mixture is the median, across periods, of its magnitude
    spectrogram; a soft mask splits it from the non-repeating part. Here the repeating part is the lesson's beat loop and
    the rest is the scratch (plus whatever in the beat does not repeat, so the scratch estimate is an UPPER bound)."""
    import librosa
    X = librosa.stft(y, n_fft=n_fft, hop_length=hop)
    V = np.abs(X)
    P = period_s * sr / hop
    L = int(np.floor(P))
    starts = [int(round(i * P)) for i in range(int(V.shape[1] // P))]
    W = np.median(np.stack([V[:, s:s + L] for s in starts if s + L <= V.shape[1]]), axis=0)
    idx = np.array([int(round(s % P)) % L for s in range(V.shape[1])])
    M = np.minimum(W[:, idx], V)
    mask = M / np.maximum(V, 1e-12)
    beat = librosa.istft(mask * X, hop_length=hop, length=len(y))
    rest = librosa.istft((1 - mask) * X, hop_length=hop, length=len(y))
    return beat, rest


# Lesson 12 (Mix Elite, FL Studio scratch tutorial): scratch hits over a trap beat at 0:05-0:10 (intro) and 1:58-2:15
# (outro); 1:56-1:58 is the scratch alone. Tempo read off the audio: 161.5 BPM (bar 1.486 s). Seconds in the MP4 audio.
L12_PASSAGES = {"L12_outro": (118.6, 135.4), "L12_intro": (5.1, 9.8)}   # the video cuts to narration at 10.0 s: excerpt stops before the edit
L12_BAR_S = 1.4864
L12_HELD_OUT = ("L12_intro",)
BRONXIO = {   # CC0 own-voice/mouse scratches, 90 BPM, by Bronxio (freesound.org/people/Bronxio); id: bars
    "239466": 1, "239467": 1, "239468": 1, "239470": 1, "239471": 2, "239472": 3, "239473": 1}
BRONXIO_HELD_OUT = ("239467", "239471", "239473")


def _tp(y):
    from scipy.signal import resample_poly
    return float(np.abs(resample_poly(y, 4, 1)).max())


def _low(x):
    from scipy.signal import butter, sosfilt
    return sosfilt(butter(4, 150, fs=SR, output="sos"), x)


def _lesson_positives(lessons: Path):
    import soundfile as sf
    from djai.lean.ears import scratch_judge as J
    x, sr = sf.read(lessons / "L12.wav", always_2d=True)
    assert sr == SR
    for name, (a, b) in L12_PASSAGES.items():
        y = x[int(a * sr):int(b * sr)].mean(axis=1)
        k = int(0.01 * sr)                       # 10 ms fades: an excerpt cut mid-sound would read as a click
        y[:k] *= np.linspace(0, 1, k)
        y[-k:] *= np.linspace(1, 0, k)
        beat, rest = repet(y, L12_BAR_S)
        e = np.abs(_low(beat))
        down = float(np.argmax(e > 0.5 * e.max()) / SR)
        ctx = J.Context(bpm_a=240.0 / L12_BAR_S, downbeat_a=down, mode="passage", vocal=[],
                        source=J.Source(kind="licensed_recording", label="lesson 12 recorded scratch samples (reference)",
                                        licence="owned"), technique="sampler one-shots")
        g = 10 ** (-1.5 / 20) / max(_tp(y), 1e-9)          # the video's master is hot: the mix ceiling is the engine's job
        yield (name, g * np.stack([y, y], axis=1), g * np.stack([rest, rest], axis=1), None, ctx,
               dict(held_out=name in L12_HELD_OUT, note="scratch = REPET non-repeating part (an upper bound)"))


def _bronxio_positives(bdir: Path, level_db: float, a_kind: str = "songA"):
    """Bronxio's loops on A's last bar(s) of a beat-matched 90 BPM transition between the prototype's synthesized songs
    (A boom-bap with an outro bar, B house with a clean intro); the loop starts on A's bar line, is faded out 60 ms before
    B's beat 1 and set to ``level_db`` on the judge's band measure (R10)."""
    import soundfile as sf
    from djai.lean import scratch_demo as D
    from djai.lean.ears import scratch_judge as J
    bpm = 90.0
    bar = 240.0 / bpm
    for sid, bars in BRONXIO.items():
        y, sr = sf.read(bdir / f"{sid}-hq.wav", always_2d=True)
        assert sr == SR
        if a_kind == "drums":     # the fresh held-out set: the plain boom-bap loop as A, not run before thresholds froze
            loop = D.drum_loop(4, bpm)
            a = D.X.Song(0.7 * loop / np.abs(loop).max(), bpm, 0.0, "synthetic drum loop")
        else:
            a = D.song("A", bpm, 4, outro_last=True)
        b = D.song("B", bpm, 4, intro_bars=2)
        nb = min(bars, 2)
        tb = 4 * bar
        fa = tb - nb * bar
        n = int((tb + 2 * bar + 0.5) * SR)
        itb = int(round(tb * SR))
        a_aud = np.zeros((n, 2))
        a_aud[:itb] = a.audio[:itb]
        k = int(0.004 * SR)
        a_aud[itb - k:itb] *= np.linspace(1, 0, k)[:, None]
        b_aud = np.zeros((n, 2))
        bb = b.audio[:n - itb]
        b_aud[itb:itb + len(bb)] = bb
        sc = np.zeros((n, 2))
        seg = y[:int(nb * bar * SR)]
        env = np.abs(seg).max(axis=1)
        last = np.flatnonzero(env > env.max() * 0.01)[-1] / SR           # the loop's last sound (-40 dB)
        beat = 60.0 / bpm
        shift = max(0, int(np.floor((nb * bar - 0.06 - last) / beat))) * beat   # whole beats: the loop stays on the grid
        i0 = int(round((fa + shift) * SR))
        seg = seg[:max(0, min(len(seg), n - i0))]
        sc[i0:i0 + len(seg)] = seg
        cut = int(round((tb - 0.06) * SR))
        k = int(0.005 * SR)
        sc[cut - k:cut] *= np.linspace(1, 0, k)[:, None]
        sc[cut:] = 0
        music = a_aud + b_aud
        g = _gain_for_band_level(sc, music, fa, bar, level_db)
        sc *= g
        mix = music + sc
        peak = np.abs(mix).max()
        if peak > 0.85:
            mix *= 0.85 / peak
            sc *= 0.85 / peak
        ctx = J.Context(bpm_a=bpm, bpm_b=bpm, downbeat_a=0.0, tb=tb, mode="transition", vocal=[], history=[],
                        source=J.Source(kind="licensed_recording", label=f"Bronxio freesound {sid} (CC0)", licence="CC0"),
                        technique="pre-scratched loop", sends={"reverb": False, "throw": False})
        tag = "" if a_kind == "songA" else "_overdrums"
        yield (f"bronxio_{sid}{tag}@{level_db:+g}dB", mix, sc, None, ctx,
               dict(held_out=a_kind != "songA" or sid in BRONXIO_HELD_OUT, gain_db=float(20 * np.log10(g)), shift_beats=shift / beat))


def _gain_for_band_level(sc, music, t0, bar, level_db):
    from djai.lean.ears import scratch_judge as J
    s = J.band_frames_db(sc, *J.BAND)
    m = J.band_frames_db(music, *J.BAND)
    r = m[max(0, int((t0 - 2 * bar) / 0.05)):int(t0 / 0.05)]
    r = r[r >= r.max() - 40]
    act = s >= s.max() - 30
    cur = np.percentile(s[act], 90) - np.median(r)
    return 10 ** ((level_db - cur) / 20)


def run(out: Path, lessons: Path | None, bronxio: Path | None, bronxio_levels: tuple[float, ...],
        held_out_only: bool = False) -> list[dict]:
    from djai.lean.ears import scratch_judge as J
    rows = []

    def do(name, mix, scr, dry, ctx, extra, group):
        res = J.judge(mix, scr, ctx, scratch_dry=dry)
        rows.append(dict(name=name, group=group, mode=ctx.mode, verdict=res["verdict"], score=res["score"],
                         failed=res["failed_blocking"], failed_audio_only=[r for r in res["failed_blocking"] if r != "R11"],
                         advisory=res["failed_advisory"], not_checked=res["not_checked"],
                         held_out=extra.get("held_out", False),
                         measured={r["id"]: r["measured"] for r in res["rules"]},
                         extra={k: v for k, v in extra.items() if k != "held_out"}))
        print(f"{group:9s} {name:42s} {res['verdict']:4s} {res['score']:4.1f} {','.join(res['failed_blocking'])}", flush=True)

    if held_out_only:      # the fresh held-out set alone (Bronxio over the plain drum loop)
        for item in _bronxio_positives(bronxio, -6.0, "drums"):
            do(*item, "positive")
        (out / "calibration_heldout.json").write_text(json.dumps(rows, indent=1, default=J._py))
        return rows
    for name, mix, scr, dry, ctx, _ in _negatives(out / "neg"):
        do(name, mix, scr, dry, ctx, {}, "negative")
    if lessons:
        for item in _lesson_positives(lessons):
            do(*item, "positive")
    if bronxio:
        for lv in bronxio_levels:
            for item in _bronxio_positives(bronxio, lv):
                do(*item, "positive")
    (out / "calibration.json").write_text(json.dumps(rows, indent=1, default=J._py))
    return rows



def context_from_meta(meta: dict):
    """The judge's Context for a rendered demo clip. v4 clips carry ``judge_context`` (vocal activity, B's key, mix
    history and the source declaration, from the engine's analysis: ``scratch_context``); v3 clips carry only grids and a
    source label, so their vocal activity and key stay unknown (strict mode then fails them for lack of input)."""
    from djai.lean.ears import scratch_judge as J
    rep = meta.get("report", {})
    jc = meta.get("judge_context")
    if jc:
        src = J.Source(**jc["source"])
        added = [J.Source(**a) for a in jc.get("added_sounds", [])]
        return J.Context(bpm_a=jc["bpm_a"], downbeat_a=jc["downbeat_a"], bpm_b=jc["bpm_b"], tb=jc["tb"], mode="transition",
                         vocal=[tuple(v) for v in jc["vocal"]] if jc.get("vocal") is not None else None, source=src,
                         added_sounds=added, technique=jc.get("technique", ""), key_b_pitch_classes=jc.get("key_b_pitch_classes"),
                         history=jc.get("history"), sends=jc.get("sends"), tempo_ramp=bool(jc.get("tempo_ramp", False)),
                         percussive=bool(jc.get("percussive", False)), drop=bool(jc.get("drop", False)),
                         drop_bars=int(jc.get("drop_bars", 2)), stroke_speeds=jc.get("stroke_speeds"))
    label = str(rep.get("source", ""))
    if "CC0" in label:
        src = J.Source(kind="licensed_recording", label=label, licence="CC0")
    elif "song B" in label:
        src = J.Source(kind="song_stem", label=label, song="B")
    elif "song A" in label:
        src = J.Source(kind="song_stem", label=label, song="A")
    else:
        src = J.Source(kind="unknown", label=label)
    va = meta.get("vocal_activity")
    return J.Context(bpm_a=meta["A"]["bpm_in_clip"], downbeat_a=meta["A"]["final_bar_start_in_clip_s"],
                     bpm_b=meta["B"]["bpm_in_clip"], tb=meta["tb_s"], mode="transition", vocal=va, source=src,
                     technique=str(rep.get("pattern", "")), history=[], sends=rep.get("sends"))


def judge_clip_dir(d: Path, decoded: Path | None = None, strict: bool = False, pattern: str = "v[0-9]*_*.json") -> list[dict]:
    """Judge rendered transition clips described by ``<name>.json`` (the v3/v4 demo format: A/B grids, ``tb_s``,
    ``report.source``, ``report.sends``; v4 adds ``judge_context`` and a dry stem) with ``<name>_scratch.wav`` beside them;
    the mix is ``<name>.wav`` from ``decoded`` (an MP3 decoded at 44.1 kHz; the stem and the decoded MP3 were checked to be
    sample-aligned)."""
    import soundfile as sf
    from djai.lean.ears import scratch_judge as J
    rows = []
    for j in sorted(d.glob(pattern)):
        if j.stem.endswith("_summary"):
            continue
        meta = json.loads(j.read_text())
        if "scratch_stem" not in meta:
            continue
        mix, sr = sf.read((decoded or d) / f"{j.stem}.wav", always_2d=True)
        sc, sr2 = sf.read(d / meta["scratch_stem"], always_2d=True)
        assert sr == sr2 == SR
        n = min(len(mix), len(sc))
        dry = None
        if meta.get("scratch_dry_stem"):
            dry, sr3 = sf.read(d / meta["scratch_dry_stem"], always_2d=True)
            assert sr3 == SR
            n = min(n, len(dry))
            dry = dry[:n]
        a_alone = None
        if meta.get("a_stem"):                     # a scratch drop: song A alone (R30)
            a_alone, sr4 = sf.read(d / meta["a_stem"], always_2d=True)
            assert sr4 == SR
            n = min(n, len(a_alone))
            a_alone = a_alone[:n]
            dry = dry[:n] if dry is not None else None
        ctx = context_from_meta(meta)
        res = J.judge(mix[:n], sc[:n], ctx, scratch_dry=dry, a_heard=a_alone, strict=strict)
        rows.append(dict(name=j.stem, verdict=res["verdict"], score=res["score"], failed=res["failed_blocking"],
                         advisory=res["failed_advisory"], not_checked=res["not_checked"], reasons=res["reasons"],
                         measured={r["id"]: r["measured"] for r in res["rules"]}))
        print(f"{j.stem:28s} {res['verdict']:4s} {res['score']:4.1f} blocking={res['failed_blocking']} "
              f"advisory={res['failed_advisory']} not_checked={res['not_checked']}", flush=True)
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(prog="scratch_judge_calibrate")
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("export")
    e.add_argument("src", type=Path)
    e.add_argument("version", choices=["v1", "v2"])
    e.add_argument("out", type=Path)
    r = sub.add_parser("run")
    r.add_argument("out", type=Path)
    r.add_argument("--lessons", type=Path)
    r.add_argument("--bronxio", type=Path)
    r.add_argument("--held-out-only", action="store_true", help="run only the fresh held-out set (after freezing)")
    r.add_argument("--bronxio-levels", type=float, nargs="+", default=[-6.0, 10.0],
                   help="R10 band levels for the Bronxio overlays: under the limit, and the lessons' own level")
    c = sub.add_parser("clips", help="judge rendered clips (v3/v4 demo format)")
    c.add_argument("dir", type=Path)
    c.add_argument("--decoded", type=Path, help="folder with <name>.wav decoded from the MP3s")
    c.add_argument("--strict", action="store_true")
    c.add_argument("--json", type=Path)
    c.add_argument("--pattern", default="v[0-9]*_*.json")
    a = ap.parse_args(argv)
    if a.cmd == "export":
        _export(a.src, a.version, a.out)
    elif a.cmd == "clips":
        rows = judge_clip_dir(a.dir, a.decoded, a.strict, a.pattern)
        if a.json:
            from djai.lean.ears import scratch_judge as J
            a.json.write_text(json.dumps(rows, indent=1, default=J._py))
    else:
        run(a.out, a.lessons, a.bronxio, tuple(a.bronxio_levels), a.held_out_only)


if __name__ == "__main__":
    main()
