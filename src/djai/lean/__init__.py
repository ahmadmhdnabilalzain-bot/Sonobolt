"""Lean DJ mixing pipeline (DJAI-049/050).

A small, direct path from ordinary recordings to a beat-aligned DJ mix:

* ``grid``     – beat/bar grid from Beat This! estimates
* ``stems_local`` – BS-RoFormer four-stem separation on this machine
                    (``web.stems`` fetches stems from MVSEP instead when that backend is enabled)
* ``lyrics``   – faster-whisper word timestamps on the vocal stem
* ``sections`` – chorus occurrences from bar self-similarity + repeated lyrics
* ``intro``    – eight-bar instrumental intro built from the song's own stems
* ``mix``      – plan + render overlapping decks, bass exchange, tempo meet,
                 one uniform gain to a true-peak ceiling

All estimates are heuristics with stated limits; nothing here certifies
musical quality. Analyses are cached per track in a work directory.
"""

import logging
import sys

SAMPLE_RATE = 44100

# Owner's rule (2 Dec 2026, DJAI-321): a recording under a minute is not a song; the system refuses it before any
# stem separation. One constant for the engine and the web app (web.pipeline re-exports it).
MIN_SONG_SECONDS = 60.0


class SongTooShort(ValueError):
    """The recording is shorter than ``MIN_SONG_SECONDS``: not a song, refused before any separation or analysis."""


class ModelError(RuntimeError):
    """A stem model could not be fetched, loaded or run: the server's fault, never the song's. Here because the
    web layer must name it without importing the audio stack."""


class _PrintLikeHandler(logging.Handler):
    """Log lines go wherever ``print`` would send them at that moment: ``web.jobs`` swaps
    ``sys.stdout`` to fill each job's log. Warnings and errors go to stderr."""

    def emit(self, record: logging.LogRecord) -> None:
        try:
            stream = sys.stderr if record.levelno >= logging.WARNING else sys.stdout
            print(self.format(record), file=stream, flush=True)
        except Exception:     # noqa: BLE001 - logging must never break a render
            self.handleError(record)


_log = logging.getLogger("djai.lean")
_log.setLevel(logging.INFO)
_log.addHandler(_PrintLikeHandler())
