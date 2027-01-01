"""The producer's ears: the DJ's listening model (``listen_api``, Qwen), for what it can be checked on (DJAI-684).

* ``meet(material, ask) -> text``: the ORIGINAL heard before the plan, each answer set beside what was measured.
* ``compare(a, b, question, ask, element=...)``: two versions of ONE ELEMENT (a drum kit, a voice loop), asked in both orders.

It does not judge a remix. Two exams on 1 January 2027, with released remixes, refused ones and traps, showed that it can neither
pass nor refuse a whole mix: asked directly it preferred what the owner had refused (docs/handover/20270101-producer-ears.md).
So ``hear`` of a render says nothing, and ``compare`` of whole mixes is not asked. Every listening set of single elements must
hold a known bad one that the owner refused; if that one is not clearly last, the set is void.

``ask`` is an ``Ears`` (``from_environment(folder, cap_usd)``), or None. Nothing is sent unless the DJ's listening switch is on
(``DJAI_LISTENER=qwen``, ``ear_audit.sending_allowed``) AND a cap in dollars was given. Every answer is kept by the content of
what was asked, so the same clip is not paid for twice; when the cap does not cover another request, no more are sent. No title,
artist, key, tempo or word of the song goes with a clip.

Limits: the listener hears mono at 16 kHz, so width and the top octave are not judged. It names instruments loosely.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .. import listen_api
from ..listen_api import qwen
from ..loudness import rms_db
from ..song_budget import Ledger

LEDGER, HEARD = "ears_spend.json", "ears_heard"
CUT_S = (10.0, 20.0)
GAP_S = 1.0
MARGIN = 1.5                   # reserved over the adapter's worst: one real reply once cost more than its worst (29 Dec 2026)
STEMS = ("voice", "drums", "bass", "melody")
NOT_ASKED = "not asked: the listener does not say which whole mix is better; only versions of one element are compared"


# -------------------------------------------------------------------------------------------- the door
class _Roomy:
    """A money stop that reserves ``MARGIN`` times the adapter's worst."""

    def __init__(self, money: listen_api.Money):
        self.money = money

    def reserve(self, worst_usd: float) -> float:
        return self.money.reserve(worst_usd * MARGIN)

    def settle(self, reserved: float, usd: float, sent: bool = True, confirmed: bool = True) -> None:
        self.money.settle(reserved, usd, sent=sent, confirmed=confirmed)


class Ears:
    """The listener with its switch, cap and memory. ``kept``: a folder outside Git; with it the cap and the answers hold
    across processes (``song_budget.Ledger``), without it for this object only."""

    def __init__(self, listener: listen_api.Listener, cap_usd: float = 0.0, kept: str | Path | None = None):
        self.listener, self.cap_usd = listener, float(cap_usd)
        self.kept = None if kept is None else Path(kept)
        self._budget = listen_api.Budget(cap_usd)
        self._memo: dict[str, str] = {}
        self.requests, self.reused, self.unasked = 0, 0, 0
        self.usd, self.estimated_usd = 0.0, 0.0
        self.off = ""                                    # why nothing more is sent

    def __call__(self, mono: np.ndarray, rate: int, prompt: str, accept=None) -> str:
        """The answer to one question about one clip. Raises ``ListenerOff`` or ``ListenerFailed``."""
        mono = np.asarray(mono, np.float32)
        pcm = np.rint(np.clip(mono, -1, 1) * 32767).astype("<i2").tobytes()
        key = hashlib.sha256(f"{self.listener.name}|{qwen.MODEL}|{rate}|{prompt}|".encode() + pcm).hexdigest()[:32]
        note = None if self.kept is None else self.kept / HEARD / f"{key}.json"
        if key not in self._memo and note is not None and note.is_file():
            self._memo[key] = json.loads(note.read_text(encoding="utf-8"))["text"]
        if key in self._memo:
            self.reused += 1
            return self._memo[key]
        if not self.off and self.cap_usd <= 0:
            self.off = "no spending cap was given: nothing is sent"
        if self.off:
            self.unasked += 1
            raise listen_api.ListenerOff(self.off)
        money = self._budget if self.kept is None else Ledger(self.kept / LEDGER, key, self.cap_usd, self.cap_usd)
        worst = self.listener.worst_cost_usd(len(mono) / rate, prompt)
        try:
            heard = listen_api.listen(self.listener, mono, rate, prompt, _Roomy(money), accept=accept)
        except listen_api.ListenerOff as exc:
            self.off = f"stopped at the spending cap of US${self.cap_usd:g}: {exc}" if "cap" in str(exc) else str(exc)
            self.unasked += 1
            raise listen_api.ListenerOff(self.off) from None
        except listen_api.ListenerFailed as exc:
            self.requests, self.usd, self.estimated_usd = self.requests + exc.requests, self.usd + exc.cost_usd, self.estimated_usd + worst * exc.requests
            raise
        self.requests += heard.requests
        self.usd += heard.cost_usd or 0.0
        self.estimated_usd += worst * heard.requests
        self._memo[key] = heard.text
        if note is not None:
            note.parent.mkdir(parents=True, exist_ok=True)
            note.write_text(json.dumps({"text": heard.text, "usd": heard.cost_usd, "model": heard.model}), encoding="utf-8")
        return heard.text

    def account(self) -> str:
        return (f"ears: {self.requests} requests, {self.reused} answers reused, worst estimate US${self.estimated_usd:.4f}, real US${self.usd:.4f} "
                f"(token counts at the adapter's prices, not a bill), cap US${self.cap_usd:g}" + (f"; {self.off} ({self.unasked} not asked)" if self.off else ""))


def from_environment(folder: str | Path, cap_usd: float = 0.0) -> Ears:
    """The house's listener, keeping its answers and its spending in ``folder``. No cap, no sending."""
    return Ears(qwen.Qwen(), cap_usd, folder)


def _json(text: str) -> dict:
    found = re.search(r"\{.*\}", text, re.S)
    out = json.loads(found.group(0) if found else "")
    if not isinstance(out, dict):
        raise ValueError("not one JSON object")
    return out


def _needs(*keys):
    def accept(text: str) -> None:
        answer = _json(text)
        if missing := [k for k in keys if k not in answer]:
            raise ValueError(f"the answer leaves out {missing}")
    return accept


def _ask(ask: Ears | None, mono, rate: int, prompt: str, *keys) -> dict | None:
    """The answer as a dict, or None when none came (why: ``ask.off``)."""
    if ask is None:
        return None
    try:
        return _json(ask(mono, rate, prompt, accept=_needs(*keys)))
    except (listen_api.ListenerOff, listen_api.ListenerFailed):
        return None


def _yes(value) -> bool | None:
    word = str(value).strip().lower()
    if value is None:                                     # no answer is not "no", though "none" begins like it
        return None
    return True if word.startswith("yes") or value is True else False if word.startswith("no") or value is False else None


def _words(value, limit: int = 200) -> str:
    return " ".join(str(", ".join(map(str, value)) if isinstance(value, list) else value or "").split())[:limit]


def _number(value) -> float | None:
    try:
        x = float(value)
    except (TypeError, ValueError):
        return None
    return x if np.isfinite(x) else None


# ----------------------------------------------------------------------------------------------- clips
def _mono(x) -> np.ndarray:
    x = np.asarray(x, np.float32)
    return x.mean(axis=1) if x.ndim == 2 else x


def _joined(a: np.ndarray, b: np.ndarray, rate: int) -> np.ndarray:
    return np.concatenate([a, np.zeros(int(GAP_S * rate), np.float32), b])


def cut_bars(bpm: float) -> int:
    """Bars of a cut: eight when that lies inside ``CUT_S``."""
    bar = 240.0 / bpm
    return int(max(np.ceil(CUT_S[0] / bar), min(8, np.floor(CUT_S[1] / bar))))


def _mix_parts(material) -> tuple[str, ...]:
    """The parts that add up to the original recording."""
    have = set(material.parts)
    for names in (("mix",), STEMS, ("voice", "music", "drums", "bass"), ("voice", "music")):
        if have >= set(names):
            return names
    raise ValueError(f"the original cannot be put together from the parts {sorted(have)}")


def _take(material, part: str, a: float, b: float, pitch: float = 0) -> np.ndarray:
    """Mono of one part at the song's own tempo. Where the material stands on a song folder the stem is read as it is: ``take``
    mutes words the ends of a span would cut, which can silence the whole span (seen on a real song)."""
    song = getattr(material, "song", None)
    if song is None:
        return _mono(material.take(part, a, b, material.bpm, **({"pitch": pitch} if pitch else {})))
    stem = {"voice": "vocals", "melody": "other"}.get(part, part)
    x = np.asarray(song.read(stem, int(round(song.at(a))), int(round(song.at(b)))), np.float32)
    if pitch:
        from ..stretch import rubberband

        x = rubberband(x, 1.0, material.rate, pitch=2 ** (pitch / 12))
    return _mono(x)


def original(material, a: float, b: float, parts: tuple[str, ...] | None = None) -> np.ndarray:
    """Mono of song bars a to b of the recording, at its own tempo."""
    pieces = [_take(material, p, a, b) for p in parts or _mix_parts(material)]
    n = min(map(len, pieces))
    return np.sum([p[:n] for p in pieces], axis=0, dtype=np.float32)


def _recording(material, a: float, b: float) -> np.ndarray:
    """The recording itself where the material stands on a song folder; else the parts added up."""
    song = getattr(material, "song", None)
    if song is None:
        return original(material, a, b)
    return _mono(song.read("mix", int(round(song.at(a))), int(round(song.at(b)))))


def _sections(material) -> list[tuple[str, int, int]]:
    """``(kind, from, to)`` in song bars from 1."""
    out = []
    for s in getattr(material, "sections", None) or []:
        a, b = s.get("from"), s.get("to")
        if a is not None and b is not None:
            out.append((str(s.get("kind") or s.get("label") or ""), int(a), int(b)))
    return out


def _voice_levels(material) -> np.ndarray:
    """Level in dB of the singer in every song bar; empty without a voice part."""
    if "voice" not in material.parts:
        return np.array([])
    song = getattr(material, "song", None)      # the stem itself where there is one: a take may mute words cut by its ends

    def bar(n: int) -> np.ndarray:
        if song is None:
            return _take(material, "voice", n, n + 1)
        return _mono(song.read("vocals", int(round(song.at(n))), int(round(song.at(n + 1)))))
    return np.array([rms_db(bar(n)) for n in range(1, material.bars + 1)])


def _passages(material) -> dict[str, int]:
    """First bar of three passages of the original: the chorus, where the singer comes in, and where he is least heard."""
    n, levels = cut_bars(material.bpm), _voice_levels(material)
    last = max(material.bars + 1 - n, 1)
    sung = levels > (levels.max() - 20 if len(levels) else 0)
    first = int(np.argmax(sung)) + 1 if sung.any() else 1
    chorus = next((a for kind, a, _ in _sections(material) if kind == "chorus"), None)
    if chorus is None:
        loud = [rms_db(original(material, a, a + n)) for a in range(1, last + 1, n)]
        chorus = 1 + n * int(np.argmax(loud))
    share = [sung[a - 1:a - 1 + n].mean() if len(sung) else 0.0 for a in range(1, last + 1)]
    return {"chorus": min(chorus, last), "voice": min(first, last), "quiet": int(np.argmin(share)) + 1}


def _sung(material, a: int, n: int, levels: np.ndarray | None = None) -> bool | None:
    """Whether a voice sings in song bars a to a+n, measured on the voice part; None when it cannot be told."""
    levels = _voice_levels(material) if levels is None else levels
    if not len(levels):
        return None
    share = (levels[a - 1:a - 1 + n] > levels.max() - 20).mean()
    return True if share >= 0.5 else False if share <= 0.15 else None


# ---------------------------------------------------------------------------------------------- asking
HEAD = ("You are a music producer checking a recording. Listen to the file and answer every question about it. Never quote words that are "
        "sung. Answer with one JSON object and nothing else:\n")


def _pair(ask, a: np.ndarray, b: np.ndarray, rate: int, question: str, key: str = "choice") -> str | None:
    """Both orders of two clips in one file: "a", "b" or "neither" when both say so, None when they do not or nothing came."""
    prompt = (f"One file holds two recordings, the first and the second, with {GAP_S:g} second of silence between them. {question} "
              f'Answer with one JSON object and nothing else: {{"{key}": "1" or "2" or "neither", "why": "a few words"}}')
    named = []
    for first, second, order in ((a, b, "ab"), (b, a, "ba")):
        answer = _ask(ask, _joined(first, second, rate), rate, prompt, key)
        said = str((answer or {}).get(key, "")).strip().lower()
        named.append("neither" if said == "neither" else order[int(said) - 1] if said in ("1", "2") else None)
    return named[0] if named[0] == named[1] else None


# ------------------------------------------------------------------------------------------------ meet
def _same_tempo(heard: float, true: float) -> bool:
    return any(abs(heard * k - true) <= 0.04 * true for k in (0.5, 1.0, 2.0))


MEET = HEAD + """{"style": "what kind of song this is", "mood": "a few words", "singalong": "what people would sing along to",
 "carriers": ["the instruments that carry it"], "lift_at_s": "seconds where it lifts, or null", "singer": "the character of the voice",
 "must_keep": "what it would be a crime to lose", "bpm": "a number: the tempo in beats a minute", "singing": "yes or no: is a person singing?"}"""


MEET_KEYS = ("style", "mood", "singalong", "carriers", "lift_at_s", "singer", "must_keep", "bpm", "singing")


def meet(material, ask: Ears | None) -> str:
    """What he hears in the original before he plans, each answer beside the checks that could be made against measurement."""
    if ask is None:
        return "NOT HEARD: no ears were given. Nobody has listened to the original."
    rate, n, at = material.rate, cut_bars(material.bpm), _passages(material)
    names = {"chorus": "chorus", "voice": "where the singer comes in", "quiet": "where the singer is least heard"}
    rows, checks, done = [], [], set()
    for which, a in at.items():
        if a in done:
            continue
        done.add(a)
        got = _ask(ask, _recording(material, a, a + n), rate, MEET, *MEET_KEYS)
        if got is None:
            continue
        if (tempo := _number(got["bpm"])) is not None:
            checks.append(("tempo", _same_tempo(tempo, material.bpm)))
        truth, said = _sung(material, a, n), _yes(got["singing"])
        if truth is not None and said is not None:
            checks.append(("voice", truth == said))
        lift = _number(got["lift_at_s"])
        where = f"lifts at bar {int(a + lift * material.bpm / 240)}" if lift is not None and 0 <= lift <= n * 240 / material.bpm else "no lift named"
        rows.append(f"song bars {a} to {a + n} ({names[which]}): {_words(got['style'], 60)}; mood {_words(got['mood'], 60)}; people would sing along to "
                    f"{_words(got['singalong'])}; carried by {_words(got['carriers'])}; {where}; singer: {_words(got['singer'])}; must not lose: "
                    f"{_words(got['must_keep'])}")
    chorus = next(((a, b) for kind, a, b in _sections(material) if kind == "chorus"), None)
    verse = next(((a, b) for kind, a, b in _sections(material) if kind == "verse"), None)
    if rows and chorus and verse:
        n_c = min(n, chorus[1] - chorus[0], verse[1] - verse[0])
        named = _pair(ask, _recording(material, chorus[0], chorus[0] + n_c), _recording(material, verse[0], verse[0] + n_c), rate,
                      "Both are from one song. Which of the two is the chorus?")
        if named is not None:
            checks.append(("chorus", named == "a"))
    if not rows:
        return f"NOT HEARD: {ask.off or 'the listener gave no usable answer'}. Nobody has listened to the original."
    right = sum(ok for _, ok in checks)
    summary = ", ".join(f"{name} {'right' if ok else 'WRONG'}" for name, ok in checks) or "none could be made"
    head = "WHAT THE EARS SAY ABOUT THE ORIGINAL (leads from a listening model, not verdicts)"
    if not checks or right * 2 <= len(checks):
        head += "\nDO NOT RELY ON THIS: at most half of what could be checked against measurement came out right."
    return "\n".join([head, f"checked against what was measured: {summary} ({right} of {len(checks)} right)", *rows])


# --------------------------------------------------------------------------------------------- compare
@dataclass(frozen=True)
class Comparison:
    better: str | None           # "a", "b" or None: no answer
    text: str


def compare(a, b, question: str, ask: Ears | None, rate: int = 44100, match: bool = True,
            element: str | None = None) -> Comparison:
    """Which of two versions of one element (``element``: "drum kit", "voice loop", ...) answers ``question`` better, asked in
    both orders. ``a``, ``b``: arrays or ``Rendered``. ``match``: at one loudness (RMS); False when level is what is asked. Cuts
    over 20 s are cut to their start. Without ``element`` nothing is asked: two whole mixes are not for the listener to rank."""
    if element is None:
        return Comparison(None, NOT_ASKED)
    rate = getattr(a, "rate", rate)
    one, two = (_mono(getattr(x, "mix", x)) for x in (a, b))
    heard = f"; only the first {CUT_S[1]:g} s of each were played" if max(len(one), len(two)) > CUT_S[1] * rate else ""
    one, two = (x[:int(CUT_S[1] * rate)] for x in (one, two))
    if match:
        target = min(rms_db(one), rms_db(two))
        one, two = (x * 10 ** ((target - rms_db(x)) / 20) for x in (one, two))
    if one.shape == two.shape and np.allclose(one, two, atol=1e-4):
        return Comparison(None, "the two are the same sound: nothing to ask")
    named = _pair(ask, one, two, rate, question, key="better")
    if named in ("a", "b"):
        return Comparison(named, f"{named} in both orders (a lead from a listening model){heard}")
    why = ask.off if ask is not None and ask.off else "the two orders disagree or no difference is heard"
    return Comparison(None, "no answer: " + (why if ask is not None else "no ears were given") + heard)


# ------------------------------------------------------------------------------------------------ hear
def hear(rendered, score: dict, material, ask: Ears | None) -> list:
    """Nothing: the listener failed its exam on whole mixes, so it adds no line to a remix's findings, good or bad. Kept so that
    the producer's call stays as it is."""
    return []
