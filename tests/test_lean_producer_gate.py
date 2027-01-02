"""The audio-only gate on made remixes: a sound one passes, each of the owner's complaints made by numbers is a fault by name."""
from __future__ import annotations

import functools

import numpy as np
import pytest
from scipy.signal import butter, sosfilt

from djai.lean.producer import gate

RATE, BPM = 44100, 128
BEAT = 60 / BPM
BAR = 4 * BEAT
BARS = 64                                   # intro, verse, build, drop, verse, build, drop, outro: eight bars each
DROPS = (24, 48)


def _at(bar: float) -> int:
    return int(round(bar * BAR * RATE))


def _add(out: np.ndarray, x: np.ndarray, bar: float, gain: float = 1.0) -> None:
    a = _at(bar)
    n = min(len(x), len(out) - a)
    if n > 0:
        out[a:a + n] += gain * x[:n]


def _env(seconds: float, decay: float, attack: float = 0.001) -> np.ndarray:
    t = np.arange(int(seconds * RATE)) / RATE
    fade = np.clip((seconds - t) / 0.01, 0, 1)
    return np.minimum(t / attack, 1) * np.exp(-t / decay) * fade


def _noise(seconds: float, seed: int, low: float, high: float | None = None) -> np.ndarray:
    x = np.random.default_rng(seed).standard_normal(int(seconds * RATE))
    return sosfilt(butter(4, [low, high] if high else low, "bandpass" if high else "highpass", fs=RATE, output="sos"), x)


def _kick(hz: float = 55.0, click: float = 1.0) -> np.ndarray:
    t = np.arange(int(0.22 * RATE)) / RATE
    body = np.sin(2 * np.pi * (hz * t + hz * 0.015 * (1 - np.exp(-t / 0.015)))) * _env(0.22, 0.14)
    top = np.zeros_like(body)
    n = int(0.02 * RATE)
    top[:n] = _noise(0.02, 7, 2500, 5500) * _env(0.02, 0.005, 0.0003)
    return body + 0.5 * click * top


def _tone(hz: float, seconds: float) -> np.ndarray:
    t = np.arange(int(seconds * RATE)) / RATE
    return np.sin(2 * np.pi * hz * t) * np.clip(np.minimum(t / 0.01, (seconds - t) / 0.02), 0, 1)


@functools.lru_cache(maxsize=None)
def remix(bass_hz: float = 55.0, kick_hz: float = 55.0, click: float = 1.0, builds: str = "two") -> np.ndarray:
    """``builds``: "two" different ones, "same" twice, or "short" and dry."""
    out = np.zeros(_at(BARS) + RATE // 2)
    hit, hat = _kick(kick_hz, click), _noise(0.05, 3, 6000) * _env(0.05, 0.012)
    chord = sum(_tone(f, BAR * 0.98) for f in (220.0, 261.6, 329.6, 440.0))
    for bar in range(BARS):
        build = 16 <= bar < 24 or 40 <= bar < 48
        if build:
            continue
        for beat in range(4):
            _add(out, hit, bar + beat / 4, 0.8)
            _add(out, hat, bar + (beat + 0.5) / 4, 0.12)
            _add(out, _tone(bass_hz, BEAT * 0.55), bar + (beat + 0.4) / 4,                  # the drops' bass stands out
                 0.85 if DROPS[0] <= bar < DROPS[0] + 8 or DROPS[1] <= bar < DROPS[1] + 8 else 0.4 if bar >= 8 else 0.3)
        _add(out, chord, bar, 0.035 if bar not in range(DROPS[0], DROPS[0] + 8) and bar not in range(DROPS[1], DROPS[1] + 8) else 0.16)
    for k, first in enumerate((16, 40)):
        if builds == "short":                                   # four bars of the break, then the beat just stops: a thin roll and no more
            for bar in range(first, first + 4):
                for beat in range(4):
                    _add(out, hit, bar + beat / 4, 0.8)
                    _add(out, _tone(bass_hz, BEAT * 0.55), bar + (beat + 0.4) / 4, 0.45)
                _add(out, chord, bar, 0.035)
            for bar in range(first + 4, first + 8):
                _add(out, chord, bar, 0.035)
                for s in range(8):
                    _add(out, hat, bar + s / 8, 0.1)
            continue
        other = k == 1 and builds == "two"
        for bar in range(8):
            cut = (30, 30, 30, 30, 30, 35, 60, 400)[bar]                     # as released ones: the lows go at the end
            beaten = np.zeros(_at(1) + RATE // 4)
            for beat in range(4) if not (other and bar >= 4) else ():          # the second build goes on without its beat
                _add(beaten, hit, beat / 4, 0.8)
                _add(beaten, _tone(bass_hz, BEAT * 0.55), (beat + 0.4) / 4, 0.4)
            _add(out, sosfilt(butter(4, cut, "highpass", fs=RATE, output="sos"), beaten)[:_at(1)], first + bar)
            _add(out, chord, first + bar, 0.035)
            strokes = (4, 4, 4, 8, 8, 8, 16, 16)[bar] if not other else (2, 4, 4, 4, 8, 12, 12, 24)[bar]
            for s in range(strokes):
                _add(out, _noise(0.06, 11 + k, 1500 if not other else 3500) * _env(0.06, 0.02), first + bar + s / strokes, 0.01 + 0.006 * bar)
        rise = _noise(8 * BAR, 20 + k, 3000) * np.linspace(0, 1, int(8 * BAR * RATE)) ** 2
        _add(out, rise, first, 0.04)
        if other:
            sweep = np.linspace(200, 1600, int(8 * BAR * RATE))
            _add(out, np.sin(2 * np.pi * np.cumsum(sweep) / RATE) * np.linspace(0, 1, len(sweep)) ** 2, first, 0.05)
        out[_at(first + 7.5):_at(first + 8)] *= 0.02                                    # the hole
    x = np.stack((out, out), axis=1)
    return (0.85 * x / np.abs(x).max()).astype(np.float32)


@functools.lru_cache(maxsize=None)
def _judged(**how) -> dict:
    rules, found = gate.judge(remix(**how), bpm=BPM, drop=DROPS[0] * BAR, key=("A minor", {9, 0, 4}))
    assert found["drops_s"][0] == pytest.approx(DROPS[0] * BAR, abs=0.1), found
    return {r.name: r for r in rules}


def test_a_sound_remix_has_its_bass_kick_and_two_builds():
    assert gate.judge(remix(), bpm=BPM, drop=DROPS[0] * BAR)[1]["drops_s"] == [pytest.approx(d * BAR, abs=0.1) for d in DROPS]
    got = _judged()
    wrong = [f"{n}: {got[n].value} ({got[n].note})" for n in ("running_bass", "drop_lows", "kick", "clipping") if got[n].verdict != gate.PASS]
    assert not wrong, wrong
    assert got["lead_share"].verdict == gate.MISSING and "splitter" in got["lead_share"].note


def test_a_bass_an_octave_high_is_no_running_bass():
    assert _judged(bass_hz=110.0)["running_bass"].verdict == gate.FAULT


@pytest.mark.parametrize("how, said", [({"click": 0.0}, "click"), ({"kick_hz": 31.0}, "Hz")])
def test_a_kick_with_no_click_or_far_too_low_is_named(how, said):
    got = _judged(**how)["kick"]
    assert got.verdict == gate.FAULT and said in got.note, got


def test_the_build_is_described_and_never_faulted_from_audio():
    """Released builds do everything the refused one did, bar by bar (17 places read): only the score can judge ours."""
    for how in ("two", "short"):
        got = _judged(builds=how)["build"]
        assert got.verdict == gate.REMARK and "under the drop" in got.value and "18 released drops" in got.allowed, got


def test_the_same_build_twice_of_a_strangers_recording_is_only_told():
    """Released remixes come close too: of another's recording it is a remark."""
    got = _judged(builds="same")["builds_differ"]
    assert got.verdict == gate.REMARK and got.value.startswith("sound picture 0.0") and "score" in got.note, got


def test_a_master_pressed_against_full_scale_clips_and_loses_its_peaks():
    rules, _ = gate.judge(np.clip(remix() * 8, -1, 1), bpm=BPM, drop=DROPS[0] * BAR)
    got = {r.name: r for r in rules}
    assert got["clipping"].verdict == gate.FAULT and got["peaks"].verdict == got["true_peak"].verdict == gate.REMARK, got
    mine = {r.name: r for r in gate.judge(np.clip(remix() * 8, -1, 1), bpm=BPM, drop=DROPS[0] * BAR, ours=True)[0]}
    assert mine["peaks"].verdict == gate.FAULT, mine["peaks"]


def test_drops_given_from_the_score_are_the_drops():
    found = gate.judge(remix(), bpm=BPM, drop=[DROPS[0] * BAR, (DROPS[1] + 4) * BAR])[1]
    assert found["drops_s"] == [pytest.approx(DROPS[0] * BAR, abs=0.1), pytest.approx((DROPS[1] + 4) * BAR, abs=0.1)], found


def test_with_its_score_bar_one_and_the_drops_are_the_scores_and_nothing_is_guessed():
    """Our own remix starts at its bar 1 and its score holds its drops: the sound is not asked for either (the gate alone had
    read 125 BPM for 124 and found no drop)."""
    one = (DROPS[0] + 4) * BAR
    found = gate.judge(remix(), bpm=BPM, drop=[one], scored=True)[1]
    assert found["bar_one_s"] == 0 and found["drops_s"] == [pytest.approx(one, abs=0.1)], found
    assert gate.judge(remix(), bpm=BPM, drop=None, scored=True)[1]["drops_s"] == []


def test_the_command_prints_every_rule_and_the_two_limits(tmp_path, capsys):
    import soundfile as sf

    path = tmp_path / "remix.wav"
    sf.write(path, remix(), RATE)
    gate.main([str(path), "--bpm", str(BPM), "--drop", str(DROPS[0] * BAR), "--json", str(tmp_path / "out.json")])
    told = capsys.readouterr().out
    assert "running_bass" in told and "true_peak" in told and "taste: not judged" in told and told.count("limit:") == 2
    assert (tmp_path / "out.json").is_file()


# Levels per bar read on three released remixes and on a refused one (1 January 2027): 16 bars before the drop, then 4 of the drop.
READ = {
    "released A": ([-14, -13, -11, -11, -11, -11, -13, -12, -11, -11, -11, -13, -11, -11, -11, -15] + [-8] * 4,
                   [-26, -17, -15, -15, -15, -15, -16, -16, -15, -16, -16, -16, -16, -16, -16, -29] + [-10] * 4),
    "released B": ([-11] * 8 + [-11, -11, -11, -11, -10, -11, -12, -16] + [-9] * 4,
                   [-12] * 8 + [-12, -13, -13, -14, -14, -16, -22, -27] + [-10] * 4),
    "released C": ([-11, -12, -13, -13, -14, -15, -13, -13, -13, -13, -13, -14, -13, -14, -14, -16] + [-8] * 4,
                   [-13, -15, -17, -18, -20, -24, -18, -18, -16, -17, -18, -18, -18, -18, -20, -26] + [-10] * 4),
    "refused": ([-13, -13] + [-12] * 10 + [-16, -15, -15, -15] + [-11, -10, -10, -10],
                [-16, -16, -16, -15, -15, -15, -15, -15, -15, -15, -15, -15, -44, -40, -42, -43] + [-12] * 4),
}


def test_the_build_reading_says_how_far_under_the_drop_and_how_long_without_lows():
    level, low = READ["refused"]
    got = gate.build_reading(level, low)
    assert -7 <= got["under"] <= -4 and got["gone"] == 4 and got["fall"] < 1, got


def test_on_other_peoples_recordings_loudness_and_true_peak_are_remarks():
    x = np.clip(remix() * 2.5, -1, 1)
    theirs = {r.name: r for r in gate.judge(x, bpm=BPM, drop=DROPS[0] * BAR)[0]}
    ours = {r.name: r for r in gate.judge(x, bpm=BPM, drop=DROPS[0] * BAR, ours=True, style="club")[0]}
    assert theirs["true_peak"].verdict == theirs["loudness"].verdict == gate.REMARK, (theirs["true_peak"], theirs["loudness"])
    assert ours["true_peak"].verdict == ours["loudness"].verdict == gate.FAULT, (ours["true_peak"], ours["loudness"])


@pytest.mark.parametrize("under, ours, verdict", [([-5.0, -4.0], True, "remark"), ([-2.0, -5.0], True, "remark"), ([-1.0, -5.0], True, "remark"),
                                                   ([-0.5, -5.0], True, "fault"), ([2.0, -5.0], True, "fault"), ([2.0, -5.0], False, "remark")])
def test_on_our_files_a_drop_must_stand_1_db_over_its_build(under, ours, verdict):
    """The 18 released drops read 6 dB over to 1 dB under their last four bars, and 8 of them under 3 dB over: 3 is the tools' aim."""
    assert gate.build_verdict(under, ours) == verdict


def test_the_lows_are_gone_where_they_lie_5_db_under_the_drops_and_a_one_bar_fill_does_not_end_it():
    level = [-14.0] * 12 + [-10.0] * 4
    low = [-12.0] * 2 + [-18.0] * 5 + [-12.0] + [-19.0] * 4 + [-12.0] * 4          # ten bars out, one of them filled
    assert gate.build_reading(level, low)["gone"] == 10
    assert gate.build_reading(level, [-12.0] * 10 + [-16.0] * 2 + [-12.0] * 4)["gone"] == 0          # 4 dB under is not out


@pytest.mark.parametrize("under, ours, verdict", [(-6.4, True, "pass"), (-6.5, True, "remark"), (-7.0, True, "remark"), (-7.1, True, "fault"),
                                                   (-9.0, False, "remark")])
def test_the_room_before_a_kick_has_a_margin_over_the_release_that_stands_at_the_limit(under, ours, verdict):
    assert gate.room_verdict(under, ours) == verdict


def test_on_our_files_two_builds_alike_are_a_fault_and_the_row_says_by_how_much():
    for ours, verdict in ((True, gate.FAULT), (False, gate.REMARK)):
        got = {r.name: r for r in gate.judge(remix(builds="same"), bpm=BPM, drop=DROPS[0] * BAR, ours=ours)[0]}["builds_differ"]
        assert got.verdict == verdict and "level line" in got.value, got
    good = {r.name: r for r in gate.judge(remix(), bpm=BPM, drop=DROPS[0] * BAR, ours=True)[0]}["builds_differ"]
    assert good.verdict == gate.PASS, good


def test_a_strangers_file_has_full_beat_passages_not_drops(capsys):
    rules, found = gate.judge(remix(), bpm=BPM)
    assert "full beat from" in gate.said(rules, found, "x")
    rules, found = gate.judge(remix(), bpm=BPM, drop=DROPS[0] * BAR, ours=True)
    assert "drops at" in gate.said(rules, found, "x")


def test_the_lead_of_a_drop_is_read_from_the_parts_from_500_hz(tmp_path):
    import soundfile as sf

    n = _at(BARS)
    drums = 0.05 * _noise(n / RATE, 5, 600, 2000)
    for name, x in (("drums", drums), ("bass", _tone(55, n / RATE)), ("vocals", np.zeros(n)), ("melody", 0.012 * _tone(1200, n / RATE))):
        sf.write(tmp_path / f"{name}.wav", np.stack((x, x), axis=1).astype(np.float32), RATE, subtype="FLOAT")
    low = {r.name: r for r in gate.judge(remix(), bpm=BPM, drop=DROPS[0] * BAR, stems=tmp_path, ours=True)[0]}["lead_share"]
    theirs = {r.name: r for r in gate.judge(remix(), bpm=BPM, drop=DROPS[0] * BAR, stems=tmp_path)[0]}["lead_share"]
    assert theirs.verdict == gate.REMARK, theirs
    sf.write(tmp_path / "melody.wav", np.stack((drums, drums), axis=1).astype(np.float32) * 2.5, RATE, subtype="FLOAT")          # 8 dB over
    high = {r.name: r for r in gate.judge(remix(), bpm=BPM, drop=DROPS[0] * BAR, stems=tmp_path, ours=True)[0]}["lead_share"]
    assert low.verdict == gate.FAULT and high.verdict == gate.PASS, (low, high)


def test_a_quiet_file_of_ours_is_warned_about_loudness():
    got = {r.name: r for r in gate.judge(remix() * 0.15, bpm=BPM, drop=DROPS[0] * BAR, ours=True)[0]}["loudness"]
    assert got.verdict == gate.REMARK and "under" in got.note, got


def test_a_kick_body_under_38_hz_is_outside_where_released_kicks_lie():
    got = {r.name: r for r in gate.judge(remix(kick_hz=37.4), bpm=BPM, drop=DROPS[0] * BAR)[0]}["kick"]
    assert got.verdict == gate.FAULT and "body" in got.note, got


def test_a_file_in_which_no_drop_is_found_is_never_called_well(tmp_path, capsys, monkeypatch):
    found = {"ours": True, "bpm": 128.0, "bar_one_s": 0.0, "drops_s": []}
    rules = [gate.Rule("running_bass", "-3 dB", "x", gate.PASS), gate.Rule("kick", "-", "x", gate.MISSING, "too few kicks")]
    monkeypatch.setattr(gate, "judge", lambda x, **_: (rules, found))
    monkeypatch.setattr(gate, "read", lambda path: None)
    code = gate.main([str(tmp_path / "x.wav")])
    told = capsys.readouterr().out
    assert code == 2 and "drops not found: three points not read (the kick, the build-up, the two build-ups alike)" in told, (code, told)
    one = gate.said(rules, {**found, "drops_s": [30.0]}, "x")
    assert "drops not found" not in one and "one drop found: the two build-ups are not compared" in one, one


def test_an_empty_place_before_the_kicks_of_a_drop_is_a_fault_of_ours_and_a_remark_of_others():
    """Released drops are never more than 6.5 dB under their own level in the 100 ms before a kick, under 120 Hz."""
    x = remix().copy()
    for k in range(4 * BARS):                                      # the last 140 ms of every beat emptied under 120 Hz
        a, b = int(((k + 1) * BEAT - 0.14) * RATE), int((k + 1) * BEAT * RATE)
        x[a:b] = sosfilt(butter(4, 120, "highpass", fs=RATE, output="sos"), x[a:b], axis=0)
    ours = {r.name: r for r in gate.judge(x, bpm=BPM, drop=DROPS[0] * BAR, ours=True)[0]}["room_before_kick"]
    theirs = {r.name: r for r in gate.judge(x, bpm=BPM, drop=DROPS[0] * BAR)[0]}["room_before_kick"]
    good = {r.name: r for r in gate.judge(remix(), bpm=BPM, drop=DROPS[0] * BAR, ours=True)[0]}["room_before_kick"]
    assert ours.verdict == gate.FAULT and theirs.verdict == gate.REMARK and good.verdict == gate.PASS, (ours, theirs, good)


def test_one_reading_of_a_build_serves_the_gate():
    assert gate.build_faults([-20, -21, -28, -22, -20], 4.0) == []                             # 8 dB down and up again: releases do it
    said = gate.build_faults([-18, -20, -30, -21, -20], 0.5)
    assert any("falls 12" in x for x in said) and any("under its drop" in x for x in said), said
    assert gate.build_faults([], 2.0) == [] and gate.build_remarks([], 2.0) and gate.build_remarks([-18, -20, -25, -20], 4.0)
    assert not gate.build_remarks([-18, -20, -22, -20], 4.0)
    assert gate.build_verdict([-5.0], True, [12.0]) == gate.FAULT and gate.build_verdict([-5.0], False, [12.0]) == gate.REMARK
    assert "inside" in _judged()["build"].value


@pytest.mark.parametrize("hz, verdict", [(73.4, "pass"), (41.2, "pass"), (98.0, "fault")])
def test_every_note_the_bass_tool_may_play_counts_as_low_end_and_an_octave_higher_does_not(hz, verdict):
    """E1 to Eb2 (41 to 78 Hz): a song in D was called thin for its key. The refused remix played its bass an octave up."""
    got = {r.name: r for r in gate.judge(remix(bass_hz=hz), bpm=BPM, drop=DROPS[0] * BAR, ours=True)[0]}["running_bass"]
    assert got.verdict == verdict, got


def test_the_gate_reads_a_wide_lead_by_both_channels(tmp_path):
    import soundfile as sf

    n = _at(BARS)
    drums = 0.05 * _noise(n / RATE, 5, 600, 2000)
    melody = 2.5 * drums
    for name, x in (("drums", np.stack((drums, drums), 1)), ("bass", np.zeros((n, 2))), ("vocals", np.zeros((n, 2))), ("melody", np.stack((melody, -melody), 1))):
        sf.write(tmp_path / f"{name}.wav", x.astype(np.float32), RATE, subtype="FLOAT")
    got = {r.name: r for r in gate.judge(remix(), bpm=BPM, drop=DROPS[0] * BAR, stems=tmp_path, ours=True)[0]}["lead_share"]
    assert got.verdict == gate.PASS, got


def test_the_thin_stretches_are_told_as_bars():
    got = {r.name: r for r in gate.judge(remix(bass_hz=98.0), bpm=BPM, drop=DROPS[0] * BAR, ours=True)[0]}["running_bass"]
    assert got.verdict == gate.FAULT and "thin in bars " in got.note, got


@pytest.mark.parametrize("db, verdict", [(-13.5, "pass"), (-14.5, "fault"), (-15.5, "fault")])
def test_the_bass_is_read_the_one_way_of_the_bass_tool_at_the_limits_read_on_releases(monkeypatch, db, verdict):
    """``bass_line.gap_db``: the middle of the beat -14 or more (the worst release reads -13), thin under -15."""
    from djai.lean.producer import bass_line

    monkeypatch.setattr(bass_line, "gap_db", lambda *a: db)
    got = {r.name: r for r in gate.judge(remix(), bpm=BPM, drop=DROPS[0] * BAR, ours=True)[0]}["running_bass"]
    assert got.verdict == verdict and got.value.startswith(f"{db:.0f} dB"), got


def test_a_figure_that_could_not_be_read_is_left_out_and_said(monkeypatch):
    """A third octave that hardly sounds has no mono loss (None), and a figure may be missing in some windows or in all of them."""
    from djai.lean.producer import passage

    read, seen = passage.figures, []

    def figures(x, rate):
        got = read(x, rate)
        seen.append(None)
        got["mono_thirds_db"][0] = None
        got["slope_db_oct"] = None                                     # in every window
        if len(seen) % 2:
            got["sub_db"] = None                                       # in some of them
        return got
    monkeypatch.setattr(passage, "figures", figures)
    mix = gate.loud_figures(remix())
    assert mix["slope_db_oct"] is None and isinstance(mix["sub_db"], float), mix
    rows = {r.name: r for r in gate.judge(remix(), bpm=BPM, drop=DROPS[0] * BAR, ours=True)[0]}
    assert rows["tone_slope"].verdict == gate.MISSING and "not known" in rows["tone_slope"].note, rows["tone_slope"]
