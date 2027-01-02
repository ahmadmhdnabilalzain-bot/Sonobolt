"""Whole-song forms as data (DJAI-683, 712; row 5 of the producer's board): read from measured remixes, fitted to a song."""
from collections import Counter
from types import SimpleNamespace

import numpy as np
import pytest

from djai.lean.producer import forms, style_rules, styles

HELD = "verses held back"


def song(lines=30, played=True, bars=120):
    """A song as a form reads it: singing from bar 9, a line every three bars, a chorus at 25 and 73, a played hook at 5."""
    places = [{"places": [[9 + 3 * k, 11.5 + 3 * k]], "text": ""} for k in range(lines)]
    hook = SimpleNamespace(part="melody" if played else "voice", bars=4, where=[5, 81], from_=5)
    tunes = {"hook": hook, **({"riff": hook} if played else {})}
    sections = [{"name": "chorus 1", "kind": "chorus", "from": 25, "to": 33}, {"name": "chorus 2", "kind": "chorus", "from": 73, "to": 81}]
    phrases = [p["places"][0] for p in places]

    def kept(ranges):
        got = sum(any(x <= a + 0.5 and y >= b - 0.5 for x, y in ranges) for (a, b) in phrases)
        return {"lines": got / len(phrases)}

    return SimpleNamespace(bpm=124.0, bars=bars, parts=["voice", "music", "melody", "drums", "bass"], tunes=tunes, sections=sections,
                           phrases=phrases, lyrics={"lines": places}, loops=[], kept=kept, song=None)


# ---------------------------------------------------------------- the data
def test_the_data_file_is_sound():
    assert forms.problems() == [] and len(forms.names()) >= 4


def test_the_released_remix_s_form_is_the_one_read():
    held = forms.form(HELD)
    assert [(s.job, s.bars) for s in held.sections] == [
        ("mix-in", 8), ("hook", 8), ("verse", 16), ("ride", 6), ("build", 8), ("drop-chops", 6), ("drop-sung", 10), ("verse", 13), ("build", 8),
        ("drop-chops", 6), ("drop-sung", 10), ("hook", 9), ("mix-out", 8)]
    assert sum(s.bars for s in held.sections) == 116 and "by 93 s" in held.source    # its first verse cut to the latest first drop
    assert "bass" in held.sections[2].plays and held.sections[4].build
    assert "written as 8" in held.source                          # the release's 4 bars of build, at the owner's least


def test_every_build_is_of_eight_bars_or_more_in_every_cut():
    for name in forms.names():
        for length in forms.LENGTHS:
            short = [s.bars for s in forms.adapt(forms.form(name), length) if s.job == "build" and s.bars < 8]
            assert not short, (name, length, short)
    data = forms.read()
    next(s for s in data["forms"][0]["sections"] if s["job"] == "build")["bars"] = 4
    assert any("a build is of 8 bars or more" in p for p in forms.problems(data))


def test_the_low_end_runs_under_the_singer_in_every_form():
    """A section that is sung or has a kick holds the bass, unless it says why not; a build may lose it (its last bars)."""
    for name in forms.names():
        for s in forms.form(name).sections:
            if s.job not in ("mix-in", "mix-out", "intro", "outro", "build") and (s.voice != "none" or "kick" in s.plays):
                assert "bass" in s.plays or s.why, (name, s.job)
    data = forms.read()
    data["forms"][0]["sections"][2]["plays"] = ["song"]
    assert any("no bass" in p for p in forms.problems(data))
    data["forms"][0]["sections"][2]["why"] = "a naked line before the chorus, as the release has it"
    assert forms.problems(data) == []


def test_every_section_has_a_job_and_a_repeated_job_says_what_is_new():
    for name in forms.names():
        seen = set()
        for s in forms.form(name).sections:
            assert s.job in forms.JOBS and (s.job not in seen or s.new), (name, s.job)
            seen.add(s.job)


@pytest.mark.parametrize("break_it, said", [
    (lambda f: f["sections"][8].pop("new"), "says nothing new"),
    (lambda f: f["sections"][0].update(bars=4), "mix-in of 8 bars or more"),
    (lambda f: f["sections"][1].update(job="party"), "job"),
    (lambda f: f["sections"][2].update(voice="rap"), "voice"),
    (lambda f: f.update(length="long"), "length"),
])
def test_a_wrong_form_is_caught(break_it, said):
    data = forms.read()
    break_it(data["forms"][0])
    assert any(said in p for p in forms.problems(data)), forms.problems(data)


# ---------------------------------------------------------------- lengths
def test_a_radio_cut_has_no_mix_and_is_short():
    radio = forms.adapt(forms.form(HELD), "radio")
    assert radio[0].job == "intro" and radio[0].bars == 4 and radio[-1].job == "outro" and radio[-1].bars == 4
    assert sum(s.bars for s in radio) <= 80 and any(s.job.startswith("drop") for s in radio)


def test_an_extended_cut_makes_longer_mixes():
    long = forms.adapt(forms.form(HELD), "extended")
    assert long[0].job == "mix-in" and long[0].bars == 16 and long[-1].bars == 16
    assert forms.adapt(forms.form(HELD), "full") == list(forms.form(HELD).sections)


# ---------------------------------------------------------------- fitted to a song
def voices(plan, job=None):
    return [t for s in plan["sections"] if job is None or s["job"] == job for t in s["takes"] if t["part"] == "voice"]


def test_a_plan_keeps_the_song_s_order_and_its_beat():
    plan = forms.plan(HELD, song())
    long = [t for s in plan["sections"] if s["job"] in ("verse", "ride") for t in s["takes"] if t["part"] == "voice"]
    assert [t["take"][0] for t in long] == sorted(t["take"][0] for t in long)
    assert all(a["take"][1] <= b["take"][0] + 1e-9 for a, b in zip(long, long[1:]))
    for s in plan["sections"]:
        for t in s["takes"]:
            a, b = t["take"]
            assert s["from"] <= t["at"] and t["at"] + (b - a) <= s["to"] + 1e-9, (s["name"], t)
            assert abs((t["at"] - a) % 1) < 1e-9 or abs((t["at"] - a) % 1 - 1) < 1e-9, "the take keeps its place in the bar"
    assert plan["bars"] == plan["sections"][-1]["to"] - 1 and plan["sections"][0]["from"] == 1


def test_a_plan_keeps_seven_in_ten_of_the_lines_and_says_what_it_did():
    assert forms.plan(HELD, song())["kept"] >= 0.7
    long = forms.plan(HELD, song(lines=40, bars=140))
    assert long["kept"] >= 0.7 and any("longer" in n for n in long["notes"])


def test_the_sung_sections_take_words_not_the_song_s_instrumentals_or_repeats():
    material = song(lines=24, bars=200)
    for line, places in enumerate(material.lyrics["lines"][4:], 4):        # a long instrumental early in the song
        a, b = places["places"][0]
        places["places"] = [[a + 20, b + 20]]
        material.phrases[line] = [a + 20, b + 20]
    material.lyrics["lines"][0]["places"].append([130, 132.5])              # and a line that comes back
    plan = forms.plan(HELD, material)
    sung = [t["take"] for t in voices(plan, "verse") + voices(plan, "ride")]
    for a, b in sung:
        covered = sum(max(0, min(b, y) - max(a, x)) for x, y in material.phrases)
        assert b - a - covered <= 3, (a, b, sung)
    assert not any(a <= 130 and b >= 132.5 for a, b in sung), "a line once sung is not sung again"
    assert plan["kept"] >= 0.7


def test_a_played_hook_is_taken_from_the_recording_and_a_sung_one_from_the_singer():
    played, sung = forms.plan(HELD, song()), forms.plan(HELD, song(played=False))
    first = next(s for s in played["sections"] if s["job"] == "hook")
    assert {"part": "melody", "take": [5, 9], "at": first["from"]} in first["takes"]      # the recording
    assert not [t for s in sung["sections"] for t in s["takes"] if t["part"] == "melody" and "song" not in s["plays"]]
    assert any("sung hook" in n for n in sung["notes"])


def test_a_section_that_plays_the_song_says_which_bars_of_it():
    """The song's own instruments under the singer are the same song bars as their take; where nobody sings, the hook's."""
    for name in forms.names():
        for s in forms.plan(name, song())["sections"]:
            if "song" not in s["plays"]:
                continue
            voice = [(t["take"], t["at"]) for t in s["takes"] if t["part"] == "voice"]
            under = [(t["take"], t["at"]) for t in s["takes"] if t["part"] == "melody"]
            assert under and (s["voice"] in ("loop", "chops") or all(x in under for x in voice)), (name, s["name"], s["takes"])


def test_takes_end_at_breaths_where_the_voice_can_be_read(monkeypatch):
    from djai.lean.producer import voice

    material = song()
    material.song = object()
    monkeypatch.setattr(voice, "cut_points", lambda song_: [])
    monkeypatch.setattr(voice, "snap", lambda song_, a, b: (a + 0.25, b - 0.25))
    long = [t for t in voices(forms.plan(HELD, material), "verse")]
    assert long and all(t["take"][0] % 1 == 0.25 and abs((t["at"] - t["take"][0]) % 1) < 1e-9 for t in long)


def test_takes_begin_and_end_where_the_singer_breathes(monkeypatch):
    from djai.lean.producer import voice

    breaths = [8.5 + 4 * k for k in range(40)]
    material = song()
    material.song = object()
    monkeypatch.setattr(voice, "cut_points", lambda song_: breaths)
    monkeypatch.setattr(voice, "snap", lambda song_, a, b: (a, b))
    first = voices(forms.plan(HELD, material), "verse")[0]          # the run begins at a breath and is cut at one
    assert first["take"][0] in breaths and first["take"][1] in breaths, first


def test_drops_with_the_singer_take_the_chorus_lines():
    takes = voices(forms.plan(HELD, song(lines=8)), "drop-sung")       # a song that needs no more room for its lines
    assert takes and all(25 <= t["take"][0] < 33 or 73 <= t["take"][0] < 81 for t in takes)


# ---------------------------------------------------------------- no section without something of its own
def score_(second: dict, kind="drop"):
    drums = {"name": "kick", "sound": "kick.punch", "play": [{"pattern": "X...X...X...X...", "from": 1, "to": 25}]}
    first = {"name": "stabs", "sound": "chords.supersaw", "play": [{"notes": [[1, 3, 2, "A3"]], "bars": 1, "from": 1, "to": 9},
                                                                 {"notes": [[1, 3, 2, "A3"]], "bars": 1, "from": 17, "to": 25}]}
    sections = [{"name": "one", "kind": kind, "from": 1, "to": 9, "energy": 1}, {"name": "gap", "kind": "break", "from": 9, "to": 17, "energy": 0.3},
                {"name": "two", "kind": kind, "from": 17, "to": 25, "energy": 1}]
    return {"style": "house", "bpm": 124, "bars": 24, "sections": sections, "tracks": [drums, first, *([second] if second else [])]}


def test_the_same_job_again_with_nothing_new_is_a_fault():
    got = forms.faults(score_(None))
    assert len(got) == 1 and "'two' (bars 17 to 25)" in got[0] and "'one'" in got[0] and "nothing new" in got[0]
    assert set(got) <= set(style_rules.faults(score_(None), song()))          # said beside the style's own rules


@pytest.mark.parametrize("second", [
    {"name": "clap", "sound": "clap.tight", "play": [{"pattern": "....X.......X...", "from": 17, "to": 25}]},
    {"name": "voice", "part": "voice", "play": [{"take": [40, 44], "at": 17}]},
])
def test_a_new_layer_or_new_words_are_something_new(second):
    assert forms.faults(score_(second)) == []


def test_one_crash_is_not_something_new():
    score = score_(None)
    score["fx"] = [{"kind": "crash", "at": 17}]
    assert forms.faults(score)


def test_the_same_line_again_is_not_new():
    voice = {"name": "voice", "part": "voice", "play": [{"take": [40, 44], "at": 1}, {"take": [40, 44], "at": 17}]}
    assert forms.faults(score_(voice))


# ---------------------------------------------------------------- styles and the tool
def test_the_club_style_names_its_forms():
    assert styles.style("club").forms[0] == HELD and set(styles.style("club").forms) <= set(forms.names())
    assert HELD in styles.manual("club")
    import tomllib

    data = tomllib.loads((styles.FOLDER / "club.toml").read_text(encoding="utf-8"))
    data["forms"] = ["polka"]
    assert any("polka" in p for p in styles.problems(data))


def test_the_tool_lists_the_forms_and_fits_one():
    listed = forms.tool(song())
    assert all(name in listed for name in forms.names())
    text = forms.tool(song(), name=HELD, length="radio", bpm=128)
    assert "radio" in text and "drop-sung" in text and '"take"' in text and "% of the song's singing" in text and '"bass_line": true' in text
    with pytest.raises(ValueError, match="no form"):
        forms.tool(song(), name="polka")


def test_a_bar_a_hair_short_of_whole_is_the_whole_bar():
    """Sums of sixteenths come out a hair under: the take must not lose a bar by it."""
    got = forms._take("music", 98.062, 98.062 + (168 - 167.062), 167.9999999999)
    assert got["take"] == [98.062, 99] and got["at"] == 168


# ---------------------------------------------------------------- no take is offered that holds the song's old drums
def drummed(fault=(), unsure=(), repeats=None, **more):
    """A song whose instrument parts hold old drums over these song bars; ``repeats``: ``{(a, b): the clean place}``."""
    material = song(**more)

    def take_drums(part, a, b, highpass=0.0):
        for state, spans in (("fault", fault), ("unsure", unsure)):
            if part != "voice" and any(a < y and b > x for x, y in spans):
                return {"state": state, "share": 0.12}
        return {"state": "ok", "share": 0.0}

    def clean_take(part, a, b, highpass=0.0):
        if take_drums(part, a, b)["state"] == "ok":
            return a, b
        return (repeats or {}).get((a, b))

    material.take_drums, material.clean_take = take_drums, clean_take
    return material


def instruments(plan):
    return [(s, t) for s in plan["sections"] for t in s["takes"] if t["part"] != "voice"]


def test_a_song_with_no_old_drums_is_planned_as_before():
    got, before = forms.plan(HELD, drummed()), forms.plan(HELD, song())
    assert [s["takes"] for s in got["sections"]] == [s["takes"] for s in before["sections"]]
    assert not any(s["instead"] for s in got["sections"])


def test_no_instrument_take_the_check_would_refuse_is_ever_written():
    material = drummed(fault=[(5, 9), (20, 60)])
    for name in forms.names():
        for length in forms.LENGTHS:
            bad = [t for _, t in instruments(forms.plan(name, material, length)) if material.take_drums(t["part"], *t["take"])["state"] == "fault"]
            assert not bad, (name, length, bad)


def test_the_same_music_from_a_clean_place_is_taken_first_and_said():
    plan = forms.plan(HELD, drummed(fault=[(5, 9)], repeats={(5, 9): (81, 85)}))
    hook = next(s for s in plan["sections"] if s["job"] == "hook")
    assert [(t["take"], t["at"]) for t in hook["takes"] if t["part"] == "melody"][:1] == [([81, 85], hook["from"])]
    assert any("song bars 81 to 85" in line and "in place of 5 to 9" in line and "12%" in line for line in hook["instead"])


def test_the_hook_with_no_clean_place_is_played_on_a_recorded_instrument():
    plan = forms.plan(HELD, drummed(fault=[(5, 9), (81, 85)]))
    hook = next(s for s in plan["sections"] if s["job"] == "hook")
    assert not [t for t in hook["takes"] if t["part"] == "melody"]
    said = " ".join(hook["instead"])
    assert "on a recorded instrument" in said and f'{{"tune": "hook", "from": {hook["from"]}, "to": ' in said
    assert "on a recorded instrument" in forms.tool(drummed(fault=[(5, 9), (81, 85)]), name=HELD)


def test_under_the_singer_a_dirty_stretch_with_no_clean_place_leaves_our_pad_and_bass():
    plan = forms.plan(HELD, drummed(fault=[(9, 120)]))
    verse = next(s for s in plan["sections"] if s["job"] == "verse")
    assert not [t for t in verse["takes"] if t["part"] != "voice"] and [t for t in verse["takes"] if t["part"] == "voice"]
    assert any("our own pad" in line and "bass" in line for line in verse["instead"]) and not any("tune" in x for x in verse["instead"])


def test_only_the_dirty_stretch_of_a_long_take_is_given_up():
    plan = forms.plan(HELD, drummed(fault=[(17, 19)]))
    verse = next(s for s in plan["sections"] if s["job"] == "verse")
    left = [t["take"] for t in verse["takes"] if t["part"] != "voice"]
    assert left and not any(a < 19 and b > 17 for a, b in left) and any(b <= 17 for _, b in left) and any(a >= 19 for a, _ in left)


def test_an_unsure_stretch_with_no_clean_place_stays_and_says_so():
    plan = forms.plan(HELD, drummed(unsure=[(9, 120)]))
    verse = next(s for s in plan["sections"] if s["job"] == "verse")
    assert [t for t in verse["takes"] if t["part"] != "voice"] and any("listen" in line for line in verse["instead"])


# ---------------------------------------------------------------- shapes read from seven released remixes: forms, not laws
SUNG_FIRST, HOOK_BAR = "sung drop, then played drop", "one hook bar in the drop"


def drops(plan):
    return [s for s in plan["sections"] if s["kind"] == "drop"]


def sung(section):
    return [t for t in section["takes"] if t["part"] == "voice"]


def test_the_released_shapes_are_forms_that_say_how_many_showed_them():
    for name in (SUNG_FIRST, HOOK_BAR):
        made = forms.form(name)
        assert "seven released remixes" in made.source and " of " in made.words, name
        for job in ("mix-in", "mix-out"):                                           # a long way in and out
            assert sum(s.bars for s in made.sections if s.job == job) >= 16, (name, job)
        assert all("no bass" in s.why for s in made.sections if s.job == "build"), name


def test_the_singer_sings_on_over_the_first_drop_and_the_second_is_played():
    first, second = drops(forms.plan(SUNG_FIRST, song()))
    assert "kick" in first["plays"] and sum(t["take"][1] - t["take"][0] for t in sung(first)) >= 8
    assert not sung(second) and second["takes"]


def test_a_drop_holds_one_hook_bar_at_its_seventh_and_then_a_sung_bar_every_second():
    plan = forms.plan(HOOK_BAR, song())
    quiet = [s for s in drops(plan) if s["voice"] == "hook-bar" and s["to"] - s["from"] == 8]
    turns = [s for s in drops(plan) if s["job"] == "turn"]
    every = [s for s in drops(plan) if s["voice"] == "every-second"]
    assert quiet and all([(t["at"], t["take"][1] - t["take"][0]) for t in sung(s)] == [(s["from"] + 6, 1)] for s in quiet)
    assert turns and all([t["at"] for t in sung(s)] == [s["from"]] and "bass" not in s["plays"] for s in turns)
    assert every
    for s in every:
        assert [t["at"] - s["from"] for t in sung(s)] == [1, 3, 5, 7]
        bars = [t["take"][0] for t in sung(s)]
        assert bars == list(range(bars[0], bars[0] + 4))                              # the chorus in its own order


def test_the_club_style_offers_the_released_shapes():
    assert {SUNG_FIRST, HOOK_BAR} <= set(styles.style("club").forms)


# ---------------------------------------------------------------- every drop has its own build
def drop_groups(sections):
    """``(the job before each run of drop sections, its first job)``."""
    out = []
    for k, s in enumerate(sections):
        if forms.JOBS[s.job] == "drop" and (k == 0 or forms.JOBS[sections[k - 1].job] != "drop"):
            out.append((sections[k - 1] if k else None, s))
    return out


def test_no_form_is_offered_with_a_drop_that_has_no_build_of_its_own():
    offered = {*forms.names(), *(name for style in styles.names() for name in styles.style(style).forms)}
    assert len(offered) >= 7
    for name in sorted(offered):
        for length in forms.LENGTHS:
            groups = drop_groups(forms.adapt(forms.form(name), length))
            assert groups, (name, length)
            for before, drop in groups:
                assert before is not None and before.job == "build" and before.bars >= 8, (name, length, drop.job)


def test_a_build_is_of_another_kind_than_the_one_before_it():
    from djai.lean.producer import buildups

    for name in forms.names():
        for length in forms.LENGTHS:
            kinds = [s.build_kind for s in forms.adapt(forms.form(name), length) if s.job == "build"]
            assert all(k in buildups.KINDS for k in kinds) and all(a != b for a, b in zip(kinds, kinds[1:])), (name, length, kinds)


def test_a_form_that_breaks_the_build_rule_is_wrong():
    data = forms.read()
    sections = next(f for f in data["forms"] if f["name"] == "built drops")["sections"]
    builds = [s for s in sections if s["job"] == "build"]
    builds[1]["build_kind"] = builds[0]["build_kind"]
    assert any("another kind" in p for p in forms.problems(data))
    sections.remove(builds[1])
    assert any("has no build of its own" in p for p in forms.problems(data))


def test_the_tool_says_which_kind_each_build_is():
    text = forms.tool(song(), name="built drops")
    assert "build_up kind \"loop\"" in text and "build_up kind \"chord_pulse\"" in text


def test_every_club_arrangement_has_a_build_before_every_drop():
    for arrangement in styles.style("club").arrangements:
        kinds = [s.kind for s in arrangement.sections]
        assert all(kinds[k - 1] in ("build", "drop") for k, kind in enumerate(kinds) if kind == "drop" and k), (arrangement.name, kinds)


# ---------------------------------------------------------------- a dirty take is high-passed before the recording is given up
def cut_material(clean_at, fault=((9, 120),), **more):
    """A stand-in whose dirty instrument parts read clean through a high-pass of ``clean_at`` Hz or more."""
    material = drummed(fault=fault, **more)
    raw = material.take_drums

    def take_drums(part, a, b, highpass=None):
        got = raw(part, a, b)
        return {"state": "ok", "share": 0.0} if got["state"] != "ok" and highpass and highpass >= clean_at else got

    material.take_drums = take_drums
    return material


@pytest.mark.parametrize("clean_at, hz", [(120, 120), (150, 180), (200, 250)])
def test_a_dirty_take_stays_on_its_own_track_with_the_lowest_high_pass_that_reads_clean(clean_at, hz):
    plan = forms.plan(HELD, cut_material(clean_at))
    verse = next(s for s in plan["sections"] if s["job"] == "verse")
    left = [t for t in verse["takes"] if t["part"] != "voice"]
    assert left and all(t["highpass"] == hz for t in left)
    assert not any("our own pad" in line for line in verse["instead"])
    text = forms.tool(cut_material(clean_at), name=HELD)
    assert f'{{"kind": "eq", "highpass": {hz}}}' in text and "own track" in text


def test_a_clean_repeat_comes_before_a_high_pass_and_a_clean_take_has_none():
    plan = forms.plan(HELD, cut_material(120, fault=[(5, 9)], repeats={(5, 9): (81, 85)}))
    hook = next(s for s in plan["sections"] if s["job"] == "hook")
    assert [t["take"] for t in hook["takes"] if t["part"] == "melody"][:1] == [[81, 85]]
    assert not any("highpass" in t for t in hook["takes"])


def test_where_no_high_pass_helps_the_order_goes_on():
    plan = forms.plan(HELD, cut_material(400))
    verse = next(s for s in plan["sections"] if s["job"] == "verse")
    assert not [t for t in verse["takes"] if t["part"] != "voice"] and any("our own pad" in line for line in verse["instead"])


def test_the_plan_counts_what_became_of_its_stretches():
    plan = forms.plan(HELD, cut_material(150, fault=[(17, 19)]))
    assert plan["stretches"]["high-passed at 180 Hz"] >= 1 and plan["stretches"]["as it is"] >= 1
    assert sum(plan["stretches"].values()) >= 10


# ---------------------------------------------------------------- the form tool offers no form its own check refuses
def plainly(plan) -> dict:
    """The dullest score a producer could write from a plan: one pattern a role, the same in every section that plays it, and
    the takes as the tool gives them. Whatever is new in a section has to come from the form itself."""
    roles = sorted({r for s in plan["sections"] for r in s["plays"] if r in ("kick", "snare", "hats", "percussion", "bass", "chords")})
    tracks = [{"name": role, "sound": role, "play": [{"pattern": "X...X...X...X...", "from": s["from"], "to": s["to"]}
                                                      for s in plan["sections"] if role in s["plays"]]} for role in roles]
    for part in ("voice", "melody", "music"):
        plays = [{k: v for k, v in t.items() if k not in ("part", "highpass")} for s in plan["sections"] for t in s["takes"] if t["part"] == part]
        tracks.append({"name": part, "part": part, "play": plays})
    fx = [{"kind": "riser", "from": s["from"], "to": s["to"]} for s in plan["sections"] if s["kind"] == "build"]
    return {"sections": [{k: s[k] for k in ("name", "kind", "from", "to", "energy")} for s in plan["sections"]], "tracks": tracks, "fx": fx}


@pytest.mark.parametrize("played", [True, False])
def test_no_form_the_tool_offers_has_a_section_doing_an_earlier_one_s_job_with_nothing_new(played):
    wrong = []
    for name in forms.names():
        for length in forms.LENGTHS:
            wrong += [(name, length, said) for said in forms.faults(plainly(forms.plan(name, song(played=played), length)))]
    assert not wrong, wrong


# ---------------------------------------------------------------- one count of the kept lyrics: the voice plan's
def test_the_forms_and_the_club_check_count_the_kept_lyrics_the_same_way(monkeypatch):
    from djai.lean.producer import voice_plan

    material = song()
    material.song = SimpleNamespace(audio={})                    # the voice itself can be read
    monkeypatch.setattr(voice_plan, "share", lambda song_, ranges: 0.61)
    assert forms.kept_share(material, [[9, 11]]) == 0.61
    score = {"style": "club", "bpm": 124, "bars": 16, "sections": [], "tracks": [], "why": "asked for"}
    assert any("keeps 61% of the song's singing" in f for f in style_rules.faults(score, material, line=np.zeros(0)))
    assert forms.kept_share(song(), [[9, 120]]) == 1.0           # a stand-in with no voice to read: its own count


# ---------------------------------------------------------------- what a high-pass cuts, our bass and pad carry
@pytest.mark.parametrize("clean_at", [150, 200])
def test_no_kept_take_high_passed_at_180_or_250_stands_without_our_bass_and_pad(clean_at):
    """A build is left out: there the bass leaves before the drop by rule."""
    seen = 0
    for name in forms.names():
        for length in forms.LENGTHS:
            plan = forms.plan(name, cut_material(clean_at, fault=[(5, 120)]), length)
            for s in plan["sections"]:
                if s["kind"] != "build" and any(t.get("highpass", 0) >= 180 for t in s["takes"]):
                    seen += 1
                    assert "bass" in s["plays"] and "chords" in s["plays"], (name, length, s["name"], s["plays"])
                    assert "no bass" not in s["why"].lower() and s["carry"], (name, length, s["name"])
    assert seen > 20


def test_a_take_cut_at_120_asks_for_nothing_more_and_the_tool_says_what_carries_a_higher_cut():
    plain, low = forms.plan(HELD, song()), forms.plan(HELD, cut_material(120))
    assert [s["plays"] for s in low["sections"]] == [s["plays"] for s in plain["sections"]] and not any(s["carry"] for s in low["sections"])
    text = forms.tool(cut_material(200), name=HELD)
    assert "carry what was cut" in text and "the song's chords" in text


def test_the_verses_take_the_lines_the_count_counts(monkeypatch):
    """Where the voice is read, the verses' queue is the voice plan's distinct lines, not the transcription's: a tool that
    took other lines could not reach the share its own check counts."""
    from djai.lean.producer import voice_plan

    def line(no, a, b, same=None):
        return {"no": no, "from": a, "to": b, "sung": [[a, b]], "same_as": same}

    monkeypatch.setattr(voice_plan, "song_lines", lambda song_: [line(1, 3.0, 5.0), line(2, 5.5, 8.0), line(3, 31.0, 33.0, same=1),
                                                                  line(4, 40.0, 43.0)])
    material = song()
    material.song = SimpleNamespace(audio={})
    made = forms._Song.__new__(forms._Song)
    made.material, made.heard, made.breaths, made.phrases = material, True, [], []
    made.lines = [[(9, 11.5)]]
    assert forms._words(made) == [[3.0, 8.0], [40.0, 43.0]]


def test_no_take_is_laid_from_the_song_s_silent_start(monkeypatch):
    """Store song 99 begins with silence: a take from there left 720 ms of nothing in the middle of a remix."""
    from djai.lean.producer import voice, voice_loops, voice_plan

    monkeypatch.setattr(voice_loops, "on_beat", lambda *a: True)           # the stand-in has no voice to read
    monkeypatch.setattr(voice, "cut_clean", lambda *a: True)
    monkeypatch.setattr(forms, "_first_heard", lambda song_: 7.5)
    monkeypatch.setattr(forms, "_pauses", lambda song_: [])
    monkeypatch.setattr(voice, "cut_points", lambda song_: [])
    monkeypatch.setattr(voice, "snap", lambda song_, a, b: (a, b))
    monkeypatch.setattr(voice, "_edges", lambda *a: ([], [], False))
    monkeypatch.setattr(voice_plan, "song_lines", lambda song_: [{"no": 1, "from": 9.0, "to": 12.0, "sung": [[9, 12]], "same_as": None}])
    monkeypatch.setattr(voice_plan, "share", lambda song_, ranges: 1.0)
    material = song()                                  # its hook figure stands at bars 5 and 81
    material.song = SimpleNamespace(audio={}, at=lambda bar: bar)
    for name in forms.names():
        starts = [t["take"][0] for _, t in instruments(forms.plan(name, material, measure=False))]
        assert starts and min(starts) >= 7.5, (name, min(starts))


# ---------------------------------------------------------------- when the first drop comes (seven released remixes)
def first_drop(plan) -> tuple[int, float]:
    """``(bars from the end of the DJ intro to the first drop, seconds to it)``."""
    intro = 0
    for s in plan["sections"]:
        if s["job"] != "mix-in":
            break
        intro += s["to"] - s["from"]
    start = next(s["from"] for s in plan["sections"] if s["kind"] == "drop") - 1
    return start - intro, start * 240 / plan["bpm"]


@pytest.mark.parametrize("bpm", [None, 118, 132])
def test_no_form_offers_a_first_drop_outside_what_the_releases_do(bpm):
    for name in forms.names():
        for length in forms.LENGTHS:
            after, seconds = first_drop(forms.plan(name, song(), length, bpm=bpm))
            assert 8 <= after <= 44 and seconds <= 93.05, (name, length, bpm, after, round(seconds, 1))


def test_the_forms_say_how_the_limit_was_read_and_the_tool_says_where_the_drop_comes():
    assert "7 released remixes" in forms.FIRST_DROP_READ and "120 Hz" in forms.FIRST_DROP_READ
    text = forms.tool(song(), name="built drops")
    assert "first drop" in text and "bars after the DJ intro" in text and "n = 7" in text


def test_lines_are_still_kept_when_the_drop_may_not_wait_for_them():
    """The sung sections that grow for the lyrics are those after the first drop."""
    plan = forms.plan(HELD, song(lines=34, bars=140))
    after, seconds = first_drop(plan)
    assert plan["kept"] >= 0.7 and after <= 44 and seconds <= 93.05


def test_between_forms_that_pass_alike_the_one_nearest_the_owner_s_release_is_named():
    """Set 1: a DJ intro of 16 bars and the first drop 23 bars after it."""
    material = song()
    material.lyrics["lines"] = material.lyrics["lines"][:]
    got = styles._form_for(styles.style("club"), material, 126.0, [])
    near = lambda n: abs(first_drop(forms.plan(n, material, measure=False))[0] - 23)
    passing = [n for n in styles.style("club").forms if (forms.plan(n, material, measure=False)["kept"] or 1) >= 0.7
               and forms.plan(n, material, measure=False)["bars"] - forms.form(n).bars <= 16]
    assert got in passing and near(got) == min(map(near, passing)), (got, {n: near(n) for n in passing})


def test_a_line_that_cannot_be_taken_whole_waits_and_is_not_cut():
    """A build may go without that line; a sung section keeps its first take and says so."""
    made = forms._Song.__new__(forms._Song)
    made.phrases, made.breaths, made.pauses, made.cut_anyway, made.heard = [], [], [], [], True
    made.material = SimpleNamespace(song=None)
    made.snap = lambda a, b: (a, b)
    made.clean = lambda bar, side: side == "starts"                  # every end falls in singing
    queue = [[10.0, 14.0]]
    assert forms._fill(made, queue, 1, 9, spare=True) == [] and queue == [[10.0, 14.0]] and made.cut_anyway == []
    got = forms._fill(made, queue, 1, 9)
    assert [t["take"] for t in got] == [[10, 14]] and queue == [] and len(made.cut_anyway) == 1


def test_when_the_distinct_lines_run_out_the_singer_goes_on_in_the_song_s_order():
    """A song with few distinct lines still sings in its sung sections: the lines that come after, repeats and all."""
    made = forms._Song.__new__(forms._Song)
    made.every = [[9.0, 11.0], [11.0, 13.0], [13.0, 15.0], [49.0, 51.0]]
    assert forms._after(made, 9.0) == [[9.0, 15.0], [49.0, 51.0]]
    assert forms._after(made, 14.5) == [[49.0, 51.0]] and forms._after(made, 60.0) == []


def test_a_carried_section_has_a_stroke_or_the_singer_so_that_the_bass_is_written_there():
    """The studio writes the bass line only where there is a beat or the singer."""
    seen = 0
    for name in forms.names():
        for length in forms.LENGTHS:
            for s in forms.plan(name, cut_material(200, fault=[(5, 120)]), length)["sections"]:
                if s["carry"]:
                    seen += 1
                    assert {"kick", "snare", "hats", "percussion"} & set(s["plays"]) or any(t["part"] == "voice" for t in s["takes"]), (name, s["name"])
    assert seen > 20


def test_every_form_grows_its_sung_sections_after_the_first_drop_until_the_lines_stay():
    """A break or a second build that carries the next words grows too: else a form is offered that the check refuses."""
    for name in forms.names():
        plan = forms.plan(name, song(lines=34, bars=140))
        first = next(k for k, s in enumerate(plan["sections"]) if s["kind"] == "drop")
        if plan["length"] != "radio" and any(s["voice"] in ("verses", "more") for s in plan["sections"][first:]):
            assert plan["kept"] >= 0.7, (name, plan["kept"], plan["notes"])
        else:
            assert plan["kept"] >= 0.7 or any("cannot hold this song" in n or "never the remix" in n for n in plan["notes"]), (name, plan["notes"])


# ---------------------------------------------------------------- a style's own arrangement, asked for by name
def arrangements():
    return [f"{style}: {a.name}" for style in styles.names() for a in styles.style(style).arrangements]


def test_a_style_s_arrangement_comes_back_in_the_same_shape_as_a_form():
    made = forms.plan("house: piano: sing it through", song(lines=34, bars=140))
    usual = forms.plan(HELD, song())
    assert set(made) == set(usual) and set(made["sections"][0]) == set(usual["sections"][0])
    assert made["bpm"] == styles.style("house").tempo.usual and any(t["part"] == "voice" for s in made["sections"] for t in s["takes"])
    assert forms.plan("the owner's example", song())["form"] == "the owner's example"       # a name only one style has needs no style
    with pytest.raises(ValueError, match="no form"):
        forms.plan("two drops", song())                                              # two styles have one: say which
    with pytest.raises(ValueError, match="no form"):
        forms.plan("polka", song())


def test_every_style_s_arrangement_is_offered_under_the_forms_rules():
    assert len(arrangements()) > 20
    for name in arrangements():
        plan = forms.plan(name, song(lines=34, bars=140))
        builds = [s for s in plan["sections"] if s["job"] == "build"]
        assert all(s["to"] - s["from"] >= 8 for s in builds), (name, [(s["name"], s["to"] - s["from"]) for s in builds])
        kinds = [s["build_kind"] for s in builds]
        assert all(a != b for a, b in zip(kinds, kinds[1:])), (name, kinds)
        parts = plan["sections"]
        assert all(parts[k - 1]["kind"] in ("build", "drop") for k, s in enumerate(parts) if s["kind"] == "drop"), name
        if any(s["kind"] == "drop" for s in parts):               # a song form may have none
            after, seconds = first_drop(plan)
            assert 8 <= after <= 44 and seconds <= 93.05, (name, after, round(seconds, 1))
        assert forms.faults(plainly(plan)) == [], name


def test_the_tool_offers_the_style_s_own_arrangements_first():
    text = forms.tool(song(), style="house")
    first = text.index('"house: piano: sing it through"')
    assert first < text.index('"' + HELD + '"') and "first choice" in text[:first]
    assert "drop" in forms.tool(song(), name="house: piano: sing it through", style="house")


# ---------------------------------------------------------------- the radio cut keeps the words
SUNG = ("verses", "more")


def drop_runs(sections):
    return sum(1 for k, s in enumerate(sections) if forms.JOBS[s.job] == "drop" and (not k or forms.JOBS[sections[k - 1].job] != "drop"))


def test_the_radio_cut_loses_the_dj_ends_and_the_drop_s_repeats_not_the_verses():
    for name in forms.names():
        made = forms.form(name)
        if made.length == "radio":
            continue
        cut = forms.adapt(made, "radio")
        sung = lambda parts: sum(s.bars for s in parts if s.voice in SUNG and forms.JOBS[s.job] not in ("drop", "build"))
        assert sung(cut) == sung(made.sections), name
        assert not any(s.job in ("mix-in", "mix-out") for s in cut), name
        assert sum(forms.JOBS[s.job] == "drop" for s in cut) == drop_runs(cut) == drop_runs(made.sections), name


def test_a_radio_cut_of_a_song_it_can_hold_keeps_its_words_within_three_and_a_half_minutes():
    plan = forms.plan("built drops", song(), "radio")
    assert plan["kept"] >= 0.7 and plan["seconds"] <= 215, (plan["kept"], plan["seconds"])


def test_a_plan_that_cannot_keep_the_words_is_an_extra_version_and_never_the_remix():
    plan = forms.plan("short and contrasted", song(lines=34, bars=140))
    assert plan["kept"] < 0.7 and any("an extra version beside the full one" in n and "never the remix" in n for n in plan["notes"])
    text = forms.tool(song(lines=34, bars=140), name="short and contrasted")
    assert "never the remix" in text
    named = styles._form_for(styles.style("club"), song(lines=34, bars=140), 126.0, ["radio"])
    assert forms.plan(named, song(lines=34, bars=140), measure=False)["kept"] >= 0.7


def test_a_long_stretch_is_cut_at_the_latest_clean_place_that_fits_not_the_latest_breath():
    """A short pause is as clean as a breath: cutting at an early breath left most of a section empty."""
    made = forms._Song.__new__(forms._Song)
    made.phrases, made.cut_anyway, made.heard = [], [], True
    made.breaths, made.pauses = [14.0], [14.0, 23.5]
    made.material = SimpleNamespace(song=None)
    made.snap = lambda a, b: (a, b)
    made.clean = lambda bar, side: True
    queue = [[10.0, 40.0]]
    got = forms._fill(made, queue, 1, 15)
    assert [t["take"] for t in got] == [[10, 23.5]] and queue[0][1] == 40.0


# ---------------------------------------------------------------- the form for this song in this style
def kind_of_song(idea: str, **more):
    """A made song that gives one drop idea the most to work with."""
    material = song(lines=8, bars=140, played=idea == "recorded hook")          # few lines: every form can hold them
    material.tunes["hook"].where = [5, 25, 45, 65, 85] if idea == "recorded hook" else [5]
    material.loops = [{"bar": 25, "bars": 1, "strength": 0.9, "state": "sure", "where": [25, 41, 57, 73]}] if idea == "short sung hook" else []
    length, rate = {"long tune": (7.5, 1.0), "chopped phrase": (1.5, 4.0)}.get(idea, (2.5, 1.0))
    material.phrases = [(9 + 8 * k, 9 + 8 * k + length) for k in range(12)]
    material.words = [{"from": a + j * (b - a) / n, "to": a + (j + 0.5) * (b - a) / n, "word": "w"}
                      for a, b in material.phrases for n in [max(1, int(rate * (b - a) * 240 / 124))] for j in range(n)]
    material.key, material.cents, material.chords = "A minor", 0, [[1, "Am"]]
    material.kept = lambda ranges: {"lines": 1.0}                   # every form holds it: the idea alone decides
    for name, value in more.items():
        setattr(material, name, value)
    return material


def test_where_every_form_grows_too_long_for_the_song_the_reason_says_that_and_not_that_its_lines_are_lost(monkeypatch):
    real = forms.plan
    for kept, told in ((0.9, "without growing"), (0.4, "keeps under 70%")):
        monkeypatch.setattr(forms, "plan", lambda name, *a, **k: {**real(name, *a, **k), "kept": kept,
                                                                  "bars": forms.form(name).bars + 24})
        assert told in styles.form_for(kind_of_song("long tune"), "club")["why"]


@pytest.mark.parametrize("idea", ["recorded hook", "short sung hook", "long tune", "chopped phrase"])
def test_the_drop_idea_follows_from_the_song_and_says_why(idea):
    have = [style for style in ("club", "house") if any(forms.form(n).drop == idea for n in styles.style(style).forms)]
    assert "club" in have                                   # club likes a form of every idea; house likes three
    for style in have:
        got = styles.form_for(kind_of_song(idea), style)
        assert got["idea"] == idea and forms.form(got["name"]).drop == idea, (style, got)
        assert got["why"] and "\n" not in got["why"]


def test_an_unsure_loop_is_a_short_hook_too_at_less_than_a_sure_one_and_the_reason_says_so():
    """The material marked every loop of all six test songs unsure: read only as sure, the idea never came."""
    sure = kind_of_song("short sung hook")
    unsure = kind_of_song("short sung hook", loops=[{**x, "state": "unsure"} for x in sure.loops])
    have, doubted = styles.drop_ideas(sure)["short sung hook"], styles.drop_ideas(unsure)["short sung hook"]
    assert 0.4 < doubted[0] < have[0] and "unsure" in doubted[1] and "unsure" not in have[1]


def test_quick_singing_is_two_words_a_second_not_four():
    """Sung lines run about 1 to 2 words a second; the six test songs run 0.8 to 1.9 (the material's words over its phrases)."""
    def chop(rate):
        material = kind_of_song("none")
        material.phrases = [(9 + 8 * k, 13 + 8 * k) for k in range(12)]
        material.words = [{"word": "w"}] * round(rate * 48 * 240 / material.bpm)
        return styles.drop_ideas(material)["chopped phrase"][0]

    assert chop(0.9) == 0.0 and 0.8 < chop(1.9) <= 1.0


def test_songs_that_give_their_ideas_alike_are_told_apart_by_their_own_number():
    plain = [styles.form_for(kind_of_song("none", key=key, cents=cents), "club") for key in ("A minor", "C minor", "E minor", "G minor")
             for cents in (0, 7, 14)]
    assert len({x["idea"] for x in plain}) >= 3, plain
    assert styles.form_for(kind_of_song("none"), "club") == styles.form_for(kind_of_song("none"), "club")


def test_the_form_for_a_song_keeps_its_lines_and_lies_near_the_owner_s_release():
    got = styles.form_for(song(), "club")
    plan = forms.plan(got["name"], song(), measure=False)
    after, _ = first_drop(plan)
    assert plan["kept"] >= 0.7 and abs(after - 23) <= 21


def layouts(monkeypatch):
    """The layouts made from here on, by tempo: a plan's costly part."""
    made, real = [], forms._lay
    monkeypatch.setattr(forms, "_lay", lambda form_, material, length, bpm: (made.append(bpm), real(form_, material, length, bpm))[1])
    return made


def test_a_form_is_laid_on_a_song_once_and_the_measured_plan_reuses_it(monkeypatch):
    made = layouts(monkeypatch)
    material = song()
    first = forms.plan(HELD, material, measure=False)
    again = forms.plan(HELD, material, "full", forms.form(HELD).bpm)            # as the draft asks it
    assert len(made) == 1 and again["sections"][-1]["to"] == first["sections"][-1]["to"]
    again["sections"][0]["takes"].append("mine")                              # what is handed out is the caller's own
    again["notes"].append("mine")
    assert "mine" not in str(forms.plan(HELD, material, measure=False))
    forms.plan(HELD, material, measure=False, bpm=140)                        # another tempo is another layout
    assert len(made) == 2


def test_the_same_plan_asked_twice_reads_the_takes_for_old_drums_once(monkeypatch):
    """Reading the takes of song 99 for its old drums takes most of a minute; a draft and its mends ask the same plan."""
    read = []
    monkeypatch.setattr(forms, "_cleaned", lambda song_, s, takes, tally: (read.append(s.job), (takes, []))[1])
    material = song()
    material.take_drums = lambda take: None
    first = forms.plan(HELD, material)
    once = len(read)
    first["sections"][0]["takes"].append("mine")                              # the caller's own
    assert once and "mine" not in str(forms.plan(HELD, material)) and len(read) == once


def test_a_dirty_stretch_taken_twice_is_looked_for_elsewhere_once():
    """Song 66: one plan asked for the same clean repeat 31 times for 20 stretches, each reading every return again."""
    asked = []
    material = drummed(fault=[(33, 41)])
    real = material.clean_take
    material.clean_take = lambda part, a, b, highpass=0.0: (asked.append((part, a, b)), real(part, a, b, highpass))[1]
    for name in forms.names():
        forms.plan(name, material)
    assert asked and len(asked) == len(set(asked)), sorted(asked)


def looped(ok_at):
    """A looped section's takes (a bar, then stutters) read by a song whose voice holds old drums under ``ok_at`` Hz."""
    def take_drums(part, a, b, highpass=None):
        return {"state": "ok" if ok_at and highpass and highpass >= ok_at else "fault", "share": 0.15, "quiet_share": 0.0}

    takes = [forms._take("voice", 129, 130, 100), forms._take("voice", 129, 129.5, 103), forms._take("voice", 129, 129.125, 104)]
    section = forms.Section("build", 8, 0.8, (), "loop")
    return forms._cleaned(SimpleNamespace(material=SimpleNamespace(take_drums=take_drums)), section, takes, Counter())


def test_a_stutter_of_the_singer_that_holds_old_drums_is_high_passed_clean_or_left_out():
    """The check refused the one-beat pieces the form wrote on song 100: they are the form's own figure, not his line."""
    got, said = looped(ok_at=180)
    assert [t.get("highpass") for t in got] == [180, 180, 180] and not said
    got, said = looped(ok_at=0)                                 # no high-pass reads clean
    assert [t["take"] for t in got] == [[129, 130]]                           # the bar of his singing stays, and is reported
    assert sum("left out" in x for x in said) == 2 and sum("the singer's own take holds old drums" in x for x in said) == 1


def early(material):
    """The same song with a first line that begins before its bar 1 (a pickup: song 41 starts at bar 0.125)."""
    material.phrases = [(0.125, 3.0), *material.phrases]
    material.lyrics["lines"] = [{"places": [[0.125, 3.0]], "text": ""}, *material.lyrics["lines"]]
    return material


@pytest.mark.parametrize("name", forms.names())
def test_no_take_begins_before_the_song_s_first_bar_so_the_count_is_what_a_score_can_hold(name):
    takes = [(x["part"], x["take"], x["at"]) for s in forms.plan(name, early(song()), "full")["sections"] for x in s["takes"]]
    assert takes and min(a for _, (a, _), _ in takes) >= 1


def beats(monkeypatch, on, edges=lambda song_, part, lo, hi: ([], [], False), cut_clean=lambda song_, a, b: True):
    """A read song whose singer starts on a beat only in the bars ``on``."""
    from djai.lean.producer import voice, voice_loops, voice_plan

    monkeypatch.setattr(voice, "cut_points", lambda song_: [])
    monkeypatch.setattr(forms, "_pauses", lambda song_: [])
    monkeypatch.setattr(forms, "_first_heard", lambda song_: 1.0)
    monkeypatch.setattr(voice_plan, "song_lines", lambda song_: [{"no": 1, "same_as": None, "from": 9.0, "to": 11.0}])
    monkeypatch.setattr(voice_loops, "on_beat", lambda song_, a, b: int(a) in on)
    monkeypatch.setattr(voice, "_edges", edges)
    monkeypatch.setattr(voice, "cut_clean", cut_clean)
    monkeypatch.setattr(voice, "piece_end", lambda song_, a, long, least=0.5: None)
    material = song()
    material.song = SimpleNamespace(audio={"vocals": None}, at=lambda bar: int(bar * 1000))
    material.loops = [{"bar": bar, "bars": 1, "strength": strength, "state": "sure", "where": [bar]}
                      for bar, strength in ((25, 0.9), (41, 0.5), (57, 0.4))]
    return forms._Song(material)


def test_a_chop_starts_on_a_beat_or_stays_out(monkeypatch):
    """The best loop of song 100 starts 0.44 of a beat off: played again and again it dragged against the kick."""
    made = beats(monkeypatch, {41, 57, 73})
    assert made.loop == 41 and made.pieces and {int(x) for x in made.pieces} <= {41, 57, 73}
    takes, _ = forms._sing(made, [forms.Section("drop-hook", 8, 1.0, (), "every-second")])
    starts = {int(x["take"][0]) for x in takes[0] if x["part"] == "voice"}
    assert starts <= {41, 57, 73}                                 # the chorus's off-beat bars are not cut
    assert beats(monkeypatch, set()).loop is None                 # none starts on a beat: no chop at all


def test_a_repeated_chorus_is_left_out_before_the_form_is_stretched_for_the_song_s_lines():
    """The verses sing every line once, the chorus's too: a drop that sings the chorus again is where new lines go first."""
    held = forms.form(HELD)
    plenty = forms.plan(HELD, song(lines=34, bars=140), measure=False)
    sung = [s for s in plenty["sections"] if s["job"] == "drop-sung"]
    assert [s["voice"] for s in sung] == ["hook-lines", "more"]                # the first keeps its chorus
    assert plenty["kept"] >= forms.LINES_KEPT and any("repeated chorus" in n for n in plenty["notes"])
    easy = forms.plan(HELD, song(lines=8, bars=140), measure=False)
    assert [s["voice"] for s in easy["sections"] if s["job"] == "drop-sung"] == ["hook-lines", "hook-lines"]
    assert easy["bars"] == held.bars and not any("repeated chorus" in n for n in easy["notes"])


def keeping(monkeypatch, shares: dict, otherwise=0.3):
    """``forms.plan`` of the made song, each form keeping the share given for it."""
    real = forms.plan
    monkeypatch.setattr(forms, "plan", lambda name, *a, **k: {**real(name, *a, **k), "kept": shares.get(name, otherwise)})


def test_where_no_form_holds_70_percent_the_chooser_takes_the_one_that_keeps_most(monkeypatch):
    keeping(monkeypatch, {"long mix": 0.66, "built drops": 0.4})
    got = styles.form_for(kind_of_song("long tune"), "club", 124)
    assert got["name"] == "long mix" and "keeps under 70%" in got["why"]


def test_a_short_form_is_not_named_first_for_a_whole_song():
    """Radio forms are 64 to 99 bars: on songs 66, 99 and 100 one keeps 33 to 46 % of the singing."""
    for idea in forms.IDEAS:
        order = styles.form_order(kind_of_song(idea), "club")
        assert forms.form(order[0]).length != "radio", (idea, order)
        assert forms.form(styles.form_order(kind_of_song(idea), "club", mood=["radio"])[0]).length == "radio"


def test_a_dj_edit_is_not_handed_out_as_the_remix_unless_a_long_one_is_asked(monkeypatch):
    """"long mix" is a DJ's edit of 195 bars. It "fits" because it never has to grow, and reggaeton's choice ran 7:52 to
    9:54 on three songs."""
    real = forms.plan

    def grown(name, *a, **k):
        made = real(name, *a, **k)
        return {**made, "kept": 0.8, "bars": forms.form(name).bars + (0 if forms.form(name).length == "extended" else 40)}

    monkeypatch.setattr(forms, "plan", grown)
    for style in ("club", "reggaeton"):
        got = styles.form_for(kind_of_song("recorded hook"), style)
        assert forms.form(got["name"]).length != "extended", (style, got)
    asked = styles.form_for(kind_of_song("recorded hook"), "club", mood=["extended"])
    assert forms.form(asked["name"]).length == "extended"


def counted(bpm: float, k: float):
    """The made song read at ``bpm`` with everything in it ``1 / k`` times as many bars: played at 124 / ``k``-read tempo."""
    material = song(lines=30, bars=120)
    on = lambda x: (x - 1) / k + 1
    material.bpm, material.bars = bpm, int(120 / k)
    material.phrases = [(on(a), on(b)) for a, b in material.phrases]
    material.lyrics = {"lines": [{"places": [[on(a), on(b)] for a, b in x["places"]], "text": ""} for x in material.lyrics["lines"]]}
    material.sections = [{**x, "from": on(x["from"]), "to": on(x["to"])} for x in material.sections]
    hook = material.tunes["hook"]
    hook.bars, hook.where, hook.from_ = int(hook.bars / k), [on(w) for w in hook.where], on(hook.from_)
    inner = material.kept
    material.kept = lambda ranges: inner([((a - 1) * k + 1, (b - 1) * k + 1) for a, b in ranges])
    return material


@pytest.mark.parametrize("bpm, k", [(180, 0.5), (60, 2.0)])
def test_a_song_taken_in_half_or_double_time_has_its_takes_stretched_so(bpm, k):
    """Song 95 reads 180 BPM and is remixed at 90: laid bar for bar its singer would have been played at half speed (the
    renderer refused the take)."""
    remix = bpm * k
    material = counted(bpm, k)
    plan = forms.plan(HELD, material, "full", remix, measure=False)
    takes = [t for s in plan["sections"] for t in s["takes"]]
    assert takes and all(t["stretch"] == k for t in takes)
    for t in takes:
        a, b = t["take"]
        assert 1 <= a < b <= material.bars + 1 + 1e-9, t
        off = (t["at"] - (a - 1) * k) % 1                             # the song's fraction of a bar is kept
        assert min(off, 1 - off) < 1e-3, t
    plain = forms.plan(HELD, song(lines=30, bars=120), "full", remix, measure=False)      # the same music, counted plainly
    assert plan["bars"] == plain["bars"] and plan["kept"] == pytest.approx(plain["kept"])
    assert [(t["part"], t["at"]) for t in takes] == [(t["part"], t["at"]) for s in plain["sections"] for t in s["takes"]]
    assert not [t for s in plain["sections"] for t in s["takes"] if "stretch" in t]


def test_the_recounted_song_is_the_same_audio_on_another_bar_grid():
    """On a real song the recounting failed at once: the engine's song is frozen."""
    from djai.lean.booth.song import DeckSong

    audio = {"mix": np.zeros((44100, 2), np.float32)}
    real = DeckSong("t", 180.0, 100, 64, audio)
    real.__dict__["_producer_voice"] = {"voice": "read once"}
    real.__dict__["_producer_cuts"] = {"bars": "of the old grid"}
    material = song()
    material.bpm, material.bars, material.song = 180.0, 64, real
    view = forms._recounted(material, 0.5)
    assert (view.song.bpm, view.song.bars, view.bars, real.bpm) == (90.0, 32, 32, 180.0)
    assert view.song.at(3.0) == real.at(5.0) and view.song.audio is real.audio
    assert view.song.__dict__["_producer_voice"] is real.__dict__["_producer_voice"] and "_producer_cuts" not in view.song.__dict__
    assert forms._recounted(material, 0.5) is view


def test_a_piece_shorter_than_a_sixteenth_is_run_into_the_take_before_it_or_left_out():
    """Song 41: the singer's take ended 0.025 of a bar short of the section, and the song's music was cut there and begun
    again for 48 ms; the score refused it."""
    before, sliver = forms._take("melody", 51, 51.975, 119), forms._take("melody", 29.975, 30, 119.975)
    assert forms._inside([before, sliver], 100) == [forms._take("melody", 51, 52, 119)]
    assert forms._inside([sliver], 100) == [] and forms._inside([forms._take("voice", 5, 5.03, 9)], 100) == []
    assert forms._inside([forms._take("voice", 5, 5.125, 9)], 100)                      # the shortest stutter stays


FIGURES = ("chops", "loop", "hook-bar", "every-second")        # the sections whose singer is cut into pieces


def read_voice(monkeypatch, clean, hook="played"):
    """A read song whose pieces pass voice's two tests as ``clean(a, b)`` says."""
    from djai.lean.producer import voice, voice_loops, voice_plan

    monkeypatch.setattr(voice, "cut_points", lambda song_: [])
    monkeypatch.setattr(voice, "snap", lambda song_, a, b: (a, b))
    monkeypatch.setattr(voice, "_edges", lambda *a: ([], [], False))
    monkeypatch.setattr(voice, "cut_clean", lambda song_, a, b, fall=False: clean(a, b) or fall)
    monkeypatch.setattr(voice, "piece_end", lambda song_, a, long, least=0.5: None)
    monkeypatch.setattr(voice_loops, "on_beat", lambda song_, a, b: True)
    monkeypatch.setattr(voice_plan, "song_lines", lambda song_: [{"no": k, "same_as": None, "from": 9 + 3 * k, "to": 11.5 + 3 * k}
                                                                 for k in range(20)])
    monkeypatch.setattr(voice_plan, "share", lambda song_, ranges: 0.8)
    monkeypatch.setattr(forms, "_pauses", lambda song_: [])
    monkeypatch.setattr(forms, "_first_heard", lambda song_: 1.0)
    material = who_leads(hook)
    material.song = SimpleNamespace(audio={"vocals": None}, at=lambda bar: int(bar * 1000))
    return material


def pieces_placed(plan):
    """The singer's pieces a plan places: every voice take of a section that cuts him, and of a drop his hook leads."""
    return [(s["name"], *t["take"]) for s in plan["sections"] for t in s["takes"] if t["part"] == "voice"
            and (s["voice"] in FIGURES or s.get("leads") == "the singer's hook" and t["take"][1] - t["take"][0] <= 2)]


@pytest.mark.parametrize("hook", ["played", "sung"])
def test_every_chop_and_loop_of_the_singer_passes_cut_clean_and_on_beat(monkeypatch, hook):
    """Song 99's chop began and ended in the middle of a word, off the beat, and was played seven times."""
    sound = {27, 57, 75}                                          # the bars whose pieces can be played alone
    material = read_voice(monkeypatch, lambda a, b: int(a) in sound and b - a >= 1, hook)
    seen = 0
    for name in every_form():
        for where, a, b in pieces_placed(forms.plan(name, material, measure=False)):
            seen += 1
            assert int(a) in sound, (name, where, a, b)           # a stutter is the start of a clean piece, cut short
    assert seen


def test_where_no_one_bar_piece_is_clean_a_two_bar_one_is_chopped(monkeypatch):
    material = read_voice(monkeypatch, lambda a, b: int(a) == 75 and b - a == 2)
    plan = forms.plan(HELD, material, measure=False)
    got = {(a, b) for where, a, b in pieces_placed(plan) if "drop-chops" in where}
    assert got == {(75, 77)}


def test_where_no_piece_is_clean_the_plan_says_so_and_takes_the_hook_line_or_the_instrument(monkeypatch):
    material = read_voice(monkeypatch, lambda a, b: False)
    for name in forms.names():
        plan = forms.plan(name, material, measure=False)
        short = [(s["name"], t["take"]) for s in plan["sections"] if s["voice"] in FIGURES for t in s["takes"]
                 if t["part"] == "voice" and t["take"][1] - t["take"][0] <= 1]
        assert not short and not any(s["voice"] in ("chops", "loop", "hook-bar") for s in plan["sections"]), (name, short)
        if any(x.voice in ("chops", "loop", "hook-bar") for x in forms.form(name).sections):
            assert any("no clean chop" in n for n in plan["notes"]), name
        assert all(s.get("leads") for s in plan["sections"] if s["kind"] == "drop")


def test_no_form_plays_the_singer_at_half_or_double_his_speed_whatever_the_style_and_tempo():
    """Song 95 (180 BPM) at 90 laid bar for bar would have sung at half speed. The songs' tempos run from 83 to 180."""
    asked = sorted({bpm for name in styles.names() for t in [styles.style(name).tempo] for bpm in (t.low, t.usual, t.high)})
    for own in (83.0, 90.0, 95.0, 118.0, 123.0, 124.0, 125.0, 130.0, 180.0):
        material = song(lines=30, bars=120)
        material.bpm = own
        for bpm in asked:
            for name in forms.names():
                speeds = {bpm / (own * t.get("stretch", 1)) for s in forms.plan(name, material, "full", bpm, measure=False)["sections"]
                          for t in s["takes"] if t["part"] == "voice"}
                assert all(0.65 < x < 1.55 for x in speeds), (own, bpm, name, speeds)


def test_a_drop_of_chops_is_built_from_two_short_pieces_in_a_rhythm(monkeypatch):
    """The lead: producers chop a word or a beat and repeat it into the rhythm; whole bars are too long to be clean."""
    material = read_voice(monkeypatch, lambda a, b: (a, b - a) in ((27, 0.25), (75, 0.5)))
    plan = forms.plan(HELD, material, measure=False)
    chops = next(s for s in plan["sections"] if s["job"] == "drop-chops")
    first = [(t["take"], t["at"] - chops["from"]) for t in chops["takes"] if t["part"] == "voice" and t["at"] < chops["from"] + 1]
    assert chops["voice"] == "chops" and first == [([27, 27.25], 0.0), ([75, 75.5], 0.375)], first
    bars = int(chops["to"] - chops["from"])
    assert len([t for t in chops["takes"] if t["part"] == "voice"]) == 2 * bars and not unled(chops)
    assert chops["leads"] and "no clean chop" not in " ".join(n for n in plan["notes"] if "drop" in n)


def test_with_one_short_piece_or_none_a_drop_of_chops_is_as_before(monkeypatch):
    material = read_voice(monkeypatch, lambda a, b: (a, b - a) in ((27, 0.25), (75, 1)))
    plan = forms.plan(HELD, material, measure=False)
    got = {(a, b) for where, a, b in pieces_placed(plan) if "drop-chops 1" in where}
    assert got == {(75, 76)}


def test_where_two_whole_words_are_not_to_be_had_a_chop_ends_where_a_vowel_falls(monkeypatch):
    """Rap and held notes leave few gaps: a short piece may stop as its vowel dies away, and the rest of it is silent."""
    from djai.lean.producer import voice

    material = read_voice(monkeypatch, lambda a, b: (a, b - a) == (27, 0.25))
    monkeypatch.setattr(voice, "piece_end", lambda song_, a, long, least=0.5: 75.3125004 if (a, long) == (75, 0.5) else None)
    plan = forms.plan(HELD, material, measure=False)
    chops = next(s for s in plan["sections"] if s["job"] == "drop-chops")
    got = {tuple(t["take"]) for t in chops["takes"] if t["part"] == "voice"}
    assert chops["voice"] == "chops" and got == {(27, 27.25), (75, 75.312)}, got     # never past where voice says it may stop


def test_a_chop_of_whole_words_is_taken_before_one_that_ends_in_a_vowel(monkeypatch):
    """A fall-ended piece loses the consonant that closed its word."""
    from djai.lean.producer import voice

    material = read_voice(monkeypatch, lambda a, b: (a, b - a) in ((27, 0.25), (75, 0.5)))
    monkeypatch.setattr(voice, "piece_end", lambda song_, a, long, least=0.5: a + 0.75 * long)
    plan = forms.plan(HELD, material, measure=False)
    chops = next(s for s in plan["sections"] if s["job"] == "drop-chops")
    assert {tuple(t["take"]) for t in chops["takes"] if t["part"] == "voice"} == {(27, 27.25), (75, 75.5)}


def test_where_no_whole_word_loop_exists_one_that_ends_in_a_vowel_is_chopped_and_never_past_its_end(monkeypatch):
    """Song 100 has no one-bar piece between two gaps, and seven that stop where a vowel falls."""
    from djai.lean.producer import voice

    material = read_voice(monkeypatch, lambda a, b: False)
    monkeypatch.setattr(voice, "piece_end", lambda song_, a, long, least=0.5: 75.75 if (a, long) == (75, 1) else None)
    seen = []
    for name in every_form():
        plan = forms.plan(name, material, measure=False)
        seen += [(name, s["name"], *t["take"]) for s in plan["sections"] if s["voice"] in FIGURES for t in s["takes"]
                 if t["part"] == "voice" and t["take"][1] - t["take"][0] <= 1]
    assert seen and {x[2] for x in seen} == {75} and max(x[3] for x in seen) == 75.75, sorted({x[2:] for x in seen})


def test_a_loop_that_ends_in_a_vowel_sings_from_its_start(monkeypatch):
    """Songs 100 and 95: the first such bar began with a beat of silence, and the build's stutters of it played nothing."""
    from djai.lean.producer import voice, voice_loops

    material = read_voice(monkeypatch, lambda a, b: False)
    monkeypatch.setattr(voice, "piece_end", lambda song_, a, long, least=0.5: a + 0.75 if int(a) == 57 and long == 1 else None)
    monkeypatch.setattr(voice_loops, "on_beat", lambda song_, a, b: not (a == 57 and b - a < 0.5))   # its word is a beat in
    assert forms._Song(material).loop == 57.25


HOOK_BARS = ((5, 9), (81, 85), (25, 33), (73, 81))      # the made song's recorded hook and its choruses


def in_the_hook(a, b):
    return any(x - 0.25 <= a and b <= y + 0.25 for x, y in HOOK_BARS)


def all_sung(monkeypatch):
    """A stand-in has no voice to read: every bar of it is sung."""
    from djai.lean.producer import hook_part

    monkeypatch.setattr(hook_part, "sung_there", lambda material, a, b: True)
    from djai.lean.producer import voice_loops

    monkeypatch.setattr(voice_loops, "_cuts", lambda song_, a, b: {"start": "silent", "end": "gap", "fade": [0.0, 0.0]})


def verse_loop(monkeypatch, clean=lambda a, b: True):
    """A read song whose strongest loop lies in a verse."""
    material = read_voice(monkeypatch, clean)
    material.loops = [{"bar": 41, "bars": 1, "strength": 0.95, "state": "sure", "where": [41]}]
    return material


def test_what_a_drop_chops_or_loops_is_from_the_hook_line_however_strong_another_bar(monkeypatch):
    """Clubs 66 and 99: the second drop answered with a strong bar of a verse, words nobody had heard as the hook."""
    seen, elsewhere = 0, set()
    for name in every_form():
        for s in forms.plan(name, verse_loop(monkeypatch), measure=False)["sections"]:
            for t in s["takes"]:
                a, b = t["take"]
                if t["part"] != "voice" or not (s["voice"] in FIGURES and b - a <= 2 or "its own chop" in s["new"]):
                    continue
                if s["kind"] == "drop":
                    seen += 1
                    assert in_the_hook(a, b), (name, s["name"], a, b)
                else:
                    elsewhere.add(a)
    assert seen and 41 in elsewhere                          # a build may still cut any clean piece


def test_where_the_hook_gives_one_piece_a_later_drop_keeps_its_words(monkeypatch):
    """No strange words for the sake of a difference: a verse's bar is no answer in a drop."""
    for name in forms.names():
        plan = forms.plan(name, verse_loop(monkeypatch, lambda a, b: (a, b - a) in ((27, 1), (41, 1), (57, 1))), measure=False)
        assert {t["take"][0] for s in plan["sections"] if s["kind"] == "drop" for t in s["takes"] if t["part"] == "voice"
                and t["take"][1] - t["take"][0] <= 2 and (s["voice"] in FIGURES or "its own chop" in s["new"])} <= {27}, name


def test_a_later_drop_with_no_other_bar_of_the_hook_cuts_the_hook_line_otherwise(monkeypatch):
    clean = lambda a, b: (a, b - a) in ((27, 1), (41, 1), (75, 0.25), (79, 0.5))
    plan = forms.plan(HELD, verse_loop(monkeypatch, clean), measure=False)
    first, second = [s for s in plan["sections"] if s["job"] == "drop-chops"]
    assert {tuple(t["take"]) for t in first["takes"] if t["part"] == "voice"} == {(27, 28)}
    assert {tuple(t["take"]) for t in second["takes"] if t["part"] == "voice"} == {(75, 75.25), (79, 79.5)}
    assert "another cut of the hook" in second["new"] and not forms._repeats(forms._plain(plan["sections"]))


def test_a_drop_the_recording_leads_differs_by_a_cut_of_the_hook_never_by_a_verse(monkeypatch):
    """Song 99: its last drop had answered with a verse's bar; without it the drop only repeated the one before."""
    clean = lambda a, b: (a, b - a) in ((41, 1), (75, 0.25), (79, 0.5))
    plan = forms.plan(HOOK_FIRST, verse_loop(monkeypatch, clean), measure=False)
    last = [s for s in plan["sections"] if s["kind"] == "drop"][-1]
    assert {tuple(t["take"]) for t in last["takes"] if t["part"] == "voice"} == {(75, 75.25), (79, 79.5)}, last["takes"]
    assert "chops cut from" in last["why"], last["why"]
    assert not forms._repeats(forms._plain(plan["sections"]))


def test_a_later_drop_of_short_chops_takes_a_third_piece_of_the_hook(monkeypatch):
    """Song 41: both chop drops played the same two pieces, and the second was a repeat the check refuses."""
    clean = lambda a, b: (a, b - a) in ((41, 1), (75, 0.25), (77, 0.25), (79, 0.25))
    plan = forms.plan(HELD, verse_loop(monkeypatch, clean), measure=False)
    first, second = [{t["take"][0] for t in s["takes"] if t["part"] == "voice"} for s in plan["sections"] if s["job"] == "drop-chops"]
    assert first == {75, 77} and second == {79, 75}, (first, second)
    assert not forms._repeats(forms._plain(plan["sections"]))


def test_a_one_bar_chop_of_a_drop_sounds_in_every_bar_but_the_last(monkeypatch):
    plan = forms.plan(HELD, verse_loop(monkeypatch, lambda a, b: (a, b - a) == (27, 1)), measure=False)
    chops = next(s for s in plan["sections"] if s["job"] == "drop-chops")
    bars = {int(t["at"]) for t in chops["takes"] if t["part"] == "voice"}
    assert set(range(int(chops["from"]), int(chops["to"]) - 1)) <= bars, (chops["from"], chops["to"], sorted(bars))


def dropped_takes(plan):
    """The chopped or looped pieces of the singer in the drops of a plan."""
    return [(s["name"], *t["take"]) for s in plan["sections"] if s["kind"] == "drop" for t in s["takes"] if t["part"] == "voice"
            and t["take"][1] - t["take"][0] <= 2 and (s["voice"] in FIGURES or "chop" in s["new"] or "cut of the hook" in s["new"])]


def test_where_the_material_says_where_the_hook_is_a_drop_cuts_there_and_nowhere_else(monkeypatch):
    """One list of the hook for the whole studio: the most sung line's places, where no line repeats the melody's."""
    seen = 0
    for name in every_form():
        material = verse_loop(monkeypatch)
        material.hook_places = lambda use: {"chop": [(57.5, 59.5)], "instrument": [(5, 9)]}[use]
        got = dropped_takes(forms.plan(name, material, measure=False))
        seen += len(got)
        assert all(57.25 <= a and b <= 59.75 for _, a, b in got), (name, got)
    assert seen


def test_where_the_most_sung_line_gives_no_clean_piece_the_wider_hook_does_and_else_nothing(monkeypatch):
    """The lead: the owner asked for loops of the singer in the drops; a rule under which no song gets one is wrong."""
    def planned(clean):
        material = verse_loop(monkeypatch, clean)
        material.hook_places = lambda use: [(57.5, 59.5)]
        return forms.plan(HELD, material, measure=False)

    line = planned(lambda a, b: True)
    wider = planned(lambda a, b: (a, b - a) == (27, 1))
    neither = planned(lambda a, b: (a, b - a) == (41, 1))         # a verse's bar is no answer in a drop
    assert all(57.25 <= a <= 59 for _, a, b in dropped_takes(line))
    assert {(a, b) for _, a, b in dropped_takes(wider)} == {(27, 28)}
    assert not dropped_takes(neither)
    why = lambda plan: next(s["why"] for s in plan["sections"] if s["job"] == "drop-chops")
    assert "most sung line" in why(line) and "chorus" in why(wider) and "no clean piece" in why(wider), (why(line), why(wider))
    assert "no chop" in why(neither), why(neither)


def test_a_chop_may_start_where_a_word_starts_and_end_where_its_vowel_falls(monkeypatch):
    """Connected singing leaves no silence before a word: only a start inside a word is refused."""
    from djai.lean.producer import voice

    bar = 2 * voice.RATE

    def sung(words):
        material = verse_loop(monkeypatch, lambda a, b: False)
        material.hook_places = lambda use: [(27, 28)]
        material.song = SimpleNamespace(audio={"vocals": None}, folder="a song", at=lambda x: int(x * bar))
        monkeypatch.setattr(voice, "words", lambda song_: words)
        return material

    material = sung([(27 * bar, int(27.4 * bar)), (int(27.4 * bar), 28 * bar)])
    monkeypatch.setattr(voice, "_quiet", lambda song_, lo, hi: False)
    monkeypatch.setattr(voice, "_falls", lambda song_, at: abs(at - int(27.75 * bar)) < 500)
    got = dropped_takes(forms.plan(HELD, material, measure=False))
    assert got and {a for _, a, _ in got} <= {27, 27.375} and all(abs(b - 27.75) < 0.01 for _, _, b in got), got
    inside = sung([(int(26.8 * bar), 28 * bar)])                  # bar 27 lies inside a word
    assert not dropped_takes(forms.plan(HELD, inside, measure=False))


def old_drummed(voice_take, lines=34, kind="verse", form=None):
    """A song whose singer's take of one verse holds old drums; ``voice_take``: what the material gives instead of it."""
    first = next((t["take"][0], t["take"][1]) for x in forms.plan(form or HELD, song(lines=lines, bars=140), measure=False)["sections"]
                 for t in x["takes"] if t["part"] == "voice" and x["kind"] == kind and t["take"][1] - t["take"][0] >= 2)
    material = song(lines=lines, bars=140)
    material.take_drums = lambda part, a, b, highpass=None: {"state": "fault" if part == "voice" and not highpass and abs(a - first[0]) < 0.5
                                                             else "ok", "share": 0.2}
    material.clean_take = lambda part, a, b, highpass=None: (a, b)
    material.voice_take = voice_take
    return material, first


def voice_takes(plan):
    return [(tuple(t["take"]), t.get("highpass")) for s in plan["sections"] for t in s["takes"] if t["part"] == "voice"]


def test_a_take_of_the_singer_that_holds_old_drums_is_high_passed_moved_or_left_out(monkeypatch):
    """Song 66 in club: the take at bar 41 was only reported, and the check refused the remix for it."""
    material, (a, b) = old_drummed(lambda x, y: {"take": (x, y), "highpass": 180, "why": "not heard through it"})
    assert ((a, b), 180) in voice_takes(forms.plan(HELD, material))
    material, (a, b) = old_drummed(lambda x, y: {"take": (x + 48, y + 48), "highpass": None, "why": "the same line sung again"})
    takes = voice_takes(forms.plan(HELD, material))
    assert ((a + 48, b + 48), None) in takes and ((a, b), None) not in takes
    monkeypatch.setattr(forms, "LINES_KEPT", 0.3)                   # room to lose a verse's line
    material, (a, b) = old_drummed(lambda x, y: {"take": None, "highpass": None, "why": "no return is clean"})
    plan = forms.plan(HELD, material)
    assert ((a, b), None) not in voice_takes(plan) and plan["kept"] >= forms.LINES_KEPT, plan["kept"]
    assert plan["kept"] == pytest.approx(material.kept([t for t, _ in voice_takes(plan)])["lines"])      # counted after the swap
    assert any("left out" in x for s in plan["sections"] for x in s["instead"])


def test_a_line_with_old_drums_stays_where_leaving_it_out_would_lose_too_much(monkeypatch):
    material, (a, b) = old_drummed(lambda x, y: {"take": None, "highpass": None, "why": "no return is clean"})
    monkeypatch.setattr(forms, "LINES_KEPT", 0.999)
    plan = forms.plan(HELD, material)
    assert ((a, b), None) in voice_takes(plan) and any("named fault" in x for s in plan["sections"] for x in s["instead"])


def test_only_the_dirty_line_of_a_long_run_is_swapped_or_left_out(monkeypatch):
    """Song 66: old drums somewhere in a run of nineteen bars; no return of the whole run exists, one of the line does."""
    monkeypatch.setattr(forms, "LINES_KEPT", 0.3)
    material, (a, b) = old_drummed(lambda x, y: {"take": None, "highpass": None, "why": "no return is clean"})
    dirty = (a + 6, a + 8.5)                                          # its third line
    material.take_drums = lambda part, x, y, highpass=None: {"state": "fault" if part == "voice" and x < dirty[1] - 0.5
                                                             and y > dirty[0] + 0.5 else "ok", "share": 0.2}
    material.old_hits = lambda x, y: [h for h in (a + 6.5, a + 7.5) if x <= h < y]
    plan = forms.plan(HELD, material)
    mine = [(x, y) for (x, y), _ in voice_takes(plan) if a <= x < b and y - x > 1]
    assert mine and not any(x < dirty[1] - 0.5 and y > dirty[0] + 0.5 for x, y in mine), mine
    assert any(x <= a + 0.1 and y >= a + 5 for x, y in mine) and any(x <= a + 9.5 and y >= b - 0.1 for x, y in mine), mine


def test_a_dirty_run_is_never_cut_into_slivers(monkeypatch):
    """Song 66: a pause beside a line's start left pieces of a hundredth of a bar, each "left out"."""
    monkeypatch.setattr(forms, "LINES_KEPT", 0.3)
    material, (a, b) = old_drummed(lambda x, y: {"take": None, "highpass": None, "why": "no return is clean"})
    material.take_drums = lambda part, x, y, highpass=None: {"state": "fault" if part == "voice" and (y - x > 5 or x <= a + 6.005 < y)
                                                             else "ok", "share": 0.2}
    material.old_hits = lambda x, y: [h for h in (a + 6.005,) if x <= h < y]
    material.lyrics["lines"] = [*material.lyrics["lines"], {"places": [[a + 6.01, a + 8]]}]    # a second start a hair later
    plan = forms.plan(HELD, material)
    said = [x for s in plan["sections"] for x in s["instead"] if "left out" in x]
    assert said and all(float(x.split("-")[1].split(":")[0]) - float(x.split()[1].split("-")[0]) >= 0.5 for x in said), said


@pytest.mark.parametrize("kind", ["verse", "break"])
def test_a_line_that_stays_with_old_drums_gets_our_full_beat_but_never_in_a_break_and_is_named(monkeypatch, kind):
    """The lead: neither under 70 % nor a silent pass; put our beat under it where that is no break or build, and name it."""
    monkeypatch.setattr(forms, "LINES_KEPT", 0.999)
    form = HELD if kind == "verse" else HOOK_FIRST                # whose break is sung through
    material, (a, b) = old_drummed(lambda x, y: {"take": None, "highpass": None, "why": "no return is clean"}, kind=kind, form=form)
    plan = forms.plan(form, material)
    mine = next(s for s in plan["sections"] if any(tuple(t["take"]) == (a, b) for t in s["takes"]))
    assert mine["kind"] == kind and ({"kick", "snare"} <= set(mine["plays"])) == (kind == "verse"), (mine["name"], mine["plays"])
    assert "kick" not in mine["leaves"] or kind == "break"
    said = next(x for x in mine["instead"] if "named fault" in x)
    assert f"song bars {a:g}-{b:g}" in said, said


def test_one_drop_is_marked_the_main_one_for_the_instrument_to_play_the_hook_in():
    for name in forms.names():
        plan = forms.plan(name, song(lines=34, bars=140), measure=False)
        drops = [s for s in plan["sections"] if s["kind"] == "drop"]
        main = [s for s in drops if s.get("main")]
        assert len(main) == 1 and main[0]["energy"] == max(s["energy"] for s in drops), (name, [s.get("main") for s in drops])


def test_a_drop_walks_voice_s_ranked_list_of_the_hook_to_the_first_piece_that_serves(monkeypatch):
    """The lead: try every place of the hook in a ranked order, never only the first; the piece comes with its fade."""
    from djai.lean.producer import voice_loops

    def row(a, b, start="silent", on=True, drums="ok", fade=0.0):
        return {"from": a, "to": b, "whole": True, "on_beat": on, "start": start, "end": "gap", "fade": [fade, 0.0], "drums": drums}

    material = verse_loop(monkeypatch)
    material.song.audio["mix"] = None
    material.hook_places = lambda use: [(27, 28), (57, 58), (75, 76), (79, 80)]
    all_sung(monkeypatch)
    ranked = [row(57, 58, on=False), row(75, 76, start="through"), row(27, 28, drums="fault"), row(79, 80, "faded", fade=0.1)]
    monkeypatch.setattr(voice_loops, "hook_order", lambda m, places=None: ranked)
    plan = forms.plan(HELD, material, measure=False)
    chops = next(s for s in plan["sections"] if s["job"] == "drop-chops")
    mine = [(tuple(t["take"]), t.get("fade")) for t in chops["takes"] if t["part"] == "voice"]
    assert mine and set((a, tuple(f or ())) for a, f in mine) == {((79, 80), (0.1, 0.0))}, mine
    sung = [t for s in plan["sections"] if s["kind"] != "drop" for t in s["takes"] if t["part"] == "voice"]
    assert not any("fade" in t for t in sung)                                 # the fade is the chop's, not a line's


def test_the_ranked_list_is_read_off_the_song_itself_at_half_or_double_time(monkeypatch):
    """Song 95 at half time: the re-counted copy holds no audio to read the list from."""
    from djai.lean.producer import voice_loops

    material = verse_loop(monkeypatch)
    material.song.audio["mix"] = None
    material.bpm = 64.0
    all_sung(monkeypatch)
    material.hook_places = lambda use: [(27, 28)]
    asked = []
    monkeypatch.setattr(voice_loops, "hook_order", lambda m, places=None: (asked.append(m), [
        {"from": 27, "to": 28, "whole": True, "on_beat": True, "start": "silent", "end": "gap", "fade": [0.0, 0.0], "drums": "ok"}])[1])
    plan = forms.plan(HELD, material, bpm=128, measure=False)
    assert asked and all(m is material for m in asked)
    cut = [t for s in plan["sections"] if s["job"] == "drop-chops" for t in s["takes"] if t["part"] == "voice"]
    assert cut and all(t["stretch"] == 2 and 27 <= t["take"][0] < t["take"][1] <= 28 for t in cut), cut


def test_the_fade_of_a_chop_is_counted_in_the_remix_s_beats(monkeypatch):
    """Voice reads the fade in song beats; the take's own is in the remix's: at double time half as many."""
    from djai.lean.producer import voice_loops

    material = verse_loop(monkeypatch)
    material.song.audio["mix"] = None
    material.bpm = 256.0
    all_sung(monkeypatch)
    material.hook_places = lambda use: [(27, 29)]
    monkeypatch.setattr(voice_loops, "hook_order", lambda m, places=None: [
        {"from": 27, "to": 29, "whole": True, "on_beat": True, "start": "faded", "end": "gap", "fade": [0.2, 0.0], "drums": "ok"}])
    plan = forms.plan(HELD, material, bpm=128, measure=False)
    first = next(s for s in plan["sections"] if s["job"] == "drop-chops")       # a later one takes another cut
    cut = [t for t in first["takes"] if t["part"] == "voice"]
    assert cut and all(t["stretch"] == 0.5 and tuple(t["take"]) == (27, 29) and t["fade"] == [0.1, 0.0] for t in cut), cut


def test_a_bar_he_hardly_sings_in_is_never_looped_or_chopped(monkeypatch):
    """Song 66: the build looped a bar 13 % sung. One rule, the draft's (``hook_part.sung_there``): a form picks another."""
    from djai.lean.producer import hook_part

    material = read_voice(monkeypatch, lambda a, b: True)
    material.loops = [{"bar": 25, "bars": 1, "strength": 0.9, "state": "sure", "where": [25]}]
    material.song.audio["mix"] = None
    monkeypatch.setattr(hook_part, "sung_there", lambda m, a, b: not 25 <= a < 26)
    made = forms._Song(material)
    assert made.loop != 25 and 25 not in made.pieces and made.clean_piece(26, 27) and not made.clean_piece(25, 26)


def test_the_form_that_opens_on_the_hook_marks_that_section():
    """The score keeps a section's name: the check reads from it that this hook may come from anywhere in the song."""
    plan = forms.plan(HOOK_FIRST, song(), measure=False)
    names = [s["name"] for s in plan["sections"]]
    assert names[1] == forms.OPENING and names.count(forms.OPENING) == 1
    assert not any(forms.OPENING in s["name"] for s in forms.plan(HELD, song(), measure=False)["sections"])


def test_the_list_of_forms_says_which_of_them_cannot_hold_this_song(monkeypatch):
    keeping(monkeypatch, {name: 0.75 for name in forms.names() if name != "short and contrasted"}, otherwise=0.33)
    listed = forms.tool(song())
    mine = listed[listed.index('"short and contrasted"'):]
    assert "NOT FOR THIS SONG" in mine.split('\n- "')[0] and "33%" in mine.split('\n- "')[0]
    assert listed.count("NOT FOR THIS SONG") == 1 and "THE FORMS" in forms.tool(None)


def every_form():
    from djai.lean.producer import styles

    return [*forms.names(), *(f"{style}: {a.name}" for style in styles.names() for a in styles.style(style).arrangements)]


def who_leads(kind: str):
    """A made song whose hook is played, sung only (no played figure), or not read at all."""
    material = song(played=kind == "played")
    if kind == "sung":
        material.tunes = {"hook": SimpleNamespace(part="voice", bars=4, where=[27, 75], from_=27)}
        material.tunes["sung"] = material.tunes["hook"]
    if kind == "none":
        material.tunes = {}
    return material


@pytest.mark.parametrize("kind", ["played", "sung", "none"])
def test_no_form_of_any_style_holds_a_drop_in_which_nothing_leads(kind):
    """Song 66's tool-only remix had three drops with no lead and no hook: the checks take a lead instrument, the hook's
    recording or the singer's own hook, and a chop of another bar is none of them."""
    for name in every_form():
        material = who_leads(kind)
        plan = forms.plan(name, material, measure=False)
        for s in plan["sections"]:
            if s["kind"] != "drop":
                continue
            recorded = "lead" in s["plays"] and any(t["part"] == "melody" for t in s["takes"])
            sung = kind == "sung" and any(t["part"] == "voice" and max(min(t["take"][1], w + 4) - max(t["take"][0], w) for w in (27, 75)) >= 2
                                          for t in s["takes"])
            lines = s["voice"] in ("verses", "more", "hook-lines", "every-second") and any(t["part"] == "voice" for t in s["takes"])
            assert s["leads"] and (recorded or sung or lines or "lead" in s["plays"]), (name, s["name"], s["plays"], s["takes"])
            assert ("recorded hook" in s["leads"]) == recorded and ("singer's hook" in s["leads"]) == (sung and not recorded), (name, s)


def unled(section) -> list[tuple[float, float]]:
    """The stretches of a drop, before its last bar, that no take leads: the singer, or the hook's recording as the lead."""
    first, end = section["from"], section["to"] - 1
    spans = sorted((t["at"], t["at"] + t["take"][1] - t["take"][0]) for t in section["takes"]
                   if t["part"] == "voice" or "lead" in section["plays"])
    out, free = [], first
    for a, b in [*spans, (end, end)]:
        if min(a, end) - free > (0.07 if free <= first + 1e-9 else 1.01):
            out.append((free, min(a, end)))
        free = max(free, b)
    return out if spans else [(first, end)] if end > first else []


@pytest.mark.parametrize("kind", ["played", "sung", "none"])
def test_every_drop_is_led_from_its_first_beat_and_goes_one_bar_at_most_without_a_lead(kind):
    """The lead's order: a drop that waits for its lead is heard as a hole. A pick-up may come in before the drop."""
    for name in every_form():
        plan = forms.plan(name, who_leads(kind), measure=False)
        for s in plan["sections"]:
            if s["kind"] != "drop":
                continue
            holes = unled(s)
            if kind == "none":                          # no hook to take: the lead instrument answers where nothing sings
                assert not holes or "lead" in s["plays"], (name, s["name"], holes)
            else:
                assert not holes, (name, s["name"], holes, s["takes"])


@pytest.mark.parametrize("kind", ["played", "sung"])
def test_a_drop_of_chops_has_the_song_s_own_music_under_it(kind):
    """The lead's order: chops, kick and bass alone left a hole at 400 to 1000 Hz (the chord part is the form's "chords")."""
    seen = 0
    for name in every_form():
        plan = forms.plan(name, who_leads(kind), measure=False)
        for s in plan["sections"]:
            if s["kind"] != "drop" or s["voice"] not in ("chops", "loop"):
                continue
            seen += 1
            under = [t for t in s["takes"] if t["part"] == "melody"]
            assert under, (name, s["name"], s["takes"])
            assert sum(t["take"][1] - t["take"][0] for t in under) >= s["to"] - s["from"] - 1, (name, s["name"], under)
    assert seen


HOOK_FIRST = "opens on the hook"


@pytest.mark.parametrize("kind", ["played", "sung"])
def test_a_form_opens_on_the_hook_and_drops_16_to_24_bars_after_the_way_in(kind):
    """The lead: 32 to 40 bars is inside our rule but late beside the releases (middle 23). The hook is sung once, a build,
    the drop; the first verse comes behind it."""
    material = who_leads(kind)
    plan = forms.plan(HOOK_FIRST, material, measure=False)
    after, _ = first_drop(plan)
    assert 16 <= after <= 24 and plan["kept"] >= forms.LINES_KEPT
    jobs = [s["job"] for s in plan["sections"]]
    first = next(k for k, s in enumerate(plan["sections"]) if s["kind"] == "drop")
    assert jobs[:3] == ["mix-in", "hook", "build"] and "verse" not in jobs[:first] and "verse" in jobs[first:]
    assert voices(plan, "hook") and all(25 <= t["take"][0] < 33 or 73 <= t["take"][0] < 81 for t in voices(plan, "hook"))
    assert HOOK_FIRST in styles.style("club").forms


def test_a_chop_that_cuts_a_word_is_not_taken_however_strong(monkeypatch):
    """Song 41's best loop starts inside a word and ends in a held note: chopped, it did so fourteen times."""
    made = beats(monkeypatch, {25, 41, 57}, cut_clean=lambda song_, a, b: not (a == 25 or b == 42))
    assert made.loop == 57 and made.pieces and not {25, 41} & set(made.pieces)


def test_what_is_left_of_a_pickup_cut_at_bar_1_is_taken_only_where_it_is_half_a_bar():
    """Song 41: 0.36 of a bar was left of a pickup and brought up until heard: the separator's noise."""
    assert forms._inside([forms._take("voice", 0.125, 1.356, 17.0)], 80) == []
    assert forms._inside([forms._take("voice", 0.125, 3, 17.0)], 80) == [forms._take("voice", 1, 3, 17.875)]
    assert forms._inside([forms._take("voice", 5, 5.125, 17.0)], 80)           # a stutter is meant to be short


def test_no_singing_a_plan_may_take_runs_past_the_end_of_the_song(monkeypatch):
    """Timed words can run past a recording's last sample (the made song of the render tests does): the renderer refuses
    a take that does."""
    from djai.lean.producer import voice_plan

    material = song(lines=30, bars=97)                      # the last line ends at bar 98.5, the song at 98
    made = forms._Song(material)
    assert max(b for _, b in made.phrases) == 98 and max(b for places in made.lines for _, b in places) == 98
    monkeypatch.setattr(voice_plan, "song_lines", lambda song_: [{"no": 1, "same_as": None, "from": 9.5, "to": 12},
                                                                 {"no": 2, "same_as": None, "from": 95.5, "to": 99.25},
                                                                 {"no": 3, "same_as": None, "from": 98.5, "to": 99}])
    made.heard = True
    assert forms._words(made) == [[9.5, 12], [95.5, 98]] and forms._after(made, 20) == [[95.5, 98]]


def test_the_chooser_plans_the_one_form_it_takes_and_never_again_for_that_song(monkeypatch):
    """A plan takes 20 s and more on a real song: planning every liked form for every style took over an hour."""
    made = layouts(monkeypatch)
    material = kind_of_song("long tune")
    first = styles.form_for(material, "club", 124)
    assert len(made) == 1 and styles.form_for(material, "club", 124) == first
    forms.plan(first["name"], material, "full", 124, measure=False)
    assert len(made) == 1


def test_a_form_that_does_not_hold_the_song_s_lines_is_passed_over_for_the_next(monkeypatch):
    material = kind_of_song("long tune")
    first = styles.form_for(material, "club", 124)["name"]
    real = forms.plan
    monkeypatch.setattr(forms, "plan", lambda name, *a, **k: {**real(name, *a, **k), **({"kept": 0.2} if name == first else {})})
    assert styles.form_for(kind_of_song("long tune"), "club", 124)["name"] != first


def test_an_edge_of_a_take_is_read_from_the_voice_once_a_song(monkeypatch):
    from djai.lean.producer import voice

    asked = []
    monkeypatch.setattr(voice, "_edges", lambda song, part, lo, hi: (asked.append((lo, hi)), ([], [], False))[1])
    made = forms._Song.__new__(forms._Song)
    made.heard, made.material = True, SimpleNamespace(song=SimpleNamespace(at=lambda bar: bar * 1000.0))
    other = forms._Song.__new__(forms._Song)                    # another plan of the same song
    other.heard, other.material = True, made.material
    assert made.clean(9, "starts") and other.clean(9, "starts") and made.clean(9, "ends")
    assert len(asked) == 2


def test_breaths_and_snapped_ends_are_read_once_a_song(monkeypatch):
    from djai.lean.producer import voice

    asked = []
    monkeypatch.setattr(voice, "cut_points", lambda song: (asked.append("breaths"), [12.0])[1])
    monkeypatch.setattr(voice, "snap", lambda song, a, b: (asked.append((a, b)), (a, b))[1])
    material = song()
    material.song = SimpleNamespace()
    one, two = forms._Song(material), forms._Song(material)
    assert one.snap(9, 11.5) == two.snap(9, 11.5) == (9, 11.5) and two.breaths == [12.0]
    assert asked == ["breaths", (9, 11.5)]


def test_a_style_may_like_one_of_its_own_arrangements_and_it_is_checked(monkeypatch, tmp_path):
    written = (styles.FOLDER / "club.toml").read_text(encoding="utf-8")
    (tmp_path / "club.toml").write_text(written.replace('forms = ["verses held back"', 'forms = ["club: two drops", "verses held back"'),
                                        encoding="utf-8")
    monkeypatch.setattr(styles, "FOLDER", tmp_path)
    assert styles.problems("club") == []
    (tmp_path / "club.toml").write_text(written.replace('forms = ["verses held back"', 'forms = ["club: no such", "verses held back"'),
                                        encoding="utf-8")
    assert any("no such" in p for p in styles.problems("club"))


def under(fault, hits=()):
    """A stand-in whose music holds old drums: ``fault(a, b, highpass)``; the check hears hits at ``hits`` (song bars)."""
    return SimpleNamespace(take_drums=lambda part, a, b, highpass=None: {"state": "fault" if fault(a, b, highpass or 0) else "ok"},
                           old_hits=lambda a, b, part="voice": [h for h in hits if a <= h < b])


def test_a_take_under_the_singer_is_read_as_it_is_laid_and_filtered_higher_or_left_out_for_those_bars():
    """Amapiano 41, club 66: takes under him read clean in four-bar pieces and failed the check as one take."""
    take = {"part": "music", "take": [25, 33], "at": 41}
    assert forms.clear_under(under(lambda a, b, hz: False), take) == [take]
    assert forms.clear_under(under(lambda a, b, hz: hz < 180), take) == [{**take, "highpass": 180}]
    got = forms.clear_under(under(lambda a, b, hz: a < 28 < b, hits=(27.5,)), take)       # no filter helps: bar 27 goes
    assert got == [{"part": "music", "take": [25, 27], "at": 41}, {"part": "music", "take": [28, 33], "at": 44}], got
    assert forms.clear_under(under(lambda a, b, hz: True), take) == []                    # nothing of it can be played
    voice = {"part": "voice", "take": [25, 33], "at": 41}
    assert forms.clear_under(under(lambda a, b, hz: True), voice) == [voice]              # the singer has his own rule
    half = {"part": "music", "take": [25, 33], "at": 41, "stretch": 2}
    assert [x["at"] for x in forms.clear_under(under(lambda a, b, hz: a < 28 < b, hits=(27.5,)), half)] == [41, 47]


def test_no_dj_way_in_or_out_is_without_bass_for_more_than_eight_bars():
    """Songs 95 and 100: a 16-bar mix-in and mix-out with no bass failed the gate's bass row (running_bass)."""
    for name in forms.names():
        for job in ("mix-in", "mix-out"):
            bare = sum(s.bars for s in forms.form(name).sections if s.job == job and "bass" not in s.plays)
            assert bare <= 8, (name, job, bare)


def test_a_dj_way_in_or_out_is_without_bass_for_eight_bars_at_most_in_every_plan():
    """The lead, from seven releases: bass from bar 9 of a way in at the latest, and until 8 bars before the end."""
    for name in every_form():
        plan = forms.plan(name, song(lines=34, bars=140), measure=False)
        for s in plan["sections"]:
            if "bass" not in s["plays"] and s["kind"] == "intro":
                assert s["to"] <= 1 + forms.DJ_BARE, (name, s["name"], s["from"], s["to"])
            if "bass" not in s["plays"] and s["kind"] == "outro":
                assert s["from"] >= plan["bars"] + 1 - forms.DJ_BARE, (name, s["name"], s["from"], s["to"])


def test_the_check_refuses_a_score_whose_way_in_or_out_goes_without_bass_too_long():
    def score(intro_to, outro_from):
        rows = [("mix-in", "intro", 1, intro_to, "no bass: the form leaves it out"), ("drop", "drop", intro_to, outro_from, ""),
                ("mix-out", "outro", outro_from, 65, "no bass: the form leaves it out")]
        return {"bars": 64, "tracks": [], "sections": [{"name": n, "kind": k, "from": a, "to": b, "energy": 0.5, "why": why}
                                                       for n, k, a, b, why in rows]}

    assert not [x for x in forms.faults(score(9, 57)) if "no bass" in x]
    said = [x for x in forms.faults(score(17, 49)) if "no bass" in x]
    assert len(said) == 2 and "'mix-in'" in said[0] and "'mix-out'" in said[1], said


def test_from_bar_9_and_until_8_before_the_end_the_bass_plays_whatever_the_section_is_called():
    """Bass: "verses held back" and "built drops" kept a hook with no bass in bars 9-16, and the gate counts it thin."""
    for name in every_form():
        plan = forms.plan(name, song(lines=34, bars=140), measure=False)
        for run, past in ((plan["sections"], lambda s: s["to"] > 9), (plan["sections"][::-1], lambda s: s["from"] < plan["bars"] - 7)):
            for s in run:
                if "bass" in s["plays"]:
                    break
                assert s["kind"] == "build" or not past(s), (name, s["name"], s["from"], s["to"])
                assert "bass" in s["plays"] or "no bass" not in s["why"].lower() or s["kind"] == "build" or not past(s)
    rows = [("mix-in", "intro", 1, 9), ("hook", "chorus", 9, 17), ("drop", "drop", 17, 65)]
    score = {"bars": 64, "tracks": [], "sections": [{"name": n, "kind": k, "from": a, "to": b, "energy": 0.5,
                                                     "why": "" if k == "drop" else "no bass: the form leaves it out"}
                                                    for n, k, a, b in rows]}
    said = [x for x in forms.faults(score) if "no bass" in x]
    assert len(said) == 1 and "'hook'" in said[0], said


def test_every_chop_of_a_drop_cut_inside_sound_is_faded_however_it_was_picked(monkeypatch):
    """Song 41: a chop the forms picked themselves started mid-sound with no fade, and the check heard it start dead."""
    from djai.lean.producer import voice_loops

    all_sung(monkeypatch)
    for bpm, stretch in ((124.0, 1), (64.0, 2)):
        material = verse_loop(monkeypatch, lambda a, b: (a, b - a) in ((27, 1), (53, 2)))     # at half time bar 27 is 53
        material.song.audio["mix"] = None
        material.bpm = bpm
        monkeypatch.setattr(voice_loops, "hook_order", lambda m, places=None: [])
        monkeypatch.setattr(voice_loops, "_cuts", lambda song_, a, b: {"start": "faded", "end": "fall", "fade": [0.1, 0.0]})
        plan = forms.plan(HELD, material, bpm=128, measure=False)
        first = next(s for s in plan["sections"] if s["job"] == "drop-chops")
        cut = [t for t in first["takes"] if t["part"] == "voice"]
        # voice reads the cut on the song as the remix counts it, so its beats are the remix's at either speed
        assert cut and all(t.get("stretch", 1) == stretch and t["fade"] == [0.1, 0.25] for t in cut), (bpm, cut)
        sung = [t for s in plan["sections"] if s["kind"] != "drop" for t in s["takes"] if t["part"] == "voice"]
        assert not any("fade" in t for t in sung)
