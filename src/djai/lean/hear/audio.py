"""Getting audio in: a path or an array becomes one ``Clip`` (stereo float32 at 44.1 kHz, never written anywhere).

Nothing here sends audio over a network. A path is decoded by ``audio_io.load`` (soundfile, else local FFmpeg).
Outputs call a clip "clip" (references "ref1", "ref2" ...) because a file name can be a song title and results may be
passed on to a language model that must see numbers and text only; ``names=True`` (CLI ``--names``) shows file names.
An array is taken as ``(frames,)`` or ``(frames, channels)`` at ``rate`` (channels last; more than two channels
keep the first two).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .. import SAMPLE_RATE, audio_io
from ..ears.common import resample

RATE = SAMPLE_RATE          # analysis rate of every measurement in this package
MAX_SECONDS = 1800.0        # refuse longer input: memory and time are meant for songs and mixes, not days of audio
MIN_SECONDS = 0.05


class HearError(ValueError):
    """Input the listener cannot use (missing file, empty or non-finite audio, over the length limit)."""


@dataclass
class Clip:
    stereo: np.ndarray                        # (frames, 2) float32 at RATE
    name: str = "clip"                        # what outputs call it; a file's own name only when the caller asks (names=True)
    source_rate: int = RATE
    source_channels: int = 2
    cache: dict = field(default_factory=dict, repr=False)

    @property
    def rate(self) -> int:
        return RATE

    @property
    def mono(self) -> np.ndarray:
        if "mono" not in self.cache:
            self.cache["mono"] = self.stereo.mean(axis=1).astype(np.float32)
        return self.cache["mono"]

    @property
    def duration(self) -> float:
        return len(self.stereo) / RATE

    def at(self, rate: int) -> np.ndarray:
        """Mono copy at another rate (cached)."""
        key = ("mono", rate)
        if key not in self.cache:
            self.cache[key] = resample(self.mono, RATE, rate)
        return self.cache[key]

    def part(self, start: float, end: float) -> "Clip":
        a, b = int(max(0.0, start) * RATE), int(min(self.duration, end) * RATE)
        return Clip(self.stereo[a:b], self.name, self.source_rate, self.source_channels)


def _check(x: np.ndarray) -> np.ndarray:
    if x.size == 0:
        raise HearError("The audio is empty.")
    if not np.isfinite(x).all():
        raise HearError("The audio holds NaN or infinite samples.")
    return x


def load_clip(src, rate: int | None = None, *, start: float | None = None, end: float | None = None,
              max_seconds: float = MAX_SECONDS, names: bool = False, label: str = "clip") -> Clip:
    """A ``Clip`` from a path, an array (with ``rate``, or as an ``(array, rate)`` pair) or a ``Clip``, optionally cropped."""
    if isinstance(src, tuple) and len(src) == 2 and not isinstance(src[0], (str, Path)):
        src, rate = src[0], int(src[1])         # (array, rate) pair
    if isinstance(src, Clip):
        clip = src
    elif isinstance(src, (str, Path)):
        path = Path(src)
        if not path.is_file():
            raise HearError("No such audio file.")
        try:
            data = audio_io.load(path, RATE)
        except Exception as exc:          # decoder failures differ (soundfile, ffmpeg); one plain message
            raise HearError("Could not decode the audio file.") from exc
        clip = Clip(_check(data), path.name if names else label, RATE, 2)
    else:
        x = np.asarray(src)
        if x.ndim not in (1, 2) or x.dtype.kind not in "fiu":
            raise HearError("An audio array must be (frames,) or (frames, channels) of numbers.")
        if not rate or rate < 8000:
            raise HearError("An audio array needs its sample rate (at least 8000 Hz).")
        x = _check(x.astype(np.float32))
        channels = 1 if x.ndim == 1 else x.shape[1]
        if x.ndim == 1:
            stereo = np.stack([x, x], axis=1)
        elif channels == 1:
            stereo = np.repeat(x, 2, axis=1)
        else:
            stereo = x[:, :2]
        clip = Clip(resample(stereo, int(rate), RATE).astype(np.float32), label, int(rate), channels)
    if start is not None or end is not None:
        clip = clip.part(start or 0.0, end if end is not None else clip.duration)
    if clip.duration < MIN_SECONDS:
        raise HearError("Less than 50 ms of audio: nothing to listen to.")
    if clip.duration > max_seconds:
        raise HearError(f"Longer than {max_seconds:.0f} s: crop it first (start/end).")
    return clip
