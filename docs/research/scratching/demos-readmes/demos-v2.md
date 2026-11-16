# Scratch prototype demos, v2 (10 Nov 2026)

Everything is **synthesized in code** (drums, songs A and B, the vowel, the kick, the crash). Implemented and measured on these synthetic clips only; not listening-accepted; nothing is wired into customer mixes. Code on branch `claude/scratch-prototype-20261110`.

**Start with the A/B pairs of your three favourites:** `ab_t4_throw_fade_v1.mp3` / `ab_t4_throw_fade_v2.mp3`, `ab_transform_v1.mp3` / `ab_transform_v2.mp3`, `ab_flare_2click_v1.mp3` / `ab_flare_2click_v2.mp3` (v1 exactly as you heard it, with the crackle bed).

## What changed from v1, and why

1. **Popping and clicks.** The click detector (below) found that v1's vinyl crackle bed alone made the clicks you heard: 81-114 per technique clip, up to 38 per transition; with the bed off, v1's technique clips had none. The bed is now off by default (still a parameter, `crackle_on`). Then every other source was hunted with the detector and fixed: (a) the new voiced vowel at first buzzed (a plain sawtooth glottal pulse puts a sharp high-frequency tick into every 7 ms period: 92 detector hits in one 0.7 s vowel); a softer glottal closure removed all of them; (b) the parallel compressor's 1 ms attack put corners into its gain: the gain is now smoothed (1 ms, zero phase), the attack is unchanged; (c) the synthetic kick's full-band 3 ms click turned into pops when scratched or spun back at 4x: it is now band-limited and softer; (d) a slice cut exactly at its transient started on a non-zero sample: 1 ms fade-in; (e) the golden-rule mute caught the Haas side's tail: wider margin; (f) a cut that landed on the render's last sample was truncated: renders now end with a 3 ms fade; (g) the backspin's sweeping high-pass switched coefficients every 64 samples: now a per-sample state-variable filter. Fader edges: 2 ms -> **4 ms** (sweep below: no clicks at any length once the bed was gone; 4 ms keeps the audible onset within 1 ms of the grid). Turnarounds are continuous in position, speed and acceleration; the speed-to-level law is continuous through zero; the 13 band-limited copies are blended by the (continuous) speed, so no zipper.
2. **White noise.** The scratch sound is now a **voiced vowel**: one sung /a/ at 140 Hz with vibrato and slight jitter, formants 750 / 1200 / 2600 / 3400 / 4300 Hz, a 2-semitone fall, breath 30 dB under the voice, a short sharp onset. Spectral flatness (1 = white noise) 0.0215 in v1 -> 0.003; harmonics-to-noise ratio 2.1 dB -> 26.8 dB.
3. **Too loud, not blending.** Technique clips: the scratch now sits **4.5 dB under the beat** (v1: +1.4 dB over it), same K-weighted loudness measure, same span; the room send is smaller (7%) and the same room is on the beat; the high-pass is 150 Hz instead of 200 so it is less thin. Transitions: the scratch is kept within **-6..0 dB of the music's normal level** (A's bars before the transition); the +1.5 dB pocket over A at that moment is kept only inside that range.
4. **Not smooth ("first day on the decks").** Every stroke is now a minimum-jerk trajectory (bell-shaped speed). Where a stroke turns straight into the next (baby, flares, transform, the cut's return), the turn passes through zero speed without stopping: position, speed and acceleration are continuous, like a hand rolling back and forth. Only the tear keeps its deliberate stop. A catch after a release keeps the record's speed. The fader is timed to the stroke: flare clicks sit around each stroke's fastest point, the transform's taps avoid the turns (the record turns in the closed gap); the audible onsets stay on the grid. A pattern's first stroke starts from rest, so its lead is longer (at least a fifth of the stroke) and the record is already moving at the first onset. Humanisation, when used, is now 1.5 ms (record) and 1 ms (fader); the demos use none.

## The scratch bus

| Step | Default (v2) | v1 | Switch / parameter |
|---|---|---|---|
| 1 Timing | audible onset on the grid line (fader edge centred on it, or the record crossing the vowel's first transient on it); the hand's lead happens before | same | `Move.lead_ms`, `trim_to_transient` |
| 2 EQ pocket | high-pass **150 Hz**, 24 dB/oct; dip -2.5 dB at 3.2 kHz, Q 1.4 | 200 Hz | `hpf_*`, `dip_*` |
| 3 Saturation | soft clip, drive 1.3 | same | `saturation_on/drive/bias` |
| 4 Parallel compression | 10:1, 1 ms / 60 ms, 24 dB under peak, blended -12 dB | same | `ny_*` |
| 5 Haas | right side 14 ms later, 0 dB | same | `haas_*` |
| 6 Gain + crackle | gain set by the level rule; crackle **off** (opt-in) | crackle on, -45 dBFS | `crackle_on/crackle_rms_db` |
| 7 Limiter | -1 dBFS, 1.5 ms lookahead | same | `limiter_*` |
| 8 Ducking | vocal mode (no vocal in these demos, so no ducking); spotlight for transitions 1 and 4 | same | `duck_*` |
| Room send | **7%**, the same room on the beat | 10% | `reverb_send` |
| Delay throw | only on the last scratch of a phrase (flourish, type 4) | same | `throw_*` |


## Measurements

**Click detector** (also a unit test over every demo type): high-pass above 4 kHz, second difference, energy in 1 ms frames; a click is a frame 12 dB above the median of both its 6 frames before and its 6 after. 'New clicks' = spikes in the clip that the music alone (the same beat or songs, room and gain, without the scratch) does not have.

Fader edge length sweep (worst edge corner over the sound's own worst corner; new clicks):

| Edge | transform | flare_2click | chirp | forward_cut |
|---|---|---|---|---|
| 2 ms | 0.96; 0 | 0.61; 0 | 0.77; 0 | 0.45; 0 |
| 3 ms | 0.93; 0 | 0.61; 0 | 0.77; 0 | 0.45; 0 |
| 4 ms | 0.93; 0 | 0.61; 0 | 0.77; 0 | 0.44; 0 |
| 5 ms | 0.94; 0 | 0.61; 0 | 0.77; 0 | 0.41; 0 |
| 6 ms | 0.97; 0 | 0.71; 0 | 0.77; 0 | 0.39; 0 |

Does the bus lift a noise floor? A baby scratch on the vowel through the EQ alone, and through EQ + saturation + parallel compression (quiet frames = 5th percentile of the sounding 10 ms frames, under the peak; a lifted floor would bring them up). HNR is not shown: it is meaningless on a sound whose pitch glides all the time.

| Chain | Flatness | Quiet frames dB |
|---|---|---|
| eq only | 0.018 | -33.8 |
| eq + saturation + parallel comp | 0.0212 | -35.8 |

The edge length barely changes the corner ratio once the crackle bed is gone; 4 ms is used because it is in the range you asked for and keeps the onset within 1 ms of the grid.

## Techniques (96 BPM, voiced vowel): one bar of the beat alone, then two bars

| Clip | Pattern (TTM) | Listen for | Scratch vs beat dB (v1 -> v2) | New clicks (v1 -> v2) | Edge ratio | True peak dBFS |
|---|---|---|---|---|---|---|
| `transform.mp3` | beat-long push and pull, fader tapped open on each 16th, turns in the closed gaps | Slow push and pull over a beat each; the fader taps open on every 16th, and the record turns in the closed gap between taps, so no tap hears a turn ('wak-ak-ak'). | 1.43 -> -4.54 | 113 -> 0 | 0.93 | -1.1 |
| `flare_2click.mp3` | dotted-8th push and pull, two click dots in each; beat 4 released forward, cut, silent pull | Orbit: two clicks in each dotted-8th stroke, timed around the stroke's fastest point (six sounds per cycle, a 3-against-4 feel), beat 4 a released forward cut with a silent pull. | 1.47 -> -4.37 | 100 -> 0 | 0.61 | -1.1 |
| `baby.mp3` | 16th zig-zag: push one 16th, pull the next, fader open | Even 16ths: every push an up-sweep 'ah', every pull a reversed down-sweep; the turns now pass through without a stop, so the motion should sound like one rolling hand. No fader. | 1.44 -> -4.47 | 81 -> 0 | 0 | -1.1 |
| `forward_cut.mp3` | 8ths: open on the line, push a 16th, dot (cut), silent pull | Only the forward pushes sound, one per 8th, each cut clean on the next 16th; the pull back is silent. | 1.41 -> -4.43 | 114 -> 0 | 0.44 | -1.1 |
| `drop.mp3` | beats: 45-degree release for an 8th, fast audible pull back | On each beat the record is let go and plays the vowel at its own pitch for an 8th, then is caught and pulled back (audible, reversed); the catch keeps the record's speed (no jump). | 1.5 -> -4.45 | 81 -> 0 | 0 | -1.1 |
| `stab.mp3` | dotted 8ths: steep short push, open on the line, dot a 1/32 later | Short, high, hard pushes on dotted 8ths (0, 3, 6, 8, 11, 14). | 1.43 -> -4.56 | 115 -> 0 | 0.15 | -1.1 |
| `chirp.mp3` | 8ths: small fast peak, click dot at the top | Two short blips per 8th ('chi-rp'): the fader is shut around the top turn. Uses just the first 20 degrees. | 1.44 -> -4.47 | 110 -> 0 | 0.77 | -1.1 |
| `tear.mp3` | beats: push-stop-push, pull-stop-pull on 16ths, fader open | Per beat four sounds from one push and one pull, each split by a stop (the stop is the technique). | 1.42 -> -4.48 | 77 -> 0 | 0 | -1.1 |
| `flare_1click.mp3` | 8th push, 8th pull, one click dot in the fast middle of each | Fader open; one click in the fast middle of each 8th-note stroke: four sounds per beat. | 1.43 -> -4.47 | 85 -> 0 | 1.05 | -1.1 |

**Routine** `routine_basic_five.mp3` (4 bars): bar 1: baby, forward cut | bar 2: chirp | bar 3: tear, drop | bar 4: chirp, tear, baby, release forward cut on the one. Scratch vs beat 1.41 -> -4.46 dB; new clicks 101 -> 0; true peak -1.1 dBFS.

## Transitions (synthetic songs A and B)

Rules: golden rule (scratch silent 60 ms before B's beat 1; backspin: one dead 16th), B's beat 1 on the grid, contrast (busy A: minimal, sharp, dry), energy (speed and density from B's first bar), level (pocket +1.5 dB over A at that moment, clamped to -6..0 dB of the music's normal level).

| Clip | What / listen for | Scratch vs music dB (v1 -> v2) | Pocket over A dB (pocket kept?) | New clicks (v1 -> v2) | Gap ms | B beat 1 error ms | Busy A | Energy ok | True peak |
|---|---|---|---|---|---|---|---|---|---|
| `t4_throw_fade.mp3` | Chirps on A's beat 4; the last one is thrown into a 1/4 delay (feedback 45%, 300 Hz-6 kHz) that echoes into B's clean intro; A cuts to black at the bar line. | -6.6 -> -6 | 2.68 (False) | 6 -> 0 | 120.9 | 0 | False | True | -2.97 |
| `flourish_baby_release.mp3` | One bar of baby on B's first kick over the outgoing beat (spotlight ducking), a delay throw on the last stroke, scratch silent 60 ms before B's beat 1, then B plays. | -3.78 -> -3.87 | 1.5 (True) | 22 -> 0 | 63.2 | 0 | False | True | -2.68 |
| `t1_power_in.mp3` | A's outro bar fades 6 dB; B's first kick is baby-scratched on beats 2, 3, 4 (spotlight), stops 60 ms before B's beat 1, then B plays. | -6.1 -> -6 | 1.75 (False) | 30 -> 0 | 63.3 | 0 | False | True | -2.97 |
| `t1_power_in_busyA.mp3` | The same with A busy: the contrast rule makes it one sharp, dry cut stroke on each of beats 2, 3, 4. | -1.26 -> -1.01 | 1.5 (True) | 18 -> 0 | 510 | 0 | True | True | -3.09 |
| `t2_cut_bridge_96to125.mp3` | DEMO ONLY (parked bridge item). A cuts on beat 4 (4 ms fade); a one-bar transformer ramps 96 to 125 BPM; B enters on its beat 1. | 1.15 -> 0.05 | 0.12 (False) | 38 -> 0 | 178.4 | 0.011 | True | True | -1.1 |
| `t3_tape_stop.mp3` | A's whole mix slows to a stop over beats 1-3, then a spin-up scratch rises on beat 4 and stops 60 ms before B's beat 1. | -1.96 -> -2.44 | 1.5 (True) | 3 -> 0 | 64.4 | 0 | True | True | -3.09 |
| `t5_backspin_96to125.mp3` | DEMO ONLY for the tempo jump. A to beat 4, thrown back (pitch jumps up and falls) with the high-pass sweeping 200 Hz to 2.5 kHz; one 16th of dead silence; B at 125 with a crash. | 2.76 -> -0 | -1.51 (False) | 3 -> 0 | 222.3 | 0 | True | True | -1.1 |
| `t5_backspin_96to96.mp3` | The same at equal tempo. | 2.71 -> 0 | -1.51 (False) | 0 -> 0 | 222.3 | 0 | True | True | -1.1 |

## Remaining weaknesses (honest)

- **The sound is still synthetic.** A voiced vowel from formulas is cleaner than v1's noise band but it is not a recorded voice: no real breath, no room, no singer's attack. My estimate is that most of what is left between these clips and a 3Style DJ is the source sound, and the rest is the hand: real strokes vary in speed within a stroke and from stroke to stroke in musical ways that smooth curves do not have. The licence-cleared recorded samples (local session) are the real fix for the sound.
- The click detector finds clicks; it cannot hear 'amateur'. Smoothness here is a property of the curves (continuous speed and acceleration), not a listening result.
- Below the detector's audibility floor (-70 dBFS) the tape-stop clip still has 2 tiny edges where the final mute meets the filters' ring-down; they are 45 dB or more under the scratch.
- The 4 ms edge, the 30 ms flare click, the -4.5 dB level, the -6..0 dB range and the busy and energy thresholds are choices, not measurements; each is a parameter.
- Types 2 and 5 with a tempo jump are demo-only (parked bridge item DJAI-235/237).
