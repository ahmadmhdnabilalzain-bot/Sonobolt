"""Intros v2: intro_anchor against the five PR-0 fixtures (exact labels), and `intros plan` through real WAV files.

Measured on synthetic engineering fixtures only (noise-band "vocals", sine bass); says nothing about real songs.
The tracker is stood in by the true downbeats quantised to 20 ms (beat_grid.QUANTISATION_MS); the test that runs
Beat This itself is skipped when the package is not installed."""
from __future__ import annotations

import numpy as np
import pytest

from djai.lean import audio_io, grid
from djai.lean import intro_anchor as A
from djai.lean.intro_fixtures import KINDS, intro_case


def _plan(case, **kw):
    db = np.round(case.downbeats / 0.02) * 0.02
    return A.plan_anchor(case.audio, case.layers["drums"], case.layers["vocal"], case.rate, db,
                         family="house", margin=0.5, **kw)


def test_clean_house():
    c = intro_case("house")
    p = _plan(c)
    assert p["status"] == "ok" and p["start_class"] == "clean"
    assert p["entry_s"] == pytest.approx(c.truth["b_groove_s"], abs=0.005)
    assert p["intro"]["bars"] == 16 and p["grid_check"]["first_8_bars"]["ok"]


def test_pickup_keeps_b0_and_overlays_the_lead():
    c = intro_case("pickup")
    p = _plan(c)
    assert p["status"] == "ok" and p["start_class"] == "clean"     # the fixture's 1-beat lead is 484 ms: clean since CLEAN_TOL_S is 500 ms (DJAI-448); the lead is still overlaid
    assert p["b0_s"] == pytest.approx(c.truth["b_groove_s"], abs=0.005)
    a, b = p["pickup_s"]
    assert a == pytest.approx(0.0, abs=0.01) and b - a == pytest.approx(c.truth["pickup_s"], abs=0.01)


def test_skit_is_skipped_in_club_and_kept_in_full():
    c = intro_case("skit")
    club = _plan(c)
    assert club["status"] == "ok" and club["start_class"] == "lead_in"
    assert club["entry_s"] == pytest.approx(c.truth["b_groove_s"], abs=0.005) and club["entry_s"] > c.truth["skit_s"] - 0.01
    full = _plan(c, full_intro=True)
    assert full["loop"] is False and full["entry_s"] == pytest.approx(0.0, abs=1e-6)


def test_drift_fixture_is_flagged_not_refused_by_the_anchor():
    """Local-grid policy: the groove window (entry to entry + 8 bars) decides the anchor, a bending whole grid is a flag.
    The 12-bar drift fixture is steady enough over its first bars; the loop stage then finds no steady window."""
    p = _plan(intro_case("drift"))
    assert p["status"] == "ok"
    w = p["grid_check"]["whole_song"]       # at the owner's 50 ms limit (DJAI-445) the 8 ms-jitter, 1.5 % ramp fixture is one grid (median 18 ms), so no drift note
    assert w["ok"] and not w["drift"] and w["median_abs_ms"] < 50.0 and "whole_song_drift" not in p["flags"]


def test_dj_intro_is_detected():
    p = _plan(intro_case("dj_intro"))
    assert p["status"] == "ok" and "has_dj_intro" in p["flags"] and p["entry_s"] == pytest.approx(0.0, abs=0.01)


def test_every_kind_has_a_test():
    assert set(KINDS) == {"house", "pickup", "skit", "drift", "dj_intro"}


def _write(case, root):
    song = root / f"{case.kind}.wav"
    audio_io.save_wav(song, case.audio, case.rate)
    sd = root / "stems" / case.kind
    sd.mkdir(parents=True)
    for name in ("drums", "vocals"):
        audio_io.save_wav(sd / f"{name}.wav", case.layers["drums" if name == "drums" else "vocal"], case.rate)
    return song, root / "stems"


def test_plan_song_reads_wav_and_stems(tmp_path, monkeypatch):
    """The file path of `intros plan` (WAV load, stem load, line format) with the tracker stubbed."""
    c = intro_case("skit")
    assert c.rate == audio_io.SAMPLE_RATE
    song, stems = _write(c, tmp_path)
    monkeypatch.setattr(grid, "estimate_beats", lambda path: (np.round(c.beats / 0.02) * 0.02,
                                                              np.round(c.downbeats / 0.02) * 0.02))
    p = A.plan_song(song, stems / "skit", family="pop", margin=0.5)
    assert p["status"] == "ok" and p["song"] == "skit.wav" and p["start_class"] == "lead_in"
    assert p["entry_s"] == pytest.approx(c.truth["b_groove_s"], abs=0.005)
    line = A.format_plan(p)
    assert line.startswith("skit.wav: lead_in") and "N 8" in line
    assert A.plan_song(song, tmp_path / "nowhere")["reason"] == "no_stems"


def test_plan_song_with_beat_this(tmp_path):
    pytest.importorskip("beat_this")
    c = intro_case("house")
    song, stems = _write(c, tmp_path)
    p = A.plan_song(song, stems / "house", family="house", margin=0.5)
    # Beat This on a synthetic song is not guaranteed to find the true bar-1; only the plumbing is asserted.
    assert p["status"] in ("ok", "refused") and "first_audible_s" in p
