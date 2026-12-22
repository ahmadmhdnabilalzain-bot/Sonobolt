"""``intros build --engine groove`` from the command line: no option is dropped in silence, no file overwrites another."""
from __future__ import annotations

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

    def build(song, stems, out, *, number=None):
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
