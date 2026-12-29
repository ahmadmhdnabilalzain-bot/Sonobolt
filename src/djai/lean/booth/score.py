"""The score: what the DJ writes to play the booth. ``check`` refuses what cannot be played, in words he can act on.

::

    {"bars": 96,                                  # length of the mix in bars
     "tempo": [[1, 122], [33, 122], [41, 126]],   # [mix bar, BPM]; straight line between points, a jump = two points on one bar
     "plays": [{
        "id": "a1", "song": "02",
        "from": 17, "at": 1, "bars": 16,          # song bar 17 starts on mix bar 1 and plays for 16 mix bars
        "loop": 4,                                # optional: repeat the first 4 mix bars of it (0.25 = one beat)
        "key": -1,                                # optional: semitones, -3 to 3, fractions too: 0.5 is a quarter tone
        "time": 1,                                # optional: mix bars per song bar: 1, 2 (song in half time) or 0.5
        "bpm": 96,                                # optional: this deck at its own tempo (sync off), see below
        "bend": [{"at": 9, "beats": 1, "percent": 4}],   # optional: a push or a drag on the platter, pitch and all
        "reverse": false,
        "echo_beats": 0.75,                       # optional: spacing of its echo, 0.0625 to 4 beats
        "echo_feedback": 0.55,                    # optional: 0 (one repeat) to 0.9 (long tail)
        "echo_pingpong": false,                   # optional: repeats go left, right, left ...
        "reverb_damping": 0.4,                    # optional: 0 (bright tail) to 1 (dull)
        "resonance": 0.8,                         # optional: of its hp and lp, 0.5 (flat) to 8 (whistles at the cutoff)
        "reverb_size": 0.7,                       # optional: 0 (small room) to 1 (hall)
        "wide": false,                            # optional: true lifts the key and tempo limits (see below)
        "stretcher": "standard",                  # optional: "signalsmith" stretches voice and music another way
        "ride": [[17, 0], [25, -26], [30, 0]],    # optional: the hand on the pitch, ms later (+) at each mix bar, see below
        "nudge_ms": 0,                            # optional: the whole play later (+) or earlier (-), up to 100 ms
        "duck": {"under": "a1", "of": "kick", "depth_db": 9, "release_ms": 250},          # optional, see below
        "trim_db": 0,                             # optional: -12 to 12 dB on top of the automatic level of the song
        "eq_hz": [150, 2500],                     # optional: where low ends and high begins
        "polarity": 1,                            # optional: -1 turns the waveform upside down
        "fade_in_ms": 4, "fade_out_ms": 4,        # optional: length of the cut in and out, 1 to 30000 ms
        "fade_shape": "linear",                   # optional: of those two: linear, equal_power, scurve, exp
        "roll": {"at": 8, "beats": 4, "slice": 0.5},                # optional: repeat half a beat for 4 beats
        "gate": {"at": 12, "beats": 4, "every": 0.5, "open": 0.5},  # optional: chop, sound for half of every half beat
        "colour": [{"kind": "flanger", "at": 9, "beats": 16, "amount": 0.7, "every": 8}],    # optional, see below
        "fx": [{"kind": "colour.phaser", "at": 9, "beats": 8, "amount": 0.6}],  # optional: a chain, see EFFECTS below
        "brake": {"at": 15, "beats": 4},          # optional: the platter slows to a stop from mix bar 15, then silence
        "spinback": {"at": 15, "beats": 2},       # or: thrown backwards, slowing to a stop; "speed": 1 to 8, 4 if left out
        "spinup": {"beats": 2},                   # optional: the platter starts from standstill and is in time after it
        "compressor": {"threshold_db": -16},      # optional: of this deck alone, fields as the master's
        "moves": {"beat": [[1, -60], [5, 0]], "level": [[13, 0], [17, -60]]}}],
     "scratches": [{"at": 15, "song": "02", "part": "voice",      # part: see PARTS OF A SONG below
                    "cue_bar": 21.5, "level": 0, "spec": {...}}],   # see turntable; "cue": "onset" takes the
                                                     # first clean onset at or after cue_bar instead of that very place
     "effects": [{"at": 17, "kind": "uplifter", "beats": 8, "level": -6}],
     "shots": [{"song": "02", "part": "beat", "from": 9.25, "beats": 1, "at": [8.75, 16.75], "level": 0}],
     "master": {"compressor": {"threshold_db": -16, "ratio": 2, "attack_ms": 30, "release_ms": 200, "makeup_db": 2},
                "moves": {"hp": [[15, 20], [17, 800, "slow"]]}},    # optional: the whole mix
     "meant": [{"what": "voices", "from": 17, "to": 19, "why": "call and answer"}],    # optional: clashes he wants
     "tones": [{"note": "A2", "at": 29, "beats": 26, "level": -12, "fade_beats": 2}],   # optional: held notes, any length
     "tune_to": "02",                             # optional: the song every other is tuned to; A = 440 Hz when left out
     "crossfader": [{"a": "a1", "b": "a2", "points": [[5, 0], [5.125, 1]], "curve": "cut"}],   # optional, see below
     "stops": [[16.75, 17]]}                    # optional: where he means the music to stop or fall, at most 2 bars each

PARTS OF A SONG: every song is three files, the full song, the instrumental, and beat and bass (kick, bass, percussion,
snare, hats together). Your controls are made of them:

* ``voice``  the singing (the full song without the instrumental).
* ``music``  the pitched instruments over the beat. Down, the beat and bass file plays alone; between, a crossfade of the two.
* ``beat``   beat and bass. Down, the music goes with it (there is no music without its beat): the voice is then alone.

All three at 0 is the song as it is. There is no drums, bass or melody control: take the bass out with the low EQ or a low
cut (hp), and the low end of the kick goes with it. "music down" leaves beat and bass, and the bass still has a key: check it
against the other song; where they clash, take the bass out; what the bass has above the cut stays. A scratch or a shot takes
``part`` voice, music, beat, instrumental (music with beat and bass) or mix (the whole song). Beat and bass keeps its pitch
when the tempo moves and follows ``key``, like voice and music. The sheet, the sounds and the rehearsal still show drums, bass,
voice and melody, each as measured: they are readings, not controls (beat covers drums and bass, music the melody).

WHAT EACH IS FOR, at the decks:

- loop: hold a phrase while the next song gets ready. roll: the stutter before a drop, the song carrying on underneath.
  gate: chop a held chord or voice into a rhythm.
- key, wide: bring two tunes into the same key, or push one far off for effect. time 2 / 0.5: play a song at half or double.
- low, mid, high, hp, lp (moves): swap the bass over, thin a song out before it leaves, open it up into a drop. voice.hp,
  beat.reverb and the like: the same on one part, so that only the voice echoes away.
- echo_feedback, echo_pingpong, reverb_size, reverb_damping, resonance: how long and how wide a tail is, how sharp a filter.
- brake, spinback: end a song at once and on purpose. spinup: start one from a standstill.
- fade_in_ms, fade_out_ms, fade_shape: how soft a cut is. polarity: only when two copies of a sound cancel or double.
- trim_db: a song that sits too loud or soft. eq_hz: where your bass ends and your highs begin.
- colour, fx: flavour for a build-up or a break. compressor: hold one deck, or the whole mix, together.
- shots: a kick, a stab, a word or a phrase thrown in on top; with key, a tune played from one note; with time "mix", a
  phrase that fits your bars.
- nudge_ms: your hand on the platter, when the findings say two kicks sit apart. duck: make room, so that one song pumps
  under the other's kick or voice.
- master: the whole floor at once: a filter before a drop, a last echo.

``moves``: control -> [[mix bar, value], ...]. Straight line between points, held before the first and after the last; two
points on one bar are a jump. A point may say how the way to the next one goes, ``[bar, value, shape]``: "linear" (also when
left out), "scurve" (eases out and in), "slow" (most of the change late), "fast" (most of it early), "hold" (stays, then
jumps). Controls: voice, music, beat, level, low, mid, high in dB (0 = as the song is, -60 =
off, at most +6, the low, mid and high of the channel +12); hp and lp in Hz (hp cuts what is below, lp what is above); echo and reverb = how much is sent, in dB.

One part alone takes hp, lp, echo and reverb too, written ``part.control``: ``"voice.hp"``, ``"beat.reverb"``. A part's
echo or reverb is fed by the part itself, after its own level move and before the channel's EQ, filters and level: lowering
``level`` does not stop it, lowering the part does.

``brake`` and ``spinback`` take the whole deck (0.5 to 8 beats, inside the play, one of them a play): the song is silent in
this play afterwards, and filters and echoes hear the slowing record. A spinback plays back what this play has already
played, twice its own length, so it cannot come sooner than that after the play starts. Put the silence in ``stops`` if it
is meant.

A play's ``key`` moves at most 3 semitones and its song plays 0.84 to 1.16 times its speed, because further off it sounds
worked on. With ``"wide": true`` on the play that is 12 semitones and 0.5 to 1.5 times, and he is told.

``stretcher``: what keeps the pitch of the voice and the music when a play (or a shot) is stretched or moved in key.
"standard" (when left out) is Rubber Band. "signalsmith" kept a real voice's sound much closer in measurements, and keeps its
width; nobody has judged it by ear yet, so it is a choice and not the way. The bass is stretched the same way under both.

``nudge_ms`` slides a play against the grid, as a hand on the platter does, to sit its kicks on another play's; the findings
give the kick-to-kick error at the start and the end of every overlap.

``ride``: ``[[mix bar, ms], ...]``, as a DJ rides the pitch to hold drifting kicks together: the play sounds that many
milliseconds later at each point, in a straight line between points, held before the first and after the last. The record runs
faster or slower to get there (its pitch with it), at most 0.5 % off the plan (5 ms a second) and 100 ms away. Bring it back to
0 after the join. A reversed play takes none.

``duck``: the play, or one part of it (``"part"``), goes down by ``depth_db`` (1 to 30) whenever ``under`` (another play's
id) kicks (``"of": "kick"``) or sings (``"of": "voice"``), and comes back over ``release_ms`` (20 to 2000). ``under`` may
also name a scratch or a shot, counted as written from 1 ("scratch 1", "shot 2"), with no ``of``: the music then makes room
for as long as that sounds.

``fx``: a chain of up to 8 effects from the EFFECTS list, each ``{"kind", "at", "beats", settings}``, in the order written,
after the colour effects. It goes on a play (``"part"``: that part alone), a shot, a scratch or ``master``; a setting marked
"can move" may be ``[[mix bar, value, shape], ...]``.

``colour``: up to 8 of flanger, phaser, autopan, bitcrusher, distortion, width, one after the other in the order written, on
the deck after its EQ and filters. Each acts from mix bar ``at`` for ``beats`` (up to 64) inside the play. ``amount`` 0 to 1
(width: 0 mono, 0.5 as it is, 1 twice as wide); ``every``: beats of one sweep of flanger, phaser and autopan, 0.25 to 32,
4 when left out. ``mix``: [[mix bar, 0 to 1], ...] brings the effect in and out over time. ``part``: voice, music or
beat, to put it on that part alone.

``spinup`` (0.5 to 8 beats) starts the play's record from standstill, reaching full speed and its written place together.

``master`` is the whole mix, after every channel and before the limiter. ``moves`` takes level, low, mid, high, hp, lp, echo
and reverb as a play does, written at any mix bar (echo and reverb: how loud the effect is next to the mix, in dB; its
``echo_beats`` and ``echo_feedback`` may stand in ``master`` too). ``colour`` is as a play's, anywhere in the mix, no ``part``. ``compressor`` (each part optional) evens out loud and quiet: over ``threshold_db``
(-40 to 0) the level rises only 1 dB for every ``ratio`` (1 to 10) dB, taken in ``attack_ms`` (1 to 200), let go in
``release_ms`` (20 to 1000), then ``makeup_db`` (0 to 12) added.

``roll``: from mix bar ``at``, the first ``slice`` beats (0.125 to 2) come again and again for ``beats`` (up to 16); then the
song is where it would have been without the roll. ``gate``: for ``beats`` (up to 64) from ``at``, the deck sounds for
``open`` (0.1 to 0.9) of every ``every`` beats (0.125 to 2) and is shut for the rest. Both lie inside the play; a reversed
play takes no roll.

``meant``: what a rehearsal would call wrong and he wants all the same: ``what`` is voices, key, kicks, basses, tuning, juggle or
late_entry,
``why`` says why, ``from`` and ``to`` the mix bars (the whole mix when left out). It is then named as meant, not as wrong.
``juggle``: two copies of a break (or a play cut against itself) sit off their place in the bar on purpose; ``from`` and
``to`` are needed, only the check of the drums' place in the bar is left out, and only there; declare kicks or basses too
if those are meant.
``beat_away``: the beat is taken away on purpose (up to 4 bars, voices going on) and slammed back; its bars and the slam are
left out of the checks of holes and level jumps. ``level_jump``: a step in loudness into those bars is wanted. Both need
``from`` and ``to``; nothing else is excused by them, and each is named where it is used.
``late_entry``: a song that lands after the 1 on purpose (after a spin-back, say: "at": 5.5); ``from`` and ``to`` hold the mix
bar it lands in. Its drums are then read against its own landing, so any other slip still counts.

TUNING: songs stand at different tunings, some a third of a semitone apart, and no key name shows it. Every play, shot and
scratch is moved by itself to the mix's one reference (A = 440 Hz, or the song "tune_to" names), voice, music and beat
together; your "key" comes on top. A play may refuse with "tune_off": "why". Two pitched songs more than 10 cents apart,
together or within 2 bars, fail the check "tuning"; where a tuning cannot be read it says so instead of passing ("meant":
"tuning" when you want it all the same). The list of songs and the rehearsal show each song's tuning.

``crossfader``: one line between two plays, ``a`` and ``b`` their ids, as a hand on the mixer. ``points``: [[mix bar, side],
...], side 0 = only ``a``, 1 = only ``b``. ``curve`` "cut" (when left out): a point holds until the next, anything between is
both in full; "blend": the side moves in a straight line, at equal power. The two plays take no ``level`` moves of their own,
and a play is on one line only.

A scratch's spec may be your own row of documented strokes: {"pattern": "chain", "chain": [["chirp", 2], ["tear", 1],
["release", 1]], "beats": 3} ([stroke, repeats, scale 2/3 for triplets]); the lengths must add to "beats".

Each scratch is also checked on its own, hand-written or a named "pattern" (a hand-written one is told which known strokes it
is made of; that fails nothing): its first sound and its cut are on
the grid, "cue_bar" sits on the sound's start, the song it is from is in tune with the song under it, the music under it does
not jump or drop, the scratch is neither buried nor far over it ("level"), and a new song that comes in has its drums. A
pattern is heard on the beat you write: the booth runs the record ahead of the fader where a stroke starts from rest
("raw": true in its spec leaves it as a hand starting on the beat would, 15 to 40 ms late). "spin_back" plays what lies
before its cue.

``bend``: for "beats" from "at" the record runs "percent" (up to 16) faster, or slower with a minus, its pitch with it, and
stays that far on afterwards, as when a hand pushes the platter.

"from" may go back before bar 1 and the play may run past the last bar, as far as the song's file goes: a whole track can fade
in and out with nothing cut off.

``bpm``, also [[mix bar, BPM], ...] to rise or fall along it: the play runs at that tempo whatever the mix's is, as a deck with sync off; the mix's tempo must not move while it
lasts. Its bars then are not the mix's bars: it sounds for "bars" mix bars and uses bars x bpm / mix bpm of the song. Its
kicks drift against a deck on the grid: keep its beat down there, or declare it in "meant".

``tones``: a held note of your own, as long as you write it: "note" ("A2", "F#3"), "at" the mix bar it starts, "beats",
"cents" to bend it, "level", "fade_beats" how softly it comes and goes (1 when left out). It stands at the mix's tuning. The
booth does not judge whether it fits the songs' keys: that is yours.

``effects`` are the booth's own transition sounds, ``kind`` one of: uplifter (noise sweeping up), whoosh (noise passing by),
reverse_swell (a cymbal or chord played backwards), tonal_riser (a note climbing), combo (a noise sweep and a climbing note
together, the fullest riser; it is no impact), sucker (near silence, then a fast suck upwards), roll (hits coming ever
faster), downlifter (a sweep falling). ``at`` is where it LANDS, the sound leading up to it over ``beats``; a downlifter
alone starts there and falls after it. There is no impact sound on its own: "macro.merge" in ``fx`` ends its own build on a
decaying noise hit (low-passed at 5 kHz), which with a short build, level -40 and drop 0 is close to one.

An echo out: raise the send on the last beat and let the play end; the echo rings on after it. For a play ending at mix bar
17: "echo_beats": 0.75, "echo_feedback": 0.6, "moves": {"echo": [[16.75, -60], [16.75, -4], [17, -4]]}.

The made bank sounds: ahh (a voice-like vowel falling from about C#3, 0.6 s), stab (an A minor chord, 0.3 s), horn (D#4 with
A#4, 0.8 s), siren (a tone swinging between 300 and 900 Hz twice a second, 1.5 s), noise (0.5 s).

A shot at its "own speed" runs at the one tempo its song's folder was put on, not with the singer's original timing. A
stretch with the players' own drifting timing (a mawwal, a free intro) has to be made from the recording before the session
(booth.owntime); say so in "needs".

``shots``: a piece cut out of a song (``from`` a song bar, ``beats`` long, 0.125 to 16) and hit on each mix bar in ``at``,
over whatever plays: a kick, a stab, a word, a whole phrase. It runs at the song's own speed and pitch, needs no play of that
song, and goes past every channel control. It may have its own: ``key`` semitones (-12 to 12), one number or a list with one
for each place in ``at``, so a tune can be played from one note; ``time``: "mix" stretches it to the mix's tempo
so a phrase fits its bars; ``hp``, ``lp`` (Hz, held); ``echo`` (send in dB) with ``echo_beats`` and ``echo_feedback``;
``fade_in_ms``, ``fade_out_ms`` of each hit. Do not take an MC's shout (the owner's rule, DJAI-155): the booth cannot hear
what a piece says, so that choice is yours.
"""
from __future__ import annotations

import numpy as np

from ..daw.timeline import TempoMap
from ..stretch import (R3_MISSING, SIGNALSMITH_MISSING, STRETCHERS, VARISPEED_MAX, has_r3_cli,
                       has_signalsmith)
from . import crossfader, facts
from .colour import KINDS as COLOURS, SWEPT
from . import chains
from . import fx_registry
from .song import BEATS, CONTROLS, SAMPLES, DeckSong

OFF = -60.0
DB = (*CONTROLS, "level", "low", "mid", "high", "echo", "reverb")
# The songs are played from three files (DJAI-626): what there is no control for any more, and what does its work
GONE = {"drums": 'there is no drums control: beat and bass are one file; "beat" takes it out, and the low EQ ("low") or a '
                 'low cut ("hp") takes the weight of the kick away',
        "bass": 'there is no bass control: swap the bass with the low EQ ("low": [[bar, -60]]) or a low cut ("hp")',
        "melody": 'there is no melody control: it is "music" now ("music": [[bar, -60]] leaves beat and bass)'}
HZ = {"hp": (20.0, 8000.0), "lp": (120.0, 20000.0)}
PART_FX = ("hp", "lp", "echo", "reverb")        # what one part takes on its own, as "voice.hp"
MAX_DB, MAX_KEY = 6.0, 3
EQ_MAX_DB, TRIM_DB = 12.0, 12.0
EQ_HZ = ((60.0, 600.0), (800.0, 8000.0))      # where the low/mid and the mid/high crossover may lie
MIN_LOOP = 1 / 256                            # bars: a 64th of a beat
FX_FIELDS = {"echo_beats": (0.0625, 4.0), "echo_feedback": (0.0, 0.9), "resonance": (0.5, 8.0), "reverb_size": (0.0, 1.0), "reverb_damping": (0.0, 1.0)}
WIDE_KEY, WIDE_STRETCH = 12, 0.5             # with "wide": true on the play
STRETCH_SAY, STRETCH_MAX = 0.08, 0.16       # over the first he is told, over the second it is refused (a choice, not a source)
PITCH_SAY = 0.005                           # under stretch.VARISPEED_MAX the pitch follows the tempo; from here on he is told
MAX_STOP = 2.0                              # bars
STOPPERS = {"brake": 1.0, "spinback": -4.0}       # the record's speed as the hand takes it; both slow to 0 in a straight line
STOP_BEATS = (0.5, 8.0)
MASTER_MOVES = ("level", "low", "mid", "high", "hp", "lp", "echo", "reverb")
SPIN_SPEED = (1.0, 8.0)
COMPRESSOR = {"threshold_db": (-40.0, 0.0), "ratio": (1.0, 10.0), "attack_ms": (1.0, 200.0), "release_ms": (20.0, 1000.0),
              "makeup_db": (0.0, 12.0)}
MAX_COLOURS, COLOUR_BEATS, EVERY_BEATS = 8, 64.0, (0.25, 32.0)
CHOPS = {"roll": {"at", "beats", "slice"}, "gate": {"at", "beats", "every", "open"}}
CHOP_LIMITS = {"slice": (0.125, 2.0), "every": (0.125, 2.0), "open": (0.1, 0.9)}
CHOP_BEATS = {"roll": 16.0, "gate": 64.0}
MEANT = ("voices", "key", "kicks", "basses", "juggle", "late_entry", "tuning", "beat_away", "level_jump")
SAMPLE_PARTS = SAMPLES                # what a scratch or a shot takes: a control, the instrumental or the whole song
TOP = {"bars", "tempo", "plays", "scratches", "effects", "shots", "master", "meant", "stops", "crossfader", "tune_to", "_tuned", "tones"}
NEEDS_BARS, AWAY_BARS = ("juggle", "late_entry", "beat_away", "level_jump"), 4.0
MAX_NUDGE_MS = 100.0
RIDE_MS_PER_S, RIDE_MAX_MS = 5.0, 100.0        # 0.5 % off the planned tempo at most (set before the first run)
BEND_PERCENT, BEND_MOST_MS = 16.0, 1500.0
TONE_KEYS, TONE_NOTES = {"note", "cents", "at", "beats", "level", "fade_beats", "why"}, (24, 96)
DUCK_KEYS, DUCK_OF = {"under", "of", "depth_db", "release_ms", "part"}, ("kick", "voice")
SHOT_KEYS = {"song", "part", "from", "beats", "at", "level", "why", "key", "time", "hp", "lp", "echo", "echo_beats",
             "echo_feedback", "fade_in_ms", "fade_out_ms", "fx", "stretcher"}
SHOT_MAX_KEY = 12
SHOT_BEATS, MAX_HITS = (0.125, 16.0), 64
CURVES = ("linear", "scurve", "slow", "fast", "hold")
FADE_SHAPES = ("linear", "equal_power", "scurve", "exp")
FADE_MS = (1.0, 30000.0)
KINDS = ("uplifter", "whoosh", "reverse_swell", "tonal_riser", "combo", "sucker", "roll", "downlifter")
KEYS = {"id", "song", "from", "at", "bars", "loop", "key", "time", "reverse", "echo_beats", "moves", "why", "ride", "stretcher", "fx", "nudge_ms", "duck", "wide", "echo_pingpong", "polarity", "trim_db", "eq_hz", "fade_in_ms", "fade_out_ms", "fade_shape",
        *FX_FIELDS, *STOPPERS, *CHOPS, "colour", "spinup", "compressor", "tune_off", "_cents", "bpm", "_free", "_curve", "bend"}


def tempo_map(score: dict, rate: int) -> TempoMap:
    """Beat times of the whole mix; the tempo of a beat is read at its start."""
    pts = [(float(b), float(v)) for b, v in score["tempo"]]
    places = 1 + np.arange(int(np.ceil(score["bars"])) * BEATS + BEATS) / BEATS
    bpm = [_line(pts, b) for b in places]
    return TempoMap(np.concatenate(([0.0], np.cumsum(60.0 / np.asarray(bpm)))), BEATS, rate)


def _line(pts: list[tuple[float, float]], b: float) -> float:
    """Value at ``b``: a straight line between points; on a jump the later value counts."""
    before = [p for p in pts if p[0] <= b + 1e-9]
    after = [p for p in pts if p[0] > b + 1e-9]
    if not before:
        return pts[0][1]
    if not after:
        return before[-1][1]
    (b0, v0), (b1, v1) = before[-1], after[0]
    return v0 + (v1 - v0) * (b - b0) / (b1 - b0)


def frame(tempo: TempoMap, bar: float) -> int:
    """Frame of a place in the mix, bars counted from 1."""
    return int(round(float(tempo.beat_to_seconds((bar - 1) * BEATS)) * tempo.rate))


def stretch_of(play: dict, song: DeckSong, tempo: TempoMap) -> tuple[float, float]:
    """Smallest and largest speed of the song in this play against its own tempo (1.03 = 3 % faster)."""
    beats = np.arange(max(1, int(np.ceil(play["bars"] * BEATS)))) + (play["at"] - 1) * BEATS
    length = np.diff(np.asarray(tempo.beat_to_seconds(np.append(beats, beats[-1] + 1)), float))
    into = np.arange(len(length) + 1) / BEATS
    speed = 60.0 / length / song.bpm * np.diff(used(play, into)) * BEATS
    return float(speed.min()), float(speed.max())


def split_control(control: str) -> tuple[str, str]:
    """``"voice.hp"`` -> ``("voice", "hp")``; a control of the whole channel has no part."""
    part, dot, name = control.partition(".")
    return (part, name) if dot else ("", part)


def used(play: dict, places):
    """Song bars the play has gone through ``places`` mix bars after its start (a number or an array): by its "time", or along
    its own tempo where that rises or falls."""
    if "_curve" not in play:
        return places / float(play.get("time", 1))
    n, at = float(play["bars"]), float(play["at"])
    x = np.linspace(0.0, n, int(np.ceil(n * 64)) + 1)
    f = np.interp(at + x, *zip(*play["_curve"]))                       # song bars a mix bar
    gone = np.concatenate(([0.0], np.cumsum((f[1:] + f[:-1]) / 2 * np.diff(x))))
    return np.interp(places, x, gone) + np.maximum(np.asarray(places, float) - n, 0.0) * f[-1]


def _own(play: dict, pts: list) -> tuple[dict | None, str]:
    """``(play with its tempo written as "time", "")`` for a play with its own "bpm" (a number, or [[mix bar, BPM], ...] that
    it rises and falls along), or ``(None, why not)``."""
    if "time" in play and not play.get("_free"):
        return None, 'give "bpm" (the deck\'s own tempo) or "time", not both'
    line = [(float(b), float(v)) for b, v in pts]
    at, n = float(play["at"]), float(play["bars"])
    end = at + n
    ramp = isinstance(play["bpm"], list)
    own = [(float(b), float(v)) for b, v in play["bpm"]] if ramp else [(at, float(play["bpm"]))]
    if not own or any(not 50 <= v <= 200 for _, v in own):
        return None, "bpm is from 50 to 200"
    if ramp and (any(a[0] >= b[0] for a, b in zip(own, own[1:])) or not at - 1e-6 <= own[0][0] <= own[-1][0] <= end + 1e-6):
        return None, "bpm points are [[mix bar, BPM], ...], rising bars inside the play"
    if ramp and any(k in play for k in ("loop", "roll", "reverse")):
        return None, "a play whose tempo rises or falls takes no loop, roll or reverse"
    mix = [_line(line, at), *(v for b, v in line if at < b < end), _line(line, end - 1e-6)]
    if max(mix) - min(mix) > 1e-3:
        return None, "a play with its own bpm needs the mix at one tempo while it lasts"
    if not ramp:
        return {**play, "time": mix[0] / own[0][1], "_free": True}, ""
    curve = {**play, "_curve": [[b, v / mix[0]] for b, v in own], "_free": True}
    return {**curve, "time": n / float(used(curve, n))}, ""                 # its mean, for what only places words


def own_tempo(score: dict) -> dict:
    """``score`` with every play that runs at its own tempo (sync off) written as the mix bars each of its song bars takes;
    the same score when none does. A play that cannot be is left as it is, for ``check`` to refuse."""
    if not any(isinstance(p, dict) and "bpm" in p and not p.get("_free") for p in score.get("plays", [])):
        return score
    plays = []
    for p in score["plays"]:
        try:
            plays.append((_own(p, score["tempo"])[0] or p) if "bpm" in p else p)
        except (KeyError, TypeError, ValueError):
            plays.append(p)
    return {**score, "plays": plays}


def check(score: dict, songs: dict[str, DeckSong], rate: int = 44100) -> tuple[list[str], list[str]]:
    """``(refused, said)``: what cannot be played, and what plays but he should know."""
    bad, say = [], []
    try:
        bars, pts = float(score["bars"]), score["tempo"]
        assert bars > 0 and pts and all(len(p) == 2 and 50 <= float(p[1]) <= 200 for p in pts)
        assert all(a[0] <= b[0] for a, b in zip(pts, pts[1:]))
    except (KeyError, TypeError, ValueError, AssertionError):
        return ["the score needs bars, and tempo as [[bar, BPM], ...] in order, 50 to 200 BPM"], []
    tempo, seen = tempo_map(score, rate), set()
    bad += crossfader.problems(score)
    if "tune_to" in score and score["tune_to"] not in songs:
        bad.append(f"tune_to is the number of a song of this score; {score['tune_to']!r} is not")
    if extra := set(score) - TOP:
        bad.append(f"unknown {sorted(extra)} in the score; its fields are {', '.join(sorted(TOP))}")
    for k, p in enumerate(score.get("plays", [])):
        name = f"play {p.get('id', k + 1)}"
        try:
            if p["id"] in seen:
                bad.append(f"{name}: the id is used twice")
            seen.add(p["id"])
            if extra := set(p) - KEYS:
                bad.append(f"{name}: unknown {sorted(extra)}")
            song = songs.get(p["song"])
            if song is None:
                bad.append(f"{name}: no song {p['song']}")
                continue
            if "bpm" in p:
                p, why = _own(p, pts)
                if p is None:
                    bad.append(f"{name}: {why}")
                    continue
            at, n, start, time = float(p["at"]), float(p["bars"]), float(p["from"]), float(p.get("time", 1))
            loop = float(p.get("loop") or 0)
            if n <= 0 or at < 1 or at + n > bars + 1 + 1e-6:
                bad.append(f"{name}: bars {at:g} to {at + n:g} do not fit in a mix of {bars:g} bars")
                continue
            if time not in (0.5, 1, 2) and not p.get("_free"):
                bad.append(f"{name}: time is 0.5, 1 or 2")
                continue
            if loop and (loop < MIN_LOOP or loop > n):
                bad.append(f"{name}: a loop is {MIN_LOOP:g} bars (a 64th of a beat) or longer and not longer than the play")
            end = start + float(used(p, loop or n))
            bar_frames = BEATS * 60.0 * song.rate / song.bpm                # the whole file: its lead-in and its tail too
            lo_bar = min(0.0, 1 - song.beat0 / bar_frames)
            hi_bar = max(song.bars + 1, 1 + (len(song.audio["mix"]) - song.beat0) / bar_frames)
            if start < lo_bar - 1e-3 or end > hi_bar + 1e-3:
                bad.append(f"{name}: song {p['song']} has bars 1 to {song.bars}, and its file runs from bar {lo_bar:.2f} to "
                           f"{hi_bar:.2f}; this asks for {start:g} to {end:g}")
            wide = p.get("wide", False)
            if not isinstance(wide, bool):
                bad.append(f"{name}: wide is true or false")
            most_key, most = (WIDE_KEY, WIDE_STRETCH) if wide is True else (MAX_KEY, STRETCH_MAX)
            if "tune_off" in p and not str(p["tune_off"] or "").strip():
                bad.append(f"{name}: tune_off says why the song is left at its own tuning")
            moved = float(p.get("key") or 0) - float(p.get("_cents", 0)) / 100          # his move, without the tuning's
            if abs(moved) > most_key + 1e-6:
                bad.append(f"{name}: key moves at most {most_key} semitones" + ("" if wide else ' (12 with "wide": true)'))
            elif abs(moved) > MAX_KEY + 1e-6:
                say.append(f"{name}: a key move of {p['key']} semitones will sound worked on")
            for field, (low, high) in FX_FIELDS.items():
                if field in p and not low <= float(p[field]) <= high:
                    bad.append(f"{name}: {field} is from {low:g} to {high:g}")
            if not -MAX_NUDGE_MS <= float(p.get("nudge_ms", 0)) <= MAX_NUDGE_MS:
                bad.append(f"{name}: nudge_ms is from {-MAX_NUDGE_MS:g} to {MAX_NUDGE_MS:g}")
            bad += [f"{name}: {m}" for m in (*_duck(p, score), *_stretcher(p), *_ride(p, at, n, tempo), *_bend(p, at, n, tempo))]
            if not -TRIM_DB <= float(p.get("trim_db", 0)) <= TRIM_DB:
                bad.append(f"{name}: trim_db is from {-TRIM_DB:g} to {TRIM_DB:g}")
            if "eq_hz" in p and not (len(p["eq_hz"]) == 2
                                     and all(lo <= float(f) <= hi for f, (lo, hi) in zip(p["eq_hz"], EQ_HZ))):
                bad.append(f"{name}: eq_hz is [low crossover, high crossover], {EQ_HZ[0][0]:g} to {EQ_HZ[0][1]:g} and "
                           f"{EQ_HZ[1][0]:g} to {EQ_HZ[1][1]:g} Hz")
            if p.get("polarity", 1) not in (1, -1):
                bad.append(f"{name}: polarity is 1 or -1")
            for field in ("fade_in_ms", "fade_out_ms"):
                if field in p and not FADE_MS[0] <= float(p[field]) <= FADE_MS[1]:
                    bad.append(f"{name}: {field} is from {FADE_MS[0]:g} to {FADE_MS[1]:g}")
            if p.get("fade_shape", "linear") not in FADE_SHAPES:
                bad.append(f"{name}: fade_shape is one of {', '.join(FADE_SHAPES)}")
            bad += [f"{name}: {m}" for m in (*_stopper(p, at, n), *_chops(p, at, n), *_colours(p.get("colour", []), at, n),
                                             *_compressor(p.get("compressor", {})), *_spinup(p, n),
                                             *fx_registry.check(p.get("fx", []), at, at + n, parts=CONTROLS))]
            if not isinstance(p.get("echo_pingpong", False), bool):
                bad.append(f"{name}: echo_pingpong is true or false")
            lo, hi = stretch_of(p, song, tempo)
            worst = max(hi - 1, 1 - lo)
            if worst > most:
                bad.append(f"{name}: song {p['song']} ({song.bpm:g} BPM) would play at {lo:.2f} to {hi:.2f} times its speed; "
                           f"the limit is {1 - most:.2f} to {1 + most:.2f}")
            elif worst > STRETCH_SAY:
                say.append(f"{name}: song {p['song']} plays at {lo:.2f} to {hi:.2f} times its speed; voices may sound worked on")
            elif PITCH_SAY < worst <= VARISPEED_MAX and not p.get("key"):
                say.append(f"{name}: so close to its own tempo the song is played like a record, so its pitch moves too: up to "
                           f"{1200 * np.log2(1 + worst):.0f} hundredths of a semitone")
            if (p.get("key") or worst > VARISPEED_MAX) and not has_r3_cli():
                bad.append(f"{name}: {R3_MISSING}")
            bad += [f"{name}: {m}" for m in _moves(p.get("moves") or {}, at, n)]
        except (KeyError, TypeError, ValueError) as exc:
            bad.append(f"{name}: {type(exc).__name__} {exc}")
    for e in score.get("effects", []):
        if e.get("kind") not in KINDS or not 0 < float(e.get("beats", 0)) <= 64 or not 1 <= float(e.get("at", 0)) <= bars + 1:
            bad.append(f"effect at {e.get('at')}: kind is one of {', '.join(KINDS)}; beats 1 to 64; at inside the mix")
    for s in score.get("scratches", []):
        if s.get("song") not in songs or s.get("part") not in SAMPLE_PARTS or not {"at", "cue_bar", "spec"} <= set(s):
            bad.append(f"scratch at {s.get('at')}: {GONE[s['part']]}" if s.get("part") in GONE else
                       f"scratch at {s.get('at')}: needs at, song, part ({', '.join(SAMPLE_PARTS)}), cue_bar and spec")
        elif why := _spec(s, pts, rate):
            bad.append(f"scratch at {s['at']}: {why}")
    bad += [f"master: {m}" for m in _master(score.get("master", {}), bars)]
    for k, s in enumerate(score.get("shots", [])):
        bad += [f"shot {k + 1}: {m}" for m in _shot(s, songs, bars)]
        bad += [f"shot {k + 1}: {m}" for m in fx_registry.check(s.get("fx", []) if isinstance(s, dict) else [], 1, bars + 1)]
        if isinstance(s, dict) and s.get("part") in ("beat", "instrumental") and (s.get("key") or s.get("time") == "mix") and not has_r3_cli():
            bad.append(f"shot {k + 1}: {R3_MISSING}")
        try:
            song = songs[s["song"]]
            off = max(abs(_line([(float(b), float(v)) for b, v in pts], float(at)) / song.bpm - 1) for at in s["at"])
            if float(s["beats"]) > 1 and off > PITCH_SAY and s.get("time", "song") != "mix":
                say.append(f"shot {k + 1}: it runs at {song.bpm:g} BPM, {100 * off:.1f} % off the mix, so it drifts off the beat")
        except (KeyError, TypeError, ValueError):
            pass                     # refused above
    for k, t in enumerate(score.get("tones", [])):
        bad += [f"tone {k + 1}: {m}" for m in _tone(t, bars)]
    for k, s in enumerate(score.get("scratches", [])):
        bad += [f"scratch {k + 1}: {m}" for m in fx_registry.check(s.get("fx", []), 1, bars + 1)]
    for m in score.get("meant", []):
        if (not isinstance(m, dict) or set(m) - {"what", "from", "to", "why"} or m.get("what") not in MEANT
                or not str(m.get("why", "")).strip() or (m["what"] in NEEDS_BARS and not {"from", "to"} <= set(m))
                or (m["what"] == "beat_away" and not 0 < float(m.get("to", 0)) - float(m.get("from", 0)) <= AWAY_BARS)):
            bad.append(f"meant: {{\"what\": {' or '.join(MEANT)}, \"why\"}}, and may take from and to (juggle needs both, and so do late_entry, level_jump and beat_away, a beat_away being up to 4 bars)")
    for stop in score.get("stops", []):
        try:
            a, b = (float(v) for v in stop)
            ok = 1 <= a < b <= bars + 1 and b - a <= MAX_STOP
        except (TypeError, ValueError):
            ok = False
        if not ok:
            bad.append(f"stop {stop}: [from bar, to bar] inside the mix, at most {MAX_STOP:g} bars")
    return bad, say


def _spec(scratch: dict, pts: list, rate: int) -> str | None:
    """Why the turntable would not play this spec, read without the audio; None when it would try."""
    from . import turntable      # deferred: only a score with scratches needs it

    spec = scratch["spec"]
    try:
        if not isinstance(spec, dict):
            return "spec must be an object"
        bpm = _line([(float(b), float(v)) for b, v in pts], float(scratch["at"]))
        beats = float(spec.get("beats"))
        if not 0 < beats <= turntable.MAX_BEATS:
            return f"beats must be over 0 and at most {turntable.MAX_BEATS}"
        if "pattern" in spec:
            turntable._pattern(spec, bpm, rate, [])
        else:
            turntable._read(spec, 60.0 / bpm)
    except turntable.Refused as exc:
        return str(exc)
    except (TypeError, ValueError):
        return "spec: beats and at must be numbers"
    return None


def bend_points(play: dict, tempo) -> list:
    """The bends of a play as ``[[mix bar, ms later]]``: the record runs "percent" faster while each lasts and stays as far on."""
    points, late = [[float(play["at"]), 0.0]], 0.0
    for b in sorted(play["bend"], key=lambda b: b["at"]):
        a, z = float(b["at"]), float(b["at"]) + float(b["beats"]) / BEATS
        points.append([a, late])
        late -= float(b["percent"]) / 100 * (frame(tempo, z) - frame(tempo, a)) / tempo.rate * 1000
        points.append([z, late])
    return points


def _bend(play: dict, at: float, n: float, tempo) -> list[str]:
    if "bend" not in play:
        return []
    said = ['bend is [{"at": mix bar, "beats": how long, "percent": faster (+) or slower (-)}, ...], one after the other']
    if "ride" in play or play.get("reverse"):
        return ["a play takes a bend or a ride, and a reversed play neither"]
    try:
        bends = sorted(play["bend"], key=lambda b: b["at"])
        if not bends or any(set(b) != {"at", "beats", "percent"} for b in bends):
            return said
        spans = [(float(b["at"]), float(b["at"]) + float(b["beats"]) / BEATS, float(b["percent"]), float(b["beats"])) for b in bends]
    except (KeyError, TypeError, ValueError):
        return said
    if any(not 0 < beats <= 16 or not 0 < abs(p) <= BEND_PERCENT for _, _, p, beats in spans):
        return [f"bend: beats up to 16, percent up to {BEND_PERCENT:g} either way"]
    if any(a < at - 1e-6 or z > at + n + 1e-6 for a, z, _, _ in spans) or any(x[1] > y[0] + 1e-6 for x, y in zip(spans, spans[1:])):
        return ["bend: inside the play, one after the other"]
    if max(abs(ms) for _, ms in bend_points(play, tempo)) > BEND_MOST_MS:
        return [f"bend: the record ends more than {BEND_MOST_MS:g} ms from its place"]
    return []


def _tone(t: dict, bars: float) -> list[str]:
    from .soundshot import midi      # deferred: it reads songs

    said = ['a tone is {"note": "A2", "at": mix bar, "beats": how long, and may take "cents", "level", "fade_beats"}']
    if not isinstance(t, dict) or set(t) - TONE_KEYS or not {"note", "at", "beats"} <= set(t):
        return said
    try:
        note, at, beats = midi(t["note"]), float(t["at"]), float(t["beats"])
        soft, cents, level = float(t.get("fade_beats", 1)), float(t.get("cents", 0)), float(t.get("level", 0))
    except (TypeError, ValueError, IndexError):
        return said
    if not TONE_NOTES[0] <= note <= TONE_NOTES[1]:
        return ["a tone lies between C1 and C7"]
    if not (1 <= at and 0 < beats and at + beats / BEATS <= bars + 1 + 1e-6):
        return ["at and beats lie inside the mix"]
    if not 0 < soft <= beats / 2 or abs(cents) > 100 or not -60 <= level <= MAX_DB:
        return [f"fade_beats is up to half its length, cents -100 to 100, level -60 to {MAX_DB:g}"]
    return []


def _ride(play: dict, at: float, n: float, tempo) -> list[str]:
    if "ride" not in play:
        return []
    points = play["ride"]
    if (not isinstance(points, list) or not points or any(len(pt) != 2 for pt in points)
            or any(a[0] >= b[0] for a, b in zip(points, points[1:]))):
        return ["ride is [[mix bar, ms], ...], each bar after the one before"]
    if any(not at - 1e-6 <= float(bar) <= at + n + 1e-6 for bar, _ in points):
        return [f"ride: a point lies outside this play (mix bars {at:g} to {at + n:g})"]
    if any(abs(float(ms)) > RIDE_MAX_MS for _, ms in points):
        return [f"ride: at most {RIDE_MAX_MS:g} ms from the plan"]
    for (a, x), (b, y) in zip(points, points[1:]):
        seconds = (frame(tempo, b) - frame(tempo, a)) / tempo.rate
        if abs(float(y) - float(x)) > RIDE_MS_PER_S * seconds + 1e-6:
            return [f"ride: from bar {a:g} to {b:g} it would run more than 0.5 % off the plan"]
    if play.get("reverse"):
        return ["a reversed play takes no ride"]
    return []


def _stretcher(item: dict) -> list[str]:
    choice = item.get("stretcher", "standard")
    if choice not in STRETCHERS:
        return [f"stretcher is one of {', '.join(STRETCHERS)}"]
    return [SIGNALSMITH_MISSING] if choice == "signalsmith" and not has_signalsmith() else []


def thrown(score: dict, name) -> tuple[str, dict] | None:
    """``("scratches" or "shots", it)`` for the name "scratch 2" or "shot 1", counted as written from 1; else None."""
    kind, _, number = str(name).partition(" ")
    listed = {"scratch": "scratches", "shot": "shots"}.get(kind)
    if not listed or not number.isdigit() or not 1 <= int(number) <= len(score.get(listed, [])):
        return None
    return listed, score[listed][int(number) - 1]


def _duck(play: dict, score: dict) -> list[str]:
    if "duck" not in play:
        return []
    d = play["duck"]
    said = ('duck is {"under": play id, "of": "kick" or "voice", "depth_db"} or {"under": "scratch 1" or "shot 1", "depth_db"}, '
            'and may take "release_ms" and "part"')
    if not isinstance(d, dict) or set(d) - DUCK_KEYS or not {"under", "depth_db"} <= set(d):
        return [said]
    others = {q.get("id") for q in score.get("plays", []) if isinstance(q, dict)} - {play.get("id")}
    if d["under"] not in others:
        if not thrown(score, d["under"]):
            return ["duck: under is the id of another play, or a scratch or a shot of this score, as \"shot 1\""]
        if d.get("of", "sound") != "sound":
            return ["duck: under a scratch or a shot, leave \"of\" out: it goes down while that sounds"]
    elif d.get("of") not in DUCK_OF:
        return [f"duck: of is one of {', '.join(DUCK_OF)}"]
    if not 1 <= float(d["depth_db"]) <= 30:
        return ["duck: depth_db is from 1 to 30"]
    if not 20 <= float(d.get("release_ms", 250)) <= 2000:
        return ["duck: release_ms is from 20 to 2000"]
    if "part" in d and d["part"] not in CONTROLS:
        return [f"duck: {GONE.get(d['part'], 'part is one of ' + ', '.join(CONTROLS))}"]
    return []


def _shot(s: dict, songs: dict, bars: float) -> list[str]:
    try:
        if extra := set(s) - SHOT_KEYS:
            return [f"unknown {sorted(extra)}"]
        song = songs.get(s["song"])
        if song is None:
            return [f"no song {s['song']}"]
        if s["part"] not in SAMPLE_PARTS:
            return [GONE.get(s["part"], f"part is one of {', '.join(SAMPLE_PARTS)}")]
        start, beats, hits = float(s["from"]), float(s["beats"]), [float(a) for a in s["at"]]
        if not SHOT_BEATS[0] <= beats <= SHOT_BEATS[1]:
            return [f"beats from {SHOT_BEATS[0]:g} to {SHOT_BEATS[1]:g}"]
        if start < 1 or start + beats / BEATS > song.bars + 1 + 1e-6:
            return [f"song {s['song']} has bars 1 to {song.bars}"]
        if not 1 <= len(hits) <= MAX_HITS or not all(1 <= a < bars + 1 for a in hits):
            return [f"at is a list of 1 to {MAX_HITS} mix bars inside the mix"]
        if not -60 <= float(s.get("level", 0)) <= MAX_DB:
            return [f"level from -60 to {MAX_DB:g}"]
        keys = s.get("key", 0)
        keys = keys if isinstance(keys, list) else [keys] * len(hits)
        if len(keys) != len(hits) or any(abs(float(k)) > SHOT_MAX_KEY + 0.5 for k in keys):    # tuning may add half
            return [f"key is {-SHOT_MAX_KEY} to {SHOT_MAX_KEY}, one number or one for each place in at"]
        if said := _stretcher(s):
            return said
        if s.get("time", "song") not in ("song", "mix"):
            return ['time is "song" (its own speed) or "mix"']
        for c, (low, high) in HZ.items():
            if c in s and not low <= float(s[c]) <= high:
                return [f"{c} from {low:g} to {high:g}"]
        if "echo" in s and not -60 <= float(s["echo"]) <= MAX_DB:
            return [f"echo from -60 to {MAX_DB:g}"]
        for field in ("echo_beats", "echo_feedback"):
            if field in s and not FX_FIELDS[field][0] <= float(s[field]) <= FX_FIELDS[field][1]:
                return [f"{field} is from {FX_FIELDS[field][0]:g} to {FX_FIELDS[field][1]:g}"]
        for field in ("fade_in_ms", "fade_out_ms"):
            if field in s and not FADE_MS[0] <= float(s[field]) <= FADE_MS[1]:
                return [f"{field} is from {FADE_MS[0]:g} to {FADE_MS[1]:g}"]
    except (KeyError, TypeError, ValueError) as exc:
        return [f"needs song, part, from, beats and at ({type(exc).__name__} {exc})"]
    return []


def _master(master: dict, bars: float) -> list[str]:
    takes = {"compressor", "moves", "colour", "fx", "echo_beats", "echo_feedback"}
    if not isinstance(master, dict) or set(master) - takes:
        return ["it takes compressor and moves, colour, echo_beats and echo_feedback"]
    out = []
    try:
        out += _compressor(master.get("compressor", {}))
        for field in ("echo_beats", "echo_feedback"):
            if field in master and not FX_FIELDS[field][0] <= float(master[field]) <= FX_FIELDS[field][1]:
                out.append(f"{field} is from {FX_FIELDS[field][0]:g} to {FX_FIELDS[field][1]:g}")
        colours = master.get("colour", [])
        out += _colours(colours, 1, bars, parts=False)
        out += fx_registry.check(master.get("fx", []), 1, bars + 1)
        moves = master.get("moves") or {}
        if extra := [c for c in moves if c not in MASTER_MOVES]:
            out.append(f"moves are {', '.join(MASTER_MOVES)}, not {', '.join(extra)}")
        else:
            out += _moves(moves, 1, bars)
    except (TypeError, ValueError, AttributeError) as exc:
        out.append(f"{type(exc).__name__} {exc}")
    return out


def _compressor(spec: dict) -> list[str]:
    if not isinstance(spec, dict):
        return [f"compressor takes {', '.join(COMPRESSOR)}"]
    out = []
    for field, value in spec.items():
        if field not in COMPRESSOR:
            out.append(f"compressor takes {', '.join(COMPRESSOR)}")
        elif not COMPRESSOR[field][0] <= float(value) <= COMPRESSOR[field][1]:
            out.append(f"compressor {field} is from {COMPRESSOR[field][0]:g} to {COMPRESSOR[field][1]:g}")
    return out


def _spinup(play: dict, n: float) -> list[str]:
    if "spinup" not in play:
        return []
    try:
        up = float(play["at"]) + float(play["spinup"]["beats"]) / BEATS
        if any(k in play and float(play[k]["at"]) < up - 1e-6 for k in STOPPERS):
            return [f"a brake or spinback cannot start before the spin-up is over (mix bar {up:g})"]
    except (KeyError, TypeError, ValueError):
        pass                              # told below, or by the stopper's own check
    spec = play["spinup"]
    if not isinstance(spec, dict) or set(spec) != {"beats"}:
        return ['spinup is {"beats": how long}']
    if not STOP_BEATS[0] <= float(spec["beats"]) <= min(STOP_BEATS[1], n * BEATS):
        return [f"spinup: beats from {STOP_BEATS[0]:g} to {STOP_BEATS[1]:g}, within the play"]
    return []


def _colours(items: list, at: float, n: float, parts: bool = True) -> list[str]:
    if not isinstance(items, list) or len(items) > MAX_COLOURS:
        return [f"colour is a list of at most {MAX_COLOURS}"]
    out = []
    for item in items:
        if not isinstance(item, dict) or item.get("kind") not in COLOURS:
            out.append(f"colour: kind is one of {', '.join(COLOURS)}")
            continue
        keys = {"kind", "at", "beats", "amount", "mix"} | ({"every"} if item["kind"] in SWEPT else set())
        keys |= {"part"} if parts else set()
        if set(item) - keys or not {"at", "beats", "amount"} <= set(item):
            out.append(f"colour {item['kind']} takes {', '.join(sorted(keys))}")
            continue
        if "part" in item and item["part"] not in CONTROLS:
            out.append(f"colour {item['kind']}: {GONE.get(item['part'], 'part is one of ' + ', '.join(CONTROLS))}")
        if "mix" in item:
            points = item["mix"]
            if not points or any(len(pt) != 2 or not 0 <= float(pt[1]) <= 1 for pt in points) or any(
                    a[0] > b[0] for a, b in zip(points, points[1:])):
                out.append(f"colour {item['kind']}: mix is [[bar, 0 to 1], ...] in order")
        start, beats = float(item["at"]), float(item["beats"])
        if not 0 < beats <= COLOUR_BEATS or not at - 1e-6 <= start <= at + n - beats / BEATS + 1e-6:
            out.append(f"colour {item['kind']}: beats up to {COLOUR_BEATS:g}, inside the play (mix bars {at:g} to {at + n:g})")
        if not 0 <= float(item["amount"]) <= 1:
            out.append(f"colour {item['kind']}: amount is from 0 to 1")
        if not EVERY_BEATS[0] <= float(item.get("every", 4)) <= EVERY_BEATS[1]:
            out.append(f"colour {item['kind']}: every is from {EVERY_BEATS[0]:g} to {EVERY_BEATS[1]:g} beats")
    return out


def _chops(play: dict, at: float, n: float) -> list[str]:
    out = []
    for kind, keys in CHOPS.items():
        if kind not in play:
            continue
        spec = play[kind]
        if not isinstance(spec, dict) or set(spec) != keys:
            out.append(f"{kind} takes {', '.join(sorted(keys))}")
            continue
        for field, (low, high) in CHOP_LIMITS.items():
            if field in keys and not low <= float(spec[field]) <= high:
                out.append(f"{kind}: {field} is from {low:g} to {high:g}")
        start, beats = float(spec["at"]), float(spec["beats"])
        if not 0 < beats <= CHOP_BEATS[kind]:
            out.append(f"{kind}: beats up to {CHOP_BEATS[kind]:g}")
        elif not at - 1e-6 <= start <= at + n - beats / BEATS + 1e-6:
            out.append(f"{kind}: it must lie inside the play (mix bars {at:g} to {at + n:g})")
    if "roll" in play and play.get("reverse"):
        out.append("a reversed play takes no roll")
    return out


def _stopper(play: dict, at: float, n: float) -> list[str]:
    kinds = [k for k in STOPPERS if k in play]
    if not kinds:
        return []
    if len(kinds) > 1:
        return ["a play ends with a brake or with a spinback, not both"]
    kind, spec = kinds[0], play[kinds[0]]
    extra = {"speed"} if kind == "spinback" else set()
    if not isinstance(spec, dict) or not {"at", "beats"} <= set(spec) <= {"at", "beats"} | extra:
        return [f'{kind} is {{"at": mix bar, "beats": how long}}' + (', and may take "speed"' if extra else "")]
    speed = float(spec.get("speed", -STOPPERS[kind]))
    if extra and not SPIN_SPEED[0] <= speed <= SPIN_SPEED[1]:
        return [f"{kind}: speed from {SPIN_SPEED[0]:g} to {SPIN_SPEED[1]:g}"]
    start, beats = float(spec["at"]), float(spec["beats"])
    if not STOP_BEATS[0] <= beats <= STOP_BEATS[1]:
        return [f"{kind}: beats from {STOP_BEATS[0]:g} to {STOP_BEATS[1]:g}"]
    soonest = at + (speed * beats / 2 / BEATS if STOPPERS[kind] < 0 else 0)
    if not soonest - 1e-6 <= start <= at + n - beats / BEATS + 1e-6:
        return [f"{kind}: at is from mix bar {soonest:g} to {at + n - beats / BEATS:g} in this play"]
    return []


def _moves(moves: dict, at: float, n: float) -> list[str]:
    out = []
    for control, pts in moves.items():
        part, name = split_control(control)
        if (part or name) in GONE:
            out.append(f"no control '{control}': {GONE[part or name]}")
            continue
        if part and (part not in CONTROLS or name not in PART_FX):
            out.append(f"no control '{control}'; one part ({', '.join(CONTROLS)}) takes {', '.join(PART_FX)}, as voice.hp")
            continue
        if name not in DB and name not in HZ:
            out.append(f"no control '{control}'; there are {', '.join((*DB, *HZ))}")
            continue
        if not pts or any(len(p) not in (2, 3) for p in pts) or any(a[0] > b[0] for a, b in zip(pts, pts[1:])):
            out.append(f"{control}: points are [[bar, value], ...] in order")
            continue
        if any(len(p) == 3 and p[2] not in CURVES for p in pts):
            out.append(f"{control}: the shape of a point is one of {', '.join(CURVES)}")
        lo, hi = HZ.get(name, (-120.0, EQ_MAX_DB if name in ("low", "mid", "high") else MAX_DB))
        if any(not lo <= float(p[1]) <= hi for p in pts):
            out.append(f"{control}: values from {lo:g} to {hi:g}")
        if any(p[0] < at - 1e-6 or p[0] > at + n + 1e-6 for p in pts):
            out.append(f"{control}: a point lies outside this play (mix bars {at:g} to {at + n:g})")
    return out


def manual() -> str:
    """The booth as the DJ reads it: the score format above and the effects there are."""
    return "\n\n".join(t for t in (__doc__.strip(), fx_registry.manual(), facts.manual(fx_registry.effects(), KINDS, MEANT),
                                   chains.manual()) if t)
