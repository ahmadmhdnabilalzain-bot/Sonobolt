"""The parts of the producer together: one registry from every sound file, the example scores against it, the data files in
the package, and what is said when recordings are missing."""
import dataclasses
import importlib
import pkgutil
import sys
import tomllib
import types
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf
import test_lean_producer_render as rendered

from djai.lean import producer
from djai.lean.producer import __main__ as command
from djai.lean.producer import agent, checks, examples, material, packs, score, sound_registry, sounds_keys, voice
from djai.lean.producer import render as renderer
from djai.lean.producer.render import Cache

HERE = Path(producer.__file__).parent
ROOT = HERE.parents[3]
FETCH = "python -m djai.lean.producer.packs fetch"


def test_every_sound_file_loads_and_no_name_is_taken_twice():
    files = {m.name for m in pkgutil.iter_modules([str(HERE)]) if m.name.startswith("sounds_")}
    assert {"sounds_bass", "sounds_drums", "sounds_hits", "sounds_instruments", "sounds_synth", "sounds_racks"} <= files
    every = sound_registry.sounds()                                   # raises if one of them does not load, or a name is taken
    for name in files:
        assert f"djai.lean.producer.{name}" in sys.modules, name
    assert all(name == sound.name for name, sound in every.items())


def test_a_sound_file_that_does_not_load_is_said_by_name_every_time_and_never_half_a_registry(monkeypatch, tmp_path):
    sound_registry.sounds()                                           # the real files are in before the broken one appears
    broken = tmp_path / "sounds_zz_broken.py"
    early = ("from djai.lean.producer.sound_registry import Sound, register\n"
             "register(Sound('zz.early', 'drum', 'kick', 'stand-in', lambda *a: None, 'own synth'))\n")
    broken.write_text(early + "raise KeyError('no such table')\n")
    monkeypatch.setattr(producer, "__path__", [*producer.__path__, str(tmp_path)])
    monkeypatch.setattr(sound_registry, "_SOUNDS", dict(sound_registry._SOUNDS))
    monkeypatch.setattr(sound_registry, "_found", False)
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    importlib.invalidate_caches()
    for _ in range(2):
        with pytest.raises(RuntimeError, match="sounds_zz_broken.*no such table"):
            sound_registry.sounds()
    broken.write_text(early)                                          # mended: the next call has all of it
    importlib.invalidate_caches()
    try:
        assert "zz.early" in sound_registry.sounds()
    finally:
        sys.modules.pop("djai.lean.producer.sounds_zz_broken", None)


@pytest.fixture
def all_here(monkeypatch):
    """The real registry, as on a machine that has fetched every pack: names, kinds, ranges and parameters are the real ones."""
    every = {name: dataclasses.replace(sound, ready=lambda: True) for name, sound in sound_registry.sounds().items()}
    monkeypatch.setattr(sound_registry, "sounds", lambda: every)
    return every


@pytest.mark.parametrize("name", ["afro_house", "amapiano", "club", "house", "reggaeton"])
def test_an_example_score_can_be_played_with_the_real_sounds(name, all_here):
    assert score.check(examples.example(name)) == []


def test_a_sound_without_its_recordings_is_refused_in_plain_words(monkeypatch):
    sound = sound_registry.Sound("hit.test", "drum", "kick", "stand-in", lambda *a: None, "CC0-1.0", ready=lambda: False)
    monkeypatch.setattr(sound_registry, "sounds", lambda: {"hit.test": sound})
    the = {"bpm": 120, "bars": 16, "sections": [{"name": "a", "kind": "drop", "from": 1, "to": 17, "energy": 1}],
           "tracks": [{"name": "kick", "sound": "hit.test", "play": [{"pattern": "x...x...x...x...", "from": 1, "to": 17}]}]}
    assert score.check(the) == [f"track 'kick': there is no sound 'hit.test' on this machine, its recordings are missing: {FETCH}"]


def test_the_command_says_which_packs_are_not_here(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv(packs.ENV, str(tmp_path))
    command._say_what_is_missing()
    said = capsys.readouterr().err
    assert f"{len(packs.packs())} of {len(packs.packs())} packs" in said and FETCH in said and "hits-vcsl" in said


def test_every_data_file_of_the_producer_goes_into_the_package():
    patterns = tomllib.loads((ROOT / "pyproject.toml").read_text())["tool"]["setuptools"]["package-data"]["djai"]
    shipped = {path for pattern in patterns for path in (ROOT / "src" / "djai").glob(pattern)}
    data = {p for p in HERE.rglob("*") if p.is_file() and p.suffix != ".py" and "__pycache__" not in p.parts}
    assert data and not data - shipped, sorted(str(p.relative_to(HERE)) for p in data - shipped)


# ---- what one builder's part hands to another's -----------------------------------------------------------------------
@pytest.fixture
def studio(monkeypatch):
    """The renderer's stand-in sounds and no usual strips or master, so that only what is asked for is looked at."""
    sound_registry.sounds()
    for sound in rendered.SOUNDS:
        monkeypatch.setitem(sound_registry._SOUNDS, sound.name, sound)
    rendered.bare(monkeypatch)


class Singer(rendered.Song):
    song, parts = object(), ("voice", "melody", "music", "drums")

    def __init__(self):
        self.asked = []

    def take(self, part, a, b, bpm, stretch=1, pitch=0, **how):
        self.asked.append((part, how))
        return super().take(part, a, b, bpm, stretch, pitch)


def test_a_take_says_how_its_phrases_are_fitted_to_the_material_and_to_the_remarks(studio, monkeypatch):
    told = []
    monkeypatch.setattr(voice, "remarks", lambda song, part, a, b, bpm, stretch=1, pitch=0, **how: told.append(how) or [])
    the = rendered.score()
    rendered.track(the, "voice")["play"] = [{"take": [1, 3], "at": 5, "fit": "lines"}, {"take": [3, 5], "at": 9}]
    singer = Singer()
    renderer.render(the, singer, cache=Cache())
    assert [how for _, how in singer.asked] == [{"fit": "lines"}, {}] == told
    rendered.track(the, "voice")["play"][0]["fit"] = "tight"
    assert any("fit is auto, whole, phrases or lines" in line for line in score.check(the, singer.facts()))


def test_material_hands_the_fit_to_the_voice(monkeypatch):
    asked = []
    monkeypatch.setattr(voice, "take", lambda song, part, a, b, bpm, **how: asked.append(how))
    song = types.SimpleNamespace(parts=["voice"], song=types.SimpleNamespace(no="1"))
    material.Material.take(song, "voice", 1, 3, 124.0, fit="phrases")
    material.Material.take(song, "voice", 1, 3, 124.0)
    assert [how["fit"] for how in asked] == ["phrases", "auto"]


def test_a_take_of_the_songs_own_instrument_can_lead_a_drop(studio):
    the = rendered.score()
    the["tracks"].append({"name": "lead", "part": "melody", "role": "lead", "strip": [{"kind": "eq"}],
                          "duck": {"by": "kick", "depth_db": 6, "beats": 0.5}, "play": [{"take": [1, 5], "at": 9}]})
    singer = Singer()
    assert score.check(the, singer.facts()) == []
    made = renderer.render(the, singer, cache=Cache())
    assert ("melody", {}) in singer.asked and np.abs(made.tracks["lead"]).max() > 0.01


def test_the_producer_can_ask_for_a_drum_by_what_it_must_do():
    assert "drum" in agent.TOOLS
    said = agent.TOOLS["drum"](None, like="hit.kick_house", n=2)
    assert "no sound" not in said and "hit." in said
    assert "- drum:" in agent.tools_manual()


@pytest.mark.parametrize("hook_part, counted", [("voice", {"singer", "band", "tune"}), ("melody", {"band", "tune"})])
def test_the_hook_check_counts_takes_of_the_line_the_hook_is(hook_part, counted):
    """The hook is the sung line, or the instrument's figure when that is sure: a take counts only of the one it is."""
    hook = types.SimpleNamespace(bars=2, where=[9], from_=9, part=hook_part)
    take = {"take": [9, 11], "at": 17}
    the = {"tracks": [{"name": "singer", "part": "voice", "play": [take]}, {"name": "band", "part": "melody", "play": [take]},
                      {"name": "tune", "sound": "x", "play": [{"tune": "hook", "from": 33, "to": 41}]}]}
    remix = types.SimpleNamespace(material=types.SimpleNamespace(tunes={"hook": hook}), score=the)
    assert {name for _, _, name in checks._hook_places(remix)} == counted


def test_a_sound_read_from_one_folder_is_not_served_for_another(monkeypatch, tmp_path):
    """The piano's release and pedal noises are kept after reading: by the file, not by its name alone."""
    pack = next(p for p in packs.packs().values() if "pedal/down.flac" in p.files)
    for folder, level in (("one", 0.5), ("two", 0.125)):
        path = tmp_path / folder / pack.name / "pedal" / "down.flac"
        path.parent.mkdir(parents=True)
        sf.write(path, np.full((64, 2), level, np.float32), 44100)
    heard = []
    for folder in ("one", "two"):
        monkeypatch.setenv(packs.ENV, str(tmp_path / folder))
        heard.append(float(sounds_keys._noise(pack.name, "pedal/down.flac")[0].max()))
    assert heard == pytest.approx([0.5, 0.125], abs=1e-3)
