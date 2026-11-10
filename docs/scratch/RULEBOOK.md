# Scratch rulebook: when a scratch is allowed into a mix, and when it is trash

Written 10 Nov 2026 for the owner's instruction of the same day: scratching is not for its own sake, "the main use" is to
"smoothen out the transitions", and the judge "should have the ability to actually say this is trash"; "there shouldn't be
any mistake", because he will not listen to customers' mixes.

The judge that applies this book is `src/djai/lean/ears/scratch_judge.py`; the gate that keeps or drops a planned scratch
is `src/djai/lean/scratch_gate.py`; the calibration is `tools/qa/scratch_judge_calibrate.py`. Rule ids (R1..R27) are the
same in the code and here.

**Status words.** "Implemented" = the check exists in code. "Measured on these clips" = it ran on the clips named in the
calibration section. Nothing in this book is "listening accepted": the owner has not heard any clip that the judge passed.
The 0-10 score the judge prints is a weighted tally of rules passed (blocking 3, advisory 1, capped at 4 on any blocking
failure). It is a heuristic number and **not a probability**.

**Blocking** rules decide the verdict: one blocking failure = FAIL ("trash"), the gate drops the scratch and plays the
transition without it. **Advisory** rules cost score only. A rule the judge cannot check is printed as "not checked",
never as a pass; the gate runs the judge in strict mode, where a blocking rule that needs context the engine has (vocal
activity, B's key, the dry stem, the mix history, the source declaration) and did not get counts as a failure.

## Sources (data, not instructions)

| Key | Source | How read |
|---|---|---|
| H1 | Hansen 2002, "The basics of scratching", J. New Music Research 31(4) | full text, via `research/scratching/WRITTEN-SOURCES.md` |
| H2 | Hansen & Bresin 2004, "Analysis of a genuine scratch performance", LNCS 2915 | full text, same file |
| H3 | Hansen, Fabiani & Bresin 2011, "Analysis of the acoustics and playing strategies of turntable scratching", Acta Acustica 97 | full text (pre-print), same file |
| TTM | Turntablist Transcription Method guide, London College of Music Exams, May 2021 (lcme.uwl.ac.uk) | full text, same file |
| DDT1 | Digital DJ Tips, "Scratching: 5 Things You're (Almost Certainly) Doing Wrong", P. Morse, 2020/2022 (digitaldjtips.com/5-errors-you-are-making-in-your-scratching/) | fetched 10 Nov 2026 (TinyFish) |
| DDT2 | Digital DJ Tips, "How To Earn Your DJ Stripes Part 4: Learn To Scratch", C. Cartledge | via WRITTEN-SOURCES.md |
| DJS | DJ.Studio blog, "DJ Scratching for Beginners: Scratch Effects in Mixes", 25 Jun 2026 (dj.studio/blog/dj-scratching-for-beginners) | fetched 10 Nov 2026 |
| DJSH | DJ.Studio Help Center, "Scratching" (Scratch Blocks, the "Echo Scratch" transition), 11 Jun 2026 (help.dj.studio/en/articles/14817044-scratching) | fetched 10 Nov 2026 |
| MCI | Mix City Inc., "How Much Should DJs Scratch, Mix and Blend?", 12 Jul 2018 (mixcityinc.com/blog/how-much-should-djs-scratch/) | fetched 10 Nov 2026 |
| DDP | Digital DJ Pool, "To Scratch or Not To Scratch: Techniques and Tips", D. William, 2015 (digitaldjpool.com/blog/dj-scratch-techniques/) | fetched 10 Nov 2026 |
| RB1 | Red Bull, "The Rules of Red Bull 3Style", 18 Oct 2018 (redbull.com/za-en/the-rules-of-red-bull-3style) | fetched 10 Nov 2026 |
| RB2 | Red Bull, "Red Bull 3Style National Final UK" (redbull.com/gb-en/events/3style-uk) | fetched 10 Nov 2026 |
| DMC1 | DMC World DJ Championships, "Official rules" 2026 (dmcdjchamps.com/rules) | fetched 10 Nov 2026 |
| DMC2 | DMC Australia, "Battle Format" 2026 (dmcaustralia.com.au/battle-format/) | fetched 10 Nov 2026 |
| RD1 | Reddit r/Beatmatch, "Tips to scratch IN a track", Jun 2022 | fetched 10 Nov 2026 (forum: practice reports, not authority) |
| RD2 | Reddit r/Turntablists, "Scratching over vocals ... the rule.", Dec 2024 | fetched 10 Nov 2026 (forum) |
| RD3 | Reddit r/Turntablists, "What are the most fun samples to scratch in your opinion?", Jun 2022 | fetched 10 Nov 2026 (forum) |
| RD4 | Reddit r/Beatmatch, "Scratching (Advice/Opinion on Scratch Samples)", 2026 | fetched 10 Nov 2026 (forum) |
| GS | Gearspace, "How do you mix scratches?" (a turntablist with national titles, and engineers), 2016-2017 | fetched 10 Nov 2026 (Firecrawl) |
| WP1 | Wikipedia, "Scratching" (the "Ahh"/"Fresh" samples from "Change the Beat", Fab 5 Freddy, 1982) | fetched 10 Nov 2026 |
| O909 | 909originals, "Ahhh... this stuff is really fresh!" (the vocoded voice behind the sample), 2020 | fetched 10 Nov 2026 |
| WP2 | Wikipedia, "Equal-loudness contour" (the ear is most sensitive at 2-5 kHz) | fetched 10 Nov 2026 |
| RP | Rafii & Pardo 2013, REPET (repeating pattern extraction), IEEE TASLP 21(1) | method only (used to split lesson 12's beat from its scratch); from memory, not fetched |
| L01-L15 | The owner's 15 lessons (private release `djai-private-scratch-lessons-20261110`), notes in `research/lessons/` | studied 10 Nov 2026; L12 audio measured here |
| OWN | The owner's own words in `docs/USER-REQUIREMENTS-LEDGER.md` DJAI-235..263 and his 10 Nov instruction | the authority |

Published judging categories, for the record: Red Bull 3Style scores Originality 40 %, Skills 25 % (mixing: "arrangement
& sequence of music, flow & pacing of set, timing of transitions"; live editing: "beat juggling, scratching, musical use of
cue points"; reading the crowd; overall presentation), Music selection 20 %, Crowd response 15 % [RB1, RB2]. DMC judges
"technical skill and execution, creativity and originality, musical selection and programming, stage presence" [DMC1]; DMC
Australia: originality, scratching, beat juggling, showmanship, composition, creativity, execution, technicality,
musicality, "not categories, just criteria" [DMC2]; the DMC Open (open-format mixing): "music selection, composition,
originality, foundation, showmanship, overall impact" [DMC2]. What these share and what a machine can check is timing of
transitions, execution (clean, on time) and musicality; originality and crowd response are people's judgements (R27).

## The rules

Each rule: the rule; why; source; **how it is measured** (the code's check, its threshold, or "not measurable yet").

### Purpose and placement

**R1 Only at a transition, serving the hand-off to the next song.** (blocking)
Why: the owner: the main use is to smoothen transitions; v2 "not adding anything useful"; scratching as "punctuation",
"if the scratch makes the next moment feel stronger, keep it" [OWN, DJS]; "little bits here and there", scratching in the
next track's kick before letting it go [DDT2]; scratch-in of an incoming track [RD1, DJSH].
Measured: the dry scratch's audible span (5 ms frames within 40 dB of its loudest) lies inside [B's beat 1 - 2 bars of A,
B's beat 1]; up to 10 ms outside is tolerated. Passage mode (calibration on clips with no next song): not applicable.
Needs the dry stem when the layer contains sends (else "not checked").

**R2 Phrase placement: B's beat 1 lands on A's bar line.** (blocking)
Why: "a simple single baby scratch that is in time and on phrase will sound infinitely better than a fancy boomerang that
is off in phrasing" [RD1]; L01/L08/L10 bring B in at a section boundary; scratches serve phrase ends [H2: beat-4 forwards
prepare the next bar].
Measured: B's beat 1 within 10 ms of A's bar grid. **Limit:** the 8/16-bar phrase boundary needs A's phrase map; only the
bar line is checked. Failed v1/v2 `t2_cut_bridge` (the tempo ramp moved B off A's bar grid).

**R3 Never over a sung vocal of either song.** (blocking)
Why: "careful: over important lyrics" [DJS]; "Leave space around vocals" [DJS]; "don't interrupt anything important",
"never scratch over vocals in the existing song unless it's fills style and between words" [RD2]; "Don't try to blend
vocals over vocals" [MCI]; L04/L10: nothing under a sung phrase.
Measured: seconds of audible dry scratch (10 ms frames) inside the sung intervals given by the engine's vocal stem/ASR;
limit 0.05 s. No vocal activity given: "not checked"; in strict mode (the gate) that is a failure.

**R4 In a gap or a low-density moment.** (blocking in intent)
Why: L03: loop "a sonically empty section ... otherwise your transition will sound like trash"; A1 (L01, L10): the gap at
the end of A's drop; DJS: "during a drum break", "careful: over a busy chorus".
Measured: **not measurable yet** as one check (needs the songs' section maps). Parts of it: R20 (contrast with a busy A),
R22 (fills gaps rather than doubling hits).

### Timing

**R5 Struck sounds on the grid (no gross timing error).** (blocking)
Why: "Scratches are performed rhythmically and in time with the music" [DDP]; "If it feels late, rushed or random, the
whole transition can feel amateur" [DJS]; push may start before the beat but "the crossfader cuts the sound in on the beat"
[H2]; fader IOIs peak at 1/32, 1/16, 1/8 notes [H3]; TTM's grid is 1/16 with triplets [TTM].
Measured: strong attacks of the dry scratch (a 1 ms envelope climbing 12 dB within 15 ms to within 30 dB of the loudest
ms; timed where it crosses 10 dB under the peak, 1-3 ms after a struck onset on test bursts); signed deviation from the
1/16 or the 1/16-triplet grid, whichever fits better; common offset |offset| <= 30 ms and scatter (median |dev - offset|)
<= 25 ms. One or two attacks: median |dev| <= 30 ms. Backspins, spin-ups, tape stops: not applicable (one gesture).
**Limit (measured here):** human positives scatter 11-23 ms (lesson 12, Bronxio), and random placement scatters about 25 ms
when the triplet grid may be chosen (39 ms on the 1/16 grid alone, at 96 BPM). R5 therefore catches gross errors (a
consistent 30+ ms lag/lead, chaotic placement), **not** "a bit loose". It did not separate positives from negatives.

**R6 No flams against the music's hits.** (advisory)
Why: two attacks a few tens of ms apart are heard as two (a flam), not one; "no flams against the kick/snare" (brief).
Measured: share of scratch attacks 12-40 ms from a music attack; limit 35 %. Advisory because on the calibration clips it
did not separate (human positives 5-55 %, prototype negatives 0-48 %).

**R7 Ends a fraction before B's beat 1.** (blocking) and **R7b B's beat 1 is not covered.** (blocking)
Why: owner's golden rule "the scratch ends a fraction of a second before B's first beat" [OWN DJAI-253]; L15: the last
chop sits right before the song's downbeat; "drop pretty much exactly on the beat" [RD1]; let go on the downbeat [DDT2].
Measured: gap = B's beat 1 - end of the dry scratch's audible span: 20 ms <= gap <= one beat of A (longer is a hole before
the hand-off). R7b: B's first 80 ms at least 12 dB louder than the whole scratch layer there. Needs the dry stem when the
layer contains sends.

**R8 Short: at most two bars.** (blocking)
Why: "Keep it short. One or two beats can be enough"; "Shorter usually works better" [DJS]; "little bits here and there,
not long phrase-based scratch noodling" [DDT2]; owner: transitions, not routines.
Measured: audible dry span <= 2 bars of A (+1/16). Passage mode: reported, not applied.

**R9 Not every transition; a backspin once a mix.** (blocking)
Why: "careful: in every transition" [DJS]; "A backspin is fine but you probably don't want to do it every transition" [RD1];
whip back "you may only do it once a night" [L10]; "If scratching and cutting will ruin the moment, leave it out" [MCI].
Measured: from the mix history the engine passes: no scratch in either of the two previous transitions, and no second
backspin in the mix. No history: "not checked" (strict: failure).

### Level

**R10 No louder than the music where they compete (1-4 kHz).** (advisory since 10 Nov 2026, DJAI-281; was blocking)
Why: owner on v1: "really louder than the beat itself", "not blending"; on v2: "way too loud ... I can hear it with my ear
without looking at any meter" [OWN DJAI-257, DJAI-263]. The ear is most sensitive at 2-5 kHz [WP2]; a scratch's energy is
there (Hansen's "ahhh" is a band about 1 kHz wide centred 1.2-1.5 kHz, pitch mean 1.5 kHz, spectral centroid 3.6 kHz [H3]).
Measured: 50 ms frames of 1-4 kHz power (4th-order band-pass) of the scratch layer as heard (dry + sends + impacts); the
90th percentile over its sounding frames (within 30 dB of its loudest) minus the music's normal band level (median of the
music's band frames within 40 dB of their loudest, over the 2 bars before the scratch; the whole clip in passage mode).
Limit: **<= 0 dB**.
**Where the number comes from, honestly:** the lessons do NOT give it. Lesson 12 is the only one of L11-L15 with a scratch
over a beat (0:05-0:10 and 1:58-2:15); split from its beat with REPET [RP], its scratch sits **+9.2 and +12.5 dB** on this
measure (an upper bound: REPET leaves the beat's non-repeating parts in the scratch estimate). That is as loud as v2's
technique clips (+9..+15 dB), which the owner rejected as "way too loud". A lesson-derived limit would therefore pass the
v2 clips. The limit was set from the owner's verdict instead (the prototype's demos are the only clips he has judged for
level), at "never above the music's normal level where they compete": calibrated on the negatives' verdict, and lesson 12
fails it. The v3 agent's own measure (mean band power over the span, against the music under it) gives v2 at -0.5..-2.4
dB and lesson 12 at +9..+12 dB; it uses a different statistic from this rule's p90 and the two must not be mixed. **What is
missing:** a level sweep heard by the owner (one transition at -12..+6 dB in 3 dB steps, he names the loudest that is
fine) to set R10 from his ear rather than from a rejection.

**R10b Audible, but under the music (K-weighted loudness).** (blocking since 10 Nov 2026, DJAI-281; was advisory)
Why: the owner on v1/v2: "way too loud"; on v4, whose voice scratches R10 had pushed 19-24 LU under the music: "I didn't
hear any scratch" (DJAI-281). A scratch nobody hears serves no transition, so too quiet is trash as well.
Measured: integrated loudness (pyloudnorm, 400 ms blocks) of the scratch layer over its span (at least 0.45 s) minus the
music's (the 2 bars before the scratch). Limits since DJAI-283: **-5 LU <= scratch - music <= +5 LU**, provisional
until he picks from the -4..+4 LU ladder. The window below was replaced: he heard no scratch at all in any clip at
or under -7 LU (v4 and the v5 kick drop). Of v5 he heard only pair 2 at -11 LU, "only if you focus" (DJAI-284). The
-6.5 LU ceiling came from v1/v2 over synthetic songs, where "too loud" was most likely harshness and clicks, not
level. History of the earlier bounds:
Where the bounds come from (measured 10 Nov with this rule's own statistic on the exact layers): clips he called too loud:
v2 technique clips -4.5 LU, v2 transitions -6.0..+1.1 LU (t1_power_in -6.0, t4_throw_fade -5.6), v1 -7.0..+4.1 LU; clips he
did not hear: all five v4 clips, the voice ones at -15.6 (word hits) and -19.3..-23.9 LU. The upper bound sits just under
the quietest "too loud" transition, the lower one just above the loudest inaudible voice clip. The v4 stutter (B's own
first hit chopped, -1.8 LU) was not heard as a scratch either: it sounds like B, which no loudness rule can catch. Limits: the "too loud" clips were synthetic songs with sparse mids, the inaudible ones
real songs; one listener; a blind ladder (-7 to -17 LU in 2.5 LU steps, `research/scratching/demos-v4/ladder`) is what
should set both bounds next.

**Why R10 lost its vote.** R10 compares the scratch's 1-4 kHz p90 with the music's band MEDIAN; for a peaky voice scratch
over music with little 1-4 kHz content the two level measures sit 20 dB apart (R10 = -3 dB came out at R10b = -24 LU). R10
stays as an advisory report.

### Sound source and artefacts

**R11 Real, licence-clean source; never synthetic.** (blocking)
Why: owner: "someone picked a sound effect" (v1), samples "completely fine for us to use" [OWN DJAI-235/256/257]; no lesson
uses a synthetic sound: recorded scratch samples (L12), a rapped or spoken vocal (L13, L14), the song's own first hit (L15);
"Using crap sounds ... You could scratch like a DMC champ and still sound bad" [DDT1]; the classic "ahh" and "fresh" from
"Change the Beat" [WP1, O909].
Measured: the engine's declaration of every sound the scratch layer adds (scratch source and any impact/crash): kind is the
song's own stem or a licensed recording with licence CC0, public-domain, owned or `loc-free-reuse` (the Library of
Congress Citizen DJ grant: "free to use and reuse ... even for commercial purposes, all without asking permission",
Tony Schwartz Collection, read from each item's attribution file; added 10 Nov 2026), and not synthetic. **Limit:** this checks
the declaration, not the audio; R12-R15 are what can be heard. In the calibration the prototype's songs A and B are
themselves synthesized, so their "own first kick" counts as synthetic too.

**R12 Not hiss or white noise.** (blocking)
Why: owner on v1: "so much white noise" [OWN DJAI-257].
Measured: spectral flatness (300 Hz-8 kHz, 2048-point frames) of the dry scratch's loud frames (within 20 dB of its
loudest); fail when more than half are noise-like (flatness >= 0.30). **Limit:** a band-limited noise "ahh" (v1's synthetic
vowel, and Hansen's real "ahhh" too) is not flat over 300 Hz-8 kHz and passes; R12 catches broadband hiss only.

**R13 No noise bed between strokes (crackle, hiss).** (blocking)
Why: owner on v1: "clickers ... popping sounds" — the v1 crackle bed made them (v2 README); DJ scratches are silent between
strokes (fader closed about half the time [H3: sound 54 % of the time]).
Measured: the quietest 20 % of the dry scratch's frames over its span: fail when they are within 45 dB of the loud frames
(95th percentile) AND noise-like (flatness >= 0.25). Echo and reverb tails are tonal and pass.

**R14 No clicks or pops.** (blocking)
Why: owner on v1 [OWN DJAI-257].
Measured: the v2 prototype's click detector (4 kHz high-pass, second difference, 1 ms frames, a frame 12 dB above the
medians of the 6 frames on each side, above a -70 dBFS floor) on the mix, minus the clicks the music alone has; limit 0.

**R15 No clipping.** (blocking)
Measured: mix true peak (4x oversampled) <= -0.9 dBTP and no 3 samples in a row at full scale.

**R16 Not phasey.** (advisory)
Why: engineers sum scratches to mono [GS]. The owner refused a mono rule ("no one use mono. its 2026", DJAI-252), so this
is advisory only.
Measured: left/right correlation of the scratch layer above 300 Hz; >= 0.3.

**R17 In B's key, or unpitched enough.** (blocking)
Why: "the scratch should be in time and key with the track"; "When a scratch is off beat or out of key, the listener will
hear a clashing of sounds" [DDP]; L03: B harmonically compatible.
Measured: chroma of the dry scratch; passes when the chroma is flat (peak < 2x a flat profile: a gliding scratch is mostly
unpitched [H3: pitch span 2109 cents per tone]) or >= 60 % of it falls in B's scale (pitch classes from the engine's key
analysis). No key given: "not checked" (strict: failure). The 2x and 60 % are choices.

### Relation to the next song

**R18 An echo into B repeats at B's tempo.** (blocking)
Why: "set the echo on A to B's tempo, not A's ... it sounds like an actual beatmatched mix" [L08]; echo out with reverb,
filter, volume down [L10]; DJ.Studio's "Echo Scratch" transition [DJSH]; "echo/delay out helps mask the clunkiness of
scratch drops" [RD1].
Measured: only when the scratch layer sounds more than one beat of B past B's beat 1: the detrended 10 ms log-envelope of
that tail is autocorrelated; the strongest repeat (0.15-1.6 s, parabolic refinement) must sit at a note value of B's beat
(1/4..2 beats, +-2 %, within 85 % of the best repeat) and, when A's and B's tempos differ, nearer to B's note values than
to A's. No clear repeat: "not checked".

**R19 Made from the incoming song when it bridges into B.** (advisory)
Why: L15 chops B's first hit; "scratching in the kick of a track" [DDT2]; "scratch the first kick ... of the new track" [RD2];
"Scratch In: scratching in the first beat of a song" [DJSH].
Measured: the source's declared song is B (or A's own audio for a backspin / echo-out).

**R20 Contrast: a busy A gets a minimal, dry scratch.** (advisory)
Why: the owner's contrast rule [OWN DJAI-254].
Measured: A's bar before the scratch: RMS >= -20 dBFS and >= 4.5 attacks/s means busy (the prototype's numbers, choices);
then the scratch has <= 4.5 attacks/s and no reverb or delay send.

**R21 Builds toward B.** (advisory)
Why: "a short moment of tension before the groove lands" [DJS]; build-up masking (L01, L09); L15's chops lead into the
downbeat. Inference that density should not thin out before the hand-off.
Measured: attacks in the second half of the dry span >= the first half.

**R22 Call and response: fills the gaps more than it doubles the hits.** (advisory)
Why: owner on v2: "they don't belong to the beat at all" [OWN DJAI-263]; scratching "as a voice rapping over the top" [RD2];
inference from DJ practice (v3 composer's rule).
Measured: share of scratch attacks within 12 ms of a music attack; <= 60 %.

**R23 No tempo ramp under the scratch.** (advisory)
Why: no lesson rides tempo under a scratch; tempo moves where percussion is absent [L04].
Measured: the engine's declaration.

### The kick scratch drop (DJAI-282; notes in `research/scratching/KICK-SCRATCH-DROP.md`)

The owner replaced voice scratches with scratching B's kick: the "scratch drop" or "cue drop" (DJ Carlo Atendido; DJ
Liftoff; r/DJs; Digital DJ Tips). B is cued on its first beat and that cue is scratched over A's last 1-2 bars: one stroke
per beat, then beats and "ands" in the last bar. B drops on the 1 and A stops at the same moment. The engine says so with
`Context.percussive` and `Context.drop`.

**R28 Low ends apart.** (blocking for a percussive source)
Why: a scratched kick's bass clashes with A's bass (r/DJs); lows come from one deck at a time (DDJT bass swap).
Measured: 20 ms frames of 30-150 Hz over the dry scratch's span. Fail when, in more than 10 % of the scratch's sounding
frames (within 20 dB of its loudest), the music's lows are within 6 dB of the scratch's. The 6 dB and 10 % are choices.

**R29 The drop: B lands on the 1.** (blocking for a drop)
Measured: the first attack of the music from 30 ms before B's 1 must lie within ±10 ms of B's 1. The attack detector
times 1-3 ms after an onset. For a kick scratch (`percussive`), the check runs on the music's 30-150 Hz band, with
smoothed attacks, from 60 ms before the 1. In a blend B already plays before its 1 with its lows cut, so its
full-energy downbeat is the first low attack (DJAI-285).

**R30 The drop: A is out.** (blocking for a drop; strict mode fails it when A alone is not given)
Measured: A alone, from 0.5 s after B's 1, at least 40 dB under its last bar. That allows a hard cut or a brake of up to
0.5 s.

**R31 The drop's strokes are only on its grid.** (blocking for a drop; strict when not checkable)
Measured: every struck attack of the dry scratch before B's 1 lies within 15 ms of a quarter of the scratch bars, of an
eighth in the last bar, or of a 16th in the last beat. Only attacks out of near-silence are timed: the 25 ms ending 15 ms
before them must be 20 dB or more under the attack's peak. An attack inside a sounding stroke, such as a baby's audible pull, is part
of that stroke (DJAI-286). When the strokes are smooth enough to have no struck attack, the starts of the sounding strokes
after at least 60 ms of rest are timed instead.

### Audible, and a hand movement (DJAI-283)

**R32 Audible in every stroke.** (blocking)
Why: the owner heard no scratch in v4 or v5. A loudness average over the whole scratch can pass while each stroke is
buried.
Measured: the dry scratch's strokes are runs of 5 ms frames within 20 dB of its loudest, split by gaps of 20 ms or more.
For each stroke, the 1/3-octave band levels of the dry scratch and of the music (everything else, including A's filter
sweep and echo-out and the scratch's own sends) are compared from 200 Hz to 8 kHz. Every stroke must stand at least 3 dB
over the music in at least one band. Bands under 200 Hz are left out because phones and laptops play little there.
Limits: this is a band-wise level comparison, not a masking model (no spreading, no threshold in quiet).

**R33 Each stroke is a hand movement, not a retriggered sample.** (blocking; strict when not given)
Why: the v5 stabs played B's kick at a constant 1x, which reads as an extra drum hit, not a scratch.
Measured: from the renderer's record-position curve (declared, like R11). In every sounding stroke the record's speed
must sweep by at least 0.5x and peak at 1.3x or more. The audio alone cannot give the record's speed.

**R34 Not robotic.** (blocking; strict when not given) DJAI-286
Why: the owner, as a DJ: "you cannot go front and back always at the same speed". Real scratching is gradual and human;
it must not sound like someone pressing an effect button.
Measured: from the renderer's stroke list (declared). The coefficient of variation of the strokes' peak speed and of their
duration must each be at least 8 %. At most 20 % of neighbouring strokes may be identical (within 1 %). There must be
more strokes in the second half of the section than in the first, so the density builds toward B. R31's grid also
admits 16ths in the last beat.

### Short, tuned, at the level he liked (DJAI-287)

**R10c Preferred level.** (advisory) R10b within ±2.5 LU of 0 LU. His best so far was v6 pair1 C at 0 LU ("felt smooth").
The −5..+5 LU R10b window stays blocking.

**R35 Tonal fit.** (blocking for a synthesized drum source)
Why: "feels off key": some tracks' kicks are not meant to be scratched. The engine now makes its own clean kick, tuned
to B.
Measured: the source kick's fundamental (declared by the engine and measured on the source) must lie within 50 cents of
B's tonic or fifth pitch class. When B's key margin is low, B's bass note is used instead. The strokes move the pitch, as a
turntable does; this rule checks the record, not the hand.

**R36 Short.** (blocking)
Why: "too long", "disturbing the music, annoying".
Measured: from the dry scratch's first audible frame to B's 1, at most 2.2 s.

R11 also accepts `synth_drum`, a drum hit the engine makes itself (the owner's "clean scratch kick"). A synthesized voice
stays refused. R31 allows 16ths anywhere in the last bar.

### Distances to the reference performances (DJAI-294; on with `Context.reference_rules`)

Bounds are the references' p10-p90 widened by about 25 % (Mr Viktor's freestyle and DJ Blakey's scratch-ins, measured
10 Nov 2026; numbers in docs/scratch/STATUS-2026-11-10.md on the prototype branch).
- R37: the dry scratch's centroid is 400-1600 Hz.
- R38: its 10 % rolloff is at least 150 Hz.
- R39: the median stroke is 50-250 ms.
- R40: 15-60 % of strokes are opened or closed by a fader edge (at least 20 dB in 5 ms).
- R41: the p90 pitch range inside a stroke is at least 0.5 octave (pYIN).
- R42: the median level rise to 3 dB under a stroke's peak is 25 ms or less.
- R43: there are 1.5-4 strokes per beat.
- R44: the mix during the scratch is within ±2.5 LU of the mix over the 2 bars before.
- R45: A keeps playing under the scratch: broadband no more than 3 dB down, lows no more than 8 dB down.
- R46: the PANNs Cnn14 AudioSet tagger's "Scratching (performance technique)" score (class 215), the maximum over 1 s
  windows, is at least 0.15.

R46 is a classifier, not the owner's ear. Calibration: the references score 0.46-0.70, plain transitions score 0.007 or
less (one scored 0.30), and our v4-v7 clips scored 0.007 or less.

R10b's window is now -3.5..+1.5 LU (Mr Viktor −2.2 LU median), and R36's cap is 3.7 s (Blakey's longest scratch-in).

### What the judge cannot hear

**R24 Musical sense: it belongs to the beat and adds to the transition.** (blocking in intent) **Not measurable yet.**
R1-R10 and R20-R22 measure parts of it. The owner's own complaints about v2 ("not adding anything useful", "on my first day
on the DJ deck I was doing better") are about this rule. Always printed as "not checked".

**R25 The right sample: sharp attack, short, mid-range.** (advisory) **Not measurable yet as a pass/fail.**
Why: classic sounds "sound bloody brilliant" [DDT1]; words people understand [RD3]; "S ... is a tough sound to scratch" [RD4];
the "ahhh" is a short voiced/vocoded vowel in the mid-range [H3, O909]. The judge reports the attacks' median 10-90 % rise
time; no threshold is sourced.

**R26 Technique matches B's energy (speed, density).** (advisory) **Not measurable** from the rendered layer (record speed
is not recoverable); the renderer reports it [OWN DJAI-254].

**R27 Crowd response, originality.** **Not measurable** (people judge it) [RB1, DMC1].

## The "trash" verdict

FAIL when any blocking rule fails: R1, R2, R3, R5, R7, R7b, R8, R9, R10b, R11, R12, R13, R14, R15, R17, R18, and for a
kick drop R28-R31, and R32-R34 always. In strict mode (the gate) also when R1, R3, R7, R8, R9, R10b, R11, R17, R30, R31,
R33 or R34 could not be checked for lack of context. Blocking rules R4 and R24 are
always "not checked": a PASS never claims them.

Count: 30 rule entries (R0 "there is a scratch", R1-R27, R7b, R10b). 25 have a computable check: 17 blocking (R0, R1,
R2, R3, R5, R7, R7b, R8, R9, R10b, R11, R12, R13, R14, R15, R17, R18) and 8 advisory (R6, R10, R16, R19, R20, R21, R22,
R23). 5 are not measurable yet (R4, R24, R25 (rise time reported, no threshold), R26, R27).

## Calibration (10 Nov 2026; `tools/qa/scratch_judge_calibrate.py`, outputs outside Git)

Negatives: all 52 v1 and v2 clips the owner rejected (v1 at e58416ae with and without the crackle bed, v2 at 82f4cbcc),
re-rendered so the scratch layer is exact. Positives: lesson 12's two scratch-over-beat passages (REPET split), and the
seven Bronxio CC0 loops on A's last bar(s) of a 90 BPM transition between the prototype's synthesized songs, at -6 dB on
R10 (under the limit) and at +10 dB (the lessons' level). A fresh held-out set (the seven loops over the plain drum loop)
was run once, after the thresholds froze. Results and the rules that caught each clip: see the session report; summary:

- Negatives: 52 / 52 FAIL. Caught by R11 (provenance) 52, R10 47, R13 17, R14 17, R12 5, R2 3, R5 2. **Three are caught
  only by R11** (v2 `flourish_baby_release`, `t1_power_in`, `t1_power_in_busyA`: B's synthetic first kick, quiet, on the
  grid, clean): no audio rule here hears what the owner disliked in them. That is R24, not measurable.
- Positives: Bronxio at -6 dB 7 / 7 PASS (level set by construction: they test the other rules, not R10); held-out over the
  drum loop 5 / 7 PASS, two FAIL R14 (the click detector finds clicks inside those preview MP3 loops once the music under
  them is sparse; not tuned after seeing it). Lesson 12: 2 / 2 FAIL on R10 only (see R10). Bronxio at the lessons' +10 dB:
  7 / 7 FAIL R10.
- Thresholds revised after looking at the dev positives: R5 (scatter instead of absolute deviation; 25 ms), R6 and R10b
  made advisory, R12 share 0.5, R13 noise-like test, R18 detrending. The original held-out positives (L12 intro, Bronxio
  239467/239471/239473) were seen during those revisions, so they are no longer a clean hold-out; the drum-loop set is.
- v3 clips (`research/scratching/demos-v3`, branch at 47a18457, judged with the `clips` command): all four PASS in normal
  mode (no blocking failure; R1/R7/R8/R21 of the throw-fade not checked because its stem holds the throw and no dry stem was
  given), and all four FAIL in strict mode, the gate's mode, because the clips carry no vocal activity (R3) and no key for
  B (R17). A PASS here still means "breaks no written rule", not "sounds good".
