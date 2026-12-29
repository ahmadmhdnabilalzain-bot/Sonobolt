"""The booth's upgrades from the comparison with another DJ program (DJAI-560): one test a change, each fails without it.

Synthetic songs: these show what is written is played, not how any of it sounds.
"""
from __future__ import annotations

import json

import numpy as np
import pytest

pytest.importorskip("librosa")
sf = pytest.importorskip("soundfile")

from djai.lean import intro_loop, stretch  # noqa: E402

from djai.lean.booth import deck, engine, run, sheet  # noqa: E402
from test_lean_booth_controls import (BAR, MS, RATE, _burst, _db, _kick, _level, _noise,  # noqa: E402
                                      _render, _score, _tones)


@pytest.fixture(scope="module")
def songs():
    return {"01": _tones(), "02": _noise(), "03": _burst(), "kick": _kick()}


def _lag(got, want, reach=600):
    """Frames ``got`` is late against ``want`` (negative: early), by the best match."""
    a, b = got - got.mean(), want - want.mean()
    scores = [float(a[reach:-reach] @ np.roll(b, k)[reach:-reach]) for k in range(-reach, reach + 1)]
    return int(np.argmax(scores)) - reach


# --------------------------------------------------------------------------- 1: reverse on its place
@pytest.mark.parametrize("bpm", [120, 126])
def test_a_reversed_pass_sounds_where_it_is_written_not_early(songs, bpm):
    score = _score("02", bars=2, tempo=((1, bpm),), **{"from": 3, "reverse": True})
    out = _render(score, songs)[:, 0]
    song = songs["02"]
    backwards = song.read("mix", int(song.at(3)), int(song.at(5)))[::-1, 0]
    if bpm != 120:          # the drums run faster as on a record, so the whole pass is the same frames, resampled
        backwards = np.interp(np.linspace(0, len(backwards) - 1, len(out)), np.arange(len(backwards)), backwards)
    n = min(len(out), len(backwards)) - int(20 * MS)
    assert abs(_lag(out[int(10 * MS):n], backwards[int(10 * MS):n])) <= 3, _lag(out[int(10 * MS):n], backwards[int(10 * MS):n])


# --------------------------------------------------------------------------- 2: MP3 320 and 24-bit WAV
def test_the_run_writes_a_24_bit_wav_and_a_320_mp3_whose_peak_stays_under_the_ceiling(tmp_path):
    rng = np.random.default_rng(5)
    loud = np.clip(rng.standard_normal((4 * RATE, 2)) * 0.6, -0.89, 0.89).astype(np.float32)     # the worst case for MP3
    check = run.write_audio(loud, RATE, tmp_path)
    info = sf.info(str(tmp_path / "mix.wav"))
    assert info.subtype == "PCM_24" and info.frames == len(loud)
    assert sf.info(str(tmp_path / "mix.flac")).frames == len(loud)
    seconds = sf.info(str(tmp_path / "mix.mp3")).duration
    assert (tmp_path / "mix.mp3").stat().st_size * 8 / seconds == pytest.approx(320_000, rel=0.05)
    assert check.passed and check.value <= engine.CEILING_DBTP and "turned down" in check.why
    assert not list(tmp_path.glob("mp3_*"))


def _folder(root):
    """A song folder at 120 BPM, 12 bars, one section from bar 5 to bar 8 (counted from 0: 4 to 8)."""
    root.mkdir()
    audio = (0.2 * np.random.default_rng(1).standard_normal((24 * RATE, 2)) * 1000).astype(np.int16)
    for name in ("mix", "drums", "bass", "vocals", "other"):
        np.save(root / f"{name}.npy", audio)
    (root / "song.json").write_text(json.dumps({"no": "01", "bpm": 120.0, "beat0": 0, "bars": 12, "scale": 1 / 32767,
                                                "sections": [{"label": "hook", "start_bar": 4, "end_bar": 8, "level": None}]}))
    return root


def test_a_wrong_grid_is_put_right_in_one_step_and_the_opposite_step_puts_it_back(tmp_path):
    folder = _folder(tmp_path / "01")
    before = json.loads((folder / "song.json").read_text())
    later = deck.fix(folder, shift_beats=1)
    assert later["beat0"] == RATE // 2 and later["bars"] == 11
    assert len(json.loads((folder / "sheet.json").read_text())["sung"]) == 11
    assert deck.fix(folder, shift_beats=-1)["beat0"] == 0
    half = deck.fix(folder, tempo="half")
    assert half["bpm"] == 60 and half["bars"] == 6 and (half["sections"][0]["start_bar"], half["sections"][0]["end_bar"]) == (2, 4)
    back = deck.fix(folder, tempo="double")
    assert {k: back[k] for k in ("bpm", "beat0", "bars", "sections")} == {k: before[k] for k in ("bpm", "beat0", "bars", "sections")}
    assert deck.fix(folder, shift_beats=-1)["beat0"] == int(1.5 * RATE)          # before the start: the same line one bar on
    deck.main(["fix", str(folder), "--shift-beats", "1"])
    assert json.loads((folder / "song.json").read_text())["beat0"] == 2 * RATE
    for wrong in ({}, {"shift_beats": 0.5}, {"tempo": "triple"}):
        with pytest.raises(ValueError):
            deck.fix(folder, **wrong)


def test_a_filter_on_one_part_leaves_the_other_parts_as_they_were():
    songs = {"01": _tones()}
    plain = _render(_score(moves={"voice": [[1, 0]]}), songs)
    cut = _render(_score(moves={"voice.hp": [[1, 4000]]}), songs)
    a, b = BAR, 3 * BAR
    assert _db(_level(cut[a:b], 1000), _level(plain[a:b], 1000)) < -30          # the voice, under its own high pass
    for hz in (55, 5000):
        assert abs(_db(_level(cut[a:b], hz), _level(plain[a:b], hz))) < 0.5


def test_an_echo_on_one_part_repeats_only_that_part():
    songs = {"01": _tones()}
    dry = _render(_score(moves={"voice": [[1, 0]]}), songs)
    wet = _render(_score(moves={"voice.echo": [[1, 0]]}), songs)
    added = wet[BAR:3 * BAR] - dry[BAR:3 * BAR]
    assert _level(added, 1000) > 0.02
    assert max(_level(added, 55), _level(added, 5000)) < 0.002


@pytest.mark.parametrize("control", ["voice.level", "mix.hp", "voice.width"])
def test_a_control_one_part_does_not_have_is_refused_in_words(control):
    refused, _ = engine.sc.check(_score(moves={control: [[1, 0]]}), {"01": _tones()}, RATE)
    assert refused and "one part" in refused[0]


def test_echo_feedback_sets_how_long_the_echo_lasts():
    songs = {"03": _burst()}
    late = {}
    for fb in (0.2, 0.8):
        out = _render(_score("03", moves={"echo": [[1, 0]]}, echo_beats=1, echo_feedback=fb), songs)
        late[fb] = np.abs(out[int(1.9 * RATE):int(2.2 * RATE)]).max()           # the fourth repeat, four beats on
    assert late[0.8] > 8 * late[0.2] > 0


def test_resonance_lifts_what_is_at_the_cutoff():
    songs = {"01": _tones()}
    level = [_level(_render(_score(moves={"hp": [[1, 1000]]}, resonance=q), songs)[BAR:3 * BAR], 1000) for q in (0.8, 6)]
    assert _db(level[1], level[0]) > 8


def test_reverb_size_sets_how_long_the_tail_is():
    songs = {"03": _burst()}
    tail = [np.abs(_render(_score("03", moves={"reverb": [[1, 0]]}, reverb_size=size), songs)[2 * RATE:3 * RATE]).mean()
            for size in (0.1, 1.0)]
    assert tail[1] > 5 * tail[0]


@pytest.mark.parametrize("field, value", [("echo_feedback", 0.95), ("resonance", 40), ("reverb_size", -1)])
def test_an_effect_setting_out_of_range_is_refused_in_words(field, value):
    refused, _ = engine.sc.check(_score(**{field: value}), {"01": _tones()}, RATE)
    assert refused and f"{field} is from" in refused[0]


def test_the_sheet_says_which_key_move_makes_two_songs_go_together():
    assert sheet.shifted("8A", 1) == "3A" and sheet.shifted("8A", -1) == "1A"
    lines = sheet.key_matches({"01": "8A", "02": "3A", "03": "9A", "04": None})
    assert lines[0] == '01 (8A) with 02 (3A): play 02 with "key": -1 (8A)'
    assert lines[1] == "01 (8A) with 03 (9A): they go together as they are"
    assert len(lines) == 3


VOICE_ONLY = {p: [[1, -60]] for p in ("music", "beat")}


def _pitch(x):
    mono = x.mean(1)
    spectrum = np.abs(np.fft.rfft(mono * np.hanning(len(mono))))
    return np.argmax(spectrum) * RATE / len(mono)


@pytest.mark.parametrize("kind, half_way", [("brake", 500), ("spinback", 2000)])
def test_a_brake_or_spinback_takes_the_whole_deck_and_then_it_is_silent(kind, half_way):
    songs = {"01": _tones()}
    plain = _render(_score(moves=VOICE_ONLY), songs)
    score = _score(moves=VOICE_ONLY, **{kind: {"at": 5, "beats": 4}})
    out = _render(score, songs)
    start, length = 4 * BAR, BAR
    assert np.abs(out[:start - 500] - plain[:start - 500]).max() < 1e-4
    middle = out[start + length // 2 - 1000:start + length // 2 + 1000]
    assert abs(_pitch(middle) - half_way) < 0.08 * half_way
    assert np.abs(out[start + length + 100:]).max() < 1e-6
    part = engine.render(score, songs, 5, 6, limit=False).audio                     # a window alone sounds the same
    assert np.abs(part[500:length] - out[start + 500:start + length]).max() < 2e-3


@pytest.mark.parametrize("play, words", [
    ({"brake": {"at": 8.5, "beats": 4}}, "brake: at is from"),
    ({"spinback": {"at": 2, "beats": 8}}, "spinback: at is from mix bar 5"),
    ({"brake": {"at": 3, "beats": 40}}, "beats from"),
    ({"brake": {"at": 3}}, 'brake is {"at"'),
    ({"brake": {"at": 3, "beats": 1}, "spinback": {"at": 5, "beats": 1}}, "not both")])
def test_a_brake_that_cannot_be_played_is_refused_in_words(play, words):
    refused, _ = engine.sc.check(_score(**play), {"01": _tones()}, RATE)
    assert refused and words in refused[0]


def test_a_shot_from_a_song_is_hit_on_each_bar_it_is_written_on():
    songs = {"01": _tones(), "03": _burst()}
    score = _score(moves={p: [[1, -60]] for p in ("voice", "music", "beat")})
    score["shots"] = [{"song": "03", "part": "voice", "from": 1, "beats": 0.5, "at": [2, 4.5]}]
    out = _render(score, songs)
    loud = np.abs(out).max(1) > 0.05
    onsets = np.flatnonzero(loud[1:] & ~loud[:-1])
    starts = [onsets[0], onsets[onsets > onsets[0] + RATE][0]]
    assert all(abs(at - want) < 15 * MS for at, want in zip(starts, (BAR, 3.5 * BAR)))
    assert np.abs(out[2 * BAR:3 * BAR]).max() < 1e-6


@pytest.mark.parametrize("change, words", [({"part": "mc"}, "part is one of"), ({"beats": 64}, "beats from"),
                                           ({"from": 40}, "has bars"), ({"at": [99]}, "inside the mix")])
def test_a_shot_that_cannot_be_cut_is_refused_in_words(change, words):
    score = {**_score(), "shots": [{"song": "01", "part": "voice", "from": 1, "beats": 1, "at": [1], **change}]}
    refused, _ = engine.sc.check(score, {"01": _tones()}, RATE)
    assert refused and words in refused[0]


def test_polarity_turns_the_waveform_over():
    songs = {"01": _tones()}
    one, other = _render(_score(), songs), _render(_score(polarity=-1), songs)
    assert np.abs(one + other).max() < 1e-4 < np.abs(one).max()


def test_a_cut_takes_the_length_and_shape_written():
    songs = {"01": _tones()}
    quick = _render(_score(bars=4, moves=VOICE_ONLY), songs)
    level = {}
    for shape in ("linear", "equal_power"):
        out = _render(_score(bars=4, moves=VOICE_ONLY, fade_in_ms=4000, fade_out_ms=2000, fade_shape=shape), songs)
        half = slice(2 * RATE - 500, 2 * RATE + 500)                    # half way up the fade in
        level[shape] = _level(out[half], 1000) / _level(quick[half], 1000)
        assert np.abs(out[5 * RATE:5 * RATE + 500]).max() == pytest.approx(np.abs(quick[5 * RATE:5 * RATE + 500]).max(), rel=0.02)
        assert np.abs(out[-600:-500]).max() < 0.05 * np.abs(quick).max()
    assert level["linear"] == pytest.approx(0.5, abs=0.02) and level["equal_power"] == pytest.approx(0.707, abs=0.02)


@pytest.mark.parametrize("shape, half_way_db", [("linear", -15), ("slow", -7.5), ("fast", -22.5), ("hold", 0)])
def test_a_move_goes_the_way_its_shape_says(shape, half_way_db):
    songs = {"01": _tones()}
    plain = _render(_score(moves=VOICE_ONLY), songs)
    out = _render(_score(moves={**VOICE_ONLY, "level": [[3, 0, shape], [5, -30]]}), songs)
    half = slice(3 * BAR - 500, 3 * BAR + 500)
    assert _db(_level(out[half], 1000), _level(plain[half], 1000)) == pytest.approx(half_way_db, abs=0.5)
    assert _db(_level(out[5 * BAR:6 * BAR], 1000), _level(plain[5 * BAR:6 * BAR], 1000)) == pytest.approx(-30, abs=0.5)


@pytest.mark.parametrize("play, words", [({"polarity": 0}, "polarity is"), ({"fade_in_ms": 0}, "fade_in_ms is from"),
                                         ({"fade_shape": "round"}, "fade_shape is one of"),
                                         ({"moves": {"level": [[1, 0, "wavy"]]}}, "shape of a point")])
def test_a_shape_that_does_not_exist_is_refused_in_words(play, words):
    refused, _ = engine.sc.check(_score(**play), {"01": _tones()}, RATE)
    assert refused and words in refused[0]


def test_a_roll_repeats_its_slice_and_the_song_then_is_where_it_would_have_been():
    songs = {"02": _noise()}
    only = {"voice": [[1, -60]]}
    plain = _render(_score("02", moves=only), songs)
    out = _render(_score("02", moves=only, roll={"at": 3, "beats": 4, "slice": 1}), songs)
    beat, a, skip = BAR // 4, 2 * BAR, 400
    first = plain[a + skip:a + beat - skip]
    for k in range(4):
        assert np.abs(out[a + k * beat + skip:a + (k + 1) * beat - skip] - first).max() < 2e-3
    assert np.abs(out[a + beat + skip:a + 2 * beat - skip] - plain[a + beat + skip:a + 2 * beat - skip]).max() > 0.05
    assert np.abs(out[3 * BAR + skip:4 * BAR] - plain[3 * BAR + skip:4 * BAR]).max() < 2e-3


def test_a_gate_opens_and_shuts_as_written():
    songs = {"01": _tones()}
    out = _render(_score(moves=VOICE_ONLY, gate={"at": 3, "beats": 4, "every": 1, "open": 0.5}), songs)
    beat, a, skip = BAR // 4, 2 * BAR, 500
    for k in range(4):
        assert _level(out[a + k * beat + skip:a + k * beat + beat // 2 - skip], 1000) > 0.05
        assert np.abs(out[a + k * beat + beat // 2 + skip:a + (k + 1) * beat - skip]).max() < 1e-5
    assert np.abs(out[3 * BAR + skip:4 * BAR]).max() > 0.05


@pytest.mark.parametrize("play, words", [({"roll": {"at": 3, "beats": 4}}, "roll takes"),
                                         ({"roll": {"at": 3, "beats": 4, "slice": 0.01}}, "slice is from"),
                                         ({"gate": {"at": 8.75, "beats": 8, "every": 1, "open": 0.5}}, "inside the play"),
                                         ({"reverse": True, "roll": {"at": 3, "beats": 4, "slice": 1}}, "reversed play")])
def test_a_roll_or_gate_that_cannot_be_played_is_refused_in_words(play, words):
    refused, _ = engine.sc.check(_score(**play), {"01": _tones()}, RATE)
    assert refused and words in refused[0]


def test_trim_and_a_12_db_eq_boost_are_played_as_written():
    songs = {"01": _tones()}
    plain = _render(_score(moves=VOICE_ONLY), songs)[BAR:3 * BAR]
    trimmed = _render(_score(moves=VOICE_ONLY, trim_db=-9), songs)[BAR:3 * BAR]
    boosted = _render(_score(moves={**VOICE_ONLY, "mid": [[1, 12]]}), songs)[BAR:3 * BAR]
    assert _db(_level(trimmed, 1000), _level(plain, 1000)) == pytest.approx(-9, abs=0.3)
    assert _db(_level(boosted, 1000), _level(plain, 1000)) == pytest.approx(12, abs=0.5)


def test_the_eq_crossover_can_be_moved():
    songs = {"01": _tones()}
    kill = {**VOICE_ONLY, "mid": [[1, -60]]}
    usual = _level(_render(_score(moves=kill), songs)[BAR:3 * BAR], 1000)
    moved = _level(_render(_score(moves=kill, eq_hz=[150, 800]), songs)[BAR:3 * BAR], 1000)     # 1 kHz is now "high"
    assert usual < 0.005 and moved > 0.05


def test_a_loop_of_a_32nd_of_a_beat_and_a_shot_of_the_whole_song():
    songs = {"01": _tones()}
    assert not engine.sc.check(_score(loop=1 / 128), songs, RATE)[0]
    score = _score(moves={p: [[1, -60]] for p in ("voice", "music", "beat")})
    score["shots"] = [{"song": "01", "part": "mix", "from": 2, "beats": 2, "at": [3]}]
    out = _render(score, songs)[2 * BAR + 500:2 * BAR + BAR // 2 - 500]
    assert min(_level(out, hz) for hz in (55, 1000, 5000)) > 0.05


@pytest.mark.parametrize("play, words", [({"trim_db": 20}, "trim_db is"), ({"eq_hz": [20, 2500]}, "eq_hz is"),
                                         ({"moves": {"level": [[1, 12]]}}, "values from")])
def test_a_level_out_of_range_is_refused_in_words(play, words):
    refused, _ = engine.sc.check(_score(**play), {"01": _tones()}, RATE)
    assert refused and words in refused[0]


def test_a_ping_pong_echo_goes_left_then_right():
    songs = {"03": _burst()}
    out = _render(_score("03", moves={"echo": [[1, 0]]}, echo_beats=1, echo_pingpong=True), songs)
    loud = [np.abs(out[int((k * 0.5 - 0.05) * RATE):int((k * 0.5 + 0.15) * RATE)]).max(0) for k in (1, 2, 3)]
    assert loud[0][0] > 10 * loud[0][1] and loud[1][1] > 10 * loud[1][0] and loud[2][0] > 10 * loud[2][1]


def test_reverb_damping_dulls_the_tail():
    songs = {"03": _burst()}
    bright, dull = (_render(_score("03", moves={"reverb": [[1, 0]]}, reverb_damping=d), songs)[RATE // 2:2 * RATE]
                    for d in (0.0, 1.0))
    assert np.abs(dull).mean() < 0.85 * np.abs(bright).mean()          # 0.78 measured on a 1 kHz burst


def test_the_master_moves_and_compressor_act_on_the_whole_mix():
    songs = {"01": _tones()}
    plain = _render(_score(), songs)
    cut = _render({**_score(), "master": {"moves": {"level": [[1, -6]], "hp": [[1, 3000]]}}}, songs)
    part = slice(2 * BAR, 3 * BAR)
    assert _db(_level(cut[part], 5000), _level(plain[part], 5000)) == pytest.approx(-6, abs=0.3)
    assert _db(_level(cut[part], 55), _level(plain[part], 55)) < -40
    held = _render({**_score(), "master": {"compressor": {"threshold_db": -30, "ratio": 8}}}, songs)
    assert np.abs(held[part]).max() < 0.6 * np.abs(plain[part]).max()


@pytest.mark.parametrize("master, words", [({"compressor": {"ratio": 40}}, "compressor ratio is from"),
                                           ({"moves": {"drums": [[1, 0]]}}, "moves are"), ({"gain": 1}, "takes compressor")])
def test_a_master_setting_that_does_not_exist_is_refused_in_words(master, words):
    refused, _ = engine.sc.check({**_score(), "master": master}, {"01": _tones()}, RATE)
    assert refused and words in refused[0]


@pytest.mark.parametrize("kind", ["flanger", "phaser", "autopan", "bitcrusher", "distortion"])
def test_a_colour_effect_acts_only_where_it_is_written(kind):
    songs = {"01": _tones()}
    plain = _render(_score(), songs)
    out = _render(_score(colour=[{"kind": kind, "at": 3, "beats": 8, "amount": 0.8}]), songs)
    assert np.abs(out[:2 * BAR - 100] - plain[:2 * BAR - 100]).max() < 1e-4
    assert np.abs(out[4 * BAR + 400:] - plain[4 * BAR + 400:]).max() < 2e-2
    assert np.abs(out[2 * BAR + 1000:4 * BAR - 1000] - plain[2 * BAR + 1000:4 * BAR - 1000]).max() > 0.02
    part = engine.render(_score(colour=[{"kind": kind, "at": 3, "beats": 8, "amount": 0.8}]), songs, 3, 5, limit=False).audio
    assert np.abs(part[RATE:3 * RATE] - out[2 * BAR + RATE:2 * BAR + 3 * RATE]).max() < 2e-2


def test_width_closes_a_wide_sound_to_mono_and_autopan_moves_it_from_side_to_side():
    songs = {"02": _noise()}
    songs["02"].audio["mix"][:, 1] *= -1
    for part in ("drums", "other", "instrumental", "beat_bass"):
        songs["02"].audio[part] = songs["02"].audio[part] * np.array([1.0, -1.0], np.float32)
    part = slice(2 * BAR + 500, 3 * BAR - 500)
    wide = _render(_score("02"), songs)[part]
    mono = _render(_score("02", colour=[{"kind": "width", "at": 3, "beats": 8, "amount": 0}]), songs)[part]
    assert np.abs(wide).max() > 0.05 and np.abs(mono).max() < 1e-3
    pan = _render(_score("02", colour=[{"kind": "autopan", "at": 3, "beats": 8, "amount": 1, "every": 4}]), songs)
    quarter = BAR // 4
    loud = [np.abs(pan[2 * BAR + k * quarter:2 * BAR + k * quarter + 2000]).mean(0) for k in (1, 3)]
    assert loud[0][0] < 0.2 * loud[0][1] and loud[1][1] < 0.2 * loud[1][0]


@pytest.mark.parametrize("item, words", [({"kind": "chorus", "at": 1, "beats": 4, "amount": 1}, "kind is one of"),
                                         ({"kind": "flanger", "at": 1, "beats": 4, "amount": 3}, "amount is"),
                                         ({"kind": "width", "at": 1, "beats": 4, "amount": 1, "every": 2}, "width takes"),
                                         ({"kind": "phaser", "at": 8.5, "beats": 8, "amount": 1}, "inside the play")])
def test_a_colour_effect_that_cannot_be_played_is_refused_in_words(item, words):
    refused, _ = engine.sc.check(_score(colour=[item]), {"01": _tones()}, RATE)
    assert refused and words in refused[0]


def test_wide_lifts_the_key_and_tempo_limits_and_says_so():
    songs = {"01": _tones(bars=24)}
    far = _score(tempo=((1, 150),), key=7)
    assert engine.sc.check(far, songs, RATE)[0]
    refused, said = engine.sc.check(_score(tempo=((1, 150),), key=7, wide=True), songs, RATE)
    assert not refused and any("key move of 7" in s for s in said) and any("times its speed" in s for s in said)
    voice = _render(_score(bars=4, key=7, wide=True, moves=VOICE_ONLY), songs)
    assert _pitch(voice[BAR:2 * BAR]) == pytest.approx(1000 * 2 ** (7 / 12), rel=0.01)


def test_the_run_writes_a_cue_sheet_by_song_number_and_a_flac():
    score = {"bars": 8, "tempo": [[1, 120]], "plays": [{"id": "b", "song": "02", "at": 5}, {"id": "a", "song": "01", "at": 1}]}
    cue = run.cue_sheet(score, RATE)
    assert cue.index('"song 01"') < cue.index('"song 02"') and "INDEX 01 00:08:00" in cue


def test_the_sheet_shows_each_sections_own_key():
    m = {"no": "01", "bpm": 120, "bars": 8, "key": {"key": "A minor", "camelot": "8A"}, "steps": {p: [1] * 8 for p in
         ("drums", "bass", "melody", "voice")}, "sung": ["...."] * 8, "chords": ["Am"] * 8, "loud_db": [-12] * 8}
    text = sheet.text(m, [{"label": "hook", "start_bar": 0, "end_bar": 8, "camelot": "9A"}])
    assert "hook 1-8 (9A)" in text


def test_the_mix_starts_and_ends_at_silence_and_bar_1_stays_on_time():
    songs = {"01": _tones()}
    score = _score(bars=4, **{"from": 3}, moves=VOICE_ONLY)
    steady = songs["01"].audio["instrumental"] + 0.4                                    # the voice file: full minus instrumental
    songs["01"].audio["mix"] = steady.astype(np.float32)                                # a cut here is as hard as one can be
    out = _render(score, songs)
    n = int(engine.EDGE_S * RATE)
    assert np.abs(out[0]).max() == 0 and np.abs(out[-1]).max() == 0
    assert np.abs(np.diff(out[:2 * n, 0])).max() < 0.01 and np.abs(np.diff(out[-2 * n:, 0])).max() < 0.01
    assert out[n, 0] == pytest.approx(out[BAR, 0], rel=0.01)                          # full level 4 ms in, not later


def _cents(x, hz):
    mono = x.mean(1)
    n = 1 << 20
    spectrum = np.abs(np.fft.rfft(mono * np.hanning(len(mono)), n))
    k = int(np.argmax(spectrum))
    a, b, c = np.log(spectrum[k - 1:k + 2] + 1e-20)
    return 1200 * np.log2((k + 0.5 * (a - c) / (a - 2 * b + c)) * RATE / n / hz)


@pytest.mark.parametrize("hz", [41.2, 55.0, 82.4, 110.0])
@pytest.mark.parametrize("bpm, key", [(112.8, 0), (127.2, 0), (120, 2), (120, -2)])        # 6 % slower, faster, key up, down
def test_a_bass_note_keeps_its_pitch_when_stretched_or_moved_in_key(hz, bpm, key):
    songs = {"01": _tones(bars=10)}
    t = np.arange(len(songs["01"].audio["bass"])) / RATE
    note = sum(a * np.sin(2 * np.pi * hz * k * t) for k, a in ((1, 0.2), (2, 0.08), (3, 0.04)))      # with overtones, as a bass
    songs["01"].audio["beat_bass"] = songs["01"].audio["instrumental"] = np.repeat(note[:, None], 2, 1).astype(np.float32)
    only = {p: [[1, -60]] for p in ("voice", "music")}
    out = _render(_score(tempo=((1, bpm),), moves=only, key=key), songs)
    assert abs(_cents(out[RATE:-RATE], hz * 2 ** (key / 12))) < 5


def test_without_rubber_band_3_a_bass_stretch_is_refused_in_words(monkeypatch):
    monkeypatch.setattr(engine.sc, "has_r3_cli", lambda: False)
    refused, _ = engine.sc.check(_score(key=2), {"01": _tones()}, RATE)
    assert refused and "Rubber Band 3" in refused[0]
    assert not engine.sc.check(_score(), {"01": _tones()}, RATE)[0]


def test_a_long_fade_runs_on_through_the_loops_of_a_play():
    songs = {"01": _tones()}
    plain = _render(_score(bars=4, moves=VOICE_ONLY, loop=0.5), songs)
    out = _render(_score(bars=4, moves=VOICE_ONLY, loop=0.5, fade_in_ms=4000, fade_out_ms=4000), songs)
    for at, part in ((2.5, 0.625), (5.5, 0.625)):
        here = slice(int(at * RATE) - 500, int(at * RATE) + 500)
        assert _level(out[here], 1000) / _level(plain[here], 1000) == pytest.approx(part, abs=0.02)


def test_a_brake_in_a_looped_play_takes_over_without_a_bump():
    songs = {"01": _tones()}
    plain = _render(_score(moves=VOICE_ONLY, loop=1), songs)
    out = _render(_score(moves=VOICE_ONLY, loop=1, brake={"at": 5.5, "beats": 2}), songs)
    halt = int(4.5 * BAR)
    n = int(engine.EDGE_S * RATE)
    assert np.abs(out[halt - n:halt] - plain[halt - n:halt]).max() < 0.02 * np.abs(plain).max()


@pytest.mark.parametrize("beats", [0, 0.01, 16])
def test_an_echo_spacing_out_of_range_is_refused_in_words(beats):
    refused, _ = engine.sc.check(_score(echo_beats=beats), {"01": _tones()}, RATE)
    assert refused and "echo_beats is from" in refused[0]


def test_a_colour_sweep_stays_on_the_beat_while_the_tempo_moves():
    songs = {"01": _tones(bars=12)}
    score = _score(tempo=((1, 112), (9, 128)), colour=[{"kind": "autopan", "at": 1, "beats": 32, "amount": 1, "every": 4}])
    out = _render(score, songs)
    tempo = engine.sc.tempo_map(score, RATE)
    for bar in range(1, 9):                                                  # one beat into each bar: all on the right
        at = engine.sc.frame(tempo, bar + 0.25)
        left, right = np.abs(out[at - 600:at + 600]).mean(0)
        assert left < 0.05 * right, bar


def test_a_spinback_takes_the_speed_written():
    songs = {"01": _tones()}
    out = _render(_score(moves=VOICE_ONLY, spinback={"at": 5, "beats": 4, "speed": 2}), songs)
    middle = out[4 * BAR + BAR // 2 - 1000:4 * BAR + BAR // 2 + 1000]
    assert abs(_pitch(middle) - 1000) < 80                          # half way down from twice the speed


def test_a_spin_up_starts_from_standstill_and_lands_on_the_grid():
    songs = {"02": _noise()}
    only = {"voice": [[1, -60]]}
    plain = _render(_score("02", moves=only), songs)
    out = _render(_score("02", moves=only, spinup={"beats": 4}), songs)
    assert np.abs(out[:200]).max() < 0.01
    assert np.abs(out[BAR + 500:2 * BAR] - plain[BAR + 500:2 * BAR]).max() < 2e-3
    tone = _render(_score(moves=VOICE_ONLY, spinup={"beats": 4}), {"01": _tones()})
    assert abs(_pitch(tone[BAR // 2 - 1000:BAR // 2 + 1000]) - 500) < 60


def test_a_colour_effect_comes_in_over_time_and_can_sit_on_one_part():
    songs = {"01": _tones()}
    plain = _render(_score(), songs)
    item = {"kind": "distortion", "at": 1, "beats": 32, "amount": 1, "mix": [[1, 0], [9, 1]]}
    out = _render(_score(colour=[item]), songs)
    change = [np.abs(out[k * BAR:k * BAR + RATE] - plain[k * BAR:k * BAR + RATE]).mean() for k in (1, 6)]
    assert change[1] > 3 * change[0]
    own = _render(_score(colour=[{"kind": "bitcrusher", "at": 1, "beats": 32, "amount": 1, "part": "voice"}]), songs)
    part = slice(2 * BAR, 3 * BAR)
    assert abs(_db(_level(own[part], 55), _level(plain[part], 55))) < 0.3
    assert np.abs(own[part] - plain[part]).max() > 0.02


def test_one_deck_takes_a_compressor_and_the_whole_mix_an_echo_a_reverb_and_colour():
    songs = {"01": _tones(), "03": _burst()}
    plain = _render(_score(), songs)
    held = _render(_score(compressor={"threshold_db": -30, "ratio": 8}), songs)
    assert np.abs(held[2 * BAR:3 * BAR]).max() < 0.6 * np.abs(plain[2 * BAR:3 * BAR]).max()
    echo = _render({**_score("03"), "master": {"moves": {"echo": [[1, 0]]}, "echo_beats": 1}}, songs)
    assert np.abs(echo[int(0.5 * RATE):int(0.6 * RATE)]).max() > 0.2          # a beat on, the burst again
    room = _render({**_score("03"), "master": {"moves": {"reverb": [[1, 0]]}}}, songs)
    assert np.abs(room[RATE:2 * RATE]).max() > 1e-3
    mono = _render({**_score(), "master": {"colour": [{"kind": "distortion", "at": 1, "beats": 32, "amount": 1}]}}, songs)
    assert np.abs(mono[2 * BAR:3 * BAR] - plain[2 * BAR:3 * BAR]).max() > 0.05


@pytest.mark.parametrize("play, words", [({"spinup": {"beats": 40}}, "spinup: beats"),
                                         ({"spinback": {"at": 5, "beats": 2, "speed": 20}}, "speed from"),
                                         ({"compressor": {"ratio": 90}}, "ratio is from"),
                                         ({"colour": [{"kind": "width", "at": 1, "beats": 4, "amount": 1, "part": "mc"}]}, "part is"),
                                         ({"colour": [{"kind": "width", "at": 1, "beats": 4, "amount": 1, "mix": [[1, 3]]}]}, "mix is")])
def test_the_newest_settings_are_refused_in_words_when_wrong(play, words):
    refused, _ = engine.sc.check(_score(**play), {"01": _tones()}, RATE)
    assert refused and words in refused[0]


def test_bar_1_moves_by_milliseconds_too(tmp_path):
    folder = _folder(tmp_path / "01")
    assert deck.fix(folder, shift_ms=20)["beat0"] == int(0.020 * RATE)
    assert deck.fix(folder, shift_ms=-20)["beat0"] == 0


@pytest.mark.parametrize("tempo", [0.94, 1.06])
def test_a_quiet_bass_keeps_its_pitch_as_a_loud_one_does(tempo):
    t = np.arange(8 * RATE) / RATE
    quiet = np.repeat((0.0003 * np.sin(2 * np.pi * 82.4 * t))[:, None], 2, 1).astype(np.float32)
    out = stretch.rubberband_r3(quiet, tempo, RATE)
    assert abs(_cents(out[RATE:-RATE], 82.4)) < 5
    assert np.abs(out[RATE:-RATE]).max() == pytest.approx(0.0003, rel=0.1)
    assert not stretch.rubberband_r3(np.zeros_like(quiet), tempo, RATE).any()


def _low(hz=55.0, seconds=14):
    t = np.arange(seconds * RATE) / RATE
    note = sum(a * np.sin(2 * np.pi * hz * k * t) for k, a in ((1, 0.2), (2, 0.08), (3, 0.04)))
    return np.repeat(note[:, None], 2, 1).astype(np.float32)


def test_each_part_is_played_one_way_everywhere():
    assert stretch.part_lock("drums") is None and stretch.part_lock("bass").r3
    assert stretch.part_lock("voice") == stretch.part_lock("vocals") and "crisp" in stretch.part_lock("melody", 1.1).options


def test_an_intros_bass_layer_keeps_its_pitch():
    bass = _low()
    bass *= np.minimum(((np.arange(len(bass)) - RATE) % (2 * RATE)) / (0.005 * RATE), 1.0)[:, None].astype(np.float32)   # a new note a bar
    looped = intro_loop.stretch_window(bass, RATE, 1.0, 9.0, 8.0 / 4 / 1.06, part="bass")         # 6 % faster
    assert looped["status"] == "ok" and abs(_cents(looped["src"][RATE:-RATE], 55.0)) < 5
    retimed = intro_loop.retime_window(bass, RATE, [0.5, 2.5, 4.5, 6.5, 8.5, 10.5, 12.5], 2.0 / 1.06, part="bass")
    assert retimed["status"] == "ok" and abs(_cents(retimed["src"][3 * RATE:6 * RATE], 55.0)) < 8


def test_an_intros_blend_of_drums_and_bass_keeps_the_bass_pitch():
    bass = _low()
    drums = np.zeros_like(bass)
    hit = np.arange(int(0.05 * RATE)) / RATE
    for k in range(13):
        drums[k * RATE:k * RATE + len(hit)] += (0.5 * np.sin(2 * np.pi * 2000 * hit) * np.exp(-hit / 0.01))[:, None].astype(np.float32)
    looped = intro_loop.stretch_window(drums, RATE, 1.0, 9.0, 8.0 / 4 / 1.06, bass=bass)
    assert looped["status"] == "ok" and abs(_cents(looped["src"][RATE:-RATE], 55.0)) < 5
    edges = [0.5, 2.5, 4.5, 6.5, 8.5, 10.5, 12.5]
    retimed = intro_loop.retime_window(drums, RATE, edges, 2.0 / 1.06, bass=bass)
    assert retimed["status"] == "ok" and abs(_cents(retimed["src"][3 * RATE:6 * RATE], 55.0)) < 8
    same = intro_loop.stretch_window(drums, RATE, 1.0, 9.0, 2.0, bass=bass)
    assert np.allclose(same["src"], drums + bass)                                  # nothing to stretch: the plain blend
