"""Licence gate of tools/analysis/fetch_open_data.py (no network)."""
import importlib.util
from pathlib import Path

import pytest

_p = Path(__file__).resolve().parents[1] / "tools" / "analysis" / "fetch_open_data.py"
_spec = importlib.util.spec_from_file_location("fetch_open_data", _p)
fod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fod)


def test_every_listed_source_has_checksums():
    for sid, s in fod.SOURCES.items():
        for f in s["files"]:
            assert len(f["md5"]) == 32, (sid, f["name"])


@pytest.mark.parametrize("sid", ["guitarset", "candombe", "aam_annotations", "egmd_midi"])
def test_cleared_sources_pass(sid):
    assert fod.check_source(sid)["files"]


@pytest.mark.parametrize("sid", ["mtg_jamendo", "giantsteps_beatport_key", "slakh_redux", "salsa_fragments", "nope"])
def test_blocked_or_unlicensed_sources_refused(sid):
    with pytest.raises(fod.Refused):
        fod.check_source(sid, include_large=True)


def test_large_needs_flag():
    with pytest.raises(fod.Refused):
        fod.check_source("groove_full")
    assert fod.check_source("groove_full", include_large=True)


def test_licence_not_in_allowlist_is_refused(monkeypatch):
    monkeypatch.setitem(fod.SOURCES, "x", {**fod.SOURCES["guitarset"], "labels_licence": "CC-BY-NC-4.0"})
    with pytest.raises(fod.Refused):
        fod.check_source("x")


def test_dest_inside_repo_refused():
    assert fod.inside_git_worktree(Path(__file__).resolve().parent)
