"""Musical understanding for the producer brain (DJAI-083, 116, 127). Local only, no outside service.

    from djai.lean.music import analyze_track, passage, clash
    song = analyze_track("tracks/05")          # chords, key, melody, hook; no lyrics in the result
    song["hook"]["best"]["start_bar"]
    report = clash(passage("tracks/05", 40, 48), passage("tracks/06", 0, 8))
    report["clash"], report["per_bar"], report["worst_bar"]

Every number is a heuristic with the method and limits stated in its module; none is a probability.
Nothing here is wired into the engine yet.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

from . import chords as ch
from . import hook as hk
from . import melody as mel
from .clash import Passage, clash, from_audio, passage
from .track import SR, Track, music_path

__all__ = ["Passage", "Track", "analyze_track", "clash", "from_audio", "hook_inputs", "passage"]

LIMITS = ["Chord, key, melody and hook numbers are heuristics, not probabilities.",
          "Measured accuracy is on outside datasets of a different style, not on these songs: see validate.py."]


def _round_steps(steps: np.ndarray) -> list:
    return [None if not np.isfinite(x) else round(float(x), 1) for x in steps]


def hook_inputs(track: Track, melody_steps: np.ndarray, riff_steps: np.ndarray) -> hk.HookInputs:
    levels = track.bar_levels()
    n = len(track.bars)
    starts = np.append(mel.bar_step_starts(track.bars, track.beats), len(track.beats) * mel.STEPS_PER_BEAT)
    return hk.HookInputs(bar_starts=starts, bar_times=np.append(track.bars, track.duration), melody=melody_steps,
                         riff=riff_steps, words=track.words(), mix_db=levels["mix_db"][:n], vocal_db=levels["vocal_db"][:n],
                         vocal_active=levels["vocal_active"][:n])


def ensure_analysis(track_dir: str | Path) -> Path:
    """The song's ``analyze_track`` result, saved beside it once. About a minute a song. Holds no lyrics. Chords, key and hook read
    from it, so without it hook and clash stay untrusted and the moves they unlock don't play."""
    import json
    t = Path(track_dir)
    path = music_path(t)
    if not path.exists():
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(analyze_track(t)), encoding="utf-8")
        tmp.replace(path)
    return path


def analyze_track(track_dir: str | Path) -> dict:
    """Chords, key, vocal and riff contours and hook scores of one prepared track. Contains no lyrics."""
    t = Track.open(track_dir)
    other, bass, vocals = t.stem("other"), t.stem("bass"), t.stem("vocals")
    if other is None or bass is None:
        raise FileNotFoundError(f"{track_dir}: needs other and bass stems")
    n = min(len(other), len(bass))
    harmonic = other[:n] + bass[:n]
    end = n / SR
    chroma = ch.beat_chroma(harmonic, bass[:n], t.beats, end)
    dec = ch.decode_chords(chroma, t.beat_position, t.beats_per_bar)
    key = ch.decode_key(chroma, dec["states"], t.bar_of_beat)
    melody = mel.vocal_steps(vocals, SR, t.beats, end) if vocals is not None \
        else np.full(len(t.beats) * mel.STEPS_PER_BEAT, np.nan)
    riff = mel.riff_steps(other[:n], SR, t.beats, end)
    starts = np.append(mel.bar_step_starts(t.bars, t.beats), len(riff))
    inp = hook_inputs(t, melody, riff)
    sections = [s for s in t.sections() if s["end_bar"] > s["start_bar"]]
    scored = hk.score_passages([(s["start_bar"], s["end_bar"]) for s in sections], inp) if sections else []
    blind = hk.score_passages(hk.windows(len(t.bars)), inp)
    labels = {(s["start_bar"], s["end_bar"]): s.get("label") for s in sections}
    for r in scored:
        r["structure_label_not_used"] = labels.get((r["start_bar"], r["end_bar"]))
    return {"version": 1, "track": Path(track_dir).name, "beats_per_bar": t.beats_per_bar,
            "steps_per_beat": mel.STEPS_PER_BEAT, "limits": LIMITS,
            "chords": {"segments": ch.chord_segments(dec["states"], dec["margin"], t.beats, end, t.bar_of_beat),
                       "per_bar": ch.bar_chords(dec["states"], t.bar_of_beat)},
            "key": key, "songwide_key_for_comparison": t.record.get("key"),
            "melody": {"vocal_midi_per_step": _round_steps(melody), "vocal_voiced_share": round(float(np.isfinite(melody).mean()), 3),
                       "riff_midi_per_step": _round_steps(riff), "riff": mel.find_riff(riff, starts)},
            "hook": {"sections": sorted(scored, key=lambda r: -r["hook_score"]),
                     "best": hk.best_with_occurrences(scored, inp) if scored else None,
                     "best_window_no_structure": max(blind, key=lambda r: r["hook_score"]) if blind else None,
                     "windows_no_structure": blind}}
