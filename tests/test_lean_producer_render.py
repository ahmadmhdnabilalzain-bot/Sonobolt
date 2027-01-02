"""The producer's renderer on stand-in sounds and a stand-in song: everything here is measured on numbers, nothing is heard."""
import copy
import dataclasses
import importlib
import os
import re
import subprocess
import sys
import tracemalloc
import types
from pathlib import Path

import numpy as np
import pytest

from djai.lean.booth.song import DeckSong
from djai.lean.producer import devices
from djai.lean.producer import render_mix as desk
from djai.lean.producer import score as sc
from djai.lean.producer import styles
from djai.lean.producer import sound_registry as reg
from djai.lean.producer.render import Cache, RenderError, render
from djai.lean.producer.render_parts import Clock, envelope, notes_of, signature, transposition

renderer = importlib.import_module("djai.lean.producer.render")
RATE = 44100
BPM = 175.0                 # fast, so that the tests stay short
BARS = 16


def _tone(events, rate, values, *, decay, wave, hold=False):
    end = max((int((e.start + (e.length if hold else 0) + 6 * decay) * rate) for e in events), default=0)
    out = np.zeros((end + 1, 2), np.float32)
    for e in events:
        at = int(round(e.start * rate))
        n = int(((e.length if hold else 0) + 5 * decay) * rate)
        t = np.arange(n) / rate
        env = np.exp(-np.maximum(t - (e.length if hold else 0), 0) / decay)
        x = (wave(t, e) * env * e.velocity).astype(np.float32)
        out[at:at + n] += x[:, None]
    return out


def _hz(pitch):
    return 440 * 2 ** ((pitch - 69) / 12)


def _kick(events, rate, values):
    return _tone(events, rate, values, decay=0.07, wave=lambda t, e: np.cos(2 * np.pi * 55 * t))


def _hat(events, rate, values):
    return _tone(events, rate, values, decay=0.015, wave=lambda t, e: np.random.default_rng(e.nth).standard_normal(len(t)) * 0.5)


def _bass(events, rate, values):
    return _tone(events, rate, values, decay=0.02, wave=lambda t, e: np.sin(2 * np.pi * _hz(e.pitch) * t), hold=True)


def _pad(events, rate, values):
    return _tone(events, rate, values, decay=0.6, wave=lambda t, e: np.sin(2 * np.pi * _hz(e.pitch) * t), hold=True)


def _tick(events, rate, values):
    out = np.zeros((int(max(e.start for e in events) * rate) + 64, 2), np.float32)
    for e in events:
        out[int(round(e.start * rate))] += e.velocity
    return out


SOUNDS = [reg.Sound("standin.kick", "drum", "kick", "stand-in", _kick, "own synth"),
          reg.Sound("standin.hat", "drum", "hats", "stand-in", _hat, "own synth"),
          reg.Sound("standin.tick", "drum", "percussion", "stand-in", _tick, "own synth"),
          reg.Sound("standin.bass", "notes", "bass", "stand-in", _bass, "own synth"),
          reg.Sound("standin.pad", "notes", "chords", "stand-in", _pad, "own synth")]


@pytest.fixture(autouse=True)
def stand_in_sounds(monkeypatch):
    reg.sounds()
    for s in SOUNDS:
        monkeypatch.setitem(reg._SOUNDS, s.name, s)


class Song:
    """A stand-in for Material: the voice is a 300 + 2000 Hz tone, on for three beats of four."""
    rate, bpm, bars, key, cents = RATE, 100.0, 32, "A minor", -20
    parts = ("voice", "music", "drums")
    chords, sections, words = [], [], []
    tunes = {"hook": types.SimpleNamespace(bars=1, notes=[[1, 1, 4, "E4", 0.9], [1, 6, 1, "A4", 0.3], [1, 9, 4, "C5", 0.8]])}

    def facts(self):
        return {"bars": self.bars, "parts": self.parts, "tunes": list(self.tunes)}

    def take(self, part, a, b, bpm, stretch=1, pitch=0):
        n = int(round((b - a) * stretch * 4 * 60 * RATE / bpm))
        t = np.arange(n) / RATE
        if part == "drums":         # a drummer who plays every second sixteenth a fifth of a sixteenth late
            x = np.zeros((n, 2), np.float32)
            for k in range(int((b - a) * 16)):
                at = int(round((k + 0.2 * (k % 2)) * 15 * RATE / bpm))
                x[at:at + 200] = 0.5 * np.exp(-np.arange(len(x[at:at + 200])) / 40)[:, None]
            return x
        x = 0.2 * (np.sin(2 * np.pi * 300 * t) + np.sin(2 * np.pi * 2000 * t))
        x *= ((t * bpm / 60) % 4 < 3)
        return np.repeat(x[:, None], 2, axis=1).astype(np.float32)


SONG = Song()
SCORE = {
    "bpm": BPM, "bars": BARS, "key": "A minor",
    "sections": [{"name": "a", "kind": "drop", "from": 1, "to": 17, "energy": 0.9}],
    "tracks": [
        {"name": "kick", "sound": "standin.kick", "play": [{"pattern": "X...X...X...X...", "from": 1, "to": 17}]},
        {"name": "hats", "sound": "standin.hat", "swing": 0.2, "play": [{"pattern": "..x...x...x...x.", "from": 3, "to": 17}]},
        {"name": "bass", "sound": "standin.bass", "play": [{"notes": [[1, 1, 16, "A1", 0.9]], "bars": 1, "from": 1, "to": 17}]},
        {"name": "pad", "sound": "standin.pad", "sends": {"hall": -6}, "play": [{"notes": [[1, 1, 16, "A3", 0.8]], "bars": 2,
                                                                               "from": 1, "to": 17}]},
        {"name": "voice", "part": "voice", "play": [{"take": [1, 9], "at": 5}]},
    ],
}


def score(**changes):
    out = copy.deepcopy(SCORE)
    out.update(changes)
    return out


def track(s, name):
    return next(t for t in s["tracks"] if t["name"] == name)


class NoMaster:
    """The devices have their own tests; here their chains and the master would be most of the time."""
    tail_s, report = 0.0, {}

    def process(self, x, a=0):
        return (np.asarray(x) * 0.25).astype(np.float32)


@pytest.fixture(scope="module")
def cache():
    return Cache()


def bare(monkeypatch):
    monkeypatch.setattr(devices, "master", lambda *a, **k: NoMaster())
    monkeypatch.setattr(desk, "BUS_STRIPS", {})
    monkeypatch.setattr(renderer, "chain_for", lambda role, style: [])


@pytest.fixture
def quick(monkeypatch):
    """No usual strips, bus chains or master: a test that uses this looks at the renderer's own doing."""
    bare(monkeypatch)


@pytest.fixture
def no_master(monkeypatch):
    monkeypatch.setattr(devices, "master", lambda *a, **k: NoMaster())


@pytest.fixture(scope="module")
def whole(cache):
    """The stand-in remix without strips, made once."""
    with pytest.MonkeyPatch.context() as patch:
        reg.sounds()
        for sound in SOUNDS:
            patch.setitem(reg._SOUNDS, sound.name, sound)
        bare(patch)
        return render(score(), SONG, cache=cache)


@pytest.fixture
def full(whole, quick):
    return whole


def rms(x):
    return float(np.sqrt(np.mean(np.square(x))))


def test_a_remix_comes_out_whole_with_its_report(cache):
    full = render(score(), SONG, cache=cache)
    clock = Clock(BPM, RATE)
    assert full.mix.shape == (clock.frame(BARS + 1), 2) and full.mix.dtype == np.float32
    assert set(full.tracks) == {"kick", "hats", "bass", "pad", "voice"}
    assert full.report["master"]["true_peak_dbtp"] <= -1.0
    assert abs(full.report["master"]["lufs"] - desk.DEFAULT_LUFS) < 1.0 or not full.report["master"]["reached"]
    assert full.report["tracks"]["hats"]["plays"] == "3-16"
    assert full.report["tracks"]["voice"]["plays"] == "5-12"
    assert full.at(3) == clock.frame(3)


def test_each_track_stands_at_its_role_against_the_kick(full):
    level = {n: r["loudness"] for n, r in full.report["tracks"].items()}
    for name, role in (("hats", "hats"), ("bass", "bass"), ("pad", "chords"), ("voice", "voice")):
        assert level[name] - level["kick"] == pytest.approx(desk.BALANCE[role], abs=0.05)
    assert desk.loudness(full.tracks["kick"], RATE) == pytest.approx(level["kick"], abs=0.5)
    louder = score()
    track(louder, "hats")["level"] = 4
    assert render(louder, SONG).report["tracks"]["hats"]["loudness"] == pytest.approx(level["hats"] + 4, abs=0.05)


@pytest.mark.usefixtures("quick")
def test_hits_lie_on_their_sample_with_the_swing_added(cache):
    s = score(tracks=[{"name": "tick", "sound": "standin.tick", "swing": 0.5,
                       "play": [{"pattern": "x..........x....", "from": 3.5, "to": 6}]}])
    x = np.abs(render(s, SONG, cache=cache).tracks["tick"][:, 0])
    bar = 240 * RATE / BPM
    # from bar 3.5: its step 1 is the ninth sixteenth of bar 3 (on the beat), its step 12 the fourth of bar 4 (second of two)
    wanted = [(2.5 + r) * bar for r in range(3)] + [(2.5 + r + 11 / 16 + 0.5 / 16) * bar for r in range(3) if 3.5 + r + 11 / 16 < 6]
    found = np.flatnonzero(x > 0.5 * x.max())
    assert len(found) == len(wanted)
    assert np.abs(found - np.sort(wanted)).max() <= 1.0


def test_a_ducked_track_goes_down_under_each_hit(full, cache):
    s = score()
    track(s, "pad")["duck"] = {"by": "kick", "depth_db": 12, "beats": 0.5}
    ducked = render(s, SONG, cache=cache)
    clock = Clock(BPM, RATE)
    on = slice(clock.frame(9) + 200, clock.frame(9) + 1500)
    off = slice(clock.frame(9.2), clock.frame(9.23))
    assert 20 * np.log10(rms(ducked.tracks["pad"][on]) / rms(full.tracks["pad"][on])) < -10
    assert rms(ducked.tracks["pad"][off]) == pytest.approx(rms(full.tracks["pad"][off]), rel=0.01)
    assert ducked.report["made"] == 0


def test_a_bass_with_no_duck_gives_the_kick_its_lows(full):
    assert "kick" in full.report["tracks"]["bass"]["room"]


@pytest.mark.usefixtures("quick")
def test_moves_go_over_remix_bars(cache):
    s = score()
    track(s, "pad")["moves"] = {"level": [[5, 0], [6, -60, "hold"], [7, 0, "hold"]]}
    track(s, "voice")["moves"] = {"highpass": [[5, 20], [9, 1000], [10, 20, "hold"]]}
    got = render(s, SONG, cache=cache)
    clock = Clock(BPM, RATE)
    assert np.abs(got.tracks["pad"][clock.frame(6.05):clock.frame(6.95)]).max() == 0
    assert rms(got.tracks["pad"][clock.frame(7.1):clock.frame(7.5)]) > 0.01

    def low(x):
        spectrum = np.abs(np.fft.rfft(x[:, 0]))
        hz = RATE / len(x)
        return spectrum[int(250 / hz):int(350 / hz)].max() / spectrum[int(1950 / hz):int(2050 / hz)].max()

    early, late = (got.tracks["voice"][clock.frame(b):clock.frame(b + 0.5)] for b in (5, 9.0))
    assert low(late) < 0.15 * low(early)
    assert np.allclose(envelope([[1, 30], [3, 900], [4, 30, "hold"]], clock.frame(3.5), clock.frame(3.5) + 2, clock), 900)


@pytest.mark.usefixtures("no_master")
def test_silence_cuts_everything_and_no_tail_comes_back(cache):
    s = score(fx=[{"kind": "silence", "from": 8.5, "to": 9, "but": ["voice"]}])
    track(s, "pad")["play"] = [{"notes": [[1, 1, 16, "A3", 0.8]], "bars": 1, "from": 7, "to": 9}]
    track(s, "voice")["sends"] = {"hall": -6}
    got = render(s, SONG, cache=cache)
    clock = Clock(BPM, RATE)
    quiet = slice(clock.frame(8.5), clock.frame(9))
    for name in ("kick", "hats", "bass", "pad"):
        assert np.abs(got.tracks[name][quiet]).max() == 0, name
    assert rms(got.tracks["voice"][quiet]) > 0.01
    # the pad stopped before the silence: its release and its hall are gone after it too, as the desk sums them
    alone = score(tracks=[track(s, "pad")], fx=[{"kind": "silence", "from": 8.5, "to": 9}])
    after = render(alone, SONG, cache=cache).mix
    assert np.abs(after[clock.frame(8.6):]).max() < 1e-4
    assert np.abs(render(score(tracks=alone["tracks"]), SONG, cache=cache).mix[clock.frame(9.1):clock.frame(9.5)]).max() > 1e-3


def test_some_bars_are_the_same_as_in_the_whole(full, cache):
    part = render(score(), SONG, bars=(7, 10.5), cache=cache)
    clock = Clock(BPM, RATE)
    a, b = clock.frame(7), clock.frame(10.5)
    assert part.mix.shape == (b - a, 2)
    assert np.array_equal(part.mix, full.mix[a:b])
    assert np.array_equal(part.tracks["pad"], full.tracks["pad"][a:b])
    assert part.at(7) == 0 and part.at(8) == clock.frame(8) - a
    fresh = render(score(), SONG, bars=(7, 10.5), cache=Cache(), workers=2)
    assert np.abs(fresh.mix - part.mix).max() < 1e-6      # made again, and side by side


@pytest.mark.usefixtures("quick")
def test_only_what_changed_is_made_again(cache):
    render(score(), SONG, cache=cache)
    again = score()
    track(again, "pad")["level"] = -3
    track(again, "bass")["sends"] = {"room": -12}
    assert render(again, SONG, cache=cache).report["made"] == 0
    track(again, "hats")["play"][0]["to"] = 9
    got = render(again, SONG, cache=cache)
    assert (got.report["made"], got.report["kept"]) == (1, 4)
    small = Cache(budget=1000)
    render(score(tracks=[SCORE["tracks"][0]]), SONG, cache=small)
    assert small.size <= 1000


def test_a_booth_effect_on_remix_bars(full, cache):
    s = score()
    track(s, "voice")["fx"] = [{"kind": "delay.dub", "at": 12, "beats": 4}]
    known = render(score(), SONG, cache=cache)
    from djai.lean.booth import fx_registry

    s["tracks"][-1]["fx"][0]["kind"] = "dub" if "dub" in fx_registry.effects() else sorted(fx_registry.effects())[0]
    got = render(s, SONG, cache=cache)
    clock = Clock(BPM, RATE)
    assert np.array_equal(got.tracks["voice"][:clock.frame(11)], known.tracks["voice"][:clock.frame(11)])
    assert not np.array_equal(got.tracks["voice"][clock.frame(12):], known.tracks["voice"][clock.frame(12):])


def test_the_tune_follows_the_key_and_the_tuning():
    assert (signature("A minor"), signature("C major"), signature("8A"), signature("8B")) == (0, 0, 0, 0)
    assert (transposition("A minor", "C major"), transposition("A minor", "B minor"), transposition("A minor", "?")) == (0, 2, 0)
    clock = Clock(BPM, RATE)
    t = {"name": "hook", "sound": "standin.pad", "play": [{"tune": "hook", "octave": -1, "from": 2, "to": 3}]}
    plain = notes_of(t, SOUNDS[-1], {"key": "B minor", "cents": -20}, SONG, clock)
    assert [round(n.pitch, 2) for n in plain] == [53.8, 58.8, 61.8]          # E4, two up, an octave down, 20 cents under
    assert [round(n.pitch, 2) for n in notes_of(t, SOUNDS[-1], {"key": "A minor", "cents": 10}, SONG, clock)] == [52.1, 57.1, 60.1]
    t["play"][0]["simple"] = True
    assert len(notes_of(t, SOUNDS[-1], {"key": "A minor"}, SONG, clock)) == 2


@pytest.mark.usefixtures("quick")
def test_effects_of_the_whole_remix_are_heard_where_they_belong(cache):
    s = score(tracks=[SCORE["tracks"][0]], fx=[{"kind": "impact", "at": 9}, {"kind": "reverse", "at": 5}])
    s["tracks"][0] = {**s["tracks"][0], "play": [{"pattern": "X...............", "from": 16, "to": 17}]}
    got = render(s, SONG, cache=cache)
    impact, reverse = got.report["fx"]
    assert impact["from_bar"] == 9 and reverse["to_bar"] == 5 and reverse["from_bar"] == 3
    clock = Clock(BPM, RATE)
    assert rms(got.mix[clock.frame(9):clock.frame(9.25)]) > 20 * rms(got.mix[clock.frame(8):clock.frame(8.9)])


@pytest.mark.usefixtures("quick")
def test_what_cannot_be_played_is_said_with_its_name(cache):
    s = score()
    track(s, "pad")["sound"] = "standin.nothing"
    with pytest.raises(RenderError, match="'pad'"):
        render(s, SONG, cache=cache)
    s = score()
    track(s, "pad")["fx"] = [{"kind": "nothing", "at": 1, "beats": 4}]
    with pytest.raises(RenderError, match="'pad'"):
        render(s, SONG, cache=cache)

    class Broken(Song):
        def take(self, *a, **k):
            raise ValueError("no stem")

    with pytest.raises(RenderError, match="'voice'.*no stem"):
        render(score(), Broken(), cache=Cache())


def onsets(x, over=0.5):
    found = np.flatnonzero(np.abs(x) > over * np.abs(x).max())
    return found[np.diff(found, prepend=-10 ** 9) > 200]


def tick(**more):
    return {"name": "tick", "sound": "standin.tick", "strip": [], **more}


@pytest.mark.usefixtures("quick")
def test_the_groove_is_the_songs_drummer(cache):
    s = score(tracks=[tick(groove=1.0, play=[{"pattern": "xxxx............", "from": 1, "to": 2}])])
    sixteenth = 15 * RATE / BPM
    got = onsets(render(s, SONG, cache=cache).tracks["tick"][:, 0])
    assert got == pytest.approx([0, 1.2 * sixteenth, 2 * sixteenth, 3.2 * sixteenth], abs=0.03 * sixteenth)
    s["tracks"][0]["groove"] = 0.5
    assert onsets(render(s, SONG, cache=cache).tracks["tick"][:, 0])[1] == pytest.approx(1.1 * sixteenth, abs=0.02 * sixteenth)


@pytest.mark.usefixtures("quick")
def test_single_hits_and_their_semitones(cache):
    s = score(tracks=[{"name": "kick", "sound": "standin.kick", "strip": [],
                       "play": [{"hits": [[1, 1, 0.9], [1, 9, 0.9, 12]], "bars": 1, "from": 1, "to": 2}]}])
    x = render(s, SONG, cache=cache).tracks["kick"][:, 0]
    half = int(8 * 15 * RATE / BPM)
    low, high = (np.count_nonzero(np.diff(np.signbit(x[a:a + 4000]))) for a in (0, half))
    assert high == pytest.approx(2 * low, abs=2)


@pytest.mark.usefixtures("quick")
def test_a_choke_group_cuts_what_rings(cache):
    pad = {"name": "pad", "sound": "standin.pad", "play": [{"notes": [[1, 1, 16, "A3", 0.8]], "bars": 1, "from": 1, "to": 2}]}
    hit = tick(play=[{"pattern": "........x.......", "from": 1, "to": 2}])
    s = score(tracks=[pad, hit])
    half = int(8 * 15 * RATE / BPM)
    assert rms(render(s, SONG, cache=cache).tracks["pad"][half + 2000:half + 5000]) > 0.01
    s["tracks"][0]["choke"] = s["tracks"][1]["choke"] = "one"
    assert np.abs(render(s, SONG, cache=cache).tracks["pad"][half + 2000:]).max() < 1e-3


def test_a_strip_of_its_own_a_bus_and_a_duck_of_the_lows_only(full, cache):
    s = score()
    track(s, "pad")["strip"] = [{"kind": "eq", "highpass": 1000, "highpass_slope": 24}]
    thin = render(s, SONG, cache=cache)
    assert thin.report["made"] == 1

    def low(x):
        return np.abs(np.fft.rfft(x[:, 0]))[:int(150 * len(x) / RATE)].max()

    def body(x):
        spectrum = np.abs(np.fft.rfft(x[:, 0]))
        return spectrum[int(200 * len(x) / RATE):int(240 * len(x) / RATE)].max()

    # a high-pass at 1 kHz takes nearly all of the pad away: the balance has to bring what is left much further up
    assert thin.report["tracks"]["pad"]["balance_db"] > full.report["tracks"]["pad"]["balance_db"] + 20
    s = score(buses={"low": {"tracks": ["kick", "bass"], "strip": [], "level": -40}})
    quiet = render(s, SONG, cache=cache)
    assert low(quiet.mix) < 0.5 * low(full.mix)
    s = score()
    track(s, "pad")["duck"] = {"by": "kick", "depth_db": 30, "beats": 0.5, "below": 500, "curve": "gate"}
    got = render(s, SONG, cache=cache)
    assert body(got.tracks["pad"]) < 0.8 * body(full.tracks["pad"])
    s = score()
    track(s, "pad")["strip"] = [{"kind": "eq", "nothing": 1}]
    with pytest.raises(RenderError, match="'pad'"):
        render(s, SONG, cache=cache)


@pytest.mark.usefixtures("quick")
def test_a_chop_of_the_voice_is_a_sound(cache):
    t = np.arange(int(32 * 4 * 60 / 100 * RATE)) / RATE
    voice = np.repeat((0.3 * np.sin(2 * np.pi * 220 * t))[:, None], 2, axis=1).astype(np.float32)
    none = np.zeros_like(voice)
    audio = {"mix": voice, "instrumental": none, "beat_bass": none, "vocals": voice, "other": none, "bass": none, "drums": none}
    material = Song()
    material.song = DeckSong("1", 100.0, 0, 32, audio)
    s = score(chops={"ah": {"part": "voice", "from": 3, "beats": 1, "root": "A3"}},
              tracks=[{"name": "ah", "sound": "chop.ah", "play": [{"notes": [[1, 1, 4, "A4", 0.9]], "bars": 1, "from": 1, "to": 2}]}])
    x = render(s, material, cache=cache).tracks["ah"][:, 0]
    a = x[1000:9000]
    assert np.fft.rfftfreq(len(a), 1 / RATE)[np.argmax(np.abs(np.fft.rfft(a)))] == pytest.approx(440, abs=8)


@pytest.mark.usefixtures("quick")
def test_a_drum_with_a_pitch_of_its_own_is_tuned_with_the_rest(cache, monkeypatch):
    def make(events, rate, values):
        return _tone(events, rate, values, decay=0.2, wave=lambda t, e: np.sin(2 * np.pi * values["tune"] * t))

    monkeypatch.setitem(reg._SOUNDS, "standin.tom",
                        reg.Sound("standin.tom", "drum", "percussion", "stand-in", make, "own synth",
                                  params={"tune": reg.Param(100, 2000, 1000, "Hz")}))
    s = score(cents=50, tracks=[{"name": "tom", "sound": "standin.tom", "play": [{"pattern": "x...............", "from": 1,
                                                                                  "to": 2}]}])
    x = render(s, SONG, cache=cache).tracks["tom"][:RATE // 4, 0]
    assert np.fft.rfftfreq(1 << 18, 1 / RATE)[np.argmax(np.abs(np.fft.rfft(x, 1 << 18)))] == pytest.approx(1029.3, abs=2)


@pytest.mark.usefixtures("quick")
def test_what_does_nothing_is_said(cache):
    s = score(tracks=[tick(play=[{"pattern": "g...g...g...g...", "from": 1, "to": 2}]),
                      {"name": "pad", "sound": "standin.pad", "duck": {"by": "tick", "depth_db": 9, "beats": 0.5},
                       "play": [{"notes": [[1, 1, 16, "A3", 0.8]], "bars": 1, "from": 1, "to": 2}]}],
              fx=[{"kind": "silence", "from": 8, "to": 11}, {"kind": "impact", "at": 9}])
    said = " | ".join(render(s, SONG, cache=cache).report["warnings"])
    assert "'pad': its duck does nothing" in said and "fx impact at bar 9 is not heard: a silence swallows it" in said


@pytest.mark.usefixtures("quick")
def test_a_track_is_nudged_and_swing_makes_no_slide(cache, monkeypatch):
    s = score(tracks=[tick(nudge_ms=20, play=[{"pattern": "....x.......x...", "from": 1, "to": 2}])])
    sixteenth, late = 15 * RATE / BPM, 0.02 * RATE
    assert onsets(render(s, SONG, cache=cache).tracks["tick"][:, 0]) == pytest.approx(
        [4 * sixteenth + late, 12 * sixteenth + late], abs=1)
    clock = Clock(BPM, RATE)
    rows = [[1, 2, 1, "A1", 0.9], [1, 3, 1, "A1", 0.9], [1, 5, 2, "C2", 0.9], [1, 6, 2, "C2", 0.9]]
    line = {"name": "b", "sound": "standin.bass", "swing": 0.5, "play": [{"notes": rows, "bars": 1, "from": 1, "to": 2}]}
    got = notes_of(line, SOUNDS[3], {}, SONG, clock)
    ends = [n.start + n.length * RATE for n in got]
    assert ends[0] <= got[1].start + 1                 # written to touch: swing moved the first, no slide comes of it
    assert ends[2] > got[3].start + 1000               # written to overlap: it still does


@pytest.mark.usefixtures("quick")
def test_another_run_finds_the_tracks_on_disk(tmp_path):
    (tmp_path / "song").mkdir()
    (tmp_path / "song" / "song.json").write_text("{}")
    material = Song()
    material.folder = tmp_path / "song"
    s = score(tracks=[{"name": "kick", "sound": "kick.house", "play": [{"pattern": "X...X...X...X...", "from": 1, "to": 3}]},
                      {"name": "mine", "sound": "standin.tick", "play": [{"pattern": "x...............", "from": 1, "to": 3}]}])
    first = render(s, material, cache=Cache(folder=tmp_path / "kept"))
    again = render(s, material, cache=Cache(folder=tmp_path / "kept"))          # as a new process finds it: memory empty
    assert (again.report["made"], again.report["kept"]) == (1, 1)       # the studio's kick is found; a stand-in is not trusted
    assert np.array_equal(again.mix, first.mix)
    (tmp_path / "song" / "song.json").write_text('{"changed": 1}')
    assert render(s, material, cache=Cache(folder=tmp_path / "kept")).report["made"] == 2


def test_the_demo_score_is_playable_for_any_song():
    from djai.lean.producer import render_demo, score as sc

    for key, bpm in (("A minor", 95.0), ("F# major", 127.0), ("D minor", 66.0)):
        material = Song()
        material.key, material.bpm, material.bars, material.cents = key, bpm, 96, 12
        material.phrases = [[9.0, 25.0], [41.0, 57.0], [60.0, 68.5]]
        material.chords = [[1, "Dm"], [9, "Bbmaj7"], [41, "C#m"], [60, "F"]]
        made = render_demo.score_for(material)
        facts = {"bars": material.bars, "parts": ("voice",), "tunes": list(material.tunes)}
        assert sc.check(made, facts) == [], key
        assert made["bars"] == 120 and made["cents"] == 12
        voice = next(t for t in made["tracks"] if t["name"] == "voice")
        assert all(1 <= p["take"][0] < p["take"][1] <= material.bars + 1 for p in voice["play"])


# ---------------------------------------------------------------- loudness by section, the clipper, the style's sends
def sections(*rows):
    return [{"name": f"{kind} {a}", "kind": kind, "from": a, "to": b, "energy": 0.5} for kind, a, b in rows]


def three_parts(**changes):
    """8 bars of verse, 8 of drop, 8 of break with the same band throughout: only their kinds tell them apart."""
    tracks = [{"name": "kick", "sound": "standin.kick", "play": [{"pattern": "X...X...X...X...", "from": 1, "to": 25}]},
              {"name": "hats", "sound": "standin.hat", "play": [{"pattern": "..x...x...x...x.", "from": 1, "to": 25}]},
              {"name": "pad", "sound": "standin.pad", "level": 6,
               "play": [{"notes": [[1, 1, 16, "A3", 0.8]], "bars": 1, "from": 1, "to": 25}]}]
    return {"bpm": BPM, "bars": 24, "key": "A minor", "sections": sections(("verse", 1, 9), ("drop", 9, 17), ("break", 17, 25)),
            "tracks": tracks, **changes}


@pytest.fixture
def held_master(monkeypatch):
    """No strips or bus chains, the real master with its rule for the hits."""
    monkeypatch.setattr(desk, "BUS_STRIPS", {})
    monkeypatch.setattr(renderer, "chain_for", lambda role, style: [])


@pytest.fixture
def only_master(held_master, monkeypatch):
    """The same with the master's rules for the hits off, so that levels and warnings can be measured by themselves."""
    usual = devices.master_for
    monkeypatch.setattr(devices, "master_for", lambda style: {**usual(style), "keep_db": 18, "least_crest_db": 0, "least_attack_db": 0})


def part(got, a, b):
    return desk.loudness(got.mix[got.at(a):got.at(b)], RATE)


def test_the_loudness_asked_is_of_the_loudest_eight_bars_and_the_sections_are_set_under_it(only_master, cache):
    got = render(three_parts(master={"lufs": -12}), SONG, cache=cache)
    drop = part(got, 9, 17)
    assert drop == pytest.approx(-12, abs=0.5)
    assert part(got, 1, 9) - drop == pytest.approx(-2.5, abs=0.6)
    assert part(got, 17, 25) - drop == pytest.approx(-4, abs=0.6)
    master = got.report["master"]
    assert master["lufs"] == pytest.approx(-12, abs=0.5) and master["reached"]
    assert [s["asked_db"] for s in master["sections"]] == [-2.5, 0.0, -4.0]
    assert [s["lufs"] for s in master["sections"]] == pytest.approx([-14.5, -12, -16], abs=0.6)


def test_a_section_too_thin_for_its_level_is_lifted_no_further_and_said(only_master, cache):
    thin = three_parts(master={"lufs": -12})
    for name in ("kick", "pad"):
        track(thin, name)["play"] = [{**track(thin, name)["play"][0], "from": 9, "to": 25}]
    got = render(thin, SONG, cache=cache)
    assert got.report["master"]["sections"][0]["level_db"] == pytest.approx(6, abs=0.01)
    assert any("verse 1" in w and "under its level" in w for w in got.report["warnings"])


def all_drop(**changes):
    """``three_parts`` with no quiet section: nothing to keep from flattening."""
    return three_parts(sections=sections(("drop", 1, 25)), **changes)


def test_the_limiter_takes_five_db_at_most_and_says_when_that_is_too_little(only_master, cache):
    peaky = all_drop(master={"lufs": -6})
    peaky["tracks"] = peaky["tracks"][:2]
    got = render(peaky, SONG, cache=cache)
    assert got.report["master"]["max_limiting_db"] <= 5.05 and not got.report["master"]["reached"]
    assert any(w.startswith("master: asked -6.0 LUFS") and "dB under" in w and "denser" in w for w in got.report["warnings"])


def test_the_clipper_of_the_master_is_the_scores_to_set(only_master, cache):
    assert sc.check(three_parts(master={"lufs": -12, "clip_db": 4}), SONG.facts()) == []
    assert any("clip_db" in w for w in sc.check(three_parts(master={"clip_db": 4.5}), SONG.facts()))
    hard = render(three_parts(master={"lufs": -10, "clip_db": 4}), SONG, cache=cache)
    soft = render(three_parts(master={"lufs": -10, "clip_db": 0}), SONG, cache=cache)
    assert (hard.report["master"]["clip_db"], soft.report["master"]["clip_db"]) == (4, 0)
    assert not np.array_equal(hard.mix, soft.mix)
    own = render(three_parts(master={"lufs": -12}, style="club"), SONG, cache=cache)
    assert own.report["master"]["clip_db"] == 3.0


def test_a_track_with_no_sends_of_its_own_gets_the_styles(quick, cache):
    def played(**sends):
        s = score(style="club")
        track(s, "voice").update(sends)
        return render(s, SONG, cache=cache)

    usual, none, own = played(), played(sends={}), played(sends={"room": -12})
    assert usual.report["tracks"]["voice"]["sends"] == {"hall": -20, "echo": -18}
    assert none.report["tracks"]["voice"]["sends"] == {} and own.report["tracks"]["voice"]["sends"] == {"room": -12}
    assert not np.array_equal(usual.mix, none.mix)
    assert render(score(), SONG, cache=cache).report["tracks"]["voice"]["sends"] == {}      # no style, no usual sends


def test_the_verses_keep_their_peak_over_average_through_the_master(only_master, cache):
    got = render(three_parts(master={"lufs": -9}), SONG, cache=cache)
    for row in got.report["master"]["sections"]:
        before, after = row["peak_over_average_db"]
        if row["kind"] == "verse":
            assert after >= min(before - 1.0, 11.0) - 0.1                  # 1 dB, or more while it keeps 11 (DJAI-713)
        bars = [got.mix[got.at(n):got.at(n + 1)] for n in range(row["from"], row["to"])]          # the middle bar speaks
        assert after == pytest.approx(np.median([20 * np.log10(np.abs(x).max() / rms(x)) for x in bars]), abs=0.1)


def test_a_track_with_no_duck_of_its_own_gets_the_styles(quick, cache):
    def played(name="pad", **duck):
        s = score(style="club")
        track(s, name).update(duck)
        return render(s, SONG, cache=cache)

    usual, none, own = played(), played(duck={}), played(duck={"by": "kick", "depth_db": 2, "beats": 0.5})
    assert usual.report["tracks"]["pad"]["duck"] == "7 dB under the kick for 0.6 beats (the style's)"
    assert "duck" not in none.report["tracks"]["pad"] and own.report["tracks"]["pad"]["duck"] == "2 dB under kick for 0.5 beats"
    beat = Clock(BPM, RATE).frame(2)
    on = slice(beat + 200, beat + 2000)
    assert 20 * np.log10(rms(usual.tracks["pad"][on]) / rms(none.tracks["pad"][on])) == pytest.approx(-7, abs=0.7)
    assert usual.report["tracks"]["bass"]["duck"].startswith("10 dB under the kick")         # in place of the low room
    assert "room" in played("bass", duck={}).report["tracks"]["pad"] or "duck" not in played("bass", duck={}).report["tracks"]["bass"]
    assert "duck" not in usual.report["tracks"]["kick"] and "duck" not in render(score(), SONG, cache=cache).report["tracks"]["pad"]


def test_loudness_gives_way_and_the_hits_do_not(only_master, cache, monkeypatch):
    """A drop of the finished mix keeps its attack, as the gate reads it; what it lost on the way is warned of over 3 dB."""
    from djai.lean.producer import render_loud
    loud = render(all_drop(master={"lufs": -6}), SONG, cache=cache)
    drop = loud.report["master"]["sections"][0]
    assert drop["attack_db"] >= render_loud.LEAST_ATTACK_DB and drop["attack_lost_db"] > 3
    assert any("'drop 1'" in w and "of its hits' attack" in w for w in loud.report["warnings"])
    soft = render(all_drop(master={"lufs": -12}), SONG, cache=cache)
    assert soft.report["master"]["reached"] and soft.report["master"]["sections"][0]["attack_lost_db"] < 3
    assert not any("of its hits' attack" in w for w in soft.report["warnings"]) and soft.report["master"]["held_back"] is None
    monkeypatch.setattr(render_loud, "LEAST_ATTACK_DB", drop["attack_db"] + 1.0)        # a floor these drums do reach
    held = render(all_drop(master={"lufs": -6}), SONG, cache=cache)
    m = held.report["master"]
    assert m["sections"][0]["attack_db"] >= render_loud.LEAST_ATTACK_DB - 0.15 and m["lufs"] < loud.report["master"]["lufs"]
    assert m["held_back"]["by"] == "the attack floor" and any("held back by the attack floor" in w for w in held.report["warnings"])


def test_a_level_a_section_names_wins_over_the_table(only_master, cache):
    named = three_parts(master={"lufs": -12})
    named["sections"][2]["level"] = -8
    got = render(named, SONG, cache=cache)
    assert part(got, 17, 25) - part(got, 9, 17) == pytest.approx(-8, abs=0.6)
    assert [row["asked_db"] for row in got.report["master"]["sections"]] == [-2.5, 0.0, -8.0]


def test_a_level_a_track_moves_to_is_heard_as_written(only_master, cache):
    moved = three_parts(master={"lufs": -12})
    for t in moved["tracks"]:
        t["moves"] = {"level": [[1, 0], [17, 0, "hold"], [17.01, -6], [25, -6]]}
    got = render(moved, SONG, cache=cache)
    assert part(got, 17, 25) - part(got, 9, 17) == pytest.approx(-4 - 6, abs=0.8)
    assert got.report["master"]["sections"][2]["written_db"] == pytest.approx(-6, abs=0.3)


def test_a_sung_chorus_stays_under_the_drop_unless_the_score_says_why(only_master, cache):
    chorus = three_parts(master={"lufs": -12}, sections=sections(("chorus", 1, 9), ("drop", 9, 17), ("break", 17, 25)))
    assert render(chorus, SONG, cache=cache).report["master"]["sections"][0]["asked_db"] == -2.0
    close = copy.deepcopy(chorus)
    close["sections"][0]["level"] = -1.0
    assert any("why" in w for w in sc.check(close, SONG.facts()))
    close["sections"][0]["why"] = "the song's peak is its chorus"
    assert sc.check(close, SONG.facts()) == []


def test_a_style_may_say_how_deep_its_clipper_cuts(only_master, cache, monkeypatch):
    usual = styles.style("club")
    assert usual.clip_db is None
    monkeypatch.setattr(styles, "style", lambda name, variant=None: dataclasses.replace(usual, clip_db=1.0))
    got = render(all_drop(master={"lufs": -12}, style="club"), SONG, cache=cache)
    assert got.report["master"]["clip_db"] == 1.0
    data = styles._read("club")
    assert styles.problems({**data, "master": {"lufs": -8, "clip_db": 5}}) == ["master.clip_db: 0 to 4"]


def test_hits_the_clipper_takes_are_said_even_when_the_limiter_takes_nothing(only_master, cache, monkeypatch):
    from djai.lean.producer import render_loud
    monkeypatch.setattr(render_loud, "MOST_ATTACK_LOST_DB", 1.0)        # the clipper takes under 3 dB of these drums
    got = render(all_drop(master={"lufs": -14, "clip_db": 4}), SONG, cache=cache)
    assert got.report["master"]["max_limiting_db"] <= 0.1 and got.report["master"]["sections"][0]["attack_lost_db"] > 1.1
    said = [w for w in got.report["warnings"] if "of its hits' attack" in w]
    assert said and "'drop 1'" in said[0] and "clip_db" in said[0] and "4" in said[0]
    gentle = render(all_drop(master={"lufs": -14, "clip_db": 0}), SONG, cache=cache)
    assert not any("of its hits' attack" in w for w in gentle.report["warnings"])


def test_the_attack_the_chain_takes_is_said_from_the_tracks_to_the_master(only_master, cache):
    crushed = {"drums": {"tracks": ["kick"], "strip": [{"kind": "clip", "relative": True, "ceiling_db": -12, "knee_db": 3}]}}
    hard = render(all_drop(master={"lufs": -14, "clip_db": 0}, buses=crushed), SONG, cache=cache)
    free = render(all_drop(master={"lufs": -14, "clip_db": 0}), SONG, cache=cache)
    chain, bus = hard.report["master"]["attack"], hard.report["buses"]["drums"]
    # a report line, on the gate's reading at the score's own times, with a warning over 3 dB: no limit of its own
    assert bus["attack_lost_db"] > 3 and chain["lost_db"] > chain["warn_over_db"] == 3
    assert chain["before_master_db"] + chain["in_master_db"] == pytest.approx(chain["lost_db"], abs=0.3)
    assert any(w.startswith("master: kick and snare lose") and "'drums'" in w for w in hard.report["warnings"])
    clean = free.report["master"]["attack"]
    assert clean["lost_db"] < clean["warn_over_db"] and abs(clean["before_master_db"]) < 0.1
    assert not any(w.startswith("master: kick and snare lose") for w in free.report["warnings"])


def test_the_audio_as_it_goes_into_the_master_is_carried(only_master, cache):
    whole = render(three_parts(master={"lufs": -12}), SONG, cache=cache)
    some = render(three_parts(master={"lufs": -12}), SONG, bars=(9, 11), cache=cache)
    assert whole.into.shape == whole.mix.shape and whole.into.dtype == np.float32
    assert np.array_equal(some.into, whole.into[whole.at(9):whole.at(11)])
    assert part(whole, 9, 17) != pytest.approx(desk.loudness(whole.into[whole.at(9):whole.at(17)], RATE), abs=0.5)


# ---------------------------------------------------------------- a device that listens to another track
def make_room(key="voice"):
    how = devices.clear("voice_over_music")
    return [{"kind": "dynamic_eq", **how, "key": key}]


def listening(strip=(), **changes):
    """A high pad (1760 Hz) through all 16 bars; the singer only in bars 5 to 9."""
    tracks = [{"name": "bed", "sound": "standin.pad", "strip": list(strip),
               "play": [{"notes": [[1, 1, 16, "A6", 0.8]], "bars": 1, "from": 1, "to": 17}]},
              {"name": "voice", "part": "voice", "play": [{"take": [1, 5], "at": 5}]}]
    return {"bpm": BPM, "bars": BARS, "key": "A minor", "sections": sections(("drop", 1, 17)), "tracks": tracks, **changes}


def bed_db(x, at, a, b):
    y = x[at(a) + 2000:at(b) - 2000, 0]
    w = np.hanning(len(y))
    return 20 * np.log10(2 * abs(np.sum(y * w * np.exp(-2j * np.pi * 1760 * np.arange(len(y)) / RATE))) / w.sum() + 1e-12)


def test_a_strip_may_name_another_track_as_its_key(monkeypatch):
    assert sc.check(listening(make_room()), SONG.facts()) == []
    for bad in ("nobody", "bed"):
        assert any("key" in w for w in sc.check(listening(make_room(bad)), SONG.facts()))
    chain = listening(make_room())
    chain["tracks"][1]["strip"] = make_room("bed")                      # two that listen to each other
    assert any("key" in w for w in sc.check(chain, SONG.facts()))
    assert sc.check(listening(buses={"b": {"tracks": ["bed"], "strip": make_room()}}), SONG.facts()) == []


def test_the_music_dips_while_the_singer_sings_and_not_otherwise(quick, cache):
    plain, keyed = render(listening(), SONG, cache=cache), render(listening(make_room()), SONG, cache=cache)
    dips = [bed_db(keyed.tracks["bed"], keyed.at, a, b) - bed_db(plain.tracks["bed"], plain.at, a, b) for a, b in ((1, 4), (5, 6), (13, 17))]
    assert dips[0] == pytest.approx(0, abs=0.1) and dips[2] == pytest.approx(0, abs=0.1)
    assert dips[1] < -1.2


def test_a_bus_may_listen_to_a_track_too(quick, cache):
    bus = {"b": {"tracks": ["bed"], "strip": make_room()}}
    plain, keyed = render(listening(), SONG, cache=cache), render(listening(buses=bus), SONG, cache=cache)
    assert bed_db(keyed.mix, keyed.at, 1, 4) - bed_db(plain.mix, plain.at, 1, 4) == pytest.approx(0, abs=0.1)
    assert bed_db(keyed.mix, keyed.at, 5, 6) - bed_db(plain.mix, plain.at, 5, 6) < -1.2


def test_a_track_is_made_again_when_what_it_listens_to_changes(quick):
    kept = Cache()
    render(listening(make_room()), SONG, cache=kept)
    later = listening(make_room())
    later["tracks"][1]["play"][0]["at"] = 9
    got = render(later, SONG, cache=kept)
    assert got.report["made"] == 2
    assert bed_db(got.tracks["bed"], got.at, 9, 10) < bed_db(got.tracks["bed"], got.at, 5, 6) - 1.2


# ---------------------------------------------------------------- the singer's key, refused before anything is made
def sung(key="A minor", tune=True, **take):
    tracks = [{"name": "voice", "part": "voice", "play": [{"take": [1, 5], "at": 5, **take}]}]
    if tune:
        tracks.append({"name": "hook", "sound": "standin.pad", "play": [{"tune": "hook", "from": 9, "to": 13}]})
    return {"bpm": BPM, "bars": BARS, "key": key, "sections": sections(("drop", 1, 17)), "tracks": tracks}


FACTS = {**SONG.facts(), "key": "A minor"}


def test_a_tune_in_another_key_than_the_singers_takes_is_refused():
    assert sc.check(sung(), FACTS) == []
    wrong = sc.check(sung("D minor"), FACTS)
    assert len(wrong) == 1 and "5 semitones" in wrong[0] and "D minor" in wrong[0] and "A minor" in wrong[0]
    assert sc.check(sung("B minor", pitch=2), FACTS) == []              # the singer goes with the tune
    assert sc.check(sung("D minor", tune=False), FACTS) == []           # no tune of the song played anew: nothing to clash
    with pytest.raises(RenderError, match="5 semitones"):
        render(sung("D minor"), SONG)


def test_a_take_moved_more_than_two_semitones_needs_a_reason():
    wrong = sc.check(sung(tune=False, pitch=3), FACTS)
    assert len(wrong) == 1 and "+3 semitones" in wrong[0] and "why" in wrong[0]
    assert sc.check(sung(tune=False, pitch=2), FACTS) == []


def test_a_take_moved_far_with_a_reason_is_let_through():
    assert sc.check(sung(tune=False, pitch=3, why="the singer asked for it"), FACTS) == []
    on_the_track = sung(tune=False, pitch=-4)
    on_the_track["tracks"][0]["why"] = "an octave double would not sit"
    assert sc.check(on_the_track, FACTS) == []


def test_a_quiet_lower_copy_beneath_the_singer_is_a_harmony_not_a_move():
    both = sung()
    both["tracks"].append({"name": "voice_low", "part": "voice", "level": -10, "play": [{"take": [1, 5], "at": 5, "pitch": -4}]})
    assert sc.check(both, FACTS) == []
    alone = {**both, "tracks": both["tracks"][1:]}                      # nothing above it: then it is the singer, moved
    assert any("-4 semitones" in w for w in sc.check(alone, FACTS))


def test_a_mix_that_stays_under_minus_11_names_the_bus_that_is_too_peaky(only_master, cache, monkeypatch):
    buses = {"drums": {"tracks": ["kick"]}, "bed": {"tracks": ["pad"]}}
    quiet = all_drop(master={"lufs": -8, "clip_db": 0}, buses=buses)
    usual = devices.master_for
    monkeypatch.setattr(devices, "master_for", lambda style: {**usual(style), "least_crest_db": 17.5})    # a floor that holds it down
    got = render(quiet, SONG, cache=cache)
    assert got.report["master"]["lufs"] < -11
    said = [w for w in got.report["warnings"] if "too peaky or too thin" in w]
    spiky = max(got.report["buses"], key=lambda b: got.report["buses"][b]["peak_over_average_db"])
    assert said and f"{spiky!r}" in said[0] and "-11" in said[0]
    monkeypatch.setattr(devices, "master_for", lambda style: {**usual(style), "least_crest_db": 0})
    loud = render(all_drop(master={"lufs": -9, "clip_db": 3}, buses=buses), SONG, cache=cache)
    asked_quiet = render(all_drop(master={"lufs": -13}, buses=buses), SONG, cache=cache)
    assert loud.report["master"]["lufs"] > -11
    assert not any("too peaky or too thin" in w for r in (loud, asked_quiet) for w in r.report["warnings"])


def test_the_master_reports_the_loss_of_the_scores_own_kick_snare_and_clap(only_master, cache):
    got = render(all_drop(master={"lufs": -8, "clip_db": 3}), SONG, cache=cache)
    m = got.report["master"]
    assert m["attack_lost_on"] == "the hits named"
    assert m["attack_lost_db"] == pytest.approx(m["attack"]["in_master_db"], abs=0.02)          # one function, the same hits


# ---------------------------------------------------------------- memory
def test_returns_run_one_at_a_time_and_let_go_of_what_was_sent():
    """A return holds several copies of what it hears: two at once, or a send kept after it, is what filled the memory."""
    clock = Clock(BPM, RATE)
    total = RATE * 20
    noise = np.random.default_rng(1).standard_normal((total, 2)).astype(np.float32) * 0.1

    def traced(kinds):
        sends = {(kind, ()): noise.copy() for kind in kinds}
        tracemalloc.start()
        out = desk.returns(sends, clock, total)
        peak = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        assert not sends
        return out, peak

    alone = [traced([kind]) for kind in ("room", "hall", "echo")]
    together, peak = traced(["room", "hall", "echo"])
    assert np.array_equal(together, alone[0][0] + alone[1][0] + alone[2][0])
    assert peak < 1.25 * max(p for _, p in alone)


TWENTY = """
import copy, importlib.util, resource, sys
spec = importlib.util.spec_from_file_location("t", sys.argv[1])
t = importlib.util.module_from_spec(spec)
spec.loader.exec_module(t)
t.reg.sounds()
for sound in t.SOUNDS:
    t.reg._SOUNDS[sound.name] = sound
s = t.score()
for i in range(15):
    more = copy.deepcopy(s["tracks"][i % 4])
    more |= {"name": f"{more['name']}{i}", "level": -12, "sends": {"room": -12, "hall": -12, "echo": -12}}
    s["tracks"].append(more)
before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
got = t.render(s, t.SONG, cache=t.Cache(budget=0), workers=1)
print(len(s["tracks"]), (resource.getrusage(resource.RUSAGE_SELF).ru_maxrss - before) * 1024 / got.at(t.BARS + 1))
"""


@pytest.mark.skipif(sys.platform != "linux", reason="ru_maxrss is read as kilobytes, as Linux gives it")
def test_a_twenty_track_render_stays_under_its_memory_limit():
    """The limit: 750 bytes of memory for each frame of the remix, on top of what the imports hold (measured 580 on this
    score). Every track here plays all the way and sends to all three returns, which no song's score does: a real one
    holds about half as much a frame."""
    ran = subprocess.run([sys.executable, "-c", TWENTY, __file__], capture_output=True, text=True, timeout=600,
                         env=os.environ | {"DJAI_PRODUCER_CACHE": "off", "PYTHONPATH": os.pathsep.join(sys.path)})
    assert ran.returncode == 0, ran.stderr[-2000:]
    tracks, a_frame = ran.stdout.split()
    assert int(tracks) == 20
    assert float(a_frame) < 750


def test_a_long_remix_is_made_by_fewer_processes_so_that_they_fit_in_memory():
    """A track in the making takes up to 90 bytes a frame of the remix: a long one is made by fewer at once."""
    four_minutes, long_one, very_long = 240 * RATE, 338 * RATE, 720 * RATE
    assert renderer._side(18, four_minutes, RATE, None, 4) == 3
    assert renderer._side(16, long_one, RATE, None, 4) == 3
    assert renderer._side(16, very_long, RATE, None, 4) == 1          # one process of its own, which takes its samples with it
    assert renderer._side(2, RATE * 30, RATE, None, 4) == 0           # a small job is made in this process
    assert renderer._side(16, very_long, RATE, 1, 4) == 0             # asked for: as asked
    assert renderer._side(16, very_long, RATE, 8, 4) == 3


# ---------------------------------------------------------------- the singer's sends
def singer_alone(**changes):
    """The singer alone, from bar 5 to bar 13."""
    s = score(**changes)
    s["tracks"] = [track(s, "voice") | {"sends": {"hall": -6}}]
    return s


def wet(s, cache, dry=None):
    """What the sends add to the mix."""
    plain = copy.deepcopy(s)
    plain["tracks"][0]["sends"] = {}
    return render(s, SONG, cache=cache).mix - render(plain, SONG, cache=cache).mix


def test_the_singers_own_reverb_gives_way_while_he_sings_and_rings_on_after(quick, cache, monkeypatch):
    clock = Clock(BPM, RATE)
    ducked = wet(singer_alone(), cache)
    monkeypatch.setattr(desk, "SUNG_DUCK_DB", 0.0)
    plain = wet(singer_alone(), cache)
    singing = slice(clock.frame(7), clock.frame(12))
    after = slice(clock.frame(13.5), clock.frame(14.5))
    assert 20 * np.log10(rms(ducked[singing]) / rms(plain[singing])) < -3
    assert rms(ducked[after]) > 1e-4                       # it rings on past the section's end
    assert 20 * np.log10(rms(ducked[after]) / rms(plain[after])) > -0.5


def test_the_hole_before_a_drop_holds_the_singer_but_nothing_of_his_reverb(quick, cache):
    clock = Clock(BPM, RATE)
    s = singer_alone(fx=[{"kind": "silence", "from": 8.5, "to": 9, "but": ["voice"]}])
    hole = slice(clock.frame(8.5) + 200, clock.frame(9) - 200)
    assert np.abs(wet(s, cache)[hole]).max() < 1e-6
    assert rms(render(s, SONG, cache=cache).tracks["voice"][hole]) > 0.01
    assert rms(wet(s, cache)[slice(clock.frame(9.25), clock.frame(10))]) > 1e-4          # and it is back after


def test_a_written_send_of_the_styles_own_is_the_same_sound_not_twice_as_much(quick, cache):
    def played(**voice):
        s = score(style="club")
        track(s, "voice").update(voice)
        return render(s, SONG, cache=cache).mix

    assert np.array_equal(played(), played(sends=dict(styles.style("club").sends["voice"])))


# ---------------------------------------------------------------- the returns and buses by themselves, and a send's width
def sent(width=None, **voice):
    s = score()
    track(s, "pad")["sends"] = {"hall": -6, "echo": -12}
    track(s, "voice")["sends"] = {"hall": -6}
    if width is not None:
        track(s, "pad")["send_width"] = width
    track(s, "voice").update(voice)
    return s


def test_returns_and_buses_are_given_only_when_asked_and_add_up_to_what_goes_into_the_master(quick, cache):
    plain = render(sent(), SONG, cache=cache)
    asked = render(sent(), SONG, cache=cache, parts=True)
    assert plain.returns is None and plain.buses is None
    assert np.array_equal(plain.mix, asked.mix)
    assert set(asked.returns) == {"hall", "echo", "hall (singer)"}
    assert set(asked.buses) == {"desk drums", "bass", "desk music", "desk voice"} or set(asked.buses) >= {"desk drums", "desk voice"}
    total = sum(asked.returns.values()) + sum(asked.buses.values())
    assert np.abs(total - asked.into).max() < 1e-5
    part = render(sent(), SONG, bars=(7, 9), cache=cache, parts=True)
    assert part.returns["hall"].shape == part.mix.shape
    assert np.array_equal(part.returns["hall"], asked.returns["hall"][asked.at(7):asked.at(9)])


def test_a_sends_width_narrows_what_comes_back_and_one_is_as_made(quick, cache):
    usual = render(sent(), SONG, cache=cache, parts=True)
    assert np.array_equal(render(sent({"hall": 1}), SONG, cache=cache).mix, usual.mix)
    mono = render(sent({"hall": 0}), SONG, cache=cache, parts=True)
    half = render(sent({"hall": 0.5}), SONG, cache=cache, parts=True)
    side = lambda x: rms(x[:, 0] - x[:, 1])
    mid = lambda x: x[:, 0] + x[:, 1]
    assert side(usual.returns["hall"]) > 1e-4
    assert side(mono.returns["hall"]) < 1e-7
    assert side(half.returns["hall"]) == pytest.approx(0.5 * side(usual.returns["hall"]), rel=0.01)
    assert np.allclose(mid(mono.returns["hall"]), mid(usual.returns["hall"]), atol=1e-5)
    assert np.array_equal(mono.returns["echo"], usual.returns["echo"])
    assert np.array_equal(mono.returns["hall (singer)"], usual.returns["hall (singer)"])


def test_a_sends_width_the_renderer_cannot_honour_is_refused(cache):
    for bad in ({"plate": 0.5}, {"hall": 2}, {"hall": "narrow"}):
        with pytest.raises(RenderError, match="send_width"):
            render(sent(bad), SONG, cache=cache)


# ---------------------------------------------------------------- for a caller that has the finished file
def test_the_tracks_of_a_finished_remix_come_without_buses_or_master(quick, cache, monkeypatch):
    s = score(fx=[{"kind": "silence", "from": 8.5, "to": 9, "but": ["voice"]}])
    full = render(s, SONG, cache=cache)
    for owner, name in ((desk, "returns"), (renderer.levels, "master"), (renderer.levels, "at_levels")):
        monkeypatch.setattr(owner, name, lambda *a, **k: pytest.fail(f"{name} ran"))
    again = render(s, SONG, cache=cache, finished=(full.mix, full.report))
    assert np.array_equal(again.mix, full.mix) and again.report == full.report and again.into is None
    assert list(again.tracks) == list(full.tracks)
    for name in full.tracks:
        assert np.array_equal(again.tracks[name], full.tracks[name]), name
    some = render(s, SONG, bars=(7, 9), cache=cache, finished=(full.mix, full.report))
    assert np.array_equal(some.mix, full.mix[full.at(7):full.at(9)])
    assert np.array_equal(some.tracks["pad"], full.tracks["pad"][full.at(7):full.at(9)]) and some.at(7) == 0


def test_a_finished_file_of_another_length_is_refused(quick, cache):
    full = render(score(), SONG, cache=cache)
    with pytest.raises(RenderError, match="finished"):
        render(score(), SONG, cache=cache, finished=(full.mix[:-RATE], full.report))


# ---------------------------------------------------------------- what the kept tracks are named by
NO_SOUND = ("checks.py", "checks_steps.py", "gate.py", "voice_out.py", "agent.py", "__main__.py")


def test_a_change_in_the_checks_does_not_throw_the_kept_tracks_away(tmp_path, monkeypatch):
    kept = importlib.import_module("djai.lean.producer.render_cache")
    for name in ("producer/render_track.py", *(f"producer/{n}" for n in NO_SOUND)):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text("x = 1\n")
    monkeypatch.setattr(kept, "LEAN", tmp_path)

    def named():
        kept.fingerprint.cache_clear()
        return kept.fingerprint()

    before = named()
    for name in NO_SOUND:
        (tmp_path / "producer" / name).write_text("x = 2\n")
        assert named() == before, name
    (tmp_path / "producer" / "render_track.py").write_text("x = 2\n")
    assert named() != before
    kept.fingerprint.cache_clear()


def test_nothing_that_makes_a_track_reads_the_files_left_out_of_its_name():
    root = Path(renderer.__file__).parent
    makers = [p for p in root.glob("*.py") if p.name.startswith(("sounds_", "voice", "render_track", "value_moves", "material", "racks",
                                                                   "synth_dsp", "drum_maker", "risers", "devices_"))
              and p.name not in ("devices_master.py", "devices_room.py", "voice_out.py")]
    assert len(makers) > 10
    names = "|".join(n[:-3] for n in NO_SOUND if n != "__main__.py")
    reads = re.compile(rf"^\s*(from \.+ import .*\b({names})\b|from \.+({names}) import)", re.M)
    assert [p.name for p in makers if reads.search(p.read_text())] == []


def test_tracks_only_gives_the_same_tracks_and_runs_no_desk(quick, cache, monkeypatch):
    s = score(fx=[{"kind": "silence", "from": 8.5, "to": 9, "but": ["voice"]}])
    full = render(s, SONG, cache=cache)
    for owner, name in ((desk, "returns"), (renderer.levels, "master"), (renderer.levels, "at_levels")):
        monkeypatch.setattr(owner, name, lambda *a, **k: pytest.fail(f"{name} ran"))
    alone = render(s, SONG, cache=cache, tracks_only=True)
    assert alone.mix is None and alone.into is None and list(alone.tracks) == list(full.tracks)
    for name in full.tracks:
        assert np.array_equal(alone.tracks[name], full.tracks[name]), name
    assert alone.report["tracks"]["pad"]["balance_db"] == full.report["tracks"]["pad"]["balance_db"]
    assert alone.report["seconds"] == full.report["seconds"] and alone.report["bpm"] == full.report["bpm"]
    some = render(s, SONG, bars=(7, 9), cache=cache, tracks_only=True)
    assert some.at(7) == 0 and np.array_equal(some.tracks["bass"], full.tracks["bass"][full.at(7):full.at(9)])


def test_the_slowest_tracks_are_made_first():
    """Only the order the builders take them in: a hat made hit by hit costs ten times a note of anything else."""
    def job(sound=None, notes=0, takes=0):
        return types.SimpleNamespace(sound=None if sound is None else types.SimpleNamespace(name=sound), notes=[0] * notes, takes=[0] * takes)

    jobs = [job("bass.sub", notes=400), job("kit.club_openhat", notes=300), job(takes=13), job("kit.club_kick", notes=340),
            job("kit.club_shaker", notes=600), job("perc.tek", notes=100)]
    assert sorted(range(len(jobs)), key=lambda k: -renderer._cost(jobs[k])) == [4, 1, 2, 0, 3, 5]


@pytest.mark.skipif(sys.platform != "linux", reason="the builders are forked only here")
def test_a_forked_builder_keeps_its_linear_algebra_to_one_thread(monkeypatch):
    """The builders run side by side already; threads of their own only spin, which took a tenth of a cold render."""
    threadpoolctl = pytest.importorskip("threadpoolctl")

    def told(job, material):
        return [d["num_threads"] for d in threadpoolctl.threadpool_info() if d["user_api"] == "blas"]

    monkeypatch.setattr(renderer, "build", told)
    jobs = [types.SimpleNamespace(sound=None, notes=[], takes=[0]) for _ in range(2)]
    for counts in renderer._build_all(jobs, None, 2):
        assert counts and set(counts) == {1}


def test_a_mix_that_came_in_under_the_attack_floor_loses_nothing_more():
    """The lead's decision (DJAI-713): the floor is the lower of 5 dB and what went in, with nothing further taken."""
    assert renderer.levels._least_attack(7.4) == renderer.levels.LEAST_ATTACK_DB == 5.0
    assert renderer.levels._least_attack(5.0) == 5.0
    assert renderer.levels._least_attack(3.2) == 3.2


def test_the_masters_own_attack_floor_takes_nothing_from_a_mix_that_came_in_under_it():
    """The lead's decision (DJAI-713), in the master as in the section rounds: the lower of 5 dB and what went in."""
    from djai.lean.producer import devices_master as dm

    rate = 44100                                                   # the gate's kick finder reads at this rate
    t = np.arange(int(0.12 * rate)) / rate
    thump = (np.sin(2 * np.pi * 60 * t) * np.exp(-t / 0.04))[:, None]

    def mix(strength):
        x = np.random.default_rng(2).standard_normal((rate * 12, 2)) * 0.02
        for k in range(0, len(x) - len(t), rate // 2):
            x[k:k + len(t)] += strength * thump
        return x / np.abs(x).max()

    soft, hard = (dm._Hits(mix(strength), 18.0, 9.0, 5.0, rate) for strength in (0.03, 1.0))
    assert 0 < soft.before < 5.0 and soft.attack_floor == soft.before
    assert hard.before > 5.0 and hard.attack_floor == 5.0


def test_what_the_studio_writes_into_a_songs_folder_does_not_make_it_another_song(tmp_path):
    """The takes' readings are written during a run: with them in the song's name, every kept track was lost mid-run."""
    (tmp_path / "song.json").write_text("{}")
    (tmp_path / "vocals.npy").write_bytes(b"x" * 10)
    material = types.SimpleNamespace(folder=tmp_path, bpm=120.0)
    before = renderer._identity(material)
    (tmp_path / "takes.json").write_text('{"read": {}}')
    (tmp_path / "producer.json").write_text("{}")
    assert renderer._identity(material) == before
    (tmp_path / "words.json").write_text("[]")                          # a file of the song's own does
    assert renderer._identity(material) != before


def test_a_quiet_section_may_lose_more_than_a_db_while_it_keeps_eleven(monkeypatch):
    """The lead's rule (DJAI-713): a verse that went in spiky does not hold a finished song down; a drop's floor still does."""
    from djai.lean.producer import render_loud as loud

    sections = [{"kind": "verse", "from": 1, "to": 9}, {"kind": "drop", "from": 9, "to": 17}]
    gone_in, out = np.zeros((4, 2)), np.ones((4, 2))
    read = {}
    monkeypatch.setattr(loud, "_peak_over_average", lambda x, clock, s: read[s["kind"]][int(x[0, 0])])
    monkeypatch.setattr(loud, "_attack", lambda x, clock, s: 9.0)

    def spare(verse, drop=(16.0, 15.5)):
        read.update(verse=verse, drop=drop)
        return loud._spare(gone_in, out, None, sections)

    assert spare((15.0, 13.5))["a quiet section"] == pytest.approx(2.5)        # lost 1.5, keeps 13.5: it holds nothing
    assert spare((11.5, 10.4))["a quiet section"] == pytest.approx(-0.1)       # lost 1.1 and under 11: it holds
    assert spare((10.0, 9.4))["a quiet section"] == pytest.approx(0.4)         # came in under 11: 1 dB, as before
    got = spare((15.0, 13.5), drop=(9.5, 8.4))
    assert min(got, key=got.get) == "peak over average" and got["peak over average"] < 0


def test_the_master_says_nothing_of_a_quiet_section_that_keeps_eleven():
    from djai.lean.producer import render_loud as loud

    assert loud._quiet_spare(15.4, 11.2) >= -0.1                               # 4.2 dB lost, 11.2 kept: silent
    assert loud._quiet_spare(11.5, 10.2) < -0.1


def _desk(parts, asked=-9.0, master=None, written=None):
    """The level loop over parts of noise, ``(kind, dB of the part as it goes in)`` of 8 bars each, and a master that only
    gains: ``{name: dB under the loudest 8 bars as the part comes out}``, and the rows of the report."""
    from djai.lean.producer import render_loud as loud
    from djai.lean.producer.render_parts import Clock

    clock = Clock(BPM, 8000)
    rng = np.random.default_rng(3)
    sections, sound = [], []
    for k, (kind, db) in enumerate(parts):
        sections.append({"name": f"{kind}{k}", "kind": kind, "from": 1 + 8 * k, "to": 9 + 8 * k})
        n = clock.frame(9 + 8 * k) - clock.frame(1 + 8 * k)
        sound.append(rng.standard_normal((n, 2)).astype(np.float32) * 10 ** (db / 20) * 0.05)
    run = master or (lambda x, fixed_gain_db=0.0, **k: (x * np.float32(10 ** (fixed_gain_db / 20)), {"max_limiting_db": 0.0}))
    out, report, _, _ = loud.master(np.concatenate(sound), clock, sections, asked, run, written or [0.0] * len(parts), [], 0.0)
    levels = loud.measure(out, clock.rate, clock.bpm, sections)
    return {s["name"]: p - levels[0] for s, p in zip(sections, levels[1])}, report["sections"]


def test_a_build_stands_three_db_under_the_drop_it_leads_into_not_under_the_loudest():
    """A build before a weaker drop was lifted to 2.5 dB under the strongest one and stood as loud as its own (DJAI-713)."""
    at, rows = _desk([("build", -8), ("drop", 0), ("build", -8), ("drop", -12), ("build", -8)])
    assert at["drop3"] - at["build2"] == pytest.approx(3.0, abs=0.4)
    assert at["drop1"] - at["build0"] == pytest.approx(3.0, abs=0.4)
    assert at["build4"] == pytest.approx(-2.5, abs=0.4)          # no drop follows it: the table's place, as before
    assert rows[2]["asked_db"] == pytest.approx(at["drop3"] - 3.0, abs=0.4)


def test_a_move_in_the_loudest_section_does_not_ask_it_to_lie_under_itself():
    """A drop moved 3 dB down and asked to lie 3 dB under the loudest, which is itself, cut every section to the clamp."""
    at, rows = _desk([("verse", 0), ("drop", 0)], written=[0.0, -3.0])
    assert at["verse0"] == pytest.approx(-2.5, abs=0.4) and at["drop1"] == pytest.approx(0.0, abs=0.1)
    assert all(r["level_db"] > -8 for r in rows)


def test_the_bass_tools_own_level_moves_are_not_the_scores_written_moves(only_master, cache):
    """The bass line mutes itself where the singer is alone: counted as written, that asked verses 11 dB down (DJAI-713)."""
    moved = three_parts(master={"lufs": -12})
    line = copy.deepcopy(moved["tracks"][0]) | {"name": "bass line", "moves": {"level": [[1, 0], [17, -24, "hold"]]}}
    moved["tracks"].append(line)
    got = render(moved, SONG, cache=cache)
    assert got.report["master"]["sections"][2]["written_db"] == 0.0
