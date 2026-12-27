"""Words go to the mind, audio to the ears (DJAI-541); the split changes nothing about what is sent."""
from __future__ import annotations

import logging

import pytest

from djai.lean import dj_mind, ear_audit, groove_build, mind, song_budget

USAGE = {"attempts": 1, "prompt_tokens": 1000, "total_tokens": 3000}


@pytest.fixture
def sent(monkeypatch):
    """Every request that would have left, and a fake answer to it."""
    calls = []

    def ask(model, wav, prompt, tries=ear_audit.MAX_CALLS, **limits):
        calls.append({"model": model, "wav": wav, "tries": tries, **{k: v for k, v in limits.items() if k != "read"}})
        return {"ok": 1}, dict(USAGE)

    monkeypatch.setattr(ear_audit, "ask_gemini", ask)
    monkeypatch.setattr(ear_audit, "sending_allowed", lambda: (True, "on"))
    return calls


@pytest.fixture
def words(monkeypatch):
    seen = []
    real = mind.think
    monkeypatch.setattr(mind, "think", lambda prompt, read, **kw: (seen.append(prompt), real(prompt, read, **kw))[1])
    return seen


def test_a_question_in_words_keeps_its_model_and_limits_and_logs_its_cost(sent, caplog):
    with caplog.at_level(logging.INFO, "djai.lean.mind"):
        assert mind.think("q", dict, tries=1, timeout_s=7) == ({"ok": 1}, USAGE)
    assert sent == [{"model": ear_audit.MODEL, "wav": None, "tries": 1, "timeout_s": 7}]
    assert "1000 tokens in, 3000 in all, 0.0330 USD" in caplog.text


def test_a_question_in_words_counts_against_the_songs_budget(sent):
    budget = song_budget.SongBudget(limit=1)
    mind.think("q", dict, budget=budget)
    with pytest.raises(ear_audit.EarUnavailable):
        mind.think("q", dict, budget=budget)
    assert budget.requests == 1 and len(sent) == 1 and budget.roles == {"dj": 1}


def test_both_old_doors_send_words_to_the_mind_and_audio_to_the_ears(sent, words):
    dj_mind.hear_gemini(None, "a join, in words", dict)
    dj_mind.hear_gemini(b"wav", "a join, heard", dict)
    groove_build._ask_ear(None, "an intro, in words", dict, tries=1)
    groove_build._ask_ear(b"wav", "an intro, heard", dict)
    assert words == ["a join, in words", "an intro, in words"]
    assert [c["wav"] for c in sent] == [None, b"wav", None, b"wav"]
