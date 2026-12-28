"""The booth plays what the score says: places, levels, loops, tempo, and refusals (synthetic songs, DJAI-556)."""

import numpy as np
import pytest

from djai.lean.booth import engine, score as sc
from djai.lean.booth.song import DeckSong
from booth_three import three  # noqa: E402

RATE = 44100


def _song(no="01", bpm=120.0, bars=16, tone=440.0):
    beat = 60 / bpm * RATE
    n = int(bars * 4 * beat) + RATE
    t = np.arange(n) / RATE
    drums = np.zeros(n)
    for k in range(bars * 4):
        i = int(round(k * beat))
        m = min(4000, n - i)
        drums[i:i + m] += (0.8 if k % 4 == 0 else 0.4) * np.sin(2 * np.pi * 60 * t[:m]) * np.exp(-t[:m] / 0.02)
    parts = {"drums": drums, "bass": 0.1 * np.sin(2 * np.pi * 80 * t), "vocals": 0.1 * np.sin(2 * np.pi * tone * 2 * t),
             "other": 0.1 * np.sin(2 * np.pi * tone * t)}
    audio = {k: np.stack((v, v), 1).astype(np.float32) for k, v in parts.items()}
    audio["mix"] = sum(audio.values())
    audio |= three(audio)
    return DeckSong(no, bpm, 0, bars, audio)


def _score(**play):
    return {"bars": 8, "tempo": [[1, 120]], "plays": [{"id": "a", "song": "01", "from": 1, "at": 1, "bars": 8, **play}]}


def _tone(x, hz):
    x = x.mean(1)
    t = np.arange(len(x)) / RATE
    return 2 * abs(np.mean(x * np.exp(-2j * np.pi * hz * t)))


@pytest.fixture(scope="module")
def songs():
    return {"01": _song(), "02": _song("02", 126.0, tone=550.0)}


def test_a_song_left_alone_is_its_own_mix(songs):
    out = engine.render(_score(), songs, limit=False).audio
    want = songs["01"].read("mix", 0, len(out)) * 10 ** (songs["01"].trim_db / 20)
    assert np.abs(out[300:-300] - want[300:-300]).max() < 1e-4


def test_a_part_goes_off_and_comes_back_on_its_beat(songs):
    s = _score(moves={"voice": [[1, 0], [3, 0], [3, -120], [5, -120], [5, 0]]})
    out, gain = engine.render(s, songs, limit=False).audio, 10 ** (songs["01"].trim_db / 20)
    bar = 2 * RATE
    assert _tone(out[2 * bar + 300:4 * bar - 600], 880) < 1e-4 * gain
    assert _tone(out[4 * bar:5 * bar], 880) == pytest.approx(0.1 * gain, rel=0.02)
    assert _tone(out[2 * bar + 300:4 * bar - 600], 440) == pytest.approx(0.1 * gain, rel=0.02)


def test_a_loop_repeats_the_same_beats_without_a_click(songs):
    out = engine.render(_score(**{"from": 5, "loop": 0.25}), songs, limit=False).audio
    beat = RATE // 2
    assert np.abs(out[beat + 300:2 * beat - 300] - out[5 * beat + 300:6 * beat - 300]).max() < 1e-3
    step = np.abs(np.diff(out[:, 0]))
    assert step[beat - 400:beat + 100].max() < 1.5 * step.max()


def test_a_song_at_another_tempo_lands_on_the_beats_of_the_mix(songs):
    s = {"bars": 8, "tempo": [[1, 120]], "plays": [{"id": "b", "song": "02", "from": 1, "at": 1, "bars": 8}]}
    x = np.abs(engine.render(s, songs, limit=False).audio.mean(1))
    for k in range(1, 31):
        i = k * RATE // 2
        seen = i - 400 + int(np.argmax(x[i - 400:i + 900] > 0.35 * x[i - 400:i + 900].max()))
        assert abs(seen - i) < 0.012 * RATE, k


def test_some_bars_sound_as_in_the_whole_mix(songs, tmp_path):
    s = _score(moves={"level": [[2, 0], [6, -12]], "hp": [[4, 20], [7, 900]]})
    s["plays"].append({"id": "b", "song": "02", "from": 3, "at": 4, "bars": 4, "moves": {"beat": [[4, -60], [6, 0]]}})
    whole = engine.render(s, songs, limit=False, cache=tmp_path)
    part = engine.render(s, songs, 5, 7, limit=False, cache=tmp_path)
    a = whole.frames[4]
    assert part.frames[0] == 0 and len(part.audio) == whole.frames[6] - a
    assert np.abs(part.audio[2000:] - whole.audio[a + 2000:a + len(part.audio)]).max() < 2e-3


def test_the_echo_goes_on_after_the_fader_is_shut(songs):
    s = _score(moves={"level": [[4, 0], [4, -120]], "echo": [[3, -120], [3, 0]]}, echo_beats=1)
    out = engine.render(s, songs, limit=False).audio
    assert np.abs(out[6 * RATE + 2000:7 * RATE]).max() > 0.02
    assert np.abs(out[-RATE:]).max() < 0.02


def test_a_tempo_change_moves_the_bar_lines(songs):
    s = _score()
    s["tempo"] = [[1, 120], [5, 120], [5, 126]]
    f = engine.render(s, songs, limit=False).frames
    assert np.diff(f)[:4] == pytest.approx(2 * RATE, abs=1) and np.diff(f)[4:] == pytest.approx(240 / 126 * RATE, abs=1)


@pytest.mark.parametrize("play, word", [
    ({"song": "77"}, "no song"), ({"from": 12}, "has bars 1 to 16"), ({"at": 3}, "do not fit"), ({"key": 5}, "semitones"),
    ({"moves": {"gain": [[1, 0]]}}, "no control"), ({"moves": {"level": [[1, 12]]}}, "values from"),
    ({"moves": {"level": [[9.5, 0]]}}, "outside this play"), ({"loop": 9}, "loop"), ({"foo": 1}, "unknown"),
])
def test_what_cannot_be_played_is_refused_in_words(songs, play, word):
    refused, _ = sc.check(_score(**play), songs)
    assert len(refused) == 1 and word in refused[0]


def test_a_song_far_from_the_tempo_is_refused_and_a_bit_far_is_said(songs):
    s = _score()
    s["tempo"] = [[1, 150]]
    assert "times its speed" in sc.check(s, songs)[0][0]
    s["tempo"] = [[1, 132]]
    assert sc.check(s, songs)[0] == [] and "voices may" in sc.check(s, songs)[1][0]


def test_the_sheet_says_where_the_voice_and_the_drums_are(songs):
    from djai.lean.booth import sheet

    song = songs["01"]
    voice = song.audio["vocals"].copy()
    a, b = int(song.at(3)), int(song.at(5.5))
    voice[:a] = 0
    voice[b:] = 0
    made = DeckSong("09", song.bpm, 0, song.bars, {**song.audio, "vocals": voice})
    m = sheet.measure(made)
    assert m["sung"][1] == "...." and m["sung"][2] == "xxxx" and m["sung"][4] == "xx.." and m["sung"][6] == "...."
    assert m["steps"]["voice"][8] == 0 and m["steps"]["drums"][8] >= 8
    text = sheet.text(m, [{"label": "verse", "start_bar": 2, "end_bar": 5}], 3, 5)
    assert "verse 3-5" in text and text.splitlines()[-1].startswith("5 |")


def test_a_scratch_sits_on_its_bar_and_brings_its_receipt(songs):
    s = _score(moves={"level": [[1, -120], [8.9, -120]]})
    s["scratches"] = [{"at": 3, "song": "01", "part": "voice", "cue_bar": 2, "level": 0, "spec": {
        "beats": 4, "seed": 1, "moves": [{"at": 1, "beats": 0.5, "from_ms": 0, "to_ms": 200, "shape": "hand"},
                                         {"at": 1.5, "beats": 0.5, "from_ms": 200, "to_ms": 0, "shape": "hand"}], "fader": [[1, 2]]}}]
    done = engine.render(s, songs, limit=False)
    x = np.abs(done.audio).max(1)
    assert done.receipts[0]["refused"] is None and done.receipts[0]["scratch"] == 1
    assert x[4 * RATE:int(4.5 * RATE)].max() > 0.02 and x[int(4.6 * RATE):6 * RATE].max() < 1e-3 and x[:4 * RATE - 100].max() < 1e-3


def test_the_beat_keeps_its_pitch_and_its_hits_at_another_tempo(songs):
    """Beat and bass holds the bass, so a tempo move does not move its pitch, as a record's speed would (DJ's need 2)."""
    s = {"bars": 8, "tempo": [[1, 134]], "plays": [{"id": "a", "song": "01", "from": 3, "at": 1, "bars": 8,
         "moves": {p: [[1, -120]] for p in ("voice", "music")}}]}
    out = engine.render(s, songs, limit=False).audio.mean(1)
    middle = out[2 * RATE:12 * RATE]
    spectrum = np.abs(np.fft.rfft(middle * np.hanning(len(middle))))
    peak = np.argmax(spectrum) * RATE / len(middle)
    assert peak == pytest.approx(80, abs=1.0), peak                  # the bass of the file, not 80 x 134/120 = 89 Hz
    loud = np.abs(out)
    for k in range(4, 24):
        i = int(k * 60 / 134 * RATE)
        first = i - 400 + int(np.argmax(loud[i - 400:i + 900] > 0.6 * loud[i - 400:i + 900].max()))
        assert abs(first - i) < 0.015 * RATE, (k, (first - i) / RATE)


@pytest.mark.parametrize("bpm, key", [(120, 3), (120, -3), (132, 0), (108, 0), (130, 2)])
def test_the_other_parts_stay_with_the_drums_when_key_or_tempo_moves(bpm, key):
    """The same kicks in the voice file and in the beat file, stretched by their own settings: what Rubber Band shifts has to be
    taken out again."""
    song = _song()
    song.audio["instrumental"] = song.audio["beat_bass"] = song.audio["drums"]
    song.audio["mix"] = 2 * song.audio["drums"]                            # the voice is then the same kicks
    out = {}
    for part in ("beat", "voice"):
        s = {"bars": 8, "tempo": [[1, bpm]], "plays": [{"id": "a", "song": "01", "from": 2, "at": 1, "bars": 8, "key": key,
             "moves": {k: [[1, -60]] for k in ("voice", "music", "beat") if k != part}}]}
        if part == "voice":
            s["plays"][0]["moves"] = {"music": [[1, -60]], "beat.hp": [[1, 20]]}          # voice with a beat you cannot hear
        x = np.convolve(np.abs(engine.render(s, {"01": song}, limit=False).audio.mean(1)), np.hanning(400), "same")
        out[part] = x
    beat, late = 60 / bpm * RATE, []
    for k in range(2, 28):
        i = int(k * beat)
        a, b = (out[p][i - 900:i + 4000] for p in ("beat", "voice"))
        late.append(np.argmax(np.correlate(np.pad(b, 500), a, "valid")) - 500)
    assert abs(np.median(late)) < 0.0015 * RATE


def test_off_is_silence_and_a_fade_to_it_stays_as_written(songs):
    s = _score(moves={p: [[1, -60]] for p in ("voice", "music")} | {"beat": [[1, 0], [3, 0], [5, -60]]})
    out = engine.render(s, songs, limit=False).audio
    whole = engine.render(_score(moves={p: [[1, -60]] for p in ("voice", "music")}), songs, limit=False).audio
    bar = 2 * RATE
    assert np.abs(out[4 * bar + 4000:6 * bar]).max() < 2e-6
    a, b = (np.sqrt((x[3 * bar:3 * bar + 2000] ** 2).mean()) for x in (out, whole))
    assert 20 * np.log10(a / b) == pytest.approx(-30, abs=1)


def test_a_stop_is_declared_inside_the_mix_and_short(songs):
    assert sc.check({**_score(), "stops": [[4.75, 5]]}, songs) == ([], [])
    for bad in ([[5, 4]], [[1, 6]], [["a", 2]], [[8, 11]]):
        assert "stop" in sc.check({**_score(), "stops": bad}, songs)[0][0]


def test_he_is_told_when_the_pitch_moves_with_the_tempo(songs):
    refused, said = sc.check({**_score(), "tempo": [[1, 121.8]]}, songs)
    assert not refused and "pitch" in said[0] and "26" in said[0]
