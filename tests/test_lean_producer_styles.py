"""The style files and their loader (DJAI-685)."""
import copy
import tomllib
from dataclasses import replace

import pytest

from djai.lean.producer import score, styles


def club() -> dict:
    return tomllib.loads((styles.FOLDER / "club.toml").read_text(encoding="utf-8"))


@pytest.mark.parametrize("name", styles.names())
def test_every_style_file_is_sound_and_reads(name):
    assert styles.problems(name) == []
    s = styles.style(name)
    assert s.name == name and len(s.arrangements) >= 3
    text = styles.manual(name)
    assert s.drums[0].pattern in text and s.arrangements[0].name in text
    for a in s.arrangements:
        for section in a.sections:
            for role in set(section.roles) & {*styles.DRUMS, "bass", "chords"}:
                assert s.patterns(role, section.energy), (a.name, section.kind, role)


@pytest.mark.parametrize("name", styles.names())
def test_patterns_play_in_a_score(name):
    """Every drum pattern goes into a score as it is (no sound of that family needs to exist for the pattern itself)."""
    for p in styles.style(name).drums:
        assert score.hits(p.pattern) or p.fill
        assert all(len(bar) == score.STEPS for bar in p.pattern.split("|"))


@pytest.mark.parametrize("break_it, said", [
    (lambda d: d["drums"][0].update(pattern="X...X...X...X.."), "16 characters"),
    (lambda d: d["drums"][0].update(pattern="................"), "no hit"),
    (lambda d: d["drums"][0].update(role="clap"), "role is one of"),
    (lambda d: d["bass"]["patterns"][0]["notes"][0].__setitem__(3, "9"), "not [bar"),
    (lambda d: d["chords"]["patterns"][0]["notes"][0].__setitem__(1, 17), "not [bar"),
    (lambda d: d["arrangements"].__delitem__(slice(2, None)), "at least three"),
    (lambda d: d["arrangements"][3].pop("form"), "a DJ needs"),
    (lambda d: d["arrangements"][0].update(form="vinyl"), "form is one of"),
    (lambda d: d["arrangements"][0].update(variant="perreo"), "no pattern is of the variant"),
    (lambda d: d["drums"][0].update(variant=""), "variant: a name"),
    (lambda d: d["arrangements"][1].pop("extended"), "not 150 to 240"),
    (lambda d: d["arrangements"][0]["sections"].pop(), "outro"),
    (lambda d: d["arrangements"][0]["sections"][0].update(bars=64), "not 150 to 240"),
    (lambda d: d["arrangements"][0]["sections"][0].update(bars=11), "fours"),
    (lambda d: d["arrangements"][0]["sections"][0].update(roles=["kik"]), "roles of the score"),
    (lambda d: d.update(drums=[p for p in d["drums"] if p["role"] != "percussion"]), "no percussion pattern"),
    (lambda d: d["transitions"][0].update(fx=["sweep"]), "transition"),
    (lambda d: d["balance"].pop("voice"), "balance"),
    (lambda d: d["tempo"].update(takes=["triple"]), "takes"),
    (lambda d: d.pop("hook"), "hook"),
    (lambda d: d.update(drums=[3]), "wrong shape"),
])
def test_a_wrong_file_is_caught(break_it, said):
    data = copy.deepcopy(club())
    break_it(data)
    assert any(said in wrong for wrong in styles.problems(data)), styles.problems(data)


def test_a_sung_part_keeps_the_song_s_length_and_a_fill_may_be_empty():
    data = club()
    sung = next(s for s in data["arrangements"][0]["sections"] if "voice" in s["roles"])
    sung["bars"] = 21
    assert any(p.get("fill") and not score.hits(p["pattern"]) for p in data["drums"])
    assert styles.problems(data) == []


def test_the_club_tempo_is_the_song_s_own_lifted_a_little():
    why = {n: w for n, _, w in styles.fits({"bpm": 124})}["club"]
    assert "to 125.5" in why
    assert [a.extended for a in styles.style("club").arrangements].count(True) == 1
    assert "EXTENDED" in styles.manual("club")


def test_variants_keep_together():
    data = club()
    kicks = [p for p in data["drums"] if p["role"] == "kick" and not p.get("fill")]
    kicks[0]["variant"] = "a"
    data["arrangements"][0]["variant"] = "a"
    assert styles.problems(data) == []
    data["drums"].append({**kicks[0], "name": "other", "variant": "b"})
    data["arrangements"][1]["variant"] = "b"
    assert styles.problems(data) == []
    data["drums"] = [p for p in data["drums"] if p.get("variant") != "a"] + [{**kicks[0], "variant": "a", "energy": [0.0, 0.1]}]
    assert any("no kick pattern" in wrong for wrong in styles.problems(data))
    s = styles.style("club")
    assert s.patterns("kick", 0.9) == s.patterns("kick", 0.9, variant="whatever")      # club's serve every variant
    assert all(p.fill for p in s.patterns("kick", 0.9, fill=True))


def test_exactly_the_most_stretch_is_not_too_much():
    s = styles.style("club")
    s = replace(s, tempo=replace(s.tempo, lift=None, low=110.0, usual=110.0, most_stretch=0.10))
    how, why = styles._tempo_fit(s, 100.0)                                              # 110 / 100 - 1 is a hair over 0.1
    assert how > 0.5 and "too much" not in why


def test_a_file_that_is_no_toml():
    assert "cannot be read" in styles.problems("name = \nx")[0]
    with pytest.raises(ValueError, match="no style"):
        styles.style("polka")


def test_fits_is_led_by_tempo():
    near = {n: h for n, h, _ in styles.fits({"bpm": 126})}
    far = {n: h for n, h, _ in styles.fits({"bpm": 100})}
    assert near["club"] > 0.8 > 0.3 > far["club"]
    half = {n: (h, why) for n, h, why in styles.fits({"bpm": 64})}["club"]
    assert half[0] > 0.5 and "half time" in half[1]


def test_fits_says_what_else_it_read():
    plain = {n: h for n, h, _ in styles.fits({"bpm": 126})}["club"]
    song = {"bpm": 126, "mode": {"kind": "quarter-tone mode"}, "swing": 0.4, "words": ["w"] * 600, "bars": 100}
    score_, why = {n: (h, w) for n, h, w in styles.fits(song)}["club"]
    assert score_ < plain and "quarter-tone" in why and "swung" in why and "words a second" in why
    with pytest.raises(ValueError):
        styles.fits({})
