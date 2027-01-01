"""The bass line tool: the song's own bass read from its stem, placed low and written into a score. Made stems only."""
from __future__ import annotations

import numpy as np
import pytest

from djai.lean.producer import bass_line, score as sc, sound_registry

RATE = 44100
BPM = 120.0
KEYS = ("C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B")


class Song:
    """A made song: ``bars`` is a list of bars, each a list of ``(step 0..15, sixteenths, MIDI pitch)`` on its bass part."""

    def __init__(self, bars, key="C minor", chords=None, sections=None, cents=0, mode=None):
        self.figure = bars
        self.bars, self.key, self.cents, self.bpm, self.rate = len(bars), key, cents, BPM, RATE
        self.chords = chords if chords is not None else [[1.0, key.split()[0] + ("m" if "minor" in key else "")]]
        self.sections = sections or [{"name": "chorus 1", "kind": "chorus", "from": 1, "to": len(bars) + 1}]
        self.mode = mode or {"kind": "major or minor"}
        self.parts = ["voice", "melody", "drums", "bass"]

    def take(self, part, a, b, bpm, **_):
        sixteenth = RATE * 60.0 / bpm / 4
        out = np.zeros((int(round((b - a) * 16 * sixteenth)), 2), np.float32)
        for k, bar in enumerate(self.figure):
            for step, long, pitch in bar:
                if part != "bass":
                    continue
                at = int(round(((k + 1 - a) * 16 + step) * sixteenth))
                n = int(round(long * sixteenth * 0.92))
                if at < 0 or at + n > len(out):
                    continue
                t = np.arange(n) / RATE
                f = 440 * 2 ** ((pitch + self.cents / 100 - 69) / 12)
                y = (np.sin(2 * np.pi * f * t) + 0.5 * np.sin(4 * np.pi * f * t) + 0.25 * np.sin(6 * np.pi * f * t)) * 0.3
                ramp = np.minimum(1, np.minimum(t, t[::-1]) / 0.005)
                out[at:at + n] += (y * ramp)[:, None]
        return out


def minor_song(tonic: int, **kw):
    """i, VI, III, VII in ``tonic`` minor, two notes a bar and a rest in the last one; written an octave over the bass's own."""
    roots = [tonic, tonic + 8, tonic + 3, tonic + 10]
    bars = [[(0, 8, 36 + r % 12), (8, 8, 36 + r % 12)] for r in roots[:3]]
    bars.append([(0, 6, 36 + roots[3] % 12), (12, 4, 36 + roots[3] % 12)])       # steps 6 to 11 rest
    return Song(bars, key=f"{KEYS[tonic]} minor", **kw), [r % 12 for r in roots]


def remix(song, kind="verse", bars=None, energy=0.5, **extra):
    """A remix of one section that takes the song's voice from bar 1 and has a kick."""
    n = bars or song.bars
    return {"bpm": BPM, "bars": 16, "key": song.key, "cents": song.cents, "style": "club",
            "sections": [{"name": "a", "kind": kind, "from": 1, "to": n + 1, "energy": energy},
                         {"name": "rest", "kind": "outro", "from": n + 1, "to": 17, "energy": 0.2}],
            "tracks": [{"name": "kick", "sound": "kick.punch", "play": [{"pattern": "X...X...X...X...", "from": 1, "to": n + 1}]},
                       {"name": "voice", "part": "voice", "play": [{"take": [1, n + 1], "at": 1}]}], **extra}


def notes_of(track):
    """``(remix bar from 1, step from 0, length, MIDI)`` of every note of a track."""
    out = []
    for p in track["play"]:
        for bar, step, long, pitch, _vel in p["notes"]:
            out.append((p["from"] + bar - 1, step - 1, long, sc.midi(pitch)))
    return sorted(out)


def sounding(track, bars):
    """The pitch class of each sixteenth of the remix, None where the track rests."""
    grid = [None] * (bars * 16)
    for bar, step, long, pitch in notes_of(track):
        for k in range(int(round(long))):
            grid[int((bar - 1) * 16 + step) + k] = pitch % 12
    return grid


@pytest.mark.parametrize("tonic", range(12))
def test_the_songs_bass_is_read_in_every_key(tonic):
    song, roots = minor_song(tonic)
    got = bass_line.read(song)
    for bar, root in enumerate(roots):
        assert got.slots[bar * 16 + 2] == root and got.slots[bar * 16 + 13] == root
    assert got.slots[3 * 16 + 8] is None                     # the song rests there
    assert all(w == "song" for s, w in zip(got.slots, got.source) if s is not None)


@pytest.mark.parametrize("tonic", range(12))
def test_every_note_lies_low_and_follows_the_song(tonic):
    song, roots = minor_song(tonic)
    tracks, _ = bass_line.line(remix(song, bars=4), song)
    low = tracks[0]
    for _bar, _step, _long, pitch in notes_of(low):
        assert 28 <= pitch <= 39 and 41.0 < 440 * 2 ** ((pitch - 69) / 12) < 78.0
    grid = sounding(low, 4)
    for bar, root in enumerate(roots):
        assert grid[bar * 16 + 2] == root
    assert grid[3 * 16 + 8] is None                          # the song's rest stays a rest


def test_equal_neighbours_are_one_held_note():
    song, _ = minor_song(0)
    tracks, _ = bass_line.line(remix(song, bars=4), song)
    first_bar = [n for n in notes_of(tracks[0]) if n[0] == 1]
    assert len(first_bar) == 1 and first_bar[0][2] >= 15     # the two half-bar notes of the song are one note


def test_a_note_out_of_the_scale_takes_the_one_before():
    song = Song([[(0, 8, 36), (8, 8, 37)]] * 2, key="C minor")        # Db is not in C minor
    got = bass_line.read(song)
    assert got.slots[:32] == [0.0] * 32


def test_a_quarter_tone_of_the_songs_own_scale_stays():
    mode = {"kind": "quarter tones", "notes": [0, 200, 350, 500, 700, 800, 1000], "tuning_cents": 0}
    song = Song([[(0, 8, 36), (8, 8, 39.5)]] * 2, key="C minor", mode=mode)
    got = bass_line.read(song)
    assert got.slots[12] == pytest.approx(3.5, abs=0.01)


def test_the_chords_speak_where_the_bass_cannot_be_read():
    song = Song([[]] * 4, key="A minor", chords=[[1.0, "Am"], [3.0, "F"]])
    got = bass_line.read(song)
    assert got.slots[0] is None                              # nothing plays: a rest of the song
    tracks, said = bass_line.line(remix(song, bars=4), song)
    grid = sounding(tracks[0], 4)
    assert grid[4] == 9 and grid[2 * 16 + 4] == 5            # a section with a beat gets a bass all the same: the chords
    assert any("chords" in s for s in said)


def test_the_takes_place_and_pitch_are_followed():
    song, roots = minor_song(2)
    score = remix(song, bars=4)
    score["tracks"][1]["play"] = [{"take": [3, 5], "at": 1, "pitch": 2}, {"take": [1, 3], "at": 3, "stretch": 1}]
    grid = sounding(bass_line.line(score, song)[0][0], 4)
    assert grid[2] == (roots[2] + 2) % 12 and grid[16 + 2] == (roots[3] + 2) % 12 and grid[32 + 2] == roots[0]
    score["tracks"][1]["play"] = [{"take": [1, 3], "at": 1, "stretch": 2}]
    grid = sounding(bass_line.line(score, song)[0][0], 4)
    assert grid[2] == grid[16 + 2] == roots[0] and grid[32 + 2] == grid[48 + 2] == roots[1]


def test_without_a_take_the_chorus_of_the_song_is_looped():
    song, roots = minor_song(0, sections=[{"name": "verse 1", "kind": "verse", "from": 1, "to": 3},
                                          {"name": "chorus 1", "kind": "chorus", "from": 3, "to": 5}])
    score = remix(song, kind="drop", bars=4, energy=1.0)
    score["tracks"] = score["tracks"][:1]
    tracks, _ = bass_line.line(score, song)
    grid = sounding(tracks[0], 4)
    assert grid[2] == roots[2] and grid[16 + 2] == roots[3] and grid[32 + 2] == roots[2]


def test_a_section_with_neither_beat_nor_singer_has_no_bass_and_a_why_takes_it_away():
    song, _ = minor_song(0)
    score = remix(song, bars=4)
    tracks, said = bass_line.line(score, song)
    assert all(bar <= 4 for bar, *_ in notes_of(tracks[0]))  # bars 5 to 16 have nothing
    score["sections"][0]["why"] = "no bass: the singer alone"
    tracks, said = bass_line.line(score, song)
    assert tracks == [] and any("the singer alone" in s for s in said)


@pytest.mark.parametrize("style", ("club", "house", "afro_house", "amapiano", "reggaeton"))
def test_each_style_has_two_to_four_shapes_and_a_drop_moves(style):
    assert 2 <= len(bass_line.SHAPES_OF[style]) <= 4
    song, _ = minor_song(7)
    score = {**remix(song, kind="drop", bars=4, energy=1.0), "style": style}
    tracks, _ = bass_line.line(score, song)
    held, _ = bass_line.line({**remix(song, bars=4), "style": style}, song)
    assert notes_of(tracks[0]) != notes_of(held[0])          # the drop has a rhythm of its own
    assert all(long >= 2 for _, _, long, _ in notes_of(tracks[0]))


def test_a_shape_may_be_asked_for_by_section():
    song, _ = minor_song(0)
    score = remix(song, bars=4)
    tracks, _ = bass_line.line(score, song, {"shape": {"a": "offbeat"}})
    assert {(step % 4, long) for _, step, long, _ in notes_of(tracks[0])} == {(2, 2)}
    with pytest.raises(ValueError, match="no shape"):
        bass_line.line(score, song, {"shape": {"a": "wobbly"}})


def test_two_layers_ducked_by_the_kick_and_back_within_a_third_of_a_beat():
    song, _ = minor_song(0)
    tracks, _ = bass_line.line(remix(song, bars=4), song)
    low, top = tracks
    assert (low["name"], top["name"]) == ("bass line", "bass line top")
    for t in tracks:
        assert t["role"] == "bass" and t["duck"]["by"] == "kick" and t["duck"]["beats"] <= 1 / 3
    assert notes_of(low) == notes_of(top)
    cut = next(d for d in top["strip"] if d["kind"] == "eq")
    assert cut["highpass"] >= 100 and cut["lowpass"] <= 600


def test_the_written_score_plays():
    song, _ = minor_song(4)
    score = remix(song, bars=4, bass_line=True)
    out = bass_line.written_out(score, song)
    assert "bass_line" not in out and sc.check(out, {"bars": song.bars, "parts": song.parts, "tunes": []}) == []
    again = bass_line.written_out({**out, "bass_line": True}, song)
    assert [t["name"] for t in again["tracks"]] == [t["name"] for t in out["tracks"]]       # its own tracks are written anew
    assert bass_line.written_out(remix(song, bars=4), song) == remix(song, bars=4)


def test_a_bass_of_his_own_is_refused():
    song, _ = minor_song(4)
    score = remix(song, bars=4, bass_line=True)
    score["tracks"].append({"name": "sub", "sound": "bass.sub", "play": [{"notes": [[1, 1, 4, "E1"]], "bars": 1, "from": 1, "to": 2}]})
    with pytest.raises(ValueError, match="sub"):
        bass_line.written_out(score, song)


@pytest.mark.parametrize("note", (28, 31, 39))
def test_the_low_layer_sounds_its_note_and_the_top_layer_speaks_on_a_small_speaker(note):
    from djai.lean.producer import devices

    song, _ = minor_song(note % 12)
    low, top = bass_line.line(remix(song, bars=4), song)[0]
    for track, check in ((low, "low"), (top, "top")):
        sound = sound_registry.sounds()[track["sound"]]
        values = {**{k: p.default for k, p in sound.params.items()}, **track.get("values", {})}
        y = sound.make([sound_registry.Event(0, 2.0, note, 0.85, 0)], RATE, values)
        x = y[int(0.2 * RATE):int(1.8 * RATE)].mean(1)
        for device in track.get("strip", []):
            if device["kind"] == "eq":
                eq = devices.EQ(**{k: v for k, v in device.items() if k != "kind"}).bind(BPM, RATE)
                x = eq.process(np.stack([x, x], 1))[:, 0]
        power = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2
        f = np.fft.rfftfreq(len(x), 1 / RATE)
        f0 = 440 * 2 ** ((note - 69) / 12)
        if check == "low":
            assert abs(f[power.argmax()] - f0) < 1.0
            assert power[f < f0 * 0.9].sum() < 1e-3 * power.sum()                   # the note is its lowest partial
        else:
            assert power[(f >= 100) & (f < 300)].sum() > 0.5 * power.sum()


def test_the_agent_has_one_tool_and_writes_the_line_into_what_it_plays():
    from djai.lean.producer import agent

    song, _ = minor_song(0)
    said = agent.look(song, [{"tool": "bass_line", "args": {"from": 1, "to": 5}}])
    assert "bar 1: C C C" in said and "could not" not in said
    assert "bass_line" in agent.protocol()
    score = remix(song, bars=4, bass_line=True)
    played = agent.written_out(score, song)
    assert [t["name"] for t in played["tracks"]][-2:] == ["bass line", "bass line top"] and "bass_line" not in played
    assert "bass_line" in score                                  # what it wrote stays short


class Played:
    """A made render: 128 BPM is not needed, the clock is the score's own."""

    def __init__(self, mix):
        self.mix, self.rate = mix, RATE

    def at(self, bar):
        return int(round((bar - 1) * 2.0 * RATE))                 # 120 BPM: a bar is 2 s


def test_the_low_end_between_the_kicks_is_read_by_section():
    t = np.arange(8 * 2 * RATE) / RATE
    mid, low = np.sin(2 * np.pi * 1000 * t), np.sin(2 * np.pi * 49 * t)
    thump = (t % 0.5 < 0.15) * np.sin(2 * np.pi * 55 * t)              # a kick each beat: not counted
    mix = mid + thump + np.where(t < 8, 0.5 * low, 0.05 * low)
    score = {"bpm": BPM, "bars": 8,
             "sections": [{"name": "a", "kind": "drop", "from": 1, "to": 5}, {"name": "b", "kind": "drop", "from": 5, "to": 9},],
             "tracks": [{"name": "kick", "sound": "kick.punch", "play": [{"pattern": "X...X...X...X...", "from": 1, "to": 9}]}]}
    got = bass_line.between_kicks(score, Played(np.stack([mix, mix], 1).astype(np.float32)))
    # the band in the gaps against the whole section, kicks and all: 0.125 of 0.5 + 0.125 + 0.15, and next to nothing
    assert got["a"] == pytest.approx(-7.9, abs=0.8) and got["b"] < -20
    score["tracks"][0]["play"] = [{"pattern": "X...X...X...X...", "from": 1, "to": 5}]
    assert list(bass_line.between_kicks(score, Played(np.stack([mix, mix], 1).astype(np.float32)))) == ["a"]


def test_a_chord_elsewhere_in_the_song_lets_no_stray_note_in():
    song = Song([[(0, 8, 36), (8, 8, 47)]] * 2 + [[(0, 16, 43)]], key="C minor", chords=[[1.0, "Cm"], [3.0, "B"]])
    got = bass_line.read(song)                               # the B chord comes later: B is no note of C minor before it
    assert got.slots[:32] == [0.0] * 32
    song = Song([[(0, 8, 36), (8, 8, 47)]] * 2, key="C minor", chords=[[1.0, "B"]])
    assert bass_line.read(song).slots[12] == 11.0            # the root of the chord sounding there is let through


def bass_bands(style):
    """The two bass tracks of a rendered drop: ``(125 to 355 Hz, 355 to 900 Hz)`` against the whole of them, dB."""
    from djai.lean.producer import render

    song, _ = minor_song(7)
    song.facts = lambda: {"bars": song.bars, "parts": song.parts, "tunes": []}
    song.tunes, song.words, song.groove = {}, [], (0.0,) * 16
    score = {**remix(song, kind="drop", bars=4, energy=1.0), "style": style, "bass_line": True}
    score["tracks"] = score["tracks"][:1]
    got = render.render(bass_line.written_out(score, song), song, bars=(1, 5))
    x = (got.tracks["bass line"] + got.tracks["bass line top"]).mean(axis=1)
    power = np.abs(np.fft.rfft(x)) ** 2
    f = np.fft.rfftfreq(len(x), 1 / RATE)
    return tuple(10 * np.log10(power[(f >= a) & (f < b)].sum() / power.sum()) for a, b in ((140, 355), (355, 900)))


def test_a_drop_has_overtones_in_the_bass_and_the_deep_style_fewer():
    # the released drop bass of the first measured remix: -5.7 dB from 125 to 315 Hz, -14.9 from 400 to 630 Hz
    club, house, afro = (bass_bands(s) for s in ("club", "house", "afro_house"))
    assert -8.5 < club[0] < -3 and club[1] < -12
    assert -8.5 < house[0] < -3 and house[1] < club[1]           # rounder: less above the body
    assert afro[0] < club[0] - 3 and afro[1] < house[1]          # the deep kind
