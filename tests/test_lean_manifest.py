"""Every render says what made it, and log lines reach the running job's log."""
import contextlib
import io
import json
import logging
import subprocess

import numpy as np
import pytest
from test_lean_golden import RATE, _song

from djai import __version__
from djai.lean import manifest
from djai.lean.mix import plan, render


@pytest.mark.slow
def test_render_writes_the_manifest_into_mix_report(tmp_path, monkeypatch):
    monkeypatch.delenv("DJAI_SOUND_LIB", raising=False)
    decks = [_song("alpha", 124.0, 12, 1, 110.0, exit_bar=10, hold=2), _song("bravo", 124.0, 12, 2, 146.83)]
    render(decks, plan(decks, overlap=4, rate=RATE), tmp_path, rate=RATE)
    m = json.loads((tmp_path / "mix_report.json").read_text())["manifest"]
    assert m["dependencies"]["numpy"] == np.__version__
    assert m["dependencies"]["python"].count(".") == 2 and m["dependencies"]["ffmpeg"]
    assert m["settings"] == {"rate": RATE, "ceiling_dbtp": -3.0, "overlap": 4}
    assert m["code"].get("commit") or m["code"].get("package_version")


def test_code_version_prefers_build_sha_then_git_then_package(monkeypatch):
    monkeypatch.setenv("DJAI_BUILD_SHA", "abc123")
    assert manifest.code_version() == {"commit": "abc123"}
    monkeypatch.delenv("DJAI_BUILD_SHA")
    outputs = {"rev-parse": "feed", "status": " M mix.py"}
    monkeypatch.setattr(manifest, "_run", lambda *cmd: outputs[cmd[3]])
    assert manifest.code_version() == {"commit": "feed", "uncommitted_changes": True}
    monkeypatch.setattr(manifest, "_run", lambda *cmd: None)
    assert manifest.code_version() == {"package_version": __version__}


def test_missing_or_failing_command_means_no_version(monkeypatch):
    def boom(*a, **k):
        raise subprocess.CalledProcessError(128, "git")

    monkeypatch.setattr(subprocess, "run", boom)
    assert manifest._run("git", "rev-parse", "HEAD") is None
    assert manifest._run("no-such-program-djai") is None


def test_song_versions_reads_an_analysis_record():
    rec = {"version": 2, "source": {"sha256": "s"}, "stems": {"model": "htdemucs"}, "lyrics": {"model": "turbo"}}
    # exact on purpose: no file hash here, mix_report.json outlives the audio (web/retention.py)
    assert manifest.song_versions(rec) == {"analysis_version": 2, "stems_model": "htdemucs", "lyrics_model": "turbo"}
    assert manifest.song_versions({})["analysis_version"] == 1      # first-generation records have no version


def test_log_lines_follow_the_current_stdout():
    """web.jobs swaps sys.stdout to fill each job's log: logging must land there, as print did."""
    routed = io.StringIO()
    with contextlib.redirect_stdout(routed):
        logging.getLogger("djai.lean.cli").info("peak trims: %s", "a +1.0")
    assert routed.getvalue() == "peak trims: a +1.0\n"


def test_warnings_go_to_stderr():
    routed = io.StringIO()
    with contextlib.redirect_stderr(routed):
        logging.getLogger("djai.lean.setplan").warning("skip %s", "07")
    assert routed.getvalue() == "skip 07\n"
