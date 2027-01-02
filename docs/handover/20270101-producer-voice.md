# Producer, part `voice` (1 January 2027)

`src/djai/lean/producer/voice.py` and `voice_chain.py`, tests `tests/test_lean_producer_voice.py` and
`tests/test_lean_producer_voice_chain.py` (made signals only). **Implemented and measured;
nothing has been accepted by ear: nobody has listened to any of it.**

**Song bars here count from 1** (bar 1 starts at the folder's `beat0`), as in a score. Some other sessions count from 0:
add 1 to theirs. The tools print this line with their results.

## What the others call

| Call | What comes back |
| --- | --- |
| `take(song, part, a, b, bpm, stretch=1, pitch=0, fit="auto", fade=(0, 0), raw=False, tune=False)` | `(frames, 2)` float32, exactly `frames_of(a, b, bpm, stretch)` long. Voices come cleaned. `fade` is in beats of the remix |
| `remarks(song, part, a, b, bpm, stretch=1, pitch=0, fit="auto")` | plain sentences for the producer: speed, a word or held note cut at an end (with a bar where nothing is sung), far pitch |
| `chop(song, chop, name)` | a `Sound` (kind `notes`): an event with pitch 0 plays the cut as a drum, with a pitch it plays it moved from `root`; not registered |
| `clean(x, words)` | the cleaning alone: also tames pops and turns loud breaths down (never out) |
| `cut_points(song)`, `snap(song, a, b)` | the song bars where the singer pauses; `snap` moves a take's ends there or raises `ValueError` |
| `voice_tune.strays(song)`, `take(..., tune=True)` | notes clearly out, and the take with them corrected |
| `voice_loops.ranked`, `shapes`, `lower`, `tool` | loops and chops for drops and builds; `tool` is the agent's `loops` |
| `voice_loops.listening(material, bpm)`, `heard(song, said)` | clips for an ear; counts the timed words a listener made out, orders nothing |
| `voice_plan.choose(material, bars, bpm)` | for a form that asks a length: which lines go so that the singing fits |
| `voice_plan.share(song, ranges)` | **the** way the kept share of the singing is counted |
| `voice_plan.plans`, `check`, `fragments`, `tool` | vocal plans for the whole song; `tool` is the agent's `vocal_plan` |
| `stutter`, `throw`, `double`, `octave_layer`, `lead_in`, `pad` | audio from audio; `throw` is longer than its input by the echoes, `lead_in` ends where the word begins |

Parts: `voice`, `music`, `melody`, `drums`, `bass`; `lead` and `backing` only if the song folder holds them (today's booth
folder does not), else `ValueError`.

## How it works
- **Time.** Voice within 15 % of its own speed: stretched whole (Rubber Band R3), every syllable keeps its beat. Further:
  each phrase starts at its own place of the bar, runs at most 10 % off its own speed (more only where it would run into
  the next), syllables are drawn towards sixteenths within about 15 % local speed, and phrases over 1.25 bars are split at a
  dip, else between words, else before a syllable. Other parts are always stretched whole. `fit` overrides: `whole`,
  `phrases`, or `lines` (split at dips only).
- **Edges.** A word less than 40 % inside the take is silenced, never more than 0.45 s of it. Where no word covers the
  edge (no `words.json`, or singing it missed) only the bit of a syllable is silenced. Anything longer stays, and
  `remarks` says so. (Until 362a037's parent, a folder without words could lose nearly a whole take: fixed, and checked on
  song 100, four takes from -61 dB rms to within 1 dB of the part.)
- **Cleaning**, once per song and part: lone clicks predicted anew over 2 ms (the render check's own test of a click;
  song 100 bar 18.34 went from 17.2 times its surroundings to 2.2, 4 places changed in that voice), 75 Hz high-pass, gate by phrase (45 dB, soft, never closed on a word), de-ess
  above 5 kHz, phrases evened by 60 % (5 dB at most), sides capped at -6 dB against the middle, under and over 2 kHz apart
  (a narrower voice is left alone).

## Choices made
- **Rubber Band R3 with formants (`-F`)** for voices. No new dependency.
- The 15 % threshold: below it, keeping every syllable on its beat was judged worth more than keeping own speed.
- **A pin at source frame 0 is never written** into a Rubber Band time map: the 3.3 command line tool then shifts the whole
  piece by 35 to 70 ms (test bursts). `one_tempo.keyframe_stretch` and `bar_mend` do not go through this code; whether
  their maps can hold such a pin was not checked.

## Measured
Songs 41, 57, 69 and 123 of the store (booth folders made with `booth.deck.make`, words from faster-whisper large-v3-turbo with
its voice filter, used only here; parts deleted afterwards). The busiest 16 bars of each unless said. Figures are medians.

**Stretchers**, loudest 30 s of the voice of songs 41 and 69. "Spectrum" is the mean difference in 48 mel bands between a
frame and the frame it came from.

| Stretcher | time 0.88 to 1.14: spectrum dB | pitch ±5: envelope dB, formants moved | s per 30 s |
| --- | --- | --- | --- |
| R3 `-F` (used) | 0.9 to 1.1 | 1.2 to 1.5, 0.0 st | 3.5 to 4.6 |
| Signalsmith (its preset, scratch install) | 0.9 to 1.3 | 4.9 to 7.5, 4 to 5 st (with the pitch) | 0.6 to 0.9 |
| R2 default | 1.7 to 1.9 | not run | 1.1 to 1.6 |
| R2 `-c 6` | 2.7 to 3.8 | 2.6 to 4.0, 1 to 1.5 st | 0.7 to 1.6 |

R2 here is the command line tool, not FFmpeg's filter as the booth runs it.

**Length:** 20 takes (122, 104, 128 half time, 100 double time, own tempo + 8 %, on four songs): 0 samples off. Three
takes of song 57 made twice from a fresh load: the same bytes.

**Time of a cold take** (cleaning and reading included): 20 to 25 s for 3.3 to 3.8 minutes of voice on 4 cores.

**Pitch**, -5, -2, -0.5, +0.25, +2, +5 semitones, harmonics of the take against the unmoved take: median error within 0.6
cents, 90 % of frames within 9 cents. Chops at +3: median 0.2 cents, 90 % within 4.

**Where damage starts** (envelope against the unmoved voice, formant shift fitted, periodicity):

| semitones | -5 | -3 | -1 | +1 | +3 | +5 |
| --- | --- | --- | --- | --- | --- | --- |
| envelope dB, four songs | 1.0 to 4.4 | 0.8 to 3.3 | 0.7 to 1.1 | 0.6 to 1.2 | 0.8 to 1.9 | 0.9 to 1.9 |
| periodicity dB | -1.6 to 0.0 | -0.8 to +0.4 | -0.1 to +0.4 | +0.5 to +0.6 | +1.1 to +1.8 | +1.9 to +2.9 |

Formants stay put (0.0 st; -0.5 on one song at -3). The damage grows with every step; ±1 is near the floor of the
measure, down past -3 loses periodicity, and song 123 (loud, dense) is hit three times harder than the others. `remarks`
warns past ±3. Where it *sounds* damaged only an ear can say; periodicity also rises upwards for a reason that is not
damage, so read it only downwards.

**Syllable onsets** (found by this module's own finder, which misses soft ones; "grid" is the distance to the nearest
sixteenth, where a random onset at these tempos would score about 30 ms):

| | song 41 | song 57 | song 69 | song 123 |
| --- | --- | --- | --- | --- |
| in the song, to its own grid | 18 | 37 | 36 | 32 |
| stretched whole (8 to 12 % off), to remix grid | 15 to 23 | 33 to 38 | 34 to 41 | 31 to 36 |
| the same, off its own musical place | 4 | 3 to 4 | 3 to 4 | 3 |
| phrases re-placed, to remix grid | 17 | 11 to 20 | 16 to 24 | 11 to 21 |
| the same span stretched whole, to remix grid | 21 | 24 to 37 | 29 to 40 | 18 to 36 |
| phrases re-placed, off the planned place | 5 | 3 to 5 | 3 to 4 | 3 to 4 |

All in ms. By the loudness envelope against the plan (half-second windows), re-placed takes sit 0 to 2 ms off, 90 % within 7.

**The price of re-placing:** a syllable moves away from its own musical place. At speed 1.25 to 1.49 (faster): 15 to 22 ms
(worst 260). At 0.80: 114 ms (worst 340). Half time, speed 0.56 to 0.77: 160 to 590 ms (worst 1.9 s). The producer should
pick the `stretch` that needs the smaller change; `remarks` names it.

**Cleaning.** In frames with no word within 0.5 s and 30 dB under the loud level, the median level went from -81 to -92 dB
to -125 to -136 dB, 89 to 96 % of them turned down 20 dB or more. Their *average* fell only 1.4 to 1.9 dB (-56 to -63 dB
before): it is made by the frames 30 to 40 dB under, which the gate keeps as tails. The splitter left little there to
begin with. Rumble under 60 Hz: down 23 to 39 dB. Word endings, gate run without the words: 0 of 854 audible endings turned
down 3 dB or more. De-ess and evening were not measured on their own.

**Tricks** on four songs: right lengths, finite, under 2.1 s each. The pad's level swings 1.5 to 5.4 dB; on a rapped song
(41) there is no held vowel to draw out and it is weak.

## The singer's chain (`voice_chain`, fifty steps 11 to 18 and 41 to 48)
`singer(style)` gives the voice track's `strip`, `sends` and `duck` in the score's notation; `sing(take, bpm, style)` applies
strip, echo and room to one take; `throws(take, bpm, at, style)` is the `echo` move for last words. Only the desk's
devices: EQ (body), two 2:1 compressors, EQ (presence and air), de-esser; returns `echo` (on the beat, ping-pong, down 6 dB
under the singer) and `room`. The kick's duck of the voice is 1 to 2 dB in club, house and Afro house. The music giving way
around the middle is already the renderer's (`render_mix.ROOM`).

**To use it**, a score's voice track takes `strip` and `sends` from `singer(style)` (the renderer keeps a written strip as
it is). Nothing does that yet: a track without `strip` still gets `devices_presets`' voice chain.

**Against the yardstick** (the lead's measure of one human remix, song 66: its voice against the original's). Song 66 at
128, song 99 at 125, song 100 at 122, `house`, the whole voice; each against the same take untreated.

| dB | 160 | 200 | 500 | 2.5k | 5k | 6.3k | 8k | 10k | 12.5k | 16k |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| the remixer | +3.4 | +2.2 | -1.3 | +1.6 | +2.4 | +3.5 | +3.4 | +4.6 | +4.4 | +1.7 |
| chain, song 66 (tuned on it) | +3.2 | +2.6 | -0.6 | +1.8 | +3.1 | +3.1 | +3.5 | +4.2 | +3.9 | +2.0 |
| chain, song 99 | +3.4 | +3.2 | -0.1 | +1.9 | +3.0 | +4.0 | +4.8 | +3.6 | +4.2 | +1.7 |
| chain, song 100 | +4.7 | +3.4 | -0.3 | +1.3 | +3.0 | +3.3 | +3.7 | +4.3 | +5.4 | +3.2 |

| | remixer (original to remix) | song 66 | song 99 | song 100 |
| --- | --- | --- | --- | --- |
| median syllable under the loud ones, dB | 5.1 to 3.6 | 3.2 to 1.9 | 3.3 to 1.8 | 1.6 to 1.1 |
| quietest quarter, dB | 10.3 to 8.0 | 6.1 to 4.2 | 6.0 to 3.7 | 3.2 to 2.7 |
| peak over average, dB | 13.2 to 12.3 | 13.3 to 11.9 | 13.1 to 11.5 | 11.4 to 10.5 |
| sides against middle, 200 Hz to 2 kHz | -4.0 to -6.4 | -7.9 to -7.3 | -10.8 to -9.2 | -13.4 to -11.2 |
| sides against middle, 2 to 8 kHz | +0.1 to -5.6 | -4.5 to -5.2 | -12.2 to -9.6 | -15.0 to -11.5 |
| level in the pauses against the loud syllables | nearly silent to -20 | -47 to -30 | -47 to -34 | -47 to -43 |
| 5 to 9 kHz in s sounds against the vowels | not measured | -13.0 to -14.1 | -13.1 to -15.4 | -12.4 to -14.3 |

The syllable levels are this page's own definition (150 ms from each onset, loud = 90th percentile), which reads the same
original's spread smaller than the lead's does (3.2 and 6.1 against 5.1 and 10.3; peak over average agrees), so compare the
changes, not the values. The echo and room add side signal. The -20 dB of the remix includes beat that leaked through the
splitter; ours is left drier, and `sends` is the knob. s sounds did not rise on any of the three.

## Breaths, pops, de-esser, stray notes, cuts (board row 9)
Songs 66 (at 128) and 99 (at 125); nothing heard.

| 5 to 9 kHz in s sounds against the vowels, dB | song 66 | song 99 |
| --- | --- | --- |
| split voice, untouched | -12.5 | -12.3 |
| cleaned take | -15.3 | -16.3 |
| **rendered** by the renderer, singer's chain without its de-esser | -7.6 | -8.0 |
| rendered, whole chain | -13.8 | -14.1 |

32 bars each; 62 s frames on song 66, only 9 on song 99.
- **Breaths:** 41 on song 66 (9.9 a minute), 31 on song 99 (6.2). Median from 9 to 16, and from 13 to 18 dB under the
  loud level; none turned down 20 dB or more. **Pops:** 0 and 1 places touched. A test has one made pop and breath.
- **Cut points** (a pause of an eighth at 24 dB under loud; a breath lies under that): 12.6 a minute on 66, 8.3 on 99. Of
  the lead's seven good places on 66, ours has 19.0, 26.25 (26.1), 53.75 (53.9), 80.75 (80.65) and 118.0. At 42.2 and
  96.85 the voice is 15 and 21 dB under loud, so no pause is found there.
- **Stray notes:** none found on 66 (39 held notes) or 99 (93). The correction has run on made signals only.

## A take never loses the singer
An end of a take trims at most the one word or bit of a syllable it cuts (0.45 s at most); a span inside a long phrase
plays and `remarks` says it starts or ends inside a phrase, with the nearest pause. If cleaning and cutting would still
leave a span 20 dB or more under its stem (where the stem is audible), it plays as the splitter gave it, stretched whole.
The test for this found a real hole: at a big tempo change, singing too quiet to count as a phrase was dropped. Song 33
(the ears builder's report of a nearly silent take) was not reproduced on the current code: of all 2, 4 and 8 bar spans
with word timings, only those from bar 31 lose more than 8 dB (15 to 16), being one cut word's tail before six silent
bars. The report probably came from an older join.

## Loops and chops (board row 10)
`voice_loops`: lines run from pause to pause (0.5 to 4.25 bars), so a take of one cuts no word. Where a singer hardly stops
(a long stretch with no usual pause), shorter breaths are used too, never inside a timed word; such a line says so.
Ranked only by what can be read: sung again elsewhere, in a chorus or on the hook, little music leaking round it, a steady
pitch where it would be chopped, sits in 1, 2 or 4 bars, starts on a beat or its "and", sung strongly. Among lines within
0.5 of the best left, the hook goes first, then what returns most. Each says how often it returns and, with words, whether
it is whole sentences or a piece of one. Missing words lower no line.

    python -m djai.lean.producer.voice_loops SONG_FOLDER [--no-words]

No listening model orders or judges anything (it failed as a judge); `heard` only counts how many words it made out.
**Shapes:** whole then halved (halved only at a pause), straight (sings on 16 bars), call and answer (one sung bar, one
free, A A B C), every 8 bars, turn (bar 8 of an instrumental drop), pickup (the bar before it), answered by the hook (the
song's own melody, else a recorded instrument; never a synth), chopped syllables, held word, build (4, 8 or 16 bars, two
variants). `lower` adds a copy 3 to 5 semitones under. A one-bar piece starts on a beat (first syllable within 0.12
beats) or is not used (`on_beat(song, a, b)`, for anyone else who picks cuts). It does not look at drum leftovers. The one-bar shapes follow released remixes
(`docs/research/producer/BUILDS-AND-DROPS.md` on the production branch).

**First line on the hook or chorus**, six songs (41, 57, 66, 69, 99, 100): 6 of 6 now; 3 of 6 with the first ranking,
4 of 6 before the shorter breaths. Song 57 (hardly stops) had no line at all before them; 69 offers three, not five.
The folders have no words, so "chorus" is read from loudness alone.

**Against released remixes** (the lead matched which of the singer's bars each one used):

| song | what the remix used | in our best five |
| --- | --- | --- |
| 66 | single bars at 29, 76, 78 and 79.6 (counted from 1) | 29 yes; the other three no |
| 99 | seconds 23.5 to 54 (build), 56 to 113 (first drop), later 172.6 to 266 | 5 of 5 lie in them, but they cover much of the song |
| 100 | 38 to 68 s (first drop); a piece at 1.3 to 3.3 s turned out to be an instrument, not voice | 1 of 5 |

The remixers often take single bars; the best five favour lines of two to four bars. The one-bar shapes pick their own pieces
(`pieces`), which on these three songs are not the remixers' bars either (66: 90, 83, 91). Three songs do not make a rule.

## Vocal plans (DJAI-716)
`voice_plan` reads every line between two pauses (a long stretch with no usual pause is also cut at short breaths, never
inside a timed word), marks the weak, buried, unpitched and repeated ones, and proposes plans: **A** every line once,
**B** a radio cut (at most 4:00) with as much singing as fits, **C** the shortest radio cut that still holds 70 %. Lines
keep the song's order. Chorus lines are sung on the first drop; the later drops are another thing (one sung bar, one
free), unless a radio cut cannot fit so; a section that sings loops nothing; the loops of the drops and builds differ. B is
the usual choice, C the short one. Where 70 % cannot fit 4:00 the plan says so with its bars. **The share** is sung time heard against
sung time of the song, a line that comes back counted once (`share`; the checks should read this one, not a count of
lyric lines). The reading (half, own, double) is the one nearest the singer's own speed, faster counting double.

Shares and lengths of each plan are in the fault table below. All pass `score.check` and render with no remark from the
renderer. With both drops singing, B on 66 holds 82 %; the differing second drop costs that. A second drop of 8 bars is
used where 16 do not fit.

**The two build-ups differ** (the gate's `builds_differ` measure, the four bars into each drop, 2.5 dB needed): with the
same plain kick, hat and clap under both, 5.1 and 5.2 dB on 66 (plans A, B), 5.6 and 5.9 on 99. Voice alone 6.7 to 12.2.
This is not a full remix; the producer's drums and effects are not in it.

These folders have no words and their section labels come from loudness alone, so a folder with words will split and
place the lines differently. A repeat is found by its pitches, so a rapped or changed repeat is missed and then counts
twice (1 repeat of 47 lines on 66 is probably low).

## Faults of the plans on the rendered voice (`voice_plan.faults`)
Each plan rendered by the desk at 125 BPM, voice only, with the singer's chain (`fragments` puts it on the voice track).
Clicks are the remix check's own reading (`file_check.spike_scores`, limit 28) within 10 ms of every cut. "Off" is where
a take's first syllable lands against the plan's place (what the stretch moved it plus where it lies on the track), median
/ 90th percentile, by matching loudness shapes; it is read before the compressors, which change the shape and not the
place (on the processed audio the same audio read up to 53 ms early). "Spread" is the widest level difference between the
takes of one section, on the rendered voice.

| song, plan | share, bars | clicks (worst) | breaths cut | ends in singing | off, ms | spread, dB | jumps over 3 dB |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 66 A | 95 %, 208 | 0 (4.7) | 0 | 0 | 0.0 / 0.0 | 2.4 | 0 of 14 |
| 66 B | 74 %, 124 | 0 (4.7) | 0 | 0 | 0.0 / 0.0 | 2.5 | 0 of 14 |
| 66 C | 70 %, 120 | 0 (4.7) | 0 | 0 | 0.0 / 0.0 | 2.5 | 0 of 14 |
| 99 A | 100 %, 208 | 0 (2.8) | 0 | 0 | 2.0 / 4.0 | 3.0 | 0 of 14 |
| 99 B | 76 %, 124 | 0 (2.8) | 0 | 0 | 1.0 / 4.4 | 2.9 | 0 of 10 |
| 100 A | 100 %, 176 | 0 (4.0) | 0 | 0 | 1.5 / 5.5 | 0.4 | 0 of 10 |
| 100 B | 81 %, 116 | 0 (2.4) | 0 | 0 | 2.0 / 8.0 | 0.4 | 0 of 9 |
| 100 C | 71 %, 108 | 0 (2.2) | 0 | 0 | 2.0 / 8.1 | 0.7 | 0 of 7 |

99 has no plan C (it would not be shorter than B). How each is held:
- **Level:** clip gain on each take, before the chain, from each line's level as it leaves the chain, all lines together
  (at most 6 dB up, any amount down). A line that stays under its section with all 6 dB is left out where 70 % allows.
- **Breaths:** neither a cut point nor a trimmed line end falls inside a breath.
- **Timing:** where `take` stretches a voice whole and the engine moves its first syllable by 6 ms or more (26 ms seen on a
  piece of 100), the take is cut that much over, so it lands on its place. This is in `take`, so every take has it.
- **Length:** a radio cut that would keep over 82 % drops lines and gives its first build 16 bars (100 B).

**What the share counts:** sung seconds, not lines or words: the share of the singer's sung time in the song that is heard
in the remix, each repeated line counted once however often it is sung.

Every drop has its own build of 8 bars or more, and the first drop holds a line of the hook or chorus in all eight plans
(the tool says so if one does not). The breath and syllable finders miss soft ones, and none of this says how it sounds.

## What comes out of the whole chain (`voice_out`)
    python -m djai.lean.producer.voice_out SONG_FOLDER SCORE.json
    python -m djai.lean.producer.voice_out --finished MIX --voice VOICE [--rest PART ...] [--original-voice V --original-rest PART ...] [--places P.json]

Plays the remix's singer alone and the rest at the finished mix's levels (or reads a released file's split parts) and
reads, line by line: words over the rest (an index in the manner of ANSI S3.5, judged over a verse or chorus: under 0.43 a
fault, under 0.50 a remark), s sounds (rise over the song's: over 5 dB a remark, over 7 a fault; against the vowels over
+1.5 dB a fault), and with a score also echo under a first word, cut or doubled breaths and drop takes cut through singing; a take's bad end counts
against the one line at it (every line of the take once carried it), and a loop's own breath is not one heard twice;
dead starts and stops everywhere. It names the three worst places and whose hand mends each. The checks call
`voice_out.measure(score, material, full)`. `--over A B` (or `over_words`) names the backing track and third octave that
cover the words between two remix bars.

**Takes are laid with their fades outside the words** (`voice.laid`, used by the renderer's `_play_takes`): the song is read
15 ms before a take and 45 ms past it where nothing else sounds there, and laid that much early; a take that starts in
sound gets a 3 ms fade, else 12 ms in and 45 ms out. A one-bar piece is offered only with quiet round both cuts
(`voice.cut_clean`).

The margins are cut from the same stretched audio as the take, so its words sit to the sample where `take` puts them (a
first version stretched the wider piece afresh and moved them; a test now holds it). A stand-in song or reader gets its
plain take. Not yet re-read on the takes of the real drafts.

**The hook's places, cleanest first** (`voice_loops.hook_order(material, places=None)`): every place of
`material.hook_places("chop")`, whole and bar by bar, ordered by old drums left, on the beat, how the start is cut
("faded": a syllable begins within 0.12 beat after it, and the take fades in over that), how the end is cut. A piece
sung under 30 % of its length ranks after the sung ones (a build that looped such a bar of 66 read 0.26 to 0.40). Each
piece also carries `pause`, the song bars of the singer's pauses round it, for a take that must begin and end in silence. A picker
tries them in this order, never only the first; its `fade` goes on the take. Song 66: 117-118 first, then 113-115.

**Sharp records** (`voice_chain.tame_s`, inside `held_s`): while a take's s sounds stand more than 1.5 dB over the vowels
(`voice_out.S_OVER`) one more gentle de-esser goes before the room, two at most. Song 41's own voice stands +9.6 dB
(middle of 18 lines); the usual chain leaves +3.3 and 14 lines over; with the rule -1.0, none over, take level changed
under 0.8 dB. Lisp guard, the s sounds over the line's own level (middle / lowest line): 41 -1.7 / -5.5 before, -6.0 / -9.8
after; songs 66 and 100, where the rule adds nothing, -11.7 / -17.2 and -15.2 / -18.9. Read on takes through the strip,
not on a full render; nobody has heard it.

**Where the chain raises an s** (`voice_chain.ease_s`, inside `held_s`; 2 January, not heard): where a sung line's s sounds
come out of the strip more than 3.5 dB over the record's own (the sends and the master add up to 4 more), one gentle
de-esser (range 3) goes before the compressor. Only what the chain raises is a fault: the reading (`voice_out`) no longer
faults an s as sharp as the song itself. Sorted on three remixes' singer tracks alone (their master, no beat): song 41
amapiano 13 s places, 41 club 1, none raised by us, none left; song 66 club 2, both ours (+8.2 dB, +5.3), now one remark.

**Short pieces** (`voice.piece_end(song, a, long)`, `voice.cut_clean(song, a, b, fall=True)`): a piece may stop in a gap or
where a vowel dies away (6 dB under its own peak, still pitched, no new syllable), and `take` fades 20 ms there when the
piece is a bar or less. A consonant closing that word is lost. On dense song 100 the clean starts are the limit, not the
ends: 7 syllable starts within 0.12 beat of a beat; pieces of a bar: 1 with gap ends, 3 with falls.

**The s-sound hold** (`voice_chain.held_s`, run by `engineer.improve`) also reads a singer's track that writes no strip,
through the chain the renderer gives it (the style's finish, else the role's usual one, its de-esser dropped because
`take` has tamed the s sounds). On made audio that chain's compression raised the s sounds 5.7 dB against the vowels;
held, about 0. A strip is written only where the rise passes 5 dB. Not re-measured on a song.

**Five released remixes** (the lead ran it on the lead's own machine, split by our splitter): lines 0.24 to 0.89 over the
rest, stretches' middle 0.43 to 0.63; s sounds up to 7 dB over the song's and to +1.1 against the vowels; no dead edge.
The limits above come from these: few files, one splitter, limits and not laws.

**Craft's full draft of song 66** (`draft-66-1eb49141.json` on the craft branch, code 1eb49141): 49 lines, words over the
rest 0.79 in the middle (the song 0.63), no fault of words or s sounds, no echo, no breath. One fault: at remix bar 128
(song bar 34.875, a one-bar piece of the drop) the voice starts or stops dead. Its three weakest lines still read 0.63 to
0.67. Nothing was listened to.

What covers the words there (read on the dry tracks, so the index differs a little): build 2 (remix bars 120 to 124), worst
at 5 kHz, voice 2.8 dB under: the tight clap holds 42 % of what is lost (0.58 to 0.69 without), the music bed 30 %. The
drop at bar 124, worst at 2 kHz, voice 7.9 dB under: the clap 67 % (0.62 to 0.81 without), the kick 20 %.

**Afro house draft of song 99** (the singer's tracks only, so words over the beat are not read): a one-bar chop of song bar
103.875, used 7 times, starts and ends mid-word and off the beat (dead starts and stops, cut through singing in drop 1);
one line of s sounds up 6.5 dB (a remark). Craft's own 99 was not there yet.

**Lines outside this part's files:** `agent.py` (the agent builder's wrappers on train 2) calls `voice_plan.tool` and
`voice_loops.tool`; `render.py` passes the remix's
tempo to `voice.chop`, so that a chop's beats are the remix's and loops stay on the grid.

**Song 100, house, the style's own run** (2 January 2027; measured, not heard): 36 lines, words over the rest 0.82 (the
song 0.75), s sounds -1.9 dB against the song's, no fault or remark. The one weak section is the sung drop, bars 49 to 65:
0.63 (the song 0.68), lowest line 0.57; the drop's piano chord body, written 9 dB up, is 71 to 75 % of what covers him
(800 Hz to 2 kHz). The laid words sit where `take` puts them: 10 takes, 0.00 ms, no sample differs.

**Song 99's phrase and breath faults** (afro house run, 8c885a3e; 2 January, not heard): 35 + 4 as that version read
them; 2 + 0 after the fixes. The rest were the reading (every line of a take for one end; a build loop's own breath) and
`take`'s 3 ms fade where a loop starts in the vowel before (it now fades in up to its syllable, 60 ms at most). The two
left are takes that end mid-singing, picked by the draft.

## What phrase fitting can and cannot do
Song 100 (dense singing, no word timings), the plan over the whole song at each speed (speed = (remix bpm / song bpm) /
stretch); no audio was judged.

| speed | sung time over 12 % off its own speed | silent holes inside lines, median (worst) | syllables off their musical place, median |
| --- | --- | --- | --- |
| 0.62 | 9 % | 0.78 s (1.3) | 0.30 s |
| 0.72 | 10 % | 0.42 s (0.8) | 0.17 s |
| 0.80 | 9 % | 0.23 s (0.3) | 0.08 s |
| 1.20 | 95 % | none | 0.02 s |
| 1.47 | 98 % | none | 0.02 s |

**Re-placing helps only when the song is slowed.** When it must go faster there are no gaps to give: every phrase must be
over before the next begins, so the words run at almost the full change. So a song of 66 to 98 BPM goes into 108 to 117
with `stretch` 2 (speed 0.55 to 0.89), one of 131 to 195 with `stretch` 1, and below about 0.8 the lines come apart.
Keeping whole lines at a faster reading is not possible by placing alone; the producer would have to leave lines out.

## What the numbers cannot tell
- None of them says how it sounds: not whether the words are clear, the stretch audible or the singer still themselves.
- Spectrum and envelope differences are against the untouched voice; a small number can still hide phasiness, and "0 dB"
  is not reachable (an unchanged pitch already measures about 0.6 to 0.9 on the envelope).
- Onset figures see only syllables whose start the finder hears; distance to the grid cannot tell a wanted push or drag
  from an error.
- Pitch error says the harmonics sit where asked, not that the note is in tune with the new music.
- Word endings rest on transcription times that are themselves off by up to a few tenths of a second.
- Four songs of one store; no claim for other voices.

## Word times
Folders made with `sections=False` (all of mine, and `deck --no-sections`) have no `words.json`: that option skips the
hearing. Without words an end of a take silences 0.45 s at most (the join's 40 % of a phrase is gone). Separately, on this
machine the set-up before the session (`tools/ops/setup_env.sh`, its `snapshot_download` line) had left the Whisper
snapshot without `model.bin`; why, I cannot tell. The same call run again fetched it. Whether a `sections=True` build on
such a machine ends up without words was not tried.

## Limits
- Words are a transcription: its times are rough, and it missed up to 31 % of the sung time of one song.
- The syllable finder is the same one that places and measures; it cannot see what it misses.
- A phrase split "before a syllable" (legato, no words) can fall inside a word.
- Leftovers that are as loud as quiet singing, or lie under the singing, are not removed.
- The cleaned voice of a whole song is kept in memory per song and part (about 80 MB).

## Missing
Listening. Lead and backing parts (the song folder has none). A breath finder (breaths within 0.18 s before a phrase stay,
others are gated with the rest). Comparison with the booth's FFmpeg R2 on the same voices.
