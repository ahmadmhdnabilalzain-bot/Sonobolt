"""Which styles suit a song, and which variant of one (DJAI-683): our judgement, as rules, on made facts at the edges."""
import shutil
import time
from types import SimpleNamespace

import numpy as np
import pytest

from djai.lean.producer import forms, style_rules, styles
from test_lean_producer_forms import kind_of_song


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
    assert "judgement" in text and "\"why\"" in text and "Does not suit:" in text and "\n1" in text and text.count(", form \"") == 3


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


# ---------------------------------------------------------------- Arabic: by what is known of the song, maqam or not
ALIF, LAM = "\u0627", "\u0644"                    # two letters of the Arabic script: no word of a song is written here


def timed(*words):
    return [{"start": k, "end": k + 0.5, "word": w} for k, w in enumerate(words)]


@pytest.mark.parametrize("facts, why", [
    ({"words": timed(ALIF + LAM, LAM + ALIF), "bars": 100}, "its words are in Arabic"),
    ({"family": "Arabic pop"}, "the ears hear Arabic pop"),
    ({"region": "the Gulf"}, "the ears hear the Gulf"),
    ({"rhythm": "khaleeji"}, "its drums play a khaleeji rhythm"),
    ({"maqam": True}, "it is in a maqam"),
])
def test_arabic_is_told_from_the_words_the_ears_the_drums_or_a_maqam(facts, why):
    assert styles.song_facts({"bpm": 112, **facts})["arabic"] == why


@pytest.mark.parametrize("facts", [
    {"words": timed("one", "two"), "bars": 100}, {"family": "Latin pop", "region": "the Caribbean"}, {"rhythm": "desi"},
    {"words": timed("\u0679" + ALIF), "bars": 100},                 # a letter of Urdu's own: South Asian, not Arabic
    {},
])
def test_a_song_of_which_nothing_says_arabic_is_not_called_it(facts):
    assert styles.song_facts({"bpm": 112, **facts})["arabic"] == ""


def test_an_arabic_song_in_no_maqam_gets_the_arabic_kind_and_says_how_it_is_known():
    sung = {"bpm": 112, "sung_share": 0.7, "words": timed(ALIF + LAM), "bars": 100}
    first, why = styles.propose_variant("afro_house", styles.song_facts(sung))[0]
    assert first == "arabic" and "its words are in Arabic" in why
    assert styles.propose_variant("afro_house", styles.song_facts({**sung, "words": timed("one")}))[0][0] == "vocal"


def test_hand_drums_the_song_does_not_ask_for_are_offered_as_taste(monkeypatch):
    sung = {"bpm": 112, "sung_share": 0.7, "energy": 0.4, "words": timed(ALIF + LAM), "bars": 100, "hand_drums": False}
    got = next(x for x in styles.suits(sung, mood="deep, desert, hypnotic")["suits"] if x["name"] == "afro_house")
    assert got["variant"] == "arabic" and "your taste" in got["reason"]
    asked = next(x for x in styles.suits({**sung, "hand_drums": True}, mood="deep, desert, hypnotic")["suits"] if x["name"] == "afro_house")
    assert "your taste" not in asked["reason"]


def test_hand_drums_are_what_the_rhythm_chooser_finds():
    from types import SimpleNamespace

    def chooser(found, new=True):
        made = SimpleNamespace(read_beat=lambda x, rate, bpm: "beat", propose=lambda beat, bpm, count=3: found)
        if new:
            made.why_none = lambda beat: "nothing fits"
        return made

    assert styles._hand_drums(chooser([{"name": "khaliji", "family": "khaleeji"}]), None, 44100, 124) == (True, "khaleeji")
    assert styles._hand_drums(chooser([]), None, 44100, 124) == (False, "")
    assert styles._hand_drums(chooser([{"name": "adani"}], new=False), None, 44100, 124) == (None, "")  # the older chooser always names one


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


# ---------------------------------------------------------------- a close call is a tie
def test_styles_that_fit_as_well_as_each_other_share_their_place_and_are_called_tied():
    """Store song 99 as read: house and club both fit; an order between them would mean nothing."""
    facts = {"bpm": 124, "sung_share": 0.81, "energy": 0.38}
    found = styles.suits(facts)["suits"]
    assert found[0]["score"] - found[1]["score"] <= styles.TIE and [x["place"] for x in found[:2]] == [1, 1]
    assert all((a["place"] == b["place"]) == (b["score"] >= next(x["score"] for x in found if x["place"] == a["place"]) - styles.TIE)
               for a, b in zip(found, found[1:]))
    text = styles.tool(facts)
    assert text.count("1 (tied). ") >= 2 and "the order between them means nothing" in text


def test_a_clear_first_is_not_called_tied():
    text = styles.tool({"bpm": 95, "sung_share": 0.7, "energy": 0.6}, mood="flirty, latin")
    assert "\n1. reggaeton" in text and "\n2" in text


def test_the_styles_that_suit_are_named_without_planning_a_form(monkeypatch):
    """One call took over 7 minutes on song 99: it planned every form of three styles to name the three that suit."""
    def never(*a, **k):
        raise AssertionError("suits planned a form")

    monkeypatch.setattr(forms, "plan", never)
    monkeypatch.setattr(forms, "_lay", never)
    material = kind_of_song("long tune")
    began = time.monotonic()
    found = styles.suits(material)
    assert time.monotonic() - began < 1.0 and len(found["suits"]) == 3
    assert all(x["form"] == styles.form_order(material, x["name"], x["bpm"])[0] for x in found["suits"])


def test_the_drums_are_read_for_the_card_at_a_quarter_of_the_rate(monkeypatch):
    """The two bands that tell hand drums lie under 3.5 kHz: read at 44.1 kHz they took 3 s of a song's card, at 11 kHz 0.7."""
    read = []
    monkeypatch.setattr(styles, "_hand_drums", lambda chooser, x, rate, bpm: (read.append((rate, len(x))), (False, ""))[1])
    drums = np.zeros((44100 * 4, 2), np.float32)
    drums[::22050] = 1.0
    song = SimpleNamespace(audio={"drums": drums}, rate=44100, read=lambda part, a, b: drums[a:b])
    styles._heard_drums(SimpleNamespace(song=song, parts=["drums"], bpm=120.0))
    assert read == [(11025, 44100)]


def test_the_styles_are_named_from_the_song_s_card_and_no_drum_audio_is_read(monkeypatch):
    """The card holds tempo, swing, words, phrases; reading the drum stem took 2 to 4 s of a call that must take under 1."""
    def never(*a, **k):
        raise AssertionError("suits read the drum audio")

    monkeypatch.setattr(styles, "_heard_drums", never)
    material = kind_of_song("long tune")
    material.parts, material.song = ["voice", "drums"], SimpleNamespace(read=never, audio={})
    material.words = timed(ALIF + LAM)
    found = styles.suits(material)
    assert all("hand drums" in x["reason"] and "not read" in x["reason"] for x in found["suits"])
    object.__setattr__(material, "_heard_drums", (0.9, True, "khaleeji"))   # a draft has read them since
    assert styles.suits(material) == found


def test_a_style_and_form_file_is_parsed_once_while_it_says_the_same(monkeypatch):
    """One naming of the styles parsed the same files 130 times, over a second of it."""
    import tomllib

    styles.suits({"bpm": 126})
    forms.names()
    parsed, real = [], tomllib.loads
    monkeypatch.setattr(tomllib, "loads", lambda text: (parsed.append(1), real(text))[1])
    one = forms.read()
    one["forms"].clear()                                            # what is handed out is the caller's own
    styles.suits({"bpm": 126})
    assert forms.names() and not parsed


def heard_song(x, key):
    """A read song of one part, ``mix``."""
    song = SimpleNamespace(audio={"mix": x}, rate=44100, read=lambda part, a, b: x[a:b])
    return SimpleNamespace(bpm=124.0, bars=100, key=key, mode={"kind": "major or minor"}, words=[], phrases=[], song=song,
                           parts=["voice"])


def test_bright_is_a_major_key_or_enough_top_in_the_original():
    """House's ask, to tell a sung song's piano from its deep kind: major, or 2 to 6 kHz over 5.7 % of the power from 40 Hz."""
    t = np.arange(44100 * 4) / 44100
    low = np.stack([np.sin(2 * np.pi * 200 * t)] * 2, 1).astype(np.float32)
    topped = (low + 0.4 * np.stack([np.sin(2 * np.pi * 3000 * t)] * 2, 1)).astype(np.float32)        # 14 % of the power
    faint = (low + 0.1 * np.stack([np.sin(2 * np.pi * 3000 * t)] * 2, 1)).astype(np.float32)         # 1 %
    assert styles.song_facts(heard_song(faint, "C major"))["bright"] is True
    assert styles.song_facts(heard_song(topped, "A minor"))["bright"] is True
    assert styles.song_facts(heard_song(faint, "A minor"))["bright"] is False
    assert styles.song_facts(heard_song(faint, "A minor"), heard=False)["bright"] is None          # the audio is not read
    assert styles.song_facts(heard_song(faint, "C major"), heard=False)["bright"] is True
    assert styles.song_facts({"bpm": 120})["bright"] is None and styles.song_facts({"bpm": 120, "bright": True})["bright"] is True
    assert styles._when_problems("v", {"bright": False}) == [] and styles._when_problems("v", {"bright": "yes"})


def test_a_dark_calm_song_s_variant_says_so_on_the_card(monkeypatch):
    """The lead's rule for house's deep kind: dark and soft, and the card reads "dark, calm"."""
    data = styles._read("house")
    data["variants"]["deep"]["when"] = {"sung_share": [0.45, 1.0], "bright": False, "energy": [0.0, 0.36]}
    for name, over in data["variants"].items():
        if name != "deep":
            over["when"] = {"sung_share": [0.45, 1.0], "tempo": [20, 400]}    # as house writes piano: two that hold
    monkeypatch.setattr(styles, "_read", lambda name: data)
    facts = styles.song_facts({"bpm": 122, "sung_share": 0.7, "energy": 0.2, "bright": False, "words": []})
    assert styles.propose_variant("house", facts)[0] == ("deep", "dark, calm")
    loud = styles.song_facts({"bpm": 122, "sung_share": 0.7, "energy": 0.8, "bright": False, "words": []})
    assert styles.propose_variant("house", loud)[0][0] != "deep"
    assert styles._when_problems("v", {"energy": [0.0, 0.36], "bright": False}) == [] and styles._when_problems("v", {"energy": True})
