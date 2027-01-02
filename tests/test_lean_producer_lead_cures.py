"""A lead that is too quiet is never cured by taking away: a lift, then another instrument, then the looped singer."""
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

from djai.lean.producer import engineer, lead_cures, lead_level, score as sc


def _score():
    return {"style": "house", "bpm": 124, "bars": 32, "key": "A minor",
            "sections": [{"name": "verse 1", "kind": "verse", "from": 1, "to": 17, "energy": 0.4}, {"name": "drop 1", "kind": "drop", "from": 17, "to": 33, "energy": 1.0}],
            "tracks": [{"name": "kick", "sound": "kick.punch", "play": [{"pattern": "x...x...x...x...", "from": 1, "to": 33}]},
                       {"name": "hook", "sound": "lead.supersaw", "role": "lead", "values": {}, "play": [{"tune": "hook", "from": 17, "to": 33}]},
                       {"name": "voice", "part": "voice", "play": [{"take": [5, 9], "at": 1}]}]}


class Song:
    tunes = {"hook": object()}

    def facts(self):
        return {"bars": 64, "parts": ("voice", "music", "drums"), "tunes": ["hook"]}


LINES = [{"name": "lead_share", "state": "fault", "bar": 17, "text": ""}]


def test_only_a_quiet_lead_is_acted_on():
    assert engineer.lead_cures(_score(), Song(), [{"name": "attack", "state": "fault", "bar": 17}]) == []
    assert engineer.lead_cures(_score(), Song(), [LINES[0] | {"state": "unsure"}]) == []


def test_a_lift_first_then_another_instrument_then_the_looped_singer_and_nothing_is_taken_away(monkeypatch):
    answer = {"drop": "drop 1", "from": 17, "to": 33, "moves": [{"step": "level", "track": "kick", "bell": {"hz": 2000, "db": -2, "q": 1}},
                                                                {"step": "level", "track": "kick", "level_db": -3.0},
                                                                {"step": "level", "track": "hook", "level_db": 3.0}]}
    monkeypatch.setattr(lead_cures, "_render", lambda score, material: SimpleNamespace())
    monkeypatch.setattr(lead_level, "for_render", lambda *a, **k: [answer])
    monkeypatch.setattr(lead_cures, "_instruments", lambda material: ["keys.piano", "lead.supersaw"])
    score = _score()
    got = engineer.lead_cures(score, Song(), LINES)
    assert [c["what"].split(":")[0] for c in got] == ["lead level", "another instrument", "the singer looped"] and score == _score()
    lifted = got[0]["score"]
    assert "strip" not in lifted["tracks"][0] and "moves" not in lifted["tracks"][0], "nothing taken from the drums"
    assert lifted["tracks"][1]["moves"]["level"][1][1] == 3.0
    assert got[1]["score"]["tracks"][1]["sound"] == "keys.piano" and "values" not in got[1]["score"]["tracks"][1]
    loop = got[2]["score"]["tracks"][-1]
    assert loop["part"] == "voice" and loop["play"][0] == {"take": [5, 7], "at": 17} and loop["play"][-1] == {"take": [5, 7], "at": 31}
    for cure in got:
        assert sc.check(cure["score"], Song().facts()) == [], cure["what"]


def test_the_loop_never_lands_on_bars_the_singer_already_sings():
    score = _score()
    score["tracks"][2]["play"].append({"take": [9, 17], "at": 17})
    loop = lead_cures._looped(score, [score["sections"][1]])["tracks"][-1]
    assert [p["at"] for p in loop["play"]] == [25, 27, 29, 31]
    score["tracks"][2]["play"].append({"take": [17, 25], "at": 25})
    assert lead_cures._looped(score, [score["sections"][1]]) is None


def test_the_module_can_be_the_first_one_imported():
    run = subprocess.run([sys.executable, "-c", "import djai.lean.producer.lead_cures"], capture_output=True, text=True,
                         env={**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src")})
    assert run.returncode == 0, run.stderr[-400:]


def test_where_the_singer_leads_the_singer_is_lifted_and_nothing_else(monkeypatch):
    answer = {"drop": "drop 1", "from": 17, "to": 33, "leader": "voice", "moves": []}
    monkeypatch.setattr(lead_cures, "_render", lambda score, material: SimpleNamespace())
    monkeypatch.setattr(lead_level, "for_render", lambda *a, **k: [answer])
    score = _score()
    score["tracks"][2]["play"].append({"take": [9, 25], "at": 17})
    lifted = lead_cures._lifted(score, Song(), [score["sections"][1]])
    assert lifted["tracks"][2]["moves"]["level"][1][1] == lead_cures.SINGER_LIFT_DB and lifted["tracks"][:2] == score["tracks"][:2]
