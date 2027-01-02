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


@pytest.mark.parametrize("style", [*STYLES, "khaleeji"])
def test_the_note_lies_in_the_styles_range_and_in_the_chord_when_one_of_it_does(style):
    """Released remixes have kick bodies at 38 to 60 Hz and one outside its key: a note of the chord is preferred, not forced
    where that takes the kick out of its style's range."""
    low, high = C.kick_range(style)
    assert 38 <= low < high <= 66
    for key in KEYS:
        hz, name = C.note_for(key, style=style)
        assert low <= hz <= high, (key, hz)
        inside = [pc for pc in C.triad(key) if any(low <= 440 * 2 ** ((m - 69) / 12) <= high for m in range(27, 37) if m % 12 == pc)]
        if inside:
            assert C.pitch_class(name) in C.triad(key), (key, name)


def test_every_style_takes_the_chord_note_nearest_54_hz():
    """Released remixes' kick bodies lie at 60, 54, 48, 54 and 47 Hz. Afro house too, until a second source says otherwise."""
    for style in ("club", "house", "afro_house", "amapiano"):
        assert C.note_for("G minor", style=style) == (pytest.approx(58.27, abs=0.05), "Bb"), style
    assert C.note_for("A minor", style="club") == (pytest.approx(55.0, abs=0.05), "A")
    assert C.note_for("A minor", style="afro_house") == (pytest.approx(55.0, abs=0.05), "A")


def test_a_third_no_loud_chord_holds_is_still_taken_and_is_said():
    hz, name = C.note_for("G minor")
    wrong, doubt = C.judge_note(hz, "G minor", loud=["Gm", "F"])
    assert name == "Bb" and wrong is None and "third" in doubt


def test_judging_a_note_one_rule_for_tool_check_and_gate():
    assert C.judge_note(55.0, "A minor", style="club") == (None, None)
    wrong, _ = C.judge_note(33.0, "A minor", style="club")
    assert "38" in wrong
    wrong, doubt = C.judge_note(49.0, "A minor", style="club")
    assert wrong is None and "not a note of A minor" in doubt
    wrong, doubt = C.judge_note(64.0, "C major", style="afro_house")
    assert wrong is None and "38 to 62" in doubt


def test_chords_of_the_score_say_which_chord_is_home():
    hz, name = C.note_for("C major", chords=[[1, "Fm"], [3, "Fm"], [5, "Bbm"], [6, "Fm"]])
    assert C.pitch_class(name) in {5, 8, 0}


@pytest.mark.parametrize("style", STYLES)
def test_every_key_gets_a_kick_with_nothing_wrong(style, made_packs):  # noqa: F811
    wrong = []
    for key in KEYS:
        got = C.choose(key, bpm=124, style=style, bass=None)
        if got["faults"] or got["values"]["tune"] != pytest.approx(C.note_for(key, style=style)[0], abs=0.01):
            wrong.append((key, got["faults"]))
    assert not wrong, wrong


def _render(values, style="club"):
    sound = R.sounds()[f"kit.{style}_kick"]
    return sound.make([R.Event(0.0, 0.3, 0.0, 1.0, 0)], RATE, sound.values(values))[:, 0].astype(float)


def test_a_kick_too_low_is_refused_and_one_off_the_chord_is_not(made_packs):  # noqa: F811
    said = C.faults(_render({"tune": 32.0}), RATE, key="A minor", bpm=124, style="club")
    assert any("38" in x for x in said), said
    assert not [x for x in C.faults(_render({"tune": 49.0}), RATE, key="A minor", bpm=124, style="club") if "Hz" in x]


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
    assert '"sound": "kit.club_kick"' in said and '"tune": 58.27' in said and '"level"' in said and "Bb at" in said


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


def test_level_moves_late_in_the_song_are_not_refused_and_those_in_the_tried_bars_count(made_packs):  # noqa: F811
    """The bass line writer holds a level per section: points at bars the short try does not have."""
    from test_lean_producer_promises import Song

    said = lambda track: C.choose("A minor", bpm=124, style="club", line=track, material=Song())["line"]
    assert said(line(0))                                                                    # it crowds the kick as it stands
    assert said({**line(0), "moves": {"level": [[1, -3], [25, -11.8, "hold"], [52, -6, "hold"]]}}) is not None
    assert said({**line(0), "moves": {"level": [[1, -40], [52, 0, "hold"]]}}) == []          # turned down where it is tried
    assert said({**line(0), "name": "bass line", "level": -40}) == []                        # a written line keeps its own
    assert said({**line(0), "moves": {"highpass": [[1, 20], [41, 20], [45, 400, "hold"]]}})      # a filter sweep later on: not refused


def test_a_written_bass_line_over_the_kick_is_reported_with_no_advice_it_cannot_take(made_packs):  # noqa: F811
    """The bass line writer owns its level and ducking: the chooser reads the result and only says what it finds."""
    from test_lean_producer_promises import Song

    got = C.choose("A minor", bpm=124, style="club", line={**line(0), "name": "bass line", "level": 6}, material=Song())
    assert len(got["line"]) == 1 and "dB" in got["line"][0] and "duck" not in got["line"][0] and "shorten" not in got["line"][0]


def test_the_kick_stays_the_zero_of_the_balance_and_the_bass_is_given_the_level(made_packs):  # noqa: F811
    """A kick turned down to meet the bass puts the clap over the kick (heard on a whole song)."""
    got = C.choose("A minor", bpm=124, style="club")
    assert got["level"] == 0 and got["bass_level"] > 0
    said = C.said(got, "A minor", "bass.sub")
    assert '"level": 0' in said and f'bass track "level": {got["bass_level"]:g}' in said


def test_the_home_chord_is_the_songs_in_its_own_key_as_the_check_reads_it(made_packs):  # noqa: F811
    """A score writes chords only in its drops: the one before a long gap is not the home chord."""
    material = type("M", (), {"key": "G minor", "bpm": 125.0, "chords": [[1, "Gm"]]})()
    told = C.tool(material, chords=[[80, "Eb"], [87, "F"], [125, "Cm"]])
    assert '"tune": 58.27' in told and "home chord Gm" in told, told
    assert "third" in told, told                                          # the score's F does not hold Bb: said, not refused
    away = C.tool(material, key="F major", chords=[[1, "Gm"]])            # moved to another key: the key's own chord
    assert '"tune": 55' in away and "home chord F major" in away, away
    assert "home chord F" in C.tool(None, key="A minor", bpm=124, chords=[[1, "F"]])     # with no song, the chords named


def test_a_bass_written_by_bass_line_is_not_told_to_take_a_level_of_yours(made_packs):  # noqa: F811
    line = {"name": "bass line", "sound": "bass.sub", "play": [{"notes": [[1, 1, 4, 33, 0.8]], "bars": 1, "from": 1, "to": 9}]}
    said = C.tool(None, key="A minor", bpm=124, line=line)
    assert '"bass_line"' in said and 'on the bass track "level"' not in said, said


def test_without_the_kits_recordings_a_kick_that_passes_stands_in_and_it_is_said(tmp_path, monkeypatch):
    from djai.lean.producer import packs

    monkeypatch.setenv(packs.ENV, str(tmp_path))
    got = C.choose("G minor", bpm=125, style="club")
    assert got["sound"].startswith("kick.") and not got["faults"]
    assert "packs fetch" in C.said(got, "G minor", "bass.sub")


def ringing(db_a_second: float, seconds: float = 0.5) -> np.ndarray:
    """A 55 Hz body that falls ``db_a_second``."""
    t = np.arange(int(seconds * 44100)) / 44100
    return np.sin(2 * np.pi * 55 * t) * 10 ** (-db_a_second * t / 20)


def test_the_kick_s_body_is_read_against_its_loudest_at_five_places():
    got = C.body_curve(ringing(20), 44100)
    assert list(got) == [60, 100, 150, 200, 300]
    assert got[100] == pytest.approx(-1.5, abs=1) and got[300] - got[100] == pytest.approx(-4, abs=1)
    assert C.body_curve(ringing(20, 0.18), 44100)[200] is None          # cut off there: nothing to say


@pytest.mark.parametrize("style", ("club", "house", "future_rave"))
def test_a_four_to_the_floor_kick_that_is_thin_at_100_ms_is_remarked_and_never_refused(style):
    off, look = C.judge_body(C.body_curve(ringing(100), 44100), style)
    assert off is None and "100 ms" in look and "200 ms" in look
    assert C.judge_body(C.body_curve(ringing(20), 44100), style) == (None, None)


@pytest.mark.parametrize("style", ("afro_house", "amapiano", "reggaeton", "afro"))
def test_a_broken_beat_style_asks_nothing_of_the_body_until_a_released_kick_of_it_is_read(style):
    assert C.judge_body(C.body_curve(ringing(200), 44100), style) == (None, None)


@pytest.mark.parametrize("style", ("club", "house", "future_rave"))
def test_the_chosen_kick_of_a_four_to_the_floor_style_is_full_at_100_ms_and_gone_at_200(style):
    kit = R.sounds().get(f"kit.{C.KIT.get(style, 'club')}_kick")
    if kit is None or not kit.ready():
        pytest.skip("the kit's recordings are not on this machine: the made stand-ins ring differently")
    for bpm in (122, 130):
        for key in ("F minor", "G minor", "A minor", "D minor"):
            got = C.choose(key, bpm=bpm, style=style)
            sound = R.sounds()[got["sound"]]
            curve = C.body_curve(sound.make([R.Event(0.0, 60 / bpm, 0.0, 1.0, 0)], 44100, sound.values(got["values"])), 44100)
            assert curve[100] >= -5.5 and curve[200] <= -14, (key, bpm, curve)


def test_a_kit_kick_written_without_sustain_holds_its_body_as_the_chooser_would():
    for kit in ("club", "house", "afro"):
        assert R.sounds()[f"kit.{kit}_kick"].params["sustain"].default == C.SUSTAIN[kit]
    assert R.sounds()["kit.amapiano_kick"].params["sustain"].default == 0


def real_kit(kit: str):
    sound = R.sounds()[f"kit.{kit}_kick"]
    if not sound.ready():
        pytest.skip("the kit's recordings are not on this machine: the made stand-ins ring differently")
    return sound


def hit_of(sound, values: dict, bpm: float) -> np.ndarray:
    return sound.make([R.Event(0.0, 60 / bpm, 0.0, 1.0, 0)], 44100, sound.values(values))


@pytest.mark.parametrize("kit", ("club", "house", "afro"))
def test_a_kit_kick_with_only_its_tune_and_length_is_not_thin_and_is_clear_by_the_next_beat(kit):
    sound = real_kit(kit)
    for bpm in (120, 128, 138, 150):
        for tune in (49.0, 55.0, 58.27):
            for length in (0.3, round(min(max((1.05 if kit == "afro" else 0.53) * 60 / bpm, 0.24), 0.55), 2)):
                x = hit_of(sound, {"tune": tune, "length": length}, bpm)
                assert C.body_curve(x, 44100)[100] >= C.BODY_THIN_DB, (bpm, tune, length)
                assert C.measure(x, 44100, bpm)["next_db"] <= C.NEXT_DB, (bpm, tune, length)


def test_a_thin_kick_s_cure_is_named_in_the_score_s_words_and_measured_on_that_kick():
    sound = real_kit("club")
    thin = {"tune": 58.27, "length": 0.3, "click": 0.4, "punch": 0.5, "sustain": 0.0}
    assert C.body_curve(hit_of(sound, thin, 126), 44100)[100] < C.BODY_THIN_DB
    said = C.body_cure("kit.club_kick", thin, 126)
    now = C.body_curve(hit_of(sound, {**thin, "sustain": C.SUSTAIN["club"]}, 126), 44100)[100]
    assert f'write "sustain": {C.SUSTAIN["club"]}' in said and f"100 ms then reads {now:.0f} dB" in said
    assert C.body_cure("kit.club_kick", {"tune": 58.27, "length": 0.3}, 126) is None          # not thin: nothing to cure
    assert C.body_cure("kick.punch", {}, 126) is None                                        # no kit's kick: no cure known


def test_a_kit_kick_written_without_length_takes_the_chooser_s_own():
    for kit in ("club", "house", "afro"):
        assert R.sounds()[f"kit.{kit}_kick"].params["length"].default == C.usual_length(kit, 124)
    assert R.sounds()["kit.amapiano_kick"].params["length"].default == 0.34


@pytest.mark.parametrize("kit", ("club", "house", "afro"))
def test_a_kit_kick_with_only_its_tune_written_is_full_at_100_ms_and_clear_by_the_next_beat(kit):
    sound = real_kit(kit)
    for bpm in (120, 128, 138, 150):
        for tune in (49.0, 55.0, 58.27):
            x = hit_of(sound, {"tune": tune}, bpm)
            curve = C.body_curve(x, 44100)
            assert curve[100] >= C.BODY_THIN_DB, (bpm, tune, curve)
            assert C.measure(x, 44100, bpm)["next_db"] <= C.NEXT_DB, (bpm, tune)
            if kit != "afro":           # gone by 200 ms, as the two released club kicks; no Afro kick has been read
                assert curve[200] <= -25, (bpm, tune, curve)
