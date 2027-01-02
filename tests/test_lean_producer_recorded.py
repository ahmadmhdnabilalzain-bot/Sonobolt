"""Every recorded take, the song's own and a pack instrument's lead, carries EQ and light compression only."""
from pathlib import Path
from types import SimpleNamespace

import pytest

from djai.lean.producer import engineer, recorded, sound_registry, styles
from djai.lean.producer.render import _channel

STYLES = sorted(p.stem for p in (Path(recorded.__file__).parent / "styles").glob("*.toml"))
DIRTY = [{"kind": "eq", "highpass": 170}, {"kind": "saturation", "drive_db": 3.0}, {"kind": "compressor", "ratio": 6.0},
         {"kind": "clip", "relative": True, "ceiling_db": -2.0}, {"kind": "chorus"}, {"kind": "widen", "side_db": -3.0},
         {"kind": "width", "width": 1.4}]
SONG_PARTS = ("melody", "music", "drums", "bass")
PACK_LEADS = sorted(n for n, s in sound_registry.sounds().items() if s.kind == "notes" and not s.licence.startswith("own synth"))


def takes(strip):
    """One track of every recorded take there is, as a lead or a part of the song."""
    out = [{"name": f"take {part}", "part": part, "role": "lead"} for part in SONG_PARTS]
    out += [{"name": f"take {part} as it is", "part": part} for part in SONG_PARTS]
    out += [{"name": f"lead {sound}", "sound": sound, "role": "lead"} for sound in PACK_LEADS]
    return [t | ({"strip": [dict(d) for d in strip]} if strip else {}) for t in out]


def chain(score, track, style):
    role = recorded.role_of(track)
    job = SimpleNamespace(role=role, part=track.get("part"), clock=SimpleNamespace(bpm=124.0))
    return _channel(track, job, style, {"kick": 0.0, "bass": 0.0, **styles.style(style, score.get("variant")).width})


def test_there_are_pack_instruments_to_hold():
    assert len(PACK_LEADS) > 20 and len(STYLES) >= 5


@pytest.mark.parametrize("style", STYLES)
@pytest.mark.parametrize("strip", [DIRTY, None], ids=["a dirty strip written", "the usual chain"])
def test_every_recorded_take_is_left_with_eq_and_light_compression(style, strip):
    score = {"style": style, "bpm": 124, "tracks": takes(strip)}
    told = recorded.clean_takes(score)
    kinds, most = recorded.allowed(score)
    assert not {"saturation", "clip", "chorus", "doubler", "chain", "widen", "transient", "parallel"} & kinds
    for track in score["tracks"]:
        got = chain(score, track, style)
        assert {k for k, _ in got} <= kinds, (track["name"], got)
        assert all(s.get("ratio", 1) <= most for k, s in got if k == "compressor"), track["name"]
        assert all(s.get("width", 1) <= 1 for k, s in got if k == "width"), track["name"]
    if strip:
        assert len(told) == len(score["tracks"]) and "saturation" in told[0]


def test_the_singer_a_made_synth_and_a_drum_are_not_takes():
    for track in ({"name": "v", "part": "voice"}, {"name": "b", "part": "backing"}, {"name": "s", "sound": "lead.supersaw", "role": "lead"},
                  {"name": "k", "sound": "kick.punch"}, {"name": "p", "sound": PACK_LEADS[0], "role": "chords"}):
        assert not recorded.is_take(track), track


def test_a_bus_that_colours_a_take_lets_it_go():
    score = {"style": "house", "tracks": [{"name": "hook", "part": "melody", "role": "lead"}, {"name": "pad", "sound": "pad.warm"}],
             "buses": {"music": {"tracks": ["hook", "pad"], "strip": [{"kind": "saturation"}]},
                       "glued": {"tracks": [], "strip": [{"kind": "glue"}]}}}
    told = recorded.clean_takes(score)
    assert score["buses"]["music"]["tracks"] == ["pad"] and any("bus" in line for line in told)


def test_a_style_may_allow_more_in_a_field(monkeypatch):
    real = styles.style("house", None)
    more = SimpleNamespace(width=real.width, rules={"light": {"never": ["clip"], "most_ratio": 2.5, "allow": ["saturation", "clip"]}})
    monkeypatch.setattr(styles, "style", lambda *a: more)
    kinds, _ = recorded.allowed({"style": "house"})
    assert "saturation" in kinds and "clip" not in kinds, "what a style names as never stays out"


@pytest.mark.parametrize("kind", ["clip", "saturation", "chorus", "transient"])
def test_no_move_of_the_engineer_can_put_colour_on_a_take(kind):
    score = {"style": "house", "bpm": 124, "tracks": takes([{"kind": "eq"}])}
    for track in score["tracks"]:
        engineer._device(score, track["name"], recorded.role_of(track), kind)["drive_db"] = 3.0
        assert [d["kind"] for d in track["strip"]] == ["eq"], track["name"]
