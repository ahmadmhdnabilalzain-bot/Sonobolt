"""The byte gate says when a build did not finish: a file a killed build left behind is no result."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/ops"))
gate = pytest.importorskip("gate")


@pytest.mark.parametrize("ended, code", [(0, 0), (-9, 1)])
def test_a_build_that_was_killed_is_never_a_result(tmp_path, monkeypatch, capsys, ended, code):
    def run(args, **_):
        if "-c" in args:                                  # the build: it leaves a file and then ends as told
            Path(args[-1]).mkdir(parents=True)
            (Path(args[-1]) / "a.mp3").write_bytes(b"first try")
            return subprocess.CompletedProcess(args, ended)
        return subprocess.CompletedProcess(args, 0)       # the sheet

    monkeypatch.setattr(gate, "engine", lambda work, commit: tmp_path / "abc")
    monkeypatch.setattr(gate, "inputs", lambda work, number: (tmp_path / "S5.mp3", tmp_path / "parts"))
    monkeypatch.setattr(gate.subprocess, "run", run)
    assert gate.main([str(tmp_path / "work"), "HEAD", "5"]) == code
    assert ("BUILD DID NOT FINISH (exit -9)" in capsys.readouterr().out) is (ended != 0)
