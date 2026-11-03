"""Lean DJ mixing pipeline (DJAI-049/050).

A small, direct path from ordinary recordings to a beat-aligned DJ mix:

* ``grid``     – beat/bar grid from Beat This! estimates
* ``stems``    – HTDemucs four-stem separation (cached on disk)
* ``lyrics``   – faster-whisper word timestamps on the vocal stem
* ``sections`` – chorus occurrences from bar self-similarity + repeated lyrics
* ``intro``    – eight-bar instrumental intro built from the song's own stems
* ``mix``      – plan + render overlapping decks, bass exchange, tempo meet,
                 one uniform gain to a true-peak ceiling

All estimates are heuristics with stated limits; nothing here certifies
musical quality. Analyses are cached per track in a work directory.
"""

SAMPLE_RATE = 44100
