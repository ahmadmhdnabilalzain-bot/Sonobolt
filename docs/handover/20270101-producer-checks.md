# Producer: the measured checks of a remix (`producer/checks.py`)

`check(rendered, score, material, only=None) -> [Line(name, state, bar, text)]`. States: `ok`, `unsure`, `fault`, `not measured`. `bar` is
a remix bar (or None), `text` is what the producer reads: the finding, the number, and how it was read. A line that cannot be read says so
and never counts as passed. The names are in `checks.NAMES`.

**Status:** implemented and measured. **Nothing here has been accepted by ear.** No line is a listening verdict.

## What it takes from the neighbours
* `Rendered`: `mix`, `tracks` (`{track name: (frames, 2)}`, made when asked for), `at(bar)` (frame of a remix bar), `report`.
* `Material`: `take`, `tunes`, `bpm`, `bars`, `parts`, `rate`.
* `render_mix.Room` and `ROOM`: the tracks are as they stand before the buses, and the desk makes room for the voice after them, so
  `voice_masked` plays that room again with the renderer's own tool when the report says a track "gives way to the voice". A change of
  that wording is silent (masking over-reported); a change of `Room` shows as `not measured`.
* `render_parts.notes_of` for where drum hits are asked; `sound_registry` to play them dry; `styles.style(name, variant)` for `balance`
  and `tempo`.
* `producer/trace.py` (the lead's method): where the song's own voice and drums sound inside the finished mix.

## The lines
**L** = a lead only: it points at a place to listen to. "Chosen" = our own number, not from a source.
Each is proven in `tests/test_lean_producer_checks.py` by a broken made-up remix that fires it while the sound one passes.

| Line | What is measured | Threshold (unsure / fault) | Source of the number | What it cannot see |
| --- | --- | --- | --- | --- |
| `energy_loud` | loudness range (after EBU Tech 3342), remix against original | narrower by 0.5 LU: unsure only | the lead's measure of human remixes | the file's loudness is told, never judged |
| `energy_low` | power under 120 Hz at equal loudness (as it is: told) | -1 / -3 dB | chosen | which instrument it is |
| `energy_hits` | attack a second (number x sharpness of onsets) of the beat, singer left out of both | under 0.95 x / under 0.75 x | chosen | soft hits under loud sounds |
| `energy_bright` | share above 4 kHz | -2 / -4 dB | chosen | harshness |
| `energy_pulse` | onsets one beat later look alike | -0.05 / -0.2 | chosen | groove |
| `energy_sections` L | each section against the original's strongest 8 bars, no file loudness in it | weakest drop under 0 / -1.5 | chosen | the mix of the strength number is ours |
| `drop_strongest` L | every drop's strength over every other section, singer left out | another over by 0.5 / 2 | chosen | felt size from sound design |
| `breaks_lower` L | weakest drop over fullest break, singer left out | under 2 / under 0.5 | chosen | |
| `energy_curve` L | pairs of sections written 0.15 apart that measure that way round | under 85 % / under 70 % | chosen | |
| `voice_bare` L | bars before the first drop where the singer stands without low end | under 8: unsure only | human remixes do 14 to 30 | |
| `low_steady` | low end of the drops bar to bar (8th bars and taken-out lows left out) | 3 / 6 dB | human remixes keep about 1 dB | |
| `singer` L | straight runs of the song's own voice found in the mix against the bars where the score puts singing; a loop too short for a run counts bar by bar where the mix fits the very song bar the score names (within 3 % of the best fit anywhere; one bar, not two, at a loop's joint) | under 50 % / under 20 % | the lead's method; shares and 3 % chosen. Store song 66, a drop of 2-bar loops: as written 100 % of 16 bars; voice left out 0 %; another song's singer at the same places 0 % | short cries under a drop; takes at half or double time; one song measured for the loop case |
| `old_drums_trace` L | straight runs of the song's drum part found where no take is written | 4 bars: fault (unsure where the singer is found too) | the lead's method | mostly blind under new drums: it says `not measured` when 16 bars laid into a copy are not found |
| `voice_present` | bars where the voice is sung (within 12 dB of its usual) and within 18 dB of the mix; also a take where nobody sings, lifted until heard (fault) | under 25 % / under 15 % of bars | sung rule from `song_check.sheet`; shares chosen | whether the words fit |
| `hook` | places where the score plays the hook and the track is audible | after 65 s or once / after 95 s or never | chosen | it trusts the score for *what* is played |
| `tune` | each note's pitch on its own track against `material.tunes`, one transposition for all, and note starts | pitch under 75 % or starts under 65 % / 55 % and 45 % | chosen | whether the tune was read right from the song |
| `old_drums` L | the wave of the song's drum part at each of its hits, in every take (median over hits, up to 80 ms late) | -32 / -24 dB under the mix | chosen, proven on real stems | pitched-shifted or heavily filtered drums; a loop that repeats exactly with them |
| `old_drums_quiet` L | the same where the take is quiet | 18 % and -40 dB / 35 % and -30 dB | chosen | the same |
| `flam` L | leftover old hits 12 to 60 ms from a new kick or snare | 1 / 8 hits | chosen (the repo's 30 ms sits inside) | leftovers the line above misses |
| `voice_time` | rendered voice over the song's voice put by the score, 2 bars at a time; takes off the sixteenths | 15 / 30 ms | 30 ms as `plain.CLOSE_S` | a wrong bar line in the song folder |
| `drums_time` | each drum track's rise laid over the rise of the same hits played dry | typical 8 / 15 ms, drift 25 ms | chosen; 20 ms late is proven a fault | a groove template is only `unsure`; strips that reshape an attack |
| `tuning` | mode of spectral peaks in cents, new instruments against the voice | 12 / 25 cents | chosen | a singer who slides much |
| `pitch_clash` | held voice notes with an instrument tone 35 to 135 cents away and none on the note | 25 % / 35 % of held time | set on real songs (below) | passing notes count too |
| `voice_masked` | 300 to 4000 Hz, lead and chords 3 dB over the voice, by sung bar | 10 % / 30 % of bars | set on real songs | which one the ear follows; the buses |
| `kick_bass` L | bass louder than kick under 150 Hz in the kick's first 80 ms | over half of kicks: unsure only | set on real songs | an 808 that is meant to stand over |
| `kick_key` L | pitch of the kick's body 40 to 240 ms after the hit against root and fifth of the score's key | 0.6 semitones: unsure only | chosen | short kicks; a kick meant to sit clear |
| `kick_phase` L | kick and bass summed under 150 Hz against the two apart | 3 dB lost in 30 % of kicks: unsure only | chosen | |
| `phone` L | kick and bass after mono and a 200 Hz high-pass, against the rest | 24 dB under: unsure only | chosen | what a given phone does |
| `low_mono` | side against mid under 120 Hz | -11 / -7 dB | common mixing rule, loosened to what records reach | |
| `width` | channel correlation and side level | under 0.3 or side under -30 dB / under 0 | chosen | |
| `tone` L | third octaves and side per band of the drops, against the lead's measure of the owner's four human remixes | 3 dB outside their range: unsure only | four human remixes (numbers from the lead) | amapiano or reggaeton may rightly differ |
| `sibilance` L | top 0.5 % of 5 to 9.5 kHz against the usual singing level, beside the song's own voice | +5 dB: unsure only | chosen | how harsh it sounds |
| `loudness` | integrated against the score's `master.lufs` | 1 / 2 dB | about one loudness step | |
| `true_peak` | 4 x oversampled | over -0.9 / over -0.5 dBTP | -1 dBTP, the owner's ceiling | |
| `clipping` | runs of 3 full-scale samples | 1 / 10 | chosen | |
| `clicks` | a jump 10 x its surroundings, over a quarter of full scale, at most 10 samples; says which track has it; the attack of a written note or hit of a new instrument is left out; one already in the song's part is only `unsure` | 1 / 3 places | set on real songs | a click under such an attack |
| `gaps` | under -55 dBFS for 0.4 s between first and last sound, silences of the score left out | any | chosen | shorter stutters |
| `balance` L | K-weighted loudness of each track against the kick, beside the style's table | 6 dB: unsure only | the style files (their own judgement) | how loud it seems |
| `tempo` | score `bpm` in the style's range; how far the singer is played from their own speed | outside or over `most_stretch` / over 1.5 x | the style files | whether the stretch sounds clean |
| `phrases` | length of the sections in which the singer does not lead | not in fours: unsure only | the lead's measure of human remixes | |
| `mix_ends` | first and last 8 bars: intro/outro section, a hit on 75 % of beats (an onset or the low end jumping), no singer | any: fault; both ends written under 8 bars (radio form): unsure | chosen | whether it is pleasant to mix |
| `tension` L | before each drop (not a drop that goes on): highs rise, hits thicken, low end out, or the drop steps up | none: unsure only | chosen | tension of harmony |
| `second_drop` L | 16th-by-band pictures of drop 2 against drop 1 | under 3 / 1.5 dB | chosen | a changed idea with the same sound |
| `unchanged` | bars that match the bar 1, 2 or 4 before them | more than 16 bars: fault | the brief's 16 | slow filters, changing words |

## How it was measured
Numbers below are from 1 January 2027, on a 4-core session container.

**Made-up audio** (`tests/`): every line fires on its broken remix; the sound one passes every line but those its made-up instruments
cannot meet (`balance`, `tempo`: no such style; `tone`, `kick_key`; `old_drums_trace`: its drums repeat). This proves a line reacts to the
fault it names, not how often it is right. Drum timing is also proven with real instruments through the real renderer: all five example
scores on time (`DJAI_ALL_EXAMPLES=1`; CI runs one), and a kick, clap, shaker or darbuka moved 20 ms is a fault.

**Six records as they are** (measured on the first version of the lines, before the changes of the evening; store songs 11, 40, 58, 66, 81, 104, made into deck folders; the recording stands as the "remix", its
separated parts as the tracks, new kick hits taken from its own drum part). How often a line calls a professional recording wrong:

| Line | fault | unsure | Comment |
| --- | --- | --- | --- |
| `true_peak` | 4 of 6 | 0 | true readings: these masters do go over 0 dBTP. A remix from our desk must not |
| `clipping` | 2 of 6 | 0 | true: flat tops in the masters |
| `clicks` | 1 of 6 | 3 | the fault is the most clipped master (53 jumps); the others are 1 or 2 jumps, not listened to |
| `mix_ends` | 6 of 6 | 0 | true of a song that is no DJ edit, and these decks had no section map |
| `phrases` | 4 of 6 | 0 | true: the songs' lengths are not multiples of 4 |
| `kick_bass` | 0 | 2 of 6 | long basses over the kick, by level alone |
| `low_mono`, `width`, `loudness`, `gaps`, `voice_masked`, `tuning`, `pitch_clash`, `old_drums`, `old_drums_quiet`, `flam`, `voice_present`, `unchanged`, `second_drop`, `sibilance` | 0 | 0 | |

`tension`, `drop_strongest`, `breaks_lower` were `not measured` there (no section map). The energy lines compare with the original and
mean nothing when the remix is the original. Several thresholds were moved to fit these six songs (the table above says which), so the
zeros are **not** an independent false-alarm rate. Six songs are few.

**Faults put into real parts** (songs 58 and 11): drums added to the voice at -12 dB: `old_drums`, `old_drums_quiet`, `flam` fault on
both; at -20 dB `old_drums_quiet` is unsure on both and `old_drums` misses it on one. Bass and music moved half a semitone: `tuning` and
`pitch_clash` fault; a whole semitone: `pitch_clash` fault, `tuning` ok (rightly: it is on the grid of semitones). Voice 45 ms late:
`voice_time` fault. Music 5 x louder: `voice_masked` fault. Bass 4 x louder: `kick_bass` unsure.

**A remix made by the real renderer** (song 58, club style, 120 bars, 225 s, a hand-written score): checked in 49 s after a 59 s render.
With a pad following the song's chords `pitch_clash` read 17 to 30 % on three songs; the same chords a semitone up read 62 to 92 %.
This run found and led to repairs of two false alarms: a clap's own pre-claps read as 32 ms late, and `sibilance` read +20 dB because of
quiet frames.

**Example scores on real songs** (club on 66, house on 99, amapiano on 58, real renderer and real tunes): a full check took 35 to 49 s
for 187 to 217 s of remix. `trace`: another song's voice or drums gave 0 bars in straight lines in 18 cases, the song's own voice 37 to 60
bars. The song's own drums laid back under the new ones were **not** found on two of three songs. `old_drums_trace` is a weak line.

## Limits and what is missing
* No line has been tried on the owner's human remixes (they are on the lead's machine), so the energy and form lines are unproven on a
  professional remix.
* `hook` was seen to fire truly once and `tune` to pass once on real tunes; neither has been tried against a wrong tune on a real song.
* The tracks are read before buses and master; what a bus does to masking or balance is not seen.
* `old_drums` does not look inside chops made from voice or music parts, only takes (and any use of the drum part itself).
* Check time grows with the number of tracks; about 50 s for a 4-minute remix with 17 tracks on 4 cores, longer on a loaded machine.

## The fifty steps (DJAI-699)
`docs/PRODUCER-FIFTY-STEPS.md` is filled from the joined code; `tests/test_lean_producer_steps.py` holds the empty cells. Count: works 33,
partly 13, built not wired 1, missing 1, a person's step 2. The knowledge and tool columns were read out by two helper runs and spot
checked (style sends not rendered; 60 entries a planning turn); they were not all read line by line by me.

## The step checks (`producer/checks_steps.py`)
Proven in `tests/test_lean_producer_checks_steps.py`: a made good case passes, a made fault fires. **Every limit is our own judgement**; none is from a single
record and no standard is quoted (`producer/standards.toml` was not there yet). Where a step was simply left out the line is `unsure`, not `fault`, so that it
is said without blocking `done`; `fault` is for something written that does not work, or a step that is plainly broken.

| Line (step) | Fault | Unsure | What it reads | What it cannot see |
| --- | --- | --- | --- | --- |
| `source` (4) | none | a part clips; nothing above about 0.72 of the top frequency | the split parts | who owns the audio, whether it is official stems |
| `stems` (5) | voice, drums, bass or instruments missing | a part silent | the song folder | how clean the split is |
| `versions` (49) | a version missing or silent, radio not shorter, instrumental or a cappella of another length | never (`not measured` when none is written) | `rendered.versions` = name to audio | what is in them; **nothing writes them yet** (row 13) |
| `chops` (15) | a chop is written and not heard | a chop barely heard; no chop; over 60 % of chop hits on top of the singer | `chop.` tracks at their hits, and voice takes of half a bar or less played again (stutters) | whether the cut is the hook |
| `dubs` (16) | no drop has the singer or a chop in its 4 bars before (a drop that follows a drop is not asked) | some drops have not | voice and chop tracks | whether it is a key syllable |
| `vocal_space` (18) | no send (above -45 dB), delay or reverb on the voice, or a sung verse without any | loudest send under -32 dB | the score only | how the room sounds; bus effects |
| `motif` (31) | a drop with no lead or riff heard | the lead barely heard; over 70 % of a written lead's notes on top of the singer | written leads at their notes; takes of the song's melody marked `lead`, or with no role | whether it is a good answer |
| `pads` (32) | a pad is written and not heard | a pad barely heard; no pad; 4-bar stretches move under 0.25 octaves and 2 dB | the pad's own track | texture changes inside a stretch |
| `mangled` (33) | a written effect changes the sound's shape under 3 dB | nothing of the song is mangled | part tracks against their takes | mangling done by a strip; chops are taken at their word |
| `glue` (43) | the voice shares a bus with drums | a bus without compressor or clipper, or past 4:1 | the score only (buses are not in the tracks) | what the bus does to the sound |
| `throws` (44) | a send over -9 dB unmoved for 16 bars or more | no send moves up 6 dB within 2 bars before a new section | the score only | whether the throw lands on a word |

### Heard, band by band
`chops`, `dubs`, `motif` and `pads` judge "heard" by third octaves (31 Hz to 16 kHz): per frame, how far the sound's own strongest bands lie under the mix in
the same band; the median over the frames where it sounds. Up to 12 dB: heard. 12 to 18: barely (`unsure`). Past 18: not heard (`fault`). Both numbers are our
own judgement of masking, not a hearing model. The other lines of `checks.py` still compare whole levels (18 dB).

### On real renders (1 January 2027)
Four trials rendered and checked: song 99 club, songs 99 and 66 future rave, song 66 club v12. Nobody listened to these lines against the audio; "true" below
is read from the score and from measurements.

| Line | First run | Finding | Now |
| --- | --- | --- | --- |
| `motif`, song 99 club | fault | wrong: the song's recorded hook plays in both drops, as a take | ok |
| `motif`, v12 | fault at bars 45, 105 | wrong: a take of the song's melody, level +3, 3.9 dB under the mix in its range | unsure at bar 89: the only lead there (oud, 112 notes) lands on the singer 93 % of the time. True; may be intended in a sung chorus drop |
| `pads`, rave 99 and 66 | fault "cannot be heard" | wrong: 24 dB under the whole mix, 7 dB under it in its own range | ok |
| `chops`, rave 99 | fault "cannot be heard" | too strong: 12.7 dB under in its own range | unsure, barely heard |
| `chops`, song 99 club and v12 | unsure "no chop" | wrong: the voice is stuttered as short takes | ok on 99; v12 unsure: the cuts from bar 119 are barely heard (13 dB) |
| `glue`, song 99 club and v12 | unsure "no compressor" | wrong: a clipper on the drum bus is the glue | ok |
| `dubs`, rave 99 | unsure for two drops | wrong: those drops follow a drop | ok |
| `vocal_space`, rave 99 and 66, bar 17 | fault | true: no send, move or effect, and the voice alone falls 22 to 68 dB within 0.45 s of a phrase | unchanged |
| `source`, song 99 | unsure "nothing above 15.8 kHz" | true of the file; the limit (0.72 of the top) is close to it | unchanged |
| `source` on 66; `stems`; `versions`; `mangled`; `throws`; v12 `throws` | ok, unsure, not measured | agree with the scores | unchanged |

A full check of one render takes 62 to 119 s on this 4-core machine (all lines, not only these).
