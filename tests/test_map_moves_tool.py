"""``tools/ops/map_moves.py``: the map-move check over many songs, numbers only."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/ops"))
import map_moves  # noqa: E402


def test_each_song_is_one_line_of_numbers(tmp_path, capsys, monkeypatch):
    drums = tmp_path / "a name that must not be shown.wav"
    sf.write(drums, np.zeros((44100, 2), np.float32), 44100)
    told = tmp_path / "qa.json"
    told.write_text(json.dumps({"one_tempo": {"source_map": [[0.0, 0.0], [2.0, 2.0]]}}))
    found = {"verdict": "fault", "read": 9, "unknown": [1], "off": [{"song_bar": 8, "map_ms": -197.5, "hits_ms": -47.8, "around": [9]}]}
    monkeypatch.setattr(map_moves.uneven, "moves", lambda audio, rate, clock: found if len(clock) == 2 else None)
    assert map_moves.main(["86", str(drums), str(told), "90", str(drums), str(tmp_path / "missing.json")]) == 1
    out = capsys.readouterr().out.splitlines()
    assert out == ["86 fault, 9 of 2 bar lines read; song bar 8: map -198 ms, drummer -48 ms, around 9", "90 not read (FileNotFoundError)"]
