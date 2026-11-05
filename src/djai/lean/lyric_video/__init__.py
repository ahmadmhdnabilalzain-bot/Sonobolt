"""Lyric video of a finished mix (or one song), on our own renderer: Pillow, numpy and ffmpeg, no Remotion.

Lyric text lives in memory during the render and goes nowhere else. The report holds counts and numbers only, safe to
keep after the songs are deleted. ``listen`` is built from the audio alone. Later layers (a visualizer, licensed clips)
plug in as a background, see ``render.Background``.
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import numpy as np

CANT_JUDGE = ("whether the motion feels right with the music", "whether the sync feels exact to a person's ear and eye",
              "how the Arabic reads to an Arabic reader", "whether hidden words leave lines that still read well")


def _vocal_path(track_dir: Path, rec: dict) -> Path | None:
    for p in track_dir.glob("stems/**/vocals.*"):
        return p
    raw = ((rec.get("stems") or {}).get("paths") or {}).get("vocals")
    return Path(raw) if raw and Path(raw).is_file() else None


def _song_language(asr: dict, vocal: np.ndarray | None, model_factory) -> dict:
    """Whisper's own numbers, measured on the stem. The transcripts on disk carry a fixed 1.0 from ``lyrics.transcribe``:
    that is no measurement, so it doesn't count."""
    p = asr.get("language_probability")
    if vocal is not None and model_factory is not None:
        from .source import detect_language
        return detect_language(vocal, model_factory())
    return {"language": asr.get("language"), "confidence": None if p in (None, 1.0) else p,
            "method": "the transcript's language, no probability recorded"}


def make_lyric_video(out_dir: str | Path, tracks_root: str | Path, *, mode: str = "reference", image: str | Path | None = None,
                     titles: dict[str, str] | None = None, output: str | Path | None = None, audio: str | Path | None = None,
                     start_s: float = 0.0, duration_s: float | None = None, frame: tuple[int, int] = (1920, 1080),
                     fps: int = 60, style=None, measure_language: bool = True, progress=None, should_stop=None) -> dict:
    """Render ``output`` (default ``out_dir/lyric_video.mp4``) from a finished mix in ``out_dir`` and its analysed songs
    in ``tracks_root/<deck name>``. Returns the counts-only report."""
    from ..audio_io import load
    from ..ears.common import Timeline
    from ..grid import Grid
    from ..lyrics_ref import fetch_reference, reference_lines
    from . import align, render, source, timeline as tlm
    if mode not in ("reference", "listen"):
        raise ValueError("mode is reference or listen")
    out_dir, tracks_root = Path(out_dir), Path(tracks_root)
    report = json.loads((out_dir / "mix_report.json").read_text())
    tl = Timeline(report, float(report["duration_s"]))
    audio = Path(audio) if audio else next((p for p in (out_dir / "mix.wav", out_dir / "mix.mp3") if p.is_file()), None)
    if audio is None:
        raise ValueError("no mix audio to put under the video")
    levels = tlm.VocalLevels(tl, out_dir)
    style = style or render.CLUB
    placed: list[tlm.Line] = []
    songs, totals, cards = [], Counter(), []
    model = [None]

    def get_model():
        if model[0] is None:
            from faster_whisper import WhisperModel
            model[0] = WhisperModel("large-v3-turbo", device="cpu", compute_type="int8")
        return model[0]

    for i, d in enumerate(tl.decks):
        name = d["name"]
        track_dir = tracks_root / name
        rec = json.loads((track_dir / "analysis.json").read_text())
        counts: Counter = Counter()
        asr = source.asr_file(track_dir) or {"words": []}
        vp = _vocal_path(track_dir, rec)
        vocal = load(str(vp), rate=align.RATE).mean(axis=1).astype(np.float32) if vp else None
        track = align.analyse_vocal(vocal) if vocal is not None else None
        lang = _song_language(asr, vocal, get_model if measure_language else None)
        del vocal
        used, lines, ref_info = mode, [], None
        if mode == "reference":
            refs = reference_lines(fetch_reference(track_dir, offline=True))
            if refs:
                lines, ref_info = source.reference_song_lines(refs, asr["words"], float(rec["source"]["duration_s"]), counts)
                if track is not None:
                    source.refine_lines(lines, track)
        if not lines:
            used = "listen"
            lines = source.listen_lines(asr["words"], counts, None, track)
        del track
        lines, unsupported = _drawable(lines, style.weight)
        counts["hidden_unsupported_script"] += unsupported
        bars = Grid.from_json(rec["grid"]).bars
        mapped = tlm.place_song(lines, tlm.edit_segments(tl, i, bars), i, tlm.deck_end_s(tl, i), counts)
        mapped = tlm.gate_audible(mapped, levels, counts)
        placed += mapped
        title = (titles or {}).get(name)
        lead = (tl.seams_in(i) or {}).get("handover_s", d["enter_s"])
        if title and not title.strip().isdigit():
            cards.append(render.TitleCard(title, float(lead), float(lead) + 4.0))
        totals.update(counts)
        songs.append({"deck": i, "language": lang.get("language"), "language_confidence": lang.get("confidence"),
                      "language_runner_up": lang.get("runner_up"), "language_method": lang.get("method"),
                      "source_used": used, "reference_coverage": None if ref_info is None else round(ref_info["coverage"], 3),
                      "script": source.script_summary(mapped), "line_confidence_mean":
                      round(float(np.mean([ln.conf for ln in mapped])), 3) if mapped else None, "counts": dict(counts)})
    model[0] = None
    lines = tlm.resolve_overlaps(placed, levels, totals)
    beats, downbeats = tlm.beat_times(tl)
    lines = tlm.schedule(lines, beats, downbeats, tl.duration, exit_s=style.exit_ms / 1000)
    duration = float(duration_s) if duration_s else tl.duration - start_s
    background = render.photo_background(image, frame) if image else None
    target = Path(output) if output else out_dir / "lyric_video.mp4"
    stats = render.render_video(lines, audio, target, frame=frame, fps=fps, style=style, background=background, titles=cards,
                                start_s=start_s, duration_s=duration, progress=progress, should_stop=should_stop)
    minutes = duration / 60
    return {"mode": mode, "frame": list(frame), "fps": fps, "songs": songs, "counts": dict(totals),
            "lines_on_screen": len(lines), "words_on_screen": sum(len(ln.words) for ln in lines),
            "audibility": "vocal stems as mixed" if levels.measured else "plan only (stems were gone)",
            "listen_note": ("Built from the audio only: no lyric database, tag or title was read."
                            if mode == "listen" else "Reference lyrics where the cache has them; the rest from the audio."),
            "render": {**stats, "seconds_per_mix_minute": round(stats["wall_s"] / minutes, 2) if minutes else None,
                       "extrapolated_8h_hours": round(stats["wall_s"] / minutes * 480 / 3600, 2) if minutes else None,
                       "extrapolation_note": "a straight line from this run: sections and machine load will differ"},
            "background": getattr(background, "note", {"kind": "solid"}), "cant_judge_without_a_person": list(CANT_JUDGE)}


def _drawable(lines: list, weight: int) -> tuple[list, int]:
    """Words our fonts can't draw leave the line. Hiding beats showing empty boxes."""
    from .render import can_draw
    out, hidden = [], 0
    for ln in lines:
        ok = [w for w in ln.words if can_draw(w.text, weight)]
        hidden += len(ln.words) - len(ok)
        if ok:
            ln.words = ok
            out.append(ln)
    return out, hidden
