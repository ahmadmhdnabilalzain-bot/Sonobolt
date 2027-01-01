"""The producer's ears: the DJ's listening model (``listen_api``, Qwen), asked so that a wrong answer shows itself (DJAI-684).

* ``meet(material, ask) -> text``: he hears the ORIGINAL before he plans.
* ``hear(rendered, score, material, ask) -> [Line]``: his own render.
* ``compare(a, b, question, ask) -> Comparison``: two renders of the same bars.

``ask`` is an ``Ears`` (``from_environment(folder, cap_usd)``), or None. Nothing is sent unless the DJ's listening switch is on
(``DJAI_LISTENER=qwen``, ``ear_audit.sending_allowed``) AND a cap in dollars was given. Every answer is kept by the content of
what was asked, so the same bars are not paid for twice; when the cap does not cover another request, no more are sent and the
lines say so. No title, artist, key, tempo or word of the song goes with a clip.

This listener is weak: on planted faults it named 3 of 8, faulted 4 of 4 clean clips, and in pairs mostly answered "the second"
(docs/handover/20261229-listener.md). So a claim is ``ok`` or ``fault`` only when

* it is said twice: the question the other way round (single clips), or both orders (pairs), and
* the listener answered the silent traps of the same kind right (clips of the original whose answer is known: clean, and broken
  on purpose), or a measurement says the same.

Everything else is ``unsure`` (``not measured`` when nothing was heard), never ``fault``.

The first real trial (paid, needs the owner's yes)::

    python -m djai.lean.producer.hearing trial SONG_FOLDER SONG_FOLDER --out DIR --cap-usd 0.75 [--dry-run]

Limits: the listener hears mono at 16 kHz, so width and the top octave are not judged. Traps and measurements lower false
beliefs, they do not give the listener hearing it lacks. Measured thresholds here are rules of thumb, not probabilities.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import wave
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .. import listen_api
from ..listen_api import qwen
from ..loudness import rms_db
from ..song_budget import Ledger

try:
    from .checks import Line
except ModuleNotFoundError as exc:             # the checks are another builder's file; the same four fields
    if not str(exc.name).endswith("checks"):
        raise

    @dataclass(frozen=True)
    class Line:
        name: str
        state: str                             # "ok", "unsure", "fault" or "not measured"
        bar: int | None                        # remix bar where the cut or the place is
        text: str


LEDGER, HEARD = "ears_spend.json", "ears_heard"
CUT_S = (10.0, 20.0)
GAP_S = 1.0
MARGIN = 1.5                   # reserved over the adapter's worst: one real reply once cost more than its worst (29 Dec 2026)
RING_HZ, BURIED_DB, LATE_BEATS = 80.0, -15.0, 0.3     # how the trap clips are broken
CARRY_DB = -12.0                         # a fault is heard only when what it plays against is at most this far under
WORDS_HZ = (300.0, 4000.0)               # where words are understood (as ``checks`` measures it)
FRONT_DB, UNDER_DB = -1.0, -6.0          # voice against all other tracks there: clearly in front, clearly buried
HIT_DB = 1.5                             # a drop this much over its build, whole or in the low band, measurably hits
STEMS = ("voice", "drums", "bass", "melody")
VOICE_PARTS = ("voice", "lead", "backing")
STYLE_WORDS = {"club": ("club", "edm", "dance", "electro", "big room", "house", "techno", "trance"), "house": ("house",), "afro_house": ("afro",),
               "amapiano": ("amapiano",), "reggaeton": ("reggaeton", "dembow", "latin")}

# question -> (asked this way "yes" is good, asked the other way round "yes" is bad), and what each verdict means
SINGLE = {
    "voice_in_front": (("voice_in_front", "is the singer clearly in front of the instruments and easy to follow?"),
                       ("voice_buried", "is the singer buried or hidden behind the instruments?"),
                       "the singer is clearly in front", "the singer is buried behind the instruments"),
    "in_tune": (("in_tune", "do the singer and all instruments sound in tune with each other?"),
                ("out_of_tune", "do any notes, of the singer or an instrument, clash or sound out of tune?"),
                "everything sounds in tune", "something sounds out of tune"),
    "in_time": (("in_time", "do the drums, the instruments and the singer keep to one steady beat together?"),
                ("out_of_time", "does anything run early or late against the beat, or do hits flam?"),
                "everything keeps to one beat", "something is out of time"),
    "natural": (("natural", "does the singing voice sound like a natural human voice?"),
                ("unnatural", "does the singing voice sound robotic, metallic, warbling or otherwise processed?"),
                "the voice sounds natural", "the voice sounds processed or artificial"),
}
VOICE_QUESTIONS = ("voice_in_front", "natural")
TRAPS = {"voice_in_front": "buried", "in_tune": "off_tune", "in_time": "off_time", "natural": "robot", "problem": "off_time"}


# ------------------------------------------------------------------------------------------------------- the door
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


# ------------------------------------------------------------------------------------------------------- clips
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


def _broken(material, a: int, b: int, how: str) -> np.ndarray | None:
    """The original with one fault planted; None when this material has no part to plant it in."""
    parts, rate = _mix_parts(material), material.rate
    rest = tuple(p for p in parts if p != "voice")
    if "voice" not in parts or not rest or (how == "off_time" and "drums" not in parts):
        return None
    if how == "off_time":
        others = original(material, a, b, tuple(p for p in parts if p != "drums"))
        drums = np.roll(_take(material, "drums", a, b), int(LATE_BEATS * 60.0 / material.bpm * rate))
        n = min(len(others), len(drums))
        return others[:n] + drums[:n]
    if how == "buried":
        voice = _take(material, "voice", a, b) * 10 ** (BURIED_DB / 20)
    elif how == "off_tune":
        voice = _take(material, "voice", a, b, pitch=1)
    else:                                                  # "robot": ring modulation
        voice = _take(material, "voice", a, b)
        voice = voice * np.sin(2 * np.pi * RING_HZ * np.arange(len(voice)) / rate).astype(np.float32)
    back = original(material, a, b, rest)
    n = min(len(voice), len(back))
    return voice[:n] + back[:n]


def _fault_bars(material) -> dict[str, int]:
    """The song bar to break for each fault, where the fault can be heard: a voice has no clash and no burial without a backing
    beside it, late drums need drums that are heard. The fullest passage first, each fault its own where there are enough; a
    fault no passage can carry is left out."""
    parts, n = _mix_parts(material), cut_bars(material.bpm)
    if "voice" not in parts:
        return {}
    rows, levels = [], _voice_levels(material)                 # (bar, sung, backing against voice, drums against all)
    for a in range(1, max(material.bars + 2 - n, 2), n // 2):
        voice, rest = original(material, a, a + n, ("voice",)), original(material, a, a + n, tuple(p for p in parts if p != "voice"))
        drums = original(material, a, a + n, ("drums",)) if "drums" in parts else None
        k = min(len(voice), len(rest))
        rows.append((a, bool(_sung(material, a, n, levels)), rms_db(rest) - rms_db(voice),
                     -np.inf if drums is None else rms_db(drums) - rms_db(voice[:k] + rest[:k])))
    sung = sorted((r for r in rows if r[1] and r[2] >= CARRY_DB), key=lambda r: -min(r[2], r[3], 0.0))
    beat = sorted((r for r in rows if r[3] >= CARRY_DB), key=lambda r: -r[3])
    out: dict[str, int] = {}
    for how, pool in (("buried", sung), ("off_tune", sung), ("off_time", beat), ("robot", sung)):
        apart = [r for r in pool if all(abs(r[0] - a) >= n for a in out.values())]
        if pool:
            out[how] = (apart or pool)[0][0]
    return out


def _decoy(rate: int, frames: int) -> np.ndarray:
    """A made tune nobody sang: the known "not the same song"."""
    draw = np.random.default_rng(0)
    out, step = np.zeros(frames, np.float32), int(0.25 * rate)
    t = np.arange(step) / rate
    for at in range(0, frames - step, step):
        hz = draw.choice([369.99, 415.30, 466.16, 554.37, 622.25])          # F sharp pentatonic
        out[at:at + step] = (0.2 * np.exp(-6 * t) * np.sin(2 * np.pi * hz * t)).astype(np.float32)
        out[at:at + step // 4] += (0.15 * np.exp(-60 * t[:step // 4]) * draw.standard_normal(step // 4)).astype(np.float32)
    return out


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


# ------------------------------------------------------------------------------------------------------- the questions
HEAD = ("You are a music producer checking a recording. Listen to the file and answer every question about it. Never quote words that are "
        "sung. Answer with one JSON object and nothing else:\n")


def _single(way: int) -> tuple[str, tuple[str, ...]]:
    """The question about one clip, asked one way (0) or the other way round (1), and the keys it must answer."""
    rows = {"singing": "yes or no: is a person singing?"}
    rows |= {pair[way][0]: "yes or no: " + pair[way][1] for pair in SINGLE.values()}
    rows["problem"] = ('{"found": "yes or no", "at_s": seconds, "what": "a few words"}: is there one place that sounds plainly broken?' if way == 0 else
                       '{"found": "yes or no", "at_s": seconds, "what": "a few words"}: would you send this back for one ugly place?')
    rows["style"] = "which style of dance or pop music is this, in two or three words?"
    rows["bpm"] = "a number: the tempo in beats a minute"
    return HEAD + json.dumps(rows, indent=1), tuple(rows)


def _answers(ask, clip, rate) -> list[dict | None]:
    return [_ask(ask, clip, rate, *(lambda p, k: (p, *k))(*_single(way))) for way in (0, 1)]


def _verdicts(answers: list[dict | None], question: str) -> list[bool | None]:
    """True (good) or False (bad) for each of the two ways of asking, None where nothing usable was said."""
    out = []
    for way, answer in enumerate(answers):
        if question == "problem":
            found = _yes((answer or {}).get("problem", {}).get("found")) if isinstance((answer or {}).get("problem"), dict) else None
            out.append(None if found is None else not found)
        else:
            said = _yes((answer or {}).get(SINGLE[question][way][0]))
            out.append(said if said is None or way == 0 else not said)
    return out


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


HITS = "Which of the two hits harder, with more energy and weight, as the drop after a build should?"
SAME = ("Is the second recording the same song as the first, maybe remixed with new drums and instruments? Listen for the same tune "
        "or the same singer.")


def _same(ask, a: np.ndarray, b: np.ndarray, rate: int) -> list[bool | None]:
    """"Is it the same song", in both orders."""
    prompt = (f'One file holds two recordings with {GAP_S:g} second of silence between them. {SAME} Answer with one JSON object and nothing else: '
              '{"same_song": "yes or no", "why": "a few words"}')
    return [_yes((_ask(ask, _joined(x, y, rate), rate, prompt, "same_song") or {}).get("same_song")) for x, y in ((a, b), (b, a))]


def _grade(both: list[bool | None], trap_passed: bool, measured: bool | None) -> tuple[str, str]:
    """``(state, why)``: a claim counts when both ways of asking say it and the traps were passed or a measurement agrees."""
    if both.count(None) == 2:
        return "not measured", "no answer"
    said = {v for v in both if v is not None}
    if len(said) != 1:
        return "unsure", "asked the other way round the answer turned"
    verdict = said.pop()
    if measured is not None and measured != verdict:
        return "unsure", "the measurement says otherwise"
    twice = None not in both
    if measured == verdict and measured is not None:
        why = "said twice and measured" if twice else "said once and measured"
    elif twice and trap_passed:
        why = "said twice, trap clips answered right"
    else:
        return "unsure", "said once only" if not twice else "the trap clips were not answered right"
    return "ok" if verdict else "fault", why


# ------------------------------------------------------------------------------------------------------- hear
@dataclass(frozen=True)
class Cut:
    name: str
    a: int                       # remix bars, b not included
    b: int


class _Render:
    def __init__(self, rendered, score: dict):
        self.rate, self.bar_s = rendered.rate, 240.0 / score["bpm"]
        self.mix = _mono(rendered.mix)
        self.at = rendered.at                                     # the frame of a remix bar in the mix
        long = self.bar_s * self.rate
        self.first = 1 + int(round(-self.at(1) / long))
        self.end = self.first + int(round(len(self.mix) / long))

    def bars(self, x: np.ndarray, a: float, b: float) -> np.ndarray:
        return x[max(self.at(a), 0):max(self.at(b), 0)]


def _fit(view: _Render, a: float, n: int) -> int | None:
    """Where a cut of ``n`` bars wanted at bar ``a`` lies in the render: moved by half its length at most to fit, None when the
    render does not hold it (a partial render is never listened to somewhere else in its place)."""
    at = int(min(max(a, view.first), view.end - n))
    return at if at >= view.first and abs(at - a) <= n // 2 else None


def _entry(score: dict) -> int | None:
    """The remix bar where the singer first comes in."""
    voices = {t["name"] for t in score.get("tracks") or [] if t.get("part") in VOICE_PARTS}
    at = [p["at"] for t in score.get("tracks") or [] if t["name"] in voices for p in t.get("play") or [] if "take" in p]
    return int(min(at)) if at else None


def _voice_on(score: dict, cut: Cut) -> bool:
    """Whether the score has the singer anywhere in the cut."""
    return any(p["at"] < cut.b and p["at"] + (p["take"][1] - p["take"][0]) * p.get("stretch", 1) > cut.a
               for t in score.get("tracks") or [] if t.get("part") in VOICE_PARTS for p in t.get("play") or [] if "take" in p)


def _drop(score: dict) -> dict | None:
    drops = [s for s in score.get("sections") or [] if s.get("kind") == "drop"]
    return max(drops, key=lambda s: s.get("energy", 0), default=None)


def cuts(score: dict, rendered) -> list[Cut]:
    """What is listened to: the singer's first entry, the drop with two bars of run-up and the break, each 10 to 20 s."""
    view, n = _Render(rendered, score), cut_bars(score["bpm"])
    wanted = []
    if (entry := _entry(score)) is not None:
        wanted.append(("voice entry", entry))
    if drop := _drop(score):
        wanted.append(("drop", drop["from"] - 2))
    wanted += [("break", s["from"]) for s in score.get("sections") or [] if s.get("kind") == "break"][:1]
    out = []
    for name, a in wanted:
        a = _fit(view, a, n)
        if a is not None and all(abs(a - c.a) >= n // 2 for c in out):
            out.append(Cut(name, a, a + n))
    return out


def _voice_measured(rendered, score: dict, view: _Render, cut: Cut) -> tuple[bool | None, str]:
    """The singer's tracks against all the others, between ``WORDS_HZ``: True clearly in front, False clearly buried, None in
    between or unknown; and the figure, in words. Both sides are read before the buses and the master; a bus's level is added,
    what its devices do is not seen."""
    tracks = getattr(rendered, "tracks", None) or {}
    voices = {t["name"] for t in score.get("tracks") or [] if t.get("part") in VOICE_PARTS}
    gain = {name: 10 ** (bus.get("level", 0) / 20) for bus in (score.get("buses") or {}).values() for name in bus.get("tracks") or []}
    sides = [[_mono(x) * gain.get(name, 1.0) for name, x in tracks.items() if (name in voices) is is_voice] for is_voice in (True, False)]
    if not all(sides):
        return None, ""
    voice, rest = (_band(view.bars(np.sum(side, axis=0), cut.a, cut.b), view.rate, *WORDS_HZ) for side in sides)
    if not len(voice) or rms_db(voice) < -60:
        return None, ""
    over = rms_db(voice) - rms_db(rest)
    said = f"; measured: between 300 and 4000 Hz the voice is {over:+.0f} dB against everything else"
    return True if over > FRONT_DB else False if over < UNDER_DB else None, said


def _band(x: np.ndarray, rate: int, low: float, high: float) -> np.ndarray:
    spectrum = np.fft.rfft(x)
    hz = np.fft.rfftfreq(len(x), 1 / rate)
    spectrum[(hz < low) | (hz >= high)] = 0
    return np.fft.irfft(spectrum, len(x))


def _hole(score: dict, view: _Render, cut: Cut) -> float | None:
    """Seconds into the cut of a quarter second of near silence that the score did not ask for."""
    asked = [(f["from"], f["to"]) for f in score.get("fx") or [] if f.get("kind") == "silence"]
    x, win, hop = view.bars(view.mix, cut.a, cut.b), view.rate // 4, view.rate // 20
    for i in range(0, max(len(x) - win, 0), hop):
        bar = cut.a + i / view.rate / view.bar_s
        if np.max(np.abs(x[i:i + win])) < 1e-3 and not any(a - 0.5 <= bar < b for a, b in asked):
            return i / view.rate
    return None


def _jump_db(before: np.ndarray, after: np.ndarray, rate: int) -> float:
    """How much louder ``after`` is, in the whole band or under 150 Hz, whichever says more."""
    return max(rms_db(after) - rms_db(before), rms_db(_band(after, rate, 0, 150)) - rms_db(_band(before, rate, 0, 150)))


def _trap_results(ask, material) -> dict[str, bool]:
    """The silent traps, built from the original (so they are paid once a song): passed when the clean clip is heard as good
    and the broken one as bad, both ways of asking."""
    rate, n, can = material.rate, cut_bars(material.bpm), _fault_bars(material)
    a = can.get("buried", _passages(material)["voice"])          # one full passage: the clean clip and what is broken in it
    clean = _answers(ask, original(material, a, a + n), rate)
    heard = {}
    passed = {}
    for question, how in TRAPS.items():
        if how not in heard:
            clip = _broken(material, a, a + n, how) if how in can else None
            heard[how] = None if clip is None else _answers(ask, clip, rate)
        passed[question] = heard[how] is not None and _verdicts(clean, question) == [True, True] and _verdicts(heard[how], question) == [False, False]
    return passed


def _claim(name: str, cut: Cut, state: str, why: str, said: str) -> Line:
    return Line(f"ears_{name}", state, cut.a, f"bars {cut.a} to {cut.b} ({cut.name}): {said}; {why}")


def _single_lines(ask, rendered, score, view, cut, traps, heard: list) -> list[Line]:
    answers = _answers(ask, view.bars(view.mix, cut.a, cut.b), view.rate)
    heard.append((cut, answers))
    if answers == [None, None]:
        return [] if ask.off else [Line("ears", "not measured", cut.a, f"bars {cut.a} to {cut.b} ({cut.name}): no usable answer")]
    sung, out = _voice_on(score, cut), []          # the score says so: a buried singer may not even be heard
    for question, (_, _, good, bad) in SINGLE.items():
        if question in VOICE_QUESTIONS and not sung:
            continue
        both = _verdicts(answers, question)
        measured, figure = _voice_measured(rendered, score, view, cut) if question == "voice_in_front" else (None, "")
        state, why = _grade(both, traps.get(question, False), measured)
        said = good if True in both and False not in both else bad if False in both and True not in both else f"{good}, or not"
        out.append(_claim(question, cut, state, why + figure, said))
    return out + [_problem(score, view, cut, answers, traps.get("problem", False))]


def _problem(score, view, cut: Cut, answers, trap_passed: bool) -> Line:
    """One ugly place: said twice at the same place, or once where something is measured."""
    places = []
    for a in answers:
        p = (a or {}).get("problem")
        at = _number(p.get("at_s")) if isinstance(p, dict) and _yes(p.get("found")) else None
        if at is not None:
            places.append((at, _words(p.get("what"), 80)))
    hole = _hole(score, view, cut)
    measured = None if hole is None else next(((at, what) for at, what in places if abs(at - hole) <= 2.0), None)
    twice = len(places) == 2 and abs(places[0][0] - places[1][0]) <= 2.0
    if hole is not None and (measured or not places):
        bar = int(cut.a + hole / view.bar_s)
        if measured:
            return Line("ears_problem", "fault", bar, f"bar {bar}: {measured[1]}; heard and measured (near silence)")
        return Line("ears_problem", "unsure", bar, f"bar {bar}: near silence is measured and the listener did not name it")
    if not places:
        clean = _verdicts(answers, "problem") == [True, True] and trap_passed
        return _claim("problem", cut, "ok" if clean else "unsure", "said twice, trap clips answered right" if clean else "not to be relied on",
                      "no broken place heard")
    at, what = places[0]
    bar = int(cut.a + at / view.bar_s)
    state = "fault" if twice and trap_passed else "unsure"
    why = "said twice, trap clips answered right" if state == "fault" else "said once only" if not twice else "the trap clips were not answered right"
    return Line("ears_problem", state, bar, f"bar {bar}: {what or 'something broken'}; {why}")


def _hit_line(ask, material, score, view) -> list[Line]:
    """Does the drop hit: its first bars against the last bars of the build, in both orders; levels are not matched."""
    drop, n = _drop(score), cut_bars(score["bpm"])
    if not drop or drop["from"] - n < view.first or drop["from"] + n > view.end:
        return []
    cut = Cut("build into drop", drop["from"] - n, drop["from"] + n)
    build, hit = view.bars(view.mix, cut.a, drop["from"]), view.bars(view.mix, drop["from"], cut.b)
    named = _pair(ask, build, hit, view.rate, HITS)
    if ask.off and named is None:
        return []
    if named is None:
        return [_claim("drop_hits", cut, "unsure", "the two orders did not agree", "whether the drop hits")]
    a = _passages(material)["chorus"]
    clip = original(material, a, a + n)
    trap = _pair(ask, clip, clip * 0.5, view.rate, HITS) == "a" and _pair(ask, clip, clip.copy(), view.rate, HITS) == "neither"
    jump = _jump_db(build, hit, view.rate)
    hits = named == "b"
    measured = True if jump >= HIT_DB else False if jump <= 0.0 else None
    state, why = _grade([hits, hits], trap, measured)
    said = "the drop hits" if hits else "the drop does not hit harder than its build"
    return [_claim("drop_hits", cut, state, f"{why}; measured {jump:+.1f} dB from build to drop", said)]


def _hook_bar(material) -> int:
    """The song bar where the original's hook starts: where the tune was read, else the chorus."""
    tune = (getattr(material, "tunes", None) or {}).get("hook")
    for key in ("from_", "start", "from"):
        at = tune.get(key) if isinstance(tune, dict) else getattr(tune, key, None)
        if at is not None:
            return int(min(max(at, 1), max(material.bars + 1 - cut_bars(material.bpm), 1)))
    return _passages(material)["chorus"]


def _recognised_line(ask, material, score, view) -> list[Line]:
    """Is the song still recognised: the remix's hook beside the original's, in both orders, trapped by a pair of the same
    audio (yes) and a made tune (no)."""
    n, a = cut_bars(score["bpm"]), _hook_bar(material)
    played = [p for t in score.get("tracks") or [] for p in t.get("play") or [] if p.get("tune") == "hook"]
    drop = _drop(score)
    start = int(played[0]["from"]) if played else drop["from"] if drop else _entry(score)
    start = None if start is None else _fit(view, start, n)
    if start is None:
        return []
    cut = Cut("the hook", start, start + n)
    hook = _recording(material, a, a + cut_bars(material.bpm))
    both = _same(ask, hook, view.bars(view.mix, cut.a, cut.b), view.rate)
    if both == [None, None]:
        return []
    trap = _same(ask, hook, hook.copy(), view.rate) == [True, True] and _same(ask, hook, _decoy(material.rate, len(hook)), view.rate) == [False, False]
    # the score playing the tune there is no proof that it is recognised, so it can support a yes and never overrule a no
    measured = True if played and both == [True, True] else None
    state, why = _grade(both, trap, measured)
    said = "the song is recognised" if True in both and False not in both else "the song is not recognised" if False in both else "recognition"
    return [_claim("recognised", cut, state, why + ("; the score plays the hook there" if played else ""), said)]


def _style_line(score, heard: list) -> list[Line]:
    """The open question of style, against the score's. No trap can certify a name, so a difference stays ``unsure``."""
    if not heard:
        return []
    cut, answers = next((x for x in heard if x[0].name == "drop"), heard[0])
    said = [_words((a or {}).get("style"), 40).lower() for a in answers]
    if not any(said):
        return []
    tempos = [_number((a or {}).get("bpm")) for a in answers]
    wrong = [t for t in tempos if t and not _same_tempo(t, score["bpm"])]
    wants = STYLE_WORDS.get(score.get("style", ""), (str(score.get("style", "")).replace("_", " "),))
    agree = all(any(w in s for w in wants) for s in said)
    why = (f"heard as '{said[0]}' and '{said[1]}', the score says {score.get('style')}"
           + ("; its tempo guess is wrong, so its ear for style is doubtful" if wrong else ""))
    return [_claim("style", cut, "ok" if agree and not wrong else "unsure", why, "style")]


def _same_tempo(heard: float, true: float) -> bool:
    return any(abs(heard * k - true) <= 0.04 * true for k in (0.5, 1.0, 2.0))


def hear(rendered, score: dict, material, ask: Ears | None) -> list[Line]:
    """The producer's own render: singer in front and natural, in tune, in time, one ugly place, does the drop hit, is the song
    recognised, what style it sounds like. See the module's head for when a claim counts."""
    if ask is None:
        return [Line("ears", "not measured", None, "nobody listened: no ears were given")]
    view = _Render(rendered, score)
    todo = cuts(score, rendered)
    lines: list[Line] = []
    if todo:
        probe = _answers(ask, view.bars(view.mix, todo[0].a, todo[0].b), view.rate)
        if probe != [None, None]:                      # nothing is spent on traps when the render itself cannot be heard
            traps = _trap_results(ask, material)
            heard: list = []
            for cut in todo:
                lines += _single_lines(ask, rendered, score, view, cut, traps, heard)
            lines += _hit_line(ask, material, score, view) + _recognised_line(ask, material, score, view) + _style_line(score, heard)
    if ask.off:
        lines.append(Line("ears", "not measured", None, f"{ask.off}; {ask.unasked} questions were not asked"))
    elif not lines:
        lines.append(Line("ears", "not measured", None, "the listener gave no usable answer"))
    return lines


# ------------------------------------------------------------------------------------------------------- meet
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


# ------------------------------------------------------------------------------------------------------- compare
@dataclass(frozen=True)
class Comparison:
    better: str | None           # "a", "b" or None: no answer
    text: str


def compare(a, b, question: str, ask: Ears | None, rate: int = 44100, match: bool = True) -> Comparison:
    """Which of two renders of the same bars answers ``question`` better, asked in both orders. ``a``, ``b``: arrays or
    ``Rendered``. ``match``: at one loudness (RMS); False when level is what is asked. Cuts over 20 s are cut to their start."""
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


# ------------------------------------------------------------------------------------------------------- the first trial
def _cases(songs: list) -> list[dict]:
    """Each song: three passages clean and the same three broken, and its hook recognised (itself rebuilt, and another tune)."""
    cases = []
    hooks = [original(m, _hook_bar(m), _hook_bar(m) + cut_bars(m.bpm)) for m in songs]
    for s, material in enumerate(songs):
        n, rate, can = cut_bars(material.bpm), material.rate, _fault_bars(material)
        for how, question in (("buried", "voice_in_front"), ("off_tune", "in_tune"), ("off_time", "in_time")):
            if how not in can:
                raise ValueError(f"song {s + 1} has no passage that can carry the fault {how}: take another song")
            a = can[how]
            clip, sung = original(material, a, a + n), _sung(material, a, n)
            broken = _broken(material, a, a + n, how)
            if broken is None or (broken.shape == clip.shape and np.allclose(broken, clip, atol=1e-3)):
                raise ValueError(f"song {s + 1}, bars {a} to {a + n}: the fault {how} could not be planted, the clip would be the clean one")
            cases.append({"id": f"s{s + 1}-bar{a}-clean-for-{how}", "broken": False, "question": None, "clip": clip, "rate": rate, "sung": sung,
                          "what": f"song {s + 1}, bars {a} to {a + n}, as recorded"})
            cases.append({"id": f"s{s + 1}-bar{a}-{how}", "broken": True, "question": question, "clip": broken, "rate": rate,
                          "what": f"song {s + 1}, bars {a} to {a + n}, {how}"})
        a = _hook_bar(material)
        kick = _decoy_kick(rate, len(hooks[s]), material.bpm)
        tune = [p for p in _mix_parts(material) if p not in ("drums", "bass")]
        rough = original(material, a, a + n, tuple(tune))[:len(kick)]
        other = hooks[(s + 1) % len(songs)] if len(songs) > 1 else _decoy(rate, len(hooks[s]))
        cases.append({"id": f"s{s + 1}-same", "broken": False, "question": "recognised", "clip": rough + kick[:len(rough)], "beside": hooks[s], "rate": rate,
                      "what": f"song {s + 1}: its hook with our own kick and without its drums and bass"})
        cases.append({"id": f"s{s + 1}-other", "broken": True, "question": "recognised", "clip": other, "beside": hooks[s], "rate": rate,
                      "what": f"song {s + 1} beside {'another song' if len(songs) > 1 else 'a made tune'}"})
    return cases


def _decoy_kick(rate: int, frames: int, bpm: float) -> np.ndarray:
    out, n = np.zeros(frames, np.float32), int(0.1 * rate)
    t = np.arange(n) / rate
    hit = (0.35 * np.exp(-35 * t) * np.sin(2 * np.pi * 55 * t)).astype(np.float32)
    for at in np.arange(0, frames - n, 60.0 / bpm * rate).astype(int):
        out[at:at + n] = hit
    return out


def _write(path: Path, x: np.ndarray, rate: int) -> None:
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes(np.rint(np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


def trial(songs: list, out: str | Path, ask: Ears, dry_run: bool = False) -> dict:
    """What can he be trusted with: clips whose truth is known, half of them broken on purpose, each asked twice. The pass mark
    is fixed here, before the first run: a question is ``trusted`` when every broken case is caught both times and no clean one is
    called bad both times; ``a lead only`` with half of them caught and at most one false alarm; else ``not to be used``."""
    out = Path(out)
    if any((p / ".git").exists() for p in (out.resolve(), *out.resolve().parents)):
        raise ValueError("the clips are song audio: keep them outside any Git repository")
    cases = _cases(songs)
    (out / "clips").mkdir(parents=True, exist_ok=True)
    seconds, worst = [], 0.0
    for c in cases:
        clip = _joined(c["beside"], c["clip"], c["rate"]) if "beside" in c else c["clip"]
        _write(out / "clips" / f"{c['id']}.wav", clip, c["rate"])
        seconds.append(len(clip) / c["rate"])
        worst += 2 * ask.listener.worst_cost_usd(seconds[-1], _single(0)[0])
    plan = {"cases": [{k: c[k] for k in ("id", "broken", "question", "what")} for c in cases], "requests": 2 * len(cases),
            "audio_seconds": round(2 * sum(seconds), 1), "worst_usd": round(worst, 4)}
    if dry_run:
        return plan
    rows = []
    for c in cases:
        if "beside" in c:
            said = {"recognised": _same(ask, c["beside"], c["clip"], c["rate"])}
        else:
            answers = _answers(ask, c["clip"], c["rate"])
            said = {q: _verdicts(answers, q) for q in ("voice_in_front", "in_tune", "in_time", "natural", "problem")}
        rows.append({"id": c["id"], "broken": c["broken"], "question": c["question"], "sung": c.get("sung"), "said": said})
    questions = {}
    for q in ("voice_in_front", "in_tune", "in_time", "recognised"):
        broken = [r["said"][q] for r in rows if r["broken"] and r["question"] == q]
        # where nobody sings, a question about the singer has no true answer
        clean = [r["said"][q] for r in rows if not r["broken"] and q in r["said"] and not (q == "voice_in_front" and r["sung"] is not True)]
        caught, false = sum(v == [False, False] for v in broken), sum(v == [False, False] for v in clean)
        unanswered = sum(None in v for v in broken + clean)
        verdict = ("not judged" if unanswered else "trusted" if caught == len(broken) and not false else
                   "a lead only" if caught * 2 >= len(broken) and false <= 1 else "not to be used")
        questions[q] = {"caught": caught, "broken": len(broken), "false_alarms": false, "clean": len(clean), "unanswered": unanswered, "verdict": verdict}
    result = {**plan, "rows": rows, "questions": questions, "usd": round(ask.usd, 5), "stopped": ask.off, "account": ask.account()}
    (out / "result.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    return result


class _Folder:
    """A booth song folder (``booth.deck``) read as material, for the trial."""
    rate = 44100
    parts = STEMS
    tunes: dict = {}

    def __init__(self, folder: str | Path):
        from ..booth import song as deck_song

        self.song = deck_song.load(folder)
        self.bpm, self.bars = self.song.bpm, self.song.bars
        record = Path(folder) / "structure.json"
        found = json.loads(record.read_text(encoding="utf-8"))["sections"] if record.is_file() else []
        self.sections = [{"kind": s["label"], "from": s["start_bar"] + 1, "to": s["end_bar"] + 1} for s in found]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m djai.lean.producer.hearing")
    ap.add_argument("what", choices=("trial",))
    ap.add_argument("songs", nargs="+", help="booth song folders (python -m djai.lean.booth.deck)")
    ap.add_argument("--out", required=True, help="folder outside the repository for clips, answers and the spending record")
    ap.add_argument("--cap-usd", type=float, default=0.0, help="most this may cost; 0 sends nothing")
    ap.add_argument("--dry-run", action="store_true", help="build the clips and the price; send nothing")
    args = ap.parse_args(argv)
    ask = from_environment(args.out, args.cap_usd)
    result = trial([_Folder(f) for f in args.songs], args.out, ask, dry_run=args.dry_run)
    for c in result["cases"]:
        print(f"{c['id']:24s} {'BROKEN' if c['broken'] else 'clean '} {c['what']}")
    print(f"{len(result['cases'])} cases, {result['requests']} requests, {result['audio_seconds']} s of audio, worst US${result['worst_usd']}")
    for name, q in result.get("questions", {}).items():
        print(f"{name:16s} caught {q['caught']}/{q['broken']}, false alarms {q['false_alarms']}/{q['clean']}: {q['verdict']}")
    if not args.dry_run:
        print(result["account"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
