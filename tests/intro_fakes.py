"""A fake listener and a fake DJ for the intro path: nothing is sent anywhere."""
import json

from djai.lean import intro_ear, listen_api

CAPS = {"song_cap_usd": 50.0, "run_cap_usd": 500.0}
USD = 0.001                      # what the fake's requests cost
ANY = {"ids": []}


def answer_for(prompt: str) -> dict:
    if "Two recordings follow" in prompt:
        return {"recording_1": "a", "recording_2": "b", "better": "same"}
    return {"bars": ["1: drums"], "faults": [], "better": 0, "paid": {"1": "yes", "2": "yes"}, "play_it": False,
            "problems": [{"bar": 1, "what": "dull", "severity": 5}], "findings": [], "heard": "x"}


class Listener:
    """``calls``: ``(seconds, prompt)`` of every request. ``reply(prompt)`` gives the answer, or raises."""

    name = "qwen"

    def __init__(self, reply=answer_for, cost=USD, worst=0.01):
        self.calls, self.reply, self.cost, self.worst = [], reply, cost, worst
        self.audio = []

    def worst_cost_usd(self, seconds, prompt):
        return self.worst

    def hear(self, mono, rate, prompt):
        self.calls.append((len(mono) / rate, prompt))
        self.audio.append((mono, rate))
        said = self.reply(prompt)
        text = said if isinstance(said, str) else json.dumps(said)
        return listen_api.Heard(text, intro_ear.MODEL, 1, 100, 400, self.cost)


def install(monkeypatch, listener=None, words=None):
    """The listener switched on and replaced by a fake; the DJ's words answered at once by ``words(question)``."""
    listener = listener or Listener()
    monkeypatch.setenv(listen_api.NAME_ENV, "qwen")
    monkeypatch.setenv("DJAI_EAR_AUDIT", "1")
    monkeypatch.setattr(intro_ear.qwen, "Qwen", lambda: listener)
    reply = words or (lambda question: ANY if '{"ids"' in question else
                      {"needs": "", "listen_for": [], "risks": [], "entries": []} if '{"needs"' in question else
                      {"ranking": []})
    monkeypatch.setattr(intro_ear.Door, "words", lambda self, question, check: check(reply(question)))
    return listener
