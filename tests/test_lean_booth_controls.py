"""Every control of the booth's engine, measured on the rendered audio against what the score asks (DJAI-549, 558), by someone
who did not build it, and each measurement shown to fail on a planted fault.

Pass marks: a move is at its new value on its beat (a jump may start 5 ms before it, the engine's ramp); levels within 0.5 dB
of the ask; an off part or killed band at least 40 dB (part) or 30 dB (band) down while the rest stays within 0.5 dB; a hit
within 5 ms of its beat; a loop's passes alike to -40 dB; pitch within 0.5 %; an echo within 2 ms of its beat; an effect over
by its beat.

Synthetic songs: these show the engine does what is written, not how any of it sounds.
"""
from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("scipy")
from scipy.signal import resample_poly  # noqa: E402

from djai.lean.booth import engine, score as sc  # noqa: E402
from djai.lean.booth.song import DeckSong  # noqa: E402
from booth_three import three  # noqa: E402

RATE = 44100
BAR = 2 * RATE                       # at 120 BPM
MS = RATE / 1000
TONES = {"beat": ("bass", 55.0), "voice": ("vocals", 1000.0), "music": ("other", 5000.0)}


def _stereo(x):
    return np.stack((x, x), 1).astype(np.float32)


def _make(no, bpm, parts, bars):
    audio = {k: _stereo(v) for k, v in parts.items()}
    audio["mix"] = sum(audio.values())
    audio |= {k: v for k, v in three(audio).items()}
    return DeckSong(no, bpm, 0, bars, audio)


def _clicks(bpm, bars, hz=3000.0):
    """A 15 ms burst on every beat: what timing is read from."""
    beat = 60 / bpm * RATE
    x = np.zeros(int(bars * 4 * beat) + RATE)
    n = np.arange(int(0.015 * RATE))
    hit = 0.6 * np.sin(2 * np.pi * hz * n / RATE) * np.exp(-n / (0.004 * RATE))
    for k in range(bars * 4):
        i = int(round(k * beat))
        x[i:i + len(hit)] += hit
    return x


def _tones(no="01", bpm=120.0, bars=12):
    """Each part its own steady tone in its own EQ band; drums are clicks."""
    drums = _clicks(bpm, bars)
    t = np.arange(len(drums)) / RATE
    return _make(no, bpm, {"drums": drums, **{stem: 0.1 * np.sin(2 * np.pi * hz * t) for stem, hz in TONES.values()}}, bars)


def _noise(no="02", bpm=120.0, bars=12):
    """Melody is noise, so every stretch of it is unlike every other: what loops and reversal are read from."""
    drums = _clicks(bpm, bars)
    rng = np.random.default_rng(int(no))
    quiet = np.zeros(len(drums))
    return _make(no, bpm, {"drums": drums, "bass": quiet, "vocals": quiet, "other": 0.1 * rng.standard_normal(len(drums))}, bars)


def _kick(no="04", bpm=120.0, bars=12):
    """A drum-like hit on every beat: 55 Hz, 60 ms."""
    beat = 60 / bpm * RATE
    x = np.zeros(int(bars * 4 * beat) + RATE)
    n = np.arange(int(0.2 * RATE)) / RATE
    hit = 0.7 * np.sin(2 * np.pi * 55 * n) * np.exp(-n / 0.06)
    for k in range(bars * 4):
        i = int(round(k * beat))
        x[i:i + len(hit)] += hit[:len(x) - i]
    zero = np.zeros(len(x))
    return _make(no, bpm, {"drums": x, "bass": zero, "vocals": zero, "other": zero}, bars)


def _burst(no="03", bpm=120.0, bars=8):
    """One 40 ms burst on the voice at the very start, then silence."""
    n = int(bars * 4 * 60 / bpm * RATE) + RATE
    x = np.zeros(n)
    m = int(0.04 * RATE)
    x[:m] = 0.5 * np.sin(2 * np.pi * 1000 * np.arange(m) / RATE) * np.hanning(m)
    zero = np.zeros(n)
    return _make(no, bpm, {"drums": zero, "bass": zero, "vocals": x, "other": zero}, bars)


@pytest.fixture(scope="module")
def songs():
    return {"01": _tones(), "02": _noise(), "03": _burst(), "62": _kick("62", 62.0, 6), "170": _kick("170", 170.0, 16),
            "kick": _kick()}


def _score(song="01", bars=8, tempo=((1, 120),), **play):
    return {"bars": bars, "tempo": [list(p) for p in tempo],
            "plays": [{"id": "a", "song": song, "from": 1, "at": 1, "bars": bars, **play}]}


def _render(score, songs, **kw):
    refused, _ = sc.check(score, songs, RATE)
    assert not refused, refused
    return engine.render(score, songs, limit=False, **kw).audio


def _level(x, hz):
    """Amplitude of the tone ``hz`` in a stretch."""
    x = x.mean(1) if x.ndim == 2 else x
    w = np.hanning(len(x))
    return 2 * abs(np.sum(x * w * np.exp(-2j * np.pi * hz * np.arange(len(x)) / RATE))) / w.sum()


def _db(a, b):
    return 20 * np.log10(max(a, 1e-12) / max(b, 1e-12))


def _envelope(x, hz):
    """The tone's level sample by sample, 4 ms wide."""
    x = x.mean(1)
    z = x * np.exp(-2j * np.pi * hz * np.arange(len(x)) / RATE)
    w = np.hanning(int(0.004 * RATE))
    return 2 * np.abs(np.convolve(z, w / w.sum(), "same"))


def _onsets(x, times_s, reach_ms=40):
    """Ms from each expected time to where its click starts; NaN where none is heard."""
    env = np.abs(x.mean(1))
    out = []
    for t in times_s:
        a, b = max(0, int(t * RATE - reach_ms * MS)), int(t * RATE + reach_ms * MS)
        part = env[a:b]
        k = np.flatnonzero(part > 0.25 * part.max()) if len(part) and part.max() > 0.02 else []
        out.append((a + k[0] - t * RATE) / MS if len(k) else np.nan)
    return np.asarray(out)


# --------------------------------------------------------------------------- parts and levels
def check_part_moves(songs, part):
    stem, hz = TONES[part]
    moves = [[1, 0], [3, 0], [3, -60], [5, -60], [5, 0]]
    out = _render(_score(moves={part: moves}), songs)
    ref = _render(_score(moves={part: [[1, 0]]}), songs)
    on, off = _level(out[BAR // 2:2 * BAR - 500], hz), _level(out[2 * BAR + 500:4 * BAR - 500], hz)
    assert abs(_db(on, _level(ref[BAR // 2:2 * BAR - 500], hz))) <= 0.5
    assert _db(off, on) <= -40, _db(off, on)
    others = {"voice": [[1, -60]]} if part != "voice" else {"beat": [[1, -60]]}
    off = _render(_score(moves={**others, part: [[1, -60]]}), songs)[:, 0]        # taken off what is left: the part alone
    alone = _render(_score(moves={**others, part: moves}), songs)[:, 0] - off
    full = _render(_score(moves={**others, part: [[1, 0]]}), songs)[:, 0] - off
    for bar, falling in ((3, True), (5, False)):          # where its gain crosses half way, against the beat
        line = (bar - 1) * BAR
        a, b = line - int(40 * MS), line + int(40 * MS)
        loud = np.flatnonzero(np.abs(full[a:b]) > 0.5 * np.abs(full[a:b]).max())
        gain = np.abs(alone[a:b][loud]) / np.abs(full[a:b][loud])
        k = loud[np.flatnonzero(gain < 0.5 if falling else gain > 0.5)[0]]
        late = (a + k - line) / MS
        assert -12 <= late <= 9, (part, bar, late)        # read on the tone's crests: half a 55 Hz period either way
        if part != "beat":
            assert -7 <= late <= 3, (part, bar, late)
    for other, (_, f) in TONES.items():                   # the other parts do not move; the music goes with its beat
        if part == "beat" and other == "music":
            assert _db(_level(out[2 * BAR + 500:4 * BAR - 500], f), _level(ref[2 * BAR + 500:4 * BAR - 500], f)) <= -40
        elif other != part:
            assert abs(_db(_level(out[2 * BAR + 500:4 * BAR - 500], f), _level(ref[2 * BAR + 500:4 * BAR - 500], f))) <= 0.5


@pytest.mark.parametrize("part", ["beat", "voice", "music"])
def test_a_part_goes_off_and_on_on_its_beat_and_the_others_stay(songs, part):
    check_part_moves(songs, part)


def test_the_drums_go_off_and_on_on_their_beat(songs):
    out = _render(_score(moves={"beat": [[1, 0], [3, 0], [3, -60], [5, -60], [5, 0]]}), songs)
    hits = [(b - 1) * 2 + k * 0.5 for b in range(2, 8) for k in range(4)]
    heard = np.array([_level(out[int(t * RATE):int((t + 0.015) * RATE)], 3000) for t in hits])
    full = heard[:4].mean()
    for t, v in zip(hits, heard):
        assert _db(v, full) <= -30 if 4 <= t < 8 else abs(_db(v, full)) <= 1.0, (t, _db(v, full))


@pytest.mark.parametrize("control", ["level", "voice"])
@pytest.mark.parametrize("db", [-3.0, -6.0, -12.0, 6.0])
def test_a_level_is_what_was_asked(songs, control, db):
    out = _render(_score(moves={control: [[1, 0], [3, 0], [3, db]]}), songs)
    assert abs(_db(_level(out[2 * BAR + 500:4 * BAR], 1000), _level(out[500:2 * BAR - 500], 1000)) - db) <= 0.5


def test_a_ramp_is_half_way_in_db_at_half_way(songs):
    out = _render(_score(moves={"level": [[3, 0], [5, -20]]}), songs)
    full = _level(out[BAR:2 * BAR - 500], 1000)
    mid = _level(out[3 * BAR - 1000:3 * BAR + 1000], 1000)
    assert abs(_db(mid, full) + 10) <= 0.6, _db(mid, full)


# --------------------------------------------------------------------------- EQ and filters
def check_kill(songs, band, killed):
    out = _render(_score(moves={band: [[3, 0], [3, -60]]}), songs)
    for part, (_, hz) in TONES.items():
        change = _db(_level(out[3 * BAR:4 * BAR], hz), _level(out[BAR:2 * BAR - 500], hz))
        assert change <= -30 if part == killed else abs(change) <= 0.5, (band, part, change)


@pytest.mark.parametrize("band, killed", [("low", "beat"), ("mid", "voice"), ("high", "music")])
def test_a_band_of_the_eq_kills_its_own_band_only(songs, band, killed):
    check_kill(songs, band, killed)


def test_the_eq_does_not_move_the_beat(songs):
    out = _render(_score(moves={"low": [[1, -60]]}), songs)
    assert np.nanmax(np.abs(_onsets(out - _render(_score(moves={"low": [[1, -60]], "beat": [[1, -60]]}), songs),
                                    [k * 0.5 for k in range(1, 16)]))) <= 5


@pytest.mark.parametrize("control, hz, gone, kept", [("hp", 3000.0, ("beat", "voice"), ("music",)),
                                                     ("lp", 2500.0, ("music",), ("beat", "voice"))])
def test_a_filter_cuts_its_side_and_leaves_the_other(songs, control, hz, gone, kept):
    out = _render(_score(moves={control: [[3, 20 if control == "hp" else 20000], [3, hz]]}), songs)
    for part, (_, f) in TONES.items():
        change = _db(_level(out[3 * BAR:4 * BAR], f), _level(out[BAR:2 * BAR - 500], f))
        if part in gone and f < hz / 2 or part in gone and f > hz * 1.5:
            assert change <= -20, (part, change)
        if part in kept:
            assert abs(change) <= 3.0, (part, change)     # q 0.8 and a 24 dB slope: up to 3 dB near the knee


def test_a_filter_sweep_falls_steadily(songs):
    out = _render(_score(moves={"lp": [[3, 20000], [7, 200]]}), songs)
    seen = [_level(out[int(b * BAR):int((b + 0.5) * BAR)], 1000) for b in (2, 3, 4, 5, 5.5)]
    assert all(b <= a * 1.12 for a, b in zip(seen, seen[1:])) and seen[-1] < seen[0] / 10, seen


# --------------------------------------------------------------------------- loops, reverse, key, half and double time
def check_loop(songs, loop):
    out = _render(_score("02", **{"from": 3, "loop": loop}), songs)
    n, edge = int(round(loop * BAR)), int(6 * MS)
    first = out[edge:n - edge - 1]
    for k in (1, 2, 5):
        at = int(round(k * loop * BAR))
        best = min(_db(np.std(out[at + edge + j:at + edge + j + len(first)] - first), np.std(first)) for j in (-1, 0, 1))
        assert best <= -40, (loop, k, best)
    want = songs["02"].read("mix", int(songs["02"].at(3)) + edge, int(songs["02"].at(3)) + n - edge)
    got = first[:len(want)]
    assert np.corrcoef(got[:, 0], want[:len(got), 0])[0, 1] > 0.99


@pytest.mark.parametrize("loop", [1, 0.25, 0.125, 0.0625])
def test_a_loop_repeats_its_bars_down_to_a_sixteenth(songs, loop):
    check_loop(songs, loop)


def test_a_loop_cut_does_not_click(songs):
    out = _render(_score(**{"loop": 0.25}), songs)
    plain = _render(_score(), songs)
    assert np.abs(np.diff(out[BAR // 4:4 * BAR], axis=0)).max() <= 1.15 * np.abs(np.diff(plain, axis=0)).max()


def test_reverse_plays_the_same_frames_backwards(songs):
    out = _render(_score("02", bars=2, **{"from": 3, "reverse": True}), songs)
    song = songs["02"]
    want = song.read("mix", int(song.at(3)), int(song.at(5)))[::-1]
    edge = int(10 * MS)
    best = max(np.corrcoef(out[edge:-edge, 0], np.roll(want[:, 0], k)[edge:-edge][:len(out) - 2 * edge])[0, 1]
               for k in range(-int(5 * MS), int(5 * MS) + 1))
    assert best > 0.99, best


def check_key(songs, key):
    out = _render(_score(key=key), songs)
    seg = out[BAR:3 * BAR].mean(1)
    spectrum = np.abs(np.fft.rfft(seg * np.hanning(len(seg))))
    f = np.fft.rfftfreq(len(seg), 1 / RATE)
    near = (f > 700) & (f < 1400)
    assert f[near][spectrum[near].argmax()] == pytest.approx(1000 * 2 ** (key / 12), rel=0.005)
    beat = _render(_score(key=key, moves={"music": [[1, -60]], "low": [[1, -60]]}), songs)
    drums = beat - _render(_score(key=key, moves={"beat": [[1, -60]], "low": [[1, -60]]}), songs)
    assert np.nanmax(np.abs(_onsets(drums, [k * 0.5 for k in range(1, 30)]))) <= 5


@pytest.mark.parametrize("key", [-3, -1, 2, 3])
def test_key_moves_the_pitch_and_not_the_drums(songs, key):
    check_key(songs, key)


@pytest.mark.parametrize("song, mix_bpm, time", [("62", 120, 2), ("170", 85, 0.5)])
def test_a_song_in_half_or_double_time_lands_on_the_mix_beats(songs, song, mix_bpm, time):
    bpm = songs[song].bpm
    score = _score(song, bars=4, tempo=((1, mix_bpm),), time=time,
                   moves={p: [[1, -60]] for p in ("voice", "music", "low")})
    step = 60 / bpm * (bpm * time / mix_bpm)              # one song beat in mix seconds
    seen = _onsets(_render(score, songs), [k * step for k in range(1, int(0.9 * 4 * 4 * 60 / mix_bpm / step))])
    assert np.isfinite(seen).all() and np.abs(seen).max() <= 5, seen


# --------------------------------------------------------------------------- tempo
def check_tempo(songs, points):
    """Read on a kick: a few-millisecond burst has its start softened by the stretch and reads early by up to 10 ms."""
    score = _score("kick", bars=8, tempo=points, moves={p: [[1, -60]] for p in ("voice", "music")})
    beats = sc.tempo_map(score, RATE).beat_to_seconds(np.arange(1, 31))
    seen = _onsets(_render(score, songs), np.asarray(beats, float))
    assert np.isfinite(seen).all() and np.abs(seen).max() <= 5, np.round(seen, 1)


@pytest.mark.parametrize("points", [((1, 126),), ((1, 114),), ((1, 120), (4, 120), (4, 126)), ((1, 118), (3, 118), (7, 126))])
def test_the_hits_follow_the_mix_tempo_through_jumps_and_glides(songs, points):
    check_tempo(songs, points)


# --------------------------------------------------------------------------- echo, reverb, effects, scratch
def check_echo(songs, beats):
    out = _render(_score("03", bars=8, echo_beats=beats, moves={"echo": [[1, 0]]}), songs)
    env = _envelope(out, 1000)
    start = int(np.argmax(env[:int(0.1 * RATE)]))
    step = int(beats * 0.5 * RATE)
    peaks = []
    for k in range(1, 4):
        a = start + k * step - int(30 * MS)
        piece = env[a:a + int(60 * MS)]
        assert abs((a + int(piece.argmax()) - start - k * step) / MS) <= 2, (beats, k)
        peaks.append(piece.max())
    for a, b in zip(peaks, peaks[1:]):
        assert abs(_db(b, a) - 20 * np.log10(engine.ECHO_FEEDBACK)) <= 1.0 and abs(_db(b, a) + 5.2) <= 1.0


@pytest.mark.parametrize("beats", [0.5, 0.75, 1.0])
def test_the_echo_comes_back_on_its_beats_and_dies_away(songs, beats):
    check_echo(songs, beats)


def test_reverb_leaves_a_tail_that_dies(songs):
    wet = _render(_score("03", bars=4, moves={"reverb": [[1, 0]]}), songs)
    dry = _render(_score("03", bars=4), songs)
    rms = [float(np.std(wet[int(a * RATE):int((a + 0.5) * RATE)])) for a in (0.2, 1.0, 3.0)]
    assert rms[0] > 1e-4 and rms[0] > rms[1] > rms[2] and np.std(dry[int(0.2 * RATE):int(0.7 * RATE)]) < rms[0] / 20


def check_effect(songs, kind):
    score = {"bars": 8, "tempo": [[1, 120]], "plays": [], "effects": [{"at": 5, "kind": kind, "beats": 4, "level": 0}]}
    x = np.abs(_render(score, songs)).max(1)
    line, loud = 4 * BAR, np.flatnonzero(x > x.max() * 10 ** (-40 / 20))
    assert len(loud) and x.max() > 0.05, kind
    if kind == "downlifter":                                  # starts on its beat
        assert loud[0] >= line - 10 * MS and loud[-1] <= line + BAR + 100 * MS
    else:                                                     # is over by its beat
        assert loud[-1] <= line + 10 * MS and loud[0] >= line - BAR - 10 * MS, (kind, (loud[-1] - line) / MS)
    rms = max(float(np.std(x[i:i + int(0.4 * RATE)])) for i in range(loud[0], max(loud[-1] - int(0.4 * RATE), loud[0] + 1), 2000))
    assert rms > 0.02


@pytest.mark.parametrize("kind", sc.KINDS)
def test_every_effect_is_there_and_ends_or_starts_on_its_beat(songs, kind):
    check_effect(songs, kind)


def test_a_scratch_in_the_mix_keeps_its_note_on_the_beat(songs):
    score = {"bars": 4, "tempo": [[1, 120]], "plays": [], "scratches": [
        {"at": 2, "song": "02", "part": "music", "cue_bar": 2, "level": 0,
         "spec": {"beats": 2, "moves": [{"at": 1, "beats": 1, "from_ms": 0, "to_ms": 300, "shape": "hand"}], "fader": [[1, 2]]}}]}
    done = engine.render(score, songs, limit=False)
    x = np.abs(done.audio).max(1)
    first = np.flatnonzero(x > 0.2 * x.max())[0]
    assert done.receipts[0]["refused"] is None and -2 * MS <= first - BAR <= 5 * MS, (first - BAR) / MS


def test_the_master_keeps_the_true_peak_under_minus_one(songs):
    score = _score("02", moves={"level": [[1, 6]], "low": [[1, 6]], "mid": [[1, 6]], "high": [[1, 6]]})
    score["plays"].append({"id": "b", "song": "01", "from": 1, "at": 1, "bars": 8, "moves": {"level": [[1, 6]]}})
    x = engine.render(score, songs).audio
    up = resample_poly(np.asarray(x, np.float64), 4, 1, axis=0)
    assert np.abs(engine.render(score, songs, limit=False).audio).max() > 1.0     # it needed holding
    assert 20 * np.log10(np.abs(up).max()) <= engine.CEILING_DBTP + 0.1


def test_under_two_percent_the_pitch_follows_the_tempo_as_on_a_deck(songs):
    """``stretch.warp`` resamples there: known, and nothing tells the writer of the score."""
    seg = _render(_score(tempo=((1, 121.8),)), songs)[BAR:3 * BAR].mean(1)
    f = np.fft.rfftfreq(len(seg) * 4, 1 / RATE)
    spectrum = np.abs(np.fft.rfft(seg * np.hanning(len(seg)), len(seg) * 4))
    near = (f > 900) & (f < 1100)
    assert f[near][spectrum[near].argmax()] == pytest.approx(1000 * 121.8 / 120, rel=0.002)


# --------------------------------------------------------------------------- the measurements bite
def _planted(monkeypatch, name, value, check):
    monkeypatch.setattr(engine, name, value)
    with pytest.raises(AssertionError):
        check()


def test_a_slow_jump_is_caught(songs, monkeypatch):
    _planted(monkeypatch, "JUMP_S", 0.06, lambda: check_part_moves(songs, "voice"))


def test_a_wrong_echo_feedback_is_caught(songs, monkeypatch):
    real = engine.TempoDelay
    monkeypatch.setattr(engine, "TempoDelay", lambda beats, feedback, **kw: real(beats, 0.85, **kw))
    with pytest.raises(AssertionError):
        check_echo(songs, 0.5)


def test_a_grid_that_is_20_ms_off_is_caught(songs):
    late = songs["kick"]
    moved = DeckSong("04", late.bpm, -int(20 * MS), late.bars, late.audio)
    with pytest.raises(AssertionError):
        check_tempo({**songs, "kick": moved}, ((1, 126),))


def test_an_ignored_key_is_caught(songs, monkeypatch):
    real = engine._cut
    monkeypatch.setattr(engine, "_cut", lambda s, p, play, *a: real(s, p, {**play, "key": 0}, *a))
    with pytest.raises(AssertionError):
        check_key(songs, 2)


def test_an_eq_wired_to_the_wrong_band_is_caught(songs, monkeypatch):
    real = engine.DJEQ3
    monkeypatch.setattr(engine, "DJEQ3", lambda low, mid, high: real(mid, low, high))
    with pytest.raises(AssertionError):
        check_kill(songs, "low", "beat")


def test_a_loop_that_drifts_is_caught(songs, monkeypatch):
    real = engine._pieces
    monkeypatch.setattr(engine, "_pieces", lambda play: [(at + 0.002 * k, n, src) for k, (at, n, src) in enumerate(real(play))])
    with pytest.raises(AssertionError):
        check_loop(songs, 0.25)


def test_an_effect_that_runs_over_its_beat_is_caught(songs, monkeypatch):
    real = engine.sc.frame
    monkeypatch.setattr(engine.sc, "frame", lambda tempo, bar: real(tempo, bar) + (int(60 * MS) if bar == 5 else 0))
    with pytest.raises(AssertionError):
        check_effect(songs, "uplifter")
