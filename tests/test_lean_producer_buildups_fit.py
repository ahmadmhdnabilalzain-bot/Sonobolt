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


def test_when_none_passes_it_says_so_and_offers_nothing():
    offered, left = fit.pick(build, refuses(*bu.KINDS), ["toms", "riff"], from_bars=(33,))
    assert offered == [] and len(left) == 2
    assert "none passes" in fit.said(offered, left)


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
    assert offered == [] and [kind for kind, _ in left] == ["toms"]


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
