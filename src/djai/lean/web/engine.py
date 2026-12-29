"""The adapter between a job and ``djai.lean`` (heavy imports happen lazily, in the worker)."""
from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from typing import Callable

from .. import decode_check
from . import stems
from .util import AUDIO_FORMATS


log = logging.getLogger(__name__)

MIX_STYLES = ("djedit", "groove")


class LeanEngine:
    """Thin adapter over ``djai.lean`` (heavy imports happen lazily, in the worker)."""

    def __init__(self, revise_rounds: int = 0, mix_style: str = "djedit"):
        """``mix_style``: "djedit", or "groove" (each song remade to one exact tempo with its own 8-bar intro)."""
        if mix_style not in MIX_STYLES:
            raise ValueError(f"unknown mix style {mix_style!r}: one of {', '.join(MIX_STYLES)}")
        self.mix_style = mix_style
        # the revise loop turns the older edit's knobs, which a groove file does not have
        self.revise_rounds = max(0, int(revise_rounds)) if mix_style == "djedit" else 0

    def probe(self, path: Path) -> float:
        try:
            out = decode_check.run(["ffprobe", "-v", "error", "-show_entries", "format=duration,format_name",
                                    "-of", "json", str(path)], timeout=60)
        except decode_check.BadAudio:
            raise ValueError("not a readable audio file") from None
        try:
            fmt = json.loads(out.stdout)["format"]
            # ffmpeg trusts the content, not the name: a playlist behind an ID3 header must go no further
            if not set(fmt["format_name"].split(",")) & AUDIO_FORMATS:
                raise ValueError
            return float(fmt["duration"])
        except (KeyError, ValueError):
            raise ValueError("not a readable audio file") from None

    def decoded_seconds(self, path: Path) -> float:
        """The length the decoder really yields (a container header can say less). ``ValueError`` only when FFmpeg
        says the data is bad or there is no audio; a failure of ours is ``decode_check.DecodeFault``."""
        seconds = decode_check.audio_seconds(path)
        if not seconds > 0:
            raise ValueError("not a decodable audio file")
        return seconds

    def separate(self, source: Path, track_dir: Path, duration_s: float, *,
                 log: Callable[[str], None], progress: Callable[[float], None]) -> dict:
        return stems.separate(source, track_dir, duration_s, log=log, progress=progress)

    def stems_seconds(self, audio_s: float) -> float | None:
        return stems.seconds_needed(audio_s)

    def verify_mix(self, mix: Path, duration_s: float | None) -> None:
        """Raises ``ValueError`` unless ffprobe reads the delivery file at the length the render reports. The
        songs are deleted on this answer. ``render`` has already decoded the whole file for its true peak."""
        got = self.probe(mix)
        if duration_s is not None and abs(got - float(duration_s)) > max(2.0, 0.01 * float(duration_s)):
            raise ValueError(f"the mix plays {got:.1f} s, not the {float(duration_s):.1f} s rendered")

    def analyze(self, source: Path, track_dir: Path) -> dict:
        from djai.lean.analyze import analyze      # deferred: the web layer must not load the audio stack at import
        return analyze(source, track_dir)

    def upgrade(self, source: Path, track_dir: Path) -> dict:
        """``upgrade tracks/NN --promote`` (DJAI-062: tempo curve, voted beat 1): v2 becomes
        the canonical ``analysis.json``, which is returned."""
        from djai.lean.upgrade import promote_v2, upgrade_analysis      # deferred: the web layer must not load the audio stack at import
        promote_v2(track_dir, upgrade_analysis(track_dir, mix_path=source))
        return json.loads((track_dir / "analysis.json").read_text())

    def structure(self, track_dir: Path) -> dict:
        """``structure tracks/NN`` (DJAI-070/077/078: LRCLIB lyrics when found, else ASR
        only). A record the DJ edit cannot plan (no chorus,
        corrupt file) is removed so that the render uses ``djedit.derive_structure``."""
        from djai.lean import cli, djedit      # deferred: the web layer must not load the audio stack at import
        from djai.lean.structure import run_track      # deferred: same reason
        from djai.lean.structure.prepare import read_track      # deferred: same reason
        path = track_dir / "structure.json"
        try:
            if not path.exists():
                run_track(track_dir)

                def plannable(new: dict) -> None:      # raises where the mix planner could not use the new sections
                    rec = json.loads((track_dir / "analysis.json").read_text())
                    words = djedit.load_words(track_dir, rec)
                    djedit.plan_edit(djedit.normalize_structure(new, rec, words), rec, cli.grid_of(rec), words=words)

                for said in read_track(track_dir, plannable):      # DJAI-572: published words timed on the vocals
                    log.info("%s: %s", track_dir.name, said)
            rec = json.loads((track_dir / "analysis.json").read_text())
            words = djedit.load_words(track_dir, rec)
            st = djedit.load_structure(track_dir, rec, words)
            djedit.plan_edit(st, rec, cli.grid_of(rec), words=words)
        except Exception:
            path.unlink(missing_ok=True)
            raise
        return st

    def music(self, track_dir: Path) -> Path:
        from djai.lean.music import ensure_analysis      # deferred: the web layer must not load the audio stack at import
        return ensure_analysis(track_dir)

    def profile(self, song_id: str, work_root: Path) -> dict:
        from djai.lean import setplan      # deferred: the web layer must not load the audio stack at import
        return setplan.song_profile(song_id, work_root)

    def played_minutes(self, record: dict, work_dir: Path | None = None) -> float:
        """Minutes a song occupies in a DJ mix in the DJ-edit format (DJAI-482:
        intro + verse 1 .. chorus 2, ``cli.played_minutes``).
        Falls back to the chorus-2 formula when the edit cannot be planned."""
        from djai.lean.cli import played_minutes      # deferred: the web layer must not load the audio stack at import
        try:
            return played_minutes(record, style=self.mix_style, work_dir=work_dir)
        except Exception:                 # noqa: BLE001 - an estimate must not fail the job
            return played_minutes(record)

    def edit_span_s(self, record: dict, work_dir: Path | None = None) -> float | None:
        """Seconds the mix will hear of this song (``cli.edit_span_s``), None when it cannot be planned."""
        from djai.lean.cli import edit_span_s      # deferred: the web layer must not load the audio stack at import
        return edit_span_s(record, work_dir) if work_dir is not None else None

    def render(self, songs: list[Path], work: Path, out: Path, version: str | None = None,
               plain: dict[str, str] | None = None, fade_all: bool = False) -> dict:
        """The mix: every song in the engine's ``mix_style``, in its own order to chorus 2 (DJAI-482), with
        ``revise_rounds`` self-review rounds. ``revise_render`` keeps a round only if it scores
        higher, so a worse round is never the output; the report on disk is the delivered round's. ``plain``: {song
        stem: why} of the songs that play with their own opening; ``fade_all``: a plain fade on every join."""
        from djai.lean import cli      # deferred: the web layer must not load the audio stack at import
        # ``version`` ("clean" | "explicit", the customer's choice) is accepted and not used yet: the clean edit is built separately
        args = argparse.Namespace(songs=songs, work=work, out=out, overlap=8, style=self.mix_style, ceiling=None,
                                  revise=0 if plain else self.revise_rounds, plain=plain or {}, fade_all=fade_all)
        if not args.revise:
            return cli.render_songs(args)
        from djai.lean.revise_loop import revise_render      # deferred: same reason
        revise_render(args)
        return json.loads((Path(out) / "mix_report.json").read_text())

    def clean_song(self, song: Path, track_dir: Path, target: Path) -> str:
        """``song`` as it may play in a clean mix, written to ``target`` (``djai.lean.clean_song``); what was done to it, in fixed words. ``ValueError`` when a part it
        needs is missing: the full recording is never written in its place."""
        import numpy as np      # deferred: the web layer must not load the audio stack at import

        from djai.lean import SAMPLE_RATE, audio_io, clean_song, djedit
        from djai.lean.analyze import load_stems
        from djai.lean.structure.prepare import SUNG_LINES
        paths = json.loads((track_dir / "analysis.json").read_text())["stems"]["paths"]
        mix = audio_io.load(song)
        parts = load_stems({k: Path(v) for k, v in paths.items()}, len(mix))
        if not {"drums", "bass", "vocals"} <= parts.keys() or not {"other", "melody"} & parts.keys():
            raise ValueError("a separated part of this song is missing")
        known = track_dir / SUNG_LINES
        made = clean_song.plan(json.loads(known.read_text(encoding="utf-8")) if known.is_file() else None, parts["vocals"], SAMPLE_RATE,
                               heard=tuple(w["word"] for w in djedit.load_words(track_dir)))
        others = sum(np.asarray(x, np.float32) for k, x in parts.items() if k != "vocals")
        # The voice part in the job's folder first: the mixer reads it too (it takes a clashing voice out of a song by subtracting it, which would put a word back in)
        voice = parts["vocals"] * clean_song.gate(made, len(mix), SAMPLE_RATE)[:, None]
        audio_io.save_wav(track_dir / "clean_vocals.wav", voice, SAMPLE_RATE)
        record = json.loads((track_dir / "analysis.json").read_text())
        record["stems"]["paths"]["vocals"] = str(track_dir / "clean_vocals.wav")
        (track_dir / "analysis.json").write_text(json.dumps(record))
        audio_io.save_wav(target, clean_song.render(mix, others, made, SAMPLE_RATE), SAMPLE_RATE)
        return made.kind

    def critique(self, out: Path, work_dirs: list[Path]) -> dict:
        """The engine's ears (``djai.lean.ears.critique``) on the rendered mix; writes
        ``out/critique.json`` + ``critique.md``."""
        cj, log, mp3 = Path(out) / "critique.json", Path(out) / "revise_log.json", Path(out) / "mix.mp3"
        if cj.is_file() and log.is_file() and mp3.is_file() and cj.stat().st_mtime >= mp3.stat().st_mtime:
            try:      # the revise loop already judged this very render (its best round)
                return json.loads(cj.read_text())
            except ValueError:
                pass
        from djai.lean.ears import critique      # deferred: the web layer must not load the audio stack at import
        return critique(out, work_dirs=[str(w) for w in work_dirs])
