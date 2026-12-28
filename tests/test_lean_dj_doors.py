"""The two ways to the DJ's model and the command that renames read songs; stand-ins only, no call is made (DJAI-569)."""
import json
from types import SimpleNamespace

import numpy as np
import pytest

from djai.lean.booth import dj
from djai.lean.structure import dj_again, dj_doors, dj_names, folder
from test_lean_dj_names import MUSIC, RATE, record, reply, stems
from test_lean_structure_folder import GRID

MODEL = "made-up-model"


def api(model=MODEL, stop="end_turn", seen=None):
    """A stand-in for ``anthropic.Anthropic``."""
    def make(**given):
        def create(**request):
            if seen is not None:
                seen.append((given, request))
            return SimpleNamespace(model=model, stop_reason=stop, usage=SimpleNamespace(input_tokens=5000, output_tokens=1000),
                                   content=[SimpleNamespace(type="thinking"), SimpleNamespace(type="text", text="ok")])
        return SimpleNamespace(messages=SimpleNamespace(create=create))
    return make


def test_the_api_is_asked_without_tools_and_what_it_cost_is_kept():
    seen = []
    door = dj_doors.ApiDoor(MODEL, "k", api(seen=seen))
    assert door("brief", "sheet") == "ok"
    given, request = seen[0]
    assert given["api_key"] == "k" and request["model"] == MODEL and request["system"] == "brief"
    assert request["messages"] == [{"role": "user", "content": "sheet"}]
    assert not {"tools", "fallbacks", "temperature"} & set(request)
    assert door.spent == [{"tokens_in": 5000, "tokens_out": 1000, "usd": 0.04}]


@pytest.mark.parametrize("answer", [api(model="another"), api(stop="refusal"), api(stop="max_tokens")])
def test_an_answer_that_does_not_count_is_still_paid_for(answer):
    door = dj_doors.ApiDoor(MODEL, "k", answer)
    with pytest.raises(RuntimeError):
        door("brief", "sheet")
    assert door.spent[0]["usd"] == 0.04


def test_the_way_in_comes_from_the_environment_and_no_key_means_no_call(monkeypatch):
    monkeypatch.delenv(dj_doors.VIA, raising=False)
    assert isinstance(dj_doors.door(MODEL), dj_doors.ClientDoor)
    monkeypatch.setenv(dj_doors.VIA, "api")
    monkeypatch.delenv(dj_doors.KEY, raising=False)
    monkeypatch.setenv(dj_names.SWITCH, "on")
    monkeypatch.setenv(dj_names.MODEL, MODEL)
    assert dj_doors.door(MODEL) is None and dj_names.from_env(stems(), RATE) is None
    monkeypatch.setenv(dj_doors.KEY, "k")
    assert isinstance(dj_names.from_env(stems(), RATE).ask, dj_doors.ApiDoor)
    monkeypatch.setenv(dj_doors.VIA, "somehow")
    assert dj_doors.door(MODEL) is None


def test_the_client_way_keeps_what_the_client_billed(monkeypatch):
    def closed_book(model, used):
        def ask(brief, sheet):
            used({"usage": {"input_tokens": 2, "cache_creation_input_tokens": 90, "cache_read_input_tokens": 8,
                            "output_tokens": 50}, "total_cost_usd": 0.0123})
            return "ok"
        return ask

    monkeypatch.setattr(dj, "closed_book", closed_book)
    door = dj_doors.ClientDoor(MODEL)
    assert door("b", "s") == "ok" and door.spent == [{"tokens_in": 100, "tokens_out": 50, "usd": 0.0123}]


def test_the_cost_of_a_song_is_written_in_its_record(monkeypatch):
    monkeypatch.setenv(dj_names.SWITCH, "on")
    door = dj_doors.ApiDoor(MODEL, "k", api())                    # "ok" is out of form: names stay, cost is kept
    got = record(dj_names.from_env(stems(), RATE, door))
    assert got["dj"] == {"calls": 1, "tokens_in": 5000, "tokens_out": 1000, "usd": 0.04}


def song_folder(tmp_path):
    """A read song: the record and the stems ``deck.make`` leaves."""
    (tmp_path / "song.json").write_text(json.dumps({"bpm": GRID.bpm, "beat0": 0, "bars": GRID.bars, "scale": 1.0}))
    noise = np.random.default_rng(0).normal(0, 0.1, (48 * 44100, 2)).astype(np.float32)
    for name in ("mix", "vocals", "drums", "bass", "other"):
        np.save(tmp_path / f"{name}.npy", noise)
    folder.write(tmp_path, record(None))
    return tmp_path


@pytest.mark.parametrize("language, extra", [("en", False), ("ar", True)])
def test_a_read_song_is_renamed_without_hearing_it_again(tmp_path, monkeypatch, capsys, language, extra):
    place = song_folder(tmp_path)
    briefs = []

    def ask(brief, sheet):
        briefs.append(brief)
        assert "[stanza 0]" in sheet
        return reply("drop")(dj_names.BRIEF, sheet)

    monkeypatch.setenv(dj_names.SWITCH, "on")
    monkeypatch.setattr(dj_again.dj_names, "of_folder", lambda f: dj_names.from_env(stems(), RATE, ask))
    monkeypatch.setattr(dj_again, "folder_borders", lambda f: lambda words: MUSIC)
    monkeypatch.setattr(dj_again, "language_of_text", lambda s: language)
    before = (place / folder.FILE).read_bytes()
    assert dj_again.main([str(place)]) == 0
    old, new = json.loads(before), json.loads((place / dj_again.OUT).read_text(encoding="utf-8"))
    assert (place / folder.FILE).read_bytes() == before and dj_names.ARABIC.strip() not in dj_names.BRIEF
    assert (dj_names.ARABIC in briefs[0]) is extra
    assert [(s["start_bar"], s["lines"]) for s in new["sections"]] == [(s["start_bar"], s["lines"]) for s in old["sections"]]
    assert {s["label"] for s in new["sections"]} == {"other"}
    assert "abc" not in capsys.readouterr().out


def test_a_folder_without_a_record_is_said_and_nothing_is_asked(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(dj_again.dj_names, "of_folder", lambda f: SimpleNamespace(cost=None))
    assert dj_again.main([str(tmp_path)]) == 1 and "no structure.json" in capsys.readouterr().out
