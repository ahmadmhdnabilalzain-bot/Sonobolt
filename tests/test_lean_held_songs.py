"""A song its build holds does not go into a groove mix or set silently."""
import json
from types import SimpleNamespace

import pytest

from djai.lean import cli, groove_build
from djai.lean import groove_deck as gd
from test_lean_groove_deck import CHORUSES, _edit, _song

HOLD = {"status": "needs_words", "reason": "the words could not be read", "deliver": "hold",
        "deliver_reason": "the words could not be read"}
OK = {"status": "ok", "reason": None}


@pytest.fixture
def world(tmp_path, monkeypatch):
    """``verdicts[stem]`` is what the build of that song says; ``built`` lists the builds that ran."""
    song, verdicts, built = _song(sections=CHORUSES), {}, []

    def analyze(path, work, **kw):
        return {"source": {"sha256": path.stem}, "stems": {"paths": {"drums": str(tmp_path / "stems" / "drums.wav")}}}

    def build(path, stems, out, *, deck):
        built.append(path.stem)
        rep = dict(verdicts.get(path.stem, OK))
        if rep["status"] != "refused":
            made = gd.deck_of(path.stem, song, _edit(song, 4), entry_bar=4)
            rep["deck"] = str(gd.save(made, out / f"{path.stem}_deck"))
        return rep

    monkeypatch.setattr(cli, "analyze", analyze)
    monkeypatch.setattr(groove_build, "build_song", build)

    def args(*names, **kw):
        return SimpleNamespace(songs=[tmp_path / f"{n}.mp3" for n in names], work=tmp_path / "work",
                               style="groove", **kw)

    return SimpleNamespace(verdicts=verdicts, built=built, args=args, tmp=tmp_path)


def _screen(world, *names, **kw):
    songs, held = cli._screen_held(world.args(*names, **kw))
    return [s.stem for s in songs], held


@pytest.mark.parametrize("verdict", [HOLD, {"status": "ok_with_issues", "reason": "x", "deliver": "hold",
                                            "deliver_reason": "no version passed the file checks"},
                                     {"status": "refused", "reason": "no beat", "deliver": "hold",
                                      "deliver_reason": "no beat"}], ids=["needs-words", "unmet-check", "refused"])
def test_a_held_song_is_left_out_and_named_with_its_reason(world, verdict):
    world.verdicts["b"] = verdict
    songs, held = _screen(world, "a", "b", "c")
    assert songs == ["a", "c"]
    assert held == [{"song": "b", "reason": verdict["deliver_reason"], "in_the_mix": False}]
    assert verdict["deliver_reason"] in cli._held_line(held[0])


def test_songs_without_deliver_are_as_before(world):
    world.verdicts["b"] = {"status": "ok_with_issues", "reason": "nobody has heard this file"}
    assert _screen(world, "a", "b") == (["a", "b"], [])
    world.verdicts["d"] = {"status": "refused", "reason": "no beat"}
    with pytest.raises(ValueError, match="no beat"):
        _screen(world, "a", "d")


def test_fewer_than_two_songs_is_refused_with_the_reason(world):
    world.verdicts["b"] = HOLD
    with pytest.raises(ValueError, match="fewer than two.*words could not be read"):
        _screen(world, "a", "b")


def test_allow_held_puts_it_in_and_says_so(world):
    world.verdicts["b"] = HOLD
    songs, held = _screen(world, "a", "b", allow_held=True)
    assert songs == ["a", "b"] and held[0]["in_the_mix"] and "--allow-held" in cli._held_line(held[0])


def test_allow_held_cannot_put_in_a_song_without_a_file(world):
    world.verdicts["b"] = {"status": "refused", "reason": "no beat", "deliver": "hold", "deliver_reason": "no beat"}
    songs, held = _screen(world, "a", "b", "c", allow_held=True)
    assert songs == ["a", "c"] and not held[0]["in_the_mix"]


def test_a_saved_deck_stays_held(world):
    world.verdicts["b"] = HOLD
    first = _screen(world, "a", "b", "c")
    assert _screen(world, "a", "b", "c") == first and world.built == ["a", "b", "c"]      # second time: the cache


@pytest.mark.parametrize("record", [{"status": "needs_words", "reason": "no words"},
                                    {"status": "ok_with_issues", "reason": "x"}], ids=["needs-words", "from-qa"])
def test_a_deck_saved_without_the_verdict_cannot_slip_through(world, record):
    """Decks saved before ``deliver`` was kept with them: the status, or the report beside the deck, still holds them."""
    assert _screen(world, "a", "b") == (["a", "b"], [])
    out = world.tmp / "work" / "b" / "groove"
    gd.annotate(out / "b_deck", build=record)
    if record["status"] != "needs_words":
        (out / "b_qa.json").write_text(json.dumps({**record, "deliver": "hold", "deliver_reason": "unmet"}))
    with pytest.raises(ValueError, match="fewer than two"):
        _screen(world, "a", "b")


def test_other_styles_are_not_screened(world):
    a = world.args("a", "b")
    a.style = "djedit"
    assert cli._screen_held(a) == (a.songs, [])
    assert world.built == []


@pytest.mark.parametrize("command", ["mix", "set"])
def test_the_flag_reaches_the_command(command, monkeypatch, tmp_path):
    seen = {}
    monkeypatch.setattr(cli, "render_songs", lambda args, **kw: seen.update(held=args.allow_held))
    monkeypatch.setattr(cli, "run_set", lambda args: seen.update(held=args.allow_held))
    monkeypatch.setattr(cli, "set_input_error", lambda songs, work: None)
    songs = [tmp_path / "a.mp3", tmp_path / "b.mp3"]
    for s in songs:
        s.write_bytes(b"x")
    cli.main([command, *map(str, songs), "--style", "groove", "--allow-held", "--out", str(tmp_path / "out"),
              "--work", str(tmp_path / "work")])
    assert seen == {"held": True}


def test_the_mix_report_reasons_and_exit_status_name_the_held_song(world):
    world.verdicts["b"] = HOLD
    out = world.tmp / "out"
    rep = cli.render_songs(world.args("a", "b", "c", out=out, overlap=8, ceiling=None))
    assert [t["name"] for t in rep["tracks"]] == ["a", "c"] and rep["held_songs"][0]["song"] == "b"
    line = "b: left out of the mix, its build holds it: the words could not be read"
    assert rep["needs_attention"][0] == line
    assert line in (out / "reasons.md").read_text(encoding="utf-8")
    with pytest.raises(SystemExit) as stop:
        cli._exit_on_attention(out)
    assert stop.value.code == cli.NEEDS_ATTENTION


def test_a_set_is_ordered_without_the_held_song(world, monkeypatch):
    world.verdicts["b"] = HOLD
    seen = {}
    monkeypatch.setattr(cli.setplan, "song_profile", lambda sid, root: {"id": sid})

    def plan_order(profiles, **kw):
        seen.update(profiles=[p["id"] for p in profiles], end=kw["end"])
        return {"order": [p["id"] for p in profiles]}

    monkeypatch.setattr(cli.setplan, "plan_order", plan_order)
    monkeypatch.setattr(cli, "render_songs", lambda args: seen.update(mixed=[s.stem for s in args.songs], held=args.held))
    monkeypatch.setattr("djai.lean.reason.explain.after_render", lambda *a: None)
    cli.run_set(world.args("a", "b", "c", out=world.tmp / "out", mvsep_root=None, shape="peak", start=None, end="b",
                           minutes=None))
    assert seen["profiles"] == seen["mixed"] == ["a", "c"] and seen["end"] is None
    assert [h["song"] for h in seen["held"]] == ["b"]
