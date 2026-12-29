"""Where the song lies in its recording comes from the build's own clock, and a way out with the voice off (DJAI-660). Made-up sound."""
from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest

pytest.importorskip("librosa")

from djai.lean import groove_deck, song_repair as fix  # noqa: E402
from djai.lean.groove_types import Edit, Song  # noqa: E402
from djai.lean.song_check import engine, plain, sheet  # noqa: E402
from djai.lean.tempo_grid import Anchor, TempoGrid  # noqa: E402
from made_songs import SONGS, make  # noqa: E402

RATE = 44100
BAR = 240 / 122


@pytest.fixture(scope="module")
def parts():
    return {k: v[:int(40 * BAR * RATE)] for k, v in make(SONGS["c09"]).items()}


def _song(parts, **report):
    return Song(parts["mix"], {k: v for k, v in parts.items() if k != "mix"}, 122.0, 0, 40, RATE, report)


def test_the_clock_of_the_build_is_read_between_and_beyond_its_bars():
    song = Song(np.zeros((9, 2)), {}, 120.0, 0, 3, RATE, {"source_map": [[1.0, 5.0], [3.0, 7.2], [5.0, 9.0]]})
    assert song.source_at(2.0) == pytest.approx(6.1) and song.source_at(0.0) == pytest.approx(3.9) and song.source_at(6.0) == pytest.approx(9.9)
    assert replace(song, report={}).source_at(1.0) is None


def test_the_check_takes_the_place_from_the_build_and_says_so_when_it_cannot(parts, monkeypatch):
    """As on a real song: the build counts two bars before the tracker's first beat."""
    asked = []
    good = plain.Kicks(9, (), (), (), (), (), (), (1.0, 1.0), 0.0, 1.0, ())

    def compare(*_, about_s, placed, **__):
        asked.append((about_s, placed))
        return good if placed else replace(good, like=0.69, extra=(12, 13), blind=(9, 10))
    monkeypatch.setattr(sheet.plain, "compare_song", compare)
    monkeypatch.setattr(sheet, "_added", lambda *_: [])
    monkeypatch.setattr(sheet, "_low_sixteenths", lambda *_: sheet.Line("the song", "low_sixteenths", sheet.OK, "", "x"))
    monkeypatch.setattr(sheet.plain, "decode", lambda *_, **__: np.zeros(9))
    monkeypatch.setattr(sheet.audio_io, "load", lambda *_: np.zeros((9, 2)))
    report = {"one_tempo": {"native_bpm": 120.0}, "entry_bar": 8, "origin": {"source": "a", "drums": None, "first_beat_s": 5.64}}
    grid = TempoGrid((Anchor(0, 0.0, 120.0),))
    [kicks, *_], _ = sheet._against_source({**report, "entry_source_s": 17.64}, "x", grid)
    assert asked == [(17.64, True)] and kicks.state == sheet.OK and "as the build noted it" in kicks.how
    [kicks, *_], _ = sheet._against_source(report, "x", grid)
    assert asked[1] == (pytest.approx(21.64), False) and kicks.state == sheet.UNSURE and "proves nothing" in kicks.says and "did not note" in kicks.how


def test_a_known_place_is_not_searched_for(parts):
    mono, drums = parts["mix"].mean(axis=1), parts["drums"].mean(axis=1)
    grid = TempoGrid((Anchor(0, 0.0, 122.0),))
    late = np.concatenate((np.zeros(int(3.3 * RATE), np.float32), mono))
    found = plain.compare_song(mono, late, np.concatenate((np.zeros(int(3.3 * RATE), np.float32), drums)), grid=grid, from_bar=8, natives=[122.0], about_s=3.3 + 8 * BAR, placed=True)
    assert max(abs(there - here - 3.3) for here, there, *_ in found.walk) < 0.02 and not (found.blind or found.gone or found.extra)


def _never_quiet_on_a_line(parts):
    """A voice sung over every bar line, with a short rest on every third beat."""
    beats = np.arange(len(parts["mix"])) / RATE / BAR * 4
    voice = 0.2 * np.random.default_rng(4).standard_normal((len(beats), 2)).astype(np.float32)
    voice[(beats % 4 >= 2.0) & (beats % 4 < 2.6)] = 0
    stems = {**{k: v for k, v in parts.items() if k not in ("mix", "vocals")}, "vocals": voice}
    return Song(sum(stems.values()), stems, 122.0, 0, 40, RATE, {})


def test_a_way_out_with_the_voice_off(parts, monkeypatch, tmp_path):
    song = _never_quiet_on_a_line(parts)
    edit = Edit(song.mix, 122.0, 0, song.at(8), 8, RATE)
    plain_deck = groove_deck.deck_of("t", song, edit, entry_bar=8)
    [_, out, _] = sheet._points({}, plain_deck)
    assert out.state == sheet.FAULT and "NO phrase line without a voice" in out.says and fix.VOICE_OFF in out.says
    monkeypatch.setattr(engine.groove_deck, "load", lambda _: plain_deck)
    assert engine._exits({"deck": "x"}) == [fix.VOICE_OFF]
    deck = groove_deck.deck_of("t", replace(song, report={"leave_voice_off": True}), edit, entry_bar=8)
    off = deck.info["exit"]["voice_off_s"]
    line = deck.bar_frames[deck.exit_bar]
    assert deck.exit_bar == plain_deck.exit_bar and deck.info["exit"]["voice_off_why"] is None and off == pytest.approx((deck.exit_bar - 0.5) * BAR, abs=0.02)
    a = int((off + fix.OFF_FADE_S) * RATE) + 2
    assert not deck.vocals[a:].any() and np.array_equal(deck.mix[:int(off * RATE)], plain_deck.mix[:int(off * RATE)])
    assert np.abs(deck.mix[a:line] - (song.mix - song.stems["vocals"])[a:line]).max() < 0.01
    [_, out, _] = sheet._points({}, deck)
    assert out.state == sheet.OK and "ordered the voice off" in out.says and "not in the MP3" in out.says


def test_a_voice_that_never_rests_is_not_cut():
    grid = TempoGrid((Anchor(0, 0.0, 120.0),))
    voice = 0.2 * np.random.default_rng(4).standard_normal(RATE * 60)
    assert fix.voice_off(voice, RATE, grid, 24) == (None, "the voice does not rest in the 8 bars before the line")
    voice[RATE * 20:] = 0
    assert fix.voice_off(voice, RATE, grid, 24)[1] == "nobody sings over the line"
