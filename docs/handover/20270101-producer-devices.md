# Producer: the devices (1 January 2027)

**State: implemented and measured; nothing has been heard.** `src/djai/lean/producer/devices*.py`, tests in
`tests/test_lean_producer_devices.py` (about 90, 30 s). The part is not "done" in the sense of DJAI-689: it is not on main.

## What it does

The door is `devices.py`; its docstring is the manual for callers, `manual()` is what the producer reads.

| Call | For |
| --- | --- |
| `strip(kind, **settings)`, `chain(...)`, `run(device, x, tail_s=0)` | one device or a row of them; settings checked |
| `problems(strip)`, `chain_of(strip)` | what `score.check` asks about a score's `strip`, and the chain it means |
| `strip("duck", ..., curve="pump"/"soft"/"gate", below=hz)` | the score's `duck` words |
| `grooved(places, groove, amount)` | a track's `groove`: (bar, step) from 0 moved towards a template or 16 offsets |
| `preset(role, style)`, `bus(name)`, `master(style, lufs=...)` | starting chains; the master reports what it reached |
| `returns("room"/"hall"/"echo", bpm)` | the score's `sends` |
| `clear(name)` | `dynamic_eq` settings that keep one part clear of another (the caller adds `key`) |
| `grooves()` | timing and velocity per sixteenth |

Kinds: eq, tilt, saturation, clip, width, compressor (external side-chain), glue, dynamic_eq (also a multiband
compressor's band), deesser, transient, duck, chorus, doubler, reverb, echo, move, master, chain, parallel.

Row 8 of the board (DJAI-713), each null when neutral and proved on a made fault in the tests:

| Tool | Made fault | Measured cure |
| --- | --- | --- |
| `gate` | noise under notes | 30 dB down between them; the notes within 0.001 from their first sample |
| `resonance` (`resonances(x)` names them) | a 2.7 kHz ring for 3 s of 4 | named within 30 Hz; over 8 dB down while it rings; nothing taken when it stops |
| `midside`; master `width_low/mid/high`, `mid_bands`, `side_bands` | a wide bass, a harsh side | side bass 30 dB down, the side bell within 0.4 dB, the middle untouched |
| `dynamic_eq` shape `band`, `clear("voice_over_music")`, `"key": "<track>"` | a singer over music | 1 to 4 kHz down 2 to 3 dB only while singing |
| `move` highpass on a bus | a beat through a build | each quarter loses 5 dB more of its lows; no step over the beat's own |
| `parallel`, `bus("drums.parallel")` | drums all click | body up over 2 dB, peak up under 1 dB |
| master `clip_db`, `max_limit_db` | a peaky mix | less crest; the limiter stops at its depth; both stop at the hits rule below |

**Needs the neighbours:** a score's `"key"` works once `score.check` passes the track names to `problems()` and the renderer
hands their signals to `chain_of()`.

Reused: the `daw`'s biquads, compressor curve and tempo delay; the booth's reverb rooms; `generative/compose/polish`'s
saturation curve; `limiter`'s envelope and gain; `mastering`'s loudness measure.

## Choices made (the lead may change them)

- **A strip takes a whole part in one call** and refuses a second chunk: it may look ahead (a duck at its depth on the
  hit, band splits without phase shift).
- **The master's ceiling is -1 dBTP** (DJAI-446, DJAI-496, `booth.engine`), not `mastering.py`'s -6 dBTP, which belongs to
  the Mix delivery and would put the score's -14 to -6 LUFS out of reach. The loudness is the style's, not DJAI-496's
  -14 LUFS (the lead's answer; DJAI-692 gives -7.4 to -10.8 LUFS for the owner's four example remixes).
- The master's limiter takes at most 8 dB (`max_limit_db`). A louder ask is not forced; `report["said"]` says so.
- `move` takes the **finished curve**, one value per frame. How a score's points and shapes become a curve is the
  renderer's.
- Compressor thresholds in presets count from the part's own loud level, saturation and clipping from its own peaks.
- A moving filter is a fade between fixed filters a sixth of an octave apart. Turning the `daw`'s biquad from 20 kHz to
  200 Hz threw out a step 27 times the signal's own.

## Measured

On test signals (the tests): neutral settings give back the same array; EQ gains within 0.25 dB; compressor curve within
0.3 dB; duck within 0.5 dB on the hit and at 0 dB at the stated beat; echo repeats on the stated frame; reverb decay
within 6 dB of 60 at the stated time; no step over the signal's own in level and filter moves (a high-pass snapping open
on a 50 Hz tone: 3 times the tone's own step).

On the separated parts of three songs from the store (4, 18, 30; 188 to 240 s; a rough sum of preset drums, ducked bass,
melody and voice; 4 cores; the loudness read again with `pyloudnorm`):

| Asked | Reached | True peak | Limiter at most | Time |
| --- | --- | --- | --- | --- |
| club -9 | -9.0 on all three | -1.03 to -1.05 dBTP | 3.5, 5.0, 7.5 dB | 14 to 15 s |
| house -11 | -11.0 on all three | -1.04 to -1.06 dBTP | 1.1, 2.0, 4.0 dB | 10 to 11 s |
| club -7 | -8.3, -8.4, -8.9, and says it cannot | -1.03 to -1.05 dBTP | 8 dB (the cap) | 11 to 13 s |

Role chains: 3 to 6 s each on four minutes. Twelve devices in a row (far more than a channel has): 15 to 16 s.
A filter sweep over four minutes: 5 s. The de-esser worked on 3 to 18 % of the three voices.

These say the devices do what is written. They do not say it sounds good, that a remix's real mix can reach its target,
or what the limiter's 5 to 8 dB does to the drums.

## The finish (DJAI-694 to DJAI-696): implemented and measured, nobody has heard it

`devices_finish.py`: `colour` (the worn-record and old-tape colour: filters, slow and fast pitch drift, drive, fewer bits,
noise that follows the sound, dropouts, a small room, one `amount` knob), `widen` (brings a narrow part to a width; leaves a
wide one alone; the mono sum is the input), and `finish(element, bpm)`: a ready `strip` for lead, pluck, chords, pad, keys,
bass, 808, kick, clap, hats, hand_percussion, oriental_lead, voice. The default lead, chords and texture chains now widen too.
**Nothing asks for a finish by itself**: a score, a style or a sound has to put it in a `strip`.

Measured on test tones: colour stays in tune within 0.2 cents on average (drift peaks 5.6 cents at half `wobble`, 11 at
full); level unchanged; no level swing over 1 dB unless `dropout` is asked; silent when its input is.

Judged test: the club example with store song 66, its recorded hook (`finish("lead")`), zither (`oriental_lead`) and stabs
(`chords`), drops only, against the "other" part of the human remix of that song (`docs/research/producer/remix-parts.json`):

| Melody tracks together | Usual chains | With the finish | Human |
| --- | --- | --- | --- |
| side against middle, under 120 Hz | -8.6 | -16.2 | -22.8 dB |
| 120 to 500 Hz | -1.5 | -1.9 | -3.3 dB |
| 500 Hz to 2 kHz | -0.9 | -1.0 | -0.9 dB |
| 2 to 8 kHz | +0.6 | +0.9 | -0.4 dB |
| shape from 317 Hz to 12.8 kHz, rms difference | 3.8 | 3.1 | - |
| 5 to 12.8 kHz under the human shape | 4.2 | 3.1 | - |
| peak over RMS | 17.5 | 17.9 | 14.9 dB |

So the finish cleans the low side and brings the tone a little closer. It does not close the gap: the melody is still duller
on top and spikier than the human one, and wider above 2 kHz. The human numbers come from split parts (the splitter leaks),
from one remix. Whether it sounds better is not known.

## The hits in a loud master (DJAI-713): implemented and measured, nobody has heard it

An earlier rule of ours, at most 1 dB of attack lost in the master, was withdrawn by the lead on 1 January: no released remix
was ever held to it, and it kept real songs near -14 LUFS. The rule now, in the master and in the renderer's loop:

- the finished drop keeps **9 dB or more** of peak over average;
- it keeps **5 dB or more** of attack, read as the gate reads it (10 ms from a kick over the 10 ms before it); a part that
  came in under either is held near what it had;
- what the hits lost from before to after is only reported, with a warning over 3 dB;
- no clipper takes more than 2 dB, and stems keep the whole mix's gain;
- within those the master goes for the loudness asked; under -11 LUFS it says so.

The seven released remixes the lead read with the gate: -11.0 to -5.9 LUFS, 8.9 to 12.6 dB of peak over average, 3.7 to
9.5 dB of attack. `keep_db=18, least_crest_db=0, least_attack_db=0` switch the master's rule off. A four-minute master is
searched on up to ten of the loudest 3 s stretches.

**Whole songs through the rule** (the club example, asked -9; attack is the gate's reading of the finished file):

| Song, drum bus | Reached (loudest 8 bars) | Drop peak/average | Attack | Lost on the drum bus / in the master |
| --- | --- | --- | --- | --- |
| 66, as written (clip 8 dB under its peaks) | -9.46 LUFS | 9.4 dB | 17.0 dB | 1.7 / 0.3 dB |
| 66, clip 2 dB | -9.94 | 10.7 | 15.6 | 0.0 / 3.8 |
| 66, no bus clips | -10.21 | 10.9 | 15.6 | 0.0 / 4.0 |
| 99, as written | -9.02 | 9.5 | 15.9 | 1.7 / 0.0 |
| 99, clip 2 dB | -9.99 | 10.6 | 14.5 | 0.0 / 3.5 |
| 99, no bus clips | -10.27 | 10.8 | 14.0 | 0.0 / 3.2 |
| seven released remixes (the lead's reading) | -11.0 to -5.9 | 8.9 to 12.6 | 3.7 to 9.5 | - |

Where the clip is shallow or absent the renderer's 5 dB limiter cap holds the loudness, not the floors: our attack stays far
over 5 dB. The master can be told the kick's, snare's and clap's hits (`hits`), and then reports their loss.

**What the drums' clips cost** (hits builder's club clip, 8 bars of store song 66; attack there is a hit's first 10 ms over
the body after it, not the gate's reading): its drum bus clip of -3 took 3 dB of kick and clap attack, the first master
another 3. No drum chain, drum bus preset or drum finish of this part clips.

## The hole before each kick (DJAI-713): found and measured, nobody has heard it

`python -m djai.lean.producer.devices_room FILE...` reads the 100 ms before each kick of a drop against the drop's own
average (the gate's drops and kicks). Seven released remixes, read by the lead (numbers only; their low-end shares between
kick and bass are not known): under 120 Hz -6.5 to +1.7 dB, 120 to 2000 Hz 0 to +2.8, over 2000 Hz -1.9 to +1.9,
everything -1.8 to +1.0; the gate's attack 3.2 to 10.3 dB.

| Whole song, club example | Attack | Under 120 | 120-2000 | Over 2000 | All | Peak/average | LUFS |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 66 as written | 17.5 | -11.0 | +3.5 | +2.3 | -2.1 | 9.6 | -8.6 |
| 66, notes held and bass +9 dB | 6.5 | -3.9 | +2.7 | +2.2 | -0.5 | 10.0 | -9.0 |
| 99 as written | 14.5 | -9.4 | +2.2 | +1.3 | -1.5 | 9.9 | -8.5 |
| 99, notes held and bass +9 dB | 5.9 | -2.8 | +1.9 | +2.2 | -0.3 | 10.3 | -8.9 |

**Cause:** the kick carried 93 % of everything under 120 Hz and the bass 6 %, and the bass notes ended before the next
kick. **Proposed** (note length and level are the bass's part): hold each bass note to the next beat and raise the bass
about 9 dB against today (kick and bass then share the lows about 60 to 40). **Not the cause, one change at a time:**
ducking depth and release, a hall send, a longer kick. Ducking the bass only under 120 Hz added 0.5 dB of loudness and
put the first drop's peak over average under 9. No change to this part's presets follows.

**As a reading for the mix engineer:** commit `3154f256` (on main's `f66dff51`: `devices_room.py` and its test).
`read_file(path, bpm)` for a finished file, `before_kicks(x, spans, kicks)` for a render in memory.

## What of row 8 is proved, and what is not

| Tool | On a made fault, the device | Through a score and a render |
| --- | --- | --- |
| keyed dynamic EQ | yes | yes, on a track and on a bus |
| gate, resonance tamer, width by band | yes | no test; no style or example uses them |
| moving bus filter | yes | yes since `d05727eb` (below) |

## Buses (the lead's job after row 8): implemented and measured on made parts, nobody has heard it

Commit `d05727eb` (on train 3 `cafc30dc`: `score.py`, `render.py`, `styles.py`, `tests/test_lean_producer_buses.py`).

- A score's bus takes `moves`: `level`, `highpass`, `lowpass`, `width`, applied after its strip. Pan and sends are refused
  in a plain sentence. A level move takes the tracks' sends with it and counts as written, so the renderer's section levels
  do not undo it. A filter move is not counted (as on a track).
- `[drum_bus]`, `[bass_bus]`, `[music_bus]`, `[voice_bus]` in a style file, each `strip = [...]`, replace the desk's own
  preset on that bus. Amapiano's `[drum_bus]` is used from this commit on. A track the score puts in its own bus is not
  touched by a table.
- Measured on stand-in parts: a sweep 20 to 3000 Hz takes the bus's lows down 20 dB a bar before its end and 45 dB in its
  last bar, and they are back on the bar after; where it snaps open there is no step over the signal's own (commit
  `21b5c25c`, below). No move and no table: the same samples.

**The build writes one line** (build of bars A to B, drop at B):
`"buses": {"music": {"tracks": [<music tracks, no kick, no bass>], "moves": {"highpass": [[A, 20], [B, 900, "slow"], [B, 20, "hold"]]}}}`

**The return on the beat** (`21b5c25c`). The fixed filters run over the whole part, so their state is never restarted; the
way out to the untouched signal is a 25 ms raised-cosine fade that **ends at the beat** (the lead's call: the drop's first
stroke is whole; until then it ran 5 ms into it). The lows of a held note are gone until 25 ms before the beat and about
4 dB down over those last 25 ms, which is the price of fading before it; under 35 Hz reads 0.12 of the note.
Without it a held 55 Hz note came back in under 1 ms: a step 2.9 to 3.9 times the note's own, and a burst under 35 Hz of
0.1 to 0.4 of the note (the note alone: 0.026). With it: no step, exactly the dry signal from the beat on.

**On a real song** (store song 66, the craft builder's draft, club; music bus = hook, the song under him, chords, bed,
hook doubling; the line above over bars 63 to 71; **measured with the fade still running 5 ms past the beat**):

| Bar | 63 to 67 | 68 | 69 | 70 | 71 on (drop) |
| --- | --- | --- | --- | --- | --- |
| bus under 150 Hz, swept against not | 0.0 to -0.2 dB | -3.5 | -14.4 | -24.7 | 0.0 |

| The drop's first beat | With the fade | Without it |
| --- | --- | --- |
| against the unswept bus from 5 ms after the beat | same samples | same samples |
| under 150 Hz, first 5 ms | -2.5 dB | +14.2 dB |
| largest step round the beat, of the unswept | 0.94 | 1.04 |
| peak under 35 Hz round the beat (unswept 0.346) | 0.240 | 0.818 |

Cost: 3.5 s for the move over a 254 s bus; a render of bars 61 to 75 went from 148 to 153 s.
**What this song does not show:** in the whole mix the lows moved only in bar 70 (-1.0 dB), so most of its low end is
outside the music bus; and the music bus has very little under 150 Hz in the drop (-65 dBFS, -44 in the build), so the
return is barely tried by this drop's lows. Nobody has heard it.

**Style settings nobody reads** (`3bd2d721`): `styles.HOLDS` says what each table may hold; anything else is refused by its
name. A new setting goes into `HOLDS` together with its reader (`tests/test_lean_producer_style_keys.py` fails otherwise).
On 2 January all 33 style files on the builders' branches passed.

## On real renders (the club example on store songs 66 and 99): off by default

- **`resonance`** found nothing on the drums, the bass or the whole mix. What it named in the music and voice tracks were
  notes (G5, E5, A5, A6, D5 within a few cents): taming them turns the music down. It is for a recording with a ring one can
  hear; read `resonances(x)` first.
- **`dynamic_eq` with `clear("voice_over_music")`**: the voice over the music in 1 to 4 kHz while sung went from +10.9 to
  +13.0 dB (66) and +12.7 to +14.7 dB (99); the music moved -0.35 and -0.19 dB while sung and 0.00 while silent. No
  pumping, but the words were already well over the music there; take it where they are not.

## Limits and what is missing

- Apart from the clips and the cut at 48 Hz (set on earlier renders), **every number in the presets is our judgement.** The
  9 dB, 5 dB, 3 dB and 2 dB of the hits rule are the lead's.
- Measured on one song's voice in all five styles, with stand-in tunes. Another song may sit differently.
- `knowledge/topics/production.toml` lists the usual chains; its entry on them is now behind (the production builder's).
- Grooves: the swing percentages follow Roger Linn's published definition; the direction of `afro.lilt` was measured in
  samba, not afro house; all sizes but the swings are our judgement.
- The presets were written for single sounds. Run on a whole drum part, the `kick` chain takes several dB off its highest
  peaks.
- Not built: a look-ahead-free streaming form of the strips, a tape wow, a multiband master. Nothing asked for them.
- The master measures the whole part it is given: a render of a few bars should get the whole remix's `report["gain_db"]`
  as `fixed_gain_db`.

## Time (the lead's job after the devices): measured, 2 January

Song 66, the craft builder's club draft written out (73 tracks, 148 bars), 4 cores, cold caches, train 3:

| Stage | Before | After |
| --- | --- | --- |
| `draft` (craft branch) | 469 s | 194 s, same score (hash) |
| first render | 445 s | 366 s, same mix (hash) |
| the same render again (every track cached) | 170 s | 107 s |
| `engineer.mend` (6 of the 8 renders above and below) | 1,377 s (23 min) | 996 s (16.6 min), same mixes and score (hashes). **The aim of 15 min is not met** |

(996 s was measured without the memory commit `859325d6`: train 3 lacks the fade change it stands on. With it: not timed.)

- **`voice.hush` was 381 of draft's 469 s:** the silence map of the whole voice, made again at every take. Read once now
  (`voice.quiet_of`), with the cut points and `words.json`.
- **The master chain** ran 8 times a render (the level loop) and redid its work before the gain each time. It keeps it
  for the same part, and reads what is independent side by side.
- **Filters and reverb in pieces** (`devices_moves`, `devices_space`): on an 85 MB part, highpass 1,856 -> 221 MB, reverb
  1,286 -> 209 MB, level 508 -> 106 MB; within -100 dB of the whole-part working (`tests/test_lean_producer_devices_memory.py`).
- **Song 99** (144 bars, 83 tracks, the render builder's `c3803ddd` with and without these commits): cold render 800 and 795
  -> 691 and 716 s; largest difference in the whole mix -163 dBFS; peak of the run 3.74 -> 3.88 GB (it is in the mix
  stage). One track built alone: the reverb-heavy ones 1.12 -> 0.66 and 0.93 -> 0.59 GB; the largest left is the singer's
  take, 1.34 GB (its strip's eq and compressor take 0.35 and 0.42 GB over a 0.07 GB part).
- **Not done, and what is not possible here:** the cold render still uses 2 workers on a long remix (`render._side`, the
  render builder's memory cap); the send returns of different kinds could run side by side (`render_mix`); `standards.measure`
  takes about 17 s a round (the checks builder's). The engineer makes one whole-song render a round: a round that changes
  one track still redoes buses and master, and skipping that would change samples.
- **The singer's dip** in the music now releases in 180 ms (was 200; the lead's ask, `187ef3a2`). The "pumping" row it was
  to be held against is not in the repository; not run.
- **Train 4 (`2d24ec3a`) has 176 failing tests** with or without these commits: `amapiano.toml` holds a `softer` key under
  `[drum_bus]` that nothing reads, so the style does not load. With that line out, 175 pass (the other: a balafon pitch).
