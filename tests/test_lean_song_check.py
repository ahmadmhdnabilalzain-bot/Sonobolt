"""The DJ checks a whole finished song, has it repaired and checks again; no person takes part (DJAI-658, 660).

The builder and the DJ are stand-ins, and the finished file is a made-up click track: this shows what is asked, what counts and how it ends.
"""
from __future__ import annotations

import dataclasses
import hashlib
import json
import shutil
import subprocess

import numpy as np
import pytest

pytest.importorskip("librosa")
sf = pytest.importorskip("soundfile")

from djai.lean import SAMPLE_RATE, groove_export, written, tempo_grid  # noqa: E402
from djai.lean.song_check import __main__ as command, dj, engine, loop, needs, plain, sheet as sheets  # noqa: E402

LINE = sheets.Line("bass", "intro_bass", sheets.FAULT, "the bass is thin", "on the finished MP3", -3.4, -3.0)
FINE = sheets.Line("tempo", "one_tempo", sheets.OK, "one tempo", "on the finished MP3", 0.2, 15.0)
HOLE = sheets.Line("key", "key", sheets.MISSING, "the key was not read", "by the build")
OFFERS = {"level_up": "raise the intro", "own_opening": "keep its own first bars"}


def _sheet(*lines, bars=56):
    return sheets.Sheet("07", "/x/A title.mp3", 100.0, bars, tuple(lines))


def _said(**k):
    return {"heard": False, "ready_to_mix": False, "approved": False, "why": "the bass is thin", "faults": [{"line": "intro_bass", "bar": None, "what": "thin", "weight": "blocks"}],
            "repair": "level_up", "repair_why": "more bass", "needs": [], "way_out": {"state": "open", "bar": None, "voice": None, "why": "not looked at"}, **k}


READY = _said(ready_to_mix=True, why="nothing is against it", faults=[], repair="none", repair_why="nothing left to mend")


# --------------------------------------------------------------------------- the sheet
def _file(tmp_path, late=()):
    """Sixteen bars at 120 BPM: a low thump on every beat, a click on every eighth, louder on the beat; the bars in ``late`` come 60 ms late."""
    rate, beat = SAMPLE_RATE, SAMPLE_RATE // 2
    x = np.zeros(16 * 4 * beat + rate)
    t = np.arange(int(0.08 * rate)) / rate
    kick, hat = np.sin(2 * np.pi * 60 * t) * np.exp(-t * 40), np.sin(2 * np.pi * 3000 * t) * np.exp(-t * 200) * 0.5
    for bar in range(16):
        for e in range(8):
            at = int(bar * 4 * beat + e * beat / 2 + (0.06 * rate if bar + 1 in late else 0))
            x[at:at + len(hat)] += hat * (1.0 if e % 2 == 0 else 0.2)
            if e % 2 == 0:
                x[at:at + len(kick)] += kick
    path = tmp_path / "Somebody - A title.wav"
    sf.write(path, np.stack([x, x], 1) * 0.5, rate)
    return {"number": "07", "output": {"path": str(path)}, "bpm": 120.0, "beat1_s": 0.0, "intro_bars": 8, "entry_bar": 8, "one_tempo": {}, "deck": None,
            "checks": [{"name": "one_tempo", "passed": True, "judged": True, "advisory": False, "value": 0.1, "limit": 15.0, "why": "One tempo.", "bar": None},
                       {"name": "intro_phrase", "passed": False, "judged": False, "advisory": False, "value": None, "limit": None, "why": "Not judged.", "bar": None},
                       {"name": "intro_crop", "passed": True, "judged": True, "advisory": False, "value": 0.9, "limit": 0.8, "why": "Warning: a note is cut.", "bar": 5}]}


def test_every_bar_is_read_on_the_finished_file(tmp_path):
    good = sheets.of_build(_file(tmp_path))
    assert good.bars == 16 and not [x for x in good.faults() if x.heading == "every bar"]
    bad = sheets.of_build(_file(tmp_path, late=(5, 6)))
    [off] = [x for x in bad.lines if x.name == "bars_off"]
    assert off.state == sheets.FAULT and off.bars == (5, 6) and 45 <= off.value <= 75


def test_what_was_not_read_is_never_a_pass_and_no_title_is_shown(tmp_path):
    sheet = sheets.of_build(_file(tmp_path))
    state = {x.name: x.state for x in sheet.lines}
    assert state["intro_phrase"] == state["sections"] == state["mix_points"] == state["key"] == state["loudness"] == sheets.MISSING
    assert state["intro_crop"] == sheets.UNSURE and state["one_tempo"] == sheets.OK
    assert {x.heading for x in sheet.lines} == set(sheets.HEADINGS)
    assert "title" not in sheets.as_text(sheet) and "title" not in repr(sheet)


def test_a_tracker_that_fails_is_said(tmp_path):
    def track(path):
        raise RuntimeError("no weights")
    assert "could not read it (RuntimeError)" in sheets.as_text(sheets.of_build(_file(tmp_path), track=track))


def test_no_file_is_no_pass():
    sheet = sheets.of_build({"number": "07", "reason": "no_stems", "bpm": None})
    assert [x.name for x in sheet.open()] == ["file"] and loop._broken(sheet)


@pytest.mark.parametrize("stage, reason, told", [
    ("groove_loop", "TypeError: /x/A title.mp3 is not an index", "the intro is a made beat: the program broke (TypeError)"),
    ("beat_under", "KeyError: 'drums'", "go without it: the program broke (KeyError)"),
    ("groove_loop", "NoLoop: no 4 or 8 bar phrase fits 8 intro bars", None),      # the loop's own answer, no crash
])
def test_an_intro_that_a_crash_changed_is_a_fault(tmp_path, stage, reason, told):
    report = {**_file(tmp_path), "trace": [{"stage": stage, "decision": "failed", "reason": reason}]}
    found = [x for x in sheets.of_build(report, intro_only=True).faults() if x.name == f"{stage}_broke"]
    assert [x.says.endswith(told) for x in found] == ([] if told is None else [True])
    assert all("title" not in x.says for x in found)


# --------------------------------------------------------------------------- the file in another program
needs_ffmpeg = pytest.mark.skipif(not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="needs ffmpeg")
GRID = tempo_grid.TempoGrid((tempo_grid.Anchor(0, 0.0, 120.0),))
RATE, BAR = SAMPLE_RATE, 2.0                                     # 120 BPM


def _played(bars=32, skip=(), soft=(), twice=(), start=0.0, stretch=1.0):
    """Kicks on 1, 2+ and 4 of every bar, with another bass note each bar; ``skip`` ...: (bar, kick) from 0. ``stretch``: slower by this."""
    x = np.zeros(int((start + bars * BAR * stretch + 1) * RATE))
    t = np.arange(int(0.12 * RATE)) / RATE
    kick = np.sin(2 * np.pi * 60 * t) * np.exp(-t * 35)

    def lay(at_s, size):
        at = int(at_s * RATE)
        x[at:at + len(kick)] += kick * size
    for bar in range(bars):
        for k, place in enumerate((0.0, 1.5, 3.0)[:2 + (bar % 3 > 0)]):
            at = start + (bar + place / 4) * BAR * stretch
            if (bar, k) not in skip:
                lay(at, 0.35 if (bar, k) in soft else 1.0)
            if (bar, k) in twice:
                lay(at + 0.05, 1.0)
    return (x * 0.4).astype(np.float32)


def _mp3(tmp_path, mono, tag="120"):
    wav, out = tmp_path / "a.wav", tmp_path / "a.mp3"
    sf.write(wav, np.stack([mono, mono], 1), RATE)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(wav), "-b:a", "320k", *(["-metadata", f"TBPM={tag}"] if tag else []), str(out)], check=True)
    return str(out)


def _named(lines):
    return {x.name: x for x in lines}


@needs_ffmpeg
def test_a_plain_grid_from_the_files_own_tag_holds_from_start_to_end(tmp_path):
    path = _mp3(tmp_path, _played())
    got = _named(sheets._elsewhere({"beat1_s": 0.0}, path))
    assert {x.state for x in got.values()} == {sheets.OK} and abs(got["tempo_tag"].value) < 5 and got["plain_grid"].value < 10
    late = plain.read_grid(plain.decode(path, trimmed=False), 120.0).first_s - plain.read_grid(plain.decode(path, trimmed=True), 120.0).first_s
    assert late == pytest.approx(1105 / 44100, abs=0.002) and "25 ms later" in got["plain_grid"].says       # LAME's own delay


@needs_ffmpeg
@pytest.mark.parametrize("tag, name", [("121", "tempo_tag"), ("120.1", "tempo_tag"), (None, "tempo_tag"), ("fast", "tempo_tag")])
def test_a_tag_that_is_rounded_wrong_or_missing_is_a_fault(tmp_path, tag, name):
    assert _named(sheets._elsewhere({"beat1_s": 0.0}, _mp3(tmp_path, _played(), tag)))[name].state == sheets.FAULT


def test_a_bar_that_moves_is_named_and_a_syncopated_drum_is_no_fault():
    song = _played(bars=32)                                                      # its second kick lies between two beats in every bar
    assert plain.read_grid(song, 120.0).off == () and plain.read_grid(song, 120.0).judged >= 30
    late, bar, by = song.copy(), int(BAR * RATE), int(0.04 * RATE)
    late[12 * bar:12 * bar + by] = 0.0
    late[12 * bar + by:14 * bar + by] = song[12 * bar:14 * bar]
    got = plain.read_grid(late, 120.0)
    assert got.off == (13, 14) and got.worst_ms == pytest.approx(40, abs=5)


@needs_ffmpeg
def test_a_song_that_may_be_counted_twice_as_fast_says_so(tmp_path):
    path = _mp3(tmp_path, _played())                                             # it repeats at 60, 120 and 240 alike
    assert sheets._count(path, 120.0).state == sheets.OK
    fast = sheets._count(path, 240.0)
    assert fast.state == sheets.UNSURE and "120 is inside" in fast.says


@needs_ffmpeg
def test_a_count_half_a_beat_off_is_seen_by_the_first_low_hit(tmp_path):
    first = _named(sheets._elsewhere({"beat1_s": 0.0}, _mp3(tmp_path, _played(start=0.25))))["first_beat"]
    assert first.state == sheets.UNSURE and first.value == pytest.approx(250, abs=15) and "+0.49 beats" in first.says


@pytest.mark.parametrize("stretch", [1.0, 1.04])
def test_every_kick_is_compared_with_the_untouched_song(stretch):
    source = _played(bars=24, stretch=stretch)
    how = {"entry_s": 0.0, "bar_s": BAR, "their_bar_s": BAR * stretch, "about_s": 0.0, "intro_bars": 8}
    clean = plain.compare_kicks(_played(bars=24), source, None, **how)
    assert clean.compared > 55 and not (clean.gone or clean.weak or clean.extra or clean.blind)
    bad = plain.compare_kicks(_played(bars=24, skip={(5, 1)}, soft={(10, 0)}, twice={(13, 0)}), source, None, **how)
    assert 14 in bad.gone + bad.blind and 19 in bad.weak and 22 in bad.extra and set(bad.gone + bad.weak + bad.extra + bad.blind) == {14, 19, 22}


def _followed(louder=(), swell=(), lead_s=0.06, twice=(), by=2.5):
    """``_played``, every kick with its own low note 150 ms after it, as a record has them. ``louder``: bars (from 0) whose first note is ``by`` times as loud,
    ``twice``: bars whose first kick comes again 70 ms later, a second hit the recording lacks. ``swell``: bars with a soft low tone rising over the ``lead_s``
    before their first kick, which is no hit: it draws the fit of that kick up to 30 ms early."""
    x = _played(bars=24, twice={(b, 0) for b in twice}).astype(np.float64)
    t = np.arange(int(0.12 * RATE)) / RATE
    note = 0.24 * np.sin(2 * np.pi * 60 * t) * np.exp(-t * 35)
    for bar in range(24):
        for place in (0.0, 1.5, 3.0)[:2 + (bar % 3 > 0)]:
            at = int((bar + place / 4) * BAR * RATE) + int(0.15 * RATE)
            x[at:at + len(note)] += note * (by if bar in louder and place == 0.0 else 1.0)
    for bar in swell:
        at, n = int(bar * BAR * RATE), int(lead_s * RATE)
        x[at - n:at] += 0.12 * (lead_s / 0.06) * np.linspace(0, 1, n) * np.sin(2 * np.pi * 60 * np.arange(n) / RATE)
    return x.astype(np.float32)


AS_PLAYED = {"entry_s": 0.0, "bar_s": BAR, "their_bar_s": BAR, "about_s": 0.0, "intro_bars": 8}
SWELLS = {"to the edge of the search": {"swell": (13,)}, "short of the edge": {"swell": (13,), "lead_s": 0.04}, "none": {}}


def _own_map(bars=24, stretch=1.0):
    """The build's ``source_map``: [second of the song, second of the recording] of every bar line."""
    return [[k * BAR, k * BAR * stretch] for k in range(bars + 1)]


@pytest.mark.parametrize("variant", ["to the edge of the search", "short of the edge"])
def test_a_second_hit_that_only_the_fit_makes_is_none(variant):
    """The swell moves the fitted place early, and the note the recording has too then stands over it. At the place of the build's own map it does not."""
    source, file = _followed(), _followed(**SWELLS[variant])
    assert 22 in plain.compare_kicks(file, source, None, **AS_PLAYED).extra          # read at the fit alone, as the build itself still does
    for clock in (_own_map(), []):                                                   # no map: the bar's own place
        got = plain.compare_kicks(file, source, None, clock=clock, **AS_PLAYED)
        assert got.compared > 55 and not (got.extra or got.gone or got.weak), clock[:2]


@pytest.mark.parametrize("variant", list(SWELLS))
@pytest.mark.parametrize("real", [{"twice": (13,)}])
def test_a_real_second_hit_stays_one_however_the_kick_was_fitted(variant, real):
    for clock in (_own_map(), [], None):
        got = plain.compare_kicks(_followed(**real, **SWELLS[variant]), _followed(), None, clock=clock, **AS_PLAYED)
        assert set(got.extra) == {22} and not got.gone, (variant, real, clock is None)


@pytest.mark.parametrize("stretch", [1.0, 1.04])
def test_with_the_map_a_kick_left_out_or_softened_is_still_told(stretch):
    source = _played(bars=24, stretch=stretch)
    how = {"entry_s": 0.0, "bar_s": BAR, "their_bar_s": BAR * stretch, "about_s": 0.0, "intro_bars": 8, "clock": _own_map(stretch=stretch)}
    clean = plain.compare_kicks(_played(bars=24), source, None, **how)
    assert clean.compared > 55 and not (clean.gone or clean.weak or clean.extra or clean.blind)
    bad = plain.compare_kicks(_played(bars=24, skip={(5, 1)}, soft={(10, 0)}, twice={(13, 0)}), source, None, **how)
    assert 14 in bad.gone + bad.blind and 19 in bad.weak and 22 in bad.extra and set(bad.gone + bad.weak + bad.extra + bad.blind) == {14, 19, 22}


def _laid(x, at_s: float, size: float = 1.0):
    """One more of ``_played``'s kicks at ``at_s``."""
    t = np.arange(int(0.12 * RATE)) / RATE
    y, at = x.astype(np.float64), int(at_s * RATE)
    y[at:at + len(t)] += 0.4 * size * np.sin(2 * np.pi * 60 * t) * np.exp(-t * 35)
    return y.astype(np.float32)


def test_a_hit_the_record_has_that_only_moved_is_not_new():
    """A stretcher can move a hit by more than the 25 ms a new one is allowed: the record's hit is then nowhere else in the file, so this is that hit."""
    source, at = _played(bars=24), (13 + 1.5 / 4) * BAR                                 # bar 22's second kick, moved 29 ms late
    file = _laid(_laid(source, at, -1.0), at + 0.029)
    assert 22 in plain.compare_kicks(file, source, None, **AS_PLAYED).extra          # as the build's own reading has it, unchanged
    for clock in (_own_map(), []):
        got = plain.compare_kicks(file, source, None, clock=clock, **AS_PLAYED)
        assert not (got.extra or got.gone), clock[:2]


@pytest.mark.parametrize("variant", list(SWELLS))
@pytest.mark.parametrize("ms", [30, 35, 45])
def test_a_real_second_hit_close_after_the_kick_stays_one(ms, variant):
    source = _followed()
    got = plain.compare_kicks(_laid(_followed(**SWELLS[variant]), 13 * BAR + ms / 1000), source, None, clock=_own_map(), **AS_PLAYED)
    assert 22 in got.extra and set(got.extra) == {22}, (ms, variant)


@pytest.mark.parametrize("place", [3.5, 0.2])
def test_a_hit_the_made_beat_wrote_there_is_no_fault_and_the_same_hit_unwritten_is(place):
    """``made``: where the build says its own kicks lie, in the record's seconds. A pickup on the and of 4, and one 100 ms after a kick."""
    source, at = _played(bars=24), (13 + place / 4) * BAR
    file = _laid(source, at)
    assert 22 in plain.compare_kicks(file, source, None, clock=[], **AS_PLAYED).extra
    assert not plain.compare_kicks(file, source, None, clock=[], made=[at], **AS_PLAYED).extra
    assert 22 in plain.compare_kicks(file, source, None, clock=[], made=[at - BAR], **AS_PLAYED).extra


def test_the_made_kicks_are_read_from_the_builds_report_and_where_it_has_none_it_is_not_known():
    clock = [[k * BAR, 10 + k * BAR * 1.01] for k in range(30)]                  # [second of the song, second of the record]
    run = {"bars": [4, 12], "source": "made", "pattern": "genre:maqsum"}
    report = {"entry_bar": 6, "one_tempo": {"source_map": clock}, "groove": {"beat_under": {"runs": [
        {**run, "kicks_at_s": [8.0, 11.0]}, {**run, "bars": [14, 15]}, {"bars": [20, 21], "source": "song"}]}}}
    made, unknown = sheets._made_kicks(report)
    assert made == pytest.approx([10 + 8 * 1.01, 10 + 11 * 1.01]) and unknown == {17, 18}       # song bars 14-15 are file bars 17-18


def test_a_second_hit_where_a_made_beat_did_not_write_its_places_is_not_known(monkeypatch):
    found = plain.Kicks(100, (), (), (), (17, 17), (), (), None)
    monkeypatch.setattr(sheets, "_placed", lambda *a: found)
    monkeypatch.setattr(sheets.audio_io, "load", lambda p: np.zeros((1000, 2), np.float32))
    monkeypatch.setattr(sheets.plain, "decode", lambda *a, **k: np.zeros(1000, np.float32))
    monkeypatch.setattr(sheets, "_low_sixteenths", lambda *a: sheets.Line("the song", "low_sixteenths", sheets.OK, "", ""))
    monkeypatch.setattr(sheets, "_added", lambda *a: [])
    report = {"entry_bar": 6, "entry_source_s": 1.0, "origin": {"source": "a", "drums": None}, "one_tempo": {"native_bpm": 120},
              "groove": {"beat_under": {"runs": [{"bars": [14, 15], "source": "made"}]}}}
    kicks = _named(sheets._against_source(report, "x.mp3", GRID)[0])["kicks"]
    assert kicks.state == sheets.UNSURE and "not known" in kicks.says and "the song lacks" not in kicks.says
    assert _named(sheets._against_source({**report, "groove": {}}, "x.mp3", GRID)[0])["kicks"].state == sheets.FAULT


@pytest.mark.parametrize("ms", [30, 60, 120])
def test_a_second_hit_that_begins_where_the_record_has_none_is_doubled(ms):
    got = plain.compare_kicks(_laid(_followed(), 13 * BAR + ms / 1000), _followed(), None, clock=_own_map(), **AS_PLAYED)
    assert set(got.extra) == {22}


@pytest.mark.parametrize("db", [3.0, 8.0])
def test_a_hit_of_the_record_that_is_only_stronger_is_a_remark_with_its_decibels_and_no_double(db):
    got = plain.compare_kicks(_followed(louder=(13,), by=10 ** (db / 20)), _followed(), None, clock=_own_map(), **AS_PLAYED)
    assert not got.extra and [bar for bar, _ in got.stronger] == [22] and got.stronger[0][1] == pytest.approx(db, abs=1.0)


def test_a_double_in_the_bar_before_music_left_out_is_still_found():
    """The map's next row lies across the cut: its slope is not this bar's speed, and a place read along it would hide the fault."""
    n = int(BAR * RATE)
    record, t = _played(bars=24), np.arange(int(BAR * RATE)) / RATE
    for bar in range(24):                                                                    # a tune of its own in every bar, to follow it by
        record[bar * n:(bar + 1) * n] += (0.05 * np.sin(2 * np.pi * (300 + 40 * (bar * 7 % 24)) * t) * np.minimum(1.0, np.minimum(t, BAR - t) / 0.05)).astype(np.float32)
    file = np.concatenate((record[:14 * n], record[15 * n:]))                                # the record's bar 14 is left out
    clock = [[k * BAR, (k + (k >= 14)) * BAR] for k in range(24)]
    late = 13 * BAR + 0.75 * BAR + 0.030                                                     # 30 ms after the last kick before the cut
    how = {"entry_s": 0.0, "bar_s": BAR, "their_bar_s": BAR, "about_s": 0.0, "intro_bars": 8, "clock": clock}
    assert plain.map_place(clock, 13 * BAR, 13 * BAR, 13 * BAR + 1.5, 1.0, BAR) == pytest.approx(13 * BAR + 1.5)
    assert not plain.compare_kicks(file, record, None, **how).extra
    assert set(plain.compare_kicks(_laid(file, late), record, None, **how).extra) == {22}


# What a real second hit must be to be seen, measured (docs/handover/20270101-kick-check-fit.md): dB under the kick -> the ms after it at which it is caught.
CAUGHT = {0: (20, 40, 80), -3: (20, 40, 80), -6: (20, 80), -8: (80,), -10: (80,)}


@pytest.mark.parametrize("db", list(CAUGHT))
def test_what_the_check_catches_of_a_second_hit_by_its_level_and_its_delay(db):
    source = _followed()
    got = [ms for ms in (10, 20, 40, 80)
           if 22 in plain.compare_kicks(_laid(source, 13 * BAR + ms / 1000, 10 ** (db / 20)), source, None, clock=_own_map(), **AS_PLAYED).extra]
    assert tuple(got) == CAUGHT[db]


@pytest.mark.parametrize("db", [3.0, 6.0])
def test_a_kick_that_is_only_louder_is_a_remark_and_no_double(db):
    source = _followed()
    got = plain.compare_kicks(_laid(source, 13 * BAR, 10 ** (db / 20) - 1), source, None, clock=_own_map(), **AS_PLAYED)
    assert not got.extra and [bar for bar, _ in got.stronger] == [22] and got.stronger[0][1] == pytest.approx(db, abs=1.0)


def test_a_beat_that_was_skipped_is_named():
    walk = [(2.0 * k, 2.0 * k + (0.5 if k > 6 else 0.0), 2.0, 1.0) for k in range(12)]
    assert plain.odd_bars(walk) == [6] and plain.odd_bars([(a, 1.03 * b if k > 6 else b, n, like) for k, (a, b, n, like) in enumerate(walk[:6])]) == []


def test_a_kick_whose_stroke_is_there_is_not_called_missing():
    source = _played(bars=24)
    hat = np.random.default_rng(2).standard_normal(int(0.02 * RATE)).astype(np.float32) * 0.2
    for bar in range(24):
        at = int(bar * BAR * RATE)
        source[at:at + len(hat)] += hat
    thin = source.copy()
    at = int(10 * BAR * RATE)
    low = plain.sosfiltfilt(plain.butter(4, 400, "low", fs=RATE, output="sos"), source[at - 4000:at + 9000])
    thin[at - 4000:at + 9000] -= 0.6 * low.astype(np.float32)                    # the body goes, the stroke stays
    got = plain.compare_kicks(thin, source, None, entry_s=0.0, bar_s=BAR, their_bar_s=BAR, about_s=0.0, intro_bars=8)
    assert got.thin == (19,) and not (got.gone or got.weak or got.extra) and got.like > 0.95


def test_sections_and_the_first_line_are_told_in_bars_of_the_file():
    part = {"level": "high", "index": 0, "confidence": 0.9}
    report = {"entry_bar": 9, "one_tempo": {"song_map": {"sections": [{**part, "label": "intro", "start_bar": 0, "end_bar": 8}, {**part, "label": "verse", "start_bar": 8, "end_bar": 16},
                                                                      {**part, "label": "outro", "start_bar": 40, "end_bar": 60}]}}}
    got = _named(sheets._words(report, 50))
    assert "intro_0" not in got and "from bar 9 to 15, its first words a pickup in bar 8" in got["verse_0"].says and "from bar 40 to 50" in got["outro_0"].says
    line = sheets.Line("intro", "lyric_before_entry", sheets.OK, "in the song's own seconds", "x", 8.5, 9.0)
    told = sheets._in_file_bars(line, 9)
    assert told.value == 8.5 and "bar 8.5 of the file, 2.0 beats before the entry, as a pickup" in told.says and sheets._in_file_bars(line, 17).value == 0.5


@pytest.mark.parametrize("margin, state", [(None, sheets.UNSURE), (0.05, sheets.UNSURE), (0.4, sheets.OK)])
def test_a_key_says_how_sure_it_is_and_what_else_it_could_be(margin, state):
    deck = type("Deck", (), {"info": {"camelot": "8A", "tuning_cents": 3.0, "key_margin": margin, "key_second": "8B"}})()
    got = sheets._key(deck)
    assert got.state == state and (margin is None or "next best is 8B" in got.says)


def test_kicks_without_the_untouched_song_are_not_measured(tmp_path):
    assert _named(sheets.of_build(_file(tmp_path)).lines)["kicks"].state == sheets.MISSING


def test_lines_that_contradict_each_other_are_unsure_and_not_a_fault():
    one = sheets.Line("intro", "beat_one", sheets.FAULT, "300 ms into each beat.", "x", 300.0, 20.0)
    at, off = (sheets.Line(sheets.PLAIN, "first_beat", s, "", "x") for s in (sheets.OK, sheets.UNSURE))
    way_in = sheets.Line("mix points", "mix_in", sheets.OK, "bar 9", "x")
    assert _named(sheets._weighed([one, at]))["beat_one"].state == sheets.UNSURE
    both = _named(sheets._weighed([one, off, way_in]))
    assert both["beat_one"].state == sheets.FAULT and both["mix_in"].state == sheets.UNSURE
    known = [sheets.Line("every bar", n, sheets.OK, "", "x") for n in ("song_beat_one", "lines_on_beat")]
    assert _named(sheets._weighed([sheets.replace(one, state=sheets.MISSING), off, way_in, *known]))["mix_in"].state == sheets.OK
    sung = sheets.Line("every bar", "lines_on_beat", sheets.FAULT, "half a beat beside", "x")
    assert _named(sheets._weighed([sheets.replace(one, state=sheets.OK), sung]))["lines_on_beat"].state == sheets.UNSURE
    assert _named(sheets._weighed([sheets.replace(one, state=sheets.MISSING), sung]))["lines_on_beat"].state == sheets.FAULT
    two = _named(sheets._weighed([one, at, sung]))                          # the first low hit alone does not outweigh drums and singing together
    assert two["beat_one"].state == two["lines_on_beat"].state == sheets.FAULT and "two readings" in two["beat_one"].says
    level = sheets.Line("level", "intro_level", sheets.OK, "", "x", -2.5, -8.0)
    assert _named(sheets._weighed([LINE, level]))["intro_bass"].state == sheets.UNSURE
    assert _named(sheets._weighed([LINE, sheets.replace(level, value=0.0)]))["intro_bass"].state == sheets.FAULT


@pytest.mark.parametrize("read, state", [(None, sheets.MISSING), ({"known": False, "shift_beats": 2, "margin": 0.01}, sheets.UNSURE),
                                         ({"known": True, "shift_beats": 0, "margin": 0.3, "first_choices": {"bass": 0}}, sheets.OK), ({"known": True, "shift_beats": 1, "margin": 0.3}, sheets.FAULT)])
def test_the_grid_stages_verdict_on_the_1_is_taken_with_its_not_known(read, state):
    assert sheets._one_of_the_song({"one_tempo": {"beat_one": read}}).state == state


def test_the_command_writes_numbers_and_no_title(tmp_path, capsys):
    report = _file(tmp_path)
    build = tmp_path / "build"
    build.mkdir()
    (build / "Somebody - A title_qa.json").write_text(json.dumps(report))
    (build / "Zz another title_qa.json").write_text("{broken")
    assert command.main([str(build), "--out", str(tmp_path / "sheets"), "--no-tracker"]) == 1
    texts = [p.read_text() for p in sorted((tmp_path / "sheets").iterdir())]
    assert [t.split(",")[0].split(":")[0] for t in texts] == ["SONG 01", "SONG 02"] and "no sheet, JSONDecodeError" in texts[1]
    assert "title" not in "".join(texts) + capsys.readouterr().out and (tmp_path / "sheets-numbers.json").is_file()


def test_the_sheet_says_which_song_bar_plays_in_each_intro_bar():
    [told] = sheets._made_from({"entry_bar": 16, "intro_from": [[4, ["drums"]], [None, ["beat"]]]})
    assert told.state == sheets.OK and "1 from song bar 5, 2 from a made beat only" in told.says and "goes on with its bar 17" in told.says
    assert sheets._made_from({"entry_bar": 16})[0].state == sheets.MISSING


def test_no_note_is_cut_at_a_repeat_that_does_not_exist():
    warned = sheets.Line("loop joins", "intro_crop", sheets.UNSURE, "Warning: a note is cut.", "x", 0.9, 0.8, (5,))
    assert sheets._one_run(warned, [[0, 8, "lead"]]).state == sheets.OK
    assert sheets._one_run(warned, [[0, 4, "mix"], [0, 4, "mix"]]) is warned and sheets._one_run(warned, None) is warned


def test_a_line_that_passes_says_what_it_cannot_see(tmp_path):
    text = sheets.as_text(sheets.of_build(_file(tmp_path)))
    assert "cannot see: a song shifted as a whole" in text


@pytest.mark.parametrize("bpm, text", [(100.0, "100"), (99.99999, "100"), (100.5, "100.5"), (92.125, "92.125"), (120.0, "120")])
def test_the_tempo_tag_is_exact(bpm, text):
    assert groove_export.tempo_text(bpm) == text


@pytest.mark.parametrize("late, state", [(0.0, sheets.OK), (0.25, sheets.FAULT)])
def test_the_sung_lines_say_whether_the_count_is_half_a_beat_off(monkeypatch, late, state):
    walk = tuple((16.0 + 2.0 * k, 10.0 + 2.0 * k, 2.0, 1.0) for k in range(12))
    rows = [{"start_s": 10.0 + late + 2.0 * k, "end_s": 11.5 + 2.0 * k, "certainty": "sure", "text": "x"} for k in range(10)]
    monkeypatch.setattr(sheets.sung, "lines_and_bars", lambda folder: {"lines": rows, "verses": [], "choruses": []})
    assert _named(sheets._sung({"origin": {"structure": "x"}, "beat1_s": 0.0, "bar_s": 2.0}, walk, None, GRID))["lines_on_beat"].state == state


@pytest.mark.parametrize("off, state", [(0.0, sheets.OK), (0.25, sheets.UNSURE), (0.5, sheets.FAULT)])
def test_a_voice_without_words_says_it_too(off, state):
    voice = np.zeros((48 * RATE, 2), np.float32)                                    # 120 BPM: a beat is half a second
    for k in range(10):
        a = int((8 + 8 * k + off) * RATE / 2)
        voice[a:a + int(1.4 * RATE)] = 0.1
    got = sheets._voice_starts(type("Deck", (), {"vocals": voice, "bpm": 120.0, "info": {}})())
    assert got.state == state and got.name == "lines_on_beat"
    assert sheets._voice_starts(type("Deck", (), {"vocals": voice[:20 * RATE], "bpm": 120.0, "info": {}})()) is None


def test_sung_lines_are_told_in_bars_of_the_file_without_a_word(monkeypatch):
    walk = tuple((16.0 + 2.0 * k, 10.0 + 2.5 * k, 2.5, 1.0) for k in range(8))      # the source is slower: 2.5 s a bar
    rows = [{"start_s": 10.0, "end_s": 14.0, "certainty": "sure", "text": "secret words"}, {"start_s": 15.0, "end_s": 21.25, "certainty": "likely", "text": "secret too"},
            {"start_s": 90.0, "end_s": 95.0, "certainty": "sure", "text": "not in the file"}]
    part = {"number": 1, "start_bar": 0, "end_bar": 4, "start_s": 10.0, "end_s": 20.0, "certainty": "sure"}
    monkeypatch.setattr(sheets.sung, "lines_and_bars", lambda folder: {"lines": rows, "verses": [part], "choruses": []})
    report = {"origin": {"structure": "x"}, "beat1_s": 0.0, "bar_s": 2.0}
    got = _named(sheets._sung(report, walk, 24.0, GRID))                                   # bar 13 of the file, inside the second line
    assert "from bar 9.0 to bar 13.0" in got["sung_verses_1"].says and "9.0 to 10.6, 11.0 to 13.5 (likely)" in got["sung_lines"].says and got["sung_lines"].value == 2
    assert got["mix_out_line"].state == sheets.FAULT and _named(sheets._sung(report, walk, 28.0, GRID))["mix_out_line"].state == sheets.OK
    assert got["mix_out_part"].state == sheets.OK and "end of verse 1" in got["mix_out_part"].says    # the verse has just ended
    assert _named(sheets._sung(report, walk, 20.0, GRID))["mix_out_part"].state == sheets.FAULT             # bar 11, in the middle of it
    assert "secret" not in "".join(x.says + x.how for x in got.values()) and sheets._sung({"origin": {}}, walk, None, GRID) == []


# --------------------------------------------------------------------------- his answer
def test_an_answer_in_the_form_is_taken():
    got = dj.checked(_said(needs=[{"kind": "ears", "what": "hear bar 9", "blocks": True}]), _sheet(LINE), OFFERS)
    assert got.repair == "level_up" and not got.ready and got.needs[0]["kind"] == "ears"
    assert dj.checked(READY, _sheet(FINE), OFFERS).ready


@pytest.mark.parametrize("change, why", [({"heard": True}, "have heard nothing else"), ({"heard": None}, "have heard nothing else"), ({"ready_to_mix": "yes"}, "true or false"),
                                         ({"repair": "make it better"}, "repair is one of"), ({"faults": [{"line": "made_up", "weight": "blocks", "what": "x"}]}, "a line of the sheet"),
                                         ({"faults": [{"line": "intro_bass", "bar": 99, "weight": "blocks", "what": "x"}]}, "from 1 to 56"), ({"faults": None}, "a line of the sheet"),
                                         ({"needs": [{"kind": "money", "what": "x", "blocks": True}]}, "every need"), ({"ready_to_mix": True}, "no fault that blocks"), ({"approved": None}, "true or false"), ({"approved": True}, "ready and needs no repair"), ({"why": ""}, "why is missing")])
def test_an_answer_out_of_form_is_refused(change, why):
    with pytest.raises(ValueError, match=why):
        dj.checked(_said(**change), _sheet(LINE), OFFERS)


def test_he_is_told_that_he_has_not_heard_it_and_what_can_be_done():
    asked = dj.question(_sheet(LINE, HOLE), OFFERS, ["round 1: done"])
    assert "[fault] intro_bass" in asked and "[not measured] key" in asked and "- level_up: raise the intro" in asked and "round 1: done" in asked
    assert "You have NOT heard the file" in dj.brief() and "title" not in asked.split("KINDS OF NEEDS")[0]


def test_the_model_is_asked_once_more_with_the_reason():
    said, asked = [json.dumps(_said(heard=True)), "Here: " + json.dumps(_said())], []

    def door(brief, question):
        asked.append(question)
        return said.pop(0)
    check = lambda a: dj.checked(a, _sheet(LINE), OFFERS)  # noqa: E731
    assert dj.by_model(door)("07", "brief", "question", check).repair == "level_up"
    assert "NOT TAKEN" in asked[1] and "have heard nothing else" in asked[1]
    with pytest.raises(RuntimeError, match="no usable answer"):
        dj.by_model(lambda *_: "no")("07", "brief", "question", check)


def test_his_one_door_comes_from_the_environment(monkeypatch):
    class Door:
        spent = [{"usd": 0.2}, {"usd": 0.05}]

        def __call__(self, brief, question):
            return json.dumps(_said())
    monkeypatch.delenv(dj.MODEL, raising=False)
    assert dj.from_environment()[0] is None and dj.from_environment()[1]() == 0.0
    monkeypatch.setenv(dj.MODEL, "his model")
    monkeypatch.setattr(dj.dj_doors, "door", lambda model: Door() if model == "his model" else None)
    ask, spent = dj.from_environment()
    assert ask("07", "b", "q", lambda a: a)["repair"] == "level_up" and spent() == pytest.approx(0.25)
    monkeypatch.setattr(dj.dj_doors, "door", lambda model: None)
    assert dj.from_environment()[0] is None


# --------------------------------------------------------------------------- repair and check again
class Engine:
    def __init__(self, offers=OFFERS):
        self.built, self._offers = [], offers

    def build(self, actions):
        self.built.append(tuple(actions))
        return {"key": tuple(actions), "output": {"path": "/".join(["f", *actions])}}

    def own_opening(self, actions):
        self.built.append(("own",))
        return {"key": ("own",), "output": {"path": "own"}}

    def offers(self, report, actions):
        return self._offers

    def action(self, said, report):
        return said["repair"]


def _run(answers, sheet_of, **kw):
    eng, left, asked = Engine(), list(answers), []

    def ask(label, brief, question, check):
        asked.append(question)
        a = left.pop(0)
        if isinstance(a, BaseException):
            raise a
        return check(a)
    got = loop.check_song("07", eng, kw.pop("ask", ask), lambda r: sheet_of.get(r["key"], _sheet(FINE)), **kw)
    return got, eng, asked


def test_a_repaired_song_is_checked_again_and_then_ready():
    got, eng, asked = _run([_said(), READY], {(): _sheet(LINE)})
    assert (got["outcome"], got["by"], got["file"]) == (loop.HELD, "DJ", "f/level_up") and eng.built == [(), ("level_up",)]
    assert "it was done" in asked[1] and [bool(r["answer"]) for r in got["rounds"]] == [True, True]


def test_a_repair_that_makes_it_worse_is_not_kept_nor_offered_again():
    got, eng, asked = _run([_said(), READY], {(): _sheet(LINE), ("level_up",): _sheet(LINE, sheets.Line("level", "true_peak", sheets.FAULT, "x", "y"))})
    assert got["file"] == "f" and "worse" in asked[1] and "- level_up" not in asked[1]


SETTLED = [sheets.Line("every bar", n, sheets.OK, "", "x") for n in ("song_beat_one", "grid_switch", "beat_one")]


def test_approved_is_more_than_usable():
    late = sheets.Line(sheets.PLAIN, "first_beat", sheets.UNSURE, "a sung pickup", "x")
    clean, yes = _sheet(*SETTLED, late), _said(ready_to_mix=True, approved=True, faults=[], repair="none", repair_why="")
    assert dj.against_approval(clean) == [] and dj.checked(yes, clean, OFFERS).approved
    for lines, why in (([*SETTLED, LINE], "intro_bass is a fault"), (SETTLED[1:], "beat 1 is not settled"), (SETTLED[::2], "timing of the entry"), (SETTLED[:2], "half a beat off is not ruled out")):
        with pytest.raises(ValueError, match=why):
            dj.checked(yes, _sheet(*lines), OFFERS)
    assert "nothing on the sheet" in dj.question(clean, OFFERS) and "intro_bass is a fault" in dj.question(_sheet(*SETTLED, LINE), OFFERS)


def test_the_record_names_the_very_file_he_approved(tmp_path):
    mp3 = tmp_path / "x.mp3"
    mp3.write_bytes(b"the file")
    yes = _said(ready_to_mix=True, approved=True, faults=[], repair="none", repair_why="")
    class One(Engine):
        def build(self, actions):
            return {"key": (), "output": {"path": str(mp3)}}
    got = loop.check_song("07", One(), lambda label, brief, q, check: check(yes), lambda r: _sheet(*SETTLED))
    assert got["verdict"] == {"decision": "approved", "by": "DJ", "counts": True, "mp3_sha256": hashlib.sha256(b"the file").hexdigest(), "beat_one": "settled",
                              "way_out": {"state": "open", "bar": None, "voice": None, "why": "not looked at"}}
    got = loop.check_song("07", One(), None, lambda r: _sheet(*SETTLED[1:]))
    assert (got["verdict"]["decision"], got["verdict"]["counts"], got["verdict"]["beat_one"]) == ("usable, beat 1 open", False, "not settled")
    empty = [sheets.Line("intro", "beat_one", sheets.MISSING, "cannot be told", "x"), SETTLED[0], sheets.Line("every bar", "lines_on_beat", sheets.OK, "", "x")]
    assert dj.beat_one_open(_sheet(*empty)) == []                            # a 1 left empty on purpose


def test_a_usable_song_is_repaired_on_towards_approved_and_never_lost():
    usable = _said(ready_to_mix=True, faults=[{"line": "intro_bass", "bar": None, "what": "thin", "weight": "bothers"}])
    yes = _said(ready_to_mix=True, approved=True, faults=[], repair="none", repair_why="")
    got, eng, _ = _run([usable, yes], {(): _sheet(*SETTLED, LINE), ("level_up",): _sheet(*SETTLED)})
    assert (got["outcome"], got["file"]) == (loop.APPROVED, "f/level_up")
    got, eng, _ = _run([usable, RuntimeError("gone")], {(): _sheet(*SETTLED, LINE), ("level_up",): _sheet(*SETTLED, LINE)})
    assert (got["outcome"], got["file"], got["by"]) == (loop.READY, "f", "DJ") and ("own",) not in eng.built
    got, eng, _ = _run([usable] * 3, {k: _sheet(*SETTLED, LINE) for k in ((), ("level_up",), ("level_up", "level_up"))})
    assert got["outcome"] == loop.READY and ("own",) not in eng.built


def test_what_cannot_be_made_right_keeps_its_own_opening_and_is_never_left_out():
    for answers in ([_said(repair="none", repair_why="nothing helps")], [_said(repair="own_opening")], [_said()] * 3):
        got, eng, _ = _run(answers, {(): _sheet(LINE), ("level_up",): _sheet(LINE), ("level_up", "level_up"): _sheet(LINE)})
        assert got["outcome"] == loop.OWN and got["file"] == "own" and eng.built[-1] == ("own",)


def test_a_fault_outside_the_intro_does_not_cost_the_song_its_intro():
    way_out = sheets.Line("mix points", "mix_out", sheets.UNSURE, "a counted bar", "x")
    said = _said(repair="none", repair_why="nothing", faults=[{"line": "mix_out", "bar": None, "what": "x", "weight": "blocks"}])
    got, eng, _ = _run([said], {(): _sheet(way_out)})
    assert (got["outcome"], got["file"], got["open"]) == (loop.OPEN, "f", ["mix_out"]) and eng.built == [()]
    got, _, _ = _run([], {(): _sheet(sheets.replace(way_out, state=sheets.FAULT))}, ask=None)
    assert (got["outcome"], got["by"]) == (loop.OPEN, "measurement")


def test_only_a_file_without_usable_sound_is_left_out():
    broken = _sheet(sheets.Line("the song", "audio", sheets.FAULT, "The file is silent.", "on the finished MP3"))
    assert _run([], {(): broken, ("own",): broken})[0]["outcome"] == loop.BROKEN
    assert _run([], {(): broken})[0]["outcome"] == loop.OWN


@pytest.mark.parametrize("sheet, outcome", [(_sheet(LINE), loop.OWN), (_sheet(FINE, HOLE), loop.HELD), (_sheet(*SETTLED, HOLE), loop.READY)])
def test_no_order_waits_for_an_answer_that_does_not_come(sheet, outcome):
    got, _, _ = _run([RuntimeError("out of reach")], {(): sheet})
    assert (got["outcome"], got["by"]) == (outcome, "measurement") and "no usable answer" in got["why"] and got["rounds"][0]["no_answer"] == "RuntimeError"
    assert _run([], {(): sheet}, ask=None)[0]["by"] == "measurement"


def test_the_cost_cap_stops_the_questions():
    paid = iter([0.0, 0.0, 0.6, 0.6, 0.6])
    got, _, asked = _run([_said(), READY], {(): _sheet(LINE), ("level_up",): _sheet(LINE)}, spent=lambda: next(paid), cap_usd=0.5)
    assert len(asked) == 1 and got["outcome"] == loop.OWN and "cost cap" in got["why"] and got["usd"] == 0.6


def test_a_run_by_hand_stops_at_the_question_and_goes_on_with_the_answer(tmp_path):
    ask, seen = dj.by_files(tmp_path), {(): _sheet(FINE)}
    with pytest.raises(written.Waiting):
        _run([], seen, ask=ask)
    [asked] = tmp_path.glob("*.question.txt")
    (tmp_path / asked.name.replace(".question.txt", ".answer.json")).write_text(json.dumps(READY))
    assert _run([], seen, ask=ask)[0]["outcome"] == loop.HELD and (tmp_path / "brief.txt").is_file()


# --------------------------------------------------------------------------- what he lacked
def test_the_needs_of_all_songs_are_one_ranked_list_without_his_own_words(tmp_path):
    ears, key = ({"kind": k, "what": "secret title", "blocks": b} for k, b in (("ears", False), ("key", True)))
    for no, wants, repair in (("01", [ears], "own_opening"), ("02", [ears], "none"), ("03", [ears, key], "own_opening")):
        got, _, _ = _run([_said(needs=wants, repair=repair)], {(): _sheet(LINE)})
        loop.write({**got, "song": no}, tmp_path)
    found = needs.collect(tmp_path)
    assert [n["need"] for n in found] == ["key", "ears", "repair"] and found[1]["songs"] == 3 and found[2]["for_the_lines"] == {"intro_bass": 1}
    assert "secret" not in json.dumps(found) + needs.text(found) and needs.text([]) == "He lacked nothing."


# --------------------------------------------------------------------------- the real builder's repairs
def test_only_what_the_builder_can_do_is_offered(tmp_path):
    builder = engine.Builder(tmp_path / "a.wav", tmp_path, tmp_path)
    low = {"name": "intro_bass", "judged": True, "passed": False, "advisory": False, "value": -3.4}
    start = {"name": "beat_one", "judged": True, "passed": True, "advisory": False, "value": 2.0}
    sure = {"one_tempo": {"beat_one": {"known": True, "shift_beats": 0}}}
    assert list(builder.offers({**sure, "can": ["add_beat", "fly"], "checks": [low, start]}, [])) == ["add_beat", "level_up", "own_opening"]
    assert list(builder.offers({**sure, "can": ["ring_over"], "checks": [{**low, "judged": False}, start]}, [])) == ["ring_over", "own_opening"]
    click = {"name": "clicks", "judged": True, "passed": False, "advisory": False, "value": 40.0}
    uneven = {**click, "name": "intro_steady", "value": 3.2}
    assert "even_bars" in builder.offers({**sure, "can": ["even_bars"], "checks": [start, uneven]}, []) and "even_bars" not in builder.offers({**sure, "can": ["even_bars"], "checks": [start]}, [])
    assert "declick" not in builder.offers({**sure, "can": ["declick"], "checks": [start]}, []) and "declick" in builder.offers({**sure, "can": ["declick"], "checks": [start, click]}, [])


def test_the_count_can_be_moved_once_and_only_while_the_1_is_in_doubt(tmp_path):
    builder = engine.Builder(tmp_path / "a.wav", tmp_path, tmp_path)
    counts = ["count_half_later", "count_1_later", "count_2_later", "count_3_later", "count_shift"]
    start = {"name": "beat_one", "judged": True, "passed": True, "advisory": False, "value": 2.0}
    for one in (None, {"known": False, "shift_beats": 0}, {"known": True, "shift_beats": 2}):
        report = {"one_tempo": {"beat_one": one}, "checks": [start]}
        assert list(builder.offers(report, []))[:-1] == counts and list(builder.offers(report, ["count_2_later"])) == ["own_opening"]


def test_another_way_out_is_offered_only_where_there_is_one(tmp_path, monkeypatch):
    voice = np.zeros((40 * 2 * RATE, 2), np.float32)
    voice[16 * RATE:49 * RATE] = 0.1                                        # sung from bar 9 into bar 25
    deck = type("Deck", (), {"vocals": voice, "bpm": 120.0, "info": {}, "bar_frames": list(range(41)), "exit_bar": 28})()
    monkeypatch.setattr(engine.groove_deck, "load", lambda folder: deck)
    assert engine._exits({"deck": "x"}) == ["leave_later"]
    deck.exit_bar = 40
    assert engine._exits({"deck": "x"}) == ["leave_earlier"] and engine._exits({}) == []


def test_a_repair_is_built_with_the_beats_of_the_first_build(tmp_path, monkeypatch):
    calls = []

    def build_song(source, stems, out, **kw):
        calls.append((out.name, kw))
        return {"status": "ok", "checks": []}
    monkeypatch.setattr(engine.groove_build, "build_song", build_song)
    monkeypatch.setattr(engine.intro_state, "load", lambda work: {"beats": [[0.0], [0.0]], "can": ["add_beat"]})
    builder = engine.Builder(tmp_path / "a.wav", tmp_path, tmp_path / "out")
    assert builder.build([])["can"] == ["add_beat"]
    builder.build(["add_beat"])
    builder.own_opening()
    builder.own_opening(["add_beat", "count_2_later"])
    assert calls.pop()[1]["replay"]["actions"] == ["count_2_later"]          # what was mended of the song itself stays
    assert [c[0] for c in calls] == ["build", "build-add_beat", "own_opening"]
    assert calls[1][1]["replay"] == {"beats": [[0.0], [0.0]], "actions": ["add_beat"], "history": []} and calls[2][1]["intro"] == engine.OWN
    assert all(kw["listen"] is False and kw["remade"] == tmp_path / "out" / "remade" for _, kw in calls)


# --------------------------------------------------------------------------- bars laid again from the untouched song
def test_he_names_the_bars_he_wants_laid_again():
    sheet, offers = _sheet(LINE), {**OFFERS, "lay_bars": "x"}
    got = dj.checked(_said(repair="lay_bars", bars=[[41, 41], [20, 24]]), sheet, offers)
    assert got.bars == ((41, 41), (20, 24)) and dj.checked(_said(bars=[[1, 2]]), sheet, offers).bars == ()
    for bars in (None, [], [[5, 9]], [[50, 57]], [[24, 20]], [[20, 24], [24, 30]], [[20]], [["20", 24]]):
        with pytest.raises(ValueError, match="bars"):
            dj.checked(_said(repair="lay_bars", bars=bars), sheet, offers)


def test_his_bars_are_the_files_and_the_build_counts_the_songs(tmp_path):
    builder = engine.Builder(tmp_path / "a.wav", tmp_path, tmp_path)
    action = builder.action({"repair": "lay_bars", "bars": [(62, 66), (41, 41)]}, {"entry_bar": 1})
    assert action == "lay_bars_55-59_34-34" and engine.lay_bars.runs_of(action) == [(55, 59), (34, 34)] and engine.lay_bars.runs_of("level_up") is None
    assert builder.action({"repair": "level_up"}, {}) == "level_up"
    row = {"bars": [55, 59], "done": True, "why": "laid again", "speed_pct": 0.4, "before": 9, "after": 1, "drift_ms": 31.0}
    [told] = sheets._laid({"entry_bar": 1, "one_tempo": {"laid_bars": [row]}})
    assert "nothing else was changed" in told.says
    assert "the intro plays bars 11 too" in sheets._laid({"entry_bar": 1, "one_tempo": {"laid_bars": [row], "laid_in_intro": [4]}})[0].says
    assert told.state == sheets.UNSURE and "bars 62 to 66: done at +0.4 % speed, wrong kicks 9 before and 1 after" in told.says and "Shorter runs" in told.says
    [told] = sheets._laid({"entry_bar": 1, "one_tempo": {"laid_bars": [{**row, "done": False, "why": "its kicks are no better"}]}})
    assert sheets._laid({"entry_bar": 1, "one_tempo": {"laid_bars": [{**row, "done": False, "before": 0}]}})[0].state == sheets.OK      # nothing was wrong there
    assert told.state == sheets.UNSURE and "NOT done, its kicks are no better" in told.says and sheets._laid({"entry_bar": 1}) == []


def test_named_bars_can_be_tried_without_asking_him(tmp_path, monkeypatch, capsys):
    from djai.lean.song_check import round as one_round
    built, song = [], tmp_path / "a.wav"
    song.write_bytes(b"x")

    class Fake(engine.Builder):
        def build(self, actions):
            built.append(actions)
            return {"entry_bar": 8, "beat_added": "under bars 1-11" if actions else "none"}
    monkeypatch.setattr(one_round.engine, "Builder", Fake)
    monkeypatch.setattr(one_round.sheet, "of_build", lambda report, song: _sheet(sheets.Line("the song", "kicks", "ok", "none is missing", "x")))
    assert one_round.main([str(song), "--stems", str(tmp_path), "--out", str(tmp_path), "--number", "69", "--lay-bars", "62-66, 41"]) == 0
    said = capsys.readouterr().out
    assert built == [[], ["lay_bars_62-66_41-41"]] and "after kicks [ok] none is missing" in said
    assert "chosen otherwise by the second build: made beat: none before, under bars 1-11 after" in said


def test_bars_that_changed_outside_the_named_ones_are_told():
    from types import SimpleNamespace as Deck

    from djai.lean.song_check import round as one_round
    x = np.random.default_rng(5).normal(0, 0.1, (400, 2))
    y, z = x.copy(), x.copy()
    y[100:200] *= 0.5
    z[100:200] *= 0.5
    z[300:] *= 0.9
    lines = [0, 100, 200, 300, 400]
    a, b, c = (Deck(mix=m, bar_frames=lines, bpm=100.0) for m in (x, y, z))
    assert one_round.changed(a, b, [(2, 2)]).startswith("0 of 3 bars") and "1 of 3 bars outside the named ones changed: bars 4;" in one_round.changed(a, c, [(2, 2)])
    louder = one_round.changed(a, Deck(mix=2 * y, bar_frames=lines, bpm=100.0), [(2, 2)])
    assert louder.startswith("0 of 3 bars") and "+6.0 dB" in louder
    assert "not the same" in one_round.changed(a, Deck(mix=x, bar_frames=lines[:-1], bpm=100.0), [(2, 2)])


# --------------------------------------------------------------------------- the file and the way out are two questions
SUNG_OVER = sheets.Line("mix points", "mix_out", sheets.FAULT, "a sung sound runs over that line", "x", bars=(33,))
CLEAN = dict(ready_to_mix=True, approved=True, faults=[], repair="none", repair_why="", why="nothing is wrong with the file")
CHOSEN = {"state": "chosen", "bar": 33, "voice": "off", "why": "the last line is sung over it"}


def test_a_way_out_that_is_sung_over_does_not_stand_against_the_file():
    sheet = _sheet(*SETTLED, SUNG_OVER)
    assert dj.against_approval(sheet) == [] and dj.way_out_open(sheet) == ["mix_out: a sung sound runs over that line"]
    asked = dj.question(sheet, OFFERS)
    assert "OPEN ABOUT THE WAY OUT" in asked and "nothing on the sheet: it is your judgement" in asked
    got = dj.checked(_said(**{**CLEAN, "faults": [{"line": "mix_out", "bar": 33, "what": "sung over", "weight": "blocks"}]}, way_out=CHOSEN), sheet, OFFERS)
    assert got.approved and got.way_out == CHOSEN
    with pytest.raises(ValueError, match="fault that blocks|not to be approved"):
        dj.checked(_said(**{**CLEAN, "faults": [{"line": "intro_bass", "bar": None, "what": "thin", "weight": "blocks"}]}, way_out=CHOSEN), _sheet(*SETTLED, LINE, SUNG_OVER), OFFERS)


@pytest.mark.parametrize("told", [None, {"state": "maybe", "why": "x"}, {**CHOSEN, "bar": 9}, {**CHOSEN, "bar": 58}, {**CHOSEN, "voice": None}, {"state": "open", "why": ""}])
def test_a_way_out_without_a_plan_or_a_word_is_sent_back(told):
    with pytest.raises(ValueError, match="way out|way_out"):
        dj.checked(_said(way_out=told), _sheet(*SETTLED, LINE), OFFERS)


class _Files(Engine):
    """Builds real files: an order about the way out leaves the bytes, another does not."""

    def __init__(self, folder, changes=False):
        super().__init__()
        self.folder, self.changes = folder, changes

    def build(self, actions):
        path = self.folder / f"{len(actions)}.mp3"
        path.write_bytes(b"other" if actions and self.changes else b"song")
        return {"key": tuple(actions), "output": {"path": str(path)}}


@pytest.mark.parametrize("changes", [False, True])
def test_he_approves_the_file_and_orders_the_way_out_in_one_answer(tmp_path, changes):
    offers = {**OFFERS, "leave_voice_off": "x"}
    engine_ = _Files(tmp_path, changes)
    engine_.offers = lambda report, actions: offers
    done = {"mix_out": sheets.OK}
    measure = lambda r: _sheet(*SETTLED, dataclasses.replace(SUNG_OVER, state=done["mix_out"] if r["key"] else sheets.FAULT))      # noqa: E731
    said = _said(**{**CLEAN, "repair": "leave_voice_off", "repair_why": "the voice runs over the line"}, way_out=CHOSEN)
    record = loop.check_song("69", engine_, lambda s, b, q, check: check(said), measure)
    assert record["outcome"] == "approved" and record["verdict"]["counts"] and record["file"].endswith("0.mp3" if changes else "1.mp3")
    assert record["verdict"]["way_out"]["state"] == ("open" if changes else "chosen") and record["verdict"]["way_out"]["bar"] == 33


def test_an_open_way_out_is_shown_as_open_and_the_measurements_decide_none():
    record = loop.check_song("69", Engine(), lambda s, b, q, check: check(_said(**CLEAN)), lambda r: _sheet(*SETTLED, SUNG_OVER))
    assert record["outcome"] == "approved" and record["verdict"]["way_out"]["state"] == "open"
    record = loop.check_song("69", Engine(), None, lambda r: _sheet(*SETTLED))
    assert record["verdict"]["way_out"] == {"state": "open", "bar": None, "voice": None, "why": "the DJ did not decide it"}


# --------------------------------------------------------------------------- one command for the whole round
def test_the_whole_round_is_one_command_and_goes_on_where_it_waited(tmp_path, monkeypatch, capsys):
    from djai.lean.song_check import round as whole
    song, stems = tmp_path / "Somebody - A title.wav", tmp_path / "stems"
    song.write_bytes(b"x")
    stems.mkdir()

    class Built(Engine):
        song = staticmethod(lambda actions: None)

        def __init__(self, source, parts, out, **kw):
            super().__init__()

        def close(self):
            closed.append(1)
    closed = []
    monkeypatch.setattr(whole.engine, "Builder", Built)
    monkeypatch.setattr(whole.sheet, "of_build", lambda report, **k: _sheet(*SETTLED, *([] if report["key"] else [LINE])))
    call = [str(song), "--stems", str(stems), "--out", str(tmp_path / "out"), "--number", "97", "--by-files"]
    answers = [_said(), _said(ready_to_mix=True, approved=True, faults=[], repair="none", repair_why="")]
    for answer in answers:
        assert whole.main(call) == 2 and not closed                                  # the kept song waits with him
        [asked] = [p for p in (tmp_path / "out" / "97" / "questions").glob("*.question.txt") if not (p.parent / p.name.replace(".question.txt", ".answer.json")).exists()]
        (asked.parent / asked.name.replace(".question.txt", ".answer.json")).write_text(json.dumps(answer))
    assert whole.main(call) == 0 and closed
    record = json.loads((tmp_path / "out" / "97" / "97_checked.json").read_text())
    assert record["outcome"] == "approved" and [r["actions"] for r in record["rounds"]] == [[], ["level_up"]] and (tmp_path / "out" / "97" / "sheet-2.txt").is_file()
    said = capsys.readouterr().out
    assert "song 97: approved by DJ" in said and "title" not in said
    monkeypatch.delenv(dj.MODEL, raising=False)
    with pytest.raises(SystemExit):
        whole.main(call[:-1])                                                 # nobody to ask: said at once, before anything is built


def test_a_sheet_for_the_intro_alone_tells_a_mix_as_notes(tmp_path):
    whole, alone = sheets.of_build(_file(tmp_path)), sheets.of_build(_file(tmp_path), intro_only=True)
    assert [x.name for x in whole.lines] == [x.name for x in alone.lines] and not any(x.state == sheets.NOTE for x in whole.lines)
    for a, b in zip(whole.lines, alone.lines):
        assert b.state == (sheets.NOTE if b.heading in ("mix points", "key") else a.state)
    lines = [sheets.Line("words and sections", n, sheets.UNSURE, "", "") for n in ("verse_1", "chorus_2", "lyrics")] + [sheets.Line("mix points", "mix_out", sheets.FAULT, "", "")]
    assert [x.state for x in sheets._for_intro(lines)] == [sheets.UNSURE, sheets.NOTE, sheets.NOTE, sheets.NOTE]
    assert "NOT FOR A MIX" in dj.brief(True) and "NOT FOR A MIX" not in dj.brief() and "for a mix only]" in sheets.as_text(alone)


def test_a_file_whose_beat_1_is_open_is_held():
    said = {**CLEAN, "approved": False}
    held = loop.check_song("07", Engine(), lambda s, b, q, check: check(_said(**said, repair_why="nothing to order")), lambda r: _sheet(FINE))
    assert held["outcome"] == loop.HELD and held["verdict"]["decision"] == loop.HELD and not held["verdict"]["counts"] and any("beat 1" in x for x in held["open"])
    assert loop.check_song("07", Engine(), lambda s, b, q, check: check(_said(**said, repair_why="nothing to order")), lambda r: _sheet(*SETTLED))["outcome"] == loop.READY


def test_less_of_our_beat_is_offered_only_where_one_plays_and_twice_at_most():
    def report(**run):
        return {"entry_bar": 8, "groove": {"beat_under": {"runs": [{"bars": [0, 11], **run}]}}}
    assert engine._softer(report(), []) == ["less_beat_after"] == engine._softer(report(), ["less_beat_after"])
    assert engine._softer(report(), ["less_beat_after"] * 2) == engine._softer(report(own_drums_bars=[8, 9, 10, 11]), []) == engine._softer({"entry_bar": 8}, []) == []


def _count_of(chords=(0.68, 0.06), bass=(0.55, 0.35), n=(80, 300), blocks=4, bad_blocks=0):
    """What ``count_place`` read: (share on the beat, share half a beat beside) of chords and bass, over the song and by
    blocks; the last ``bad_blocks`` of them lean the other way."""
    def part(shares, count):
        on, half = shares
        row = lambda flip: [half if flip else on, 0.0, on if flip else half, 0.0]
        return {"n": count, "share": row(False),
                "blocks": [[1 + 16 * k, count // blocks, row(k >= blocks - bad_blocks), [0, 0, 0, 0]] for k in range(blocks)]}
    return {"parts": {"chords": part(chords, n[0]), "bass": part(bass, n[1])}}


@pytest.mark.parametrize("place, state", [
    (_count_of(), "unsure"),                                  # bass and chords keep to our beat
    (None, "fault"),                                          # nothing read of them
    (_count_of(chords=(0.4, 0.25)), "fault"),                 # chords not twice as often on it as beside it
    (_count_of(bass=(0.4, 0.45)), "fault"),                   # the bass more often beside it
    (_count_of(n=(8, 300)), "fault"),                         # too few chord changes
    (_count_of(n=(80, 30)), "fault"),                         # too few bass notes
    (_count_of(bad_blocks=2), "fault"),                       # half of the song turns: not in most blocks
    (_count_of(chords=(0.06, 0.68), bass=(0.35, 0.55)), "fault"),       # the count is half a beat out
])
def test_singing_beside_the_beat_is_no_fault_where_bass_and_chords_keep_to_it(place, state):
    sung = sheets.Line("every bar", "lines_on_beat", sheets.FAULT, "half a beat beside", "x")
    got = _named(sheets._weighed([sung], place))["lines_on_beat"]
    assert got.state == state and ("on purpose" in got.says) == (state == "unsure")


def test_the_count_of_bass_and_chords_takes_nothing_from_beat_one():
    one = sheets.Line("intro", "beat_one", sheets.FAULT, "300 ms into each beat.", "x", 300.0, 20.0)
    first = sheets.Line(sheets.PLAIN, "first_beat", sheets.OK, "", "x")
    sung = sheets.Line("every bar", "lines_on_beat", sheets.FAULT, "half a beat beside", "x")
    got = _named(sheets._weighed([one, first, sung], _count_of()))
    assert (got["beat_one"].state, got["lines_on_beat"].state) == (sheets.FAULT, sheets.UNSURE)


def _half(verdict, says="off"):
    witness = {"says": says, "on": 2, "half": 300}
    return {"verdict": verdict, "bars": 80, "readings": {"tracker": {**witness, "ms": -240.0}, "chords": witness,
                                                         "kick_snare": {"says": None}, "hat": {"says": "on"}}}


@pytest.mark.parametrize("verdict, says, state", [("off", "off", "unsure"), ("on", "on", "ok"), ("not known", None, "ok")])
def test_half_a_beat_is_only_ever_accused(tmp_path, verdict, says, state):
    report = _file(tmp_path)
    report["one_tempo"] = {"half_beat_drums": _half(verdict, says)}
    line = _named(sheets.of_build(report).lines)["half_beat"]
    assert line.state == state and "80 bars" in line.says and "hat on" in line.says and "kick and snare nothing" in line.says
    assert ("half a beat beside" in line.says.split(":")[0]) == (verdict == "off")


def test_an_older_build_has_no_half_beat_line(tmp_path):
    assert "half_beat" not in _named(sheets.of_build(_file(tmp_path)).lines)


@pytest.mark.parametrize("found, state, words", [
    ({"verdict": "slip", "bar": 9, "sixteenths": -2, "told": [1, 2, 4], "untold": []}, "fault", "from bar 9 the sound comes half a beat earlier"),
    ({"verdict": "ok", "bar": None, "sixteenths": None, "told": [1, 2, 4], "untold": []}, "ok", "no slip by a sixteenth, half a beat or a beat (a whole beat is often not tellable; ok is no guarantee)"),
    ({"verdict": "ok", "bar": None, "sixteenths": None, "told": [1, 2], "untold": [4]}, "ok", "by a beat: not known, this drum pattern repeats on the beat"),
    ({"verdict": "not known", "bar": None, "sixteenths": None, "told": [], "untold": [1, 2, 4]}, "unsure", "not known"),
])
def test_a_slip_inside_the_song_is_its_own_line(tmp_path, monkeypatch, found, state, words):
    monkeypatch.setattr(sheets.slip_profile, "read", lambda mono, rate, lines: {**found, "blocks": 5, "speaking": 5})
    line = _named(sheets.of_build(_file(tmp_path)).lines)["slip"]
    assert line.state == state and words in line.says, line
    assert line.bars == ((9,) if state == "fault" else ())


def test_the_slip_line_gets_the_files_bar_lines(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr(sheets.slip_profile, "read", lambda mono, rate, lines: seen.append((len(mono) / rate, lines)) or
                        {"verdict": "not known", "bar": None, "sixteenths": None, "told": [], "untold": [1, 2, 4], "blocks": 0, "speaking": 0})
    sheets.of_build(_file(tmp_path))
    [(seconds, lines)] = seen
    assert list(lines[:3]) == [0.0, 2.0, 4.0] and len(lines) == 17 and lines[-1] <= seconds


def _with_the_recording(tmp_path):
    report = _file(tmp_path)
    path = report["output"]["path"]
    report["origin"] = {"source": path, "drums": path, "first_beat_s": 0.0}
    report["one_tempo"] = {"source_map": [[2.0 * k, 2.0 * k] for k in range(17)]}
    return report


def _uneven_found(verdict="ok", off=(), unknown=(), uneven=(), worst=4.0, judged=8):
    return {"verdict": verdict, "off": list(off), "unknown": [{"bar": b, "song_bar": b, "hits": 1} for b in unknown], "uneven": list(uneven),
            "worst_ms": worst, "judged": judged}


@pytest.mark.parametrize("found, state, words", [
    (_uneven_found("fault", off=[{"bar": 12, "song_bar": 12, "ms": 40.0, "around": [11, 13]}], worst=40.0), "fault", "bar 12 (song bar 12) by 40 ms, around it bars 11, 13"),
    (_uneven_found(), "ok", "8 of 8 bars judged, the most 4 ms"),
    (_uneven_found(unknown=[13], uneven=[14], judged=6), "ok", "6 of 8 bars judged, the most 4 ms; not known: the recording itself is not even in bars 14; under 3 struck beats in bars 13"),
    (_uneven_found(uneven=[10, 11, 12, 13], judged=4), "unsure", "4 of 8 bars judged"),
    (_uneven_found("not known", uneven=[9, 10, 11, 12, 13, 14, 15, 16], judged=0), "unsure", "0 of 8 bars judged"),
])
def test_unevenness_we_made_is_its_own_line(tmp_path, monkeypatch, found, state, words):
    seen = []
    monkeypatch.setattr(sheets.uneven, "read", lambda source, drums, file, rate, places: seen.extend(places) or found)
    line = _named(sheets.of_build(_with_the_recording(tmp_path)).lines)["uneven_by_us"]
    assert line.state == state and words in line.says, line
    assert "a move under about 12 ms is never seen, and one under 30 ms can be missed where the playing is loose" in line.says
    assert line.bars == ((12,) if state == "fault" else ())
    number, song_bar, rec, out = seen[0]                                       # the intro is bars 1 to 8: the song from bar 9
    assert (number, song_bar, list(rec), list(out)) == (9, 8, [16.0, 16.5, 17.0, 17.5], [16.0, 16.5, 17.0, 17.5]) and len(seen) == 8


def test_without_the_recording_unevenness_is_not_measured(tmp_path):
    assert _named(sheets.of_build(_file(tmp_path)).lines)["uneven_by_us"].state == sheets.MISSING


def test_the_intro_is_read_from_the_bars_it_was_made_of(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr(sheets.uneven, "read", lambda source, drums, file, rate, places: seen.extend(places) or _uneven_found())
    report = _with_the_recording(tmp_path)
    report["intro_from"] = [[None, ["beat"]]] + [[k, ["mix"]] for k in range(1, 8)]      # the first intro bar is a made beat only
    sheets.of_build(report)
    number, song_bar, rec, out = seen[0]
    assert (number, song_bar, list(rec), list(out)) == (2, 1, [2.0, 2.5, 3.0, 3.5], [2.0, 2.5, 3.0, 3.5]) and len(seen) == 15


def test_bars_under_a_beat_of_ours_are_not_read_unless_the_songs_own_drums_play_there(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr(sheets.uneven, "read", lambda source, drums, file, rate, places: seen.extend(places) or _uneven_found())
    report = _with_the_recording(tmp_path)
    report["intro_from"] = [[k, ["mix", "beat"]] for k in range(8)]
    report["groove"] = {"beat_under": {"runs": [{"bars": [0, 9], "source": "made", "own_drums_bars": [8, 9]}]}}
    line = _named(sheets.of_build(report).lines)["uneven_by_us"]
    assert [number for number, *_ in seen] == list(range(9, 17)) and "8 bars not read (a beat of ours lies there" in line.says, line


def _moves(off=(), read=8, unknown=()):
    return {"verdict": "fault" if off else "ok" if read else "not known", "off": list(off), "read": read, "unknown": list(unknown)}


def _move(song_bar, around=()):
    return {"song_bar": song_bar, "map_ms": -197.5, "hits_ms": -47.8, "around": list(around)}


@pytest.mark.parametrize("found, state, words, bars", [
    (_moves([_move(11, [12])]), "fault", "the line that begins song bar 11 (bar 11 of the file) by -198 ms, the drummer -48 ms, around it song bars 12", (11,)),
    (_moves([_move(20)]), "ok", "not heard in this file: song bar 20", ()),
    (_moves(), "ok", "8 bar lines read", ()),
    (_moves(read=0, unknown=[1, 2]), "unsure", "not known: no bar line could be read", ()),
])
def test_a_bar_line_the_map_moves_is_its_own_line(tmp_path, monkeypatch, found, state, words, bars):
    seen = []
    monkeypatch.setattr(sheets.uneven, "moves", lambda drums, rate, clock: seen.append(len(clock)) or found)
    monkeypatch.setattr(sheets.uneven, "read", lambda source, drums, file, rate, places: _uneven_found())
    line = _named(sheets.of_build(_with_the_recording(tmp_path)).lines)["map_moves"]
    assert (line.state, line.bars, seen) == (state, bars, [17]) and words in line.says, line


def test_without_the_recordings_drums_no_move_is_measured(tmp_path):
    assert _named(sheets.of_build(_file(tmp_path)).lines)["map_moves"].state == sheets.MISSING


# --------------------------------------------------------------------------- what cannot be read is "not known" (DJAI-649)
def _lines(**states):
    return [sheets.Line("quantizing", name, state, f"{name}: too few drums", "x") for name, state in states.items()]


ALL_READ = dict(one_tempo=sheets.OK, song_drift=sheets.OK, grid_drift=sheets.OK, grid_offset=sheets.OK, plain_grid=sheets.OK,
                switch_timing=sheets.OK, grid_switch=sheets.OK)


@pytest.mark.parametrize("unread, needed", [
    ((), False), (("one_tempo",), True), (("song_drift",), True), (("grid_drift",), True),
    (("grid_offset",), False), (("grid_offset", "plain_grid"), True),                # another reading of the same thing counts
    (("switch_timing",), False), (("switch_timing", "grid_switch"), True)])
def test_a_grid_that_nothing_read_is_said_to_be_not_known(unread, needed):
    found = sheets._grid_known(_lines(**{**ALL_READ, **dict.fromkeys(unread, sheets.MISSING)}))
    assert bool(found) is needed
    if needed:
        [line] = found
        assert line.name == "grid_known" and line.state == sheets.MISSING and line.says.startswith("not known: ")
        assert f"{unread[0]}: too few drums" in line.says


def test_notes_that_time_the_song_read_its_drift():
    assert not sheets._grid_known(_lines(**{**ALL_READ, "song_drift": sheets.MISSING, "notes_timing": sheets.OK}))


def test_the_sheet_of_a_song_nothing_could_time_says_not_known_and_holds_it(tmp_path):
    report = _file(tmp_path)
    report["checks"] = [{"name": "song_drift", "passed": False, "judged": False, "value": None, "limit": 4.5, "advisory": False,
                         "why": "Not judged: too few drum hits."}]
    sheet = sheets.of_build(report, intro_only=True)
    [line] = [x for x in sheet.lines if x.name == "grid_known"]
    assert line.state == sheets.MISSING and "too few drum hits" in line.says and "[not measured] grid_known: not known" in sheets.as_text(sheet)
    assert any("not known" in why for why in dj.against_approval(sheet))
    assert not sheet.faults() or all(x.name != "grid_known" for x in sheet.faults())     # not known is no fault, and never a pass
