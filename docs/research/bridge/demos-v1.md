# Bridge beat v1 demos (DJAI-285), 10 Nov 2026

Code: branch `claude/bridge-beat-20261110` (`src/djai/lean/bridge_beat.py`, `ears/bridge_judge.py`, `bridge_demo.py`).
Design and what changed while building: `research/bridge/DESIGN.md`. Audio stays here, never in Git.

**Nobody has listened to these.** Every file in this folder passed the strict bridge judge; passing says the written
rules hold (ride rate, beat continuity, B on the 1, levels, clicks, peaks, mono lows, key lock, scratch audibility),
not that it sounds good. That is the owner's ear.

## Pairs (from the owner's playlist, private release djai-private-playlist24-inputs-20261015)
| Pair | A -> B | Gap | Method (design table) | Ride |
|---|---|---|---|---|
| pair1_15bpm | #23 La Isla Bonita (99.97) -> #12 Dernière danse (115.00) | +15.0 BPM | A4 sync ride on the beat, A2 echo on the ridden grid | 3 bars, 6.7 s, mean 2.24, peak 3.38 BPM/s |
| pair2_31bpm | #22 Give Me Everything (129.02) -> #18 Maria Maria (97.94) | -31.1 BPM | A4 + A5 masked ride (A's last beat held as a 1-beat loop, rolled to 1/2 beat, high-passed, echo) | 6 bars, 12.8 s, mean 2.43, peak 3.71 BPM/s |

Each clip: 4 bars of A, the bridge (the owner's 16 bars: ride + hold with scratches, then B's intro), 4 bars of B.
A leaves at the end of its second chorus (found by bar loudness, checked on its vocal stem: song 23 at 112.5 s, song
22 at 156.5 s); B lands on its lead-vocal bar (song 12 at 17.9 s with its line as a pickup, song 18 at 17.7 s).

## Files here (all strict PASS)
| File | What to listen for |
|---|---|
| `pair2_31bpm_bridge.mp3` | the full bridge with scratches (B's own kick, babies on the off-beats over the ride, the cue-drop build into B's 1) |
| `pair2_31bpm_bridge_noscratch.mp3` | the same bridge without scratches: what the scratches add |
| `pair2_31bpm_beat_alone.mp3` | the beat and A's echo/loop tail only: the tempo ride itself |
| `pair1_15bpm_bridge_noscratch.mp3` | pair 1 without scratches |

**Not here: `pair1_15bpm_bridge` (with scratches) failed the gate** (BR6c: the 3 s before B's 1 are 1.8 LU louder than
the 3 s after; limit 1 LU): B (song 12) has no kick, so A's kick is scratched over B's soft piano intro, and B's line
starts as a pickup ~0.9 s before the 1. Kept under `private/` with its judge report, not for the owner.

## Measured (judge, per clip; `private/<pair>/<clip>.json` has every number)
| Rule | pair1 noscratch | pair2 bridge | pair2 noscratch |
|---|---|---|---|
| BR1 ride rate (from the beat's own hits) | mean 2.24, peak 3.28 BPM/s | mean 2.43, peak 3.69 | same |
| BR2 beat hits found / flams vs the songs' drums | 254/254, 0 | 171/171, 0 | same |
| BR3 tempo error at the ends; songs' hits to the beat's 16ths | 0.00 %; A 1.1 ms, B 0.7 ms | 0.00 %; A 4.7 ms, B 0.9 ms | same |
| BR4 B's first-bar hits to the grid; lows step on the 1; vocal from the 1 | 0.6 ms; +53 dB; -0.94 s (pickup) | 1.7 ms; +54 dB; +0.79 s | same |
| BR5 A's lows over its last 2 beats; A's echo in ride bar 1 | -23.7 dB; -22.9 dB | -24.7 dB; -8.3 dB | same |
| BR6 lowest 3 s window in the bridge; largest 1 s change | -3.6 LU; 1.9 LU | -4.3 LU; 2.0 LU | -4.4; 2.3 |
| BR6c after-1 minus before-1; loudest over the songs | +0.4 LU; -0.6 | -0.2 LU; +1.1 | +4.5; -0.6 |
| BR7 true peak / clipped | -1.10 dBTP / 0 | -1.10 / 0 | same |
| BR8 new clicks | 0 | 0 | 0 |
| BR9 side vs mid under 150 Hz (bridge layers) | -21.5 dB | -23.4 dB | -22.6 |
| SC1 scratch vs music | - | -0.05 LU | - |
| SC2 weakest stroke over the music | - | +8.9 dB (80 strokes) | - |
| SC4 scratch 2.5-6 kHz vs music; loudest 400 ms | - | -13.5 dB; +3.9 LU | - |
| SC5 silence before the 1 | - | 58 ms | - |
| SC6 stroke timing (advisory) | - | offset 24.6 ms, spread 3.3 ms | - |
| BR2b flams against anything in the songs (advisory) | 6 (A's bass/bleed vs the beat) | 6 | 6 |

## What needs his ear (not measured, or measured only by proxy)
* Whether the ride sounds smooth (the rate is inside the lessons; smoothness of a drums-only ride is not measured).
* Whether 8 bars of drums + scratches (bars 1-8 of his spec) hold attention; the beat has no bass or harmony.
* Whether the take-over under A's chorus and the 2-bar filter sweep "prepare the ear".
* Whether the scratches sound like scratching (stroke motion is real record motion; the kick is presence-lifted
  +12 dB at 250 Hz-2 kHz so it can be heard) and whether 0 LU is the right level (provisional window, DJAI-283).
* Pair 1's scratch source is A's kick (song 12 has no kick), DJAI-282 asked for B's.
