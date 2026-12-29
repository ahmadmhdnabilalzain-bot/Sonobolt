"""A scratch may reach as far along the record as the hand gets in its time (SONOBOLT-VS-PRO; DJAI-639)."""
from __future__ import annotations

import numpy as np

from djai.lean.booth import engine
from test_lean_booth_controls import BAR, _tones


def test_a_pull_twelve_seconds_along_the_record_still_sounds():
    songs = {"01": _tones("01", bars=16)}
    spec = {"beats": 8, "moves": [{"at": 1, "beats": 8, "from_ms": 0, "to_ms": 12000, "shape": "motor"}], "fader": [[1, 9]]}
    score = {"bars": 4, "tempo": [[1, 120]], "plays": [], "scratches": [
        {"at": 1, "song": "01", "part": "music", "cue_bar": 2, "spec": spec, "level": 0}]}
    done = engine.render(score, songs, limit=False)
    assert done.receipts[0]["refused"] is None, done.receipts[0]["refused"]
    last = np.abs(done.audio[int(1.7 * BAR):int(1.9 * BAR)]).max()           # near 11 s along the record
    assert last > 0.1 * np.abs(done.audio).max()
