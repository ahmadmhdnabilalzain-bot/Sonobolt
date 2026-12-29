"""Bars and seconds of a song of one tempo or two (DJAI-660). Made-up sound: 110 BPM until bar 33, from there 127."""
from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest

pytest.importorskip("librosa")

from djai.lean import groove_deck, lay_bars, song_repair as fix, tempo_grid  # noqa: E402
from djai.lean.groove_types import Edit, Song  # noqa: E402
from djai.lean.song_check import plain, sheet  # noqa: E402
from made_songs import SONGS, two_tempos  # noqa: E402

RATE = 44100
CHANGE_S = 32 * 240 / 110


@pytest.fixture(scope="module")
def two():
    parts, report = two_tempos(replace(SONGS["c09"], bpm=110.0), 127.0, 32)
    song = Song(parts.pop("mix"), parts, 110.0, 0, 0, RATE, report)
    return replace(song, bars=song.grid.bars_until(len(song.mix) / RATE))


def _file(song: Song, entry_bar: int = 8) -> Edit:
    """The song's own bars before the entry as its intro: enough of a finished file for the readings."""
    start = song.at(entry_bar - 8)
    return Edit(song.mix[start:], song.bpm, 0, song.at(entry_bar) - start, 8, RATE, line=song.at(entry_bar), grid=tempo_grid.of_file(song.grid, entry_bar, 0.0, 8))


def test_seconds_and_bars_go_either_way(two):
    grid = two.grid
    assert not grid.one and grid.told() == "110 BPM until bar 33, from there 127 BPM"
    assert grid.time_of(32) == pytest.approx(CHANGE_S) and grid.time_of(40) == pytest.approx(CHANGE_S + 8 * 240 / 127)
    for bar in (0, 7.25, 31.5, 32, 32.75, 60):
        assert grid.bar_at(grid.time_of(bar)) == pytest.approx(bar)
    assert grid.at(CHANGE_S - 0.01).bpm == 110 and grid.at(CHANGE_S).bpm == 127 and two.bars == 80
    assert two.at(32) == round(CHANGE_S * RATE) and two.at(33) - two.at(32) == pytest.approx(240 / 127 * RATE, abs=1)
    assert [(p.first_bar, p.bars) for p in grid.parts(len(two.mix) / RATE)] == [(0, 32), (32, 48)]


def test_a_song_of_one_tempo_is_counted_as_ever():
    song = Song(np.zeros((9, 2)), {}, 97.0, 1234, 60, RATE, {})
    assert all(song.at(k / 4) == round(1234 + k / 4 * song.bar) for k in range(240)) and song.grid.one


def test_the_file_has_its_intro_before_the_same_change(two):
    late = tempo_grid.of_file(two.grid, 12, 0.5, 8)
    assert late.told() == "110 BPM until bar 29, from there 127 BPM" and late.anchors[1].at_s == pytest.approx(0.5 + 28 * 240 / 110)
    past = tempo_grid.of_file(two.grid, 40, 0.0, 8)
    assert [(a.bar, a.bpm) for a in past.anchors] == [(0, 110.0), (8, 127.0)]
    data = tempo_grid.beat_data(late, "a.mp3", 100.0)
    assert [a["bar"] for a in data["anchors"]] == [1, 29] and tempo_grid.from_dict(data) == pytest.approx(late) or tempo_grid.from_dict(data).told() == late.told()


def test_a_grid_out_of_order_is_refused():
    with pytest.raises(ValueError):
        tempo_grid.TempoGrid((tempo_grid.Anchor(4, 8.0, 120.0), tempo_grid.Anchor(2, 9.0, 120.0)))


def test_every_bar_is_read_in_its_own_tempo(two):
    edit = _file(two)
    lines, count = sheet._bars(edit.audio, RATE, None, edit.grid, None, "")
    assert count == 80 and next(x for x in lines if x.name == "bars_on").value >= 70 and "bars_off" not in {x.name for x in lines}
    wrong, _ = sheet._bars(edit.audio, RATE, None, tempo_grid.TempoGrid(edit.grid.anchors[:1]), None, "")       # by one tempo it falls apart
    assert next((x.value for x in wrong if x.name == "bars_on"), 0) < 60


def test_the_kicks_of_both_parts_are_compared(two):
    mono, drums = two.mix.mean(axis=1), two.stems["drums"].mean(axis=1)
    found = plain.compare_song(mono, mono, drums, grid=two.grid, from_bar=8, natives=[110.0, 127.0], about_s=two.grid.time_of(8))
    assert len(found.walk) == 72 and found.compared > 270 and not (found.gone or found.weak or found.extra or found.blind)
    assert max(abs(here - there) for here, there, *_ in found.walk) < 0.02
    spoilt = mono.copy()
    a, b = two.at(50), two.at(51)
    spoilt[a:b] *= 0.02
    assert set(plain.compare_song(spoilt, mono, drums, grid=two.grid, from_bar=8, natives=[110.0, 127.0], about_s=two.grid.time_of(8)).blind
               + plain.compare_song(spoilt, mono, drums, grid=two.grid, from_bar=8, natives=[110.0, 127.0], about_s=two.grid.time_of(8)).gone) == {51}


def test_the_way_out_lies_before_the_change_unless_he_orders_it(two):
    edit = _file(two)
    deck = groove_deck.deck_of("t", two, edit, entry_bar=8)
    assert deck.exit_bar < 32 and (deck.exit_bar - 8) % 4 == 0 and "tempo changes in its bar 33" in deck.info["exit"]["policy"]
    assert deck.bar_frames[33] - deck.bar_frames[32] == pytest.approx(240 / 127 * RATE, abs=1) and groove_deck.grid_of(deck).told() == edit.grid.told()
    [told] = sheet._tempos(edit.grid, deck.exit_bar)
    assert told.state == sheet.OK and "before the change" in told.says and sheet._tempos(edit.grid, 40)[0].state == sheet.UNSURE
    asked = groove_deck.deck_of("t", replace(two, report={**two.report, "leave_steps": 3}), edit, entry_bar=8)
    assert asked.exit_bar > deck.exit_bar


def test_the_count_and_laid_bars_know_the_change(two):
    song = replace(two, report={**two.report, "beat_one": None})
    later = fix.move_count(song, 1.0)
    assert later.report["tempo_after"]["bar"] == 33 and later.grid.anchors[1].at_s == pytest.approx(CHANGE_S + 60 / 127, abs=0.001) and later.bars in (79, 80)
    twice = fix.recount(song, 2.0)
    assert twice.grid.told() == "220 BPM until bar 65, from there 254 BPM" and twice.at(64) == two.at(32) and twice.bars == 160
    mix, spoilt = two.mix, two.mix.copy()
    a, b, by = two.at(44), two.at(46), int(0.045 * RATE)
    stems = {k: v.copy() for k, v in two.stems.items()}
    for x in (spoilt, *stems.values()):
        x[a + by:b] += 0.9 * x[a:b - by].copy()
    done = lay_bars.lay(replace(two, mix=spoilt, stems=stems), mix, two.stems, [(45, 46), (31, 34)])
    good, across = done.report["laid_bars"]
    assert good["done"] and good["after"] == 0 and good["drift_ms"] < 12 and not across["done"] and "changes its tempo" in across["why"]
    assert np.array_equal(done.mix[:a], mix[:a]) and np.array_equal(done.mix[b:], mix[b:])


def test_a_later_part_is_looked_for_where_the_build_says_it_is(two):
    """The recording holds two beats more before the second part than the file plays: the end of the first part is the wrong place to look."""
    mono, drums = two.mix.mean(axis=1), two.stems["drums"].mean(axis=1)
    cut, more = two.at(32), int(2 * 60 / 110 * RATE)
    source, hits = (np.concatenate((x[:cut], x[cut - more:cut], x[cut:])) for x in (mono, drums))
    given = {"grid": two.grid, "from_bar": 8, "natives": [110.0, 127.0], "about_s": two.grid.time_of(8), "placed": True}
    lost = plain.compare_song(mono, source, hits, **given)
    found = plain.compare_song(mono, source, hits, **given, later_s=[CHANGE_S + more / RATE])
    assert len(found.walk) == 72 and not (found.blind or found.gone or found.extra) and found.like > lost.like
    clock = [[0.0, 0.0], [CHANGE_S - 2, CHANGE_S - 2], [CHANGE_S, CHANGE_S + more / RATE], [CHANGE_S + 2, CHANGE_S + 2 + more / RATE]]
    assert tempo_grid.source_at(clock, CHANGE_S) == pytest.approx(CHANGE_S + more / RATE)
