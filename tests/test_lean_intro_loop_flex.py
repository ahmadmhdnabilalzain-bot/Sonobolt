"""Intro loop window selection is flexible (DJAI-440/443/445/447): the loop is generated, so it is retimed to the entry's bar
length and a window's tempo is no reason to refuse it. Synthetic drum loops built here; no real audio.

Engineering tests: they show the selection does what the code says, nothing about how real songs sound or how many of the
owner's songs now get a loop (not measured, not listened to)."""
from __future__ import annotations

import numpy as np
import pytest

from djai.lean import intro_loop

RATE = 22050
N_BARS = 12            # anchor at bar 0: one candidate window (bars 4-8)
ENTRY_BAR = 2.0        # the entry's bar length, s


def loop_song(bar_list, *, seed=0):
    """Drums whose bar ``i`` lasts ``bar_list[i]`` s: a kick on each beat, a hat on each off-beat. Returns (drums, grid, hit)."""
    rng = np.random.default_rng(seed)
    grid = np.concatenate([[0.1], 0.1 + np.cumsum(bar_list)])
    x = np.zeros((int((grid[-1] + 1.0) * RATE), 2), np.float32)
    kt = np.arange(int(0.12 * RATE)) / RATE
    kick = (np.sin(2 * np.pi * 60 * kt) * np.exp(-kt * 30)).astype(np.float32)
    ht = np.arange(int(0.03 * RATE)) / RATE
    hat = (rng.standard_normal(len(ht)) * np.exp(-ht * 150) * 0.15).astype(np.float32)
    for a, b in zip(grid[:-1], grid[1:]):
        for q in range(4):
            t = a + (b - a) * q / 4.0
            i = int(t * RATE)
            x[i:i + len(kick)] += kick[:, None] * 0.8
            for e in (1, 2, 3):                                              # 16th-note hats keep every part of the bar above the dead-air gap
                j = int((t + (b - a) * e / 16.0) * RATE)
                x[j:j + len(hat)] += hat[:, None]
    x += (rng.standard_normal(x.shape) * 0.004).astype(np.float32)
    return x, grid, np.ones(len(grid), bool)


def score(x, grid, hit, target=ENTRY_BAR, **kw):
    z = np.zeros_like(x)
    return intro_loop.score_windows(x, z, z, RATE, grid, hit, 0, N_BARS, target, **kw)


def test_a_clean_loop_four_percent_off_the_entry_tempo_is_now_a_window():
    x, grid, hit = loop_song([ENTRY_BAR * 0.96] * N_BARS)               # was `tempo_off_entry` at the 1 % limit
    (w,) = score(x, grid, hit)
    assert w.rejected is None and w.total is not None and w.edges is None
    pick = intro_loop.pick_loop([w])
    assert pick["status"] == "ok" and not pick["relaxed"]
    st = intro_loop.stretch_any(x, RATE, w, ENTRY_BAR)                  # and it is stretched to the entry's bar
    assert st["status"] == "ok" and st["stretched"] and st["period_s"] / 4 == pytest.approx(ENTRY_BAR, rel=0.003)


def test_the_tempo_distance_costs_a_little_and_a_closer_window_wins_a_tie():
    x, g1, h = loop_song([ENTRY_BAR] * N_BARS)
    near = score(x, g1, h)[0]
    y, g2, _ = loop_song([ENTRY_BAR * 1.05] * N_BARS)
    far = score(y, g2, h)[0]
    assert near.tempo_dist < 1e-6 and far.tempo_dist == pytest.approx(0.05, abs=1e-4)
    pen = intro_loop.TEMPO_PENALTY_WEIGHT * 0.05 / 0.08
    assert 0.0 < pen <= 0.05                                            # small, and it is only a tie-breaker's size
    assert near.total > far.total - 0.03 and abs((near.total - far.total) - pen) < 0.03   # the other scores of the two loops are alike


def test_a_window_with_one_bar_five_percent_longer_is_accepted_and_retimed():
    bars = [ENTRY_BAR] * N_BARS
    bars[5] = ENTRY_BAR * 1.05                                          # one bar of window 1 is 5 % long (was `not_4_4`)
    x, grid, hit = loop_song(bars)
    (w,) = score(x, grid, hit)
    assert w.rejected is None and w.edges is not None and len(w.edges) == 7
    st = intro_loop.stretch_any(x, RATE, w, ENTRY_BAR)
    assert st["status"] == "ok" and st["stretched"] and st["engine"].startswith("per-bar retime")
    assert st["period_s"] == pytest.approx(4 * ENTRY_BAR, rel=1e-3)


def test_a_loop_with_three_of_five_attacks_is_accepted():
    x, grid, hit = loop_song([ENTRY_BAR] * N_BARS)
    hit[5] = hit[6] = False                                             # window 1 owns downbeats 4..8
    (w,) = score(x, grid, hit)
    assert w.rejected is None and w.total is not None and intro_loop.WINDOW_MIN_VALID == 3
    assert intro_loop.pick_loop([w])["relaxed"] is False


def test_two_of_five_attacks_is_used_only_by_the_relaxed_pass_with_a_note():
    x, grid, hit = loop_song([ENTRY_BAR] * N_BARS)
    hit[5] = hit[6] = hit[7] = False
    (w,) = score(x, grid, hit)
    assert w.rejected == "no_attacks" and w.total is None and not w.hard
    assert (w.rejected, w.to_json()["measured"], w.to_json()["limit"]) == ("no_attacks", 2, 3)
    pick = intro_loop.pick_loop([w])
    assert pick["status"] == "ok" and pick["relaxed"] is True and pick["window"] is w
    assert "no_attacks" in pick["note"] and "measured 2" in pick["note"] and "limit 3" in pick["note"]
    assert pick["candidates"][0]["relaxed"] is True and pick["candidates"][0]["note"] == pick["note"]


def test_a_grid_scatter_window_is_soft_and_only_the_relaxed_pass_takes_it():
    x, grid, hit = loop_song([ENTRY_BAR] * N_BARS)
    edges = grid[4:9].copy()
    assert intro_loop.window_fit(edges, hit[4:9])["ok"]
    edges[1] += 0.2                                                     # 3 attacks 200 ms, 120 ms ... off any one line through the 5
    edges[3] -= 0.2
    edges[4] += 0.12
    fit = intro_loop.window_fit(edges, hit[4:9])
    assert not fit["ok"] and fit["n_on_line"] < intro_loop.WINDOW_MIN_VALID and fit["tol_ms"] == 50.0
    soft = intro_loop.Window(1, 4, 0.0, 1.0, relaxed_total=0.8, rejected="grid_fit", defects=[
        {"name": "grid_fit", "measured": fit["n_on_line"], "limit": 3, "why": "x", "hard": False}])
    assert not soft.hard
    pick = intro_loop.pick_loop([soft])
    assert pick["status"] == "ok" and pick["relaxed"] and "grid_fit" in pick["note"]
    # inside 50 ms the scatter passes: attacks 40 ms off the line are on the grid
    ok = grid[4:9].copy()
    ok[2] += 0.04
    assert intro_loop.window_fit(ok, hit[4:9])["ok"]


def test_a_fading_window_is_still_rejected_and_never_relaxed():
    x, grid, hit = loop_song([ENTRY_BAR] * N_BARS)
    a, b = int(grid[4] * RATE), int(grid[8] * RATE)
    x[a:b] *= np.linspace(1.0, 0.1, b - a)[:, None].astype(np.float32)        # about -20 dB over the window
    (w,) = score(x, grid, hit)
    assert w.rejected == "fade" and w.hard and w.total is None and w.relaxed_total is None
    pick = intro_loop.pick_loop([w])
    assert pick["status"] == "refused" and pick["reason"] == "no_loop_window"


def test_a_window_needing_twelve_percent_stretch_is_tempo_far():
    x, grid, hit = loop_song([ENTRY_BAR * 0.88] * N_BARS)               # 12 % short of the entry's bar
    (w,) = score(x, grid, hit)
    assert w.rejected == "tempo_far" and w.hard
    assert w.to_json()["limit"] == list(intro_loop.STRETCH_RANGE) and w.to_json()["measured"] == pytest.approx(0.88, abs=1e-3)
    pick = intro_loop.pick_loop([w])
    assert pick["reason"] == "no_loop_window" and pick["hard_counts"] == {"tempo_far": 1}


def test_the_relaxed_pass_never_picks_a_dead_air_window():
    x, grid, hit = loop_song([ENTRY_BAR] * N_BARS)
    a, b = int((grid[5] + 0.3) * RATE), int((grid[6] + 0.3) * RATE)
    x[a:b] = 0.0                                                        # a full silent bar inside the window
    hit[6] = hit[7] = hit[8] = False                                    # and only 2 of 5 attacks, which alone would be soft
    (w,) = score(x, grid, hit)
    names = {d["name"]: d["hard"] for d in w.defects}
    assert names.get("dead_air") is True and w.hard and w.relaxed_total is None
    assert intro_loop.pick_loop([w])["status"] == "refused"


def test_one_attack_is_a_hard_no_attacks_even_for_the_relaxed_pass():
    x, grid, hit = loop_song([ENTRY_BAR] * N_BARS)
    hit[5:9] = False
    (w,) = score(x, grid, hit)
    assert w.rejected == "no_attacks" and w.hard
    assert intro_loop.pick_loop([w])["status"] == "refused"


def test_the_refusal_lists_each_filter_with_a_count_and_every_window_the_exact_reason():
    x, grid, hit = loop_song([ENTRY_BAR] * N_BARS)
    a, b = int(grid[4] * RATE), int(grid[8] * RATE)
    x[a:b] *= np.linspace(1.0, 0.1, b - a)[:, None].astype(np.float32)
    (fade,) = score(x, grid, hit)
    y, g2, h2 = loop_song([ENTRY_BAR * 0.88] * N_BARS)
    (far,) = score(y, g2, h2)
    far.k = 2
    pick = intro_loop.pick_loop([fade, far])
    assert pick["status"] == "refused" and pick["reason"] == "no_loop_window" and pick["n_windows"] == 2
    assert pick["counts"]["fade"] == 1 and pick["counts"]["tempo_far"] == 1 and pick["hard_counts"] == pick["counts"]
    assert "fade 1" in pick["message"] and "tempo_far 1" in pick["message"]
    for c in pick["candidates"]:                                       # existing readers of `candidates` keep working
        assert c["rejected"] in ("fade", "tempo_far") and c["measured"] is not None and c["limit"] is not None
        assert isinstance(c["why"], str) and len(c["why"]) > 20 and "total" in c and "start_s" in c
    assert pick_empty_has_counts()


def pick_empty_has_counts():
    p = intro_loop.pick_loop([])
    return p["reason"] == "no_loop_window" and p["counts"] == {} and "no 4-bar window" in p["message"]


def test_a_clean_window_beats_a_relaxed_one_and_the_relaxed_pass_is_not_used_when_a_window_survives():
    x, grid, hit = loop_song([ENTRY_BAR] * N_BARS)
    (good,) = score(x, grid, hit)
    soft = intro_loop.Window(2, 8, 0.0, 1.0, relaxed_total=0.99, defects=[
        {"name": "grid_fit", "measured": 2, "limit": 3, "why": "x", "hard": False}], rejected="grid_fit")
    pick = intro_loop.pick_loop([good, soft])
    assert pick["window"] is good and pick["relaxed"] is False
