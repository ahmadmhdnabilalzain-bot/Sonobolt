"""Melody to notes (DJAI-683), on made melodies whose notes are known, quarter tones included."""
from __future__ import annotations

import numpy as np
import pytest

from djai.lean.booth.song import DeckSong
from djai.lean.producer import score, tunes

RATE = 44100


def sing(notes, seconds: float, vibrato: float = 30.0, glide_s: float = 0.04, cents: float = 0.0, seed: int = 0) -> np.ndarray:
    """A voice-like line. ``notes``: (start s, length s, midi). Vibrato in cents, a short slide into each note."""
    out = np.zeros(int(seconds * RATE) + 1, np.float32)
    last = None
    for start, length, midi in notes:
        n = int(length * RATE)
        t = np.arange(n) / RATE
        pitch = np.full(n, midi + cents / 100)
        if last is not None:
            g = min(n, int(glide_s * RATE))
            pitch[:g] = np.linspace(last + cents / 100, midi + cents / 100, g)
        pitch += vibrato / 100 * np.sin(2 * np.pi * 5.5 * t) * np.clip((t - 0.15) / 0.1, 0, 1)
        phase = 2 * np.pi * np.cumsum(440 * 2 ** ((pitch - 69) / 12)) / RATE
        x = sum(a * np.sin((k + 1) * phase) for k, a in enumerate((1.0, 0.6, 0.35, 0.2)))
        x *= np.minimum(1, np.minimum(t / 0.02, t[::-1] / 0.03))
        a = int(start * RATE)
        out[a:a + n] = (0.2 * x).astype(np.float32)[:len(out) - a]
        last = midi
    noise = np.random.default_rng(seed).standard_normal(len(out)).astype(np.float32)
    return out + 0.0005 * noise


# one bar of a bayati-like line: D, E half-flat, F, G ... (step of 0.25 s = a sixteenth is 0.125 s at 120 BPM)
QUARTER_LINE = [(0.0, 0.5, 62), (0.5, 0.5, 63.5), (1.0, 0.25, 65), (1.25, 0.25, 63.5), (1.5, 0.5, 62),
                (2.0, 0.5, 67), (2.5, 0.5, 65), (3.0, 0.75, 63.5)]


def heard(x):
    return tunes.notes_of(*tunes.pitch_track(x, RATE))


def test_quarter_tones_are_read_as_they_are_sung():
    found = heard(sing(QUARTER_LINE, 4.0))
    assert [round(n.pitch * 2) / 2 for n in found] == [m for _, _, m in QUARTER_LINE]
    assert all(abs(n.pitch - m) < 0.15 for n, (_, _, m) in zip(found, QUARTER_LINE))
    assert all(abs(n.start - s) < 0.07 for n, (s, _, _) in zip(found, QUARTER_LINE))


def test_a_grace_note_and_a_wide_vibrato_stay_one_note():
    found = heard(sing([(0.0, 0.06, 66), (0.06, 1.2, 64), (1.6, 1.5, 69)], 3.5, vibrato=70))
    assert [round(n.pitch) for n in found] == [64, 69]
    assert found[0].start < 0.05 and found[0].end > 1.15


def test_a_note_sung_again_is_two_notes():
    found = heard(sing([(0.0, 0.4, 64), (0.48, 0.4, 64)], 1.2))
    assert [round(n.pitch) for n in found] == [64, 64]


def test_the_tuning_is_measured_and_quarter_tones_do_not_bend_it():
    found = heard(sing(QUARTER_LINE, 4.0, cents=-20))
    cents = tunes.tuning_of(found, coarse=-25)
    assert cents == pytest.approx(-20, abs=4)
    assert tunes.named(found[1].pitch - cents / 100).startswith("E4-")


def test_the_scale_is_the_songs_own_and_snapping_never_goes_to_semitones():
    found = heard(sing(QUARTER_LINE, 4.0))
    degrees = tunes.scale_of(found)
    assert any(abs(d - 350) <= 15 for d in degrees)                     # E half-flat over C
    assert tunes.snapped(63.4, degrees) == pytest.approx(63.5, abs=0.1)
    assert tunes.snapped(63.5, degrees) % 1 == pytest.approx(0.5, abs=0.1)
    assert tunes.snapped(68.2, degrees) == 68.2                          # no note of the scale near: kept as sung


def test_timing_goes_to_sixteenths_and_keeps_triplets():
    at = [0.02, 0.24, 1.01, 1.34, 1.65, 2.52]
    assert [round(tunes.on_grid(b), 3) for b in at] == [0.0, 0.25, 1.0, 1.333, 1.667, 2.5]


# ------------------------------------------------------------------------------------------------- a whole song
BEAT = 0.5          # 120 BPM
HOOK = [(0, 1, 69), (1, 1, 71), (2, 2, 72), (4, 1, 71), (5, 1, 69), (6, 2, 67), (8, 1, 64), (9, 1, 67), (10, 4, 69)]      # beats, 4 bars
VERSE_1 = [(0, 2, 62), (2, 2, 64), (4, 3, 62), (8, 2, 65), (10, 2, 64), (12, 2, 62)]
VERSE_2 = [(0, 1, 60), (1, 3, 64), (4, 2, 60), (6, 2, 59), (8, 4, 62), (13, 1, 60)]
RIFF = [(0, 0.5, 76), (0.5, 0.5, 79), (1, 1, 81), (2, 0.5, 79), (2.5, 0.5, 76), (3, 1, 74)]          # one bar, on the instrument


def line(parts):
    return [((4 * bar + at) * BEAT, n * BEAT * 0.95, m) for bar, notes in parts for at, n, m in notes]


def whole_song(riff_bars=(16, 17, 18, 19)):
    """20 bars: verse, chorus (the hook), other verse, chorus again, then the instrument's riff alone."""
    seconds = 20 * 4 * BEAT + 1
    voice = sing(line([(0, VERSE_1), (4, HOOK), (8, VERSE_2), (12, HOOK)]), seconds)
    riff = sing(line([(b, RIFF) for b in riff_bars]), seconds, vibrato=0, seed=2)
    audio = {k: np.stack([v, v], 1) for k, v in (("vocals", voice), ("other", riff), ("mix", voice + riff))}
    song = DeckSong("5", 120.0, 0, 20, audio)
    sections = [{"name": n, "kind": k, "from": a, "to": a + 4} for n, k, a in
                (("verse 1", "verse", 1), ("chorus 1", "chorus", 5), ("verse 2", "verse", 9), ("chorus 2", "chorus", 13),
                 ("break 1", "break", 17))]
    return song, sections


@pytest.fixture(scope="module")
def read():
    song, sections = whole_song()
    return tunes.read(song, sections, [], 0)


def test_the_hook_is_what_returns_in_the_chorus(read):
    hook = read["tunes"]["hook"]
    assert hook.from_ in (5, 13) and hook["from"] == hook.from_ and hook.where == [5, 13]
    assert hook.bars == 4 and hook.part == "voice" and hook.sure > 0.4 and "2 times" in hook.basis and "alike" in hook.basis
    got = [((n[0] - 1) * 4 + (n[1] - 1) / 4, score.midi(n[3])) for n in hook.notes]
    assert [round(b * 4) / 4 for b, _ in got] == [at for at, _, _ in HOOK]
    assert [round(m) for _, m in got] == [m for _, _, m in HOOK]


def test_the_verse_and_the_riff_are_other_tunes(read):
    verse, riff = read["tunes"]["verse"], read["tunes"]["riff"]
    assert verse.from_ in (1, 9)
    assert riff.part == "melody" and riff.bars == 1 and riff.where == [17, 18, 19, 20]
    assert [round(score.midi(n[3])) for n in riff.notes] == [m for _, _, m in RIFF]


def test_a_read_tune_passes_the_score_check_and_has_its_raw_twin(read):
    facts = {"bars": 20, "parts": ["voice"], "tunes": list(read["tunes"])}
    made = {"bpm": 124, "bars": 16, "sections": [{"name": "a", "kind": "drop", "from": 1, "to": 17, "energy": 1}],
            "tracks": [{"name": n, "sound": "none.yet", "play": [{"tune": n, "from": 1, "to": 9}]} for n in read["tunes"]]}
    assert {"hook", "hook_raw"} <= set(read["tunes"])
    assert all("no sound" in w for w in score.check(made, facts))
    assert read["range"] == ["B3", "C5"]
    assert any(line.startswith("  hook") for line in tunes.said(read["tunes"]))


def test_the_same_sound_reads_the_same():
    x = sing(QUARTER_LINE, 4.0)
    assert heard(x) == heard(x)
    one, two = (tunes.line_track(x, RATE, BEAT)[0] for _ in range(2))
    assert np.array_equal(one, two, equal_nan=True)


def test_a_line_only_the_instrument_carries_is_the_hook():
    seconds = 20 * 4 * BEAT + 1
    voice = sing(line([(0, VERSE_1), (8, VERSE_2)]), seconds)
    riff = sing(line([(b, RIFF) for b in (16, 17, 18, 19)]), seconds, vibrato=0, seed=2)
    audio = {k: np.stack([v, v], 1) for k, v in (("vocals", voice), ("other", riff), ("mix", voice + riff))}
    found = tunes.read(DeckSong("6", 120.0, 0, 20, audio), [], [], 0)["tunes"]
    assert found["hook"].part == "melody" and found["hook"].where == [17, 18, 19, 20]
    assert "no sung line comes back" in found["hook"].basis


def test_a_silent_voice_and_melody_give_no_tune():
    audio = {k: np.zeros((8 * 4 * RATE // 2, 2), np.float32) for k in ("vocals", "other", "mix")}
    assert tunes.read(DeckSong("8", 120.0, 0, 8, audio), [], [], 12)["tunes"] == {}


def test_a_close_return_counts_for_more_than_a_loose_one():
    line = np.full(12 * 16, np.nan)
    a = np.array([62, 62, 64, 64, 65, 65, 67, 67] * 2, float)
    line[:16] = line[32:48] = a
    loose = a.copy()
    loose[[1, 3, 5, 7, 9, 11, 13]] += 3                          # a little over half of the notes are the same
    line[64:80], line[96:112] = loose, a[::-1] + 1
    assert tunes.closeness(line, 0, 1, [0, 2]) == [1.0]
    assert 0.4 < tunes.closeness(line, 0, 1, [0, 4])[0] < 0.7
    assert tunes.repeat_worth([1.0, 1.0]) > tunes.repeat_worth([0.55, 0.5]) + 0.3


def test_a_line_heard_only_twice_is_no_riff():
    played, voice = np.full(12 * 16, np.nan), np.full(12 * 16, np.nan)
    one_bar = np.repeat([76.0, 79, 81, 79, 76, 74, 76, 79], 2)
    played[:32] = np.tile(one_bar, 2)
    assert tunes._riff(played, voice) is None
    played[32:48] = one_bar
    assert tunes._riff(played, voice)["where"] == [0, 1, 2]


def test_a_note_held_over_the_bar_line_is_in_the_clip():
    held, next_one = tunes.Note(1.5, 3.0, 62, -20), tunes.Note(3.0, 3.5, 64, -20)       # bar 2 begins at 2 s, beat 4
    clip = tunes._clip(tunes._on_beats([held, next_one], 0.0, 0.5), 1, 1, lambda n: n.pitch, -20)
    assert clip[0][:4] == [1, 1.0, 8.0, "D4"] and clip[1][:4] == [1, 9.0, 4.0, "E4"]


def test_steady_instruments_decide_the_tuning_not_a_wavering_singer():
    singer = [tunes.Note(k, k + 1.0, 64 + c / 100, -20) for k, c in enumerate((-24, -10, 20, -30, 5, -24, 22, -2))]
    band = [tunes.Note(k, k + 1.0, 60 + k % 5, -20) for k in range(8)]
    assert tunes.tuning_of(singer + band, coarse=0) == pytest.approx(0, abs=4)
    wavering = [(s, n, m + c / 100) for (s, n, m), c in zip(QUARTER_LINE, (-24, -10, 20, -30, 5, -24, 22, -30))]
    audio = {k: np.stack([v, v], 1) for k, v in (("vocals", sing(wavering, 4.0)), ("other", sing([(0, 4.0, 60)], 4.0, vibrato=0, seed=5)))}
    audio["mix"] = audio["vocals"] + audio["other"]
    assert tunes.read(DeckSong("4", 120.0, 0, 2, audio), [], [], 0)["cents"] == pytest.approx(0, abs=6)
