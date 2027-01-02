"""The bass line tool: the song's own bass read from its stem, placed low and written into a score. Made stems only."""
from __future__ import annotations

import json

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
    low, top = tracks[:2]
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
    low, top = bass_line.line(remix(song, bars=4), song)[0][:2]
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
    assert [t["name"] for t in played["tracks"]][-3:] == ["bass line", "bass line top", "bass line under"] and "bass_line" not in played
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
    score = {**remix(song, kind="drop", bars=4, energy=1.0), "style": style, "bass_line": {"level": False}}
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


@pytest.mark.parametrize("note", (28, 31, 36))
def test_the_overtones_lay_no_third_or_seventh_on_the_singer(note):
    song, _ = minor_song(note % 12)
    top = bass_line.line(remix(song, bars=4), song)[0][1]
    sound = sound_registry.sounds()[top["sound"]]
    values = {**{k: p.default for k, p in sound.params.items()}, **top["values"]}
    y = sound.make([sound_registry.Event(0, 2.0, note, 0.85, 0)], RATE, values)[int(0.3 * RATE):int(1.8 * RATE)].mean(1)
    power = np.abs(np.fft.rfft(y * np.hanning(len(y)))) ** 2
    f = np.fft.rfftfreq(len(y), 1 / RATE)
    f0 = 440 * 2 ** ((note - 69) / 12)
    at = {k: power[np.abs(f - k * f0) < 4].sum() for k in (2, 3, 4, 5, 7)}
    assert at[3] > 0.05 * at[2]                              # still a bass with overtones
    assert max(at[5], at[7]) < 1e-3 * at[2]


# ---- the level step: found from the room before the kicks, as the gate reads it ---------------------------------------

BEAT = int(0.5 * RATE)                                     # 120 BPM


def levels(score):
    """``{remix bar: dB}`` the written level move of the bass tracks takes from that bar on."""
    low, *others = (t for t in score["tracks"] if t["name"].startswith("bass line"))
    assert all(t["moves"] == low["moves"] for t in others) and all(p[2:] in ([], ["hold"]) for p in low["moves"]["level"])
    return {int(p[0]): p[1] for p in low["moves"]["level"]}


def drop_score(**more):
    song, _ = minor_song(0)
    score = remix(song, bars=4, kind="drop", energy=1.0, bass_line=True, **more)
    score["tracks"] = score["tracks"][:1]
    score["sections"] = [{"name": "a", "kind": "drop", "from": 1, "to": 5, "energy": 1.0},
                         {"name": "rest", "kind": "outro", "from": 5, "to": 17, "energy": 0.2}]
    return song, score


def made(bass_amp=0.1, ducked=True, kick_amp=0.5, mids=0.0):
    """A made render of four bars: a kick on every beat, a held low note beside it (silent under the kick when ducked)."""
    t = np.arange(4 * 2 * RATE) / RATE
    into = t % 0.5
    kick = kick_amp * np.sin(2 * np.pi * 60 * into) * np.exp(-into / 0.05)
    bass = bass_amp * np.sin(2 * np.pi * 41 * t) * (np.clip((into - 0.12) / 0.05, 0, 1) if ducked else 1.0)
    stereo = lambda x: np.stack([x, x], 1).astype(np.float32)
    other = mids * np.sin(2 * np.pi * 1000 * t)
    played = Played(stereo(kick + bass + other))
    played.tracks = {"kick": stereo(kick), "bass line": stereo(bass), "bass line top": stereo(0 * bass), "pad": stereo(other)}
    return played


def room(played, db):
    """The 100 ms before a kick under 120 Hz against the average, with the bass turned ``db``."""
    from djai.lean.producer import devices_room

    x = played.tracks["kick"] + 10 ** (db / 20) * played.tracks["bass line"]
    kicks = np.arange(1, 16) * BEAT
    return devices_room.before_kicks(x, [(0, len(x))], kicks, RATE)["under_120"]


def studio(played):
    """A made render that does what the written level says, to the bass track and the mix alike."""
    def render(score, material):
        moves = next((t.get("moves", {}).get("level") for t in score["tracks"] if t["name"] == "bass line"), None)
        g = np.float32(10 ** ((moves[0][1] if moves else 0.0) / 20))
        bass = played.tracks["bass line"]
        out = Played(played.mix + (g - 1) * bass)
        out.tracks = {**played.tracks, "bass line": g * bass}
        return out
    return render


def level_of(score, song, played):
    flat = bass_line.written_out({**score, "bass_line": {"level": False}}, song)
    return bass_line.levelled(flat, song, studio(played))


def test_the_bass_is_raised_until_the_room_before_the_kick_is_full_enough():
    song, score = drop_score()
    played = made(bass_amp=0.05)
    assert room(played, 0) < -6.5                                     # as written it would be the gate's fault
    out, said = level_of(score, song, played)
    db = levels(out)[1]
    assert room(played, db) == pytest.approx(bass_line.ROOM_AIM_DB, abs=0.4)
    assert any(s.startswith("a:") and "before the kicks" in s for s in said)
    assert sc.check(out, {"bars": song.bars, "parts": song.parts, "tunes": []}) == []


def test_a_bass_that_would_swallow_the_kick_is_stopped_at_the_attack_floor():
    from djai.lean.producer.devices_master import attack_db

    song, score = drop_score()
    played = made(bass_amp=0.12, ducked=False)
    db = levels(level_of(score, song, played)[0])[1]
    x = played.tracks["kick"] + 10 ** (db / 20) * played.tracks["bass line"]
    assert attack_db(np.asarray(x, np.float64), np.arange(1, 16) * BEAT, RATE) >= bass_line.ATTACK_FLOOR_DB - 0.3
    assert room(played, db) < bass_line.ROOM_AIM_DB                    # the floor held before the aim was reached


def test_a_bass_too_quiet_beside_the_kick_is_raised_however_full_the_room_reads():
    song, score = drop_score()
    played = made(bass_amp=0.01, kick_amp=0.9)
    db = levels(level_of(score, song, played)[0])[1]
    assert db == pytest.approx(bass_line.MOST_UP_DB, abs=0.1)


def test_written_out_measures_once_for_a_score(monkeypatch):
    song, score = drop_score()
    calls = []
    played = made()
    render = studio(played)
    monkeypatch.setattr(bass_line, "_render", lambda score, material: calls.append(1) or render(score, material))
    first = bass_line.written_out(score, song)
    made_once = len(calls)
    assert "level" in first["tracks"][-1]["moves"] and bass_line.written_out(score, song) == first and len(calls) == made_once <= 2
    flat = bass_line.written_out({**score, "bass_line": {"level": False}}, song)
    assert len(calls) == made_once and all("moves" not in t for t in flat["tracks"])


def test_a_score_that_cannot_be_played_keeps_its_bass_unlevelled():
    song, score = drop_score()

    def broken(score, material):
        raise RuntimeError("no audio")

    flat = bass_line.written_out({**score, "bass_line": {"level": False}}, song)
    out, said = bass_line.levelled(flat, song, broken)
    assert all("moves" not in t for t in out["tracks"]) and any("not levelled" in s for s in said)


def test_the_low_end_of_a_section_without_a_kick_is_read_whole():
    t = np.arange(4 * 2 * RATE) / RATE
    mix = (np.sin(2 * np.pi * 1000 * t) + 0.5 * np.sin(2 * np.pi * 49 * t)).astype(np.float32)
    got = bass_line._whole_section({"bpm": BPM, "bars": 4}, Played(np.stack([mix, mix], 1)), 1, 5)
    assert got == pytest.approx(-7.0, abs=0.5)                                                   # 0.125 of 0.625


@pytest.mark.parametrize("clap, wanted", ((False, -13.8), (True, -9.5)))
def test_a_section_without_a_kick_is_read_whole_and_aimed_by_what_sounds_there(clap, wanted):
    song, score = drop_score()
    score["sections"] = [{"name": "b", "kind": "verse", "from": 1, "to": 5, "energy": 0.5},
                         {"name": "rest", "kind": "outro", "from": 5, "to": 17, "energy": 0.2}]
    score["tracks"] = [{"name": "voice", "part": "voice", "play": [{"take": [1, 5], "at": 1}]}]
    if clap:                                                          # a beat without a kick: the singer is not alone
        score["tracks"].append({"name": "clap", "sound": "clap.tight", "play": [{"pattern": "....X.......X...", "from": 1, "to": 5}]})
    t = np.arange(4 * 2 * RATE) / RATE
    low, other = (0.2 * np.sin(2 * np.pi * f * t) for f in (49, 1000))
    stereo = lambda x: np.stack([x, x], 1).astype(np.float32)
    played = Played(stereo(low + other))
    played.tracks = {"bass line": stereo(low), "bass line top": stereo(0 * low), "pad": stereo(other)}
    out, said = level_of(score, song, played)
    # as much other sound as bass: -10 with a beat wants 9.5 dB off; -14 under the singer alone wants 13.8, past the 12 dB
    assert levels(out)[1] == pytest.approx(wanted, abs=0.4) and any(("without a kick" if clap else "singer alone") in x for x in said)


# ---- held to the next beat -------------------------------------------------------------------------------------------

def spans(track, bars=1):
    return [(int(step), int(step + long)) for bar, step, long, _ in notes_of(track) if bar <= bars]


def test_a_shape_note_is_held_to_the_next_beat_unless_the_style_wants_it_short():
    song, _ = minor_song(0)
    score = remix(song, bars=4)
    held = bass_line.line(score, song, {"shape": {"a": "bounce"}})[0][0]
    assert spans(held) == [(2, 4), (6, 8), (10, 14), (14, 16)]          # bounce: the third stroke runs to the fourth
    tres = bass_line.line(score, song, {"shape": {"a": "tresillo"}})[0][0]
    assert spans(tres) == [(0, 3), (3, 6), (6, 8), (8, 11), (11, 14), (14, 16)]      # each to the next, never over the kick's beat end
    short = bass_line.line(score, song, {"shape": {"a": "log"}})[0][0]
    assert all(long <= 3 for _, _, long, _ in notes_of(short))
    own = bass_line.line(score, song, {"shape": {"a": "tresillo"}, "hold": False})[0][0]
    assert spans(own)[0] == (0, 2)


def test_a_short_gap_before_the_beat_is_the_notes_release_a_longer_one_is_a_rest():
    song = Song([[(0, 7, 36), (8, 5, 36 + 7)]] + [[(0, 16, 36)]] * 3, key="C minor")
    grid = sounding(bass_line.line(remix(song, bars=4), song)[0][0], 4)
    assert grid[7] is not None                                          # one sixteenth before beat 3: held over
    assert grid[13] is None and grid[15] is None                        # three sixteenths: the song rests


# ---- builds belong to the build tool ---------------------------------------------------------------------------------

def built(bars, lows):
    from djai.lean.producer import buildups

    song, _ = minor_song(0)
    song.figure, song.bars = song.figure * 8, 32
    start, drop = 9, 9 + bars
    one = buildups.build("snare", start, bars, style="club", key=song.key, lows=lows)
    score = {"bpm": BPM, "bars": drop + 8, "key": song.key, "cents": 0, "style": "club",
             "sections": [{"name": "verse", "kind": "verse", "from": 1, "to": start, "energy": 0.5},
                          {"name": "build", "kind": "build", "from": start, "to": drop, "energy": 0.7},
                          {"name": "drop", "kind": "drop", "from": drop, "to": drop + 8, "energy": 1.0}],
             "tracks": [{"name": "kick", "sound": "kick.punch", "play": [{"pattern": "X...X...X...X...", "from": 1, "to": start},
                                                                       {"pattern": "X...X...X...X...", "from": drop, "to": drop + 8}]},
                        *one["tracks"]], "fx": one["fx"]}
    return song, score, start, drop


@pytest.mark.parametrize("bars", (8, 16))
def test_a_build_that_takes_the_lows_out_early_has_no_bass_at_all(bars):
    song, score, start, drop = built(bars, "early")
    tracks, said = bass_line.line(score, song)
    grid = sounding(tracks[0], drop + 7)
    assert grid[(start - 1) * 16:(drop - 1) * 16] == [None] * bars * 16
    assert grid[(drop - 1) * 16 + 2] is not None and grid[(start - 2) * 16 + 2] is not None
    assert any("left to the build" in s for s in said)


@pytest.mark.parametrize("bars", (8, 16))
def test_a_build_that_takes_the_lows_out_late_keeps_the_bass_until_then(bars):
    song, score, start, drop = built(bars, "late")
    grid = sounding(bass_line.line(score, song)[0][0], drop + 7)
    # "late": out over the last two bars (the one before the hole, and the hole), as the build's own high-pass says
    assert grid[(start - 1) * 16 + 2] is not None and grid[(drop - 4) * 16 + 2] is not None
    assert grid[(drop - 3) * 16:(drop - 1) * 16] == [None] * 2 * 16


def test_a_build_of_his_own_with_no_high_pass_is_empty_whole():
    song, score, start, drop = built(8, "early")
    score["tracks"], score["fx"] = score["tracks"][:1], []
    grid = sounding(bass_line.line(score, song)[0][0], drop + 7)
    assert grid[(start - 1) * 16:(drop - 1) * 16] == [None] * 8 * 16


def test_the_last_bar_before_a_drop_is_left_without_bass():
    song, _ = minor_song(0)
    score = remix(song, bars=8)
    score["sections"] = [{"name": "sung", "kind": "verse", "from": 1, "to": 5, "energy": 0.5},
                         {"name": "drop", "kind": "drop", "from": 5, "to": 9, "energy": 1.0}]
    score["bars"] = 16
    song.figure = song.figure * 2
    song.bars = 8
    tracks, said = bass_line.line(score, song)
    grid = sounding(tracks[0], 8)
    assert grid[3 * 16:4 * 16] == [None] * 16 and grid[2 * 16] is not None and grid[4 * 16 + 2] is not None
    assert any("before the drop" in s for s in said)
    assert sounding(bass_line.line(score, song, {"gap": 0})[0][0], 8)[3 * 16] is not None
    with pytest.raises(ValueError, match="gap"):
        bass_line.line(score, song, {"gap": 9})




def test_the_measuring_render_gets_the_score_with_its_short_forms_written_out(monkeypatch):
    from djai.lean.producer import render

    song, score = drop_score()
    score["chords"] = [[1, "Cm"]]
    score["tracks"].append({"name": "stabs", "sound": "pad.warm", "play": [{"comp": "..x...x...x...x.", "from": 1, "to": 5}]})
    seen = []
    monkeypatch.setattr(render, "render", lambda s, material, **kw: seen.append(s))
    flat = bass_line.written_out({**score, "bass_line": {"level": False}}, song)
    bass_line._render(flat, song)
    assert not [p for t in seen[0]["tracks"] for p in t["play"] if "comp" in p]


def test_a_level_step_that_failed_is_said_on_the_bass_tracks(monkeypatch):
    song, score = drop_score()

    def broken(score, material):
        raise RuntimeError("no audio")

    monkeypatch.setattr(bass_line, "_render", broken)
    out = bass_line.written_out(score, song)
    assert all("not levelled" in t["why"] and "no audio" in t["why"] for t in out["tracks"] if t["name"].startswith("bass line"))


def test_a_short_gap_after_a_take_goes_on_with_the_song_and_not_with_the_loop():
    song, roots = minor_song(0, sections=[{"name": "verse 1", "kind": "verse", "from": 1, "to": 3},
                                          {"name": "chorus 1", "kind": "chorus", "from": 3, "to": 5}])
    score = remix(song, bars=4, bass_line={"loop": [3, 5]})
    score["tracks"][1]["play"] = [{"take": [1, 1.5], "at": 1}, {"take": [3, 4], "at": 3}]      # the singer pauses from 1.5 to 3
    grid = sounding(bass_line.line(score, song, {"loop": [3, 5]})[0][0], 4)
    assert grid[2] == roots[0] and grid[12] == roots[0] and grid[16 + 2] == roots[1]      # the song goes on: its bar 2
    assert grid[32 + 2] == roots[2]


def between(played, db):
    played = Played(np.asarray(played.tracks["kick"] + 10 ** (db / 20) * played.tracks["bass line"] + played.tracks["pad"]))
    score = {"bpm": BPM, "bars": 4, "sections": [{"name": "a", "kind": "drop", "from": 1, "to": 5}],
             "tracks": [{"name": "kick", "sound": "kick.punch", "play": [{"pattern": "X...X...X...X...", "from": 1, "to": 5}]}]}
    return bass_line.between_kicks(score, played)["a"]


def test_a_room_already_full_is_not_emptied_the_bass_comes_down_only_to_the_released_reading():
    song, score = drop_score()
    played = made(bass_amp=0.3, ducked=False, kick_amp=0.2, mids=0.4)  # a held bass that is most of the low end
    assert room(played, 0) > -1 and between(played, 0) > -6
    db = levels(level_of(score, song, played)[0])[1]
    assert db < 0 and between(played, db) == pytest.approx(bass_line.TARGET_DB, abs=0.4)
    assert room(played, db) > bass_line.ROOM_AIM_DB


def mastered(calls):
    """A made studio whose master gives back half of what the bass is turned down (or up): the parts alone mislead."""
    def render(score, material):
        calls.append(score)
        moves = next((t.get("moves", {}).get("level") for t in score["tracks"] if t["name"] == "bass line"), None)
        db = moves[0][1] if moves else 0.0
        played = made(bass_amp=0.3, ducked=False, kick_amp=0.2, mids=0.4)
        x = played.tracks["kick"] + 10 ** (1.5 * db / 20) * played.tracks["bass line"] + played.tracks["pad"]
        out = Played(x.astype(np.float32))
        out.tracks = {**played.tracks, "bass line": played.tracks["bass line"] * np.float32(10 ** (db / 20))}
        return out
    return render


def test_a_large_move_is_rendered_again_and_corrected():
    song, score = drop_score()
    flat = bass_line.written_out({**score, "bass_line": {"level": False}}, song)
    calls = []
    out, said = bass_line.levelled(flat, song, mastered(calls))
    got = mastered([])(out, song)
    gaps = bass_line.between_kicks(out, got)["a"]
    assert len(calls) == 2 and gaps == pytest.approx(bass_line.TARGET_DB, abs=1.0)
    assert any("checked" in s for s in said)


def test_a_small_move_takes_one_render():
    song, score = drop_score()
    calls = []
    flat = bass_line.written_out({**score, "bass_line": {"level": False}}, song)
    bass_line.levelled(flat, song, lambda s, m: calls.append(1) or made(bass_amp=0.1, mids=0.05))
    assert len(calls) == 1


def test_the_second_render_holds_the_floors_too(monkeypatch):
    read = {0.0: (-6.0, -8.0, 12.0, 9.4), 8.0: (-2.5, -6.0, 11.0, 8.6)}   # room, gaps, attack, peaks: at 0 and at +8 dB
    monkeypatch.setattr(bass_line, "_readings", lambda score, rendered, section, kicks: read[rendered])
    got = bass_line._corrected({}, 0.0, 8.0, {}, [], -3.0, 8.0)
    assert got == pytest.approx(4.0, abs=0.01)          # the room asks 6.9; the peaks reach their floor of 9 at 4
    read[8.0] = (-2.5, -6.0, 11.0, 9.2)
    assert bass_line._corrected({}, 0.0, 8.0, {}, [], -3.0, 8.0) == pytest.approx(8.0, abs=0.01)    # 0.5 dB over: left alone
    read[8.0] = (-0.5, -6.0, 11.0, 9.2)                                                            # 2.5 dB over: brought down
    assert bass_line._corrected({}, 0.0, 8.0, {}, [], -3.0, 8.0) == pytest.approx(8 - 2.5 / (5.5 / 8), abs=0.01)
    read[8.0] = (-4.0, -8.0, 11.0, 9.2)                                                            # 1 dB short: raised
    assert bass_line._corrected({}, 0.0, 8.0, {}, [], -3.0, 8.0) == pytest.approx(8 + 1.0 / (2.0 / 8), abs=0.01)


def test_a_mix_already_under_a_floor_is_raised_only_out_of_the_gates_fault():
    song, score = drop_score()
    played = made(bass_amp=0.05, mids=0.9)                     # a steady loud middle: peaks over average already under 9 dB
    assert room(played, 0) < -6.5
    db = levels(level_of(score, song, played)[0])[1]
    assert room(played, db) == pytest.approx(bass_line.ROOM_LEAST_DB, abs=0.4)
    played = made(bass_amp=0.09, mids=0.9)
    assert bass_line.ROOM_LEAST_DB < room(played, 0) < bass_line.ROOM_AIM_DB
    assert levels(level_of(score, song, played)[0])[1] <= 0.05


def test_the_four_high_notes_get_a_quiet_layer_an_octave_below():
    song, _ = minor_song(2)                                      # D minor: D, Bb, F, C
    tracks = bass_line.line(remix(song, bars=4), song)[0]
    assert [t["name"] for t in tracks] == ["bass line", "bass line top", "bass line under"]
    under = tracks[2]
    assert under["sound"] == "bass.sub" and under["level"] <= -12 and under["duck"] == tracks[0]["duck"]
    low = {(bar, step, long, pitch - 12) for bar, step, long, pitch in notes_of(tracks[0]) if pitch >= 36}
    assert low and set(notes_of(under)) == low and all(24 <= n[3] < 28 for n in notes_of(under))
    for root in (4, 7):                                          # E minor: E C G D; G minor: G Eb Bb F - D is one of the four
        song, _ = minor_song(root)
        names = [t["name"] for t in bass_line.line(remix(song, bars=4), song)[0]]
        assert ("bass line under" in names) == any(p >= 36 for *_, p in notes_of(bass_line.line(remix(song, bars=4), song)[0][0]))


def test_no_layer_below_where_no_note_is_that_high():
    song = Song([[(0, 16, 31)]] * 4, key="G minor", chords=[[1.0, "Gm"]])
    assert [t["name"] for t in bass_line.line(remix(song, bars=4), song)[0]] == ["bass line", "bass line top"]


def measured(monkeypatch):
    """``levelled`` stood in for: it counts its calls and writes one level move on the bass."""
    calls = []

    def levelled(score, material, render=None, names=bass_line.OWN):
        calls.append(1)
        tracks = [{**t, "moves": {"level": [[1, -3.0]]}, "why": "read"} if t["name"] in names else t for t in score["tracks"]]
        return {**score, "tracks": tracks}, ["read"]

    monkeypatch.setattr(bass_line, "levelled", levelled)
    return calls


def test_the_line_is_levelled_once_and_every_later_write_shares_it(monkeypatch):
    calls = measured(monkeypatch)
    song, _ = minor_song(0)
    first = remix(song, bass_line=True)
    later = json.loads(json.dumps(first))
    later["tracks"][1]["level"] = -2                      # the mix moved on: the line that was judged is the line that plays
    a, b = bass_line.written_out(first, song), bass_line.written_out(later, song)
    bass = lambda out: [t for t in out["tracks"] if t["name"] in bass_line.OWN]
    assert calls == [1] and json.dumps(bass(a)) == json.dumps(bass(b))
    other = remix(song, bass_line=True)
    other["tracks"][0]["values"] = {"tune": 49.0}         # another kick: measured again
    bass_line.written_out(other, song)
    assert calls == [1, 1]


def test_the_store_on_disk_gives_the_same_score_to_another_process(monkeypatch, tmp_path):
    calls = measured(monkeypatch)
    folder = tmp_path / "song"
    folder.mkdir()
    (folder / "song.json").write_text("{}")

    def song():                                            # a new object each time, as a new process would read it
        made, _ = minor_song(0)
        made.folder = folder
        return made

    monkeypatch.setenv("DJAI_PRODUCER_CACHE", str(tmp_path / "cache"))
    first = json.dumps(bass_line.written_out(remix(song(), bass_line=True), song()))
    again = json.dumps(bass_line.written_out(remix(song(), bass_line=True), song()))
    monkeypatch.setenv("DJAI_PRODUCER_CACHE", "off")
    without = json.dumps(bass_line.written_out(remix(song(), bass_line=True), song()))
    assert first == again == without and calls == [1, 1]


def test_the_measuring_render_masters_in_two_rounds_and_puts_the_number_back(monkeypatch):
    from djai.lean.producer import agent, render, render_loud

    seen, was = [], render_loud.ROUNDS

    def fails(score, material):
        seen.append(render_loud.ROUNDS)
        raise RuntimeError("no")

    monkeypatch.setattr(agent, "written_out", lambda score, material: score)
    monkeypatch.setattr(render, "render", fails)
    with pytest.raises(RuntimeError):
        bass_line._render({}, None)
    assert seen == [2] and render_loud.ROUNDS == was > 2


# ---- every 16 beats --------------------------------------------------------------------------------------------------

def long_made(weak: tuple = (13, 17), by: float = 0.2, amp: float = 0.12):
    """24 bars at 120 BPM: a kick on every beat and a held low note, ``by`` as loud in the remix bars ``weak``."""
    t = np.arange(24 * 2 * RATE) / RATE
    into = t % 0.5
    kick = 0.5 * np.sin(2 * np.pi * 60 * into) * np.exp(-into / 0.05)
    g = np.where((t >= (weak[0] - 1) * 2) & (t < (weak[1] - 1) * 2), by, 1.0)
    bass = amp * g * np.sin(2 * np.pi * 41 * t) * np.clip((into - 0.12) / 0.05, 0, 1)
    stereo = lambda x: np.stack([x, x], 1).astype(np.float32)
    played = Played(stereo(kick + bass + 0.1 * np.sin(2 * np.pi * 1000 * t)))
    played.tracks = {"kick": stereo(kick), "bass line": stereo(bass), "bass line top": stereo(0 * bass)}
    return played


def long_score():
    song, _ = minor_song(0)
    score = remix(song, bars=24, kind="drop", energy=1.0, bass_line=True)
    score["tracks"] = [{"name": "kick", "sound": "kick.punch", "play": [{"pattern": "X...X...X...X...", "from": 1, "to": 25}]}]
    score["sections"] = [{"name": "a", "kind": "drop", "from": 1, "to": 25, "energy": 1.0}]
    score["bars"] = 24
    return song, score


def per_bar(score, bars=24):
    points, out = levels(score), []
    for bar in range(1, bars + 1):
        out.append(points[max(b for b in points if b <= bar)])
    return out


def test_sixteen_beats_thinner_than_the_rest_of_their_section_are_raised_on_their_own():
    from djai.lean.producer import gate

    song, score = long_score()
    played = long_made()
    out, said = level_of(score, song, played)
    db = per_bar(out)
    assert max(db[:12]) == min(db[:12]) == db[16] and min(db[12:16]) > db[0] + 3
    x = played.mix + np.concatenate([np.full(2 * RATE, 10 ** (v / 20) - 1, np.float32) for v in db])[:, None] * played.tracks["bass line"]
    heard = gate.Song(x, bpm=BPM, scored=True)
    assert min(heard.between(a, a + 4) for a, _ in bass_line.heard_blocks(heard)) >= -10.0
    assert any("bars 13 to 16" in s for s in said)


def test_the_gate_asks_the_tool_which_sixteen_beats_are_heard(monkeypatch):
    from djai.lean.producer import gate

    heard = gate.Song(long_made().mix, bpm=BPM, scored=True)
    assert bass_line.heard_blocks(heard) == [(8, True), (12, True)]
    assert gate.running_bass(heard).value.endswith("of 2 blocks thin")
    monkeypatch.setattr(bass_line, "heard_blocks", lambda song: [])
    assert gate.running_bass(heard).verdict == gate.MISSING


def test_a_stretch_the_bass_does_not_play_in_is_left_at_its_sections_level():
    song, score = long_score()
    out, _ = level_of(score, song, long_made(by=0.0))
    db = per_bar(out)
    assert max(db) == min(db)


def test_sixteen_beats_are_read_on_the_render_made_at_the_sections_level():
    song, score = long_score()

    def behaved(score, material):                     # thin as the parts of the first render say, whole as it really plays
        moves = next((t.get("moves", {}).get("level") for t in score["tracks"] if t["name"] == "bass line"), None)
        if not moves:
            return long_made(amp=0.03)
        played, g = long_made(by=1.0, amp=0.03), np.float32(10 ** (moves[0][1] / 20))
        out = Played(played.mix + (g - 1) * played.tracks["bass line"])
        out.tracks = {**played.tracks, "bass line": g * played.tracks["bass line"]}
        return out

    flat = bass_line.written_out({**score, "bass_line": {"level": False}}, song)
    out, said = bass_line.levelled(flat, song, behaved)
    db = per_bar(out)
    assert db[0] >= bass_line.CHECK_DB and max(db) == min(db) and not any("bars 13 to 16" in x for x in said)


def test_a_section_without_a_kick_is_checked_on_a_second_render():
    song, score = drop_score()
    score["sections"] = [{"name": "b", "kind": "verse", "from": 1, "to": 5, "energy": 0.5},
                         {"name": "rest", "kind": "outro", "from": 5, "to": 17, "energy": 0.2}]
    score["tracks"] = [{"name": "voice", "part": "voice", "play": [{"take": [1, 5], "at": 1}]}]
    t = np.arange(4 * 2 * RATE) / RATE
    low, other = 0.15 * np.sin(2 * np.pi * 49 * t), 0.2 * np.sin(2 * np.pi * 1000 * t)
    stereo = lambda x: np.stack([x, x], 1).astype(np.float32)

    def halved(score, material):                      # the master gives back half of what the bass is turned
        moves = next((t.get("moves", {}).get("level") for t in score["tracks"] if t["name"] == "bass line"), None)
        db = moves[0][1] if moves else 0.0
        out = Played(stereo(10 ** (0.5 * db / 20) * low + other))
        out.tracks = {"bass line": stereo(10 ** (db / 20) * low), "bass line top": stereo(0 * low), "pad": stereo(other)}
        return out

    flat = bass_line.written_out({**score, "bass_line": {"level": False}}, song)
    out, said = bass_line.levelled(flat, song, halved)
    got = bass_line._whole_section(out, halved(out, song), 1, 5)
    assert bass_line.SINGER_DB - 1.5 <= got <= bass_line.SINGER_TOP_DB and -bass_line.SINGER_CUT_DB <= levels(out)[1] < -16.5
    assert any("second render" in x for x in said)


def test_four_bars_the_songs_bass_leaves_empty_hold_the_chords_roots_where_something_plays():
    roots = [(0, 16, 36)]
    song = Song([roots] * 4 + [[]] * 4 + [roots] * 4, key="C minor", chords=[[1.0, "Cm"], [5.0, "Fm"], [9.0, "Cm"]])
    score = remix(song, bars=12)
    tracks, said = bass_line.line(score, song)
    grid = sounding(tracks[0], 12)
    assert all(x is not None for x in grid) and set(grid[64:128]) == {5}
    assert any("bars 5 to 8" in x for x in said)
    score["tracks"] = [{"name": "kick", "sound": "kick.punch", "play": [{"pattern": "X...X...X...X...", "from": 1, "to": 5}]},
                       {"name": "voice", "part": "voice", "play": [{"take": [1, 5], "at": 1}]},
                       {"name": "kick 2", "sound": "kick.punch", "play": [{"pattern": "X...X...X...X...", "from": 9, "to": 13}]}]
    grid = sounding(bass_line.line(score, song)[0][0], 12)
    assert grid[64:128] == [None] * 64                    # nothing plays there: the rest stays a rest


def test_the_blocks_command_prints_each_file_and_its_sixteen_beats(tmp_path, capsys, monkeypatch):
    import soundfile as sf

    from djai.lean import grid

    made_beats = np.arange(0, 48, 0.5)                        # the file's own beats, as the reader of a release finds them
    monkeypatch.setattr(grid, "estimate_beats", lambda path: (made_beats, made_beats[::4]))

    path = tmp_path / "one.wav"
    sf.write(path, long_made().mix, RATE, subtype="FLOAT")
    assert bass_line.main(["blocks", "--bpm", "120", str(path), str(path)]) == 0
    out = capsys.readouterr().out
    assert out.count("== one.wav: 120.0 BPM") == 2 and "running_bass" in out and "thin share 0%" in out
    assert "blows a bar found 4." in out and out.count(": beat ") == 4 and "4.0 blows a bar" in out.split("\n")[1]


def test_the_gate_finds_every_kick_though_the_bass_comes_back_louder_after_it():
    from djai.lean.producer import gate

    t = np.arange(8 * 2 * RATE) / RATE
    into = t % 0.5
    kick = 0.4 * np.sin(2 * np.pi * 60 * into) * np.exp(-into / 0.04)
    bass = 0.5 * np.sin(2 * np.pi * 41 * t) * (0.3 + 0.7 * np.clip((into - 0.13) / 0.008, 0, 1))   # ducked, then back hard
    song = gate.Song(np.stack([kick + bass] * 2, 1).astype(np.float32), bpm=BPM, scored=True)
    assert len(song.kicks) >= 31
    assert np.abs((song.kicks + 0.25) % 0.5 - 0.25).max() < 0.07


def test_sixteen_beats_under_a_bare_voice_are_brought_down_to_fourteen_under():
    from djai.lean.producer import gate

    song, score = long_score()
    score["sections"] = [{"name": "v", "kind": "verse", "from": 1, "to": 25, "energy": 0.5}]
    score["tracks"] = [{"name": "voice", "part": "voice", "play": [{"take": [1, 25], "at": 1}]}]
    t = np.arange(24 * 2 * RATE) / RATE
    loud = np.where((t >= 24) & (t < 32), 4.0, 1.0)                    # bars 13 to 16: the bass 12 dB up
    low, other = 0.04 * loud * np.sin(2 * np.pi * 49 * t), 0.2 * np.sin(2 * np.pi * 1000 * t)
    stereo = lambda x: np.stack([x, x], 1).astype(np.float32)
    played = Played(stereo(low + other))
    played.tracks = {"bass line": stereo(low), "bass line top": stereo(0 * low)}
    out, said = level_of(score, song, played)
    db = per_bar(out)
    x = played.mix + np.concatenate([np.full(2 * RATE, 10 ** (v / 20) - 1, np.float32) for v in db])[:, None] * played.tracks["bass line"]
    heard = gate.Song(x, bpm=BPM, scored=True)
    got = {a: heard.between(a, a + 4) for a, _ in bass_line.heard_blocks(heard)}
    assert got and all(bass_line.SINGER_DB - 0.7 <= v <= bass_line.SINGER_TOP_DB for v in got.values())
    assert db[12] < db[0] - 6


def test_a_bare_voice_is_read_two_beats_at_a_time_though_one_stray_blow_is_heard(monkeypatch):
    from djai.lean.producer import gate

    monkeypatch.setattr(gate, "_rises", lambda x, high, beats=None: np.array([24.0]))       # one blow, at bar 13
    song, score = long_score()
    score["sections"] = [{"name": "v", "kind": "verse", "from": 1, "to": 25, "energy": 0.5}]
    score["tracks"] = [{"name": "voice", "part": "voice", "play": [{"take": [1, 25], "at": 1}]}]
    t = np.arange(24 * 2 * RATE) / RATE
    low = 0.045 * np.sin(2 * np.pi * 50 * t) * np.where((t > 24.2) & (t < 25.3), 0.3, 1.0)     # a breath of the bass there
    other = 0.2 * np.sin(2 * np.pi * 1000 * t)
    stereo = lambda x: np.stack([x, x], 1).astype(np.float32)
    played = Played(stereo(low + other))
    played.tracks = {"bass line": stereo(low), "bass line top": stereo(0 * low)}
    out, said = level_of(score, song, played)
    db = per_bar(out)
    assert max(db) == min(db) and not any("bars 13 to 16" in x for x in said)


# ---- one number for the bars a remix may go without bass: the forms, the draft, the checks, the gate --------------------

def without_bass(parts: list) -> list[int]:
    """Bars with no bass at the remix's start and at its end, builds ending the count (they have none by rule)."""
    out = []
    for ordered in (parts, parts[::-1]):
        bars = 0
        for section in ordered:
            if section["bass"] or section["build"]:
                break
            bars += section["to"] - section["from"]
        out.append(bars)
    return out


def test_the_checks_leave_out_as_many_bars_as_the_gate():
    from djai.lean.producer import checks, forms

    assert forms.DJ_BARE == checks.MIX_BARS == bass_line.EDGE_BARS == 8


@pytest.mark.parametrize("length", ("radio", "full", "extended"))
@pytest.mark.parametrize("name", __import__("djai.lean.producer.forms", fromlist=["names"]).names())
def test_no_form_goes_without_bass_longer_than_that(name, length):
    from test_lean_producer_draft import song

    from djai.lean.producer import forms

    plan = forms.plan(name, song(), length, 124, measure=False)
    parts = [{**s, "bass": "bass" in s["plays"], "build": s["job"] == "build"} for s in sorted(plan["sections"], key=lambda s: s["from"])]
    assert max(without_bass(parts)) <= bass_line.EDGE_BARS, [(s["name"], s["to"] - s["from"], s["bass"]) for s in parts]


def test_the_draft_writes_no_bass_no_longer_than_that():
    from test_lean_producer_draft import drafted

    score = drafted()["score"]
    parts = [{**s, "bass": "no bass" not in s.get("why", ""), "build": s["kind"] == "build"} for s in score["sections"]]
    assert max(without_bass(parts)) <= bass_line.EDGE_BARS


# ---- the kicks of our own remix come from its score ------------------------------------------------------------------

def test_fewer_than_one_kick_a_bar_is_read_as_none():
    t = np.arange(8 * RATE) / RATE                                        # 16 beats at 120
    x = (0.3 * np.sin(2 * np.pi * 1000 * t) + 0.1 * np.sin(2 * np.pi * 50 * t) * np.where(t < 6, 1.0, 0.05)).astype(np.float64)
    two_beats = bass_line.gap_db(x, RATE, 0.5, [], 0.0, 8.0)
    assert bass_line.gap_db(x, RATE, 0.5, [6.0], 0.0, 8.0) == two_beats           # one stray blow picks no window
    assert bass_line.gap_db(x, RATE, 0.5, [6.0, 6.5, 7.0], 0.0, 8.0) == two_beats
    assert bass_line.gap_db(x, RATE, 0.5, [6.0, 6.5, 7.0, 7.5], 0.0, 8.0) < two_beats - 10


def test_the_scores_kick_tracks_say_where_the_kicks_are():
    score = {"bpm": BPM, "bars": 8, "tracks": [
        {"name": "kick", "sound": "kick.punch", "play": [{"pattern": "X.......X.......", "from": 1, "to": 3}]},
        {"name": "groove kick", "sound": "kick.punch", "play": [{"hits": [[1, 1, 0.9], [1, 5, 0.9], [2, 3, 0.0]], "bars": 2,
                                                              "from": 3, "to": 7}]},
        {"name": "clap", "sound": "clap.tight", "play": [{"pattern": "....X.......X...", "from": 1, "to": 9}]}]}
    assert bass_line.kick_seconds(score) == pytest.approx([0.0, 1.0, 2.0, 3.0, 4.0, 4.5, 8.0, 8.5])
    assert bass_line.kick_seconds({**score, "tracks": score["tracks"][2:]}) is None         # no kick track: the audio's blows


def test_the_gate_takes_our_remixs_kicks_from_its_score(tmp_path, capsys, monkeypatch):
    import soundfile as sf

    from djai.lean.producer import gate

    given = gate.Song(long_made().mix, bpm=BPM, scored=True, kicks=[0.0, 0.5])
    assert list(given.kicks) == [0.0, 0.5]
    seen = []
    monkeypatch.setattr(gate, "judge", lambda x, **kw: seen.append(kw.get("kicks")) or ([], {"drops_s": [1.0], "bpm": BPM, "bar_one_s": 0}))
    monkeypatch.setattr(gate, "said", lambda *a: "")
    score = {"bpm": BPM, "bars": 24, "sections": [{"name": "a", "kind": "drop", "from": 1, "to": 25}],
             "tracks": [{"name": "kick", "sound": "kick.punch", "play": [{"pattern": "X...X...X...X...", "from": 1, "to": 2}]}]}
    (tmp_path / "s.json").write_text(__import__("json").dumps(score))
    sf.write(tmp_path / "x.wav", long_made().mix[:RATE], RATE)
    gate.main([str(tmp_path / "x.wav"), "--score", str(tmp_path / "s.json"), "--ours"])
    assert list(seen[0]) == pytest.approx([0.0, 0.5, 1.0, 1.5])


# ---- where the low end leaves before a drop, read off a finished file --------------------------------------------------

def before_a_drop(low_out: int = 6, kick_out: int = 8, bars: int = 24):
    """120 BPM: a beat with a low note, its kicks gone ``kick_out`` bars and its note ``low_out`` bars before the drop at bar 17."""
    t = np.arange(bars * 2 * RATE) / RATE
    bar, into = (t // 2).astype(int) + 1, t % 0.5
    kick = 0.5 * np.sin(2 * np.pi * 60 * into) * np.exp(-into / 0.05) * ((bar < 17 - kick_out) | (bar >= 17))
    low = 0.15 * np.sin(2 * np.pi * 50 * t) * np.clip((into - 0.12) / 0.05, 0, 1) * ((bar < 17 - low_out) | (bar >= 17))
    mid = 0.1 * np.sin(2 * np.pi * 800 * t)
    return np.stack([kick + low + mid] * 2, 1).astype(np.float32)


def test_the_drops_command_says_where_the_low_end_and_the_kick_leave(tmp_path, capsys):
    import soundfile as sf

    path = tmp_path / "one.wav"
    sf.write(path, before_a_drop(low_out=6, kick_out=8), RATE, subtype="FLOAT")
    assert bass_line.main(["drops", "--bpm", "120", "--drop", "32", str(path)]) == 0
    out = capsys.readouterr().out
    assert "drop at bar 17" in out and "lows out 6 bars" in out and "kicks out 8 bars" in out and "at once" in out
