"""``tools/analysis/remix_map.py`` on a made song and a made remix of it, whose answers are known."""
import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

spec = importlib.util.spec_from_file_location("remix_map",
                                              Path(__file__).resolve().parents[1] / "tools/analysis/remix_map.py")
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)

SR, BPM, RATE, SHIFT = 16000, 150.0, 1.1, 2
BAR = 240 / BPM                     # a remix bar; an original bar is RATE times longer
DROP = 14                           # bars 8-13 have no bass, it returns at 14
PLAYS = [*range(2, 10), 10, 11, 12, 13, None, None, 2, 3, 4, 5, 16, 17, 18, 19, 20, 21]   # None: nobody sings
T0 = DROP * BAR


def note(freq, seconds):
    t = np.arange(int(round(seconds * SR))) / SR
    tone = sum(np.sin(2 * np.pi * freq * h * t) / h for h in (1, 2, 3))
    return 0.15 * tone * np.minimum(1, np.minimum(t, t[::-1]) / 0.01)


def put(out, at, x):
    a = int(round(at * SR))
    out[a:a + len(x)] += x[:max(0, len(out) - a)]


def sung(lines, order, bar, shift):
    """The lines in ``order``, one a bar, eight notes each."""
    out = np.zeros(int(round(len(order) * bar * SR)))
    for k, line in enumerate(order):
        if line is not None:
            for n, freq in enumerate(lines[line]):
                put(out, (k + n / 8) * bar, note(freq * 2 ** (shift / 12), bar / 8))
    return out


def backing(rng):
    out = np.zeros(int(round(len(PLAYS) * BAR * SR)))
    beat = BAR / 4
    t = np.arange(int(0.2 * SR)) / SR
    kick = 0.6 * np.sin(2 * np.pi * 60 * t) * np.exp(-t / 0.08)
    for k in range(len(PLAYS)):
        if DROP - 6 <= k < DROP:    # the build: no bass, rising treble
            noise = np.diff(rng.standard_normal(int(BAR * SR) + 1))
            put(out, k * BAR, 0.004 * (k - DROP + 7) * noise)
            continue
        hat = 0.004 * np.diff(rng.standard_normal(401))
        for b in range(4):
            put(out, (k * 4 + b) * beat, kick)
            put(out, (k * 4 + b + 0.5) * beat, hat)
        put(out, k * BAR, 0.2 * np.sin(2 * np.pi * 80 * np.arange(int(BAR * SR)) / SR))
    return out


@pytest.fixture(scope="module")
def made(tmp_path_factory):
    rng = np.random.default_rng(7)
    lines = 450 * 2 ** (rng.integers(0, 22, (24, 8)) / 12)
    folder = tmp_path_factory.mktemp("remix_map")
    voice = sung(lines, PLAYS, BAR, SHIFT)
    files = {"original": sung(lines, range(24), BAR * RATE, 0), "voice": voice, "remix": voice + backing(rng)}
    for name, x in files.items():
        sf.write(folder / f"{name}.wav", x.astype(np.float32), SR, subtype="FLOAT")
    return {name: folder / f"{name}.wav" for name in files}


@pytest.fixture(scope="module")
def report(made):
    return M.analyse(made["original"], made["remix"], BPM, T0, remix_voice=made["voice"])


def test_source_bars_rate_and_shift(report):
    assert report["status"] == "ok"
    assert report["rate"] == pytest.approx(RATE, abs=0.006) and report["shift"] == SHIFT
    rows = {r["bar"] + DROP: r for r in report["rows"]}
    assert len(rows) == len(PLAYS)
    right = [k for k, s in enumerate(PLAYS) if s is not None and rows[k]["status"] == "found"
             and abs(rows[k]["source_bar"] - s) < 0.15]
    assert len(right) >= 0.9 * sum(s is not None for s in PLAYS)
    assert all(s is not None and abs(rows[k]["source_bar"] - s) < 0.15
               for k, s in enumerate(PLAYS) if rows[k]["status"] == "found")     # never an invented source


def test_a_stretch_without_voice_says_so(report, made):
    silent = [r for r in report["rows"] if PLAYS[r["bar"] + DROP] is None]
    assert [(r["status"], r["source_s"]) for r in silent] == [("no voice", None)] * 2
    full = M.analyse(made["original"], made["remix"], BPM, T0)                  # full files, no stem
    silent = [r for r in full["rows"] if PLAYS[r["bar"] + DROP] is None]
    assert [(r["status"] != "found", r["source_s"]) for r in silent] == [(True, None)] * 2


def test_runs_and_repeats(report):
    assert [(r["bar"] + DROP, r["bars"]) for r in report["runs"]] == [(0, 12), (14, 4), (18, 6)]
    again = [(r["bar"] + DROP, r["again_bar"] + DROP) for r in report["repeats"]]
    assert again == [(0, 14)]


def test_the_drop_and_what_leads_to_it(report):
    (drop,) = report["drops"]
    assert drop["bar"] == 0 and drop["t"] == pytest.approx(T0, abs=0.01)
    assert drop["bars_without_bass"] == 6 and drop["first_sung_bar"] == 0
    assert drop["level_below_drop_db"] > 3 and drop["treble_rise_db"] > 3
    assert all(v < -5 for v in drop["before_low_db"][-6:]) and all(v > -3 for v in drop["before_low_db"][:2])


def test_unreadable_or_silent_input_is_not_read_never_empty(made, tmp_path):
    (tmp_path / "junk.wav").write_bytes(b"not audio at all")
    sf.write(tmp_path / "silent.wav", np.zeros(SR * 4, np.float32), SR)
    for bad in (tmp_path / "junk.wav", tmp_path / "silent.wav", tmp_path / "absent.wav"):
        out = tmp_path / "out.json"
        assert M.main(["--original", str(made["original"]), "--remix", str(bad), "--bpm", "150", "--t0", "0",
                       "--out", str(out)]) == 1
        saved = json.loads(out.read_text())
        assert saved["status"] == "not read" and all(saved[part] == "not read" for part in M.PARTS)
