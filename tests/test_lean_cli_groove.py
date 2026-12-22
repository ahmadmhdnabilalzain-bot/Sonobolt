"""``intros build --engine groove`` from the command line: no option is dropped in silence."""
from __future__ import annotations

import pytest

pytest.importorskip("librosa")
pytest.importorskip("soundfile")

from djai.lean import cli, groove_build  # noqa: E402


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
