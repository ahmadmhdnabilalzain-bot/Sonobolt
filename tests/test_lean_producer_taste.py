"""The taste gate against a stand-in listener: no test reaches a real one. The stand-in reads the synthetic audio it is sent, so a
wrong tune or a foreign sound is really in the clip it judges; other stand-ins are the ways a real listener fails."""
import json
from types import SimpleNamespace

import numpy as np
import pytest
import soundfile as sf

from djai.lean import listen_api
from djai.lean.producer import taste

from test_lean_producer_ears import BAR, MELODY_HZ, OTHER_HZ, RATE, Material, kicks, level, score, stereo, tone

PRESET_HZ = 2000.0                                      # what the stand-in hears as a factory preset from another music


# ------------------------------------------------------------------ the stand-in studio
def lead_of(the_score, bar):
    """The tones the lead of one bar is made of."""
    out = []
    for track in the_score["tracks"]:
        for play in track["play"]:
            if "take" in play:
                a, b = play["take"]
                if track.get("part") == "melody" and play["at"] <= bar < play["at"] + (b - a):
                    out.append((MELODY_HZ, 0.12))
            elif play.get("from", 0) <= bar < play.get("to", 0) and track.get("sound", "").startswith("lead."):
                out.append((OTHER_HZ if "notes" in play else MELODY_HZ, 0.12))
                if track["sound"] == "lead.trance":
                    out.append((PRESET_HZ, 0.1))
    return out


def made(the_score, material=None, bars=None):
    full = []
    for bar in range(1, the_score["bars"] + 1):
        a, b = (bar - 1) * BAR, bar * BAR
        x = kicks(b - a) + tone(110.0, a, b, 0.08)
        for hz, amp in lead_of(the_score, bar):
            x = x + tone(hz, a, b, amp)
        full.append(x * (1.6 if 17 <= bar < 25 else 1.0))
    mix = np.concatenate(full)
    lo, hi = ((bars[0] - 1) * BAR, (bars[1] - 1) * BAR) if bars else (0, len(mix))
    return type("Played", (), {"rate": RATE, "mix": stereo(mix[lo:hi])})()


class Studio:
    def __init__(self, material=None, render=made):
        self.material, self.render = material or Material(), render

    def load(self, folder):
        return self.material


# ------------------------------------------------------------------ the stand-in listeners
def halves(x):
    quiet = np.abs(x) < 1e-7
    runs, start = [], None
    for i, q in enumerate(np.append(quiet, False)):
        if q and start is None:
            start = i
        elif not q and start is not None:
            runs.append((i - start, start, i))
            start = None
    n, a, b = max(runs, default=(0, 0, 0))
    return (x[:a], x[b:]) if n >= RATE // 2 else (x, None)


def tune(x):
    heard = max((MELODY_HZ, OTHER_HZ), key=lambda hz: level(x[:2 * RATE], hz, RATE))
    return heard if level(x[:2 * RATE], heard, RATE) > 0.15 * float(np.sqrt(np.mean(x[:2 * RATE] ** 2))) else None


def preset(x):
    return level(x[:2 * RATE], PRESET_HZ, RATE) > 0.03


class Honest:
    """Answers by what is in the clip."""
    off, usd, requests = "", 0.0, 0

    def __init__(self):
        self.prompts = []

    def __call__(self, mono, rate, prompt, accept=None):
        self.prompts.append(prompt)
        self.requests += 1
        self.usd += 0.002
        first, second = halves(np.asarray(mono))
        said = self.answer(prompt, first, second)
        text = json.dumps(said)
        if accept:
            try:
                accept(text)
            except ValueError as exc:                                  # the real door gives up on it the same way
                raise listen_api.ListenerFailed(str(exc), 1) from None
        return text

    def answer(self, prompt, first, second):
        def word(yes):
            return {"answer": "yes" if yes else "no", "why": "heard"}

        if second is None:
            if '"family"' in prompt:
                sung = level(first[:2 * RATE], 1000.0, RATE) > 0.03
                return {"family": "Arabic pop", "region": "Gulf", "carrier": "the singer" if sung else "a reed",
                        "own_hook": "no" if sung else "yes", "singback": "yes" if sung else "no"}
            if "made for this song" in prompt:
                return word(not preset(first))
            return word(preset(first))
        candidate, reference = (second, first) if "the second recording" in prompt.split("?")[0] else (first, second)
        if "hits harder" in prompt:
            low = [level(x[:2 * RATE], 60.0, RATE) / (float(np.sqrt(np.mean(x ** 2))) + 1e-9) for x in (first, second)]
            return {"answer": "1" if low[0] > low[1] * 1.05 else "2" if low[1] > low[0] * 1.05 else "neither", "why": "kick"}
        if "dance remix of the" in prompt:
            made_of = [np.array([level(x[:2 * RATE], hz, RATE) for hz in (60.0, 110.0, MELODY_HZ, OTHER_HZ, 1000.0, PRESET_HZ)])
                       / (float(np.sqrt(np.mean(x[:2 * RATE] ** 2))) + 1e-9) for x in (candidate, reference)]
            again = np.max(np.abs(made_of[0] - made_of[1])) < 0.03
            return word(tune(candidate) == tune(reference) and not again)
        if "weak or wrong" in prompt:
            found = [*(["a generic preset synth"] if preset(candidate) else []), *(["the tune does not match"] if tune(candidate) != tune(reference) else [])]
            return {"weak": found or ["nothing"]}
        if "same song" in prompt:
            return word(tune(candidate) == tune(reference))
        return word(not preset(candidate) and tune(candidate) == tune(reference))


class SaysYes(Honest):
    def answer(self, prompt, first, second):
        if "hits harder" in prompt:
            return {"answer": "2", "why": ""}
        return {"answer": "no" if "generic" in prompt and "made for this song" not in prompt else "yes", "why": ""}


class SaysSecond(Honest):
    """The habit of the real one: in a pair it names what stands second."""

    def answer(self, prompt, first, second):
        if "hits harder" in prompt:
            return {"answer": "2", "why": ""}
        if second is None:
            return super().answer(prompt, first, second)
        return {"answer": "yes" if "the second recording" in prompt.split("?")[0] else "no", "why": ""}


class Silent(Honest):
    def __call__(self, mono, rate, prompt, accept=None):
        raise listen_api.ListenerFailed("timed out", 1)


# ------------------------------------------------------------------ the run folder
def trance(the_score=None):
    out = the_score or score()
    out["tracks"][1] = {"name": "hook", "sound": "lead.trance", "play": [{"tune": "hook", "from": 17, "to": 25}]}
    return out


def a_run(tmp_path, the_score=None):
    run = tmp_path / "run"
    run.mkdir()
    the_score = the_score or score()
    (run / "best_score.json").write_text(json.dumps(the_score))
    sf.write(run / "remix.flac", made(the_score).mix, RATE)
    return run


def gate(tmp_path, ask, the_score=None, **kw):
    run = a_run(tmp_path, the_score)
    return run, taste.gate(run, tmp_path / "song", ask, studio=kw.pop("studio", Studio()), **kw)


# ------------------------------------------------------------------ before the plan
def test_the_song_is_heard_passage_by_passage_before_the_plan():
    ask = Honest()
    known = taste.know(Material(), ask)
    assert len(known["passages"]) == 4 and [p["from"] for p in known["passages"]] == [1, 9, 17, 25]
    assert known["family"] == "Arabic pop" and known["region"] == "Gulf"
    assert known["singback_bars"] == [9, 17] and known["own_hook_bars"] == [1, 25]
    assert "Arabic pop" in known["text"] and "4 of 4" in known["text"] and "a lead from a listening model" in known["text"]


def test_without_ears_the_song_is_said_not_to_have_been_heard():
    assert taste.know(Material(), None)["text"].startswith("NOT HEARD")
    assert taste.know(Material(), Silent())["text"].startswith("NOT HEARD")


# ------------------------------------------------------------------ one candidate
def clips(name):
    original = taste.original_clip(Material())
    played = made(trance() if name == "preset" else score(), bars=(17, 25)).mix.mean(axis=1)
    if name == "wrong tune":
        played = kicks(len(played)) + tone(OTHER_HZ, 0, len(played), 0.2)
    return played, original


def test_a_true_remix_is_said_right_on_every_question():
    said = taste.judge(*clips("true"), Honest(), RATE)
    assert said == {q: True for q in ("same_song", "remixed", "same_family", "belongs", "not_generic", "hits")}


def test_a_wrong_tune_fails_and_a_preset_from_another_music_fails():
    assert taste.judge(*clips("wrong tune"), Honest(), RATE)["same_song"] is False
    said = taste.judge(*clips("preset"), Honest(), RATE)
    assert said["same_song"] is True and said["same_family"] is False and said["not_generic"] is False


def test_the_habit_of_naming_the_second_clip_is_not_a_verdict():
    said = taste.judge(*clips("true"), SaysSecond(), RATE)
    assert said["same_song"] is None and said["belongs"] is None and said["hits"] is None


def test_no_answer_is_not_judged_and_never_a_pass():
    said = taste.judge(*clips("true"), Silent(), RATE)
    assert set(said.values()) == {None} and not taste.passes(said)
    assert not taste.passes({q: True for q in taste.GATING[1:]} | {taste.GATING[0]: None})


def test_a_clip_of_the_wrong_length_is_not_sent():
    ask = Honest()
    played, original = clips("true")
    said = taste.judge(played[:RATE], original, ask, RATE)
    assert set(said.values()) == {None} and not ask.prompts


# ------------------------------------------------------------------ the candidates
def fits(monkeypatch, *sounds):
    """Stands in the instruments builder's choice: these sounds, under song bars 3 to 5."""
    offered = [{"sound": s, "values": {"ornament": 0.0}, "play": {"under": "melody", "song": [3, 5], "octave": 0}} for s in sounds]
    asked = []
    monkeypatch.setattr(taste, "instrument_fit", SimpleNamespace(best=lambda material, originals=(): asked.append(list(originals)) or offered))
    return asked


def with_figure():
    m = Material()
    m.figure = {"part": "melody", "take": [3, 5], "bars": 2}
    return m


def test_the_candidates_are_the_song_s_own_hook_first_then_instruments_that_fit_then_what_was_written(monkeypatch):
    asked = fits(monkeypatch, "zither.qanun", "strings.violin")
    got = taste.candidates(score(), with_figure(), ("oud",))
    assert [n for n, _ in got] == ["the song's own hook", "the song's own hook with zither.qanun under it",
                                   "the song's own hook with strings.violin under it", "as written"]
    assert asked == [["oud"]]
    under = next(t for t in got[1][1]["tracks"] if t.get("sound") == "zither.qanun")
    assert under["play"] == [{"under": "melody", "song": [3, 5], "octave": 0, "from": 17, "to": 25}] and under["values"] == {"ornament": 0.0}


def test_where_no_instrument_fits_the_recorded_hook_stands_alone(monkeypatch):
    fits(monkeypatch)
    assert [n for n, _ in taste.candidates(score(), with_figure())] == ["the song's own hook", "as written"]


def test_the_recorded_hook_is_taken_from_the_bars_of_the_song_s_figure(monkeypatch):
    fits(monkeypatch)
    own = dict(taste.candidates(score(), with_figure()))["the song's own hook"]
    takes = next(t for t in own["tracks"] if t.get("part") == "melody")["play"]
    assert [p["take"] for p in takes] == [[3, 5]] * 4 and [p["at"] for p in takes] == [17, 19, 21, 23]


def test_the_song_s_own_hook_takes_the_drop_and_the_written_lead_leaves_it():
    own = dict(taste.candidates(trance(), Material()))["the song's own hook"]
    written = [p for t in own["tracks"] if t["name"] == "hook" for p in t["play"]]
    assert all(p["to"] <= 17 or p["from"] >= 25 for p in written), written
    takes = next(t for t in own["tracks"] if t.get("part") == "melody")["play"]
    assert [(p["take"], p["at"]) for p in takes] == [([13, 17], 17), ([13, 17], 21)]
    assert PRESET_HZ not in [hz for bar in range(17, 25) for hz, _ in lead_of(own, bar)]


# ------------------------------------------------------------------ the gate
def test_the_gate_takes_the_first_candidate_that_passes_and_renders_it(tmp_path):
    run, got = gate(tmp_path, Honest(), trance())
    assert got["ok"] and got["verdict"] == "passed" and got["chosen"] == "the song's own hook"
    assert json.loads((run / "best_score.json").read_text()) != trance()
    assert json.loads((run / "best_score.before_gate.json").read_text()) == trance()
    heard = sf.read(run / "remix.flac")[0][16 * BAR:18 * BAR].mean(axis=1)
    assert not preset(heard) and (run / "taste.json").is_file()
    written = [r for r in got["rows"] if r["name"] == "as written"]
    assert written and written[0]["passed"] is False


def test_when_nothing_passes_the_customer_is_told_and_nothing_is_changed(tmp_path):
    def foreign(the_score, material, bars=None):                  # whatever the score says, a preset plays over the drop
        played = made(the_score, bars=bars)
        played.mix = played.mix + stereo(tone(PRESET_HZ, 0, len(played.mix), 0.1))
        return played

    run, got = gate(tmp_path, Honest(), studio=Studio(render=foreign))
    assert not got["ok"] and got["verdict"] == "refused", got["why"]
    assert "nothing is delivered" in got["text"] and json.loads((run / "best_score.json").read_text()) == score()


def test_a_listener_that_passes_the_planted_wrong_one_voids_the_run(tmp_path):
    run, got = gate(tmp_path, SaysYes(), trance())
    assert not got["ok"] and got["verdict"] == "not judged" and "planted" in got["why"]
    assert json.loads((run / "best_score.json").read_text()) == trance()


def test_without_ears_nothing_is_passed(tmp_path):
    _, got = gate(tmp_path, None)
    assert not got["ok"] and got["verdict"] == "not listened"


def test_the_gate_says_what_it_cost(tmp_path):
    ask = Honest()
    _, got = gate(tmp_path, ask)
    assert got["requests"] == ask.requests > 20 and got["usd"] == pytest.approx(ask.usd)


def test_a_silent_candidate_is_not_judged(tmp_path):
    def mute(the_score, material, bars=None):
        played = made(the_score, bars=bars)
        played.mix = played.mix * 0
        return played

    _, got = gate(tmp_path, Honest(), studio=Studio(render=mute))
    assert not got["ok"] and all(r["passed"] is False for r in got["rows"] if not r["name"].startswith("planted"))


# ------------------------------------------------------------------ the exam
def a_clip(path, hz, extra=None, amp=0.2, kick=True):
    x = (kicks(20 * RATE) if kick else np.zeros(20 * RATE)) + tone(hz, 0, 20 * RATE, amp) + (tone(extra, 0, 20 * RATE, 0.15) if extra else 0)
    sf.write(path, x.astype(np.float32), RATE)
    return path.name


def a_folder(tmp_path):
    """The lead's layout with made tones: two released remixes of one original and one of another, two refused, one between."""
    folder = tmp_path / "exam"
    folder.mkdir()
    one = a_clip(folder / "set1-original.wav", MELODY_HZ, amp=0.1, kick=False)
    two = a_clip(folder / "set2-original.wav", OTHER_HZ, amp=0.1, kick=False)

    def case(name, kind, original, remix, **more):
        return {"id": name, "kind": kind, "original": original, "remix": remix, "store": None, "original_drop_s": [0, 15], "remix_drop_s": [2, 18], **more}

    cases = [case("set1a", "released", one, a_clip(folder / "set1a-remix.wav", MELODY_HZ, amp=0.4)),
             case("set1b", "released", one, a_clip(folder / "set1b-remix.wav", MELODY_HZ, amp=0.3)),
             case("set2", "released", two, a_clip(folder / "set2-remix.wav", OTHER_HZ, amp=0.4)),
             case("refused1", "refused", one, a_clip(folder / "refused-1.wav", MELODY_HZ, PRESET_HZ, 0.4), owner_said="the lead instrument does not fit, no taste"),
             case("refused2", "refused", one, a_clip(folder / "refused-2.wav", OTHER_HZ, amp=0.4), owner_said="the tune does not match the song"),
             case("halfway1", "between", one, a_clip(folder / "halfway.wav", MELODY_HZ, amp=0.2))]
    (folder / "exam.json").write_text(json.dumps(cases))
    return folder


def test_the_exam_with_made_tones_passes_and_says_so(tmp_path):
    ask = Honest()
    got = taste.exam(a_folder(tmp_path), tmp_path / "result.json", ask, repeats=3, say=lambda line: None)
    assert got["exam_passed"] is True, got["summary"]
    assert got["summary"]["released_passed"] == "3 of 3" and got["summary"]["refused_failed"] == "2 of 2"
    assert got["summary"]["refused_with_a_reason_near_the_owner_s"] == "2 of 2"
    assert got["summary"]["original_against_itself_refused"] == "2 of 2" and got["summary"]["wrong_original_told_apart"] == "2 of 2"
    assert got["per_question"]["same_song"]["answers_agreed"] == 1.0
    assert json.loads((tmp_path / "result.json").read_text())["cost"]["requests"] == ask.requests
    assert "halfway1" in {c["id"] for c in got["cases"]} and got["summary"]["between"] == ["halfway1: passed"]


def test_the_exam_fails_a_listener_that_cannot_tell_them_apart(tmp_path):
    got = taste.exam(a_folder(tmp_path), tmp_path / "result.json", SaysYes(), repeats=2, say=lambda line: None)
    assert got["exam_passed"] is False and got["summary"]["released_passed"] == "0 of 3"
    assert got["summary"]["wrong_original_told_apart"] == "0 of 2"


def test_each_repeat_is_asked_anew_and_the_words_hold_no_file_name(tmp_path):
    ask = Honest()
    taste.exam(a_folder(tmp_path), tmp_path / "result.json", ask, repeats=2, say=lambda line: None)
    assert sum("listening number 2" in p for p in ask.prompts) == len(ask.prompts) // 2
    assert ".wav" not in (tmp_path / "result.json").read_text()


def test_the_exam_says_the_price_before_and_after_and_a_dry_run_sends_nothing(tmp_path):
    ask, said = Honest(), []
    got = taste.exam(a_folder(tmp_path), tmp_path / "result.json", ask, repeats=3, dry_run=True, say=said.append)
    assert not ask.prompts and got["cost"]["requests_planned"] > 100 and got["cost"]["before_usd_estimate"] > 0
    assert any("US$" in line for line in said) and any("passes the exam when" in line for line in said)
    said.clear()
    got = taste.exam(tmp_path / "exam", tmp_path / "r2.json", ask, repeats=1, say=said.append)
    assert got["cost"]["requests"] == got["cost"]["requests_planned"] and sum("US$" in line for line in said) >= 2


@pytest.mark.parametrize("field, value, wrong", [("remix_drop_s", [10, 40], "past the end"), ("remix", "../outside.wav", "outside the folder"),
                                                 ("original_drop_s", [0, 2], "too short"), ("kind", "liked", "kind")])
def test_the_exam_refuses_a_folder_that_is_wrong(tmp_path, field, value, wrong):
    folder = a_folder(tmp_path)
    cases = json.loads((folder / "exam.json").read_text())
    cases[0][field] = value
    (folder / "exam.json").write_text(json.dumps(cases))
    with pytest.raises(ValueError, match=wrong):
        taste.exam(folder, tmp_path / "result.json", Honest(), dry_run=True, say=lambda line: None)
