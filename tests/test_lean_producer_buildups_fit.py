"""The proposer of builds: only those that pass on this song are offered, and the second is not the first again."""
from djai.lean.producer import agent, buildups as bu, buildups_fit as fit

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


def test_a_fall_in_the_last_bar_is_the_hole_and_refuses_nothing():
    only_hole = "the level falls 4.6 dB from bar 12, before the hole."
    assert fit.faults(only_hole, drop=13) == []
    assert fit.faults("the level falls 4.6 dB from bar 12, before the hole; the build at bar 5 has only 2 effect(s) (x).", drop=13) == [
        "the build at bar 5 has only 2 effect(s) (x)"]
    assert fit.faults("the level falls 6.3 dB from bar 11, before the hole.", drop=13) == ["the level falls 6.3 dB from bar 11, before the hole"]


def test_leaving_kinds_out_does_not_make_the_first_build_the_quiet_one():
    offered, _ = fit.pick(build, refuses(), list(bu.KINDS), from_bars=(33, 73), not_like=["loop", "held_word"])
    first, second = (o["build"]["kind"] for o in offered)
    assert first not in bu.QUIET + ("loop", "held_word") and second in bu.QUIET
