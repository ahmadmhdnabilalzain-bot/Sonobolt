"""Which of the played rhythms (``rhythms``) go on a song, where they enter, and how they stay out of the clap's and the hats' way.

Two doors. ``tool(material, style, origin)`` reads the song and proposes one to three, each with a reason. A score then
holds a short track, ``{"name": "gulf", "rhythm": "khaliji", "play": [{"from": 33, "to": 49}]}``, and ``written_out(score)``
turns it into the stroke tracks and their bus before the score is checked.

What is read of the song: where its drum part strikes, low and middle, in 48 places a bar (so sixteenths and triplets both
have places). A rhythm fits when its own strokes lie there (the correlation of the two) and no plain western beat explains
the drums as well; when none does, the drums strike in under 32 bars (or half of a short part), or the two halves of the
song read differently, none is proposed. The words' script and the
maqam only order what fits. Every threshold and figure is judgement, set on made loops (DJAI-696). A script cannot tell a
Gulf singer from an Egyptian one: pass ``origin`` when it is known. Nothing here has been heard by anybody.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.signal import butter, sosfiltfilt

from . import rhythms, sound_registry

PLACES = 48
BANDS = (("lowpass", 150), ("bandpass", [700, 3500]))      # the drum's body; tek, slap, snare and clap, without the hats
LOW_VOICES, HIGH_VOICES = ("dum", "ghe", "dagga", "tabl"), ("tek", "na", "tilli")
DUM_HIGH = 0.5                  # a dum's attack is heard in the middle band too
MIN_FIT, OVER_WESTERN = 0.7, 0.05
MIN_BARS = 32                   # bars with drums that are enough to read, however long the song; half the part if that is less
# beats of western pop, (low, middle) places of 48: where one of them explains the drums, nothing regional does
WESTERN = {"four on the floor": ((0, 12, 24, 36), (12, 36)), "a backbeat": ((0, 24), (12, 36)),
           "a pop beat": ((0, 24, 30), (12, 36)), "a half-time beat": ((0, 30), (24,))}
# what each origin adds when ordering the rhythms that fit; our judgement
ORIGINS = {"khaleeji": {"khaleeji": 0.2, "arabic": 0.05}, "arabic": {"arabic": 0.15, "khaleeji": 0.1},
           "egyptian": {"arabic": 0.2}, "iraqi": {"arabic": 0.1, "khaleeji": 0.1}, "desi": {"desi": 0.2}}
STYLES = {"amapiano": {"khaliji": 0.1, "maqsum": 0.1, "keherwa": 0.05},          # our judgement
          "afro_house": {"maqsum": 0.12, "saidi": 0.1, "malfuf": 0.08},
          "club": {"maqsum": 0.12, "khaliji": 0.1, "malfuf": 0.08, "bhangra": 0.1},
          "house": {"maqsum": 0.1, "malfuf": 0.1},
          "reggaeton": {"maqsum": 0.1, "adani": 0.05}}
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
    of: int                      # bars of the drum part
    halves: tuple = ()           # the same read of the first and of the second half


def read_beat(drums: np.ndarray, rate: int, bpm: float, halved: bool = True) -> Beat:
    """Where ``drums`` (from its bar 1, at ``bpm``) strikes, over all its bars that have drums."""
    mono = np.asarray(drums, np.float64)
    mono = mono.mean(axis=1) if mono.ndim == 2 else mono
    bar, hop = 4 * 60.0 / bpm * rate, max(rate // 1000, 1)
    whole = int(round(len(mono) / bar))
    found, per_bar = [], np.zeros(whole + 1)
    for kind, hz in BANDS:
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
    cut = int(round(whole // 2 * bar))
    halves = tuple(read_beat(part, rate, bpm, False) for part in (mono[:cut], mono[cut:])) if halved and whole >= 2 else ()
    return Beat(low / max(low.sum(), 1e-12), high / max(high.sum(), 1e-12),
                float(threes / (threes + sixteenths)) if threes + sixteenths > 1e-9 else 0.0, bars, whole, halves)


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
    """The correlation of two bars' places: a beat that strikes everywhere is alike to nothing."""
    a, b = a - a.mean(), b - b.mean()
    norm = float(np.linalg.norm(a) * np.linalg.norm(b))
    return float(a @ b) / norm if norm > 1e-12 else 0.0


def _shape(r: rhythms.Rhythm) -> tuple[np.ndarray, np.ndarray]:
    return _template(r, LOW_VOICES), _template(r, HIGH_VOICES) + DUM_HIGH * _template(r, ("dum",))


def fits(beat: Beat) -> tuple[dict[str, float], str, float]:
    """How well each rhythm's strokes lie where the song's drums strike (1: the same), and the western beat that fits them
    best with its figure."""
    low, high = _spread(beat.low), _spread(beat.high)
    of = lambda a, b: (_alike(low, a) + _alike(high, b)) / 2
    at = lambda places: _spread(np.isin(np.arange(PLACES), places).astype(float))
    western = {name: of(at(a), at(b) + DUM_HIGH * at(a)) for name, (a, b) in WESTERN.items()}
    best = max(western, key=western.get)
    return {name: of(*_shape(r)) for name, r in rhythms.RHYTHMS.items()}, best, western[best]


def _enough(beat: Beat) -> bool:
    return bool(beat.bars) and beat.bars >= min(MIN_BARS, beat.of / 2)


def _unfit(beat: Beat) -> str:
    """Why these drums, read as a whole, carry no rhythm, or ""."""
    if not _enough(beat):
        return f"the song's drums strike in only {beat.bars} of {beat.of} bars: too little to read a rhythm from"
    found, western, of_western = fits(beat)
    name = max(found, key=found.get)
    as_well = found[name] <= of_western + OVER_WESTERN
    said = f"{western}, a western beat, explains the drums as well ({of_western:.2f}) as {name} does ({found[name]:.2f})"
    if as_well and of_western >= MIN_FIT:
        return said
    if found[name] < MIN_FIT:
        return f"no rhythm's strokes lie where the drums strike (best: {name}, fit {found[name]:.2f}; {MIN_FIT} is needed)"
    return said if as_well else ""


def reading(beat: Beat) -> str:
    """The one rhythm these drums carry, or "none"."""
    if _unfit(beat):
        return "none"
    found = fits(beat)[0]
    return max(found, key=found.get)


def why_none(beat: Beat) -> str:
    """Why nothing is proposed for these drums, or "" when something is. A song read twice, from its first and from its
    second half, has to come out the same; where both halves can be read and do not, nothing is trusted."""
    if said := _unfit(beat):
        return said
    if beat.halves and all(_enough(h) for h in beat.halves):
        first, second = (reading(h) for h in beat.halves)
        if first != second:
            return f"the two halves of the song read differently ({first}, then {second}): nothing to trust"
    return ""


def propose(beat: Beat, bpm: float, style: str = "", origin: str = "", count: int = 3) -> list[dict]:
    """One to ``count`` rhythms that fit the song's drums, best first: ``{"name", "family", "score", "fit", "reason"}``;
    none when ``why_none`` says so. The second and third are only given when they strike differently."""
    if origin and origin not in ORIGINS:
        raise ValueError(f"origin {origin!r}: one of {', '.join(ORIGINS)}, or leave it out")
    if why_none(beat):
        return []
    found, _, of_western = fits(beat)
    rated = []
    for name, r in rhythms.RHYTHMS.items():
        fit = found[name]
        if fit < MIN_FIT or fit <= of_western + OVER_WESTERN or (r.family == "desi" and origin != "desi"):
            continue
        of_style = STYLES.get(style, {}).get(name, 0.0)
        total = fit + ORIGINS.get(origin, {}).get(r.family, 0.0) + of_style / 2
        why = [f"{r.family}, {r.words}", f"fit {fit:.2f} with the song's own drums (1: the same places; western beats {of_western:.2f})",
               f"origin {origin}" if origin else "origin not told"]
        if of_style:
            why.append(f"suits {style} (judgement)")
        if beat.halves and not all(_enough(h) for h in beat.halves):
            why.append("a suggestion, seen in one half only")
        rated.append({"name": name, "family": r.family, "score": round(total, 3), "fit": round(fit, 2), "reason": "; ".join(why)})
    rated.sort(key=lambda p: -p["score"])
    shape = lambda name: np.concatenate(_shape(rhythms.RHYTHMS[name]))
    out = rated[:1]
    for p in rated[1:]:
        if len(out) < count and all(_alike(shape(p["name"]), shape(q["name"])) < 0.9 for q in out):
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
    beat = read_beat(heard, material.rate, material.bpm) if len(heard) else Beat(np.zeros(PLACES), np.zeros(PLACES), 0.0, 0, material.bars)
    origin = origin or origin_of(material.words, material.maqam)
    found = propose(beat, material.bpm, style, origin, min(max(int(count), 1), 3))
    if not found:
        return (f"No rhythm proposed: {why_none(beat) or 'only a desi rhythm fits, and the song is not called desi'}. "
                "Words' origin: " + (origin or "not told") + ". A rhythm can still be written by name (your judgement, unheard).")
    where = ("chorus and drop", "verse and break", "the last chorus or drop, on top")
    lines = ["RHYTHMS for this song, chosen by rules; nobody has heard them. A suggestion, never a must: you decide the drums."]
    lines += [f"{i + 1}. {p['name']}: {p['reason']}. Enters: {where[i]}." for i, p in enumerate(found)]
    lines.append(f'To write one, a track of its own: {{"name": "{found[0]["name"]} layer", "rhythm": "{found[0]["name"]}", '
                 '"play": [{"from": 33, "to": 49}]} (remix bars; "level" in dB if needed). It is written out for you: beside your '
                 "clap it plays no claps and halves its strokes on two and four, beside your hats no jingles, and its bus dips at "
                 "2.8 kHz. Do not set swing or groove on it.")
    missing = {v: w for p in found for v, w in rhythms.stand_ins(p["name"]).items()}
    lines.append("Stand-ins: " + ("; ".join(sorted(set(missing.values()))) or "none") + ". Missing recordings: " + NO_RECORDING + ".")
    return "\n".join(lines)
