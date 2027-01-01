# Producer: the devices (1 January 2027)

**State: implemented and measured; nothing has been heard.** `src/djai/lean/producer/devices*.py`, tests in
`tests/test_lean_producer_devices.py` (73, about 7 s). The part is not "done" in the sense of DJAI-689: it is not on main.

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
| master `clip_db`, `max_limit_db` | a peaky mix | deeper clip, less crest; the limiter stops at its depth |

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

## Loud like the real ones (full renders of the five example scores)

**Now** (join `dd23e9e6` with the renderer's levels stage `561eaf01`, store song 66, the song's own tunes; loudness is that of
the loudest 8 bars, as the renderer now asks it). Nothing was heard.

| Style | Asked | Reached | Whole remix | Limiter at most | True peak |
| --- | --- | --- | --- | --- | --- |
| club | -8.5 | -8.5 | -10.4 | 0.2 dB | -1.04 dBTP |
| house | -9.0 | -9.0 | -10.9 | 3.0 dB | -1.04 dBTP |
| afro house | -8.5 | -8.5 | -10.7 | 0.3 dB | -1.05 dBTP |
| amapiano | -9.5 | -9.8 | -11.1 | 1.6 dB | -1.02 dBTP |
| reggaeton | -8.5 | -8.6 | -9.8 | 4.3 dB | -1.02 dBTP |

**Before** (chains as first pushed, loudness of the whole remix, the limiter at 8 dB in every one): -10.3, -10.9, -10.6,
-11.8, -9.9 LUFS against asks of -8.0 to -9.5.

**Where the headroom was lost:** drum transients. A clap peaked 3 dB over the kick (21 dB crest), hand percussion next; the
bass was quiet and well ducked, the voice already dense. **What was changed:** light clips on the drum, lead and bass chains,
on the music bus and (1.5 dB) the drum bus; the master's clipper counts from the mix's own 99.9th percentile instead of its
highest sample (one spike used to use it up).

**The price**, measured on the whole-remix runs before the renderer's new stage: on club, -9.0 LUFS cost 1.1 dB of kick
attack against the unprocessed mix, -8.8 cost 1.7 dB, -8.1 cost 2.7 dB. The human remixes hold 9.2 dB of peak over RMS in
their drops at -6.4 to -7.0; these renders did not reach that (about 8 dB at -7.4 to -8.6): they have less sustained middle
than a human's mix. Loud targets past -8 are not recommended.

## Limits and what is missing

- Apart from the clips and the cut at 48 Hz (set on the renders above), **every number in the presets is our judgement.**
- Measured on one song's voice in all five styles, with stand-in tunes. Another song may sit differently.
- `knowledge/topics/production.toml` lists the usual chains; its entry on them is now behind (the production builder's).
- Grooves: the swing percentages follow Roger Linn's published definition; the direction of `afro.lilt` was measured in
  samba, not afro house; all sizes but the swings are our judgement.
- The presets were written for single sounds. Run on a whole drum part, the `kick` chain takes several dB off its highest
  peaks.
- Not built: a look-ahead-free streaming form of the strips, a tape wow, a multiband master. Nothing asked for them.
- The master measures the whole part it is given: a render of a few bars should get the whole remix's `report["gain_db"]`
  as `fixed_gain_db`.
