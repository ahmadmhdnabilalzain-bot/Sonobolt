"""The ear on a leftover-voice line, with a control per song: a stand-in listener, nothing is sent (DJAI-563, 665)."""

from __future__ import annotations

import json

import numpy as np
import pytest

from djai.lean import listen_api, voice_ear

RATE = 16000
CLIP = (0.1 * np.sin(2 * np.pi * 523.0 * np.arange(2 * RATE) / RATE)).astype(np.float32)
SINGER = (0.3 * np.sin(2 * np.pi * 247.0 * np.arange(2 * RATE) / RATE)).astype(np.float32)


class StandIn:
    """Answers ``voice_in(mono, prompt)``; counts what it was asked."""

    name = "qwen"

    def __init__(self, voice_in):
        self.voice_in, self.asked = voice_in, []

    def worst_cost_usd(self, seconds, prompt):
        return 0.001

    def hear(self, mono, rate, prompt):
        self.asked.append((len(mono), prompt))
        said = {"human_voice": self.voice_in(np.asarray(mono), prompt), "sounds": ["violin", "bowed strings"]}
        return listen_api.Heard(json.dumps(said), "stand-in", 1, 10, 10, 0.001)


def _has_singer(mono) -> bool:
    return bool(np.abs(np.fft.rfft(mono))[int(247.0 * len(mono) / RATE)] > 10.0)


def _ear(tmp_path, monkeypatch, voice_in, cap=1.0):
    monkeypatch.setattr(listen_api, "allowed", lambda name: None)
    listener = StandIn(voice_in)
    return voice_ear.VoiceEar(listener, listen_api.Budget(cap), tmp_path / "kept"), listener


def test_no_voice_plain_and_a_voice_in_the_control_is_a_remark(tmp_path, monkeypatch):
    ear, listener = _ear(tmp_path, monkeypatch, lambda mono, prompt: _has_singer(mono))
    said = ear.remark(CLIP, SINGER, RATE)
    assert said and "violin" in said and "no voice heard" in said and "control heard" in said
    assert len(listener.asked) == 4
    assert ear.remark(CLIP, SINGER, RATE) == said and len(listener.asked) == 4        # kept: asked once
    assert len(list((tmp_path / "kept").glob("*.json"))) == 4


@pytest.mark.parametrize("voice_in", [
    lambda mono, prompt: True,                                                   # a voice heard in the intro itself
    lambda mono, prompt: False,                                                  # the control missed
    lambda mono, prompt: _has_singer(mono) or "Listen closely" in prompt,        # the two answers split
])
def test_anything_else_leaves_the_fault(tmp_path, monkeypatch, voice_in):
    assert _ear(tmp_path, monkeypatch, voice_in)[0].remark(CLIP, SINGER, RATE) == ""      # answered, not cleared


def test_a_listener_that_is_off_or_out_of_money_leaves_the_fault(tmp_path, monkeypatch):
    ear, listener = _ear(tmp_path, monkeypatch, lambda mono, prompt: _has_singer(mono), cap=0.0)
    assert ear.remark(CLIP, SINGER, RATE) is None and not listener.asked
    monkeypatch.setenv("DJAI_LISTENER", "")
    assert voice_ear.from_environment(tmp_path / "kept") is None


def test_the_control_is_the_singer_twelve_db_under_the_clip():
    plain, mixed = voice_ear.with_control(CLIP, SINGER)
    assert np.isclose(np.abs(plain).max(), 0.7) and np.isclose(np.abs(mixed).max(), 0.7)
    rms = lambda x: float(np.sqrt(np.mean(np.square(x))))
    added = mixed / np.abs(mixed).max() * np.abs(CLIP + SINGER * rms(CLIP) / rms(SINGER) * 10 ** (-12 / 20)).max() - CLIP
    assert np.isclose(20 * np.log10(rms(added) / rms(CLIP)), -12.0, atol=0.1)
