# How scratching works

Written 5 Nov 2026 so the build (`src/djai/lean/scratch.py`) follows from understanding. `docs/TRANSITION-STUDY.md` section 6 measured what scratches look like from outside; this says what the hands do and why it sounds that way.

No audio, video or set was downloaded for this. Sources are text pages and papers, listed in section 11 by key.

**How to read the evidence labels**

| Label | Means |
|---|---|
| **M** | Measured with sensors or instruments, with who and how many |
| **S** | Manufacturer specification |
| **E** | An engineer's statement, or source code that does it this way |
| **P** | Practitioner teaching: how DJs say it, not a measurement |
| **D** | My own derivation from the above. Nobody published it |
| **SS** | Single source: only one place says it |

Almost every measured number comes from one lab (KTH, Stockholm): 4 DJs at most, one sample ("ahhh"). The authors warn that another sample would change most features [H11]. Nobody independent has repeated it. Practitioner texts agree with each other far more on what the fader does than on rhythm, and the rhythm mostly lives in video lessons I did not fetch.

## 1. What this changes

Six findings that the old emulation (`sounds.scratch`) got wrong or didn't have.

1. **The record moves first, and the fader then makes the note.** On a fader-attacked tone the record starts about 51 ms before the fader opens (M, 3 DJs, over 70 performances, SD 34-37 ms, SS [H11]). The brief for this work quoted it as the fader leading the stroke. The paper says the opposite for those tones, and its authors read it as the record needing speed before the sound is let through. Where the tone is the sample's own attack, both hands move about 51 ms before it. It says nothing about the fader closing around a turn; no such number is published.
2. **So the note is what sits on the beat, not the stroke.** With the hand 51 ms early, the fader or the needle crossing the attack lands on the grid (D). The old code started the sound and the stroke together on the grid.
3. **Most turns are silent.** 70-90 % of direction changes are hidden by the fader in normal play (M, 1 DJ, 30 s, SS [HB04]); the authors suggest a plain audible turn may sound clichéd. A renderer with an open fader sounds like a beginner's baby.
4. **A stroke isn't a sine.** The one published velocity curve has the shape of a hand reaching for a target, with peak speed about 2 times the mean by figure reading, against 1.57 for a sine (M, 1 DJ, 1 cycle, [HB03]). The word "sinusoidal" isn't in any KTH paper.
5. **A record through a cartridge is not a resampler.** The cartridge's voltage follows stylus velocity and the RIAA filter stays fixed at the output, so level and tone both change with speed and the sound vanishes at standstill (section 8). The old code changed pitch only, so it had no fall to silence at a turn.
6. **The sample should come from the song, and the choice matters.** In a listening test with 77 listeners, single-onset samples were preferred and gestures moved onto a different sample rated worse (M, SS [H10]). Foreign CC0 snares were the wrong starting point in a way that is on record.

## 2. The two hands

**Record hand.** It moves the record on a slipmat while the motor turns underneath. The platter barely cares: speed change is 0 % within 1 kg-cm of load (S [T1200]). Moving the record is what changes the sound, because **playback speed is the derivative of position**. Pitch ratio is speed over nominal, and direction reverses the audio. Paper eq. 7 writes it as tone frequency = |record speed| / |nominal speed| x the sample's frequency at that position (Model, [H11]).

Numbers (M, 3 DJs [H11]):

| What | Mean (SD) | Note |
|---|---|---|
| Record speed in the audible part | 170 deg/s (66) | Nominal was 180 deg/s in that session. 78 % of gestures in 116-276. Top about 4x |
| Span of a gesture | 36 deg (23) | Peak near 10 deg, few over 75 deg |
| Direction changes | 4.8/s (1.0) | The thesis summary says 4.3 for the same study |
| Tones | 5.7/s (1.2) | Tone 93 ms (89) long, one every 170 ms (163) |
| Gesture length clusters | 73 and 155 ms | About 1/32 and 1/16 at 90 bpm |
| Return vs forward | Return 11 % faster | 60 % of sounding time is on forward moves |
| Sample use | 88 % of sound in its first half, 22 % in its first 10 deg | Sample 144 deg |

An earlier study (M, 1 DJ, 30 s, less accurate sensors [HB04]) found average strokes near 90 deg, not 36, and 4.5 turns/s. These two disagree, and the thesis puts it down to a change in style (author's opinion). Only 25 % of push-pull pairs returned to the same spot.

**One real conversion.** 33 1/3 rpm is 200 deg/s and 1.8 s per turn (arithmetic), so 1 degree is 5 ms of record at nominal, and 10 degrees is 1-1.5 cm at the needle (authors' figure, implies a 6-9 cm radius).

**Fader hand.** It works as a switch. Silence to full takes about 1 mm on a modern curve and 2-3 mm on the fader KTH measured, of a 45 mm run (M/E [HB04, H11]). Level is rarely shaped deliberately [HB06]. Numbers (M, 3 DJs [H11]): 3.7 on-offs per second, with intervals peaking at 75 and 150 ms. Only 54 % of performance time is sound. 54 % of tone onsets are fader onsets, 28 % direction changes, 19 % the sample's own attack. A direction-change attack takes almost twice as long as a fader attack.

**How they coordinate.**
- Record first, then fader, by the 51 ms above (M, SS). A notation guide says the same without a number: the motion must begin first or it won't be heard (P [SNOT]).
- Chirps: turns fall halfway between two tones (M, excerpts from 3 DJs [H11]).
- Stabs switch on right after the stroke starts, chirps switch off right after it starts (authors' reading [H11]).
- Speed and level correlate at 0.8 (M [H11]); nobody used the channel fader systematically.
- Per DJ, the preparation time differs: A about 50 ms, C 35 % shorter, B 20 % longer (M [H11]). So 51 ms is a mean, not a law.

**Motor and platter.** SL-1200MK2: 1.5 kg-cm starting torque, 0.7 s to 33 1/3 rpm, electronic brake, +/-8 % (S [T1200]). MK7: 1.8 kg-cm, 0.7 s, torque and brake adjustable (S [T1200M7]). RP-8000 MK2: 2.8-4.5 kg-cm, under 0.2 s, brake 0.2-6 s (S [RP8]). A released record settles near motor speed: forward strokes over 75 deg cluster at nominal and pulled ones don't (M [H11]). Wow and flutter is about 0.4 cents, far below what a hand adds (D).

**Slow-down.** Press stop on the beat, or drag by hand. Sources: stop on beat 4 of bar 8 or up to a beat later (P, SS [BON]), or set the brake so it stops within about a beat [XF-B]. Stop button brakes, power switch coasts on low friction [HB03]. No measured decay curve exists; one patent offers linear or exponential as a design choice [PAT]. Constant torque against inertia gives a straight line in speed, so that is what's built (D).

**Spin-back.** Hand on the label, push back while the platter spins beneath. Hand speed sets the pitch. A quick release lasts about half to one bar; start on beat 1 or 3 of the last bar to land on a phrase boundary, lower the low EQ first (P, SS [BON]). Often muted, or kept as an effect [WBS]. No measured curve; torque doesn't set it because the hand does.

## 3. The sample

**Why the classics work.** "Ahh" and "fresh" from Change the Beat are the best known [WS]. "Ahhh" measured: 0.7 s, 144 deg, noise in a band about 1 kHz wide around 1 kHz, no distinct pitch, falling about 330 cents (M [H11]). No practitioner source I could read states why it works. My reading is that a defined start and a noisy sustained body give the fader something to cut anywhere, and with no fixed pitch nothing clashes when pitch sweeps through 21 semitones a tone (D).

**Length: sources disagree.** Short and sharp so errors show [VI, VDJ], against a long noisy body that gives material to work with [DJTT11] and short low sounds being hard to stretch for fader work [HB06]. I take both: strong attack, and enough body for the stroke to read. Measured stroke travel says how much: a mean stroke is 36 deg (180 ms of record), a chirp 20 deg (100 ms).

**Drums.** Kick and snare can be scratched rhythmically, even placed on one record [SH]. A snare is unfit for pitch play, and a shouted vocal suits it [HB06, SS]. Drums and multi-syllable words raise the risk of a position error [HB04]. So a hit gets techniques where the attack is the point (stab, chirp, forward), and a word gets the rest.

**Attack control.** A slow push is soft, a fast push hard, and starting before the sample is harder than starting inside it [HB06]. Practitioners say cue at the very start of the sound and reset every repeat [VI, VDJ]; on vinyl, stickers or label print guide the hand [H11]. "Start just before the attack" has only that indirect support, though the 51 ms lead on sample onsets is the same thing measured.

**Choosing one from a song.** Individual words, or the start of a memorable line; a cue on beat 1 of the vocal, then on key words [XF-A]. A vocal with the beat under it doesn't scratch the same, so use the acapella (forum search excerpt only). Tracks with a vocal or sparse section [DJTT-F]. Measured preference: single onset over multi-onset [H10].

What the chooser does with this: one onset, a loud attack that stands out from what precedes it, a body in the range the strokes read, centred where pitch sweeps stay audible and inside the cartridge at top speed, from a stem whose `ears/stemcheck` numbers say nothing else is in it. A scratch isolates the slice and pitches it up to 4x, so nothing masks a leak. That is the same reasoning stemcheck gives for a solo drum intro.

## 4. The techniques, both hands

P unless marked. Cycle is what repeats. "Open home" means the fader rests open and each click is a brief close; "closed home" means it rests closed and each click is a brief open. For open-home techniques, sound count = clicks + audible turns, and the sources' counts all fit that (D).

| Technique | Record hand | Fader hand | Sounds per cycle | Agreement |
|---|---|---|---|---|
| **Baby** | Back and forth, equal time and length | Open throughout | 2 | WS, TTM1, SH, VI agree. HER disagrees (says the fader moves). Equal length is VI only |
| **Forward** | Push or release forward, pull back | Open going forward, closed on return | 1 | WS, TTM1, VI, DCO1 agree. If released, called a drop |
| **Backward** | Forward then back | Closed going forward, open on return | 1 | WS, DCO1 agree |
| **Drag** | Slow push or pull, lower pitch | None [WS]; or closed then opening [SH] | 1-2 | Fader use disagrees. HB04 lists drags with stabs as forceful chops, against everyone else |
| **Tear** | One stroke split with a brief stop | Open or unused | 3 (one forward, two back [WT]); or 4 (2+2 [KX24]) | Numbered "1-, 2-, 3-part" names found nowhere in writing |
| **Chirp** | Forward then back to the start of the sound, short | Open at start, closes just after the sound starts or near stroke end, reopens on return | 2 | WS, VI, SH. HER starts closed. M: about 20 deg of the 144 deg sample, turn hidden, tones near-equal [H11] |
| **Stab** | Fast push, quick pull back | Closed, opens, snaps shut before the reverse sound | 1 | SH, TTM1, WT, H11. Elephorm centres it on the backward stroke. WS has no entry |
| **Transformer** | Back and forth, slow relative to the fader | Closed home, tapped open and shut; off at the turn | 2 clicks each way [SH, SS]; "several" [TTM2] | WS, TTM2, SH. HER says the record moves fast |
| **Flare, 1-click** | Push and pull | Open home, one close mid-stroke each way | 4 (2 clicks + 2 turns) | TTMA. DCO2 calls this single-click orbit; its plain flare gives 3 sounds |
| **Flare, 2-click / orbit** | Push and pull | Two closes each way | 6 (4 clicks + 2 turns) | DJTT, DCO2, SH agree. WS also uses orbit for any scratch repeated both ways |
| **Crab** | Baby-style, or nearly any [SOS] | Thumb sprung, fingers tap pinky to index | 4 clicks each go [TTMA]; 2-4 fingers [WC, WT] | Mechanism agrees, finger count varies |
| **Twiddle** | Follows the flare it's used in | Crab with index and middle only, 2 clicks | 2 clicks | WS, SOS. Written record-hand spec not found |
| **Tones / tone play** | Speed sets pitch; or a tone record with marks and needle placement [DJTT07, SS] | Sets the rhythm | Per note | Digital version uses cue point plus key shift [DJTT16] |
| **Beatjuggling** | Two copies. Hold to silence, release on time, backspin and re-cue while the other plays | Switches decks with nothing left over; flips at the offset | Offset about 1/8 for delay [TTM3]; beat, bar or phrase [MGD] | TTM3, MGD, SH |

Shapes seen in sensor data (figure readings by eye, 1 DJ, single examples [HB03]): baby 0 to 67 deg at 135 ms and back at 260 ms; tear 67 deg at 135 ms, plateau near 44 deg from 195 to 235 ms, then down to 8 deg at 310 ms; chirp two cycles in 350 ms, 27 deg peaks; scribble six cycles in 620 ms, 20 deg (about 20 turns/s, sound on [HB04]).

**Not built, and what each would need:**
- **Tones** need a long stable-pitch sample and a chooser that finds one; a hit or word onset isn't it. Pitch follows speed already, so the renderer would do it.
- **Beatjuggling** needs two copies of a loop, re-cueing over bars and a fader flipping between decks. That is an arrangement of the song, closer to `djedit` than to an effect on a join.
- **Scribble, hydroplane, 3-click flare**: not asked for, and written stroke detail is missing for the last.

## 5. Rhythm

No written source I could read gives a taught beat count for any one technique, so what follows is general.

- **Grid.** TTM writes on a 4/4 staff: time across at one unit per 16th, record position up, marks for fader closed [TTM1, LCM]. It carries exactly what a renderer needs, though its straight lines don't carry real velocity (D).
- **Subdivisions.** Record intervals are dominated by eighths at 90 bpm; fader intervals peak at 1/32, 1/16 and 1/8 (M [H11]). Baby practice runs quarters then eighths [VDJ]. An eighth is forward and back per beat, a sixteenth is four moves per beat (manual, SS [YAM]).
- **Triplets** add groove against a robotic lock to the four beats, but the stroke mapping is in video only [XF-T]. A 6-sound figure played as triplets is documented as the Prizm combo [SOS].
- **Placement.** In one DJ's 12 bars, 7 of 9 forwards landed on beat 4, most with a pickup into the next bar, and bars almost always started with a push (M, 1 DJ [HB04]). A long released forward is a typical way to end a phrase (M [H11]). "On the snare" as a taught rule: not found.
- **Phrases.** Rockit's pattern returns in the first bar of every four [TTM1]; DMC World eliminations use 16 bars twice, and the World final runs question and answer over 4 rounds [DMC-S]. Call and response has no written method I could find.
- **How long at a join.** One or two beats can be enough (P, SS [DS]). Spin-back half to one bar [BON]. Our own study of routines: passages 0.4-2.7 s (p10-p90), median 1.2 s [TS].

## 6. A scratch at a transition, and against the backing

**Where it goes (P, SS [DS]):** before the next track enters, in a drum break, before a vocal hook or a beat switch. A forward to tease a hook, a stab before a drop, an echo for an exit. Also cutting a vocal into a drop or over an intro [VDJ], an acapella over one track while the track beneath is swapped [DDJT].

**How often.** Overuse is called the biggest mistake: every transition, the same effect repeated [DS]. Our study measured 1.72 passages per minute in 3Style routines, 0.28 in long play, 0.03 in quick mix [TS]. Competition scoring backs the idea that skill alone isn't the goal: 3Style weights originality 40, skills 25, selection 20, crowd 15 (undated secondary source [MIA]); DMC lists skill, creativity, musicality and stage presence without weights [DMC-R]. IDA material reachable is from 2013.

**What's underneath.** Avoid busy choruses and important lyrics [DS]. Beyond that the written evidence is thin:

- Scratch level in dB against the backing: **no source**.
- EQ on the scratch itself: **no source**. Low EQ fully off on an acapella deck is the nearest [XF-TR], and it isn't about scratches.
- Removing the other track's vocal under a scratch: **only general advice** and stem transitions that aren't scratches.

So the rule proposal in the code flags these as proposals, and asks the owner.

## 7. What sounds amateur

- **Late or random timing** spoils the whole transition [DS]. Practising too fast hides it [VI].
- **A slow fader curve** smears the cuts; a sharp one is required [VI, MGS, XF-S].
- **A poor sound** [DDJT5, DJC]. **A long melodic sample** hides errors [VDJ].
- **Too much**: every transition, the same trick, over vocals, judged solo [DS].
- **Hearing every turn** may sound clichéd, and baby alone old-fashioned, say the KTH authors (opinion on M data [HB04]).
- **A late cue** makes motion feel disconnected from audio [VDJ].

## 8. Why digital emulations sound wrong, and what a real chain does

**Velocity and RIAA.** A magnetic cartridge's voltage is proportional to stylus velocity (E [ETI]). Replay equalisation has time constants 75, 318 and 3180 us [RIAA] and stays fixed in output frequency. So a component at frequency f played at speed s comes out at s x f with gain s x R(s f) / R(f), where R is the replay curve (D, not listened to). At 1 kHz that gives -5.0 dB at 0.3x and +4.3 dB at 2.5x.

Mixxx's source records real-vinyl measurements of -Inf at 0x, -6 dB at 0.3x, 0 at 1x and +3.5 dB at 2.5x (M, method and record unstated, SS [MPG]). One comparison, but it agrees closely, and it's the only one there is. It also says the needle starts losing contact around 5x (SS). Mixxx uses a fitted scalar gain, xwax a straight |speed| x 7/8 capped at 1 [XW]. A scalar loses the tone change: the model says level follows speed on the 500-2122 Hz shelf and stays nearly flat where both frequencies sit on a slope (D).

There is a simpler way to get this exactly than a time-varying filter, and it's the actual physics (D): pre-emphasise the source once, which is what got cut into the groove; read the groove at position p(t); multiply by speed; run the result through the fixed replay filter. At constant 1x the two filters cancel. At 0x the output is zero by construction, with no special case at a turn.

**Interpolation.** Mixxx scratches with linear interpolation and no filter; xwax with 4-point cubic and no filter [MBS, XW]. With no filter, source content above fs / (2|s|) folds back: 8.8 kHz at 2.5x, 5.5 kHz at 4x at 44.1 kHz (D). A real chain can't alias, being continuous. Proper method: a windowed-sinc kernel whose cutoff scales by 1 / max(1, |s|) (E [JOS]). Mixxx's 2025 work measured best sinc at 448 us per buffer, far inside realtime [MGS25]; offline there is no argument for less. Polynomial kernels on non-oversampled audio are declared out of scope by their own analysis [NIE]. Serato says its 2007 resampler reduces distortion at extreme speeds, with no numbers (vendor claim [DJW]). Traktor and rekordbox disclose nothing.

**Latency and control.** Offline rendering has no latency. For realtime, Serato suggests starting at 5 ms (search excerpt), and 21 ms was called too high for scratching [MB17]. Keylock is off during scratching where it could be checked [MB74, NS7]. DVS smoothing may lag fast turns (D, from xwax's filter constants). Render from lossless where possible; the MP3 question has only forum opinion behind it.

**Fader click.** A gain jump is a broadband impulse (E [MB15]); this is the audible part. Others exist in the room (knob against cushion) and on old faders (travel noise), not in the signal (D). Ramp length evidence: 21.3 ms too soft for scratching, 5.3 ms much better but still softer than Traktor, 3 ms proposed [MB17], 1 ms accepted as a declick [MB88]. **No published open or close time in ms exists for any fader.** Curve: one Vestax reading goes from about -105 dB to -45 dB in 1 mm and on to -36 dB by 4 mm (figure reading, one fader [HB03]), so most of the rise is in the first quarter of the travel.

**Needle and vinyl character.** Scratch needles are spherical, up to 3 g, and an M44-7 is rated 20 Hz-17 kHz (S [H02]). One wear test (1 person, 1 record, 15 min dragging) found a noise band at 2-6 kHz, over 20 dB stronger by the end, narrowing near 5 kHz (M, SS [HB03]). A few minutes on one spot is called devastating [H02]. But no measurement exists of DJ vinyl's noise floor, of needle drop or of whether a real scratch carries audible groove noise. Skipproof wrote noise into its sample table so that defects repeat at one spot, which is the right structure (Model [HB03]).

**Verdict: the build has no needle or vinyl noise.** The brief allowed it only if the study supports it, and the study supports the shape but gives no level. What it does support, and the build has, is the velocity and RIAA chain and the 20 Hz-17 kHz cartridge band.

## 9. From this to the code

| In `scratch.py` | Value | From | Status |
|---|---|---|---|
| `LEAD_S` | 51 ms | H11 | M, SS. Mean with SD 34-37, not a constant of nature |
| Stroke velocity | Minimum jerk, peak 1.875 x mean | HB03 "target-approaching" shape, FH85 model of point-to-point reaches | Chosen shape. Peak/mean about 2 by reading |
| `MEAN_SPEED` | 0.94 x nominal | H11: 170 / 180 | M, SS |
| `RETURN_RATIO` | 1.11 | H11 | M, SS. Only on silent turns; an audible turn stays on the grid |
| `MAX_SPEED` | 5 x nominal | MPG, H11 says about 4 | E, SS |
| Stroke unit | 1/16 | H11 clusters 73 and 155 ms, and TTM | M + P |
| Chirp, stab, forward, backward, transformer: `silent_turns` | Fader shut before each turn | HB04 70-90 %, TTM2, H11 | M + P |
| `TURN_GUARD_S` | 5 ms + ramp | H11's rough estimate of the silence at a turn | Author's estimate |
| `FADER_RAMP_S` | 2 ms | MB17, MB88 bracket 1-3 ms | E. Ear decides |
| Fader curve | 1 - (1 - u)^1.5 | Mixxx's curve family, shaped by HB03's one reading | Rough |
| Chain | Pre-emphasis, read, x speed, replay, 20 Hz-17 kHz | ETI, RIAA, H02 | D, one check against MPG |
| Kernel | 32 zero crossings, Kaiser, cutoff scaled by 1 / max(1, \|s\|) | JOS | E |
| `DRAG_SPEED` | 0.5x | Under H11's 116 deg/s band, an octave down | **Chosen**, no source for a number |
| `STAB_SPEED` | 2.1x, peak about 3.9x | H11's top speed about 4x | **Chosen** to sit at that top |
| Click gaps | 1/4 step, crab 1/8 | None | **Chosen**, no measured close time |
| Motor rise | `LEAD_S` | None published; H11's lead is the nearest time | **Chosen** |
| Brake, spin-back | Straight-line fall | Constant torque (D), PAT | No measured curve |
| `ATTACK_MIN_DB` | 20 dB | "Strong attack" has no number | **Chosen**. Ear decides |
| `CENTROID_MIN_HZ` | 500 Hz | HB06, low sounds hard to stretch; RIAA shelf starts there | Chosen, SS |
| `CENTROID_MAX_HZ` | 4250 Hz | 17 kHz cartridge band over H11's top speed of 4x: a hi-hat would leave the band | D |
| `LEVEL_MIN_DB` | -12 dB under the stem's loud moments | A quiet onset has a worse ratio to any leak | **Chosen** |
| Sample length | 0.1-0.8 s | H11: chirp span and longest tones | M, SS |
| Stem gate | `stemcheck.THRESHOLDS` warn levels | The project's stembench calibration | Same reasoning as a solo drum intro |
| Limit on a set | 0.28 passages per minute | TS long play | M, on our corpus. No listener |

Every "chosen" row is a place the owner's ear can overrule. Nothing above was set by looking at `scratch_events`.

**The stem gate on real songs.** Five songs measured with `ears/stemcheck`: one passes for both vocal and drums, one for vocal only, three for neither (usually `melody_in_vocals_db` over -30 and `melody_in_drums_db` over -38). So refusal will be common, which is the point of it, and it keeps scratches rare on its own.

**The check, after the fact.** `scratch_events` on solo renders of a one-bar phrase, song 09 at 95 bpm and song 01 at 85 bpm, against the routines' range in the study (3.8-10.9 strokes per second, 200-350 semitones per second, 0.4-2.7 s). Nothing was changed after reading this table.

| Technique | Strokes/s (09, 01) | Semitones/s (09, 01) | Reads as |
|---|---|---|---|
| Backward | 7.1, 3.8 | 175, 150 | In on rate, just under on sweep |
| Transformer | 8.5, 7.2 | 200, 300 | In |
| Flare, 1-click | 10.2, 11.0 | 250, 200 | In, rate at the top edge |
| Orbit | 9.2, 8.2 | 300, 175 | In, sweep low on one |
| Crab | 10.4, 7.3 | 200, 150 | In, sweep low on one |
| Drag | 9.5, 7.1 | 150, 350 | In on rate; slow by definition |
| Baby | 13.1, 11.8 | 250, 200 | **Over on rate** |
| Twiddle | 13.1, 12.2 | 200, 200 | **Over on rate** |
| Tear | 11.4, 12.3 | 412, 250 | **Over on rate**, sweep over on one |
| Chirp | none on a hit; 12.0 on a word | -, 200 | **Not read on a hit, over on a word** |
| Stab | 3 strokes, no passage; 4.0 on a word | -, 238 | **Not read on a hit** |
| Forward | none | - | **Not read** |
| Slow-down, spin-back | no passage | - | A passage needs 4 strokes, so that is expected. Its separate brake reading found none either, on either song, and I did not chase why |

Passage lengths are 1.4-2.0 s, which only reflects a phrase being one bar at these tempos.

What I make of the rows outside the range, without having changed anything for them:

- **Baby is 6.3 real strokes per second at 95 bpm by construction** (12 strokes in 1.9 s). The detector reports about double, because with the fader open it sees each stroke's speed-up and slow-down as separate sweeps. Real routines hide 70-90 % of turns, so they give it less to double. That could mean the detector over-reads open-fader work, or that an open-fader baby at 16ths is busier than the routines measured. The ear decides.
- **A released forward holds 1x**, so it has no sweep to read. That is the measured behaviour, not a fault.
- **A hit's body is short** (0.28 s here) and a chirp or stab hears only a fragment of it, so too few frames carry a coherent sweep. The study already says this detector misses over half.
- **Fader depth isn't comparable**: 70-88 dB on these renders against 7-25 dB in the study, because a solo render has true silence behind the fader and a recorded set doesn't.

Reading the table as a pass would overstate it. It says the strokes are in the right region where the detector can see them. It can't say they sound right.

**Not verified.** Nobody has listened to any of this, including me. The tests use synthetic sources and show the curves and the chain do what this document says.

## 10. Gaps, and what only the owner can settle

**Gaps: things I couldn't source and didn't invent**

- Open and close time of a real fader in ms, or finger speed through the cut.
- Signed time of the fader's close against the turn. Only the 51 ms onset figure exists.
- Stroke length per technique, except chirp (M) and single examples (HB03).
- Taught beat count per technique; 2-bar phrasing; "on the snare"; call and response as a method.
- Numbered tear forms by name.
- Spin-back and brake decay curves; slipmat friction; platter inertia from a manufacturer.
- Scratch level in dB against a backing, and EQ on the scratch.
- DJ-vinyl noise floor, needle-drop sound, and whether a real scratch carries audible groove noise.
- How much hand variation is real on the grid. Only 25 % of pairs return to the same spot (1 DJ), but no jitter figure exists, so every cycle in the build returns exactly. It may sound mechanical; this is a known ceiling.
- Unreachable: Skratchlopedia, Skratch University, DJ Angelo, DJ Puzzle, Ellaskins written lessons, School of Scratch paid lessons, official Red Bull text, official IDA rules; Hansen's TMH-QPSR 2001 paper and the Skipproof CMJ paper.

**Questions for the owner** (the build doesn't wait on any of them)

1. Which is right for the fader on a clean forward or chirp: does it open as the needle crosses the attack, or does the attack come from the fader cutting in on a moving record? The paper's 51 ms fits both. The build uses the needle for the first tone and the fader for later ones.
2. Where does a scratch sit in a join for you: over the outgoing song's last bar, or over the incoming drums? The rule proposes the last bar before the one, because DJAI-058 needs it to end there.
3. How loud against the backing, roughly? Level with the snare, under it, over it? No source gives a number.
4. Do you cut the low end of the scratch? How far? Do you pull the outgoing vocal out from under it?
5. A word from the song coming in, to tease it, or from the song going out? The rule prefers the song coming in, on one source.
6. Kick: worth scratching from a song's stem? A paper says low sounds are hard to stretch, so the chooser refuses them. You said kicks work on a record, so this refusal might be wrong.
7. Does a 1-click flare have clicks mid-stroke, as TTM says, or at the turn? Sources disagree on naming. The count in the code is TTM's.
8. Tear: what do you count as a 1-, 2- and 3-part tear? No written source has these names.
9. Does exact repetition of each cycle sound dead to you? If so, how much drift does a real hand have?
10. Is there a needle sound you'd miss? It isn't in the build, for lack of any number to set it by.

## 11. Sources

**Measurement and research**

- [H02] Hansen 2002, The basics of scratching, J. New Music Research: https://www.speech.kth.se/~hansen/files/thesis/Hansen02_JNMR.pdf
- [HB04] Hansen and Bresin 2004, Analysis of a genuine scratch performance: https://www.speech.kth.se/~hansen/files/thesis/HansenBresin03_GW.pdf
- [HB03] Hansen and Bresin 2003, Complex gestural audio control, ch. 11 of The Sounding Object: https://sob.lim.di.unimi.it/SObBook/SObBook_JUL03.pdf
- [HB06] Hansen and Bresin 2006, Mapping strategies in DJ scratching, NIME: https://www.speech.kth.se/~hansen/files/thesis/HansenBresin06_NIME.pdf
- [H11] Hansen, Fabiani and Bresin 2011, Analysis of the acoustics and playing strategies of turntable scratching, Acta Acustica 97(2), author copy: https://www.speech.kth.se/~hansen/files/thesis/HansenEtAl09_AAA.pdf
- [H10] Hansen 2010, The acoustics and performance of DJ scratching, thesis: https://www.speech.kth.se/~hansen/files/thesis/KjetilFalkenbergHansen_2010_phdthesis.pdf
- [KX24] KTH clover tear example: https://www.speech.kth.se/~hansen/thesis/examples.php?ex=24
- [SNOT] S-notation guide: https://www.speech.kth.se/~hansen/thesis/files/S-Notation-Explanation-part1%20_english_.pdf
- [FH85] Flash and Hogan 1985, The coordination of arm movements, J. Neuroscience (abstract and citations read): https://pmc.ncbi.nlm.nih.gov/articles/PMC6565116
- [TS] Our own `docs/TRANSITION-STUDY.md` section 6.

**Teaching, notation, rules**

- [WS] https://en.wikipedia.org/wiki/Scratching · [WT] https://en.wikipedia.org/wiki/Turntablism · [WC] https://en.wikipedia.org/wiki/Crab_(scratch) · [WBS] https://en.wikipedia.org/wiki/Back_spinning
- [TTM1] https://www.ttm-dj.com/ttm-01-01-basics/ · [TTM2] https://www.ttm-dj.com/ttm-01-02-scratches/ · [TTM3] https://www.ttm-dj.com/ttm-chp-2-backspin/ · [TTMA] https://www.ttm-dj.com/?p=265
- [LCM] TTM guide, London College of Music Exams: https://lcme.uwl.ac.uk/media/tmpfvcmu/ttm-guide-may-2021.pdf
- [SH] DJ Shortcut, WIRED text transcript: https://rosetta.to/u/wired/15-levels-of-turntable-scratching-easy-to-complex-wired
- [VI] https://violetrecording.com/how-to-scratch-for-beginners/ · [VDJ] https://virtualdj.com/articles/how-to-scratch-with-dj-software · [DS] https://dj.studio/blog/dj-scratching-for-beginners
- [DCO1] https://djcoursesonline.com/dj-blog/free-dj-lesson-introduction-scratching · [DCO2] https://djcoursesonline.com/dj-blog/free-dj-lesson-open-fader-scratches
- [DJTT] https://djtechtools.com/2015/01/22/take-your-scratch-technique-into-orbit · [DJTT07] https://djtechtools.com/2007/07/15/21/ · [DJTT11] https://djtechtools.com/2011/02/27/the-cue-point-scratch-a-new-concept-in-digital-djing/ · [DJTT16] https://djtechtools.com/2016/06/19/new-turntablism-trick-midi-mapped-tone-play-cue-points/ · [DJTT-F] https://forum.djtechtools.com/t/scratching/4739
- [SOS] https://schoolofscratch.com/classroom/course-4-scratch-techniques/ · [HER] https://hercules.com/en/so-you-want-to-learn-how-to-scratch · Elephorm: https://www.elephorm.com/formation/apprendre-le-scratch-les-fondamentaux-du-djing/maitriser-la-technique-de-scratch-stab
- [BON] https://www.bonedo.de/artikel/spinbacks-und-brake-effekte-im-dj-mix-richtig-einsetzen · [XF-B] https://wearecrossfader.co.uk/blog/vinyl-brake-tricks-did-you-know/ · [XF-T] https://wearecrossfader.co.uk/blog/triplets-timing-scratch-tutorial/ · [XF-A] https://wearecrossfader.co.uk/blog/scratching-with-acapellas/ · [XF-S] https://wearecrossfader.co.uk/blog/scratching-for-beginners/ · [XF-TR] https://wearecrossfader.co.uk/blog/12-high-energy-dj-transitions/
- [MGD] https://www.mixgraph.io/glossary/doubles · [MGS] https://www.mixgraph.io/glossary/scratch · [YAM] https://www.manualsdir.com/manuals/228209/yamaha-djx-iib.html?page=28
- [DDJT] https://www.digitaldjtips.com/2020/10/how-to-dj-with-acapellas · [DDJT5] https://www.digitaldjtips.com/5-errors-you-are-making-in-your-scratching/ · [DJC] https://djcity.com.au/blog/why-youre-scratching-wrong-and-how-to-fix-it/
- [DMC-R] https://www.dmcdjchamps.com/rules · [DMC-S] https://www.dmcdjchamps.com/scratch · [MIA] https://musicinafrica.net/node/79720

**Hardware and engineering**

- [T1200] SL-1200MK2 service manual: https://steampoweredradio.com/pdf/technics/manuals/Technics%20SL-1200MK2%20Service%20Manual.pdf
- [T1200M7] SL-1200MK7 specification: https://help.na.panasonic.com/wp-content/uploads/2024/11/SL1200MK7_Specifications_US_1.pdf
- [RP8] https://www.reloop.com/reloop-rp-8000-mk2
- [ETI] Phono pickup amplifier design, 1982: https://gammaelectronics.xyz/eti_mag_1982-01_pickup.html · [RIAA] https://en.wikipedia.org/wiki/RIAA_equalization
- [JOS] J.O. Smith, bandlimited interpolation: https://ccrma.stanford.edu/~jos/resample/Implementation.html · [NIE] Niemitalo 2001: https://yehar.com/blog/wp-content/uploads/2009/08/deip.pdf
- [MPG] Mixxx enginepregain.cpp: https://raw.githubusercontent.com/mixxxdj/mixxx/main/src/engine/enginepregain.cpp · [MBS] Mixxx enginebufferscalelinear.cpp: https://raw.githubusercontent.com/mixxxdj/mixxx/main/src/engine/bufferscalers/enginebufferscalelinear.cpp · [MGS25] https://mixxx.org/news/2025-08-04-gsoc-2025-report-armaan-chowfin/
- [MB15] https://bugs.launchpad.net/mixxx/+bug/1576522 · [MB17] https://bugs.launchpad.net/bugs/1703475 · [MB88] https://bugs.launchpad.net/bugs/884567 · [MB74] https://bugs.launchpad.net/mixxx/+bug/749396
- [XW] xwax player.c: https://raw.githubusercontent.com/xwax/xwax/master/player.c · [NS7] https://www.manualslib.com/manual/1789661/Numark-Ns7.html?page=31 · [DJW] https://djworx.com/?p=49603
- [PAT] US 8636199, linear or exponential return to speed: https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/8636199
