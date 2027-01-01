"""Reading a song from zero (DJAI-713, row 11): beat line and swing, bass line, peak and dips, the second choice."""
from __future__ import annotations

import numpy as np
import pytest

from djai.lean.booth.song import DeckSong
from djai.lean.producer import reading

RATE, BPM, BARS = 44100, 120.0, 16
BAR, STEP = 2.0, 0.125


def click(level=0.4, seed=0):
    return (level * np.random.default_rng(seed).standard_normal(900) * np.exp(-np.arange(900) / 120)).astype(np.float32)


def thump(level=0.6):
    t = np.arange(int(0.12 * RATE)) / RATE
    return (level * np.sin(2 * np.pi * 55 * t) * np.exp(-t * 30)).astype(np.float32)


def bass_note(midi, seconds, level=0.3):
    t = np.arange(int(seconds * RATE)) / RATE
    hz = 440 * 2 ** ((midi - 69) / 12)
    x = np.sin(2 * np.pi * hz * t) + 0.4 * np.sin(4 * np.pi * hz * t)
    return (level * x * np.minimum(1, np.minimum(t / 0.008, t[::-1] / 0.015))).astype(np.float32)


def place(out, x, at):
    a = int(round(at * RATE))
    out[a:a + len(x)] += x[:len(out) - a]


# one bar of bass: (sixteenth, sixteenths, midi): root, fifth, root, a walk; nothing in the second half of bar 5
BASS = [(0, 3, 31), (4, 2, 38), (6, 2, 31), (10, 2, 34), (12, 4, 36)]


def made(early_from=8, early_ms=20.0, swing_ms=18.0):
    n = int(BARS * BAR * RATE) + RATE // 5
    drums, bass, other, voice = (np.zeros(n, np.float32) for _ in range(4))
    for bar in range(BARS):
        late = -early_ms / 1000 if bar >= early_from else 0.0
        for beat in range(4):
            place(drums, thump(), bar * BAR + beat * 0.5)                                     # the kick stays
            for sixteenth in (0, 1, 2, 3):                                                    # hats move, off ones swing
                swing = swing_ms / 1000 if sixteenth % 2 else 0.0
                place(drums, click(0.25, bar + sixteenth), bar * BAR + beat * 0.5 + sixteenth * STEP + late + swing)
        for at, long, midi in BASS:
            if bar == 4 and at >= 8:
                continue
            place(bass, bass_note(midi, long * STEP * 0.9), bar * BAR + at * STEP)
        if 10 <= bar < 12:                                                                    # the peak: loud and high
            for k in range(8):
                place(voice, bass_note(76 + k % 3, 0.22, 0.4), bar * BAR + k * 0.25)
        elif 2 <= bar < 10:
            for k in range(4):
                place(voice, bass_note(62 + k, 0.4, 0.12), bar * BAR + k * 0.5)
    quiet = slice(int(13 * BAR * RATE), int(14 * BAR * RATE))
    for x in (drums, bass):
        x[quiet] *= 0.1                                                                       # one bar of dip
    audio = {k: np.stack([v, v], 1) for k, v in (("drums", drums), ("bass", bass), ("other", other), ("vocals", voice),
                                                 ("mix", drums + bass + other + voice))}
    return DeckSong("11", BPM, 0, BARS, audio)


@pytest.fixture(scope="module")
def song():
    return made()


def test_the_beat_line_says_where_the_hats_slip_and_by_how_much(song):
    found = reading.beat_line(song)
    slips = [x for x in found["slips"] if x["part"] == "hats"]
    assert slips and slips[0]["from"] == 9 and slips[-1]["to"] == BARS + 1
    assert all(x["ms"] == pytest.approx(-20, abs=5) for x in slips)
    assert not [x for x in found["slips"] if x["part"] == "kick"]
    assert found["swing"]["e"] == pytest.approx(18, abs=5) and found["swing"]["a"] == pytest.approx(18, abs=5)
    assert abs(found["swing"]["and"]) <= 4
    assert reading.off_ms(found, 12, 2) == 0                                        # one part alone moves no start
    assert reading.off_note(found, 12, 2).startswith("unsure: only the hats")
    two = {**found, "slips": [*slips, {**slips[0], "part": "melody", "ms": -17.0}]}
    assert reading.off_ms(two, 12, 2) == pytest.approx(-18.5, abs=4) and reading.off_note(two, 12, 2) == ""
    assert reading.off_ms(two, 2, 2) == 0 and reading.off_note(two, 2, 2) == ""


def test_a_straight_song_has_no_slip_and_no_swing():
    found = reading.beat_line(made(early_ms=0, swing_ms=0))
    assert found["slips"] == [] and all(abs(v) <= 3 for v in found["swing"].values())


def test_the_bass_line_is_read_step_by_step_and_a_rest_stays_a_rest(song):
    found = reading.bass_line(song, 0)
    assert found["steps"] == 16 and len(found["bars"]) == BARS
    one = found["bars"][0]
    assert one["sure"] == "sure"
    assert one["cells"] == ["G1", "-", "-", ".", "D2", "-", "G1", "-", ".", ".", "Bb1", "-", "C2", "-", "-", "-"]
    assert found["bars"][4]["cells"][8:] == ["."] * 8


def test_the_peak_is_the_loud_high_passage_and_the_dip_is_said(song):
    peak = reading.peak(song, [], [])
    assert peak["from"] <= 11 < peak["to"] and peak["from"] >= 9 and "loud" in peak["why"]
    assert reading.dips(song) == [{"from": 14, "to": 15, "db": pytest.approx(-18, abs=5)}]


def figure(state="unsure", take_voice=0.9, notes=(), agree=0.7):
    return {"state": state, "why": ["every pass but one lies under singing"], "bars": 2, "take": [9, 11], "take_voice": take_voice,
            "notes": [list(n) for n in notes], "pitches": [[n[0], n[1], 1, 60, a] for n, a in zip(notes, [agree] * len(notes))]}


LOOP = {"bar": 9, "bars": 2, "where": [9, 13], "clean_start": True, "clean_end": True, "strength": 0.6}


def test_a_sure_figure_is_first_and_the_singer_second():
    got = reading.hook_choice(figure("sure"), {"sure": 0.4, "from": 5, "bars": 4}, [LOOP])
    assert got["first"] == "riff" and got["second"] == "sung" and [x["what"] for x in got["order"]] == ["riff", "sung", "loop", "peak"]


def test_an_unsure_figure_ends_in_the_records_own_bars_then_the_singer_then_a_sure_part():
    notes = [[1, 1, 2, "G4", 0.9], [1, 9, 2, "C5", 0.9], [1, 13, 2, "D5", 0.9]]
    got = reading.hook_choice(figure(take_voice=0.05, notes=notes, agree=0.95), {"sure": 0.4, "from": 5, "bars": 4}, [LOOP])
    assert [x["what"] for x in got["order"]] == ["recording", "sung", "part", "loop", "peak"]
    assert got["order"][0]["bars"] == [9, 11] and "no notes" in got["order"][0]["why"]
    part = got["order"][2]
    assert part["of_figure"] == 1 and part["notes"] == [n for n in notes]
    assert "under singing" in got["why"]


def test_a_figure_only_ever_under_singing_gives_no_recording_of_its_own():
    got = reading.hook_choice(figure(take_voice=0.85), {"sure": 0.9, "from": 122, "bars": 4}, [])
    assert got["first"] == "sung" and [x["what"] for x in got["order"]] == ["sung", "peak"]
    nothing = reading.hook_choice(None, None, [])
    assert nothing["first"] == "peak" and "no instrument figure" in nothing["why"] and nothing["second"] == "peak"


def test_the_best_loop_is_two_bars_sung_again_with_clean_edges():
    def loop(bar, bars, where, start, end, strength):
        return {"bar": bar, "bars": bars, "where": where, "clean_start": start, "clean_end": end, "strength": strength}

    loops = [loop(3, 1, [3, 7, 9, 11], True, True, 0.9), loop(5, 2, [5], True, True, 0.9), loop(9, 2, [9, 13], False, True, 0.8),
             loop(17, 2, [17, 25], True, True, 0.5)]
    best = reading.best_loop(loops)
    assert best["bar"] == 17 and best["state"] == "sure"
    assert reading.best_loop(loops[:3])["state"] == "unsure"


def test_one_command_splits_only_where_no_parts_are_given(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from djai.lean import splitter
    from djai.lean.booth import deck
    from djai.lean.producer import material

    split, made_from = [], []
    monkeypatch.setattr(splitter, "mega", lambda source, stems, **kw: split.append(stems))
    monkeypatch.setattr(material, "load", lambda folder: SimpleNamespace(text=lambda: "what he reads"))

    def make(recording, stems, out, no, **kw):
        made_from.append(stems)
        (out / no).mkdir(parents=True, exist_ok=True)
        return out / no

    monkeypatch.setattr(deck, "make", make)
    folder = reading.from_recording(tmp_path / "a.mp3", tmp_path, "7")
    assert split == [tmp_path / "7-split"] and made_from[0] == tmp_path / "7-split" / splitter.FOLDER / "mega"
    assert (folder / "material.txt").read_text() == "what he reads"
    reading.from_recording(tmp_path / "a.mp3", tmp_path, "8", stems=tmp_path / "parts")
    assert len(split) == 1 and made_from[1] == tmp_path / "parts"


def kicked(late_ms, scatter_ms=0.0, drift_ms=0.0, bars=16, beat0=4410):
    """Four on the floor, each kick ``late_ms`` after the grid ``beat0`` says."""
    t = np.arange(int(0.18 * RATE)) / RATE
    kick = (0.7 * np.exp(-22 * t) * np.sin(2 * np.pi * (45 * t + 1.6 * (1 - np.exp(-40 * t))))).astype(np.float32)
    drums = np.zeros(int(bars * BAR * RATE) + RATE, np.float32)
    rng = np.random.default_rng(4)
    for k in range(bars * 4):
        ms = late_ms + drift_ms * k / (bars * 4) + (rng.uniform(-scatter_ms, scatter_ms) if scatter_ms else 0.0)
        place(drums, kick, beat0 / RATE + k * 0.5 + ms / 1000)
    return DeckSong("12", BPM, beat0, bars, {k: np.stack([drums, drums], 1) for k in ("drums", "mix")})


def test_the_grid_is_put_where_the_records_kicks_are():
    found = reading.grid_fit(kicked(7.0))
    assert found["applied"] and found["by"] == "kicks" and found["hits"] >= 60
    assert found["shift_ms"] == pytest.approx(7, abs=2) and found["spread_ms"] <= 4
    assert reading.grid_fit(kicked(0.0))["shift_ms"] == pytest.approx(0, abs=2)


def test_the_grid_is_left_where_the_kicks_scatter_or_drift_or_are_none():
    for song, said in ((kicked(7.0, scatter_ms=30), "spread"), (kicked(0.0, drift_ms=30), "drift")):
        found = reading.grid_fit(song)
        assert not found["applied"] and said in found["why"]
    silent = DeckSong("13", BPM, 0, 4, {k: np.zeros((RATE * 9, 2), np.float32) for k in ("drums", "mix")})
    found = reading.grid_fit(silent)
    assert not found["applied"] and found["by"] == "none" and found["hits"] == 0
