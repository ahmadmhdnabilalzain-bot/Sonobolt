"""`cli mix` and `cli set` drop the render's scratch, after the critic has read it (DJAI-157). Real files; the render
and the critic are stand-ins. The real critic's reads are in ``ears.stream.open_deck_signals`` and ``ears.introcheck``."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from djai.lean import cli
from djai.lean import ears

SCRATCH = ("deck_tracks.npy", "vocal_tracks.npy", "deck_spans.json", "decks/01_a_mix.npy", "deck_signals/a_vocal.npy")
KEPT = ("mix.mp3", "mix.wav", "mix_report.json", "deck_envelopes.npz")


@pytest.fixture
def rendered(tmp_path, monkeypatch):
    out = tmp_path / "o"

    def render_songs(args):
        for d in ("decks", "deck_signals"):
            (out / d).mkdir(parents=True, exist_ok=True)
        for f in SCRATCH:
            if f.endswith(".npy"):
                np.save(out / f, np.zeros(16, np.float32))
            else:
                (out / f).write_text("{}")
        for f in KEPT:
            (out / f).write_bytes(b"x")

    monkeypatch.setattr(cli, "render_songs", render_songs)
    return out


def run(tmp_path, *extra):
    cli.main(["mix", str(tmp_path / "a.mp3"), str(tmp_path / "b.mp3"), "--work", str(tmp_path), "--out",
              str(tmp_path / "o"), *extra])


def test_the_critic_hears_the_scratch_first_then_it_goes_and_the_mix_stays(tmp_path, rendered, monkeypatch):
    heard = []

    def critique(out, work_dirs=None):
        heard.extend(f for f in SCRATCH if (Path(out) / f).is_file())
        return {"score": 9.0, "errors": {}}

    monkeypatch.setattr(ears, "critique", critique)
    run(tmp_path)
    assert heard == list(SCRATCH)
    assert not any((rendered / f).exists() for f in SCRATCH) and not (rendered / "decks").exists()
    assert all((rendered / f).is_file() for f in KEPT)


def test_keep_scratch_keeps_it_and_runs_no_critic(tmp_path, rendered, monkeypatch):
    monkeypatch.setattr(ears, "critique", lambda *a, **k: pytest.fail("no critic asked for"))
    run(tmp_path, "--keep-scratch")
    assert all((rendered / f).is_file() for f in SCRATCH)


@pytest.mark.parametrize("critic", ["raises", "incomplete"])
def test_a_critic_that_did_not_finish_leaves_the_scratch_for_the_next_try(tmp_path, rendered, monkeypatch, critic, caplog):
    def critique(out, work_dirs=None):
        if critic == "raises":
            raise RuntimeError("no")
        return {"score": 9.0, "errors": {"beats": "broke"}}

    monkeypatch.setattr(ears, "critique", critique)
    run(tmp_path)
    assert all((rendered / f).is_file() for f in SCRATCH) and "scratch kept" in caplog.text


def test_the_revise_loop_already_judged_this_render(tmp_path, rendered, monkeypatch):
    from djai.lean import revise_loop

    def revise_render(args):
        cli.render_songs(args)
        (rendered / "critique.json").write_text(json.dumps({"score": 9.0, "errors": {}}))

    monkeypatch.setattr(revise_loop, "revise_render", revise_render)
    monkeypatch.setattr(ears, "critique", lambda *a, **k: pytest.fail("judged twice"))
    run(tmp_path, "--revise", "1")
    assert not (rendered / "decks").exists() and (rendered / "mix.mp3").is_file()


def test_a_file_that_cannot_go_is_reported_by_name_and_the_rest_goes(tmp_path, rendered, monkeypatch, caplog):
    monkeypatch.setattr(ears, "critique", lambda *a, **k: {"errors": {}})
    real = cli.shutil.rmtree

    def locked(p, *a, **k):
        if Path(p).name == "decks":
            raise PermissionError(13, "in use")
        return real(p, *a, **k)

    monkeypatch.setattr(cli.shutil, "rmtree", locked)
    run(tmp_path)
    assert "could not delete decks" in caplog.text and not (rendered / "deck_signals").exists()
