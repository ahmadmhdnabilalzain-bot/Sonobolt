"""The check before a paid run: every need is said in one line, and one missing thing stops the run. Made folders; no network."""
import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from djai.lean.producer import ready

ENV = {ready.MODEL_ENV: "model-x", ready.VIA_ENV: "api", ready.KEY_ENV: "not-a-key"}


class Machine(ready.Machine):
    """A machine with everything; a test takes one thing away. Nothing is asked over a network."""

    def __init__(self, **changes):
        self.have = {"free_gb": 12.0, "cores": 4, "disk_gb": 100.0, "which": lambda name: f"/usr/bin/{name}", "surge": "", "packs": [],
                     "weights": "", "model": ("ok", "the model answered", 0.0), "ears": ("ok", "the listening service answered", 0.0), **changes}

    def free_gb(self):
        return self.have["free_gb"]

    def cores(self):
        return self.have["cores"]

    def disk_gb(self, path):
        return self.have["disk_gb"]

    def which(self, name):
        return self.have["which"](name)

    def surge_missing(self):
        return self.have["surge"]

    def pack_gaps(self, styles):
        return self.have["packs"]

    def weights_missing(self):
        return self.have["weights"]

    def model(self, env):
        return self.have["model"]

    def ears(self, env):
        return self.have["ears"]


def song(tmp_path, **changes):
    """A booth folder as the producer reads one: the sheet, the words and the parts."""
    folder = tmp_path / "songs" / "7"
    folder.mkdir(parents=True)
    record = {"no": "7", "bpm": 120.0, "beat0": 100, "bars": 64, "key": {"key": "A minor", "camelot": "8A"}, "sections": [], **changes}
    (folder / "song.json").write_text(json.dumps(record))
    (folder / "words.json").write_text(json.dumps([{"word": "la", "start": 1.0, "end": 1.5}]))
    for name in ready.SONG_ARRAYS:
        np.save(folder / f"{name}.npy", np.zeros((16, 2), np.float32))
    return folder


def checked(tmp_path, folder=None, machine=None, env=ENV, **args):
    given = {"style": "any", "hear": False, "cap_usd": 5.0, "ears_cap_usd": 1.5, "rights": "mine", "source": "the owner's file", **args}
    return ready.check(folder or song(tmp_path), given.pop("out", tmp_path / "out"), machine=machine or Machine(), env=env, **given)


def missing(lines):
    return [x.text for x in lines if x.state == "missing"]


def test_with_everything_there_no_line_is_missing_and_each_is_one_sentence(tmp_path):
    lines = checked(tmp_path)
    assert not missing(lines) and {x.state for x in lines} <= {"ok", "not known"}
    assert {x.name for x in lines} >= {"song folder", "tempo, key and bars", "lyric lines", "output folder", "room", "memory", "cores",
                                       "ffmpeg", "synthesizer", "sound packs", "weights", "thinking model", "caps", "rights", "source"}
    assert all("\n" not in x.text and x.text.endswith(".") for x in lines), [x.text for x in lines]
    assert not any(x.name == "listening model" for x in lines)                              # not asked for without --hear
    said = ready.said(lines)
    assert "ok" in said and said.endswith("Ready. This check was free.")


@pytest.mark.parametrize("gone, words", [("drums.npy", "drums.npy"), ("instrumental.npy", "instrumental.npy"), ("song.json", "song.json")])
def test_a_file_the_chain_reads_is_missing(tmp_path, gone, words):
    folder = song(tmp_path)
    (folder / gone).unlink()
    assert any(words in x and "booth.deck" in x for x in missing(checked(tmp_path, folder)))


@pytest.mark.parametrize("left", [b"not an array", b""])                  # a killed build can leave a file empty
def test_a_broken_array_is_as_missing(tmp_path, left):
    folder = song(tmp_path)
    (folder / "bass.npy").write_bytes(left)
    assert any("has broken bass.npy" in x for x in missing(checked(tmp_path, folder)))


def test_no_folder_says_how_to_build_one(tmp_path):
    assert any("no song folder" in x and "booth.deck" in x for x in missing(checked(tmp_path, tmp_path / "nowhere")))


@pytest.mark.parametrize("changes, word", [({"bpm": None}, "tempo"), ({"bars": 0}, "bars"), ({"key": {}}, "key")])
def test_tempo_key_and_bars_must_be_there(tmp_path, changes, word):
    assert any(word in x for x in missing(checked(tmp_path, song(tmp_path, **changes))))


def test_lyric_lines_must_be_there(tmp_path):
    folder = song(tmp_path)
    (folder / "words.json").write_text("[]")
    assert any("lyric" in x for x in missing(checked(tmp_path, folder)))


def test_the_output_may_not_lie_in_the_checkout_and_must_be_writable(tmp_path):
    inside = Path(ready.__file__).resolve().parents[4] / "out-of-place"
    assert any("checkout" in x for x in missing(checked(tmp_path, out=inside)))
    assert not inside.exists()
    (tmp_path / "a-file").write_text("x")
    assert any("cannot be written" in x for x in missing(checked(tmp_path / "b", out=tmp_path / "a-file")))


@pytest.mark.parametrize("machine, word", [
    ({"disk_gb": 2.0}, "disk"), ({"free_gb": 5.0}, "memory"), ({"which": lambda name: None}, "ffmpeg"),
    ({"surge": "Surge XT is not installed: lead.club is missing"}, "Surge"),
    ({"packs": ["inst_qanun"]}, "inst_qanun"), ({"weights": "the tempo reader's weights are not here"}, "weights"),
    ({"model": ("missing", "the key was refused (401)", 0.0)}, "401")])
def test_each_thing_of_the_machine_that_is_missing_is_named(tmp_path, machine, word):
    assert any(word in x for x in missing(checked(tmp_path, machine=Machine(**machine)))), word


def test_the_model_must_be_named_and_the_api_door_needs_its_key(tmp_path):
    assert any(ready.MODEL_ENV in x for x in missing(checked(tmp_path, env={ready.VIA_ENV: "api", ready.KEY_ENV: "k"})))
    assert any(ready.KEY_ENV in x for x in missing(checked(tmp_path / "b", env={ready.MODEL_ENV: "m", ready.VIA_ENV: "api"})))


def test_the_ears_are_asked_only_with_hear(tmp_path):
    refused = Machine(ears=("missing", "the listening service refused the key (403)", 0.0))
    assert not missing(checked(tmp_path, machine=refused))
    named = {**ENV, "DJAI_LISTENER": "qwen"}
    assert any("403" in x for x in missing(checked(tmp_path / "b", machine=refused, env=named, hear=True)))
    assert any("DJAI_LISTENER" in x for x in missing(checked(tmp_path / "c", hear=True)))


@pytest.mark.parametrize("given, word", [({"rights": ""}, "--rights"), ({"source": "  "}, "--source"), ({"cap_usd": 0.0}, "--cap-usd")])
def test_nothing_is_left_to_be_asked_in_the_night(tmp_path, given, word):
    assert any(word in x for x in missing(checked(tmp_path, **given)))


def test_the_command_exits_1_on_anything_missing_and_0_when_ready(tmp_path, monkeypatch, capsys):
    for name, value in ENV.items():
        monkeypatch.setenv(name, value)
    args = SimpleNamespace(folder=song(tmp_path), out=tmp_path / "out", style="any", hear=False, cap_usd=5.0, ears_cap_usd=1.5,
                           rights="mine", source="the owner's file")
    assert ready.run(args, machine=Machine()) == 0 and "Ready." in capsys.readouterr().out
    assert ready.stops(args, machine=Machine()) == []
    assert ready.run(args, machine=Machine(free_gb=3.0)) == 1 and "Not ready" in capsys.readouterr().out
    assert ready.stops(args, machine=Machine(free_gb=3.0))[0].startswith("only 3.0 GB of memory is free")


def test_the_parser_takes_the_same_words_as_make():
    import argparse

    ap = argparse.ArgumentParser()
    ready.parser(ap.add_subparsers(dest="what"), caps=(5.0, 1.5))
    args = ap.parse_args(["ready", "songs/66", "--out", "/tmp/x", "--hear", "--rights", "r", "--source", "s"])
    assert (args.what, str(args.folder), args.hear, args.cap_usd, args.ears_cap_usd, args.style) == ("ready", "songs/66", True, 5.0, 1.5, "any")


def test_the_names_of_the_environment_are_the_producer_s():
    from djai.lean.producer import __main__ as command

    assert (ready.MODEL_ENV, ready.VIA_ENV, ready.KEY_ENV) == (command.MODEL, command.VIA, command.KEY)
    assert set(ready.SONG_ARRAYS) | {"song.json", "words.json"} == {n.removesuffix(".npy") if n.endswith(".npy") else n for n in command.SONG_FILES}


# ---------------------------------------------------------------- the two probes, against stand-ins
class Refused(Exception):
    def __init__(self, status):
        super().__init__(f"status {status}")
        self.status_code = status


@pytest.mark.parametrize("raised, state, word", [(None, "ok", "answered"), (Refused(401), "missing", "401"), (Refused(403), "missing", "403"),
                                                 (Refused(404), "missing", "no model"), (ConnectionError("down"), "missing", "no answer")])
def test_the_thinking_model_is_asked_for_its_listing_only(raised, state, word):
    asked = []

    def client(**kw):
        def retrieve(model):
            asked.append(model)
            if raised:
                raise raised
        return SimpleNamespace(models=SimpleNamespace(retrieve=retrieve))

    got = ready.Machine(api=client).model(ENV)
    assert got[0] == state and word in got[1] and got[2] == 0.0 and asked == ["model-x"]               # a listing: free


def test_the_client_door_is_asked_the_smallest_question():
    asked = []

    def command(cmd, **kw):
        asked.append((cmd, kw["input"]))
        return SimpleNamespace(stdout=json.dumps({"result": "OK", "modelUsage": {"model-x": {}}, "total_cost_usd": 0.0113}), stderr="")

    got = ready.Machine(command=command).model({ready.MODEL_ENV: "model-x", ready.VIA_ENV: "client"})
    assert got[0] == "ok" and len(asked) == 1 and len(asked[0][1]) < 40 and "low" in asked[0][0] and got[2] == 0.0113
    said = lambda cmd, **kw: SimpleNamespace(stdout=json.dumps({"is_error": True, "result": "Invalid API key · 401"}), stderr="")
    got = ready.Machine(command=said).model({ready.MODEL_ENV: "model-x"})
    assert got[0] == "missing" and "401" in got[1]


@pytest.mark.parametrize("status, state, word", [(200, "ok", "answered"), (401, "missing", "401"), (403, "missing", "403")])
def test_the_listening_service_is_asked_for_its_models_only(monkeypatch, status, state, word):
    asked = []

    def get(url, **kw):
        asked.append(url)
        return SimpleNamespace(status_code=status, json=lambda: {"data": [{"id": "qwen3.8-omni-flash"}]})

    env = {"DJAI_LISTENER": "qwen", "DJAI_QWEN_API_KEY": "k", "DJAI_QWEN_ENDPOINT": "http://127.0.0.1:1/compatible-mode/v1",
           "DJAI_EAR_AUDIT": "1"}
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    got = ready.Machine(get=get).ears(env)
    assert got[0] == state and word in got[1] and got[2] == 0.0 and asked == ["http://127.0.0.1:1/compatible-mode/v1/models"]


@pytest.mark.parametrize("usd, said", [(0.0113, "This check cost about US$0.01."), (0.0, "This check was free."),
                                       (None, "This check asked a paid question, and the door named no price.")])
def test_the_last_line_says_what_the_check_cost(tmp_path, monkeypatch, usd, said):
    for name, value in ENV.items():
        monkeypatch.setenv(name, value)
    args = SimpleNamespace(folder=song(tmp_path), out=tmp_path / "out", style="any", hear=False, cap_usd=5.0, ears_cap_usd=1.5,
                           rights="mine", source="the owner's file")
    machine = Machine(model=("ok", "the model answered", usd))
    lines = ready.check(args.folder, args.out, rights="mine", source="s", machine=machine)
    assert ready.said(lines).endswith("Ready. " + said)
    assert ready.stops(args, machine=machine).usd == usd


def test_the_memory_line_names_the_song_and_commit_the_figure_was_measured_on(tmp_path):
    line = next(x for x in checked(tmp_path, machine=Machine(free_gb=5.0)) if x.name == "memory")
    gb, song_no, commit = ready.MEASURED_PEAK
    assert f"{gb:g} GB" in line.text and f"song {song_no}" in line.text and commit in line.text and ready.NEED_GB >= gb


def test_the_weights_are_looked_for_where_torch_keeps_them_without_loading_torch(tmp_path):
    # the check runs in the run's parent, which lives as long as the run does: torch alone is 0.46 GB of it
    code = "import sys; from djai.lean.producer import ready; print(ready.Machine().weights_missing()); print('torch' in sys.modules)"
    env = {**os.environ, "TORCH_HOME": str(tmp_path), "PYTHONPATH": str(Path(ready.__file__).parents[3])}
    asked = lambda: subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, check=True).stdout.splitlines()
    missing, loaded = asked()
    assert str(tmp_path / "hub" / "checkpoints" / ready.WEIGHTS) in missing and loaded == "False"
    (tmp_path / "hub" / "checkpoints").mkdir(parents=True)
    (tmp_path / "hub" / "checkpoints" / ready.WEIGHTS).touch()
    assert asked() == ["", "False"]
