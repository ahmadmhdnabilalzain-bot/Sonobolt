# Scratch prototype demos (10 Nov 2026)

Everything you hear is **synthesized in code**: the drum loop, songs A and B, the "ahh" scratch sound, the kick, the crash and the vinyl crackle. No record, sample pack or customer audio. The scratch sound is a stand-in for the classic "ahhh" as Hansen describes it (a noise band about 1 kHz wide centred 1.2-1.5 kHz with a falling pitch), not a copy. Words as scratch sources come later (licence check running).

Status: implemented and measured on these synthetic clips only. Nothing is listening-accepted; nothing is wired into customer mixes (off by default). Code: `src/djai/lean/scratch_ttm.py`, `scratch_bus.py`, `scratch_transitions.py`, `scratch_demo.py` on branch `claude/scratch-prototype-20261110`. Regenerate: `python -m djai.lean.scratch_demo <dir>`.

Every clip has a twin `_nocrackle.mp3` without the vinyl bed so you can judge the bed (the backspin clips have no bed: their silent 16th must be dead silent). The `.png` next to each is its spectrogram (0-8 kHz; cyan lines = intended onsets, or B's beat 1). Peaks are 4x-oversampled true peaks; all clips are at or under -1 dBFS.

## The scratch bus (every scratch goes through it, in this order)

| Step | Default | Switch / parameter |
|---|---|---|
| 1 Timing | audible onset on the grid line (fader edge centred on it, or the record crossing the sample's first transient on it); the hand's 51 ms lead happens before; raw slices trimmed to the transient | `Move.lead_ms`, `trim_to_transient` |
| 2 EQ pocket | high-pass 200 Hz, 24 dB/oct; peaking dip -2.5 dB at 3.2 kHz, Q 1.4 | `hpf_on/hpf_hz/hpf_order`, `dip_on/dip_hz/dip_db/dip_q` |
| 3 Saturation | tape-style soft clip, drive 1.3, slight bias (even harmonics) | `saturation_on/drive/bias` |
| 3b Crush | off: 12 bits, hold 2 samples when on | `crush_on/crush_bits/crush_hold` |
| 4 Parallel "New York" compression | 10:1, attack 1 ms, release 60 ms, threshold 24 dB under the bus peak, made up to the dry RMS, blended 12 dB under the dry | `ny_*` |
| 5 Haas | right side delayed 14 ms, 0 dB; no mono guard (owner: "no one use mono. its 2026") | `haas_on/haas_ms/haas_level_db` |
| 6 Channel gain + crackle bed | gain set by the pocket rule; synthesized vinyl hiss + crackle at -45 dBFS RMS under the scratches | `crackle_on/crackle_rms_db` |
| 7 Limiter | ceiling -1 dBFS, 1.5 ms lookahead, 50 ms release | `limiter_on/ceiling_db/lookahead_ms` |
| 8 Ducking | "vocal": scratch -2.5 dB while a vocal is present (needs the vocal stem; the demos have no vocal, so nothing ducks in the technique clips and the routine); "spotlight": the music -2.5 dB while the scratch fader is open, attack 5 ms, release 80 ms | `duck_mode/duck_db/duck_attack_ms/duck_release_ms` |
| Send: room | wet 10% (range 5-15%), one short algorithmic room (RT60 0.35 s) shared with the music, taken after the EQ | `reverb_on/reverb_send`; in the engine it should be the mix's own space |
| Send: delay throw | off unless asked: 1/4 (or dotted 1/8), feedback 35% (45% in type 4), high-pass 300 Hz and low-pass 6 kHz in the loop, opened only on the last scratch of a phrase | `throw_*` |

## Techniques (96 BPM, synthetic ahh): one bar of the beat alone, then two bars of the technique

The scratch sits 1.5 dB above the beat (K-weighted loudness, 400 ms blocks, over the scratch's span). Click ratio: the sharpest corner within 3 ms of a fader edge over the sharpest corner of the scratch itself away from edges; at or under 1 means the edges add nothing click-like.

| Clip | Pattern (TTM) | Source | Listen for | True peak dBFS | Click ratio | Peak speed |
|---|---|---|---|---|---|---|
| `baby.mp3` | 16th zig-zag: push one 16th, pull the next, fader open | TTM L1; Hansen P1 s.4.3 | Even 16ths: every push is an up-sweep 'ah', every pull a reversed down-sweep; the pitch glides through each turn and the sound dips at each turn (the record stops). No fader. | -1.1 | 0 | 1.85x |
| `forward_cut.mp3` | 8ths: open on the line, push a 16th, dot (cut), silent pull | TTM L1; Hansen P1 s.4.4, P3 Table 1 | Only the forward pushes sound, one per 8th, each cut clean on the next 16th; the pull back is silent. Listen for the onset landing with the hats. | -1.1 | 0.3 | 3.25x |
| `drop.mp3` | beats: 45-degree release for an 8th, fast audible pull back | TTM L1; Hansen P2 p.9 | On each beat the record is let go and plays the 'ahh' at its own pitch for an 8th, then is caught and yanked back (audible, reversed and higher). | -1.1 | 0 | 2.16x |
| `stab.mp3` | dotted 8ths: steep short push, open on the line, dot a 1/32 later | TTM L2; Hansen P2 p.9, P3 s.5.1.6 | Short, high, hard pushes on dotted 8ths (0, 3, 6, 8, 11, 14): higher and louder than the forward cut. | -1.1 | 0.17 | 2.68x |
| `chirp.mp3` | 8ths: small fast peak, click dot at the top | TTM L2; Hansen P1 p.11-12, P3 s.5.2 | Two short bright blips per 8th ('chi-rp'): the fader is shut around the top turn, so you hear the push start and the pull end only. Uses just the first 20 degrees of the sound. | -1.1 | 0.54 | 2.08x |
| `tear.mp3` | beats: push-stop-push, pull-stop-pull on 16ths, fader open | TTM L2; Hansen P1 s.4.3 | Per beat four sounds from one push and one pull, each split by a stop: the second sound of each pair continues the first, it does not restart. | -1.1 | 0 | 1.85x |
| `transform.mp3` | beat-long push and pull, fader tapped open a 1/32 on each 16th | TTM L3; Hansen P1 p.13, P2 p.9 | Slow push and pull over a beat each; the fader strobes open for a 1/32 on each 16th ('wak-ak-ak'), the turn is never heard. | -1.1 | 0.76 | 1.67x |
| `flare_1click.mp3` | 8th push, 8th pull, one click dot in each | TTM L3; Hansen P1 s.4.4 | Fader starts open; one click in each 8th-note stroke: four sounds per beat, the turn audible. | -1.1 | 1.09 | 1.86x |
| `flare_2click.mp3` | dotted-8th push and pull, two click dots in each; beat 4 released forward, cut, silent pull | TTM L3; Hansen P1 s.4.4, P2 p.7-10 | Orbit: two clicks in each dotted-8th stroke (six sounds per cycle, a 3-against-4 feel), and beat 4 is a released forward cut with a silent pull, as in Hansen & Bresin's measured bars. | -1.1 | 0.69 | 2.42x |

## Routine: the basic five over 4 bars (default bus: vocal-duck mode, Haas widening on)

`routine_basic_five.mp3`: one bar of beat, then bar 1: baby, forward cut | bar 2: chirp | bar 3: tear, drop | bar 4: chirp, tear, baby, release forward cut on the one. Listen for the phrase flowing from one technique to the next without gaps or level jumps, and ending on a released 'ahh' cut exactly on the one. True peak -1.1 dBFS, click ratio 0.37.

## Transitions between two songs (synthetic A and B)

A = boom-bap in A minor, 96 BPM (its 'outro' variant ends with kick and bass on 1 and 3, no hats or snare). B = house in D minor, 96 or 125 BPM, its first bars a clean intro (kick and offbeat hats) in the 96 version. Two bars of A, A's final bar, then B. Rules on every clip:

- **Golden rule:** the scratch is silent 60 ms before B's beat 1 (type 5: one 16th of dead silence). B's beat 1 is on the grid to the sample.
- **Contrast:** A is busy when its final bar is at or over -20 dBFS RMS and 4.5 onsets/s; then the scratch is minimal, sharp and dry (half the events, short gates, no sends). Type 4 is refused for a busy A.
- **Energy:** B's first bar sets the scratch's speed (mean speed at least Hansen's mean, scaled up with B's onset density over his 5.7 tones/s) and, unless contrast applies, its tone density at least B's.
- **Pocket:** the scratch is 1-2 dB louder (target 1.5) than A at that moment (K-weighted, 400 ms blocks); where A is silent or near silent there, than A's final bar.

| Clip | What happens / listen for | A busy (RMS, onsets/s) | B onsets/s | Scratch tones, density, mean speed | Pocket dB (against) | Gap ms | B beat 1 error ms | Sends | Click ratio at cuts | True peak |
|---|---|---|---|---|---|---|---|---|---|---|
| `flourish_baby_release.mp3` | 1 bar of baby on B's first kick over the outgoing beat (spotlight: the beat ducks 2.5 dB while the fader is open), a delay throw on the last stroke, scratch silent 60 ms before B's beat 1, then B plays. (baby; source: synthetic song B (96 BPM): first kick) | False (-19.9, 3.2) | 2.8 | 16, 6.61/s, 1.1x | 1.5 (A at that moment) | 60.1 | 0 | {'reverb': True, 'throw': True} | 0 | -1.99 |
| `t1_power_in.mp3` | A's outro bar fades 6 dB; B's first kick is baby-scratched on beats 2, 3, 4 (spotlight ducking), stops 60 ms before B's beat 1, then B plays. (rest+baby; source: synthetic song B (96 BPM): first kick) | False (-20.7, 0.4) | 2.8 | 12, 6.68/s, 1.1x | 1.5 (A at that moment) | 60.1 | 0 | {'reverb': True, 'throw': False} | 0 | -2.9 |
| `t1_power_in_busyA.mp3` | The same with A busy (full beat to the end): the contrast rule makes it one sharp, dry cut stroke on each of beats 2, 3, 4, no reverb. (power_in_minimal; source: synthetic song B (96 BPM): first kick) | True (-19.5, 5.2) | 2.8 | 3, 2.26/s, 1.52x | 1.46 (A at that moment) | 513.6 | 0 | {'reverb': False, 'throw': False} | 0 | -1.1 |
| `t2_cut_bridge_96to125.mp3` | DEMO ONLY (parked bridge item). A cuts on beat 4 (4 ms fade, no click); a one-bar transformer ramps 96 to 125 BPM; B enters on its beat 1 at 125. (transform, tempo ramp 96->125; source: synthetic ahh (formant + breath, made in code)) | True (-19.5, 5.2) | 5.73 | 8, 4.06/s, 1.32x | 1.5 (A's final bar (A silent or near silent under the scratch)) | 189.9 | 0.011 | {'reverb': False, 'throw': False} | 0.01 | -2.29 |
| `t3_tape_stop.mp3` | A's whole mix slows to a stop over beats 1-3 (pitch falling), then a spin-up scratch rises on beat 4 and stops 60 ms before B's beat 1. (tape stop 3 beats (curve 1.5) + spin-up to 2.0x; source: synthetic ahh (formant + breath, made in code)) | True (-19.5, 5.2) | 2.8 | 1, 4.37/s, 1.02x | 1.5 (A's final bar (A silent or near silent under the scratch)) | 60.5 | 0 | {'reverb': False, 'throw': False} | 0 | -3.03 |
| `t4_throw_fade.mp3` | Chirps on A's beat 4; the last one is thrown into a 1/4 delay (feedback 45%, 300 Hz-6 kHz) that echoes into B's clean intro; A cuts to black at the bar line. (chirps on beat 4, delay throw on the last chirp; source: synthetic ahh (formant + breath, made in code); echo tail 1.44 bars to -40 dB, 2.19 bars to -60 dB) | False (-20.7, 0.4) | 2.8 | 4, 8.46/s, 1.5x | 1.5 (A at that moment) | 131 | 0 | {'reverb': True, 'throw': True} | 0.01 | -2.9 |
| `t5_backspin_96to125.mp3` | DEMO ONLY for the tempo jump. A plays to beat 4, is thrown back at -4x (pitch jumps up and falls) with the high-pass sweeping 200 Hz to 2.5 kHz; one 16th of dead silence; B slams in at 125 with a synthesized crash. (backspin -4.0x, linear friction, HPF 200->2500 Hz; source: synthetic song A (96 BPM): its own mix; silent 16th: True) | True (-19.5, 5.2) | 5.73 | 1, -/s, 1.99x | 1.5 (A's final bar (A silent or near silent under the scratch)) | 156.3 | 0 | {'reverb': False, 'throw': False} | 0.07 | -1.1 |
| `t5_backspin_96to96.mp3` | The same at equal tempo: B (96) enters on the bar line with the crash. (backspin -4.0x, exponential friction, HPF 200->2500 Hz; source: synthetic song A (96 BPM): its own mix; silent 16th: True) | True (-19.5, 5.2) | 2.8 | 1, -/s, 1.11x | 1.45 (A's final bar (A silent or near silent under the scratch)) | 214 | 0 | {'reverb': False, 'throw': False} | 0.09 | -1.1 |

Notes on the table: 'Gap ms' is from the scratch's last non-silent sample (above -80 dBFS) to B's beat 1; where it is over 60 the scratch's last sound ended earlier anyway (for example a tap that closed before the cut-off). Energy check passes when mean speed >= 0.9 x the required speed and (unless contrast applies) tone density >= B's onsets/s.

## Known weaknesses (honest)

- Only synthetic sources. The 'ahh' is a model of a description, not the real sound; real words and hits are not tested, and Hansen's gesture numbers were measured on one sample only.
- Strokes are smooth textbook curves (cosine, ease-in/out) with optional +-5% speed and 3 ms timing jitter; real hands have uneven speed within a stroke (Hansen & Bresin: 'not straight lines'). No platter noise, needle or slipmat friction model.
- Several numbers are choices with no source: 2 ms fader edge, 30 ms flare click, 50 ms chirp closed time, 20 ms release ramp, 25 ms baby lead, the velocity-to-level law, the busy and energy thresholds, the 1.5 dB pocket target.
- The onset counter (spectral flux, absolute threshold) undercounts quiet hi-hats; the busy and energy decisions lean on it.
- The room and the delay are simple; in the engine the room should match the mix's own space. The delay tail at 45% feedback falls about 7 dB per beat, so it is audible for about 1.5 bars, not the 2-4 bars asked: raise `throw_feedback` to about 0.6 for a longer tail.
- Types 2 and 5 with a tempo jump are demo-only (parked bridge item DJAI-235/237).
- Analysis is not listening: the click ratio, peaks and loudness numbers say nothing about whether it sounds like a DJ. Only your ear decides.
