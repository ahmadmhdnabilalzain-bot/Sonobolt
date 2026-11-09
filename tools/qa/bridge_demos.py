"""Listening clips of the BPM-gap bridge (``djai.lean.bpm_bridge``) from prepared local tracks, for the owner.

    python tools/qa/bridge_demos.py WORK OUT 31:35 39:37 ...

``WORK`` holds ``tracks/NN`` and ``inputs/NN.mp3``; each ``A:B`` pair is an outgoing and an incoming song. Writes one MP3 320
per pair and ``report.json`` with the numbers. Local only: nothing is uploaded and nothing is played.
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import numpy as np

from djai.lean import SAMPLE_RATE as RATE
from djai.lean import bpm_bridge as BB
from djai.lean.audio_io import encode_mp3, load, save_wav, true_peak_dbtp
from djai.lean.loudness import _lufs

PRE_BARS = 2              # of the outgoing chorus before the beat enters
POST_BARS = 4             # of the incoming song after its vocal starts


def span(x: np.ndarray, t0: float, t1: float) -> np.ndarray:
    return x[max(0, int(t0 * RATE)):max(0, int(t1 * RATE))]


def to_target(x: np.ndarray, t0: float, t1: float) -> np.ndarray:
    """The song at ``BB.TARGET_LUFS`` over [t0, t1): what the mixer's level matching does before a join."""
    return x * 10 ** ((BB.TARGET_LUFS - _lufs(span(x, t0, t1), RATE)) / 20)


def demo(work: Path, out: Path, a_id: str, b_id: str) -> dict:
    a, b = BB.read_song(work / "tracks" / a_id), BB.read_song(work / "tracks" / b_id)
    if a.bpb != b.bpb:
        raise ValueError(f"{a_id} has {a.bpb} beats a bar, {b_id} {b.bpb}: one meter only")
    tl = BB.plan_timeline(a.bars_s, a.second_chorus, b.bars_s, b.cue_bar, a.bpb)
    key = BB.beat_key(a, b)
    br = BB.render(tl, key["key"], key["chords_in_entry"], RATE)
    c0, c1 = a.second_chorus
    a_pcm = to_target(load(work / "inputs" / f"{a_id}.mp3"), a.bars_s[c0], a.bars_s[c1])
    after = BB.bar_edges(b.bars_s, b.cue_bar, b.cue_bar + 8)
    b_pcm = to_target(load(work / "inputs" / f"{b_id}.mp3"), after[0], after[-1])
    pre_s = PRE_BARS * float(np.median(np.diff(a.bars_s)))
    post_s = POST_BARS * float(np.median(np.diff(b.bars_s)))
    clip, gain = BB.assemble(a_pcm, b_pcm, br, RATE, pre_s, post_s)
    name = f"{a_id}-into-{b_id}_{tl.tempo[0]:.0f}-to-{tl.tempo[-1]:.0f}bpm.mp3"
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "clip.wav"
        save_wav(wav, clip.astype(np.float32), RATE)
        encode_mp3(wav, out / name)
    return {"file": name, "from": a_id, "to": b_id, "second_chorus_bars": [c0, c1], "vocal_cue_bar": b.cue_bar,
            "vocal_onset_re_bar17_beats": onset_beats(b, tl), "key_reading": key, "seconds": round(len(clip) / RATE, 1),
            "bar1_s": round(pre_s + tl.ramp_s, 2), "bar9_s": round(pre_s + tl.landing_start_s, 2),
            "bar17_s": round(pre_s + tl.landing_s, 2), **br.info, **gain,
            "mp3_true_peak_dbtp": true_peak_dbtp(out / name), "lufs": section_lufs(clip, tl, pre_s, gain["clip_gain_db"])}


def onset_beats(b: BB.Song, tl: BB.Timeline) -> float | None:
    """The incoming vocal's first onset against bar 17's downbeat, in beats (negative: a pickup in bar 16)."""
    if b.vocal_onset_s is None:
        return None
    return round((b.vocal_onset_s + tl.b_offset_s - tl.landing_s) * float(tl.tempo[-1]) / 60.0, 2)


def section_lufs(clip: np.ndarray, tl: BB.Timeline, pre_s: float, gain_db: float) -> dict:
    """Loudness per section before the clip's static gain: chorus alone, entry, bars 1-8, 9-12, 13-16, vocal bars."""
    marks = {"chorus": (-pre_s, 0.0), "entry": (0.0, tl.ramp_s), "bars_1_8": (tl.ramp_s, tl.landing_start_s),
             "bars_9_12": (tl.landing_start_s, tl.full_s), "bars_13_16": (tl.full_s, tl.landing_s),
             "vocal": (tl.landing_s, len(clip) / RATE - pre_s)}
    return {k: round(_lufs(span(clip, pre_s + t0, pre_s + t1), RATE) - gain_db, 2) for k, (t0, t1) in marks.items()}


def main(argv: list[str]) -> int:
    work, out = Path(argv[0]), Path(argv[1])
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for pair in argv[2:]:
        rows.append(demo(work, out, *pair.split(":")))
        print(json.dumps({k: rows[-1][k] for k in ("file", "key", "bar_tempo_bpm", "peak_dbfs", "lufs")}))
    (out / "report.json").write_text(json.dumps(rows, indent=1, default=float), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
