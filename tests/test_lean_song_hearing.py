"""The listener beside the DJ's sheet (DJAI-676), with a stand-in: what is sent, what is made of the answer, what it costs. Nothing leaves the machine."""
from __future__ import annotations

import json

import numpy as np
import pytest
import soundfile as sf

from djai.lean import listen_api, song_budget, tempo_grid
from djai.lean.song_check import dj, hearing, looks, loop, plain, sheet as sheets
from djai.lean.song_check.residue import Sixteenth

GRID = tempo_grid.TempoGrid((tempo_grid.Anchor(0, 0.0, 120.0),))                # a bar is two seconds
SETTLED = [sheets.Line("every bar", n, sheets.OK, "", "x") for n in ("song_beat_one", "grid_switch", "beat_one")]


def _sheet(*lines, bars=60) -> sheets.Sheet:
    return sheets.Sheet("07", "/x/A title.mp3", 120.0, bars, tuple(lines))


def _line(name: str, state: str, *bars: int) -> sheets.Line:
    return sheets.Line("the song", name, state, "x", "y", None, None, bars)


class Listener:
    """Answers in turn: a list of faults for every piece, or an exception."""
    name = "qwen"

    def __init__(self, *answers, usd=0.01):
        self.answers, self.usd, self.sent = list(answers), usd, []

    def worst_cost_usd(self, seconds, prompt):
        return 0.04

    def hear(self, mono, rate, prompt):
        self.sent.append((len(mono) / rate, prompt))
        a = self.answers.pop(0)
        if isinstance(a, Exception):
            raise a
        text = a if isinstance(a, str) else json.dumps({"pieces": [{"piece": k, "faults": f} for k, f in enumerate(a, 1)]})
        return listen_api.Heard(text, "m", 1, 10, 10, self.usd)


@pytest.fixture(autouse=True)
def _on(monkeypatch):
    monkeypatch.setenv("DJAI_LISTENER", "qwen")
    monkeypatch.delenv("DJAI_PRODUCTION", raising=False)
    monkeypatch.delenv("DJAI_EAR_AUDIT", raising=False)


@pytest.fixture
def report(tmp_path) -> dict:
    path = tmp_path / "A title.wav"
    sf.write(path, np.zeros((120 * 8000, 2), np.float32) + 0.01, 8000)
    return {"output": {"path": str(path)}, "bpm": 120.0, "beat1_s": 0.0}


def _ears(listener, cap=1.0, kept=None) -> hearing.Ears:
    return hearing.Ears(listener, listen_api.Budget(cap), kept)


def test_the_intro_the_end_and_the_unsure_places_are_cut_out():
    lines = [_line("kicks", sheets.UNSURE, 30, 45), _line("added_hits", sheets.UNSURE, 31), _line("bars_off", sheets.FAULT, 50), _line("key", sheets.NOTE, 40), _line("clicks", sheets.UNSURE, 5)]
    head, others = hearing.places(_sheet(*lines), GRID, 120.0)
    assert (head.start_s, head.end_s) == (0.0, 32.0)                              # eight bars of intro, eight after the entry
    assert [(p.start_s, p.end_s, p.why) for p in others] == [(56.0, 62.0, "kicks"), (86.0, 92.0, "kicks"), (110.0, 120.0, "the end of the file")]
    many = [_line("kicks", sheets.UNSURE, *range(20, 60, 4))]
    assert len(hearing.places(_sheet(*many), GRID, 120.0)[1]) == hearing.MOST_PLACES + 1
    assert hearing.places(_sheet(), GRID, 120.0, ((20, 21),)) == (None, [hearing.Place(38.0, 42.0, "the DJ asked for it")])


def test_our_beat_under_the_song_is_always_heard():
    report = {"entry_bar": 4, "groove": {"beat_under": {"runs": [{"bars": [0, 20], "own_drums_bars": [16]}, {"bars": [30, 31]}]}}}
    ours = hearing.ours_after(report)                                                 # song bar 13 from 1 is bar 17 of the file, the first after what is heard anyway
    assert ours == (17, 18, 19, 20, 22, 23, 24, 25, 35, 36)
    _, others = hearing.places(_sheet(_line("kicks", sheets.UNSURE, 50)), GRID, 120.0, (), ours)
    assert [(p.start_s, p.why) for p in others] == [(30.0, "our beat under the song"), (36.0, "our beat under the song"), (96.0, "kicks"), (110.0, "the end of the file")]


def test_what_is_sent_names_nothing_and_the_answer_is_told_in_bars(report):
    listener = Listener([[{"at_s": 15.9, "kind": "click", "what": "a click"}]], [[{"at_s": 1.0, "kind": "nonsense", "what": "odd"}], []])
    got = _ears(listener).hear(report, _sheet(_line("kicks", sheets.UNSURE, 30)))
    assert got.heard and got.usd == 0.02 and got.requests == 2
    assert [round(s) for s, _ in listener.sent] == [32, 17] and not any("title" in p or "kicks" in p or "unsure" in p for _, p in listener.sent)
    assert [(x.number, x.bar, x.kind, x.confirmed) for x in got.leads] == [(1, 8, "click", False), (2, 29, "other", False)] and got.leads[1].at_s == 57.0


def test_a_lead_is_confirmed_by_the_sheet_or_by_the_recording_and_else_only_noted(monkeypatch, report):
    even = [Sixteenth(b, p, -10.0, -10.0 + 0.3 * (-1) ** p) for b in range(40) for p in range(16)]
    odd = [r if (r.bar, r.place) != (11, 4) else Sixteenth(11, 4, -4.0, -10.0) for r in even]
    monkeypatch.setattr(hearing, "_bands", lambda *_: {"low": even, "middle": odd, "high": even})
    faults = [{"at_s": 1.0, "kind": "drum", "what": "late"}, {"at_s": 17.0, "kind": "gap", "what": "hole"}]
    place = [{"at_s": 2.5, "kind": "other", "what": "a bump"}]                      # bar 20 beat 2: place 4 of the song's bar 11, from 0
    sheet = _sheet(_line("low_sixteenths", sheets.FAULT, 1, 40), _line("kicks", sheets.UNSURE, 20))
    got = _ears(Listener([faults], [place, []])).hear(report, sheet)
    assert [x.confirmed for x in got.leads] == [True, False, True]
    assert "low_sixteenths" in got.leads[0].by and "+6 dB" in got.leads[2].by and "middle" in got.leads[2].by and "bar 20 beat 2.1" in got.leads[2].by
    new = hearing.onto(sheet, got)
    [line] = [x for x in new.lines if x.name == "heard_confirmed"]
    assert line.state == sheets.FAULT and line.bars == (20,) and len(new.lines) == len(sheet.lines) + 1
    assert hearing.onto(new, got).lines == new.lines                                 # put on once
    quiet = hearing.onto(sheet, _ears(Listener([[]], [[], []])).hear(report, sheet))
    assert quiet.lines == sheet.lines and quiet.faults()                            # hearing nothing clears nothing


def test_one_more_try_and_then_not_heard(report, tmp_path):
    failed = listen_api.ListenerFailed("connection failed", 1)
    listener = Listener(failed, "no json", [[]], [[]])
    got = _ears(listener).hear(report, _sheet())
    assert not got.heard and len(listener.sent) == 2 and "no usable answer in 2 tries" in got.why
    again = _ears(Listener(failed, [[]], [[]])).hear(report, _sheet())
    assert again.heard and again.requests == 3
    assert "cap" in _ears(Listener([[]]), cap=0.01).hear(report, _sheet()).why
    gone = _ears(Listener([[]])).hear({"output": {"path": str(tmp_path / "secret title.mp3")}}, _sheet())
    assert not gone.heard and "could not be listened to" in gone.why and "title" not in gone.why


def test_a_switched_off_listener_sends_nothing(monkeypatch, report):
    monkeypatch.delenv("DJAI_LISTENER")
    listener = Listener([[]])
    assert "off" in _ears(listener).hear(report, _sheet()).why and listener.sent == []
    assert hearing.ready() is not None


def test_a_heard_file_is_not_paid_for_again_and_the_money_is_counted_over_every_start(report, tmp_path):
    first = Listener([[]], [[]])
    ears = hearing.Ears(first, song_budget.Ledger(tmp_path / "l.json", "07", 0.15, 0.10), tmp_path / "heard")
    got = ears.hear(report, _sheet())
    second = Listener([[]], [[]])
    assert hearing.Ears(second, song_budget.Ledger(tmp_path / "l.json", "07", 0.15, 0.10), tmp_path / "heard").hear(report, _sheet()) == got and second.sent == []
    other = hearing.Ears(second, song_budget.Ledger(tmp_path / "l.json", "08", 0.15, 0.05))
    assert "run's spending cap" in other.hear(report, _sheet()).why and second.sent == []


class Engine:
    def build(self, actions):
        return {"output": {"path": "/".join(["f", *actions])}}

    def own_opening(self, actions):
        return {"output": {"path": "own"}}

    def offers(self, report, actions):
        return {"level_up": "raise the intro"}

    def action(self, said, report):
        return said["repair"]


def _said(**k):
    return {"heard": False, "ready_to_mix": True, "approved": True, "why": "nothing is wrong", "faults": [], "repair": "none", "repair_why": "", "needs": [],
            "way_out": {"state": "open", "bar": None, "voice": None, "why": "not asked"}, **k}


def _hearing(*leads, usd=0.02):
    return hearing.Hearing(True, places=(hearing.Place(0, 32, "the intro and the entry"),), usd=usd, leads=tuple(hearing.Lead(n, 1.0, bar, 1.0, "drum", "late", sure, by) for n, (bar, sure, by) in enumerate(leads, 1)))


def _round(answers, heard, sheet=None):
    asked, calls, left = [], [], list(answers)

    def ask(label, brief, question, check):
        asked.append(question)
        return check(left.pop(0))

    def hear(report, seen, bars):
        calls.append((report["output"]["path"], bars))
        return heard.pop(0)
    return loop.check_song("07", Engine(), ask, lambda r: sheet or _sheet(*SETTLED), hear=hear, eyes=looks.Eyes(lambda a: None, hear)), asked, calls


def test_the_dj_judges_with_both_and_an_unconfirmed_lead_holds_nothing():
    got, [asked], calls = _round([_said(heard=[1])], [_hearing((3, False, "nothing found"))])
    assert got["outcome"] == loop.APPROVED and got["heard"]["heard"] and got["listen_usd"] == 0.02 and calls == [("f", ())]
    assert "HEARD (by a listening model" in asked and "3 of 8 planted" in asked and "- 1: bar 3 beat 1.0" in asked and "not confirmed" in asked


def test_a_confirmed_lead_is_a_fault_and_he_claims_nothing_else():
    one = hearing.onto(_sheet(*SETTLED), _hearing((20, True, "bar 20 beat 2.1 is +6 dB beside the recording")))
    with pytest.raises(ValueError, match="heard_confirmed is a fault"):
        dj.checked(_said(), one, {})
    for wrong in (True, [2], [], "yes", [True]):
        with pytest.raises(ValueError, match="have heard nothing else"):
            dj.checked(_said(heard=wrong, approved=False, repair_why="x"), one, {})


def test_he_may_have_bars_listened_to_and_is_asked_once_more():
    got, asked, calls = _round([_said(looks=[{"look": "hear", "bars": [20, 22]}]), _said()], [_hearing(), _hearing((21, False, "nothing found"), usd=0.01)])
    assert got["outcome"] == loop.APPROVED and calls == [("f", ()), ("f", ((20, 22),))] and got["listen_usd"] == 0.03
    assert "L1 hear of bars 20 to 22" in asked[1] and "bar 21" in asked[1] and got["rounds"][0]["looks"][0]["kind"] == "hear"


def test_every_new_file_is_heard_and_a_deaf_round_says_so():
    got, asked, calls = _round([_said(approved=False, repair="level_up", repair_why="louder"), _said()], [_hearing(), hearing.Hearing(False, "no key")])
    assert calls == [("f", ()), ("f/level_up", ())] and got["heard"] == {**hearing.Hearing(False, "no key").as_dict()} and "NOT HEARD: no key" in asked[1]
    alone = loop.check_song("07", Engine(), None, lambda r: _sheet(*SETTLED), hear=lambda *a: pytest.fail("nobody is asked, nobody listens"))
    assert alone["heard"]["heard"] is False


def test_the_bands_are_read_beside_the_recording(monkeypatch):
    rng, rate, n = np.random.default_rng(5), plain.RATE, plain.RATE // 2
    song = 0.1 * rng.standard_normal(20 * 4 * n)
    file = song.copy()
    file[50 * n:50 * n + n // 4] *= 4                                              # bar 13 of the song part, beat 3, its first sixteenth
    walk = tuple((k * 2.0, k * 2.0, 2.0, 1.0) for k in range(20))
    monkeypatch.setattr(sheets, "beside_the_recording", lambda *_: (song, walk))
    bands = hearing._bands({}, file, GRID)
    lead = hearing.Lead(1, 0.0, 8 + 13, 2.8, "level", "a bump")
    assert "bar 21 beat 3.1 is +12 dB" in hearing._differs(bands, lead)
    assert hearing._differs(bands, hearing.Lead(1, 0.0, 16, 1.0, "level", "x")) is None and hearing._differs({}, lead) == ""
