"""Which lead, chords and pad a song gets (DJAI-683): different songs differ, and no choice breaks a hard limit."""
from __future__ import annotations

import sys
from dataclasses import replace

import numpy as np
import pytest
import soundfile as sf

from djai.lean.producer import instrument_fit, sound_registry, styles, tone_sets
from djai.lean.producer.tone_sets import BRIGHT, CHORDS, LEADS, PADS, Card

SOUNDS = sound_registry.sounds()
HERE = {name for name, sound in SOUNDS.items() if sound.ready()}          # what can really play on this machine


@pytest.fixture(autouse=True)
def every_sound_can_play(monkeypatch):
    """The choice is read as on a full install; what has to play a sound asks ``HERE``. Without this, a machine with no packs
    has too few sounds to choose among."""
    full = {name: replace(sound, ready=lambda: True) for name, sound in sound_registry.sounds().items()}
    monkeypatch.setattr(sound_registry, "sounds", lambda: full)
    monkeypatch.setattr(sys.modules[__name__], "SOUNDS", full)


def card(number, **kw):
    told = {"low": 55.0, "high": 67.0, "note_len": 2.0, "own_bright": 5.0, "singing": 0.75} | kw
    return Card(number, **told)


@pytest.mark.parametrize("style", styles.names())
def test_every_style_has_lists_of_known_tagged_sounds(style):
    for names in (LEADS[style], CHORDS[style], PADS):
        assert len(names) >= 3
        assert not [n for n in names if n not in SOUNDS or n not in tone_sets._TAGS]


@pytest.mark.parametrize("style", styles.names())
def test_twelve_songs_alike_but_for_their_number_get_three_leads_or_more(style):
    got = [tone_sets.choose(style, card(1000 + 7919 * i)) for i in range(12)]
    for job in ("lead", "chords", "pad"):
        assert len({g[job] for g in got}) >= 3, job
    assert tone_sets.choose(style, card(5)) == tone_sets.choose(style, card(5))


@pytest.mark.parametrize("style", styles.names())
def test_a_lead_passes_its_card_and_holds_the_tune_and_its_quarter_tones(style):
    for i in range(12):
        of = card(31 * i, low=50.0, high=63.5, quarter=True, oriental=True)
        name = tone_sets.choose(style, of)["lead"]
        sound = SOUNDS[name]
        limit = sound.not_for.get(sound_registry.DROP_LEAD)
        assert sound.ready() and (limit is None or limit.narrow)
        assert instrument_fit.octave_for(of.low, of.high, sound.low, sound.high) is not None
        assert sound.licence == "own synth" or any(f.sound == name and f.bends for f in instrument_fit.FITS), name


def test_the_song_steers_the_choice():
    held = [tone_sets.choose("club", card(i, note_len=6.0))["lead"] for i in range(40)]
    short = [tone_sets.choose("club", card(i, note_len=1.0))["lead"] for i in range(40)]
    assert sum(tone_sets._TAGS[n][0] for n in held) > 30 and sum(tone_sets._TAGS[n][0] for n in short) < 10
    bright = [tone_sets.choose("house", card(i, own_bright=2.0))["lead"] for i in range(40)]
    soft = [tone_sets.choose("house", card(i, own_bright=20.0))["lead"] for i in range(40)]
    assert sum(tone_sets._TAGS[n][1] == BRIGHT for n in bright) > sum(tone_sets._TAGS[n][1] == BRIGHT for n in soft)
    filled = [tone_sets.choose("afro_house", card(i, singing=0.95))["pad"] for i in range(40)]
    assert all(tone_sets._TAGS[n][1] == tone_sets.DARK for n in filled) or sum(tone_sets._TAGS[n][1] == 0 for n in filled) > 30


@pytest.mark.parametrize("name", sorted({n for names in CHORDS.values() for n in names}))
def test_a_chord_sound_fills_the_middle(name):
    sound = SOUNDS[name]
    if name not in HERE:
        pytest.skip(f"{name} cannot play on this machine")
    chords = ((55, 58, 62), (53, 57, 60), (51, 55, 58), (50, 53, 57))
    events = [sound_registry.Event(bar * 1.92, 1.8, float(min(max(p, sound.low), sound.high)), 0.75, bar * 3 + i)
              for bar, chord in enumerate(chords) for i, p in enumerate(chord)]
    try:
        audio = np.asarray(sound.make(events, 44100, sound.values()), np.float64).mean(axis=1)
    except (sf.LibsndfileError, FileNotFoundError):
        pytest.skip(f"a recording of {name} is not on this machine")
    power = np.abs(np.fft.rfft(audio)) ** 2
    hz = np.fft.rfftfreq(len(audio), 1 / 44100)
    share = lambda low, high: 100 * power[(hz >= low) & (hz < high)].sum() / power.sum()
    assert share(250, 1200) >= 38 and share(630, 20000) >= 9, (share(250, 1200), share(630, 20000))


def test_chords_come_up_in_a_drop_where_nothing_of_the_recording_plays():
    from djai.lean.producer import draft

    score = {"tracks": [{"name": "chords", "sound": "keys.organ"}]}
    plan = {"sections": [{"name": "a", "kind": "drop", "from": 9, "to": 17, "takes": [], "plays": ["chords"]},
                         {"name": "b", "kind": "drop", "from": 25, "to": 33, "takes": [{"part": "voice"}], "plays": ["chords"]},
                         {"name": "c", "kind": "break", "from": 17, "to": 25, "takes": [], "plays": ["chords"]}]}
    draft._chords_alone(score, plan, 4.0)
    held = score["tracks"][0]["moves"]["level"]
    assert [p[1] for p in held if p[0] == 9] == [4.0] and all(p[1] == 0 for p in held if p[0] in (17, 25))


def test_a_drop_with_nothing_of_the_recording_gets_a_filling_pad_and_a_narrower_lead():
    from djai.lean.producer import draft

    for style in styles.names():
        got = tone_sets.choose(style, card(3))
        most = tone_sets.LEAD_WIDTH.get(style, tone_sets.LEAD_WIDTH_USUAL)
        assert got["pad_alone"] in tone_sets.FILLING_PADS and 0 < got["lead_width"] <= most
    assert tone_sets.choose("house", card(3))["chords_db_alone"] > tone_sets.choose("club", card(3))["chords_db_alone"]
    assert tone_sets.choose("future_rave", card(3))["chords_db_alone"] == 10  # its loud lead leaves a hole in the middle at less
    said = draft._Said()
    said.add({"name": "chords", "sound": "keys.organ", "role": "chords", "play": []})
    score = {"tracks": said.tracks, "chords": [[1, "Am"], [11, "F"]]}
    plan = {"sections": [{"name": "a", "kind": "drop", "from": 9, "to": 13, "takes": [], "plays": ["chords"]}]}
    draft._chords_alone(score, plan, 4.0, "pad.atmos", said)
    pad = next(t for t in score["tracks"] if t["sound"] == "pad.atmos")
    assert [p["from"] for p in pad["play"]] == [9, 10, 11, 12] and pad["play"][0]["notes"] != pad["play"][2]["notes"]


TUNE = [[1, 1, 2, 62, 0.8], [1, 5, 2, 65.5, 0.8], [1, 9, 4, 69, 0.8], [2, 1, 6, 67, 0.8]]


def test_a_played_tune_never_repeats_itself_and_keeps_its_own_pitches():
    got = tone_sets.played(TUNE, 8)
    assert got == tone_sets.played(TUNE, 8) and got != tone_sets.played(TUNE, 8, seed=1)
    bar = lambda k: [n[1:] for n in got if n[0] == k]
    assert bar(1) != bar(3) and {n[3] for n in got} <= {62, 65.5, 69, 67}          # quarter tones stay, nothing new
    assert len(bar(4)) == len(bar(2)) + 2 and len(bar(3)) == len(bar(1))           # every fourth bar turns its last long note
    assert all(0.25 <= n[4] <= 1.0 and 0 < n[2] <= 6 for n in got)
    assert sum(n[4] for n in got if n[1] == 1) / 8 > sum(n[4] for n in got if n[1] == 5) / max(sum(n[1] == 5 for n in got), 1) - 0.2


def test_the_draft_s_own_lead_starts_over_the_drums_and_is_written_out():
    from types import SimpleNamespace

    from djai.lean.producer import draft, hook_part

    said = draft._Said()
    said.add({"name": hook_part.ON_INSTRUMENT, "sound": "zither.qanun", "role": "lead",
              "play": [{"tune": "riff", "octave": 1, "from": 9, "to": 17}]})
    material = SimpleNamespace(tunes={"riff": SimpleNamespace(notes=TUNE)})
    tones = tone_sets.choose("house", card(2))
    draft._lead_by_hand(said, material, {"style": "house", "tracks": said.tracks}, tones, 0)
    track = said.tracks[0]
    assert track["level"] == tone_sets.LEAD_DB["house"] and track["strip"][-1]["kind"] == "width"
    assert track["play"][0]["bars"] == 8 and {n[3] for n in track["play"][0]["notes"]} == {74, 77.5, 81, 79}


def test_deep_house_keeps_its_lead_softer_than_house():
    plain, deep = tone_sets.choose("house", card(3)), tone_sets.choose("house", card(3), variant="deep")
    assert deep["lead_db"] < plain["lead_db"] and deep["lead"] == plain["lead"]
    assert tone_sets.choose("house", card(3), variant="piano")["lead_db"] == plain["lead_db"]


def test_the_lead_plays_the_tune_its_play_names_inside_its_own_range():
    from types import SimpleNamespace

    from djai.lean.producer import draft, hook_part

    said = draft._Said()
    said.add({"name": hook_part.ON_INSTRUMENT, "sound": "zither.qanun", "role": "lead", "play": [{"tune": "sung", "from": 1, "to": 9}]})
    low = [[1, 1, 4, 31, 0.8], [1, 9, 4, 38, 0.8]]           # the returning figure here is the bass line
    material = SimpleNamespace(tunes={"riff": SimpleNamespace(notes=low), "sung": SimpleNamespace(notes=TUNE)})
    draft._lead_by_hand(said, material, {"style": "club", "tracks": said.tracks}, tone_sets.choose("club", card(2)), 0)
    assert {n[3] for n in said.tracks[0]["play"][0]["notes"]} <= {62, 65.5, 69, 67}
    material.tunes["sung"] = SimpleNamespace(notes=low)
    said.tracks[0]["play"] = [{"tune": "sung", "from": 1, "to": 9}]
    draft._lead_by_hand(said, material, {"style": "club", "tracks": said.tracks}, tone_sets.choose("club", card(2)), 0)
    sound = SOUNDS["zither.qanun"]
    assert all(sound.low <= n[3] <= sound.high for n in said.tracks[0]["play"][0]["notes"])


def test_the_pad_s_chord_is_folded_into_what_the_pad_can_play():
    from djai.lean.producer import draft, score as scores

    said = draft._Said()
    said.add({"name": "chords", "sound": "keys.organ", "role": "chords", "play": []})
    score = {"tracks": said.tracks, "chords": [[1, "G#m"], [2, "E"]]}
    plan = {"sections": [{"name": "a", "kind": "drop", "from": 1, "to": 3, "takes": [], "plays": ["chords"]}]}
    draft._chords_alone(score, plan, 4.0, "pad.moving", said)
    sound = SOUNDS["pad.moving"]
    notes = [scores.midi(n[3]) for t in score["tracks"] if t["sound"] == "pad.moving" for p in t["play"] for n in p["notes"]]
    assert notes and all(sound.low <= n <= sound.high for n in notes)


def test_under_the_singer_the_lead_keeps_its_usual_level_and_gives_way():
    from djai.lean.producer import draft, hook_part

    voice = {"name": "voice", "part": "voice", "role": "voice", "play": [{"take": [1, 9], "at": 9}]}
    lead = {"name": hook_part.ON_INSTRUMENT, "sound": "zither.qanun", "role": "lead", "strip": [], "play": [{"tune": "riff", "from": 9, "to": 25}]}
    score = {"tracks": [voice, lead]}
    said = draft._lead_level(score, lead, 5.0)
    assert "under the singer" in said and lead.get("level", 0) == 0
    assert lead["strip"][-1]["kind"] == "dynamic_eq" and lead["strip"][-1]["key"] == "voice" and lead["strip"][-1]["range_db"] == 3
    held = lead["moves"]["level"]
    assert [p[1] for p in held if p[0] == 17] == [5.0] and all(p[1] == 0 for p in held if p[0] == 9)
    alone = {"name": hook_part.ON_INSTRUMENT, "strip": [], "play": [{"from": 9, "to": 25}]}
    assert draft._lead_level({"tracks": [alone]}, alone, 5.0) == "5 dB" and alone["level"] == 5.0 and alone["strip"] == []


def test_a_style_with_a_very_loud_lead_steps_it_back_under_the_singer_too():
    from djai.lean.producer import draft, hook_part

    voice = {"name": "voice", "part": "voice", "role": "voice", "play": [{"take": [1, 9], "at": 9}]}
    lead = {"name": hook_part.ON_INSTRUMENT, "sound": "lead.rave", "role": "lead", "strip": [], "play": [{"tune": "riff", "from": 9, "to": 25}]}
    said = draft._lead_level({"style": "future_rave", "tracks": [voice, lead]}, lead, 5.0)
    assert "-10 dB" in said and lead.get("level", 0) == 0
    assert lead["moves"]["level"] == [[1, 0.0], [9, -10.0, "hold"], [17, 0.0, "hold"],      # the sung bars
                                      [17, 5.0, "hold"], [25, 0.0, "hold"]]                # the bars it leads
