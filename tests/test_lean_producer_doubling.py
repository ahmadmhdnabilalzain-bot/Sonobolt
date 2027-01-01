"""An instrument laid under the song's own recorded tune: strokes read on made plucks, placed and levelled by the renderer.
No recordings, nothing heard."""
import numpy as np
import pytest

from djai.lean.booth.song import DeckSong
from djai.lean.producer import doubling, render_mix as desk
from djai.lean.producer import score as sc
from djai.lean.producer import sound_registry as reg
from djai.lean.producer.render import render
from djai.lean.producer.render_parts import Clock

RATE, BPM = 44100, 120.0
BAR = int(4 * 60 / BPM * RATE)
PLAYED = [(0.0, 64.0), (3.0, 67.5), (6.0, 65.0), (8.0, 64.0), (11.5, 62.5), (14.0, 64.0)]    # (sixteenth, MIDI) of each bar


def _pluck(midi: float, seconds: float) -> np.ndarray:
    t = np.arange(int(seconds * RATE)) / RATE
    hz = 440 * 2 ** ((midi - 69) / 12)
    env = np.exp(-t / 0.06) * np.minimum(t / 0.002, 1) * np.clip((seconds - t) / 0.03, 0, 1)
    return sum(np.sin(2 * np.pi * k * hz * t) / k for k in (1, 2, 3)) * env * 0.2


def _line(bars: int) -> np.ndarray:
    out = np.zeros((bars * BAR, 2), np.float32)
    for bar in range(bars):
        for step, midi in PLAYED:
            at = bar * BAR + int(step / 16 * BAR)
            x = _pluck(midi, 0.18)
            out[at:at + len(x)] += x[:len(out) - at, None].astype(np.float32)
    return out


class Song:
    rate, bpm, bars, key, cents, parts = RATE, BPM, 8, "A minor", 0, ("voice", "music", "melody")
    chords, sections, words, tunes = [], [], [], {}

    def __init__(self):
        line, none = _line(8), np.zeros((8 * BAR, 2), np.float32)
        self.song = DeckSong("1", BPM, 0, 8, {"mix": line, "instrumental": line, "beat_bass": none, "vocals": none, "other": line,
                                              "bass": none, "drums": none})

    def facts(self):
        return {"bars": self.bars, "parts": self.parts, "tunes": []}

    def take(self, part, a, b, bpm, stretch=1, pitch=0, **how):
        return self.song.read("other", int(round(self.song.at(a))), int(round(self.song.at(b))))


def _sine(events, rate, values):
    out = np.zeros((int(max(e.start + e.length for e in events) * rate) + rate // 4, 2), np.float32)
    for e in events:
        t = np.arange(int(min(e.length, 0.15) * rate)) / rate
        x = (np.sin(2 * np.pi * 440 * 2 ** ((e.pitch - 69) / 12) * t) * np.exp(-t / 0.1) * e.velocity).astype(np.float32)
        at = int(round(e.start * rate))
        out[at:at + len(x)] += x[:, None]
    return out


@pytest.fixture(autouse=True)
def pluck_sound(monkeypatch):
    reg.sounds()
    monkeypatch.setitem(reg._SOUNDS, "standin.pluck", reg.Sound("standin.pluck", "notes", "lead", "stand-in", _sine, "own synth"))


def test_the_strokes_of_the_recording_are_read_where_they_are_with_their_quarter_tones():
    found = doubling.rows(Song(), 3, 5)
    assert len(found) == 2 * len(PLAYED)
    for (bar, step, length, midi, velocity, semis), (b, (at, wanted)) in zip(found, [(b, p) for b in (1, 2) for p in PLAYED]):
        assert bar == b and abs((step - 1) - at) < 0.15 and abs(midi - wanted) <= 0.2 and 0.4 <= velocity <= 0.95 and semis == 0


def _score(level=0, **under):
    play = {"under": "melody", "song": [3, 5], "from": 1, "to": 5} | under
    return {"style": "house", "bpm": BPM, "bars": 16, "key": "A minor", "cents": 0, "sections": [{"name": "a", "kind": "drop", "from": 1, "to": 17, "energy": 1}],
            "tracks": [{"name": "tune", "part": "melody", "role": "lead", "play": [{"take": [3, 5], "at": 1}, {"take": [3, 5], "at": 3}]},
                       {"name": "under", "sound": "standin.pluck", "level": level, "play": [play]}], "master": {"lufs": -10}}


def test_the_doubling_moves_with_the_take_and_stands_under_it():
    made = render(_score(), Song())
    rows = made.report["tracks"]
    assert rows["tune"]["loudness"] - rows["under"]["loudness"] == pytest.approx(doubling.UNDER_DB, abs=0.3)
    x = np.abs(made.tracks["under"]).max(axis=1)
    clock = Clock(BPM, RATE)
    for bar in (1, 2, 3, 4):
        for step, _ in PLAYED:
            at = clock.frame(bar + step / 16)
            assert x[at:at + int(0.02 * RATE)].max() > 0.2 * x.max(), (bar, step)
    assert x[clock.frame(5) + RATE // 5:].max() < 1e-6          # silent: a finishing filter's own tail stays under -120 dBFS
    louder = render(_score(level=1.5), Song()).report["tracks"]["under"]["loudness"]
    assert louder - rows["under"]["loudness"] == pytest.approx(1.5, abs=0.05)
    assert desk.loudness(made.tracks["under"], RATE) == pytest.approx(rows["under"]["loudness"], abs=0.5)


def test_a_doubling_is_checked_and_never_lies_under_the_singer():
    assert sc.check(_score(), Song().facts()) == []
    for bad, words in ((dict(under="voice"), "never under the singer"), (dict(song=[3, 20]), "under needs"), (dict(octave=5), "octave")):
        assert any(words in line for line in sc.check(_score(**bad), Song().facts())), bad


def test_where_the_songs_figure_is_known_its_agreed_pitches_are_played_on_the_recordings_strokes():
    song = Song()
    song.figure = {"bars": 1, "where": [3], "raw": [[1, 1, 3, "C5", 0.9], [1, 4, 3, "D5-50", 0.8]]}
    found = doubling.rows(song, 3, 5)
    first = [r for r in found if r[0] == 1]
    assert [r[3] for r in first[:2]] == [72.0, 73.5]                           # the figure's, on the strokes read
    assert abs(first[1][1] - 4.0) < 0.15
    assert all(abs(r[3] - 72.5) <= 6 for r in found)                           # the rest are folded to the figure's register
