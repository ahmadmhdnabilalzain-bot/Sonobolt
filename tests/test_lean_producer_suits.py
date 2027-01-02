"""Which styles suit a song, and which variant of one (DJAI-683): our judgement, as rules, on made facts at the edges."""
import shutil
from types import SimpleNamespace

import pytest

from djai.lean.producer import style_rules, styles


def names(found):
    return [x["name"] for x in found["suits"]]


def test_three_styles_in_order_each_with_variant_tempo_and_reason_and_one_that_does_not_suit():
    found = styles.suits({"bpm": 126, "maqam": True, "sung_share": 0.6, "energy": 0.8}, mood="party, festival")
    assert len(found["suits"]) == 3 and len(set(names(found))) == 3
    assert [x["score"] for x in found["suits"]] == sorted((x["score"] for x in found["suits"]), reverse=True)
    for x in found["suits"]:
        style = styles.style(x["name"], x["variant"] or None)
        assert style.tempo.low <= x["bpm"] <= style.tempo.high and x["reason"] and "\n" not in x["reason"]
    assert found["not"]["name"] not in names(found) and "BPM" in found["not"]["reason"]
    assert "judgement" in found["note"]


@pytest.mark.parametrize("facts, mood, first", [
    ({"bpm": 127, "sung_share": 0.6, "energy": 0.85, "maqam": True}, "party, festival, anthem", "club"),
    ({"bpm": 118, "sung_share": 0.3, "energy": 0.4, "hand_drums": True, "maqam": True}, "deep, desert, hypnotic", "afro_house"),
    ({"bpm": 112, "sung_share": 0.5, "energy": 0.3, "swing": 0.2}, "laid-back, chill", "amapiano"),
    ({"bpm": 95, "sung_share": 0.7, "energy": 0.6}, "flirty, latin", "reggaeton"),
])
def test_made_songs_at_the_edges(facts, mood, first):
    assert names(styles.suits(facts, mood=mood))[0] == first, styles.suits(facts, mood=mood)


@pytest.mark.parametrize("bpm", [60, 75, 140, 175, 200])
def test_any_tempo_gets_an_answer_and_the_stretch_is_said(bpm):
    found = styles.suits({"bpm": bpm})
    assert len(found["suits"]) == 3
    for x in found["suits"]:
        assert "%" in x["reason"]


def test_the_voice_s_stretch_is_the_remix_tempo_against_the_song_s():
    club = next(x for x in styles.suits({"bpm": 124}, mood="party")["suits"] if x["name"] == "club")
    assert club["stretch"] == pytest.approx(club["bpm"] / 124 - 1, abs=1e-3)


def test_between_two_that_fit_alike_the_one_the_song_sits_deeper_inside_comes_first():
    busy = names(styles.suits({"bpm": 125, "energy": 0.87, "sung_share": 0.76}))        # store 66 as read
    assert busy[0] == "club" and busy.index("house") == 1, busy


def test_a_hard_niche_sound_comes_first_only_when_the_wish_says_so():
    facts = {"bpm": 126, "sung_share": 0.6, "energy": 0.85}
    assert names(styles.suits(facts))[0] != "future_rave"
    assert names(styles.suits(facts, mood="dark, hard"))[0] == "future_rave"


def test_every_style_says_what_it_likes():
    """A style the picker knows nothing of would have nothing against it and come first for any song."""
    for name in styles.names():
        likes = styles._likes(styles.style(name), name)
        assert {"sung_share", "energy", "hand_drums", "moods", "against"} <= set(likes), name


def test_the_tool_says_it_is_a_judgement_and_how_to_choose_otherwise():
    text = styles.tool({"bpm": 126}, mood="party")
    assert "judgement" in text and "\"why\"" in text and "Does not suit:" in text and "1. " in text and "3. " in text


def test_a_song_as_the_material_reads_it_is_read():
    from types import SimpleNamespace

    song = SimpleNamespace(bpm=124.0, bars=100, phrases=[[10, 40], [50, 80]], mode={"kind": "major or minor"},
                           maqam={"name": "bayati"}, words=[], song=None, parts=["voice", "drums"])
    facts = styles.song_facts(song)
    assert facts["sung_share"] == 0.6 and facts["maqam"] is True and facts["bpm"] == 124.0 and facts["energy"] is None


# ---------------------------------------------------------------- the variant
WHEN = """
[variants.soft]
when = {maqam = true, sung_share = [0.5, 1.0]}
[variants.hard]
when = {hand_drums = true, tempo = [124, 132]}
"""
EXTRA = """
[[drums]]
role = "kick"
name = "{v}"
sound = "kick.punch"
want = "x"
energy = [0.4, 1.0]
pattern = "X...X...X...X..."
variant = "{v}"
"""


def test_a_variant_is_proposed_from_what_the_style_says_it_wants(monkeypatch, tmp_path):
    written = (styles.FOLDER / "club.toml").read_text(encoding="utf-8") + EXTRA.format(v="soft") + EXTRA.format(v="hard") + WHEN
    (tmp_path / "club.toml").write_text(written, encoding="utf-8")
    monkeypatch.setattr(styles, "FOLDER", tmp_path)
    assert styles.problems("club") == []
    first, second = styles.propose_variant("club", {"bpm": 126, "maqam": True, "sung_share": 0.8, "hand_drums": False})
    assert first[0] == "soft" and second[0] == "hard" and "maqam" in first[1]
    assert styles.propose_variant("club", {"bpm": 128, "hand_drums": True, "maqam": False})[0][0] == "hard"


def test_sung_share_and_tempo_refuse_a_kind_whose_maqam_matches():
    """An Arabic song, fast and hardly sung, does not get the long sung kind just because it is Arabic."""
    arabic = {"bpm": 128, "maqam": True, "sung_share": 0.2, "hand_drums": None}
    assert "arabic" not in [v for v, _ in styles.propose_variant("afro_house", arabic)]
    sung = {**arabic, "bpm": 112, "sung_share": 0.7}
    assert styles.propose_variant("afro_house", sung)[0][0] == "arabic"


def test_a_kind_alone_is_refused_too(monkeypatch, tmp_path):
    written = (styles.FOLDER / "club.toml").read_text(encoding="utf-8") + EXTRA.format(v="soft") + \
        "[variants.soft]\nwhen = {maqam = true, sung_share = [0.5, 1.0]}\n"
    (tmp_path / "club.toml").write_text(written, encoding="utf-8")
    monkeypatch.setattr(styles, "FOLDER", tmp_path)
    assert styles.propose_variant("club", {"bpm": 128, "maqam": True, "sung_share": 0.2}) == [("", "none of its kinds asks for this song")]
    assert styles.propose_variant("club", {"bpm": 128, "maqam": True, "sung_share": 0.8})[0][0] == "soft"


def test_hand_drums_are_what_the_rhythm_chooser_finds():
    from types import SimpleNamespace

    def chooser(found, new=True):
        made = SimpleNamespace(read_beat=lambda x, rate, bpm: "beat", propose=lambda beat, bpm, count=3: found)
        if new:
            made.why_none = lambda beat: "nothing fits"
        return made

    assert styles._hand_drums(chooser([{"name": "khaliji"}]), None, 44100, 124) is True
    assert styles._hand_drums(chooser([]), None, 44100, 124) is False
    assert styles._hand_drums(chooser([{"name": "adani"}], new=False), None, 44100, 124) is None      # the older chooser always names one


def test_each_suggestion_names_a_form():
    from djai.lean.producer import forms

    found = styles.suits({"bpm": 126}, mood="party")
    assert all(x["form"] in forms.names() for x in found["suits"])
    club = next(x for x in found["suits"] if x["name"] == "club")
    assert club["form"] == styles.style("club").forms[0]
    assert "form \"" in styles.tool({"bpm": 126})


def test_a_style_with_no_kinds_says_so():
    assert styles.propose_variant("club", {"bpm": 126}) == [("", "the style has one kind")]


def test_a_wrong_when_is_caught(monkeypatch, tmp_path):
    written = (styles.FOLDER / "club.toml").read_text(encoding="utf-8") + EXTRA.format(v="soft") + '[variants.soft]\nwhen = {mood = "x"}\n'
    shutil.rmtree(tmp_path, ignore_errors=True)
    tmp_path.mkdir()
    (tmp_path / "club.toml").write_text(written, encoding="utf-8")
    monkeypatch.setattr(styles, "FOLDER", tmp_path)
    assert any("when" in p for p in styles.problems("club"))


# ---------------------------------------------------------------- choosing otherwise
def test_another_style_needs_a_reason(monkeypatch):
    monkeypatch.setattr(styles, "suits", lambda material, **_: {"suits": [{"name": n} for n in ("house", "club", "amapiano")]})
    score = {"style": "reggaeton", "bpm": 95, "bars": 16, "tracks": [], "sections": []}
    nothing = SimpleNamespace(tunes={}, parts=[], bars=16, chords=[])        # a style's own rules may read the song

    def about_the_style(**change) -> list[str]:
        return [f for f in style_rules.faults({**score, **change}, nothing) if "suit this song" in f]

    got = about_the_style()
    assert len(got) == 1 and "reggaeton" in got[0] and "house, club, amapiano" in got[0] and "\"why\"" in got[0]
    assert about_the_style(why="the customer asked for reggaeton") == [] and about_the_style(style="house") == []
