"""The ear on a leftover-voice line, with a control of its own for every song (DJAI-563, 665).

The line reads what the vocal stem explains of the intro. An instrument that plays a wordless part's chords moves with it
too, and no measurement tried here tells the two apart. A listening model may then describe, never rank: two questions
about the intro's melody layer alone, and the same two with the song's own singer laid into it. Only "no voice" twice
without the singer and "a voice" twice with it clears the line. Other answers do not clear it. No answer, no listener or
no money: nothing is known.

Limits: one model. Measured on one song, it heard that song's singer mixed into its strings at -9 and -12 dB in 8 of 8
answers, at -15 in 3 of 4, at -20 in none. A wordless choir mixed in at -9 to -20 dB was not heard at all.
"""
from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from . import listen_api

CAP_ENV = "DJAI_VOICE_EAR_USD"  # what a build may spend on these questions; unset: nothing, and nothing is asked
PEAK = 0.7
CONTROL_DB = -12.0  # the singer in the control: this far under the clip's own level
ASK_VOICE = ('You hear a short clip taken out of a song. Is there any human voice in it, even very quiet in the background: '
             'singing, humming, a choir or speech? Answer in JSON: {"human_voice": true or false, "where": "foreground, '
             'background or none", "sounds": ["..."]}')
ASK_SOUNDS = ('Listen closely to the background of this clip. List every sound source, also the faint ones. Answer in JSON: '
              '{"sounds": ["..."], "human_voice": true or false}')


def _peaked(x: np.ndarray) -> np.ndarray:
    return (x * (PEAK / max(float(np.abs(x).max()), 1e-9))).astype(np.float32)


def with_control(clip: np.ndarray, singer: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """``(the clip, the clip with the singer at ``CONTROL_DB`` under its level)``, mono, each at its peak of 0.7."""
    rms = lambda x: float(np.sqrt(np.mean(np.square(x, dtype=np.float64)))) + 1e-12
    laid = clip + singer[: len(clip)] * (rms(clip) / rms(singer[: len(clip)]) * 10 ** (CONTROL_DB / 20))
    return _peaked(clip), _peaked(laid)


def _read(text: str) -> dict:
    said = json.loads(text[text.index("{"): text.rindex("}") + 1])
    voice, sounds = said["human_voice"], said.get("sounds", [])
    if not isinstance(voice, bool) or not isinstance(sounds, list):
        raise ValueError("not the form asked for")
    return {"human_voice": voice, "sounds": [str(s)[:30] for s in sounds[:6]]}


@dataclass
class VoiceEar:
    listener: listen_api.Listener
    money: listen_api.Money
    kept: Path | None = None  # answers by what was sent: a second run asks nothing new

    def _ask(self, mono: np.ndarray, rate: int, prompt: str) -> dict | None:
        key = hashlib.sha256(mono.tobytes() + f"{rate}{prompt}".encode()).hexdigest()
        note = None if self.kept is None else self.kept / f"{key}.json"
        if note is not None and note.is_file():
            return json.loads(note.read_text(encoding="utf-8"))
        try:
            said = _read(listen_api.listen(self.listener, mono, rate, prompt, self.money, accept=_read).text)
        except Exception:  # noqa: BLE001 - off, no money, no usable answer: nothing is known, and the fault stays
            return None
        if note is not None:
            note.parent.mkdir(parents=True, exist_ok=True)
            note.write_text(json.dumps(said, ensure_ascii=False), encoding="utf-8")
        return said

    def remark(self, clip: np.ndarray, singer: np.ndarray, rate: int) -> str | None:
        """The words for the sheet where no voice is heard and the control is; "" where it answered otherwise; None where
        there is no usable answer. ``clip``, ``singer``: mono."""
        plain, mixed = with_control(clip, singer)
        answers = []
        for audio, voice_expected in ((plain, False), (mixed, True)):
            for prompt in (ASK_VOICE, ASK_SOUNDS):
                said = self._ask(audio, rate, prompt)
                if said is None:
                    return None
                if said["human_voice"] is not voice_expected:
                    return ""
                answers.append(said)
        named = list(dict.fromkeys(s for said in answers[:2] for s in said["sounds"]))[:3]
        return (f"{', '.join(named) or 'an instrument'} moving with a wordless part, no voice heard; control heard "
                f"(a listening model, not a person)")


def from_environment(kept: Path | None) -> VoiceEar | None:
    """The house's listener with the cap of ``CAP_ENV``; None where no listener is named or no money is set."""
    cap = float(os.environ.get(CAP_ENV, "0") or 0)
    if os.environ.get(listen_api.NAME_ENV, "").strip() != "qwen" or cap <= 0:
        return None
    from .listen_api import qwen
    return VoiceEar(qwen.Qwen(), listen_api.Budget(cap), kept)
