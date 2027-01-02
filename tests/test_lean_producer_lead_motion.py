"""``tools/ops/lead_motion.py`` on made signals whose movement is known (DJAI-683)."""
import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "ops"))
import lead_motion as m  # noqa: E402

RATE, BPM = m.RATE, 120.0
STEP = RATE * 60 // 120 // 4          # a sixteenth


def note(hz, n, level=0.3, sweep=0.0, top=0.3, seed=None, decay=0.0):
    """A decaying tone of partials; ``sweep``: how far its upper partials die during it."""
    t = np.arange(n) / RATE
    rng = np.random.default_rng(seed)
    x = np.zeros(n)
    for k in range(1, 7):
        size = (1.0 / k) * (top if k > 2 else 1.0) * (1.0 + (0.5 * rng.standard_normal() if seed is not None and k > 1 else 0.0))
        x += size * np.sin(2 * np.pi * k * hz * t) * np.exp(-t * sweep * (k - 1))
    return level * x * np.exp(-t * decay) * np.minimum(t / 0.005, 1.0) * np.minimum((n - 1 - np.arange(n)) / (0.01 * RATE), 1.0)


def bars(count, **kw):
    """Four notes a bar, the same bar again and again; ``seed`` gives every note a hand of its own."""
    seed = kw.pop("seed", None)
    return np.concatenate([note((660, 880, 740, 990)[i % 4], 4 * STEP, seed=None if seed is None else seed + i, **kw)
                           for i in range(4 * count)])


def test_identical_repeats_read_as_standing_still_and_varied_ones_do_not():
    same, varied = m.read([bars(8)], BPM), m.read([bars(8, seed=1)], BPM)
    assert same["repeat_db"][1] < 0.1 and same["repeat_same_share"] > 0.95
    assert varied["repeat_db"][1] > 0.8 and varied["repeat_same_share"] < 0.2
    assert same["notes"] >= 28


def test_a_note_whose_top_dies_reads_as_moving_more_than_a_steady_one():
    steady, dying = m.read([bars(4)], BPM), m.read([bars(4, sweep=6.0)], BPM)
    assert steady["note_brightness_oct"][1] < 0.05 < dying["note_brightness_oct"][1]
    assert m.read([bars(4, decay=6.0)], BPM)["note_level_db"][1] > steady["note_level_db"][1] + 6.0


def test_a_harder_note_with_more_top_reads_as_top_following_level():
    played = np.concatenate([note(880, 4 * STEP, level=lv, top=lv) for lv in (0.1, 0.4, 0.2, 0.5) for _ in range(4)])
    flat = np.concatenate([note(880, 4 * STEP, level=lv, top=0.3) for lv in (0.1, 0.4, 0.2, 0.5) for _ in range(4)])
    assert m.read([played], BPM)["top_against_level"] > 0.2
    assert abs(m.read([flat], BPM)["top_against_level"]) < 0.05


def test_the_bars_where_the_lead_is_alone_are_those_without_the_low_end(tmp_path):
    kick = np.concatenate([note(55, 4 * STEP, level=0.8, top=0.0) for _ in range(16)])          # four bars
    song = np.concatenate([bars(4) + kick, bars(2), np.zeros(32 * STEP), bars(4) + kick])
    found = m.motion(song, 0.0, 8.0, BPM)
    assert found["alone"]["bars"] == 2 and found["alone"]["notes"] >= 6          # neither the silence nor the beat
    sf.write(tmp_path / "x.wav", song, RATE)
    assert m.main([str(tmp_path / "x.wav"), "0", "8", "120", "--alone", str(tmp_path / "x.wav")]) == 0


def test_nothing_printed_names_the_file(tmp_path, capsys):
    secret = tmp_path / "a-title-nobody-may-see.wav"
    sf.write(secret, bars(4), RATE)
    assert m.main([str(secret), "0", "8", "120"]) == 0
    assert m.main([str(tmp_path / "not-there-either.wav"), "0", "8", "120"]) == 1
    printed = capsys.readouterr().out
    assert "nobody" not in printed and "not-there" not in printed and str(tmp_path) not in printed
    assert all(json.loads(line) for line in printed.splitlines())


def test_a_stretch_shorter_than_the_tune_does_not_set_one_note_against_another():
    rising = np.concatenate([note(600 * 2 ** (i / 12), 4 * STEP) for i in range(12)])          # three bars, no note twice
    assert "repeat_db" not in m.read([rising], BPM)
