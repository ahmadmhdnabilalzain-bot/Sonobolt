"""Build-ups: nine kinds that can be played, whose beat runs on while its lows leave, that end in a hole, and that a second
build of the same remix does not repeat."""
import dataclasses
import inspect
import json

import pytest

from djai.lean.producer import agent, buildups as bu, pattern_tools, score, sound_registry

SONG = {"bars": 80, "parts": ["voice", "music", "melody"], "tunes": ["hook", "riff"]}
MATERIAL = {"voice_bar": 17, "tune": "hook", "chords": [[9, "F#m"], [13, "D"]]}      # the song's own, in remix bars
STYLES = ("club", "afro_house", "amapiano")


def made(kind, bars=None, style="club", **more):
    bars = bars or (16 if kind in bu.LONG else 8)
    return bu.build(kind, 9, bars, style=style, key="F# minor", **{**MATERIAL, **more})


def as_score(*builds, style="club"):
    end = max(b["to"] for b in builds) + 4
    out = {"style": style, "bpm": 124, "bars": max(end - 1, 16), "key": "F# minor", "sections": [
        {"name": "all", "kind": "build", "from": 1, "to": max(end - 1, 16) + 1, "energy": 0.7}],
        "tracks": [t for b in builds for t in b["tracks"]], "fx": [f for b in builds for f in b["fx"]]}
    chops = {name: chop for b in builds for name, chop in b["chops"].items()}
    return {**out, "chops": chops} if chops else out


def beat_of(build):
    return {t["name"].split()[-1]: t for t in build["tracks"] if " beat " in t["name"]}


def test_there_are_at_least_eight_kinds_and_an_unknown_one_is_refused_with_the_names():
    assert len(bu.KINDS) >= 8
    with pytest.raises(ValueError, match="toms"):
        made("techno")
    with pytest.raises(ValueError, match="8, 12 or 16"):
        made("toms", bars=6)


@pytest.mark.parametrize("style", STYLES)
@pytest.mark.parametrize("bars", (8, 12, 16))
@pytest.mark.parametrize("kind", sorted(bu.KINDS))
def test_every_kind_can_be_played(kind, bars, style):
    if kind in bu.LONG and bars < 16:
        pytest.skip("a kind made for 16 bars")
    built = made(kind, bars, style)
    assert (built["kind"], built["from"], built["to"]) == (kind, 9, 9 + bars)
    assert score.check(as_score(built, style=style), SONG) == []
    assert built == made(kind, bars, style) and built is not made(kind, bars, style)


@pytest.mark.parametrize("bars,hole", ((8, 1), (16, 1)))
def test_the_beat_runs_on_and_its_lows_leave_step_by_step_until_a_hole(bars, hole):
    built = made("toms", bars, lows="early")
    beat, drop = beat_of(built), 9 + bars
    kick = beat["kick"]
    assert min(p["from"] for p in kick["play"]) == 9 and max(p["to"] for p in kick["play"]) == drop - hole
    points = kick["moves"]["highpass"]
    assert [p[2] for p in points[1:]] == ["hold"] * (len(points) - 1) and len(points) >= 4
    assert [p[1] for p in points] == sorted({p[1] for p in points}) and points[-1][1] >= 160
    assert all(max(p["to"] for p in t["play"]) <= drop - hole for t in beat.values())


def test_a_roll_doubles_as_it_goes():
    roll = next(t for t in made("snare", 8)["tracks"] if t["name"].endswith("roll"))
    per_bar = {}
    for play in roll["play"]:
        if "pattern" in play:
            hits = sum(c != "." for c in play["pattern"])
        else:
            hits = len(play["hits"]) / play["bars"]
        per_bar[play["from"]] = hits
    rates = [per_bar[k] for k in sorted(per_bar)]
    assert rates == sorted(rates) and rates[-1] >= 4 * rates[0]


def test_the_second_build_does_not_repeat_the_first():
    first = bu.build(None, 9, 8, key="A minor", **MATERIAL)
    for seed in range(6):
        second = bu.build(None, 25, 8, key="A minor", not_like=first["ingredients"], seed=seed, **MATERIAL)
        assert second["kind"] != first["kind"]
        assert bu.need_different(first, second) is None, (first["ingredients"], second["ingredients"])


def test_need_different_says_in_words_what_two_builds_share():
    one = {"kind": "toms", "from": 9, "ingredients": ["toms", "noise_riser", "crash", "impact"]}
    same = {**one, "from": 41}
    half = {"kind": "riff", "from": 41, "ingredients": ["riff", "noise_riser", "crash", "reverse_hit"]}
    most = {"kind": "riff", "from": 41, "ingredients": ["riff", "noise_riser", "crash", "impact"]}
    assert "toms" in bu.need_different(one, same)
    assert bu.need_different(one, half) is None
    said = bu.need_different(one, most)
    assert "bar 9" in said and "bar 41" in said and "noise_riser" in said and "half" in said


def test_the_builds_of_a_score_are_read_back_from_its_marks():
    first, second = made("toms"), bu.build("riff", 25, 8, key="F# minor", not_like=made("toms")["ingredients"], **MATERIAL)
    found = bu.builds_in(as_score(first, second))
    assert [(b["kind"], b["from"], sorted(b["ingredients"])) for b in found] == [
        ("toms", 9, sorted(first["ingredients"])), ("riff", 25, sorted(second["ingredients"]))]
    assert bu.builds_in({"tracks": [{"name": "kick"}]}) == []


@pytest.mark.parametrize("style", ("afro_house", "amapiano"))
def test_the_gentle_styles_get_no_snare_roll_and_no_impact_by_default(style):
    for seed in range(12):
        built = bu.build(None, 9, 8, style=style, key="A minor", seed=seed, **MATERIAL)
        assert built["kind"] != "snare" and "impact" not in built["ingredients"]
    assert made("snare", style=style)["kind"] == "snare"          # asked for by name, it is made


def test_a_kind_that_needs_the_song_says_what_it_needs():
    with pytest.raises(ValueError, match="voice_bar"):
        bu.build("loop", 9, 8)
    with pytest.raises(ValueError, match="tune"):
        bu.build("riff", 9, 8)
    for seed in range(12):          # with nothing of the song at hand, only kinds that need none are chosen
        built = bu.build(None, 9, 8, seed=seed)
        assert built["kind"] not in ("loop", "riff", "held_word") and not built["chops"]
        assert "reverse_voice" not in built["ingredients"]


def test_the_producer_gets_a_whole_build_from_one_tool():
    assert "worked_buildup" not in pattern_tools.TOOLS
    for kind in bu.KINDS:
        said = agent.look(None, [{"tool": "build_up", "args": {"from_bar": 9, "bars": 16, "kind": kind, "voice_bar": 17, "tune": "hook", "chords": [[9, "Am"], [17, "F"]]}}])
        assert "TOOL build_up" in said and "cut off" not in said, (kind, len(said))
        got = json.loads(said.split("\n", 1)[1])
        assert got["kind"] == kind and got["tracks"] and got["fx"] is not None


@pytest.mark.parametrize("kind", sorted(set(bu.KINDS) - set(bu.QUIET)))
def test_a_bed_runs_into_the_drop_lower_in_the_hole_and_the_body_stops_there(kind):
    built = made(kind, style="house")          # a style with no one-layer rule: the bed and the body both play
    drop = built["drop_at"]
    hole = drop - (0.25 if kind in bu.LONG else 1)                     # a long climb stops for one beat, not a bar
    bed = next(t for t in built["tracks"] if t["name"].endswith(" bed"))
    assert max(p["to"] for p in bed["play"]) == drop
    (_, before), (at, after, how) = bed["moves"]["level"][0][:2], bed["moves"]["level"][-1]
    assert (at, how) == (hole, "hold") and -12 <= after - before <= -4
    for track in built["tracks"]:
        if kind in track["why"].split("|")[1].split(":")[0].split():          # the body's tracks
            assert track["moves"]["level"][-1] == [hole, -60, "hold"], track["name"]


LINE = {"from": 17.0, "to": 19.0, "start": 17.25}


def voice_of(build):
    return next(t for t in build["tracks"] if t["sound"].startswith("chop.") and t["name"].split()[-1] in ("loop", "word", "line"))


def periods(track):
    """Sixteenths from one start of the loop to the next, stretch by stretch."""
    out = []
    for play in sorted(track["play"], key=lambda p: p["from"]):
        starts = [(h[0] - 1) * 16 + h[1] - 1 for h in play["hits"]]
        out.append(starts[1] - starts[0] if len(starts) > 1 else play["bars"] * 16)
    return out


@pytest.mark.parametrize("bars", (8, 16))
@pytest.mark.parametrize("kind", ("loop", "held_word", "tease"))
def test_the_sung_line_is_the_heart_and_gets_shorter_toward_the_hole(kind, bars):
    built = bu.build(kind, 9, bars, voice_line=LINE)
    voice, hole = voice_of(built), 9 + bars - 1
    assert periods(voice) == [32, 16, 8, 4]
    assert max(p["to"] for p in voice["play"]) == hole and voice["moves"]["level"][-1] == [hole, -60, "hold"]
    chop = built["chops"][voice["sound"][5:]]
    assert chop["from"] >= 17 and chop["from"] + chop["beats"] / 4 <= 19
    assert score.check(as_score(built), SONG) == []


@pytest.mark.parametrize("kind", ("loop", "held_word", "tease"))
def test_the_loop_opens_and_gets_wetter_toward_the_end_and_stops_feeding_the_echo_at_the_hole(kind):
    voice = voice_of(bu.build(kind, 9, 8, voice_line=LINE))
    for what in ("lowpass", "echo", "hall"):
        first, last = voice["moves"][what][0], voice["moves"][what][-1]
        assert first[0] == 9 and last[0] == 16 and last[1] > first[1], what
    assert voice["role"] == "voice"


def test_a_line_may_be_given_as_two_song_bars_and_a_voice_bar_still_does():
    assert voice_of(bu.build("loop", 9, 8, voice_line=[17, 19]))
    assert voice_of(bu.build("loop", 9, 8, voice_bar=17))
    assert not any(t["sound"].startswith("chop.") for t in bu.build("tease", 9, 8)["tracks"])
    with pytest.raises(ValueError, match="voice_line"):
        bu.build("held_word", 9, 8)
    with pytest.raises(ValueError, match="voice_line"):
        bu.build("loop", 9, 8, voice_line=[19, 17])


# ---- the quiet form: no beat, widening, the sung line alone in the last bar -------------------------------------------

QUIET = "widen_then_alone"


@pytest.mark.parametrize("bars", (8, 16))
def test_the_quiet_build_has_no_beat_and_leaves_the_sung_line_alone_in_the_last_bar(bars):
    built = made(QUIET, bars)
    last = 9 + bars - 1
    assert bu.QUIET == (QUIET,)
    assert not any(" beat " in t["name"] or "kit." in t["sound"] or t["sound"].startswith(("kick.", "snare.", "clap.", "hat."))
                   for t in built["tracks"])
    voice = [t for t in built["tracks"] if t["sound"].startswith("chop.")]
    assert len(voice) == 1 and [(p["from"], p["to"]) for p in voice[0]["play"]] == [(last, last + 1)]
    music = [t for t in built["tracks"] if t not in voice]
    assert music and all(max(p["to"] for p in t["play"]) == last + 1 for t in music)       # the music goes on, thinned
    assert score.check(as_score(built), SONG) == []


def value(points, bar):
    """What a move says at ``bar``."""
    return [p[1] for p in points if p[0] <= bar + 1e-9][-1]


def test_the_quiet_build_opens_wide_then_closes_narrow_and_loses_its_lows_in_the_last_bar():
    built = made(QUIET, 8)
    music = [t for t in built["tracks"] if not t["sound"].startswith("chop.")]
    wide = [t for t in music if "width" in t.get("moves", {})]
    assert wide
    for track in wide:
        points = track["moves"]["width"]
        assert points[1][1] > points[0][1] >= 1 > value(points, 16)
    cut = [t["moves"]["highpass"] for t in music if "highpass" in t.get("moves", {})]
    assert cut and all(value(p, 16) >= 90 > value(p, 15.9) for p in cut)                  # the step into the last bar
    assert any(f["kind"] == "riser" and f["to"] == 16 for f in built["fx"])                  # a soft layer rises, and stops


def test_it_is_the_second_build_beside_a_driving_one():
    first = bu.build("toms", 9, 8, key="A minor", **MATERIAL)
    for seed in range(5):
        second = bu.build(None, 41, 8, key="A minor", not_like=first["ingredients"], seed=seed, **MATERIAL)
        assert second["kind"] == QUIET and bu.need_different(first, second) is None
    assert bu.build(None, 9, 8, **MATERIAL)["kind"] not in bu.QUIET                          # a first build drives
    with pytest.raises(ValueError, match="voice_line"):
        bu.build(QUIET, 9, 8)
    assert [b["kind"] for b in bu.builds_in(as_score(made(QUIET)))] == [QUIET]


@pytest.mark.parametrize("kind", ("toms", "hand_drums", "snare", "tease", "loop", "held_word"))
def test_the_song_s_own_music_runs_under_the_build_where_there_is_some(kind):
    built = made(kind, 8, music_bar=17)
    bed = next(t for t in built["tracks"] if t["name"].endswith(" bed"))
    assert bed["part"] == "music" and bed["play"] == [{"take": [17, 25], "at": 9}]
    assert bed["moves"]["level"][-1][2] == "hold" and "lowpass" in bed["moves"]
    sounds = [t.get("sound", "") for t in built["tracks"]]
    assert not any(s.startswith(("pad.", "chords.", "strings", "choir")) for s in sounds)      # no new chords in a build
    assert score.check(as_score(built), SONG) == []


def test_the_quiet_build_s_music_has_width_of_its_own():
    for built in (made("widen_then_alone"), made("widen_then_alone", music_bar=17)):
        music = [t for t in built["tracks"] if "width" in t.get("moves", {})]
        assert music and all(any(d["kind"] == "widen" for d in t["strip"]) for t in music)
        assert score.check(as_score(built), SONG) == []
    own = made("widen_then_alone", music_bar=17)["tracks"]
    assert any(t.get("part") == "music" for t in own) and not any(t.get("sound", "").startswith(("pad.", "chords.")) for t in own)


# ---- only the song's own chords -----------------------------------------------------------------------------------

def pitches(track):
    return {n[3] for play in track["play"] for n in play.get("notes", [])}


@pytest.mark.parametrize("kind", ("chord_pulse", "swell"))
def test_a_build_s_chords_are_the_song_s_own_and_change_where_the_song_s_do(kind):
    from djai.lean.producer import pattern_tools as pt

    built = bu.build(kind, 9, 8, key="F# minor", chords=[[9, "F#m"], [13, "D"]], music_bar=21)
    body = next(t for t in built["tracks"] if t["name"].split()[-1] in ("pulse", "swell"))
    for play in body["play"]:
        name = "F#m" if play["from"] < 13 else "D"
        assert not (play["from"] < 13 < play["to"])                          # no stretch runs over a chord change
        assert {p[:-1] for p in (n[3] for n in play["notes"])} == {p[:-1] for p in pt.voice_chord(name, "open")}, play
    assert min(p["from"] for p in body["play"]) == 9 and max(p["to"] for p in body["play"]) == 16


def test_without_the_song_s_chords_a_build_writes_none():
    for seed in range(14):
        built = bu.build(None, 9, 8, seed=seed, tune="hook", voice_bar=17)
        assert built["kind"] not in ("chord_pulse", "swell", "widen_then_alone")
        assert not any(t.get("sound", "").startswith(("pad.", "chords.", "strings", "choir", "bass.sub")) for t in built["tracks"])
    for kind in ("chord_pulse", "swell"):
        with pytest.raises(ValueError, match="chords"):
            bu.build(kind, 9, 8)
    with pytest.raises(ValueError, match="chords"):
        bu.build("widen_then_alone", 9, 8, voice_bar=17)
    assert bu.build("widen_then_alone", 9, 8, voice_bar=17, music_bar=17)["kind"] == "widen_then_alone"


def test_the_song_s_chords_are_moved_to_the_build_s_bars():
    song = [[1, "Am"], [20, "F"], [23, "G"], [40, "C"]]
    assert bu.chords_under(song, 21, 9, 8) == [[9, "F"], [11, "G"]]
    assert bu.chords_under([], 21, 9, 8) is None and bu.chords_under([[1, "N"]], 21, 9, 8) is None


@pytest.mark.parametrize("bars", (8, 16))
def test_a_build_too_long_to_be_shown_comes_in_pieces_that_lose_nothing(bars):
    every_bar = [[9 + k, c] for k, c in enumerate(["Am", "F", "C", "G"] * 4)]
    ask = {"from_bar": 9, "bars": bars, "kind": "chord_pulse", "chords": every_bar, "style": "house"}      # bed and pulse

    def shown(**more):
        said = agent.look(None, [{"tool": "build_up", "args": {**ask, **more}}])
        assert "cut off" not in said and "could not" not in said, said[-200:]
        return json.loads(said.split("\n", 1)[1])

    first = shown()
    assert first["of"] >= 2 and first["piece"] == 1 and first["fx"] is not None
    tracks = {t["name"]: t for t in first["tracks"]}
    for n in range(2, first["of"] + 1):
        for track in shown(piece=n)["tracks"]:
            if track["name"] in tracks:                        # its plays go on in the track already given
                assert set(track) == {"name", "play"}
                tracks[track["name"]]["play"] += track["play"]
            else:
                tracks[track["name"]] = track
    assert list(tracks.values()) == bu.build("chord_pulse", 9, bars, "house", chords=every_bar)["tracks"]
    with pytest.raises(ValueError, match="piece"):
        pattern_tools.build_up(**ask, piece=first["of"] + 1)


# ---- three shapes of the low end, measured on released remixes: out early, out in the last bar or two, or it stays ----

def highpass(built):
    return beat_of(built)["kick"].get("moves", {}).get("highpass")


def test_the_low_end_may_leave_early_or_late_or_stay():
    early, late, stays = (made("toms", 8, lows=shape) for shape in ("early", "late", "stays"))
    assert highpass(early)[0] == [9, 120] and highpass(early)[-1][1] >= 160                          # out from the first bar
    assert highpass(late)[1][0] >= 9 + 8 - 2 and highpass(late)[-1][1] >= 250                          # the last two bars
    assert highpass(stays) is None and max(p["to"] for p in beat_of(stays)["kick"]["play"]) == 17      # the beat runs into the drop
    for built, shape in ((early, "early"), (late, "late"), (stays, "stays")):
        assert f"lows_{shape}" in built["ingredients"] and score.check(as_score(built), SONG) == []
        assert bu.builds_in(as_score(built))[0]["ingredients"] == sorted(built["ingredients"])
    with pytest.raises(ValueError, match="early, late"):
        made("toms", lows="gone")


def test_the_second_build_takes_another_shape_of_the_low_end():
    first = made("toms")
    assert "lows_early" in first["ingredients"]                                    # the bass is out before every released drop
    for seed in range(4):
        second = bu.build(None, 41, 8, key="F# minor", not_like=first["ingredients"], seed=seed, **MATERIAL)
        assert "lows_late" in second["ingredients"] and bu.need_different(first, second) is None
    assert "lows_early" in bu.build(None, 41, 8, not_like=made("toms", lows="late")["ingredients"])["ingredients"]
    assert "low end" in bu.need_different(first, {**made("riff"), "from": 41})


def test_a_bass_that_stays_needs_a_reason():
    ask = {"from_bar": 9, "bars": 8, "kind": "toms", "lows": "stays"}
    said = agent.look(None, [{"tool": "build_up", "args": ask}])
    assert "could not" in said and "reason" in said
    assert "could not" not in agent.look(None, [{"tool": "build_up", "args": {**ask, "reason": "the song's bass is its hook"}}])


def test_the_quiet_build_takes_the_shapes_too_and_has_three_effects():
    thin, whole = made("widen_then_alone", lows="late"), made("widen_then_alone", lows="stays")
    assert any("highpass" in t.get("moves", {}) for t in thin["tracks"])
    assert not any("highpass" in t.get("moves", {}) for t in whole["tracks"])
    assert {"reverse", "riser"} <= {f["kind"] for f in thin["fx"]}


@pytest.mark.parametrize("style", ("club", "house", "amapiano"))
def test_no_build_is_under_eight_bars(style):
    ask = {"from_bar": 9, "bars": 4, "kind": "toms", "style": style, "reason": "the second drop comes after a short break"}
    said = agent.look(None, [{"tool": "build_up", "args": ask}])
    assert "could not" in said and "8, 12 or 16 bars" in said and "transition" in said
    with pytest.raises(ValueError, match="8, 12 or 16 bars"):
        bu.build("toms", 9, 4, style)


@pytest.mark.parametrize("kind", sorted(bu.KINDS))
def test_a_build_writes_no_bass_and_says_what_the_section_then_needs(kind):
    """Released remixes take the bass out before every drop; a bass of the build's own is refused beside "bass_line"."""
    known = sound_registry.sounds()
    for built in (made(kind), made(kind, music_bar=17, lows="stays")):
        own = [t["name"] for t in built["tracks"] if (t.get("role") or (known[t["sound"]].role if t.get("sound") in known else None)) == "bass"]
        assert own == []
        assert built["section_why"].startswith("no bass")


# ---------------------------------------------------------------- the kit and the beat the score names

FILL = "X.X.X.X.XXXXXXXX"
BEAT = [{"name": "kick", "sound": "kick.house", "values": {"click": 0.3}, "level": -1,
         "play": [{"pattern": "X...X...X.x.X...", "from": 1, "to": 8}, {"pattern": FILL, "from": 8, "to": 9}]},
        {"name": "clap", "sound": "kit.house_clap", "level": -15, "play": [{"pattern": "....X..g....X...", "from": 1, "to": 9}]},
        {"name": "hat", "sound": "kit.house_hat", "level": -1, "swing": 0.2, "choke": "hats",
         "play": [{"pattern": "..x...x...x...x.", "from": 1, "to": 9}]},
        {"name": "hat.open", "sound": "kit.house_openhat", "level": -3, "choke": "hats",
         "play": [{"pattern": "......x.......x.", "from": 1, "to": 9}]},
        {"name": "piano", "sound": "keys.piano", "role": "chords", "play": [{"comp": "x...............", "from": 1, "to": 9}]},
        {"name": "voice", "part": "voice", "play": [{"take": [9, 17], "at": 1}]}]


def drums_of(build):
    known = sound_registry.sounds()
    return {t["name"].split(" ", 1)[1]: t for t in build["tracks"]
            if " beat " in t["name"] and known[t["sound"]].role in ("kick", "snare", "hats", "percussion")}


def test_a_drop_s_loud_layered_claps_play_in_the_build_at_the_build_s_own_level():
    """The draft layers a drop's claps at -2.5 dB; carried into a build so, the build stood level with its drop."""
    loud = [{**t, "level": -2.5} if t["name"] == "clap" else t for t in BEAT]
    loud.insert(2, {**loud[1], "name": "snare layer", "sound": "kit.club_clap"})
    built = bu.build("snare", 9, 8, "club", "F# minor", beat=loud, **MATERIAL)
    drums = drums_of(built)
    assert (drums["beat clap"]["level"], drums["beat clap2"]["level"], drums["beat kick"]["level"]) == (-15, -15, -10)
    roll = next(t for t in built["tracks"] if t["name"].endswith("roll"))
    assert roll["level"] == -15 + bu.BODY
    alone = [{**t, "level": 0} if t["name"] == "clap" else t for t in BEAT]        # one clap: as the score has it
    assert drums_of(bu.build("snare", 9, 8, "club", "F# minor", beat=alone, **MATERIAL))["beat clap"]["level"] == 0


def test_the_build_carries_on_the_score_s_own_kit_and_beat():
    built = bu.build("snare", 9, 8, "club", "F# minor", beat=BEAT, **MATERIAL)
    drums = drums_of(built)
    assert {n: t["sound"] for n, t in drums.items()} == {
        "beat kick": "kick.house", "beat clap": "kit.house_clap", "beat hat": "kit.house_hat", "beat hat2": "kit.house_openhat"}
    assert drums["beat kick"]["values"] == {"click": 0.3} and drums["beat hat"]["swing"] == 0.2
    assert drums["beat kick"]["play"][0]["pattern"] == "X...X...X.x.X..."        # the section's beat, not its last bar's fill
    assert drums["beat clap"]["play"][0]["pattern"] == "....X..g....X..."
    assert drums["beat hat2"]["play"] == [{"pattern": "......x.......x.", "from": 9, "to": 16}]
    assert (drums["beat kick"]["level"], drums["beat clap"]["level"], drums["beat hat"]["level"]) == (-10, -15, -7)
    roll = next(t for t in built["tracks"] if t["name"].endswith("roll"))
    assert (roll["sound"], roll["level"]) == ("kit.house_clap", -15 + bu.BODY)          # at the level the score gives its clap


def test_a_thrown_hit_is_the_score_s_own_clap_at_its_level():
    built = bu.build("hand_drums", 9, 8, "club", "F# minor", beat=BEAT)                      # no sung line to throw
    thrown = [t for t in built["tracks"] if t["name"].endswith("throw")]
    assert [(t["sound"], t["level"]) for t in thrown] == [("kit.house_clap", -21)]


def test_a_beat_may_be_given_short_and_as_hits():
    beat = [{"sound": "kick.afro", "pattern": "X.......X......."},
            {"sound": "shaker.soft", "play": [{"hits": [[1, 1, 0.5], [2, 9, 0.7]], "bars": 2, "from": 1, "to": 9}]}]
    drums = drums_of(bu.build("tease", 9, 8, "afro_house", "F# minor", beat=beat, **MATERIAL))
    assert drums["beat kick"]["play"][0]["pattern"] == "X.......X......."
    assert drums["beat hat"]["play"][0]["hits"] == [[1, 1, 0.5], [2, 9, 0.7]] and drums["beat hat"]["play"][0]["from"] == 9
    assert set(drums) == {"beat kick", "beat hat"}                                # no piece the score does not play


def test_a_beat_with_no_drums_in_it_is_said():
    with pytest.raises(ValueError, match="beat"):
        bu.build("toms", 9, 8, "club", "F# minor", beat=BEAT[-2:], **MATERIAL)


def test_the_score_of_a_build_on_its_own_beat_can_be_played(monkeypatch):
    # as on a machine that has its packs: what is asked here is whether the score's form is right, not what is fetched
    here = {n: dataclasses.replace(s, ready=lambda: True) for n, s in sound_registry.sounds().items()}
    monkeypatch.setattr(sound_registry, "sounds", lambda: here)
    built = bu.build("hand_drums", 9, 8, "club", "F# minor", beat=BEAT, **MATERIAL)
    assert score.check(as_score(built), SONG) == []


def test_the_sub_drop_is_an_effect_and_no_bass_line():
    built = made("toms")
    assert "sub_drop" in built["ingredients"]
    assert next(t for t in built["tracks"] if t["name"].endswith("sub drop"))["role"] == "fx"


def test_where_a_newer_sound_takes_the_pulse_s_place_it_is_played_and_its_brightness_moves(monkeypatch):
    # the synth builder's branch: sound_registry.current names the newer sound, whose tone setting is "brightness"
    monkeypatch.setattr(sound_registry, "current", lambda name: "bass.house" if name == "chords.supersaw" else name, raising=False)
    pulse = next(t for t in made("chord_pulse")["tracks"] if t["name"].endswith("pulse"))
    assert pulse["sound"] == "bass.house" and "values.brightness" in pulse["moves"] and "values.bright" not in pulse["moves"]
    wide = next(t for t in made("widen_then_alone")["tracks"] if t["name"].endswith("wide"))
    assert wide["sound"] == "bass.house"


# ---- never dry, and three things that grow (the checks' "builds" line reads them) ----------------------------------

def moves_of(built):
    return [(t, what, points) for t in built["tracks"] for what, points in t.get("moves", {}).items()]


@pytest.mark.parametrize("kind", sorted(set(bu.KINDS) - set(bu.QUIET)))
def test_every_driving_build_is_wet_three_ways_of_growing_and_throws_the_last_word(kind):
    built = made(kind)
    opening = [points for _, what, points in moves_of(built) if what == "hall" and points[-1][1] > points[0][1]]
    assert opening                                                                          # a room that opens
    assert any(what in ("highpass", "lowpass") and len({p[1] for p in points}) > 1 for _, what, points in moves_of(built))
    assert any(f["kind"] == "riser" for f in built["fx"]) or kind in ("snare", "hand_drums", "toms")      # a rise, or a roll
    throws = [t for t in built["tracks"] if any(f["kind"] == "delay.dub" for f in t.get("fx", []))]
    assert len(throws) == 1 and throws[0]["sound"].startswith("chop.")
    assert made(kind, voice_bar=None, tune="hook") if kind not in ("loop", "held_word") else True


def test_the_quiet_build_s_room_opens_too():
    for built in (made("widen_then_alone"), made("widen_then_alone", music_bar=17)):
        assert any(what == "hall" and points[-1][1] > points[0][1] for _, what, points in moves_of(built))


def test_the_writing_tool_and_the_agent_carry_the_beat_through():
    made = pattern_tools.build_up(9, 8, kind="tease", voice_bar=17, beat=BEAT)
    tracks = made["tracks"]
    assert any(t["sound"] == "kick.house" for t in tracks) and not any(t["sound"].startswith("kit.club") for t in tracks)
    said = agent.look(None, [{"tool": "build_up", "args": {"from_bar": 9, "kind": "tease", "voice_bar": 17, "beat": BEAT}}])
    assert "kit.house_hat" in said
    assert "beat" in inspect.signature(agent.TOOLS["builds"]).parameters and "no bass" in pattern_tools.build_up.__doc__


# ---------------------------------------------------------------- what the score's checks ask of a build


@pytest.mark.parametrize("kind", ("toms", "widen_then_alone"))
def test_where_the_style_asks_a_silent_end_the_build_writes_the_last_beat_silent(kind, monkeypatch):
    from djai.lean.producer import styles

    # the club as it stands asks no silence before a drop (the lead's mend of 1 January 2027); a style that names
    # "build_bars" still gets the silent end
    assert not [f for f in made(kind, style="club", music_bar=17)["fx"] if f["kind"] == "silence"]
    real = styles.style
    monkeypatch.setattr(styles, "style", lambda name, variant=None: dataclasses.replace(
        real(name, variant), rules={**real(name, variant).rules, "build_bars": [8]}) if name == "club" else real(name, variant))
    built = made(kind, style="club", music_bar=17)
    assert [(f["from"], f["to"]) for f in built["fx"] if f["kind"] == "silence"] == [(16.75, 17)]
    assert score.check(as_score(built), SONG) == []
    assert set(built["ingredients"]) == set(bu.builds_in(as_score(built))[0]["ingredients"])     # the silence is no ingredient
    assert not [f for f in made(kind, style="house", music_bar=17)["fx"] if f["kind"] == "silence"]


# ---------------------------------------------------------------- the two 16 bar kinds from the amapiano builder


@pytest.mark.parametrize("kind,layers,effects", (("climb_shaker", ("shaker", "roll"), {"riser", "snare_roll", "silence"}),
                                                 ("climb_hats", ("open hat", "claps", "congas"), {"riser", "reverse", "silence"})))
def test_the_16_bar_climbs_rise_out_of_the_beat_to_a_silent_beat(kind, layers, effects):
    built = made(kind, 16, "amapiano", music_bar=17)
    by = {t["name"].split(" ", 1)[1]: t for t in built["tracks"]}
    assert set(layers) <= set(by)
    for layer in layers[:1] if kind == "climb_shaker" else layers:
        level = by[layer]["moves"]["level"]
        assert level[0][1] < -9 and max(p[1] for p in level if p[1] > -60) >= -2          # from far under to on top
    assert effects <= {f["kind"] for f in built["fx"]}
    assert [(f["from"], f["to"]) for f in built["fx"] if f["kind"] == "silence"] == [(24.75, 25)]
    assert not any(t.get("role") == "bass" or str(t.get("sound", "")).startswith("bass.") for t in built["tracks"] if t.get("role") != "fx")


def test_the_16_bar_climbs_are_not_made_in_8():
    for kind in bu.LONG:
        with pytest.raises(ValueError, match="16 bars"):
            made(kind, 8)
    assert bu.build(None, 9, 8, key="A minor", **MATERIAL)["kind"] not in bu.LONG


def test_a_third_build_may_take_the_low_end_as_an_earlier_one_did_but_not_its_kind():
    first, second = made("toms"), bu.build("riff", 41, 8, lows="late", **MATERIAL)
    third = bu.build("swell", 73, 8, lows="early", later=True, **MATERIAL)
    assert "later" in bu.builds_in(as_score(third))[0]["ingredients"]
    assert bu.need_different(first, third) is None and bu.need_different(second, third) is None
    assert bu.need_different(first, bu.build("toms", 73, 8, later=True, **MATERIAL))
    assert "low end" in bu.need_different(first, bu.build("riff", 73, 8, lows="early", **MATERIAL))


def test_the_wide_rising_instruments_are_held_narrow_enough_for_mono():
    """Measured on a render: at their own width the pitched riser lost 1.2 dB and the swell 2.2 dB of a third octave."""
    swell = next(t for t in made("swell", style="house")["tracks"] if t["name"].endswith("swell"))
    tone = next(t for t in made("hand_drums", style="house")["tracks"] if t["name"].endswith("riser tone"))
    assert max(p[1] for p in swell["moves"]["width"]) <= 0.6 and max(p[1] for p in tone["moves"]["width"]) <= 0.7


# ---------------------------------------------------------------- one tonal layer, where the style asks it


def tonal(built):
    """Our own chord, pad and lead tracks with notes: what the style rules count as a tonal layer."""
    known = sound_registry.sounds()
    return [t["name"] for t in built["tracks"] if "sound" in t and t.get("role", getattr(known.get(t["sound"]), "role", None))
            in ("chords", "texture", "lead") and any("notes" in p or "tune" in p for p in t["play"])]


@pytest.mark.parametrize("kind", sorted(bu.KINDS))
def test_where_the_style_allows_one_tonal_layer_a_build_has_no_two(kind, monkeypatch):
    from djai.lean.producer import styles

    real = styles.style
    monkeypatch.setattr(styles, "style", lambda name, variant=None: dataclasses.replace(
        real(name, variant), rules={**real(name, variant).rules, "build_tonal_layers": 1}) if name == "club" else real(name, variant))
    for music in (None, 17):
        built = made(kind, style="club", **({"music_bar": music} if music else {}))
        assert len(tonal(built)) <= 1, tonal(built)
        assert ("pitched_riser" in built["ingredients"]) == any(n.endswith("riser tone") for n in (t["name"] for t in built["tracks"]))
        assert set(built["ingredients"]) == set(bu.builds_in(as_score(built))[0]["ingredients"])
    if kind in ("chord_pulse", "swell", "riff"):
        assert [n.split(" ", 1)[1] for n in tonal(made(kind, style="club"))] == [{"chord_pulse": "pulse"}.get(kind, kind)]


def test_the_chord_pulse_climbs_enough_to_hold_the_level_when_the_singer_and_the_kick_s_lows_have_left():
    # deepest fall on two drafted remixes, pulse ending at +7: straight 2.7 and 3.3 dB, rising early 2.4 and 2.5 dB
    # (the first read 5.1 dB with the pulse ending at 0)
    pulse = next(t for t in made("chord_pulse", 12)["tracks"] if t["name"].endswith("pulse"))
    points = [p for p in pulse["moves"]["level"] if p[1] > -60]
    assert points[0][1] == -10 and points[-1][1] == 7 and points[-1][2] == "fast"
