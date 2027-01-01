"""The producer's knowledge in the pool (DJAI-683): the DJ is given none of it, its styles are known, and every device, duck
and sound its studio-craft entries name can be played. Limit: names and ranges are checked, not whether the advice is good."""
from __future__ import annotations

import re
import shutil

import pytest

from djai.lean import knowledge as kn
from djai.lean.producer import score

CRAFT = [e for e in kn.pool() if e.topic == "production"]
PRODUCERS = ("production", "remix")                # the topics and the examples that came with the producer


def _snippets():
    """Every ``{name: value, ...}`` an entry writes, as (entry id, dict)."""
    for e in CRAFT:
        for text in re.findall(r"\{[a-z_]+: [^{}]*\}", e.do):
            pairs = re.split(r",\s*(?=[a-z_]+: )", text[1:-1])
            yield e.id, {key: _value(value) for key, value in (p.split(": ", 1) for p in pairs)}


def _value(text: str):
    if text.startswith("["):
        return [_value(part) for part in re.findall(r"\[[^\[\]]*\]|[^,\[\]\s]+", text[1:-1])]
    if text in ("true", "false"):
        return text == "true"
    try:
        return float(text)
    except ValueError:
        return text


@pytest.mark.parametrize("competition", [False, True])
def test_the_dj_is_given_the_same_text_with_and_without_the_producers_topics(competition, tmp_path, monkeypatch):
    pytest.importorskip("scipy")
    pytest.importorskip("pyloudnorm")
    from djai.lean.booth import dj

    assert {e.topic for e in kn.pool() if set(e.stages) == {kn.PRODUCER}} == set(PRODUCERS)
    with_them = dj.whole_pool(competition)
    topics = shutil.copytree(kn.FOLDER, tmp_path / "topics")
    examples = shutil.copytree(kn.EXAMPLES, tmp_path / "examples")
    for name in PRODUCERS:
        (topics / f"{name}.toml").unlink()
    (examples / f"{kn.PRODUCER}.toml").unlink()
    monkeypatch.setattr(kn, "FOLDER", topics)
    monkeypatch.setattr(kn, "EXAMPLES", examples)
    kn.pool.cache_clear()
    kn._examples.cache_clear()
    try:
        assert dj.whole_pool(competition) == with_them
    finally:
        monkeypatch.undo()
        kn.pool.cache_clear()
        kn._examples.cache_clear()


def test_only_what_bears_on_a_remix_alone_is_kept_from_the_dj():
    kept = {e.id for e in kn.pool()} - {e.id for e in kn.dj_pool()}
    assert kept == {e.id for e in kn.pool() if e.stages == (kn.PRODUCER,)} and {e.id for e in CRAFT} <= kept
    assert kn.catalogue(*kn.DJ_STAGES).splitlines() == [x for x in kn.catalogue().splitlines()
                                                        if x.split("]")[0][1:] not in kept]
    assert kn.PRODUCER not in kn.DJ_STAGES + kn.DJ_STEPS


def test_the_producers_two_styles_are_known_and_afro_house_is_house():
    def ids(style):
        return {e.id for e in kn.look_up("remix", limit=999, styles=style)}

    assert ids("club") and "production.afro-house-percussion" in ids("afro house")
    assert "production.bass-off-the-kick" in ids("afro house")                  # what holds for house
    assert "production.afro-house-percussion" not in ids("house") | ids("club")


def test_every_duck_an_entry_writes_can_be_played():
    ducks = [(name, item) for name, item in _snippets() if "by" in item]
    assert len(ducks) >= 3
    for name, duck in ducks:
        tracks = [{"name": "kick", "part": "drums"}, {"name": "x", "part": "bass", "duck": {**duck, "by": "kick"}}]
        made = {"bpm": 124, "bars": 16, "sections": [{"name": "a", "kind": "drop", "from": 1, "to": 17, "energy": 1}],
                "tracks": tracks}
        assert score.check(made) == [], name


def test_every_device_an_entry_writes_exists_with_those_settings():
    devices = pytest.importorskip("djai.lean.producer.devices")
    found = [(name, item) for name, item in _snippets() if "kind" in item]
    assert len(found) >= 25
    for name, item in found:
        settings = {k: v for k, v in item.items() if k != "kind"}
        try:
            devices.strip(item["kind"], **settings)
        except ValueError as exc:
            pytest.fail(f"{name}: {exc}")


def test_every_drum_sound_and_value_an_entry_names_is_there():
    pytest.importorskip("djai.lean.producer.sounds_drums")
    from djai.lean.producer import sound_registry

    known = sound_registry.sounds()
    named = {n for e in CRAFT for n in re.findall(r"\b(?:kick|clap|snare|hat|shaker|perc|ride)\.[a-z_]+", e.do)}
    assert named and not named - set(known)
    assert {"tune", "length", "click", "drive"} <= set(known["kick.punch"].params)
    assert (known["kick.punch"].params["tune"].low, known["kick.punch"].params["tune"].high) == (30, 90)


def test_an_entry_says_each_thing_once():
    """The producer reads and pays for every character."""
    for e in CRAFT:
        for text in (e.when, e.unless, e.do, e.because, e.listen_for, e.own):
            said = re.split(r"(?<=\.)\s+(?=[A-Z])", text)
            assert len(said) == len(set(said)) and text.count("In numbers:") <= 1, e.id
