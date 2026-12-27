"""A build that could not read the words of a sung song is held, and a broken model download is tried again."""
import sys
import types

import httpx
import numpy as np
import pytest

from djai.lean import audio_io, lyrics
from djai.lean.groove_types import STEMS
from test_lean_groove_build import RATE, _run, song, stubs  # noqa: F401  (fixtures)


# ------------------------------------------------------------------ the model
def _hub(monkeypatch, cached: bool, downloads: list):
    """A faked faster_whisper: ``downloads`` holds, per online try, an error to raise or None."""
    calls = []

    def model(size, device, compute_type, local_files_only=False):
        calls.append("cache" if local_files_only else "download")
        if local_files_only:
            if not cached:
                raise OSError("not in the local cache")
            return "model"
        error = downloads.pop(0)
        if error:
            raise error
        return "model"

    monkeypatch.setitem(sys.modules, "faster_whisper", types.SimpleNamespace(WhisperModel=model))
    monkeypatch.setattr(lyrics.time, "sleep", lambda s: None)
    return calls


def test_a_cached_model_needs_no_network(monkeypatch):
    calls = _hub(monkeypatch, True, [httpx.ConnectError("offline")])
    assert lyrics.load_model("large-v3-turbo") == "model" and calls == ["cache"]


def test_a_missing_model_is_downloaded_and_a_broken_download_is_tried_again(monkeypatch):
    calls = _hub(monkeypatch, False, [httpx.RemoteProtocolError("server disconnected"), httpx.ConnectError("no route"), None])
    assert lyrics.load_model("large-v3-turbo") == "model"
    assert calls == ["cache", "download", "download", "download"]


def test_a_download_that_keeps_breaking_raises_the_last_error(monkeypatch):
    calls = _hub(monkeypatch, False, [httpx.ConnectError("no route")] * lyrics.MODEL_TRIES)
    with pytest.raises(httpx.ConnectError):
        lyrics.load_model("large-v3-turbo")
    assert calls.count("download") == lyrics.MODEL_TRIES


# ------------------------------------------------------------------ the build
def _breaks(error):
    def transcribe(path, **kw):
        raise error
    sys.modules["djai.lean.lyrics"].transcribe = transcribe
    sys.modules["djai.lean.song_map"].SILENT_VOCAL_DB = -50.0


@pytest.mark.parametrize("error", [httpx.RemoteProtocolError("server disconnected"), httpx.ConnectError("no route")])
def test_a_sung_song_without_words_is_held(stubs, song, tmp_path, error):  # noqa: F811
    _breaks(error)
    rep = _run(song, tmp_path)
    assert (rep["status"], rep["deliver"]) == ("needs_words", "hold")
    assert rep["reason"].startswith("the words of this song could not be read")
    assert type(error).__name__ in rep["deliver_reason"]
    assert (tmp_path / "out" / "09 - tune.mp3").is_file()          # the file is there to hear, and marked


def test_a_song_without_singing_stays_as_before(stubs, song, tmp_path):  # noqa: F811
    path, stems = song
    audio_io.save_wav(stems / "vocals.wav", np.zeros((RATE * 8, 2), np.float32))
    assert "vocals" in STEMS
    _breaks(httpx.ConnectError("no route"))
    rep = _run(song, tmp_path)
    assert rep["status"] == "ok" and "deliver" not in rep
    assert any("no words for the section map" in w for w in rep["warnings"])


def test_words_that_are_heard_as_none_stay_as_before(stubs, song, tmp_path):  # noqa: F811
    sys.modules["djai.lean.lyrics"].transcribe = lambda path, **kw: {"words": []}
    rep = _run(song, tmp_path)
    assert rep["status"] == "ok" and "words_missing" not in rep["one_tempo"]
