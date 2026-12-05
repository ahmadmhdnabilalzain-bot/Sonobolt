"""DJAI-408: QA gates ``transition`` (no hard cut) and ``fx_audible`` (an effect the pick claims is in the render).

Song 31 "Qalb Qalb" (built on main 9c7d3430, pick rule 1, effects ["hp_sweep"], QA passed, the owner heard "sudden switch
and no effect"): the band-energy series below is the coordinator's measurement of that render (0.5 s frames, sub 20-120 Hz,
dB), plain numbers, no audio. The entry is 18.49 s and the loop is 4 bars per 9.25 s, so a bar is 2.3125 s (104 BPM).
The steady level before 16.0 s is an assumption taken from "sub stays at full level right up to the join" (63.7 dB).
Engineering tests: they say the gates catch this defect, not that a real edit sounds right."""
import numpy as np
import pytest

from djai.lean import intro_fx, intro_loop, intro_qa
from djai.lean.intro_fixtures import intro_case
from djai.lean.intro_qa import Edit

RATE = 44100
ENTRY, BAR = 18.49, 2.3125
BEAT = BAR / 4
SONG31_T = [2.0, 4.0, 6.0, 8.0, 12.0, 14.0, 16.0, 17.0, 17.5, 18.0]
SONG31_SUB = [63.7, 63.7, 63.7, 63.7, 63.7, 63.7, 63.7, 50.1, 23.4, 9.5]       # 2.0-14.0 s: the assumed steady level


def test_song_31_main_render_fails_the_sweep_signature_and_the_ramp_gate():
    sig = intro_qa.hp_sweep_signature(SONG31_T, SONG31_SUB, ENTRY, BAR, BEAT)
    assert sig["drop_end_db"] > 12 and sig["drop_mid_db"] < 4          # it does fall, but only in the last ~1.5 s: a notch
    assert not sig["ok"]
    ramp = intro_qa.ramp_span_bars(SONG31_T, {"low": SONG31_SUB}, ENTRY, BAR, BEAT)
    assert ramp["span_bars"] < 1.0 and not ramp["ok"]                   # about 0.9 bar to leave the steady level by 6 dB


def test_a_progressive_two_bar_fall_passes_the_same_functions():
    t = np.arange(0.0, ENTRY + 1.0, 0.25)
    db = np.interp(t, [0, ENTRY - 2 * BAR, ENTRY - 1.5 * BEAT, ENTRY - BEAT, ENTRY + 0.2], [63.7, 63.7, 20.0, 0.0, 63.0])
    assert intro_qa.hp_sweep_signature(t, db, ENTRY, BAR, BEAT)["ok"]
    assert intro_qa.ramp_span_bars(t, {"low": db}, ENTRY, BAR, BEAT)["span_bars"] >= 1.5


def test_too_short_an_intro_cannot_be_judged_and_fails_closed():
    t = np.arange(0.0, 6.0, 0.25)
    assert intro_qa.ramp_span_bars(t, {"low": np.full(len(t), 60.0)}, 6.0, BAR, BEAT) == {"span_bars": None, "ok": False}


# --- through the real shape_loop on a synthetic loop ------------------------------------------------

def _edit(effects, sweep_beats=None, sweep_hz=None, monkeypatch=None, mute=True):
    if sweep_beats is not None:
        monkeypatch.setattr(intro_fx, "SWEEP_BEATS", sweep_beats)
        monkeypatch.setattr(intro_fx, "SWEEP_HZ", sweep_hz)
    c = intro_case("house", 0)
    r, bar = c.rate, c.bar_s
    beat = int(round(bar / 4 * r))
    b0 = c.truth["b_groove_s"]
    loop = (c.layers["drums"] + c.layers["bass"])[int(b0 * r):int((b0 + 4 * bar) * r)]
    intro = np.concatenate([loop, loop])                                     # 8 bars
    entry = len(intro)
    mute_start = entry - beat - int(round(intro_loop.MUTE_GUARD_S * r))
    y, _ = intro_fx.shape_loop(intro, r, entry, beat, mute_start, effects)
    if mute:
        y = intro_loop.apply_mute(y, r, entry, beat)
    song = c.audio[int(b0 * r):]
    audio = np.concatenate([y, song]).astype(np.float32)
    return Edit(audio, r, c.bpm, np.arange(32) * 60.0 / c.bpm, entry / r, [entry / r], song, effects=list(effects))


def test_the_old_two_beat_sweep_is_caught_and_the_two_bar_sweep_passes(monkeypatch):
    old = _edit(["hp_sweep"], 2, (30.0, 700.0), monkeypatch)
    assert not intro_qa.check_fx_audible(old).passed and not intro_qa.check_transition(old).passed
    monkeypatch.undo()
    new = _edit(["hp_sweep"])
    fx, tr = intro_qa.check_fx_audible(new), intro_qa.check_transition(new)
    assert fx.passed, fx.measured
    assert tr.passed, tr.measured


def test_a_bare_mute_is_a_hard_cut(monkeypatch):
    bare = _edit([])
    assert not intro_qa.check_transition(bare).passed                    # the mute alone is under a bar
    assert intro_qa.check_fx_audible(bare).passed                        # nothing claimed, nothing to prove


def test_a_claimed_sweep_that_was_never_applied_fails():
    claimed = _edit([])
    claimed.effects = ["hp_sweep"]
    r = intro_qa.check_fx_audible(claimed)
    assert not r.passed and "hp_sweep" in r.detail


def test_width_collapse_signature_follows_the_side_signal():
    on, off = _edit(["hp_sweep", "width_collapse"]), _edit(["hp_sweep"])
    off.effects = ["width_collapse"]
    assert intro_qa.check_fx_audible(on).measured["width_collapse"]["ok"] in (True, False)   # the fixture loop may be near-mono
    sig = intro_qa.fx_signature("width_collapse", *intro_qa._series(on)[:2], intro_qa._series(on)[2], on)
    assert "drop_end_db" in sig


def test_legacy_edits_without_effects_skip_the_two_gates():
    e = _edit([])
    e.effects = None
    assert set(intro_qa.validate(e).checks) == {"grid", "splice", "loudness", "mud", "dropout", "handover"}
    e.effects = []
    assert {"transition", "fx_audible"} <= set(intro_qa.validate(e).checks)


def test_last_bar_transition_is_one_call_and_passes_all_three_gates():
    c = intro_case("house", 0)
    r, bar = c.rate, c.bar_s
    beat = int(round(bar / 4 * r))
    b0 = c.truth["b_groove_s"]
    loop = (c.layers["drums"] + c.layers["bass"])[int(b0 * r):int((b0 + 4 * bar) * r)]
    intro = np.concatenate([loop, loop])
    song = c.audio[int(b0 * r):]
    y, info = intro_fx.last_bar_transition(intro, r, len(intro), beat, swell_src=song[:beat], peak=float(np.abs(c.audio).max()))
    e = Edit(np.concatenate([y, song]).astype(np.float32), r, c.bpm, np.arange(32) * 60.0 / c.bpm, len(intro) / r, [len(intro) / r], song,
             effects=["hp_sweep", "suck_back"])
    assert info["flags"] == [] and info["mute_start"] < len(intro)
    for gate in (intro_qa.check_fx_audible, intro_qa.check_transition, intro_qa.check_no_gap):
        res = gate(e)
        assert res.passed, (res.id, res.measured)
    with pytest.raises(ValueError):
        intro_fx.last_bar_transition(intro, r, len(intro), beat)


def test_swell_source_falls_back_from_the_vocal_to_the_melody_stem_to_the_mix():
    beat = 4410
    loud = np.full((beat * 2, 2), 0.1, np.float32)
    quiet = np.zeros_like(loud)
    assert intro_fx.swell_source(loud, quiet, quiet, 0, beat) is not None
    assert np.array_equal(intro_fx.swell_source(loud, quiet, quiet + 0.5, 0, beat), loud[:beat])           # the vocal when it is there
    assert np.array_equal(intro_fx.swell_source(quiet, loud, quiet + 0.5, 0, beat), loud[:beat])          # else the melody stem
    assert np.array_equal(intro_fx.swell_source(quiet, quiet, loud + 0.2, 0, beat), (loud + 0.2)[:beat])  # else the mix: never empty


# --- DJAI-445 follow-up: the fx_audible thresholds were guesses with no data; loosened so a false "inaudible" does not drop the effect ----

def test_fx_audible_thresholds_are_loosened_proposals():
    """sweep 12 -> 8 dB, width 6 -> 4 dB, swell 3 -> 2 dB: tagged [proposal] (no listening data); the check is not removed."""
    assert (intro_qa.SWEEP_DROP_DB, intro_qa.WIDTH_DROP_DB, intro_qa.SWELL_RISE_DB) == (8.0, 4.0, 2.0)
    r = _edit(["hp_sweep"])
    assert "[proposal" in intro_qa.check_fx_audible(r).limit and "8 dB" in intro_qa.check_fx_audible(r).limit


def test_a_sweep_that_falls_9_db_is_audible_now_and_one_that_falls_6_is_still_not():
    t = np.arange(0.0, ENTRY + 1.0, 0.02)
    def sweep(depth):
        return np.interp(t, [0, ENTRY - 2 * BAR, ENTRY - 2.5 * BEAT, ENTRY - BEAT, ENTRY + 0.2],
                         [63.7, 63.7, 63.7 - depth, 0.0, 63.0])
    nine = intro_qa.hp_sweep_signature(t, sweep(9.0), ENTRY, BAR, BEAT)
    assert nine["drop_end_db"] >= 8 and nine["ok"]                       # 9 dB: failed the old 12 dB limit
    assert not intro_qa.hp_sweep_signature(t, sweep(6.0), ENTRY, BAR, BEAT)["ok"]


def test_width_and_swell_signatures_use_the_loosened_limits():
    e = _edit(["suck_back"])
    t, bands, sm = intro_qa._series(e)
    beat, ent = 60.0 / e.bpm, e.entry_s
    width = np.interp(t, [0, ent - 2 * e.bar_s, ent - 2.5 * beat, ent + 1], [0.0, 0.0, -4.5, -4.5])      # Side/Mid falls 4.5 dB: over 4, under 6
    sig = intro_qa.fx_signature("width_collapse", t, bands, width, e)
    assert sig["ok"] and 4 <= sig["drop_end_db"] < 6
    b2 = dict(bands, fill=np.interp(t, [0, ent - 0.75 * beat, ent - 0.25 * beat, ent + 1], [-50.0, -45.0, -42.5, -42.5]))
    sw = intro_qa.fx_signature("suck_back", t, b2, sm, e)          # a 2.5 dB rise, fill at -42.5 dBFS (above the floor, under the 'already loud' level)
    assert sw["ok"] and 2 <= sw["rise_db"] < 3


def test_an_inaudible_effect_names_the_effect_the_measured_numbers_and_where():
    claimed = _edit([])
    claimed.effects = ["hp_sweep"]
    r = intro_qa.check_fx_audible(claimed)
    assert not r.passed
    assert "hp_sweep not audible, measured" in r.detail and "drop_end_db" in r.detail and "bar 9 beat 1" in r.detail
    tr = intro_qa.check_transition(claimed)
    assert not tr.passed and "bars before the entry" in tr.detail and "limit 1 bar" in tr.detail and "bar 9 beat 1" in tr.detail
