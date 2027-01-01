"""The kick chooser (DJAI-711, row 3 of docs/PRODUCER-MISSING.md): which kick, on which note, how long, how loud against
the bass and how it lines up with it. Measured on the samples; none of it says a kick sounds right."""
import numpy as np
import pytest
from test_lean_producer_drum_machine import made_packs  # noqa: F401 - the made recordings stand for the packs

from djai.lean.producer import kick_choice as C
from djai.lean.producer import sound_registry as R

RATE = 44100
STYLES = ("club", "house", "afro_house", "amapiano", "reggaeton")
KEYS = [f"{tonic} {mode}" for tonic in ("C", "Db", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B") for mode in ("minor", "major")]


def test_the_note_is_in_the_chord_and_low_enough_to_be_a_kick():
    assert C.note_for("G minor")[1] == "Bb" and C.note_for("G minor")[0] == pytest.approx(58.27, abs=0.01)
    assert C.note_for("A minor")[1] == "A" and C.note_for("A minor")[0] == pytest.approx(55.0, abs=0.01)
    for key in KEYS:
        hz, name = C.note_for(key)
        assert 48.9 <= hz <= 65.5 and C.pitch_class(name) in C.triad(key), key


def test_chords_of_the_score_say_which_chord_is_home():
    hz, name = C.note_for("C major", chords=[[1, "Fm"], [3, "Fm"], [5, "Bbm"], [6, "Fm"]])
    assert C.pitch_class(name) in {5, 8, 0}


@pytest.mark.parametrize("style", STYLES)
def test_every_key_gets_a_kick_with_nothing_wrong(style, made_packs):  # noqa: F811
    wrong = []
    for key in KEYS:
        got = C.choose(key, bpm=124, style=style, bass=None)
        if got["faults"] or got["values"]["tune"] != pytest.approx(C.note_for(key)[0], abs=0.01):
            wrong.append((key, got["faults"]))
    assert not wrong, wrong


def _render(values, style="club"):
    sound = R.sounds()[f"kit.{style}_kick"]
    return sound.make([R.Event(0.0, 0.3, 0.0, 1.0, 0)], RATE, sound.values(values))[:, 0].astype(float)


def test_a_kick_off_the_chord_is_refused_in_words(made_packs):  # noqa: F811
    said = C.faults(_render({"tune": 49.0}), RATE, key="A minor", bpm=124, style="club")
    assert any("not in the chord" in x for x in said), said
    assert not [x for x in C.faults(_render({"tune": 55.0}), RATE, key="A minor", bpm=124, style="club") if "chord" in x]


def test_a_kick_without_a_click_is_refused_in_words(made_packs):  # noqa: F811
    t = np.arange(int(0.4 * RATE)) / RATE
    dull = np.sin(2 * np.pi * 55 * t) * np.exp(-t / 0.15)
    assert any("click" in x for x in C.faults(dull, RATE, key="A minor", bpm=124, style="club"))


def test_a_tick_with_no_body_and_a_boom_over_the_next_beat_are_refused():
    t = np.arange(int(1.2 * RATE)) / RATE
    tick = np.sin(2 * np.pi * 55 * t) * np.exp(-t / 0.012) + 0.2 * np.random.default_rng(0).standard_normal(len(t)) * np.exp(-t / 0.002)
    boom = np.sin(2 * np.pi * 55 * t) * np.exp(-t / 0.9) + 0.2 * np.random.default_rng(0).standard_normal(len(t)) * np.exp(-t / 0.004)
    assert any("body" in x for x in C.faults(tick, RATE, key="A minor", bpm=124, style="club"))
    assert any("next beat" in x for x in C.faults(boom, RATE, key="A minor", bpm=124, style="club"))


def test_the_phase_is_the_one_that_keeps_most_low_end():
    t = np.arange(int(0.3 * RATE)) / RATE
    kick = np.sin(2 * np.pi * 55 * t) * np.exp(-t / 0.1)
    late, flip = C.line_up(kick, -kick, RATE)
    assert (flip, late) == (1, 0.0)
    late, flip = C.line_up(kick, np.concatenate((np.zeros(int(0.006 * RATE)), kick))[: len(kick)], RATE)
    assert flip == 0 and late == pytest.approx(6.0, abs=0.3)


def test_the_level_puts_the_kicks_low_peak_over_the_basss_as_they_stand_after_the_balance():
    """The renderer balances each track by loudness, so how loud a sound is made says nothing; the style's balance does."""
    t = np.arange(int(0.3 * RATE)) / RATE
    low = lambda level: level * np.sin(2 * np.pi * 55 * t)
    assert C.level_over(low(0.5), low(1.0), RATE) == pytest.approx(3.0, abs=0.2)
    assert C.level_over(low(0.5), low(0.5), RATE, balance_db=4.0) == pytest.approx(7.0, abs=0.2)
    assert C.level_over(low(0.5), None, RATE) == 0.0


def test_the_agents_tool_answers_with_what_to_write(made_packs):  # noqa: F811
    material = type("M", (), {"key": "G minor", "bpm": 125.0, "chords": [[1, "Gm"], [2, "Gm"], [3, "Eb"]]})()
    said = C.tool(material, style="club", bass="bass.sub")
    assert '"sound": "kit.club_kick"' in said and '"tune": 58.27' in said and '"level"' in said and "Bb" in said


def test_the_agent_can_ask_for_it_by_name(made_packs):  # noqa: F811
    from djai.lean.producer import agent

    material = type("M", (), {"key": "A minor", "bpm": 124.0, "chords": []})()
    assert '"tune": 55' in agent.TOOLS["kick_choice"](material, style="house")
    assert "kick_choice" in agent.tools_manual()


def line(duck_db, notes=None, sound="bass.sub"):
    """A bass track as a score writes it: long notes under every beat."""
    notes = notes or [[1, 1, 16, "A1", 0.9], [2, 1, 16, "E1", 0.9]]
    return {"name": "bass", "sound": sound, "duck": {"by": "kick", "depth_db": duck_db, "beats": 0.9},
            "play": [{"notes": notes, "bars": 2, "from": 1, "to": 9}]}


def test_a_bass_that_holds_on_under_the_kick_is_told_what_to_change(made_packs):  # noqa: F811
    from test_lean_producer_promises import Song

    got = C.choose("A minor", bpm=124, style="club", line=line(0), material=Song())
    said = got["line"]
    assert len(said) == 1 and "dB" in said[0] and '"duck"' in said[0] and said[0].count(".") <= 2, said
    assert C.choose("A minor", bpm=124, style="club", line=line(36), material=Song())["line"] == []


def test_every_note_of_the_line_is_looked_at_not_the_first_only(made_packs):  # noqa: F811
    """The first bar's notes are short and clear of the kick; the second bar's one note holds on under all four."""
    from test_lean_producer_promises import Song

    short = [[1, s, 1, "A1", 0.9] for s in (3, 7, 11, 15)]
    assert C.choose("A minor", bpm=124, style="club", line=line(0, short), material=Song())["line"] == []
    said = C.choose("A minor", bpm=124, style="club", line=line(0, [*short, [2, 1, 16, "E1", 0.9]]), material=Song())["line"]
    assert said and "E1" in said[0] and "A1" not in said[0], said


def test_the_agents_tool_takes_the_bass_line(made_packs):  # noqa: F811
    from test_lean_producer_promises import Song

    from djai.lean.producer import agent

    song = Song()
    song.key = "A minor"
    told = agent.TOOLS["kick_choice"](song, style="club", line=line(0))
    assert "bass line" in told and '"duck"' in told


def test_a_whole_songs_bass_line_is_not_refused(made_packs):  # noqa: F811
    """A line that plays on past the bars tried: only those bars are played against the kick."""
    from test_lean_producer_promises import Song

    whole = line(0)
    whole["play"] = [{**whole["play"][0], "from": 5, "to": 13}, {**whole["play"][0], "from": 52, "to": 68}]
    assert C.choose("A minor", bpm=124, style="club", line=whole, material=Song())["line"]


def test_the_kick_stays_the_zero_of_the_balance_and_the_bass_is_given_the_level(made_packs):  # noqa: F811
    """A kick turned down to meet the bass puts the clap over the kick (heard on a whole song)."""
    got = C.choose("A minor", bpm=124, style="club")
    assert got["level"] == 0 and got["bass_level"] > 0
    said = C.said(got, "A minor", "bass.sub")
    assert '"level": 0' in said and f'bass track "level": {got["bass_level"]:g}' in said


def test_the_chords_the_remix_writes_are_the_ones_it_is_tuned_to(made_packs):  # noqa: F811
    material = type("M", (), {"key": "G minor", "bpm": 125.0, "chords": [[1, "Gm"]]})()
    assert '"tune": 58.27' in C.tool(material)
    told = C.tool(material, chords=[[1, "F"], [5, "F"]])
    assert '"tune": 55' in told and "chord F" in told


def test_without_the_kits_recordings_a_kick_that_passes_stands_in_and_it_is_said(tmp_path, monkeypatch):
    from djai.lean.producer import packs

    monkeypatch.setenv(packs.ENV, str(tmp_path))
    got = C.choose("G minor", bpm=125, style="club")
    assert got["sound"].startswith("kick.") and not got["faults"]
    assert "packs fetch" in C.said(got, "G minor", "bass.sub")
