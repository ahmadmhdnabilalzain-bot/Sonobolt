# Producer: the devices (1 January 2027)

**State: implemented and measured; nothing has been heard.** `src/djai/lean/producer/devices*.py`, tests in
`tests/test_lean_producer_devices.py` (61, about 5 s). The part is not "done" in the sense of DJAI-689: it is not on main.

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

The loudest of those examples, -7.4, lies above what the rough sums reached (-8.3 to -8.9 at the 8 dB cap). A real
remix's drums may be denser; if not, `clip_db` and `max_limit_db` are the knobs, to be set by ear.

These say the devices do what is written. They do not say it sounds good, that a remix's real mix can reach its target,
or what the limiter's 5 to 8 dB does to the drums.

## Limits and what is missing

- **Every number in the presets is our judgement.** No record was measured for them.
- Grooves: the swing percentages follow Roger Linn's published definition; the direction of `afro.lilt` was measured in
  samba, not afro house; all sizes but the swings are our judgement.
- The presets were written for single sounds. Run on a whole drum part, the `kick` chain takes several dB off its highest
  peaks.
- Not built: a look-ahead-free streaming form of the strips, a tape wow, a multiband master. Nothing asked for them.
- The master measures the whole part it is given: a render of a few bars should get the whole remix's `report["gain_db"]`
  as `fixed_gain_db`.
