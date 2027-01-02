"""Every sound a style names is a sound the studio has (DJAI-683): a score written from a style must not have to guess.

Styles still naming a bare family ("kick", "pad") are listed with those names until their builders put real ones; a name that
is not on the list fails, and a listed one that has since been put right does not."""
import json
import tomllib
from pathlib import Path

import pytest

from djai.lean.producer import sound_registry, styles

FAMILIES_LEFT = {"afro_house": {"kick", "clap", "hat", "shaker", "perc", "bass", "pad", "pluck", "lead"},
                 "amapiano": {"kick", "clap", "perc", "shaker", "hat", "keys", "pluck", "lead"},
                 "reggaeton": {"kick", "snare", "clap", "hat", "perc", "bass", "pluck", "lead", "keys"}}
EXAMPLES = Path(styles.__file__).parent / "examples"


def named(x) -> set[str]:
    """Every "sound" and every name of a "sounds" list anywhere in a style file or a score."""
    if isinstance(x, dict):
        here = {x["sound"]} if isinstance(x.get("sound"), str) else set()
        here |= set(x["sounds"]) if isinstance(x.get("sounds"), list) else set()
        return here.union(*(named(v) for v in x.values()))
    return set().union(*(named(v) for v in x)) if isinstance(x, list) else set()


@pytest.mark.parametrize("style", styles.names())
def test_every_sound_a_style_names_exists(style):
    data = tomllib.loads((styles.FOLDER / f"{style}.toml").read_text(encoding="utf-8"))
    assert named(data) - set(sound_registry.sounds()) - FAMILIES_LEFT.get(style, set()) == set()


@pytest.mark.parametrize("path", sorted(EXAMPLES.glob("*.json")), ids=lambda p: p.stem)
def test_every_sound_an_example_names_exists(path):
    score = json.loads(path.read_text(encoding="utf-8"))
    chopped = {f"chop.{name}" for name in score.get("chops") or {}}
    assert named(score) - set(sound_registry.sounds()) - chopped == set()
