"""The owner's listening notes of 5 Nov 2026 as engine rules and critic checks. Synthetic signals: these establish
that each rule and check does what it says, not that the result sounds good; only he can say that."""
from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest
from scipy.signal import butter, sosfilt

from djai.lean import fills
from djai.lean.ears import calibration as C
from djai.lean.ears import loudness
from djai.lean.intro import drum_vocal_coupling
from djai.lean.loudness import short_term_lufs
from djai.lean.mix import plan
from djai.lean.mix.deck import Deck
from djai.lean.mix.seams import (SEAM_RIDE_BACK_DB_PER_BAR, WIDTH_JUMP_MAX_DB, _side_db, seam_ride, width_ride)
from djai.lean.transition_fx import FX_BURST_MAX_DB, _cap_burst

SR = 44100
BAR = SR * 2


def _noise(seconds: float, db: float = -20.0, seed: int = 1, stereo: bool = True, width: float = 1.0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = int(seconds * SR)
    mid, side = rng.standard_normal(n), rng.standard_normal(n)
    x = np.stack((mid + width * side, mid - width * side), axis=1) if stereo else mid[:, None]
    return (x / np.sqrt(np.mean(x ** 2)) * 10 ** (db / 20)).astype(np.float32)


def _deck(n_bars: int = 40) -> Deck:
    frames = [i * BAR for i in range(n_bars + 1)]
    m = np.zeros((frames[-1], 2), np.float32)
    return Deck(name="d", mix=m, vocals=m, bar_frames=frames, bpm=120.0, beats_per_bar=4, info={"cue_bar": 8})


def test_deep_ride_is_down_before_the_handover_and_comes_back_slowly():
    overlap, local = 8, np.arange(41) * BAR
    y = np.concatenate((_noise(2 * overlap, -26.0), _noise(64.0, -12.0, seed=2)))[:local[-1]]
    g, row = seam_ride(_noise(9.5, -20.0, seed=3), y, local, overlap, _deck(), SR)
    assert row["applied"] and row["gain_db"] < -3.0
    db = 20 * np.log10(g)
    h = int(local[overlap])
    assert db[int(local[1])] == pytest.approx(0.0, abs=0.01)        # the song arrives first
    assert db[int(local[6])] == pytest.approx(row["gain_db"], abs=0.05)     # down before the outgoing song leaves
    assert db[h - SR // 10] > row["gain_db"] + 2.0                  # the bed rises as the outgoing song fades ...
    assert db[h + 1] == pytest.approx(row["gain_db"], abs=0.05)     # ... and the next song lands on the fader
    assert db[h + BAR] > row["gain_db"] + 0.4                       # no hold after the handover
    per_bar = np.diff(db[h:int(local[overlap + row["back_at_bar_after_handover"]])][::BAR])
    assert per_bar.max() <= SEAM_RIDE_BACK_DB_PER_BAR + 0.01        # the old return: all of it within a bar or so
    assert db[int(local[overlap + row["back_at_bar_after_handover"]])] == pytest.approx(0.0, abs=0.01)


def test_shallow_ride_keeps_its_hold():
    overlap, local = 8, np.arange(41) * BAR
    y = np.concatenate((_noise(2 * overlap, -22.0), _noise(64.0, -18.0, seed=2)))[:local[-1]]
    g, row = seam_ride(_noise(9.5, -20.0, seed=3), y, local, overlap, _deck(), SR)
    db = 20 * np.log10(g)
    assert row["applied"] and row["hold_bars"] > 0
    assert db[0] == pytest.approx(0.0, abs=0.01) and db[int(local[6])] == pytest.approx(0.0, abs=0.01)       # last 2 bars only
    assert db[int(local[overlap]) + BAR] == pytest.approx(row["gain_db"], abs=0.05)


def test_width_ride_narrows_a_much_wider_song_and_keeps_its_power():
    overlap, local = 8, np.arange(41) * BAR
    y = _noise(80.0, -20.0, width=1.0)
    power = float(np.mean(y[int(local[overlap]):int(local[overlap + 2])] ** 2))
    row = width_ride(_noise(9.5, -20.0, seed=2, width=0.25), y, local, overlap, SR)
    assert row["narrow_db"] > 0
    h = int(local[overlap])
    assert float(np.mean(y[h:int(local[overlap + 2])] ** 2)) == pytest.approx(power, rel=0.1)
    # a little under the limit is the point: it opens up again from here
    assert _side_db(y[h - BAR:h]) - row["outgoing_side_db"] == pytest.approx(WIDTH_JUMP_MAX_DB, abs=1.5)
    assert _side_db(y[-BAR:]) > _side_db(y[h - BAR:h]) + row["narrow_db"] - 0.5


def test_width_ride_leaves_a_similar_width_alone():
    overlap, local = 8, np.arange(41) * BAR
    y = _noise(80.0, -20.0)
    before = y.copy()
    assert width_ride(_noise(9.5, -20.0, seed=2), y, local, overlap, SR)["narrow_db"] == 0.0
    assert np.array_equal(y, before)


def _with_burst(db: float) -> tuple[np.ndarray, np.ndarray, int]:
    music = _noise(10.0, -30.0)
    fx = np.zeros_like(music)
    n = int(0.25 * SR)
    end = len(music)
    fx[end - n:end] = _noise(0.25, db, seed=5)[:n]
    return music + fx, fx, end


def test_burst_db_hears_a_hard_burst_and_cap_pulls_it_back():
    out, fx, end = _with_burst(-16.0)
    bar = int(1.5 * SR)
    assert fills.burst_db(out.mean(axis=1), end, bar, SR) > FX_BURST_MAX_DB
    a0 = end - 2 * bar
    _, take = _cap_burst(out, a0, end, fx[a0:end], bar, SR)
    assert take > 0
    assert fills.burst_db(out.mean(axis=1), end, bar, SR) <= FX_BURST_MAX_DB + 0.01


def test_cap_leaves_an_effect_that_does_not_burst():
    out, fx, end = _with_burst(-40.0)
    before = out.copy()
    bar = int(1.5 * SR)
    a0 = end - 2 * bar
    assert _cap_burst(out, a0, end, fx[a0:end], bar, SR)[1] == 0.0
    assert np.array_equal(out, before)


def test_weak_last_bar_of_a_bed_is_lifted_and_a_steady_bed_left_alone():
    from djai.lean.mix.overlap import WEAK_BAR_DB, _weak_bars
    bars = [i * BAR for i in range(9)]
    steady = _noise(16.0, -20.0)
    assert np.array_equal(_weak_bars(steady, bars, SR), np.ones(len(steady), np.float32))
    weak = steady.copy()
    weak[bars[7]:] *= 10 ** (-8.0 / 20)
    g = _weak_bars(weak, bars, SR)
    assert 20 * np.log10(g[bars[7] + BAR // 2]) == pytest.approx(8.0 - WEAK_BAR_DB, abs=0.3)
    assert g[bars[3]] == pytest.approx(1.0)


def _hats(bars: int, duck_with: np.ndarray | None = None) -> np.ndarray:
    """16 repeating hats a bar, 3-9 kHz, optionally ducked by a slow vocal envelope."""
    rng = np.random.default_rng(3)
    n = bars * BAR
    x = np.zeros(n)
    hit = sosfilt(butter(4, [3000, 9000], "band", fs=SR, output="sos"), rng.standard_normal(4000)) * np.hanning(4000)
    for k in range(bars * 16):
        at = k * BAR // 16
        x[at:at + 4000] += hit[:len(x[at:at + 4000])]
    bed = sosfilt(butter(4, [3000, 9000], "band", fs=SR, output="sos"), rng.standard_normal(n)) * 0.3
    x = x + bed
    return x if duck_with is None else x * 10 ** (-duck_with * 12 / 20)


def test_drum_vocal_coupling_reads_a_drum_top_that_follows_the_singer():
    bars = 4
    n = bars * BAR
    t = np.arange(n) / SR
    sung = (np.sin(2 * np.pi * 0.31 * t) > 0).astype(float)         # a phrase that doesn't repeat with the bars
    rng = np.random.default_rng(9)
    vocal = sosfilt(butter(4, [3000, 9000], "band", fs=SR, output="sos"), rng.standard_normal(n)) * (0.01 + sung)
    frames = [i * BAR for i in range(bars + 1)]
    clean = drum_vocal_coupling(_hats(bars), vocal, frames, SR)
    eaten = drum_vocal_coupling(_hats(bars, sung), vocal, frames, SR)
    assert abs(clean) < 0.15 < 0.3 < abs(eaten) and eaten < 0


def test_bridges_are_off_unless_asked_for():
    def deck(name, bpm, bars, exit_bar=None):
        L = int(round(4 * 60.0 / bpm * SR))
        frames = [i * L for i in range(bars + 1)]
        rng = np.random.default_rng(len(name))
        m = (rng.standard_normal((frames[-1], 2)) * 0.01).astype(np.float32)
        return Deck(name=name, mix=m, vocals=np.zeros_like(m), bar_frames=frames, bpm=bpm, beats_per_bar=4, exit_bar=exit_bar,
                    intro_other=m.copy(), info={})
    a, b = deck("a", 100, 40, 30), deck("b", 128, 40)
    p = plan([a, b], overlap=8, allow_cuts=True, rate=SR)
    assert p["bridges"] == [None] and p["joins"][0]["transition"] == "cut"
    q = plan([a, b], overlap=8, allow_cuts=True, rate=SR, use_bridges=True)
    assert q["bridges"][0] is not None and q["joins"][0]["transition"] == "bridge"


def _handover_ctx(x: np.ndarray, *, ride: dict | None = None):
    bar_s = 2.0
    seam = {"out": "a", "in": "b", "handover_s": 40.0, "overlap_start_s": 24.0, "overlap_bars": 8, "global_bar": 12, "measures": {}}
    timeline = SimpleNamespace(bar_time=lambda g: g * bar_s)
    ctx = SimpleNamespace(
        timeline=timeline, rate=SR, duration=len(x) / SR, report={"seam_ride": [{"from": "a", "to": "b", **(ride or {})}]},
        seg=lambda a, b, mono=True: x[int(a * SR):int(b * SR)])
    return ctx, seam


def _codes(ctx, seam) -> set[str]:
    return {f.code for f in loudness._after_handover(ctx, seam, {"out": "a", "in": "b"}, "t")}


def test_after_handover_swell_needs_a_rise_and_a_ride():
    x = np.concatenate((_noise(40.0, -20.0), _noise(8.0, -19.0, seed=2), _noise(12.0, -13.0, seed=3)))
    ctx, seam = _handover_ctx(x, ride={"applied": True, "gain_db": -6.0})
    assert "handover_swell" in _codes(ctx, seam) and seam["measures"]["swell_lu"] > 3
    ctx, seam = _handover_ctx(x, ride={"applied": False})           # the song's own lift: a chorus may lift
    assert "handover_swell" not in _codes(ctx, seam)
    flat = np.concatenate((_noise(40.0, -20.0), _noise(20.0, -19.0, seed=2)))
    ctx, seam = _handover_ctx(flat, ride={"applied": True, "gain_db": -1.0})
    assert not _codes(ctx, seam)


def test_after_handover_landing_dip_hears_the_sag():
    x = np.concatenate((_noise(38.5, -18.0), _noise(3.5, -24.0, seed=2), _noise(18.0, -18.0, seed=3)))
    ctx, seam = _handover_ctx(x)
    assert "landing_dip" in _codes(ctx, seam) and seam["measures"]["landing_dip_lu"] > 3


def test_after_handover_width_jump_is_not_a_loudness_step():
    x = np.concatenate((_noise(40.0, -18.0, width=0.05), _noise(20.0, -18.0, seed=2, width=1.0)))
    ctx, seam = _handover_ctx(x)
    assert _codes(ctx, seam) == {"width_jump"}
    a = short_term_lufs(x[int(30 * SR):int(38 * SR)], SR, win_s=8.0)[1][0]
    b = short_term_lufs(x[int(40 * SR):int(48 * SR)], SR, win_s=8.0)[1][0]
    assert abs(a - b) < 1.0


def _finding(code, where, sev=0.7, conf=0.8):
    return {"code": code, "where": where, "severity": sev, "confidence": conf, "title": code, "timestamp": "0:00"}


def test_owner_notes_set_counts_his_complaints_and_his_fine_joins():
    name = "owner_notes_20261105"
    cal = C.load()
    s = cal["sets"][name]
    assert "5 Nov 2026" in s["source"] and "provisional" in s["provisional"]
    assert C.check({"findings": []}, name, cal)["caught"] == 0
    seam = lambda a, b: {"out": a, "in": b}
    report = {"findings": [_finding(c["codes"][0], {"deck": c["deck"]} if "deck" in c else seam(c["seam"]["out"], c["seam"]["in"]))
                           for c in s["complaints"] for _ in range(int(c.get("min_count", 1)))]}
    r = C.check(report, name, cal)
    assert r["caught"] == r["complaints"] and not r["missed"] and r["false_alarms"] == []
    # a new check firing on a join he called fine is a regression
    report["findings"].append(_finding("handover_swell", seam("31", "34")))
    assert C.check(report, name, cal)["false_alarms"] == ["fine_2nd_to_3rd"]
