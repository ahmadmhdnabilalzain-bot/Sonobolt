"""The intro path asks no Google model: audio goes to the listener under a money stop, words go to files (DJAI-564, 541),
a built song is heard later without building it again, and only its number is printed."""
# ruff: noqa: F811  (fixtures taken from the build tests)
from __future__ import annotations

import json
import multiprocessing
from types import SimpleNamespace

import numpy as np
import pytest

pytest.importorskip("librosa")
pytest.importorskip("soundfile")

import intro_fakes  # noqa: E402
from test_lean_groove_build import _run, song, stubs  # noqa: E402,F401
from test_lean_owner_gate import real_ear  # noqa: E402,F401

from djai.lean import cli, decide, ear_audit, groove_build, intro_ear, intro_phrase_rule, listen_api, song_budget, written  # noqa: E402
from djai.lean.groove_types import Check, Groove, Song  # noqa: E402
from djai.lean.listen_api import qwen  # noqa: E402

OPEN = {"owner_heard": True, "hear_rebuilds": True}


@pytest.fixture
def no_google(monkeypatch):
    """Any Google request, or any request at all, fails the test."""
    def google(*a, **k):
        raise AssertionError("a Google request was made")

    monkeypatch.setattr(ear_audit, "ask_gemini", google)
    monkeypatch.setattr(ear_audit.requests, "post", google)
    monkeypatch.setattr(ear_audit.requests.Session, "post", google)


def _listener(monkeypatch):
    """The real question files; only the listener is a fake."""
    real = intro_ear.Door.words
    listener = intro_fakes.install(monkeypatch)
    monkeypatch.setattr(intro_ear.Door, "words", real)
    return listener


def _answer(out):
    """The DJ's part: every pending question answered in the form it asks for."""
    for asked in written.pending(out):
        text = asked.read_text()
        answer = ({"ids": ["intros.keep-the-music"]} if 'JSON only: {"ids"' in text else
                  {"needs": "a beat", "listen_for": ["a pulse?"], "risks": [], "entries": []}
                  if 'JSON only: {"needs"' in text else {"ranking": []})
        asked.with_name(asked.name.replace(".question.txt", ".answer.json")).write_text(json.dumps(answer))


def test_build_then_listen_asks_the_dj_in_files_and_never_google_nor_builds_twice(no_google, real_ear, song, tmp_path,
                                                                                   monkeypatch):
    listener, out = _listener(monkeypatch), tmp_path / "out"
    built = _run(song, tmp_path, listen=False, **intro_fakes.CAPS)
    assert built["status"] != "refused" and listener.calls == [] and written.pending(out) == []

    for name in ("best_edit", "_track"):
        monkeypatch.setattr(groove_build, name, lambda *a, **k: pytest.fail("built again"))

    def hear():
        return groove_build.hear_song(song[0], out, decide=True, review=True, **OPEN, **intro_fakes.CAPS)

    stops = 0
    while True:
        try:
            rep = hear()
            break
        except written.Waiting as stop:
            assert stop.status == 3 and len(written.pending(out)) == 1
            stops += 1
            sent = len(listener.calls)
            with pytest.raises(written.Waiting):           # unanswered: the same question, nothing sent again
                hear()
            assert len(listener.calls) == sent
            _answer(out)
    assert stops >= 2 and rep["status"] != "refused", rep["reason"]
    assert listener.calls and rep["decision"]["outcome"]
    sent = [(prompt, mono.tobytes()) for (_, prompt), (mono, _) in zip(listener.calls, listener.audio)]
    assert len(set(sent)) == len(sent)                     # later runs did not buy the same answer again
    spent = json.loads((out / "spend.json").read_text())
    assert spent["run_usd"] == pytest.approx(len(listener.calls) * intro_fakes.USD)


@pytest.mark.parametrize("bad", ["not json", "[1]", '{"ids": "a"}', '{"other": 1}', '```json\n{"ids": []}\n```'])
def test_a_malformed_answer_is_refused_with_a_reason_not_guessed(tmp_path, bad):
    question = decide.survey_question("case")
    check = lambda found: decide.check_words(question, found)  # noqa: E731
    with pytest.raises(written.Waiting):
        written.ask(tmp_path, "07", question, check)
    asked, = tmp_path.glob("*.question.txt")
    assert asked.name.startswith("07-") and question in asked.read_text()
    asked.with_name(asked.name.replace(".question.txt", ".answer.json")).write_text(bad)
    with pytest.raises(written.Refused, match="answer refused") as stop:
        written.ask(tmp_path, "07", question, check)
    assert stop.value.status == 4


def test_every_kind_of_words_question_has_a_checked_form():
    ranking = decide.rank_question("case", ["add_beat"], [])
    good = {"ranking": [{"action": "add_beat", "reason": "r", "entries": []}]}
    assert decide.check_words(ranking, good) == good
    for bad in ({"ranking": ["add_beat"]}, {"ranking": [{"action": "add_beat"}]}, {}):
        with pytest.raises(ValueError):
            decide.check_words(ranking, bad)
    plan = decide.plan_question("case", [])
    with pytest.raises(ValueError):
        decide.check_words(plan, {"needs": "x", "listen_for": "y", "risks": [], "entries": []})


def test_without_caps_nothing_is_sent_and_the_reason_says_so(no_google, real_ear, song, tmp_path, monkeypatch):
    listener = intro_fakes.install(monkeypatch)
    rep = _run(song, tmp_path, decide=True, review=True, **OPEN)
    assert listener.calls == [] and "no spending cap" in json.dumps(rep, default=str)


def _ledger(path, song="s", song_cap=1.0, run_cap=1.0):
    return song_budget.Ledger(path, song, song_cap, run_cap)


@pytest.mark.parametrize("song_cap, run_cap, who", [(0.25, 9.0, "song"), (9.0, 0.25, "run")])
def test_a_request_whose_worst_does_not_fit_is_refused_across_processes(tmp_path, song_cap, run_cap, who):
    path = tmp_path / "spend.json"
    ledger = _ledger(path, song_cap=song_cap, run_cap=run_cap)
    ledger.settle(ledger.reserve(0.1), 0.1)
    ledger.reserve(0.1)                                    # the process dies here: stays charged at the worst
    with pytest.raises(listen_api.ListenerOff, match=who):
        _ledger(path, song_cap=song_cap, run_cap=run_cap).reserve(0.1)
    assert json.loads(path.read_text())["run_usd"] == pytest.approx(0.2)


def test_the_run_cap_covers_all_songs_and_a_broken_record_refuses(tmp_path):
    path = tmp_path / "spend.json"
    _ledger(path, "a", run_cap=0.15).reserve(0.1)
    with pytest.raises(listen_api.ListenerOff, match="run"):
        _ledger(path, "b", run_cap=0.15).reserve(0.1)
    path.write_text("{")
    with pytest.raises(listen_api.ListenerOff, match="cannot be read"):
        _ledger(path).reserve(0.01)


def _reserve(path):
    try:
        song_budget.Ledger(path, "s", 0.45, 0.45).reserve(0.1)
    except listen_api.ListenerOff:
        return 0
    return 1


def test_concurrent_processes_cannot_pass_the_cap(tmp_path):
    with multiprocessing.get_context("fork").Pool(8) as pool:
        assert sum(pool.map(_reserve, [tmp_path / "spend.json"] * 20)) == 4


@pytest.mark.parametrize("reply, cost, charged", [
    ({"a": 1}, 0.02, 0.02),                     # the reply's cost
    ({"a": 1}, None, 0.1),                      # no usage: the worst
    (listen_api.ListenerFailed("cut off", 1), 0.02, 0.2),        # sent twice, failed: the worst each
])
def test_what_a_request_is_charged(monkeypatch, tmp_path, reply, cost, charged):
    def answer(prompt):
        if isinstance(reply, Exception):
            raise reply
        return reply

    intro_fakes.install(monkeypatch)
    listener = intro_fakes.Listener(answer, cost=cost, worst=0.1)
    ledger = _ledger(tmp_path / "spend.json")
    try:
        listen_api.listen(listener, np.zeros(100, np.float32), 100, "q", ledger)
    except listen_api.ListenerFailed as exc:
        assert exc.requests == 2 and exc.cost_usd == pytest.approx(0.2)
    assert json.loads(ledger.path.read_text())["run_usd"] == pytest.approx(charged)


def test_the_second_try_is_refused_when_it_does_not_fit(monkeypatch, tmp_path):
    intro_fakes.install(monkeypatch)
    listener = intro_fakes.Listener(lambda p: "nonsense", cost=0.1, worst=0.1)
    with pytest.raises(listen_api.ListenerFailed, match="cap") as failed:
        listen_api.listen(listener, np.zeros(100, np.float32), 100, "q", _ledger(tmp_path / "s.json", song_cap=0.15),
                          accept=json.loads)
    assert failed.value.requests == 1 and len(listener.calls) == 1


def test_the_worst_of_a_song_is_bounded_by_the_code_limits(tmp_path):
    worst = intro_ear.worst_request_usd()
    assert worst == pytest.approx(((180 * 25 + 20_000) * qwen.PRICE_IN + qwen.WORST_OUTPUT_TOKENS * qwen.PRICE_OUT) / 1e6)
    ledger = _ledger(tmp_path / "s.json", song_cap=100, run_cap=100)
    for _ in range(song_budget.SONG_REQUESTS):
        ledger.reserve(worst)
    with pytest.raises(listen_api.ListenerOff, match="paid requests"):
        ledger.reserve(worst)


def test_the_command_leaves_every_songs_question_and_exits_waiting(monkeypatch, tmp_path, capsys):
    for name in ("REVIEW", "DECIDE", "OWNER_HEARD", "HEAR_REBUILDS"):
        monkeypatch.setattr(cli, name, False)

    def hear(s, out, **kw):
        written.ask(tmp_path / "questions", s.name[:2], f"about {s.name[:2]}", lambda a: a)

    monkeypatch.setattr(groove_build, "hear_song", hear)
    with pytest.raises(SystemExit) as stop:
        cli.main(["intros", "listen", "01 - A - Name.mp3", "02 - B - Other.mp3", "--engine", "groove",
                  "--out", str(tmp_path), "--decide"])
    printed = capsys.readouterr().out
    assert stop.value.code == 3 and len(written.pending(tmp_path)) == 2
    assert "Name" not in printed and "Other" not in printed and "01:" in printed and "02:" in printed


@pytest.mark.parametrize("status", ["ok", "refused"])
def test_the_printed_line_holds_the_number_only(status):
    rep = {"song": "07 - Someone - A Title.mp3", "status": status, "output": {"name": "07 - Someone - A Title.mp3"},
           "bpm": 120, "intro_bars": 8, "source": "mix", "reason": "cannot read /x/07 - Someone - A Title.mp3",
           "warnings": ["Someone: A Title has no lyrics"], "one_tempo": {"artist": "Someone", "title": "A Title"}}
    line = groove_build.format_build(rep)
    assert line.startswith("07: ") and "Someone" not in line and "Title" not in line


# --------------------------------------------------------------------------- in phrase by construction
RATE, BARLEN = 8000, 16000                      # 120 BPM


def _song_and_groove(entry=12, n=8, phase=0, bars=None):
    """An intro made of the song bars ``bars`` (default: the ``n`` that run into ``entry``)."""
    rng = np.random.default_rng(3)
    stems = {name: rng.standard_normal((BARLEN * 24, 2)).astype(np.float32) for name in ("drums", "bass", "other", "vocals")}
    music = Song(sum(stems.values()), stems, 120.0, 0, 24, RATE)
    bars = range(entry - n, entry) if bars is None else bars
    layers = {name: np.concatenate([stems[name][music.at(b):music.at(b + 1)] for b in bars]) for name in ("drums", "bass")}
    report = {"continuous": True, "entry": {"phrase_phase": phase}}
    return music, Groove(layers["drums"] + layers["bass"], n, entry, "stems", entry - 4, 4, layers, report)


UNJUDGED = Check("intro_phrase", False, None, -0.1, "the bass line follows other chords", judged=False)


def test_the_songs_own_bars_into_the_entry_are_in_phrase_by_construction():
    music, groove = _song_and_groove()
    assert intro_phrase_rule.own_bars(music, groove) == (4, 11)
    found, = groove_build.soften([UNJUDGED], music, groove)
    assert found.passed and found.judged and "song bars 5 to 12" in found.why and "other chords" in found.why


@pytest.mark.parametrize("kw", [
    {"entry": 13},                                              # the entry is mid-phrase
    {"bars": [0, 1, 2, 3, 8, 9, 10, 11]},                       # a join that is not contiguous
    {"bars": [4, 5, 6, 7, 4, 5, 6, 7]},                         # a loop
    {"bars": range(0, 8)},                                      # contiguous, but not running into the entry
    {"n": 6},                                                   # not whole phrases
])
def test_a_wrongly_placed_intro_stays_not_judged(kw):
    music, groove = _song_and_groove(**kw)
    assert intro_phrase_rule.own_bars(music, groove) is None
    assert groove_build.soften([UNJUDGED], music, groove) == [UNJUDGED]


def test_shifted_audio_or_no_entry_phrase_proves_nothing():
    music, groove = _song_and_groove()
    groove.layers = {k: np.roll(v, 40, axis=0) for k, v in groove.layers.items()}
    assert intro_phrase_rule.own_bars(music, groove) is None
    music, groove = _song_and_groove()
    groove.report = SimpleNamespace(get=lambda k, d=None: {"continuous": True}.get(k, d))
    assert intro_phrase_rule.own_bars(music, groove) is None
