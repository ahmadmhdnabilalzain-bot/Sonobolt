"""A song is undecodable only when FFmpeg says so about its data, every time; our own failures never refuse it."""
import subprocess
from pathlib import Path

import pytest

from djai.lean import cli, decode_check as dc

BAD = (183, "a.mp3: Invalid data found when processing input")


@pytest.fixture(autouse=True)
def no_pause(monkeypatch):
    monkeypatch.setattr(dc, "PAUSE_S", 0.0)


def _decoder(monkeypatch, *answers, machine=False):
    """FFmpeg answers in turn (the last one repeats): ``(exit code, stderr[, stdout])`` or an exception."""
    calls = []                               # the tries on the file
    monkeypatch.setattr(dc, "_machine_works", lambda: machine)

    def run(cmd, **kw):
        a = answers[min(len(calls), len(answers) - 1)]
        calls.append(cmd)
        if isinstance(a, BaseException):
            raise a
        return subprocess.CompletedProcess(cmd, a[0], a[2] if len(a) > 2 else "", a[1])

    monkeypatch.setattr(dc.subprocess, "run", run)
    return calls


def test_bad_data_every_time_is_a_bad_file(monkeypatch):
    calls = _decoder(monkeypatch, BAD)
    with pytest.raises(dc.BadAudio):
        dc.audio_seconds("a.mp3")
    assert len(calls) == dc.ATTEMPTS
    assert "cannot be decoded" in cli._decodes(Path("a.mp3"))


OURS = {"killed": (-9, ""), "signalled": (255, BAD[1]), "out-of-memory": (1, "Cannot allocate memory " + BAD[1]),
        "no-memory": MemoryError(), "cannot-start": OSError(12, "Cannot allocate memory")}
UNCLEAR = {"end-of-file": (1, "a.mp3: End of file"), "codec-parameters": (1, "Could not find codec parameters"),
           "unknown-codec": (1, "Decoder (codec none) not found"), "time-out": subprocess.TimeoutExpired("ffmpeg", 1)}


@pytest.mark.parametrize("answer", OURS.values(), ids=OURS)
def test_a_kill_or_a_full_machine_is_ours_even_when_the_good_clip_works(monkeypatch, answer):
    calls = _decoder(monkeypatch, answer, machine=True)
    with pytest.raises(dc.DecodeFault):
        cli._decodes(Path("a.mp3"))
    assert len(calls) == dc.ATTEMPTS


@pytest.mark.parametrize("answer", UNCLEAR.values(), ids=UNCLEAR)
def test_an_unclear_failure_is_the_files_when_the_machine_decodes_a_good_clip(monkeypatch, answer):
    calls = _decoder(monkeypatch, answer, machine=True)
    with pytest.raises(dc.BadAudio, match="does not finish|cannot read"):
        dc.audio_seconds("a.mp3")
    assert len(calls) == dc.ATTEMPTS


@pytest.mark.parametrize("answer", UNCLEAR.values(), ids=UNCLEAR)
def test_an_unclear_failure_is_ours_when_the_good_clip_fails_too(monkeypatch, answer):
    _decoder(monkeypatch, answer, machine=False)
    with pytest.raises(dc.DecodeFault, match="good clip"):
        dc.audio_seconds("a.mp3")


def test_one_failure_of_ours_among_bad_verdicts_is_still_not_a_bad_file(monkeypatch):
    _decoder(monkeypatch, BAD, (-9, ""), BAD)
    with pytest.raises(dc.DecodeFault):
        dc.audio_seconds("a.mp3")


def test_it_tries_again_and_takes_the_answer(monkeypatch):
    calls = _decoder(monkeypatch, (-9, ""), BAD, (0, "", "out_time_us=2500000\n"))
    assert dc.audio_seconds("a.mp3") == 2.5 and len(calls) == 3


def test_a_file_without_sound_holds_no_audio(monkeypatch):
    _decoder(monkeypatch, (0, "", "out_time_us=0\n"))
    assert cli._decodes(Path("a.mp3")) == "it holds no audio"


def test_the_real_decoder_calls_junk_bad(tmp_path):
    bad = tmp_path / "a.wav"
    bad.write_bytes(b"not audio at all")
    with pytest.raises(dc.BadAudio):
        dc.audio_seconds(bad)


def test_the_good_clip_on_this_machine():
    assert dc._machine_works()


def test_everything_failing_is_ours(monkeypatch):
    monkeypatch.setattr(dc.subprocess, "run", lambda cmd, **kw: subprocess.CompletedProcess(cmd, 1, "", "no idea"))
    assert not dc._machine_works()
    with pytest.raises(dc.DecodeFault):
        dc.audio_seconds("a.mp3")


@pytest.mark.parametrize("name", ["empty.wav", "empty.m4a", "empty.flac", "cut.m4a"])
def test_real_empty_and_truncated_files_are_the_files_fault(tmp_path, name):
    path = tmp_path / name
    if name == "cut.m4a":
        whole = tmp_path / "whole.m4a"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=duration=2", "-c:a", "aac", str(whole)],
                       check=True)
        path.write_bytes(whole.read_bytes()[:2000])
    else:
        path.write_bytes(b"")
    assert "cannot be decoded" in cli._decodes(path)


def test_the_mix_stops_rather_than_leave_the_song_out(tmp_path, monkeypatch):
    _decoder(monkeypatch, (-9, ""))
    monkeypatch.setattr(cli, "analyze", lambda *a, **kw: (_ for _ in ()).throw(RuntimeError("load")))
    with pytest.raises(dc.DecodeFault):
        cli._screen_held(type("A", (), {"songs": [tmp_path / "a.mp3"], "work": tmp_path, "style": "groove"})())
