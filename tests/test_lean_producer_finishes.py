"""The finishes a style lays on a sound that brings no strip of its own (DJAI-694 to 696)."""
import pytest

from djai.lean.producer import devices, styles


@pytest.mark.parametrize("sound, role, element", [
    ("kick.punch", "kick", "kick"), ("clap.tight", "snare", "clap"), ("hat.open", "hats", "hats"), ("perc.doum", "percussion", "hand_percussion"),
    ("bass.festival", "bass", "bass"), ("bass.808", "bass", "808"), ("pad.warm", "chords", "pad"), ("keys.piano", "chords", "keys"),
    ("piano.house", "chords", "keys"), ("stab.saw", "chords", "chords"), ("pluck.festival", "lead", "pluck"),
    ("zither.qanun", "lead", "oriental_lead"), ("synth.pluck_wood", "lead", "oriental_lead"), ("lead.supersaw", "lead", "lead"),
    ("pad.dark", "texture", "pad"),
])
def test_every_sound_is_one_element(sound, role, element):
    assert styles.element_of({"sound": sound}, role) == element


def test_the_song_s_own_parts_are_never_finished_but_the_voice():
    for part, role in (("melody", "lead"), ("music", "song"), ("bass", "bass")):
        assert styles.element_of({"part": part}, role) is None
    assert styles.element_of({"part": "voice"}, "voice") == "voice"


def test_a_doubling_under_a_take_stays_as_dry_as_the_take():
    """A layer that doubles the recording moves with it: no room or throw of its own after the take ends."""
    track = {"sound": "zither.qanun", "play": [{"under": "melody", "song": [3, 5], "from": 1, "to": 5}]}
    assert styles.element_of(track, "lead") is None


def test_a_style_takes_the_finishes_it_lists_and_no_other(monkeypatch, tmp_path):
    table = tmp_path / "finishes.toml"
    table.write_text('[club]\nelements = ["lead", "clap"]\n[club.side_db]\nlead = -4\n', encoding="utf-8")
    monkeypatch.setattr(styles, "FINISHES", table)
    chain = styles.finish_for("club", {"sound": "lead.supersaw"}, "lead", 126)
    assert chain and [d["kind"] for d in chain] == [d["kind"] for d in devices.finish("lead", 126)]
    wide = next(d for d in devices.finish("lead", 126) if d["kind"] == "widen")
    assert next(d for d in chain if d["kind"] == "widen")["side_db"] == wide["side_db"] - 4      # the style's own amount
    assert styles.finish_for("club", {"sound": "hat.open"}, "hats", 126) is None
    assert styles.finish_for("house", {"sound": "lead.supersaw"}, "lead", 126) is None
    assert styles.finish_for(None, {"sound": "lead.supersaw"}, "lead", 126) is None


def test_every_finish_a_style_names_can_be_built():
    import tomllib

    data = tomllib.loads(styles.FINISHES.read_text(encoding="utf-8"))
    for name, row in data.items():
        assert name in styles.names() and set(row["elements"]) <= set(devices.ELEMENTS)
        assert set(row.get("side_db", {})) <= set(row["elements"])
        for element in row["elements"]:
            assert devices.problems(devices.finish(element, 124)) == []
