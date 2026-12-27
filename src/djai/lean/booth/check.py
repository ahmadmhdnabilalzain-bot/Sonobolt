"""The independent check of a finished booth mix (DJAI-549, 556): what can be measured on the audio itself.

``check_mix(mix, rate, plan, channels)`` returns one ``groove_types.Check`` a fault. It takes nothing from the booth's code:
the plan says where bars, decks and joins are meant to be, and the audio says what happened.

``plan``: ``{"bars": [frame of every bar line, bar 1 first; an end line is optional], "bpm": [...],
"decks": [{"song", "from_bar", "to_bar", "channel"?}], "joins": [{"from_bar", "to_bar"}]}``. Bars count from 1 and ``to_bar``
is NOT included. ``channels``: ``{"<channel>.<vocals|bass|drums|other>": audio as long as the mix}``; a deck's channel is its
``channel``, else its place in ``decks`` counted from 1.

The limits, written before any test (27 December 2026); all are first choices, none judged by a listener:

* ``grid``      drum hits against the nearest sixteenth of the bar lines: median offset of any 8 bars at most 15 ms.
* ``flam``      two decks' kicks 10 to 70 ms apart: fewer than 3 such pairs in any 4 bars.
* ``two_basses``  two decks' bass (30 to 150 Hz, within 15 dB of the mix's loud low end) together at most one bar on end.
* ``two_voices``  two decks' voices (within 18 dB of the mix's loud level) together at most 1.0 s on end.
* ``key_clash``   in an overlap, bars where the two melodies sit a semitone apart (that share over 0.7 of semitone plus
  unison): fewer than 2.
* ``level_jump``  neighbouring bars (K-weighted) at most 6 dB apart.
* ``song_level``  8 bars before a join against 8 bars after it: at most 3 dB apart.
* ``hole``      nowhere 25 dB under the two bars around for longer than half a beat.
* ``click``     no lone spike within 30 ms of a deck's start or end, a join or its end (``file_check``'s spike score).
* ``true_peak``   at most -1 dBTP.
* ``word_cut``    no deck's voice stops dead at its exit (sounding in the 150 ms before, 25 dB down right after).

A check without what it needs is ``judged`` False and ``passed`` False: never shown as a pass. Where no two decks sound
together, the overlap checks pass as such. ``at_s`` and ``bar`` give the worst place.

Limits of the method: a track shifted by a whole sixteenth passes ``grid``; a planned breakdown or stop is reported like
an unplanned one by ``level_jump`` and ``hole``, since the plan does not declare them; voices and basses are what the
separator put into those parts; the key measure is a rough chroma reading; a cut inside a word that keeps sounding
through an echo is not seen.
"""
