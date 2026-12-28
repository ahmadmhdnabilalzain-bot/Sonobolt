"""A song of a groove mix with no made intro: it enters with its own opening (DJAI-658: no customer song is left out
because its intro is held or cannot be built).

The deck keeps the mixer's layout, ``INTRO_BARS`` bars before the song's line. The line is the bar where the voice
first sings (bar ``INTRO_BARS`` of a song nobody sings in), so verse 1 is never skipped; the bars before it are the
song's own opening, on its own bar grid, at its own tempo. A song whose voice starts sooner has silence in front
(``silent_bars``) while the song before it plays out; the first song of a mix starts past that silence."""
from __future__ import annotations

from pathlib import Path

import numpy as np

from . import SAMPLE_RATE, standard_level
from .analyze import NO_VOCAL_ENTRY, grid_of, load_stems
from .audio_io import load
from .limiter import true_peak_db
from .loudness import _lufs
from .mix.deck import ENTRY_BASS_BARS, EXIT_STEM_BARS, INTRO_BARS, Deck

ASSUMED_BPM = 120.0             # only when no beat grid could be measured: said in the reason
BEATS = 4
EXIT_BARS = 32                  # a song with no chorus known hands over this many bars after its line
PEAK_DBTP = -1.0
NO_GRID = f"no beat grid could be measured, so a {ASSUMED_BPM:g} BPM grid is assumed and the song is not beat-matched"


def _lines(rec: dict | None, duration_s: float) -> tuple[np.ndarray, float, int, bool]:
    """``(bar starts in seconds, bpm, beats per bar, measured)``."""
    try:
        grid = grid_of(rec)
        bars, period = np.asarray(grid.bars, float), float(grid.bar_period)
        bars = bars[(bars >= 0) & (bars < duration_s)]
        if len(bars) >= 2 and period > 0:
            while bars[-1] + period < duration_s:
                bars = np.append(bars, bars[-1] + period)
            return bars, float(grid.bpm), int(grid.beats_per_bar), True
    except (KeyError, TypeError, ValueError, IndexError, AttributeError):
        pass
    period = BEATS * 60.0 / ASSUMED_BPM
    return np.arange(0.0, max(duration_s, period), period), ASSUMED_BPM, BEATS, False


def _line_bar(rec: dict | None, bars: int) -> int:
    """The song bar the made part of the mix hands to the song: where its voice starts, else after eight bars."""
    sung = (rec or {}).get("first_vocal_bar")
    nobody = ((rec or {}).get("vocal_entry") or {}).get("note") == NO_VOCAL_ENTRY
    if sung is None or nobody:
        return min(INTRO_BARS, bars - 1)
    return int(np.clip(sung, 0, bars - 1))


def _stems(rec: dict | None, frames: int) -> dict:
    """The song's separated parts; silence for one that is not there (the analysis failed before or after them)."""
    try:
        found = load_stems({k: Path(v) for k, v in rec["stems"]["paths"].items()}, frames)
    except MemoryError:
        raise
    except Exception:          # noqa: BLE001 -- a missing or damaged part costs the part, never the song
        found = {}
    return {k: found.get(k, np.zeros((frames, 2), np.float32)) for k in ("drums", "bass", "vocals")}


def _gain(x: np.ndarray, rate: int) -> float:
    """To the groove mixes' one loudness, never past the peak ceiling."""
    loud = _lufs(x, rate)
    if loud is None or not np.isfinite(loud):
        return 1.0
    gain_db = min(standard_level.TARGET_LUFS - loud, PEAK_DBTP - true_peak_db(x))
    return float(10 ** (gain_db / 20))


def deck(path: Path, rec: dict | None, reason: str, *, last: bool = False, rate: int = SAMPLE_RATE) -> Deck:
    """The deck of ``path`` entering with its own opening. ``rec``: its analysis, or None when there is none."""
    mix = load(path, rate)
    starts, bpm, beats, measured = _lines(rec, len(mix) / rate)
    frames = [int(round(t * rate)) for t in starts]
    line = _line_bar(rec, len(frames))
    first = max(0, line - INTRO_BARS)                # the song bar the deck starts on
    pad = max(0, INTRO_BARS - (line - first))        # silent bars in front, when the voice starts early
    bar = int(round(beats * 60.0 / bpm * rate))
    # with silence in front, what sounds before the first downbeat (a pickup) takes the end of it: nothing is lost
    a = 0 if pad and first == 0 else frames[first]
    lead = max(0, pad * bar - (frames[first] - a))
    stems = _stems(rec, len(mix))
    gain = np.float32(_gain(mix, rate))

    def lay(x: np.ndarray) -> np.ndarray:
        return np.concatenate((np.zeros((lead, 2), np.float32), x[a:])).astype(np.float32) * gain

    pcm, vocals = lay(mix), lay(stems["vocals"])
    shift = lead - a                                  # song frame + shift = deck frame
    lines = [k * bar for k in range(pad)] + [f + shift for f in frames[first:]]
    lines = [n for n in lines if 0 <= n < len(pcm)]
    cue = INTRO_BARS
    while len(lines) < cue + 2:                       # a very short song: silence after it, so the mixer has its bars
        lines.append(lines[-1] + bar)
    if len(pcm) < lines[-1] + bar:
        tail = np.zeros((lines[-1] + bar - len(pcm), 2), np.float32)
        pcm, vocals = np.concatenate((pcm, tail)), np.concatenate((vocals, tail))
    info = {"style": "groove", "own_opening": reason if measured else f"{reason}; {NO_GRID}", "cue_bar": line,
            "pickup_frames": 0, "silent_bars": pad, "song_gain_db": round(float(20 * np.log10(gain)), 2)}
    made = Deck(name=path.stem, mix=pcm, vocals=vocals, bar_frames=lines, bpm=bpm, beats_per_bar=beats, info=info)
    bass, drums = lay(stems["bass"]), lay(stems["drums"])
    if cue + ENTRY_BASS_BARS < len(lines):
        made.entry_bass = {"start": lines[cue], "bass": bass[lines[cue]:lines[cue + ENTRY_BASS_BARS]]}
    if last:
        if lines[-1] < len(made.mix):
            made.bar_frames = [*lines, len(made.mix)]
        made.info["played_s"] = round(len(made.mix) / rate, 2)
        return made
    occurrences = ((rec or {}).get("chorus") or {}).get("occurrences") or []
    chorus = occurrences[min(1, len(occurrences) - 1)]["end_bar"] if occurrences else None
    end = chorus if chorus is not None and chorus > line + 4 else line + EXIT_BARS
    out = min(max(cue + (end - line), cue + 1), len(lines) - 1)
    made.exit_bar = out
    x, y = lines[max(cue, out - EXIT_STEM_BARS)], lines[min(out + 1, len(lines) - 1)]
    made.exit_stems = {"start": x, "drums": drums[x:y], "bass": bass[x:y]}
    made.info["exit"] = {"source_bar": line + out - cue, "prepared_bar": out, "style": "groove",
                         "policy": "end of a chorus" if end == chorus else "no chorus known: a fixed number of bars"}
    made.info["played_s"] = round((lines[out] - lines[0]) / rate, 2)
    return made
