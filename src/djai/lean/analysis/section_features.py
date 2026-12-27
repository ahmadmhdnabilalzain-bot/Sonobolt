"""Per-bar measurements for ``section_finder``: the song on its bar grid, from the mix and, when they are there, its
stems; kept on disk if a cache folder is given.

A prepared booth song has a folder with ``song.json`` (``bpm``, ``beat0`` in samples, ``bars``) and ``vocals``,
``drums``, ``bass`` and ``other`` as ``.npy`` (samples x channels, int16 times ``scale``), at 44.1 kHz.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np

from .. import audio_io, grid, phrases

RATE = 22050
BOOTH_RATE = 44100
STEMS = ("vocals", "drums", "bass", "other")
VERSION = 3                  # raise when a measurement changes: old cache files are then not read


def booth_grid(folder: Path) -> tuple[np.ndarray, int]:
    """``(downbeat times, beats per bar)`` of a prepared song's known grid."""
    song = json.loads((Path(folder) / "song.json").read_text(encoding="utf-8"))
    start = float(song["beat0"]) / BOOTH_RATE
    return start + np.arange(int(song["bars"]) + 1) * 240.0 / float(song["bpm"]), 4


def booth_stems(folder: Path) -> dict[str, np.ndarray]:
    """The stems a prepared song has, mono at ``RATE``."""
    from scipy.signal import resample_poly

    song = json.loads((Path(folder) / "song.json").read_text(encoding="utf-8"))
    out = {}
    for name in STEMS:
        path = Path(folder) / f"{name}.npy"
        if not path.is_file():
            continue
        x = np.load(path, mmap_mode="r")
        mono = np.asarray(x, np.float32)
        mono = mono.mean(axis=1) if mono.ndim == 2 else mono
        if x.dtype == np.int16:
            mono = mono * float(song["scale"])
        out[name] = resample_poly(mono, 1, BOOTH_RATE // RATE).astype(np.float32)
    return out


def _hits_per_beat(x: np.ndarray, rate: int, bars: np.ndarray, beats_per_bar: int) -> np.ndarray:
    """Note and drum attacks per beat in every bar: what tells a roll before a drop."""
    import librosa     # deferred: heavy, only the feature extraction needs it

    onsets = librosa.onset.onset_detect(y=np.asarray(x, np.float32), sr=rate, units="time")
    return np.histogram(onsets, bins=bars)[0] / beats_per_bar


def closed_bars(downbeats, duration: float) -> np.ndarray:
    """Downbeats inside the audio, closed by its end (a last piece of under half a bar joins the bar before it)."""
    bars = np.asarray(downbeats, float)
    bars = bars[(bars >= 0) & (bars < duration)]
    if len(bars) >= 2 and duration - bars[-1] >= 0.5 * np.median(np.diff(bars)):
        bars = np.append(bars, duration)
    elif len(bars):
        bars[-1] = duration
    return bars


def measure(x: np.ndarray, rate: int, bars: np.ndarray, *, beats_per_bar: int = 4,
            stems: dict | None = None) -> dict:
    """``phrases.audio_features`` of the mix, plus ``hit_rate``. With stems: their levels and singing share, ``other_db``
    and ``voice_db``, the harmony and colour of the backing (``inst_chroma``, ``inst_timbre``: bass and other) and the
    harmony of the voice alone (``voice_chroma``)."""
    stems = {k: v for k, v in (stems or {}).items() if v is not None}
    feat = phrases.audio_features(x, rate, bars, beats_per_bar=beats_per_bar, stems=stems or None)
    feat["hit_rate"] = _hits_per_beat(x, rate, bars, beats_per_bar)
    backing = [np.asarray(v, np.float32) for k, v in stems.items() if k in ("bass", "other")]
    if backing:
        n = min(len(b) for b in backing)
        part = phrases.audio_features(sum(b[:n] for b in backing), rate, bars, beats_per_bar=beats_per_bar)
        feat["inst_chroma"], feat["inst_timbre"] = part["chroma"], part["timbre"]
    for name, key in (("vocals", "voice"), ("other", "other")):
        if name in stems:
            part = phrases.audio_features(stems[name], rate, bars, beats_per_bar=beats_per_bar)
            feat[f"{key}_db"] = part["mix_db"]
            if key == "voice":
                feat["voice_chroma"] = part["chroma"]
    return feat


def _stamp(path: Path) -> str:
    st = path.stat()
    return f"{path.resolve()}:{st.st_size}:{st.st_mtime_ns}"


def measure_file(path: str | Path, *, booth: Path | None = None, stems: bool = True,
                 cache: Path | None = None) -> tuple[dict, np.ndarray, int, float]:
    """``(features, bars, beats per bar, seconds)`` for a file. ``booth`` is the song's prepared folder: its grid is
    used as it is and, unless ``stems`` is False, its stems are read; without it the beats are tracked here and only the mix is heard."""
    path = Path(path)
    store = None
    if cache is not None:
        used = [path] + ([booth / "song.json", *(booth / f"{s}.npy" for s in STEMS)] if booth else [])
        key = "|".join([str(VERSION), str(stems)] + [_stamp(p) for p in used if p.is_file()])
        store = Path(cache) / f"{path.stem}-{hashlib.sha1(key.encode()).hexdigest()[:12]}.npz"
        if store.is_file():
            with np.load(store) as z:
                feat = {k: z[k] for k in z.files if not k.startswith("_")}
                return feat, z["_bars"], int(z["_bpb"]), float(z["_seconds"])
    x = audio_io.load(path, RATE).mean(axis=1)
    seconds = len(x) / RATE
    if booth:
        downbeats, per_bar = booth_grid(booth)
    else:
        beats, downbeats = grid.estimate_beats(str(path))
        per_bar = int(round(np.median(np.diff(np.searchsorted(beats, downbeats))))) if len(downbeats) > 2 else 4
    per_bar = max(1, per_bar)
    bars = closed_bars(downbeats, seconds)
    feat = measure(x, RATE, bars, beats_per_bar=per_bar, stems=booth_stems(booth) if booth and stems else None) \
        if len(bars) >= 3 else {}
    if store is not None:
        store.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(store, _bars=bars, _bpb=per_bar, _seconds=seconds, **feat)
    return feat, bars, per_bar, seconds
