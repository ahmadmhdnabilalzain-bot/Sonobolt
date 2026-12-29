"""The check of a booth score: a clean render of two synthetic songs passes, and faults written into the SCORE are caught."""
from __future__ import annotations

import pytest

pytest.importorskip("scipy")

from test_lean_booth import _song  # noqa: E402

from djai.lean.booth import check_score, engine  # noqa: E402

A = {"id": "a", "song": "01", "from": 1, "at": 1, "bars": 8,
     "moves": {"low": [[7, 0], [7, -60]], "voice": [[4, 0], [5, -60]]}}              # the voice fades; a jump would cut it
B = {"id": "b", "song": "02", "from": 1, "at": 5, "bars": 8,
     "moves": {"low": [[5, -60], [7, -60], [7, 0]], "voice": [[5, -60], [8, -60], [9, 0]]}}


@pytest.fixture(scope="module")
def songs():
    made = {"01": _song(bars=16), "02": _song("02", 126.0, bars=16, tone=440.0)}
    for song in made.values():                 # one test tone each cannot tell a tuning: both are said to stand at A = 440
        song.__dict__["mode"] = {"kind": "major or minor", "tuning_cents": 0, "stands": 1.0, "notes": [0, 400, 700]}
    return made


def _run(songs, cache, a=None, b=None, **score):
    made = {"bars": 12, "tempo": [[1, 122]], "plays": [{**A, **(a or {})}, {**B, **(b or {})}], **score}
    rendered = engine.render(made, songs, cache=cache)
    return made, rendered, {c.name: c for c in check_score.check_score(made, songs, rendered, cache=cache)}


@pytest.fixture(scope="module")
def cache(tmp_path_factory):
    return tmp_path_factory.mktemp("cache")


def test_the_clean_score_passes_every_check(songs, cache):
    score, rendered, found = _run(songs, cache)
    assert [(c.name, c.why) for c in found.values() if not (c.passed and c.judged)] == []
    plan, channels = check_score.plan_of(score, songs, rendered)
    assert sorted(channels) == ["1", "2"] and plan["joins"] == [{"from_bar": 5, "to_bar": 9}]


@pytest.mark.parametrize("a, b, name", [
    (None, {"moves": {"voice": [[5, -60], [9, -60], [9, 0]]}}, "two_basses"),
    ({"moves": {"low": [[7, 0], [7, -60]]}}, {"moves": {"low": [[5, -60], [7, -60], [7, 0]]}}, "two_voices"),
    (None, {"from": 1.0625}, "bar_phase")])
def test_a_fault_written_into_the_score_is_caught(songs, cache, a, b, name):
    got = _run(songs, cache, a, b)[2][name]
    assert got.judged and not got.passed


def test_a_play_that_never_sounds_with_another_shares_its_channel(songs, cache):
    score, rendered, _ = _run(songs, cache)
    third = {"id": "c", "song": "01", "from": 1, "at": 14, "bars": 4}
    plan, _ = check_score.plan_of({**score, "plays": [*score["plays"], third]}, songs, rendered)
    assert plan["decks"][2]["channel"] == "1"


def _spoiled(songs, cache, spoil):
    made = {"bars": 12, "tempo": [[1, 122]], "plays": [A, B]}
    rendered = engine.render(made, songs, cache=cache)
    spoil(rendered.audio, rendered.frames)
    return {c.name: c for c in check_score.check_score(made, songs, rendered, cache=cache)}


def _click(x, frames):
    x[frames[8] + 30] = 0.9


def _peak(x, frames):
    x[frames[2] + 100:frames[2] + 104] = 1.0


@pytest.mark.parametrize("spoil, name", [(_click, "click"), (_peak, "true_peak")])
def test_a_fault_put_into_the_rendered_audio_is_caught(songs, cache, spoil, name):
    got = _spoiled(songs, cache, spoil)[name]
    assert got.judged and not got.passed


@pytest.mark.parametrize("a, b, score, name", [
    (None, {"from": 1.03125}, {}, "flam"),
    (None, {"key": 1}, {}, "key_clash"),
    ({"moves": {**A["moves"], "level": [[3, 0], [3, -12], [4, -12], [4, 0]]}}, None, {}, "level_jump"),
    (None, {"moves": {**B["moves"], "level": [[5, -9]]}}, {}, "song_level"),
    ({"moves": {**A["moves"], "level": [[3, 0], [3, -60], [3.5, -60], [3.5, 0]]}}, None, {}, "hole"),
    ({"moves": {"low": [[7, 0], [7, -60]]}}, None, {}, "word_cut"),
    (None, None, {"tempo": [[1, 122]], "shift": 0.03}, "grid")])
def test_one_fault_a_check_written_into_the_score(songs, cache, a, b, score, name):
    shift = score.pop("shift", None)
    if shift is None:
        got = _run(songs, cache, a, b, **score)[2][name]
    else:                                        # the engine is told one place and the plan another: hits are misplaced
        made = {"bars": 12, "tempo": [[1, 122]], "plays": [A, B]}
        rendered = engine.render(made, songs, cache=cache)
        rendered.result.audio[:] = __import__("numpy").roll(rendered.result.audio, int(shift * 44100), axis=0)
        got = {c.name: c for c in check_score.check_score(made, songs, rendered, cache=cache)}[name]
    assert got.judged and not got.passed, got.why


def test_a_songs_own_break_is_not_the_mixs_fault(cache):
    quiet = _song(bars=16)
    for part in quiet.audio:                                              # the song itself falls away for a bar
        a, b = int(quiet.at(3)), int(quiet.at(4))
        quiet.audio[part][a:b] *= 0.02
    score = {"bars": 8, "tempo": [[1, 120]], "plays": [{"id": "a", "song": "01", "from": 1, "at": 1, "bars": 8}]}
    songs = {"01": quiet}
    rendered = engine.render(score, songs, cache=cache)
    found = {c.name: c for c in check_score.check_score(score, songs, rendered, cache=cache)}
    assert found["level_jump"].passed and found["hole"].passed and found["grid"].passed, [found[n].why for n in ("level_jump", "hole", "grid")]


def test_a_play_that_enters_in_the_middle_of_singing_is_a_cut_word(songs, cache):
    late = {"id": "a", "song": "01", "from": 3, "at": 3, "bars": 4}
    for moves, cut in (({}, True), ({"voice": [[3, -60]]}, False)):
        score = {"bars": 8, "tempo": [[1, 120]], "plays": [{**late, "moves": moves}]}
        rendered = engine.render(score, songs, cache=cache)
        got = {c.name: c for c in check_score.check_score(score, songs, rendered, cache=cache)}["word_cut"]
        assert got.judged and got.passed is not cut, got.why


def test_two_plays_that_carry_one_record_on_cut_nothing(songs, cache):
    score = {"bars": 8, "tempo": [[1, 120]], "plays": [{"id": "a", "song": "01", "from": 1, "at": 1, "bars": 4},
                                                       {"id": "b", "song": "01", "from": 5, "at": 5, "bars": 4}]}
    frames = [int(k * 2 * 44100) for k in range(9)]
    cut, _ = check_score.cut_words(score, songs, frames, frames[-1], {"1": score["plays"]})
    assert [f for _, f in cut if 0 < f < frames[-1]] == []


def test_a_gate_a_brake_and_a_shot_are_not_faults_of_the_mix(songs, cache):
    one = {"id": "a", "song": "01", "from": 1, "at": 1, "bars": 8, "gate": {"at": 3, "beats": 8, "every": 1, "open": 0.25},
           "brake": {"at": 8, "beats": 4}}
    score = {"bars": 10, "tempo": [[1, 120]], "plays": [one], "stops": [[8.5, 9]],
             "shots": [{"song": "01", "part": "beat", "from": 1, "beats": 8, "at": [9]}]}
    rendered = engine.render(score, songs, cache=cache)
    plan, _ = check_score.plan_of(score, songs, rendered)
    own, hits = check_score.own_and_hits(score, songs, plan["bars"], len(rendered.audio))
    assert plan["chops"] == [[3, 5.0]] and own[plan["bars"][8]:plan["bars"][9]].any()
    assert not [h for h in hits[0] if plan["bars"][2] <= h < plan["bars"][4] or h >= plan["bars"][7]]
    found = {c.name: c for c in check_score.check_score(score, songs, rendered, cache=cache)}
    assert found["hole"].passed, found["hole"].why


MUTE = {"voice": [[4, 0], [4, -60]]}                     # 6.0 s into the song at 120 BPM


def _resting(song):
    """``song`` with its voice silent for 0.2 s around 6.0 s."""
    audio = {k: v.copy() for k, v in song.audio.items()}
    a, b = int(5.9 * song.rate), int(6.1 * song.rate)
    audio["mix"][a:b] -= audio["vocals"][a:b]
    audio["vocals"][a:b] = 0
    return type(song)(song.no, song.bpm, song.beat0, song.bars, audio)


@pytest.mark.parametrize("words, lines, inside, between", [
    ([(5.8, 6.3)], [(5.0, 6.6)], 1, 0),                                   # the word times put it inside a word
    ([(5.0, 5.9), (6.1, 6.6)], [(5.0, 6.6)], 0, 1),                       # between two words of one line
    ([(4.0, 5.0), (7.0, 7.5)], [(4.0, 5.0), (7.0, 7.5)], 0, 0)])          # between lines
def test_the_word_times_say_whether_a_mute_cuts_a_word_or_a_line(songs, words, lines, inside, between):
    one = {"id": "a", "song": "01", "from": 1, "at": 1, "bars": 8, "moves": MUTE}
    score, frames = {"bars": 8, "tempo": [[1, 120]], "plays": [one]}, [int(k * 2 * 44100) for k in range(9)]
    known = {"01": {"words": words, "lines": lines}}
    cut, line = check_score.cut_words(score, {"01": _resting(songs["01"])}, frames, frames[-1], {"1": [one]}, known)
    assert (len([f for _, f in cut if 0 < f < frames[-1]]), len(line)) == (inside, between)


def test_a_line_cut_is_reported_as_a_note_and_no_fault(songs):
    one = {"id": "a", "song": "01", "from": 1, "at": 1, "bars": 8, "moves": MUTE}
    score, quiet = {"bars": 8, "tempo": [[1, 120]], "plays": [one]}, {"01": _resting(songs["01"])}
    known = {"01": {"words": [(5.0, 5.9), (6.1, 6.6)], "lines": [(5.0, 6.6)]}}
    found = check_score.check_score(score, quiet, engine.render(score, quiet), words=known)
    note = next(c for c in found if c.name == "line_cut")
    assert note.advisory and not note.passed and note.at_s == pytest.approx(6.0, abs=0.02)
    assert next(c for c in found if c.name == "word_cut").passed


def test_a_fade_over_a_bar_and_a_meant_chop_are_not_cut_words(songs, cache):
    inside = {"words": [(5.8, 6.3)], "lines": []}
    songs = {"01": _resting(songs["01"])}                        # only the word times say there is a word
    frames = [int(k * 2 * 44100) for k in range(9)]
    for play, count in (({"moves": MUTE}, 1), ({"moves": {"voice": [[3.5, 0], [4.5, -60]]}}, 0),
                        ({"moves": MUTE, "gate": {"at": 3.75, "beats": 2, "every": 0.5, "open": 0.5}}, 0)):
        one = {"id": "a", "song": "01", "from": 1, "at": 1, "bars": 8, **play}
        score = {"bars": 8, "tempo": [[1, 120]], "plays": [one]}
        cut, _ = check_score.cut_words(score, songs, frames, frames[-1], {"1": [one]}, {"01": inside})
        assert len([f for _, f in cut if 0 < f < frames[-1]]) == count, play


def test_a_nudged_play_is_laid_where_the_hand_puts_it(songs):
    frames = [int(k * 2 * 44100) for k in range(9)]
    play = {"id": "a", "song": "01", "from": 1, "at": 3, "bars": 4}
    lo, where = check_score.laid(play, songs["01"], frames, frames[-1])
    later, same = check_score.laid({**play, "nudge_ms": 40}, songs["01"], frames, frames[-1])
    assert later - lo == 1764 and where[0] == same[0]
    start, cut = check_score.laid({**play, "at": 1, "nudge_ms": -40}, songs["01"], frames, frames[-1])
    assert start == 0 and cut[0] == 1764
