"""INTROS-V2 PR-0: the real-track runner, on synthetic songs written to a temp folder (no private audio)."""
import numpy as np
import pytest

from djai.lean import audio_io, intro_bench
from djai.lean.intro_fixtures import intro_case

RATE = 44100


def test_beat_spread_separates_a_steady_song_from_live_drift():
    house, drift = intro_case("house", 0), intro_case("drift", 0)
    m_h = intro_bench.measure_beats(house.audio, RATE, house.beats)
    m_d = intro_bench.measure_beats(drift.audio, RATE, drift.beats)
    assert m_h["bpm"] == pytest.approx(124, abs=0.5) and m_h["spread_ms"] < 2.0 and m_h["usable_share"] >= 0.9
    assert m_d["spread_ms"] >= intro_bench.DRIFT_STD_MS and m_d["usable_share"] >= 0.9
    assert intro_bench.verdict(4, m_d)[0] == "PASS" and intro_bench.verdict(4, m_h)[0] == "FAIL"
    assert intro_bench.verdict(1, m_h)[0] == "needs PR-1"


def test_wrong_bpm_and_unjudgeable_grid_fail():
    house = intro_case("house", 1)
    m = intro_bench.measure_beats(house.audio, RATE, house.beats)
    assert intro_bench.verdict(1, {**m, "bpm": 100.0})[0] == "FAIL"
    noise = np.random.default_rng(0).standard_normal(house.audio.shape).astype(np.float32) * 1e-4
    assert intro_bench.verdict(1, intro_bench.measure_beats(noise, RATE, house.beats))[0] == "FAIL"


def test_run_prints_a_row_per_case_and_marks_missing_songs(tmp_path):
    rows = intro_bench.run(tmp_path, [1, 5])
    assert [r["verdict"] for r in rows] == ["not available", "not available", "synthetic-only"]
    text = intro_bench.table(rows)
    assert "case | title" in text and "synthetic-only" in text and "not available" in text


def test_run_measures_an_available_song_with_an_injected_tracker(tmp_path, monkeypatch):
    case = intro_case("drift", 2)
    nn = intro_bench.CASES[4][1][0]
    f = tmp_path / f"{nn}.mp3"
    f.write_bytes(b"x")                                    # present; the loader is replaced below
    monkeypatch.setattr(audio_io, "load", lambda p, r=RATE: case.audio)
    rows = intro_bench.run(tmp_path, [4], tracker=lambda p: case.beats)
    assert rows[0]["verdict"] == "PASS" and rows[0]["song"] == nn[:11]


def test_runner_refuses_in_ci(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("CI", "true")
    assert intro_bench.main(["--inputs", str(tmp_path)]) == 2
    assert "refused" in capsys.readouterr().err


def test_every_address_is_a_full_release_asset_name():
    for _, names in intro_bench.CASES.values():
        for n in names:
            nn, sha = n.split("-")
            assert len(nn) == 2 and len(sha) == 64 and int(sha, 16) >= 0
