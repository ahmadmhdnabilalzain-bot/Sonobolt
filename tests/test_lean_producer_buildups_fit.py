"""The proposer of builds: only those that pass on this song are offered, and the second is not the first again."""
from types import SimpleNamespace

import numpy as np

from djai.lean.producer import agent, buildups as bu, buildups_fit as fit, buildups_judge, checks, render, style_rules, styles

HAVE = {"voice_line": [17, 19], "tune": "hook", "chords": [[9, "Am"], [13, "F"]], "music_bar": 17}


def build(kind, from_bar, not_like=None):
    return bu.build(kind, from_bar, 8, key="A minor", not_like=not_like, **HAVE)


def refuses(*kinds):
    return lambda built: (False, "the level falls 4.9 dB before the hole") if built["kind"] in kinds else (True, "level swing 2.4 dB")


def test_only_kinds_that_pass_are_offered_and_the_rest_are_said_why():
    offered, left = fit.pick(build, refuses("toms", "snare"), ["toms", "snare", "riff", "swell"], from_bars=(33, 73))
    assert [o["build"]["kind"] for o in offered] == ["riff", "swell"]
    assert [kind for kind, _ in left] == ["toms", "snare"] and "4.9 dB" in left[0][1]
    assert [o["said"] for o in offered] == ["level swing 2.4 dB"] * 2


def test_the_second_is_another_kind_with_another_shape_of_the_low_end():
    offered, _ = fit.pick(build, refuses(), list(bu.KINDS), from_bars=(33, 73))
    first, second = (o["build"] for o in offered)
    assert first["kind"] != second["kind"] and bu.need_different(first, second) is None
    assert (first["from"], second["from"]) == (33, 73)


def test_an_earlier_build_s_kind_is_never_offered_again():
    first = build("riff", 33)
    offered, _ = fit.pick(build, refuses(), ["riff", "swell", "toms"], from_bars=(73,), not_like=first["ingredients"])
    assert [o["build"]["kind"] for o in offered] != ["riff"] and offered[0]["build"]["kind"] != "riff"
    assert bu.need_different(first, offered[0]["build"]) is None


def test_when_none_passes_the_nearest_is_offered_with_what_is_wrong_and_never_nothing():
    wrong = {"toms": "dry; too quiet; too short", "riff": "too quiet", "swell": "dry; too quiet"}
    offered, left = fit.pick(build, lambda built: (False, wrong[built["kind"]]), list(wrong), from_bars=(33, 73))
    first, second = offered
    assert first["build"]["kind"] == "riff" and first["fault"] == "too quiet" and "NONE PASSED" in first["said"]
    assert second["build"]["kind"] == "swell" and bu.need_different(first["build"], second["build"]) is None
    assert "too quiet" in fit.said(offered, left)


def test_the_words_give_the_call_for_each_offer():
    offered, left = fit.pick(build, refuses("toms"), ["toms", "riff", "swell"], from_bars=(33, 73))
    text = fit.said(offered, left, ask={"music_bar": 17, "voice_line": [17, 19], "tune": "hook"})
    assert 'kind="riff"' in text and "from_bar=33" in text and "from_bar=73" in text and "LEFT OUT" in text and "toms" in text
    assert "music_bar=17" in text and "not_like" in text and len(text) < agent.TOOL_CHARS


def test_the_agent_can_call_it():
    assert "builds" in agent.TOOLS and "passes" in (agent.TOOLS["builds"].__doc__ or "")


def test_of_what_the_checks_say_only_the_faults_are_kept_not_what_is_worth_a_look():
    text = ("the build at bar 5 is dry: no reverb or delay reaches its growing parts; the level falls 12 dB inside the build at bar 5; "
            "the beat's lows stop at once in bar 11 instead of leaving step by step.")
    assert fit.faults(text) == ["the build at bar 5 is dry: no reverb or delay reaches its growing parts", "the level falls 12 dB inside the build at bar 5"]
    remark = "the level falls 6 dB inside the build at bar 5, in bar 6 (one released build in 18 falls so far)."      # refuses nothing
    assert fit.faults(remark) == []


def test_a_build_is_refused_for_falling_inside_itself_or_standing_too_near_its_drop():
    assert fit.shape_faults([-20, -20, -21, -22, -21, -20, -19, -27], jump=4.0) == []          # the last bar is the hole
    assert fit.shape_faults([-20, -20, -27, -21, -21, -20, -19, -27], jump=4.0) == []          # 7 dB: releases waver so
    said = fit.shape_faults([-20, -20, -32, -21, -21, -20, -19, -27], jump=2.0)
    assert any("falls 12" in x for x in said) and any("2 dB under its drop" in x for x in said)


def test_leaving_kinds_out_does_not_make_the_first_build_the_quiet_one():
    offered, _ = fit.pick(build, refuses(), list(bu.KINDS), from_bars=(33, 73), not_like=["loop", "held_word"])
    first, second = (o["build"]["kind"] for o in offered)
    assert first not in bu.QUIET + ("loop", "held_word") and second in bu.QUIET


def test_each_offer_prints_its_own_song_bars():
    offered, left = fit.pick(build, refuses(), ["toms", "riff"], from_bars=(33, 73))
    offered[0]["ask"], offered[1]["ask"] = {"music_bar": 17}, {"music_bar": 41}
    first, second = fit.said(offered, left).split("\n2. ")
    assert "music_bar=17" in first and "music_bar=41" in second and "music_bar=17" not in second


# ---------------------------------------------------------------- the score's own beat

BEAT = [{"name": "kick", "sound": "kick.house", "level": -1, "play": [{"pattern": "X...X...X.x.X...", "from": 25, "to": 33}]},
        {"name": "hat", "sound": "kit.house_hat", "swing": 0.2, "play": [{"pattern": "..x...x...x...x.", "from": 25, "to": 33}]}]


def test_the_trial_remix_plays_the_score_s_own_beat_around_the_build():
    material = SimpleNamespace(bars=80, parts=["voice", "music"], key="A minor", cents=0.0)
    built = bu.build("toms", fit.TRIAL, 8, key="A minor", beat=bu.grooves(BEAT, 33), **HAVE)
    score = fit._sketch(built, material, 17, 124.0, "club", bu.grooves(BEAT, 33))
    own = {t["sound"]: t for t in score["tracks"] if "sound" in t and t["name"].startswith("sketch ")}
    assert {"kick.house", "kit.house_hat"} <= set(own) and not any(s.startswith(("kick.punch", "kit.club")) for s in own)
    assert own["kick.house"]["level"] == -1 and own["kick.house"]["play"][-1]["pattern"] == "X...X...X.x.X..."
    assert own["kit.house_hat"]["play"][0]["from"] == 1                  # the verse before has its hats, no full beat
    assert [p["from"] for p in own["kick.house"]["play"]] == [fit.TRIAL + 8]


def test_the_beat_is_read_where_the_build_begins_not_where_the_trial_puts_it():
    later = [{"sound": "kick.house", "play": [{"pattern": "X...............", "from": 1, "to": 9},
                                              {"pattern": "X...X...X...X...", "from": 25, "to": 33}]}]
    built = bu.build("toms", 5, 8, key="A minor", beat=bu.grooves(later, 33), **HAVE)
    kick = next(t for t in built["tracks"] if t["name"].endswith("beat kick"))
    assert kick["play"][0]["pattern"] == "X...X...X...X..."


def test_the_offered_call_says_to_give_the_same_beat_again():
    offered, left = fit.pick(build, refuses(), ["toms", "riff"], from_bars=(33,))
    text = fit.said(offered, left, ask={"beat": BEAT, "music_bar": 17})
    assert "beat=<your drum tracks, as here>" in text and "kick.house" not in text


# ---------------------------------------------------------------- old drums under the build


def bleeds(built):
    return (True, "level swing 2.4 dB") if built.get("bare") else (False, "old_drums: Old drums are left in the takes")


def again(built, why):
    return {**built, "bare": True} if why.startswith("old_drums") and not built.get("bare") else None


def test_a_kind_whose_music_brings_old_drums_is_tried_again_without_the_music():
    offered, left = fit.pick(build, bleeds, ["toms", "riff"], from_bars=(33,), again=again)
    assert [(o["build"]["kind"], o["build"]["bare"]) for o in offered] == [("toms", True)] and left == []


def test_a_kind_that_fails_for_another_reason_is_not_tried_again():
    offered, left = fit.pick(build, refuses("toms"), ["toms"], from_bars=(33,), again=again)
    assert offered[0]["fault"] and "bare" not in offered[0]["build"] and [kind for kind, _ in left] == ["toms"]


def test_of_the_lines_on_old_drums_only_a_fault_in_the_build_s_bars_counts():
    line = lambda name, state, bar, text: SimpleNamespace(name=name, state=state, bar=bar, text=text)
    lines = [line("old_drums", "fault", 5, "Old drums are left: track 'b5 bed'. Measured: x"), line("flam", "unsure", 6, "a flam"),
             line("old_drums_trace", "fault", 1, "found in bars 1-4")]
    assert fit.brought(lines, 5, 13) == ["old_drums: Old drums are left: track 'b5 bed'."]


def test_the_offered_call_gives_the_key_and_the_chords_the_build_was_made_with():
    material = SimpleNamespace(key="G minor", chords=[[17, "Gm"], [21, "Eb"]], parts=["voice", "music"])
    ask = fit.asked({"style": "club", "tune": "hook"}, material, 17, [17, 19], 33, 8, bare=False)
    assert ask["key"] == "G minor" and ask["chords"] == [[33, "Gm"], [37, "Eb"]] and ask["music_bar"] == 17
    assert "music_bar" not in fit.asked({"style": "club"}, material, 17, [17, 19], 33, 8, bare=True)
    text = fit.said([{"build": build("toms", 33), "said": "x", "not_like": [], "ask": ask}], [])
    assert 'key="G minor"' in text and 'chords=[[33, "Gm"], [37, "Eb"]]' in text


def test_the_trial_remix_has_a_drop_long_enough_to_be_the_loudest_eight_bars():
    material = SimpleNamespace(bars=80, parts=["voice", "music"], key="A minor", cents=0.0)
    built = bu.build("toms", fit.TRIAL, 8, key="A minor", **HAVE)
    score = fit._sketch(built, material, 17, 124.0, "club")
    drop = next(s for s in score["sections"] if s["kind"] == "drop")
    assert (drop["from"], drop["to"]) == (13, 21)
    kick = next(t for t in score["tracks"] if t["name"] == "sketch kick")
    assert kick["play"][-1]["to"] == 21
    assert next(t for t in score["tracks"] if t["name"] == "sketch music")["play"][-1] == {"take": [25, 33], "at": 13}


# ---------------------------------------------------------------- the score's own rules


def test_what_the_score_s_rules_refuse_in_the_build_s_bars_is_not_offered(monkeypatch):
    def faults(score, material, line=None):
        build = next(s for s in score["sections"] if s["kind"] == "build")
        assert build["why"].startswith("no bass")                       # the rules read the section as the producer writes it
        wide = any(t["name"] == "b5 wide" for t in score["tracks"])
        return ["the score has no outro"] + (["track 'b5 wide' plays in 'build' (bars 5 to 13): new chords only in drops"] if wide else [])

    done = SimpleNamespace(mix=np.full((44100 * 60, 2), 0.1), rate=44100, at=lambda bar: 0)
    monkeypatch.setattr(render, "render", lambda score, material, bars=None: done)
    monkeypatch.setattr(checks, "check", lambda d, score, material, only=None: [SimpleNamespace(name=n, state="ok", bar=None, text="")
                                                                               for n in only])
    monkeypatch.setattr(buildups_judge, "figures", lambda *a, **k: {"level_fall_db": 1, "bass_under_drop_db": 20, "drop_jump_db": 5})
    monkeypatch.setattr(style_rules, "bass_line", lambda m: None)
    monkeypatch.setattr(style_rules, "faults", faults)
    material = SimpleNamespace(bars=80, bpm=124.0, parts=["voice"], key="A minor", cents=0.0, tunes={}, chords=[[1, "Am"]])
    offered, left, _ = fit.offers(material, 33, 17, 73, voice_line=[17, 19], style="club")
    assert len(offered) == 2 and "widen_then_alone" not in [o["build"]["kind"] for o in offered]
    assert "new chords only in drops" in dict(left)["widen_then_alone"] and "no outro" not in str(left)


def test_where_the_music_brings_old_drums_and_the_rules_refuse_a_pad_the_build_has_no_bed(monkeypatch):
    def has(score, name):
        return any(t["name"] == f"b5 {name}" for t in score["tracks"])

    def lines(d, score, material, only=None):
        bed = next((t for t in score["tracks"] if t["name"] == "b5 bed"), {})
        dirty = "part" in bed
        return [SimpleNamespace(name=n, state="fault" if dirty and n == "old_drums" else "ok", bar=5 if dirty and n == "old_drums" else None,
                                text="Old drums are left in the takes" if dirty and n == "old_drums" else "") for n in only]

    def faults(score, material, line=None):
        pads = [n for n in ("bed", "pad", "wide") if has(score, n) and "sound" in next(t for t in score["tracks"] if t["name"] == f"b5 {n}")]
        return [f"track 'b5 {n}' plays in 'build' (bars 5 to 13): new chords and pads only in the drops" for n in pads]

    done = SimpleNamespace(mix=np.full((44100 * 60, 2), 0.1), rate=44100, at=lambda bar: 0)
    monkeypatch.setattr(render, "render", lambda score, material, bars=None: done)
    monkeypatch.setattr(checks, "check", lines)
    monkeypatch.setattr(buildups_judge, "figures", lambda *a, **k: {"level_fall_db": 1, "bass_under_drop_db": 20, "drop_jump_db": 5})
    monkeypatch.setattr(style_rules, "bass_line", lambda m: None)
    monkeypatch.setattr(style_rules, "faults", faults)
    material = SimpleNamespace(bars=80, bpm=124.0, parts=["voice", "music"], key="A minor", cents=0.0, tunes={}, chords=[[1, "Am"]])
    offered, _, _ = fit.offers(material, 33, 17, 73, voice_line=[17, 19], style="club")
    driving, quiet = offered
    assert not any(t["name"].endswith((" bed", " pad", " wide")) for t in driving["build"]["tracks"])
    assert "music_bar" not in driving["ask"] and "chords" not in driving["ask"]
    assert driving["build"]["kind"] not in ("chord_pulse", "swell", *bu.QUIET)
    assert quiet["build"]["kind"] in bu.QUIET and quiet["ask"]["music_bar"] == 17        # its music brought nothing old


def test_the_rules_do_not_weigh_the_trial_remix_s_choice_of_style(monkeypatch):
    # weighing it plans every style's form on the whole song, minutes a trial, and says nothing about a build
    def planned(material):
        raise AssertionError("every style's form was planned")

    monkeypatch.setattr(styles, "suits", planned)
    material = SimpleNamespace(bars=80, parts=["voice"], key="A minor", cents=0.0)
    built = bu.build("toms", fit.TRIAL, 8, key="A minor", **HAVE)
    score = fit.written(fit._sketch(built, material, 17, 124.0, "club"), built)
    assert style_rules._chosen(score, material) == []


# ---------------------------------------------------------------- the song's end, and one kind that cannot be tried


def studio(monkeypatch, render_=None, lines=None, rules=None):
    """The proposer with no song to render: every trial passes unless ``lines``, ``rules`` or ``render_`` says otherwise."""
    done = SimpleNamespace(mix=np.full((44100 * 70, 2), 0.1), rate=44100, at=lambda bar: 0)
    monkeypatch.setattr(render, "render", render_ or (lambda score, material, bars=None: done))
    monkeypatch.setattr(checks, "check", lines or (lambda d, score, material, only=None:
                                                   [SimpleNamespace(name=n, state="ok", bar=None, text="") for n in only]))
    monkeypatch.setattr(buildups_judge, "figures", lambda *a, **k: {"level_fall_db": 1, "bass_under_drop_db": 20, "drop_jump_db": 5})
    monkeypatch.setattr(style_rules, "bass_line", lambda m: None)
    monkeypatch.setattr(style_rules, "faults", rules or (lambda score, material, line=None: []))
    return done


def a_song(**more):
    return SimpleNamespace(bars=133, bpm=124.0, parts=["voice", "music"], key="A minor", cents=0.0, tunes={},
                           chords=[[1, "Am"], [129, "F"]], **more)


def test_a_song_bar_too_near_the_end_is_held_inside_the_song(monkeypatch):
    studio(monkeypatch)
    offered, _, _ = fit.offers(a_song(), 33, 129, 73, voice_line=[131, 135], style="house")
    assert len(offered) == 2
    for one in offered:
        takes = [p["take"] for t in one["build"]["tracks"] for p in t["play"] if "take" in p]
        chops = [c for c in one["build"]["chops"].values()]
        assert all(b <= 134 for _, b in takes) and all(c["from"] + c["beats"] / 4 <= 134 for c in chops)
        assert one["ask"].get("music_bar", 126) == 126                             # eight bars that the song has


def test_a_kind_that_cannot_be_tried_is_left_out_and_the_others_are_still_offered(monkeypatch):
    tried = []

    def broken(score, material, bars=None):
        tried.append(score)
        if len(tried) == 1:                                     # whichever kind is tried first
            raise render.RenderError("track 'b5 roll': the sound is not here")
        return done

    done = studio(monkeypatch)
    monkeypatch.setattr(render, "render", broken)
    offered, left, _ = fit.offers(a_song(), 33, 17, 73, voice_line=[17, 19], style="house")
    assert len(offered) == 2 and len(left) == 1 and "the sound is not here" in left[0][1]


# ---------------------------------------------------------------- a wider search before giving up


def any_build(kind, from_bar, not_like=None, bars=8, seed=0):
    return {**bu.build(kind, from_bar, bars, key="A minor", not_like=not_like, seed=seed, **HAVE), "bars": bars, "seed": seed}


def wider(from_bar):
    return [(from_bar - 8, {"bars": 16}), (from_bar, {"seed": 1}), (from_bar, {"seed": 2})]


def only(**wanted):
    return lambda built: (True, "fine") if all(built[k] == v for k, v in wanted.items()) else (False, "too quiet")


def test_a_longer_build_into_the_same_drop_is_tried_before_giving_up():
    offered, _ = fit.pick(any_build, only(bars=16), ["toms", "riff"], from_bars=(33,), wider=wider)
    built = offered[0]["build"]
    assert (built["from"], built["drop_at"]) == (25, 41) and "fault" not in offered[0]


def test_other_effects_are_tried_before_giving_up():
    offered, _ = fit.pick(any_build, only(seed=2), ["toms", "riff"], from_bars=(33,), wider=wider)
    assert offered[0]["build"]["seed"] == 2 and "fault" not in offered[0]


def test_a_kind_refused_under_the_first_drop_is_still_tried_under_the_second():
    def judge(built):
        if (built["kind"], built["from"]) == ("riff", 73):
            return True, "fine"
        return False, "too quiet" if built["kind"] == "toms" else "too quiet; dry"

    offered, _ = fit.pick(any_build, judge, ["riff", "toms"], from_bars=(33, 73))
    first, second = offered
    assert first["build"]["kind"] == "toms" and first["fault"]
    assert second["build"]["kind"] == "riff" and "fault" not in second


# ---------------------------------------------------------------- judged in the producer's own remix


def remix():
    return {"bars": 80, "sections": [{"name": "verse", "kind": "verse", "from": 1, "to": 33}, {"name": "build", "kind": "build",
                                     "from": 33, "to": 41}, {"name": "drop", "kind": "drop", "from": 41, "to": 81}],
            "tracks": [{"name": "kick", "sound": "kick.punch", "play": [{"pattern": "X...", "from": 1, "to": 81}]},
                       {"name": "low", "sound": "bass.sub", "play": [{"notes": [[1, 1, 4, "A1"]], "bars": 1, "from": 1, "to": 81}]},
                       {"name": "voice", "part": "voice", "play": [{"take": [9, 45], "at": 1}]}],
            "fx": [{"kind": "riser", "from": 33, "to": 41}, {"kind": "crash", "at": 41}]}


def test_in_the_remix_the_build_takes_the_drums_and_bass_of_its_bars_and_the_takes_stay():
    built = bu.build("toms", 25, 16, key="A minor", **{**HAVE, "chords": [[25, "Am"]]})
    score = fit.spliced(remix(), built)
    by = {t["name"]: t for t in score["tracks"]}
    assert [(p["from"], p["to"]) for p in by["kick"]["play"]] == [(1, 25), (41, 81)]
    assert by["voice"]["play"] == [{"take": [9, 45], "at": 1}]                    # the singer carries on into the build
    assert [(s["kind"], s["from"], s["to"]) for s in score["sections"]] == [("verse", 1, 25), ("build", 25, 41), ("drop", 41, 81)]
    assert score["sections"][1]["why"].startswith("no bass")
    assert not any(f["kind"] == "riser" and f["from"] == 33 for f in score["fx"]) and {"kind": "crash", "at": 41} in score["fx"]
    assert remix()["sections"][0]["to"] == 33                                      # the remix given is not changed


def test_the_proposer_judges_in_the_remix_it_is_given_and_a_16_bar_build_has_room_there(monkeypatch):
    seen = []

    def lines(d, score, material, only=None):
        long = any(s["kind"] == "build" and s["to"] - s["from"] == 16 for s in score["sections"])
        seen.append(score)
        return [SimpleNamespace(name=n, state="ok" if long or n != "builds" else "fault", bar=33,
                                text="" if long or n != "builds" else "the build at bar 33 is dry") for n in only]

    studio(monkeypatch, lines=lines)
    offered, _, _ = fit.offers(a_song(), 33, 17, voice_line=[17, 19], style="house", remix=remix())
    assert (offered[0]["build"]["from"], offered[0]["build"]["drop_at"]) == (25, 41) and "fault" not in offered[0]
    assert all(any(t["name"] == "voice" for t in score["tracks"]) for score in seen)


def test_the_16_bar_kinds_are_tried_where_a_longer_build_has_room():
    def judge(built):
        return (True, "fine") if built["kind"] in bu.LONG else (False, "too quiet")

    offered, _ = fit.pick(any_build, judge, ["toms", "riff"], from_bars=(33,), wider=wider, long=bu.LONG)
    assert offered[0]["build"]["kind"] in bu.LONG and "fault" not in offered[0] and offered[0]["build"]["from"] == 25


# ---------------------------------------------------------------- every build the remix has


def long_remix():
    sections = [("intro", 1, 9), ("verse", 9, 13), ("build", 13, 17), ("drop", 17, 33), ("verse", 33, 53), ("build", 53, 65),
                ("drop", 65, 81), ("break", 81, 97), ("build", 97, 113), ("drop", 113, 129)]
    return {"bars": 128, "bpm": 124, "sections": [{"name": k, "kind": k, "from": a, "to": b, "energy": 0.7} for k, a, b in sections],
            "tracks": [{"name": "kick", "sound": "kick.punch", "play": [{"pattern": "X...", "from": 1, "to": 129}]},
                       {"name": "song", "part": "music", "play": [{"take": [21, 33], "at": 53}, {"take": [61, 77], "at": 97}]},
                       {"name": "voice", "part": "voice", "play": [{"take": [9, 13], "at": 9}, {"take": [41, 57], "at": 33}]}], "fx": []}


def test_every_build_of_the_remix_gets_one_at_its_own_length_and_no_two_of_a_kind(monkeypatch):
    studio(monkeypatch)
    offered, _, _ = fit.offers(a_song(), 13, 5, 53, voice_line=[9, 11], style="house", remix=long_remix())
    spans = [(o["build"]["from"], o["build"]["drop_at"]) for o in offered]
    assert spans == [(9, 17), (53, 65), (97, 113)]                  # a 4 bar section takes four bars of what is before it
    assert len({o["build"]["kind"] for o in offered}) == 3 and not any("fault" in o for o in offered)
    assert [o["ask"].get("music_bar") for o in offered][1:] == [21, 61]          # the song under each, read from the remix
    assert [o["ask"]["voice_line"] for o in offered][1] == [55, 57]              # the singer's words just before it


def test_the_remix_is_written_out_once_not_once_a_trial(monkeypatch):
    written = []

    def written_out(score, material=None):
        written.append(score)
        return {k: v for k, v in score.items() if k != "bass_line"}

    studio(monkeypatch)
    monkeypatch.setattr(agent, "written_out", written_out)
    offered, _, _ = fit.offers(a_song(), 13, 5, style="house", remix={**long_remix(), "bass_line": True}, voice_line=[9, 11])
    assert len(offered) == 3 and len(written) == 1
    assert all(s["why"].startswith("no bass") for s in written[0]["sections"] if s["kind"] == "build")


def test_a_trial_plays_only_what_sounds_around_the_build():
    score = {"bars": 128, "sections": [], "fx": [{"kind": "crash", "at": 9}, {"kind": "riser", "from": 60, "to": 65},
                                                {"kind": "silence", "from": 112, "to": 113}],
             "tracks": [{"name": "kick", "play": [{"pattern": "X...", "from": 1, "to": 33}, {"pattern": "X...", "from": 53, "to": 81}]},
                        {"name": "far", "play": [{"notes": [], "bars": 1, "from": 1, "to": 9}]},
                        {"name": "song", "part": "music", "play": [{"take": [1, 17], "at": 1}, {"take": [21, 33], "at": 53}]},
                        {"name": "duck me", "duck": {"by": "far"}, "play": [{"pattern": "X...", "from": 60, "to": 70}]}],
             "buses": {"drums": {"tracks": ["kick", "far"]}}}
    near = fit.near(score, 57, 73)
    by = {t["name"]: t for t in near["tracks"]}
    assert set(by) == {"kick", "song", "duck me"} and by["kick"]["play"] == [{"pattern": "X...", "from": 53, "to": 81}]   # kept whole
    assert by["song"]["play"] == [{"take": [21, 33], "at": 53}] and "duck" not in by["duck me"]
    assert [f.get("from", f.get("at")) for f in near["fx"]] == [60] and near["buses"]["drums"]["tracks"] == ["kick"]
    assert near["bars"] == 128 and score["tracks"][1]["name"] == "far"                    # the score given is not changed


# ---------------------------------------------------------------- a builds= list on the sketch path


def pictures_of(monkeypatch, same=()):
    """Every trial sounds different from the others, but those of the kinds in ``same``, which all sound alike."""
    def rendered(score, material, bars=None):
        kind = next((t["why"].split()[1] for t in score["tracks"] if str(t.get("why", "")).startswith("build@")), "none")
        seed = 7 if kind in same else sum(map(ord, kind))
        return SimpleNamespace(mix=np.random.default_rng(seed).standard_normal((44100 * 70, 2)) * 0.1 * (1 if kind in same else seed % 9 + 1),
                               rate=44100, at=lambda bar: 0)

    studio(monkeypatch, render_=rendered)
    monkeypatch.setattr(fit, "picture", lambda mono, rate, bpm: np.full((64, 8), 0.0 if mono is None else float(np.abs(mono).mean() * 100)))


def test_a_builds_list_is_filled_entry_by_entry_each_at_its_own_length(monkeypatch):
    studio(monkeypatch)
    offered, _, _ = fit.offers(a_song(), 17, 5, style="house", voice_line=[17, 19],
                               builds=[(17, 8, 5, None), (77, 12, 46, None), (125, 12, 46, None)])
    assert [(o["build"]["from"], o["build"]["drop_at"]) for o in offered] == [(17, 25), (77, 89), (125, 137)]
    assert len({o["build"]["kind"] for o in offered}) == 3
    for one in offered:
        ends = [p["to"] for t in one["build"]["tracks"] for p in t["play"] if "to" in p]
        assert max(ends) == one["build"]["drop_at"]


def test_a_section_under_eight_bars_still_gets_eight_and_a_length_between_gets_the_next(monkeypatch):
    studio(monkeypatch)
    offered, _, _ = fit.offers(a_song(), 13, 5, style="house", voice_line=[17, 19], builds=[(13, 4, 5, None), (53, 10, 21, None)])
    assert [(o["build"]["from"], o["build"]["drop_at"]) for o in offered] == [(9, 17), (51, 63)]


def test_a_neighbour_that_sounds_like_the_one_before_is_not_taken(monkeypatch):
    pictures_of(monkeypatch, same=("hand_drums", "toms"))
    offered, left, _ = fit.offers(a_song(), 17, 0, style="house", voice_line=[17, 19], builds=[(17, 8, 5, None), (77, 12, 46, None)])
    kinds = [o["build"]["kind"] for o in offered]
    assert not set(kinds) >= {"hand_drums", "toms"} and len(kinds) == 2 and not any("fault" in o for o in offered)


def test_every_entry_gets_a_build_and_a_named_fault_even_when_nothing_can_be_tried(monkeypatch):
    def broken(score, material, bars=None):
        raise render.RenderError("no sound here")

    studio(monkeypatch, render_=broken)
    offered, _, _ = fit.offers(a_song(), 17, 5, style="house", builds=[(17, 8, 5, None), (77, 12, 46, None)])
    assert [(o["build"]["from"], o["build"]["drop_at"]) for o in offered] == [(17, 25), (77, 89)]
    assert all("no sound here" in o["fault"] for o in offered)


def test_the_trials_of_one_place_are_capped_so_that_a_call_stays_quick(monkeypatch):
    tried = []

    def faults(score, material, line=None):
        tried.append(score)
        return ["track 'b5 bed' plays too much"]

    studio(monkeypatch, rules=faults)
    offered, _, _ = fit.offers(a_song(), 17, 5, style="house", voice_line=[17, 19], builds=[(17, 8, 5, None), (77, 12, 46, None)])
    assert len(offered) == 2 and all(o["fault"] for o in offered) and len(tried) <= 2 * fit.MOST_TRIALS


def test_after_a_roll_a_kind_of_another_family_is_tried_first():
    """A place that has time for one trial must get one that sounds unlike its neighbour."""
    offered, _ = fit.pick(build, refuses(), ["toms", "snare", "riff", "swell"], from_bars=(33, 73))
    assert [o["build"]["kind"] for o in offered] == ["toms", "riff"]
    offered, _ = fit.pick(build, refuses(), ["riff", "swell", "toms"], from_bars=(33, 73))
    assert [o["build"]["kind"] for o in offered] == ["riff", "toms"]


def test_a_builds_call_stops_by_counting_trials_not_by_the_clock(monkeypatch):
    """The same song must draft the same score on a busy machine."""
    import itertools

    def run(seconds_a_look):
        tried, ticks = [], itertools.count(step=seconds_a_look)

        def faults(score, material, line=None):
            tried.append(next(t["why"] for t in score["tracks"] if str(t.get("why", "")).startswith("build@")))
            return ["track 'b5 bed' plays too much"]

        studio(monkeypatch, rules=faults)
        monkeypatch.setattr("time.monotonic", lambda: float(next(ticks)))
        fit.offers(a_song(), 17, 5, style="house", voice_line=[17, 19], builds=[(17, 8, 5, None), (77, 12, 46, None), (125, 12, 50, None)])
        return tried

    quick, slow = run(0), run(1000)
    assert quick == slow and len(quick) == fit.MOST_CALL_TRIALS + 1          # the third place still has its one
