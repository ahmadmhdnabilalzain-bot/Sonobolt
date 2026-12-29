"""``intros build --engine groove`` from the command line: no option is dropped in silence, no file overwrites another."""
from __future__ import annotations

import inspect
import re

import pytest

pytest.importorskip("librosa")
pytest.importorskip("soundfile")

from djai.lean import cli, groove_build, groove_export  # noqa: E402


@pytest.mark.parametrize("extra", [["--bass", "on"], ["--energy", "hype"], ["--tease", "drums"], ["--family", "house"],
                                   ["--margin", "0.3"], ["--analysis", "a.json"]])
def test_an_option_of_the_v2_engine_is_refused_not_ignored(tmp_path, monkeypatch, capsys, extra):
    monkeypatch.setattr(groove_build, "build_song", lambda *a, **kw: pytest.fail("built although an option was dropped"))
    with pytest.raises(SystemExit):
        cli.main(["intros", "build", "one.mp3", "--stems", str(tmp_path), "--out", str(tmp_path),
                  "--engine", "groove", *extra])
    assert extra[0] in capsys.readouterr().err


def test_plan_has_no_groove_engine(tmp_path, capsys):
    with pytest.raises(SystemExit):
        cli.main(["intros", "plan", "one.mp3", "--stems", str(tmp_path), "--engine", "groove"])
    assert "--engine" in capsys.readouterr().err


def test_two_songs_with_the_same_tags_get_two_files(tmp_path, monkeypatch, capsys):
    tags = {"artist": "A", "title": "T"}
    monkeypatch.setattr(groove_export, "read_tags", lambda p: dict(tags))
    names = []

    def build(song, stems, out, *, number=None, **kw):
        names.append(groove_export.file_name(tags, song.stem, number=number))
        return {"song": song.name, "status": "refused", "reason": "stub"}
    monkeypatch.setattr(groove_build, "build_song", build)
    cli.main(["intros", "build", "one.mp3", "two.mp3", "three.mp3", "--stems", str(tmp_path), "--out", str(tmp_path),
              "--engine", "groove"])
    assert names[0] == "A - T.mp3" and len(set(names)) == 3


def test_prepare_does_not_offer_the_groove_style(tmp_path, capsys):
    """Its report reads the older edits: every song would come back refused."""
    with pytest.raises(SystemExit):
        cli.main(["prepare", "one.mp3", "--work", str(tmp_path), "--out", str(tmp_path), "--style", "groove"])
    assert "--style" in capsys.readouterr().err


@pytest.mark.parametrize("song, work, said", [("01.mp3", "work", "named tracks"), ("one.mp3", "tracks", "named by number"),
                                              ("1.mp3", "tracks", "named by number")])
def test_set_refuses_inputs_its_planner_cannot_find_before_any_analysis(tmp_path, capsys, monkeypatch, song, work, said):
    monkeypatch.setattr(cli, "analyze", lambda *a, **k: pytest.fail("the slow analysis ran first"))
    with pytest.raises(SystemExit):
        cli.main(["set", song, "--work", str(tmp_path / work), "--out", str(tmp_path / "out")])
    assert said in capsys.readouterr().err


def test_set_accepts_numbered_songs_in_a_tracks_folder(tmp_path):
    assert cli.set_input_error([tmp_path / "01.mp3", tmp_path / "42.flac"], tmp_path / "tracks") is None


def test_every_switch_main_sets_is_put_back_between_tests(_no_switch_of_the_command_line_stays_on):
    """A money cap left in ``cli`` failed a test of another file, only when both ran on one worker (29 December 2026)."""
    lines = re.findall(r"^    global (.+)$", inspect.getsource(cli._run), re.M)
    assert lines and {name for line in lines for name in line.split(", ")} == set(_no_switch_of_the_command_line_stays_on)
