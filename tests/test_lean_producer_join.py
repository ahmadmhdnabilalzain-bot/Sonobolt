"""The parts of the producer together: one registry from every sound file, the example scores against it, the data files in
the package, and what is said when recordings are missing."""
import dataclasses
import importlib
import pkgutil
import sys
import tomllib
from pathlib import Path

import pytest

from djai.lean import producer
from djai.lean.producer import __main__ as command
from djai.lean.producer import examples, packs, score, sound_registry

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
