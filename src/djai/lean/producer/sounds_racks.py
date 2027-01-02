"""The racks the five styles need (DJAI-683): ``rack.<name>``, each two to four registered sounds played as one
(``racks``). Nothing here is taken from a commercial product: our own sounds and the free recordings of the packs, put
together our own way. Levels are set so that the usual part of a role sits where the yardstick's table puts that role.
Nobody has heard any of them.

Where Surge XT plays, a layer on one of the older sounds (``sound_registry.OLDER``) is the newer sound's instead, or is left
out (``newer=``, with its own level trim).
"""
from __future__ import annotations

from functools import partial

import numpy as np

from . import drum_maker, racks, sound_registry
from . import sounds_bass, sounds_drums, sounds_hits, sounds_instruments, sounds_surge, sounds_synth, surge_door  # noqa: F401 - layers first
from .racks import Layer as L
from .racks import Rack
from .sound_registry import Event, Param, Sound, register

PLATE = (("reverb", {"space": "plate", "decay_s": 1.4, "mix": 0.16}),)
ROOM = (("reverb", {"space": "room", "mix": 0.12}),)
WIDE = (("chorus", {"mix": 0.3, "rate_hz": 0.5}),)
GLUE = (("compressor", {"ratio": 2.5, "threshold_db": -8, "attack_ms": 15, "release_ms": 120}),)


def _air(hz: float) -> tuple:
    return (("eq", {"highpass": hz, "high_shelf_db": 3.0}),)


# dB that brings the usual part of each to its role's level, read with the yardstick before any trim
TRIM = {"festival_lead": 5.3, "wide_pluck": 5.8, "pipe_over_pad": 6.3, "pluck_wood_soft": 6.5, "pluck_bright_spark": 3.7, "violin_shine": 0.4, "marimba_glass": -2.1, "air_piano": 1.0, "deep_chord": 0.4, "brass_stab": 0.5, "warm_keys": 5.7, "supersaw_wall": 8.3, "house_organ": 6.8, "strings_swell": -1.1, "dark_pad": 7.7, "choir_air": -5.4, "log_sub": -1.4, "reese_sub": -1.4, "growl_sub": -2.1, "kick_festival": 3.8, "kick_club": 4.6, "kick_deep": 3.7, "kick_dembow": 5.2, "clap_stack": 4.1}
RACKS: dict[str, Rack] = {}


SURGE = surge_door.ready()
# the level trim of a rack whose layers are the newer ones
NEWER_TRIM = {"festival_lead": 5.3, "wide_pluck": 6.7, "pluck_wood_soft": 6.3, "deep_chord": 0.4, "supersaw_wall": 4.8}


def _rack(name: str, kind: str, role: str, words: str, layers: tuple, low: float = 0.0, high: float = 127.0, chain: tuple = (),
          newer: tuple = ()):
    new = SURGE and newer
    RACKS[name] = Rack(name, kind, role, words, newer if new else layers, low, high, chain, NEWER_TRIM[name] if new else TRIM[name])


# ---- leads ------------------------------------------------------------------------------------------------------------
_rack("festival_lead", "notes", "lead", "Festival lead: a wide stacked saw lead, its octave below and a short pluck on the attack, in a plate; the main hook of a drop.",
      (L("lead.supersaw"), L("pluck.festival", db=-6), L("lead.supersaw", octave=-1, db=-9, values={"width": 0.35, "bright": 0.4})), 60, 84, PLATE,
      newer=(L("lead.club"), L("pluck.pop", db=-6), L("chords.wide", octave=-1, db=-11, values={"width": 0.3, "brightness": 0.4})))
_rack("wide_pluck", "notes", "lead", "Wide pluck: a bright pluck, a thin octave above and a wooden mallet under it, spread by chorus; hooks and arps.",
      (L("pluck.festival"), L("lead.pluck", octave=1, db=-9), L("mallet.made_marimba", db=-10)), 55, 84, WIDE,
      newer=(L("pluck.pop"), L("pluck.pop", octave=1, db=-9), L("mallet.made_marimba", db=-10)))
_rack("pipe_over_pad", "notes", "lead", "Airy synthesizer pipe over a warm pad an octave down: a breathy maqam line with a bed that follows it; breaks and verses.",
      (L("synth.pipe_airy"), L("pad.warm", octave=-1, db=-14, values={"attack": 0.12, "release": 0.5})), 60, 84, ROOM)
_rack("pluck_wood_soft", "notes", "lead", "Woody synthesizer pluck with a soft round pluck under it: the woody string in front, body from behind; oriental riffs. "
      "Soft: about 1 % of its power is over 2.5 kHz (a bright lead has about 20 %), so it is not a drop's lead.",
      (L("synth.pluck_wood", values={"glide": 0.0}), L("pluck.deep", db=-9)), 48, 76, ROOM,
      newer=(L("synth.pluck_wood", values={"glide": 0.0}), L("pluck.pop", db=-9)))
_rack("pluck_bright_spark", "notes", "lead", "Bright synthesizer pluck with sparkle: a recorded zither beside it and a tiny thumb piano an octave up; bright runs.",
      (L("synth.pluck_bright"), L("zither.tranh", db=-8, pan=0.3), L("mallet.made_kalimba", octave=1, db=-17, pan=-0.3)), 60, 84, PLATE)
_rack("violin_shine", "notes", "lead", "Solo violin with the section an octave under it: a singing hook with weight; Arabic lines over a drop or a break.",
      (L("strings.violin"), L("strings.section", octave=-1, db=-12)), 57, 84, PLATE)
_rack("marimba_glass", "notes", "lead", "Marimba with a faint glass bell an octave up: wood you can hear over a busy drum part; afro house and amapiano hooks.",
      (L("mallet.marimba"), L("bell.fm", octave=1, db=-18, values={"decay": 0.9})), 55, 84, ROOM)

# ---- chords -----------------------------------------------------------------------------------------------------------
_rack("air_piano", "notes", "chords", "Grand piano with air: the recorded grand in front and a high moving haze behind it, in a small room; house and break chords.",
      (L("piano.grand"), L("pad.moving", db=-19, chain=_air(900), values={"attack": 0.2})), 48, 84, ROOM)
_rack("deep_chord", "notes", "chords", "Deep house chord: a warm Rhodes, a soft pluck on its edge and a low pad behind, glued; off-beat and held chords. "
      "Dark by design: under 1 % of its power is over 500 Hz, so no part that must carry the highs.",
      (L("epiano.rhodes"), L("pluck.deep", db=-8), L("pad.warm", db=-15, values={"attack": 0.15, "release": 0.4})), 48, 79, WIDE + ROOM,
      newer=(L("epiano.rhodes"), L("pluck.pop", db=-8), L("pad.warm", db=-15, values={"attack": 0.15, "release": 0.4})))
_rack("brass_stab", "notes", "chords", "Big brass stab: trumpet and trombone with a synth brass and a saw doubling them, glued; drop hits and answers.",
      (L("brass.stabs", db=6), L("stab.brass", db=-5), L("stab.saw", db=-11)), 48, 72, GLUE + ROOM)
_rack("warm_keys", "notes", "chords", "Warm keys: a mellow FM electric piano with a reedy Wurlitzer in it for bite; amapiano and deep house comping.",
      (L("keys.epiano"), L("epiano.wurli", db=-9)), 48, 84, WIDE)
_rack("supersaw_wall", "notes", "chords", "Supersaw wall: wide chords, a short stab on the front of each and a warm pad behind; the drop of a club or festival remix.",
      (L("chords.supersaw"), L("stab.saw", db=-9), L("pad.warm", db=-13, values={"attack": 0.05, "release": 0.3})), 52, 79, GLUE,
      newer=(L("chords.wide"), L("stab.saw", db=-9), L("pad.warm", db=-13, values={"attack": 0.05, "release": 0.3})))
_rack("house_organ", "notes", "chords", "House organ: the knocking organ with a pipe organ behind for size and a saw stab for the edge; off-beat chords.",
      (L("keys.organ"), L("organ.pipe", db=-15), L("stab.saw", db=-13)), 48, 79, ROOM)
_rack("strings_swell", "notes", "chords", "Strings that swell: the bowed section rising over a warm pad, in a hall; builds, breaks and the lift before a drop.",
      (L("strings.section", values={"attack": 0.35}), L("pad.warm", db=-11, values={"attack": 0.7})), 48, 79,
      (("reverb", {"space": "hall", "decay_s": 2.0, "mix": 0.22}),))

# ---- textures ---------------------------------------------------------------------------------------------------------
_rack("dark_pad", "notes", "texture", "Dark pad that moves: a low slow bed with a restless higher layer swinging in it; under verses and breaks.",
      (L("pad.dark"), L("pad.moving", octave=1, db=-13, values={"attack": 1.2, "movement": 0.8})), 36, 60, WIDE)
_rack("choir_air", "notes", "texture", "Choir with air: low tenors singing ah over a warm pad, a thin high haze above; D3 to B3, under a break or a lift.",
      (L("choir.ah"), L("pad.warm", db=-10), L("pad.moving", octave=1, db=-20, chain=_air(1500), values={"attack": 0.8})), 50, 59,
      (("reverb", {"space": "hall", "mix": 0.2}),))

# ---- basses -----------------------------------------------------------------------------------------------------------
_rack("log_sub", "notes", "bass", "Log drum over its own sub: the wooden knock and slide on top, a clean long sub that falls with it below; amapiano drops.",
      (L("bass.808", values={"drive": 0.1, "drop": 0, "decay": 0.9, "glide": 0.07}), L("bass.log", db=2)), 31, 52)
_rack("reese_sub", "notes", "bass", "Reese over a clean sub: the moving wide saws high above 150 Hz, one steady mono note under them; long dark lines.",
      (L("bass.sub", values={"glide": 0.07}), L("bass.reese", db=1, values={"glide": 0.07, "width": 0.7})), 28, 52)
_rack("growl_sub", "notes", "bass", "Growl over a clean sub: the FM edge of the bass on top, the weight from a plain sine below; bass house answers.",
      (L("bass.sub", values={"glide": 0.0}), L("bass.fm", db=1, values={"brightness": 0.65, "metal": 0.4, "drive": 0.5})), 28, 52)

# ---- drums ------------------------------------------------------------------------------------------------------------
_rack("kick_festival", "drum", "kick", "Festival kick in three parts: a tuned driven tail, a hard body above it and a separate click on the front; big drops.",
      (L("bass.808", note=31, held=0.28, values={"drive": 0.5, "decay": 0.45, "drop": 24}), L("kick.hard", db=-2, values={"length": 0.22}),
       L("kick.slap", db=-12, chain=(("eq", {"highpass": 2000, "highpass_slope": 24}),), values={"length": 0.14, "click": 1.0})), chain=GLUE)
_rack("kick_club", "drum", "kick", "Club kick: a tuned tail under a punchy body with its click; four to the floor, the tail set to the song's root.",
      (L("bass.808", note=33, held=0.22, values={"drive": 0.2, "decay": 0.4, "drop": 18}), L("kick.punch", db=-2, values={"length": 0.25})), chain=GLUE)
_rack("kick_deep", "drum", "kick", "Deep kick: a long soft tuned tail under a round body; afro house and deep house, where the low end should breathe.",
      (L("bass.808", note=29, held=0.34, values={"drive": 0.1, "decay": 0.7, "drop": 12}), L("kick.afro", db=-4, values={"length": 0.3})))
_rack("kick_dembow", "drum", "kick", "Dembow kick: a short tuned tail under the woody reggaeton knock; stops in time to leave room for the bass.",
      (L("bass.808", note=34, held=0.12, values={"drive": 0.25, "decay": 0.3, "drop": 14}), L("kick.reggaeton", db=-1)), chain=GLUE)
_rack("clap_stack", "drum", "snare", "Stacked clap: a club clap for the body, a dry snap on the front and a group of hands around it; the two and the four.",
      (L("clap.club"), L("clap.snap", db=-7), L("hit.clap_group", db=-9, pan=0.15)), chain=ROOM)


def _held(rack: Rack, out, events, rate: int, values: dict):
    """A snare or clap rack's sum held as the other drums are: no hit's tips far over it, and a clap at a clap's loudness."""
    starts = sorted({max(0, int(round((e.start - 0.02) * rate))) for e in events if e.velocity > 0})   # a layer may lead in
    for at, after in zip(starts, [*starts[1:], len(out)]):
        out[at:after] = drum_maker.tame(out[at:after], rate)
    if "clap" in rack.name and starts:                 # one gain for the whole part, read on a full hit: velocity stays
        one = drum_maker.tame(racks.play(rack, [Event(0.05, 0.25, 0.0, 1.0, 0)], rate, values), rate)
        out *= np.float32(10 ** ((drum_maker.CLAP_LUFS - drum_maker.loud_100(one, rate)) / 20))
    return out


def _make(rack: Rack):
    def make(events, rate, values):
        out = racks.play(rack, events, rate, values)
        return _held(rack, out, events, rate, values) if rack.role == "snare" else out
    return make


def _add(rack: Rack) -> None:
    every = sound_registry.sounds()
    ready = partial(lambda r: all(sound_registry.sounds()[layer.sound].ready() for layer in r.layers), rack)
    licences = "; ".join(sorted({every[layer.sound].licence for layer in rack.layers}))
    params = {"blend": Param(-12, 6, 0, "dB on every layer but the first")}
    notes = [layer.note for layer in rack.layers if layer.note is not None]
    if notes:
        params["tune"] = Param(24, 43, notes[0], "the note of the tail (MIDI): set it to the song's root")
    register(Sound(f"rack.{rack.name}", rack.kind, rack.role, rack.words, _make(rack), licences, rack.low, rack.high, params, ready))


for _one in RACKS.values():
    _add(_one)
