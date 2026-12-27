"""The DJ agent's booth (DJAI-550, 554, 556): decks, mixer, effects and a turntable, played from a written score.

``score``   what the agent writes, checked and turned into frames. Every refusal says what and where.
``song``    a song as the decks hold it: one exact tempo, four parts, bar positions by arithmetic.
``engine``  puts a score on ``lean.daw`` and renders all of it or only some bars.
``turntable``  the record and the crossfader for scratches.

He counts bars and beats from 1. A place is a number: 17 is beat 1 of bar 17, 17.25 is beat 2, 17.5 is beat 3.
The code stays 0-based and converts in ``score.frame`` and ``song.DeckSong.at`` only.
"""
