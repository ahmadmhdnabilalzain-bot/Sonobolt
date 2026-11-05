"""Read-only view of a prepared track directory: grid, stems, words, per-bar levels."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path

import librosa
import numpy as np

SR = 22050
STEMS_DIRS = ("stems/aligned", "stems/mvsep", "stems")


def bar_index(beats: np.ndarray, bars: np.ndarray) -> np.ndarray:
    """Bar of each beat. Pickup beats before the first downbeat count as bar 0."""
    return np.maximum(np.searchsorted(bars, beats + 1e-3, side="right") - 1, 0)


def beat_positions(beats: np.ndarray, bars: np.ndarray, beats_per_bar: int) -> np.ndarray:
    """Beat index inside its bar, 0 = downbeat. Pickup beats count back from the first downbeat."""
    first = np.searchsorted(beats, bars - 1e-3)
    of_bar = np.searchsorted(bars, beats + 1e-3, side="right") - 1
    start = np.where(of_bar >= 0, first[np.maximum(of_bar, 0)], first[0])
    return (np.arange(len(beats)) - start) % beats_per_bar


def music_path(track_dir: str | Path) -> Path:
    """Where a track's ``analyze_track`` result is: beside the track, else the older ``out/music_NN.json`` of a batch run."""
    t = Path(track_dir)
    here, older = t / "music.json", t.parent.parent / "out" / f"music_{t.name}.json"
    return here if here.exists() or not older.exists() else older


@dataclass
class Track:
    """A ``tracks/NN`` directory. Paths inside analysis.json are relative to the work directory."""
    path: Path
    record: dict = field(repr=False)
    structure: dict = field(repr=False)

    @classmethod
    def open(cls, path: str | Path) -> "Track":
        path = Path(path)
        record = json.loads((path / "analysis.json").read_text(encoding="utf-8"))
        s = path / "structure.json"
        return cls(path, record, json.loads(s.read_text(encoding="utf-8")) if s.exists() else {})

    @cached_property
    def beats(self) -> np.ndarray:
        return np.asarray(self.record["grid"]["beats"], float)

    @cached_property
    def bars(self) -> np.ndarray:
        return np.asarray(self.record["grid"]["bars"], float)

    @property
    def beats_per_bar(self) -> int:
        return int(self.record["grid"]["beats_per_bar"])

    @property
    def duration(self) -> float:
        return float(self.record["source"]["duration_s"])

    @cached_property
    def bar_of_beat(self) -> np.ndarray:
        return bar_index(self.beats, self.bars)

    @cached_property
    def beat_position(self) -> np.ndarray:
        return beat_positions(self.beats, self.bars, self.beats_per_bar)

    def bar_time(self, bar: int) -> float:
        return float(self.bars[bar]) if bar < len(self.bars) else self.duration

    def stem_path(self, name: str) -> Path | None:
        rel = self.record.get("stems", {}).get("paths", {}).get(name)
        cands = [self.path.parent.parent / rel.replace("\\", "/")] if rel else []
        cands += [self.path / d / f"{name}.wav" for d in STEMS_DIRS]
        return next((c for c in cands if c.is_file()), None)

    def stem(self, name: str, start_s: float = 0.0, end_s: float | None = None) -> np.ndarray | None:
        """Mono float audio of one stem at ``SR``; None when the stem is missing."""
        p = self.stem_path(name)
        if p is None:
            return None
        dur = None if end_s is None else max(end_s - start_s, 0.0)
        return librosa.load(str(p), sr=SR, mono=True, offset=start_s, duration=dur)[0]

    def mixed_stems(self, names: tuple[str, ...], start_s: float = 0.0, end_s: float | None = None) -> np.ndarray:
        parts = [y for y in (self.stem(n, start_s, end_s) for n in names) if y is not None]
        if not parts:
            raise FileNotFoundError(f"no stems {names} in {self.path}")
        n = min(len(y) for y in parts)
        return sum(y[:n] for y in parts)

    def words(self) -> list[dict]:
        """Whisper words of the vocal stem. In memory only: lyrics never reach an output file."""
        names = ["asr_mvsep.json", "asr.json"] if self.record.get("stems", {}).get("provider") == "MVSEP" \
            else ["asr.json", "asr_mvsep.json"]
        for n in names:
            p = self.path / n
            if p.exists():
                return json.loads(p.read_text(encoding="utf-8")).get("words", [])
        return []

    def bar_levels(self) -> dict:
        b = self.record.get("bars", {})
        return {k: np.asarray(b.get(k, []), float) for k in ("mix_db", "vocal_db", "vocal_active")}

    def sections(self) -> list[dict]:
        return self.structure.get("sections", [])
