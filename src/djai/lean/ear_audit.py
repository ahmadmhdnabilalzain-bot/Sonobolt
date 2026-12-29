"""Ear audit: a listening model hears an intro file, code checks each claim, and both are drawn for an engineer.

``audit`` = ``listen`` (ONE open listen; ``measure`` confirms or rejects every claim code can judge, on the grid, at its
exact place; a second listen only for claims code cannot measure, ``MAX_CALLS`` requests at most) -> ``screen`` (code
also sweeps the intro for what it can measure, heard or not) -> ``report`` (JSON, markdown, one overview PNG and one
zoom PNG per finding).

``verify`` is the production verifying stage (DJAI-466/472): it listens to EVERY finished file, customers' files
included, and never raises; a failed or skipped listen is ``not_heard``, never a pass. ``sending_allowed`` is the single
switch: on in development, off when ``DJAI_PRODUCTION=1`` unless ``DJAI_EAR_AUDIT=1``. What is sent: mono clips of the
intro plus about 12 s of song and at most one short clip around a suspected place, the tempo and bar times. No file
name, title, artist, order or customer data goes into the request or the log. The deciding step of a build (``decide.py``,
off unless asked) sends the same kind of clip, two of them side by side, and a question in words with pool entries. The key comes from the proxy or
``DJAI_GEMINI_API_KEY`` and is never logged or written.

Limits: the model hears mono, and its bar times drift by up to 10 %, so a model time is only a hint and every place in
the report comes from code. THE EAR IS WEAK. Measured with the default model and this open question on faults injected
into reference clips, first listen only, few clips (21 Dec 2026; right name / anything there): doubled kick 3/5 / 3/5,
leftover vocal 1/4 / 4/4, clashing notes 0/3 / 1/3, watery separation 0/3 / 0/3; no claim on 4 untouched clips. One
narrow question per call heard 0 of 9 faults, and playing the song's own groove first 0 of 5 (both often answered in
broken JSON), so the open question stays. The confirming listen was not measured with this model; it can only lower
these rates, and a claim not repeated under the same family is only "possible". So ``heard_ok`` means little on its own:
the code checks carry the verdict for what they can measure. Watery separation is in practice covered by nothing here,
and clashing notes hardly. Without a vocal stem a vocal fault can only be heard. A shifted beat is measured only in an
intro that repeats like a loop. A sharp click under 0.2 of full scale, or smeared over more than 5 samples, is not
counted. Heuristic limits are not probabilities. A clip is at most 40 s: of a longer intro only the end is sent (code
checks cover all of it).
"""

from __future__ import annotations

import base64
import hashlib
import io
import json
import logging
import os
import re
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import requests
import soundfile as sf
import soxr
from scipy.ndimage import uniform_filter1d
from scipy.signal import butter, sosfiltfilt, spectrogram

from . import SAMPLE_RATE, audio_io
from .stem_clean import NFFT, residue_db

ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
KEY_ENV = "DJAI_GEMINI_API_KEY"
SWITCH_ENV = "DJAI_EAR_AUDIT"  # "1" on, "0" off, unset: on in development, off in production
PRODUCTION_ENV = "DJAI_PRODUCTION"  # "1": a live deployment, where sending audio needs DJAI_EAR_AUDIT=1
LOG = logging.getLogger(__name__)
# Default ear, chosen on reference clips with injected faults, open question (21 Dec 2026): neon flagged a doubled kick,
# which code cannot measure, in 3 of 5 clips and helium in 0 of 4, with no claim on untouched clips (4 neon, 2 helium).
# It costs about 3x as much.
MODEL = "gemini-4-neon"
# USD per million tokens (input, output with thinking), public price page, 21 Dec 2026. The page lists "gemini-helium"; the
# same price is ASSUMED for "gemini-4-helium". "gemini-4-carbon": sources in ``listen_api/google.py``. Unknown models get no cost.
PRICES = {"gemini-4-helium": (1.5, 7.5), "gemini-4-neon": (3.0, 15.0), "gemini-4-carbon": (4.0, 20.0)}
EAR_RATE = 24000  # mono rate sent to the model
TAIL_S, MAX_CLIP_S = 12.0, 40.0  # song heard after the switch; longest clip ever sent
MAX_CALLS = 2  # requests per file, retries included: the open listen, then one to confirm what code cannot measure
TIMEOUT_S, WAIT_S = 150, 4.0  # one request (neon took up to 150 s); the wait before retrying a 429, 5xx, timeout or bad JSON
DEADLINE_S = MAX_CALLS * TIMEOUT_S  # no confirming listen starts after this
BEAT0_S = 0.01  # our files put beat 1 here
# Limits: a number past one means "measured", not "proven audible".
OFFBEAT_MS = 20.0  # a beat away from where the same beat of the other bars lands
PRE_MS, POST_MS, SHIFT_MS = 90, 180, 70  # beat window for the attack shape, and the largest shift looked for
LIKE, REPEATS = 0.75, 0.85  # likeness to trust a shift; median likeness of an intro that is a loop
GAP_DB, GAP_MS = 20.0, 40.0  # hole against the same spot in the other bars, and its least length
GAP_FLOOR_DB = 25.0  # a hole is also this far under the intro's usual level (softer dips are arrangement)
CLICK_RATIO = 14.0  # one-sample spike against the roughness around it
CLICK_JUMP, CLICK_WIDE = 0.2, 5  # and at least this big, on this few samples: drum hits are wider or smaller
QUIET_DB, LOUD_DB = (
    -3.5,
    1.0,
)  # intro against the song (references: 0.6 to 3.8 dB under)
BASS_DB = -4.0  # intro bass against the song's
MUFFLED_DB = -6.0  # share of energy above 6 kHz, intro against the song
VOCAL_DB = -20.0  # vocal against the file (acceptance rule 5): what is left of it, or its stem at a cut word
LEAK_S, LEAK_STEP_S = 1.2, 0.4  # window and step in which a leftover voice is measured in the finished audio
RISER_DB = 6.0  # top-end rise over the intro's usual level
SILENT_DB = -90.0  # mean level under this is no sound at all
JUMP_DB = 6.0  # last intro bar to first song bar (references reach 6.4)
BASS_HZ, AIR_HZ, RISER_HZ = 150.0, 6000.0, 2000.0

FAULTS = {  # type: (family for "heard again", what it means, likely cause, fix)
    "off_beat": (
        "timing",
        "a drum hit lands early or late against the beat",
        "a loop cut not on the grid, or the tempo moves",
        "re-cut the loop on bar lines at one exact tempo",
    ),
    "double_kick": (
        "timing",
        "two kicks close together (flam)",
        "an added beat over the song's own kick, offset in time",
        "align the layers or mute one kick",
    ),
    "loop_seam": (
        "gap",
        "an audible join where the loop repeats",
        "loop boundary not zero-faded or not on the bar",
        "move the cut to the attack and crossfade a few ms",
    ),
    "click": (
        "click",
        "a click or tick",
        "a hard cut in the waveform",
        "crossfade or declick at that sample",
    ),
    "dropout": (
        "gap",
        "the beat drops out or there is a hole",
        "a short loop slice, or silence left at a join",
        "fill the hole from the same spot of another bar",
    ),
    "weak_bass": (
        "bass",
        "the bass is thin or missing",
        "bass stem left out or filtered",
        "bring the bass stem back to the song's level",
    ),
    "intro_quiet": (
        "level",
        "the intro is much quieter than the song",
        "gain not matched",
        "raise the intro to within 0 to 3 dB under the song",
    ),
    "intro_loud": (
        "level",
        "the intro is louder than the song",
        "gain not matched",
        "lower the intro",
    ),
    "muffled": (
        "tone",
        "the intro sounds dull or muffled",
        "top end lost in stem separation or filtering",
        "use the original mix where possible, or restore the top end",
    ),
    "watery": (
        "tone",
        "watery, phasey, metallic stem-separation artefact",
        "stem separation or time stretch",
        "choose a cleaner loop window or blend in the original mix",
    ),
    "leftover_vocal": (
        "vocal",
        "bits of the lead vocal left in the intro",
        "vocal bleed into the instrumental stems",
        "pick a window without singing, or mute the bleed",
    ),
    "clash": (
        "clash",
        "notes that clash or sound out of key",
        "layers in different keys or a bad loop join",
        "remove the clashing layer",
    ),
    "riser_loud": (
        "riser",
        "the riser or effect is too loud",
        "effect gain too high",
        "lower the effect",
    ),
    "riser_late": (
        "riser",
        "the riser comes late or runs into the song",
        "effect not ending on the switch",
        "end the riser exactly on the switch",
    ),
    "riser_unresolved": (
        "riser",
        "the riser stops early or does not resolve into the song",
        "effect cut before the switch",
        "extend the riser to the switch",
    ),
    "abrupt_switch": (
        "switch",
        "the change from intro to song is abrupt",
        "level or arrangement jumps at the switch",
        "match level and prepare the switch in the last bar",
    ),
    "vocal_cut": (
        "vocal_cut",
        "a sung word is cut off",
        "cut point inside a word",
        "move the cut before or after the word",
    ),
    "other": ("other", "another fault", "unknown", "listen at that place"),
}
FAMILY = {name: spec[0] for name, spec in FAULTS.items()}
GLOBAL = {
    "intro_quiet",
    "intro_loud",
    "weak_bass",
    "muffled",
}  # about the whole intro, not one spot
SCREEN = ("off_beat", "dropout", "click", "intro_quiet", "intro_loud", "weak_bass", "muffled")
# What the sweep alone may fail a file for. The rest is noted: on 32 files the owner judged, the sweep's own findings
# failed 4 of 8 he rejected and 10 of 24 he accepted, and ``file_check`` already measures clicks, level and bass (DJAI-510).
SCREEN_FAILS = ("leftover_vocal",)

# What the builder can do about a fault: try_next_window, straight_shape, add_beat, clean_vocal, level_up, level_down,
# retime, none.
ACTIONS = {"off_beat": "retime", "double_kick": "retime", "loop_seam": "try_next_window", "click": "try_next_window",
           "dropout": "add_beat", "weak_bass": "level_up", "intro_quiet": "level_up", "intro_loud": "level_down",
           "muffled": "try_next_window", "watery": "try_next_window", "leftover_vocal": "clean_vocal",
           "clash": "try_next_window", "riser_loud": "level_down", "riser_late": "straight_shape",
           "riser_unresolved": "straight_shape", "abrupt_switch": "straight_shape", "vocal_cut": "clean_vocal",
           "other": "none"}

PROMPT = """You check a DJ intro edit before a working DJ plays it in a club. Listen to the whole clip.
Tempo {bpm:g} BPM, 4 beats per bar. {times}
Report only faults you can really HEAR, or an empty list. A riser, a short
deliberate stop before the song, vocal chops used as a teaser and the arrangement changing when the song
starts are NOT faults.
Fault types: {types}
Answer with JSON only:
{{"heard":"one sentence: what plays","findings":[{{"type":"one of the types","bar":1,"beat":1.0,"what":"what you hear",
"sure":0.0,"severity":1,"cause":"likely cause","fix":"suggested fix"}}]}}
sure is 0 to 1. severity: 1 slight, 2 a DJ would notice, 3 unusable."""


class EarUnavailable(RuntimeError):
    """The file was not heard. The message is a plain reason with no request data; ``usage`` is what was already spent."""

    def __init__(self, reason: str, usage: dict | None = None):
        super().__init__(reason)
        self.usage = usage or {}


@dataclass(frozen=True)
class Geometry:
    """Where the bars are. Bars are 1-based from the intro's beat 1; the song starts on bar ``intro_bars + 1``."""

    bpm: float
    intro_bars: int
    beat0_s: float = BEAT0_S

    @property
    def beat_s(self) -> float:
        return 60.0 / self.bpm

    @property
    def bar_s(self) -> float:
        return 4 * self.beat_s

    @property
    def switch_s(self) -> float:
        return self.at(self.intro_bars + 1)

    def at(self, bar: float, beat: float = 1.0) -> float:
        return self.beat0_s + (bar - 1) * self.bar_s + (beat - 1) * self.beat_s

    def bar_beat(self, t: float) -> tuple[int, float]:
        beats = round((t - self.beat0_s) / self.beat_s, 2)
        return int(beats // 4) + 1, round(beats % 4 + 1, 2)



# ---------------------------------------------------------------- the ear


def wav_bytes(mono: np.ndarray, rate: int, start_s: float, end_s: float) -> bytes:
    piece = mono[max(0, int(start_s * rate)) : int(end_s * rate)]
    out = io.BytesIO()
    sf.write(
        out,
        np.clip(soxr.resample(piece, rate, EAR_RATE), -1, 1),
        EAR_RATE,
        format="WAV",
        subtype="PCM_16",
    )
    return out.getvalue()


def sending_allowed() -> tuple[bool, str]:
    """The one switch for audio leaving the machine: (allowed, plain reason). Anything unrecognised, empty
    included, counts as off.

    Off by default in production because the published Privacy Policy still says audio stays in the UAE; the deployer sets
    ``DJAI_EAR_AUDIT=1`` once the policy names the receiver.
    """
    value = os.environ.get(SWITCH_ENV)
    value = None if value is None else value.strip()
    if value == "1":
        return True, f"switched on ({SWITCH_ENV}=1)"
    if value == "0":
        return False, f"listening is switched off ({SWITCH_ENV}=0)"
    if value is not None:
        return False, f"listening is switched off: {SWITCH_ENV} is neither 0 nor 1"
    if os.environ.get(PRODUCTION_ENV, "").strip() not in ("", "0"):
        return False, f"listening is switched off in production until {SWITCH_ENV}=1 (privacy policy not updated yet)"
    return True, "on by default in development"


def _answer(data: dict) -> dict:
    text = data["choices"][0]["message"]["content"]
    answer = json.loads(re.search(r"\{.*\}", text, re.S).group(0))
    items = answer["findings"]
    if not isinstance(items, list) or not all(isinstance(i, dict) and "type" in i for i in items):
        raise ValueError("findings is not a list of typed items")
    if not items and not str(answer.get("heard") or "").strip():
        raise ValueError("no fault and no word on what plays: nothing shows that it listened")
    return answer


def ask_gemini(model: str, wav: bytes | list[bytes] | None, prompt: str, tries: int = MAX_CALLS, wait_s: float = WAIT_S,
               read=_answer, timeout_s: float = TIMEOUT_S) -> tuple[dict, dict]:
    """One listen in at most ``tries`` requests: (JSON answer as ``read`` parses it, usage). ``wav`` is one clip, several in
    the order the prompt names them, or None for a question in words only (the switch still applies). ``usage`` counts the requests (``attempts``)
    and the tokens of every answer received, a broken one too. Raises ``EarUnavailable`` without echoing the request.

    The only function here that opens a connection, so ``sending_allowed`` is enforced here and no caller can bypass it.
    """
    allowed, reason = sending_allowed()
    if not allowed:
        raise EarUnavailable(reason)
    if not any(os.environ.get(name) for name in (KEY_ENV, "HTTPS_PROXY", "https_proxy")):
        raise EarUnavailable("no API key and no proxy are configured")
    key = os.environ.get(KEY_ENV)
    headers = {"Authorization": f"Bearer {key}"} if key else {}
    clips = [] if wav is None else [wav] if isinstance(wav, bytes) else wav
    audio = [{"type": "input_audio", "input_audio": {"data": base64.b64encode(c).decode(), "format": "wav"}} for c in clips]
    body = {"model": model, "messages": [{"role": "user", "content": [{"type": "text", "text": prompt}, *audio]}]}
    used = {"attempts": 0, "prompt_tokens": 0, "total_tokens": 0}
    reason = "no answer"
    for attempt in range(tries):
        pause = wait_s * 2 ** attempt
        used["attempts"] += 1
        try:
            # no redirects: a 307 or 308 would send the audio on to whatever host the answer names
            response = requests.post(ENDPOINT, json=body, headers=headers, timeout=timeout_s, allow_redirects=False)
            code = response.status_code
            if code == 200:
                data = response.json()
                for name in ("prompt_tokens", "total_tokens"):
                    used[name] += int((data.get("usage") or {}).get(name) or 0)
                return read(data), used
            reason = {401: "access refused (HTTP 401)", 402: "the account has no credit (HTTP 402)",
                      403: "access refused (HTTP 403)", 429: "rate limit (HTTP 429)"}.get(code, f"HTTP {code}")
            if code != 429 and code < 500:
                break
            after = str(getattr(response, "headers", {}).get("Retry-After", ""))
            pause = max(pause, min(float(after), 60.0)) if after.isdigit() else pause
        except requests.Timeout:
            reason = "the request timed out"
        except requests.RequestException as exc:
            reason = f"connection failed ({type(exc).__name__})"
        except (ValueError, KeyError, IndexError, AttributeError, TypeError):
            reason = "the answer was not the JSON asked for"
        LOG.warning("ear call failed (attempt %d of %d): %s", attempt + 1, tries, reason)
        if attempt + 1 < tries:
            time.sleep(pause)
    raise EarUnavailable(reason, used)


def clip_span(geo: Geometry, duration_s: float) -> tuple[float, float]:
    """The one open listen: intro plus ``TAIL_S`` of song, ``MAX_CLIP_S`` at most (of a longer intro, the end)."""
    end = min(duration_s, geo.switch_s + TAIL_S)
    return max(0.0, end - MAX_CLIP_S), end


def prompt_for(geo: Geometry, start_s: float, end_s: float) -> str:
    """The request text, with bar times measured from the start of the clip that goes with it."""
    lines = [
        f"bar {n} at {geo.at(n) - start_s:.2f} s"
        for n in range(1, int((end_s - geo.beat0_s) / geo.bar_s) + 2)
        if start_s - 0.05 <= geo.at(n) < end_s
    ]
    times = f"Bar times in this clip: {'; '.join(lines)}. Use these bar numbers."
    if start_s <= geo.switch_s < end_s:
        times += f" The added intro ends and the original song starts at bar {geo.intro_bars + 1}."
    types = "; ".join(f"{name} = {spec[1]}" for name, spec in FAULTS.items())
    return PROMPT.format(bpm=geo.bpm, times=times, types=types)


def _number(value, low: float, high: float) -> float:
    """``value`` clamped; ``low`` when it is no number, because a fault with a garbled place is still a claimed fault."""
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return float(low)
    return float(low) if np.isnan(number) else float(min(max(number, low), high))


def parse_findings(answer: dict, geo: Geometry) -> list[dict]:
    """The model's list made safe: known type, numbers clamped. No claim is dropped: an empty list reads as a pass."""
    out = []
    for item in answer["findings"]:
        kind = item["type"] if isinstance(item["type"], str) and item["type"] in FAULTS else "other"
        out.append(
            {
                "type": kind,
                "bar": int(_number(item.get("bar"), 1, geo.intro_bars + 8)),
                "beat": _number(item.get("beat"), 1, 4.99),
                "what": str(item.get("what", ""))[:300],
                "sure": _number(item.get("sure"), 0, 1),
                "severity": int(_number(item.get("severity"), 1, 3)),
                "cause": str(item.get("cause") or FAULTS[kind][2])[:300],
                "fix": str(item.get("fix") or FAULTS[kind][3])[:300],
            }
        )
    return out


def confirm_window(finding: dict, geo: Geometry, duration_s: float) -> tuple[float, float]:
    """Two bars around a claimed place; around the switch for the switch itself or a whole-intro claim."""
    if finding["type"] in GLOBAL or finding["bar"] >= geo.intro_bars:
        start = geo.at(geo.intro_bars)
    else:
        start = geo.at(finding["bar"]) - geo.bar_s / 2
    start = max(0.0, min(start, duration_s - 2 * geo.bar_s))
    return start, min(duration_s, start + 2 * geo.bar_s)


def _unfit(mono: np.ndarray, geo: Geometry, clip: tuple[float, float]) -> str:
    """Why nobody could judge this audio, or "": an empty answer about it would read as a pass."""
    if not np.isfinite(mono).all():
        return "the file holds samples that are not a number"
    if not _against_song(mono, SAMPLE_RATE, geo):
        return "the file ends before one bar of the song has played after the intro"
    if _db(_power(mono, SAMPLE_RATE, *clip)) < SILENT_DB:
        return "the part to listen to is silent in mono"
    return ""


def listen(path: str | Path, bpm: float, intro_bars: int, *, beat0_s: float = BEAT0_S, model: str = MODEL,
           ask=ask_gemini, vocals: np.ndarray | None = None, deadline_s: float = DEADLINE_S) -> dict:
    """One open listen; code then judges every claim it can. A second listen is made only for claims code cannot measure,
    and never more than ``MAX_CALLS`` requests in all.

    Returns ``findings`` (measured by code, or unmeasurable and heard twice), ``rejected`` (the numbers do not show it),
    ``possible`` (unmeasurable and heard once: not a fault) and ``incomplete`` (why the confirming listen failed or was not made, or "").
    Raises ``EarUnavailable`` if sending is not allowed, the audio cannot be judged or the open listen fails.
    """
    audio = audio_io.load(path)
    mono = audio_io.to_mono(audio)
    geo, duration = Geometry(bpm, intro_bars, beat0_s), len(mono) / SAMPLE_RATE
    spent = {"calls": 0, "tokens": 0, "input_tokens": 0}
    begun = time.monotonic()

    def count(usage: dict, requests_made: int) -> None:
        spent["calls"] += int(usage.get("attempts", requests_made))
        spent["tokens"] += int(usage.get("total_tokens") or 0)
        spent["input_tokens"] += int(usage.get("prompt_tokens") or 0)

    def hear(start: float, end: float) -> dict:
        sent = (model, wav_bytes(mono, SAMPLE_RATE, start, end), prompt_for(geo, start, end))
        try:
            answer, usage = ask(*sent, tries=MAX_CALLS - spent["calls"]) if ask is ask_gemini else ask(*sent)
        except EarUnavailable as exc:
            count(exc.usage, 0)
            raise EarUnavailable(str(exc), spent) from None
        count(usage, 1)
        return answer

    clip = clip_span(geo, duration)
    unfit = _unfit(mono, geo, clip)
    if unfit:
        raise EarUnavailable(unfit, spent)
    answer = hear(*clip)
    claims = [measure(f, audio, geo, vocals=vocals) for f in parse_findings(answer, geo)]
    findings = [f for f in claims if f["status"] == "confirmed"]
    rejected = [f for f in claims if f["status"] == "not confirmed"]
    unsure = sorted((f for f in claims if f["status"] == "only audible"), key=lambda f: (-f["severity"], -f["sure"]))
    incomplete, again, window = "", [], (0.0, 0.0)
    if unsure and spent["calls"] < MAX_CALLS and time.monotonic() - begun < deadline_s:
        window = confirm_window(unsure[0], geo, duration)
        try:
            again = parse_findings(hear(*window), geo)
        except EarUnavailable as exc:
            incomplete = f"the confirming listen failed: {exc}"
    elif unsure:
        incomplete = "a claimed fault is open: the confirming listen was not made, no request or time was left"
    possible = []
    for claim in unsure:
        inside = window[0] <= geo.at(claim["ear_bar"], claim["ear_beat"]) <= window[1]
        match = [f for f in again if inside and FAMILY[f["type"]] == FAMILY[claim["type"]]]
        if match:
            findings.append({**claim, "heard_again": match[0]["what"]})
        else:
            possible.append({**claim, "status": "possible", "action": "none"})
    return {"model": model, "findings": findings, "rejected": rejected, "possible": possible, "incomplete": incomplete,
            **spent, "clip_s": [round(clip[0], 2), round(clip[1], 2)], "heard": str(answer.get("heard", ""))[:300]}


# ---------------------------------------------------------------- the code checks


def _db(x: float) -> float:
    return float(10 * np.log10(x + 1e-12))


def _band(
    mono: np.ndarray, rate: int, low: float | None = None, high: float | None = None
) -> np.ndarray:
    kind = "bandpass" if low and high else "highpass" if low else "lowpass"
    edges = [low, high] if low and high else low or high
    return sosfiltfilt(butter(4, edges, kind, fs=rate, output="sos"), mono).astype(
        np.float32
    )


def _power(x: np.ndarray, rate: int, start_s: float, end_s: float) -> float:
    piece = x[max(0, int(start_s * rate)) : max(0, int(end_s * rate))]
    return float(np.mean(np.square(piece, dtype=np.float64))) if len(piece) else 0.0


def _rises(mono: np.ndarray, rate: int, geo: Geometry) -> np.ndarray:
    """Attack shape of every intro beat: envelope rise each ms, from ``PRE_MS`` before the beat to ``POST_MS`` after."""
    x = np.abs(mono)
    ms = np.arange(len(x) * 1000 // rate) * rate // 1000           # exact: 44.1 samples/ms must not drift
    env = uniform_filter1d(x, rate // 100)[ms].astype(np.float64)   # 10 ms: one period of a rectified 50 Hz
    rise = np.maximum(env - np.concatenate((np.zeros(8), env[:-8])), 0)
    rise = np.concatenate((np.zeros(PRE_MS), rise))                                   # beat 1 sits 10 ms into the file
    out = []
    for k in range(4 * geo.intro_bars):
        a = int(round((geo.beat0_s + k * geo.beat_s) * 1000))                         # already shifted by PRE_MS
        row = rise[max(a, 0) : max(a, 0) + PRE_MS + POST_MS]
        if len(row) < PRE_MS + POST_MS:
            break
        out.append(row)
    return np.array(out)


def _shift(row: np.ndarray, usual: np.ndarray) -> tuple[int, float, float]:
    """(ms this beat sits after the usual one, likeness there, likeness unshifted); likeness is a cosine, 0 to 1."""
    core = usual[SHIFT_MS:-SHIFT_MS]
    scores = []
    for lag in range(-SHIFT_MS, SHIFT_MS + 1):
        part = row[SHIFT_MS + lag:SHIFT_MS + lag + len(core)]
        scores.append(float(part @ core / (np.linalg.norm(part) * np.linalg.norm(core) + 1e-12)))
    best = int(np.argmax(scores))
    return best - SHIFT_MS, scores[best], scores[SHIFT_MS]


def _timing(mono, rate, geo, window) -> dict | None:
    """Each beat against the median of the same beat of the bar in all intro bars, so syncopation is not a fault.

    Only for an intro that repeats (median likeness ``REPEATS``): on live, varying material the shift cannot be told.
    """
    rows = _rises(mono, rate, geo)
    if len(rows) < 12:
        return None
    period = 8 if len(rows) >= 24 else 4                # loops are often two bars long; three turns give a median
    usual = [np.median(rows[p::period], axis=0) for p in range(period)]
    shifts = {k: _shift(row, usual[k % period]) for k, row in enumerate(rows)}
    near = [k for k in shifts if window[0] <= geo.beat0_s + k * geo.beat_s < window[1]]
    if not near or np.median([best for _, best, _ in shifts.values()]) < REPEATS:
        return None
    late = [k for k in near if shifts[k][1] > LIKE and shifts[k][1] - shifts[k][2] > 0.15]
    worst = max(late or near, key=lambda k: abs(shifts[k][0]) * shifts[k][1])
    lag = shifts[worst][0]
    hit = bool(late) and abs(lag) > OFFBEAT_MS
    where = geo.beat0_s + worst * geo.beat_s + (int(usual[worst % period].argmax()) - PRE_MS + lag) / 1000
    words = f"this beat lands {abs(lag)} ms {'late' if lag > 0 else 'early'} against the same beat of the other turns"
    return {"value": lag, "unit": "ms off the other bars", "limit": OFFBEAT_MS, "hit": hit, "at_s": where,
            "text": words if hit else "every beat matches the same beat of the other bars"}


def _gap(mono, rate, geo, window) -> dict | None:
    """Deepest hole against the median of the same spot (to the nearest 5 ms) in all intro bars."""
    hop = rate // 200
    power = uniform_filter1d(np.square(mono, dtype=np.float64), 4 * hop)
    spots = int(geo.bar_s * 200)
    rows = []
    for n in range(geo.intro_bars):
        idx = ((geo.at(n + 1) + np.arange(spots) / 200) * rate).astype(int).clip(0)
        if idx[-1] >= len(power):
            break
        rows.append(power[idx])
    if len(rows) < 3:
        return None
    grid = 10 * np.log10(np.array(rows) + 1e-12)
    usual = np.median(grid, axis=0)
    floor = 10 * np.log10(np.median(rows) + 1e-12)
    deficit = np.where(
        (grid < floor - GAP_FLOOR_DB) & (usual > floor - 12), usual - grid, 0
    ).ravel()
    times = np.concatenate(
        [geo.at(n + 1) + np.arange(spots) / 200 for n in range(len(rows))]
    )
    deficit[(times < max(window[0], 0.01)) | (times >= window[1])] = 0       # nothing before the file starts
    edges = np.flatnonzero(
        np.diff(np.concatenate(([0], (deficit > GAP_DB).astype(int), [0])))
    )
    holes = [(a, b) for a, b in zip(edges[::2], edges[1::2]) if (b - a) * 5 >= GAP_MS]
    if not holes:
        return {
            "value": round(float(deficit.max()), 1),
            "unit": "dB hole",
            "limit": GAP_DB,
            "hit": False,
            "at_s": float(times[int(deficit.argmax())]),
            "text": "no hole in the searched part",
        }
    a, b = max(holes, key=lambda h: deficit[h[0] : h[1]].sum())
    depth, long_ms = float(deficit[a:b].max()), int((b - a) * 5)
    last = (
        " In the last bar: it may be a deliberate stop."
        if times[a] >= geo.at(geo.intro_bars)
        else ""
    )
    return {
        "value": round(depth, 1),
        "unit": "dB hole",
        "limit": GAP_DB,
        "hit": True,
        "at_s": float(times[a]),
        "end_s": float(times[b - 1]) + 0.005,
        "text": f"{long_ms} ms hole, {depth:.0f} dB under the same spot elsewhere.{last}",
    }


def _click(mono, rate, geo, window) -> dict | None:
    """Largest isolated spike of the second difference against its own +-10 ms."""
    a, b = max(0, int(window[0] * rate)), min(len(mono), int(window[1] * rate))
    d = np.abs(np.diff(mono[a:b].astype(np.float64), 2))
    if len(d) < rate // 10:
        return None
    wide, core = 20 * rate // 1000 + 1, rate // 1000 + 1
    total = uniform_filter1d(d * d, wide) * wide
    centre = uniform_filter1d(d * d, core) * core
    around = np.sqrt(np.maximum(total - centre, 0) / (wide - core))
    ratio = np.where(d > 0.05, d / (around + 0.004), 0)
    i, hit, reach = int(ratio.argmax()), False, rate // 1000
    sharp = np.flatnonzero((ratio > CLICK_RATIO) & (d > CLICK_JUMP))
    for j in sharp[np.argsort(ratio[sharp])[::-1]][:200]:
        if np.count_nonzero(d[max(0, j - reach) : j + reach + 1] > 0.4 * d[j]) <= CLICK_WIDE:
            i, hit = int(j), True
            break
    words = "a click: " if hit else "no click; "
    return {
        "value": round(float(ratio[i]), 1),
        "unit": "times its surroundings",
        "limit": CLICK_RATIO,
        "hit": hit,
        "at_s": (a + i + 1) / rate,
        "text": f"{words}sharpest spike is {ratio[i]:.0f}x the waveform around it (jump {d[i]:.2f} of full scale)",
    }


def _against_song(mono, rate, geo) -> tuple[float, float] | None:
    """(intro span, song span) ends: up to 4 song bars after the switch must exist."""
    end = min(len(mono) / rate, geo.at(geo.intro_bars + 5))
    return (geo.switch_s, end) if end - geo.switch_s >= geo.bar_s else None


def _level(mono, rate, geo, kind) -> dict | None:
    song = _against_song(mono, rate, geo)
    if not song:
        return None
    x, ref = mono, mono
    if kind == "weak_bass":
        x = ref = _band(mono, rate, high=BASS_HZ)
    elif kind == "muffled":
        x, ref = _band(mono, rate, low=AIR_HZ), mono
    intro = _db(_power(x, rate, geo.beat0_s, geo.switch_s))
    after = _db(_power(x, rate, *song))
    diff = intro - after
    if kind == "muffled":
        diff -= _db(_power(ref, rate, geo.beat0_s, geo.switch_s)) - _db(
            _power(ref, rate, *song)
        )
    bars = [
        _db(_power(x, rate, geo.at(n), geo.at(n + 1))) - after
        for n in range(1, geo.intro_bars + 1)
    ]
    worst = int(np.argmin(bars)) + 1
    if kind == "intro_loud":
        limit, hit, label = LOUD_DB, diff > LOUD_DB, "intro level against the song"
    elif kind == "intro_quiet":
        limit, hit, label = QUIET_DB, diff < QUIET_DB, "intro level against the song"
    elif kind == "muffled":
        limit, hit, label = (
            MUFFLED_DB,
            diff < MUFFLED_DB,
            "share of top end (over 6 kHz), intro against song",
        )
    else:
        early = bars[: max(1, geo.intro_bars - 2)]
        hole = min(early) - float(np.median(early))
        limit, label = BASS_DB, "bass (under 150 Hz), intro against song"
        hit = diff < BASS_DB or hole < -9
        if hit and diff >= BASS_DB:
            worst = int(np.argmin(early)) + 1
            diff = bars[worst - 1]
    return {
        "value": round(diff, 1),
        "unit": "dB",
        "limit": limit,
        "hit": bool(hit),
        "at_s": geo.at(1 if kind.startswith("intro") else worst),
        "text": f"{label}: {diff:+.1f} dB (limit {limit:+.1f}); weakest bar {worst}",
    }


def _riser(mono, rate, geo, kind) -> dict | None:
    """Top-end level beat by beat: how far it rises, and where it peaks against the switch."""
    top = _band(mono, rate, low=RISER_HZ)
    beats = 4 * geo.intro_bars
    levels = np.array(
        [
            _db(
                _power(
                    top,
                    rate,
                    geo.beat0_s + k * geo.beat_s,
                    geo.beat0_s + (k + 1) * geo.beat_s,
                )
            )
            for k in range(beats + 4)
            if geo.beat0_s + (k + 1) * geo.beat_s <= len(mono) / rate
        ]
    )
    if len(levels) < beats or beats < 12:
        return None
    usual = float(np.median(levels[: beats - 8]))
    last = levels[beats - 8 : beats + 4]
    peak = int(last.argmax())
    rise, early = (
        float(last[peak] - usual),
        8 - peak - 1,
    )  # beats between the peak beat and the switch
    after = float(levels[beats - 1] - last[peak])
    hit = {
        "riser_loud": rise > RISER_DB + 4,
        "riser_late": rise > RISER_DB and peak >= 9,
        "riser_unresolved": rise > RISER_DB and early >= 1 and after < -RISER_DB,
    }[kind]
    at = geo.beat0_s + (beats - 8 + peak + 1) * geo.beat_s
    where = (
        f"{early} beat(s) before the switch"
        if early >= 0
        else f"{-early} beat(s) after the switch"
    )
    return {
        "value": round(rise, 1),
        "unit": "dB top-end rise",
        "limit": RISER_DB,
        "hit": bool(hit),
        "at_s": at,
        "text": f"top end rises {rise:.0f} dB and peaks {where}; last intro beat is {after:+.0f} dB from that peak",
    }


def _jump(mono, rate, geo) -> dict | None:
    if not _against_song(mono, rate, geo):
        return None
    jump = _db(_power(mono, rate, geo.switch_s, geo.switch_s + geo.bar_s)) - _db(
        _power(mono, rate, geo.switch_s - geo.bar_s, geo.switch_s)
    )
    return {
        "value": round(jump, 1),
        "unit": "dB step at the switch",
        "limit": JUMP_DB,
        "hit": abs(jump) > JUMP_DB,
        "at_s": geo.switch_s,
        "text": f"level steps {jump:+.1f} dB from the last intro bar to the first song bar",
    }


def _vocal(mono, vocals, rate, geo, kind, window) -> dict | None:
    if vocals is None:
        return None
    if kind == "leftover_vocal":
        return _leftover(mono, vocals, rate, max(window[0], geo.beat0_s), min(window[1], geo.switch_s))
    start, end = geo.switch_s - 0.1, geo.switch_s
    starts = np.arange(start, max(start + 1e-3, end - 0.099), 0.1)
    levels = []
    for t in starts:
        sung = _db(_power(vocals, rate, t, t + 0.1))
        # digital silence against digital silence is 0 dB, not a vocal
        levels.append(sung - _db(_power(mono, rate, t, t + 0.1)) if sung > -119 else -120.0)
    i = int(np.argmax(levels))
    return {
        "value": round(levels[i], 1),
        "unit": "dB vocal stem against the mix",
        "limit": VOCAL_DB,
        "hit": levels[i] > VOCAL_DB,
        "at_s": float(starts[i]),
        "text": f"vocal stem {levels[i]:+.0f} dB against the mix",
    }


def _leftover(mono, vocals, rate, start, end) -> dict:
    """The most voice the finished audio itself holds between ``start`` and ``end``: what the vocal stem explains of it
    (``stem_clean.residue_db``), so a voice taken out of the intro is not reported however loud its stem is. A long
    unchanging note reads as chance, and a voice the separator left out of the stem cannot be seen."""
    size = min(len(mono), len(vocals))
    last = max(start, end - LEAK_S)
    levels = []
    for t in (*np.arange(start, last, LEAK_STEP_S), last):
        a, b = max(0, int(t * rate)), min(size, int(min(t + LEAK_S, end) * rate))
        found = residue_db(mono[a:b, None], vocals[a:b, None], rate) if b - a >= NFFT else -60.0
        levels.append((found, float(t)))
    value, at = max(levels, key=lambda v: (v[0], -v[1]))
    return {"value": round(value, 1), "unit": "dB of voice heard in the intro's audio", "limit": VOCAL_DB,
            "hit": value > VOCAL_DB, "at_s": at, "text": f"leftover voice {value:+.0f} dB against the intro's audio"}


def check(
    kind: str,
    mono: np.ndarray,
    geo: Geometry,
    window: tuple[float, float],
    rate: int = SAMPLE_RATE,
    vocals: np.ndarray | None = None,
) -> dict | None:
    """The code test for one fault type inside ``window`` (seconds); ``None`` when code cannot judge it."""
    if kind == "off_beat":
        return _timing(mono, rate, geo, window)
    if kind in ("dropout", "loop_seam"):
        hole = _gap(mono, rate, geo, window)
        if kind == "loop_seam" and not (hole and hole["hit"]):
            spike = _click(mono, rate, geo, window)
            if spike and spike["hit"]:
                return spike
        return hole
    if kind == "click":
        return _click(mono, rate, geo, window)
    if kind in GLOBAL:
        return _level(mono, rate, geo, kind)
    if kind.startswith("riser"):
        return _riser(mono, rate, geo, kind)
    if kind == "abrupt_switch":
        return _jump(mono, rate, geo)
    if kind in ("leftover_vocal", "vocal_cut"):
        return _vocal(mono, vocals, rate, geo, kind, window)
    return None


def measure(
    finding: dict,
    audio: np.ndarray,
    geo: Geometry,
    rate: int = SAMPLE_RATE,
    vocals: np.ndarray | None = None,
) -> dict:
    """The finding with ``status`` (confirmed / not confirmed / only audible), the numbers and the place found by code.

    The model's place is searched first (+-2 bars); if nothing is there, or that place is in the song, the whole intro is
    searched and a hit says so.
    """
    mono = audio_io.to_mono(audio)
    vocals = None if vocals is None else audio_io.to_mono(vocals)
    claimed = geo.at(finding["bar"], finding["beat"])
    whole = (geo.beat0_s - 0.02, geo.switch_s + geo.bar_s / 4)
    near = (
        max(whole[0], claimed - 2 * geo.bar_s),
        min(whole[1], claimed + 2 * geo.bar_s),
    )
    result = check(
        finding["type"], mono, geo, near if geo.switch_s - near[0] >= geo.beat_s else whole, rate, vocals
    )
    moved = False
    if not (result and result["hit"]):
        wider = check(finding["type"], mono, geo, whole, rate, vocals)
        if wider and wider["hit"]:
            result, moved = wider, True
    out = {
        **finding,
        "ear_bar": finding["bar"],
        "ear_beat": finding["beat"],
        "at_s": claimed,
    }
    if result is None:
        return {
            **out,
            "status": "only audible",
            "numbers": "code cannot measure this fault; listen at the place",
        }
    out["numbers"] = result["text"]
    out.update({k: result[k] for k in ("value", "unit", "limit")})
    if not result["hit"]:
        return {**out, "status": "not confirmed"}
    out.update(
        {
            "status": "confirmed",
            "at_s": round(result["at_s"], 3),
            "end_s": result.get("end_s"),
        }
    )
    out["bar"], out["beat"] = geo.bar_beat(result["at_s"])
    if moved:
        out[
            "numbers"
        ] += f" (the ear placed it at bar {finding['bar']}, code found it here)"
    return out


def screen(
    audio: np.ndarray,
    geo: Geometry,
    rate: int = SAMPLE_RATE,
    vocals: np.ndarray | None = None,
) -> list[dict]:
    """What code finds in the whole intro without being told: the ear is deaf to clicks, level steps and small shifts."""
    mono = audio_io.to_mono(audio)
    kinds = SCREEN + (("leftover_vocal",) if vocals is not None else ())
    out = []
    for kind in kinds:
        # a stop in the last bar is how many good intros hand over; it counts only if the ear reports it
        end = geo.at(geo.intro_bars) if kind == "dropout" else geo.switch_s - 0.01
        window = (geo.beat0_s - 0.02, end)
        result = check(
            kind,
            mono,
            geo,
            window,
            rate,
            None if vocals is None else audio_io.to_mono(vocals),
        )
        if not (result and result["hit"]):
            continue
        bar, beat = geo.bar_beat(result["at_s"])
        out.append(
            {
                "type": kind,
                "bar": bar,
                "beat": beat,
                "at_s": round(result["at_s"], 3),
                "end_s": result.get("end_s"),
                "what": FAULTS[kind][1],
                "sure": None,
                "severity": 2,
                "cause": FAULTS[kind][2],
                "fix": FAULTS[kind][3],
                "status": "measured only",
                "numbers": result["text"],
                "value": result["value"],
                "unit": result["unit"],
                "limit": result["limit"],
            }
        )
    return out


def merge(heard: list[dict], swept: list[dict]) -> list[dict]:
    """Ear findings plus the code's own, without repeating a fault family at the same bar. Numbered by time."""
    out = list(heard)
    for extra in swept:
        same = [
            f
            for f in out
            if f["status"] != "not confirmed" and FAMILY[f["type"]] == FAMILY[extra["type"]]
            and (extra["type"] in GLOBAL or abs(f["bar"] - extra["bar"]) <= 1)
        ]
        if not same:
            out.append(extra)
    out.sort(key=lambda f: (f["at_s"], f["type"]))
    return [{**f, "n": i, "action": "none" if f["status"] == "not confirmed" else ACTIONS[f["type"]]}
            for i, f in enumerate(out, 1)]


# ---------------------------------------------------------------- pictures and report

INK, MUTED, GRID, PAPER, WAVE, SWITCH = (
    "#0b0b0b",
    "#6b6a65",
    "#d9d8d2",
    "#fcfcfb",
    "#256abf",
    "#0b0b0b",
)
MARK = {
    "confirmed": ("#d03b3b", "o", "heard and measured"),
    "only audible": ("#eb6834", "D", "heard, cannot be measured"),
    "not confirmed": ("#8a8984", "o", "heard, numbers do not show it"),
    "measured only": ("#4a3aa7", "s", "measured, ear did not report it"),
}


def _plt():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update(
        {
            "font.size": 18,
            "text.parse_math": False,  # a "$" in the model's words is a dollar sign
            "figure.facecolor": PAPER,
            "axes.facecolor": PAPER,
            "text.color": INK,
            "axes.labelcolor": MUTED,
            "xtick.color": MUTED,
            "ytick.color": MUTED,
            "axes.edgecolor": GRID,
        }
    )
    return plt


def _wave(ax, mono, rate, start, end, peak):
    a, b = int(max(start, 0) * rate), int(min(end * rate, len(mono)))
    cols = max(1, min(1400, b - a))
    size = max(1, (b - a) // cols)
    piece = mono[a : a + (b - a) // size * size].reshape(-1, size)
    t = a / rate + np.arange(len(piece)) * size / rate
    ax.fill_between(t, piece.min(axis=1), piece.max(axis=1), color=WAVE, linewidth=0.6)
    ax.set_xlim(start, end)
    ax.set_ylim(-peak * 1.05, peak * 1.05)
    ax.set_yticks([])


def _spectrum(ax, mono, rate, start, end, nfft):
    a, b = int(max(start - 0.1, 0) * rate), int(min((end + 0.1) * rate, len(mono)))
    f, t, p = spectrogram(
        mono[a:b],
        rate,
        window="hann",
        nperseg=nfft,
        noverlap=nfft * 7 // 8,
        mode="magnitude",
    )
    freqs = np.geomspace(35, 16000, 160)
    img = np.array([np.interp(freqs, f, col) for col in p.T]).T
    ax.pcolormesh(
        t + a / rate,
        freqs,
        20 * np.log10(img + 1e-7),
        cmap="magma",
        vmin=-90,
        vmax=-25,
        shading="nearest",
        rasterized=True,
    )
    ax.set_yscale("log")
    ax.set_ylim(35, 16000)
    ax.set_xlim(start, end)
    ax.set_yticks([100, 1000, 10000], ["100 Hz", "1 kHz", "10 kHz"])
    ax.tick_params(axis="y", which="minor", left=False)


def _lines(ax, geo, start, end, color):
    k = int(np.ceil((start - geo.beat0_s) / geo.beat_s - 1e-6))
    while geo.beat0_s + k * geo.beat_s <= end:
        ax.axvline(
            geo.beat0_s + k * geo.beat_s,
            color=color,
            lw=1.8 if k % 4 == 0 else 0.7,
            alpha=0.9 if k % 4 == 0 else 0.45,
        )
        k += 1
    if start <= geo.switch_s <= end:
        ax.axvline(geo.switch_s, color=SWITCH if color != "white" else "#5ee0d0", lw=4)


def _badge(ax, x, y, finding, size=34):
    color, shape, _ = MARK[finding["status"]]
    hollow = finding["status"] == "not confirmed"
    ax.plot(
        [x],
        [y],
        shape,
        ms=size,
        mfc=PAPER if hollow else color,
        mec=color,
        mew=3,
        clip_on=False,
        zorder=5,
        transform=ax.get_xaxis_transform(),
    )
    ax.text(
        x,
        y,
        str(finding["n"]),
        ha="center",
        va="center",
        color=color if hollow else "white",
        fontsize=17,
        fontweight="bold",
        clip_on=False,
        zorder=6,
        transform=ax.get_xaxis_transform(),
    )


def _row(axes, mono, rate, geo, findings, start, end, song_db, peak):
    wave, spec, level = axes
    _wave(wave, mono, rate, start, end, peak)
    _spectrum(spec, mono, rate, start, end, 2048)
    _lines(wave, geo, start, end, MUTED)
    _lines(spec, geo, start, end, "white")
    wave.set_xticks([])
    spec.set_xticks([])
    level.set_xlim(start, end)
    level.axis("off")
    first = geo.bar_beat(start + 0.01)[0]
    for bar in range(first, first + 4):
        a, b = geo.at(bar), geo.at(bar + 1)
        if a >= len(mono) / rate:
            break
        wave.text(
            a + 0.012 * (end - start),
            0.97,
            f"bar {bar}",
            va="top",
            fontsize=17,
            fontweight="bold",
            transform=wave.get_xaxis_transform(),
            bbox={"fc": PAPER, "ec": "none", "pad": 1},
        )
        rel = _db(_power(mono, rate, a, b)) - song_db
        level.add_patch(
            _plt().Rectangle(
                (a + 0.01, 0.06),
                (b - a) - 0.02,
                0.88,
                color="#cde2fb" if bar <= geo.intro_bars else "#e8e7e1",
                transform=level.get_xaxis_transform(),
            )
        )
        level.text(
            (a + b) / 2,
            0.5,
            f"{rel:+.1f} dB",
            ha="center",
            va="center",
            fontsize=17,
            transform=level.get_xaxis_transform(),
        )
    if start <= geo.switch_s < end:
        wave.text(
            geo.switch_s + 0.012 * (end - start),
            0.04,
            "SONG STARTS",
            fontsize=17,
            fontweight="bold",
            transform=wave.get_xaxis_transform(),
            bbox={"fc": PAPER, "ec": "none", "pad": 1},
        )
    used = []
    for f in (f for f in findings if start - 0.005 <= f["at_s"] < end - 0.005):
        height = 1.18 + 0.26 * sum(
            abs(f["at_s"] - t) < 0.045 * (end - start) for t in used
        )
        used.append(f["at_s"])
        for ax in (wave, spec):
            ax.axvline(f["at_s"], color=MARK[f["status"]][0], lw=2.5, ls=(0, (4, 2)))
        if f.get("end_s"):
            wave.axvspan(f["at_s"], f["end_s"], color=MARK[f["status"]][0], alpha=0.3)
        _badge(wave, f["at_s"], height, f)


def _wrap(text, width):
    import textwrap

    return textwrap.wrap(text, width) or [""]


def picture(
    out: str | Path,
    audio: np.ndarray,
    geo: Geometry,
    findings: list[dict],
    rate: int = SAMPLE_RATE,
    label: str = "intro file",
    ear_note: str = "",
) -> Path:
    """One PNG, 1080 px wide: four bars per row (waveform, spectrum, level per bar), then the numbered list."""
    plt = _plt()
    mono = audio_io.to_mono(audio)
    rows = int(np.ceil((geo.intro_bars + 4) / 4))
    song_db = _db(_power(mono, rate, geo.switch_s, geo.at(geo.intro_bars + 5)))
    peak = float(np.abs(mono[: int(geo.at(rows * 4 + 1) * rate)]).max()) or 1.0
    listed = []
    for f in findings:
        head = f"{f['n']}.  bar {f['bar']} beat {f['beat']:g}   {f['type'].replace('_', ' ')}  ({MARK[f['status']][2]})"
        listed.append((f, head, _wrap(f["numbers"], 82)))
    height = (
        250
        + 520 * rows
        + 80
        + sum(48 + 34 * len(body) for _, _, body in listed)
        + (90 if not listed else 30)
    )
    fig = plt.figure(figsize=(10.8, height / 100), dpi=100)

    def box(top, size, left=110, width=940):
        return fig.add_axes(
            [left / 1080, 1 - (top + size) / height, width / 1080, size / height]
        )

    def text(y, value, size=18, x=40, **kw):
        fig.text(x / 1080, 1 - y / height, value, fontsize=size, va="top", **kw)

    text(26, f"Ear audit: {label}", 30, fontweight="bold")
    text(
        80,
        f"{geo.bpm:g} BPM, {geo.intro_bars} intro bars, {len(findings)} finding(s)",
        20,
        color=MUTED,
    )
    text(
        116,
        ear_note
        or "Solid lines: bars. Thin lines: beats. dB under each bar: level against the song.",
        16,
        color=MUTED,
    )
    for i, (status, (color, shape, words)) in enumerate(MARK.items()):
        x, y = 56 + 520 * (i % 2), 164 + 34 * (i // 2)
        fig.add_artist(
            plt.Line2D(
                [x / 1080],
                [1 - y / height],
                marker=shape,
                ms=17,
                color=color,
                mew=3,
                mfc=PAPER if status == "not confirmed" else color,
                ls="",
                transform=fig.transFigure,
            )
        )
        fig.text((x + 22) / 1080, 1 - y / height, words, fontsize=16, va="center")
    for r in range(rows):
        top = 290 + 520 * r
        axes = (box(top, 130), box(top + 138, 240), box(top + 386, 46))
        _row(
            axes,
            mono,
            rate,
            geo,
            findings,
            geo.at(4 * r + 1),
            geo.at(4 * r + 5),
            song_db,
            peak,
        )
    y = 250 + 520 * rows + 30
    text(y, "Findings", 26, fontweight="bold")
    y += 60
    if not listed:
        text(y, "None. That is not proof the file is clean: see the report's limits.")
    for f, head, body in listed:
        text(y, head, 18, fontweight="bold", color=MARK[f["status"]][0])
        for j, line in enumerate(body):
            text(y + 32 + 32 * j, line, 17, x=66)
        y += 48 + 34 * len(body)
    fig.savefig(out, dpi=100)
    plt.close(fig)
    return Path(out)


def zoom(
    out: str | Path,
    audio: np.ndarray,
    geo: Geometry,
    finding: dict,
    rate: int = SAMPLE_RATE,
) -> Path:
    """One finding up close: waveform, spectrum and the low band with the beat grid, numbers underneath."""
    plt = _plt()
    mono = audio_io.to_mono(audio)
    at = finding["at_s"]
    if (
        finding["type"] in GLOBAL
        or finding["type"].startswith("riser")
        or finding["type"] == "abrupt_switch"
    ):
        start, end = geo.at(geo.intro_bars - 1), geo.at(geo.intro_bars + 2)
    elif finding["type"] == "click":
        start, end = at - 0.03, at + 0.03
    else:
        start, end = at - 1.5 * geo.beat_s, at + 1.5 * geo.beat_s
    start, end = max(0.0, start), min(len(mono) / rate, end)
    fig = plt.figure(figsize=(10.8, 13.5), dpi=100)
    axes = [
        fig.add_axes([0.11, y, 0.85, h])
        for y, h in ((0.67, 0.17), (0.44, 0.20), (0.245, 0.15))
    ]
    peak = float(np.abs(mono[int(start * rate) : int(end * rate)]).max()) or 1.0
    _wave(axes[0], mono, rate, start, end, peak)
    _spectrum(axes[1], mono, rate, start, end, 256 if end - start < 0.2 else 1024)
    low = _band(mono, rate, high=BASS_HZ)
    _wave(
        axes[2],
        low,
        rate,
        start,
        end,
        float(np.abs(low[int(start * rate) : int(end * rate)]).max()) or 1.0,
    )
    for ax, title in zip(
        axes,
        (
            "Waveform",
            "Spectrum (low at the bottom)",
            "Kick and bass only (under 150 Hz)",
        ),
    ):
        ax.set_title(title, loc="left", fontsize=18, color=MUTED)
        _lines(ax, geo, start, end, "white" if ax is axes[1] else MUTED)
        ax.axvline(at, color=MARK[finding["status"]][0], lw=3, ls=(0, (4, 2)))
        if finding.get("end_s"):
            ax.axvspan(
                at, finding["end_s"], color=MARK[finding["status"]][0], alpha=0.25
            )
        ax.ticklabel_format(axis="x", useOffset=False)
    if finding["type"] == "off_beat" and finding["status"] == "confirmed":          # where the other turns land
        usual = at - finding["value"] / 1000
        for ax in (axes[0], axes[2]):
            ax.axvline(usual, color="#0ca30c", lw=3)
        axes[2].text(usual, 0.02, " on time", color="#006300", fontsize=17, fontweight="bold",
                     ha="right" if finding["value"] > 0 else "left", transform=axes[2].get_xaxis_transform())
    axes[0].set_xticks([])
    axes[1].set_xticks([])
    axes[2].set_xlabel("seconds from the start of the file")
    fig.text(
        0.04,
        0.965,
        f"{finding['n']}.  {finding['type'].replace('_', ' ')}",
        fontsize=30,
        fontweight="bold",
        color=MARK[finding["status"]][0],
    )
    fig.text(
        0.04,
        0.925,
        f"bar {finding['bar']} beat {finding['beat']:g}  ({at:.3f} s), {MARK[finding['status']][2]}",
        fontsize=20,
    )
    y = 0.155
    for title, value in (
        ("Numbers", finding["numbers"]),
        ("Heard", finding["what"]),
        ("Fix", finding["fix"]),
    ):
        for j, line in enumerate(_wrap(f"{title}: {value}", 84)[:2]):
            fig.text(
                0.04,
                y,
                line,
                fontsize=17,
                fontweight="bold" if j == 0 and title == "Numbers" else "normal",
            )
            y -= 0.025
        y -= 0.008
    fig.savefig(out, dpi=100)
    plt.close(fig)
    return Path(out)


def markdown(result: dict) -> str:
    """The report an engineer acts on."""
    ear = result["ear"]
    lines = [
        f"# Ear audit: {result['label']}",
        "",
        f"{result['bpm']:g} BPM, {result['intro_bars']} intro bars, song starts at {result['switch_s']:.2f} s.",
        f"Ear: {ear['status']}",
        "",
    ]
    if not result["findings"]:
        lines += ["No findings. This is not proof the file is clean.", ""]
    for f in result["findings"]:
        sure = (
            ""
            if f.get("sure") is None
            else f", ear sure {f['sure']:.0%} (its own claim)"
        )
        lines += [
            f"## {f['n']}. bar {f['bar']} beat {f['beat']:g} ({f['at_s']:.3f} s): {f['type'].replace('_', ' ')}",
            f"- Status: {MARK[f['status']][2]}{sure}, severity {f['severity']}/3",
            f"- Heard: {f['what']}",
            f"- Numbers: {f['numbers']}",
            f"- Likely cause: {f['cause']}",
            f"- Fix: {f['fix']} (builder action: {f['action']})",
            "",
        ]
    if result["possible"]:
        lines += ["## Possible: heard once, code cannot measure it (not a fault)", ""]
        lines += [f"- bar {f['bar']} beat {f['beat']:g}: {f['type'].replace('_', ' ')}: {f['what']}"
                  for f in result["possible"]]
    return "\n".join(lines).rstrip() + "\n"


def report(
    out_dir: str | Path,
    audio: np.ndarray,
    geo: Geometry,
    heard: dict | None,
    findings: list[dict],
    rate: int = SAMPLE_RATE,
    label: str = "intro file",
    ear_status: str = "",
    usage: dict | None = None,
    model: str | None = None,
) -> dict:
    """Write ``audit.json``, ``audit.md``, ``overview.png`` and ``finding-N.png`` into ``out_dir``."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("finding-*.png"):
        old.unlink()
    listened, heard = bool(heard), heard or {}
    usage = usage if usage is not None else {k: heard.get(k, 0) for k in ("calls", "tokens", "input_tokens")}
    model = heard.get("model") or model          # a failed listen was paid for too
    cost = cost_usd(model, usage)
    words = f"{model} listened ({usage.get('calls', 0)} calls, {usage.get('tokens', 0)} tokens)" if listened else "not used"
    result = {
        "label": label,
        "bpm": geo.bpm,
        "intro_bars": geo.intro_bars,
        "switch_s": round(geo.switch_s, 3),
        "ear": {"status": ear_status or words, "model": model, "calls": usage.get("calls", 0),
                "tokens": usage.get("tokens", 0), "cost_usd": cost, "clip_s": heard.get("clip_s"),
                "heard": heard.get("heard")},
        "findings": findings,
        "possible": heard.get("possible", []),
    }
    (out / "audit.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    (out / "audit.md").write_text(markdown(result), encoding="utf-8")
    note = "" if listened else "THE EAR DID NOT LISTEN: these are code measurements only."
    picture(out / "overview.png", audio, geo, findings, rate, label, note)
    for f in findings:
        zoom(out / f"finding-{f['n']}.png", audio, geo, f, rate)
    return result


def is_fault(finding: dict) -> bool:
    """Whether a finding fails the file: heard and not refuted by the numbers, or measured and in ``SCREEN_FAILS``."""
    status = finding.get("status")
    return status != "not confirmed" and (status != "measured only" or finding.get("type") in SCREEN_FAILS)


def _examine(path, geo: Geometry, vocals, model: str, ask) -> tuple[np.ndarray, dict | None, str, dict, list[dict]]:
    """(audio, what the ear heard or None, why it did not fully listen, usage, numbered findings)."""
    heard, why, usage = None, "", {}
    try:
        heard = listen(path, geo.bpm, geo.intro_bars, beat0_s=geo.beat0_s, model=model, ask=ask, vocals=vocals)
        why, usage = heard["incomplete"], {k: heard[k] for k in ("calls", "tokens", "input_tokens")}
    except EarUnavailable as exc:
        why, usage = str(exc), exc.usage
    audio = audio_io.load(path)
    ear = [*heard["findings"], *heard["rejected"]] if heard else []
    return audio, heard, why, usage, merge(ear, screen(audio, geo, vocals=vocals))


def audit(path: str | Path, bpm: float, intro_bars: int, out_dir: str | Path, *, beat0_s: float = BEAT0_S,
          vocals: np.ndarray | None = None, label: str = "intro file", model: str = MODEL, ask=ask_gemini) -> dict:
    """Listen, measure, sweep and write the report. If the model cannot be reached the report says so and is code only."""
    geo = Geometry(bpm, intro_bars, beat0_s)
    audio, heard, why, usage, findings = _examine(path, geo, vocals, model, ask)
    status = f"DID NOT {'FULLY ' if heard else ''}LISTEN ({why})." if why else ""
    return report(out_dir, audio, geo, heard, findings, label=label, ear_status=status, usage=usage, model=model)


def cost_usd(model: str, usage: dict) -> float | None:
    """Estimate from the list price; ``None`` for a model without one."""
    if model not in PRICES:
        return None
    inputs, outputs = usage.get("input_tokens", 0), usage.get("tokens", 0) - usage.get("input_tokens", 0)
    return round((inputs * PRICES[model][0] + max(outputs, 0) * PRICES[model][1]) / 1e6, 5)


def verify(path: str | Path, *, bpm: float, intro_bars: int, out_dir: str | Path | None = None, beat0_s: float = BEAT0_S,
           vocals: np.ndarray | None = None, model: str = MODEL, ask=ask_gemini) -> dict:
    """The pipeline's verifying stage. Never raises.

    ``status``: ``heard_ok`` (listened; no fault, though ``findings`` may note what only code measured), ``heard_faults`` (listened; see ``findings``, and
    ``reason`` if the confirming listen is missing) or ``not_heard`` (see ``reason``; ``findings`` then holds what code alone
    measured). ``disputed`` are claims the numbers do
    not show; ``possible`` are claims heard once that code cannot measure, and do not count as faults. At most ``MAX_CALLS``
    requests are made and their cost is recorded. The record (``audit.json`` and pictures) goes to ``out_dir``,
    by default ``ear-<id>`` beside the file, where
    the id is a hash of the file's bytes, so no name appears in it.
    """
    begun = time.monotonic()
    out = {"status": "not_heard", "reason": "", "findings": [], "disputed": [], "possible": [], "id": None,
           "model": model, "calls": 0,
           "tokens": 0, "cost_usd": None, "seconds": 0.0, "record": None}
    try:
        with open(path, "rb") as handle:
            out["id"] = hashlib.file_digest(handle, "sha256").hexdigest()[:12]
        geo = Geometry(bpm, intro_bars, beat0_s)
        audio, heard, why, usage, findings = _examine(path, geo, vocals, model, ask)
        out.update(calls=usage.get("calls", 0), tokens=usage.get("tokens", 0), cost_usd=cost_usd(model, usage))
        out["findings"] = [f for f in findings if f["status"] != "not confirmed"]
        out["disputed"] = [f for f in findings if f["status"] == "not confirmed"]
        out["possible"] = heard["possible"] if heard else []
        out["reason"] = why
        if not why and heard and heard["clip_s"][0] > 0:
            out["reason"] = f"the first {heard['clip_s'][0]:.0f} s were not sent to the ear (code checks cover them)"
        out["status"] = ("not_heard" if heard is None else "heard_faults" if any(map(is_fault, out["findings"]))
                         else "not_heard" if why else "heard_ok")
        record = Path(out_dir) if out_dir else Path(path).parent / f"ear-{out['id']}"
        try:
            status = f"DID NOT {'FULLY ' if heard else ''}LISTEN ({why})." if why else ""
            report(record, audio, geo, heard, findings, label=f"file {out['id']}", ear_status=status, usage=usage,
                   model=model)
            out["record"] = str(record)
        except Exception as exc:  # the verdict stands without its pictures
            LOG.error("ear audit %s: record not written (%s)", out["id"], type(exc).__name__)
    except Exception as exc:  # a verifying stage must not take the build down
        out.update(status="not_heard", reason=f"the audit itself failed ({type(exc).__name__})")
    out["seconds"] = round(time.monotonic() - begun, 2)
    level = logging.WARNING if out["status"] != "heard_ok" else logging.INFO
    LOG.log(level, "ear audit %s: %s %s findings=%d calls=%d tokens=%d cost_usd=%s seconds=%s", out["id"], out["status"],
            out["reason"], len(out["findings"]), out["calls"], out["tokens"], out["cost_usd"], out["seconds"])
    return out
