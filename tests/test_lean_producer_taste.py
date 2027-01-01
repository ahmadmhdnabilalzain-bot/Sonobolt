"""The taste gate against a stand-in listener: no test reaches a real one. The stand-in reads the synthetic audio it is sent, so a
wrong tune or a foreign sound is really in the clip it judges; other stand-ins are the ways a real listener fails."""
import json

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
            accept(text)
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
    assert said == {q: True for q in ("same_song", "same_family", "belongs", "not_generic", "hits")}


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
def test_the_candidates_are_the_song_s_own_hook_first_then_what_was_written():
    names = [n for n, _ in taste.candidates(score(), Material())]
    assert names == ["the song's own hook", "the song's own hook with an instrument under it", "as written"]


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
def a_clip(path, hz, extra=None, amp=0.2):
    x = kicks(16 * RATE) + tone(hz, 0, 16 * RATE, amp) + (tone(extra, 0, 16 * RATE, 0.15) if extra else 0)
    sf.write(path, x.astype(np.float32), RATE)
    return path.name


def test_the_exam_keeps_the_questions_that_are_better_than_a_coin(tmp_path):
    cases = []
    for i in range(1, 5):
        original = a_clip(tmp_path / f"set{i}-original.wav", MELODY_HZ, amp=0.1)
        cases.append({"id": f"set{i}", "original": original, "clip": a_clip(tmp_path / f"set{i}-remix.wav", MELODY_HZ, amp=0.4), "truth": "good"})
        cases.append({"id": f"set{i}-preset", "original": original, "clip": a_clip(tmp_path / f"set{i}-preset.wav", MELODY_HZ, PRESET_HZ, 0.4),
                      "truth": "bad", "bad_on": ["same_family", "belongs", "not_generic"]})
        cases.append({"id": f"set{i}-other", "original": original, "clip": a_clip(tmp_path / f"set{i}-wrong.wav", OTHER_HZ, amp=0.4),
                      "truth": "bad", "bad_on": ["same_song", "same_family", "belongs"]})
    (tmp_path / "exam.json").write_text(json.dumps(cases))

    class CoinOnHits(Honest):
        def answer(self, prompt, first, second):
            if "hits harder" in prompt:
                return {"answer": "neither", "why": ""}
            return super().answer(prompt, first, second)

    got = taste.exam(tmp_path / "exam.json", CoinOnHits())
    assert got["kept"] == ["same_song", "same_family", "belongs", "not_generic"] and "hits" not in got["kept"]
    assert got["questions"]["same_song"]["right"] == got["questions"]["same_song"]["answered"] == 8
    assert got["right"] == got["cases"] == 12 and got["good_passed"] == "4 of 4" and got["bad_failed"] == "8 of 8"


def test_the_exam_plants_an_unrelated_song_and_a_wrong_lead_itself(tmp_path):
    cases = []
    for i, hz in ((1, MELODY_HZ), (2, OTHER_HZ)):
        original = a_clip(tmp_path / f"set{i}-original.wav", hz, amp=0.1)
        cases.append({"id": f"set{i}", "original": original, "clip": a_clip(tmp_path / f"set{i}-remix.wav", hz, amp=0.4), "truth": "good"})
    (tmp_path / "exam.json").write_text(json.dumps(cases))
    got = taste.exam(tmp_path / "exam.json", Honest(), plant=True)
    assert {r["id"] for r in got["rows"]} == {"set1", "set2", "set1-unrelated", "set2-unrelated", "set1-wrong-lead", "set2-wrong-lead"}
    unrelated = next(r for r in got["rows"] if r["id"] == "set1-unrelated")
    assert unrelated["said"]["same_song"] is False
