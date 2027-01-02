"""draft: one whole score from the other tools' answers (DJAI-683). A stand-in song; the kick chooser renders audio, so it is a
stand-in too, and the builds and grooves are the real tools."""
import json
from dataclasses import replace
from types import SimpleNamespace

import pytest

from test_lean_producer_checks import _keyed
from djai.lean.producer import agent, draft, engineer, material as material_module, forms, gate, hook_part, instrument_fit, score as scores, sound_registry, style_rules, styles

FORM = "built drops"


def song(chords=True):
    """Singing from bar 9, a line every three bars, choruses at 25 and 73, a played hook at 5; a chord every bar."""
    places = [{"places": [[9 + 3 * k, 11.5 + 3 * k]], "text": ""} for k in range(30)]
    hook = SimpleNamespace(part="melody", bars=4, where=[5, 81], from_=5)
    sections = [{"name": "chorus 1", "kind": "chorus", "from": 25, "to": 33}, {"name": "chorus 2", "kind": "chorus", "from": 73, "to": 81}]
    phrases = [p["places"][0] for p in places]
    parts = ["voice", "music", "melody", "drums", "bass"]

    def kept(ranges):
        got = sum(any(x <= a + 0.5 and y >= b - 0.5 for x, y in ranges) for (a, b) in phrases)
        return {"lines": got / len(phrases)}

    return SimpleNamespace(
        bpm=124.0, bars=120, key="G minor", cents=0, maqam=None, parts=parts, words=[], tunes={"hook": hook, "riff": hook},
        chords=[[b, ("Gm", "Cm", "Eb", "F")[b % 4]] for b in range(1, 121)] if chords else [], sections=sections, phrases=phrases,
        lyrics={"lines": places}, loops=[], kept=kept, song=None,
        facts=lambda: {"bars": 120, "parts": parts, "tunes": ["hook", "riff"], "key": "G minor"},
        figure=None, maqam_cents=None, clean_take=lambda part, a, b, highpass=None: (a, b))


@pytest.fixture(autouse=True)
def no_first_mix_render(monkeypatch):
    """The first mix renders the draft; only the tests of it ask for that."""
    monkeypatch.setattr(draft, "MIX", lambda said, material, score: None, raising=False)


def kick(key, chords, bpm, style, bass, line, material):
    return {"sound": "kick.house", "values": {"tune": 58.27}, "level": 0, "bass_level": 3.0, "note": "Bb", "faults": []}


def drafted(style="club", material=None, **more):
    return draft.draft(material or song(), style, FORM, kick=kick, **{"offers": proposer([]), **more})


def playable(score, material):
    """What the studio checks before it renders, without the bass it writes from audio."""
    return scores.check(agent.written_out({k: v for k, v in score.items() if k != "bass_line"}), material.facts())


def track(score, name):
    return next((t for t in score["tracks"] if t["name"] == name), None)


@pytest.mark.parametrize("style", ["club", "house"])
def test_the_draft_is_a_score_the_studio_can_play(style):
    got = drafted(style)
    assert playable(got["score"], song()) == []
    assert got["score"]["style"] == style and got["score"]["bass_line"] is True


def test_every_section_and_take_of_the_form_is_in_it():
    from djai.lean.producer import forms

    plan = forms.plan(FORM, song(), "full", 124)
    score = drafted()["score"]
    assert [(s["name"], s["from"], s["to"]) for s in score["sections"]] == [(s["name"], s["from"], s["to"]) for s in plan["sections"]]
    taken = {(p["take"][0], p["take"][1], p["at"]) for t in score["tracks"] for p in t["play"] if "take" in p}
    assert {(t["take"][0], t["take"][1], t["at"]) for s in plan["sections"] for t in s["takes"]} <= taken
    leading = [s for s in plan["sections"] if "lead" in s["plays"]]
    assert all(any(s["from"] <= p["at"] < s["to"] for s in leading) for p in track(score, "hook")["play"])


def test_every_track_and_the_master_name_the_tool_that_made_them():
    got = drafted()
    assert all(line["what"] and line["tool"] and line["answer"] for line in got["choices"])
    named = {name for line in got["choices"] for name in line.get("tracks", [])}
    assert {t["name"] for t in got["score"]["tracks"]} <= named
    assert {"tempo", "form", "kick", "bass", "master"} <= {line["what"] for line in got["choices"]}


def test_it_adds_no_level_swing_or_chain_of_its_own():
    got = drafted()
    score = got["score"]
    asked = {n for c in got["choices"] if c["what"] == "levels of the balance" for n in c["tracks"]}     # the style's lines
    for name in ("voice", "song under him", "hook", "chords"):
        made = track(score, name)
        allowed = {"sends"} if name == "voice" else set()          # the style's own, written out for the check
        allowed |= {"level"} if name in asked else set()
        assert made is None or not ({"level", "swing", "pan", "sends", "duck"} - allowed) & set(made), name
    assert track(score, "hook")["strip"] == style_rules.LIGHT_STRIP
    assert track(score, "kick")["sound"] == "kick.house" and track(score, "kick")["values"] == {"tune": 58.27}
    assert score["master"] == {"lufs": styles.style("house").lufs} and score["buses"] == {}


@pytest.mark.parametrize("named", ["keys", "keys.grand"])          # a family, and a sound whose recordings may be missing
def test_a_sound_the_studio_cannot_play_is_said_and_the_score_s_usual_one_written(monkeypatch, named):
    real = styles.style
    monkeypatch.setattr(draft.styles, "style", lambda name, variant=None:
                        replace(real(name, variant), chords={**real(name, variant).chords, "sound": named}))
    got = drafted("house")
    chords = track(got["score"], "chords")
    known = sound_registry.sounds().get(chords["sound"])
    assert known is not None and known.ready()
    if named not in sound_registry.sounds() or not sound_registry.sounds()[named].ready():
        assert any(x["what"] == "chord sound" and named in x["why"] for x in got["not_known"])


def test_a_section_without_bass_says_so_in_its_why():
    from djai.lean.producer import forms

    plan = {s["name"]: s for s in forms.plan(FORM, song(), "full", 124)["sections"]}
    for s in drafted()["score"]["sections"]:
        assert ("no bass" in s.get("why", "")) == ("bass" not in plan[s["name"]]["plays"]), s["name"]


def proposer(asked):
    """A stand-in for the build proposer (it renders every build it tries): one offer a build bar, unlike each other."""
    def offers(material, first, music_bar, second=0, **more):
        asked.append({"first": first, "second": second, "music_bar": music_bar, **more})
        made = [{"build": {"kind": k, "from": at, "ingredients": [k], "fx": [], "chops": {},
                           "tracks": [{"name": f"b{at} roll", "sound": "snare.tight", "play": [{"pattern": "x...x...x...x...", "from": at, "to": at + 4}]}]},
                 "said": "level swing 5 dB", "not_like": []}
                for k, at in (("snare", first), ("toms", second)) if at]
        return made, [("swell", "falls before the hole")], None
    return offers


def test_the_builds_are_the_ones_the_proposer_passes_on_this_song():
    asked = []
    got = drafted(offers=proposer(asked))
    wish = asked[0]
    builds = [s for s in got["score"]["sections"] if s["kind"] == "build"]
    assert (wish["first"], wish["second"]) == (builds[0]["from"], builds[1]["from"]) and wish["bars"] == builds[0]["to"] - builds[0]["from"]
    assert wish["style"] == "club" and wish["bpm"] == got["score"]["bpm"] and {t["name"] for t in wish["beat"]} >= {"kick"}
    assert [x["answer"].split(":")[0] for x in got["choices"] if x["what"].startswith("build ")] == ["snare", "toms"]
    assert any("swell" in x["answer"] for x in got["choices"] if x["what"] == "builds left out")
    rolls = {p["from"] for t in got["score"]["tracks"] if t["name"].endswith("roll") for p in t["play"]}
    assert rolls >= {builds[0]["from"], builds[1]["from"]}


def test_a_tool_that_gives_nothing_is_not_known_and_the_score_still_plays():
    def offers(material, first, music_bar, second=0, **more):
        raise ValueError("no build passes on this song")

    got = drafted(offers=offers)
    assert [x["why"] for x in got["not_known"] if x["what"] == "builds"] == ["no build passes on this song"]
    assert playable(got["score"], song()) == []
    bare = drafted(material=song(chords=False), offers=proposer([]))
    assert any(x["what"] == "chords" for x in bare["not_known"]) and bare["score"]["chords"] == []


def test_the_doubling_of_the_hook_is_written_where_the_rules_take_it_else_said():
    got = drafted()
    written = any("under" in p for t in got["score"]["tracks"] for p in t["play"])
    said = [x for x in got["not_known"] if x["what"] == "hook doubling"]
    assert written != bool(said)
    assert not written or not [x for x in style_rules.faults(got["score"], song()) if "hook doubling" in x]


def test_the_command_writes_the_score_and_its_choices(tmp_path, monkeypatch):
    monkeypatch.setattr(draft, "_load", lambda folder: song())
    monkeypatch.setattr(draft, "KICK", kick)
    monkeypatch.setattr(draft, "OFFERS", proposer([]))
    out = tmp_path / "draft.json"
    assert draft.main([str(tmp_path), "--style", "club", "--form", FORM, "--out", str(out)]) == 0
    assert json.loads(out.read_text())["style"] == "club"
    said = (tmp_path / "draft.choices.txt").read_text()
    assert "kick" in said and "form" in said


def test_a_rhythm_that_does_not_fit_says_why(monkeypatch):
    material = song()
    material.rate, material.take = 44100, lambda part, a, b, bpm: None
    monkeypatch.setattr(draft.rhythm_choice, "read_beat", lambda drums, rate, bpm: "a beat")
    monkeypatch.setattr(draft.rhythm_choice, "propose", lambda *a: [])
    monkeypatch.setattr(draft.rhythm_choice, "why_none", lambda beat: "a western backbeat explains the drums as well")
    why = [x["why"] for x in drafted(material=material)["not_known"] if x["what"] == "regional rhythm"]
    assert why == ["a western backbeat explains the drums as well"]


def test_a_kick_chooser_that_refuses_is_said_and_the_draft_goes_on():
    def refuses(*a):
        raise ValueError("bar 52 does not lie in bars 1 to 25")

    got = draft.draft(song(), "club", FORM, kick=refuses, offers=proposer([]))
    assert [x["why"] for x in got["not_known"] if x["what"] == "kick"] == ["bar 52 does not lie in bars 1 to 25"]
    assert track(got["score"], "kick") is not None


def test_a_take_the_form_high_passes_goes_on_a_track_of_its_own_with_that_strip(monkeypatch):
    from djai.lean.producer import forms

    real = forms.plan

    def filtered(*a, **k):
        plan = real(*a, **k)
        verse = next(s for s in plan["sections"] if any(t["part"] == "voice" for t in s["takes"]))
        next(t for t in verse["takes"] if t["part"] != "voice")["highpass"] = 180
        return plan

    monkeypatch.setattr(draft.forms, "plan", filtered)
    score = drafted()["score"]
    mine = [t for t in score["tracks"] if t.get("strip") == [{"kind": "eq", "highpass": 180}]]
    assert len(mine) == 1 and mine[0]["part"] != "voice" and len(mine[0]["play"]) == 1
    assert not any("highpass" in p for t in score["tracks"] for p in t["play"])
    assert playable(score, song()) == []


@pytest.mark.parametrize("style", ["club", "house"])
def test_the_singer_carries_the_style_s_sends_written_out_as_the_check_reads_the_score(style):
    score = drafted(style)["score"]
    voices = [t for t in score["tracks"] if t.get("part") == "voice"]
    assert voices and all(t["sends"] == styles.style(style).sends["voice"] for t in voices)


def test_a_doubling_the_style_s_rules_refuse_is_not_offered(monkeypatch):
    # as on a machine with its recordings: without an instrument that can be played no doubling is offered at all
    here = {n: replace(x, ready=lambda: True) for n, x in sound_registry.sounds().items()}
    monkeypatch.setattr(sound_registry, "sounds", lambda: here)
    monkeypatch.setattr(draft.style_rules, "faults",
                        lambda score, material, **more: ["track 'hook doubling' is only 0 dB under the recorded hook"])
    added, real = [], draft._Said.add
    monkeypatch.setattr(draft._Said, "add", lambda self, t: added.append(t["name"]) or real(self, t))
    got = drafted()
    assert track(got["score"], "hook doubling") is None and "hook doubling" not in added      # asked before, never built
    assert [x["why"] for x in got["not_known"] if x["what"] == "hook doubling"] == ["refused by style_rules: track 'hook doubling' is only 0 dB under the recorded hook"]


def test_the_drums_are_the_set_chosen_for_this_song(monkeypatch):
    from djai.lean.producer import drum_sets, pattern_tools

    # as on a machine with its recordings: the set's own sounds are asked for, not the made ones that stand in without them
    here = {n: replace(x, ready=lambda: True) for n, x in sound_registry.sounds().items()}
    monkeypatch.setattr(sound_registry, "sounds", lambda: here)
    drawn, turned = [], []

    def groove(style, from_bar, to_bar, **asked):
        drawn.append((asked["seed"], asked["busy"], asked["different"]))
        return pattern_tools.drum_groove(style, from_bar, to_bar, **asked)

    real = pattern_tools.section_turns
    monkeypatch.setattr(draft.pattern_tools, "section_turns",
                        lambda sections, sung, style, seed, **more: (turned.append(seed), real(sections, sung, style, seed, **more))[1])
    swung = song()
    swung.beat_line = {"swing": {"e": 20.0, "a": 20.0}}
    chosen = drum_sets.choose("house", drum_sets.card(swung))
    got = drafted("house", material=swung, groove=groove)
    score = got["score"]
    assert set(drawn) == {(chosen["groove_seed"], chosen["busy"], chosen["different"])} and turned == [chosen["fill_seed"]]
    assert track(score, "clap")["sound"] == chosen["sounds"]["clap"]
    hats = [t for t in score["tracks"] if t["name"].startswith("groove hats")]
    assert hats and {t["sound"] for t in hats} == {chosen["sounds"]["hat"]}
    assert {t["swing"] for t in hats} == {chosen["swing"]} and chosen["swing"] > 0
    assert "swing" not in track(score, "clap") and "swing" not in track(score, "kick")
    assert any(c["what"] == "drum set" and c["tool"] == "drum_sets" and chosen["kit"] in c["answer"] for c in got["choices"])
    assert playable(score, swung) == []


@pytest.mark.parametrize("style", styles.names())
def test_every_style_can_be_drafted_with_its_set(style):
    got = drafted(style)
    assert playable(got["score"], song()) == []
    assert any(c["what"] == "drum set" for c in got["choices"])
    assert any(t["name"].startswith("groove") for t in got["score"]["tracks"]) == (style != "future_rave")


# ---- what the draft does where the song's own recording cannot be used (DJAI-685) -----------------------------------------------

def unclean(**more):
    """A song whose every recording holds old drums: the forms then take none of the song's own playing."""
    m = song()
    m.take_drums = lambda part, a, b, highpass=None: {"state": "fault", "share": 0.5, "quiet_share": None}
    m.clean_take = lambda part, a, b, highpass=None: None
    for key, value in more.items():
        setattr(m, key, value)
    return m


@pytest.fixture
def recorded(monkeypatch):
    """The recordings of every instrument count as on this machine."""
    here = {n: replace(x, ready=lambda: True) for n, x in sound_registry.sounds().items()}   # ready is each sound's own field
    monkeypatch.setattr(sound_registry, "sounds", lambda: here)


def figured(material):
    """The same song with its instrument figure surely read."""
    material.figure = {"part": "melody", "state": "sure", "agree": 1.0}
    return material


def test_a_drop_with_no_recording_of_the_riff_plays_it_on_the_style_s_recorded_instrument(recorded, monkeypatch):
    monkeypatch.setattr(instrument_fit, "best", lambda material, **more: [])
    got = drafted("afro_house", figured(unclean()))
    score = got["score"]
    lead = track(score, "hook on an instrument")
    assert lead["role"] == "lead" and lead["sound"] == styles.style("afro_house").hook["recorded"][0]
    drops = [s for s in score["sections"] if s["kind"] == "drop"]
    assert all(any(p["from"] < s["to"] and p["to"] > s["from"] for p in lead["play"]) for s in drops)
    assert any(c["tool"] == "hook_part" and "hook on an instrument" in c["tracks"] for c in got["choices"])
    assert track(score, "riff on an instrument") is None


def test_an_arabic_song_gets_the_style_s_arabic_instrument(recorded, monkeypatch):
    monkeypatch.setattr(instrument_fit, "best", lambda material, **more: [])
    material = figured(unclean(maqam={"name": "bayati"}))
    lead = track(drafted("afro_house", material)["score"], "hook on an instrument")
    assert lead["sound"] == styles.style("afro_house").hook["arabic"][0]


def test_the_recording_leads_where_there_is_one(recorded, monkeypatch):
    monkeypatch.setattr(instrument_fit, "best", lambda material, **more: [])
    score = drafted("afro_house", figured(song()))["score"]
    taken = [(p["at"], p["at"] + p["take"][1] - p["take"][0]) for t in score["tracks"] if t.get("role") == "lead"
             for p in t["play"] if "take" in p]
    made = track(score, "hook on an instrument")
    assert taken and not any(p["from"] < b - 1e-6 and p["to"] > a + 1e-6 for p in (made["play"] if made else []) for a, b in taken)


def test_where_no_take_lies_under_the_singer_a_pad_holds_the_songs_chords(recorded):
    m = unclean()
    score = drafted("afro_house", m)["score"]
    pad = track(score, "pad under him")
    assert pad["role"] == "chords" and all(p["notes"] for p in pad["play"]) and "level" not in pad
    assert not [line for line in style_rules.faults(score, m) if "none of the song's own instruments" in line]
    assert track(drafted("afro_house")["score"], "pad under him") is None


def test_the_bass_leaves_before_a_drop_as_the_style_says():
    assert drafted("afro_house")["score"]["bass_line"] == {"gap": 4}
    assert drafted("club")["score"]["bass_line"] is True


def test_the_afro_draft_takes_one_of_afro_house_s_own_forms_when_none_is_named():
    got = draft.draft(song(), "afro_house", kick=kick, offers=proposer([]))
    answer = [c["answer"] for c in got["choices"] if c["what"] == "form"][0]
    assert any(answer.startswith(f"{name}:") for name in styles.style("afro_house").forms), answer


def test_a_style_that_names_no_form_gets_the_studio_s_own_pick(monkeypatch):
    real = styles.style                                          # every style file names forms now: one with none is made
    monkeypatch.setattr(draft.styles, "style", lambda name, variant=None: replace(real(name, variant), forms=()))
    got = draft.draft(song(), "house", kick=kick, offers=proposer([]))
    assert [x["tool"] for x in got["choices"] if x["what"] == "form"] == ["styles"]


def test_a_name_the_form_tool_knows_is_taken_though_it_is_no_listed_form(monkeypatch):
    real, asked = draft.forms.plan, []

    def plan(name, material, length=None, bpm=None, **more):
        asked.append(name)
        return real(FORM, material, length, bpm, **more)

    monkeypatch.setattr(draft.forms, "plan", plan)
    draft.draft(song(), "house", "house: piano: sing it through", kick=kick, offers=proposer([]))
    assert asked[0] == "house: piano: sing it through"          # later asks are the style rules reading the forms


def test_a_name_nothing_knows_is_refused_by_the_form_tool():
    with pytest.raises(ValueError):
        draft.draft(song(), "club", "no such form", kick=kick, offers=proposer([]))


def test_the_form_is_the_style_tool_s_pick_with_its_reason(monkeypatch):
    asked = []

    def form_for(material, style, bpm):
        asked.append((style.name, bpm))
        return {"name": FORM, "idea": "built", "why": "keeps the lines and drops where the release did"}

    monkeypatch.setattr(draft.styles, "form_for", form_for, raising=False)
    got = draft.draft(song(), "club", kick=kick, offers=proposer([]))
    assert asked == [("club", got["score"]["bpm"])]
    line = next(x for x in got["choices"] if x["what"] == "form")
    assert line["tool"] == "styles" and line["answer"].startswith(f"{FORM}: ") and "drops where the release did" in line["answer"]
    asked.clear()
    draft.draft(song(), "club", "long mix", kick=kick, offers=proposer([]))
    assert asked == []                                       # a form that was asked for is taken as it is


def test_the_song_bar_under_a_build_leaves_the_build_its_length_before_the_song_ends(monkeypatch):
    asked = []
    monkeypatch.setattr(draft, "_under", lambda plan: (lambda bar: 119.0))            # near the end of a 120-bar song
    drafted(offers=proposer(asked))
    bars = asked[0]["bars"]
    assert asked[0]["music_bar"] == 120 + 1 - bars and asked[0]["second_music_bar"] == 120 + 1 - bars


def test_a_stand_in_sound_does_not_take_over_the_old_sound_s_settings(monkeypatch):
    kit = sound_registry.sounds()["kit.club_kick"]
    monkeypatch.setitem(sound_registry.sounds(), "kit.club_kick", replace(kit, ready=lambda: False))
    monkeypatch.setattr(draft.scores, "made_instead", lambda sound: "kick.punch" if sound.name == "kit.club_kick" else None)

    def tuned(*a):
        return {**kick(*a), "sound": "kit.club_kick", "values": {"tune": 58.27, "flip": 1}}

    got = draft.draft(song(), "club", FORM, kick=tuned, offers=proposer([]))
    made = track(got["score"], "kick")
    assert made["sound"] == "kick.punch" and "values" not in made
    assert any("kit.club_kick" in x["what"] and "settings" in x["why"] for x in got["not_known"])


def read_figure():
    """The stand-in song with its instrument figure surely read."""
    material = song()
    material.figure = {"part": "melody", "state": "sure", "agree": 1.0}
    return material


def sung_only():
    """No figure read, but a clean loop of the singer."""
    material = song()
    material.loops = [{"bar": 9, "bars": 4, "strength": 1.0}]
    return material


def leading(score, section, voice):
    """The tracks that lead the drop: the recorded hook, a lead instrument's riff, or the singer's hook."""
    a, b, known, out = section["from"], section["to"], sound_registry.sounds(), []
    for t in score["tracks"]:
        for p in t.get("play") or []:
            if "take" in p:
                lo, hi = p["at"], p["at"] + (p["take"][1] - p["take"][0]) * p.get("stretch", 1)
                leads = (t.get("role") == "lead" or t["name"].startswith(hook_part.SUNG)
                         or (t.get("part") == "voice" and (voice == "hook-lines" or hi - lo > 1 + 1e-6)))   # a line of his own
            else:
                lo, hi = p["from"], p["to"]
                sound = t.get("sound", "")
                leads = not sound.startswith("chop.") and (t.get("role") or getattr(known.get(sound), "role", None)) == "lead"
            if leads and lo < b and hi > a:
                out.append(t["name"])
    return out


@pytest.mark.parametrize("material", [read_figure, sung_only])
@pytest.mark.parametrize("style", styles.names())
@pytest.mark.parametrize("form", forms.names())
def test_every_drop_of_every_form_and_style_has_something_that_leads(monkeypatch, form, style, material):
    monkeypatch.setattr(instrument_fit, "best", lambda *a, **k: [])
    got = draft.draft(material(), style, form, kick=kick, offers=proposer([]))
    plan = {s["name"]: s for s in forms.plan(form, material(), "full", got["score"]["bpm"])["sections"]}
    bare = [(s["name"], s["from"]) for s in got["score"]["sections"]
            if s["kind"] == "drop" and not leading(got["score"], s, plan[s["name"]].get("voice"))]
    assert bare == []
    assert playable(got["score"], material()) == []
    gaps = [x for x in style_rules.faults({**got["score"], "why": "asked"}, material()) if "leads" in x and "drop" in x]
    assert gaps == []


def test_the_first_mix_takes_the_level_each_balance_line_names(monkeypatch):
    real = style_rules.faults

    def faults(score, material, **more):
        hook = track(score, "hook")
        if hook and hook.get("level") != -4:
            return ["track 'hook' lies 6 dB under the singer; the song's own instruments lie 8 to 10 dB under (write \"level\": -4)"]
        return real(score, material, **more)

    monkeypatch.setattr(draft.style_rules, "faults", faults)
    got = drafted()
    assert track(got["score"], "hook")["level"] == -4
    line = next(x for x in got["choices"] if x["what"] == "levels of the balance")
    assert line["tool"] == "style_rules" and "hook -4" in line["answer"]


def _settled(monkeypatch, moves):
    """The renderer and the level tool stubbed out; the level tool answers for the first drop only, in the bars of the short
    score it is given. Returns the scores that were rendered."""
    made = []
    monkeypatch.setattr(draft.agent, "written_out", lambda score, material: score)
    monkeypatch.setattr(draft.bass_line, "levelled", lambda score, material, **more: (score, []))
    monkeypatch.setattr(draft.render, "render", lambda score, material: made.append(score) or SimpleNamespace(tracks={}))
    monkeypatch.setattr(draft.lead_level, "for_render", lambda score, rendered, material=None, **more: [
        {"fault": False, "say": "the drums were down 2 dB", "moves": moves, "from": 1, "to": 9}] if len(made) == 1 else [])
    return made


def drops(score):
    return [x for x in score["sections"] if x["kind"] == "drop"]


def test_the_first_mix_writes_the_level_tool_s_answer_into_the_draft(monkeypatch):
    renders = _settled(monkeypatch, [{"track": "kick", "level_db": -2.0, "step": "level"},
                           {"track": "no such track", "level_db": -2.0, "step": "level"}])
    said, material = draft._Said(), song()
    score = drafted()["score"]
    said.tracks = score["tracks"]
    draft._first_mix(said, material, score)
    first = drops(score)[0]
    assert len(renders) == len(drops(score))       # each drop by itself: the whole remix is never rendered
    assert [x["bars"] for x in renders] == [max(16, x["to"] - x["from"]) for x in drops(score)]
    assert all(x["sections"][0]["kind"] == "drop" and x["sections"][0]["from"] == 1 for x in renders)
    points = track(score, "kick")["moves"]["level"]
    assert [first["from"], -2.0, "hold"] in points and score["bass_line"] is True      # written at the drop's own bars
    assert [x["tool"] for x in said.choices] == ["lead_level"]
    assert any("no such track" in x["why"] for x in said.not_known)


def test_the_lead_is_read_again_after_the_chord_part_went_in(monkeypatch):
    """The draft's last step aims over the floor, and reads the lead again where something was put in after it."""
    made, aims = [], []
    up = {"fault": False, "say": "up", "from": 1, "to": 9,
          "moves": [{"track": "kick", "level_db": 1.0, "step": "level"}, {"track": "kick", "bell": {"hz": 2000.0, "db": -1.0, "q": 1.0}, "step": "level"}]}
    monkeypatch.setattr(draft.bass_line, "levelled", lambda score, material, **more: (score, []))
    monkeypatch.setattr(draft.render, "render", lambda score, material: made.append(score) or SimpleNamespace(tracks={}))
    monkeypatch.setattr(draft.lead_level, "for_render",
                        lambda score, rendered, material=None, **more: aims.append(more.get("aim")) or [up])
    monkeypatch.setattr(draft.chord_body, "for_render", lambda short, made_, material, like=None: [
        {"move": {"track": "kick"}, "say": "chords up", "from": 1, "to": 9}])
    monkeypatch.setattr(draft.chord_body, "apply", lambda score, answer: score)
    said, score = draft._Said(), drafted()["score"]
    said.tracks = score["tracks"]
    draft._drop_mix(said, song(), score, score, drops(score)[0], None)
    assert len(made) == 2 and aims == [4.5, 4.5]
    assert [x["tool"] for x in said.choices] == ["lead_level", "chord_body", "lead_level"]
    assert [drops(score)[0]["from"], 2.0, "hold"] in track(score, "kick")["moves"]["level"]       # both raises, no second cut


def test_a_first_mix_that_cannot_be_rendered_is_said(monkeypatch):
    def broken(score, material):
        raise RuntimeError("no audio here")

    monkeypatch.setattr(draft.agent, "written_out", lambda score, material: score)
    monkeypatch.setattr(draft.render, "render", broken)
    score = drafted()["score"]
    said, score = draft._Said(), score
    said.tracks = score["tracks"]
    before = json.dumps(score)
    draft._first_mix(said, song(), score)
    assert json.dumps(score) == before and "no audio here" in said.not_known[0]["why"]


def test_the_engineer_command_takes_the_score_as_the_draft_saves_it(tmp_path, monkeypatch):
    saved, seen, real = tmp_path / "score.json", [], agent.written_out
    saved.write_text(json.dumps(drafted("house")["score"]))

    def written(score, material=None):                      # the bass line needs audio: only that it was asked for is kept
        out = real({k: v for k, v in score.items() if k != "bass_line"})
        return {**out, "with_the_material": material is not None}

    monkeypatch.setattr(agent, "written_out", written)
    monkeypatch.setattr(material_module, "load", lambda folder: song())
    monkeypatch.setattr(engineer, "render", lambda score, material: seen.append(score))
    monkeypatch.setattr(engineer.standards, "measure", lambda score, rendered: {})
    monkeypatch.setattr(engineer, "summary", lambda got: {})
    monkeypatch.setattr(engineer, "improve", lambda score, material, **more: {
        "score": score, "measured": {}, "weights": [], "notes": [], "faults": [], "report": "done"})
    assert engineer.main(["folder", str(saved), str(tmp_path / "out")]) == 0
    assert seen[0]["with_the_material"] is True
    assert not [p for t in seen[0]["tracks"] for p in t.get("play", []) if "comp" in p]


def test_the_gate_reads_tempo_drops_and_style_from_the_score(tmp_path, monkeypatch, capsys):
    kinds = [("build", 1), ("drop", 9), ("drop", 17), ("break", 25), ("build", 33), ("drop", 41), ("break", 49), ("drop", 57)]
    saved = tmp_path / "score.json"
    saved.write_text(json.dumps({"bpm": 120, "style": "house", "sections": [{"kind": k, "from": a, "to": a + 8} for k, a in kinds]}))
    asked = []
    monkeypatch.setattr(gate, "read", lambda path: None)
    monkeypatch.setattr(gate, "judge", lambda audio, **more: asked.append(more) or ([], {"drops_s": [1]}))
    monkeypatch.setattr(gate, "said", lambda *a: "")
    gate.main(["mix.flac", "--score", str(saved)])
    assert (asked[0]["bpm"], asked[0]["drop"], asked[0]["style"]) == (120, [16.0, 80.0], "house")   # the drops a build leads to
    gate.main(["mix.flac", "--score", str(saved), "--bpm", "121", "--style", "club"])
    assert (asked[1]["bpm"], asked[1]["style"]) == (121.0, "club")


def test_a_take_the_form_starts_before_bar_one_starts_at_bar_one(monkeypatch):
    real = draft.forms.plan

    def plan(name, material, length=None, bpm=None, **more):
        made = real(name, material, length, bpm, **more)
        first = next(s for s in made["sections"] if s["takes"])
        first["takes"].insert(0, {"part": "voice", "take": [0.125, 1.356], "at": first["from"]})
        first["takes"].insert(1, {"part": "voice", "take": [0.125, 0.9], "at": first["from"]})
        return made

    monkeypatch.setattr(draft.forms, "plan", plan)
    got = drafted()
    assert playable(got["score"], song()) == []
    takes = [p for t in got["score"]["tracks"] for p in t["play"] if "take" in p and p["take"][0] <= 1]
    at = next(s for s in real(FORM, song(), "full", 124)["sections"] if s["takes"])["from"]
    assert [(p["take"], p["at"]) for p in takes if p["take"] == [1, 1.356]] == [([1, 1.356], at + 0.875)]
    assert all(p["take"][0] >= 1 for p in takes)


def test_a_variant_nobody_named_is_the_style_tool_s_pick(monkeypatch):
    asked = []
    name = next(iter(styles._variants(styles._read("house"))))

    def propose(style, material):
        asked.append(style)
        return [(name, "its words ask for it")]

    monkeypatch.setattr(draft.styles, "propose_variant", propose)
    got = drafted("house")
    assert got["score"]["variant"] == name and asked[0] == "house"             # the style rules ask too, later
    line = next(x for x in got["choices"] if x["what"] == "variant")
    assert line["tool"] == "styles" and "its words ask for it" in line["answer"]
    given = drafted("house", variant=name)
    assert given["score"]["variant"] == name and not [x for x in given["choices"] if x["what"] == "variant"]


def _settings(t):
    return json.dumps({k: v for k, v in t.items() if k not in ("name", "play")}, sort_keys=True)


def _when(p):
    return (p["at"], p["at"] + (p["take"][1] - p["take"][0]) * p.get("stretch", 1)) if "take" in p else (p["from"], p["to"])


def test_tracks_that_differ_only_in_when_they_play_are_one_track(monkeypatch):
    with monkeypatch.context() as m:
        m.setattr(draft, "_as_one", lambda said, material, score: None, raising=False)
        apart = drafted("house")["score"]["tracks"]
    got = drafted("house")
    tracks = got["score"]["tracks"]
    assert len(tracks) < len(apart)
    played = lambda rows: sorted((_settings(t), json.dumps(p, sort_keys=True)) for t in rows for p in t.get("play", []))
    assert played(tracks) == played(apart)                                           # nothing is added, lost or changed
    for i, t in enumerate(tracks):
        for u in tracks[i + 1:]:
            if draft._family(t) == draft._family(u) and _settings(t) == _settings(u):     # apart only where they sound together
                assert any(a < d and c < b for a, b in map(_when, t["play"]) for c, d in map(_when, u["play"]))
    names = [t["name"] for t in tracks]
    assert len(set(names)) == len(names) and "kick" in names
    assert {n for c in got["choices"] for n in c.get("tracks", [])} <= set(names)
    assert playable(got["score"], song()) == []


@pytest.mark.parametrize("listed", [True, False])            # a style file that names no form is no error
@pytest.mark.parametrize("style", styles.names())
def test_no_style_needs_a_form_to_be_named(monkeypatch, style, listed):
    if not listed:
        real = styles.style
        monkeypatch.setattr(draft.styles, "style", lambda name, variant=None: replace(real(name, variant), forms=()))
    got = draft.draft(song(), style, kick=kick, offers=proposer([]))
    assert playable(got["score"], song()) == []
    assert [x for x in got["choices"] if x["what"] == "form"]


def test_until_the_style_tool_has_form_for_the_form_that_follows_the_song_is_taken(monkeypatch):
    assert styles.style("club").forms[0] != "long mix"
    monkeypatch.delattr(draft.styles, "form_for", raising=False)
    monkeypatch.setattr(draft.styles, "_form_for", lambda table, material, bpm, mood: "long mix")
    got = draft.draft(song(), "club", kick=kick, offers=proposer([]))
    line = next(x for x in got["choices"] if x["what"] == "form")
    assert line["tool"] == "styles" and line["answer"].startswith("long mix: ")


@pytest.mark.parametrize("style", [s for s in styles.names() if "under_singer_db" in styles.style(s).rules])
def test_a_style_that_wants_the_song_s_instruments_under_the_singer_gets_them_or_a_pad(recorded, style):
    m = unclean()                                                     # no take of the song's playing is clean
    score = drafted(style, m)["score"]
    assert not [line for line in style_rules.faults({**score, "why": "asked"}, m) if "none of the song's own instruments" in line]
    assert track(score, "pad under him")["role"] == "chords"


def laid(monkeypatch, take, phrases=None, offset=2):
    """The first drop section sings ``take``, which the form lays ``offset`` bars in."""
    real = draft.forms.plan

    def plan(name, material, length=None, bpm=None, **more):
        made = real(name, material, length, bpm, **more)
        drop = next(s for s in made["sections"] if s["kind"] == "drop")
        drop["voice"], drop["takes"] = "hook-lines", [{"part": "voice", "take": list(take), "at": drop["from"] + offset}]
        return made

    monkeypatch.setattr(draft.forms, "plan", plan)
    material = song()
    if phrases:
        material.phrases = phrases
    score = drafted("club", material)["score"]
    drop = next(s for s in score["sections"] if s["kind"] == "drop")
    takes = sorted(((p["at"], p["take"]) for t in score["tracks"] if t.get("part") == "voice" for p in t["play"]
                    if drop["from"] - 0.5 <= p["at"] < drop["to"] and p["take"][1] - p["take"][0] >= 0.5), key=lambda x: x[0])
    return drop, takes


def early(at, a, b):
    """The take of song bars a to b laid at ``at``, begun 10 ms before the word, in the pause, so the fade takes none of it."""
    lead = 0.01 * 124 / 240
    return pytest.approx(round(at - lead, 3), abs=0.0015), [pytest.approx(round(a - lead, 3), abs=0.0015), b]


def test_a_sung_line_in_a_drop_begins_at_the_drop_s_bar_one_and_its_repeat_fills_the_tail(monkeypatch):
    drop, takes = laid(monkeypatch, [12, 16])                       # the stand-in sings from bar 12
    a, b = drop["from"], drop["to"]
    assert takes[0] == early(a, 12, 16)
    assert max(at + t[1] - t[0] for at, t in takes) >= b - 1
    assert all(at >= a + 4 for at, t in takes[1:])                  # repeated after it, never over it


def test_the_silence_before_a_line_is_cut_and_a_pickup_stands_before_the_drop(monkeypatch):
    drop, takes = laid(monkeypatch, [11.5, 16], offset=0)            # nobody sings 11.5 to 12
    assert takes[0] == early(drop["from"], 12, 16)
    drop, takes = laid(monkeypatch, [11, 16], phrases=[[11.75, 15.5]], offset=0)
    assert takes[0] == early(drop["from"] - 0.25, 11.75, 16)        # the pickup sounds in the hole before


def test_the_style_rules_say_where_a_drop_goes_more_than_a_bar_without_a_lead():
    material = song()
    score = {"style": "club", "why": "asked", "bars": 24, "sections": [{"name": "drop", "kind": "drop", "from": 9, "to": 17}],
             "tracks": [{"name": "voice", "part": "voice", "role": "voice", "play": [{"take": [12, 15], "at": 9}]}]}
    said = [x for x in style_rules.faults(score, material) if "more than a bar" in x]
    assert said and "11.5 to 16" in said[0]                          # sung to 11.5; the last bar, 16, may open up
    score["tracks"][0]["play"] = [{"take": [12, 15], "at": 9}, {"take": [15, 18], "at": 12}, {"take": [18, 20], "at": 15}]
    assert not [x for x in style_rules.faults(score, material) if "more than a bar" in x]    # the last bar may open up
    score["tracks"][0]["play"] = [{"take": [12, 20], "at": 10.5}]
    assert [x for x in style_rules.faults(score, material) if "first beat" in x]


def test_the_amapiano_draft_has_the_styles_shaker_on_the_sets_sound(recorded):   # the shaker is a recording
    from djai.lean.producer import drum_sets

    chosen = drum_sets.choose("amapiano", drum_sets.card(song()))
    got = drafted("amapiano")
    shaker = track(got["score"], "shaker")
    rows = {p.pattern for p in styles.style("amapiano").drums if "shaker" in p.sound and not p.fill}
    assert shaker["sound"] == chosen["sounds"]["shaker"] and {c["pattern"] for c in shaker["play"]} <= rows
    assert playable(got["score"], song()) == []
    assert track(drafted("house")["score"], "shaker") is None


def test_future_raves_drop_is_a_layered_backbeat_and_no_hats():
    """The released drops' drums stand at about -22 dB from 500 Hz to 4 kHz: a clap and a snare together reach it alone."""
    from djai.lean.producer import drum_sets

    chosen = drum_sets.choose("future_rave", drum_sets.card(song()))
    score = drafted("future_rave")["score"]
    clap, layer = track(score, "clap"), track(score, "snare layer")
    assert layer["sound"] == chosen["sounds"]["layer"] and layer["sound"].startswith("snare.") and clap["sound"] != layer["sound"]
    assert layer["play"] == clap["play"] and layer["level"] == clap["level"] == -2.5
    assert track(drafted("house")["score"], "snare layer") is None


def test_the_build_proposer_is_handed_the_drum_rows_already_joined():
    asked = []
    drafted("house", offers=proposer(asked))
    beat = asked[0]["beat"]
    for i, t in enumerate(beat):                          # it copies every row into the build: fewer rows, fewer tracks
        for u in beat[i + 1:]:
            if draft._family(t) == draft._family(u) and _settings(t) == _settings(u):
                assert any(a < d and c < b for a, b in map(_when, t["play"]) for c, d in map(_when, u["play"]))


def test_tracks_that_differ_only_in_their_note_are_one_track_and_keep_both_notes():
    said = draft._Said()
    said.tracks = [{"name": f"b{at} beat kick", "sound": "kick.house", "why": f"the beat under build {at}",
                    "play": [{"pattern": "X...X...X...X...", "from": at, "to": at + 4}]} for at in (9, 41)]
    score = {"sections": [], "tracks": said.tracks, "fx": []}
    draft._as_one(said, song(), score)
    assert [t["name"] for t in said.tracks] == ["beat kick"] and len(said.tracks[0]["play"]) == 2
    assert said.tracks[0]["why"] == "the beat under build 9; the beat under build 41"


@pytest.mark.parametrize("style", [s for s in styles.names() if "under_singer_db" in styles.style(s).rules])
@pytest.mark.parametrize("form", forms.names())
def test_the_pad_lies_under_every_sung_bar_the_draft_writes_too(recorded, monkeypatch, form, style):
    monkeypatch.setattr(instrument_fit, "best", lambda *a, **k: [])
    m = unclean(loops=[{"bar": 9, "bars": 4, "strength": 1.0}])       # hook_part loops the singer where no hook is recorded
    m.clean_take = lambda part, a, b, highpass=None: (a, b) if part == "voice" else None
    score = draft.draft(m, style, form, kick=kick, offers=proposer([]))["score"]
    assert not [x for x in style_rules.faults({**score, "why": "asked"}, m) if "none of the song's own instruments" in x]


def test_a_build_s_bed_plays_the_chords_the_song_has_there():
    def offers(material, first, music_bar, second=0, **more):
        bed = {"name": f"b{first} bed", "sound": "pad.warm", "role": "chords",
               "play": [{"notes": [[1, 1, 16, "C#3"], [1, 1, 16, "F#3"]], "bars": 1, "from": first, "to": first + 4}]}
        return [{"build": {"kind": "bed", "from": first, "ingredients": [], "fx": [], "chops": {}, "tracks": [bed]},
                 "said": "a bed", "not_like": []}], [], None

    material = song()
    got = drafted("club", material, offers=offers)                    # club keeps new harmony to its drops
    assert not [x for x in style_rules.faults({**got["score"], "why": "asked"}, material) if "new harmony" in x]
    bed = next(t for t in got["score"]["tracks"] if t["name"].endswith("bed"))
    assert {n[3] for p in bed["play"] for n in p["notes"]} - {"C#3", "F#3"}


def test_the_first_mix_gives_a_drop_with_a_hole_the_chord_part_on_the_same_render(monkeypatch):
    renders = _settled(monkeypatch, [])
    added = {"name": "chord body", "sound": "pad.warm", "role": "chords",
             "play": [{"notes": [[1, 1, 16, "D4"]], "bars": 1, "from": 1, "to": 9}]}
    seen = []

    def for_render(score, rendered, material=None, **more):
        seen.append(score)
        if len(seen) > 1:
            return []
        return [{"add": added, "move": None, "from": 1, "to": 9, "say": "a hole at 400 to 1000 Hz: pad.warm"}]

    monkeypatch.setattr(draft.chord_body, "for_render", for_render)
    score = drafted()["score"]
    said = draft._Said()
    said.tracks = score["tracks"]
    draft._first_mix(said, song(), score)
    first = drops(score)[0]
    assert len(renders) == len(drops(score)) + 1 and len(seen) == len(drops(score))   # once more where a part went in, for the lead
    assert track(score, "chord body")["play"] == [{**added["play"][0], "from": first["from"], "to": first["from"] + 8}]
    assert [x["tool"] for x in said.choices] == ["chord_body"]


def test_the_chord_sound_of_the_first_drop_is_the_one_the_later_drops_try(monkeypatch):
    _settled(monkeypatch, [])
    asked = []

    def for_render(score, rendered, material=None, *, like=None, **more):
        asked.append(like)
        added = {"name": f"chord body {len(asked)}", "sound": "pad.warm", "role": "chords",
                 "play": [{"notes": [[1, 1, 16, "D4"]], "bars": 1, "from": 1, "to": 9}]}
        return [{"add": added, "move": None, "from": 1, "to": 9, "say": "a hole", "sound": f"pad.{len(asked)}",
                 "register": ("C3", "C5")}]

    monkeypatch.setattr(draft.chord_body, "for_render", for_render)
    score = drafted()["score"]
    said = draft._Said()
    said.tracks = score["tracks"]
    draft._first_mix(said, song(), score)
    assert len(asked) == len(drops(score)) > 1
    assert asked[0] is None and set(asked[1:]) == {("pad.1", ("C3", "C5"))}


def test_a_slow_machine_gets_the_same_score_and_the_time_is_named(monkeypatch):
    def run(step: float):
        renders, asked = _settled(monkeypatch, [{"track": "kick", "level_db": -2.0, "step": "level"}]), []
        monkeypatch.setattr(draft, "MIX", draft._first_mix, raising=False)
        clock = [0.0]

        def monotonic():
            clock[0] += step
            return clock[0]

        monkeypatch.setattr(draft, "time", SimpleNamespace(monotonic=monotonic))
        got = drafted(offers=proposer(asked))
        monkeypatch.undo()
        return got, len(renders), len(asked)

    quick, slow = run(0.001), run(1000.0)
    assert json.dumps(slow[0]["score"]) == json.dumps(quick[0]["score"]) and slow[1:] == quick[1:] and slow[1] > 0
    late = [x for x in slow[0]["not_known"] if x["what"] == "time"]
    assert len(late) == 1 and "over its 10 minutes" in late[0]["why"]
    assert not [x for x in quick[0]["not_known"] if x["what"] == "time"]


@pytest.mark.parametrize("k", [0.5, 2])
def test_a_stretched_drop_line_still_begins_on_the_drop_s_first_bar(k):
    """A song taken in double or half time: the take stays in song bars and lasts ``k`` remix bars a song bar."""
    onset = 1 + 10 / k                                    # the line begins on a bar line of the recounted song
    material = SimpleNamespace(bpm=90.0, phrases=[(onset, onset + 4 / k)])
    take = {"part": "voice", "take": [onset - 0.25 / k, onset + 4 / k], "at": 52.75, "stretch": k}
    plan = {"sections": [{"kind": "drop", "from": 49, "to": 65, "takes": [take]}]}
    draft._on_the_one(material, plan)
    rows = plan["sections"][0]["takes"]
    first = rows[0]
    assert first["at"] + (onset - first["take"][0]) * k == pytest.approx(49, abs=0.002)
    assert len(rows) > 1 and all(t["stretch"] == k for t in rows)
    for t in rows[1:]:                                     # what comes again starts on a remix bar and ends in the drop
        assert t["at"] == pytest.approx(round(t["at"]), abs=1e-3)
        assert t["at"] + (t["take"][1] - t["take"][0]) * k <= 65 + 2e-3
        assert t["take"][0] == pytest.approx(onset, abs=2e-3)


def three_builds():
    """A plan with builds of 8, 12 and 12 bars, each before its drop."""
    rows, at = [], 1
    for kind, long in (("verse", 16), ("build", 8), ("drop", 16), ("build", 12), ("drop", 16), ("build", 12), ("drop", 16)):
        rows.append({"name": kind, "kind": kind, "from": at, "to": at + long,
                     "takes": [{"part": "voice", "take": [1, 1 + long], "at": at}] if kind == "verse" else []})
        at += long
    return {"sections": rows}


def built(at, long):
    return {"build": {"kind": "snare", "from": at, "drop_at": at + long, "ingredients": ["snare"], "fx": [], "chops": {},
                      "tracks": [{"name": f"b{at} roll", "sound": "snare.tight", "play": [{"pattern": "x...x...x...x...", "from": at,
                                                                                           "to": at + long}]}]},
            "said": "level swing 5 dB", "not_like": []}


def build_into(plan, offers):
    said, score = draft._Said(), {"style": "club", "bpm": 125.0, "fx": [], "chops": {}}
    draft._builds(said, song(), plan, score, [], offers, 0)
    return said


def test_every_build_section_is_asked_for_at_its_own_length():
    asked = []

    def offers(material, first, music_bar, second=0, builds=None, **more):
        asked.extend(builds)
        return [built(at, long) for at, long, _, _ in builds[:2]], [], None           # none for the third

    said = build_into(three_builds(), offers)
    assert [(at, long) for at, long, _, _ in asked] == [(17, 8), (41, 12), (69, 12)]
    assert all(1 <= bar <= song().bars + 1 - long for _, long, bar, _ in asked)
    assert [t["name"] for t in said.tracks] == ["b17 roll", "b41 roll"]
    assert [(x["what"], "no build written" in x["why"]) for x in said.not_known] == [("build at bar 69", True)]


def test_a_build_shorter_than_its_section_and_a_missing_one_are_named():
    def offers(material, first, music_bar, second=0, bars=8, **more):                 # the proposer of today: two, one length
        return [built(first, bars), built(second, bars)], [], None

    def old(material, first, music_bar, second=0, bars=8, second_music_bar=0, style="", bpm=0, beat=None):
        return offers(material, first, music_bar, second, bars)

    said = build_into(three_builds(), old)
    why = {x["what"]: x["why"] for x in said.not_known}
    assert set(why) == {"build at bar 41", "build at bar 69"}
    assert "8 bars in a section of 12" in why["build at bar 41"] and "no build written" in why["build at bar 69"]


def test_a_build_nothing_is_offered_for_carries_the_kick_and_clap_to_its_last_bar():
    def offers(material, first, music_bar, second=0, builds=None, **more):
        raise ValueError("no build passes on this song")

    said, score = draft._Said(), {"style": "club", "bpm": 125.0, "fx": [], "chops": {}}
    kick = said.add({"name": "kick", "sound": "kick.punch", "play": [{"pattern": "X...X...X...X...", "from": 25, "to": 41}]})
    said.add({"name": "groove hats", "sound": "hat.soft", "play": [{"pattern": "..x...x...x...x.", "from": 25, "to": 41}]})
    draft._builds(said, song(), three_builds(), score, [], offers, 0)
    tracks = {t["name"]: t for t in said.tracks}
    assert [(q["from"], q["to"]) for q in tracks[kick]["play"]] == [(25, 41), (17, 24), (41, 52), (69, 80)]
    assert [(q["from"], q["to"]) for q in tracks["groove hats"]["play"]] == [(25, 41)]
    assert [x["why"] for x in said.not_known] == ["no build passes on this song"] + [
        "no build written: the kick and clap carry these bars to the last"] * 3


def test_an_offer_with_a_fault_is_written_and_the_fault_said():
    def offers(material, first, music_bar, second=0, builds=None, **more):
        return [{**built(at, long), "fault": "falls 27 dB"} for at, long, _, _ in builds], [], None

    said = build_into(three_builds(), offers)
    assert len(said.tracks) == 3 and [x["why"].endswith("falls 27 dB") for x in said.not_known] == [True] * 3


def test_a_short_loop_of_the_singer_where_he_hardly_sings_is_left_out(monkeypatch):
    monkeypatch.setattr(draft.hook_part, "sung_there", lambda material, a, b: a != 53)
    said = draft._Said()
    build = {"name": "build 1", "kind": "build", "from": 17, "to": 25, "plays": [], "takes": [
        {"part": "voice", "take": [53, 54], "at": 17}, {"part": "voice", "take": [53, 53.5], "at": 18},
        {"part": "voice", "take": [61, 62], "at": 19}]}
    draft._takes(said, {"sections": [build]}, song())
    assert [p["take"] for t in said.tracks for p in t["play"]] == [[61, 62]]
    assert [(x["what"], "hardly sings" in x["why"]) for x in said.not_known] == [("loop of the singer at bar 17", True)]


def test_only_pieces_of_a_bar_or_less_are_called_chops():
    said = draft._Said()
    drop = {"name": "drop", "kind": "drop", "from": 17, "to": 25, "plays": [], "takes": [
        {"part": "voice", "take": [9, 15], "at": 17}, {"part": "voice", "take": [9, 10], "at": 23},
        {"part": "voice", "take": [9, 9.5], "at": 24}]}
    draft._takes(said, {"sections": [drop]})
    got = {t["name"]: [p["at"] for p in t["play"]] for t in said.tracks}
    assert got == {"voice in drops": [17], "voice chops": [23, 24]}


def test_a_chord_outside_the_key_read_once_is_taken_as_misread():
    material = song()
    material.chords = sorted([*material.chords, [33.5, "Dbm"]])
    got = drafted(material=material)
    assert "Dbm" not in [c[1] for c in got["score"]["chords"]]
    assert [x["why"] for x in got["not_known"] if x["what"] == "chords"] == [
        "song bar 33.5 reads Dbm, outside G minor and seldom heard: taken as misread, the chord before it is held"]
    assert material.chords != [] and ["Dbm"] == [c[1] for c in material.chords if c[1] == "Dbm"]     # the song's own is left


def test_a_written_note_is_judged_where_it_sounds_and_left_out_when_not_heard_there():
    """A build's pulse takes its chords from another place of the song: what is the song's own there may not be here."""
    material = _keyed(sung={5: (62, 66, 69)}, chords=[[1, "Am"], [5, "D"]])          # F sharp is heard in song bar 5 only
    clip = lambda at, *pitches: {"notes": [[1, 1, 16, x] for x in pitches], "bars": 1, "from": at, "to": at + 1}
    score = {"bars": 32, "tracks": [
        {"name": "song", "part": "melody", "play": [{"take": [1, 33], "at": 1}]},
        {"name": "pulse", "sound": "keys.organ", "play": [clip(5, "D4", "F#4", "A4"), clip(9, "D4", "F#4", "A4"), clip(10, "F#4")]},
        {"name": "kick", "sound": "hit.kick_house", "play": [clip(9, "F#2")]}]}
    said = draft._Said()
    draft._only_heard(said, material, score)
    pulse = score["tracks"][1]["play"]
    assert [[n[3] for n in p["notes"]] for p in pulse] == [["D4", "F#4", "A4"], ["D4", "A4"]]    # a clip left empty is gone
    assert score["tracks"][2]["play"] == [clip(9, "F#2")]                                        # a drum is no note
    assert said.choices[-1]["tracks"] == ["pulse"] and "2 notes" in said.choices[-1]["answer"]


def test_a_chord_note_out_of_key_that_the_song_does_not_sound_is_not_written():
    """Held chords, pads and build pulses are all written from these: an open fifth where the third is out and unheard."""
    said = draft._Said()
    material = _keyed(chords=[[1, "Am"], [5, "D"], [9, "Am6"], [13, "E/F#"], [15, "G7"], [17, "Am"]])
    got = draft._in_key(said, material)
    assert got.chords == [[1, "Am"], [5, "D5"], [9, "Am"], [13, "E"], [15, "G7"], [17, "Am"]]
    assert material.chords[1] == [5, "D"]                                              # the song's own reading is left
    assert any("D5 for D" in c["answer"] for c in said.choices)


def test_a_chord_note_out_of_key_stays_in_the_bars_the_song_really_sounds_it():
    material = _keyed(sung={5: (62, 66, 69), 6: (62, 66, 69)}, chords=[[1, "Am"], [5, "D"], [9, "Am"]])
    got = draft._in_key(draft._Said(), material)
    assert got.chords == [[1, "Am"], [5, "D"], [7, "D5"], [9, "Am"]]


def test_chords_are_left_where_no_twelve_note_key_is_read():
    material = _keyed(chords=[[1, "D"]], maqam="bayati")
    assert draft._in_key(draft._Said(), material).chords == [[1, "D"]]


def test_a_chord_outside_the_key_that_the_song_holds_is_kept():
    material = song()
    material.chords = [[b, "Dbm" if 9 <= b < 41 else name] for b, name in material.chords]
    said = draft._Said()
    assert draft._heard_in_key(said, material).chords == material.chords and said.not_known == []


def test_the_style_s_rules_read_a_score_that_holds_a_rhythm_track():
    score = drafted("afro_house")["score"]
    score["tracks"].append({"name": "saidi layer", "rhythm": "saidi", "play": [{"from": 9, "to": 17}]})
    assert isinstance(style_rules.faults({**score, "why": "asked"}, song()), list)


def test_every_piece_of_the_recording_the_draft_writes_plays_on_the_song_s_grid(monkeypatch):
    real = draft.forms.plan

    def plan(name, material, length=None, bpm=None, **more):
        made = real(name, material, length, bpm, **more)
        drop = next(s for s in made["sections"] if s["kind"] == "drop")
        drop["voice"] = "hook-lines"
        drop["takes"] = [{"part": "voice", "take": [11.85, 16], "at": drop["from"] + 1.85},     # the line is trimmed to 12
                         {"part": "voice", "take": [101.75, 104.5], "at": drop["from"] + 5.75},
                         {"part": "music", "take": [31.975, 32], "at": drop["from"] + 7.975},  # slivers, off the sixteenths
                         {"part": "music", "take": [18.952, 19], "at": drop["from"] + 8.952},
                         {"part": "music", "take": [24, 24.04], "at": drop["from"] + 9}]
        return made

    monkeypatch.setattr(draft.forms, "plan", plan)
    score = drafted()["score"]
    assert playable(score, song()) == []
    pieces = [(t["name"], p["take"]) for t in score["tracks"] if "part" in t for p in t["play"] if "take" in p]
    assert all(b - a >= 1 / 16 - 1e-9 for _, (a, b) in pieces)
    assert all(abs(x * 16 - round(x * 16)) < 1e-6 for t in score["tracks"] if t.get("part") == "music" for p in t["play"]
               if "take" in p for x in p["take"])                          # the music's edges lie on the song's sixteenths


def test_the_kick_is_chosen_without_writing_the_bass_line_first(monkeypatch):
    written, asked = [], []
    real = draft.bass_line.written_out
    monkeypatch.setattr(draft.bass_line, "written_out", lambda score, material: written.append(1) or real(score, material))

    def chooser(key, chords, bpm, style, bass, line, material):
        asked.append((bass, line))
        return kick(key, chords, bpm, style, bass, line, material)

    draft.draft(song(), "club", FORM, kick=chooser, offers=proposer([]))
    assert written == [] and asked == [("bass.sub", None)]


def test_the_style_s_rules_read_the_bass_once_and_the_last_step_asks_them_once(monkeypatch):
    read, asked, real_bass, real = [], [], style_rules.bass_line, style_rules.faults
    monkeypatch.setattr(draft.style_rules, "bass_line", lambda material: read.append(1) or real_bass(material))
    monkeypatch.setattr(draft.style_rules, "faults", lambda score, material, **more: asked.append(more) or real(score, material, **more))
    drafted("house")
    assert read == [1] and len(asked) <= 4                 # the builds' harmony, the doubling, the pad, and once for the rest
    assert all("line" in more for more in asked)


def test_a_build_s_take_that_carries_the_old_drums_is_left_out():
    def offers(material, first, music_bar, second=0, **more):
        bed = {"name": f"b{first} bed", "part": "music", "play": [{"take": [9, 13], "at": first}]}
        return [{"build": {"kind": "bed", "from": first, "ingredients": [], "fx": [], "chops": {}, "tracks": [bed]},
                 "said": "a bed", "not_like": []}], [], None

    material = song()
    material.clean_take = lambda part, a, b, highpass=None: None if part == "music" and (a, b) == (9, 13) else (a, b)
    got = drafted("house", material, offers=offers)
    assert not [t for t in got["score"]["tracks"] if t["name"].endswith("bed")]
    assert any("old drums" in x["why"] for x in got["not_known"])


def test_a_drum_row_that_names_a_level_plays_at_it(monkeypatch):
    real = styles.Style.patterns

    def patterns(self, role, *a, **k):
        found = real(self, role, *a, **k)
        return [SimpleNamespace(**{**vars(p), "level": -4.0}) for p in found] if role == "snare" else found

    monkeypatch.setattr(styles.Style, "patterns", patterns)
    score = drafted()["score"]
    assert track(score, "clap")["level"] == -4.0
    assert "level" not in track(score, "kick") or track(score, "kick")["level"] != -4.0


# ---- the draft's own end: its studio's rules over what it hands out (the lead, 2 January 2027) -----------------------------------

def test_what_the_first_mix_adds_against_the_style_s_rules_is_said_and_handed_out_with_the_score(monkeypatch):
    def spoil(said, material, score):                   # a first mix adds layers after the rules were asked
        hook = next(t for t in score["tracks"] if t["name"] == "hook")
        score["tracks"].append({"name": "hook rough", "part": hook["part"], "role": "lead", "level": 0.0,
                                "strip": [{"kind": "saturation", "drive_db": 12}], "play": [dict(p) for p in hook["play"]]})

    monkeypatch.setattr(draft, "MIX", spoil)
    got = drafted(asked="the test")
    assert any("hook rough" in x and "saturation" in x for x in got["broken"])
    assert any(x["tool"] == "style_rules" and "hook rough" in x["why"] for x in got["not_known"])
    assert "hook rough" in draft.told(got)


def test_what_the_draft_lays_of_the_song_s_music_is_read_as_it_is_laid():
    """After the edges are on the grid: the check reads the take that is written, not the pieces it was judged in."""
    material = song()
    material.take_drums = lambda part, a, b, highpass=None: {"state": "ok" if (highpass or 0) >= 180 else "fault"}
    said = draft._Said()
    under = {"name": "break 1", "kind": "break", "from": 41, "to": 49, "plays": ["song"], "takes": [{"part": "music", "take": [25, 33], "at": 41}]}
    draft._takes(said, {"sections": [under]}, material)
    assert [(t["name"], t["strip"]) for t in said.tracks] == [("song under him above 180 Hz", [{"kind": "eq", "highpass": 180}])]
    material.take_drums = lambda part, a, b, highpass=None: {"state": "fault"}
    material.old_hits = lambda a, b, part="voice": []
    said = draft._Said()
    draft._takes(said, {"sections": [under]}, material)
    assert not said.tracks and [x["why"] for x in said.not_known] == [
        "song bars 25 to 33 of the song's music hold old drums under every high-pass: left out there"]
