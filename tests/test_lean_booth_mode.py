"""The mode of a song: made-up songs in known scales, the comparison by notes, the key moves offered, and the words."""
import functools

import numpy as np
import pytest

from djai.lean.booth import mode
from tools.analysis import mode_songs


@functools.lru_cache(maxsize=None)
def _read(name: str, seed: int, tuning: float | None = None) -> tuple[dict, float]:
    parts, tonic = mode_songs.make(name, seed, 40.0, tuning=tuning)
    return mode.of(parts, mode_songs.RATE), tonic


def _apart(a: float, b: float) -> float:
    return abs((a - b + 600) % 1200 - 600)


@pytest.mark.parametrize("name", mode_songs.QUARTER)
def test_a_song_with_quarter_tones_is_off_the_wheel_and_its_tonic_is_found(name):
    for seed in (31, 32):
        m, tonic = _read(name, seed)
        assert m["kind"] == mode.QUARTER and not mode.on_wheel(m), m
        assert _apart(m["tonic"], tonic) < 40


@pytest.mark.parametrize("name", ["major", "minor", "harmonic minor", "dorian", "mixolydian", "blues", "kurd"])
def test_semitone_songs_stay_on_the_wheel_blue_thirds_and_detuned_songs_too(name):
    for seed in (31, 32):
        m, _ = _read(name, seed)
        assert mode.on_wheel(m), m


def test_hijaz_is_neither_major_nor_minor():
    m, tonic = _read("hijaz", 31)
    assert m["kind"] == mode.HIJAZ and _apart(m["tonic"], tonic) < 40
    assert "neither major nor minor" in mode.named(m) and "wheel does not apply" in mode.named(m)


def test_a_low_tone_between_two_semitones_is_a_drum_not_a_note():
    parts, _ = mode_songs.make("minor", 31, 40.0, tuning=0.0)
    t = np.arange(len(parts["other"])) / mode_songs.RATE
    hum = 0.3 * np.sin(2 * np.pi * 106.9 * t) * (np.sin(2 * np.pi * 2 * t) > 0)      # G# and a quarter tone, under 150 Hz
    assert mode.on_wheel(mode.of({**parts, "other": parts["other"] + hum}, mode_songs.RATE))


def test_shouts_noise_and_silence_get_no_mode():
    rng, n = np.random.default_rng(1), 30 * mode_songs.RATE
    glide = np.cumsum(220 * 2 ** (np.cumsum(rng.normal(0, 0.0004, n)) % 2))          # a voice that never stays on a note
    for x in (np.zeros(n), rng.normal(0, 0.1, n), 0.2 * np.sin(2 * np.pi * glide / mode_songs.RATE)):
        m = mode.of({"other": x}, mode_songs.RATE)
        assert m["kind"] in (mode.UNSURE, mode.UNREAD), m
    assert mode.on_wheel(mode.of({"other": np.zeros(n)}, mode_songs.RATE))            # nothing read: the key it has stays


def test_a_loose_voice_does_not_hide_a_clear_melody():
    parts, _ = mode_songs.make("minor", 31, 40.0)
    rng, n = np.random.default_rng(1), len(parts["other"])
    talk = 0.4 * np.sin(2 * np.pi * np.cumsum(200 + 150 * np.repeat(rng.random(n // 2000 + 1), 2000)[:n]) / mode_songs.RATE)
    assert mode.on_wheel(mode.of({**parts, "vocals": talk}, mode_songs.RATE))


def test_one_held_tone_between_two_semitones_is_no_mode():
    t = np.arange(30 * mode_songs.RATE) / mode_songs.RATE
    m = mode.of({"other": 0.2 * np.sin(2 * np.pi * 452.9 * t) + 0.2 * np.sin(2 * np.pi * 659.3 * t)}, mode_songs.RATE)
    assert m["kind"] != mode.QUARTER, m


def test_a_train_of_clicks_holds_no_notes():
    clicks = np.zeros(20 * mode_songs.RATE)
    clicks[::2205] = 0.4
    m = mode.of({k: clicks for k in ("vocals", "other", "bass")}, mode_songs.RATE)
    assert m["kind"] == mode.UNREAD, m


def test_two_channels_and_another_rate_read_the_same():
    from scipy.signal import resample_poly

    parts, _ = mode_songs.make("bayati", 31, 40.0)
    m = mode.of({k: np.repeat(resample_poly(x, 2, 1)[:, None], 2, axis=1) for k, x in parts.items()}, 2 * mode_songs.RATE)
    assert m["kind"] == mode.QUARTER and _apart(m["tonic"], _read("bayati", 31)[0]["tonic"]) < 10


def _onto(m: dict, tonic: float, other_tonic: float) -> float:
    """The ``key`` move in semitones that brings one tonic onto the other."""
    return (other_tonic - tonic) / 100


def test_fit_falls_with_every_step_on_the_wheel_and_follows_the_key_move():
    (one, a), (two, b) = _read("minor", 31, 0.0), _read("minor", 32, 0.0)
    home = _onto(two, b, a)
    fits = [mode.fit(two, one, home + 7 * steps) for steps in range(6)]
    assert fits[0] >= mode.GOES and fits[0] > fits[2] > fits[4] and fits[5] < mode.RUBS, fits
    assert mode.fit(two, one, home) == pytest.approx(mode.fit(one, two, 0, home), abs=0.01)
    assert mode.fit(two, one, home + 0.5) < mode.RUBS                                # a quarter tone out is out


def test_bayati_goes_with_bayati_on_the_same_tonic_and_with_rast_a_step_below():
    (one, a), (two, b), (rast, c) = _read("bayati", 31, 0.0), _read("bayati", 32, 0.0), _read("rast", 31, 0.0)
    assert mode.fit(two, one, _onto(two, b, a)) >= mode.GOES
    assert mode.fit(rast, one, _onto(rast, c, a) - 2) > mode.fit(rast, one, _onto(rast, c, a))


def test_a_key_move_is_offered_only_when_the_notes_fit_better_after_it():
    (one, a), (two, b) = _read("bayati", 31, 0.0), _read("bayati", 32, 0.0)
    home = _onto(two, b, a)
    assert mode.key_moves(two, one, home) == []                                      # they fit: nothing to better
    assert mode.key_moves(two, one, home + 1, moves=[home + 1 + k for k in mode.MOVES])[0][0] == pytest.approx(home)
    major, c = _read("major", 31, 0.0)
    for move, after in mode.key_moves(two, major):
        assert after >= mode.fit(two, major) + mode.GAIN and after >= mode.RUBS
    assert mode.key_moves({"kind": mode.UNREAD}, one) == []


def test_every_pair_with_a_song_off_the_wheel_gets_a_line_and_a_move_only_where_it_helps():
    (one, a), (two, b), (plain, _), (other, _) = (_read(*x, 0.0) for x in (("bayati", 31), ("bayati", 32), ("minor", 31), ("minor", 32)))
    lines = mode.matches({"01": one, "02": two, "03": plain, "04": other, "05": {"kind": mode.UNREAD}})
    assert [x.split(":")[0] for x in lines] == ["01 with 02", "01 with 03", "01 with 04", "02 with 03", "02 with 04"]
    for (x, y), line in zip(((one, two), (one, plain), (one, other), (two, plain), (two, other)), lines):
        assert ("better with" in line) == (mode.fit(x, y) < mode.GOES and bool(mode.key_moves(y, x)))


@pytest.mark.parametrize("cents, name", [(0, "C"), (350, "E half-flat"), (1050, "B half-flat"), (150, "D half-flat"),
                                         (250, "D half-sharp"), (550, "F half-sharp"), (50, "C half-sharp"), (1190, "C")])
def test_note_names(cents, name):
    assert mode.note(cents) == name


def test_a_folder_is_measured_once_and_again_after_a_new_version_or_new_stems(tmp_path, monkeypatch):
    calls = []
    for part in ("vocals", "other", "bass"):
        (tmp_path / f"{part}.npy").write_bytes(b"1")
    monkeypatch.setattr(mode, "load", lambda folder: folder)
    monkeypatch.setattr(mode, "read", lambda song: calls.append(song) or {"kind": mode.MAJOR_MINOR})
    assert mode.kept(tmp_path) == mode.kept(tmp_path) == {"kind": mode.MAJOR_MINOR} and len(calls) == 1
    monkeypatch.setattr(mode, "VERSION", mode.VERSION + 1)
    mode.kept(tmp_path)
    assert len(calls) == 2
    (tmp_path / "other.npy").write_bytes(b"22")
    mode.kept(tmp_path)
    assert len(calls) == 3 and len(list(tmp_path.iterdir())) == 4


def test_words_name_the_tonic_as_the_deck_plays_it():
    m = {"kind": mode.QUARTER, "tonic": 210, "tonic_sure": True, "tuning_cents": 10, "notes": [10, 210, 360, 510], "clear": 0.9, "share": 0.1}
    assert mode.named(m) == ("quarter-tone mode, tonic D, wheel does not apply; notes D E-half-flat F C")
    assert "tonic E," in mode.named(m, 2)
    assert mode.named({**m, "share": 0.031}).startswith("probably a quarter-tone mode, tonic D")
    assert mode.on_wheel(None) and mode.said(None) == "" and mode.said(m) == mode.named(m)
    assert "cannot be compared" in mode.verdict(None) and "clash" in mode.verdict(0.3) and "together" in mode.verdict(0.9)
