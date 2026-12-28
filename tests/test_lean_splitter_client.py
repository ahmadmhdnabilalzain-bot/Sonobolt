"""``split_song`` in process and against a real server with a fake network. The server test needs ffmpeg."""
from __future__ import annotations

import shutil
import socket
import threading
import time

import numpy as np
import pytest
import soundfile as sf

from djai.lean import ModelError
from djai.lean.splitter_service import client as C
from djai.lean.splitter_service import model as M

RATE = 44100
KEY = "k" * 32


def loader(name, settings, heads):
    share = {"vocal": 0.1, "bass": 0.2, "drums": 0.3, "piano": 0.4}
    return lambda c: np.stack([share.get(h, 0.0) * c for h in heads], 1).astype(np.float32)


@pytest.fixture
def song(tmp_path, monkeypatch):
    real = M.Separator
    monkeypatch.setattr(M, "Separator", lambda *a, **k: real(loader=loader))
    mix = (0.6 * np.random.default_rng(0).standard_normal((2 * RATE, 2))).astype(np.float32)
    sf.write(str(tmp_path / "s.wav"), mix, RATE, subtype="FLOAT")
    for name in (C.URL_ENV, C.KEY_ENV):
        monkeypatch.delenv(name, raising=False)
    return tmp_path / "s.wav", mix


def check(paths, mix, tolerance):
    x = {k: sf.read(str(p), dtype="float32", always_2d=True)[0] for k, p in paths.items()}
    assert set(x) == set(C.FILES)
    assert np.abs(x["drums"] + x["bass"] + x["other"] + x["vocals"] - mix).max() < tolerance
    assert np.abs(mix - x["instrumental"] - x["vocals"]).max() < tolerance
    assert np.abs(x["instrumental"] - x["beat_bass"] - x["other"]).max() < tolerance
    assert np.abs(x["drums"] + x["bass"] - x["beat_bass"]).max() < tolerance
    assert np.abs(x["vocals"] - 0.1 * mix).max() < tolerance


def test_in_process(song, tmp_path):
    check(C.split_song(song[0], tmp_path / "out"), song[1], 1e-6)


def test_missing_key_and_plain_http_are_refused(song, tmp_path, monkeypatch):
    monkeypatch.setenv(C.URL_ENV, "http://splitter.example.com")
    with pytest.raises(ModelError, match="https"):
        C.split_song(song[0], tmp_path / "a")
    monkeypatch.setenv(C.URL_ENV, "http://127.0.0.1:9")
    with pytest.raises(ModelError, match="DJAI_SPLITTER_KEY"):
        C.split_song(song[0], tmp_path / "b")
    monkeypatch.setenv(C.KEY_ENV, KEY)
    with pytest.raises(ModelError, match="cannot be reached"):
        C.split_song(song[0], tmp_path / "c")


@pytest.mark.skipif(not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="needs ffmpeg")
def test_on_the_server_at_the_songs_own_level(song, tmp_path, monkeypatch):
    uvicorn = pytest.importorskip("uvicorn")
    from djai.lean.splitter_service.config import Config
    from djai.lean.splitter_service.jobs import Jobs
    from djai.lean.splitter_service.web import create_app

    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    cfg = Config(key=KEY, work=tmp_path / "w")
    server = uvicorn.Server(uvicorn.Config(create_app(cfg, Jobs(cfg, M.Separator)), port=port, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        while not server.started:
            time.sleep(0.02)
        monkeypatch.setenv(C.URL_ENV, f"http://127.0.0.1:{port}")
        monkeypatch.setenv(C.KEY_ENV, KEY)
        monkeypatch.setattr(C, "POLL_S", 0.05)
        check(C.split_song(song[0], tmp_path / "out"), song[1], 1e-5)      # this song is loud: the server used a gain
    finally:
        server.should_exit = True
        thread.join(timeout=10)


def test_in_process_reports_progress_and_keeps_the_time_limit(song, tmp_path, monkeypatch):
    from djai.lean import stems_local
    from djai.lean.splitter_service import pipeline
    monkeypatch.setattr(pipeline, "SEGMENT_S", 0.5)                      # several pieces: progress spans them all
    seen = []
    C.split_song(song[0], tmp_path / "ok", progress=seen.append)
    assert seen == sorted(seen) and seen[-1] == 1.0 and len(seen) > 4 and max(seen[:-1]) <= 0.9 + 1e-9
    monkeypatch.setattr(stems_local, "inference_limit_s", lambda audio_s, runs=1: -1.0)
    with pytest.raises(ModelError, match="limit"):
        C.split_song(song[0], tmp_path / "late")
    assert not list((tmp_path / "late").glob("*.wav"))


@pytest.mark.parametrize("error", [TimeoutError("timed out"), ModuleNotFoundError("No module named 'torch'"),
                                   ModelError("mega.ckpt: SHA-256 is not the pinned value; file removed")])
def test_weights_that_cannot_be_loaded_are_said_plainly(song, tmp_path, monkeypatch, error):
    def broken(*a, **k):
        raise error
    monkeypatch.setattr(M, "Separator", broken)
    with pytest.raises(ModelError, match="weights are missing or cannot be loaded") as got:
        C.split_song(song[0], tmp_path / "out")
    assert str(error) in str(got.value)
