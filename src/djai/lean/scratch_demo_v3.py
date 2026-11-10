"""Scratch v3 demos on the owner's real songs (private inputs, outside Git; DJAI-037). Not for the owner directly: the lead sends
only clips the scratch judge passes. ``python -m djai.lean.scratch_demo_v3 OUT A.mp3 B.mp3 SCRATCH.mp3``.

Per demo: ``<name>.mp3`` (192 kbps), ``<name>_scratch.wav`` (the scratch-only stem at the clip's master gain), ``<name>.json``
(A and B grids, B's first downbeat in the clip, vocal activity when known, the report), ``<name>.png`` (spectrogram).

Grids: the engine's Beat This! weights are unreachable in this session, so beats come from librosa's tracker (first 120 s),
fitted to a constant tempo with outlier rejection, the bar phase chosen by kick-band onset strength
(``downbeat.band_onset``). A is time-stretched to B's tempo with Rubber Band (key kept, L01) when the demo is beat-matched.
"""
from __future__ import annotations

import argparse
import json
import tempfile
from pathlib import Path

import librosa
import numpy as np

from . import SAMPLE_RATE as SR
from . import scratch_demo as D
from . import scratch_transitions as X
from . import scratch_ttm as S
from .audio_io import encode_mp3, load, save_wav
from .downbeat import band_onset
from .stretch import rubberband


def fit_grid(audio: np.ndarray, sr: int = SR, seconds: float = 120.0) -> dict:
    m = audio.mean(axis=1)[:int(seconds * sr)].astype(np.float32)
    _, beats = librosa.beat.beat_track(y=m, sr=sr, units="time", tightness=400)
    keep = np.ones(len(beats), bool)
    i = np.arange(len(beats))
    for _ in range(5):
        per, t0 = np.polyfit(i[keep], beats[keep], 1)
        resid = beats - (per * i + t0)
        keep = np.abs(resid) < max(0.04, 3 * np.median(np.abs(resid[keep])))
    grid = per * i + t0
    low = band_onset(audio, sr, grid, 30.0, 150.0)
    phase = int(np.argmax([low[p::4].mean() for p in range(4)]))
    down = grid[phase::4]
    first = float(down[down >= 0][0])
    return dict(bpm=float(60.0 / per), period=float(per), downbeat=first, phase=phase,
                beats_used=int(keep.sum()), beats=len(beats),
                residual_ms_median=round(float(np.median(np.abs(resid[keep]))) * 1000, 1),
                residual_ms_max=round(float(np.abs(resid[keep]).max()) * 1000, 1),
                phase_strength=[round(float(low[p::4].mean()), 2) for p in range(4)])


def real_song(path: Path, label: str, stretch_to: float | None = None) -> tuple[X.Song, dict]:
    audio = load(path).astype(np.float64)
    g = fit_grid(audio)
    info = dict(file=Path(path).name, label=label, original_bpm=round(g["bpm"], 3), grid=g)
    if stretch_to is not None and abs(stretch_to / g["bpm"] - 1) > 1e-4:
        tempo = stretch_to / g["bpm"]
        audio = rubberband(audio.astype(np.float32), tempo, SR).astype(np.float64)
        g2 = fit_grid(audio)
        info.update(stretched_by=round(tempo, 5), stretched_grid=g2)
        down = g["downbeat"] / tempo
        return X.Song(audio, float(stretch_to), down, label), info
    return X.Song(audio, g["bpm"], g["downbeat"], label), info


def bronxio_uh(path: Path) -> S.Source:
    """The one stable voiced part found in the Bronxio CC0 clips (239467 'Scratch Own old uh! 1': 0.24 s of steady pitch at
    1.67 s; the clips are pre-scratched loops, so no clean 'ah' exists in them)."""
    x = load(path).astype(np.float64)
    return S.from_slice(x, 1.62, 0.32, "Bronxio CC0 'uh' (freesound 239467), recorded voice")


def quiet_bar(song: X.Song, rules: X.Rules, candidates) -> int:
    for k in candidates:
        if not X.assess(song, k, song, rules)["busy"]:
            return k
    return candidates[-1]


def _write_mp3(out: Path, name: str, audio: np.ndarray) -> None:
    with tempfile.TemporaryDirectory() as d:
        wav = Path(d) / "x.wav"
        save_wav(wav, audio)
        encode_mp3(wav, out / f"{name}.mp3", "192k")


def emit(out: Path, name: str, tr: X.Transition, a_info: dict, b_info: dict, a_bar: int, what: str, lesson: str) -> dict:
    g = 10 ** (tr.report["master_gain_db"] / 20)
    stem = (tr.parts["scratch"] + tr.parts.get("throw", 0)) * g
    _write_mp3(out, name, tr.audio)
    save_wav(out / f"{name}_scratch.wav", np.asarray(stem, np.float32))
    D.spectrogram(tr.audio, out / f"{name}.png", f"{name} (real songs, v3)", [tr.tb])
    rep = tr.report
    rep["new_clicks"] = len(D.new_clicks(tr.audio, D._music_parts(tr)))
    bar_a = 240.0 / a_info["bpm_in_clip"]
    meta = dict(
        clip=f"{name}.mp3", scratch_stem=f"{name}_scratch.wav", sr=SR, what=what, lessons=lesson,
        A=dict(**a_info, final_bar_index=a_bar, final_bar_start_in_clip_s=round(tr.tb - bar_a, 4)),
        B=dict(**b_info, first_downbeat_in_clip_s=round(tr.tb, 4)),
        tb_s=round(tr.tb, 4), vocal_activity=None,
        vocal_activity_note="not available: no vocal-stem or ASR model is reachable in this session",
        report={k: v for k, v in rep.items() if k not in ("drum_curve",)}, drum_curve=rep.get("drum_curve"))
    (out / f"{name}.json").write_text(json.dumps(meta, indent=1, default=str))
    return meta


def run(out: Path, a_path: Path, b_path: Path, scratch_path: Path) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    rules = X.Rules()
    b, b_info = real_song(b_path, "song B")
    a, a_info = real_song(a_path, "song A", stretch_to=b.bpm)
    a_raw, a_raw_info = real_song(a_path, "song A (not stretched)")
    a_info["bpm_in_clip"] = a.bpm
    a_raw_info["bpm_in_clip"] = a_raw.bpm
    b_info.update(bpm_in_clip=b.bpm, downbeat_s=b.downbeat)
    first_hit = S.from_slice(b.audio, b.downbeat, 0.47, "song B's first 0.47 s from its downbeat (L15)")
    uh = bronxio_uh(scratch_path)
    bar = 15
    quiet = quiet_bar(a, rules, [15, 11, 19, 7, 23, 27, 31])
    quiet_raw = quiet_bar(a_raw, rules, [15, 11, 19, 7, 23, 27, 31])
    res = {}
    jobs = [
        ("v3_stutter_intro", lambda: X.stutter_intro(a, bar, b), a_info, bar,
         "A plays to beat 4 of its final bar and cuts; song B's own first hit stutters on the last four 16ths, hard-gated, "
         "unpitched, at B's level; silent 60 ms before B's downbeat; B plays.", "L15 (chopped intro), L01/L08/L10 (drop "
         "on the one)"),
        ("v3_power_in_b_first_hit", lambda: X.phrase_in(a, bar, b, first_hit), a_info, bar,
         "A's last two bars with a composed phrase on song B's first hit: technique blocks, irregular strokes, cut-type hits "
         "that start high and fall, answering A's drums, building over the last bar; silent 60 ms before B's downbeat.",
         "L13 (pattern switching, irregular strokes), L12/L14 (pitch-dive hits), L15 (B's own first hit as the source)"),
        ("v3_throw_fade_echo_at_b", lambda: X.throw_fade3(a_raw, quiet_raw, b, uh), a_raw_info, quiet_raw,
         "Chirps on A's beat 4 on a recorded voice; A's last beat echoed out at B's tempo with a lot of reverb, a rising "
         "high-pass and the fader down; the echo of the last chirp at B's tempo too; B on the one. A is NOT stretched here "
         "(about 100 BPM into B at about 98), so the echo at B's tempo is the L08 case.", "L08 (echo at the new tempo), "
         "L10 (echo + reverb, filter, volume down)"),
        ("v3_handoff_phrase", lambda: X.phrase_in(a, quiet, b, uh, seed=1), a_info, quiet,
         "A two-bar composed phrase on a recorded voice over A's last two bars, handing off into B: blocks switch "
         "technique, hits answer A's drums, density and depth rise over the last bar, cut before B's downbeat.",
         "L13, L12/L14; build and call-and-response are inference"),
    ]
    for name, fn, ainfo, abar, what, lesson in jobs:
        tr = fn()
        res[name] = emit(out, name, tr, ainfo, b_info, abar, what, lesson)
    (out / "v3_summary.json").write_text(json.dumps(dict(A=a_info, A_unstretched=a_raw_info, B=b_info,
                                                         clips={k: v["report"] for k, v in res.items()}),
                                                    indent=1, default=str))
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m djai.lean.scratch_demo_v3")
    ap.add_argument("out", type=Path)
    ap.add_argument("a", type=Path)
    ap.add_argument("b", type=Path)
    ap.add_argument("scratch", type=Path)
    a = ap.parse_args(argv)
    res = run(a.out, a.a, a.b, a.scratch)
    for k, v in res.items():
        r = v["report"]
        print(k, {x: r.get(x) for x in ("golden_ok", "gap_ms_measured", "b_on_grid", "new_clicks", "true_peak_db",
                                         "level_bound", "levels")})


if __name__ == "__main__":
    main()
