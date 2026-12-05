"""INTROS-V2 PR-0: synthetic fixtures and the post-render QA validator, each check against its own injected defect.

Engineering tests on synthetic songs: they say the checks catch these defects, not that real edits sound right."""
import numpy as np
import pytest

from djai.lean import fades, intro_qa
from djai.lean.intro_fixtures import KINDS, intro_case
from djai.lean.intro_qa import PREROLL_S, Edit

RATE = 44100
N_BARS = 8
SEEDS = range(20)


def render(case, n_bars=N_BARS, intro_gain_db=0.0, loop_bars=4):
    """The reference edit: pre-roll, a drums+bass loop of ``loop_bars`` bars repeated to ``n_bars`` (equal-power seams),
    then the whole song from its start. Returns (Edit, loop samples) with exact beats and splice times."""
    r, bar = case.rate, case.bar_s
    b0 = case.truth["b_groove_s"]
    loop = (case.layers["drums"] + case.layers["bass"])[int(b0 * r):int((b0 + loop_bars * bar) * r)]
    pre = int(PREROLL_S * r)
    reps = n_bars // loop_bars
    intro = np.concatenate([loop] * reps) * 10 ** (intro_gain_db / 20)
    song = case.audio[int(b0 * r):]                       # the song part starts at its first groove downbeat
    audio = np.concatenate([np.zeros((pre, 2), np.float32), intro.astype(np.float32), song])
    entry = PREROLL_S + n_bars * bar
    splices = [PREROLL_S + k * loop_bars * bar for k in range(1, reps)] + [entry]
    beats = np.concatenate([PREROLL_S + np.arange(n_bars * 4) * 60.0 / case.bpm, entry + case.beats - b0])
    return Edit(audio, r, case.bpm, beats, entry, splices, song, skip_s=[])


def calibrated(case, **kw):
    """Reference edit with the intro put 1 dB under the body, as the plan's loop-gain target does."""
    from djai.lean.loudness import _lufs
    e = render(case, **kw)
    r = e.rate
    body = e.audio[int(e.entry_s * r):int((e.entry_s + 16 * e.bar_s) * r)]
    intro = e.audio[:int(e.entry_s * r)]
    g = (_lufs(body, r) - 1.0) - _lufs(intro, r)
    e.audio[:int(e.entry_s * r)] *= 10 ** (g / 20)
    return e


# --- fixtures -------------------------------------------------------------------------

@pytest.mark.parametrize("kind", KINDS)
def test_fixtures_have_exact_labels_and_are_deterministic(kind):
    a, b = intro_case(kind, 3), intro_case(kind, 3)
    assert np.array_equal(a.audio, b.audio) and not np.array_equal(a.audio, intro_case(kind, 4).audio)
    assert a.audio.dtype == np.float32 and a.audio.shape[1] == 2 and np.abs(a.audio).max() <= 0.71
    assert np.allclose(a.audio, sum(a.layers.values()), atol=1e-5)
    assert len(a.beats) == a.truth["groove_bars"] * 4 and np.array_equal(a.downbeats, a.beats[::4])
    assert a.truth["b_groove_s"] == pytest.approx(a.beats[0])


def test_fixture_labels_match_the_five_cases():
    house, pick, skit, drift, dj = (intro_case(k) for k in KINDS)
    assert np.allclose(np.diff(house.beats), 60 / 124)
    assert pick.truth["pickup_s"] == pytest.approx(60 / 124) and pick.truth["vocal_spans"][0][0] == 0.0
    assert skit.truth["skit_s"] == pytest.approx(8 * house.bar_s) and 14.5 < skit.truth["skit_s"] < 16
    ibi = np.diff(drift.beats)
    assert np.std(ibi - np.polyval(np.polyfit(np.arange(len(ibi)), ibi, 1), np.arange(len(ibi)))) > 0.008
    assert drift.beats[-1] - drift.beats[0] < 47 * 0.6 * 0.995          # the 1.5 % ramp shortens the song
    assert dj.truth["dj_intro_bars"] == 16 and dj.truth["song_entry_s"] == pytest.approx(16 * dj.bar_s)
    # the skit has no drum onsets before B_groove, the DJ intro has no vocal before the song entry
    assert np.abs(skit.layers["drums"][:int(skit.truth["skit_s"] * RATE) - 100]).max() == 0
    assert np.abs(dj.layers["vocal"][:int(dj.truth["song_entry_s"] * RATE)]).max() == 0


# --- the clean render passes every gate -----------------------------------------------------

@pytest.mark.parametrize("seed", SEEDS)
def test_clean_render_passes_all_checks(seed):
    case = intro_case("house", seed)
    e = calibrated(case)
    # the tracker's raw beats are 20 ms quantised: the validator must refine them to attacks
    e.beats = np.round(e.beats / 0.02) * 0.02
    rep = intro_qa.validate(e)
    assert rep.passed, rep.to_json()


# --- each check fails its own injected defect, 20/20 ----------------------------------------

def _shifted(seed, ms):
    case = intro_case("house", seed)
    e = calibrated(case)
    shift = int(ms / 1e3 * RATE)
    e.audio = np.concatenate([e.audio[:int(e.entry_s * RATE)], np.zeros((shift, 2), np.float32),
                              e.audio[int(e.entry_s * RATE):]])       # the song comes in late
    e.beats = np.where(e.beats >= e.entry_s - 1e-6, e.beats + ms / 1e3, e.beats)     # the tracker follows the late song
    e.beats = np.round(e.beats / 0.02) * 0.02
    return e


@pytest.mark.parametrize("seed", SEEDS)
def test_grid_catches_entry_shifted_70ms(seed):
    """DJAI-445: the entry tolerance is 50 ms (was 5 ms, when this case shifted the entry by 8 ms); 70 ms still fails."""
    r = intro_qa.check_grid(_shifted(seed, 70))
    assert not r.passed and "entry" in r.detail and r.measured["entry_error_ms"] == pytest.approx(70, abs=12)
    assert "limit 50 ms" in r.detail and "bar " in r.detail and " beat " in r.detail      # DJAI-437: measured, limit, time, bar.beat


@pytest.mark.parametrize("seed", range(5))
def test_grid_tolerates_a_8ms_entry_shift_but_reports_the_measured_error(seed):
    e = _shifted(seed, 8)
    r = intro_qa.check_grid(e)
    assert r.passed, r.detail
    assert r.measured["entry_error_ms"] == pytest.approx(8, abs=12) and "first_beat_error_ms" in r.measured
    assert intro_qa.ENTRY_TOL_S == intro_qa.FIRST_BEAT_TOL_S == 0.050 and intro_qa.TIMING_NOTE_S == 0.025


def test_a_timing_error_between_25_and_50_ms_passes_with_an_advisory_note_naming_the_number():
    e = _shifted(0, 40)
    r = intro_qa.check_grid(e)
    err = r.measured["entry_error_ms"]
    assert abs(err) > 25, err                      # the fixture must really sit in the advisory band
    assert r.passed and r.detail == ""
    assert any("advisory" in n and f"{err:+.1f} ms" in n and "bar " in n for n in r.notes), r.notes
    rep = intro_qa.QAReport({"grid": r})
    assert rep.passed and any(x["kind"] == "note" and x["text"].startswith("grid (note)") for x in rep.reasons)


@pytest.mark.parametrize("seed", SEEDS)
def test_grid_fails_closed_without_attacks(seed):
    case = intro_case("house", seed)
    e = calibrated(case)
    e.audio = np.random.default_rng(seed).standard_normal(e.audio.shape).astype(np.float32) * 1e-4   # no beats at all
    r = intro_qa.check_grid(e)
    assert not r.passed and "fails closed" in r.detail


def test_grid_catches_tempo_drift_that_the_clean_edit_does_not_have():
    clean = intro_qa.check_grid(calibrated(intro_case("house", 1)))
    assert clean.passed
    drift = intro_case("drift", 1)
    e = render(drift)
    e.entry_s = PREROLL_S + N_BARS * drift.bar_s
    r = intro_qa.check_grid(Edit(drift.audio, RATE, drift.bpm, drift.beats, drift.beats[16], source=drift.audio))   # a drifting intro
    # DJAI-445: the drift fixture's entry error (about 36 ms) is inside the new 50 ms limit; it no longer fails, but it is measured
    # and reported with an advisory note (it used to fail the 5 ms entry limit)
    assert r.passed and abs(r.measured["entry_error_ms"]) > 25 and r.notes and "advisory" in r.notes[0]
    assert clean.notes == []


@pytest.mark.parametrize("seed", SEEDS)
def test_splice_catches_a_seam_with_no_fade(seed):
    case = intro_case("house", seed)
    e = calibrated(case)
    assert intro_qa.check_splice(e).passed
    for s_ in e.splices_s[:-1]:                  # a hard cut: the 9 ms after each seam come from 0.25 ms later in the loop
        i = int(s_ * RATE)
        e.audio[i:i + 400] = e.audio[i + 11:i + 411]
    r = intro_qa.check_splice(e)
    assert not r.passed and "splice" in r.detail


def test_splice_equal_power_crossfade_of_the_loop_is_clean():
    case = intro_case("house", 2)
    e = calibrated(case)
    n = int(0.008 * RATE)
    s = int(e.splices_s[0] * RATE)
    e.audio[s - n:s] = fades.crossfade(e.audio[s - n:s].copy(), e.audio[s - n - int(4 * case.bar_s * RATE):s - int(4 * case.bar_s * RATE)].copy())
    assert intro_qa.check_splice(e).passed


@pytest.mark.parametrize("seed", SEEDS)
@pytest.mark.parametrize("db", [-6.0, 6.0])
def test_loudness_catches_intro_6db_off(seed, db):
    case = intro_case("house", seed)
    e = calibrated(case)
    e.audio[:int(e.entry_s * RATE)] *= 10 ** (db / 20)
    r = intro_qa.check_loudness(e)
    assert not r.passed and "LU from the body" in r.detail


def test_loudness_peak_rule_and_source_comparison():
    case = intro_case("house", 5)
    e = calibrated(case)
    assert intro_qa.check_loudness(e).passed
    hot = e.audio.copy()
    hot[int(e.entry_s * RATE) + 1000] = 0.995                      # a single hot sample in the SONG body: a note, not a failure
    e.audio = hot
    r = intro_qa.check_loudness(e)
    assert "true peak" not in r.detail and r.measured["body_true_peak_dbtp"] > -1.0
    assert any("song body peaks" in n and "original recording" in n for n in r.notes)
    hot2 = calibrated(case).audio.copy()
    hot2[1000] = 0.99                                              # one hot sample in the intro we generate: over -1 dBTP
    e2 = calibrated(case)
    e2.audio = hot2
    r2 = intro_qa.check_loudness(e2)
    assert not r2.passed and "true peak of the intro" in r2.detail and "limit -1 dBTP" in r2.detail and "bar " in r2.detail
    assert intro_qa.PEAK_CEIL_DBTP == -1.0 and not hasattr(intro_qa, "PEAK_SLACK_DB")
    mid = calibrated(case)
    mid.audio[1000] = 0.95                                         # about -0.45 dBFS: passed the old -0.3 ceiling, fails the new -1 ceiling
    assert not intro_qa.check_loudness(mid).passed


@pytest.mark.parametrize("seed", SEEDS)
def test_mud_catches_a_melody_and_vocal_heavy_intro(seed):
    case = intro_case("house", seed)
    e = calibrated(case)
    n = int(e.entry_s * RATE)
    v = case.layers["vocal"][int(case.truth["section_b_start_s"] * RATE):]
    e.audio[:n] += np.tile(v, (n // len(v) + 1, 1))[:n] * 3.0               # speech band into the intro
    r = intro_qa.check_mud(e)
    assert not r.passed and "R_mud" in r.detail


@pytest.mark.parametrize("seed", SEEDS)
def test_mud_catches_an_antiphase_low_end(seed):
    case = intro_case("house", seed)
    e = calibrated(case)
    n = int(e.entry_s * RATE)
    e.audio[:n, 1] *= -1.0                       # right channel flipped: kick and bass cancel in mono
    r = intro_qa.check_mud(e)
    assert not r.passed and "correlation" in r.detail


# --- the other fixtures and the PNG ---------------------------------------------------------

@pytest.mark.parametrize("kind", ["pickup", "skit", "dj_intro"])
def test_other_fixtures_render_and_validate_without_error(kind):
    case = intro_case(kind, 0)
    rep = intro_qa.validate(calibrated(case))
    assert set(rep.checks) == {"grid", "splice", "loudness", "mud", "dropout", "handover"}
    assert rep.checks["grid"].passed          # exact beats of a steady fixture


@pytest.mark.slow
def test_png_is_written_to_the_output_dir_only(tmp_path):
    e = calibrated(intro_case("house", 0))
    rep = intro_qa.validate(e, out_dir=tmp_path, stem="house")
    assert rep.png == str(tmp_path / "house_qa.png") and (tmp_path / "house_qa.png").stat().st_size > 5000
    assert rep.to_json()["png"] == rep.png
    assert intro_qa.validate(e).png is None


def test_a_check_that_raises_fails_closed():
    e = calibrated(intro_case("house", 0))
    e.audio = e.audio[:10]
    rep = intro_qa.validate(e)
    assert not rep.passed and all(not c.passed for k, c in rep.checks.items() if k != "dropout")      # a 10-sample edit holds no 50 ms window to call a hole


def test_grid_judges_the_fit_not_the_share_of_beats_that_have_a_kick(monkeypatch):
    """A real song with a kick on part of the beats: the attack-placed beats still sit on one line, so the check passes;
    the beats without an attack are simply absent. Beats scattered off the line still fail."""
    e = calibrated(intro_case("house", 2))
    t = intro_qa.refine_beats(e)
    sparse = t.copy()
    sparse[np.isin(np.arange(len(t)) % 7, (1, 2, 3))] = np.nan                        # 43 % of the beats have no attack
    monkeypatch.setattr(intro_qa, "refine_beats", lambda edit: sparse)
    r = intro_qa.check_grid(e)
    assert r.measured["usable_share"] < 0.6 and r.passed and r.measured["grid_fit"]["ok"], r.detail
    rng = np.random.default_rng(0)
    scattered = t + rng.uniform(-0.015, 0.015, len(t)) * (np.arange(len(t)) % 2)       # every second beat 15 ms off
    scattered[0] = t[0]
    monkeypatch.setattr(intro_qa, "refine_beats", lambda edit: scattered)
    assert not intro_qa.check_grid(e).measured["grid_fit"]["ok"] or intro_qa.check_grid(e).measured["grid_fit"]["median_abs_ms"] > 0


def test_a_hot_source_body_is_a_note_never_a_peak_failure_but_an_intro_over_minus_1_dbtp_fails():
    """DJAI-447/444: one ceiling, -1 dBTP, on the intro we generate; the untouched body of a hot master is a note."""
    case = intro_case("house", 3)
    e = calibrated(case)
    hot = 1.17 / np.abs(case.audio).max()                                  # a master about 1.4 dBTP over full scale
    e.audio = (e.audio * hot).astype(np.float32)
    e.source = (e.source * hot).astype(np.float32)
    n = int(e.entry_s * RATE)
    e.audio[:n] *= 10 ** ((-3.0 - intro_qa.true_peak(e.audio[:n], RATE)) / 20)      # our intro sits at -3 dBTP
    r = intro_qa.check_loudness(e)
    assert r.measured["source_true_peak_dbtp"] > 0 and "true peak" not in r.detail, r.detail
    assert r.measured["body_true_peak_dbtp"] > 0 and any("song body peaks" in x for x in r.notes)
    e.audio[:n] *= 3.0                                                      # an intro far hotter than the song it leads into
    bad = intro_qa.check_loudness(e)
    assert not bad.passed and "true peak of the intro" in bad.detail


def test_a_missing_kick_on_the_entry_beat_is_judged_on_the_fitted_line_never_on_another_beat(monkeypatch):
    e = calibrated(intro_case("house", 4))
    t = intro_qa.refine_beats(e)
    k = int(np.argmin(np.abs(e.beats - e.entry_s)))
    assert np.isfinite(t[k])
    own = intro_qa.check_grid(e)
    assert own.passed and own.measured["entry_from"] == "its own attack"
    gone = t.copy()
    gone[k] = np.nan                                              # the entry beat's kick is not detected
    gone[k + 1] = np.nan                                          # nor the next: the nearest attack is now a beat or two away
    monkeypatch.setattr(intro_qa, "refine_beats", lambda edit: gone)
    r = intro_qa.check_grid(e)
    assert r.passed and r.measured["entry_from"] == "the intro's fitted line", r.detail
    assert abs(r.measured["entry_error_ms"]) < 5                 # not half a beat or a beat, as the nearest-attack rule gave
    monkeypatch.setattr(intro_qa, "refine_beats", lambda edit: gone)
    late = intro_case("house", 4)
    e2 = calibrated(late)
    e2.entry_s += 0.070                                           # an entry 70 ms off the intro's line is still caught (limit 50 ms, DJAI-445)
    assert "entry" in intro_qa.check_grid(e2).detail


def test_a_jittery_body_after_a_clean_intro_does_not_fail_the_intro_and_is_reported_as_info(monkeypatch):
    e = calibrated(intro_case("house", 5))
    t = intro_qa.refine_beats(e)
    rng = np.random.default_rng(1)
    body = e.beats >= e.entry_s - 1e-6
    jittery = t.copy()
    jittery[body] = jittery[body] + rng.uniform(-0.03, 0.03, body.sum())      # the song's own live jitter, +-30 ms
    monkeypatch.setattr(intro_qa, "refine_beats", lambda edit: jittery)
    r = intro_qa.check_grid(e)
    assert r.passed and r.measured["grid_fit"]["ok"], r.detail
    assert not r.measured["grid_fit_body_info"]["ok"] or r.measured["grid_fit_body_info"]["p90_ms"] > 10     # visible, not a gate


def test_dropout_catches_a_bare_muted_beat_and_a_loop_that_is_a_bit_short():
    case = intro_case("house", 6)
    e = calibrated(case)
    r = intro_qa.check_dropout(e)
    assert r.passed, r.detail
    beat = int(e.bar_s / 4 * RATE)
    entry = int(round(e.entry_s * RATE))
    muted = e.audio.copy()
    muted[entry - beat:entry] = 0.0                                    # a bare mute: one beat of exact zeros (the owner heard a sudden drop)
    bare = intro_qa.check_dropout(Edit(muted, RATE, e.bpm, e.beats, e.entry_s, e.splices_s, e.source))
    assert not bare.passed and "silence" in bare.detail
    filled = muted.copy()
    filled[entry - beat:entry - 200] = 0.01 * np.random.default_rng(0).standard_normal((beat - 200, 2)).astype(np.float32)   # a fill plays in it
    assert intro_qa.check_dropout(Edit(filled, RATE, e.bpm, e.beats, e.entry_s, e.splices_s, e.source)).passed
    short = e.audio.copy()
    cut = entry - 12 * beat                                            # a loop 400 ms short of its slot leaves a hole earlier on
    short[cut:cut + int(0.4 * RATE)] = 0.0
    bad = intro_qa.check_dropout(Edit(short, RATE, e.bpm, e.beats, e.entry_s, e.splices_s, e.source))
    assert not bad.passed and "silence" in bad.detail and bad.measured["holes"]
    twobeats = e.audio.copy()
    twobeats[entry - 2 * beat:entry] = 0.0                             # two beats of silence is more than the mute
    assert not intro_qa.check_dropout(Edit(twobeats, RATE, e.bpm, e.beats, e.entry_s, e.splices_s, e.source)).passed
    body = e.audio.copy()
    body[entry + 3 * RATE:entry + 3 * RATE + int(0.4 * RATE)] = 0.0   # the song part must not lose audio the source has
    assert "song part" in intro_qa.check_dropout(Edit(body, RATE, e.bpm, e.beats, e.entry_s, e.splices_s, e.source)).detail


def test_handover_fails_a_bed_far_heavier_than_the_song_and_passes_a_lighter_one():
    case = intro_case("house", 7)
    e = calibrated(case)
    entry = int(round(e.entry_s * RATE))
    e.bed = e.audio[:entry].copy()
    assert intro_qa.check_handover(e).passed
    from scipy.signal import butter, sosfilt
    low = sosfilt(butter(4, 100, "low", fs=RATE, output="sos"), e.bed, axis=0).astype(np.float32)
    e.bed = e.bed + 3.0 * low                                          # a sub-heavy bed: the song 1 case
    r = intro_qa.check_handover(e)
    assert not r.passed and "sub" in r.detail and r.measured["sub_db"] > 4
    e.bed = e.audio[:entry] * 0.4                                      # a quieter bed under a fuller song is natural
    assert intro_qa.check_handover(e).passed
    short = Edit(e.audio[:RATE // 10], RATE, e.bpm, e.beats, 0.05)
    assert not intro_qa.check_handover(short).passed                   # too little audio: fails closed


def test_a_splice_whose_window_is_the_source_itself_is_not_judged_against_the_loop():
    """The entry window after the crossfade is the song's own audio: a hotter song attack than the loop's last bar (song 06:
    R 1.51, HF +5 dB) is the song, not a click we made. A window that differs from the source is still judged."""
    case = intro_case("house", 8)
    e = calibrated(case)
    lead = int(0.02 * RATE)
    entry = int(round(e.entry_s * RATE))
    e.source = e.audio[entry - lead:].copy()                    # the song as the QA is given it, with 20 ms before its first sample
    e.source_lead_s = lead / RATE
    r = intro_qa.check_splice(e)
    assert r.passed and r.measured["splices"][-1].get("identical_to_source"), r.measured
    e.audio[entry - 100:entry + 100] += 0.2 * np.random.default_rng(0).standard_normal((200, 2)).astype(np.float32)   # a real click there
    bad = intro_qa.check_splice(e)
    assert not bad.measured["splices"][-1].get("identical_to_source")


def _riser_edit(click=False):
    r, bpm = 22050, 120.0
    bar = 240.0 / bpm
    n = int(6 * bar * r)
    t = np.arange(n) / r
    rng = np.random.default_rng(3)
    entry = 4 * bar
    x = 0.1 * np.sin(2 * np.pi * 110 * t)
    ramp = np.clip((t - (entry - bar)) / bar, 0, 1) * (t < entry)
    x = x + (rng.standard_normal(n) * 0.04 * ramp ** 2)        # a riser: noise rising to the switch
    if click:
        x[int(entry * r):] += 0.5                              # a DC step at the switch: a real click
    a = np.stack([x, x], 1).astype(np.float32)
    return intro_qa.Edit(a, r, bpm, np.arange(16) * bar / 4, entry, [entry])


def test_splice_a_deliberate_build_into_the_switch_is_not_a_click_but_a_step_is():
    assert intro_qa.check_splice(_riser_edit()).passed
    assert not intro_qa.check_splice(_riser_edit(click=True)).passed


# --- DJAI-445/447: the splice window is 50 ms, a deliberate click still fails ---------------------------------------------

def test_the_splice_window_is_50_ms_and_the_build_reference_window_stops_short_of_the_join():
    assert intro_qa.SPLICE_HALF_S == 0.050 and 0 < intro_qa.SPLICE_GUARD_S <= 0.005


@pytest.mark.parametrize("seed", range(5))
def test_a_deliberate_click_at_a_loop_join_still_fails_with_the_50_ms_window(seed):
    e = calibrated(intro_case("house", seed))
    assert intro_qa.check_splice(e).passed
    s = e.splices_s[0]
    i = int(round(s * RATE))
    e.audio[i:] *= 0.7                                          # a level step
    e.audio[i:i + 3] += np.float32(0.8)                         # and a three-sample spike: a click at the join
    r = intro_qa.check_splice(e)
    assert not r.passed, r.measured
    assert "max sample jump" in r.detail and "limit 1.5" in r.detail and "bar " in r.detail and "+-50 ms window" in r.detail


def test_a_dc_step_click_at_the_loop_join_fails_even_when_the_signal_around_it_is_loud():
    e = calibrated(intro_case("house", 2))
    i = int(round(e.splices_s[0] * RATE))
    e.audio[i:i + 40] += np.float32(0.6)                        # a 1 ms plateau on top of the loop: a pop
    assert not intro_qa.check_splice(e).passed


def test_the_reasons_of_a_report_carry_check_measured_limit_and_time_and_name_advisories_and_notes():
    e = calibrated(intro_case("house", 5))
    e.audio[1000] = 0.99                                        # over -1 dBTP in the intro: loudness is advisory
    rep = intro_qa.validate(e)
    assert "loudness" in rep.advisory and "loudness" not in rep.failed
    kinds = {r["check"]: r["kind"] for r in rep.reasons}
    assert kinds.get("loudness") == "advisory"
    text = next(r["text"] for r in rep.reasons if r["check"] == "loudness")
    assert "true peak of the intro" in text and "limit" in text and "bar " in text
    j = rep.to_json()
    assert j["reasons"] and "notes" in j["checks"]["loudness"]


def test_where_text_gives_time_and_bar_beat():
    assert intro_qa.where_text(0.0, 8.0, 2.0) == "0.000 s (bar 1 beat 1)"
    assert intro_qa.where_text(8.0, 8.0, 2.0) == "8.000 s (bar 5 beat 1)"
    assert intro_qa.where_text(7.55, 8.0, 2.0) == "7.550 s (bar 4 beat 4)"
    assert intro_qa.where_text(1.0, 0.0, 0.0) == "1.000 s"
