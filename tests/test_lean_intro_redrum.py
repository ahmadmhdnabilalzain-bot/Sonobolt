"""INTROS-V2 Re-Drum: the drum loop under a song's own opening riff (intro_tease.redrum_*).

From numbers, not audio: synthetic stems (``intro_fixtures`` ``riff_open``) for the signal path, and the owner's song 03
numbers (``tests/fixtures/intro_real``) for the decision. Nothing here was measured on a real recording or listened to."""
import json
from pathlib import Path

import numpy as np
import pytest

from djai.lean import SAMPLE_RATE, intro_anchor, intro_loop, intro_qa, intro_tease as T
from djai.lean.ears.common import to_mono
from djai.lean.intro_fixtures import intro_case

RATE = SAMPLE_RATE
REAL = Path(__file__).parent / "fixtures" / "intro_real"
_cache: dict = {}


def case(riff_gain=1.0):
    """The ``riff_open`` fixture (8-bar intro, the groove enters on bar 4); ``riff_gain`` scales the riff in the mix."""
    if riff_gain not in _cache:
        c = intro_case("house", 0, melody="riff_open")
        L = c.layers
        audio = (c.audio - L["melody"] * (1.0 - riff_gain)).astype(np.float32)
        plan = intro_anchor.plan_anchor(audio, L["drums"], L["vocal"], c.rate, c.downbeats, family=None, margin=0.5,
                                        beats=c.beats)
        grid, hit = intro_loop.downbeat_grid(L["drums"], c.rate, plan["b0_s"], plan["bar_s"], plan["n_bars"])
        bg = plan["b_groove_bar"]
        pick = intro_loop.pick_loop(intro_loop.score_windows(L["drums"], L["vocal"], L["melody"], c.rate, grid, hit, bg,
                                                              plan["n_bars"]))
        _cache[riff_gain] = (c, audio, plan, grid, pick["window"])
    return _cache[riff_gain]


def build(riff_gain=1.0, **kw):
    c, audio, plan, grid, win = case(riff_gain)
    args = dict(window=(win.start_s, win.end_s), grid=grid, bg=plan["b_groove_bar"], bars=plan["intro"]["bars"],
                source_peak=float(np.abs(audio).max()))
    return T.redrum_build(audio, c.layers["drums"], RATE, **{**args, **kw}), c, audio, plan, grid


def edit_of(rd):
    # the QA's source is the song from the entry on (with the pre-roll before it), as ``intro_render`` gives it: ``dropout`` compares
    # the song part of the audio with it at the same place
    return intro_qa.Edit(rd["audio"], RATE, rd["bpm"], rd["beats"], rd["entry_s"], rd["splices_s"], rd["source"][rd["entry"] - rd["pre"]:],
                         None, [], source_lead_s=rd["pre"] / RATE)


# --- the decision, from the owner's song 03 numbers -------------------------------------------------------------

def test_song_03_numbers_open_on_a_riff_and_the_drums_have_an_eight_bar_opening_to_sit_under():
    d = json.loads((REAL / "intro_real_03.json").read_text())
    rms = intro_anchor.bar_rms(d["drums_db_per_bar"])
    ok = rms >= intro_anchor.GROOVE_RATIO * float(np.median(rms))          # the anchor's drum-level rule (support not in the fixture)
    bg = next(b for b in range(len(ok) - 1) if ok[b] and ok[b + 1])
    assert d["drums_db_per_bar"][bg - 1] < d["drums_db_per_bar"][bg] - 10          # a bare opening, then the groove
    assert T.redrum_span(bg, 8) == 8 and T.redrum_span(bg, 16) == 8                   # the whole 8-bar opening, rounded to loops
    # the melody numbers the coordinator measured on song 03: bar 4 at -18.8 dB against a median of -29.8
    rows = [{"bar": b, "start_s": b * 1.0, "end_s": b + 1.0, "level_db": -29.8, "eligible": True, "pad_like": False,
             "stab_like": False, "crest_db": 9.0} for b in range(12)]
    rows[4]["level_db"] = -18.8
    got = T.choose_source(rows, None, None, 4, np.zeros((RATE, 2), np.float32), RATE)
    assert got["reason"] == "redrum_not_built" and got["riff_bar"] == 4 and got["riff_db"] == -18.8
    assert got["median_db"] == pytest.approx(-29.8)
    rows[4]["level_db"] = -40.0                                                       # a quiet bar is no riff
    assert T.choose_source(rows, None, None, 4, np.zeros((RATE, 2), np.float32), RATE)["reason"] != "redrum_not_built"


def test_the_span_is_the_last_whole_loops_of_the_opening_and_short_openings_are_refused():
    assert [T.redrum_span(bg, 8) for bg in (1, 3, 4, 5, 7, 8, 12)] == [None, None, 4, 4, 4, 8, 8]
    assert T.redrum_span(16, 16) == 16 and T.redrum_span(10, 16) == 8
    c, audio, plan, grid, win = case()
    short = T.redrum_build(audio, c.layers["drums"], RATE, window=(win.start_s, win.end_s), grid=grid, bg=3, bars=8,
                           source_peak=1.0)
    assert short["status"] == "refused" and short["reason"] == "redrum_opening_short"


# --- the audio -------------------------------------------------------------------------------------------------

def test_the_song_is_untouched_from_the_entry_and_the_drums_stop_before_its_attack():
    rd, c, audio, plan, grid = build()
    assert rd["status"] == "ok" and rd["bars"] == 4
    e, g, pre = rd["entry"], rd["g"], rd["pre"]
    src = intro_loop.place(audio, len(rd["audio"]), g - pre)                 # the song as the file sees it (the opening starts at 0)
    assert np.array_equal(rd["audio"][e:], src[e:])                       # sample-identical from the entry
    end = rd["fade_end"]
    assert end == e - int(round(0.0075 * RATE)) and np.array_equal(rd["audio"][end:e], src[end:e])   # gone 7.5 ms before it
    assert np.abs(rd["audio"][:e] - src[:e]).max() > 0 and len(rd["audio"]) == len(audio) - g + pre
    assert rd["entry_s"] == pytest.approx(e / RATE)


def test_the_drums_sit_on_the_songs_own_grid_at_every_loop_seam():
    rd, c, audio, plan, grid = build()
    bar = 240.0 / rd["bpm"]
    assert len(rd["splices_s"]) == rd["bars"] // 4                                        # one seam per loop copy after the first + the entry
    assert rd["splices_s"][-1] == pytest.approx(rd["entry_s"])
    for s in rd["splices_s"][:-1]:
        assert (s - intro_loop.PREROLL_S) / bar == pytest.approx(round((s - intro_loop.PREROLL_S) / bar), abs=0.002)
    diff = rd["audio"][:rd["entry"]] - rd["source"][:rd["entry"]]                          # what was added: drums, nothing else
    dm = to_mono(c.layers["drums"])
    assert not np.abs(diff[rd["fade_end"]:]).any()                                         # added nothing at or after the fade end
    assert np.abs(diff).max() > 0 and np.abs(to_mono(diff)).max() <= 4 * np.abs(dm).max() * 1.0001
    assert np.abs(rd["audio"]).max() <= np.abs(audio).max() + 1e-6                          # never over the source's peak


def test_the_gain_search_stays_at_or_under_the_loudness_target_and_the_source_peak():
    rd, c, audio, plan, grid = build()
    assert rd["intro_lufs"] <= rd["target_lufs"] + 0.01 or rd["limited_by_peak"] is False
    assert rd["target_lufs"] == pytest.approx(rd["body_lufs"] - T.REDRUM_UNDER_BODY_LU)
    assert T.REDRUM_GAIN_DB[0] <= rd["gain_db"] <= T.REDRUM_GAIN_DB[1]
    tight = build(source_peak=float(np.abs(audio).max()) * 0.999)[0]                      # a source peak the sum cannot pass
    assert tight["status"] == "ok" and np.abs(tight["audio"]).max() <= float(np.abs(audio).max()) * 0.999 + 1e-6 \
        or tight["gain_db"] == T.REDRUM_GAIN_DB[0]


def test_an_opening_already_louder_than_the_body_refuses_and_a_song_with_no_song_left_refuses():
    c, audio, plan, grid, win = case()
    loud = (audio * 1.0).copy()
    loud[:int(5 * RATE)] *= 40.0                                                          # the opening 32 dB over the rest
    rd = T.redrum_build(loud, c.layers["drums"], RATE, window=(win.start_s, win.end_s), grid=grid,
                        bg=plan["b_groove_bar"], bars=8, source_peak=float(np.abs(loud).max()))
    assert rd["status"] == "refused" and rd["reason"] == "redrum_opening_too_loud"
    tiny = audio[:int(grid[plan["b_groove_bar"]] * RATE) + RATE]
    gone = T.redrum_build(tiny, c.layers["drums"][:len(tiny)], RATE, window=(win.start_s, win.end_s), grid=grid,
                          bg=plan["b_groove_bar"], bars=8, source_peak=1.0)
    assert gone["status"] == "refused"


# --- the gates -------------------------------------------------------------------------------------------------

def test_the_edit_passes_grid_splice_and_loudness_on_the_fixture_and_mud_is_the_one_margin_that_is_thin():
    rd, *_ = build()
    q = intro_qa.validate(edit_of(rd))
    assert q.checks["grid"].passed and q.checks["splice"].passed and q.checks["loudness"].passed
    m = q.checks["mud"].measured
    gap = m["r_mud_intro_db"] - (m["r_mud_chorus_db"] - intro_qa.MUD_MARGIN_DB)
    assert gap < 0.5                       # measured: the full-level riff sits about 0.03 dB over the mud limit on this fixture


def test_a_quieter_riff_passes_every_gate():
    rd, *_ = build(0.7)
    q = intro_qa.validate(edit_of(rd))
    assert rd["status"] == "ok" and q.passed, q.failed
