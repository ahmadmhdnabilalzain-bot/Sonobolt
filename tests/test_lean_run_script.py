"""tools/local/run.sh is the one way to run the engine in a cloud session (docs/SETUP.md): it must parse, use the venv
and name every module the engine needs. Static checks only; nothing is installed or run."""
from __future__ import annotations

import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "local" / "run.sh"


def test_the_script_parses():
    assert subprocess.run(["bash", "-n", str(SCRIPT)], capture_output=True).returncode == 0


def test_it_runs_the_venv_python_and_checks_the_stem_and_beat_models():
    text = SCRIPT.read_text(encoding="utf-8")
    assert 'exec "$venv_py"' in text and "$DJ/.venv/bin/python" in text
    for module in ("torch", "demucs", "beat_this", "faster_whisper"):
        assert module in text


def test_setup_docs_and_agents_point_to_it():
    root = SCRIPT.parents[2]
    assert "tools/local/run.sh" in (root / "docs" / "SETUP.md").read_text(encoding="utf-8")
    assert "tools/local/run.sh" in (root / "AGENTS.md").read_text(encoding="utf-8")
