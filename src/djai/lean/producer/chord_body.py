"""A chord part for a drop where nothing plays the song's chords (the lead's ask of 2 January 2027): drops that the singer
or chops lead were left with a hole at 400 to 1000 Hz. The hole is read on the drop's parts as the gate reads a finished
file: how far the third octaves 400 to 1000 Hz lie under the released recordings' 10th percentile, added up. Where it is
``HOLE_LEAST_DB`` or more, and no chord part with a rhythm of its own plays there, one is written:

* the chords are the score's own, the rhythm is the style's own chord pattern, ducked under the kick as the style ducks
  chords;
* where somebody sings, the part is cut above 1500 Hz and gives way to the voice by up to 12 dB, and its level is one at
  which, in the finished balance, his clarity (``voice_out.clarity``) is no more than 0.03 lower than without the part,
  and the part lies 4 dB under him at 300 to 4000 Hz in every sung bar; what is then left of the hole is a remark;
* the sound is a recording where one does the job, and a made sound only where none does; among those that do it about
  equally well the song picks, so two songs do not get the same one;
* with quarter tones in the song's tune only root, fifth and octave are struck;
* the level comes from the hole: the least that closes it and brings ``third_octaves`` to 35 or under, and never so much
  that the part is as loud as what leads. In house a drop the singer leads has the part even without a hole, then no more
  than ``PRESENT_UNDER_DB`` under the singer.

Where a rhythmic chord part already plays and the hole is still there, its level is raised (at most ``RAISE_MOST_DB``);
a second part is added only where that does not close it.

``choose`` answers for one drop, ``for_render`` for every drop of a render, ``apply`` writes an answer into a score and
``settle`` does all of it, keeping the change only where the limiter allows it (``lead_level.limiter_allows``). Run it after
the lead's level and before the loudness. Limits: the figure is of level by third octaves and says nothing about whether
the part suits the song; nobody has heard a choice."""
from __future__ import annotations

import copy
import hashlib

import numpy as np
from scipy.signal import butter, sosfilt

from . import engineer, lead_level, passage, pattern_tools, sound_registry, standards, styles, tone_sets, voice_out

RATE = lead_level.RATE
NAME = "chord body"
HOLE_BANDS = (400.0, 1000.0)       # the third octaves centred from here to here
HOLE_LEAST_DB, HOLE_LEFT_DB = 3.0, 1.0        # summed dB under the releases' 10th percentile: a hole, and closed
TONE_MOST_DB = 35.0                # the gate's third_octaves row
UNDER_LEAD_DB = 1.0                # the part stays this far under what leads, each measured while it plays
BODY_HZ = (300.0, 1000.0)
MOSTLY = 0.5                       # a sound with this share of its power in BODY_HZ is a body
ALWAYS = ("house",)                # a drop the singer leads has the part, hole or not: the house file's rule
PRESENT_UNDER_DB = 10.0            # and there it is no more than this under the singer
NEAR_DB = 1.5                      # candidates this close to the best are as good: the song picks
GAINS = tuple(np.arange(-18.0, 12.1, 1.5).round(1).tolist())
RAISE_MOST_DB = 4.0
CLOSE_ENOUGH_DB = 0.5              # a raise that leaves no more than this over the aim needs no second part
RECORDED_TRIED, MADE_TRIED = 4, 2
REGISTERS = (("C3", "C5"), ("G3", "E5"))
# per style: recordings first where one fits the music, then made sounds
BODIES = {
    "house": (("keys.house_piano", "piano.house", "epiano.wurli", "strings.stabs", "keys.tine"),
              ("keys.organ_stab", "keys.organ", "stab.deep")),
    "club": (("piano.house", "piano.grand", "strings.stabs", "guitar.muted", "epiano.rhodes"),
             ("keys.organ", "stab.brass", "stab.deep")),
    "afro_house": (("guitar.muted", "guitar.nylon", "strings.pizz", "epiano.rhodes", "mallet.vibes"),
                   ("keys.epiano", "keys.organ_deep")),
    "amapiano": (("epiano.rhodes", "epiano.wurli", "keys.tine", "keys.grand"), ("keys.organ_deep", "keys.epiano")),
    "reggaeton": (("latin.tres", "guitar.steel", "guitar.nylon", "keys.house_piano", "piano.house"), ("keys.piano",)),
    "future_rave": (("piano.house", "strings.stabs"), ("stab.saw", "stab.noise", "stab.brass")),
}
PATTERN_WORDS = {"house": ("off-beat",), "club": ("stabs",), "afro_house": ("three three two", "stabs"),
                 "amapiano": ("pushed",), "reggaeton": ("dembow",), "future_rave": ("pumped",)}
# where a singer sings: the part gives way to him, all of it, and above ``LOW_PASS_HZ`` it is cut, so that 1 to 4 kHz is his
SINGING = {"kind": "dynamic_eq", "shape": "band", "hz": 100, "top_hz": 8000, "range_db": 12.0, "ratio": 20.0,
           "threshold_db": -30.0, "attack_ms": 5, "release_ms": 120}
LOW_PASS_HZ = 1500
CLEAR_LOSS, CLEAR_LEAST = 0.03, 0.50      # ``voice_out.clarity`` with the part against without it
CLEAR_MARGIN = 0.01                        # held back for the estimate: the finished mix lost a little more than it said
UNDER_SINGER_DB, SINGER_HZ = 4.0, (300.0, 4000.0)  # and in every sung bar the part lies this far under him there
SUNG_DB = 15.0                     # a bar is sung where he sounds within this of his loudest bar


# ------------------------------------------------------------------------------------------------ the figure
def _windows(x: np.ndarray, rate: int) -> list[slice]:
    """The loud passages the gate reads: the loudest quarter of the 8 s windows every 4 s, at least three."""
    size, hop = 8 * rate, 4 * rate
    starts = range(0, max(len(x) - size, 0) + 1, hop)
    loud = sorted(starts, key=lambda a: -float(np.mean(x[a:a + size] ** 2)))[:max(len(starts) // 4, 3)]
    return [slice(a, a + size) for a in loud]


def _figures(x: np.ndarray, rate: int, windows: list[slice]) -> tuple[float, float]:
    """``(hole, third_octaves)`` of ``(frames, 2)``, dB."""
    got = []
    for w in windows:
        left, right = (x[w, c].astype(np.float32) for c in (0, 1))
        square = float((np.mean(left.astype(np.float64) ** 2) + np.mean(right.astype(np.float64) ** 2)) / 2)
        if square > 1e-10:
            hz, power = passage.spectrum(left, rate)
            got.append(passage.thirds(hz, (power + passage.spectrum(right, rate)[1]) / 2, square))
    if not got:
        return 0.0, 0.0
    thirds, ranges = np.median(got, axis=0), np.array(standards.releases()["thirds_db"])
    under, over = np.maximum(ranges[:, 0] - thirds, 0), np.maximum(thirds - ranges[:, 2], 0)
    centres = np.array(passage.CENTRES)
    inside = (centres > HOLE_BANDS[0] * 0.95) & (centres < HOLE_BANDS[1] * 1.05)
    return float(under[inside].sum()), float((under + over).sum())


def _excess(hole: float, tone: float) -> float:
    return max(tone - TONE_MOST_DB, 0.0) + max(hole - HOLE_LEFT_DB, 0.0)


def _fill(base: np.ndarray, x: np.ndarray, rate: int, windows: list, ceiling: float, gains=GAINS, mine=None):
    """``(excess, gain, hole, third_octaves)``: the least gain of ``x`` laid over ``base`` that leaves the least excess and
    stays under ``ceiling`` (mean square). ``mine``: what ``base`` already holds of this part, when it is raised."""
    best = None
    square = _playing(x, rate)
    for gain in gains:
        factor = 10 ** (gain / 20)
        if square * factor ** 2 > ceiling and best is not None:
            break
        added = x * factor - (0 if mine is None else mine)
        hole, tone = _figures(base + added, rate, windows)
        got = (round(_excess(hole, tone), 1), float(gain), hole, tone)
        if square * factor ** 2 <= ceiling and (best is None or got[0] < best[0]):
            best = got
        if best is not None and best[0] == 0:
            break
    return best


def _playing(x: np.ndarray, rate: int) -> float:
    """Mean square while it plays: 50 ms pieces within 30 dB of its loud ones. A stab or a chopped voice is quiet on the
    average of a drop and not while it sounds."""
    size = rate // 20
    pieces = np.array([np.mean(x[a:a + size] ** 2) for a in range(0, max(len(x) - size, 0) + 1, size)])
    loud = float(np.percentile(pieces, 95)) if len(pieces) else 0.0
    return float(pieces[pieces > loud * 1e-3].mean()) if loud > 0 else float(np.mean(x ** 2))


# ------------------------------------------------------------------------------------------------ the singer
class _Singer:
    """Whether something laid beside the singer leaves him heard, in the finished balance: his tracks at the gain the
    mix gave them, against the rest of the mix."""

    def __init__(self, singer: np.ndarray, rest: np.ndarray, bpm: float, rate: int):
        self.singer, self.rest, self.rate = singer, rest, rate
        self.band = butter(4, SINGER_HZ, "bandpass", fs=rate, output="sos")
        bar = int(round(240.0 / bpm * rate))
        heard = sosfilt(self.band, singer, axis=0)
        level = [_playing(heard[a:a + bar], rate) for a in range(0, len(singer), bar)]
        # sung bars: not a tail or a bleed, which lies far under his loud ones and would hold the part to nothing
        self.bars = [(k * bar, (k + 1) * bar, x) for k, x in enumerate(level) if x > max(level) * 10 ** (-SUNG_DB / 10)]
        self.without = voice_out.clarity(singer, rest)
        self.least = None
        if self.without is not None:                    # never more than the loss, and not from over the least to under it
            self.least = self.without - (CLEAR_LOSS - CLEAR_MARGIN)
            self.least = max(self.least, CLEAR_LEAST) if self.without >= CLEAR_LEAST else self.least

    def clarity(self, added) -> float | None:
        return None if self.without is None else voice_out.clarity(self.singer, self.rest + added)

    def allows(self, part: np.ndarray, added: np.ndarray) -> bool:
        """``part``: all of the chord part; ``added``: what of it the mix does not have yet."""
        if self.without is None:
            return True
        heard = sosfilt(self.band, part, axis=0)
        under = 10 ** (-UNDER_SINGER_DB / 10)
        if any(_playing(heard[a:b], self.rate) > level * under for a, b, level in self.bars):
            return False
        return self.clarity(added) >= self.least - 1e-9

    def gains(self, x: np.ndarray, gains: tuple, mine=None) -> tuple:
        """Those of ``gains`` (rising) at which ``x`` still leaves him heard: none above the first that does not."""
        low, high = 0, len(gains)
        while low < high:
            middle = (low + high) // 2
            part = x * 10 ** (gains[middle] / 20)
            low, high = (middle + 1, high) if self.allows(part, part - (0 if mine is None else mine)) else (low, middle)
        return gains[:low]


# ------------------------------------------------------------------------------------------------ the notes
def _clip(score: dict, drop: dict):
    """The style's own chord pattern for a drop of this energy: the one its words name, else the first; None for none."""
    name = score.get("style")
    try:
        found = styles.style(name, score.get("variant")).patterns("chords", float(drop.get("energy", 0.95)))
    except (KeyError, ValueError):
        return None
    for word in PATTERN_WORDS.get(name, ()):
        if named := next((p for p in found if word in p.name), None):
            return named
    return found[0] if found else None


def _open_chord(chord: str, low: str, high: str, prev: list | None) -> list[int]:
    """Root, fifth and octave: nothing that could stand against a quarter tone."""
    root = pattern_tools._chord(chord)[0]
    floor, top = int(pattern_tools.midi(low)), int(pattern_tools.midi(high))
    first = [p for p in range(floor, top + 1) if p % 12 == root]
    if not first:
        return []
    at = min(first, key=lambda p: abs(p - (prev[0] if prev else floor + 5)))
    return [p for p in (at, at + 7, at + 12) if p <= top]


def _notes(chords: list, drop: dict, clip, low: str, high: str, open_only: bool) -> dict | None:
    """The drop's chords on the style's rhythm, as a play of notes; None where no chord is struck."""
    first, end = drop["from"], drop["to"]
    spans = pattern_tools._spans(chords, first, end)
    bars = int(np.ceil(end - first))
    notes, prev = [], None
    for bar in range(bars):
        for row in (n for n in clip.notes if n[0] - 1 == bar % clip.bars):
            at = bar * 16 + row[1] - 1
            span = next((s for s in spans if s[0] <= at < s[1]), None)
            if span is None or span[2] == "N" or at >= (end - first) * 16:
                continue
            length = min(row[2], span[1] - at)
            try:
                if open_only:
                    prev = _open_chord(span[2], low, high, prev)
                else:
                    prev = [int(pattern_tools.midi(p)) for p in pattern_tools.voice_chord(
                        span[2], "close", low, high, [pattern_tools.name(p) for p in prev] if prev else None)]
            except ValueError:
                continue
            notes += [[bar + 1, row[1], length, pattern_tools.name(p), round(float(row[3]), 2)] for p in prev]
    return {"notes": notes, "bars": bars, "from": first, "to": end} if notes else None


# ------------------------------------------------------------------------------------------------ the choice
def _card(material) -> tuple[int, bool]:
    """``(the song's number, whether its tune has quarter tones)``."""
    try:
        card = tone_sets.card(material)
        return card.number, card.quarter
    except (AttributeError, KeyError, TypeError, ValueError):
        return 0, False


def _turn(number: int, sound: str) -> str:
    return hashlib.sha256(f"{number}:{sound}".encode()).hexdigest()


def _named(score: dict) -> list[str]:
    """The sounds the style, as this score's variant plays it, wants on a drop's chords before any other (``chords.first``)."""
    try:
        return list(styles.style(score.get("style"), score.get("variant")).chords.get("first") or [])
    except (KeyError, ValueError):
        return []


def _candidates(score: dict, material, number: int) -> list[str]:
    recorded, made = BODIES.get(score.get("style"), BODIES["club"])
    known = sound_registry.sounds()
    try:
        pick = tone_sets.choose(score.get("style"), tone_sets.card(material)).get("chords")
    except (AttributeError, KeyError, TypeError, ValueError):
        pick = None
    if pick in known and known[pick].licence == "own synth" and pick not in made:
        made = (*made, pick)

    def usable(names):
        return [n for n in names if n in known and known[n].kind == "notes" and known[n].ready()]

    named = sorted(usable(_named(score)), key=lambda n: _turn(number, n))
    real = sorted(usable(n for n in recorded if n not in named), key=lambda n: _turn(number, n))
    ours = sorted(usable(n for n in made if n not in named), key=lambda n: (n != pick, _turn(number, n)))
    return named + real[:max(RECORDED_TRIED - len(named), 0)] + ours[:MADE_TRIED]


def choose(score: dict, material, drop: dict, parts: dict, rate: int = RATE, *, mix=None, play=None, like: tuple | None = None) -> dict:
    """The answer for one drop: ``{"drop", "from", "to", "leader", "hole_db", "hole_after_db", "tone", "tone_after",
    "sound", "register", "voicing", "level", "add": track or None, "move": {"track", "level_db"} or None, "key", "clear",
    "say"}``. ``clear``: where somebody sings, ``(without the part, with it)``.
    ``parts``: ``{track name: its audio in this drop, before the buses}``. ``mix``: the finished remix over the drop; with it
    the hole is read there, as the gate reads it (the master moves it by several dB), and a part is laid over it at the gain
    the parts were given. ``play(track, companions)``: the part's audio in the drop (rendered when not given, all of a drop's candidates in one
    render). ``like``:
    ``(sound, register)`` the remix already has in another drop, tried first and kept where it does as well."""
    name = str(drop.get("name") or drop.get("kind"))
    answer = {"drop": name, "from": drop["from"], "to": drop["to"], "leader": None, "hole_db": None, "hole_after_db": None,
              "tone": None, "tone_after": None, "sound": None, "register": None, "voicing": None, "level": None,
              "add": None, "move": None, "key": None, "clear": None, "say": ""}
    tracks = {t["name"]: t for t in score.get("tracks") or [] if t["name"] in parts}
    audio, groups = {}, {}
    for track_name, track in tracks.items():
        x = lead_level._both(parts[track_name])
        if np.any(np.abs(x) > 1e-5):
            audio[track_name] = x
            groups.setdefault(lead_level._group(track), []).append(track_name)
    if not audio:
        return answer | {"say": f"{name}: nothing plays: nothing to do."}
    summed = sum(audio.values())
    base, gained = summed, 1.0
    if mix is not None:
        base = lead_level._both(mix)[:len(summed)]
        base = np.pad(base, ((0, len(summed) - len(base)), (0, 0)))
        gained = float(max(np.sum(base * summed) / np.sum(summed ** 2), 1e-3))
    windows = _windows(base, rate)
    hole, tone = _figures(base, rate, windows)
    answer |= {"hole_db": round(hole, 1), "hole_after_db": round(hole, 1), "tone": round(tone, 1), "tone_after": round(tone, 1)}
    told = f"{name}: {HOLE_BANDS[0]:g} to {HOLE_BANDS[1]:g} Hz lies {hole:.1f} dB under the releases (third_octaves {tone:.1f})"
    def square(group: str) -> float:
        found = groups.get(group)
        return _playing(sum(audio[n] for n in found), rate) if found else 0.0

    leader = max(("voice", "lead"), key=square)
    leader = leader if square(leader) > 0 else "drums"
    answer["leader"] = leader
    ceiling = (square(leader) or _playing(summed, rate)) * 10 ** (-UNDER_LEAD_DB / 10) * gained ** 2      # in mix terms

    voice = max(groups.get("voice", []), key=lambda n: float(np.mean(audio[n] ** 2)), default=None)
    singer = None
    if voice:                                           # the singer as the finished mix has him
        sung = sum(audio[n] for n in groups["voice"]) * gained      # before the master; ``for_render`` checks after it
        singer = _Singer(sung, base - sung, float(score.get("bpm") or 124.0), rate)
        singer = singer if singer.without is not None else None

    struck = [n for n in groups.get("chords", []) if "sound" in tracks[n] and not tracks[n]["sound"].startswith("pad.")]
    present = score.get("style") in ALWAYS and leader == "voice" and not struck
    if hole < HOLE_LEAST_DB and not present:
        return answer | {"say": f"{told}: no hole: no part added."}
    tried = ""
    if struck:                                          # first its level: a second part only where that is not enough
        main = max(struck, key=lambda n: float(np.mean(audio[n] ** 2)))
        gains = tuple(np.arange(0.0, RAISE_MOST_DB + 0.1, 0.5).round(1).tolist())
        mine = audio[main] * gained
        if singer:
            gains = singer.gains(mine, gains, mine=mine) or (0.0,)
        got = _fill(base, mine, rate, windows, max(ceiling, _playing(mine, rate)), gains, mine=mine)
        if got is not None and got[0] <= CLOSE_ENOUGH_DB and got[1] > 0:
            _, gain, after, tone_after = got
            return answer | {"move": {"track": main, "level_db": gain}, "sound": tracks[main]["sound"], "level": gain,
                             "hole_after_db": round(after, 1), "tone_after": round(tone_after, 1),
                             "say": f"{told}: {main} already plays the chords: raised {gain:g} dB, to a hole of {after:.1f} "
                                    f"(third_octaves {tone_after:.1f})."}
        tried = f" {main} plays chords there, and raising it is not enough."
    chords = score.get("chords")
    if not chords:
        return answer | {"say": f"{told}: the score names no chords: no part can be written."}
    clip = _clip(score, drop)
    if clip is None:
        return answer | {"say": f"{told}: the style has no chord pattern for this drop: no part written."}
    number, quarter = _card(material)
    kick = [t for t in score.get("tracks") or [] if t["name"] in audio and lead_level._role(t) == "kick"]
    companions = kick + ([tracks[voice]] if voice else [])
    known = sound_registry.sounds()
    made: dict = {}                                     # (sound, register) -> its audio

    def written_track(sound_name: str, register: tuple) -> dict | None:
        sound = known[sound_name]
        low, high = register
        if sound.low > pattern_tools.midi(low) + 7 or sound.high < pattern_tools.midi(high) - 7:
            return None
        written = _notes(chords, drop, clip, low, high, quarter)
        if written is None:
            return None
        track = {"name": f"{NAME} {name}", "sound": sound_name, "role": "chords", "play": [written]}
        return _giving_way(score, track, voice) if voice else track

    def listen(names: list) -> None:
        """Every one of these sounds in both registers, in one render (the renderer's own time is paid once)."""
        tracks = {(n, r): t for n in names for r in REGISTERS if (n, r) not in made and (t := written_track(n, r))}
        if play is not None:
            made.update({key: play(track, companions) for key, track in tracks.items()})
        elif tracks:
            apart = {key: track | {"name": f"{NAME} {k}"} for k, (key, track) in enumerate(tracks.items())}
            got = lead_level.heard_many(score, [*companions, *apart.values()], material, drop)
            made.update({key: got[track["name"]] for key, track in apart.items()})

    def trial(sound_name: str, register: tuple) -> dict | None:
        if (sound_name, register) not in made:
            return None
        track = written_track(sound_name, register)
        x = lead_level._both(made[sound_name, register])[:len(base)]
        x = np.pad(x, ((0, len(base) - len(x)), (0, 0))) * gained
        total = lead_level._band_power(x, rate, 0.0, rate)
        if total <= 0:
            return None
        gains = singer.gains(x, GAINS) if singer else GAINS
        if not gains:
            return None                                 # at no level does this leave the singer heard
        held = len(gains) < len(GAINS)
        if present:
            floor = 10 * np.log10(square("voice") * gained ** 2 / _playing(x, rate)) - PRESENT_UNDER_DB
            gains = tuple(g for g in gains if g >= floor) or gains[-1:]
        got = _fill(base, x, rate, windows, ceiling, gains)
        if got is None:
            return None
        share = lead_level._band_power(x, rate, *BODY_HZ) / total
        clear = singer.clarity(x * 10 ** (got[1] / 20)) if singer else None
        return {"excess": got[0], "gain": got[1], "hole": got[2], "tone": got[3], "share": share, "track": track,
                "clear": clear, "held": bool(singer) and held,
                "sound": sound_name, "register": register}

    found, order = [], _candidates(score, material, number)
    named = _named(score)
    if like:                                            # one remix, one chord sound: the other drop's first, after the variant's own
        ahead = [n for n in order if n in named and like[0] not in named]
        order = [*ahead, like[0], *(n for n in order if n != like[0] and n not in ahead)]
    for at, sound_name in enumerate(order):
        if (sound_name, REGISTERS[0]) not in made and (sound_name, REGISTERS[1]) not in made:
            listen([sound_name] if like and at == 0 else order[at:])
        first, then = REGISTERS if not like or sound_name != like[0] else sorted(REGISTERS, key=lambda r: r != like[1])
        one = trial(sound_name, first)
        if one is None or one["excess"] > 0 or one["share"] < MOSTLY:            # try the other register before judging it
            other = trial(sound_name, then)
            one = min((o for o in (one, other) if o), key=lambda o: (o["excess"], -o["share"]), default=None)
        if not one:
            continue
        found.append(one)
        if sound_name in named and one["excess"] <= CLOSE_ENOUGH_DB:   # the variant's own sound does the job: the others are not asked
            found = [one]
            break
        if like and sound_name == like[0] and one["excess"] <= NEAR_DB:
            found = [one]
            break
        # the list is in the song's order, so the first recording that does the whole job is the song's pick
        if one["excess"] <= 0 and one["share"] >= MOSTLY and known[sound_name].licence != "own synth":
            break
    if not found:
        why = "no chord sound is ready that can play it" + (" and still leave the singer heard" if singer else "")
        return answer | {"say": f"{told}: {why}: no part added."}
    least = min(o["excess"] for o in found)
    good = [o for o in found if o["excess"] <= least + NEAR_DB]
    good = [o for o in good if o["sound"] in named] or good      # the variant's own, where it does as well as the best
    good = [o for o in good if o["share"] >= MOSTLY] or good
    good = [o for o in good if known[o["sound"]].licence != "own synth"] or good
    best = min(good, key=lambda o: _turn(number, o["sound"]))
    real = known[best["sound"]].licence != "own synth"
    voicing = "root, fifth, octave" if quarter else "close"
    level = round(best["gain"], 1)
    say = (f"{told}:{tried} {best['sound']} ({'a recording' if real else 'made by computer'}) strikes the song's chords on "
           f"\"{clip.name}\", {best['register'][0]} to {best['register'][1]}, {voicing}, at {level:+g} dB; {100 * best['share']:.0f} % "
           f"of it lies at {BODY_HZ[0]:g} to {BODY_HZ[1]:g} Hz. Hole {best['hole']:.1f}, third_octaves {best['tone']:.1f}.")
    clear = None
    if singer:
        clear = (round(singer.without, 2), round(best["clear"], 2))
        say += (f" It gives way while {voice} sings and is cut above {LOW_PASS_HZ:g} Hz; his clarity {clear[0]:.2f} without "
                f"it, {clear[1]:.2f} with it.")
        if singer.without < CLEAR_LEAST:
            say += f" A remark: he is under {CLEAR_LEAST:g} without the part already."
    if best["excess"] > CLOSE_ENOUGH_DB:
        say += (" A remark: the hole is not all closed, any louder would cover the singer." if best["held"]
                else f" Not closed: kept under what leads ({leader}).")
    return answer | {"sound": best["sound"], "register": best["register"], "voicing": voicing, "level": level,
                     "add": best["track"] | {"level": level}, "key": voice, "clear": clear, "hole_after_db": round(best["hole"], 1),
                     "tone_after": round(best["tone"], 1), "say": say}


def _giving_way(score: dict, track: dict, voice: str) -> dict:
    """The track with the style's usual chain for chords and after it a low-pass and a give-way to ``voice``."""
    one = copy.deepcopy({**score, "tracks": [copy.deepcopy(track)], "buses": {}})
    engineer._device(one, track["name"], "chords", "eq")["lowpass"] = LOW_PASS_HZ
    step = engineer._device(one, track["name"], "chords", "dynamic_eq")
    step |= {k: v for k, v in SINGING.items() if k != "kind"} | {"key": voice}
    return one["tracks"][0]


# ------------------------------------------------------------------------------------------------ over a remix
def _stems_of(score: dict, material, drop: dict):
    """``stems(names)``: those tracks alone over the drop at the levels of the whole, as the finished mix of ``score`` has
    them."""
    from .render import Stem, render     # the renderer imports much

    span = (drop["from"], drop["to"])
    master = render(score, material, span).report["master"]
    return lambda names: render(score, material, span, stem=Stem(frozenset(names), master, False)).mix


def _held(score: dict, answer: dict, stems, rate: int) -> dict:
    """``answer`` tried in the finished balance: the level of the part (or of the raise) is taken down until the singer keeps
    his clarity and stays over it in every sung bar; no part where no level does that. ``stems``: ``_stems_of`` the score
    with the answer written in. The figures ``choose`` went by were read before the master, and came out up to 0.04 kind."""
    part = (answer["add"] or {}).get("name") or answer["move"]["track"]
    new = apply(score, answer)
    voices = {t["name"] for t in new["tracks"] if lead_level._group(t) == "voice"}
    if not voices:
        return answer
    singer, mine = lead_level._both(stems(voices)), lead_level._both(stems({part}))
    rest = lead_level._both(stems({t["name"] for t in new["tracks"]} - voices - {part}))
    old = mine * 10 ** (-answer["level"] / 20) if answer["move"] else 0 * mine        # what was there before the answer
    heard = _Singer(singer, rest + old, float(score.get("bpm") or 124.0), rate)
    if heard.without is None:
        return answer
    least = -answer["level"] if answer["move"] else -18.0
    steps = [round(float(d), 1) for d in np.arange(0.0, least - 1e-9, -1.5)]
    for less in steps:
        now = mine * 10 ** (less / 20)
        if heard.allows(now, now - old):
            break
    else:
        return answer | {"add": None, "move": None, "level": None, "clear": (round(heard.without, 2), round(heard.without, 2)),
                         "say": answer["say"] + " In the finished balance no level leaves the singer clear enough: taken out."}
    level = round(answer["level"] + less, 1)
    clear = (round(heard.without, 2), round(heard.clarity(now - old), 2))
    said = f" In the finished balance: {level:+g} dB, his clarity {clear[0]:.2f} without it, {clear[1]:.2f} with it."
    out = answer | {"level": level, "clear": clear, "say": answer["say"] + said}
    if answer["add"]:
        return out | {"add": answer["add"] | {"level": level}}
    return out | {"move": answer["move"] | {"level_db": level}}


def for_render(score: dict, rendered, material=None, *, play=None, like: tuple | None = None) -> list[dict]:
    """One answer per drop of a finished render. Where somebody sings, the part is then heard once in the finished remix and
    held there to the singer's bounds (``_held``). ``like``: ``(sound, register)`` of a drop read before, by itself."""
    out = []
    for kind, name, a, b in standards.sections(score, rendered):
        if kind != "drop":
            continue
        drop = next(s for s in score["sections"] if s["kind"] == "drop" and (s.get("name") or s["kind"]) == name)
        parts = {n: x[a:b] for n, x in rendered.tracks.items()}
        answer = choose(score, material, drop, parts, rendered.rate, mix=rendered.mix[a:b], play=play, like=like)
        if like is None and answer["add"]:
            like = (answer["sound"], answer["register"])
        if material is not None and play is None and (answer["add"] and answer["key"] or answer["move"]):
            answer = _held(score, answer, _stems_of(apply(score, answer), material, drop), rendered.rate)
        out.append(answer)
    return out


def apply(score: dict, answer: dict) -> dict:
    """A copy of ``score`` with the answer written in: the new track, or the level of the one that plays the chords."""
    out = copy.deepcopy(score)
    if added := answer.get("add"):
        if not any(t["name"] == added["name"] for t in out["tracks"]):
            out["tracks"].append(copy.deepcopy(added))
    if move := answer.get("move"):
        if not engineer._section_level(out, move["track"], [(answer["from"], answer["to"])], move["level_db"]):
            engineer._level(out, move["track"], move["level_db"])
    return out


def settle(score: dict, rendered, material, *, render_it=None, play=None) -> tuple[dict, object, list[dict]]:
    """``(score, render, answers)``: every drop's answer written in, rendered again and kept where the limiter allows it,
    else undone with the reason (``"kept"``)."""
    answers = for_render(score, rendered, material, play=play)
    new = score
    for answer in answers:
        new = apply(new, answer)
    if new == score:
        return score, rendered, [a | {"kept": False} for a in answers]
    if render_it is None:
        from .render import render as render_it
    again = render_it(new, material)
    before, after = lead_level._limiting(rendered), lead_level._limiting(again)
    if lead_level.limiter_allows(before, after):
        return new, again, [a | {"kept": bool(a["add"] or a["move"])} for a in answers]
    why = f"the limiter would take {after:.1f} dB, over {standards.standard('limiting')['high']:g}"
    return score, rendered, [a | {"kept": False, "say": a["say"] + (f" Undone: {why}." if a["add"] or a["move"] else "")}
                             for a in answers]
