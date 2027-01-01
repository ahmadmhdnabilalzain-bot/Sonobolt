"""The two worked build-ups: they can be played, their build is 8 bars, and the producer can ask for them."""
import pytest

from djai.lean.producer import agent, buildups, examples, score

STYLES = ("afro_house", "club")


def test_there_are_two():
    assert tuple(sorted(buildups.BUILDUPS)) == STYLES
    with pytest.raises(ValueError, match="club"):
        buildups.example("techno")


@pytest.mark.parametrize("style", STYLES)
def test_it_can_be_played(style):
    made = buildups.example(style)
    assert score.check(made, examples.SONG) == []
    assert made["style"] == style and made["bars"] == 16
    assert [(s["kind"], s["from"], s["to"]) for s in made["sections"]] == [("build", 1, 9), ("drop", 9, 17)]
    assert made == buildups.example(style) and made is not buildups.example(style)


@pytest.mark.parametrize("style", STYLES)
def test_it_shows_a_value_move_and_says_why(style):
    made = buildups.example(style)
    moved = [(t, k) for t in made["tracks"] for k in t.get("moves", {}) if k.startswith("values.")]
    assert len(moved) == 1
    track, _ = moved[0]
    assert "level" in track["moves"]                       # an opening filter gets brighter, not louder
    assert all(t.get("why") for t in made["tracks"])
    assert not any(t["name"].startswith("bass") and p.get("from", 9) < 9 for t in made["tracks"] for p in t["play"])     # no bass in the build


def test_the_afro_house_build_has_no_snare_roll():
    made = buildups.example("afro_house")
    assert not any(t.get("sound", "").startswith("snare.") and t.get("role") != "percussion" and "roll" in t["name"] for t in made["tracks"])
    assert not any("hits" in p for t in made["tracks"] for p in t["play"])


def test_the_producer_can_ask_for_one_by_the_tool():
    for style in STYLES:
        said = agent.look(None, [{"tool": "worked_buildup", "args": {"style": style}}])
        assert "values.bright" in said and '"why"' in said and "TOOL worked_buildup" in said and "cut off" not in said
