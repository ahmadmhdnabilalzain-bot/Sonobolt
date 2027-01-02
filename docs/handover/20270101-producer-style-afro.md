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
| check faults | flam, tone, peaks, motif | none | old drums, pitch clash, tone | flam |
| standards out | peaks, attack lost, lead, verse | verse 4.39 (1 to 4); drops -11.34 LUFS (warning) | attack lost, lead, verse, 63 Hz | drop over build 1.93 (3); voice under music -0.04 dB; 63 Hz +0.02 dB |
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

## Missing
Listening. A check with the producer's own renderer when it exists. Measured stem balances and loudness of real records (the
balance is our judgement, the loudness is quoted).
