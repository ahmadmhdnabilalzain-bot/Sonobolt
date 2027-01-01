"""Which of the played rhythms (``rhythms``) go on a song, where they enter, and how they stay out of the clap's and the hats' way.

Two doors. ``tool(material, style, origin)`` reads the song and proposes one to three, each with a reason. A score then
holds a short track, ``{"name": "gulf", "rhythm": "khaliji", "play": [{"from": 33, "to": 49}]}``, and ``written_out(score)``
turns it into the stroke tracks and their bus before the score is checked.

What is read of the song: where its drum part strikes, low and high, in 48 places a bar (so sixteenths and triplets both
have places), the script its words are written in, and its maqam. What is judgement, not measured: how much each of these
counts, which families go with which origin and style, and every figure of the room made for clap and hats. A script
cannot tell a Gulf singer from an Egyptian one: pass ``origin`` when it is known. Nothing here has been heard by anybody.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.signal import butter, sosfiltfilt

from . import rhythms, sound_registry

PLACES = 48
LOW_VOICES, HIGH_VOICES = ("dum", "ghe", "dagga", "tabl", "daff"), ("tek", "clap_a", "na", "tilli", "mirwas", "tun")
# what each origin adds to a family's score; our judgement, larger than what the drum fit can move, so the origin leads
ORIGINS = {"khaleeji": {"khaleeji": 0.5, "arabic": 0.2}, "arabic": {"arabic": 0.45, "khaleeji": 0.3},
           "egyptian": {"arabic": 0.5, "khaleeji": 0.1}, "iraqi": {"arabic": 0.35, "khaleeji": 0.35}, "desi": {"desi": 0.6}}
STYLES = {"amapiano": {"khaliji": 0.1, "maqsum": 0.1, "keherwa": 0.05},          # our judgement
          "afro_house": {"maqsum": 0.12, "saidi": 0.1, "malfuf": 0.08},
          "club": {"maqsum": 0.12, "khaliji": 0.1, "malfuf": 0.08, "bhangra": 0.1},
          "house": {"maqsum": 0.1, "malfuf": 0.1},
          "reggaeton": {"maqsum": 0.1, "adani": 0.05}}
NOT_DESI = 0.3                   # taken from a desi rhythm on a song that is not called desi
MAIN, SECOND = ("chorus", "drop"), ("verse", "pre", "break", "bridge")
CLAP_STEPS, CLAP_NEAR, SOFTEN = (5.0, 13.0), 0.4, 0.5       # two and four, in the clip's steps
ON_THE_CLAP = ("tek", "tilli", "na", "mirwas")
ROOM_BELL = [2800, -4, 0.8]      # Hz, dB, Q on the rhythm's bus
NO_RECORDING = "riq, daff, tabl, mirwas and dhol are played by stand-ins; dholak has no voice at all"


@dataclass(frozen=True)
class Beat:
    low: np.ndarray              # share of the low band's strikes at each of the 48 places
    high: np.ndarray
    triplet: float               # 0: strikes lie on sixteenths, 1: on triplets
    bars: int                    # bars in which the drums strike


def read_beat(drums: np.ndarray, rate: int, bpm: float) -> Beat:
    """Where ``drums`` (from its bar 1, at ``bpm``) strikes, over all its bars that have drums."""
    mono = np.asarray(drums, np.float64)
    mono = mono.mean(axis=1) if mono.ndim == 2 else mono
    bar, hop = 4 * 60.0 / bpm * rate, max(rate // 1000, 1)
    found, per_bar = [], np.zeros(int(len(mono) // bar) + 1)
    for kind, hz in (("lowpass", 150), ("highpass", 1000)):
        x = sosfiltfilt(butter(4, hz, kind, fs=rate, output="sos"), mono)
        n = len(x) // hop
        # 20 ms: longer than a period of the low band, so a ringing drum is one rise and not one a cycle
        level = np.sqrt(np.convolve(np.square(x[:n * hop]).reshape(n, hop).mean(axis=1), np.ones(20) / 20, "same"))
        edges = np.diff(np.concatenate(([0], (np.diff(level, prepend=0.0) > 0).astype(np.int8), [0])))
        start, end = np.flatnonzero(edges == 1), np.flatnonzero(edges == -1) - 1
        gain = level[end] - level[np.maximum(start - 1, 0)]
        keep = gain > max(0.15 * gain.max(initial=0), 1e-4)
        # a rise is timed where it has done a tenth of its way: the filter's faint run-up before a hit does not count
        struck = np.array([a + int(np.argmax(level[a:z + 1] >= level[z] - 0.9 * g)) for a, z, g in zip(start[keep], end[keep], gain[keep])], int)
        place = np.round((struck * hop + 0.01 * rate) / bar * PLACES).astype(int)       # +10 ms: half the window
        found.append(np.bincount(place % PLACES, weights=gain[keep], minlength=PLACES))
        np.add.at(per_bar, np.minimum(place // PLACES, len(per_bar) - 1), gain[keep])
    low, high = found
    both = low / max(low.sum(), 1e-12) + high / max(high.sum(), 1e-12)
    threes = sum(both[i] for i in range(PLACES) if i % 4 == 0 and i % 12)
    sixteenths = sum(both[i] for i in range(PLACES) if i % 6 == 3)
    bars = int((per_bar > 0.1 * per_bar.max()).sum()) if per_bar.max() > 0 else 0
    return Beat(low / max(low.sum(), 1e-12), high / max(high.sum(), 1e-12),
                float(threes / (threes + sixteenths)) if threes + sixteenths > 1e-9 else 0.0, bars)


def origin_of(words, maqam=None) -> str:
    """"arabic", "desi" or "" (not told), from the script of the words; a maqam says arabic."""
    text = "".join(str(w.get("word", "") if isinstance(w, dict) else w) for w in words or [])
    if any("\u0900" <= c <= "\u097f" or "\u0a00" <= c <= "\u0a7f" or c in "\u0679\u0688\u0691\u06ba\u06be\u06c1\u06d2" for c in text):
        return "desi"
    if maqam or any("\u0600" <= c <= "\u06ff" or "\u0750" <= c <= "\u077f" for c in text):
        return "arabic"
    return ""


def _spread(v: np.ndarray) -> np.ndarray:
    return v + 0.5 * (np.roll(v, 1) + np.roll(v, -1))


def _template(r: rhythms.Rhythm, voices: tuple) -> np.ndarray:
    out = np.zeros(PLACES)
    for voice, pattern in r.bars["A"].items():
        if voice in voices:
            for i, c in enumerate(pattern):
                if c != ".":
                    out[i * PLACES // r.places] += rhythms.HARD[c]
    return _spread(out)


def _alike(a: np.ndarray, b: np.ndarray) -> float:
    norm = float(np.linalg.norm(a) * np.linalg.norm(b))
    return float(a @ b) / norm if norm > 1e-12 else 0.0


def propose(beat: Beat, bpm: float, style: str = "", origin: str = "", count: int = 3) -> list[dict]:
    """One to ``count`` rhythms, best first: ``{"name", "family", "score", "fit", "reason"}``. The second and third are only
    given when they score close to the first and strike differently."""
    if origin and origin not in ORIGINS:
        raise ValueError(f"origin {origin!r}: one of {', '.join(ORIGINS)}, or leave it out")
    rated = []
    for name, r in rhythms.RHYTHMS.items():
        fit = (_alike(_spread(beat.low), _template(r, LOW_VOICES)) + _alike(_spread(beat.high), _template(r, HIGH_VOICES))) / 2
        bonus = ORIGINS.get(origin, {}).get(r.family, 0.0)
        of_style = STYLES.get(style, {}).get(name, 0.0)
        feel = 0.3 * (beat.triplet - 0.4) if r.places == 12 else -0.3 * max(beat.triplet - 0.4, 0.0)
        total = 0.6 * fit + bonus + of_style + feel - (NOT_DESI if r.family == "desi" and origin != "desi" else 0.0)
        why = [f"{r.family}, {r.words}", f"origin {origin}" if origin else "origin not told",
               f"fit {fit:.2f} with the song's own drums (1: the same places)" if beat.bars else "no drums to read, fit 0"]
        if of_style:
            why.append(f"suits {style} (judgement)")
        if r.places == 12:
            why.append("in threes like the song" if beat.triplet >= 0.4 else "swung over a straight song")
        rated.append({"name": name, "family": r.family, "score": round(total, 3), "fit": round(fit, 2), "reason": "; ".join(why)})
    rated.sort(key=lambda p: -p["score"])
    shape = lambda name: np.concatenate([_template(rhythms.RHYTHMS[name], v) for v in (LOW_VOICES, HIGH_VOICES)])
    out = rated[:1]
    for p in rated[1:]:
        if len(out) < count and p["score"] >= rated[0]["score"] - 0.2 and all(_alike(shape(p["name"]), shape(q["name"])) < 0.9 for q in out):
            out.append(p)
    return out


def placed(found: list[dict], sections: list[dict]) -> list[dict]:
    """The proposals with the sections each enters at: the first at choruses and drops, the second where the remix is
    thinner (verse, break), the third on top of the last chorus or drop. Intro and outro stay free for the DJ."""
    def of(kinds):
        return [{"section": s["name"], "from": s["from"], "to": s["to"]} for s in sections if s.get("kind") in kinds]
    where = [of(MAIN) or of(SECOND), of(SECOND), of(MAIN)[-1:]]
    return [{**p, "sections": where[i]} for i, p in enumerate(found[:3])]


def _role(track: dict) -> str:
    if track.get("role"):
        return track["role"]
    sound = str(track.get("sound", ""))
    known = sound_registry.sounds().get(sound)
    if known is not None:
        return known.role
    return "snare" if "clap" in sound or "snare" in sound else "hats" if "hat" in sound else ""


def _sounds_in(tracks: list[dict], role: str, a: float, b: float) -> bool:
    return any(_role(t) == role and float(p.get("from", 0)) < b and float(p.get("to", 0)) > a
               for t in tracks if "rhythm" not in t for p in t.get("play") or [])


def written_out(score: dict) -> dict:
    """The score with every ``"rhythm"`` track written out as stroke tracks in a bus of their own; the same object when it
    has none. Beside a snare or clap track the rhythm plays no claps of its own and its strokes on two and four are halved;
    beside hats it drops the jingles; the bus dips at 2.8 kHz. ``ValueError`` says what is wrong."""
    said = [t for t in score.get("tracks") or [] if isinstance(t, dict) and "rhythm" in t]
    if not said:
        return score
    others = [t for t in score["tracks"] if isinstance(t, dict) and "rhythm" not in t]
    buses = {k: {**v, "tracks": list(v.get("tracks") or [])} for k, v in (score.get("buses") or {}).items()}
    written = []
    for number, t in enumerate(said):
        name, which = t.get("name"), t["rhythm"]
        if which not in rhythms.RHYTHMS:
            raise ValueError(f"track {name!r}: there is no rhythm {which!r}: {', '.join(rhythms.RHYTHMS)}")
        if unknown := set(t) - {"name", "rhythm", "play", "level", "why"}:
            raise ValueError(f"track {name!r}: a rhythm track has name, rhythm, play and level, not {', '.join(sorted(unknown))}")
        voices: dict[str, dict] = {}
        for k, play in enumerate(t.get("play") or []):
            a, b = play.get("from"), play.get("to")
            if not (isinstance(a, int) and isinstance(b, int) and b > a >= 1):
                raise ValueError(f"track {name!r}: each play is {{\"from\": bar, \"to\": bar}}, whole remix bars")
            clap, hats = _sounds_in(others, "snare", a, b), _sounds_in(others, "hats", a, b)
            for track in rhythms.tracks(which, a, b - a, float(score["bpm"]), seed=number * 100 + k, level=float(t.get("level", 0)), groove_name=name):
                voice = track["name"][len(name) + 1:]
                if (clap and voice.startswith("clap")) or (hats and voice == "riq"):
                    continue
                if clap and voice in ON_THE_CLAP:
                    for h in track["play"][0]["hits"]:
                        if min(abs(h[1] - s) for s in CLAP_STEPS) < CLAP_NEAR:
                            h[2] = round(h[2] * SOFTEN, 3)
                if voice in voices:
                    voices[voice]["play"] += track["play"]
                else:
                    voices[voice] = track
        written += voices.values()
        names = [v["name"] for v in voices.values()]
        if home := next((bus for bus in buses.values() if name in bus["tracks"]), None):
            home["tracks"] = [x for x in home["tracks"] if x != name] + names
        else:
            buses[f"{name} room"] = {"tracks": names, "strip": [{"kind": "eq", "bands": [list(ROOM_BELL)]}]}
    return {**score, "tracks": others + written, "buses": buses}


def tool(material, style: str = "", origin: str = "", count: int = 3) -> str:
    """style: the remix's style; origin: khaleeji, arabic, egyptian, iraqi or desi when known (else read from the words); count: 1 to 3. Gulf, Arabic and Indian rhythms that suit this song, why, where they enter and how to write them."""
    heard = material.take("drums", 1, material.bars + 1, material.bpm) if "drums" in material.parts else np.zeros((0, 2))
    beat = read_beat(heard, material.rate, material.bpm) if len(heard) else Beat(np.zeros(PLACES), np.zeros(PLACES), 0.0, 0)
    origin = origin or origin_of(material.words, material.maqam)
    found = propose(beat, material.bpm, style, origin, min(max(int(count), 1), 3))
    where = ("chorus and drop", "verse and break", "the last chorus or drop, on top")
    lines = ["RHYTHMS for this song, chosen by rules; nobody has heard them."]
    if beat.bars < material.bars / 2:
        lines.append(f"The song's drums strike in only {beat.bars} of {material.bars} bars: the fit says little.")
    lines += [f"{i + 1}. {p['name']}: {p['reason']}. Enters: {where[i]}." for i, p in enumerate(found)]
    lines.append(f'To write one, a track of its own: {{"name": "{found[0]["name"]} layer", "rhythm": "{found[0]["name"]}", '
                 '"play": [{"from": 33, "to": 49}]} (remix bars; "level" in dB if needed). It is written out for you: beside your '
                 "clap it plays no claps and halves its strokes on two and four, beside your hats no jingles, and its bus dips at "
                 "2.8 kHz. Do not set swing or groove on it.")
    missing = {v: w for p in found for v, w in rhythms.stand_ins(p["name"]).items()}
    lines.append("Stand-ins: " + ("; ".join(sorted(set(missing.values()))) or "none") + ". Missing recordings: " + NO_RECORDING + ".")
    return "\n".join(lines)
