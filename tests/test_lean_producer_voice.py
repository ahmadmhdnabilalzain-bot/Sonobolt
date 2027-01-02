"""The song's own sound in a remix (``producer.voice``), on made signals; nothing here says how it sounds."""
from __future__ import annotations

import numpy as np
import pytest

from djai.lean.booth.song import DeckSong
from djai.lean.producer import voice

R = 44100
needs_rubberband = pytest.mark.skipif(not __import__("shutil").which("rubberband"), reason="the rubberband tool is not here")


def tone(seconds: float, hz: float = 220.0, level: float = 0.2) -> np.ndarray:
    """A sung note: harmonics with a short attack and release."""
    t = np.arange(int(seconds * R)) / R
    x = sum(np.sin(2 * np.pi * hz * k * t) / k for k in range(1, 9))
    x *= level * np.clip(t / 0.01, 0, 1) * np.clip((seconds - t) / 0.03, 0, 1)
    return np.repeat(x[:, None], 2, axis=1).astype(np.float32)


def song(bpm: float = 100.0, bars: int = 8, notes: tuple = (), words: list | None = None, folder=None) -> DeckSong:
    """A song whose voice sings at ``(bar, beat, beats, hz)``; bars and beats from 1."""
    beat = 60.0 * R / bpm
    voiced = np.zeros((int(bars * 4 * beat), 2), np.float32)
    for bar, at, beats, hz in notes:
        a = int(((bar - 1) * 4 + at - 1) * beat)
        y = tone(beats * 60.0 / bpm, hz)
        voiced[a:a + len(y)] += y[:len(voiced) - a]
    nothing = np.zeros_like(voiced)
    audio = {"mix": voiced, "instrumental": nothing, "beat_bass": nothing, "vocals": voiced, "drums": nothing, "bass": nothing, "other": nothing}
    return DeckSong("t", bpm, 0, bars, audio, folder=folder)


def onsets(x: np.ndarray, level: float = 0.04) -> list[float]:
    """Seconds where sound begins after at least 60 ms below ``level``."""
    loud = np.abs(x).max(axis=1) > level
    at = np.flatnonzero(loud)
    if not len(at):
        return []
    return [float(at[0] / R)] + [float(b / R) for a, b in zip(at[:-1], at[1:]) if b - a > 0.06 * R]


@needs_rubberband
@pytest.mark.parametrize("bpm, stretch", [(122.0, 1), (101.7, 1), (130.0, 2), (100.0, 0.5)])
def test_a_take_has_the_exact_length_and_its_notes_land_on_the_grid(bpm, stretch):
    s = song(bpm=96.0, notes=[(1, 1, 0.8, 220), (1, 3, 0.8, 247), (2, 2, 0.8, 262)])
    y = voice.take(s, "voice", 1, 3, bpm, stretch)
    assert y.shape == (int(round(2 * stretch * 4 * 60 * R / bpm)), 2) and y.dtype == np.float32
    beat = 60.0 / bpm * stretch
    got = onsets(y)
    assert len(got) == 3
    assert np.allclose(got, [0, 2 * beat, 5 * beat], atol=0.025)


def test_a_take_refuses_what_it_cannot_make():
    s = song(notes=[(1, 1, 1, 220)])
    with pytest.raises(ValueError):
        voice.take(s, "voice", 2, 1, 120)
    with pytest.raises(ValueError):
        voice.take(s, "voice", 1, 2, 120, stretch=3)
    with pytest.raises(ValueError):
        voice.take(s, "voice", 1, 2, 120, pitch=7)
    with pytest.raises(ValueError):
        voice.take(s, "lead", 1, 2, 120)


def test_cleaning_gates_what_lies_between_the_phrases_and_keeps_the_word_endings():
    x = song(bpm=120, bars=4, notes=[(1, 1, 2, 220), (3, 1, 2, 262)]).read("vocals", 0, 8 * R)
    leak = np.repeat(np.random.default_rng(1).normal(0, 0.001, (len(x), 1)), 2, axis=1).astype(np.float32)   # 45 dB under the voice
    y = voice.clean(x + leak)
    def db(a, sec_from, sec_to):
        return 10 * np.log10(np.mean(np.square(a[int(sec_from * R):int(sec_to * R)])) + 1e-12)
    assert db(y, 2.0, 3.5) < db(x + leak, 2.0, 3.5) - 25              # a gap
    assert db(y, 0.85, 0.99) > db(x, 0.85, 0.99) - 1.5                # the last 150 ms of the first note (it ends at 1.0 s)
    assert np.allclose(y[:, 0], y[:, 1], atol=1e-4)


def test_the_gate_stays_open_over_a_word_the_phrase_finder_would_close_on():
    g = voice.gate(R, [(0, R // 4)], [(R // 2, R // 2 + R // 10)])
    assert g[R // 2 + R // 10 + R // 10] > 0.99 and g[-1] < 0.01


@needs_rubberband
def test_a_big_tempo_change_replaces_phrases_on_their_place_of_the_bar():
    s = song(bpm=90, bars=6, notes=[(1, 1, 1.2, 220), (2, 2.5, 1.2, 247), (4, 1, 1.2, 262)])
    bpm = 122.0
    y = voice.take(s, "voice", 1, 5, bpm)
    assert len(y) == voice.frames_of(1, 5, bpm)
    beat = 60.0 / bpm
    assert np.allclose(onsets(y), [0, 5.5 * beat, 12 * beat], atol=0.03)
    sung = np.flatnonzero(np.abs(y[:int(4 * beat * R)]).max(axis=1) > 0.04)
    assert 0.66 < (sung[-1] - sung[0]) / R < 0.82        # 0.8 s in the song: nearly its own speed, not the 0.59 of the full change
    assert "re-placed" in voice.remarks(s, "voice", 1, 5, bpm)[0]


@needs_rubberband
def test_no_word_is_left_in_half_at_the_ends_and_a_held_note_is_said(tmp_path):
    import json

    words = [{"start": 1.7, "end": 2.15}, {"start": 3.0, "end": 5.5}]
    (tmp_path / "words.json").write_text(json.dumps(words))
    s = song(bpm=120, bars=4, notes=[(1, 4.4, 1.0, 220), (2, 3, 5, 262)], folder=tmp_path)
    y = voice.take(s, "voice", 2, 3, 120)                    # song 2 s to 4 s: the first word ends 0.2 s in, the second goes on
    assert np.abs(y[:int(0.15 * R)]).max() < 0.005           # the piece of the first word is gone
    assert np.abs(y[int(1.2 * R):int(1.9 * R)]).max() > 0.05
    said = voice.remarks(s, "voice", 2, 3, 120)
    assert any("starts" in line and "silenced" in line for line in said)
    assert any("ends" in line and "held note" in line and "the nearest pause is at bar" in line for line in said)


@needs_rubberband
def test_a_chop_plays_as_a_drum_and_over_pitches():
    from djai.lean.producer.sound_registry import Event

    s = song(bpm=120, bars=2, notes=[(1, 1, 2, 220)])
    sound = voice.chop(s, {"part": "voice", "from": 1, "beats": 1})
    assert sound.kind == "notes" and abs(sound.low + 12 - 57) < 0.1          # 220 Hz is read off the cut
    hit = sound.make([Event(0.5, 0.0, 0.0, 1.0, 0)], R, sound.values())
    assert len(hit) == R and np.abs(hit[:R // 2]).max() == 0 and np.abs(hit).max() > 0.05
    up = sound.make([Event(0.0, 0.3, 64.0, 1.0, 0)], R, sound.values())
    assert abs(voice.note_of(up) - 64) < 0.2 and len(up) == int(0.3 * R)
    assert np.array_equal(up, sound.make([Event(0.0, 0.3, 64.0, 1.0, 0)], R, sound.values()))


@needs_rubberband
def test_the_tricks_return_audio_of_their_lengths():
    x = voice.take(song(bpm=120, bars=2, notes=[(1, 1, 1, 220), (1, 3, 2, 262)]), "voice", 1, 3, 120)
    beat = R // 2
    said = voice.stutter(x, 120, 2.0, 0.25, 4)
    assert said.shape == x.shape and np.array_equal(said[:beat], x[:beat]) and not np.allclose(said[2 * beat:3 * beat], x[2 * beat:3 * beat])
    thrown = voice.throw(x, 120, 0.75, 4)
    after = slice(int(4.3 * beat), int(5.5 * beat))        # the last note ends at beat 4
    assert len(thrown) == len(x) + 3 * beat and np.abs(thrown[after]).max() > 0.01 > np.abs(x[after]).max()
    assert voice.double(x, -12).shape == x.shape and voice.octave_layer(x).shape == x.shape
    assert voice.lead_in(x, 120, 2).shape == (2 * beat, 2)
    held = voice.pad(x, 120, 8)
    assert held.shape == (8 * beat, 2) and np.abs(held[3 * beat:4 * beat]).max() > 0.02 and abs(voice.note_of(held[2 * beat:4 * beat]) - 60) < 0.2


@needs_rubberband
def test_fades_are_beats_of_the_remix_and_missed_words_still_show_singing_at_an_edge(tmp_path):
    (tmp_path / "words.json").write_text('[{"start": 0.0, "end": 0.4}]')          # the transcription missed the long note
    s = song(bpm=120, bars=4, notes=[(1, 3, 8, 220)], folder=tmp_path)
    y = voice.take(s, "voice", 2, 3, 120, fade=(2, 0))
    assert np.abs(y[:R // 10]).max() < 0.1 * np.abs(y[R:]).max()
    assert any("inside a held note" in line for line in voice.remarks(s, "voice", 2, 3, 120))


def test_a_long_phrase_without_a_breath_is_still_split():
    x = song(bpm=120, bars=8, notes=[(1, 1 + k, 1.0, 220 + 10 * k) for k in range(16)]).read("vocals", 0, 16 * R)
    sung = voice.phrases(x)
    assert len(sung) == 1
    onsets = voice.syllables(x)
    for said in ([], [(int(k * 0.5 * R), int((k + 1) * 0.5 * R)) for k in range(16)]):
        parts = voice.units(x, sung, said, int(2.5 * R), onsets)
        assert parts[0][0] == sung[0][0] and parts[-1][1] == sung[0][1] and all(b == c for (_, b), (c, _) in zip(parts, parts[1:]))
        assert len(parts) >= 3 and max(b - a for a, b in parts) <= int(2.5 * R)
        cuts = np.array([b for _, b in parts[:-1]]) / R
        assert np.all(np.abs(cuts - np.round(cuts * 2) / 2) < 0.06)          # between notes, never inside one


@needs_rubberband
@pytest.mark.parametrize("speed", [0.7, 1.47])
def test_pins_from_the_very_start_do_not_shift_a_piece(speed):
    x = song(bpm=120, bars=2, notes=[(1, 1 + k, 0.5, 220) for k in range(4)]).read("vocals", 0, 2 * R)
    pins = [(int(k * 0.5 * R), int(k * 0.5 * R / speed)) for k in range(4)]          # the first pin is (0, 0)
    y = voice.warp(x, int(len(x) / speed), 0.0, pins)
    assert np.allclose(onsets(y), [k * 0.5 / speed for k in range(4)], atol=0.015)


@needs_rubberband
@pytest.mark.parametrize("with_words", [False, True])
def test_an_end_inside_a_long_phrase_silences_a_syllable_at_most(tmp_path, with_words):
    if with_words:                                          # one word the transcription gave a very long span
        (tmp_path / "words.json").write_text('[{"start": 0.0, "end": 12.0}]')
    s = song(bpm=120, bars=8, notes=[(1, 1 + k, 1.0, 220 + 7 * k) for k in range(24)], folder=tmp_path)
    for a, b in ((1.6, 3), (2, 4), (3, 5), (1.9, 2.9)):     # all inside the one 12 s phrase
        y = voice.take(s, "voice", a, b, 120)
        quiet = np.convolve((np.abs(y).max(axis=1) < 0.02).astype(float), np.ones(R // 2) / (R // 2), "valid")
        assert quiet.max() < 0.95 and 10 * np.log10(np.mean(np.square(y))) > -30


@needs_rubberband
def test_fit_asks_for_the_way_a_voice_is_put_on_the_new_tempo():
    s = song(bpm=120, bars=6, notes=[(1, 1, 1.2, 220), (2, 2.5, 1.2, 247)])
    whole = voice.take(s, "voice", 1, 3, 130)
    assert np.array_equal(whole, voice.take(s, "voice", 1, 3, 130, fit="whole"))        # 8 %: "auto" is "whole"
    assert not np.array_equal(whole, voice.take(s, "voice", 1, 3, 130, fit="phrases"))
    assert len(voice.take(s, "voice", 1, 3, 90, fit="lines")) == voice.frames_of(1, 3, 90)
    with pytest.raises(ValueError):
        voice.take(s, "voice", 1, 3, 130, fit="words")


def test_a_lone_click_is_filled_in_and_nothing_else_is_touched():
    x = song(bpm=120, bars=2, notes=[(1, 1, 3, 220), (2, 1, 2, 330)]).read("vocals", 0, 4 * R).copy()
    noise = np.random.default_rng(2).normal(0, 0.03, (R // 20, 1)).astype(np.float32)        # a consonant: 50 ms of noise
    x[3 * R:3 * R + len(noise)] += noise
    dirty = x.copy()
    dirty[R // 2:R // 2 + 3] += 0.5
    fixed = voice.declick(dirty)
    assert np.abs(fixed - x)[R // 2 - 100:R // 2 + 100].max() < 0.03
    assert np.array_equal(np.delete(fixed, np.s_[R // 2 - 60:R // 2 + 60], axis=0), np.delete(dirty, np.s_[R // 2 - 60:R // 2 + 60], axis=0))
    assert np.array_equal(voice.declick(x), x)


@needs_rubberband
def test_a_word_timed_over_a_pause_does_not_make_an_end_there_a_cut(tmp_path):
    (tmp_path / "words.json").write_text('[{"start": 0.0, "end": 1.9}, {"start": 2.0, "end": 3.5}]')
    s = song(bpm=120, bars=4, notes=[(1, 1, 1, 220), (2, 1, 3, 262)], folder=tmp_path)      # sung 0 to 0.5 s and 2 to 3.5 s
    assert voice.remarks(s, "voice", 1, 1.5, 120) == [] and voice.remarks(s, "voice", 1.5, 2, 120) == []      # 1 s: a pause
    y = voice.take(s, "voice", 1, 1.5, 120)
    assert np.abs(y[:R // 4]).max() > 0.05                                   # the note before the pause is all there
    said = voice.remarks(s, "voice", 1, 2.25, 120)                            # 2.5 s: in the second note
    assert len(said) == 1 and "ends at bar 2.25" in said[0]
    assert float(said[0].rsplit("at bar ", 1)[1]) != 2.25


def breathy(bars: int = 4):
    """A note, a pause with a breath in it, a note, then a held note: at 120 a bar is 2 s."""
    s = song(bpm=120, bars=bars, notes=[(1, 1, 2, 220), (1, 4.5, 2, 247), (2, 4, 6, 262)])
    x = s.audio["vocals"]
    noise = np.random.default_rng(5).normal(0, 1, int(0.25 * R))
    noise = np.convolve(noise, np.ones(8) / 8, "same") * np.hanning(len(noise))            # soft, not a hiss
    at = int(1.35 * R)                                                                     # ends 0.15 s before the second note
    x[at:at + len(noise)] += (0.12 * noise / np.abs(noise).max())[:, None].astype(np.float32)
    return s, x, at


def test_a_loud_breath_is_turned_down_but_stays():
    _, x, at = breathy()
    found = voice.breaths(x)
    assert len(found) == 1 and abs(found[0][0] - at) < 0.05 * R
    y = voice.clean(x)

    def db(a):
        return 10 * np.log10(np.mean(np.square(a[at + R // 20:at + R // 5], dtype=float)) + 1e-20)

    assert db(x) - 10 < db(y) < db(x) - 2


def test_a_pop_loses_its_low_thump_and_nothing_above():
    x = song(bpm=120, bars=2, notes=[(1, 1, 4, 220)]).read("vocals", 0, 4 * R).copy()
    t = np.arange(int(0.05 * R)) / R
    pop = (0.8 * np.sin(2 * np.pi * 90 * t) * np.hanning(len(t)))[:, None].astype(np.float32)
    dirty = x.copy()
    dirty[R:R + len(pop)] += pop
    fixed = voice.depop(dirty)
    assert np.abs(fixed - x)[R:R + len(pop)].max() < 0.45 * np.abs(pop).max()
    assert np.array_equal(voice.depop(x), x)


@needs_rubberband
def test_cut_points_are_where_the_singer_breathes_and_snap_moves_or_refuses():
    s, _, _ = breathy()
    places = voice.cut_points(s)                              # sung: 0 to 1 s, 1.75 to 2.75 s, 3.5 to 6.5 s
    assert any(1.5 < p < 1.9 for p in places) and any(2.35 < p < 2.75 for p in places)
    assert not any(1.05 < p < 1.35 or 2.8 < p < 4.2 for p in places)            # never inside a note
    a, b = voice.snap(s, 1.25, 2.4)                                             # 1.25 is in the first note
    assert a != 1.25 and b in places or b == 2.4
    with pytest.raises(ValueError):
        voice.snap(s, 1, 3.4, reach=0.3)                                        # deep in the held note


def _db(a) -> float:
    return 10 * np.log10(np.mean(np.square(a, dtype=float)) + 1e-20)


@needs_rubberband
def test_a_span_inside_one_long_phrase_plays_and_says_so():
    s = song(bpm=120, bars=10, notes=[(2, 1 + k, 1.0, 220 + 7 * k) for k in range(20)])          # one phrase, bars 2 to 7
    y = voice.take(s, "voice", 3.25, 4.25, 120)                                                  # inside it on both sides
    assert _db(y) > _db(s.read("vocals", int(s.at(3.25)), int(s.at(4.25)))) - 3
    said = voice.remarks(s, "voice", 3.25, 4.25, 120)
    assert any("starts" in line and "inside" in line and "the nearest pause is at bar" in line for line in said)
    assert any("ends" in line and "the nearest pause is at bar" in line for line in said)


@needs_rubberband
def test_no_take_is_twenty_decibels_under_the_stem_it_was_cut_from(tmp_path):
    notes = [(1, 1 + k, 1.0, 220 + 9 * k) for k in range(10)] + [(5, 3, 0.5, 262), (6, 1, 3, 247)]
    (tmp_path / "words.json").write_text('[{"start": 0.0, "end": 4.6}, {"start": 9.0, "end": 12.9}]')        # times that stretch
    s = song(bpm=120, bars=12, notes=notes, folder=tmp_path)
    x = s.audio["vocals"]
    x[int(14 * R):int(16 * R)] += tone(2.0, 294) * 10 ** (-32 / 20)                              # singing 32 dB under the rest
    loud = _db(x[:2 * R])
    seen = 0
    for a in np.arange(1, 10, 0.5):
        for bars, bpm in ((0.5, 120), (1, 120), (2, 150)):
            stem = s.read("vocals", int(s.at(a)), int(s.at(a + bars)))
            if _db(stem) > loud - 35:
                seen += 1
                assert _db(voice.take(s, "voice", float(a), float(a + bars), bpm)) > _db(stem) - 20, (a, bars, bpm)
    assert seen > 20


def test_a_cut_point_never_falls_inside_a_breath():
    notes = [(1, 1, 2.9, 262), (2, 3, 2.0, 294)]
    s = song(bpm=120, bars=6, notes=notes)
    x = voice._kept(s, "voice")[0]
    a, b = int(s.at(1.8)), int(s.at(2.35))                                     # a breath round the bar line
    s.__dict__["_producer_breaths"] = {"voice": [(a + 882, b - 882, a, b)]}
    assert len(x) and not any(1.8 < bar < 2.35 for bar in voice.cut_points(s)) and voice.cut_points(s)



def test_the_quiet_marks_and_cut_points_of_a_voice_are_read_once_a_song(monkeypatch, tmp_path):
    """Every take edge a form tries asks them: read anew from the whole voice each time, one plan of song 99 took 68 s."""
    made = song(notes=((1, 1, 2, 220), (2, 1, 2, 247), (3, 1, 2, 262), (5, 1, 2, 220)), folder=tmp_path)
    plain = (voice.cut_points(made), voice.snap(made, 1.25, 4.5), voice._edges(made, "voice", R, 3 * R))
    read, real = [], voice.hush
    monkeypatch.setattr(voice, "hush", lambda x, under_db=30.0: (read.append(len(x)), real(x, under_db))[1])
    again = (voice.cut_points(made), voice.snap(made, 1.25, 4.5), voice._edges(made, "voice", R, 3 * R))
    assert again == plain and len(made.audio["mix"]) not in read
    again[0].clear()                                                # what is handed out is the caller's own
    assert voice.cut_points(made) == plain[0]


def test_no_silent_frame_is_transformed_in_the_search_for_breaths(monkeypatch):
    """A frame 45 dB under the voice can neither be a breath nor the singing after one; the separated voice of a song is
    silent for much of it, and reading every frame made one form plan of song 99 six seconds longer."""
    s, _, _ = breathy()
    x = s.audio["vocals"]
    padded = np.concatenate((x, np.zeros_like(x), np.zeros_like(x), np.zeros_like(x)))
    plain = voice.breaths(x)
    rows, real = [], voice.fft.rfft
    monkeypatch.setattr(voice.fft, "rfft", lambda a, *more, **named: (rows.append((len(a), named.get("workers"))), real(a, *more, **named))[1])
    assert voice.breaths(padded) == plain and plain
    assert sum(n for n, _ in rows) <= len(x) // (R // 100) + 1 and {w for _, w in rows} == {-1}      # on every core


def test_the_two_channels_are_averaged_to_the_same_bits_without_the_slow_way():
    x = np.random.default_rng(0).normal(0, 0.3, (5000, 2)).astype(np.float32)
    assert np.array_equal(voice._mono(x), x.mean(axis=1)) and voice._mono(x).dtype == np.float32
    assert np.array_equal(voice._mono(x[:, :1]), x[:, 0])


def test_every_take_of_a_voice_fades_in_and_out_and_a_piece_is_cut_at_word_edges():
    s = song(bpm=120, bars=6, notes=[(2, 1, 2.0, 262), (3, 1, 3.0, 294)])
    out = voice.take(s, "voice", 2.0, 3.0, 120)                               # cut on the note's first sample
    assert abs(out[0]).max() < 0.01 * np.abs(out).max() and np.abs(out[-44:]).max() < 0.01 * np.abs(out).max()
    played = voice.take(s, "voice", 1.75, 2.75, 120)
    ends = (4410, 4410 + len(played))
    assert not [e for e in voice.hard_edges(np.pad(played, ((4410, 4410), (0, 0)))) if min(abs(e - x) for x in ends) < 2205]
    assert voice.cut_clean(s, 1.75, 2.75) and not voice.cut_clean(s, 2.25, 2.75) and not voice.cut_clean(s, 1.75, 3.25)


def test_a_consonant_at_the_very_start_of_a_take_keeps_its_attack_and_its_place():
    s = song(bpm=120, bars=6, notes=[(2, 1, 2.0, 262)])
    at = int(s.at(2.0))
    burst = (0.25 * np.random.default_rng(1).standard_normal(int(0.03 * R))).astype(np.float32)
    s.audio["vocals"][at - 0:at + len(burst)] += burst[:, None]
    x = voice._kept(s, "voice")[0]
    got, lead = voice.laid(s, "voice", 2.0, 3.0, 120)
    assert abs(lead - 0.015 * R) < 2
    level = lambda y: 20 * np.log10(np.sqrt(np.mean(np.square(y))) + 1e-12)
    assert abs(level(got[lead:lead + 441]) - level(x[at:at + 441])) < 1.0
    assert np.abs(got[lead:lead + 4410] - x[at:at + 4410]).max() < 0.02          # in its place to the sample
    s.audio["vocals"][at - int(0.5 * R):at] += tone(0.5, 330)[:int(0.5 * R)]        # another word before it: nothing read there
    s.__dict__.pop("_producer_voice"), s.__dict__.pop("_producer_fine")
    assert voice.laid(s, "voice", 2.0, 3.0, 120)[1] == 0



def test_a_take_that_is_stretched_and_moved_is_laid_to_the_sample_where_take_puts_it():
    s = song(bpm=118, bars=8, notes=[(2, 1, 1.0, 262), (3, 1, 2.0, 294)])
    for a, b in ((2.0, 3.0), (1.75, 5.25)):
        plain = voice.take(s, "voice", a, b, 125)
        got, lead = voice.laid(s, "voice", a, b, 125, play=lambda *x, **k: voice.take(s, *x, **k))
        assert lead > 0 and len(got) > len(plain)
        assert np.array_equal(got[lead + 600:lead + len(plain) - 2100], plain[600:len(plain) - 2100])


def test_a_stand_in_song_or_reader_gets_its_plain_take():
    class Stand:
        pass

    plain = np.ones((100, 2), np.float32)
    got, lead = voice.laid(Stand(), "voice", 2.0, 3.0, 125, play=lambda *a, **k: plain)
    assert got is plain and lead == 0
    s = song(bpm=120, bars=6, notes=[(3, 1, 1.0, 262)])
    got, lead = voice.laid(s, "voice", 3.0, 4.0, 120, play=lambda *a, **k: np.zeros((88200, 2), np.float32))
    assert lead == 0 and not got.any()


def test_a_take_asked_again_is_not_made_again_and_the_callers_changes_stay_theirs(monkeypatch):
    s = song(notes=((1, 1, 2, 220.0), (2, 1, 2, 262.0)))
    made = []
    real = voice._take
    monkeypatch.setattr(voice, "_take", lambda *a, **k: made.append(1) or real(*a, **k))
    one = voice.take(s, "voice", 1, 3, 122.0)
    one[:] = 0
    two = voice.take(s, "voice", 1, 3, 122.0)
    assert len(made) == 1 and np.abs(two).max() > 0.05
    voice.take(s, "voice", 1, 3, 122.0, fade=(1.0, 0.0))
    voice.take(song(notes=((1, 1, 2, 220.0),)), "voice", 1, 3, 122.0)          # another song is another take
    assert len(made) == 3
    monkeypatch.setattr(voice, "TAKE_BYTES", two.nbytes + 1)                    # only the latest stays
    voice.take(s, "voice", 2, 4, 122.0)
    voice.take(s, "voice", 1, 3, 122.0)
    assert len(made) == 5


def test_a_short_piece_may_end_where_a_vowel_falls_and_gets_a_short_fade_there():
    s = song(bpm=120, bars=6)
    at = int(s.at(2.0))
    y = tone(1.5, 220) * np.exp(-np.arange(int(1.5 * R)) / R / 0.3)[:, None].astype(np.float32)      # a vowel dying away
    s.audio["vocals"][at:at + len(y)] += y
    assert not voice.cut_clean(s, 1.875, 2.25)                          # still sounding: not a gap
    assert voice.cut_clean(s, 1.875, 2.25, fall=True)                   # half a second in, 14 dB down
    assert not voice.cut_clean(s, 1.875, 2.03, fall=True)               # 60 ms in: not fallen
    got = np.abs(voice.take(s, "voice", 1.875, 2.25, 120)).max(axis=1)
    late, before = (float(np.sqrt(np.mean(got[len(got) - int(a * R):len(got) - int(b * R)] ** 2))) for a, b in ((0.030, 0.022), (0.060, 0.052)))
    assert late > 0.75 * before                                         # the 20 ms fade has not begun 22 ms before the end
    assert got[-1] < 0.05 * before
    held = song(bpm=120, bars=6, notes=[(2, 1, 2.0, 262)])
    assert not voice.cut_clean(held, 1.875, 2.25, fall=True)            # a held note does not fall
    end = voice.piece_end(s, 1.875, 0.5)                               # the latest place a piece of half a bar can stop
    assert 2.125 < end <= 2.375 and voice.cut_clean(s, 1.875, end, fall=True)
    assert voice.piece_end(held, 1.875, 0.5) is None                   # held right through: nowhere
    assert voice.piece_end(held, 1.875, 2.0) == 3.875                  # a gap at its full length


def test_a_take_begun_in_the_vowel_before_fades_in_up_to_its_own_syllable():
    s = song(bpm=120, bars=6, notes=[(1, 4, 1.14, 330), (2, 1.1, 1.5, 262)])       # the word before runs 50 ms past the cut
    got = voice.take(s, "voice", 2.0, 3.0, 120)
    x = voice._kept(s, "voice")[0]
    at = int(s.at(2.0))
    part = lambda y, a, b: float(np.sqrt(np.mean(np.square(y[int(a * R):int(b * R)], dtype=float))))
    assert part(got, 0.012, 0.022) < 0.7 * part(x[at:], 0.012, 0.022)              # what is left of the word before comes in softly
    assert part(got, 0.07, 0.09) > 0.95 * part(x[at:], 0.07, 0.09)                 # its own syllable is whole
    held = song(bpm=120, bars=6, notes=[(1, 4, 3.0, 330)])                         # no new syllable follows: the tight fade
    again = voice.take(held, "voice", 2.0, 3.0, 120)
    y = voice._kept(held, "voice")[0][int(held.at(2.0)):]
    assert part(again, 0.012, 0.022) > 0.9 * part(y, 0.012, 0.022)
