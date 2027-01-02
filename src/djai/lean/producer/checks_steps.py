"""The checks for steps 4, 5, 15, 16, 18, 31, 32, 33, 43, 44 and 49 of the owner's fifty (docs/PRODUCER-FIFTY-STEPS.md, DJAI-699).

Same shape as ``checks``: one line per step, ``fault`` where something written does not work or the step is plainly broken, ``unsure`` where the step was left out
or cannot be settled, and each text says what to change. ``checks`` takes ``LINES`` in.

Every limit here is OUR OWN JUDGEMENT, written beside it; none is taken from a single record, and no standard is quoted for them. They read the score and the
rendered tracks. Sends, buses and master are not in the rendered tracks: what those add is read from the score only.

"Heard" is judged band by band, not on the whole level: the kick and the bass carry most of a club mix's power, so a pad or a chop lies 20 dB under the whole
and is plain to the ear in its own range. A sound is heard where one of its own main third octaves comes near the mix in that same third octave.
"""
from __future__ import annotations

from collections import Counter

import numpy as np

CHOP_HIT_S = 0.25                # the stretch after a chop's hit that is listened to
CUT_BARS = 0.5                   # a take of the voice this short, played again, is a chop (a stutter), whatever its sound is called
HEARD_DB, LOST_DB = 12.0, 18.0   # how far a sound's best own third octave lies under the mix's: within the first it is heard, past the second it is not
MAIN_BAND = 0.05                 # a sound's own main third octaves: those with this share of its strongest one (-13 dB)
FLOOR_DB = -55.0                 # under this a track is silence, whatever lies over it
OVER_SINGER = 0.6                # share of chop hits on top of singing past which they do not answer it
SEND_OFF_DB, SEND_HEARD_DB = -45.0, -32.0      # a send under the first is none; under the second it is hardly heard
TALK_OVER = 0.7                  # share of a motif's notes on top of singing past which it does not answer
SINGS = 0.15                     # share of a stretch with singing from which the singer counts as there
PAD_BARS = 8                     # a pad shorter than this has no time to evolve
MOVES_OCTAVES, MOVES_DB = 0.25, 2.0            # change of brightness or level, 4 bars against 4 bars, that counts as evolving
MANGLE_DB = 3.0                  # change of the spectrum's shape, over the effect's span against the rest, that counts as heard
GLUE_RATIO = 4.0                 # a bus compressor past this is no longer gentle
WASH_DB, WASH_BARS = -9.0, 16    # a send this loud, unmoved for this long, is a wash
THROW_DB, THROW_BARS = 6.0, 2.0  # a send raised this much within this many bars before a new section is a throw
SENDS = ("room", "hall", "echo")
CUT_AT, CUT_DB = 0.72, 60.0     # a source with nothing above this share of the highest frequency (about 16 kHz at 44.1), that far under its fullest band, was low-rate
CLIPPED = 1e-4                  # share of samples at full scale in a part from which the source is clipped
SILENT_DB = -60.0
VERSIONS = ("extended", "radio", "instrumental", "a_cappella")
COMPRESSORS = ("glue", "compressor", "clip")      # the devices that hold a bus together: clipping the drum bus is the usual club glue
MANGLERS = ("dist.lofi", "slice.", "pitch.", "mod.ring", "delay.reverse")


def _line(name: str, state: str, bar, text: str):
    from .checks import Line                       # deferred: ``checks`` takes this module in
    return Line(name, state, None if bar is None else int(bar), text)


def _named(tracks: list[dict]) -> str:
    return ", ".join(repr(t["name"]) for t in tracks)


def _bars_of(track: dict) -> float:
    return min((float(p.get("from", p.get("at", 1))) for p in track.get("play") or []), default=1.0)


def _onsets(r, track: dict) -> list[float]:
    """Seconds of the mix at which the score asks this track for a hit or a note."""
    start = r.seconds(1)
    times = (start + n.start / r.rate for n in r.notes(track, every=True))
    return [t for t in times if 0 <= t < len(r.mix.mono) / r.rate]


def _sung_at(r, second: float) -> bool:
    i = int(second * 100)
    return bool(0 <= i < len(r.sung) and r.sung[i:i + 10].mean() > 0.5)


def _sung_share(r, a: float, b: float) -> float:
    part = r.sung[int(r.seconds(a) * 100):int(r.seconds(b) * 100)]
    return float(part.mean()) if len(part) else 0.0


def _heard(r, x: np.ndarray, picked) -> str:
    """"heard", "barely" or "not": over the frames of ``picked`` where the track sounds, the median of how far its best main third octave lies under the
    mix's same third octave. Both channels' power (a wide sound cancels in mono and is heard all the same). Our own judgement of masking, not a hearing model."""
    part, mix = x[picked], r.mix.stereo[picked]
    size, hop = 4096, 2048
    if not len(part):
        return "not"
    if len(part) < size:
        part, mix = (np.pad(v, ((0, size - len(v)), (0, 0))) for v in (part, mix))
    hz = np.fft.rfftfreq(size, 1 / r.rate)
    spans = [(np.searchsorted(hz, c * 2 ** (-1 / 6)), np.searchsorted(hz, c * 2 ** (1 / 6))) for c in 125 * 2 ** (np.arange(-4, 22) / 3)]
    spans = [(a, b) for a, b in spans if b > a]
    window = np.hanning(size).astype(np.float32)
    ours, theirs = [], []
    starts = np.arange(0, len(part) - size + 1, hop)
    for batch in range(0, len(starts), 256):
        rows = starts[batch:batch + 256, None] + np.arange(size)
        for signal, out in ((part, ours), (mix, theirs)):
            power = sum(np.abs(np.fft.rfft(signal[rows, channel] * window, axis=1)) ** 2 for channel in (0, 1))
            out.append(np.stack([power[:, a:b].sum(axis=1) for a, b in spans]))
    ours, theirs = np.concatenate(ours, axis=1), np.concatenate(theirs, axis=1)
    total = ours.sum(axis=0)
    level = total / (2 * np.sum(window ** 2) * size / 2)                              # mean square of the frame, per channel
    sounding = (total > total.max() * 1e-5) & (level > 10 ** (FLOOR_DB / 10))
    if not sounding.any():
        return "not"
    ours, theirs = ours[:, sounding], theirs[:, sounding]
    under = 10 * np.log10((theirs + 1e-12) / (ours + 1e-12))
    margin = float(np.median(np.where(ours >= ours.max(axis=0) * MAIN_BAND, under, np.inf).min(axis=0)))
    return "heard" if margin <= HEARD_DB else "barely" if margin <= LOST_DB else "not"


def _at(r, x: np.ndarray, times: list[float]) -> str:
    """How this track is heard at its own hits."""
    if not times:
        return "not"
    return _heard(r, x, np.concatenate([np.arange(int(t * r.rate), min(int((t + CHOP_HIT_S) * r.rate), len(x))) for t in times]))


def _over(r, x: np.ndarray, spans: list[tuple[float, float]]) -> str:
    """How this track is heard over these stretches of remix bars."""
    picked = [np.arange(r.frame(a), min(r.frame(b), len(x))) for a, b in spans if b > a]
    return _heard(r, x, np.concatenate(picked)) if picked else "not"


def _spans(t: dict) -> list[tuple[float, float]]:
    """The remix bars a track plays: a pattern's from and to, a take's length."""
    out = [(float(p["from"]), float(p["to"])) for p in t.get("play") or [] if "from" in p and "to" in p]
    return out + [(float(p["at"]), float(p["at"]) + (p["take"][1] - p["take"][0]) * p.get("stretch", 1)) for p in t.get("play") or [] if "take" in p]


def _mono(x: np.ndarray) -> np.ndarray:
    return x.mean(axis=1) if x.ndim == 2 else x


def _is_chop(t: dict) -> bool:
    return str(t.get("sound", "")).startswith("chop.")


def _cuts(r, t: dict) -> list[float]:
    """Seconds at which a voice track plays a short cut of the song again: a stutter written as takes is a chop all the same."""
    if t.get("part") not in ("voice", "lead", "backing"):
        return []
    short = [p for p in t.get("play") or [] if "take" in p and p["take"][1] - p["take"][0] <= CUT_BARS + 1e-6]
    again = Counter(round(float(p["take"][0]), 2) for p in short)
    return [at for p in short if again[round(float(p["take"][0]), 2)] > 1 and 0 <= (at := r.seconds(p["at"])) < len(r.mix.mono) / r.rate]


def _chopped(r) -> list[tuple[dict, list[float]]]:
    """Every track that chops the song, with the seconds of its chops."""
    played = [(t, _onsets(r, t)) for t in r.tracks(_is_chop)]
    return played + [(t, cuts) for t in r.tracks(lambda t: "part" in t) if (cuts := _cuts(r, t))]


# ---------------------------------------------------------------- 4 and 5

def _parts(r) -> dict[str, np.ndarray]:
    have = [p for p in ("voice", "drums", "bass", "music", "melody") if p in r.material.parts]
    return {p: r.take(p, 1, r.material.bars + 1, r.material.bpm) for p in have}


def _source(r):
    parts = _parts(r)
    if not parts:
        return _line("source", "not measured", None, "The song's parts are not at hand.")
    full = [p for p, x in parts.items() if np.mean(np.abs(x) >= 0.999) > CLIPPED]
    if full:
        return _line("source", "unsure", None, f"The {', '.join(full)} of the song clips: the source was pushed into full scale. Ask for the official stems or a clean WAV "
                     "(step 4). Measured on the split parts; our judgement.")
    n = max(len(x) for x in parts.values())
    mono = sum(np.pad(_mono(x), (0, n - len(x))) for x in parts.values())
    size = 4096
    frames = mono[:len(mono) // size * size].reshape(-1, size)
    if not len(frames):
        return _line("source", "not measured", None, "The song is too short to read its top end.")
    power = (np.abs(np.fft.rfft(frames * np.hanning(size), axis=1)) ** 2).mean(axis=0)
    bands = np.convolve(power, np.ones(16) / 16, mode="same")
    top = np.flatnonzero(bands > bands.max() * 10 ** (-CUT_DB / 10))
    reaches = top.max() / (len(bands) - 1) if len(top) else 0.0
    khz = reaches * r.rate / 2000
    if reaches < CUT_AT:
        return _line("source", "unsure", None, f"The song has nothing above {khz:.1f} kHz: it looks like a low-rate file. Ask for the official stems or a clean WAV "
                     f"(step 4). Measured on the split parts; our judgement: {CUT_DB:g} dB under the fullest band. Who owns them is not read.")
    return _line("source", "ok", None, f"The song's parts reach {khz:.1f} kHz and do not clip. Whether they are official stems cannot be read from the sound.")


def _stems(r):
    have = set(r.material.parts)
    missing = [p for p in ("voice", "drums", "bass") if p not in have] + ([] if have & {"music", "melody"} else ["instruments"])
    if missing:
        return _line("stems", "fault", None, f"The song has no {', '.join(missing)} apart: split it into voice, drums, bass and instruments first (step 5, "
                     "splitter.mega). Read from the song folder.")
    silent = [p for p, x in _parts(r).items() if 10 * np.log10(np.mean(np.square(x, dtype=np.float64)) + 1e-20) < SILENT_DB]
    if silent:
        return _line("stems", "unsure", None, f"The {', '.join(silent)} part is silent: the split may have failed, or the song has none. Listen before relying on it.")
    return _line("stems", "ok", None, "Voice, drums, bass and instruments are apart and each has sound in it.")


# ---------------------------------------------------------------- 49

def _versions(r):
    found = r.versions
    if not found:
        return _line("versions", "not measured", None, "No versions were written: extended, radio, instrumental and a cappella are step 49, which the delivery does "
                     "not make yet.")
    wrong = [f"no {name} version" for name in VERSIONS if name not in found]
    levels = {name: 10 * np.log10(np.mean(np.square(x, dtype=np.float64)) + 1e-20) for name, x in found.items()}
    wrong += [f"the {name} version is silent" for name, level in levels.items() if level < SILENT_DB]
    if "radio" in found and "extended" in found and len(found["radio"]) >= len(found["extended"]):
        wrong.append("the radio edit is no shorter than the extended mix")
    wrong += [f"the {name} version is not as long as the extended mix" for name in ("instrumental", "a_cappella")
              if name in found and "extended" in found and abs(len(found[name]) - len(found["extended"])) > r.rate]
    if wrong:
        return _line("versions", "fault", None, f"{'; '.join(wrong)}. Export all four and listen to each (step 49). Read from the exported audio.")
    return _line("versions", "ok", None, "Extended, radio, instrumental and a cappella are written, each with sound, the radio edit shorter.")


# ---------------------------------------------------------------- 15

def _chops(r):
    chops = _chopped(r)
    if not chops:
        return _line("chops", "unsure", None, "No chop of the hook is played (step 15): cut a syllable of it into \"chops\" and play it as short stabs, or in the "
                     "singer's rests as an answer. Read from the score.")
    times: list[float] = []
    stabs: list[float] = []              # chops of their own sound: these can answer the singer; a stutter of the voice is the singer
    faint = []
    for t, mine in chops:
        x = r.audio(t["name"])
        if x is None:
            return _line("chops", "not measured", None, f"The chop track {t['name']!r} was not rendered, so it could not be listened to.")
        how = _at(r, x, mine)
        where = r.bar_at(mine[0]) if mine else _bars_of(t)
        if how == "not":
            return _line("chops", "fault", where, f"The chop {t['name']!r} is written but cannot be heard: raise its level, or thin what plays with it. Measured at "
                         f"its hits: over {LOST_DB:g} dB under the mix in every third octave of its own (our judgement).")
        if how == "barely":
            faint.append((t, where))
        times += mine
        stabs += mine if _is_chop(t) else []
    if faint:
        t, where = faint[0]
        return _line("chops", "unsure", where, f"The chop {t['name']!r} is barely heard: raise it a few dB or take out what plays in its range. Measured at its hits: "
                     f"{HEARD_DB:g} to {LOST_DB:g} dB under the mix in its own third octaves (our judgement).")
    on_top = float(np.mean([_sung_at(r, t) for t in stabs])) if r.voice is not None and stabs else 0.0
    if on_top > OVER_SINGER:
        return _line("chops", "unsure", r.bar_at(min(times)), f"{100 * on_top:.0f} % of the chop hits land while the singer sings: move them into the rests so "
                     f"they answer the voice. Our judgement: over {100 * OVER_SINGER:.0f} % is on top of it.")
    if not stabs:
        return _line("chops", "ok", r.bar_at(min(times)), "The voice is cut short and played again, and the cuts are heard.")
    return _line("chops", "ok", r.bar_at(min(times)), f"The chops are heard and {100 * (1 - on_top):.0f} % of their hits fall where the singer rests.")


# ---------------------------------------------------------------- 16

def _dubs(r):
    inner = {b["from"] for a, b in zip(r.sections, r.sections[1:]) if a["kind"] == b["kind"] == "drop"}      # a drop that goes on needs no new lead-in
    drops = [s for s in r.sections if s["kind"] == "drop" and s["from"] not in inner and r.inside(s["from"] - 4, s["from"])]
    chops = _chopped(r)
    if r.voice is None and not chops:
        return _line("dubs", "not measured", None, "No voice or chop track was rendered, so no vocal layer could be looked for.")
    if not drops:
        return _line("dubs", "not measured", None, "No drop with 4 bars before it was rendered.")
    bare = []
    for s in drops:
        a, b = s["from"] - 4, s["from"]
        voiced = r.voice is not None and _sung_share(r, a, b) >= 0.1 and r.audible(r.voice.mono, a, b)
        chopped = any((x := r.audio(t["name"])) is not None and _at(r, x, [h for h in times if r.seconds(a) <= h < r.seconds(b)]) != "not" for t, times in chops)
        if not voiced and not chopped:
            bare.append(a)
    if not bare:
        return _line("dubs", "ok", None, "The singer, or a chop of them, is heard in the 4 bars before every drop.")
    said = f"bars {', '.join(f'{a:g} to {a + 3:g}' for a in bare)}"
    state = "fault" if len(bare) == len(drops) else "unsure"
    return _line("dubs", state, bare[0], f"Nothing of the singer leads into {'any drop' if state == 'fault' else 'every drop'} ({said}): put a key syllable "
                 "there as a chop or a short take, under the riser or the fill (step 16). Measured: singing, or a chop that can be heard (our judgement).")


# ---------------------------------------------------------------- 18

def _level_at(points: list, bar: float) -> float:
    """A move's value at ``bar``: straight from point to point, or held until the next where that one says "hold"."""
    before = points[0]
    for point in points:
        if point[0] > bar:
            if len(point) > 2 and point[2] == "hold" or point[0] == before[0] or bar < points[0][0]:
                return float(before[1])
            return float(before[1] + (point[1] - before[1]) * (bar - before[0]) / (point[0] - before[0]))
        before = point
    return float(before[1])


def _space_in(t: dict, a: float, b: float) -> float:
    """The loudest send (dB) or effect the voice track has between remix bars ``a`` and ``b``; -200 for none."""
    best = -200.0
    for kind in SENDS:
        points = (t.get("moves") or {}).get(kind)
        if points:
            best = max(best, *(_level_at(points, bar) for bar in np.arange(a, b, 0.25)))
        else:
            best = max(best, float((t.get("sends") or {}).get(kind, -200.0)))
    if any(str(d.get("kind", "")) in ("delay", "reverb", "echo") for d in t.get("strip") or []) or any(
            str(f.get("kind", "")).startswith(("delay.", "reverb.")) and float(f.get("at", -1e9)) < b and float(f.get("at", -1e9)) + float(f.get("beats", 4)) / 4 > a
            for f in t.get("fx") or []):
        best = max(best, 0.0)
    return best


def _vocal_space(r):
    voices = r.tracks(lambda t: t.get("part") in ("voice", "lead", "backing"))
    if not voices:
        return _line("vocal_space", "not measured", None, "The score plays no voice.")
    for s in r.sections:
        if s["kind"] == "verse" and r.voice is not None and _sung_share(r, s["from"], s["to"]) >= SINGS and max(_space_in(t, s["from"], s["to"]) for t in voices) < SEND_OFF_DB:
            return _line("vocal_space", "fault", s["from"], f"The verse at bar {s['from']:g} gives the singer no room: put an echo or a hall on the voice there, for "
                         "example \"sends\": {\"echo\": -18, \"hall\": -20} or a \"moves\" that keeps them up through the verse (step 18). Read from the score.")
    best = -200.0
    for t in voices:
        for kind in SENDS:
            points = (t.get("moves") or {}).get(kind)
            level = max(p[1] for p in points) if points else (t.get("sends") or {}).get(kind, -200.0)
            best = max(best, float(level))
        effects = [f for f in t.get("fx") or [] if str(f.get("kind", "")).startswith(("delay.", "reverb."))]
        effects += [d for d in t.get("strip") or [] if str(d.get("kind", "")) in ("delay", "reverb", "echo")]
        if effects:
            best = max(best, 0.0)
    if best < SEND_OFF_DB:
        return _line("vocal_space", "fault", _bars_of(voices[0]), "The singer is completely dry: give the voice a tempo-synced echo or a hall, for example "
                     "\"sends\": {\"echo\": -18, \"hall\": -20}, and throw the last word (step 18). Read from the score: no send, no delay or reverb.")
    if best < SEND_HEARD_DB:
        return _line("vocal_space", "unsure", _bars_of(voices[0]), f"The voice's loudest send is {best:g} dB, hardly heard: raise it to about -20 dB. Our judgement: "
                     f"under {SEND_HEARD_DB:g} dB is next to nothing.")
    return _line("vocal_space", "ok", None, "The voice has room around it: an echo, a reverb or a send that can be heard. Read from the score; how it sounds is not.")


# ---------------------------------------------------------------- 31

def _is_hook(r, t: dict) -> bool:
    """A lead or riff: a written sound in that role, or the song's own recorded melody played as the hook (a take with no other role)."""
    if "part" in t:
        return t.get("role") == "lead" or ("role" not in t and t["part"] == "melody")
    return "sound" in t and not _is_chop(t) and r.role(t) == "lead"


def _motif(r):
    drops = [s for s in r.sections if s["kind"] == "drop"]
    if not drops:
        return _line("motif", "not measured", None, "No drop was rendered.")
    leads = [(t, _onsets(r, t)) for t in r.tracks(lambda t: _is_hook(r, t))]
    without, faint, over = [], [], []
    for s in drops:
        a, b = r.seconds(s["from"]), r.seconds(s["to"])
        heard, how, recorded = [], set(), False
        for c, d, name in r.sung_hook():                              # the sung hook, leading the drop, is the motif too
            if c < s["to"] and d > s["from"] and (x := r.audio(name)) is not None:
                how.add(_over(r, x, [(max(c, s["from"]), min(d, s["to"]))]))
        for t, times in leads:
            x = r.audio(t["name"])
            if x is None:
                continue
            if "part" in t:
                here = [(max(c, s["from"]), min(d, s["to"])) for c, d in _spans(t) if c < s["to"] and d > s["from"]]
                got = _over(r, x, here)
                recorded |= got == "heard"
            else:
                here = [h for h in times if a <= h < b]
                got = _at(r, x, here)
                heard += here if got == "heard" else []
            how.add(got)
        if "heard" not in how:
            (faint if "barely" in how else without).append(s["from"])
        elif heard and not recorded and r.voice is not None and _sung_share(r, s["from"], s["to"]) >= SINGS and float(np.mean([_sung_at(r, h) for h in heard])) > TALK_OVER:
            over.append(s["from"])
    if without:
        return _line("motif", "fault", without[0], f"The drop at bar {', '.join(format(b, 'g') for b in without)} has no lead or riff that can be heard: add a motif "
                     "that answers the singer, in their rests (pattern_tools.answer or pattern_tools.gaps; step 31). Measured: a lead, the song's recorded hook or the sung hook, "
                     f"within {LOST_DB:g} dB of the mix in a third octave of its own (our judgement).")
    if faint:
        return _line("motif", "unsure", faint[0], f"In the drop at bar {', '.join(format(b, 'g') for b in faint)} the lead is barely heard: raise it or take out what "
                     f"plays in its range. Measured: {HEARD_DB:g} to {LOST_DB:g} dB under the mix in its own third octaves (our judgement).")
    if over:
        return _line("motif", "unsure", over[0], f"In the drop at bar {', '.join(format(b, 'g') for b in over)} nearly every note of the lead lands on top of the "
                     f"singer: move the motif into the rests so it answers. Our judgement: over {100 * TALK_OVER:.0f} % of its notes.")
    return _line("motif", "ok", None, "Every drop has a lead or riff that is heard and does not only talk over the singer.")


# ---------------------------------------------------------------- 32

def _is_pad(t: dict) -> bool:
    return "sound" in t and (str(t["sound"]).startswith("pad.") or t.get("role") == "texture")


def _blocks(r, x: np.ndarray, spans: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """``(brightness in octaves, level in dB)`` of every stretch of 4 bars inside the pad's plays; its rests and its tail are no change of its sound."""
    size = int(4 * r.bar_s * r.rate)
    out = []
    for a, b in sorted(spans):
        for start in range(r.frame(a), min(r.frame(b), len(x)), size):
            part = x[start:min(start + size, r.frame(b))]
            if len(part) < size // 2:
                continue
            power = np.abs(np.fft.rfft(part)) ** 2
            total = float(power.sum())
            if total / len(part) ** 2 < 1e-9:
                continue
            hz = np.fft.rfftfreq(len(part), 1 / r.rate)
            out.append((float(np.log2((hz * power).sum() / total + 1e-9)), 10 * np.log10(total / len(part) ** 2 + 1e-20)))
    loudest = max((level for _, level in out), default=0.0)
    return [(bright, level) for bright, level in out if level > loudest - 25]


def _pads(r):
    pads = r.tracks(_is_pad)
    if not pads:
        return _line("pads", "unsure", None, "No pad is written (step 32): an evolving pad or texture under the break or the intro gives the drop room to hit.")
    lost, still, faint = [], [], []
    for t in pads:
        x, notes = r.audio(t["name"]), r.notes(t, every=True)
        if x is None or not notes:
            continue
        spans = [(p["from"], p["to"]) for p in t.get("play") or []]
        first, last = min(a for a, _ in spans), max(b for _, b in spans)
        how = _over(r, x, [(first, last)])
        if how == "not":
            lost.append((t, first))
            continue
        if how == "barely":
            faint.append((t, first))
        if sum(b - a for a, b in spans) < PAD_BARS:
            continue
        blocks = _blocks(r, _mono(x), spans)
        if len(blocks) < 2:
            continue
        bright, level = zip(*blocks)
        if max(bright) - min(bright) < MOVES_OCTAVES and max(level) - min(level) < MOVES_DB:
            still.append((t, first))
    from .checks import _also                      # deferred: ``checks`` takes this module in
    found = [(u, at, words) for rows, words in ((lost, "cannot be heard"), (faint, "is barely heard"), (still, "never changes")) for u, at in rows]

    def rest(t) -> str:                            # every other pad that is wrong, so that one round can mend all
        return _also([f"{u['name']!r} {words} (bar {int(at)})" for u, at, words in found if u is not t])
    if lost:
        t, first = lost[0]
        return _line("pads", "fault", first, f"The pad {t['name']!r} is written but cannot be heard: raise its level or thin what plays with it. Measured on its "
                     f"own track: over {LOST_DB:g} dB under the mix in every third octave of its own (our judgement).{rest(t)}")
    if faint:
        t, first = faint[0]
        return _line("pads", "unsure", first, f"The pad {t['name']!r} is barely heard: raise it a few dB or take out what plays in its range. Measured on its own "
                     f"track: {HEARD_DB:g} to {LOST_DB:g} dB under the mix in its own third octaves (our judgement).{rest(t)}")
    if still:
        t, first = still[0]
        return _line("pads", "unsure", first, f"The pad {t['name']!r} stays the same from start to end: let it evolve, for example a \"lowpass\" move that opens over "
                     f"8 bars or a highpass into the drop. Measured over 4-bar stretches: brightness moves under {MOVES_OCTAVES:g} octaves and level under "
                     f"{MOVES_DB:g} dB (our judgement).{rest(t)}")
    return _line("pads", "ok", None, f"The pads ({_named(pads)}) are heard and change as they go.")


# ---------------------------------------------------------------- 33

def _shape(r, x: np.ndarray) -> np.ndarray:
    """Per 50 ms, 24 bands in dB with each frame's own level taken out: the shape of the sound, not its loudness."""
    size = int(0.05 * r.rate)
    n = len(x) // size
    if not n:
        return np.zeros((0, 24))
    power = np.abs(np.fft.rfft(x[:n * size].reshape(n, size), axis=1)) ** 2
    edges = np.searchsorted(np.fft.rfftfreq(size, 1 / r.rate), np.geomspace(60, 0.48 * r.rate, 25))
    edges = np.maximum.accumulate(np.maximum(edges, edges[0] + np.arange(25)))
    total = np.concatenate((np.zeros((n, 1)), np.cumsum(power, axis=1)), axis=1)
    bands = 10 * np.log10(total[:, edges[1:]] - total[:, edges[:-1]] + 1e-9)
    bands = np.maximum(bands, bands.max(axis=1, keepdims=True) - 50)
    return bands - bands.mean(axis=1, keepdims=True)


def _mangled(r):
    written = [(t, f) for t in r.tracks(lambda t: "part" in t or _is_chop(t)) for f in t.get("fx") or [] if str(f.get("kind", "")).startswith(MANGLERS)]
    strange = [t for t in r.tracks(_is_chop) if (v := t.get("values") or {}) and (v.get("reverse", 0) >= 0.5 or v.get("formant", 1) < 0.5)]
    if not written and not strange:
        return _line("mangled", "unsure", None, "No piece of the song is made strange (step 33): put one small stretch of the voice or a chop through a bitcrush "
                     "(dist.lofi), grains (slice.*), a pitch effect or a formant change. Read from the score.")
    for t, f in written:
        if "part" not in t:
            continue
        x = r.audio(t["name"])
        if x is None:
            return _line("mangled", "not measured", f.get("at"), f"The track {t['name']!r} was not rendered.")
        x = _mono(x)
        at, end = float(f.get("at", 1)), float(f.get("at", 1)) + float(f.get("beats", 4)) / 4
        inside, outside = [], []
        for play in t.get("play") or []:
            if "take" not in play:
                continue
            a, b = play["at"], play["at"] + (play["take"][1] - play["take"][0]) * play.get("stretch", 1)
            if not r.inside(a, b):
                continue
            plain = r.taken(t["part"], play)
            here = x[r.frame(a):r.frame(a) + len(plain)]
            ours, theirs = _shape(r, here), _shape(r, plain[:len(here)])
            apart = np.abs(ours - theirs).mean(axis=1) if len(ours) else np.zeros(0)
            sounding = _shape_loud(r, plain[:len(here)])
            bars = a + np.arange(len(apart)) * 0.05 / r.bar_s
            inside += list(apart[(bars >= at) & (bars < end) & sounding])
            outside += list(apart[((bars < at) | (bars >= end)) & sounding])
        if not inside:
            return _line("mangled", "not measured", at, f"Nothing sounds where the effect on {t['name']!r} lies, so it could not be read.")
        change = float(np.mean(inside)) - (float(np.mean(outside)) if outside else 0.0)
        if change < MANGLE_DB:
            return _line("mangled", "fault", at, f"The effect written on {t['name']!r} at bar {at:g} does not change the sound: raise its amount, or take a stronger "
                         f"one (dist.lofi, slice.*, pitch.*). Measured: its shape moves {change:.1f} dB against the untouched take, under {MANGLE_DB:g} dB (our judgement).")
    return _line("mangled", "ok", None, "A piece of the song is audibly made into something else.")


def _shape_loud(r, x: np.ndarray) -> np.ndarray:
    size = int(0.05 * r.rate)
    n = len(x) // size
    level = np.sqrt(np.mean(np.square(x[:n * size].reshape(n, size), dtype=np.float64), axis=1)) if n else np.zeros(0)
    return level > 0.1 * (np.percentile(level, 90) if n else 1.0)


# ---------------------------------------------------------------- 43

def _glue(r):
    buses = r.score.get("buses") or {}
    roles = {t["name"]: r.role(t) for t in r.score.get("tracks") or []}
    for name, bus in buses.items():
        members = [roles.get(m) for m in bus.get("tracks") or []]
        if "voice" in members and {"kick", "snare", "hats", "percussion"} & set(members):
            return _line("glue", "fault", None, f"The bus {name!r} holds the voice and drums together: give drums, synths and voice their own buses (step 43), so the "
                         "voice is not pumped by the kick. Read from the score.")
    for name, bus in buses.items():
        strip = bus.get("strip") or []
        squeeze = [d for d in strip if d.get("kind") in COMPRESSORS]
        if not squeeze:
            return _line("glue", "unsure", None, f"The bus {name!r} has no compressor, so its tracks lose the usual glue of their role: add {{\"kind\": \"glue\"}} "
                         "(about 2:1), or leave the bus out. Read from the score.")
        ratio = max(float(d.get("ratio", 2.0)) for d in squeeze)
        if ratio > GLUE_RATIO:
            return _line("glue", "unsure", None, f"The bus {name!r} compresses {ratio:g}:1, which squashes rather than glues: {GLUE_RATIO:g}:1 at most, about 2:1 usually "
                         "(our judgement).")
    said = "Drums, music and voice go through the engine's own light bus glue" if not buses else "The score's buses keep the voice apart from the drums and compress lightly"
    return _line("glue", "ok", None, f"{said}. Read from the score: the buses' own sound is not in the rendered tracks.")


# ---------------------------------------------------------------- 44

def _throws(r):
    sections = [float(s["from"]) for s in r.score.get("sections") or []][1:]
    thrown, used, washed = [], False, []
    for t in r.score.get("tracks") or []:
        spans = [(float(p["from"]), float(p["to"])) for p in t.get("play") or [] if "from" in p]
        spans += [(float(p["at"]), float(p["at"]) + (p["take"][1] - p["take"][0]) * p.get("stretch", 1)) for p in t.get("play") or [] if "take" in p]
        length = sum(b - a for a, b in spans)
        for kind in SENDS:
            points = (t.get("moves") or {}).get(kind)
            if points:
                used = True
                low = min(p[1] for p in points)
                thrown += [p[0] for p in points if p[1] - low >= THROW_DB and any(b - THROW_BARS <= p[0] <= b + 0.5 for b in sections)]
                continue
            level = (t.get("sends") or {}).get(kind)
            if level is None or level <= SEND_OFF_DB:
                continue
            used = True
            if level > WASH_DB and length >= WASH_BARS:
                washed.append((t, kind, level, min(a for a, _ in spans)))
        thrown += [f["at"] for f in t.get("fx") or [] if str(f.get("kind", "")).startswith(("delay.", "reverb."))
                   and any(b - THROW_BARS <= float(f.get("at", -99)) < b + 0.5 for b in sections)]
    if washed:
        from .checks import _also                  # deferred: ``checks`` takes this module in
        t, kind, level, first = washed[0]
        return _line("throws", "fault", first, f"A static wash: {t['name']!r} sends {level:g} dB to the {kind} the whole time. Keep the send low and throw it up at the "
                     f"end of a phrase with a \"moves\" point. Our judgement: over {WASH_DB:g} dB for {WASH_BARS} bars or more."
                     + _also([f"{u['name']!r} sends {db:g} dB to the {k} (bar {int(at)})" for u, k, db, at in washed[1:]]))
    if not thrown:
        why = "the sends never move toward a new section" if used else "no effect send is used"
        return _line("throws", "unsure", None, f"There is no throw: {why}. Throw the last word before a drop or a break, for example \"moves\": {{\"echo\": [[b-2, -40], "
                     "[b, -10, \"hold\"], [b+0.25, -40, \"hold\"]]}} before bar b (step 44). Read from the score.")
    return _line("throws", "ok", int(min(thrown)), f"A send or an echo is thrown into a new section at bar {', '.join(format(float(b), 'g') for b in sorted(set(thrown))[:4])}.")


LINES = {f.__name__[1:]: f for f in (_source, _stems, _versions, _chops, _dubs, _vocal_space, _motif, _pads, _mangled, _glue, _throws)}
