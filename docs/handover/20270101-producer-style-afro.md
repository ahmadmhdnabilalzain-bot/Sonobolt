# Producer, Afro house style (builder `style-afro`), 1 January 2027

**State: implemented. Pattern positions measured. Nobody has heard anything.**

## What is here
- `src/djai/lean/producer/styles/afro_house.toml`: words, what kills it, tempo and source mapping, swing, 42 drum patterns
  (kick, clap and rim, hats, shaker, hand drums, hand percussion, fills), 5 bass figures, chords with voicings and the maqam
  rules, hook, 4 arrangements (two vocal, one melodic, one tribal; 88 to 120 bars), 6 transitions, balance, duck, sends, width,
  master -8.5 LUFS.
- `docs/research/STYLE-AFRO-HOUSE.md`: the research, sources, how remixes of Arabic and pop songs are made.
- `tests/test_lean_producer_style_afro.py`: variant counts, layers that must not collide, hit positions in two renderers
  (about 10 s).
- The branch contains the `style-club` builder's commits unchanged (`styles.py`, `club.toml`, the example scores, their tests); this part changes none
  of it.

## How it was measured
`styles.problems("afro_house")` returns nothing; their test and mine pass; ruff is clean. Drum machine: 236 hits, worst 0.013 ms
off. Composer renderer: median 0.2 to 1.5 ms, worst 4.0 ms, and the same check goes to 7 to 15 ms median when the swing is wrong.
Limits are in the research page.

## Choices made without asking
- One file, three kinds told apart by `variant` ("vocal", "melodic", "tribal") on the arrangements and on the 15 patterns that
  belong to one kind; the rest serve all three. Which pattern belongs where is our judgement.
- Shaker is role `hats` (it does the closed hat's job); congas, djembe, talking drum, toms and wood are `percussion`.
- `most_stretch` 0.12. Sources of 72 to 105 BPM therefore do not fit (`fits` scores them near 0).
- Arrangements are short enough for the checker's 2:30 to 4:00; real club versions run 6 minutes and more.

## For the lead: what the format lacks (`styles.py` not changed)
1. `variant` now sorts the kinds (done). Still no way to say which patterns are layers of one groove (call and answer); that is
   only in `want`.
2. A pattern carries no swing; which ones swing is only in `[swing] words`. Suggest an optional `swing` per pattern.
3. No triplets and no per-hit lateness in the 16-step notation.
4. `transitions.fx` cannot name a filter sweep or an echo throw (the score's `moves`); they are words only.
5. One balance per role: shaker and hats, congas and wood cannot differ.
6. Every pattern, the bass, the chords and the hook name a sound of the registry (2 January 2027); `want` still says what kind
   of sound was meant.
7. Tempo coverage of the library by every style: `docs/research/STYLE-COVERAGE.md`.

## Tried on a real song
Store song 100, by hand: `docs/proof/PRODUCER-AFRO-SONG100-20270101.md` (score beside it). No fault after six rounds (32 ok,
3 unsure, 1 check crashes); the remix carries the song's own hook; not heard. The style file was corrected by it: sharp-fronted
kick and clap, darbuka for djembe and talking drum, roles for shaker and rim, master -9.0.

## Beside a released Afro house remix (example set 5, board row 18)
The lead measured an Arabic song's released remix (106 BPM remixed at 118). The style keeps its own default; the `arabic`
variant carries the remix's tempo, balance, form and drop groove (steps 4 and 12 empty, bass three sixteenths and a rest), and
the example score is in that variant and form. `club` is the harder setting. Loudness stays at the studio's -10 in `arabic` (one
record is not a pass mark). The example, as of 6abbff2c, rendered on store song 66 with no fault; not heard.

Measured on a short test in the reference's shape on store song 66 (16 bars sung, 16 bars drop), third octaves of the drop:

| | Default style | `arabic` balance, kick 35 Hz, -12 LUFS | same balance, kick 55 Hz, -10 LUFS |
|---|---|---|---|
| rms gap to the released drop | 6.3 dB | 3.2 dB | 5.3 dB |
| drop / sung, LUFS (released -11.8 / -11.4) | -11.2 / -10.8 | -11.9 / -12.1 | -10.3 / -9.8 |
| drop peak over average (released 13 to 14) | 10.2 dB | 11.8 dB | 10.4 dB |

Still outside the reference: 31 to 40 Hz with the kick at 50 to 65 Hz (in G minor no bass root falls there), 2 to 3 kHz by 6
to 8 dB, stereo width from 120 Hz to 2 kHz. The drop groove has not been measured against the record.

## Whole songs 99 and 100 through the tools (2 January 2027)
Rendered and measured, not heard. Builds, takes and levels as follows: builds from the build proposer (daw-survey, 8 bars from
style-club's forms) with the score's own drums; takes from the material tool's `clean_take`, read through each track's
high-pass (170 Hz under the singer, 250 Hz on the hook); where it offers no recording of the riff, the recorded qanun plays the
read riff; where none under the singer, a pad on the song's chords. Before = the first whole-song render of the day.

| | 99 before | 99 after | 100 before | 100 after |
|---|---|---|---|---|
| gate faults | 0 | 0 | lead share | 0 |
| gate: lead over drums | +1 dB (pass) | +8, +7 dB | -1 dB (fault) | +6, +5 dB |
| gate: peak over average | 8.39 (remark) | 12.16 | 9.36 | 10.83 |
| gate: attack / loudest 8 bars | 7.1 dB / -10.0 | 6.8, 7.0 / -10.8 | 5.1 dB / -10.5 | 6.0 / -9.2 |
| check faults | flam, tone, peaks, motif | none | old drums, pitch clash, tone | flam | beat steadiness; ghost hits loose |
| standards out | peaks, attack lost, lead, verse | verse 4.39 (1 to 4); drops -11.34 LUFS (warning) | attack lost, lead, verse, 63 Hz | drop over build 1.93 (3); voice under music -0.04 dB; 63 Hz +0.02 dB | build 2 in mono, later drop |
| room before the kick, all / 120-2000 / under 120 | -1.24 / +0.40 / -2.92 | -1.54 / -0.16 / -4.21 | -0.28 / +0.82 / -1.69 | -0.52 / +0.33 / -3.40 |
| the riff | | its own recording (bars 46-50) in every drop | | the qanun, 90 % of its notes in place |
| hook check | | ok, 7 times | | ok, 8 times |

Left out as unclean: 99 song bars 2-7.5 only; 100 bars 34-48 and 78-82.

Open: drop 2 has no build section in "verses held back" (style-club); 100's flam is the voice chop at song bars 121.9-122.9
(material, forms); 100's drop over build (daw-survey).

Done in the score writer by hand, and a tool should: calling the proposer for a form's build; swapping each take for its
`clean_take` and setting the high-pass; choosing recording or instrument for a drop's lead; the pad where no take is clean; the
bass thinned from eight bars and out in the last four before a drop, and the kick's low body gone before drop 2; each song's
levels.

## Songs from the shared draft alone (2 January 2027)

The draft (`draft.draft`, `afro_house`) and `engineer.mend`, no hand-set value. Run on this branch at b1ad0e8e merged with
the other builders' heads of about 01:50 UTC. Nothing was listened to.

| | 99 | 100 | 66 |
|---|---|---|---|
| loudest 8 bars, LUFS | -8.9 | -10.1 | -10.1 |
| peak over average, dB | 10.3 | 10.4 | 11.0 |
| attack, dB | 7.4 / 7.2 | 4.6 / 4.8 (fault) | 5.5 / 7.8 |
| before each kick: all, 120-2000, under 120 Hz | -1.35, 0.12, -2.93 | 0.31, 0.82, -0.35 | -0.63, 0.13, -2.99 |
| gate | 0 faults | 1 fault (attack) | 0 faults |
| checks: ok, unsure, not measured, fault | 43, 14, 3, 2 | 44, 12, 3, 3 | 46, 11, 3, 2 |
| check faults | singer +2.4 dB over drums in drop 2; old drums in one take | flam at bar 9; tone; old drums in one take | beat steadiness; ghost hits loose |
| standards out | drop over build, later drop, lead over drums | lead over drums, drop over build, loudness (warning), tone, later drop | build 2 in mono, later drop |
| largest loudness step between bars in a drop, dB | 2.3 | 3.9 | 3.8 |
| tune check | 68% of 397 notes (unsure) | 84% of 288 notes | 83% of 501 notes |
| hook heard | 11 times | 10 times | 13 times |

- 99's "old drums" is a false alarm (material: the drum stem is silent there). 66 was run after 99 and 100 on the same code.
- 100's bar steps: drums and bass run through; the voice chop comes every other bar and the mend had raised it 7.6 dB.
  Production changed its lead level for this (a1a7270a); not run again here.
- In all three, the qanun plays a figure under `riff` that is not the sung tune; the lead has since ordered one fallback
  (`hook_part`), which is not in this run.
- The gate's own finder sees no drop in 100: give it the drops from the score. On 99 `gate.loud_figures` fails on a `None`
  inside `mono_thirds_db`; the run worked round it.
- A whole song needs the stages run one by one: `checks.check` passes 10 GB unless run name by name (its `group` holds
  every track at once), and `styles.suits` must be cached or the draft takes hours.

## Two more forms (2 January 2027)

The style now lists style-club's "opens on the hook" and "sung drop, then played drop" beside its two forms. Planned only,
at 123 BPM, nothing rendered: kept lyrics 70 to 76% on 66, 99 and 100; first drop 16 bars (47 s) and 28 bars (86 s) after
the DJ intro; builds of 8 to 12 bars, at least two kinds. 41, 95 and 123 not tried.

## Beat steadiness (2 January 2027)

The lead measured seven released remixes: `pulse` of the loud 16-bar blocks 0.61 to 0.88, the released Afro house one
0.69. Song 66 from the draft reads 0.25 to 0.39. Drums only, its three drop blocks, median:

| drums | pulse |
|---|---|
| as made | 0.32 |
| hats as one repeating bar (first bar of each clip) | 0.41 |
| the same, hand drums 6 dB lower, or left out | 0.40 |
| kick and clap alone | 0.67 |
| kick, clap, hats as made | 0.32 |

So the hats cost it, not the hand percussion. A drummer's own bar repeated is not enough: the bar differs beat to beat.
Then with hits' cure (631b5a06, `groove_maker`), the two drop blocks; onsets at beat, e, and, a (beat = 1):

| drums | pulse | onsets |
|---|---|---|
| as made | 0.32 | 1, .34, .55, .43 |
| with the cure | 0.90 | 1, .26, .76, .26 |
| with the later cure (f00cea17, every sixteenth, hats 4 dB up) | 0.88 to 0.92 | 1, .42, .55, .34 |
| released Afro house remix (the lead's reading) | 0.67 | 1, .74, 1.00, .74 |

The fault is cleared, but the cured beat reads above all seven releases and its in-between hats are far quieter than the
release's. One song; the released figure is one release.
With f00cea17 the e is up to .42, the and is down to .55 and the a is still under .37 in both blocks (.36 and .31).

## Loudness, and the beds that were tried (2 January 2027)

The lead read the one released Afro house remix: loudest 8 bars -11.1 LUFS, drops -11.1 to -12.7, whole -12.4. So the aim
stays -9, but -9 to -11.5 is accepted in Afro house, and loudness is never paid for with the singer or the attack. One
release is thin evidence. The gate now passes Afro house from -11.5 (production's change).

A held pad in the three hook drops of song 99 was tried and not adopted (it was ducked 5 dB under the kick, as the style
ducks all chords):

| bed | LUFS | attack, dB | between the kicks, dB | singer clarity |
|---|---|---|---|---|
| none | -11.2 | 5.06 | -2.46 | 0.595 |
| 4 dB under the singer | -9.4 | 4.41 | -1.5 | 0.522 |
| 7 dB under the singer | -9.6 | 4.48 | -1.9 | 0.543 |

About 1.8 LU gained for 0.65 dB of attack and 0.07 of the singer. One song; nothing listened. The release holds +0.9 dB
between the kicks (the lead's reading); that aim is printed for Afro only.

## Train 6 by the four commands (2 January 2027)

Draft, engineer, play and gate, then `voice_out`, in Afro house, one run at a time. Gate on the finished mix (no stems,
so `lead_share` is not measured there; the play checks measure it on the tracks). One run each; nothing listened.

| | 99 on 8c885a3e | 66 on 8c885a3e | 99 on d90f1dfa |
|---|---|---|---|
| gate faults | 0 | 0 | 0 |
| loudest 8 bars, LUFS | -10.4 | -9.5 | -10.3 |
| attack in the three drops, dB | 9.2 / 8.3 / 9.4 | 8.5 / 6.4 / 8.6 | 7.8 / 8.9 / 8.1 |
| peaks, dB | 10.6 | 9.7 | 10.6 |
| instrument in drop 3 | none | none | none |
| singer over drums from 500 Hz, dB (floor 3) | +2.4, +2.2 in drops 1 and 2 | no fault | +2.6, +2.4, +2.2, +2.7 |
| words clear, remix / song | .74 / .64 | .72 / .62 | .73 / .66 |
| takes in drops cut through singing | 35 (12 of 20 in drop 3) | 48 | 2 (none in drop 3) |
| breath faults | 4 | 11 | 4 |

- `voice_out`'s `phrase` is true when the take is clean. I first read it backwards for drop 3 of 99; the row above is
  the right way round.
- On d90f1dfa drop 3 of 99 is one bar of the song (bar 35) sixteen times: clean ends, clarity .65.
- Also on d90f1dfa: nothing leads bars 99.45-101; drop 1 has -27 dB at 1270 Hz (low edge -25); notes out of key in bars
  83, 86 and 101-102. The breaths are at bars 18.6-21 (build 1).
- Also on 66: the words of build 1 at .34 in bar 21, s sounds up 8.9 dB at bars 89-94.

Why drop 3 has no instrument (read on paper with the newer material code): the figure fails one test only, every pass but
one lies under singing. The draft's sentence gives the agreement share (71 % on 99, 84 % on 66), which passes; that
sentence is wrong. On 99 none of the five recorded places (bars 46-50, 54-58, 77-90, 124-128, 132-136) has a take the
drum check accepts, and a recording is tried only where no voice loop exists. Bars 77-90, the one place without singing,
would be the first to try if the drum reading there proves false.

## Missing
Listening. A check with the producer's own renderer when it exists. Measured stem balances and loudness of real records (the
balance is our judgement, the loudness is quoted).
