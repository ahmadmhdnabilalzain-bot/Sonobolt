"""The map that takes back the bar lines the map moves and the drummer does not: offered only where there are such, beside the others."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np

from djai.lean import bar_mend, uneven

RATE = 22050


def clicks(places, seconds=50.0):
    x = np.zeros(int(seconds * RATE), np.float32)
    click = (np.sin(2 * np.pi * 60 * np.arange(1500) / RATE) * np.exp(-np.arange(1500) / 300)).astype(np.float32)
    for at in places:
        x[int(at * RATE) : int(at * RATE) + len(click)] += click
    return x


def test_a_bar_line_the_map_alone_moves_is_put_back_on_the_drummer():
    drums = clicks(1.0 + 0.5 * np.arange(96))                                     # a steady drummer
    clock = [[2.0 * k, 1.0 + 2.0 * k + (0.1 if k == 10 else 0.0)] for k in range(24)]     # the map alone moves the line of bar 11
    found = uneven.moves(drums, RATE, clock)
    assert [row["song_bar"] for row in found["off"]] == [11]
    at, late = bar_mend.taken_back(clock, found)
    # as ``remake`` applies a correction: beat j plays what was heard ``late`` beats after it
    source = np.interp(np.arange(96), 4 * np.arange(24), [row[1] for row in clock])
    bent = np.interp(np.arange(96) + np.interp(source, at, late), np.arange(96), source)
    assert abs(bent[40] - 21.0) < 0.012
    assert np.abs(bent[[36, 44]] - source[[36, 44]]).max() < 1e-9                 # the lines beside it stay


def fake_build(monkeypatch, off: bool):
    made = []

    def remake(*args, **kwargs):
        made.append(kwargs.get("nudges", ()))
        return SimpleNamespace(bpm=120.0, rate=100, beat0=0, bars=2, stems={"drums": np.zeros((100, 2))},
                               report={"source_s": [0.5 * k for k in range(8)], "reasons": [], "confidence": "high"})

    monkeypatch.setattr(bar_mend, "remake", remake)
    monkeypatch.setattr(bar_mend, "checked", lambda song, track=None: [])
    monkeypatch.setattr(bar_mend, "summary", lambda v, n: {"off": [], "disputed": [], "not_judged": [], "verdict": "not proven", "mended_rounds": n})
    monkeypatch.setattr(bar_mend, "steadied", lambda *a: (np.zeros(2), np.zeros(1), {"used": False, "steady": False, "score": 0.0, "bpm": 120.0, "tracked_bpm": 120.0}))
    monkeypatch.setattr(bar_mend, "_drift", lambda song: 0.0)
    monkeypatch.setattr(bar_mend.quantise, "read", lambda *a: SimpleNamespace(p95_ms=0.0, missed_bars=()))
    monkeypatch.setattr(bar_mend.pulse, "score_at", lambda *a: 2.0)
    monkeypatch.setattr(bar_mend.half_beat, "read", lambda *a: SimpleNamespace(verdict="on", leans={}))
    monkeypatch.setattr(bar_mend.beat_one, "read", lambda *a: SimpleNamespace(shift=0, margin=0.3, known=True, first_choices={}))
    monkeypatch.setattr(bar_mend, "damage", lambda *a: (0, 0))
    row = {"song_bar": 2, "map_ms": 100.0, "hits_ms": 0.0, "around": []}
    monkeypatch.setattr(bar_mend.uneven, "moves", lambda *a: {"off": [row] if off else [], "lines": {1: (0.1, 0.0)} if off else {}})
    return made


def test_the_held_map_is_offered_first_where_the_map_moves_alone_and_not_otherwise(monkeypatch):
    for off in (False, True):
        made = fake_build(monkeypatch, off)
        others: list = []
        bar_mend.remake_mended(None, {"drums": np.zeros((100, 2))}, [], [], 100, others=others)
        assert [name for name, _ in others] == (["held_to_drums"] if off else [])
    song = others[0][1]()
    assert len(made) == 2 and len(made[-1]) == 1                                  # the chosen map's build, with the one correction on top
    assert song.report["pulse"]["map"] == "held_to_drums"
