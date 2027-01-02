"""The remix score: what the producer writes, the whole remix in one JSON document. ``check`` refuses what cannot be played,
in words he can act on.

::

    {"style": "afro_house",
     "bpm": 122,                                # one tempo for the whole remix
     "bars": 128,                               # length of the remix, 4 beats a bar; bars are counted from 1
     "key": "A minor",                          # what the new music is written in
     "cents": -12,                              # optional: everything new that has a note is tuned this far from A440
     "sections": [{"name": "drop 1", "kind": "drop", "from": 49, "to": 65, "energy": 0.95}],   # "to" not included; no gap, no overlap
     "chords": [[1, "Am7"], [3, "Fmaj7"], [4.5, "G"]],                      # remix bar, chord; 4.5 = its third beat. For reading and checks
     "chops": {"ah": {"part": "voice", "from": 17.25, "beats": 1, "root": "A3"}},     # a cut of the song that plays as the sound "chop.ah"
     "tracks": [
       {"name": "kick", "sound": "kick.punch", "level": 0,
        "play": [{"pattern": "X...x...x...x...", "from": 17, "to": 65}]},
       {"name": "hats", "sound": "hat.open", "swing": 0.1, "pan": 0.15,
        "play": [{"pattern": "..x...x...x...x.|..x...x...x..xx.", "from": 25, "to": 65}]},
       {"name": "bass", "sound": "bass.sub", "duck": {"by": "kick", "depth_db": 9, "beats": 0.5},
        "play": [{"notes": [[1, 3, 2, "A1", 0.9], [2, 1, 4, "F1"]], "bars": 4, "from": 49, "to": 65}]},
       {"name": "hook", "sound": "bell.fm",
        "play": [{"tune": "hook", "octave": 1, "from": 49, "to": 57}]},     # the song's own tune on a new instrument
       {"name": "voice", "part": "voice",
        "play": [{"take": [17, 25], "at": 33}, {"take": [25, 26], "at": 48, "stretch": 2, "pitch": 0}],
        "moves": {"highpass": [[45, 30], [48, 900], [49, 30, "hold"]]}}],
     "buses": {"drums": {"tracks": ["kick", "hats"], "strip": [{"kind": "glue"}]}},
     "fx": [{"kind": "riser", "from": 45, "to": 49, "level": -3}, {"kind": "impact", "at": 49}],
     "master": {"lufs": -9.0}}

**Style.** ``style``: one of the studio's styles. ``variant``, optional: one of that style's variants. An unknown name of either is refused.

**Tuning.** ``cents``: to sit with the singer. Everything new that has a note follows it, a drum with a note too.

**Bars.** Remix bars and song bars are both counted from 1, a place may be a fraction (17.25 is beat 2 of bar 17). ``take`` and
``chops`` count bars of the SONG, everything else bars of the REMIX. ``to`` is never included.

**Tracks.** Each has a ``name`` of its own and either a ``sound`` (a new instrument) or a ``part`` of the song: "voice", "lead",
"backing", "music", "melody", "drums", "bass" (those the song folder has). ``level`` is dB on top of the automatic balance, which puts
every role (``ROLES``) where the style wants it: 0 is right until something says otherwise. ``role``: optional, when the sound is used
for something else than it is made for. ``values``: the sound's own parameters. ``pan`` -1 to 1. ``swing`` 0 to 0.6: how far the
second of two sixteenths comes late, in sixteenths. ``groove`` 0 to 1: how far the hits move to where the song's own drummer
puts them (0: on the grid). ``nudge_ms`` -30 to 30: the whole track this many milliseconds later (minus: earlier), for a sound
whose front is slow or a part that should lay back. ``sends``: dB into "room", "hall" and "echo"; left out, the track gets the
style's usual sends for its role, written, these instead ({} is none). ``send_width``: {"room"|"hall"|"echo": 0 to 1.5}, how
wide what this track sends there comes back (1, or left out: as the room, hall or echo makes it; 0: in the middle).

* ``duck``: left out, the track gets the style's usual duck of its role under the kick; ``{}`` is none. Written, this track goes down under every hit of another (``by``) that is not a ghost (velocity 0.4 and up), by ``depth_db``,
  and is back after ``beats``. ``curve``: "pump" (down at once,
  back in a swell; the usual one), "soft" (gentle both ways), "gate" (down, then back at once). ``below``: a frequency; only what lies under it ducks.
* ``choke``: the name of a group. A hit cuts what still rings of the group's tracks: the closed hat the open one, a chop the chop before it.
* ``strip``: devices in order, [{"kind": "compressor", "ratio": 4}, ...], see the devices. Left out, the track gets the usual chain of its role in
  this style; written, it gets this one instead ([] is none). A device that listens (dynamic_eq, compressor) may name another track as its "key": it then works while that
  track sounds, as the music making room for the singer: {"kind": "dynamic_eq", "shape": "band", "hz": 1000, "top_hz": 4000,
  "range_db": 2.5, "ratio": 6, "threshold_db": -18, "key": "voice"}. A track that is listened to names no key itself.
* ``fx``: the booth's effects, [{"kind", "at": remix bar, "beats", ...}].
* A bass or lead slides where a note begins before the one before it has ended, if its sound says that it slides.

**buses**: tracks that go through one ``strip`` together and take one ``level``. A track is in one bus at most. A bus may hold
``moves`` like a track, applied to what went through its strip: "level" (dB, with its tracks' sends), "highpass" and "lowpass"
(Hz) and "width". The filter sweep over everything but the drums is this: put the music in a bus and, through the build,
"moves": {"highpass": [[41, 20], [45, 700, "slow"], [45, 20, "hold"]]}. Pan and the sends stay a track's to move.

**play**, one of five:

* ``pattern``: a drum or a chop. 16 characters a bar, bars apart by "|", repeated from ``from`` to ``to``: ``X`` hard, ``x`` normal, ``o`` soft,
  ``g`` ghost, ``.`` nothing. A bar may also have 12 or 24 characters (triplets) or 32 (thirty-seconds).
* ``hits``: a drum or a chop, hit by hit: [bar, step, velocity, semitones]. The step may lie between two (4.5), ``semitones`` plays the hit
  higher or lower (-24 to 24; 0 when left out). For rolls that climb, flams, and what no grid holds. The clip is ``bars`` long and repeats.
* ``notes``: [bar, step, length, pitch, velocity]: bar from 1 inside this clip, step 1 to 16 (2.5 lies between two), length in
  sixteenths, pitch "C#3", "E4-50" (50 cents lower: a quarter tone) or a MIDI number, velocity 0 to 1 (0.8 when left out). The clip is ``bars`` long and repeats.
* ``tune``: a melody read from the song ("hook", "verse", "riff": as the song folder names them), in the new key and tempo, ``octave`` up or down.
  ``simple``: true keeps only its long and strong notes.
* ``under``: "melody", on a track with a sound: that instrument doubles the song's own instrumental part on its own strokes, read from
  "song": [song bar, song bar after the last], from remix bar ``from`` to ``to``; ``pitch`` (the same as the take's) and ``octave``. It is set
  6 to 9 dB under the take of that part. Play it together with such a take; never under the singer.
* ``hook``: the song's SUNG hook on a track with a sound (only for a song whose instrument has no figure): "lead" in bars where no voice is
  taken, or "gaps" with "song": [a, b] the voice's song bars taken there, for notes in the singer's silences only; ``octave``, ``pitch``.
  As {"hook": "lead", "from": 49, "to": 57, "octave": 1} or {"hook": "gaps", "song": [9, 17], "from": 17, "to": 25}. Never on the singer.
* ``take``: the song's own sound from song bar to song bar, put at remix bar ``at``, stretched to the remix's tempo. ``stretch``: remix bars per
  song bar, 1, 2 (half time) or 0.5. ``pitch``: semitones, -5 to 5 (more than 2 either way needs a "why"; where a new instrument
  plays the song's tune, every take of the singer moves as far as the key does). ``gain``: dB. ``fade``: [in, out] in beats. ``fit``: how a
  voice is put on the grid: "auto" (phrase by phrase only when its speed changes much), "whole" (stretched as one), "phrases",
  "lines" (also split within a sung line). A take of a "melody" or "music" part, as ``role`` "lead" with its own strip and duck,
  is how the song's own instrument leads a drop. ``at`` keeps the take's place in the bar, to a sixteenth: song bar 26.1 goes to a remix bar .1.

**moves** go over remix bars, [bar, value, shape], the shape being how the way TO that point goes ("hold": stay, then jump): "level" (dB), "lowpass" and "highpass" (Hz), "pan", "room", "hall", "echo" (dB), "width" (0 to 1.5).
And one of the sound's own tone values, as "values.brightness" in that value's range: brightness, bright, drive, width, movement, metal,
resonance, breath, noise or vowel where a made pitched sound has it (not the brightness of bass.acid, bass.slap and bass.wobble).
An opening filter on a made bass gets brighter and not louder, so a build also wants a "level" move.

**fx** of the whole remix: "riser" and "snare_roll" (``from``, ``to``), "downlifter" (``from``, ``to``), "impact", "crash" and "reverse" (``at``: where it
is heard), "silence" (``from``, ``to``: everything but the tracks in ``but``).

**master**: ``lufs`` (-14 to -6) is the loudness of the loudest 8 bars, the drop, not of the whole. The other sections are set
under it by their ``kind`` (a chorus about 2 dB, a verse 2.5, a break 4, so name the kinds rightly), and your "level" moves are
heard as written on top. A section may name its own "level" instead, dB under the loudest (-24 to 0; a chorus nearer than 1.5
needs "why"). ``clip_db`` (0 to 4, the style's when left out): how far under the mix's own peaks the clipper cuts before the
limiter; more is louder and blunter. Loudness gives way, not the hits: where the drop's attack or a quiet part's peaks would
suffer, the remix stays under the asked loudness and the report says by how much. The ceiling is the engine's.

Anything may carry ``why``, your reason in words; it is not played. Any other key that is not named here is refused.

Limits: ``check`` says whether it can be played, not whether it is good.
"""
from __future__ import annotations

import math
import re

from ..booth import fx_registry
from . import doubling, hits_out, sound_registry, value_moves

KINDS = ("intro", "verse", "pre", "chorus", "build", "drop", "break", "bridge", "outro")
ROLES = ("kick", "snare", "hats", "percussion", "bass", "chords", "lead", "texture", "voice", "song", "fx")
PARTS = ("voice", "lead", "backing", "music", "melody", "drums", "bass")
MOVES = {"level": (-60, 12), "lowpass": (40, 20000), "highpass": (10, 12000), "pan": (-1, 1), "room": (-60, 6), "hall": (-60, 6), "echo": (-60, 6), "width": (0, 1.5)}
TRACK_LEVEL, SECTION_LEVEL = (-40, 12), (-24, 0)        # a track's or bus's "level", and a section's own
SHAPES = ("linear", "scurve", "slow", "fast", "hold")
BUS_MOVES = ("level", "highpass", "lowpass", "width")          # what can move on a whole bus
FX_SPAN, FX_AT = ("riser", "snare_roll", "downlifter", "silence"), ("impact", "crash", "reverse")
HITS = {"X": 1.0, "x": 0.8, "o": 0.55, "g": 0.3}
STEPS, BAR_OF = 16, (16, 12, 24, 32)        # characters a pattern bar may have
CURVES, BELOW = ("pump", "soft", "gate"), (40, 500)
KEYS = {"the score": "style variant asked bpm bars key cents sections chords chops tracks buses fx master",
        "a section": "name kind from to energy level", "a chop": "part from beats root", "the master": "lufs clip_db", "a bus": "tracks strip level moves",
        "a track": "name sound part role level pan swing groove nudge_ms values sends send_width duck choke strip fx moves play",
        "a duck": "by depth_db beats curve below", "an fx": "kind from to at but level",
        "a pattern": "pattern from to", "a clip of hits": "hits bars from to", "a clip of notes": "notes bars from to",
        "a tune": "tune octave simple from to", "a take": "take at stretch pitch gain fade fit hits_out",
        "a doubling": "under song octave pitch from to",
        "the sung hook": "hook song octave pitch from to"}
WAYS = {"pattern": "a pattern", "hits": "a clip of hits", "notes": "a clip of notes", "tune": "a tune", "take": "a take",
        "under": "a doubling", "hook": "the sung hook"}
BPM, BARS, LUFS = (60, 180), (16, 400), (-14, -6)
CLIP_DB = (0, 4)
OFF_GRID_S = 0.015                          # a take further than this off a sixteenth is refused, as the check of the voice faults it
CHORUS_UNDER = -1.5
VOICE_PARTS = ("voice", "lead", "backing")
SINGER_MOST = 2                             # semitones a take of the singer may be moved without a "why"
HARMONY_UNDER_DB = 6                        # a moved copy this far under the same take is a harmony
_PITCH = re.compile(r"^([A-G])([#b]?)(-?\d)([+-]\d+(?:\.\d+)?)?$")
_PC = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def midi(pitch: str | float) -> float:
    """"A4" -> 69.0, "E4-50" -> 63.5; a number stays. ``ValueError`` when it is no pitch."""
    if isinstance(pitch, (int, float)) and not isinstance(pitch, bool):
        return float(pitch)
    m = _PITCH.match(str(pitch).strip())
    if not m:
        raise ValueError(f"{pitch!r} is no pitch: write \"C#3\", \"E4-50\" or a MIDI number")
    letter, sharp, octave, cents = m.groups()
    return 12.0 * (int(octave) + 1) + _PC[letter] + {"#": 1, "b": -1, "": 0}[sharp] + float(cents or 0) / 100


def hits(pattern: str) -> list[tuple[int, float, float]]:
    """``(bar from 0, step from 0 in sixteenths, velocity)`` of a pattern; its length in bars is ``pattern.count("|") + 1``."""
    return [(b, s * STEPS / len(bar), HITS[c]) for b, bar in enumerate(pattern.split("|")) for s, c in enumerate(bar) if c != "."]


def _unknown(what: str, item: dict) -> list[str]:
    known = KEYS[what].split()
    return [f"{what} has no {k!r}: {', '.join(known)}" for k in item if k not in known and k != "why"]


def keys_of(strip) -> set[str]:
    """The tracks a strip's devices listen to (their "key")."""
    out: set[str] = set()
    for device in strip if isinstance(strip, list) else []:
        if isinstance(device, dict):
            if isinstance(device.get("key"), str):
                out.add(device["key"])
            out |= keys_of(device.get("steps"))
    return out


def _strip_problems(strip: list[dict], tracks: tuple = ()) -> list[str]:
    try:
        from . import devices
    except ImportError:
        return ["there are no devices yet"]
    return devices.problems(strip, tracks)


def _strip(item: dict, tracks: tuple = ()) -> list[str]:
    if "strip" not in item:
        return []
    strip = item["strip"]
    if not isinstance(strip, list) or any(not isinstance(d, dict) or "kind" not in d for d in strip):
        return ["strip is a list of devices, each with its \"kind\""]
    # the names go along only where a key asks for them
    return [f"strip: {wrong}" for wrong in (_strip_problems(strip, tracks) if keys_of(strip) else _strip_problems(strip))]


def _number(x, low: float = -math.inf, high: float = math.inf) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) and low <= x <= high


def _span(item: dict, bars: int) -> str | None:
    a, b = item.get("from"), item.get("to")
    if not (_number(a, 1) and _number(b) and a < b <= bars + 1):
        return f"from {a!r} to {b!r} does not lie in bars 1 to {bars + 1}"
    return None


def _sections(score: dict, bars: int) -> list[str]:
    out, at = [], 1
    for s in score.get("sections") or []:
        said = f"section {s.get('name')!r}"
        out += [f"{said}: {wrong}" for wrong in _unknown("a section", s)]
        if s.get("kind") not in KINDS:
            out.append(f"{said}: kind is one of {', '.join(KINDS)}")
        if not _number(s.get("energy"), 0, 1):
            out.append(f"{said}: energy is a number from 0 to 1")
        if not _number(s.get("level", 0), *SECTION_LEVEL):
            out.append(f"{said}: level is -24 to 0, dB under the loudest 8 bars")
        elif s.get("kind") == "chorus" and s.get("level", -9) > CHORUS_UNDER and not str(s.get("why") or "").strip():
            out.append(f"{said}: a sung chorus stays {-CHORUS_UNDER} dB or more under the drop; say \"why\" it may come nearer")
        if wrong := _span(s, bars):
            out.append(f"{said}: {wrong}")
            continue
        if s["from"] != at:
            out.append(f"{said}: begins at bar {s['from']}, the one before ends at {at}")
        at = s["to"]
    if at != bars + 1:
        out.append(f"the sections end at bar {at}, the remix at {bars + 1}")
    return out


def _notes(play: dict, sound) -> list[str]:
    if not (isinstance(play.get("bars"), int) and play["bars"] >= 1):
        return ["a clip of notes needs \"bars\", its length"]
    out = []
    for n in play["notes"]:
        if not (isinstance(n, list) and len(n) in (4, 5) and _number(n[0], 1, play["bars"]) and _number(n[1], 1, STEPS + 0.99) and _number(n[2], 0.1)
                and (len(n) == 4 or _number(n[4], 0, 1))):
            out.append(f"note {n}: [bar 1 to {play['bars']}, step 1 to 16, length in sixteenths, pitch, velocity 0 to 1]")
            continue
        try:
            at = midi(n[3])
        except ValueError as exc:
            out.append(str(exc))
            continue
        if sound and not sound.low <= at <= sound.high:
            out.append(f"note {n}: {sound.name} plays MIDI {sound.low:g} to {sound.high:g}, this is {at:g}")
    return out


def _single_hits(play: dict) -> list[str]:
    if not (isinstance(play.get("bars"), int) and play["bars"] >= 1):
        return ["a clip of hits needs \"bars\", its length"]
    return [f"hit {h}: [bar 1 to {play['bars']}, step 1 to 16, velocity 0 to 1, semitones -24 to 24]" for h in play["hits"]
            if not (isinstance(h, list) and len(h) in (3, 4) and _number(h[0], 1, play["bars"]) and _number(h[1], 1, STEPS + 0.99)
                    and _number(h[2], 0, 1) and (len(h) == 3 or _number(h[3], -24, 24)))]


def _play(play: dict, track: dict, sound, bars: int, song: dict | None) -> list[str]:
    ways = [k for k in WAYS if k in play]
    if len(ways) != 1:
        return ["each play has exactly one of pattern, hits, notes, tune, take, under, hook"]
    way = ways[0]
    out = _unknown(WAYS[way], play)
    if (way == "take") != ("part" in track):
        return ["a take belongs on a track with a \"part\" of the song, everything else on a track with a \"sound\""]
    if way == "take":
        a, b = (list(play["take"]) + [None, None])[:2] if isinstance(play["take"], list) else (None, None)
        stretch = play.get("stretch", 1)
        if not (_number(a, 1) and _number(b) and a < b):
            return out + [f"take {play['take']!r}: [song bar, song bar after the last]"]
        if song and b > song["bars"] + 1:
            out.append(f"take {play['take']}: the song has {song['bars']} bars")
        if stretch not in (0.5, 1, 2):
            out.append(f"stretch {stretch!r}: 0.5, 1 or 2")
        elif not (_number(play.get("at"), 1) and play["at"] + (b - a) * stretch <= bars + 1 + 1e-9):
            out.append(f"take {play['take']} at {play.get('at')!r} runs past the end of the remix (bar {bars + 1})")
        if not _number(play.get("pitch", 0), -5, 5):
            out.append("pitch is -5 to 5 semitones")
        if play.get("fit", "auto") not in ("auto", "whole", "phrases", "lines"):
            out.append("fit is auto, whole, phrases or lines")
        if "hits_out" in play and (wrong := hits_out.faults(play["hits_out"])):
            out.append(wrong)
        return out
    if wrong := _span(play, bars):
        out.append(wrong)
    if way in ("pattern", "hits") and sound and sound.kind != "drum":
        out.append(f"{sound.name} plays notes, not a pattern or hits")
    if way == "pattern":
        out += [f"pattern bar {bar!r}: 16 characters, or 12, 24 or 32, of X x o g ." for bar in str(play["pattern"]).split("|")
                if len(bar) not in BAR_OF or set(bar) - set("Xxog.")]
    elif way == "hits":
        out += _single_hits(play)
    elif sound and sound.kind == "drum":
        out.append(f"{sound.name} is a drum: it plays a pattern or hits")
    elif way == "notes":
        out += _notes(play, sound)
    elif way == "under":
        a, b = (list(play.get("song") or []) + [None, None])[:2]
        if play["under"] not in doubling.PARTS:
            out.append(f"under {play['under']!r}: an instrument lies only under the {', '.join(doubling.PARTS)}, never under the singer")
        if not (_number(a, 1) and _number(b) and a < b and (not song or b <= song["bars"] + 1)):
            out.append(f"under needs \"song\": [song bar, song bar after the last]; not {play.get('song')!r}")
        if not _number(play.get("pitch", 0), -6, 6) or not _number(play.get("octave", 0), -2, 2):
            out.append("pitch is -6 to 6 semitones, octave -2 to 2")
    elif way == "hook":
        a, b = (list(play.get("song") or []) + [None, None])[:2]
        if play["hook"] not in ("lead", "gaps"):
            out.append(f"hook {play['hook']!r}: lead or gaps")
        elif play["hook"] == "gaps" and not (_number(a, 1) and _number(b) and _number(play.get("from"), 1) and _number(play.get("to"))
                                             and b - a == play["to"] - play["from"] and (not song or b <= song["bars"] + 1)):
            out.append("hook gaps needs \"song\": [a, b], the voice's song bars taken there, as long as from to to")
        if song and "hook" not in song["tunes"]:
            out.append("the song has no hook")
        if not _number(play.get("pitch", 0), -6, 6) or not _number(play.get("octave", 0), -2, 2):
            out.append("pitch is -6 to 6 semitones, octave -2 to 2")
    elif song and play["tune"] not in song["tunes"]:
        out.append(f"the song has no tune {play['tune']!r}: {', '.join(song['tunes']) or 'none was read'}")
    return out


def _moves(moves: dict, bars: int, sound=None) -> list[str]:
    out = []
    if sum(what.startswith("values.") for what in moves) > 1:
        out.append("one value of an instrument moves on a track")
    for what, points in moves.items():
        name = what.removeprefix("values.")
        if name != what and sound and value_moves.may_move(sound, name):
            low, high = sound.params[name].low, sound.params[name].high
        elif what in MOVES:
            low, high = MOVES[what]
        else:
            out.append(f"moves are {', '.join(MOVES)} and values.<a tone value of the sound>; not {what!r}")
            continue
        bad = [p for p in points if not (isinstance(p, list) and len(p) in (2, 3) and _number(p[0], 1, bars + 1) and _number(p[1], low, high)
                                         and (len(p) == 2 or p[2] in SHAPES))]
        out += [f"{what} {p}: [bar 1 to {bars + 1}, {low} to {high}, {'/'.join(SHAPES)}]" for p in bad]
        if not bad and any(q[0] < p[0] for p, q in zip(points, points[1:])):
            out.append(f"{what}: its points go back in time")
    return out


# what to use on a machine that has not fetched a recorded sound: by its name, else by its family
MADE_INSTEAD = {"piano": "keys.piano", "epiano": "keys.epiano", "organ": "keys.organ", "strings.section": "pad.warm",
                "strings.stabs": "stab.saw", "strings.pizz": "pluck.deep", "strings": "lead.vocal", "guitar": "string.guitar",
                "zither": "synth.pluck_bright", "wind": "lead.flute", "reed": "synth.reed_loud", "fiddle": "lead.vocal", "brass": "stab.brass",
                "choir": "pad.warm", "mallet.marimba": "mallet.made_marimba", "mallet.kalimba": "mallet.made_kalimba",
                "mallet.vibes": "bell.fm", "mallet.balafon": "mallet.made_marimba", "mallet.balafon_muted": "mallet.made_marimba",
                "lute": "synth.pluck_wood", "bass": "bass.pluck",
                "keys.grand": "keys.piano", "keys.house_piano": "keys.piano", "keys.tine": "keys.epiano", "keys.lofi": "keys.epiano",
                "rack.pluck_bright_spark": "synth.pluck_bright", "rack.violin_shine": "lead.vocal", "rack.marimba_glass": "mallet.made_marimba",
                "rack.air_piano": "keys.piano", "rack.deep_chord": "keys.epiano", "rack.brass_stab": "stab.brass",
                "rack.warm_keys": "keys.epiano", "rack.house_organ": "keys.organ", "rack.strings_swell": "pad.warm",
                "rack.choir_air": "pad.warm",
                "keys.felt": "keys.piano", "keys.reed": "keys.epiano",
                "latin.tres": "string.guitar", "latin.brass_fall": "stab.brass", "latin.brass_swell": "stab.brass"}
USUAL_NOTES = {"bass": "bass.pluck", "chords": "keys.piano", "lead": "pluck.deep", "texture": "pad.warm"}   # a rack's, by its role
USUAL_DRUM = {"kick": "kick.house", "snare": "snare.house", "hats": "hat.closed", "percussion": "perc.tek", "fx": "ride.bright"}


SAME_WORD = {"ohat": ("hat", "open"), "dum": ("doum",), "rim": ("rim", "rimshot"), "dembow": ("dembow", "reggaeton")}


# a synthesized sound does not carry an instrument's name. The old ids: the instrument each claimed, the recording of it where
# one is, and the synthesized sound that goes that way. None of the old ids plays.
RENAMED = {"string.oud": ("an oud", None, "synth.pluck_wood"), "string.qanun": ("a qanun", "zither.qanun", "synth.pluck_bright"),
           "buzuq.risha": ("a buzuq", None, "synth.pluck_metal"), "mizmar.reed": ("a mizmar", None, "synth.reed_loud"),
           "lead.ney": ("a nay", None, "synth.pipe_airy"), "rack.oud_soft": ("an oud", None, "rack.pluck_wood_soft"),
           "rack.ney_over_pad": ("a nay", None, "rack.pipe_over_pad"),
           "rack.qanun_spark": ("a qanun", "zither.qanun", "rack.pluck_bright_spark"),
           "perc.riq_doum": ("a riq", None, "perc.jingle_doum"), "perc.riq_tek": ("a riq", None, "perc.jingle_tek"),
           "perc.riq_jingle": ("a riq", None, "perc.jingles"), "pluck.koto": ("a koto", None, "pluck.sharp_string")}


def _unknown_sound(name: str) -> str:
    if name not in RENAMED:
        return f"there is no sound {name!r}"
    instrument, recording, synth = RENAMED[name]
    has = f"the recording of {instrument} is {recording!r}" if recording else f"there is no recording of {instrument} here"
    return f"there is no sound {name!r}: {has}. The synthesized sound that goes that way is {synth!r}; it is no {instrument.split()[-1]}"


def made_instead(sound) -> str | None:
    """The made sound nearest a recorded one: the table's, or among drums of its role the one whose name says most the same."""
    made = {s.name: s for s in sound_registry.sounds().values() if s.licence == "own synth" and s.kind == sound.kind and s.ready()}
    if sound.kind == "notes":
        older = next((old for old, new in sound_registry.OLDER.items() if new == sound.name), None)
        name = older or MADE_INSTEAD.get(sound.name) or MADE_INSTEAD.get(sound.name.split(".")[0]) or USUAL_NOTES.get(sound.role)
        name = sound_registry.current(name) if name else name
        return name if name in made else None
    words = {w for part in re.split("[._]", sound.name) if part != "hit" for w in SAME_WORD.get(part, (part,))}
    alike = [s.name for s in made.values() if s.role == sound.role]
    if not alike:               # a crash: none is made as a drum (the score's "fx" has one)
        return USUAL_DRUM.get(sound.role) if USUAL_DRUM.get(sound.role) in made else None
    return max(sorted(alike), key=lambda n: (len(words & set(re.split("[._]", n))), n == USUAL_DRUM.get(sound.role)))


def _away(sound) -> str:
    from . import credits     # deferred: it reads every pack's list

    near = made_instead(sound)
    if sound.needs == "surge":
        return (f"there is no sound {sound.name!r} on this machine: it plays on Surge XT, which is not installed: bash "
                "tools/ops/setup_surge.sh" + (f" (or use {near!r}, an older and weaker sound)" if near else ""))
    wanted = sorted({pack.name for pack, _ in credits.sources(sound.name) or []})
    return (f"there is no sound {sound.name!r} on this machine, its recordings are missing: python -m djai.lean.producer.packs fetch"
            + "".join(f" {p}" for p in wanted) + (f" (or use {near!r}, the nearest made sound)" if near else ""))


def _track(track: dict, names: list[str], score: dict, bars: int, song: dict | None, deaf: tuple = ()) -> list[str]:
    known, chops, out, sound = sound_registry.sounds(), score.get("chops") or {}, _unknown("a track", track), None
    if ("sound" in track) == ("part" in track):
        return out + ["a track has either a \"sound\" or a \"part\" of the song"]
    if "part" in track and track["part"] not in (song["parts"] if song else PARTS):
        out.append(f"no part {track['part']!r}: {', '.join(song['parts'] if song else PARTS)}")
    if "sound" in track and not (track["sound"].startswith("chop.") and track["sound"][5:] in chops):
        sound = known.get(track["sound"])
        if sound is None:
            out.append(_unknown_sound(track["sound"]))
        elif not sound.ready():
            out.append(_away(sound))
        else:
            out += [f"{sound.name} has no parameter {k!r}, or {v!r} is outside it" for k, v in (track.get("values") or {}).items()
                    if k not in sound.params or not _number(v, sound.params[k].low, sound.params[k].high)]
    if "role" in track and track["role"] not in ROLES:
        out.append(f"role is one of {', '.join(ROLES)}")
    for key, low, high in (("level", *TRACK_LEVEL), ("pan", -1, 1), ("swing", 0, 0.6), ("groove", 0, 1), ("nudge_ms", -30, 30)):
        if not _number(track.get(key, 0), low, high):
            out.append(f"{key} is {low} to {high}")
    if "choke" in track and not (isinstance(track["choke"], str) and track["choke"]):
        out.append("choke is the name of a group")
    out += _strip(track, deaf)
    if track.get("fx"):
        out += fx_registry.check(track["fx"], 1, bars + 1)
    if duck := track.get("duck"):
        out += _unknown("a duck", duck)
        if duck.get("curve", CURVES[0]) not in CURVES:
            out.append(f"duck curve is one of {', '.join(CURVES)}")
        if not _number(duck.get("below", BELOW[0]), *BELOW):
            out.append(f"duck below is {BELOW[0]} to {BELOW[1]} Hz")
        if duck.get("by") not in names or duck["by"] == track["name"]:
            out.append(f"duck by {duck.get('by')!r}: another track's name")
        if not (_number(duck.get("depth_db"), 0, 40) and _number(duck.get("beats"), 0.05, 4)):
            out.append("duck needs depth_db 0 to 40 and beats 0.05 to 4")
    if bad := [k for k, v in (track.get("sends") or {}).items() if k not in ("room", "hall", "echo") or not _number(v, -60, 6)]:
        out.append(f"sends {bad}: room, hall and echo, -60 to 6 dB")
    widths = track.get("send_width") or {}
    if not isinstance(widths, dict) or any(k not in ("room", "hall", "echo") or not _number(v, 0, 1.5) for k, v in widths.items()):
        out.append("send_width: room, hall and echo, 0 to 1.5")
    for play in track.get("play") or []:
        out += _play(play, track, sound, bars, song)
    return out + _moves(track.get("moves") or {}, bars, sound)


def _bus_moves(moves, bars: int) -> list[str]:
    if not isinstance(moves, dict):
        return ["moves are {what: [[bar, value, shape], ...]}"]
    out = [f"a bus moves {', '.join(BUS_MOVES)}; not {what!r}: that is a track's to move, or nothing's"
           for what in moves if what not in BUS_MOVES]
    return out + _moves({what: points for what, points in moves.items() if what in BUS_MOVES}, bars)


def _buses(buses: dict, names: list[str], bars: int) -> list[str]:
    out, taken = [], {}
    for name, bus in buses.items():
        said = f"bus {name!r}"
        out += [f"{said}: {wrong}" for wrong in _unknown("a bus", bus) + _strip(bus, tuple(names)) + _bus_moves(bus.get("moves", {}), bars)]
        if not _number(bus.get("level", 0), *TRACK_LEVEL):
            out.append(f"{said}: level is -40 to 12")
        for track in bus.get("tracks") or [None]:
            if track not in names:
                out.append(f"{said}: there is no track {track!r}")
            elif track in taken:
                out.append(f"{said}: {track!r} is in the bus {taken[track]!r} already")
            taken.setdefault(track, name)
    return out


def _fx(item: dict, names: list[str], bars: int) -> list[str]:
    kind, out = item.get("kind"), _unknown("an fx", item)
    if kind in FX_SPAN:
        out += [f"{kind}: {wrong}"] if (wrong := _span(item, bars)) else []
        return out + [f"silence: there is no track {n!r}" for n in item.get("but") or [] if n not in names]
    if kind in FX_AT:
        return out if _number(item.get("at"), 1, bars + 1) else out + [f"{kind} needs \"at\", a remix bar"]
    return out + [f"fx kind {kind!r}: {', '.join(FX_SPAN + FX_AT)}"]


def _style(score: dict) -> list[str]:
    name, variant = score.get("style"), score.get("variant")
    if not name:
        return [f"variant {variant!r} needs a \"style\""] if variant else []
    from . import styles      # read here: ``styles`` itself reads this module

    if name not in styles.names():
        return [f"there is no style {name!r}: {', '.join(styles.names())}"]
    if variant and variant not in (found := styles.style(name).variants):
        return [f"style {name} has no variant {variant!r}: {', '.join(found) or 'it has none'}"]
    return []


def _off_grid(score: dict) -> list[str]:
    """A take keeps the song's place in the bar, to a sixteenth: a cut from song bar 26.1 belongs at a remix bar .1, not .0."""
    out, bar_s = [], 4 * 60.0 / score["bpm"]
    for t in score.get("tracks") or []:
        for p in (t.get("play") or []) if isinstance(t, dict) and "part" in t else []:
            a = p["take"][0] if isinstance(p.get("take"), list) and p["take"] else None
            stretch, at = p.get("stretch", 1), p.get("at")
            if not (_number(a) and _number(at) and stretch in (0.5, 1, 2)):
                continue
            if _number(p["take"][-1]) and (p["take"][-1] - a) * stretch < 1 / STEPS - 1e-9:
                if at > min(q["at"] for q in t["play"] if isinstance(q, dict) and q.get("take") == p["take"] and _number(q.get("at"))):
                    continue                       # a stutter's later grain, shorter than a sixteenth: placed by its repeats
                places = at * STEPS                # its first grain lies on the grid
                belongs = round(places) / STEPS
            else:
                places = (at - a * stretch) * STEPS
                belongs = at + (a * stretch - at + 0.5) % 1 - 0.5
            miss = (places - round(places)) * bar_s / STEPS
            if abs(miss) > OFF_GRID_S:
                out.append(f"track {t.get('name')!r}: take {p['take']} at {at:g} lands {1000 * miss:+.0f} ms off the sixteenths: a take keeps the song's "
                           f"fraction of a bar (at {belongs:g})")
    return out


def check(score: dict, song: dict | None = None) -> list[str]:
    """What is wrong, in plain words; [] when it can be played. ``song``: ``{"bars", "parts", "tunes"}`` of the song folder, when there is one."""
    bars = score.get("bars")
    if not (isinstance(bars, int) and BARS[0] <= bars <= BARS[1]):
        return [f"bars is a whole number from {BARS[0]} to {BARS[1]}"]
    out = [] if _number(score.get("bpm"), *BPM) else [f"bpm is {BPM[0]} to {BPM[1]}"]
    master = score.get("master") or {}
    out += _unknown("the score", score) + _unknown("the master", master)
    if not _number(master.get("lufs", LUFS[0]), *LUFS):
        out.append(f"master lufs is {LUFS[0]} to {LUFS[1]}")
    if not _number(master.get("clip_db", 0), *CLIP_DB):
        out.append(f"master clip_db is {CLIP_DB[0]} to {CLIP_DB[1]}")
    out += _style(score) + _sections(score, bars)
    for name, chop in (score.get("chops") or {}).items():
        out += [f"chop {name!r}: {wrong}" for wrong in _unknown("a chop", chop)]
        if chop.get("part") not in PARTS or not _number(chop.get("from"), 1) or not _number(chop.get("beats"), 0.05, 16):
            out.append(f"chop {name!r}: needs a part, \"from\" (song bar) and \"beats\" 0.05 to 16")
    tracks = [t for t in score.get("tracks") or [] if isinstance(t, dict)]
    names = [t.get("name") for t in tracks]
    if not tracks or not all(isinstance(n, str) and n for n in names) or len(set(names)) != len(names):
        return out + ["tracks is a list, each with a name of its own"]
    listening = {t["name"] for t in tracks if keys_of(t.get("strip"))}
    for t in tracks:            # a key is a track that listens to nothing itself: then all can be made in two rounds
        deaf = tuple(n for n in names if n != t["name"] and n not in listening)
        out += [f"track {t['name']!r}: {wrong}" for wrong in _track(t, names, score, bars, song, deaf)]
    out += _buses(score.get("buses") or {}, names, bars)
    if song is not None and "key" in song:
        out += singer_key(score, song["key"])[0]
    else:               # the song's key is not given: only what a take says by itself can be judged
        out += singer_key({**score, "tracks": [t for t in tracks if "sound" not in t]}, None)[0]
    if _number(score.get("bpm"), *BPM):
        out += _off_grid(score)
    out += [wrong for item in score.get("fx") or [] for wrong in _fx(item, names, bars)]
    if out:
        return out
    from . import drop_leads        # read here: ``drop_leads`` reads modules that read this one

    return drop_leads.faults(score)


def singer_key(score: dict, song_key: str | None) -> tuple[list[str], int | None]:
    """What is wrong between the singer's key and the remix's, read from the score alone, and the remix bar it is at: a take
    of the singer is moved only by its own "pitch", a tune of the song on a new instrument by the score's key. ``check``
    refuses with it and the finished check (``checks``, line ``singer_key``) faults with it, so the two cannot disagree.
    Limit: maqam songs are not treated apart."""
    from .render_parts import transposition         # read here: ``render_parts`` itself reads this module

    tracks = [t for t in score.get("tracks") or [] if isinstance(t, dict)]
    takes = [(t, p) for t in tracks if t.get("part") in VOICE_PARTS for p in t.get("play") or []
             if isinstance(p, dict) and "take" in p and _number(p.get("pitch", 0))]

    def level(track: dict) -> float:
        return track["level"] if _number(track.get("level", 0)) and "level" in track else 0.0

    # a moved copy well under the same take at the same place is a harmony beneath the singer, not the singer moved
    takes = [(t, p) for t, p in takes
             if not any(q["take"] == p["take"] and q.get("at") == p.get("at") and q.get("pitch", 0) != p.get("pitch", 0)
                        and level(u) >= level(t) + HARMONY_UNDER_DB for u, q in takes)]
    if not takes:
        return [], None
    moves = sorted({p.get("pitch", 0) for _, p in takes}, key=abs)
    far = [(t, p) for t, p in takes if abs(p.get("pitch", 0)) > SINGER_MOST and not (p.get("why") or t.get("why"))]
    tuned = any("tune" in p for t in tracks if "sound" in t for p in t.get("play") or [] if isinstance(p, dict))
    shift = transposition(song_key, score.get("key"))
    apart = max(((shift - m + 6) % 12 - 6 for m in moves), key=abs) if tuned else 0
    wrong = []
    if apart:
        wrong.append(f"the new instruments play the song's tune {abs(apart):g} semitones from where the singer sings it (the score's key "
                     f"{score.get('key')}, the song's {song_key}): give every singer take the same \"pitch\" move, or keep the song's key")
    if far:
        wrong.append(f"the singer is moved {far[0][1]['pitch']:+g} semitones, more than {SINGER_MOST}, and neither the take nor the track says \"why\"")
    at = far[0][1].get("at") if far else takes[0][1].get("at") if wrong else None
    return wrong, int(at) if _number(at) else None


def manual() -> str:
    """The score as the producer reads it, with every sound there is."""
    return (__doc__ or "").strip() + "\n\n" + sound_registry.manual()
