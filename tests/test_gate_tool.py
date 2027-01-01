"""The byte gate says "not built" when a build does not finish: a file a killed build left behind is no result."""
from __future__ import annotations

import signal
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/ops"))
gate = pytest.importorskip("gate")

HALF = "import os, sys, pathlib; out = pathlib.Path(sys.argv[3]); out.mkdir(parents=True); (out / 'a.mp3').write_bytes(b'first try'); "
DIES = HALF + f"os.kill(os.getpid(), {int(getattr(signal, 'SIGKILL', 9))})"       # as the kernel does when memory runs out
ENDS = HALF + "print('status', 'ok')"


@pytest.mark.skipif(sys.platform == "win32", reason="a child killed by signal 9")
@pytest.mark.parametrize("build, built", [(ENDS, True), (DIES, False), (HALF + "pass", False)])
def test_a_build_that_did_not_finish_is_never_a_result(tmp_path, monkeypatch, capsys, build, built):
    (tmp_path / "abc").mkdir()
    real, sheets = subprocess.run, []

    def run(args, **kwargs):
        if "-m" in args:                                    # the sheet: only whether it was asked for matters here
            sheets.append(args)
            return subprocess.CompletedProcess(args, 0)
        return real(args, **kwargs)

    monkeypatch.setattr(gate, "BUILD", build)
    monkeypatch.setattr(gate, "engine", lambda work, commit: tmp_path / "abc")
    monkeypatch.setattr(gate, "inputs", lambda work, number: (tmp_path / "S5.mp3", tmp_path / "parts"))
    monkeypatch.setattr(gate.subprocess, "run", run)
    assert gate.main([str(tmp_path / "work"), "HEAD", "5"]) == (0 if built else 1)
    said = capsys.readouterr().out
    assert ("not built" in said) is not built and bool(sheets) is built
    assert ("abc  5  " in said and "not built" not in said) is built
