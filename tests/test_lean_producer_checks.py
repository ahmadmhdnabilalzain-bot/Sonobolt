"""Every line of ``producer.checks`` proven on made-up audio: a sound little remix passes it, a broken one makes it fire.

The song, the instruments and the renderer here are stand-ins made by numbers (the real ``Material`` and ``render`` are other
parts). They prove that a line reacts to the fault it names, not how often it is right on real music.
"""
from __future__ import annotations

import copy
import functools
import json
import math
import os
import weakref
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import soundfile as sf
from scipy.ndimage import uniform_filter1d
from scipy.signal import butter, sosfilt

from djai.lean import limiter, loudness
from djai.lean.producer import checks, passage, sound_registry, standards
from djai.lean.producer import render as renderer
from djai.lean.producer import render_loud
from djai.lean.producer.score import hits, midi

RATE = 16000
SONG_BPM, SONG_BARS, BPM, BARS = 100, 32, 160, 48          # a fast remix: less audio to make and read


def _env(n: int, decay_s: float, attack_s: float = 0.002) -> np.ndarray:
    t = np.arange(n) / RATE
    return np.minimum(t / attack_s, 1.0) * np.exp(-t / decay_s)


def _noise(n: int, seed: int) -> np.ndarray:
    return np.random.default_rng(seed).standard_normal(n)


def _kick(seed: int = 0) -> np.ndarray:
    n = int(0.25 * RATE)
    t = np.arange(n) / RATE
    return np.sin(2 * np.pi * (50 * t + 70 * 0.03 * (1 - np.exp(-t / 0.03)))) * _env(n, 0.09)


def _snare(seed: int = 0) -> np.ndarray:
    n = int(0.2 * RATE)
    high = sosfilt(butter(2, 1200, "highpass", fs=RATE, output="sos"), _noise(n, 11 + seed))
    return (0.5 * high + 0.5 * np.sin(2 * np.pi * 190 * np.arange(n) / RATE)) * _env(n, 0.05)


def _hat(seed: int = 0) -> np.ndarray:
    n = int(0.08 * RATE)
    return sosfilt(butter(4, 7000, "highpass", fs=RATE, output="sos"), _noise(n, 23 + seed)) * _env(n, 0.018)


def _tone(pitch: float, seconds: float, harmonics: tuple[float, ...], attack: float = 0.008, release: float = 0.03) -> np.ndarray:
    n = max(int(seconds * RATE), 1)
    t = np.arange(n) / RATE
    f = 440.0 * 2 ** ((pitch - 69) / 12)
    x = sum(a * np.sin(2 * np.pi * f * (k + 1) * t) for k, a in enumerate(harmonics) if f * (k + 1) < RATE / 2)
    return x * np.clip(np.minimum(t / attack, (seconds - t) / release), 0, 1)


DRUMS = {"kick": (_kick, 0.9), "snare": (_snare, 0.5), "hats": (_hat, 0.16)}
VOICE_H, LEAD_H, PAD_H, BASS_H = (1.0, 0.6, 0.45, 0.3, 0.2), (1.0, 0.5, 0.33, 0.25), (1.0, 0.3, 0.1), (1.0, 0.35)


def _add(out: np.ndarray, x: np.ndarray, at_s: float, gain: float = 1.0) -> None:
    a = int(round(at_s * RATE))
    if a < 0:
        x, a = x[-a:], 0
    n = min(len(x), len(out) - a)
    if n > 0:
        out[a:a + n] += gain * x[:n]


def _stereo(x: np.ndarray) -> np.ndarray:
    return np.repeat(np.asarray(x, np.float32)[:, None], 2, axis=1)


# ---------------------------------------------------------------- the made-up song

HOOK = [[1, 1, 4, "A3", 0.9], [1, 5, 4, "C4", 0.9], [1, 9, 6, "E4", 1.0], [2, 1, 4, "F4", 0.9], [2, 7, 8, "C4", 0.9],
        [3, 1, 4, "G4", 1.0], [3, 5, 4, "E4", 0.9], [3, 11, 5, "C4", 0.8], [4, 1, 6, "D4", 0.9], [4, 9, 7, "B3", 0.9]]
VERSE = [[1, 1, 3, "E4", 0.8], [1, 5, 3, "E4", 0.8], [1, 11, 5, "C4", 0.8], [2, 3, 6, "A3", 0.8], [2, 11, 4, "C4", 0.8]]
CHORDS = (("A3", "C4", "E4"), ("F3", "A3", "C4"), ("C4", "E4", "G4"), ("G3", "B3", "D4"))
ROOTS = ("A1", "F1", "C2", "G1")
HOOK_AT = (9, 21)
SUNG = ((5, 9, "verse"), (9, 13, "hook"), (17, 21, "verse"), (21, 25, "hook"))


def _song_events(part: str) -> list[tuple[float, float, str, float]]:
    """``(beat from 0, beats long, what, velocity)`` of one part of the song."""
    out = []
    for bar in range(SONG_BARS):
        b = 4.0 * bar
        if part == "drums":
            out += [(b, 0, "kick", 0.8), (b + 2, 0, "kick", 0.8), (b + 1, 0, "snare", 0.8), (b + 3, 0, "snare", 0.8)]
            out += [(b + k / 2, 0, "hats", 0.6) for k in range(8)]
        if part == "bass":
            out.append((b, 3.5, ROOTS[bar % 4], 0.8))
        if part == "music":
            out += [(b, 3.9, p, 0.8) for p in CHORDS[bar % 4]]
    if part == "voice":
        for a, z, what in SUNG:
            notes, length = (HOOK, 4) if what == "hook" else (VERSE, 2)
            for start in range(a, z, length):
                out += [(4.0 * (start - 1 + n[0] - 1) + (n[1] - 1) / 4, n[2] / 4, n[3], n[4]) for n in notes]
    return out


GAINS = {"voice": 0.22, "drums": 0.45, "bass": 0.14, "music": 0.12}
SHAPES = {"voice": VOICE_H, "bass": BASS_H, "music": PAD_H}


@functools.lru_cache(maxsize=None)
def _song(part: str, bpm: float, pitch: float) -> np.ndarray:
    beat = 60.0 / bpm
    out = np.zeros(int((SONG_BARS * 4 + 2) * beat * RATE))
    for at, length, what, velocity in _song_events(part):
        if what in DRUMS:
            make, gain = DRUMS[what]
            _add(out, make(), at * beat, gain * velocity * GAINS[part])
        else:
            _add(out, _tone(midi(what) + pitch, length * beat, SHAPES[part]), at * beat, GAINS[part] * velocity)
    return out


def _take(part: str, a: float, b: float, bpm: float, stretch: float = 1, pitch: float = 0) -> np.ndarray:
    beat = 60.0 / (bpm / stretch)
    x = _song(part, bpm / stretch, pitch)
    i = int(round((a - 1) * 4 * beat * RATE))
    n = int(round((b - a) * stretch * 4 * 60.0 / bpm * RATE))
    out = np.zeros(n)
    got = x[i:i + n]
    out[:len(got)] = got
    return _stereo(out)


def _tune(notes: list, where: list) -> SimpleNamespace:
    return SimpleNamespace(bars=4, notes=[list(n) for n in notes], **{"from": where[0]}, where=where, sure=0.9)


MATERIAL = SimpleNamespace(rate=RATE, bpm=SONG_BPM, bars=SONG_BARS, parts=["voice", "drums", "bass", "music"],
                           tunes={"hook": _tune(HOOK, list(HOOK_AT))}, chords=[], key="A minor", cents=0, sections=[], words=[], take=_take)

# ---------------------------------------------------------------- the made-up remix

FOUR = "X...x...x...x..."


def _play(pattern: str, a: float, b: float) -> dict:
    return {"pattern": pattern, "from": a, "to": b}


def _score() -> dict:
    sections = [("intro", "intro", 1, 9, 0.55), ("verse", "verse", 9, 17, 0.5), ("build", "build", 17, 21, 0.65), ("drop 1", "drop", 21, 29, 1.0),
                ("break", "break", 29, 33, 0.3), ("drop 2", "drop", 33, 41, 0.98), ("outro", "outro", 41, 49, 0.45)]
    chords = [[1 + k, 1, 16, p, 0.8] for k in range(4) for p in CHORDS[k]]
    bass = [[1 + k, step, 2, ROOTS[k].replace("1", "2") if "1" in ROOTS[k] else ROOTS[k], 0.9] for k in range(4) for step in (3, 7, 11, 15)]
    return {"style": "standin", "bpm": BPM, "bars": BARS, "key": "A minor",
            "sections": [{"name": n, "kind": k, "from": a, "to": b, "energy": e} for n, k, a, b, e in sections],
            "tracks": [
                {"name": "kick", "sound": "kick.standin", "play": [_play(FOUR, 1, 9), _play(FOUR, 17, 19), _play(FOUR, 21, 29), _play(FOUR, 33, 49)]},
                {"name": "snare", "sound": "snare.standin", "play": [_play("....x.......x...", 9, 17), _play("....x.......x...", 21, 29),
                                                                    _play("....x.......x...", 33, 41), _play("x...x...x...x...|x.x.x.x.xxxxxxxx", 19, 21)]},
                {"name": "hats", "sound": "hat.standin", "play": [_play("..x...x...x...x.", 1, 17), _play("x.x.x.x.x.x.x.x.", 21, 29),
                                                                  _play("x.xxx.xxx.xxx.xx", 33, 41), _play("..x...x...x...x.", 41, 49)]},
                {"name": "bass", "sound": "bass.standin", "duck": {"by": "kick", "depth_db": 12, "beats": 0.75},
                 "play": [{"notes": bass, "bars": 4, "from": 21, "to": 29}, {"notes": bass, "bars": 4, "from": 33, "to": 41}]},
                {"name": "chords", "sound": "pad.standin", "play": [{"notes": chords, "bars": 4, "from": 9, "to": 41}]},
                {"name": "hook", "sound": "lead.standin", "play": [{"tune": "hook", "octave": 1, "from": 21, "to": 29}, {"tune": "hook", "octave": 1, "from": 33, "to": 41}]},
                {"name": "voice", "part": "voice", "play": [{"take": [5, 13], "at": 9}, {"take": [21, 25], "at": 29}, {"take": [9, 13], "at": 33},
                                                              {"take": [13, 17], "at": 41}]},       # song bars where nobody sings
            ],
            "fx": [{"kind": "riser", "from": 17, "to": 21}, {"kind": "impact", "at": 21}, {"kind": "riser", "from": 31, "to": 33}, {"kind": "impact", "at": 33}],
            "master": {"lufs": -10}}


LEVELS = {"kick": 0.75, "snare": 0.35, "hats": 0.28, "bass": 0.34, "chords": 0.04, "hook": 0.08, "voice": 1.1}



@pytest.fixture(autouse=True)
def _each_line_at_its_own_grade(request, monkeypatch):
    """In a remix a limit of our own only warns (``checks.SOURCES``). A test of a line reads the grade under that rule, so it takes every
    line as the owner's; the tests of the rule itself end in ``as_delivered``."""
    if not request.node.originalname.endswith("as_delivered"):
        monkeypatch.setattr(checks, "SOURCES", {name: (checks.OWNER, what) for name, (_, what) in checks.SOURCES.items()})

def _bar_s(bar: float) -> float:
    return (bar - 1) * 4 * 60.0 / BPM


def _track(track: dict, score: dict, material) -> np.ndarray:
    out = np.zeros(int(_bar_s(score["bars"] + 1) * RATE))
    step_s = 60.0 / BPM / 4
    name = track["name"]
    for play in track["play"]:
        if "pattern" in play:
            bars = play["pattern"].count("|") + 1
            make, _ = DRUMS["kick" if name == "kick" else "snare" if name == "snare" else "hats"]
            for start in np.arange(play["from"], play["to"], bars):
                for b, s, velocity in hits(play["pattern"]):
                    if start + b < play["to"]:
                        _add(out, make(), _bar_s(start + b) + (s + track.get("swing", 0) * (s % 2)) * step_s, velocity * LEVELS[name])
        elif "take" in play:
            a, b = play["take"]
            x = material.take(track["part"], a, b, BPM, play.get("stretch", 1), play.get("pitch", 0))
            _add(out, x.mean(axis=1), _bar_s(play["at"]), LEVELS.get(name, 1.0))
        else:
            if "tune" in play:
                tune = material.tunes[play["tune"]]
                notes, length, shift = tune.notes, tune.bars, 12 * play.get("octave", 0)
            else:
                notes, length, shift = play["notes"], play["bars"], 0
            shape = BASS_H if name == "bass" else PAD_H if name == "chords" else LEAD_H
            for start in np.arange(play["from"], play["to"], length):
                for bar, step, long, pitch, velocity in notes:
                    at = start + bar - 1
                    if at < play["to"]:
                        _add(out, _tone(midi(pitch) + shift + score.get("cents", 0) / 100, long * step_s, shape),
                             _bar_s(at) + (step - 1) * step_s, velocity * LEVELS[name])
    if duck := track.get("duck"):
        by = next(t for t in score["tracks"] if t["name"] == duck["by"])
        gain = np.ones(len(out))
        n = int(duck["beats"] * 60.0 / BPM * RATE)
        shape = 1 - (1 - 10 ** (-duck["depth_db"] / 20)) * np.clip(2 * (1 - np.arange(n) / n), 0, 1)
        for play in by["play"]:
            for start in range(int(play["from"]), int(play["to"])):
                for _, s, _v in hits(play["pattern"].split("|")[0]):
                    i = int((_bar_s(start) + s * step_s) * RATE)
                    gain[i:i + n] = np.minimum(gain[i:i + n], shape[:len(gain[i:i + n])])
        out = out * gain
    return out


def _fx(score: dict) -> np.ndarray:
    out = np.zeros(int(_bar_s(score["bars"] + 1) * RATE))
    for k, item in enumerate(score.get("fx", [])):
        if item["kind"] == "riser":
            n = int((_bar_s(item["to"]) - _bar_s(item["from"])) * RATE)
            x = sosfilt(butter(2, 2000, "highpass", fs=RATE, output="sos"), _noise(n, 40 + k)) * np.linspace(0, 1, n) ** 2
            _add(out, x, _bar_s(item["from"]), 0.05)
        elif item["kind"] == "impact":
            n = int(1.5 * RATE)
            _add(out, sosfilt(butter(2, 3000, "lowpass", fs=RATE, output="sos"), _noise(n, 60 + k)) * _env(n, 0.4), _bar_s(item["at"]), 0.12)
    return out


def _master(tracks: dict[str, np.ndarray], lufs: float) -> np.ndarray:
    mix = sum(tracks.values()).astype(np.float64)
    mix = mix * 10 ** ((lufs - render_loud.measure(mix, RATE, BPM)[0]) / 20)          # as the renderer: the loudest 8 bars
    ceiling = 10 ** (-2.6 / 20)
    mix = mix * limiter.smooth_gain(np.abs(mix).max(axis=1).astype(np.float32), ceiling, RATE)[:, None]
    mix = mix * 10 ** ((lufs - render_loud.measure(mix, RATE, BPM)[0]) / 20)
    mix = mix * limiter.smooth_gain(limiter.peak_envelope(mix), 10 ** (-1.2 / 20), RATE)[:, None]          # the true peak
    return mix.astype(np.float32)


def _wide(name: str, x: np.ndarray) -> np.ndarray:
    """Hats and chords a little to the sides, as a mix has them."""
    out = _stereo(x)
    if name in ("hats", "chords"):
        out[:, 1] = np.roll(out[:, 1], 9 if name == "hats" else 260)
    return out


@functools.lru_cache(maxsize=None)
def _cached_track(key: str) -> np.ndarray:
    track, score = json.loads(key)
    return _wide(track["name"], _track(track, score, MATERIAL))


@functools.lru_cache(maxsize=None)
def _mixed(key: str) -> np.ndarray:
    """The finished mix of an unedited score, made once."""
    score = json.loads(key)
    return _master(_tracks(score, MATERIAL), score["master"]["lufs"])


def _tracks(score: dict, material) -> dict[str, np.ndarray]:
    tracks = {}
    for t in score["tracks"]:
        by = [x for x in score["tracks"] if x["name"] == t.get("duck", {}).get("by")]
        context = {"bars": score["bars"], "cents": score.get("cents", 0), "tracks": by}
        if material is MATERIAL:
            tracks[t["name"]] = _cached_track(json.dumps([t, context], sort_keys=True))
        else:
            tracks[t["name"]] = _wide(t["name"], _track(t, {**context, "tracks": by}, material))
    tracks["fx"] = _stereo(_fx(score))
    return tracks


def render(score: dict, edit=None, after=None, material=MATERIAL) -> SimpleNamespace:
    """``edit(tracks)`` changes the tracks before the mix is made, ``after(mix)`` the finished mix."""
    tracks = _tracks(score, material)
    if edit or material is not MATERIAL:
        tracks = {k: v.copy() for k, v in tracks.items()}
        if edit:
            edit(tracks)
        mix = _master(tracks, score["master"]["lufs"])
    else:
        mix = _mixed(json.dumps(score, sort_keys=True)).copy()
    if after:
        mix = after(mix)
    return SimpleNamespace(rate=RATE, mix=mix, tracks=tracks, at=lambda bar: int(round(_bar_s(bar) * RATE)), report={})


def lines(score: dict, names: tuple[str, ...], edit=None, after=None, material=MATERIAL) -> dict[str, checks.Line]:
    got = checks.check(render(score, edit, after, material), score, material, only=names)
    assert {x.name for x in got} == set(names), got
    return {x.name: x for x in got}


def fires(line: checks.Line, *, bar: int | None = None) -> None:
    assert line.state in ("fault", "unsure"), line
    if bar is not None:
        assert line.bar == bar, line


def _named(score: dict, name: str) -> dict:
    return next(t for t in score["tracks"] if t["name"] == name)


def _shift(x: np.ndarray, seconds: float) -> np.ndarray:
    return np.roll(x, int(round(seconds * RATE)), axis=0)


# ---------------------------------------------------------------- the sound remix

@pytest.fixture(scope="module")
def sound() -> dict[str, checks.Line]:
    score = _score()
    return {x.name: x for x in checks.check(render(score), score, MATERIAL)}


def test_a_sound_remix_passes_every_line(sound):
    # made-up instruments have neither a style's balance nor a record's tone
    # and the made-up drums repeat, so they cannot be traced
    wrong = [f"{x.name}: {x.state} {x.text}" for x in sound.values() if x.state != "ok" and x.name not in ("balance", "tone", "old_drums_trace", "tempo", "kick_key", "phone", "lyrics_kept")
             # the made-up remix leaves its sung parts without bass, its kick has no click and its build just stops: each of the three has its own sound case below
             and x.name not in ("low_runs", "kick_sound", "builds", "limiter", "lead_share", "singer_clear", *checks.checks_steps.LINES)]   # own tests; no master report
    assert not wrong, "\n".join(wrong)


def test_every_line_is_there_and_is_plain_words(sound):
    assert set(sound) == set(checks.NAMES)
    assert all(x.state in ("ok", "unsure", "fault", "not measured") and len(x.text) > 20 for x in sound.values())


# ---------------------------------------------------------------- energy

def _tame(score: dict) -> dict:
    """A remix with less in it than the original: no drums, no bass, only the voice and a pad."""
    score["tracks"] = [t for t in score["tracks"] if t["name"] in ("voice", "chords")]
    score["fx"] = []
    score["master"]["lufs"] = -14
    return score


def test_a_tame_remix_is_not_more_energy():
    got = lines(_tame(_score()), ("energy_low", "energy_hits", "energy_bright", "energy_sections"),
                after=lambda m: m * 0.3)
    for name in got:
        fires(got[name])


def test_a_flat_remix_has_less_contrast_than_its_original():
    def flat(mix):
        level = np.sqrt(uniform_filter1d((mix.astype(np.float64) ** 2).sum(axis=1), int(1.5 * RATE)))
        return (mix * (0.2 / (level + 1e-3))[:, None]).astype(np.float32)
    fires(lines(_score(), ("energy_loud",), after=flat)["energy_loud"])
    quiet = lines(_score(), ("energy_loud", "energy_low"), after=lambda m: m * 0.3)
    assert quiet["energy_loud"].state == "ok" and quiet["energy_low"].state == "ok", quiet          # a quieter file is not less energy


def test_a_singer_who_never_stands_without_the_low_end():
    score = _score()
    _named(score, "kick")["play"].append(_play(FOUR, 9, 17))
    _named(score, "bass")["play"].append({**_named(score, "bass")["play"][0], "from": 9, "to": 17})
    fires(lines(score, ("voice_bare",))["voice_bare"])


def test_a_low_end_that_comes_and_goes_in_the_drop():
    def pump(mix):
        out = mix.copy()
        for bar in (22, 24, 26):
            out[int(_bar_s(bar) * RATE):int(_bar_s(bar + 1) * RATE)] *= 0.35
        return out
    got = lines(_score(), ("low_steady",), after=pump)["low_steady"]
    assert got.state == "fault" and got.bar in (22, 24, 26), got


def test_a_drop_that_goes_on_needs_no_tension_of_its_own():
    score = _score()
    score["sections"][3]["to"] = 25
    score["sections"].insert(4, {"name": "drop 1b", "kind": "drop", "from": 25, "to": 29, "energy": 1.0})
    assert lines(score, ("tension",))["tension"].state == "ok"


def test_a_weak_drop_is_not_the_strongest_place():
    score = _score()
    for name in ("kick", "snare", "hats", "bass"):
        t = _named(score, name)
        t["play"] = [p for p in t["play"] if p.get("from") != 21]
    got = lines(score, ("drop_strongest", "energy_curve"))
    fires(got["drop_strongest"], bar=21)
    fires(got["energy_curve"])


def test_a_full_break_is_not_lower():
    score = _score()
    for name in ("kick", "snare", "hats", "bass"):
        t = _named(score, name)
        t["play"].append({**t["play"][-1 if name != "snare" else 1], "from": 29, "to": 33})
    fires(lines(score, ("breaks_lower",))["breaks_lower"], bar=29)


# ---------------------------------------------------------------- recognition

def test_a_voice_that_is_hardly_there():
    score = _score()
    score["tracks"].remove(_named(score, "hook"))
    _named(score, "voice")["play"] = [{"take": [9, 11], "at": 37}]
    got = lines(score, ("voice_present", "hook"))
    fires(got["voice_present"])
    fires(got["hook"])


def test_a_take_where_nobody_sings_brought_up_until_it_is_heard():
    noisy = SimpleNamespace(**{**vars(MATERIAL), "take": lambda part, a, b, bpm, stretch=1, pitch=0: (
        _stereo(0.001 * _noise(len(_take(part, a, b, bpm)), 8)) if part == "voice" and a == 13 else _take(part, a, b, bpm, stretch, pitch))})
    score = _score()
    _named(score, "voice")["play"] = [{"take": [5, 13], "at": 9}, {"take": [13, 17], "at": 29}]

    def lifted(tracks):
        x = tracks["voice"]
        x[int(_bar_s(29) * RATE):int(_bar_s(33) * RATE)] = _stereo(0.2 * _noise(int(_bar_s(33) * RATE) - int(_bar_s(29) * RATE), 8))
    got = checks.check(render(score, edit=lifted, material=noisy), score, noisy, only=("voice_present",))[0]
    assert got.state == "unsure" and got.bar == 29, got


def test_a_hook_that_comes_once():
    score = _score()
    _named(score, "voice")["play"] = [{"take": [9, 13], "at": 9}, {"take": [17, 21], "at": 29}, {"take": [5, 9], "at": 33}]
    score["tracks"].remove(_named(score, "hook"))
    fires(lines(score, ("hook",))["hook"], bar=9)


def test_a_tune_with_the_wrong_notes_is_not_the_songs_tune():
    wrong = _tune([[n[0], n[1], n[2], p, n[4]] for n, p in zip(HOOK, ["C4", "B3", "A#3", "D4", "E4", "C#4", "F#4", "A3", "G#4", "F4"])], list(HOOK_AT))
    played = SimpleNamespace(**{**vars(MATERIAL), "tunes": {"hook": wrong}})
    score = _score()
    rendered = render(score, material=played)
    got = {x.name: x for x in checks.check(rendered, score, MATERIAL, only=("tune",))}
    fires(got["tune"], bar=21)


def test_a_tune_in_another_key_and_a_quarter_tone_singer_still_match():
    moved = _tune([[n[0], n[1], n[2], midi(n[3]) + 3, n[4]] for n in HOOK], list(HOOK_AT))
    played = SimpleNamespace(**{**vars(MATERIAL), "tunes": {"hook": moved}})
    score = _score()
    rendered = render(score, material=played)
    got = {x.name: x for x in checks.check(rendered, score, MATERIAL, only=("tune",))}
    assert got["tune"].state == "ok", got["tune"]


# ---------------------------------------------------------------- the song found in the finished mix

def test_the_singer_is_found_where_the_score_puts_them():
    got = lines(_score(), ("singer",))["singer"]
    # the made-up verse repeats every 2 bars, so only the hook (remix bars 13 to 16) has places that move on bar by bar
    assert got.state == "ok" and "13-16 = song " in got.text, got


def test_a_voice_that_is_not_the_songs_is_not_found():
    def other(tracks):
        x = np.zeros(len(tracks["voice"]))
        rng = np.random.default_rng(9)
        for k in np.arange(_bar_s(9), _bar_s(45), _bar_s(2) / 4):          # another singer, other notes
            _add(x, _tone(float(rng.integers(55, 72)), 0.3, VOICE_H), float(k), 0.25)
        tracks["voice"] = _stereo(x)
    fires(lines(_score(), ("singer",), edit=other)["singer"])


def test_a_drop_built_from_a_looped_line_is_the_singer_too():
    score = _score()
    _named(score, "voice")["play"] = [{"take": [9, 11], "at": at} for at in range(21, 37, 2)]          # the hook's first 2 bars, 8 times
    got = lines(score, ("singer",))["singer"]
    assert got.state == "ok", got
    assert int(got.text.split("found in ")[1].split(" %")[0]) >= 90, got.text          # both bars of the loop, not only its first

    def other(tracks):                                                   # the same loop places, another singer
        x = np.zeros(len(tracks["voice"]))
        rng = np.random.default_rng(9)
        loop = [float(rng.integers(55, 72)) for _ in range(8)]
        for k, at in enumerate(np.arange(_bar_s(21), _bar_s(37), _bar_s(2) / 4)):
            _add(x, _tone(loop[k % 8], 0.3, VOICE_H), float(at), 0.25)
        tracks["voice"] = _stereo(x)
    fires(lines(score, ("singer",), edit=other)["singer"])


def _fills(part: str, a: float, b: float, bpm: float, stretch: float = 1, pitch: float = 0) -> np.ndarray:
    """The song's parts, its drums with a tom on another note at every beat: played drums are not the same bar after bar."""
    if part != "drums":
        return _take(part, a, b, bpm, stretch, pitch)
    beat = 60.0 / bpm
    song = _song("drums", bpm, 0.0).copy()
    rng = np.random.default_rng(3)
    for k in range(SONG_BARS * 4):
        _add(song, _tone(float(rng.integers(60, 84)), 0.1, (1.0,)), k * beat, 0.08)
    return _stereo(song[int((a - 1) * 4 * beat * RATE):int((b - 1) * 4 * beat * RATE)])


def test_the_songs_drums_heard_where_none_are_written():
    score = _score()
    score["tracks"] = [t for t in score["tracks"] if t["name"] == "voice"]
    score["fx"] = []
    played = SimpleNamespace(**{**vars(MATERIAL), "take": _fills})

    def leftover(tracks):
        x = np.zeros(len(tracks["voice"]))
        _add(x, _fills("drums", 1, 13, BPM).mean(axis=1), _bar_s(21))
        tracks["voice"] = tracks["voice"] + _stereo(x)
    got = checks.check(render(score, edit=leftover), score, played, only=("old_drums_trace",))[0]
    assert got.state in ("fault", "unsure") and 21 <= got.bar <= 33, got
    assert lines(_score(), ("old_drums_trace",), material=played)["old_drums_trace"].state == "ok"
    # the plain made-up drums are the same in every bar: no place of them can be told from the next, and the line says so
    assert lines(_score(), ("old_drums_trace",))["old_drums_trace"].state == "not measured"


# ---------------------------------------------------------------- the old drums, and time

def _bleed(gain: float, late_s: float = 0.0, score: dict | None = None):
    """The song's drums left in the voice takes."""
    def edit(tracks):
        for play in _named(score or _score(), "voice")["play"]:
            a, b = play["take"]
            drums = MATERIAL.take("drums", a, b, BPM).mean(axis=1) * gain
            x = np.zeros(len(tracks["voice"]))
            _add(x, drums, _bar_s(play["at"]) + late_s)
            tracks["voice"] = tracks["voice"] + _stereo(x)
    return edit


def _bled(gain: float) -> SimpleNamespace:
    """The made-up song with its drums left in the singer's part, as a splitter leaves them."""
    def take(part, a, b, bpm, stretch=1, pitch=0):
        x = MATERIAL.take(part, a, b, bpm, stretch, pitch)
        return x + MATERIAL.take("drums", a, b, bpm, stretch) * gain if part == "voice" else x
    return SimpleNamespace(**{**vars(MATERIAL), "take": take})


def _ladder(under_db: float, *, new_beat: float = 0.0, quiet: tuple[float, float] | None = None, beat_gap: float | None = None,
            stretch: float = 1.0, master: float = 1.0) -> dict:
    """The made-up drums left ``under_db`` under a take that is noise, and read in a mix with or without a new beat."""
    drums = MATERIAL.take("drums", 1, 9, BPM).mean(axis=1).astype(np.float64)
    bed = sosfilt(butter(1, 400, "lowpass", fs=RATE, output="sos"), _noise(len(drums), 5)) + 0.15 * _noise(len(drums), 6)
    bed *= 0.1 / np.sqrt(np.mean(bed ** 2))
    if quiet:                                                                   # seconds where the take has nothing of its own
        bed[int(quiet[0] * RATE):int(quiet[1] * RATE)] = 0.0
    take = (bed + drums * 0.1 / np.sqrt(np.mean(drums ** 2)) * 10 ** (under_db / 20)).astype(np.float32)
    at = np.arange(int(len(take) * stretch)) / stretch
    played = _stereo(np.interp(at, np.arange(len(take)), take))
    beat = np.zeros(len(played))
    _add(beat, MATERIAL.take("drums", 1, 9, BPM).mean(axis=1), 0.0, new_beat)
    if beat_gap is not None:                                                    # the new beat leaves one old hit bare
        beat[int((beat_gap - 0.03) * RATE):int((beat_gap + 0.06) * RATE)] = 0.0
    return checks.old_heard(_stereo(take), drums, played, mix=(played + _stereo(beat)) * master, tracks=played + _stereo(beat),
                            rate=RATE, bar_s=_bar_s(2) - _bar_s(1), stretch=stretch)


def test_a_made_ladder_of_old_drums_is_judged_by_what_can_be_heard():
    loud, faint = _ladder(-6), _ladder(-45)
    assert loud["state"] == "fault" and loud["over"] >= 3, loud
    assert faint["state"] == "ok", faint
    steps = [_ladder(x)["worst_db"] for x in (-6, -12, -20, -30)]
    assert steps == sorted(steps, reverse=True), steps
    assert _ladder(-6, new_beat=2.0)["worst_db"] < loud["worst_db"] - 3                # a new beat on the same places hides it


def test_old_drums_in_a_break_are_judged_strictly():
    assert _ladder(-40)["state"] == "ok"
    got = _ladder(-40, quiet=(3.0, 9.0))                                          # 4 bars with nothing but what is left
    assert got["state"] == "fault" and any(3.0 <= x <= 9.0 for x in got["at"]), got


def test_one_old_hit_that_can_be_heard_is_a_remark():
    assert _ladder(-12, new_beat=2.0)["over"] == 0
    got = _ladder(-12, new_beat=2.0, beat_gap=_bar_s(3) - _bar_s(1))
    assert got["state"] == "unsure" and got["over"] == 1, got


def test_old_drums_are_read_in_a_stretched_take_and_under_a_mastered_mix():
    assert _ladder(-6, stretch=1.25)["state"] == "fault"
    assert _ladder(-6, master=3.0)["worst_db"] == pytest.approx(_ladder(-6)["worst_db"], abs=0.5)


def test_a_group_of_many_tracks_is_summed_one_at_a_time(monkeypatch):
    """A whole draft has over a hundred tracks of 100 MB each: holding them all to sum them was killed for memory."""
    alive, most, read = [], [0], checks._Remix.audio

    def watched(self, name):
        x = read(self, name)
        alive.append(weakref.ref(x))
        most[0] = max(most[0], sum(r() is not None for r in alive))
        return x
    monkeypatch.setattr(checks._Remix, "audio", watched)
    monkeypatch.setattr(checks, "AUDIO_BYTES", 1)
    score = _score()
    score["tracks"] = [{**score["tracks"][0], "name": f"k{i}"} for i in range(20)]
    one = np.ones((RATE, 2), np.float32)
    rendered = SimpleNamespace(rate=RATE, mix=one, tracks={f"k{i}": one * i for i in range(20)}, at=lambda bar: int(round(_bar_s(bar) * RATE)), report={})
    got = checks._Remix(rendered, score, MATERIAL).group("all", lambda t: True)
    assert got.stereo[0, 0] == sum(range(20)) and most[0] <= 3, (most, got.stereo[0, 0])


def test_a_silent_drum_part_has_no_old_hits():
    """A separated drum part that is next to silent is its own noise: nothing of it can be left to hear."""
    drums = (MATERIAL.take("drums", 1, 9, BPM).mean(axis=1) * 10 ** (-70 / 20)).astype(np.float32)
    take = _stereo(MATERIAL.take("drums", 1, 9, BPM).mean(axis=1))
    got = checks.old_heard(take, drums, take, rate=RATE, bar_s=_bar_s(2) - _bar_s(1))
    assert got["state"] == "ok" and got["read"] == 0, got


def test_one_call_runs_the_gate_and_the_checks_and_puts_what_refuses_first(tmp_path):
    score = _score()
    rendered = render(score)
    lines_, faults = checks.report(score, MATERIAL, rendered=rendered)
    names = [x.name for x in lines_]
    assert "old_drums" in names and "gate kick" in names and "gate drops" in names, names
    order = [("fault", "unsure", "not measured", "ok").index(x.state) for x in lines_]
    assert order == sorted(order) and faults == sum(x.state == "fault" for x in lines_), lines_
    told = checks.said(lines_)
    assert f"{faults} fault(s)" in told and "Nothing here has been heard." in told and " old_drums:" not in told, told

    path = tmp_path / "mix.wav"
    sf.write(path, rendered.mix, RATE, subtype="FLOAT")
    assert "file" not in [x.name for x in checks.report(score, MATERIAL, path, rendered=rendered)[0]]
    sf.write(path, rendered.mix[::-1], RATE, subtype="FLOAT")
    other = checks.report(score, MATERIAL, path, rendered=rendered)[0]
    assert next(x for x in other if x.name == "file").state == "fault", other


def test_the_command_check_takes_a_score_a_file_and_the_song(tmp_path, capsys, monkeypatch):
    from djai.lean.producer import __main__ as command
    from djai.lean.producer import agent

    score = _score()
    rendered = render(score)
    monkeypatch.setattr(agent, "load", lambda folder: MATERIAL)
    monkeypatch.setattr(agent, "written_out", lambda s, m=None: s)
    monkeypatch.setattr(renderer, "render", lambda s, m, **kw: rendered)
    (tmp_path / "score.json").write_text(json.dumps(score))
    sf.write(tmp_path / "mix.wav", rendered.mix, RATE, subtype="FLOAT")
    code = command.main(["check", str(tmp_path / "score.json"), str(tmp_path / "mix.wav"), "--song", str(tmp_path), "--json", str(tmp_path / "got.json")])
    told = capsys.readouterr().out
    got = json.loads((tmp_path / "got.json").read_text())
    assert "fault(s)" in told and got["faults"] == sum(x["state"] == "fault" for x in got["lines"]) and code == (1 if got["faults"] else 0), told


def test_old_drums_left_in_the_voice_are_heard():
    score, song = _score(), _bled(1.2)
    got = {x.name: x for x in checks.check(render(score, material=song), score, song, only=("old_drums", "old_drums_quiet"))}
    fires(got["old_drums"])
    assert got["old_drums_quiet"].state == "unsure", got                         # its figure is told; the line above refuses


def test_the_quiet_places_of_the_takes_are_read_by_the_material(monkeypatch):
    """``take_clean.judge``: the take at the song's own tempo, through its track's filters, with the new kicks and snares as places in
    song bars. Its figure for the quiet places of a take is told, and only warns."""
    from djai.lean.producer import take_clean

    asked = []

    def judge(material, part, start, end, filters=(), played=(), bpm=None):
        asked.append((part, start, end, list(filters), list(played), bpm))
        bad = (start, end) == (9, 13)
        return {"state": "fault" if bad else "ok", "share": 0.176 if bad else 0.0, "quiet_share": 0.31 if bad else 0.0, "under_db": -12.0, "hits_per_bar": 2.0, "flams": 0}
    monkeypatch.setattr(take_clean, "judge", judge)
    score = _score()
    _named(score, "voice")["strip"] = [{"kind": "eq", "highpass": 170}]
    got = lines(score, ("old_drums_quiet",))["old_drums_quiet"]
    assert got.state == "unsure" and got.bar == 33 and "31 %" in got.text and "song bars 9 to 13" in got.text, got
    part, start, end, filters, played, bpm = next(x for x in asked if x[1] == 9)
    assert filters == [{"kind": "eq", "highpass": 170}] and bpm == score["bpm"] and played and all(9 - 1e-6 <= x < 13 for x in played), asked



def test_old_drums_refuse_only_where_they_can_be_heard_in_the_finished_mix(monkeypatch):
    """Every take of a part that is not the drums goes through ``old_heard`` as the remix plays it: the take and the song's drums at
    the song's own tempo, the take's track, the mix and all tracks over the same frames. Its verdict is the line's."""
    asked = []

    def heard(raw_take, raw_drums, in_mix, mix=None, tracks=None, *, rate, bar_s, stretch=1.0):
        asked.append((len(raw_take), len(raw_drums), len(in_mix), len(mix), len(tracks), stretch))
        bad = len(asked) == 2
        return {"state": "fault" if bad else "ok", "read": 30, "over": 5 if bad else 0, "worst_db": -2.5 if bad else -40.0, "first_s": 1.6 if bad else None, "at": []}
    monkeypatch.setattr(checks, "old_heard", heard)
    score = _score()
    got = lines(score, ("old_drums",))["old_drums"]
    takes = [p for t in score["tracks"] for p in t.get("play") or [] if "take" in p]
    assert len(asked) == len(takes) and all(a == b and c == d == e and f == pytest.approx(SONG_BPM / BPM) for a, b, c, d, e, f in asked), asked
    assert got.state == "fault" and got.bar == int(takes[1]["at"] + 1) and "5 old hits" in got.text and "2 dB under" in got.text, got


def test_old_drums_far_under_the_new_beat_pass():
    song = _bled(0.001)                                                      # 60 dB under the singer
    got = checks.check(render(_score(), material=song), _score(), song, only=("old_drums",))[0]
    assert got.state == "ok", got

def test_a_wide_lead_and_a_wide_bass_are_not_read_as_missing():
    """Parts are compared by the power of both channels: a part whose channels cancel in mono is still there (mono has its own line)."""
    score = _score()
    score["sections"][5] = {"name": "drop 2", "kind": "break", "from": 33, "to": 41, "energy": 0.5}
    score["fx"] = []

    def wide(edit, name):
        def both(tracks):
            edit(tracks)
            tracks[name][:, 1] = -tracks[name][:, 1]
        return both
    got = lines(score, ("lead_share",), edit=wide(_lead_at(5), "hook"))["lead_share"]
    assert got.state == "ok", got
    got = lines(_low_bass(), ("low_runs",), edit=wide(_bass_held(3), "bass"))["low_runs"]          # mono loses it: the room says so
    assert "there is no bass" not in got.text and "dB under the kick" not in got.text, got
    got = lines(_low_bass(), ("low_runs",), edit=wide(_bass_held(16), "bass"))["low_runs"]
    assert "dB under the kick: raise it" in got.text, got


@pytest.mark.parametrize("kept, state", [(0.6, "fault"), (0.72, "ok"), (0.9, "unsure")])
def test_at_least_70_percent_of_the_singing_stays(monkeypatch, kept, state):
    from djai.lean.producer import forms

    monkeypatch.setattr(forms, "kept_share", lambda material, ranges: kept if ranges == [(5, 13), (21, 25), (9, 13), (13, 17)] else None)
    got = lines(_score(), ("lyrics_kept",))["lyrics_kept"]
    assert got.state == state and f"{kept:.0%}" in got.text, got


def test_a_lead_said_to_carry_the_songs_tune_plays_its_notes(monkeypatch):
    monkeypatch.setitem(LEVELS, "riff", 0.05)
    score = _score()
    assert lines(score, ("melody_notes",))["melody_notes"].state == "ok"              # no lead claims it
    score["tracks"].append({"name": "riff", "sound": "lead.standin", "why": "carries the song's hook",
                            "play": [{"notes": [n[:] for n in HOOK], "bars": 4, "from": 21, "to": 29}]})
    got = lines(score, ("melody_notes",))["melody_notes"]
    assert got.state == "ok" and "100%" in got.text, got
    wrong = [[bar, step, length, pitch.replace("A", "A#").replace("C", "C#").replace("E", "F").replace("D", "D#").replace("G", "G#"), v]
             for bar, step, length, pitch, v in HOOK]
    score["tracks"][-1]["play"][0]["notes"] = wrong
    got = lines(score, ("melody_notes",))["melody_notes"]
    assert got.state == "fault" and got.bar == 21 and "riff" in got.text, got


def test_a_singer_far_under_the_beat_is_warned():
    def sunk(tracks):
        tracks["voice"] = tracks["voice"] * 0.02
    assert lines(_score(), ("singer_level",))["singer_level"].state == "ok"
    got = lines(_score(), ("singer_level",), edit=sunk)["singer_level"]
    assert got.state == "unsure" and "under" in got.text, got


def test_the_songs_drum_part_laid_into_the_remix():
    score = _score()
    score["tracks"].append({"name": "break loop", "part": "drums", "play": [{"take": [1, 9], "at": 21}]})
    got = lines(score, ("old_drums",))["old_drums"]
    assert got.state == "fault" and got.bar == 21, got


def test_an_old_hit_beside_a_new_one_is_a_flam():
    fires(lines(_score(), ("flam",), edit=_bleed(1.2, late_s=0.028))["flam"])


def test_a_voice_that_is_late_and_one_that_drifts():
    late = lines(_score(), ("voice_time",), edit=lambda t: t.update(voice=_shift(t["voice"], 0.055)))
    fires(late["voice_time"], bar=9)

    def drift(tracks):
        x = tracks["voice"]
        i = np.arange(len(x))
        start, length = _bar_s(9) * RATE, _bar_s(9) * RATE - _bar_s(1) * RATE
        src = i - np.clip((i - start) / length, 0, 1) * 0.06 * RATE
        tracks["voice"] = np.stack([np.interp(src, i, x[:, c]) for c in (0, 1)], axis=1).astype(np.float32)
    fires(lines(_score(), ("voice_time",), edit=drift)["voice_time"])


def test_a_voice_take_placed_off_the_grid():
    score = _score()
    _named(score, "voice")["play"][0]["at"] = 9.03
    got = lines(score, ("voice_time",))["voice_time"]
    assert got.state == "fault" and got.bar == 9, got


def test_drums_beside_the_grid():
    got = lines(_score(), ("drums_time",), edit=lambda t: t.update(kick=_shift(t["kick"], 0.045)))["drums_time"]
    assert got.state == "fault" and "kick" in got.text, got


def test_swung_hats_are_on_their_swung_places():
    score = _score()
    _named(score, "hats")["swing"] = 0.4
    assert lines(score, ("drums_time",))["drums_time"].state == "ok"


# ---------------------------------------------------------------- the real instruments through the real renderer

EXAMPLES = Path(checks.__file__).with_name("examples")
PLAYERS = SimpleNamespace(**{**vars(MATERIAL), "rate": 44100, "facts": lambda: {"bars": SONG_BARS, "parts": list(MATERIAL.parts), "tunes": ["hook"]}})
DRUM_ROLES = ("kick", "snare", "hats", "percussion")


def _real(score: dict) -> tuple[dict, object]:
    rendered = renderer.render(score, PLAYERS)
    return {x.name: x for x in checks.check(rendered, score, PLAYERS, only=("drums_time",))}["drums_time"], rendered


def _first_drop(name: str) -> dict:
    """The drum tracks of an example score over 4 bars from its first drop, no effects (4 bars: every hit is synthesised)."""
    score = json.loads((EXAMPLES / f"{name}.json").read_text(encoding="utf-8"))
    a = max(score["sections"], key=lambda s: (s["kind"] == "drop", s["energy"]))["from"]
    tracks = []
    for t in score["tracks"]:
        sound = sound_registry.sounds().get(t.get("sound", ""))
        if not sound or sound.role not in DRUM_ROLES or not sound.ready():
            continue
        plays = [{**p, "from": max(p["from"], a) - a + 1, "to": min(p["to"], a + 4) - a + 1} for p in t["play"] if p["from"] < a + 4 and p["to"] > a]
        if plays:
            tracks.append({**{k: v for k, v in t.items() if k in ("name", "sound", "swing", "values", "level", "pan", "strip", "choke")}, "play": plays})
    return {"style": score["style"], "bpm": score["bpm"], "bars": 16, "tracks": tracks,
            "sections": [{"name": "drop", "kind": "drop", "from": 1, "to": 17, "energy": 1.0}], "master": {"lufs": -10}}


# all five take half a minute to synthesise; CI runs the one with the most hand drums, DJAI_ALL_EXAMPLES=1 runs every one
@pytest.mark.parametrize("name", ["club", "house", "afro_house", "amapiano", "reggaeton"] if os.environ.get("DJAI_ALL_EXAMPLES") else ["afro_house"])
def test_the_drums_of_every_example_score_are_on_time(name):
    line, _ = _real(_first_drop(name))
    assert line.state == "ok", line


def test_a_kick_clap_shaker_or_darbuka_20_ms_late_is_a_fault():
    patterns = {"kick": ("kick.punch", "X...x...x...x..."), "clap": ("clap.club", "....x.......x..."), "shaker": ("shaker.soft", "xoxoxoxoxoxoxoxo"),
                "darbuka": ("perc.doum", "X..x..x.x...x...")}
    score = {"style": "club", "bpm": 126, "bars": 16, "sections": [{"name": "drop", "kind": "drop", "from": 1, "to": 17, "energy": 1.0}],
             "tracks": [{"name": k, "sound": sound, "play": [_play(p, 1, 5)]} for k, (sound, p) in patterns.items()], "master": {"lufs": -10}}
    line, rendered = _real(score)
    assert line.state == "ok", line
    made = {k: rendered.tracks[k] for k in patterns}
    for name in patterns:
        moved = SimpleNamespace(rate=rendered.rate, mix=rendered.mix, at=rendered.at, report={},
                                tracks={**made, name: np.roll(made[name], int(0.02 * rendered.rate), axis=0)})
        got = checks.check(moved, score, PLAYERS, only=("drums_time",))[0]
        assert got.state == "fault" and got.text.startswith(f"Drums beside the grid: {name} "), got


# ---------------------------------------------------------------- pitch

def _retuned(cents: float, names: tuple[str, ...]):
    def edit(tracks):
        ratio = 2 ** (cents / 1200)
        for name in names:
            x = tracks[name]
            i = np.arange(len(x))
            # read a little faster and wrap the time back every half second: the pitch moves, the places hardly do
            block = RATE // 2
            src = (i // block) * block + (i % block) * ratio
            tracks[name] = np.stack([np.interp(src, i, x[:, c]) for c in (0, 1)], axis=1).astype(np.float32)
    return edit


def test_new_instruments_out_of_tune_with_the_singer():
    fires(lines(_score(), ("tuning",), edit=_retuned(35, ("chords", "bass", "hook")))["tuning"])


def test_chords_a_semitone_off_rub_against_the_voice():
    score = _score()
    for name in ("chords", "bass", "hook"):
        t = _named(score, name)
        for play in t["play"]:
            if "notes" in play:
                play["notes"] = [[*n[:3], midi(n[3]) + 1, n[4]] for n in play["notes"]]
    score["tracks"].remove(_named(score, "hook"))
    got = lines(score, ("pitch_clash",))["pitch_clash"]
    assert got.state == "fault" and got.bar is not None, got


def test_a_natural_third_under_a_neutral_one_is_a_clash():
    """The singer holds E half-flat over a chord with E natural."""
    def neutral(part, a, b, bpm, stretch=1, pitch=0):
        return _take(part, a, b, bpm, stretch, pitch - 0.5 if part == "voice" else pitch)
    material = SimpleNamespace(**{**vars(MATERIAL), "take": neutral})
    score = _score()
    e = [[k, 1, 16, p, 0.8] for k in range(1, 5) for p in ("C3", "E3", "G#2")]
    _named(score, "chords")["play"] = [{"notes": e, "bars": 4, "from": 9, "to": 41}]
    score["tracks"] = [t for t in score["tracks"] if t["name"] in ("voice", "chords", "kick")]
    got = {x.name: x for x in checks.check(render(score, material=material), score, material, only=("pitch_clash",))}
    assert got["pitch_clash"].state == "fault", got["pitch_clash"]


# ---------------------------------------------------------------- mix

def test_a_lead_on_top_of_the_voice():
    fires(lines(_score(), ("voice_masked",), edit=lambda t: t.update(chords=t["chords"] * 30))["voice_masked"])


def test_kick_and_bass_fighting():
    score = _score()
    _named(score, "bass").pop("duck")
    for play in _named(score, "bass")["play"]:
        play["notes"] = [[k, step, 2, ROOTS[k - 1], 1.0] for k in range(1, 5) for step in (1, 5, 9, 13)]
    fires(lines(score, ("kick_bass",), edit=lambda t: t.update(bass=t["bass"] * 2.5))["kick_bass"])


def test_a_kick_whose_body_is_off_the_key():
    def boom(pitch):
        def edit(tracks):
            x = np.zeros(len(tracks["kick"]))
            for k in np.arange(_bar_s(21), _bar_s(29), 60.0 / BPM):
                _add(x, _tone(pitch, 0.25, (1.0,), attack=0.002), float(k), 0.5)
            tracks["kick"] = _stereo(x)
        return edit
    assert lines(_score(), ("kick_key",), edit=boom(33))["kick_key"].state == "ok"          # A1 in A minor
    got = lines(_score(), ("kick_key",), edit=boom(34))["kick_key"]                          # a semitone over the tonic
    assert got.state == "unsure" and "A#1" in got.text, got


def test_a_bass_that_cancels_the_kick():
    def against(sign):
        def edit(tracks):
            tracks["bass"] = tracks["kick"] * sign
        return edit
    assert lines(_score(), ("kick_phase",), edit=against(0.8))["kick_phase"].state == "ok"
    fires(lines(_score(), ("kick_phase",), edit=against(-0.8))["kick_phase"])


def test_a_plucked_note_is_no_click_and_a_jump_between_notes_is():
    score = _score()
    rendered = render(score)
    for beats_in, state in ((0.0, "ok"), (2.25, "unsure")):                      # where a chord starts, and in the middle of it
        at = int(round((_bar_s(13) + beats_in * 60.0 / BPM) * RATE))

        def jump(x):                                                           # one sample far off, in the mix and in that track
            out = x.copy()
            out[at] = 0.9 if x[at - 1, 0] <= 0 else -0.9
            return out
        broken = SimpleNamespace(**{**vars(rendered), "mix": jump(rendered.mix), "tracks": {**rendered.tracks, "chords": jump(rendered.tracks["chords"])}})
        got = checks.check(broken, score, MATERIAL, only=("clicks",))[0]
        assert got.state == state, got
        assert np.abs(np.diff(broken.mix[at - 3:at + 4, 0], 2)).max() > 0.5, "the jump is there to be found"


def test_a_kick_and_bass_that_a_phone_does_not_play():
    def sounds(pitch_hz, harmonics):
        def edit(tracks):
            n = len(tracks["bass"])
            t = np.arange(n) / RATE
            x = sum(a * np.sin(2 * np.pi * pitch_hz * k * t) for k, a in harmonics)
            gate = (np.arange(n) > _bar_s(21) * RATE) & (np.arange(n) < _bar_s(29) * RATE)
            tracks["bass"] = _stereo(0.3 * x * gate)
            tracks["kick"] = _stereo(0.3 * x * gate)
        return edit
    assert lines(_score(), ("phone",), edit=sounds(55.0, ((1, 1.0), (6, 0.5), (9, 0.3))))["phone"].state == "ok"
    got = lines(_score(), ("phone",), edit=sounds(55.0, ((1, 1.0),)))["phone"]
    assert got.state == "unsure" and "bass" in got.text, got


def test_a_wide_low_end():
    def wide(mix):
        low = sosfilt(butter(4, 150, "lowpass", fs=RATE, output="sos"), mix[:, 0])
        out = mix.copy()
        out[:, 1] -= (1.6 * low).astype(np.float32)
        return out
    fires(lines(_score(), ("low_mono",), after=wide)["low_mono"])


def test_channels_against_each_other():
    fires(lines(_score(), ("width",), after=lambda m: m * np.array([1.0, -1.0], np.float32) + 0.0 * m)["width"])


def test_sharp_s_sounds():
    def hiss(tracks):
        band = butter(6, (5500, 7500), "bandpass", fs=RATE, output="sos")
        x = sosfilt(band, _noise(len(tracks["voice"]), 5))
        gate = np.zeros(len(tracks["voice"]))
        for k in np.arange(_bar_s(9), _bar_s(17), 0.9):
            gate[int(k * RATE):int((k + 0.15) * RATE)] = 1
        tracks["voice"] = tracks["voice"] + _stereo(0.2 * x * gate)
    fires(lines(_score(), ("sibilance",), edit=hiss)["sibilance"])


def test_loudness_peak_and_clipping():
    got = lines(_score(), ("loudness", "true_peak", "clipping"), after=lambda m: np.clip(m * 2.4, -1, 1))
    assert got["loudness"].state == "unsure" and got["true_peak"].state == "fault" and got["clipping"].state == "fault", got
    fires(lines(_score(), ("loudness",), after=lambda m: m * 0.6)["loudness"])


def test_a_click_that_the_singers_own_part_already_has():
    def broken(part, a, b, bpm, stretch=1, pitch=0):
        x = _take(part, a, b, bpm, stretch, pitch)
        if part == "voice" and a == 5:
            at = int(2.3 * 4 * 60 / bpm * RATE)                       # the same glitch is in the song's separated voice
            x[at] = -0.95 if x[at, 0] > 0 else 0.95                      # one sample far off
        return x
    material = SimpleNamespace(**{**vars(MATERIAL), "take": broken})
    score = _score()
    got = checks.check(render(score, material=material), score, material, only=("clicks",))[0]
    assert got.state == "unsure" and "song's own part" in got.text and "'voice'" in got.text, got


def test_a_sharp_drum_is_no_click():
    def rim(mix):
        out = mix.copy()
        at = int(_bar_s(31.3) * RATE)
        out[at:at + 60] += (0.5 * _noise(60, 3) * np.linspace(1, 0.3, 60))[:, None].astype(np.float32)
        return np.clip(out, -0.9, 0.9)
    assert lines(_score(), ("clicks",), after=rim)["clicks"].state == "ok"


def test_the_silence_at_the_end_is_no_gap():
    def end(mix):
        out = mix.copy()
        out[int(_bar_s(47) * RATE):] = 0
        return out
    assert lines(_score(), ("gaps",), after=end)["gaps"].state == "ok"


def test_a_click():
    def click(mix):
        out = mix.copy()
        at = int(_bar_s(31.3) * RATE)
        out[at:at + 40] += np.where(np.arange(40) < 20, 0.7, -0.7)[:, None].astype(np.float32)
        return np.clip(out, -0.9, 0.9)
    fires(lines(_score(), ("clicks",), after=click)["clicks"], bar=31)


def test_a_dead_gap():
    def gap(mix):
        out = mix.copy()
        out[int(_bar_s(12.5) * RATE):int(_bar_s(13) * RATE)] = 0
        return out
    got = lines(_score(), ("gaps",), after=gap)["gaps"]
    assert got.state == "fault" and got.bar == 12, got


def test_a_silence_the_score_asks_for_is_no_gap():
    score = _score()
    score["fx"].append({"kind": "silence", "from": 20.75, "to": 21})

    def gap(mix):
        out = mix.copy()
        out[int(_bar_s(20.75) * RATE):int(_bar_s(21) * RATE)] = 0
        return out
    assert lines(score, ("gaps",), after=gap)["gaps"].state == "ok"


def test_a_role_far_from_the_styles_balance(monkeypatch):
    monkeypatch.setattr(checks, "_style_balance", lambda name, variant=None: {"kick": 0.0, "snare": -6.0, "voice": 4.0})
    assert lines(_score(), ("balance",))["balance"].state == "ok"
    fires(lines(_score(), ("balance",), edit=lambda t: t.update(snare=t["snare"] * 20))["balance"])


def test_a_style_nobody_knows_gives_no_balance():
    score = {**_score(), "style": "no such style"}
    assert lines(score, ("balance",))["balance"].state == "not measured"


# ---------------------------------------------------------------- the tone of the full passages

def _shaped(boost_hz: float | None = None) -> SimpleNamespace:
    """Noise whose third octaves have the level of the middle of the released recordings the standards draw on."""
    n = int(_bar_s(49) * RATE)
    hz = np.fft.rfftfreq(n, 1 / RATE)
    mid = np.fft.rfft(_noise(n, 71))
    gain = np.zeros(len(hz))
    for centre, row in zip(passage.CENTRES, standards.releases()["thirds_db"]):
        band = (hz >= centre * 2 ** (-1 / 6)) & (hz < centre * 2 ** (1 / 6))
        if band.any():
            boost = 14 if boost_hz and abs(np.log2(centre / boost_hz)) < 0.17 else 0
            gain[band] = 10 ** ((row[1] + boost) / 20) / np.sqrt(band.sum())
    m = np.fft.irfft(mid * gain, n)
    mix = np.stack((m, m), axis=1)
    mix = (0.2 * mix / np.sqrt(np.mean(mix ** 2))).astype(np.float32)
    return SimpleNamespace(rate=RATE, mix=mix, tracks={}, at=lambda bar: int(round(_bar_s(bar) * RATE)), report={})


def test_the_tone_of_the_releases_passes_and_a_bump_is_named():
    good = checks.check(_shaped(), _score(), MATERIAL, only=("tone",))[0]
    assert good.state == "ok", good
    bump = checks.check(_shaped(252), _score(), MATERIAL, only=("tone",))[0]
    assert bump.state == "fault" and "252 Hz" in bump.text and bump.bar == 21, bump


def test_a_drop_squashed_flat_has_lost_its_peaks():
    assert checks.check(_shaped(), _score(), MATERIAL, only=("peaks",))[0].state == "ok"
    got = lines(_score(), ("peaks",), after=lambda m: np.clip(m * 30, -0.5, 0.5))["peaks"]
    assert got.state == "fault" and got.bar == 21, got


def test_a_peak_over_the_standards_ceiling_is_a_fault():
    def to(db):
        return lambda m: m * 10 ** ((db - limiter.true_peak_db(m)) / 20)
    assert lines(_score(), ("true_peak",), after=to(-1.2))["true_peak"].state == "ok"
    assert lines(_score(), ("true_peak",), after=to(-0.7))["true_peak"].state == "fault"


def test_a_tempo_the_style_does_not_play_and_a_singer_rushed(monkeypatch):
    style = SimpleNamespace(tempo=SimpleNamespace(low=150, high=170, most_stretch=0.65), balance={})
    monkeypatch.setattr(checks, "_style", lambda name, variant=None: style)
    assert lines(_score(), ("tempo",))["tempo"].state == "ok"
    style.tempo = SimpleNamespace(low=118, high=128, most_stretch=0.08)
    got = lines(_score(), ("tempo",))["tempo"]
    assert got.state == "fault" and "outside" in got.text and "60 %" in got.text, got


# ---------------------------------------------------------------- form

def test_sections_off_the_phrases():
    score = _score()
    score["sections"][0]["to"] = score["sections"][1]["from"] = 7
    got = lines(score, ("phrases",))["phrases"]
    assert got.state == "unsure" and got.bar == 1, got
    score = _score()
    score["sections"][1]["to"] = score["sections"][2]["from"] = 15          # 6 bars in which the singer leads, 6 in which nobody sings
    told = lines(score, ("phrases",))["phrases"].text
    assert "'build'" in told and "'verse'" not in told, told


def test_an_intro_a_dj_cannot_mix():
    score = _score()
    _named(score, "voice")["play"].append({"take": [5, 9], "at": 1})
    _named(score, "kick")["play"][0]["from"] = 7
    fires(lines(score, ("mix_ends",))["mix_ends"], bar=1)


def test_a_radio_form_without_dj_ends_is_no_fault():
    score = _score()
    score["sections"] = [{"name": "in", "kind": "intro", "from": 1, "to": 5, "energy": 0.4}, {"name": "song", "kind": "verse", "from": 5, "to": 45, "energy": 0.6},
                         {"name": "out", "kind": "outro", "from": 45, "to": 49, "energy": 0.4}]
    _named(score, "voice")["play"].append({"take": [5, 9], "at": 1})
    assert lines(score, ("mix_ends",))["mix_ends"].state == "unsure"


def test_nothing_that_builds_before_a_drop():
    score = _score()
    score["fx"] = []
    _named(score, "kick")["play"][0]["to"] = 21
    _named(score, "snare")["play"] = [_play("....x.......x...", 9, 41)]
    _named(score, "hats")["play"] = [_play("x.x.x.x.x.x.x.x.", 1, 49)]
    _named(score, "bass")["play"] = [{**_named(score, "bass")["play"][0], "from": 17, "to": 41}]
    fires(lines(score, ("tension",))["tension"])


def test_a_second_drop_that_is_the_first_again():
    score = _score()
    _named(score, "hats")["play"][2] = _play("x.x.x.x.x.x.x.x.", 33, 41)
    _named(score, "voice")["play"] = [{"take": [9, 17], "at": 9}, {"take": [9, 13], "at": 29}]
    got = lines(score, ("second_drop",))["second_drop"]
    assert got.state == "fault" and got.bar == 33, got


def test_a_long_stretch_in_which_nothing_changes():
    score = _score()
    score["tracks"] = [t for t in score["tracks"] if t["name"] in ("kick", "hats")]
    score["fx"] = []
    _named(score, "kick")["play"] = [_play(FOUR, 1, 49)]
    _named(score, "hats")["play"] = [_play("..x...x...x...x.", 1, 49)]
    got = lines(score, ("unchanged",))["unchanged"]
    assert got.state == "fault" and got.bar == 1, got


# ---------------------------------------------------------------- the whole

def test_a_part_of_a_remix_and_missing_tracks_are_not_measured_not_passed():
    score = _score()
    rendered = SimpleNamespace(rate=RATE, mix=render(score).mix, tracks={}, at=render(score).at, report={})
    names = ("voice_present", "old_drums", "voice_time", "drums_time", "tuning", "kick_bass", "voice_masked")
    got = {x.name: x for x in checks.check(rendered, score, MATERIAL, only=names)}
    for name in names:
        assert got[name].state == "not measured", got[name]


def test_a_part_rendered_from_the_middle_is_read_at_its_own_bars():
    score = _score()
    whole = render(score)
    a, b = whole.at(21), whole.at(41)
    part = SimpleNamespace(rate=RATE, mix=whole.mix[a:b], tracks={k: v[a:b] for k, v in whole.tracks.items()}, at=lambda bar: whole.at(bar) - a, report={})
    got = {x.name: x for x in checks.check(part, score, MATERIAL, only=("drums_time", "voice_time", "mix_ends", "drop_strongest"))}
    assert got["drums_time"].state == "ok" and got["voice_time"].state == "ok", got
    assert got["mix_ends"].state == "not measured" and got["drop_strongest"].state == "ok", got


def test_the_renderers_own_room_can_be_played_again():
    """Not a stand-in: the renderer's ``Room`` as it is, so that a change of it fails here and not in a remix."""
    score = _score()
    rendered = render(score)
    rendered.report = {"tracks": {"chords": {"room": "gives way to the voice"}}}
    got = checks.check(rendered, score, MATERIAL, only=("voice_masked",))[0]
    assert got.state == "ok", got


def test_the_desks_own_room_for_the_voice_is_counted(monkeypatch):
    score = _score()
    rendered = render(score, edit=lambda t: t.update(chords=t["chords"] * 30))
    monkeypatch.setattr(checks, "_give_way", lambda x, voice, role, made: x * 0.05)
    without = checks.check(rendered, score, MATERIAL, only=("voice_masked",))[0]
    rendered.report = {"tracks": {"chords": {"room": "gives way to the voice"}}}
    with_room = checks.check(rendered, score, MATERIAL, only=("voice_masked",))[0]
    assert with_room.state == "ok" and without.state != "ok", (with_room, without)


def test_the_same_input_gives_the_same_lines():
    score, names = _score(), ("old_drums", "unchanged", "tune")
    rendered = render(score)
    assert checks.check(rendered, copy.deepcopy(score), MATERIAL, only=names) == checks.check(rendered, score, MATERIAL, only=names)


# ---------------------------------------------------------------- the faults of the first full-length remix (DJAI-711)

def _low_bass(octave: int = 0, without: tuple[int, ...] = ()) -> dict:
    """The remix with bass under every sung part, its notes from 44 to 65 Hz (``octave`` up), none in the sections ``without``."""
    score = _score()
    notes = [[1 + k, step, 2, int(midi(ROOTS[k])) + 12 * octave, 0.9] for k in range(4) for step in (3, 7, 11, 15)]
    notes = [[*n[:3], f"{('C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B')[n[3] % 12]}{n[3] // 12 - 1}", n[4]] for n in notes]
    _named(score, "bass")["play"] = [{"notes": notes, "bars": 4, "from": a, "to": b} for a, b in ((9, 17), (21, 29), (29, 33), (33, 41), (41, 49)) if a not in without]
    return score


def test_the_low_end_runs_through_every_sung_or_beaten_section():
    got = lines(_low_bass(), ("low_runs",))["low_runs"]
    assert got.state == "ok", got


def test_a_bass_line_an_octave_too_high_is_named_as_that():
    got = lines(_low_bass(octave=1), ("low_runs",))["low_runs"]
    assert got.state == "fault" and "octave too high" in got.text, got


def test_a_sung_section_with_no_bass_at_all_is_a_fault():
    got = lines(_low_bass(without=(29,)), ("low_runs",))["low_runs"]
    assert got.state == "fault" and got.bar == 29, got


def _other_kick(monkeypatch, hz: float = 55.0, tail_s: float = 0.12, click: float = 0.5):
    """An ``edit`` that gives the kick track another instrument: a body at ``hz`` that dies by ``tail_s``, ``click`` of noise on top."""
    def make():
        n = int(0.3 * RATE)
        t = np.arange(n) / RATE
        body = np.sin(2 * np.pi * (hz * t + hz * 0.02 * (1 - np.exp(-t / 0.02)))) * _env(n, tail_s)
        body[-int(0.02 * RATE):] *= np.linspace(1, 0, int(0.02 * RATE))
        top = sosfilt(butter(4, 2500, "highpass", fs=RATE, output="sos"), _noise(n, 5)) * _env(n, 0.006, 0.0005)
        return body + click * top

    def edit(tracks):
        monkeypatch.setitem(DRUMS, "kick", (make, 0.9))
        score = _score()
        tracks["kick"] = _wide("kick", _track(_named(score, "kick"), score, MATERIAL))
    return edit


def test_a_kick_with_a_click_a_body_and_a_note_of_the_key_passes(monkeypatch):
    got = lines(_score(), ("kick_sound",), edit=_other_kick(monkeypatch))["kick_sound"]
    assert got.state == "ok", got


@pytest.mark.parametrize("broken, state, said", [({"click": 0.0}, "fault", "click"), ({"hz": 31.0}, "fault", "Hz"), ({"tail_s": 0.025}, "unsure", "body")])
def test_a_kick_without_click_or_off_the_released_notes_is_a_fault_and_one_without_body_is_warned(monkeypatch, broken, state, said):
    got = lines(_score(), ("kick_sound",), edit=_other_kick(monkeypatch, **broken))["kick_sound"]
    assert got.state == state and said in got.text, got


def test_a_thin_kick_s_remark_names_the_cure_measured_on_that_kick(monkeypatch):
    asked = []

    def cure(name, values, bpm):
        asked.append((name, bpm))
        return 'write "sustain": 0.7: 100 ms then reads -4 dB'

    monkeypatch.setattr(checks.kick_choice, "body_cure", cure)
    score = {**_score(), "style": "club"}           # only a four-on-the-floor style asks for a full kick
    got = lines(score, ("kick_sound",), edit=_other_kick(monkeypatch, tail_s=0.025))["kick_sound"]
    assert got.state == "unsure" and 'thin at 100 ms' in got.text and 'write "sustain": 0.7: 100 ms then reads -4 dB' in got.text, got
    assert asked and asked[0][0].startswith(("kit.", "kick.")) and asked[0][1] == _score()["bpm"]


def _built() -> dict:
    """The remix with an 8-bar build that keeps its beat and takes the lows away (``_lows_leave``)."""
    score = _score()
    score["sections"][1:3] = [{"name": "verse", "kind": "verse", "from": 9, "to": 13, "energy": 0.5}, {"name": "build", "kind": "build", "from": 13, "to": 21, "energy": 0.65}]
    _named(score, "kick")["play"] = [_play(FOUR, 1, 21), _play(FOUR, 21, 29), _play(FOUR, 33, 49)]
    _named(score, "voice")["play"].insert(1, {"take": [17, 21], "at": 17})          # the singer goes on through the build
    _named(score, "hats")["play"].insert(0, _play("x.x.x.x.x.x.x.x.", 17, 21))
    _named(score, "kick")["moves"] = {"highpass": [[13, 30], [21, 300]]}          # three things grow: this filter, the riser, the roll
    _named(score, "snare")["sends"] = {"hall": -14}                                # and the roll is not dry
    score["fx"] = [{"kind": "riser", "from": 13, "to": 21}, {"kind": "snare_roll", "from": 17, "to": 21}, {"kind": "reverse", "at": 21},
                   {"kind": "silence", "from": 20.75, "to": 21}, {"kind": "impact", "at": 21}]
    return score


def _lows_leave(cutoffs=(30, 45, 60, 80, 110, 150, 210, 300), first: int = 13):
    def edit(tracks):
        x = tracks["kick"]
        for k, hz in enumerate(cutoffs):
            a, b = (int(_bar_s(first + k + n) * RATE) for n in (0, 1))
            x[a:b] = sosfilt(butter(4, hz, "highpass", fs=RATE, output="sos"), x[a:b], axis=0)
    return edit


def test_a_build_that_keeps_the_beat_and_takes_its_lows_away_passes():
    got = lines(_built(), ("builds",), edit=_lows_leave())["builds"]
    assert got.state == "ok", got


def test_a_build_whose_beat_stops_at_once_is_worth_a_look():
    score = _built()
    _named(score, "kick")["play"] = [_play(FOUR, 1, 17), _play(FOUR, 21, 29), _play(FOUR, 33, 49)]
    got = lines(score, ("builds",))["builds"]
    assert got.state == "unsure" and got.bar == 17 and "at once" in got.text, got


def test_a_build_that_never_loses_its_lows_is_worth_a_look():
    got = lines(_built(), ("builds",))["builds"]
    assert got.state == "unsure" and "never" in got.text, got


def test_a_build_with_a_riser_and_nothing_else_is_warned():
    score = _built()
    score["fx"] = [{"kind": "riser", "from": 13, "to": 21}]
    _named(score, "kick").pop("moves")                                           # two things grow: the riser and the roll
    got = lines(score, ("builds",), edit=_lows_leave())["builds"]
    assert got.state == "unsure" and "grow" in got.text, got


def test_a_build_that_sags_further_than_released_ones_is_a_fault():
    def sag(tracks):
        _lows_leave()(tracks)
        for x in tracks.values():
            x[int(_bar_s(16) * RATE):int(_bar_s(20) * RATE)] *= 10 ** (-14 / 20)
    got = lines(_built(), ("builds",), edit=sag)["builds"]
    assert got.state == "fault" and got.bar in (16, 17, 18, 19) and "falls" in got.text, got


def test_the_same_build_twice_is_a_fault():
    score = _built()
    score["sections"][4] = {"name": "build 2", "kind": "build", "from": 25, "to": 33, "energy": 0.65}
    score["sections"][3]["to"] = 25
    again = [dict(f, **{k: f[k] + 12 for k in ("from", "to", "at") if k in f}) for f in score["fx"]]
    score["fx"] += again
    _named(score, "kick")["play"] = [_play(FOUR, 1, 33), _play(FOUR, 33, 49)]
    for name in ("snare", "bass", "hook"):
        _named(score, name)["play"] = [p for p in _named(score, name)["play"] if p["from"] >= 33]
    for name in ("hats", "chords"):                                                   # the same in both builds
        play = _named(score, name)["play"][0]
        _named(score, name)["play"] = [{**play, "from": a, "to": a + 8} for a in (13, 25)]
    _named(score, "voice")["play"] = [{"take": [5, 13], "at": 1}]
    _named(score, "kick")["moves"] = {"highpass": [[13, 30], [21, 300], [25, 30], [33, 300]]}

    def both(tracks):
        _lows_leave()(tracks)
        _lows_leave(first=25)(tracks)
    got = lines(score, ("builds",), edit=both)["builds"]
    assert got.state == "fault" and "build at bar 25 is the same as the one at bar 13" in got.text, got


# ---------------------------------------------------------------- two false alarms (craft's version 11 on a store song)

def _early(late_ms: float) -> SimpleNamespace:
    """The made-up song whose recording runs ``late_ms`` beside its own grid (negative: early), drums and singer alike."""
    def take(part, a, b, bpm, stretch=1, pitch=0):
        return np.roll(_take(part, a, b, bpm, stretch, pitch), int(round(late_ms / 1000 * RATE * SONG_BPM / (bpm / stretch))), axis=0)
    return SimpleNamespace(**{**vars(MATERIAL), "take": take})


def test_a_take_moved_to_make_up_for_the_recording_running_early_is_in_time():
    score = _score()
    for p in _named(score, "voice")["play"]:
        p["at"] += 0.019 / (4 * 60 / BPM)                                           # 19 ms late by the score's own numbers
    assert lines(score, ("voice_time",), material=_early(-19 * BPM / SONG_BPM))["voice_time"].state == "ok"
    fires(lines(score, ("voice_time",))["voice_time"])                             # the same on a song that keeps its grid


def test_the_recorded_figure_is_the_songs_hook_too():
    figure = SimpleNamespace(bars=4, notes=[list(n) for n in HOOK], where=[1], part="music", sure=0.5, **{"from": 1})
    material = SimpleNamespace(**{**vars(MATERIAL), "tunes": {**MATERIAL.tunes, "riff": figure}})
    score = _score()
    _named(score, "voice")["play"] = [{"take": [5, 9], "at": 9}]                   # no sung hook anywhere
    _named(score, "hook")["play"] = []
    score["tracks"].append({"name": "riff", "part": "music", "play": [{"take": [1, 5], "at": 9}, {"take": [1, 5], "at": 33}]})
    got = lines(score, ("hook",), material=material)["hook"]
    assert got.state == "ok" and got.bar == 9, got


def test_the_songs_own_drums_are_a_beat_in_every_section_they_run_through():
    score = _low_bass(without=(33,))
    score["tracks"] = [t for t in score["tracks"] if t["name"] not in ("kick", "snare", "hats", "voice")]
    for t in score["tracks"]:
        t.pop("duck", None)
    score["tracks"].append({"name": "their drums", "part": "drums", "play": [{"take": [1, 25], "at": 25}]})          # from the drop to the end
    got = lines(score, ("low_runs",))["low_runs"]
    assert got.state == "fault" and got.bar == 33, got                                  # drop 2: their drums, no singer, no bass, and no take starts in it


def test_a_take_a_little_off_by_its_numbers_is_worth_a_look_and_far_off_is_a_fault():
    for ms, state in ((19, "unsure"), (45, "fault")):
        score = _score()
        for p in _named(score, "voice")["play"]:
            p["at"] += ms / 1000 / (4 * 60 / BPM)
        got = lines(score, ("voice_time",))["voice_time"]
        assert got.state == state, (ms, got)


def _long_quiet_verse(mix: np.ndarray) -> np.ndarray:
    """The first 20 bars 8 dB down: the whole file is then well under its loudest 8 bars."""
    out = mix.copy()
    out[:int(_bar_s(21) * RATE)] *= 10 ** (-8 / 20)
    return out


def test_the_asked_loudness_is_that_of_the_loudest_8_bars_and_the_sections_are_told():
    score = _score()
    want = score["master"]["lufs"]

    def by_loudest(mix):
        y = _long_quiet_verse(mix)
        return y * 10 ** ((want - render_loud.measure(y, RATE, BPM)[0]) / 20)

    def by_the_whole_file(mix):
        y = _long_quiet_verse(mix)
        return y * 10 ** ((want - loudness._lufs(y, RATE)) / 20)
    got = lines(score, ("loudness",), after=by_loudest)["loudness"]
    assert got.state == "ok" and "verse" in got.text and "drop 1" in got.text, got
    fires(lines(score, ("loudness",), after=by_the_whole_file)["loudness"])


def test_two_builds_the_maker_marked_as_alike_are_a_fault():
    score = _built()
    score["sections"][4] = {"name": "build 2", "kind": "build", "from": 25, "to": 33, "energy": 0.65}
    score["sections"][3]["to"] = 25
    _named(score, "kick")["play"] = [_play(FOUR, 1, 33), _play(FOUR, 33, 49)]
    mark = "build@{} riser | riser noise: made for the test"                          # the build maker's own mark on what it writes
    score["fx"] = [{**f, "why": mark.format(13)} for f in score["fx"]] + [
        {"kind": "riser", "from": 25, "to": 33, "why": mark.format(25)}, {"kind": "downlifter", "from": 25, "to": 29, "why": mark.format(25)},
        {"kind": "silence", "from": 32.5, "to": 33, "why": mark.format(25)}]
    got = lines(score, ("builds",), edit=_lows_leave())["builds"]
    assert got.state == "fault" and "both the riser kind" in got.text, got


def _g_minor(*chords) -> dict:
    return {**_score(), "key": "G minor", "chords": [list(c) for c in chords]}


def test_a_kick_keeps_one_note_through_the_chords(monkeypatch):
    """Released kicks do not follow the chords: Bb on G minor stands although a loud chord (F) does not hold it."""
    kick = _other_kick(monkeypatch, hz=58.3)
    got = lines(_g_minor([1, "Gm"], [33, "F"]), ("kick_sound", "kick_key"), edit=kick)
    assert got["kick_sound"].state == "ok" and got["kick_key"].state == "ok", got


def test_a_kick_on_no_note_of_the_chord_is_worth_a_look_and_no_fault(monkeypatch):
    got = lines(_score(), ("kick_sound",), edit=_other_kick(monkeypatch, hz=49.0))["kick_sound"]          # G over A minor
    assert got.state == "unsure" and "49 Hz" in got.text, got


def test_a_bass_half_a_tone_from_the_kick_at_the_same_moment_is_a_remark(monkeypatch):
    score = _low_bass()
    for play in _named(score, "bass")["play"]:
        play["notes"] = [[bar, step - 2, length, "A#1", velocity] for bar, step, length, _, velocity in play["notes"]]          # on the beat, with the kick
    _named(score, "bass").pop("duck", None)
    got = lines(score, ("kick_sound",), edit=_other_kick(monkeypatch))["kick_sound"]
    assert got.state == "unsure" and "half a tone" in got.text, got


def test_the_low_end_line_says_it_judges_the_remix_and_not_the_song():
    assert "not a judgement of the original song" in lines(_low_bass(), ("low_runs",))["low_runs"].text


def test_a_returning_figure_of_the_song_is_not_called_missing_where_the_reading_is_unsure():
    score = _score()
    _named(score, "voice")["play"] = [{"take": [5, 9], "at": 9}]                   # no sung hook anywhere
    _named(score, "hook")["play"] = []
    score["tracks"].append({"name": "riff", "part": "music", "play": [{"take": [17, 21], "at": 9}, {"take": [17, 21], "at": 33}]})
    unsure = SimpleNamespace(**{**vars(MATERIAL), "figure": {"state": "unsure"}})
    got = lines(score, ("hook",), material=unsure)["hook"]
    assert got.state == "unsure" and got.bar == 9 and "not sure" in got.text, got
    assert lines(score, ("hook",), material=SimpleNamespace(**{**vars(MATERIAL), "figure": {"state": "sure"}}))["hook"].state == "fault"
    score["tracks"][-1]["play"] = score["tracks"][-1]["play"][:1]                  # played once: nothing returns
    assert lines(score, ("hook",), material=unsure)["hook"].state == "fault"


def test_a_track_is_heard_at_the_level_it_has_in_the_mix():
    """The renderer hands tracks over before the section levels and the master's gain, and says both in its report."""
    score = _score()
    out = render(score)
    handed = SimpleNamespace(**{**vars(out), "tracks": {k: v * 0.05 for k, v in out.tracks.items()}})          # 26 dB under the mix
    assert checks.check(handed, score, MATERIAL, only=("hook",))[0].state == "fault"
    handed.report = {"master": {"gain_db": 20.0, "sections": [{"from": 1, "to": BARS + 1, "level_db": 6.0}]}}
    got = checks.check(handed, score, MATERIAL, only=("hook",))[0]
    assert got.state == "ok", got


def test_the_kicks_chord_is_read_from_the_song_not_from_a_chord_left_standing(monkeypatch):
    kick = _other_kick(monkeypatch, hz=58.3)                                        # Bb over G minor
    song = SimpleNamespace(**{**vars(MATERIAL), "key": "G minor", "chords": [[1, "Gm"]]})
    score = {**_score(), "key": "G minor", "chords": [[1, "Gm"], [4, "F"]]}          # F written once and never taken back
    got = lines(score, ("kick_sound",), edit=kick, material=song)["kick_sound"]
    assert got.state == "ok", got


def test_a_singer_in_another_key_than_the_new_tune_is_a_fault():
    assert lines(_score(), ("singer_key",))["singer_key"].state == "ok"
    apart = lines({**_score(), "key": "D minor"}, ("singer_key",))["singer_key"]      # the tune moves 5 semitones, the takes do not
    assert apart.state == "fault" and "5 semitones" in apart.text, apart


def test_a_singer_moved_far_needs_a_reason():
    score = _score()
    for p in _named(score, "voice")["play"]:
        p["pitch"] = 3
    _named(score, "hook")["play"] = []
    got = lines(score, ("singer_key",))["singer_key"]
    assert got.state == "fault" and "why" in got.text, got
    _named(score, "voice")["why"] = "the singer asked for it"
    assert lines(score, ("singer_key",))["singer_key"].state == "ok"


def _mastered(score: dict, after=None, **master) -> SimpleNamespace:
    out = render(score, after=after)
    lost = master.pop("lost", 0.4)
    out.report = {"master": {"max_limiting_db": 2.0, "clip_db": 1.0, **master,
                             "sections": [{"name": "drop 1", "kind": "drop", "from": 21, "to": 29, "attack_lost_db": lost}]}}
    return out


@pytest.mark.parametrize("told, state", [({}, "ok"), ({"lost": 2.0}, "ok"), ({"lost": 2.8}, "ok"), ({"lost": 3.5}, "unsure"), ({"max_limiting_db": 7.0}, "unsure"), ({"clip_db": 4.0}, "unsure")])
def test_what_the_master_took_is_shown_and_is_no_fault_while_the_hits_stand(told, state):
    """The finished file is judged (attack 5 dB, peak over average 9), not how much of it the master took."""
    got = checks.check(_mastered(_score(), **dict(told)), _score(), MATERIAL, only=("limiter",))[0]
    assert got.state == state and "rise" in got.text, got
    if told == {"lost": 3.5}:                                       # the remark names the stage and what stands in it
        assert "in the master" in got.text and "limiter takes 2.0 dB" in got.text and "clipper 1.0 dB" in got.text, got


def test_hits_pressed_flat_are_a_fault_whatever_the_master_says():
    out = _mastered(_score(), after=lambda m: np.clip(m * 30, -0.5, 0.5), lost=0.0)
    got = checks.check(out, _score(), MATERIAL, only=("limiter",))[0]
    assert got.state == "fault" and got.bar == 21 and "rise only" in got.text, got          # the attack itself catches it


def _lead_at(db_over_drums: float, who: str = "hook", rival: float = 0.0):
    """An ``edit`` that sets ``who`` (the lead or the voice) ``db_over_drums`` against the drums above 500 Hz in the first drop."""
    def edit(tracks):
        a, b = int(_bar_s(21) * RATE), int(_bar_s(29) * RATE)
        sos = butter(4, 500, "highpass", fs=RATE, output="sos")

        def power(x):
            return float(np.mean(sosfilt(sos, x[a:b].mean(axis=1)) ** 2))
        drums = power(tracks["kick"] + tracks["snare"] + tracks["hats"])
        if who == "voice":
            tracks["voice"][a:b] = tracks["hook"][a:b]
            tracks["hook"] = tracks["hook"] * 0.0
        tracks[who] = tracks[who] * float(np.sqrt(drums / power(tracks[who]) * 10 ** (db_over_drums / 10)))
        for other in ("chords", "bass", *(("voice",) if who == "hook" else ())):
            tracks[other] = tracks[other] * 0.05
        if rival:                                                   # the chords at ``rival`` times the leader
            tracks["chords"] = tracks[who] * rival
    return edit


@pytest.mark.parametrize("over, state, said", [(5, "ok", "lead"), (1, "fault", "under"), (-6, "fault", "under"), (11, "unsure", "over")])
def test_the_lead_of_a_drop_stands_3_db_over_the_drums_from_500_hz(over, state, said):
    score = _score()
    score["sections"][5] = {"name": "drop 2", "kind": "break", "from": 33, "to": 41, "energy": 0.5}          # one drop to judge
    score["fx"] = []
    got = lines(score, ("lead_share",), edit=_lead_at(over))["lead_share"]
    assert got.state == state and said in got.text, got


def test_a_drop_the_singer_leads_counts_the_singer():
    score = _score()
    score["sections"][5] = {"name": "drop 2", "kind": "break", "from": 33, "to": 41, "energy": 0.5}
    score["fx"] = []
    got = lines(score, ("lead_share",), edit=_lead_at(5, "voice"))["lead_share"]
    assert got.state == "ok" and "singer" in got.text, got


def test_no_part_is_louder_than_the_one_who_leads():
    score = _score()
    score["sections"][5] = {"name": "drop 2", "kind": "break", "from": 33, "to": 41, "energy": 0.5}
    score["fx"] = []
    got = lines(score, ("lead_share",), edit=_lead_at(5, rival=2.0))["lead_share"]
    assert got.state == "unsure" and "louder" in got.text, got


def test_a_part_clear_in_its_own_range_is_heard_under_a_loud_low_end():
    """One rule decides "heard" for every line (the step checks' third octaves): a deep boom does not mask a melody."""
    def boom(mix):
        t = np.arange(len(mix)) / RATE
        return (mix + (14.0 * np.sin(2 * np.pi * 40 * t))[:, None]).astype(np.float32)          # 30 dB over everything, all of it at 40 Hz
    got = lines(_score(), ("hook",), after=boom)["hook"]
    assert got.state == "ok", got


def test_a_build_under_8_bars_needs_a_reason():
    score = _built()
    score["sections"][1:3] = [{"name": "verse", "kind": "verse", "from": 9, "to": 17, "energy": 0.5}, {"name": "build", "kind": "build", "from": 17, "to": 21, "energy": 0.65}]
    score["fx"] = [{"kind": "riser", "from": 17, "to": 21}, {"kind": "snare_roll", "from": 19, "to": 21}]
    _named(score, "kick")["moves"] = {"highpass": [[17, 30], [21, 300]]}
    got = lines(score, ("builds",), edit=_lows_leave(first=17, cutoffs=(30, 45, 90, 250)))["builds"]
    assert got.state == "fault" and "is 4 bars" in got.text, got
    score["sections"][2]["why"] = "the singer's line is four bars long and the drop answers it"
    assert "is 4 bars" not in lines(score, ("builds",), edit=_lows_leave(first=17, cutoffs=(30, 45, 90, 250)))["builds"].text


def test_a_build_with_nothing_wet_on_it_is_dry():
    score = _built()
    _named(score, "snare").pop("sends")
    got = lines(score, ("builds",), edit=_lows_leave())["builds"]
    assert got.state == "fault" and "is dry" in got.text, got
    wet = render(score, _lows_leave())                                             # the desk's own sends count: it says what it applied
    wet.report = {"tracks": {"snare": {"sends": {"echo": -18}}}}
    assert "is dry" not in checks.check(wet, score, MATERIAL, only=("builds",))[0].text


def test_a_reason_for_something_else_does_not_excuse_a_short_build():
    score = _built()
    score["sections"][1:3] = [{"name": "verse", "kind": "verse", "from": 9, "to": 17, "energy": 0.5},
                              {"name": "build", "kind": "build", "from": 17, "to": 21, "energy": 0.65, "why": "no bass: the form leaves it out here"}]
    got = lines(score, ("builds",))["builds"]
    assert got.state == "fault" and "is 4 bars" in got.text, got


def test_a_small_room_left_standing_is_not_a_wet_build():
    score = _built()
    _named(score, "snare")["sends"] = {"room": -16}
    got = lines(score, ("builds",), edit=_lows_leave())["builds"]
    assert got.state == "fault" and "is dry" in got.text, got


def test_a_long_remix_of_many_tracks_is_not_all_kept_in_memory(monkeypatch):
    score = _score()
    out = render(score)
    one = checks._Remix(out, score, MATERIAL).audio("kick")
    monkeypatch.setattr(checks, "AUDIO_BYTES", 2 * one.nbytes)
    remix = checks._Remix(out, score, MATERIAL)
    names = [t["name"] for t in score["tracks"]]
    for name in [*names, *names]:
        remix.audio(name)
    kept = [x for x in remix._audio.values() if x is not None]
    assert sum(x.nbytes for x in kept) <= 2 * one.nbytes, len(kept)
    assert np.array_equal(remix.audio("kick"), one)                               # asked again after it was let go: the same


def test_a_drop_led_by_the_sung_hook_has_its_motif():
    score = _score()
    _named(score, "hook")["play"] = []
    _named(score, "voice")["play"] = [{"take": [9, 13], "at": 21}, {"take": [9, 13], "at": 33}]          # the sung hook
    got = lines(score, ("motif",))["motif"]
    assert got.state == "ok", got
    _named(score, "voice")["play"] = [{"take": [5, 9], "at": 21}, {"take": [5, 9], "at": 33}]            # a verse is no hook
    assert lines(score, ("motif",))["motif"].state == "fault"


def test_a_kit_piece_is_held_to_the_styles_balance_and_the_kits_own_level(monkeypatch):
    monkeypatch.setattr(checks, "_style_balance", lambda name, variant=None: {"kick": 0.0, "snare": -6.0})
    score = _score()
    score["tracks"] = [t for t in score["tracks"] if t["name"] in ("kick", "snare")]
    out = render(score)
    base = {name: checks._k_loudness(out.tracks[name], RATE) for name in ("kick", "snare")}
    out.tracks["snare"] = out.tracks["snare"] * 10 ** ((base["kick"] - 21.0 - base["snare"]) / 20)          # 6 dB of the style and 15 of the kit under
    assert checks.check(out, score, MATERIAL, only=("balance",))[0].state == "unsure"
    _named(score, "snare")["sound"] = "kit.club_clap"
    got = checks.check(out, score, MATERIAL, only=("balance",))[0]
    assert got.state == "ok", got


@pytest.mark.parametrize("mark", ["build@13 riser | lows_stays riser", "build@13 widen_then_alone | riser"])
def test_a_build_marked_as_keeping_its_lows_is_not_asked_to_lose_them(mark):
    score = _built()
    score["fx"][0]["why"] = f"{mark}: made for the test"
    got = lines(score, ("builds",))["builds"]
    assert "never" not in got.text, got


def test_the_builds_line_says_what_differs_and_by_how_much():
    score = _built()
    score["sections"][4] = {"name": "build 2", "kind": "build", "from": 25, "to": 33, "energy": 0.65}
    score["sections"][3]["to"] = 25
    _named(score, "kick")["play"] = [_play(FOUR, 1, 33), _play(FOUR, 33, 49)]
    score["fx"] += [{"kind": "downlifter", "from": 25, "to": 29}, {"kind": "reverse", "at": 33}]
    got = lines(score, ("builds",), edit=_lows_leave())["builds"]
    assert "level line" in got.text and "sounds" in got.text and "length" in got.text, got


def test_a_drop_under_11_lufs_is_a_warning_even_when_the_score_asked_for_it():
    score = _score()
    score["master"]["lufs"] = -14
    got = lines(score, ("loudness",))["loudness"]
    assert got.state == "unsure" and "-11" in got.text, got


def test_two_builds_with_the_same_sounds_are_told_as_the_same():
    one = {"from": 45, "bars": 4, "made": {"riser"}, "line": np.array([-12.0, -11.0])}
    two = {"from": 85, "bars": 4, "made": {"riser"}, "line": np.array([-12.5, -11.5])}
    said = checks._builds_apart(one, two)
    assert "the same sounds and kind" in said and "nothing" not in said and "0.5 dB" in said, said


def test_two_builds_made_of_the_same_sounds_are_the_same_build_whatever_the_singer_does():
    """A house remix of ours: riser, roll, filter and hole twice, 0.0 dB apart, and only the singer's line under them differed."""
    score = _built()
    score["sections"][4] = {"name": "build 2", "kind": "build", "from": 25, "to": 33, "energy": 0.65}
    score["sections"][3]["to"] = 25
    _named(score, "kick")["play"] = [_play(FOUR, 1, 33), _play(FOUR, 33, 49)]
    _named(score, "hats")["play"].insert(1, _play("x.x.x.x.x.x.x.x.", 29, 33))
    _named(score, "kick")["moves"] = {"highpass": [[13, 30], [21, 300], [22, 30], [25, 30], [33, 300]]}
    score["fx"] += [{"kind": "riser", "from": 25, "to": 33}, {"kind": "snare_roll", "from": 29, "to": 33}, {"kind": "reverse", "at": 33},
                    {"kind": "silence", "from": 32.75, "to": 33}, {"kind": "impact", "at": 33}]

    def both(tracks):
        _lows_leave()(tracks)
        _lows_leave(first=25)(tracks)
    got = lines(score, ("builds",), edit=both)["builds"]
    assert got.state == "fault" and "is the same as" in got.text and got.bar == 25, got


def _bass_held(under_db: float, stops_s: float = 0.0):
    """An ``edit`` that puts a held 55 Hz bass ``under_db`` under the kick in the drops, cut off ``stops_s`` before every beat."""
    def edit(tracks):
        sos = butter(4, [36, 141], "bandpass", fs=RATE, output="sos")

        def power(x):
            return float(np.mean(sosfilt(sos, x.mean(axis=1)) ** 2))
        n = len(tracks["bass"])
        t = np.arange(n) / RATE
        tone = np.sin(2 * np.pi * 55 * t)
        beat = _bar_s(2) - _bar_s(1)
        beat /= 4
        tone[(t % beat) > beat - stops_s] = 0.0
        held = np.zeros_like(tracks["bass"])
        for a, b in ((9, 17), (21, 29), (29, 33), (33, 41), (41, 49)):
            i, j = int(_bar_s(a) * RATE), int(_bar_s(b) * RATE)
            held[i:j] = tone[i:j, None]
        i, j = int(_bar_s(21) * RATE), int(_bar_s(29) * RATE)
        tracks["bass"] = held * float(np.sqrt(power(tracks["kick"][i:j]) / power(held[i:j]) * 10 ** (-under_db / 10)))
    return edit


def test_a_bass_that_is_loud_but_short_leaves_the_room_before_the_kick_empty():
    got = lines(_low_bass(), ("low_runs",), edit=_bass_held(2, stops_s=0.16))["low_runs"]
    assert got.state == "fault" and "notes stop" in got.text and "ms before the kick" in got.text, got
    assert "under the kick" not in got.text, got


def test_a_bass_that_is_long_but_quiet_leaves_the_room_before_the_kick_empty():
    got = lines(_low_bass(), ("low_runs",), edit=_bass_held(16))["low_runs"]
    assert got.state == "fault" and "dB under the kick" in got.text and "notes stop" not in got.text, got


def test_a_held_bass_near_the_kick_fills_the_room():
    got = lines(_low_bass(), ("low_runs",), edit=_bass_held(3))["low_runs"]
    assert got.state == "ok" and "before a kick" in got.text, got


def test_a_section_the_score_gives_no_bass_is_not_held_to_the_kick():
    """A bass tail ran into a hook the form leaves without bass, and was read 33 dB under its kick."""
    score = _low_bass()
    for section in score["sections"]:
        section["why"] = "no bass: the form leaves it out here"
    got = lines(score, ("low_runs",), edit=_bass_held(25))["low_runs"]
    assert "under the kick" not in got.text and "notes stop" not in got.text, got


def _bar_down(bar: int, by: float = 0.6):
    """The lows leave step by step, and one bar of everything is turned down: a hole with tails in it, or a sag."""
    def edit(tracks):
        _lows_leave()(tracks)
        for x in tracks.values():
            x[int(_bar_s(bar) * RATE):int(_bar_s(bar + 1) * RATE)] *= by
    return edit


def test_the_hole_in_the_last_bar_before_a_drop_is_no_fall():
    score = _built()
    score["fx"] = [f for f in score["fx"] if f["kind"] != "silence"]          # a hole with tails, which the score does not call a silence
    got = lines(score, ("builds",), edit=_bar_down(20, 0.2))["builds"]
    assert "level falls" not in got.text and "stop at once" not in got.text, got
    deep = lines(score, ("builds",), edit=_bar_down(18, 0.15))["builds"]                       # no release falls like that
    assert deep.state == "fault" and "level falls" in deep.text and "bar 18" in deep.text, deep


def test_a_fall_inside_a_build_that_released_builds_also_have_is_no_fault():
    """Two 16-bar amapiano builds fall 7.9 and 6.7 dB inside; one released build falls 9, the other 17 fall 4 or less."""
    got = lines(_built(), ("builds",), edit=_bar_down(17, 0.4))["builds"]                      # about 8 dB down
    assert got.state == "unsure" and "level falls" in got.text, got


def test_no_kick_the_chooser_picks_is_refused_by_the_check_in_any_key():
    """The chooser and the check read one rule (``kick_choice``): all 24 keys, the chosen sound itself."""
    from djai.lean.producer import kick_choice, sound_registry

    wrong = []
    for key in [f"{n} {mode}" for n in ("C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B") for mode in ("major", "minor")]:
        pick = kick_choice.choose(key, [], 126, "club", "bass.sub")
        sound = sound_registry.sounds()[pick["sound"]]
        hit = np.asarray(sound.make([sound_registry.Event(0.0, 60 / 126, 0.0, 1.0, 0)], 44100, sound.values(pick["values"])), np.float64)
        hit = hit.mean(axis=1) if hit.ndim == 2 else hit
        beat = int(round(44100 * 60 / 126))
        x = np.zeros(8 * beat)
        for k in range(8):
            x[k * beat:(k + 1) * beat] = np.pad(hit, (0, beat))[:beat]
        kick = {"name": "kick", "sound": pick["sound"]}
        remix = SimpleNamespace(group=lambda name, f, x=x: SimpleNamespace(mono=x.astype(np.float32)), tracks=lambda f, k=kick: [k] if f(k) else [],
                                role=lambda t: "kick", drum_hits=lambda t, beat=beat: [k * beat / 44100 for k in range(8)], notes=lambda t, every=False: [],
                                seconds=lambda bar: 0.0, rate=44100, bpm=126.0, beat_s=60 / 126, bar_at=lambda s: 1,
                                score={"key": key, "style": "club"}, material=SimpleNamespace(chords=[], key=None))
        line = checks._kick_sound(remix)
        if line.state == "fault" or pick["faults"]:
            wrong.append((key, pick["note"], line.text[:160], pick["faults"]))
    assert not wrong, wrong


@pytest.mark.parametrize("under, state", [(-5.0, "ok"), (-6.7, "unsure"), (-7.5, "fault")])
def test_a_room_near_the_limit_is_a_remark_and_not_a_fault(monkeypatch, under, state):
    monkeypatch.setattr(checks.devices_room, "before_kicks", lambda *a, **k: {"under_120": under})
    got = lines(_low_bass(), ("low_runs",), edit=_bass_held(3))["low_runs"]
    assert got.state == state, got


def test_each_limit_is_written_in_one_place_and_read_everywhere_else():
    """One home a number; any other module that names it takes it from there (no figure on its own right-hand side)."""
    import ast
    import importlib
    from pathlib import Path

    from djai.lean.producer import kick_choice, render_loud, score, standards, style_rules

    peak, ceiling, attack = (standards.standard(name)[key] for name, key in (("peak_over_average", "low"), ("true_peak", "high"), ("attack", "low")))
    copies = {("render_loud", "DROP_PEAK_OVER_AVERAGE_DB"): peak, ("render_loud", "LEAST_ATTACK_DB"): attack, ("devices_master", "CEILING_DBTP"): ceiling,
              ("gate", "ATTACK_DB"): attack,
              ("checks", "LOSS_WARN_DB"): render_loud.MOST_ATTACK_LOST_DB, ("checks", "SINGER_MOST"): score.SINGER_MOST,
              ("delivery", "SINGER_MOST"): score.SINGER_MOST, ("checks", "OFF_GRID_S"): score.OFF_GRID_S, ("checks", "HOLE_BARS"): style_rules.HOLE_MOST,
              ("gate", "HOLE_BARS"): style_rules.HOLE_MOST, ("bass_line", "ENOUGH_DB"): -importlib.import_module("djai.lean.producer.gate").BASS_DB,
              ("checks", "BESIDE_DB"): kick_choice.BASS_UNDER_DB}
    from djai.lean.producer import devices_master

    assert devices_master.warn_lost_db() == render_loud.MOST_ATTACK_LOST_DB and not hasattr(devices_master, "WARN_LOST_DB")
    wrong = []
    for (name, constant), value in copies.items():
        module = importlib.import_module(f"djai.lean.producer.{name}")
        if getattr(module, constant, None) is None or abs(getattr(module, constant) - value) > 1e-9:
            wrong.append((name, constant, getattr(module, constant, None), value))
            continue
        for node in ast.parse(Path(module.__file__).read_text()).body:
            if isinstance(node, ast.Assign):
                for target, source in ((t, node.value) for t in node.targets):
                    pairs = zip(target.elts, source.elts) if isinstance(target, ast.Tuple) and isinstance(source, ast.Tuple) else [(target, source)]
                    for left, right in pairs:
                        if isinstance(left, ast.Name) and left.id == constant and any(
                                isinstance(x, ast.Constant) and isinstance(x.value, (int, float)) for x in ast.walk(right)):
                            wrong.append((name, constant, "written again as a figure"))
    assert not wrong, wrong


def test_every_line_says_where_its_refusal_comes_from_as_delivered():
    assert set(checks.SOURCES) == set(checks.NAMES)
    assert {source for source, _ in checks.SOURCES.values()} <= {checks.OWNER, checks.RELEASES, checks.GUESS}
    assert all(len(what) > 10 for _, what in checks.SOURCES.values())


def test_a_limit_of_our_own_warns_and_never_refuses_as_delivered(monkeypatch):
    for name in ("tune", "stems"):                                   # one of our own limits, one of the owner's
        monkeypatch.setitem(checks._LINES, name, lambda r, name=name: checks.Line(name, "fault", 3, "Something is wrong with it, as read."))
    got = lines(_score(), ("tune", "stems"))
    assert got["tune"].state == "unsure" and "warning" in got["tune"].text and got["tune"].bar == 3, got
    assert got["stems"].state == "fault" and "warning" not in got["stems"].text, got


@pytest.mark.parametrize("grows, state", [(0, "fault"), (1, "unsure"), (2, "unsure")])
def test_a_build_with_no_effect_at_all_is_refused_and_one_with_few_is_warned(monkeypatch, grows, state):
    monkeypatch.setattr(checks, "_growing", lambda r, s: {name: [] for name in ("roll", "noise rise")[:grows]})
    monkeypatch.setattr(checks, "_wet", lambda r, s, tracks: True)
    got = lines(_built(), ("builds",), edit=_lows_leave())["builds"]
    assert got.state == state, got


def test_the_check_and_the_bass_tool_read_the_low_end_with_one_function(monkeypatch):
    from djai.lean.producer import bass_line, gate

    assert bass_line.BAND == gate.SUB_HZ and checks.SUB_HZ == gate.SUB_HZ and gate.SUB_HZ == (35.0, 80.0)
    asked = []

    def read(mono, rate, beat_s, kicks, from_s, to_s):
        asked.append((from_s, to_s, len(kicks)))
        return -30.0
    monkeypatch.setattr(bass_line, "gap_db", read)
    got = lines(_low_bass(), ("low_runs",))["low_runs"]
    assert asked and got.state == "fault" and "-30 dB" in got.text, got


# ---------------------------------------------------------------- faults the score alone shows, before a render

@pytest.fixture
def no_render(monkeypatch):
    def render_(*a, **k):
        raise AssertionError("from_score renders nothing")
    monkeypatch.setattr(renderer, "render", render_)


def _from(score: dict, material=MATERIAL) -> dict[str, checks.Line]:
    got = checks.from_score(score, material)
    assert len({x.name for x in got}) == len(got), got
    return {x.name: x for x in got}


def test_the_score_alone_shows_the_build_the_bass_and_the_singer(no_render):
    got = _from(_score())
    assert got["builds"].state == "fault" and got["builds"].bar == 17 and "4 bars" in got["builds"].text, got["builds"]
    assert got["low_runs"].state == "fault" and got["low_runs"].bar == 9 and "verse" in got["low_runs"].text, got["low_runs"]
    assert got["voice_present"].state == "ok" and got["stems"].state == "ok", got

    score = _score()
    notes = _named(score, "bass")["play"][0]["notes"]
    _named(score, "bass")["play"] += [{"notes": notes, "bars": 4, "from": 9, "to": 17}, {"notes": notes, "bars": 4, "from": 29, "to": 33}]
    assert _from(score)["low_runs"].state == "ok", _from(score)["low_runs"]

    score = _score()
    score["tracks"] = [t for t in score["tracks"] if t["name"] != "voice"]
    assert _from(score)["voice_present"].state == "fault"


def test_the_score_alone_shows_the_songs_drums_in_a_take(no_render, monkeypatch):
    from djai.lean.producer import take_clean

    asked = []

    def judge(material, part, start, end, filters=(), played=(), bpm=None):
        asked.append((part, start, end))
        return {"state": "fault" if (start, end) == (9, 13) else "ok", "share": 0.18, "quiet_share": 0.0, "under_db": -12.0, "hits_per_bar": 2.0, "flams": 0}
    monkeypatch.setattr(take_clean, "judge", judge)
    score = _score()
    voice = _named(score, "voice")
    voice["play"] += [{"take": [9, 13], "at": 37}]              # the same piece over the same new beat: judged once
    got = _from(score)["old_drums"]
    # a piece read alone hears more than the finished mix does (on store song 66 two takes refused here were remarks there):
    # it warns, and the line on the finished mix refuses
    assert got.state == "unsure" and got.bar == 33 and "song bars 9 to 13" in got.text and "finished mix" in got.text, got
    assert len(asked) == len(set(asked)) == 4, asked

    score = _score()
    score["tracks"].append({"name": "break loop", "part": "drums", "play": [{"take": [1, 9], "at": 21}]})
    got = _from(score)["old_drums"]
    assert got.state == "fault" and got.bar == 21 and "break loop" in got.text, got



def test_the_finished_singer_is_read_by_the_voices_own_measure(monkeypatch):
    """``voice_out.measure``: its limits from released remixes refuse (words, s sounds); the others are ours and only warn."""
    asked = []

    def measure(score, material, full=None):
        asked.append(full is not None)
        return ["rows"]

    def fake(found):
        return SimpleNamespace(measure=measure, worst=lambda rows, n: [{"remix": [a, a + 2], "song": [1, 3], "what": what, "said": said,
                               "hand": "mix", "fault": bad} for a, what, said, bad in found])
    monkeypatch.setattr(checks, "_voice_out", lambda: fake([(9, "edge", "the voice starts dead", True), (21, "clear", "words of drop 1 0.30", True)]))
    got = lines(_score(), ("singer_clear",))["singer_clear"]
    assert got.state == "fault" and got.bar == 21 and "words of drop 1" in got.text and asked == [True], got
    monkeypatch.setattr(checks, "_voice_out", lambda: fake([(9, "edge", "the voice starts dead", True)]))
    got = lines(_score(), ("singer_clear",))["singer_clear"]
    assert got.state == "unsure" and got.bar == 9, got
    monkeypatch.setattr(checks, "_voice_out", lambda: fake([]))
    assert lines(_score(), ("singer_clear",))["singer_clear"].state == "ok"
    monkeypatch.setattr(checks, "_voice_out", lambda: None)
    assert lines(_score(), ("singer_clear",))["singer_clear"].state == "not measured"


def test_the_lead_of_a_drop_is_read_the_desks_way_only_where_it_sounds():
    """``standards.lead_share``: a lead in every second bar is not averaged with its silences; the desk and this line say the same."""
    def chopped(tracks):
        x = tracks["hook"] * 40
        for bar in range(22, 29, 2):
            x[int(_bar_s(bar) * RATE):int(_bar_s(bar + 1) * RATE)] = 0
        tracks["hook"] = x
    score = _score()
    rendered = render(score, edit=chopped)
    got = checks.check(rendered, score, MATERIAL, only=("lead_share",))[0]
    a, b = (int(round(_bar_s(x) * RATE)) for x in (21, 29))
    drums = sum(rendered.tracks[n][a:b].astype(np.float64) for n in ("kick", "snare", "hats"))
    shared = standards.lead_share(None, rendered.tracks["hook"][a:b], drums, RATE, _bar_s(2) - _bar_s(1))
    assert f"drop 1: the lead stands {shared:+.0f} dB over the drums" in got.text, (shared, got.text)


def test_the_finished_singers_reader_is_in_this_checkout():
    """Joined with the voice builder's module, the line reads instead of saying "not measured", and hands it the render it has."""
    import inspect

    reader = checks._voice_out()
    assert reader is not None and "full" in inspect.signature(reader.measure).parameters and callable(reader.worst)


def test_a_drum_sounds_attack_is_learned_from_a_few_hits_not_all(monkeypatch):
    """Playing all 1,504 hits of one hat track again only to know its attack took 150 s."""
    played = []

    def make(events, rate, values):
        played.append(len(events))
        out = np.zeros(int((max(e.start for e in events) + 0.2) * rate), np.float32)
        for e in events:
            at = int(round(e.start * rate)) + int(0.012 * rate)                   # this sound comes 12 ms after it is asked
            out[at:at + int(0.05 * rate)] = np.linspace(1, 0, int(0.05 * rate), dtype=np.float32)
        return out
    blip = SimpleNamespace(role="hats", ready=lambda: True, values=lambda given: {}, make=make)
    monkeypatch.setattr(sound_registry, "sounds", lambda: {"hat.standin": blip})
    score = _score()
    r = checks._Remix(render(score), score, MATERIAL)
    track = _named(score, "hats")
    own = checks._new_hits(SimpleNamespace(tracks=lambda wanted: [track], role=lambda t: "snare", attack=r.attack, drum_hits=r.drum_hits, rate=RATE))
    assert len(r.drum_hits(track)) > 100 and sum(played) <= checks.ATTACK_HITS, played
    assert own - np.array(r.drum_hits(track)) == pytest.approx(0.012, abs=0.003)


def test_a_section_the_form_leaves_without_bass_is_not_called_thin():
    """A released remix has no bass before the singer comes in: ``why`` says so, and that section's low end is not judged."""
    score = _score()
    score["tracks"] = [t for t in score["tracks"] if t["name"] != "bass"]
    got = lines(score, ("low_runs",))["low_runs"]
    assert got.state == "fault" and "drop 2" in got.text, got
    for s in score["sections"]:
        s["why"] = "no bass here, as the released remix"
    got = lines(score, ("low_runs",))["low_runs"]
    assert got.state != "fault" and "missing" not in got.text, got


def test_a_finished_file_with_its_report_beside_it_is_not_mixed_again(tmp_path, monkeypatch):
    """``play`` leaves ``mix.wav`` and ``mix.report.json``: the check takes mix and report from them and asks the renderer for the
    tracks only; where the report is of another version of the score (its tracks read otherwise) the remix is rendered."""
    score = _score()
    full = render(score)
    told = {t["name"]: {"role": "x", "loudness": -20.0, "plays": "1-49"} for t in score["tracks"]}
    sf.write(tmp_path / "mix.wav", full.mix, RATE, subtype="FLOAT")
    (tmp_path / "mix.report.json").write_text(json.dumps({"bars": [1, BARS + 1], "bpm": BPM, "tracks": {n: {**r, "peak_db": -3} for n, r in told.items()},
                                                          "master": {}}))
    asked, loudness_now = [], [-20.0]

    def render_(s, material, **kw):
        asked.append(kw.get("tracks_only", False))
        if kw.get("tracks_only"):
            rows = {n: {**r, "loudness": loudness_now[0]} for n, r in told.items()}
            return SimpleNamespace(rate=RATE, mix=None, tracks=full.tracks, at=full.at, report={"tracks": rows})
        return full
    monkeypatch.setattr(renderer, "render", render_)
    got, _ = checks.report(score, MATERIAL, tmp_path / "mix.wav")
    assert asked == [True] and "file" not in [x.name for x in got], asked

    asked.clear()
    loudness_now[0] = -23.0                                                    # the score has changed since the file was made
    checks.report(score, MATERIAL, tmp_path / "mix.wav")
    assert asked == [True, False], asked


def test_strokes_close_together_are_not_read_as_their_louder_neighbour():
    """A roll in 32nds, every second stroke loud, all on time: the search for a hit's rise stops half way to the next hit."""
    rate, gap = 16000, 0.047
    times = [1.0 + k * gap for k in range(32)]
    x = np.zeros(int(4 * rate), np.float32)
    for k, t in enumerate(times):
        a = int(round(t * rate))
        x[a:a + 200] += np.linspace(1.0 if k % 2 else 0.25, 0, 200, dtype=np.float32)
    fake = SimpleNamespace(rate=rate, _late={}, audio=lambda name: _stereo(x), hits_with_note=lambda t: [(s, 0) for s in times],
                           attack=lambda t: None)
    late = [d for _, d in checks._Remix.lateness(fake, {"name": "roll"})]
    assert len(late) == len(times) and max(abs(d) for d in late) < 0.006, late


def _drum_loop(jitter: bool):
    """Kick on every beat and a hat between, the same every beat; ``jitter``: other hits in every beat."""
    def edit(tracks):
        rng = np.random.default_rng(7)
        n, beat = len(tracks["kick"]), 60.0 / BPM
        kick, hats = np.zeros(n), np.zeros(n)
        for k in range(int(n / RATE / beat)):
            places = sorted(rng.choice(8, size=int(rng.integers(1, 5)), replace=False) / 8) if jitter else (0.0, 0.5)
            for j, x in enumerate(places):
                part = kick if x == places[0] else hats
                _add(part, (_kick if x == places[0] else _hat)(), (k + x) * beat, float(rng.uniform(0.2, 1.0)) if jitter else 0.7)
        for name in tracks:
            tracks[name] = _stereo(kick if name == "kick" else hats if name == "hats" else np.zeros(n))
    return edit


@pytest.mark.parametrize("style", ["house", "club", "afro_house", "future_rave"])
def test_the_beat_of_a_club_remix_is_as_steady_as_a_releases_in_its_loud_blocks(style):
    score = {**_score(), "style": style}
    got = lines(score, ("energy_pulse",), edit=_drum_loop(False))["energy_pulse"]
    assert got.state == "ok" and float(got.text.split(":")[1].split()[0]) > 0.85 and "the original" in got.text and "whole file" in got.text, got
    got = lines(score, ("energy_pulse",), edit=_drum_loop(True))["energy_pulse"]
    assert got.state == "fault" and float(got.text.split(":")[1].split()[0]) < 0.5 and ("hats" in got.text or "kick" in got.text), got


def test_the_steadiness_of_a_reggaeton_or_amapiano_remix_is_only_printed():
    for style in ("reggaeton", "amapiano"):
        got = lines({**_score(), "style": style}, ("energy_pulse",), edit=_drum_loop(True))["energy_pulse"]
        assert got.state == "ok" and "no release" in got.text, got


def test_a_steady_kick_and_hat_loop_reads_over_09_and_hits_that_differ_beat_by_beat_under_05():
    """At the rate and hop of a finished file (44.1 kHz). The tempo puts a beat on a whole number of frames (40): between two frames
    the same steady loop reads a little less (0.88 at 124 BPM), which the limits, read the same way on releases, have room for."""
    rate, beat = 44100, 40 * 512 / 44100
    rng = np.random.default_rng(3)
    click = (np.sin(2 * np.pi * 55 * np.arange(8000) / rate) * np.exp(-np.arange(8000) / 2000)).astype(np.float32)
    tick = (rng.standard_normal(1500) * np.exp(-np.arange(1500) / 250) * 0.3).astype(np.float32)
    for jitter, low, high in ((False, 0.9, 1.01), (True, -1.0, 0.5)):
        x = np.zeros(int(64 * beat * rate) + rate, np.float32)
        for k in range(64):
            places = sorted(rng.choice(8, size=int(rng.integers(1, 5)), replace=False) / 8) if jitter else (0.0, 0.5)
            for n, place in enumerate(places):
                one = (click if n == 0 else tick) * (float(rng.uniform(0.2, 1.0)) if jitter else 1.0)
                a = int((k + place) * beat * rate)
                x[a:a + len(one)] += one
        got = checks._Audio(_stereo(x), rate).measure(0, 64 * beat, beat)["pulse"]
        assert low < got < high, (jitter, got)


@pytest.mark.parametrize("decay_s, style, thin", [(0.05, "house", True), (0.05, "club", True), (0.4, "house", False), (0.05, "reggaeton", False)])
def test_a_kicks_body_at_100_ms_is_read_by_the_choosers_own_rule_and_never_refuses(decay_s, style, thin):
    """``kick_choice.body_curve`` and ``judge_body``: a remark beyond 6 dB at 100 ms in the four-on-the-floor styles, the later
    places printed (released club kicks are full for 100 to 150 ms and then stop, so nothing later is judged)."""
    n = int(0.33 * RATE)
    t = np.arange(n) / RATE
    one = np.sin(2 * np.pi * 55 * t) * np.exp(-t / decay_s)
    one[:64] += 0.5 * _noise(64, 4)                                    # its click

    def kicks(tracks):
        x = np.zeros(len(tracks["kick"]))
        for k in range(int(len(x) / RATE / (60 / BPM)) - 1):
            _add(x, one, k * 60 / BPM)
        tracks["kick"] = _stereo(x)
    score = {**_score(), "style": style}
    got = lines(score, ("kick_sound",), edit=kicks)["kick_sound"]
    assert got.state != "fault" and ("its body is thin at 100 ms" in got.text) == thin and (got.state == "unsure" or not thin), got
    assert "at 200 ms" in got.text and "at 300 ms" in got.text, got


def test_a_song_with_no_drums_of_its_own_is_said_and_not_passed(monkeypatch):
    """A separator's drum part that never rises over its own noise: there are no old drums to hear, and the line says so."""
    def take(part, a, b, bpm, stretch=1, pitch=0):
        x = MATERIAL.take(part, a, b, bpm, stretch, pitch)
        return x * np.float32(10 ** (-70 / 20)) if part == "drums" else x
    song = SimpleNamespace(**{**vars(MATERIAL), "take": take})
    score = _score()
    got = {x.name: x for x in checks.check(render(score, material=song), score, song, only=("old_drums", "old_drums_quiet"))}
    for x in got.values():
        assert x.state == "not measured" and "no drums of its own to hear" in x.text, x
    written = {x.name: x for x in checks.from_score(score, song)}["old_drums"]
    assert written.state == "not measured" and "no drums of its own to hear" in written.text, written


def test_the_rows_of_a_rehearsal_read_eight_bars_of_a_drop():
    """The agent auditions up to 8 bars of a drop (``only=checks.REHEARSAL_ROWS``): rows that need the whole remix are not asked, and
    every row that is asked answers."""
    score = _score()
    full = render(score)
    a, b = (int(round(_bar_s(x) * RATE)) for x in (21, 29))
    part = SimpleNamespace(rate=RATE, mix=full.mix[a:b], tracks={n: x[a:b] for n, x in full.tracks.items()},
                           at=lambda bar: int(round(_bar_s(bar) * RATE)) - a, report={})
    got = checks.check(part, score, MATERIAL, only=checks.REHEARSAL_ROWS)
    assert [x.name for x in got] == list(checks.REHEARSAL_ROWS)
    broken = [x for x in got if "stopped with an error" in x.text]
    assert not broken, broken
    whole = {"builds", "lyrics_kept", "mix_ends", "second_drop", "unchanged", "tension", "phrases", "versions", "voice_present", "singer_clear",
             "drop_strongest", "breaks_lower", "energy_curve"}
    assert not whole & set(checks.REHEARSAL_ROWS) and {"kick_sound", "low_runs", "old_drums", "tone", "lead_share"} <= set(checks.REHEARSAL_ROWS)


def test_a_take_with_no_drum_hit_beside_one_with_some_does_not_break_the_line(monkeypatch):
    """A take from a silent stretch reads ``worst_db`` None: it must stand beside the others without being compared as a number."""
    said = []

    def heard(*a, **kw):
        said.append(1)
        bare = len(said) % 2 == 1
        return {"state": "ok", "read": 0 if bare else 30, "over": 0, "worst_db": None if bare else -40.0, "first_s": None, "at": []}
    monkeypatch.setattr(checks, "old_heard", heard)
    got = lines(_score(), ("old_drums",))["old_drums"]
    assert got.state == "ok", got


def test_where_a_song_has_no_drums_of_its_own_no_line_hears_old_hits():
    def take(part, a, b, bpm, stretch=1, pitch=0):
        x = MATERIAL.take(part, a, b, bpm, stretch, pitch)
        return x * np.float32(10 ** (-70 / 20)) if part == "drums" else x
    song = SimpleNamespace(**{**vars(MATERIAL), "take": take})
    score = _score()
    got = checks.check(render(score, material=song), score, song, only=("flam", "old_drums_trace"))
    for x in got:
        assert x.state == "not measured" and "no drums of its own to hear" in x.text, x


def test_a_stutter_off_the_bar_lines_is_not_asked_whether_it_was_meant():
    """Half a bar of the singer cut and repeated is meant to fall off the song's bar lines; a whole bar so placed is worth a look."""
    score = _score()
    _named(score, "voice")["play"] += [{"take": [9, 9.5], "at": 45.5}]
    got = lines(score, ("voice_time",))["voice_time"]
    assert "bar lines" not in got.text, got
    _named(score, "voice")["play"][-1] = {"take": [9, 10], "at": 45.5}
    assert "bar lines" in lines(score, ("voice_time",))["voice_time"].text


def test_a_line_that_stops_with_an_error_is_a_fault_of_its_own(monkeypatch):
    """Never to be taken for a thing that could not be measured: nothing about it is known until the check is mended."""
    def broken(r):
        raise TypeError("None against a number")
    monkeypatch.setitem(checks._LINES, "flam", broken)
    got = checks.check(render(_score()), _score(), MATERIAL, only=("flam", "kick_sound"))
    assert got[0].name == "flam" and got[0].state == "fault" and "TypeError" in got[0].text and "stopped with an error" in got[0].text, got[0]
    assert got[1].name == "kick_sound"
    written = {x.name: x for x in checks.from_score({**_score(), "tracks": []}, SimpleNamespace(**{**vars(MATERIAL), "parts": None}))}
    assert written["voice_present"].state == "fault" and "stopped with an error" in written["voice_present"].text, written["voice_present"]


def test_the_finished_singer_is_read_last_with_the_other_lines_audio_let_go(monkeypatch):
    """Its two extra renders came on top of all the check held: 6.5 GB on store song 66."""
    held = []

    def spy(r):
        held.append((len(r._groups), len(r._audio), len(r._takes)))
        return checks.Line("singer_clear", "ok", None, "read")
    monkeypatch.setitem(checks._LINES, "singer_clear", spy)
    got = checks.check(render(_score()), _score(), MATERIAL, only=("singer_clear", "low_runs", "kick_sound"))
    assert [x.name for x in got] == ["singer_clear", "low_runs", "kick_sound"] and held == [(0, 0, 0)], (got, held)


# ---------------------------------------------------------------- the new notes against the song's key

KEY_RATE = 22050
AM, EBM = ("A3", "C4", "E4"), ("Eb4", "F#4", "Bb4")          # E flat minor: not one note of it in A minor


def _keyed(sung: dict | None = None, chords=(), maqam=None, hushed=(), loud: dict | None = None) -> SimpleNamespace:
    """A song in A minor whose parts sound ``sung[bar]`` (MIDI pitches) in the song bars named, A minor elsewhere; in the song
    bars ``hushed`` its instruments are all but silent and only the singer goes on; ``loud[bar]``: pitches three times as loud."""
    def take(part, a, b, bpm, stretch=1, pitch=0):
        bar = int(round(240.0 / bpm * stretch * KEY_RATE))
        out = np.zeros(int(round((b - a) * bar)))
        t = np.arange(bar) / KEY_RATE
        for k in range(math.ceil(b - a - 1e-9)):
            number = int(a) + k
            wave = sum(np.sin(2 * np.pi * 440.0 * 2 ** ((p - 69) / 12) * t) for p in (sung or {}).get(number, (57, 60, 64))) / 8
            wave = wave + sum(3 * np.sin(2 * np.pi * 440.0 * 2 ** ((p - 69) / 12) * t) for p in (loud or {}).get(number, ())) / 8
            if part != "voice" and number in hushed:
                wave = wave * 0.01
            out[k * bar:(k + 1) * bar] = wave[:len(out[k * bar:(k + 1) * bar])]
        return np.stack([out, out], axis=1).astype(np.float32)

    return SimpleNamespace(rate=KEY_RATE, bpm=124.0, bars=32, key="A minor", chords=list(chords), parts=["voice", "melody", "bass", "drums"],
                           tunes={}, take=take, **({"maqam": maqam} if maqam else {}))


def _chord_clip(pitches, a: float, b: float) -> dict:
    return {"notes": [[1, 1, 16, p, 0.8] for p in pitches], "bars": 1, "from": a, "to": b}


def _keyed_score(*chord_plays, take: tuple | None = None) -> dict:
    tracks = [{"name": "bass line", "sound": "bass.sub", "play": [_chord_clip(("A1",), 1, 33)]},
              {"name": "organ", "sound": "keys.organ", "play": list(chord_plays)}]
    if take:
        tracks.append({"name": "voice", "part": "voice", "play": [{"take": list(take[:2]), "at": take[2]}]})
    return {"style": "club", "bpm": 124, "bars": 32, "key": "A minor", "sections": [], "tracks": tracks}


def test_a_foreign_chord_held_sixteen_bars_is_out_of_key_and_named():
    got = checks.key_reading(_keyed_score(_chord_clip(AM, 1, 9), _chord_clip(EBM, 9, 25), _chord_clip(AM, 25, 33)), _keyed())
    assert not got["ok"] and got["bad"] == [(9, 24, ["organ"])], got
    assert got["share"] < 0.85, got


def test_a_passing_chord_of_two_beats_is_in_key():
    passing = {"notes": [[1, 1, 8, p, 0.8] for p in EBM] + [[1, 9, 8, p, 0.8] for p in AM], "bars": 1, "from": 9, "to": 10}
    got = checks.key_reading(_keyed_score(_chord_clip(AM, 1, 9), passing, _chord_clip(AM, 10, 33)), _keyed())
    assert got["ok"] and not got["bad"], got


def test_one_bar_of_a_chord_the_song_does_not_have_is_named_though_the_whole_passes():
    got = checks.key_reading(_keyed_score(_chord_clip(AM, 1, 9), _chord_clip(EBM, 9, 10), _chord_clip(AM, 10, 33)), _keyed())
    assert not got["ok"] and got["bad"] == [(9, 9, ["organ"])] and got["share"] > 0.9, got


def test_a_chord_the_song_itself_sounds_there_is_no_fault():
    song = _keyed({k: (63, 66, 70) for k in range(5, 13)}, chords=[[1, "Am"], [5, "Ebm"], [13, "Am"]])
    got = checks.key_reading(_keyed_score(_chord_clip(AM, 1, 9), _chord_clip(EBM, 9, 17), _chord_clip(AM, 17, 33), take=(5, 13, 9)), song)
    assert got["ok"] and not got["bad"] and got["share"] == 1.0, got


def test_a_chord_only_the_reading_has_is_a_fault():
    song = _keyed(chords=[[1, "Am"], [5, "Ebm"], [13, "Am"]])                 # the song sounds A minor there
    got = checks.key_reading(_keyed_score(_chord_clip(AM, 1, 9), _chord_clip(EBM, 9, 17), _chord_clip(AM, 17, 33), take=(5, 13, 9)), song)
    assert not got["ok"] and got["bad"] == [(9, 16, ["organ"])], got


def test_a_chord_read_where_the_instruments_are_silent_is_not_the_songs():
    """Store song 66: a chord read from bars with no bass and the instruments 13 dB down was looped under 16 bars."""
    song = _keyed({k: (63, 66, 70) for k in range(5, 13)}, chords=[[1, "Am"], [5, "Ebm"], [13, "Am"]], hushed=range(5, 13))
    got = checks.key_reading(_keyed_score(_chord_clip(AM, 1, 9), _chord_clip(EBM, 9, 17), _chord_clip(AM, 17, 33), take=(5, 13, 9)), song)
    assert not got["ok"] and got["bad"] == [(9, 16, ["organ"])], got


def test_a_note_is_judged_by_the_song_bar_it_sounds_in_not_the_one_it_starts_in():
    """Store song 66's loop starts an eighth before a bar line: a chord struck on the remix's bar sounds in the song's next bar."""
    song = _keyed({4: (63, 66, 70), 5: (63, 66, 70)}, chords=[[1, "Am"], [4, "Ebm"], [6, "Am"]], hushed=(5,))
    score = _keyed_score(_chord_clip(AM, 1, 9), _chord_clip(EBM, 9, 17), _chord_clip(AM, 17, 33))
    score["tracks"].append({"name": "voice", "part": "voice", "play": [{"take": [4.875, 5.875], "at": 9 + k} for k in range(8)]})
    got = checks.key_reading(score, song)
    assert not got["ok"] and got["bad"] == [(9, 16, ["organ"])], got


def test_the_songs_own_chord_stays_its_own_where_a_melody_note_beside_it_is_louder():
    """Store song 99: its Bb7, heard through a sung A, is still its chord."""
    song = _keyed({k: (63, 66, 70) for k in range(5, 13)}, chords=[[1, "Am"], [5, "Ebm"], [13, "Am"]], loud={k: (64,) for k in range(5, 13)})
    got = checks.key_reading(_keyed_score(_chord_clip(AM, 1, 9), _chord_clip(EBM, 9, 17), _chord_clip(AM, 17, 33), take=(5, 13, 9)), song)
    assert got["ok"] and got["share"] == 1.0, got


def test_the_key_is_not_read_for_a_maqam():
    assert checks.key_reading(_keyed_score(_chord_clip(EBM, 1, 33)), _keyed(maqam={"name": "hijaz"})) is None


def test_the_score_alone_and_the_rehearsal_say_when_notes_are_out_of_key():
    score = _keyed_score(_chord_clip(AM, 1, 9), _chord_clip(EBM, 9, 25), _chord_clip(AM, 25, 33))
    got = {x.name: x for x in checks.from_score(score, _keyed())}["notes_in_key"]
    assert got.state == checks.FAULT and got.bar == 9 and "bars 9-24 (organ)" in got.text, got
    assert "notes_in_key" in checks.NAMES and "notes_in_key" in checks.REHEARSAL_ROWS
    assert checks.SOURCES["notes_in_key"][0] != checks.GUESS           # the delivery refuses by it, so the check does too


# ---------------------------------------------------------------- the low end of a dance record


def test_a_dance_style_may_hold_as_much_50_and_63_hz_as_the_released_remixes():
    from djai.lean.producer import engineer, standards

    low, high = standards.third_range()
    floors = {317: -22.8, 400: -21.3, 504: -21.9, 635: -21.1, 800: -24.2, 1008: -24.8, 1270: -24.9, 1600: -26.0, 2016: -26.5,
              3200: -26.3, 4032: -25.6}                  # the releases' 5 % point, where it lies under the edge in use
    at = {round(c): k for k, c in enumerate(passage.CENTRES)}
    assert set(floors) <= set(at)
    for style in ("club", "house", "afro_house", "future_rave", "amapiano", "reggaeton"):
        dance_low, dance_high = standards.third_range(style)
        assert dance_high[:2] == [-4.1, -2.8] and dance_high[2:] == high[2:], style
        assert dance_low == [min(low[k], floors.get(hz, low[k])) for hz, k in at.items()] and dance_low != low, style
    assert standards.third_range("standin") == (low, high)

    thirds = [(a + b) / 2 for a, b in zip(low, high)]
    thirds[1] = -4.0                                               # 63 Hz: a released remix holds it, a pop record does not
    drop = {"name": "drop 1", "lufs": -8.0, "mix": {"thirds_db": thirds, "peak_over_average_db": 10.0, "low_side_db": -20.0, "slope_db_oct": -1.0}}
    assert [f["hz"] for f in standards._tone(drop)] == [63] and standards._tone(drop, "club") == []
    got = {"passages": [{**drop, "kind": "drop"}], "master": {}, "masked_bars": 0}
    tone = "third octaves within 3 dB of the releases' range"
    assert engineer.summary({**got, "style": "club"})["finish_line"][tone] and not engineer.summary(got)["finish_line"][tone]


# ---------------------------------------------------------------- memory (store song 66: 7.5 GB at voice_masked)


def test_the_tracks_over_the_singer_are_summed_one_at_a_time(monkeypatch):
    alive, most, read = [], [0], checks._Remix.audio

    def watched(self, name):
        x = read(self, name)
        alive.append(weakref.ref(x))
        most[0] = max(most[0], sum(r() is not None for r in alive))
        return x
    monkeypatch.setattr(checks._Remix, "audio", watched)
    monkeypatch.setattr(checks, "AUDIO_BYTES", 1)
    score = _score()
    score["tracks"] = [{"name": f"p{i}", "part": "music", "play": [{"take": [1, 2], "at": 1}]} for i in range(20)]
    one = np.ones((RATE, 2), np.float32)
    rendered = SimpleNamespace(rate=RATE, mix=one, tracks={f"p{i}": one * i for i in range(20)}, at=lambda bar: int(round(_bar_s(bar) * RATE)), report={})
    got = checks._over_voice(checks._Remix(rendered, score, MATERIAL))
    assert got.stereo[0, 0] == sum(range(20)) and most[0] <= 3, (most, got.stereo[0, 0])


def test_a_signal_lets_its_spectrum_go_and_the_energy_lines_their_copies():
    score = _score()
    remix = checks._Remix(render(score), score, MATERIAL)
    m = remix.mix.measure(0, 8.0, remix.beat_s)
    assert "spec" not in remix.mix.__dict__ and remix.mix.measure(0, 8.0, remix.beat_s) == m and "spec" not in remix.mix.__dict__
    remix.per_section_beat, remix.pair
    remix.done_with_the_originals()
    assert not {"beat", "beat_original", "original"} & set(remix.__dict__) and "beat" not in remix._groups
    got = checks.check(render(score), score, MATERIAL, only=("energy_hits", "energy_sections", "energy_curve", "tone"))
    assert all(x.state != "fault" or "stopped" not in x.text for x in got), got


def test_a_lead_take_where_the_instruments_stand_alone_is_the_hook():
    material = SimpleNamespace(**{**vars(MATERIAL), "hook_places": lambda use: [(13.0, 17.0, "music")]})
    score = _score()
    _named(score, "voice")["play"] = [{"take": [5, 9], "at": 9}]                   # no sung hook anywhere
    _named(score, "hook")["play"] = []
    score["tracks"].append({"name": "riff", "part": "music", "role": "lead", "play": [{"take": [13, 17], "at": 9}, {"take": [13, 17], "at": 33}]})
    got = lines(score, ("hook",), material=material)["hook"]
    assert got.state == "ok" and got.bar == 9, got
    score["tracks"][-1]["role"] = "song"                                           # under the singer it stays what it was
    assert lines(score, ("hook",), material=material)["hook"].state != "ok"


def _long_mix_in(without: tuple[int, ...]) -> dict:
    """A mix-in of 16 bars with the beat and nobody singing; ``_low_bass`` with its bars 9 to 16 taken as part of it."""
    score = _low_bass(without=without)
    score["sections"] = [{"name": "mix-in", "kind": "intro", "from": 1, "to": 17, "energy": 0.5}, *score["sections"][2:]]
    _named(score, "kick")["play"].append(_play(FOUR, 9, 17))
    voice = _named(score, "voice")
    voice["play"] = [p for p in voice["play"] if p["at"] != 9]
    return score


def test_only_the_first_8_bars_of_a_long_bare_mix_in_may_go_without_bass():
    """As the gate's ``running_bass`` reads it: on store songs 95 and 100 a 16 bar mix-in passed here and failed there."""
    got = lines(_long_mix_in(without=()), ("low_runs",))["low_runs"]
    assert got.state == "ok", got                                              # bars 1 to 8 are bare and may be
    got = lines(_long_mix_in(without=(9,)), ("low_runs",))["low_runs"]
    assert got.state == "fault" and got.bar == 9 and "mix-in" in got.text, got


def test_the_score_alone_says_it_too_past_the_mix_ins_first_8_bars():
    assert _from(_long_mix_in(without=()))["low_runs"].state == "ok"
    got = _from(_long_mix_in(without=(9,)))["low_runs"]
    assert got.state == "fault" and got.bar == 9 and "mix-in" in got.text, got


# ---------------------------------------------------------------- one round must be able to mend everything: every place is named


def test_old_drums_names_every_take_that_is_refused_or_near_it_not_only_the_worst(monkeypatch):
    """The producer's paid run on store song 66: one new place each round, a whole score and ten minutes for each."""
    told = {9.0: ("ok", 0, -40.0), 29.0: ("fault", 5, -2.0), 33.0: ("unsure", 0, -9.0), 41.0: ("fault", 3, -4.0), 45.0: ("unsure", 0, -9.0)}
    score = _score()
    _named(score, "voice")["play"].append({"take": [9, 13], "at": 45})                # the take at bar 33, a second time
    at = iter(p["at"] for t in score["tracks"] for p in t.get("play") or [] if "take" in p)

    def heard(*args, **kw):
        state, over, worst = told[float(next(at))]
        return {"state": state, "read": 30, "over": over, "worst_db": worst, "first_s": None if state == "ok" else 0.1, "at": []}
    monkeypatch.setattr(checks, "old_heard", heard)
    got = lines(score, ("old_drums",))["old_drums"]
    assert got.state == "fault" and got.bar == 29, got
    assert "Others: the take at bar 41 (track 'voice', song bars 13 to 17): 3 old hits from bar 41, refused too; " in got.text, got.text
    assert "the take at bars 33, 45 (track 'voice', song bars 9 to 13): an old hit from bar 33, near it." in got.text, got.text
    assert "song bars 5 to 13" not in got.text, got.text


def test_a_long_list_of_places_is_cut_at_8_and_says_how_many_more():
    said = checks._also([f"bar {k}" for k in range(1, 12)])
    assert said == " Others: " + "; ".join(f"bar {k}" for k in range(1, 9)) + "; and 3 more.", said
    assert checks._also([]) == "" and checks._also(["bar 3"]) == " Others: bar 3."


def test_two_dead_gaps_two_clipped_places_two_clicks_and_two_takes_off_the_grid_are_all_named():
    def gaps(mix):
        out = mix.copy()
        for bar in (12.5, 14.5):
            out[int(_bar_s(bar) * RATE):int(_bar_s(bar + 0.5) * RATE)] = 0
        return out
    got = lines(_score(), ("gaps",), after=gaps)["gaps"]
    assert "bar 14 (" in got.text, got

    def clipped(mix):
        out = mix.copy()
        for bar in (12, 31):
            at = int(_bar_s(bar) * RATE)
            out[at:at + 400] = 1.0
        return out
    got = lines(_score(), ("clipping",), after=clipped)["clipping"]
    assert "All: bars 12, 31." in got.text, got

    def clicks(mix):
        out = mix.copy()
        for bar in (31.3, 43.3):
            at = int(_bar_s(bar) * RATE)
            out[at:at + 40] += np.where(np.arange(40) < 20, 0.7, -0.7)[:, None].astype(np.float32)
        return np.clip(out, -0.9, 0.9)
    got = lines(_score(), ("clicks",), after=clicks)["clicks"]
    assert "All: bars 31, 43." in got.text, got

    score = _score()
    _named(score, "voice")["play"][0]["at"] = 9.03
    _named(score, "voice")["play"][2]["at"] = 33.03
    got = lines(score, ("voice_time",))["voice_time"]
    assert got.state == "fault" and "bar 33 " in got.text, got


def test_every_unsteady_bar_every_weak_drop_and_every_full_break_is_named():
    def pump(mix):
        out = mix.copy()
        for bar in (22, 35):
            out[int(_bar_s(bar) * RATE):int(_bar_s(bar + 1) * RATE)] *= 0.35
        return out
    got = lines(_score(), ("low_steady",), after=pump)["low_steady"]
    assert "All: bars 22, 35." in got.text, got

    score = _score()
    for name in ("kick", "snare", "hats", "bass"):
        t = _named(score, name)
        t["play"] = [p for p in t["play"] if p.get("from") not in (21, 33)]
    got = lines(score, ("drop_strongest",))["drop_strongest"]
    assert "drop 1" in got.text and "drop 2" in got.text, got

    score = _score()
    score["sections"][6]["kind"], score["sections"][6]["name"] = "break", "break 2"
    for name in ("kick", "snare", "hats", "bass"):
        t = _named(score, name)
        full = t["play"][-1 if name != "snare" else 1]
        t["play"] += [{**full, "from": 29, "to": 33}, {**full, "from": 41, "to": 49}]
    got = lines(score, ("breaks_lower",))["breaks_lower"]
    assert "break (bar 29)" in got.text and "break 2, bar 41" in got.text, got


def test_every_long_stretch_without_change_and_every_rushed_take_is_named(monkeypatch):
    score = _score()
    score["tracks"] = [t for t in score["tracks"] if t["name"] in ("kick", "hats")]
    score["fx"] = []
    _named(score, "kick")["play"] = [_play(FOUR, 1, 23), _play("x...............", 23, 49)]
    _named(score, "hats")["play"] = [_play("..x...x...x...x.", 1, 23), _play("x.x.x.x.x.x.x.x.", 23, 49)]
    got = lines(score, ("unchanged",))["unchanged"]
    assert "from bar 23" in got.text and "22 bars from bar 1." in got.text, got

    style = SimpleNamespace(tempo=SimpleNamespace(low=118, high=128, most_stretch=0.08), balance={})
    monkeypatch.setattr(checks, "_style", lambda name, variant=None: style)
    got = lines(_score(), ("tempo",))["tempo"]
    assert "All: bars 9, 29, 33, 41." in got.text, got


def test_the_score_alone_names_every_piece_that_may_carry_old_drums_and_every_lead_off_the_tune(monkeypatch):
    from djai.lean.producer import take_clean

    monkeypatch.setattr(take_clean, "judge", lambda material, part, start, end, **kw: {
        "state": "fault" if (start, end) in ((9, 13), (21, 25)) else "ok", "share": 0.18, "quiet_share": 0.31 if (start, end) in ((9, 13), (21, 25)) else 0.0,
        "under_db": -12.0, "hits_per_bar": 2.0, "flams": 0})
    got = _from(_score())["old_drums"]
    assert "song bars 9 to 13" in got.text and "song bars 21 to 25" in got.text, got
    got = lines(_score(), ("old_drums_quiet",))["old_drums_quiet"]
    assert "song bars 9 to 13" in got.text and "song bars 21 to 25" in got.text, got

    monkeypatch.setitem(LEVELS, "riff", 0.05)
    score = _score()
    wrong = [[bar, step, length, pitch.replace("A", "A#").replace("C", "C#").replace("E", "F").replace("D", "D#").replace("G", "G#"), v]
             for bar, step, length, pitch, v in HOOK]
    for name, a in (("riff", 21), ("stabs", 33)):
        score["tracks"].append({"name": name, "sound": "lead.standin", "why": "carries the song's hook",
                                "play": [{"notes": wrong, "bars": 4, "from": a, "to": a + 8}]})
    monkeypatch.setitem(LEVELS, "stabs", 0.05)
    got = lines(score, ("melody_notes",))["melody_notes"]
    assert "'riff'" in got.text and "'stabs'" in got.text, got


def test_the_bars_where_voice_kick_and_bass_are_covered_are_all_named():
    score = _score()
    _named(score, "bass").pop("duck")
    for play in _named(score, "bass")["play"]:
        play["notes"] = [[k, step, 2, ROOTS[k - 1], 1.0] for k in range(1, 5) for step in (1, 5, 9, 13)]
    got = lines(score, ("kick_bass",), edit=lambda t: t.update(bass=t["bass"] * 2.5))["kick_bass"]
    assert "All: bars 21-28, 33-40." in got.text, got
    got = lines(_score(), ("voice_masked",), edit=lambda t: t.update(chords=t["chords"] * 30))["voice_masked"]
    assert "All: bars " in got.text, got

    def against(tracks):
        tracks["bass"] = tracks["kick"] * -0.8
    got = lines(_score(), ("kick_phase",), edit=against)["kick_phase"]
    assert "All: bars " in got.text, got
    got = lines(_score(), ("flam",), edit=_bleed(1.2, late_s=0.028))["flam"]
    assert "All: bars " in got.text, got


def test_every_take_of_noise_brought_up_is_named():
    noisy = SimpleNamespace(**{**vars(MATERIAL), "take": lambda part, a, b, bpm, stretch=1, pitch=0: (
        _stereo(0.001 * _noise(len(_take(part, a, b, bpm)), 8)) if part == "voice" and a in (13, 21) else _take(part, a, b, bpm, stretch, pitch))})
    score = _score()
    _named(score, "voice")["play"] = [{"take": [5, 13], "at": 9}, {"take": [13, 17], "at": 29}, {"take": [21, 25], "at": 37}]

    def lifted(tracks):
        x = tracks["voice"]
        for bar in (29, 37):
            x[int(_bar_s(bar) * RATE):int(_bar_s(bar + 4) * RATE)] = _stereo(0.2 * _noise(int(_bar_s(bar + 4) * RATE) - int(_bar_s(bar) * RATE), 8))
    got = checks.check(render(score, edit=lifted, material=noisy), score, noisy, only=("voice_present",))[0]
    assert got.bar == 29 and "bar 37 (song bars 21 to 25)" in got.text, got


def test_the_reading_of_old_drums_tells_which_hits_and_third_octaves_for_a_cut():
    """For ``hits_out``: every hit within 3 dB of refusing or over, with where it is and the third octaves something of it is left in."""
    loud = _ladder(-6)
    assert loud["hits"] and {h["s"] for h in loud["hits"]} >= set(loud["at"]), loud
    bands = {round(float(f), 1) for f in checks.HEARD_BANDS}
    for h in loud["hits"]:
        assert h["db"] >= checks.HEARD_REFUSE_DB - 3 and h["hz"] and set(h["hz"]) <= bands, h
    assert _ladder(-45)["hits"] == []
