"""The booth's screen: decks, waveforms, stems, mixer and faders moving in a browser while a rendered mix plays
(DJAI-560). Read only: it changes nothing in the mix.

``python -m djai.lean.booth.screen SCORE.json --songs DIR --run RUN_DIR`` writes ``RUN_DIR/screen/``; serve that folder
(``python -m http.server -d RUN_DIR/screen``) and open it.

What moves comes from the score and the receipt; the waveforms are read from the song folders. The score has no
crossfader, so the one drawn is the balance of the channel levels, and it is labelled so. Meters are drawn from the
waveforms and the written levels, not measured on the mix.
"""
