# Song 66, first tool-only version (test pilot, train 2)

Score: `tool-only-66.json` (beside this file). Made on a throwaway merge of the builders' branch heads of 2027-01-01, not on
any branch. Every choice below is a tool's or a check's answer; where two tools disagree, the one followed is named.
Measured only: nobody has heard it.

To play it, the agent must expand `"bass_line"` (the bass branch does; see gap A1).

## Choices

| What | Chosen | Whose answer |
| --- | --- | --- |
| Style, tempo | club, 125 BPM (the song's own) | `style club`: 122 to 130, keep the song's tempo |
| Form | "built drops", full, 148 bars | `forms.tool` (the producer cannot call it: gap A2); keeps 71 % of the distinct lines |
| Singer | the form's takes, echo -18 and hall -20 | form; check `vocal_space` |
| Kick, clap | style patterns; kick tuned 58.27 Hz, length 0.42, click 1, level 0 | `style club`; `kick_choice` (its level -6 dropped after the balance check) |
| Hats, percussion | `drum_groove` per section, `adani` layer in the drops | `drum_groove`, `rhythm` |
| Drop lead | the song's recorded hook, song bars 101 to 105, high-pass 170, 2:1, duck 2 dB | `form`, `style club` |
| Chords | the song's own, offbeat stabs in drops 2 and 4, `pad.warm`, attack 10 ms, +6 | `chords`, `style club`, check `pads` |
| Bass | `"bass_line": true`, shape held | `bass_line`; shape after check `pitch_clash` |
| Builds | build 1 `build_up` loop on song bar 91, build 2 `build_up` unlike it; pad bed left out; half a bar of silence; the song's instruments under both | `build_up`, `loops`, checks `style_rules` and `builds` |
| Turns | `section_turns`, seed 3 | `section_turns` |
| Master | -10.5 LUFS | `style club` (the quieter form), `engineer squashed` |

## Result (third render)

Faults: `loudness`, `kick_sound`, `flam`, `pitch_clash`, `builds` (build 1), `chops` (the reverse voice), `motif`.
Gone since the first render: `style_rules`, `low_runs`, `vocal_space`, `gaps`. Each fault left is a gap below.

## Gaps: what stops the producer from doing it alone

Join and agent:
- A1. A plain merge drops wiring: `"bass_line": true` writes no bass (bass vs agent builder), `vocal_plan` is not a tool (voice), `kick_choice` takes no `line` (hits).
- A2. `{"tool": "form"}` answers "there is no tool 'form'", though the club manual says to use it.

Material:
- M1. `words from 1 to 129` answers `[]` (no transcription), and `sung` then returns `[]` without a word. The lines read by sound are there.

Form (style-club):
- F1. A section "plays song" but names no take of the song's instruments.
- F2. Its takes end or begin inside singing (some twenty `studio` lines).
- F3. Build 1 gets the loop twice: once from the form's takes, once from `build_up`.
- F4. Verse and break have no bass; the owner's working order wants bass wherever he sings (`low_runs` -29 and -35 dB).
- F5. Break 1 begins with 1 s of nothing (take at bar 88.57): `gaps` fault in the first render.

Style manual (style-club):
- S1. It names the sounds `pad` and `bass`; neither exists.
- S2. "high-pass 170 Hz" names no device; `highpass` is refused (`eq` has it).

Build and turns (daw-survey):
- D1. `build_up` adds a pad bed that `style_rules` forbids in builds.
- D2. It writes no `silence` for the hole that `style_rules` demands.
- D3. Without the bed, build 1 falls 4.2 to 7.6 dB before the hole.
- D4. Its reverse voice is silent or 18 dB under; its snare roll has 21 % of hits over 25 ms loose.
- D5. `drum_groove` writes levels of -5 and -11 on top of the style's balance: hats 7 to 14 dB under it.

Kick (hits):
- H1. `kick_choice(line=<bass line>)` answers "from 52 to 68 does not lie in bars 1 to 60" for any whole-song line.
- H2. It says no click (-34 dB) with click already 1; check `kick_sound` wants F 55 Hz, it chose Bb 58 Hz. Its level -6 put the clap 6 dB over the kick.

Bass:
- B1. `bass line top` gives `pitch_clash` 40 to 47 %; `held` does not clear it and there is no way to drop the layer.

Checks:
- C1. `loudness` compares integrated loudness (-12.7) with `master.lufs`, which means the loudest 8 bars (-10.53 measured).
- C2. `motif` faults a drop led by the song's recorded hook, the style's first choice.
- C3. `vocal_space` faults a voice with no `sends`, though left out means the style's usual sends.

Other:
- R1. The `adani` layer writes a bus with no compressor (`glue`).
- R2. `flam`: 39 old drum hits in the takes stand 12 to 60 ms beside new ones; no tool takes them out.
- P1. `pad.warm` for stabs is inaudible as it comes (attack 0.6 s).

## Second round: on train 2 at `b3d58c29` (interim)

Score: `tool-only-66-train2.json`. Played with the branch as it is, no merge of mine. Not yet in it: the newest build-up,
bass-layer, drum and checks commits. "Before" is the third render above. Measured only.

| Fault | Tool that made it | Before | After |
| --- | --- | --- | --- |
| `loudness` | check against the render | -12.7 against -10.5 | gone: -9.6 against -9.5 |
| `builds` | `build_up` | falls 4.2 dB before the hole | gone |
| `chops` | `build_up` reverse voice | not heard | gone (other build kinds) |
| `motif` | check | recorded hook not counted | gone |
| `kick_sound` | `kick_choice` against the check | wants F, no click | Bb is the third; the chord at bar 80 does not hold it |
| `flam` | `form`'s takes, old drums in them | 39 hits | 91 hits, typical 29 ms |
| `pitch_clash` | `bass_line` top layer | 40 % | 40 % (its fix is not in this head) |
| `old_drums`, `old_drums_quiet` | the takes under the singer | unsure | fault: 7 % of a take at bar 68, 44 % in the quiet places at bar 88 |
| `lead_share` | level of the recorded hook | not measured | 4 dB under the drums (7 at level 0) |
| `tone` | kick and bass in the drops | no fault | 63 Hz at -3 dB, releases hold -22 to -6 |
| `limiter` | drum peaks in the master | not measured | drops 3 and 4 lose 1.4 to 1.5 dB of attack, 1 allowed |

Seven faults before, eight after: four gone, three stayed, five lines are new (four of them from checks or levels that are new).

New gaps seen in this round:

- N1. `kick_choice` says "ask again with" the score's chords; the agent refuses `chords=`.
- N2. `build_up` writes its own bass track in the kind it picks for build 2 and in `snare`, `toms` and `tease`; `bass_line` then
  refuses the score. `hand_drums` was taken.
- N3. `kick_choice` gives the bass a level and a duck; a score with `"bass_line": true` can set neither (a bus can set the level).
- N4. The form's takes under the singer are the "melody" part, which carries the old drums; "music" did no better.
- N5. The kit kick it names peaks so high that the master stops at -13.5 LUFS until the drum bus is clipped as the style
  manual advises; nothing does that for him.

## Third round: on train 2 at `3df6d01a`

The same file, `tool-only-66-train2.json`, now holds this round. Master back to the style's -8.5, the hook not raised, the
takes under the singer as the form names them. The join's full suites were still running on this head. Not in it: the
build-up fix for bass tracks (`b8f99d8a`), the voice plans (`adbfe752`). "Before" is the second round.

| Fault | Tool that made it | Before | After | Who owns it |
| --- | --- | --- | --- | --- |
| `limiter` | drum peaks in the master | 1.4 to 1.5 dB of attack lost | gone | devices |
| `kick_sound` | the check | Bb not held at bar 80 | the same; asked to be a remark only | hits |
| `flam` | old drums in the takes | 91 hits | 91 hits, typical 29 ms | style-club, material |
| `old_drums` | takes under the singer | 7 % at bar 68 | the same | style-club, material |
| `old_drums_quiet` | takes under the singer | 44 % at bar 88 | the same | style-club, material |
| `pitch_clash` | `bass_line` top layer | 40 % | 40 %, with `3746f3f8` in | bass |
| `lead_share` | level of the recorded hook | 4 dB under the drums, hook raised 3 | 7 dB under, hook not raised | hits, instruments |
| `tone` | kick and bass in the drops | 63 Hz at -3 dB | -3 to -4 dB | bass, hits |

Seven faults, from eight. The master reached -9.5 against -8.5 asked, no fault.

Also seen: `kick_choice` with `chords=` tunes to A for a home chord F, because the score writes chords only in the drops and
the last one stands until the next drop (hits). Asked without them it gives Bb at 58 Hz, which was taken.

## Train 2 at `824e9d2b`

Code as at `3df6d01a` (only documents and a test differ), so the third round's table stands: seven faults. Besides it:

| The owner's point | Line that shows it now | Reads |
| --- | --- | --- |
| the kick sounds off | `kick_sound` (checks); `kick` (gate) | fault: Bb is not in the chord at bar 80; gate passes: body 58 Hz, click -29 dB |
| build short, dry, no effects | `builds` (checks branch `b0a41130`) | fault: dry at bars 68 and 113; short passes with the reason given (4 bars, as the form measured) |
| the two builds alike | `builds`; `builds_differ` (gate, a remark) | differ; 8.2 dB |
| no low end | `low_runs` (checks); `running_bass` (gate) | pass; -4 dB, 0 of 33 blocks thin |
| not mixed or mastered | `third_octaves`, `peaks`, `loudness` (gate); `tone`, `lead_share` (checks) | `third_octaves` 39 dB outside, 35 allowed; peaks 9.5 and -9.5 LUFS pass; `tone` and `lead_share` faults |

| Mark | Reads | |
| --- | --- | --- |
| bass out 5 dB or more before every drop | low end of the drop +8 and +9 dB over the bars before | passes |
| drop 3 dB or more over its build | build 1 lies 2 dB under its drop, build 2 lies 3 dB under | build 1 short by 1 dB |
| the two builds unlike | 8.2 dB a cell | passes |

The gate has no `--ours` on train 2 yet; it was run from the checks branch. Who listens: nobody yet.

## Train 2 at `27082ea9` (the master mend)

Same score as the third round, plus the builds' reason. Gate from `70144b9d` with `--ours`. Nobody has heard it.

| Fault | Before | After | Who owns it |
| --- | --- | --- | --- |
| `kick_sound` | Bb not in the chord at bar 80 | the same | hits, checks |
| `flam` | 91 hits | 91 hits | material, style-club |
| `old_drums`, `old_drums_quiet` | 7 % and 44 % | the same | material, style-club |
| `pitch_clash` | 40 % | 40 % (bass's `4028f175` is not in this head) | bass |
| `lead_share` | 7 dB under the drums | the same | synth, instruments |
| `tone` | 63 Hz at -3 to -4 dB | -3 dB | bass, hits |

Seven faults, as before. Master -9.2 against -8.5 asked (before: -9.5).

| Point | Line | Reads |
| --- | --- | --- |
| kick | `kick_sound`; gate `kick` | check faults the third; gate passes: 58 Hz, click -29 dB |
| build | `builds` | passes on this head |
| builds alike | `builds`; `builds_differ` | differ; 8.2 dB |
| low end | `low_runs`; `running_bass` | pass; 0 of 33 blocks thin |
| mix and master | `third_octaves` (gate); `tone`, `lead_share` | 39 dB outside against 35; `tone` and `lead_share` faults |

Marks: bass out before the drops +8 and +10 dB, passes. Drop over its build 3 and 4 dB: **both pass now** (build 1 was 1 dB
short). The two builds unlike, passes.

## From the frozen commit `1eb49141` (the draft tool, nothing by hand)

Draft: `draft-66-1eb49141.json` (not kept in the tree: no full score of a store song in docs). Form "verses held back" (the draft's own first choice), 156 bars at 126.5 BPM.

| | |
| --- | --- |
| Gate (`--ours`) | 0 faults |
| Check faults | `loudness`, `style_rules`, `tone`, `motif`, `lead_share` |
| Loudest 8 bars | -12.4 LUFS, peak over average 11.6 dB (the engineer's version: -8.9 and 10.05) |
| Lines kept | 70 % of the singing (the form's count) |
| First drop | bar 75; builds `toms`, then `chord_pulse` |
| Drop lead | the singer (chops, then sung lines) over the song's chords; no recorded hook |
| Engineer | ran; not kept: it left the song 15 dB under the singer, the style wants 8 to 10 |

## Four commands in a row, craft `1da9e8bd` (draft, engineer, play, gate; nothing by hand)

Style club, form "verses held back" (the draft's own), 156 bars at 126.5 BPM. Measured only; nobody has heard it. The head
is older than train 4's: its club master line asks -8.5 where the newer one asks -9.

| Step | Seconds | Peak memory |
| --- | --- | --- |
| draft | 2544 | 6.8 GB |
| engineer | 762 | 5.4 GB |
| play (render and checks) | 1475 | 11.4 GB |
| gate | 10 | 1.2 GB |

| | |
| --- | --- |
| Gate (`--ours`) | 0 faults, 1 not measured (`lead_share`: no stems splitter) |
| Check faults | `low_runs`, `tone` |
| Engineer's finish line | -9.5 LUFS against -8.5 asked, held by the attack floor; 10 measurements left off |
| Loudest 8 bars | -9.5 LUFS, peak over average 11.04 dB |
| Lines kept | 71.8 % of the singing (by sound; no transcription) |
| First drop | bar 47 (87.3 s); builds `riff`, then `tease` |
| Drop lead | chop drops: the singer's chops and his sung hook looped; sung drops: his hook lines |
| Tracks | 81 (the head joins only part; later heads join more) |

Open faults, cause and whose tool (none mended by hand):
- `low_runs`, chop drops -16 and -12 dB: the engineer high-passes kick and bass at 180 Hz for bars 52 and 129, "before a
  drop". Those are the last bars of the chop drops; the sung drop after them continues the same drop. Engineer. Its "later
  drop weaker than the first" lines read the sung drops as later drops too.
- `tone`, sung drops 63 Hz at -5 dB (allowed to -6): from the score, the kick (58 Hz) and the bass line's C2 notes (65 Hz:
  a quarter of the sung drops' notes, none in the first chop drop) share that third octave. Not read on the parts apart.
  Bass line and kick choice.

| Point | Line | Reads |
| --- | --- | --- |
| kick | `kick_sound`; gate `kick` | check unsure (half a tone from the bass under 9 of 182 kicks); gate passes: 58 Hz, click -23 dB |
| build | `builds`; gate `build` | check unsure (level falls 5 dB inside each); gate remark, drops stand 4 and 6 dB over |
| builds alike | gate `builds_differ` | pass: 7.9 dB apart |
| low end | `low_runs`; `running_bass` | check faults the chop drops; gate passes, 1 of 35 blocks thin |
| mix and master | `third_octaves` (gate); `tone`, `lead_share` | 3.85 dB of 35; `tone` faults at 63 Hz; `lead_share` unsure (chop drops' singer +12 and +10 dB) |
