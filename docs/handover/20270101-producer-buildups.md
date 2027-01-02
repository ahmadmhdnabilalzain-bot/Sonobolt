# Producer: build-ups (1 January 2027, DJAI-683; board row 4)

**State: implemented and measured on one song. Nobody has heard any of it.**

## What there is

`src/djai/lean/producer/buildups.py`, and one tool for the agent, `build_up(from_bar, bars, style, key, kind, voice_bar,
tune, chords, not_like, seed, ..., beat)`. It returns the tracks, effects and chops of one build of 4, 8 or 16 bars. The two old
worked examples (`worked_buildup`) are gone: they stopped the beat and cut to silence.

- **Nine driving kinds:** `snare`, `hand_drums`, `toms`, `chord_pulse`, `swell`, `riff`, `loop`, `held_word`, `tease`.\n- **One quiet kind:** `widen_then_alone` (below).
- **The beat is the score's own** (`beat`: its drum tracks with their sound, level, values, swing and pattern; hits too).
  The kick sits 9 dB and the hats and percussion 6 dB under the score's level, the clap at it; of a section's patterns the
  last one of 2 bars or more is carried on, so a one-bar fill is not; the snare roll and the thrown hit play the score's
  clap. Without `beat`, the style's kit plays a plain pattern. Only the pieces the score plays are played.
- **No bass** (style-house's remix of 100 showed its bass refused beside "bass_line"): the build writes none, and answers with `section_why`, "no bass: ...", for
  the section's `why`, which is what the club rules ask of a build without one. Where a score says `"bass_line": true`, the
  studio writes the song's line unless that `why` says "no bass".
- **In every driving one:** kick, clap and hat run on, quieter than in a drop; the kick's high-pass climbs 120 to 180 Hz;
  the song's own "music" runs underneath (`music_bar`), compressed, high-passed with the kick and lower in the
  hole; the body stops at the hole (half a bar in a 4 bar build, else one bar).
- **Off the shelf, three or four a build:** noise riser, pitched riser, reverse hit, reversed voice, falling sweep, echo
  throw, growing room, climbing roll, sub drop, crash, impact.
- **Afro house and amapiano:** no snare roll and no impact unless asked; three effects.

The producer ends its own drum tracks and bass where a build begins.

**Only the song's own chords** (the lead's decision): `chords` are those the song has at those bars, moved to remix bars
(`chords_under`). Without them a build writes no chord, `chord_pulse` and `swell` are not to be had, and without
`music_bar` either there is no bed and no quiet kind. Where chords change often a build is more than the agent shows of one
tool, so `build_up` hands it over in pieces (`piece=2`), which lose nothing.

## For the checks builder

`buildups.builds_in(score)` reads a score's builds back from their `why` marks; `buildups.need_different(a, b)` gives None,
or the fault in words: the same kind twice, or more than half of the ingredients shared. Nothing calls them yet, so a score
with two equal builds is not refused yet.

## Measured

Each kind, 8 bars, swapped into a whole remix (`render_demo`) of store songs **99 / 66**, so that it lands in a real drop,
over the song's own music and with its own chords; master asked for -14 LUFS. `buildups_judge` does it.

| kind | bass under the drop's, dB | 500 Hz–2 kHz rise, dB | tone centre, start→end, Hz | level swing, dB | hole, dB | drop over build, dB | checks `builds` |
|---|---|---|---|---|---|---|---|
| **released remixes** | 7 to 33 | 3 to 5 | about 300→1600 | 2 (board: 3) | a choice | 3 to 17, mostly 4 to 7 | |
| `snare` | 21.3 / 20.9 | -0.3 / 4.6 | 719→3387 / 844→4268 | 2.7 / 3.5 | -4.9 / -2.6 | 4.7 / 5.9 | ok / ok |
| `hand_drums` | 19.8 / 20.0 | 2.5 / 5.7 | 499→870 / 505→943 | 3.8 / 4.3 | -3.7 / -2.4 | 4.1 / 5.0 | ok / ok |
| `toms` | 18.5 / 18.2 | 0.0 / 5.2 | 405→2150 / 368→2748 | 2.6 / 3.0 | -6.0 / -3.5 | 4.3 / 5.3 | fault / ok |
| `chord_pulse` | 20.1 / 19.7 | 1.4 / 5.7 | 448→853 / 418→999 | 2.8 / 2.3 | -3.8 / -1.4 | 4.2 / 5.5 | ok / ok |
| `swell` | 19.5 / 19.5 | 0.8 / 6.1 | 444→636 / 410→809 | 2.4 / 2.6 | -4.3 / -1.4 | 4.1 / 5.3 | ok / ok |
| `riff` | 21.2 / 21.0 | 0.0 / 6.5 | 435→2137 / 394→2317 | 3.3 / 4.4 | -4.0 / -2.5 | 4.7 / 5.5 | ok / ok |
| `loop` | 21.7 / 22.2 | 0.1 / 1.3 | 452→1929 / 489→1889 | 4.2 / 4.4 | -2.1 / -1.2 | 4.4 / 4.7 | ok / ok |
| `held_word` | 21.1 / 20.1 | 1.0 / 3.4 | 437→731 / 371→611 | 4.4 / 4.6 | -1.5 / -0.5 | 4.2 / 4.6 | ok / ok |
| `tease` | 18.3 / 18.6 | -1.5 / 4.1 | 439→611 / 436→640 | 4.6 / 5.2 | -4.8 / -3.7 | 4.0 / 4.5 | ok / ok |
| `widen_then_alone` | 12.3 / 16.8 | -2.6 / 1.8 | 629→1067 / 581→737 | 4.5 / 1.7 | 0.4 / 3.0 | 8.1 / 10.1 | fault / ok |

The checks' two faults (both on 99): the level falls 4.9 dB (`toms`) and 3.5 dB (`widen_then_alone`) before the hole.
`need_different` passes the pair `chord_pulse` + `widen_then_alone`.

In range everywhere: the bass out before the drop, and the step into the drop. Out of range, and left so:

- **Level swing** over 3 dB in `hand_drums`, `loop`, `held_word`, `tease`, `riff` (and `snare` on 66). It comes with the
  song's own music and sung phrases under the build; harder compression would flatten them.
- **Tone**: several builds end darker than 1600 Hz and `snare` far brighter; the start is high where the bass is out from
  the first bar. The 300→1600 reading was taken before it was known that released builds have no bass.
- **500 Hz–2 kHz** does not rise on 99 in most kinds: the song's music there does not, and the build adds little in that band.
- **The hole** is shallow where the bass is already out. A last-bar fall is a choice, not a rule.

Tone centre is my spectral centroid (power-weighted).

### Songs 95 and 123 (the same measure, the chooser's style: reggaeton for both), 2 January

Taken at 17a2ee0a: no bass of the build's own, the style's kit (no score beat was given). Each cell is **95 / 123**.

| kind | bass under the drop's, dB | 500 Hz–2 kHz rise, dB | tone centre, start→end, Hz | level swing, dB | hole, dB | drop over build, dB | checks `builds` |
|---|---|---|---|---|---|---|---|
| `snare` | 23.4 / 24.3 | 4.3 / 2.6 | 525→2189 / 743→2220 | 3.6 / 4.2 | -3.9 / -3.5 | 5.5 / 6.1 | ok / ok |
| `hand_drums` | 23.5 / 24.2 | 4.8 / 2.8 | 391→1036 / 548→1093 | 3.4 / 4.2 | -4.2 / -3.9 | 5.7 / 6.2 | fault / ok |
| `toms` | 19.5 / 20.3 | 4.2 / 2.9 | 308→1323 / 430→1407 | 3.5 / 3.8 | -4.5 / -4.1 | 5.2 / 5.6 | ok / ok |
| `chord_pulse` | 23.4 / 24.2 | 5.3 / 2.9 | 334→1039 / 486→1133 | 3.2 / 4.0 | -3.4 / -3.0 | 6.0 / 6.5 | fault / ok |
| `swell` | 21.9 / 22.8 | 5.1 / 2.9 | 328→956 / 485→1046 | 3.4 / 4.2 | -3.5 / -3.1 | 5.2 / 5.8 | ok / ok |
| `riff` | 23.2 / 24.1 | 5.1 / 2.7 | 328→1435 / 484→1625 | 3.4 / 4.3 | -3.9 / -3.3 | 5.3 / 5.8 | ok / ok |
| `loop` | 24.7 / 25.8 | 2.6 / 1.3 | 374→1744 / 513→1383 | 4.8 / 3.9 | -2.1 / -2.7 | 6.0 / 5.8 | fault / ok |
| `held_word` | 23.9 / 25.1 | 2.3 / 1.7 | 374→1353 / 518→1179 | 4.5 / 4.2 | -1.3 / -1.6 | 5.4 / 5.3 | ok / ok |
| `tease` | 20.3 / 20.8 | 3.7 / 2.4 | 334→951 / 484→917 | 4.4 / 5.5 | -5.1 / -5.1 | 5.1 / 5.4 | ok / ok |
| `widen_then_alone` | 14.4 / 14.8 | -2.8 / 2.7 | 508→445 / 1116→928 | 2.9 / 2.6 | -0.3 / 0.8 | 8.3 / 7.8 | fault / ok |

The four faults on 95 are the level falling 3.0 to 4.1 dB (limit 3), which the newer checks (`b5ef665f`) hold as worth a look.
In range on both: the bass out before the drop and the step into the drop. Level swing is over 3 dB in nine of ten kinds,
more than on 99 and 66.

## Every check over every offered build (2 January)

`buildups_judge SONG OUT --offers [--style a,b]` takes each build the proposer offers in each style, renders the trial
remix with it and without it (a plain beat in those bars), and reads every check line, `score.check` and the style rules.
The trial is 4 bars of verse, the 8 bar build and an 8 bar drop; each style's drum section is its first pattern of each
family on its kit.

**The final run: songs 66, 99 and 100, six styles, two builds each, 36 offers** (train 3 merged, 34be4695, and the
three styles of song 66 that had too few builds were run again at be112978):

| what the run said | in how many of 36 | what it is |
|---|---|---|
| nothing | 16 | |
| `kick_sound` | 17 | the kit kick's note or click does not fit; the trial without a build faults it too (checked on 66 and 100, on the earlier code). The thinned kicks of a build also move this reading, as the trial has as many of them as drop kicks |
| `flam` at bar 13 | 2 | the song's own music in the trial's drop, not the build (song 99) |
| `energy_hits` | 2 | the quiet build: 8 bars with no beat out of 20, against the whole song |
| `old_drums` at bar 1 | 1 | the song's own music in the trial's verse |
| style rules, `score.check` | 0 | |

Found by earlier passes of this run and fixed: a club build lacked the silent end its rules then asked (train 3 has since
dropped that ask; the build writes a silent last beat only where a style names `build_bars`); the song's music under a
build brought old drums (2 to 3 % of a take, heard as a flam; clean without the build); the printed `build_up` call left
out the key and the chords; the quiet build on a pad broke the club's "new chords only in the drops"; the proposer ran
every style rule on each trial, which re-plans every style's form (467 s for one trial on song 66, a whole call now
79 s); it refused a fall of level that the checks only remark on (4.5 to 10 dB), which left three styles of song 66 with
one build or none.

**What the proposer does now.** It refuses what the `builds` line, the old-drum lines or the style rules refuse in the
build's bars. Old drums: the same kind is tried on the chords alone; new chords refused: with no bed at all.

## What the proposer does since 2 January (the lead's and the style builders' requests)

- **Never under 8 bars**: `build_up` and `builds` make 8, 12 or 16 (the owner's rule). The voice builder's loops tool
  (`voice_loops.py`) still offers 4.
- **Never fewer builds than asked**: every kind at the asked length, then the three nearest with 16 bars (where there is
  room) and with other effects; if none passes, the nearest is offered with `fault` naming what is wrong.
- **Two more kinds, 16 bars** (the amapiano builder's shapes, without their log drum): `climb_shaker` and `climb_hats`.
- **Given `remix=`** (the producer's own score, no builds in it): one build for every build section, each at its own length,
  the song and sung bars under it read from the takes, judged inside that remix around the build (old drums, the `builds`
  line, level and step, the style rules). A third build may share a low-end shape, never a kind.
- **Given `builds=[(from_bar, bars, song_bar, voice_line), ...]`** (what craft's draft passes): the same short trial remix,
  one build for every entry, as long as its section (8, 12 or 16; a shorter section gets 8 into the same drop), each held
  2.5 dB unlike the one before it by the gate's sound picture of the four bars into a drop, `fault` where it cannot be had;
  at most 3 trials a place and 6 a call, each place having one; counted, not timed, so that the same song drafts the same
  score on a busy machine. Nothing is judged inside the draft's mix.
- **One tonal layer** where the style says `build_tonal_layers = 1` (club, from train 5): of the bed's pad, the kind's chords
  or riff and the pitched riser's tone, one stays; the song's own takes are not counted.
- A late song bar is held inside the song; a kind that cannot be tried is left out alone.
- **Mono**: riser, downlifter, impact, crash and reverse (`risers.py`) lost up to 11 dB of a third octave in mono; each
  side is now one shared sound plus a small part of its own, under 1 dB in every third octave
  (`test_lean_producer_risers_mono.py`). The pitched riser tone and the swell are narrowed (`width`): 1.2 and 2.2 dB
  before, 0.9 and 0.8 after, measured on song 99.
- **Not taken: bus filter moves** for the lows leaving. The build's beat and bed are its own tracks, so a filter on each
  does what one on a bus of them would; a bus would have to be merged by every caller.

### `builds=` in craft's draft (2 January, train 5 with craft's draft)

| draft | build sections | kinds | largest fall inside each, dB | empty bars | call, s | whole draft, s |
|---|---|---|---|---|---|---|
| 66 club, 45b0eba7 | 8, 12, 12 | snare, chord_pulse, hand_drums | 0.1, 5.5, 2.1 | none | 132 | 421 |
| 66 club, 423ea305 | 8, 12, 12 | the same | not read | | 133 | |
| 99 afro_house, 193711d1 | 8, 12, 12 | toms, chord_pulse, swell | 0.6, 3.2, 3.0 | none | 144 | 521 |
| 100 house piano, 8d0c1e35 | 8, 8 | snare, hand_drums | 1.3, 2.0 | none | 51 | 232 |

No fault named in any. Each run had another beside it, one thread each, so the times are not a lone run's. The draft's
limit is 420 s. The last bar before each drop stands 2 to 8 dB under the bar before it.

## The quiet kind

`widen_then_alone`, after the owner's sixth example as the lead measured it: no beat; the song's music (or its chords) opens
wide under a soft rising noise; in the last bar it narrows, loses its lows, and the sung line stands alone. It needs the sung line. Chosen for a second
build when `not_like` is a driving one. On songs 99 and 100: level holds within 1.2 dB, the drop is 8.0 to 8.1 dB louder; on
99, side against middle goes -11.8 to -7.6 dB then -17, lows thin 1 dB and then 8 more, the top rises 9 dB. **Far narrower
than the example** (-2 to +1 dB) and its top rises more than the example's 3 dB.

## The sung line

`loop`, `held_word` and `tease` take the line as `voice_line` [from, to] in song bars (the voice loops tool offers them) and
bring it back every 2 bars, then 1, a half, a quarter, opening and with more echo and room toward the hole.

## Turns

`turns.turns` (tool `section_turns`) gives every other border between sections one small mark: a fill, a falling sweep, a
reverse hit, an echo on the last word or one empty beat, never the same twice in a row and never over a sung word.
`turns.bare_borders(score)` names the borders with nothing; nothing calls it yet.

## The listening test: void, and the last of its kind

The lead asked an AI listener about ten kinds on song 66 beside three released passages and the build the owner refused
(last 4 bars of each build and first 4 of the drop; 92 answers). By rules fixed before, the set is **void**: the second clip
was chosen 73 of 92 times (79 %, limit 65) and no kind beat the refused build both ways round (7 needed). It is no evidence
for or against any kind. The listener also times out over about 40 s of sound. The listening path is out of `buildups_judge`;
do not spend on one again. What decides: the released ranges, then the owner's ear.

    python -m djai.lean.producer.buildups_judge SONG_FOLDER OUT [--kinds a,b]      # figures and one wav a kind

## Decided by the lead

The lead read all seven released remixes bar by bar (18 drops): **the bass is out before every one**, 2 to 30 bars (median
8), 7 to 33 dB under the drop; the whole build lies 3 to 9 dB under the drop; treble over 5 kHz rises in six of the 18 and
is level in the rest. So `build_up`'s `lows` is **`early`** (out for the whole build, the default), **`late`** (the last two
bars: a short or second build, and the quiet kind) or **`stays`** (only with a reason). A last-bar fall and true silence
(for a beat, at most a bar) are choices. The owner's rules: not under 8 bars without a reason, not dry, things that grow,
the first build unlike the second. Chords in a build are the song's own there.

`section_turns` also gives `bass_out`: one bar without bass every 32 bars of long singing, and at the 8th bar of a long
drop (the turn, where the voice builder's "turn" line goes), with the `bass_highpass` moves that do it.

`style_rules` (train 3) asks no silence at a build's end; it still allows new chords only in drops.

## The proposer, and craft's score of song 66

The agent's tool `builds` renders candidates over the song's own bars and offers only those that pass: no fault in the checks'
`builds` line, no fall over 3 dB inside the build, 3 dB or more under its drop; a pair, the second unlike the first.

Proof on craft's tool-only score (`637e0ef1`), checks of `70144b9d`:

| | build 1 | build 2 | `builds` |
|---|---|---|---|
| before | 4 bars (68–72), dry, 1.7 dB under its drop | 4 bars (113–117), dry, 2.6 dB under | fault |
| after | 8 bars (64–72) `hand_drums`, 3.1 dB under | 8 bars (109–117) `widen_then_alone`, 2.6 dB under | no fault; worth a look: level falls 7.9 dB in bar 71, the hole |

The four bars each build gained are the last of the sung chorus before it (64–68, 109–113); the singer carries on into the
build. Build 2 stays 0.4 dB short of 3: its level is the singer's (the build's own parts 6 dB lower change nothing), so it
needs a drop a little louder or the voice a little lower there.

**The same score on train 3** (2 January, 34be4695 merged with it; asked for again on the lead's word). The proposer was
given craft's own drum tracks as `beat` and offered `hand_drums` (64–72) and `widen_then_alone` (109–117); they were
written into the score, the song's own takes and drums cut where they begin. `builds` is ok. Step into the drop 6.4 and
7.6 dB (3.1 and 2.6 before), level fall inside each 5.8 and 5.9 dB (a remark starts at 4.5, refusal at 10), bass 27.6 and
28.5 dB under the drop's. The 0.4 dB the second build lacked is no longer missing.

## The chord pulse holds the level (2 January, lead's request)

A build's level fell where the song's singer left inside it: the sung line is often the loudest thing after the kick,
and on song 66 the kick's 150 Hz high-pass in the last bar before the hole takes another 9 dB off the kick. The chord
pulse now climbs from -10 to +7 dB, most of it early (it ended at 0). Deepest fall of a bar under the loudest before it,
the hole bar left out, on the drafted remixes: song 66 build 73-85 5.1 to 2.4 dB, song 100 build 37-45 3.3 (with a
straight climb to +7) to 2.5 dB; song 99's chord build reads 2.5, its toms 0.8, song 100's tease 1.8. Song 99's tease
reads 3.3 where the singer pauses (the voice falls 10 dB, beat and bed stay within 1 dB) and is left so.

Redrafted with the final code (the draft itself, not one move changed in an old one), build by build: song 66 0.4, 2.8
and 2.5 dB; song 99 0.8, 2.5 and 3.3; song 100 2.4 and 1.8. All eight were offered with no fault. Implemented and
measured; nobody has heard it.

## Where it misses

- Nobody has heard any of it.
- The balance was set on song 99 and measured on 99 and 66.
- The Afro house and amapiano versions were not measured after the last changes.

## Tests

Whole producer suite on this branch at be112978, with train 3 merged (2 January): 2,753 passed, 112 skipped (no Surge XT
here, and other things this machine lacks), none failed; 66 minutes.
