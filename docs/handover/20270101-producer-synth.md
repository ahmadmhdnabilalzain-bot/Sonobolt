# The producer's melody and chord sounds (1 January 2027, DJAI-683)

**State: implemented and measured on test notes. Nobody has heard any of it, and it has not been used in a remix.**

## What is there
`src/djai/lean/producer/sounds_synth.py` registers 26 "notes" sounds; `synth_dsp.py` is the engine under them. The tests are
`tests/test_lean_producer_synth.py`. No sample, wavetable or preset of anyone's is used, and no new dependency.

| Family | Sounds |
| --- | --- |
| Leads | `lead.supersaw`, `lead.pluck`, `lead.rave` (metallic FM), `lead.flute`, `synth.pipe_airy` (the nay), `lead.vocal` (formants), `synth.reed_loud` |
| Plucks, stabs | `pluck.festival`, `pluck.deep`, `stab.brass`, `stab.noise`, `stab.saw`, `chords.supersaw` |
| Pads | `pad.warm`, `pad.moving`, `pad.dark` |
| Keys | `keys.organ`, `keys.piano`, `keys.epiano` (FM) |
| Bell, mallets | `bell.fm`, `mallet.made_marimba`, `mallet.made_kalimba` |
| Strings | `synth.pluck_wood`, `synth.pluck_bright`, `string.guitar`, `synth.pluck_metal` |

Each has a line of words in the manual (`score.manual()`), ending in figures measured on one note; a test holds the words to
the sound.

## How it is made
Nothing comes from a naive oscillator. A periodic sound is one period written as its harmonics up to 19.8 kHz and read from a
table; the movement of the sound (filter, FM index, vowel, a string's dying overtones) is a crossfade between such tables.
Bells and mallets are sums of sine partials. Each note's gain is set from its own spectrum, K-weighted. A finished part has its
side signal high-passed at 200 Hz and is turned down as a whole if it would pass 0.97.

## What was measured, and how
All on single notes, pairs and six-note chords made by the code itself, at 44.1 kHz. "Committed test" means it runs in CI.

| Must | Measured | What it cannot tell |
| --- | --- | --- |
| No aliasing above -60 dB | Nothing between the partials above -60 dB at the bottom, middle and top of each range (noise off, voices at one pitch, brightest). With glide, vibrato and filter swing: the difference from a render at 4x the rate is under -110 dB (by hand, all 26) | Noise layers cannot be checked this way (they are noise) |
| Pitch within 2 cents, quarter tones | Within 1 cent with unison voices set to the note; the detuned voices' power centre within 2 cents | What a chorus is heard as |
| No clicks | Notes start from silence and end in it, noises on, at both ends of every parameter; a glide has no step at the join | An attack meant to be percussive is not judged |
| Six notes do not clip | Peak under 0.96 at two registers | A dense part may still reach the 0.97 limit and be turned down as a whole |
| Under 120 Hz mono | Side under mid by 20 dB or more, widest settings | |
| Mono fold-down | Loses less than 3 dB, widest settings | Comb effects inside that figure |
| Even loudness | Dense sweep (every 2 semitones, by hand): 1.5 dB spread at worst (`stab.noise`), most under 1 dB. Committed test: 6 pitches | Noise layers are not in the gain sum. K-weighting is not ears |
| Deterministic | Same events, same samples | |
| 4-minute part under 30 s | 3 to 17 s a sound on the session machine, one process (by hand, `... time`); with tremolo on long notes under 10 s | A slower PC; many tracks add up |

By hand: `PYTHONPATH=src /opt/djai/bin/python tests/test_lean_producer_synth.py words` (or `time`), with sound names after it.

## For whoever joins the parts
- A sound with `glide` above 0 plays one note at a time (notes that start together are still a chord) and slides only
  where a note begins before the one before it has ended. `lead.rave`, `synth.pipe_airy`, `lead.vocal`, `synth.pluck_wood`, `synth.pluck_metal`
  and `synth.reed_loud` have a glide by default.
- `tremolo` (oud, qanun, buzuq): strokes a second on held notes, each stroke struck anew; off by default.
- Loudness between sounds is not equal by design: leads sit near -22 dB, chord sounds near -25, pads near -26 (K-weighted, one
  note at velocity 0.9). The automatic balance of the renderer is expected to place them.
- Velocity is loudness (9 dB between 0.5 and 1) and, on most sounds, brightness.
- `movement` on the pads is a slow swing on the part's own clock, not on the tempo: an event carries no bpm.
- In `score.py` the `values` of a track are fixed for the whole track: a filter sweep over a build is the renderer's
  `lowpass` / `highpass` move, not a parameter here.

## Choices made without asking
- Own names for the families the brief did not name (`chords.supersaw`, `stab.*`, `string.*`). The oud and qanun stayed
  `synth.pluck_wood` and `synth.pluck_bright` (styles already name them); the nay is `synth.pipe_airy`.
- The buzuq really has frets; here it slides like the oud when `glide` is above 0, so the producer should use that sparingly.
- Plucked strings are a sum of harmonics with their own decays, not a delay line: exact in tune and fast, without string
  stiffness or sympathetic strings.
- The piano is a made one and says so in its words; a sampled piano belongs to `sounds_instruments.py`.

## Limits and what is missing
- These are simple models. The oud, qanun, ney, flute, brass and voice will sound like synths that point at those
  instruments, not like them. The recorded instruments (another part) should be preferred where they exist.
- No reverb, delay, chorus or drive on a sound: that is the strips' work (`devices.py`).
- No arpeggiator: the producer writes arpeggios as notes.
- The tables have a filter's loudness curve without its phase, so resonant sweeps are cleaner and flatter than an analogue one.
- The parameter defaults and every balance inside a sound were set from numbers, not by ear. A listening pass is the next step.

## Research
Only search-result summaries could be read: this session's network refused the pages themselves, and no paid scraper was used.
So these are pointers, not checked quotations, and every number in the code is our own.
- Supersaw (detune that is not linear, centre against sides, layering): [Perfect Circuit](https://www.perfectcircuit.com/signal/super-saw-history),
  [Szabo's analysis as walked through by Zack Scholl](https://schollz.com/til/221103), [Splice](https://splice.com/blog/make-synth-lead-stand-out/)
- Metallic FM: [MusicRadar](https://www.musicradar.com/how-to/how-to-use-digital-synthesis-techniques-to-create-metallic-sounds)
- Plucks: [Avid](https://www.avid.com/resource-center/how-to-make-trance-plucks), [Ask.Audio](https://ask.audio/articles/how-to-create-big-room-synth-plucks-in-logic-pro-x)
- Organ and house piano: [MusicRadar on M1 house sounds](https://www.musicradar.com/news/how-to-create-classic-house-sounds-with-the-korg-m1-and-when-to-use-them)
- FM electric piano: [Yamaha FM 101](https://yamahasynth.com/learn/synth-programming/fm-101-part-five-expanding-your-sound/)
- Plucked string: [Julius Smith, extended Karplus-Strong](https://ccrma.stanford.edu/~jos/pasp/Extended_Karplus_Strong_Algorithm.html)
- Flute and breath: [Sound on Sound, simple flutes](https://www.soundonsound.com/techniques/synthesizing-simple-flutes),
  [pan pipes](https://www.soundonsound.com/techniques/synthesizing-pan-pipes); brass: [Sound on Sound](https://www.soundonsound.com/techniques/synthesizing-brass-instruments)
- Mallets: [HyperPhysics, bar tuning](https://hyperphysics.gsu.edu/hbase/Music/xylo.html)
- Nothing specific was found on how a ney, oud or qanun is best synthesised; those three are reasoned from the general models.

## The synthesizer door (added later the same day)
`producer/surge_door.py` plays the registry's events on the free synthesizer Surge XT (GPL-3); `tools/ops/setup_surge.sh`
builds it outside the checkout (`DJAI_SURGE=1` with `setup_env.sh`), at one pinned commit, about 10 minutes and 500 MB.
Measured on the built synthesizer: pitch within 0.2 cents, quarter tones too; a note starts within 1 ms of where it is asked.
- Every render runs in a forked copy of the process, because parts of Surge keep random state between instances, and the
  install step fixes three clock or hardware seeds. 300 patches spread over the library rendered the same twice in one run,
  and 299 also in another run; the one (a noise snare) depends on where the program lies in memory. Check a chosen patch.
- With a quarter tone in a part Surge runs per-note (MPE); of 80 patches one changed level by 2 dB in that mode.
- `glide` plays one note at a time; a slide only into a note that overlaps the one before.
- Licences: Surge is GPL-3. That is no matter for rendering on our own machines, but it is if the engine is ever handed to
  someone else. Nothing of Surge is in this repository. The third-party patches carry no licence file that was found.
- Added after the first push: `play(..., mods=[(source, parameter, depth)])` wires velocity, keytrack or an LFO to a
  parameter (that is how a harder note gets brighter), and a per-note channel is bent anew once it is free, so a raw tune
  with many different cents plays instead of being refused.

## Sounds on Surge XT, the first three: `lead.club`, `pluck.pop`, `chords.wide`
`producer/sounds_surge.py` (layers of Surge's plain starting patch with our own values; velocity opens the filter; a slow
LFO) and `producer/surge_fx.py` (our own saturation, shelves, side-only chorus and widening, noise-made room, attack
burst). Left out where Surge is not installed. **Implemented and measured; nobody has heard them.**

Measured through the renderer on store song 66's hook in its key (G minor, 125 bpm), 8 bars inside a club beat (chords: the
song's chords), against the `other` part of the drop of one human remix in `remix-parts.json`:

| | side against middle 120 Hz up | tone gap, third octaves, rms | peak over average |
|---|---|---|---|
| remix | -3 to 0 dB | | 15 dB |
| `lead.club` | -0.7 to -0.4 | 3.7 dB (400 Hz up) | 18 |
| `pluck.pop` | -0.4 to 0.2 | 4.3 dB (400 Hz up) | 22 |
| `chords.wide` | -3.1 to 0.2 | 3.9 dB (200 Hz up) | 18 |
| `rack.festival_lead`, for scale | -8 to -6 | about 6 dB (400 Hz up) | 17 |
| `chords.supersaw`, for scale | -6 to -2 | 8.4 dB (200 Hz up) | 17 |

On single notes: level even within 1 dB (pluck 1.5) over the range, velocity 0.4 to 1.0 is 5 to 6 dB, mono sum loses at
most 3.2 dB, same events give the same samples, a 4-minute part takes about 20 s. Pitch within 2 cents with one voice a
stack and effects off; a pluck reads up to 8 cents flat in the first 0.2 s while its filter sweeps shut. Under a MIDI 96
note nothing folds back above -60 dB with the room off.

What this cannot tell: whether any of it sounds good. The remix's `other` was split from a finished record and holds every
synth layer at once, so one sound alone is not meant to match it; the tone gap depends on the tune's register.

## Five more on Surge: `lead.khaleeji`, `strings.khaleeji`, `bell.dark`, `pad.atmos`, `pluck.sharp_string`
Same method and same limits as the first three; **nobody has heard them**. Through the renderer on song 66 (strings and
pad play its chords, the others its hook), against the same `other` passage of one remix, which is the only yardstick at
hand: there is no measured Gulf keyboard, bell or koto to compare with.

| | side against middle 120 Hz up | tone gap rms | even over the range | 4-minute part |
|---|---|---|---|---|
| `lead.khaleeji` | -0.6 to -0.4 dB | 4.4 dB (400 Hz up) | 1.2 dB | 12-29 s |
| `strings.khaleeji` | -3.1 to -0.1 | 4.0 (200 Hz up) | 1.6 | 12 s |
| `pad.atmos` | -3.0 to 1.6 | 5.1 (200 Hz up) | 1.5 | 30 s |
| `pluck.sharp_string` | -3.2 to -2.7 | 5.5 (400 Hz up) | 1.3 | 21 s |
| `bell.dark` | -10 to -6 | not compared: dark on purpose | 2.7 | 30 s |

Mono sum loses at most 2.7 dB. Pitch with one voice a stack within 2 cents. Render times move with the machine's load.

The delivery check (the new instrument heard as written by the pitch tracker, no click in any file) is now a test of all
eight: the bell first failed both. Surge takes an amp attack at its lowest value as no attack at all, which clicked.

## Build-up sounds: `riser.pitched`, `sweep.down`, `swell.strings`, `pulse.opening`, `drop.sub`
`producer/sounds_buildups.py`, on Surge; **measured, nobody has heard them**. The note's length is the length of the
gesture and its pitch is in the key: a riser sits on the note for its last 8 %, a sweep and a drop for their first 8 %.
A chord is one gesture. Numbers (tests): the riser and the swell grow by more than 8 dB over the note, the sweep and the
drop fall by more than 4, nothing before the start, no click, no clipping, the same twice; under 1 s to render each.
Riser, swell and pulse open a room and their sides towards the last beat (riser and swell also a quickening tremolo) and
then stop dead, room included; the sweep stops the same way over 0.25 s.
`pulse.opening` takes `pulses` a second (bpm/30 for eighths): a sound is not told the tempo.
The door gained `ramps={parameter or "Bend": [(seconds, value)]}`. A moving bend goes note by note (MPE), because Surge
smooths its ordinary bend wheel by about 0.1 s and a riser landed 60 cents under its note. The build-ups' own code
(`buildups.py`) does not use these sounds yet.

## Later the same day: tune leads narrower, racks on the newer sounds
- `lead.club`, `pluck.pop`, `lead.khaleeji`, `pluck.sharp_string` are drawn towards the middle: side at least 3 dB under
  the middle on a phrase (was about 0), mono sum loses at most about 1.5 dB (was 3). The tables above are from before.
- Racks, where Surge plays (song 66, through the renderer; tone gap rms 200 Hz up / side 500 Hz to 2 kHz, old -> new):
  festival_lead 7.3 -> 5.9 / -4.6 -> -3.4; wide_pluck 10.6 -> 10.9 / -4.3 -> -3.9; pluck_wood_soft 14.3 -> 12.5 / -4.0 -> -3.9;
  deep_chord 33 -> 25 / -3.6 -> -3.6 (above 2 kHz -0.9 -> +1.8); supersaw_wall 8.7 -> 4.0 / -1.9 -> +0.2.
- The saved-track key now holds which synthesizer is installed: before, a machine kept playing tracks made without Surge.

## Doubling a lead that stands under the drums (2 January 2027)

Two ways, both in `doubling.py`; `lead_level.py` (instruments builder) decides which and how loud.

- **Notes not sure** (a recorded hook): `"double": "band"` on the take, or `doubling.band`: the recording's own upper
  band as a second layer, lightly compressed and wide, and a pad on the chords. Measured with the checks of 382374ec: drop 1 of
  store song 66 from +1.2 to +4 dB over the drums above 500 Hz, store song 99 from -1.1 to +3 dB.
- **Notes sure**: `doubling.made(style, notes)` names the made sounds to try and the octave, `doubling.raised` writes the
  octave into a play. Plucked hook `synth.pluck_bright`, held hook `synth.reed_loud`, `future_rave` `lead.rave` first;
  an octave up where the middle note is under MIDI 67. Measured on a made-up hook only: 1 to 4 kHz holds -1 to -4.5 dB
  of each sound's power, mono loses under 1 dB in any third octave. Not yet called by `lead_level.py` on this branch.

Nobody has heard either.

## A flute-like lead above the singer's loop: measured, NOT offered (2 January 2027)

Asked for train 6: double a one-bar loop of the sung hook on an instrument, losing at most 0.03 singer clarity while
standing no more than 6 dB under the voice. The closest recipe: `lead.flute` an octave up, strip = the style's lead
chain, width 0.6, dynamic EQ 1 to 4 kHz keyed by the voice (range 8 dB, ratio 4, threshold -24), low-pass 1200 Hz,
5.8 dB under the voice above 500 Hz. Clarity .643 to .603 (club), .645 to .611 (house); mono .59 and .32. `lead.vocal`
the same way lost .05 and .045. Measured on store song 66, bar 25 (notes sure), looped 16 bars; bars 113 to 115 are
not sure, so nothing may double them. Nobody has heard it.

It is **not** in the agent's options and must not be added by us: the owner refused a sung line copied onto an
instrument (DJAI-702, and `doubling.py`'s own rule "never under the singer"). Only the owner may open it again, after
hearing it.
