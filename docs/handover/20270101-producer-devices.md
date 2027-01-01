# Producer: the devices (1 January 2027)

**State: implemented and measured; nothing has been heard.** `src/djai/lean/producer/devices*.py`, tests in
`tests/test_lean_producer_devices.py` (114, about 45 s). The part is not "done" in the sense of DJAI-689: it is not on main.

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

## Loudness gives way, not the hits (DJAI-713): implemented and measured, nobody has heard it

The lead's rule after a listening test found the drums squeezed. It is enforced in **one place, the master**
(`devices_master.py`), whatever depth or gain it is asked for:

- the clipper and limiter together take at most `keep_db` (1 dB) of the hits' attack (median over the onsets: first 10 ms
  over the body from 20 to 120 ms);
- the loudest stretches keep `least_crest_db` (9 dB) of peak over average;
- both are counted against the mix as it came into the master. A mix that came in flatter is not asked to be peakier.
- `keep_db=18, least_crest_db=0` switch it off.

A louder ask, or a louder `fixed_gain_db`, stops there. The report says so (`said`, `held_by_the_hits`, `gain_held_db`,
`attack_lost_db`, `peak_over_average_db`, `hits_judged`). The hits are judged on up to ten of the loudest 3 s stretches (a
short or sparse part on all of them). A four-minute master takes 18 s (11 s when nothing is held).

No drum chain, drum bus preset or drum finish of this part clips. Bass, lead and music keep light clips.

**Clip depth has one owner (the lead's decision): this part.** No master preset carries a depth. A `clip` written in a score
is a wish: the device raises the ceiling until its own input's hits lose at most `keep_db` (1 dB), and says what it cut.
`keep_db: 18` cuts as written (this part's bass and melody clips do). A part with fewer than 8 hits is cut as written.

**Which stage took the attack**, on the hits builder's club clip (`25252609`, 8 bars of store song 66; attack in dB of kick
and clap, then peak over average):

| Stage | Drum bus | Full mix |
| --- | --- | --- |
| sounds, no chains | 7.6 / 7.3, 13.7 | 7.2 / 7.0, 12.3 |
| role chains (with the drum clips of `9908fbee`: 5.3 / 5.5) | 8.6 / 8.3, 14.9 | 7.8 / 7.6, 13.1 |
| bus glue | 8.9 / 8.5, 15.0 | 8.1 / 7.8, 13.0 |
| bus saturation | 8.4 / 8.1, 14.5 | 7.6 / 7.4, 12.6 |
| the clip's own drum bus clip (-3) | 5.4 / 5.2, 11.0 | 6.3 / 6.3, 10.4 |
| master, rule on, asked -8.5 | . | 5.7 / 5.5, 9.3 at -10.3 LUFS |
| **the same without that bus clip** | 8.4 / 8.1, 14.5 | 7.0 / 6.7, 10.6 at -11.6 LUFS |
| the old master, no rule, -8.5 | . | 4.6 / 4.4, 7.4 |

So the loudness of the earlier tables was bought with the hits, and those tables are gone from this page.

**Not mine, and needed** (each told to its owner):

- the renderer's loudness stage should report what the master did (`clip_db`, `said`), stop deepening the clipper, and
  its stem path must pass
  `keep_db=18, least_crest_db=0`, or each stem gets a gain of its own and stems stop matching the mix;
- `colour` and `widen` need a link in the producer's mix manual (`mix_steps.toml`).

## On real renders (the club example on store songs 66 and 99): off by default

- **`resonance`** found nothing on the drums, the bass or the whole mix. What it named in the music and voice tracks were
  notes (G5, E5, A5, A6, D5 within a few cents): taming them turns the music down. It is for a recording with a ring one can
  hear; read `resonances(x)` first.
- **`dynamic_eq` with `clear("voice_over_music")`**: the voice over the music in 1 to 4 kHz while sung went from +10.9 to
  +13.0 dB (66) and +12.7 to +14.7 dB (99); the music moved -0.35 and -0.19 dB while sung and 0.00 while silent. No
  pumping, but the words were already well over the music there; take it where they are not.

## Limits and what is missing

- Apart from the clips and the cut at 48 Hz (set on earlier renders), **every number in the presets is our judgement.** The
  1 dB and 9 dB of the hits rule are the lead's.
- Measured on one song's voice in all five styles, with stand-in tunes. Another song may sit differently.
- `knowledge/topics/production.toml` lists the usual chains; its entry on them is now behind (the production builder's).
- Grooves: the swing percentages follow Roger Linn's published definition; the direction of `afro.lilt` was measured in
  samba, not afro house; all sizes but the swings are our judgement.
- The presets were written for single sounds. Run on a whole drum part, the `kick` chain takes several dB off its highest
  peaks.
- Not built: a look-ahead-free streaming form of the strips, a tape wow, a multiband master. Nothing asked for them.
- The master measures the whole part it is given: a render of a few bars should get the whole remix's `report["gain_db"]`
  as `fixed_gain_db`.
