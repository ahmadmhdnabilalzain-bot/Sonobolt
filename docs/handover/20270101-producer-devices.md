# Producer: the devices (1 January 2027)

**State: implemented and measured; nothing has been heard.** `src/djai/lean/producer/devices*.py`, tests in
`tests/test_lean_producer_devices.py` (62, about 5 s). The part is not "done" in the sense of DJAI-689: it is not on main.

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

These say the devices do what is written. They do not say it sounds good, that a remix's real mix can reach its target,
or what the limiter's 5 to 8 dB does to the drums.

## Loud like the real ones (full renders of the five example scores)

Song 66 of the store, renderer of the join; the song gave no readable tune, so `hook` and `riff` are plain stand-in
melodies. Every number is read from the finished file of a full render. "Before" is the chains as first pushed (on the
join as it stood then), "after" as now; each style asked for what its file says. Loudness is BS.1770 integrated; drops are
the sections of kind drop (amapiano, reggaeton: the most energetic ones). Nothing was heard.

| Style | Asked | Before | After | Drops: LUFS, peak over RMS | Kick attack: unprocessed, before, after | Snare attack |
| --- | --- | --- | --- | --- | --- | --- |
| club | -8.0 | -10.3 | -8.1 | -7.4, 7.9 dB | 7.0, 7.6, 4.3 dB | 7.3, 7.9, 4.5 dB |
| house | -9.0 | -10.9 | -9.5 | -8.6, 8.8 dB | 8.7, 8.3, 5.9 dB | 9.6, 9.0, 6.1 dB |
| afro house | -8.5 | -10.6 | -8.9 | -7.9, 8.0 dB | 7.3, 8.2, 5.3 dB | 6.2, 8.1, 5.1 dB |
| amapiano | -9.5 | -11.8 | -9.7 | -8.4, 9.0 dB | 8.9, 10.8, 7.9 dB | 10.4, 11.4, 8.0 dB |
| reggaeton | -8.5 | -9.9 | -9.0 | -7.8, 8.1 dB | 7.8, 6.6, 5.7 dB | 12.6, 10.3, 8.9 dB |

True peak at most -1.02 dBTP in all five. "Attack" is the median, over the hits in the drops, of the peak in a hit's first
10 ms against the RMS of the 60 ms after it, **on the whole mix** (other sounds overlap). The limiter is at its 8 dB cap
on the highest peak in all five; house, afro and reggaeton stop 0.4 to 0.5 LU short of their files and say so.

**Where the headroom was lost** (club, before): drum transients. A clap peaked 3 dB over the kick (21 dB crest), hand
percussion next; the bass was quiet and well ducked, the voice already dense (6 dB crest). On top of that every style had
3 to 6 dB too much at 48-50 Hz and club, house and afro 5 to 7 dB too little at 317 Hz against the tone of the human remixes.

**What was changed:** a light clip on the drum, lead and bass chains, on the music bus and (1.5 dB) the drum bus; 2 to
4 dB less at 48 Hz on kick and bass; the master's clipper counts from the mix's own 99.9th percentile instead of its
highest sample (one spike used to use it up); `clip_db` per style at the knee.

**The price, and where to stop.** Loudness against price is nearly one curve wherever the clipping is done. Club, kick
attack lost against the unprocessed mix: -9.0 LUFS costs 1.1 dB, -8.8 costs 1.7 dB, -8.1 costs 2.7 dB; -7.7 was not
reached without flattening both drums further. A 4 dB drum-bus clip instead of 1.5 buys house, afro and reggaeton their
last 0.3 to 0.4 LU for about 0.5 dB more attack: not taken. The human remixes hold 9.2 dB of peak over RMS in their drops
at -6.4 to -7.0; **these renders do not** (7.9 to 9.0 dB at -7.4 to -8.6), because they have less sustained middle than a
human's mix. Recommended: club stops at -8, not -7.5; if the ear finds the drums dull, ask -8.5. What would buy more is
balance and arrangement (music +4 dB and bass +2 dB under the drums raised club's crest by 0.4 dB at the same loudness),
which is not the desk's.

The master alone (its input against its output, a gain per 20 ms taken out): what is left is -27 to -32 dB under the signal
in the lows, -24 to -26 in the low mids, -20 to -25 above; the voice band dips 1 to 3 dB on the kicks (3 to 4 dB before).
The new clips on parts and buses, against the parts without them, leave about -11 to -14 dB in the low mids: most of that
is the shaved drum transients themselves (measured on the 4 dB bus clip, so a little less now). Whether it is heard as
distortion is not known.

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
