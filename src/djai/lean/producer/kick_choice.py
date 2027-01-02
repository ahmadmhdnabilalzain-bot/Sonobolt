"""Which kick, and how it is set (DJAI-711, row 3 of docs/PRODUCER-MISSING.md).

    python -m djai.lean.producer.kick_choice "G minor" [--bpm 125] [--style club] [--bass bass.sub]

From the key, the chords, the tempo and the style: the style's kick, tuned to the note of the home chord nearest 54 Hz
within 38 to 66 Hz (``note_for`` and ``judge_note`` are the one rule for notes), its click, body and length checked
on the hit itself, lined up in phase with the bass note under it and set in level against that bass. A kick without an
audible click, without a body, ringing over the next beat or outside 38 to 66 Hz is refused in words; one off the chord
is said, not refused.

The click target is the one measured on a released kick the owner likes (2 to 6 kHz holding about -25 dB of the hit);
the other limits are our own. **Measured only: none of it says the kick sounds right.**
"""
from __future__ import annotations

import argparse
import re
import sys
from collections.abc import Sequence

import numpy as np
from scipy.signal import butter, sosfiltfilt

from . import drum_kits, drum_maker, sound_registry
from . import score as score_words

NAMES = ("C", "Db", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B")
_PC = {**{n: i for i, n in enumerate(NAMES)}, "C#": 1, "D#": 3, "Gb": 6, "G#": 8, "A#": 10, "Cb": 11, "B#": 0, "E#": 5, "Fb": 4}
RATE = 44100
KIT = {"club": "club", "house": "house", "afro_house": "afro", "amapiano": "amapiano", "reggaeton": "reggaeton", "khaleeji": "khaleeji"}
MADE = {"club": "punch", "house": "house", "afro": "afro", "amapiano": "amapiano", "reggaeton": "reggaeton", "khaleeji": "punch"}
MIN_CLICK_DB = {"club": -33.0, "house": -33.0, "afro": -37.0, "amapiano": -40.0, "reggaeton": -33.0, "khaleeji": -33.0}
# Hz. The outer limits and the clicks (-23 to -33 dB) are as read from seven released remixes (bodies at 38 to 60 Hz, one
# of them no note of its key); each style's own range is our choice inside them and only says what is worth a look.
LIMITS_HZ = (38.0, 66.0)
RANGES = {"club": (45.0, 62.0), "house": (43.0, 62.0), "afro": (38.0, 62.0), "amapiano": (38.0, 62.0), "reggaeton": (45.0, 66.0),
          "khaleeji": (45.0, 62.0)}
# where released kicks gather: five released bodies at 47, 48, 54, 54 and 60 Hz. The one Afro house example is steady at
# 39 Hz, but in its bass part: the kick's tail or a held bass note, not known. So Afro house has no centre of its own.
CENTRE_HZ = 54.0
SUSTAIN = drum_kits.SUSTAIN
CLICK = {"club": 0.35, "house": 0.35, "afro": 0.25, "amapiano": 0.12, "reggaeton": 0.35, "khaleeji": 0.35}
BODY_DB = -20.0         # the low band's level 100 ms after the strike, against its loudest
NEXT_DB = -18.0         # and just before the next beat
OVER_DB = 3.0           # the kick's low peak over the bass's
BASS_UNDER_DB = 10.0    # what the bass line must lie under the kick while the kick's body sounds
# rendered through the studio, kick and sub bass landed 1.6 to 1.9 dB short of the estimate: its loudness counts a low bass
# as quieter than plain RMS does
RENDERER_DB = 1.7


def pitch_class(name: str) -> int:
    return _PC[name]


def _chord(name: str) -> tuple[int, int, int]:
    """Root, third, fifth (pitch classes) of "G minor", "Bbm7", "F#dim", "Eb"."""
    m = re.match(r"\s*([A-G](?:#|b)?)\s*(.*)", name)
    if not m or m[1] not in _PC:
        raise ValueError(f"no key or chord is called {name!r}")
    root, rest = _PC[m[1]], m[2].lower()
    third = 3 if rest.startswith(("min", "dim")) or (rest.startswith("m") and not rest.startswith("maj")) else 4
    fifth = 6 if rest.startswith("dim") else 7
    return root, (root + third) % 12, (root + fifth) % 12


def triad(key: str) -> set[int]:
    return set(_chord(key))


def home(chords: Sequence) -> str | None:
    """The chord that holds the most bars of ``[[bar, name], ...]``."""
    held: dict[str, float] = {}
    rows = sorted(chords, key=lambda c: c[0])
    for i, (bar, name) in enumerate(rows):
        held[name] = held.get(name, 0.0) + max((rows[i + 1][0] - bar) if i + 1 < len(rows) else 1.0, 0.0)
    return max(held, key=held.get) if held else None


def kick_range(style: str) -> tuple[float, float]:
    """Where a kick's body lies in this style, Hz."""
    return RANGES.get(KIT.get(style, style), RANGES["club"])


def _within(pc: int, low: float, high: float) -> float | None:
    """The frequency of pitch class ``pc`` between ``low`` and ``high`` (D#1 38.9 Hz to C2 65.4), or None."""
    return next((hz for m in range(27, 37) if m % 12 == pc and low <= (hz := 440 * 2 ** ((m - 69) / 12)) <= high), None)


def note_for(key: str, chords: Sequence = (), style: str = "club") -> tuple[float, str]:
    """``(Hz, name)`` of the kick: the note of the home chord (root, third or fifth) within 38 to 66 Hz that lies nearest
    54 Hz. One rule for every ``style``. A third a loud chord does not hold is taken too; ``judge_note`` says it, by the style's range."""
    notes = [(hz, NAMES[pc]) for pc in _chord(home(chords) or key) if (hz := _within(pc, *LIMITS_HZ))]
    return min(notes, key=lambda note: abs(np.log2(note[0] / CENTRE_HZ)))


def judge_note(hz: float, key: str, chords: Sequence = (), style: str = "club", loud: Sequence[str] = ()) -> tuple[str | None, str | None]:
    """``(what is wrong, what is worth a look)`` with a kick whose body sounds at ``hz``; one rule for the chooser, the
    checks and the gate. Wrong: outside 38 to 66 Hz. Worth a look: outside the style's range, no note of the home chord,
    or its third where a loud chord does not hold it (released kicks do each of these)."""
    if not LIMITS_HZ[0] - 0.5 <= hz <= LIMITS_HZ[1] + 0.5:
        return f"the kick sounds at {hz:.0f} Hz, outside {LIMITS_HZ[0]:g} to {LIMITS_HZ[1]:g} Hz where released kicks lie", None
    chord = home(chords) or key
    root, third, fifth = _chord(chord)
    pc = int(round(12 * np.log2(hz / 440) + 69)) % 12
    low, high = kick_range(style)
    doubts = []
    if not low - 0.5 <= hz <= high + 0.5:
        doubts.append(f"{hz:.0f} Hz is outside the {low:g} to {high:g} Hz of {style}")
    if pc not in (root, third, fifth):
        doubts.append(f"{hz:.0f} Hz ({NAMES[pc]}) is not a note of {chord}")
    elif pc == third and any(third not in triad(c) for c in loud):
        doubts.append(f"{NAMES[pc]} is the third of {chord}, and a chord of a loud section does not hold it")
    return None, "; ".join(doubts) or None


def _mono(x: np.ndarray) -> np.ndarray:
    return np.asarray(x, np.float64) if x.ndim == 1 else np.asarray(x, np.float64).mean(axis=1)


def _band(x, rate, low, high):
    return sosfiltfilt(butter(4, [low, high], "bandpass", fs=rate, output="sos"), np.concatenate((x, np.zeros(rate // 5))))


def measure(x: np.ndarray, rate: int, bpm: float) -> dict:
    """``hz`` (the strongest low partial of the body), ``click_db`` (2 to 6 kHz of the whole hit), ``body_db`` (100 ms
    after the strike) and ``next_db`` (just before the next beat), both against the body's loudest."""
    x = _mono(x)
    at = int(drum_maker.strike(x, rate) * rate)
    body = x[at + rate // 25: at + rate // 4]
    spec = np.abs(np.fft.rfft(body * np.hanning(len(body)), 1 << 18)) if len(body) > 64 else np.zeros(2)
    hz = np.fft.rfftfreq(1 << 18, 1 / rate)
    low = np.flatnonzero((hz >= 30) & (hz < 120))
    power = np.abs(np.fft.rfft(x, max(len(x), 1 << 16))) ** 2
    f = np.fft.rfftfreq(max(len(x), 1 << 16), 1 / rate)
    env = drum_maker.envelope(_band(x, rate, 30, 200), rate)
    level = lambda frame: float(20 * np.log10(env[frame: frame + rate // 100].max(initial=0.0) / env.max() + 1e-9))
    return {"hz": float(hz[low[np.argmax(spec[low])]]) if len(body) > 64 else 0.0,
            "click_db": float(10 * np.log10(power[(f >= 2000) & (f < 6000)].sum() / power.sum() + 1e-12)),
            "body_db": level(at + rate // 10), "next_db": level(at + int((60 / bpm - 0.02) * rate))}


# The body after the strike, read as the released kicks were (the lead, 2 January 2027; two clean club kicks, on the
# finished files where no bass plays under them): full to 100 or 150 ms (-2 to -4 dB), then short and gone (-25, -57 at
# 200 ms). House, Afro house and future rave kicks have not been read. So only a remark, never a refusal.
BODY_AT_MS = (60, 100, 150, 200, 300)
BODY_THIN_DB = -6.0                     # at 100 ms
FOUR_ON_THE_FLOOR = ("club", "house", "future_rave")


def body_curve(x: np.ndarray, rate: int) -> dict[int, float | None]:
    """The low end (30 to 150 Hz, over 12 ms) of one kick at ``BODY_AT_MS`` after its strike, dB against its loudest in the
    first 80 ms; None at a place ``x`` ends before."""
    x = _mono(x)
    at, window = int(drum_maker.strike(x, rate) * rate), int(0.012 * rate)
    low = sosfiltfilt(butter(4, [30, 150], "bandpass", fs=rate, output="sos"), np.concatenate((x, np.zeros(rate // 2))))
    env = np.sqrt(np.convolve(low * low, np.ones(window) / window, mode="same"))
    top = env[at: at + int(0.08 * rate)].max() + 1e-12
    return {ms: float(20 * np.log10(env[at + ms * rate // 1000] / top + 1e-9)) if at + ms * rate // 1000 < len(x) else None
            for ms in BODY_AT_MS}


def judge_body(curve: dict, style: str) -> tuple[str | None, str | None]:
    """``(fault, remark)`` in words for a kick's ``body_curve``; there is no fault. A broken-beat style asks nothing."""
    at_100 = curve.get(100)
    if style not in FOUR_ON_THE_FLOOR or at_100 is None or at_100 >= BODY_THIN_DB:
        return None, None
    said = ", ".join(f"{-v:.0f} dB at {ms} ms" for ms, v in curve.items() if v is not None)
    return None, f"its body is thin at 100 ms (under the loudest: {said}; released club kicks are 2 to 4 dB down at 100 ms)"


def body_cure(name: str, values: dict | None, bpm: float) -> str | None:
    """For a kit kick that reads thin at 100 ms as written: what to write on the track, measured on that kick; None when it
    is not thin, is no kit's kick, or neither "sustain" nor "length" at the chooser's own values mends it."""
    sound = sound_registry.sounds().get(name)
    kit = name.removeprefix("kit.").removesuffix("_kick")
    if sound is None or not name.startswith("kit.") or not name.endswith("_kick") or not sound.ready():
        return None
    beat = 60 / bpm

    def at_100(change: dict) -> float:
        x = sound.make([sound_registry.Event(0.0, beat, 0.0, 1.0, 0)], RATE, sound.values({**(values or {}), **change}))
        v = body_curve(x, RATE)[100]
        return -180.0 if v is None else v

    if at_100({}) >= BODY_THIN_DB:
        return None
    hold, long_ = {"sustain": SUSTAIN[kit]}, {"length": usual_length(kit, bpm)}
    for change in (hold, long_, {**hold, **long_}):
        if (now := at_100(change)) >= BODY_THIN_DB:
            return f"write {', '.join(f'{chr(34)}{k}{chr(34)}: {v:g}' for k, v in change.items())}: 100 ms then reads {now:.0f} dB"
    return None


def faults(x: np.ndarray, rate: int, *, key: str, bpm: float, style: str, chords: Sequence = ()) -> list[str]:
    """What is wrong with one kick hit for this song, in words; [] when nothing measured is."""
    kit = KIT.get(style, style)
    got, out = measure(x, rate, bpm), []
    if got["hz"] > 0 and (wrong := judge_note(got["hz"], key, chords, style)[0]):
        out.append(wrong)
    if got["click_db"] < MIN_CLICK_DB.get(kit, -31.0):
        out.append(f"no audible click: 2 to 6 kHz holds {got['click_db']:.0f} dB of the hit, {MIN_CLICK_DB.get(kit, -31.0):g} is the least")
    if got["body_db"] < BODY_DB:
        out.append(f"no body: 100 ms after the strike it is {-got['body_db']:.0f} dB down")
    if got["next_db"] > NEXT_DB:
        out.append(f"still ringing at the next beat: only {-got['next_db']:.0f} dB down, so the beats run together")
    return out


def line_up(kick: np.ndarray, bass: np.ndarray, rate: int) -> tuple[float, int]:
    """``(late_ms, flip)``: the delay from 0 to 12 ms and the polarity of the kick under which kick plus bass keeps the
    most power between 40 and 90 Hz over the first 150 ms."""
    n = int(0.15 * rate)
    k, b = (_band(_mono(x), rate, 40, 90) for x in (kick, bass))
    b = np.pad(b[:n], (0, max(0, n - len(b))))
    best = (-np.inf, 0.0, 0)
    for ms in np.arange(0, 12.01, 0.25):
        shift = int(round(ms * rate / 1000))
        moved = np.pad(k, (shift, 0))[:n]
        moved = np.pad(moved, (0, n - len(moved)))
        for flip in (0, 1):
            score = float(np.sum((b + (-moved if flip else moved)) ** 2))
            if score > best[0] * (1 + 1e-6):
                best = (score, float(ms), flip)
    return best[1], best[2]


def _low_over_loud(x: np.ndarray, rate: int) -> float:
    """dB: the loudest 30 ms under 120 Hz against the sound's own level while it plays."""
    mono = _mono(x)
    low = _band(mono, rate, 30, 120)
    n = int(0.03 * rate)
    peak = max(float(np.sqrt(np.mean(low[i:i + n] ** 2))) for i in range(0, max(1, len(low) - n), n // 2))
    playing = mono[np.abs(mono) > 0.01 * np.abs(mono).max()]
    return float(20 * np.log10(peak / (np.sqrt(np.mean(playing ** 2)) + 1e-12) + 1e-12))


def level_over(kick: np.ndarray, bass: np.ndarray | None, rate: int, balance_db: float = 0.0, over: float = 3.0) -> float:
    """The track "level" for the kick that puts its low peak ``over`` dB above the bass's, as both stand after the
    renderer's balance by loudness; ``balance_db``: where the style puts the bass against the kick. An estimate: one note
    of the bass, plain RMS for loudness."""
    if bass is None:
        return 0.0
    want = over + balance_db + _low_over_loud(bass, rate) - _low_over_loud(kick, rate)
    return round(float(np.clip(want, -6, 9)), 1)


def _balance(style: str) -> float:
    from . import styles

    try:
        table = styles.style(style).balance
        return float(table.get("bass", 0) - table.get("kick", 0))
    except ValueError:
        return 0.0


def _note_names(line: dict, sixteenth: float) -> str | None:
    """The written note of the bass line that sounds ``sixteenth`` sixteenths from the remix's start."""
    for play in line.get("play") or []:
        if "notes" not in play:
            continue
        first, until, length = (float(play["from"]) - 1) * 16, (float(play["to"]) - 1) * 16, float(play["bars"]) * 16
        if not first <= sixteenth < until:
            continue
        place = (sixteenth - first) % length
        for bar, step, held, pitch, *_ in play["notes"]:
            at = (bar - 1) * 16 + step - 1
            if at <= place < at + held:
                midi = int(round(score_words.midi(pitch)))
                return f"{NAMES[midi % 12]}{midi // 12 - 1}"
    return None


def _under(score: dict, material, line: dict, first: float, until: float) -> list[tuple[float, str]]:
    """``(dB the bass lies under the kick, its note)`` in the body of every kick, both tracks as the studio plays them:
    with their strips, balance, level and duck."""
    from . import render      # deferred: slow to import

    got = render.render(score, material, bars=(first, until))
    kick, bass = (got.tracks[t["name"]] for t in score["tracks"])
    low = lambda x: sosfiltfilt(butter(4, 200, "lowpass", fs=got.rate, output="sos"), x.mean(axis=1))
    kick, bass = low(kick), low(bass)
    beat, start, out = 60 / score["bpm"] * got.rate, got.at(first), []
    for i in range(int(round((until - first) * 4))):
        at = start + int(round(i * beat))
        window = slice(at + int(0.02 * got.rate), at + int(0.15 * got.rate))
        k, b = (float(np.sqrt(np.mean(x[window] ** 2))) if x[window].size else 0.0 for x in (kick, bass))
        if k > 0 and b > 0:
            name = _note_names(line, (first - 1) * 16 + i * 4 + 1) or "the bass"
            out.append((float(20 * np.log10(k / b)), name))
    return out


def check_line(got: dict, line: dict, material, *, key: str, bpm: float, style: str) -> list[str]:
    """[] when in the body of every kick the bass lies ``BASS_UNDER_DB`` under it; else one sentence with what to change,
    its figures tried out (a line the bass line writer wrote sets itself: what is found is only said). Four kicks a bar,
    over the first eight bars in which the line plays."""
    duck = line.get("duck") or {}
    by = duck.get("by", "kick")
    first = min(float(p["from"]) for p in line["play"])
    until = min(max(float(p["to"]) for p in line["play"]), first + 8)
    plays = [{**p, "to": min(float(p["to"]), until)} if "to" in p else p for p in line["play"] if float(p["from"]) < until]
    # the level it is about to be given (a line the writer wrote keeps its own), with what its "level" moves add in those
    # bars; the moves themselves are at bars the short score below does not have
    from . import bass_line

    points = (line.get("moves") or {}).get("level") or []
    then = [p for p in points if float(p[0]) <= first][-1:] or points[:1]
    moved = max((float(p[1]) for p in [*then, *(p for p in points if first < float(p[0]) < until)]), default=0.0)
    own = float(line.get("level", 0)) if line.get("name") in bass_line.OWN else got["bass_level"]
    bass = {**{k: v for k, v in line.items() if k not in ("level", "moves")}, "play": plays,
            "name": line.get("name") if line.get("name") not in (None, by) else "bass", "level": min(max(own + moved, -40), 12)}
    kick = {"name": by, "sound": got["sound"], "values": got["values"], "level": got["level"],
            "play": [{"pattern": "x...x...x...x...", "from": first, "to": until}]}
    bars = max(16, int(np.ceil(until - 1)))

    def run(track):
        from . import styles

        score = {"bpm": bpm, "bars": bars, "key": key, "tracks": [kick, track],
                 "sections": [{"name": "a", "kind": "drop", "from": 1, "to": bars + 1, "energy": 1}]}
        if style in styles.names():
            score["style"] = style
        return _under(score, material, line, first, until)

    found = run(bass)
    bad = [x for x in found if x[0] < BASS_UNDER_DB]
    if not bad:
        return []
    worst = min(x[0] for x in bad)
    notes = ", ".join(sorted({x[1] for x in bad}))
    said_at = f"{worst:.0f} dB under" if worst >= 0 else f"{-worst:.0f} dB over"
    said = (f"under {len(bad)} of {len(found)} kicks the bass ({notes}) lies only {said_at} the kick in its body "
            f"({BASS_UNDER_DB:g} under is wanted)")
    if line.get("name") in bass_line.OWN:
        return [said]
    depth = duck.get("depth_db", 0) + BASS_UNDER_DB - worst + 2
    beats = max(float(duck.get("beats", 0)), 0.5)
    for _ in range(4):                                          # say only figures that were tried
        depth = int(min(40, np.ceil(depth)))
        left = [x for x in run({**bass, "duck": {**duck, "by": by, "depth_db": depth, "beats": beats}}) if x[0] < BASS_UNDER_DB]
        if not left:
            break
        depth, beats = depth + 6, min(1.0, beats + 0.25)
    advice = (f'give the bass track "duck": {{"by": "{by}", "depth_db": {depth}, "beats": {beats:g}}}' if not left else
              "ducking alone does not clear it: shorten those notes or move them off the beat")
    return [f"{said}: {advice}"]


def usual_length(kit: str, bpm: float) -> float:
    """The length the chooser writes: club and house full to 100 ms and gone by 200, as the two released club kicks read
    (0.88 of a beat still rang at 200 ms)."""
    long_ = {"amapiano": 0.7, "afro": 1.05, "club": 0.53, "house": 0.53}.get(kit, 0.88)
    return round(float(np.clip(long_ * 60 / bpm, 0.24, 0.55)), 2)


def choose(key: str, chords: Sequence = (), bpm: float = 124, style: str = "club", bass: str | None = "bass.sub",
           line: dict | None = None, material=None, loud: Sequence[str] = ()) -> dict:
    """``{"sound", "values", "level", "bass_level", "note", "hz", "chord", "faults", "line", "stand_in"}``: what to write on
    the kick track ("level" stays 0, the zero of the balance) and the "level" for the bass track. ``line``: the score's
    whole bass track; with the song's ``material`` it is played against the kick (``"line"``: what to change)."""
    bass = line.get("sound", bass) if line else bass
    kit = KIT.get(style, "club")
    hz, note = note_for(key, chords, style)
    sounds = sound_registry.sounds()
    name, stand_in = f"kit.{kit}_kick", None
    beat = 60 / bpm
    wished = {"tune": round(hz, 2), "length": usual_length(kit, bpm), "click": CLICK[kit],
              "sustain": SUSTAIN[kit]}
    if name not in sounds or not sounds[name].ready():
        stand_in, wished["click"] = name, 1.0                # a made kick needs all the click it has
        made = [f"kick.{MADE[kit]}", *sorted(n for n in sounds if n.startswith("kick."))]

        def passes(n):
            values = sounds[n].values({k: v for k, v in wished.items() if k in sounds[n].params})
            x = sounds[n].make([sound_registry.Event(0.0, beat, 0.0, 1.0, 0)], RATE, values)
            return not faults(x, RATE, key=key, bpm=bpm, style=style, chords=chords)

        name = next((n for n in made if passes(n)), made[0])
    sound = sounds[name]
    values = {k: v for k, v in wished.items() if k in sound.params}

    def hit():
        return sound.make([sound_registry.Event(0.0, beat, 0.0, 1.0, 0)], RATE, sound.values(values))

    x = hit()
    for _ in range(4):                                  # what is found is mended with the sound's own values
        found = faults(x, RATE, key=key, bpm=bpm, style=style, chords=chords)
        if not found:
            break
        text = " ".join(found)
        if "click" in text and "click" in values:
            values["click"] = round(min(1.0, values["click"] + 0.15), 2)
        if "next beat" in text:
            values["length"] = round(values["length"] * 0.85, 2)
        if "no body" in text:
            values["length"] = round(min(1.5, values["length"] * 1.15), 2)
        x = hit()
    under = None
    if bass and bass in sounds and sounds[bass].ready():
        root = _chord(home(chords) or key)[0]
        midi = next(m for m in range(28, 40) if m % 12 == root)              # the bass's own root, 41 to 78 Hz
        under = sounds[bass].make([sound_registry.Event(0.0, beat, float(midi), 0.9, 0)], RATE, sounds[bass].values())
        if "late_ms" in sound.params:
            late, flip = line_up(x, under, RATE)
            values.update({k: v for k, v in (("late_ms", late), ("flip", float(flip))) if v})
    # what the kick would have to be turned by to stand over the bass is given to the bass instead: the kick is the zero of
    # the balance, and turned down it leaves the clap on top
    got = {"sound": name, "values": values, "level": 0, "bass_level": -level_over(x, under, RATE, _balance(style), OVER_DB + RENDERER_DB),
           "note": note, "hz": hz, "chord": home(chords) or key, "doubt": judge_note(hz, key, chords, style, loud)[1], "faults": faults(x, RATE, key=key, bpm=bpm, style=style, chords=chords),
           "line": None, "stand_in": stand_in}
    if line and material is not None:
        got["line"] = check_line(got, line, material, key=key, bpm=bpm, style=style)
    return got


def said(got: dict, key: str, bass: str | None, written: bool = False) -> str:
    values = ", ".join(f'"{k}": {v:g}' for k, v in got["values"].items())
    out = [f"kick for {key}: {got['note']} at {got['hz']:.2f} Hz (the note of the home chord {got['chord']} nearest where "
           "released kicks gather).",
           f'Write on the kick track: "sound": "{got["sound"]}", "values": {{{values}}}, "level": {got["level"]:g}']
    if got.get("stand_in"):
        out.append(f"{got['stand_in']} is not ready here, its recordings are not fetched (python -m djai.lean.producer.packs fetch): "
                   f"{got['sound']} stands in.")
    if written:
        out.append('Your bass tracks are the ones "bass_line": true writes: it sets their level and ducking itself and takes '
                   "neither from you. To use other figures, write the bass as your own track.")
    elif bass:
        out.append(f'and on the bass track "level": {got["bass_level"]:g} (lined up with {bass} on the chord\'s root, and set in level '
                   "against it; with another bass, ask again).")
    if got.get("line") is not None:
        wrong = "The written bass line, for its writer to mend" if written else "STILL WRONG with your bass line"
        out += [f"{wrong}: {x}" for x in got["line"]] or ["Your bass line stays clear of the kick's body on every note."]
    if got.get("doubt"):
        out.append(f"Worth a look: {got['doubt']}.")
    out += [f"STILL WRONG: {x}" for x in got["faults"]] or ["Nothing measured is wrong with it; nobody has heard it."]
    return "\n".join(out)


def tool(material, key: str | None = None, style: str = "club", bpm: float | None = None, bass: str | None = "bass.sub",
         line: dict | None = None, chords: Sequence | None = None, **_) -> str:
    """The shape the agent's ``TOOLS`` asks: ``(material, **args) -> text``."""
    key = key or getattr(material, "key", None)
    if not key:
        return "name the key, as \"G minor\": the song's was not read"
    written, loud = chords or [], []
    if material is not None:     # the home chord as ``checks.kick_sound`` reads it: the song's chords in its own key, else the key
        chords = (getattr(material, "chords", None) or []) if key == getattr(material, "key", None) else []
    try:
        if material is not None:        # the score's chords stand in drops only: they are what a third is held against
            loud = [name for _, name in written]
        got = choose(key, chords or [], float(bpm or getattr(material, "bpm", 124)), style, bass, line, material, loud)
    except (ValueError, KeyError, TypeError) as exc:
        return str(exc)
    from . import bass_line

    return said(got, key, (line or {}).get("sound", bass), written=(line or {}).get("name") in bass_line.OWN)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("key")
    ap.add_argument("--bpm", type=float, default=124)
    ap.add_argument("--style", default="club")
    ap.add_argument("--bass", default="bass.sub")
    args = ap.parse_args(argv)
    sys.stdout.write(said(choose(args.key, (), args.bpm, args.style, args.bass), args.key, args.bass) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
