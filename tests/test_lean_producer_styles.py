"""The style files and their loader (DJAI-685)."""
import copy
import tomllib
from dataclasses import replace

import pytest

from djai.lean.producer import score, standards, styles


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
    (lambda d: d["arrangements"][3]["sections"][0].update(bars=8), "under 8 bars"),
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
    tempo = replace(styles.style("club").tempo, lift=None, low=110.0, usual=110.0, most_stretch=0.10)
    how, why = styles._tempo_fit(tempo, 100.0)                                              # 110 / 100 - 1 is a hair over 0.1
    assert how > 0.5 and "too much" not in why


def with_variants() -> dict:
    data = club()
    kick = next(p for p in data["drums"] if p["role"] == "kick" and not p.get("fill"))
    data["drums"] += [{**kick, "name": "slow kick", "variant": "slow"}, {**kick, "name": "fast kick", "variant": "fast"}]
    data["variants"] = {"slow": {"tempo": {"low": 110, "high": 118, "usual": 114}, "master": {"lufs": -10}, "bass": {"sound": "bass.sub"},
                                 "duck": {"bass": {"depth_db": 5, "beats": 0.4}}, "balance": {"chords": -6}},
                        "fast": {"swing": {"usual": 0.05}}}
    data["arrangements"] += [{**data["arrangements"][4], "name": "slow hook", "variant": "slow"}]
    return data


SLOW_KICK = """
[[drums]]
role = "kick"
name = "{0} kick"
variant = "{0}"
sound = "kick.house"
want = "round"
energy = [0.4, 1.0]
pattern = "X...X...X...X...X...X...X...X..."
"""


def test_a_variant_changes_what_it_may(monkeypatch, tmp_path):
    assert styles.problems(with_variants()) == []
    tables = '[variants.slow]\ntempo = {low = 110, high = 118, usual = 114}\nmaster = {lufs = -10}\nbass = {sound = "bass.sub"}\n'
    written = (styles.FOLDER / "club.toml").read_text(encoding="utf-8") + SLOW_KICK.format("slow") + tables
    (tmp_path / "club.toml").write_text(written, encoding="utf-8")
    monkeypatch.setattr(styles, "FOLDER", tmp_path)
    plain, slow = styles.style("club"), styles.style("club", "slow")
    assert (plain.tempo.usual, slow.tempo.usual, slow.lufs, slow.bass["sound"]) == (128, 114, -10, "bass.sub")
    assert plain.variants == ("slow",) and slow.variant == "slow"
    assert "slow kick" in [p.name for p in slow.patterns("kick", 0.9)]
    assert "slow kick" in [p.name for p in plain.patterns("kick", 0.9, variant="slow")]
    assert "tempo 110 to 118" in styles.manual("club") and "variant slow" in styles.manual("club", "slow")
    with pytest.raises(ValueError, match="no variant"):
        styles.style("club", "dub")
    assert "best variant" not in {n: w for n, _, w in styles.fits({"bpm": 126})}["club"]      # one variant: nothing to choose


def test_fits_names_the_best_variant(monkeypatch, tmp_path):
    data = (styles.FOLDER / "club.toml").read_text(encoding="utf-8")
    tables = "[variants.slow]\ntempo = {low = 108, high = 116, usual = 112}\n[variants.fast]\ntempo = {usual = 128}\n"
    (tmp_path / "club.toml").write_text(data + SLOW_KICK.format("slow") + SLOW_KICK.format("fast") + tables, encoding="utf-8")
    monkeypatch.setattr(styles, "FOLDER", tmp_path)
    assert "best variant: slow" in styles.fits({"bpm": 111})[0][2]
    assert "best variant: fast" in styles.fits({"bpm": 126})[0][2]


@pytest.mark.parametrize("change, said", [
    (lambda d: d["variants"].update(ghost={}), "no pattern and no arrangement"),
    (lambda d: d["variants"]["slow"].update(sends={"voice": {"hall": -9}}), "may change"),
    (lambda d: d["variants"]["slow"]["tempo"].update(usual=150), "low <= usual"),
    (lambda d: d["variants"]["slow"]["balance"].update(kick=-1), "kick = 0"),
    (lambda d: d["variants"]["slow"]["master"].update(lufs=-30), "master.lufs"),
    (lambda d: d["variants"]["slow"]["tempo"].update(low=60, usual=62), "not 150 to 240"),
    (lambda d: d.update(variants=["slow"]), "variants"),
])
def test_a_wrong_variant_is_caught(change, said):
    data = with_variants()
    change(data)
    assert any(said in wrong for wrong in styles.problems(data)), styles.problems(data)


def test_the_score_s_other_bar_lengths_are_patterns():
    data = club()
    data["drums"][0]["pattern"] = "X..X..X..X..|X.....X.....X.....X.....|X...X...X...X...X...X...X...X..."
    assert styles.problems(data) == []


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


def test_every_style_asks_for_the_bass_under_the_singer(monkeypatch):
    """DJAI-711: the low end runs through; the studio's own line is asked for where the studio has it."""
    import importlib.util

    for name in styles.names():
        assert "under the singer too, lighter than in the drop" in styles.manual(name), name
    real = importlib.util.find_spec
    monkeypatch.setattr(importlib.util, "find_spec", lambda n, *a: object() if n.endswith("producer.bass_line") else real(n, *a))
    assert '"bass_line": true' in styles.manual("house")


def test_no_style_or_variant_asks_the_master_past_the_one_aim():
    aim = standards.standard("loudness")["aim"]
    asked = {(name, variant or ""): styles.style(name, variant).lufs
             for name in styles.names() for variant in (None, *styles.style(name).variants)}
    assert not {who: lufs for who, lufs in asked.items() if lufs > aim}     # quieter ones may stay


def test_a_style_may_name_the_chord_pattern_a_drop_led_by_voice_or_chops_has(monkeypatch, tmp_path):
    """The lead's order for house: such a drop always has the song's own chords; instruments' chooser reads the name."""
    written = (styles.FOLDER / "club.toml").read_text(encoding="utf-8")
    data = styles.forms.parsed(written)
    named = data["chords"]["patterns"][0]["name"]
    assert "body" not in data["chords"]
    (tmp_path / "club.toml").write_text(written.replace("\n[chords]\n", f'\n[chords]\nbody = "{named}"\n'), encoding="utf-8")
    monkeypatch.setattr(styles, "FOLDER", tmp_path)
    assert styles.problems("club") == [] and styles.style("club").chords["body"] == named
    assert f'led by the voice or its chops always has "{named}"' in styles.manual("club")
    (tmp_path / "club.toml").write_text(written.replace("\n[chords]\n", '\n[chords]\nbody = "no such"\n'), encoding="utf-8")
    assert any("chords.body" in wrong for wrong in styles.problems("club"))


def test_a_drum_row_may_say_its_level(monkeypatch, tmp_path):
    """Reggaeton's ask: the clap lies 4.5 dB under the snare, by instruments' measurement; only words could say it."""
    written = (styles.FOLDER / "club.toml").read_text(encoding="utf-8")
    row = styles.forms.parsed(written)["drums"][0]
    assert all(p.level == 0.0 for p in styles.style("club").drums)
    (tmp_path / "club.toml").write_text(written.replace(f'name = "{row["name"]}"', f'name = "{row["name"]}"\nlevel = -4.5', 1),
                                        encoding="utf-8")
    monkeypatch.setattr(styles, "FOLDER", tmp_path)
    assert styles.problems("club") == [] and styles.style("club").drums[0].level == -4.5
    assert "-4.5 dB" in styles.manual("club")
    (tmp_path / "club.toml").write_text(written.replace(f'name = "{row["name"]}"', f'name = "{row["name"]}"\nlevel = 30', 1),
                                        encoding="utf-8")
    assert any("level" in wrong for wrong in styles.problems("club"))
