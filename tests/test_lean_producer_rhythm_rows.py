"""A rhythm row ({"name", "rhythm", "play"}, no "sound") can stand in any style's score: the style's rules read it, and it
is written out as stroke tracks that the rules read too. Every rhythm of the book, in every style."""
import pytest

from djai.lean.producer import rhythm_choice, rhythms, style_rules, styles
from test_lean_producer_draft import drafted, song

STYLES = sorted(p.stem for p in styles.FOLDER.glob("*.toml"))


@pytest.mark.parametrize("style", STYLES)
def test_every_rhythm_row_is_read_by_the_style_s_rules(style):
    score = {**drafted(style)["score"], "why": "asked"}
    for name in rhythms.RHYTHMS:
        row = {"name": f"{name} layer", "rhythm": name, "play": [{"from": 1, "to": score["bars"] + 1}]}   # every section hears it
        with_row = {**score, "tracks": [*score["tracks"], row]}
        assert isinstance(style_rules.faults(with_row, song()), list), name
        played = rhythm_choice.written_out(with_row)
        assert any(t["name"].startswith(f"{name} layer ") for t in played["tracks"]), name
        assert isinstance(style_rules.faults(played, song()), list), name
