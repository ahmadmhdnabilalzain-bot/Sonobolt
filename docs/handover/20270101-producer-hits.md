# Producer, part "hits": recorded and sampled one-shots (1 January 2027)

Branch `claude/producer-hits-20270101`. Status: **implemented**, unit-tested, files fetched and **measured**; nothing is
**accepted by ear** (nobody has heard any of it).

## What it does
- `producer/packs.py`: fetch, pin by SHA-256, verify, licence and credit record; folder `DJAI_PRODUCER_SOUNDS`, default
  `~/.cache/djai/producer_sounds`. `python -m djai.lean.producer.packs fetch|verify|list|pin`. A pack is a manifest
  `pack_<name>.json` beside the module (other builders add their own); a file may be a member of a ZIP (`x.zip!a.wav`).
- `producer/sounds_hits.py` with `hits.json`: 105 "drum" sounds `hit.<name>` (velocity layers, takes in turn, `tune`,
  `decay`, deterministic). Sources, counts per role, how they were chosen and the gaps: `docs/SOUND-LIBRARY.md`, last section.

## For the lead
- The machine that makes remixes must run `packs fetch` once (set-up script or image); until then these sounds are not
  ready and are left out of the manual.
- The registry's manual spends about 18,200 characters on the sounds. `sounds_hits.compact(sound_registry.manual())`
  puts one line a family in their place, with eleven told in full: about 4,000 characters (measured with all files
  present). `sounds_hits.line(name)` returns one sound's whole line. The brief has to call these; by itself nothing changes.
- A score's `hits` semitones are applied by the renderer (the lead's word); these sounds ignore `Event.pitch`.
- Gaps in Arabic and Gulf percussion: ask the owner's environment to open `freesound.org` and `cdn.freesound.org`.
  The ids to take are listed in `docs/SOUND-LIBRARY.md`. Previews are lossy OGG; originals need a login.
- `packs` opens the network only in `fetch` and `pin`; it reads the proxy settings of the environment.

## Choices I made
- Electronic one-shots synthesised by their maker are included (the brief asks for club drums); their words say
  "synthesised", recorded ones "recorded", Sonic Pi's "sampled". `sounds_drums` has its own made drums besides.
- Names are `hit.<name>` so they cannot collide with made drums.
- Every file is put at the same peak; an event's velocity sets loudness (velocity to the power 1.5) and picks the layer.
- Kicks and snares are folded to the middle.

## Fit for the grid and the mix (after the bass builder's yardstick)
`sounds_hits._load` cuts rumble, folds the bass to the middle and shortens quiet lead-ins; see the last section of
`docs/SOUND-LIBRARY.md`. Left on purpose: 22 sounds read late by a steepest-rise timer (claps, shakers, hand drums).

## How measured
`tests/test_lean_producer_hits.py` (no network, synthetic files). A fresh `packs fetch` of all 404 files and `verify`;
every sound rendered twice at four velocities and with `tune` and `decay` changed (same samples both times, finite, on
time). The selection was a one-off script over `sounds_hits.measure`; `hits.json` is its result.

## Limits
Words come from numbers, not ears. Release archives of one source could be withdrawn by their owner (the hashes stop
change, not removal). Licence reading is not legal advice.

## The drum machine (second job of 1 January 2027)

Status: **implemented and measured; nobody has heard any of it.** The owner's verdict on the earlier sounds ("none of them
actually sound pro": thin, computer-like, dry, wrong style) is not answered until he hears these.

- `producer/drum_maker.py`: layered kick (made sub, punch and click; a recorded bass drum over 110 Hz, moved and flipped so
  the low ends add), clap and snare (made strike plus recorded hands, small room), takes for hats and shakers.
- `producer/drum_kits.py` (data) and `sounds_kits.py`: `kit.<style>_kick|clap|hat|openhat|shaker|ride|perc` for club, house, afro,
  amapiano, reggaeton, khaleeji. No trap or drill yet.
- `producer/drum_map.py` with `drum_map.json`: 185 drum sounds by measured features; `find(like, want)` answers "the same
  kick but shorter and harder" with the sound's own values and the nearest others. `drum_map.tool` has the shape of the
  agent's `TOOLS`; **the agent builder still has to add it there**.
- `producer/drum_judge.py`: an 8-bar beat of a kit through the renderer under a song's tune, beside the drums of a measured
  human remix (`docs/research/producer/remix-parts.json`).

Measured: kit kicks and claps strike within 5 ms of the written time (the made claps before were loudest 20 to 40 ms late).
`kit.club_kick` falls 10, 20 and 30 dB in 29, 188 and 258 ms against 34, 210 and 250 ms for the remix's kick; it has about
3 dB more at 120 to 500 Hz and less above 6 kHz (where the remix figure may hold its hats).

Split agreed with the lead: sounds here; patterns, swing, velocity lines and timing are the daw-survey builder's.

## The kick chooser (row 3 of `docs/PRODUCER-MISSING.md`, DJAI-711)

`producer/kick_choice.py`, the agent's tool `kick_choice(style, bass)`. **Measured only; nobody has heard its kicks.**

- Note: root, then fifth, then third of the chord that holds most bars (else the key's), between 50 and 65 Hz; when none
  is there, 49 to 65.5 Hz. The kit kick of the style is tuned to it.
- Refused in words: no audible click (2 to 6 kHz), no body 100 ms after the strike, still ringing at the next beat, a
  note outside the chord. What it finds it first tries to mend with the sound's own values.
- Lined up with the named bass's root note (delay 0 to 12 ms and polarity, most power at 40 to 90 Hz) and given the
  track "level" that puts the kick's low peak 3 dB over the bass's after the renderer's balance (2.8 to 3.2 dB when
  rendered with `bass.sub`).
- New kick values: `sustain` (body held), `late_ms`, `flip`; `click` is now the share of the whole hit between 2 and
  6 kHz (-38 dB at 0, -16 at 1), so every kit kick's click changed (club now -25 dB, as a released kick the owner likes).
- Tested: 24 keys by six styles. Limits: one bass note is lined up, not every note of the line; 400 Hz to 2 kHz is still
  about 3 dB under that released kick (-19 against -16).

### Second round (the lead's three points)

- **2 to 5 kHz of the test beat.** The clap carried 44 to 73 % of 3 to 5 kHz, then the open hat and the kick's click. Cured
  in the kit: `LEVELS` now clap -8, hats -5, shaker -9, and a second-order dip in the clap's tone (the level did most: the
  renderer's loudness balance turns a thinner clap back up). Against remix 66's drums the club beat went from +5.9 to about
  +3.5 dB at 2.5 to 5 kHz, and from 7 to 1 third-octave bands more than 5 dB off above 100 Hz. **Not yet compared with the
  range of many releases** (asked of the production builder). 12.8 kHz is still about +4 dB.
- **The whole bass line.** `kick_choice(..., line=<the score's bass track>)` plays it against the kick as the studio does
  and wants the bass 10 dB under the kick's body; where it is not, one sentence with a `duck` that was tried. Checked with
  all the bass builder's basses (held notes are mostly 5 to 9 dB under: told; off-beat notes: clear).

### After the first listening test (the lead's run: the released drums and bass chosen 6 of 6)

The clips then read 6.6 dB peak over average, 4 to 10 dB too little at 125 to 315 Hz and a backbeat only 3 dB under the
kick. Now (club / house / afro_house / amapiano / reggaeton; released passages in brackets). **Not heard again yet.**

- Peak over average: 12.1 / 11.5 / 13.9 / 16.5 / 13.3 dB (8.6 and 12.0). The clips are the tracks with no bus, clipper or
  limiter; the studio's drum bus and master at -8.5 LUFS took 6 dB of it (production's to mend in real remixes).
- 125 to 315 Hz against the whole: -7.8 / -6.9 / -6.1 / -4.6 / -6.3 dB (about -7). Kick `harmonics`, a bass with harmonics.
- Backbeat against kick, 1 to 4 kHz: -10.6 / -8.9 / -9.6 / -10.5 / -11.6 dB (-17). **Still 5 to 8 dB over.** The kick's
  click was the larger part (spread over 12 ms and set lower), then the clap (level -15).
- `drum_judge` prints the three numbers; `drum_clips` asks for drums with bass and takes the bars without a break.

### After the second listening test (new kits over old 6 of 6; club 4 of 4 against released, house 1 of 4, Afro 0 of 4)

Club is **frozen** (`test_club_is_frozen_as_it_passed`; its numbers are `drum_judge.CLUB_YARDSTICK`). House and Afro house
changed, **not heard since**: recorded beater knock kept under 700 Hz (their kicks' upper-mid peak now as club's), house
drive .15; Afro kick longer and held (sustain .65, harmonics .8), three takes in turn; bass under both `bass.fm` instead
of the reese (315 to 630 Hz -17 / -16 to -23.6 / -22.9 dB); hats and shaker lifted over 6 kHz with tips rounded, and their
own levels (`drum_kits.levels(style)`): 6.3 to 8 kHz -29 / -28 to -23.2 / -23.1 dB. Peak over average 13.6 / 13.2 dB,
above the released 8.6 to 12. The club hats were left alone although they too lack air: it passed as it is.

Against the 243 released recordings the production builder measured (`releases-measured.json`, be8ed539; full mixes,
mostly pop, so only a rough fence for drums with bass): no third octave from 500 Hz to 12.8 kHz of the club, house or
Afro house clip is over their 90th percentile, and their peak over average is 10.4 to 14.8 dB (middle 12.2), so 13.2 to
13.6 dB is inside that range, though above the two club releases (8.6 and 12.0).

### Faults the craft builder found running `kick_choice` on a whole song (song 66), mended

- A whole-song bass line was refused: now only the first eight bars in which it plays are tried.
- It turned the kick down, which put the clap over it: the kick's "level" is now 0 and the **bass** is given the level.
- It tuned to the song's chords while the score wrote others: `chords=` takes the score's, and the answer names the chord.
- Without the kit's recordings it fell to a made kick with no click and said only that: it now says to fetch the packs and
  takes a made kick that passes.
- Not mine to mend: the checks' `kick_sound` refuses the third where a loud section's chord lacks it, and can then want a
  note outside 50 to 65 Hz that it refuses too.

### The drum listening tests are withdrawn (the lead, test three)

**No listening verdict on drums counts, test two included.** Run again, the listener picked new kits over released beats
4 of 18 and the known bad first kits 5 of 18, so it cannot tell them apart (and in another format it chose the second clip
86 of 96). "Club passed, house and Afro failed" is withdrawn both ways. **These kits have not been heard by anyone who can
judge; the owner's ear on the next remix is the first real verdict.** The numbers lead, against several released beats.

The released drums with bass of `remix-parts.json` (two remixes, four passages): 125 to 315 Hz -6.9 to -3.3 dB, 315 to 630
Hz -14.9 to -10.8, 6.3 to 8 kHz -22.4 to -9.0 (the lead's figures for the remix of 66: -16.5 and -25.8). Now:

| Clip under song 66 | 125-315 | 315-630 | 6.3-8k | peak/avg |
| --- | --- | --- | --- | --- |
| club before (`drum_clips --styles club_before`) | -7.4 | -19.3 | -28.9 | 11.6 |
| club | -7.4 | -19.3 | -24.6 | 12.2 |
| house | -6.5 | -17.3 | -22.3 | 13.5 |
| afro_house | -6.4 | -17.1 | -22.2 | 12.6 |

Club is no longer frozen and got the same top lift as the others. House and Afro house are back on the reese (the rounder
bass had emptied 315 to 630 Hz). 315 to 630 Hz is still under the released passages' lowest, most in club.

### The kick note, one rule (`kick_choice.note_for`, `judge_note`, `kick_range`)

38 to 66 Hz. The kick takes the note of the home chord (root, third or fifth) nearest 54 Hz, in every style (the lead's
ruling: five released kick bodies at 47 to 60). The one Afro house example is steady at 38 to 39 Hz, but in its bass part:
the kick's tail or a held bass note, not known, so it moves nothing until a second source says so. Each style's
range only says what is worth a look, as does a third a loud chord does not hold. Under song 66 (G minor) the club kick is
Bb at 58 again, not G at 49, with the click and the held body, in Afro house too. `checks.kick_sound` still refuses that
Bb (its own rule, and bar 80's chord lacks the third).

The home chord is read as `checks.kick_sound` reads it: the song's chords when the remix keeps the song's key, else the
key. The `chords=` of a score stand in its drops only (the craft builder got F as the home chord of song 66 from the one
written before a 37-bar gap); they are now only what a third is held against.

A bass line with level moves at later bars is tried at the level it has in the bars tried, not refused (craft, on the
writer's new section levels); a written line is judged at its own level. The bass writer owns that level: on a written line
the chooser only reports what it finds, with no level or ducking to set (the lead's proposal).

For a score with `"bass_line": true` the chooser now says that those tracks set their own level and ducking, instead of
giving a level to write.

No clip or limiter is written into a beat score any more (the devices builder measured the 3 dB drum bus clip taking 3 dB
of attack). Figures of the clips (no chain), after, beside the released drums-with-bass passages (`remix-parts.json`):

| | 125-315 | 315-630 | 6.3-8k | peak/avg |
| --- | --- | --- | --- | --- |
| released, four passages | -6.9 to -3.3 | -14.9 to -10.8 | -22.4 to -9.0 | |
| club before -> after | -8.2 | -19.7 -> -19.8 | -28.3 -> -24.0 | 12.6 |
| house, rounder bass -> now | -7.9 -> -7.5 | -23.6 -> -17.2 | -23.2 -> -22.1 | 14.3 |
| Afro house, rounder bass -> now | -7.5 -> -7.5 | -22.9 -> -16.6 | -23.1 -> -21.3 | 13.2 |

315 to 630 Hz is still below the released passages in all three (most in club), and 125 to 315 a little.

## The kick's low middle (1 January 2027)

Instruments found a lead at +4 dB only as loud as the drums above 150 Hz, and the kick's body the
cause. Measured on each kick's first 120 ms, as energy under the weight:

| | 150-500 under 40-120 Hz | 120-500 under 20-120 Hz |
| --- | --- | --- |
| one released remix kick (n=1, 16 hits) | not split this way | -8.0 |
| acoustic bass drum recordings (n=3) | median -14.3 (-16.5 to -13.1) | median -12.2 (-13.2 to -11.4) |
| the fetched kick files, mostly synthesised (n=16) | median -8.1 (-27.6 to 1.6) | |
| our kit kicks before (G minor, 128) | -7.2 to -9.3 | -4.5 to -7.0 |
| our kit kicks now | -10.2 to -10.7 | -7.1 to -8.0 |

- `dip_db` on the kit kicks: a switch, a bell at 260 Hz (q 0.8) put in before the click. **It stands at 0 in every style
  (the lead's ruling): released range not known, n=1.** "Our kit kicks now" above is with club 2.5, house 2, afro 1.5,
  amapiano 6, reggaeton 4.5, khaleeji 3, as measured; as shipped they are the "before" row.
- With those values, in an 8-bar beat under song 66, the drums above 150 Hz fell only 0.6 dB (club), 0.4 (house) and 1.9
  (amapiano), and 315 to 630 Hz, where the beats are already thin, lost 0.3 to 0.9 dB.
- In other released remixes the splitter puts the kick's lows into the bass part, so no range can be read there (lead).
  The rule is now: a lead at least 3 dB over the drums from 500 Hz up.
- Not measured: lead against drums on songs 99 and 100. Nobody has heard these kicks.

## Mono and stray peaks (1 January 2027, house style and production on song 99)

**Mono.** Every drum sound measured by third octaves, 50 Hz to 12.8 kHz, stereo against (L+R)/2. Over 1 dB were: every kit
hat, open hat, shaker, ride and percussion (2 to 2.7 dB above 5 kHz: the second take widening the tops), some kit claps
(1.3 to 1.7), most recorded hand percussion (up to 12 dB: spaced microphones), the Latin percussion (up to 12) and the
made hats, rides and tambourine (1.1 to 3.6: two noises side by side).

- `drum_maker.mono_safe`: in a third that cancels, the quieter channel is drawn toward the louder one until it loses no
  more than 0.7 dB; the rest is not touched, the level as a whole is kept and no new highest sample is made. Called by the
  kits (on what they make; their recordings go in as published), the made hats, rides, bright shaker and tambourine, the
  recorded hits and the Latin percussion. `latin.timbale_high` takes its left channel instead: a cure brought the right
  one's late ring 30 ms ahead of the stick. Recorded hi-hats now end a stroke when the next one starts, as the kits do
  (ringing strokes of one open hat summed to +3.4 dBFS once the two microphones agreed).
- One left: `shaker.soft` reads 1.0 dB at 1 kHz; curing it broke its forward and back strokes.
- Kits: level within 0.1 dB, first 10 ms within 0.6 dB. Made and Latin: level within 0.6, first 10 ms within 0.9.
- Recorded hits keep every file at the same peak, so their level moved by up to 1.7 dB (`hit.ride`) and the first 10 ms by
  up to 1.8, but for `hit.frame_small` (+6.4: it now strikes on its beat), `hit.bongo_high` (-3.0) and `hit.cowbell` (-1.7).

**Peaks.** No stray sample in the made claps: their noise bursts all stood 18 to 21 dB over their own first 100 ms (kit
claps 12 to 19, snares 7 to 15), `clap.house` 19. `hit.clap_solo` did have one (6.7 dB over everything around it).

- `drum_maker.tame`: tips more than 15 dB over the hit's first 100 ms are rounded, both channels alike, and the level is
  kept. On every made, kit and recorded clap and snare, and hit by hit on `rack.clap_stack`.
- **One loudness for claps** (the lead's ruling): every clap, made, recorded, kit and rack, reads -12 LUFS (BS.1770
  filters) over its first 100 ms at full velocity, so one can be swapped for another. Before, at velocity 0.8: recorded
  -9 to -23, kits -11 to -17, made -15 to -16.5 (the made ones were not louder than the recorded, as first written here).
  Made claps no longer peak at -3 dBFS; snares and every other drum are as before.
- Nobody has heard any of it.

## A kick at 63 Hz, and future rave's backbeat (2 January 2027)

Tried and **taken out** (the lead's ruling): a kick whose note falls in the 63 Hz third ringing 0.6 as long (4b0e74bc,
0.43 → 0.26 s). Drafted house drops, mix against 20 Hz to 20 kHz, before → with the short kick (mix estimate, dB; the
release range at 63 Hz is -12 to -3.9):

| song | kick | 50 Hz | 63 Hz | 80 Hz | room before the kick | attack |
| --- | --- | --- | --- | --- | --- | --- |
| 66 | Bb, 58 Hz | -8.3 → -7.4 | -3.2 → -4.6 | -11.2 → -10.0 | -2.3 → -1.0 | 8.4 → 9.1 |
| 99 | A, 55 Hz | -3.9 → -5.7 | -7.5 → -6.4 | -11.1 → -10.0 | -2.7 → -1.6 | 7.8 → 8.7 |
| 100 | Bb, 58 Hz | -7.7 → -6.9 | -2.8 → -3.9 | -12.8 → -11.4 | -3.1 → -1.8 | 9.9 → 10.8 |
| 41 | A, 55 Hz | -2.7 → -5.0 | -8.4 → -6.1 | -14.2 → -12.3 | -10.1 → -8.3 | 13.1 → 13.9 |

- **The price** was judged by a wrong reading (the body at 200 ms); see "The kick's body" below: the short kick is now
  what club and house use on every note.
- Turning the kick down does not do the same: -2 dB on the kick moves 63 Hz -3.2 → -3.7 on 66 and -2.8 → -3.1 on 100.
- **Future rave's drop** (66, drums 500 Hz to 4 kHz against the whole; releases about -22): kick and one snare -24.5, with
  a clap and a snare at full -19.6, both at -2.5 dB -21.6, which is what is laid.
- Nobody has heard any of it.

## Steadiness of the beat (2 January 2027)

checks' `pulse` (onsets one beat later look alike) on the drums alone, 16 bars, the set the draft picks for songs 66 (at
125), 41 (130) and 99 (124). Released remixes' drums read 0.67 to 0.95; under 0.50 is a fault, under 0.60 a remark (the
lead's rule for club, house, Afro house, future rave). "And" is the lead's second reading: the onset strength on the
"and" of each beat against the beat itself (released: club 0.80 to 0.90, Afro house 1.00).

| style | 66 before → now | 41 | 99 | "and" now, 66 / 41 / 99 |
| --- | --- | --- | --- | --- |
| club | 0.61 → 0.73 | 0.47 → 0.72 | 0.29 → 0.67 | 1.26 / 1.08 / 0.69 |
| house | 0.54 → 0.86 | 0.63 → 0.79 | 0.34 → 0.79 | 1.65 / 0.72 / 1.31 |
| Afro house | 0.18 → 0.83 | 0.42 → 0.86 | 0.42 → 0.85 | 1.10 / 1.05 / 1.03 |
| future rave (no groove drums) | 0.87 | 0.87 | 0.86 | |

- **Cause** (club at 128, one change at a time): the drummer's hat line, different on every beat, and his timing, different
  on every beat; then the clap on 2 and 4. Humanised strength and the rotation of takes were not the cause (0.03 at most).
- **Change** (`groove_maker.groove`), after the lead read the released hats: club and house one beat of hats on every
  beat; Afro house one bar (the places alike on every beat, the weaker "e" and "a" following the drummer through the bar: a
  repeated bar of his own read only 0.53 to 0.71); an open hat on every "and", 3 dB under the kit's; 3.5 ms off the grid at
  most; percussion and ghosts his own bars on top; his own last beat every fourth bar. Amapiano and reggaeton as drummed.
- The clap is not turned down for this figure (the lead's ruling). How loud the "and" reads differs by hat sound.
- Released figures are from split drum stems of finished masters, ours from rendered drum tracks: not the same thing.
  Nobody has heard it.

**In the mix (song 99, the same draft and kick, only the groove tracks swapped), all four drops, before → after:** pulse of
the mix 0.33, 0.27, 0.33, 0.33 → 0.72, 0.70, 0.68, 0.73; drums alone 0.50 to 0.52 → 0.77 to 0.81; attack 6.8 to 7.9 →
6.9 to 7.8; peak over average within 0.2 dB; the lead over the drums above 500 Hz 4.4 to 6.3 → 4.3 to 6.1 dB (3 is the
floor).

**Afro house after that.** f00cea17 made the bar cell speak every sixteenth and stood its hats 4 dB up. The four drops of a
drafted song 66 then read the lead only 2.8 and 2.7 dB over the drums above 500 Hz in two of them (floor 3; old hats 5.2
to 7.0), so **the 4 dB is taken out again**; every sixteenth stays. Same draft, drops at bars 48, 56, 129, 137:

| | old hats | hats 4 dB up | as now |
| --- | --- | --- | --- |
| pulse, mix | 0.23, 0.25, 0.21, 0.22 | 0.87, 0.85, 0.81, 0.82 | 0.83, 0.81, 0.77, 0.78 |
| lead over drums, dB | 5.4, 5.2, 7.0, 6.9 | 2.8, 2.7, 5.1, 5.1 | 4.6, 4.5, 6.5, 6.5 |
| attack, dB | 6.6, 6.2, 8.5, 8.3 | 9.6, 9.1, 9.5, 9.7 | 9.4, 8.8, 9.7, 9.8 |
| peak over average, dB | 8.9, 9.2, 8.8, 8.7 | 11.0, 11.0, 10.3, 10.3 | 10.5, 10.6, 9.8, 9.8 |

The beat's four sixteenths on those drops now read 1 / 0.50 to 0.56 / 0.75 to 0.81 / 0.23 to 0.27 (released Afro house
1 / 0.74 / 1.00 / 0.74). **Open:** the "a" stays weak. Making it louder meant either the level just taken out or no hat on
the kick's beat (which drove the "e" far over the release on two of three sets); neither was built.

**Song 66, club, the same swap (old maker → the hats as built), all four drops:** pulse of the mix 0.34, 0.41, 0.29, 0.33
→ 0.67, 0.68, 0.58, 0.63; drums alone 0.60 to 0.61 → 0.70 to 0.73; attack 7.4 to 9.8 → 7.7 to 9.7; peak over average within
0.1 dB; lead over the drums above 500 Hz 5.9 to 7.4 → 5.5 to 7.3 dB.

## A hand-written kick (2 January 2027)

In the first real run a club kick was written without "sustain" and read 14 dB down at 100 ms. Club, house and Afro house
kit kicks (future rave uses club's) now take the chooser's own "sustain" (0.7, 0.5, 0.65, `drum_kits.SUSTAIN`) as their
default; a written value stays. The remark on a thin kick says what to write, measured on that kick
(`kick_choice.body_cure`). With only tune and length, 120 to 150 BPM: no thinner than -6 dB at 100 ms and clear by the next
beat. **The length too:** a club, house or Afro house kit kick written without "length" takes the chooser's own, as at 124 BPM
(0.26, 0.26, 0.51 s, `drum_kits.usual_length`). Club and house then read 25 dB or more down at 200 ms, as the released
ones. **Afro house does not** (about 4 dB down): its chooser length is long and no Afro house kick has been read, so
neither number was changed.

## The clap against the singer (2 January 2027): neither cure stands

The singer's clarity (voice's word-cover index, dry tracks, 0 to 1) in places where the words sit under the clap, songs 66
(a build and a drop) and 99 (two drops). Rule of the lead: under +0.05, neither.

| cure | 66 build | 66 drop | 99 drop | 99 drop |
| --- | --- | --- | --- | --- |
| as drafted | 0.58 | 0.61 | 0.57 | 0.47 |
| the clap gives way 1.25 to 8 kHz while he sings, 3 dB at most | 0.60 | 0.66 | 0.60 | 0.49 |
| the best other clap of the same level (`clap.snap`) | 0.60 | 0.64 | 0.57 | 0.48 |

Thirteen other claps on 66 gained 0.02 at most. Attack did not move. On 99 it is the chord body, not the clap, that covers
most. Nothing built.

## The kick's body (2 January 2027)

The lead read two clean released club kicks (finished files, bars with no bass under the kick), 30 to 150 Hz, dB under the
loudest at 60 / 100 / 150 / 200 / 300 ms: -3 / -2 / -4 / -25 / -45 and -4 / -3 / -33 / -57 / -94. A 200 ms rule read
before that was wrong and is withdrawn. Ours the same way, G, A and D minor:

| kick | 60 | 100 | 150 | 200 | 300 |
| --- | --- | --- | --- | --- | --- |
| club before (0.42 s) | -2 to -3 | -3 to -4 | -3 to -4 | -5 to -6 | -28 |
| club now (0.25 s) | -2 to -3 | -3 to -4 | -18 to -19 | -36 | -75 |
| house before (0.43 s) | -3 to -4 | -4 to -5 | -4 to -5 | -6 to -7 | -26 to -30 |
| house now (0.26 s) | -3 to -4 | -4 to -5 | -16 to -18 | -31 to -38 | -44 |

Club and house kicks now ring 0.53 of a beat. `kick_choice.body_curve` / `judge_body`: a remark beyond -6 dB at 100 ms on
club, house and future rave, never a fault. Afro, amapiano and reggaeton kicks are as they were (none read). The 63 Hz
tail on song 66 goes with the shorter kick (the earlier four-song table). Nobody has heard it.

## Which drums a song gets (2 January 2027)

Two customers must not get the same drums (the lead's rule). `drum_sets.choose(style, drum_sets.card(material))`; the draft
calls it. What the song gives decides where it can: 3 % or more of its energy over 4 kHz takes the warm kit, 1 % or less
the crisp one; 2.5 or more drum onsets a beat a sparser groove, 1.6 or fewer a busier one; drums that drag the second and
fourth sixteenth by 5 ms or more swing the hats and percussion, within the style's most. Elsewhere a number made from the
song (tempo, bars, key, tuning, chords) decides, so the same song gets the same set. The kick is tuned to the key by
`kick_choice`. `reggaeton_draft` does not call it yet. Nothing heard.

Six songs, from their cards alone, no render:

(The amapiano rows are from before that style got a fourth, soft-rim kit and a shaker in every set, asked by its builder;
`python -m djai.lean.producer.drum_sets FOLDER --style amapiano` gives a song's set as it is now.)

| song | BPM | key | swing ms | over 4 kHz | onsets/beat |
| --- | --- | --- | --- | --- | --- |
| 66 | 125 | G minor | -6 | 2.7 % | 3.1 |
| 99 | 124 | D minor | +4 | 1.4 % | 1.4 |
| 100 | 118 | G minor | +1 | 0.8 % | 0.4 |
| 41 | 130 | D major | +18 | 2.2 % | 1.0 |
| 95 | 120 | A minor | +2 | 1.2 % | 1.9 |
| 123 | 83 | Db minor | -18 | 1.1 % | 0.7 |

**afro_house** (6 sets of 6, 3 kits)

| song | kit (clap, hat) | groove (number, busy, unlike usual, swing) | fills | percussion |
| --- | --- | --- | --- | --- |
| 66 | hands (clap.afro, hat.soft) | 2114, 0.35, 0.3, 0 | 2323 | kit.afro_perc |
| 99 | wood (clap.tight, kit.afro_hat) | 3466, 0.65, 0.2, 0 | 831 | perc.woodblock |
| 100 | rim (snare.rim, hat.closed) | 1982, 0.65, 0.45, 0 | 5 | perc.woodblock |
| 41 | wood (clap.tight, kit.afro_hat) | 7752, 0.65, 0.2, 0.16 | 2865 | kit.afro_perc |
| 95 | rim (snare.rim, hat.closed) | 1645, 0.5, 0.3, 0 | 7448 | perc.woodblock |
| 123 | wood (clap.tight, kit.afro_hat) | 6433, 0.65, 0.45, 0 | 7887 | perc.conga_low |

**amapiano** (6 sets of 6, 3 kits)

| song | kit (clap, hat) | groove (number, busy, unlike usual, swing) | fills | percussion |
| --- | --- | --- | --- | --- |
| 66 | rim (snare.rim, hat.soft) | 2114, 0.35, 0.3, 0 | 2323 | kit.amapiano_perc |
| 99 | piano (kit.amapiano_clap, kit.amapiano_hat) | 3466, 0.65, 0.2, 0 | 831 | perc.woodblock |
| 100 | snap (clap.snap, hat.tight) | 1982, 0.65, 0.45, 0 | 5 | perc.woodblock |
| 41 | piano (kit.amapiano_clap, kit.amapiano_hat) | 7752, 0.65, 0.2, 0.16 | 2865 | kit.amapiano_perc |
| 95 | snap (clap.snap, hat.tight) | 1645, 0.5, 0.3, 0 | 7448 | perc.woodblock |
| 123 | piano (kit.amapiano_clap, kit.amapiano_hat) | 6433, 0.65, 0.45, 0 | 7887 | perc.bongo |

**club** (6 sets of 6, 3 kits)

| song | kit (clap, hat) | groove (number, busy, unlike usual, swing) | fills | percussion |
| --- | --- | --- | --- | --- |
| 66 | deep (clap.club, hat.soft) | 2114, 0.35, 0.3, 0 | 2323 | kit.club_perc |
| 99 | club (kit.club_clap, kit.club_hat) | 3466, 0.65, 0.2, 0 | 831 | perc.jingles |
| 100 | tight (clap.tight, hat.closed) | 1982, 0.65, 0.45, 0 | 5 | perc.jingles |
| 41 | club (kit.club_clap, kit.club_hat) | 7752, 0.65, 0.2, 0.08 | 2865 | kit.club_perc |
| 95 | tight (clap.tight, hat.closed) | 1645, 0.5, 0.3, 0 | 7448 | perc.jingles |
| 123 | club (kit.club_clap, kit.club_hat) | 6433, 0.65, 0.45, 0 | 7887 | perc.frame_doum |

**future_rave** (6 sets of 6, 3 kits)

| song | kit (clap, hat) | groove (number, busy, unlike usual, swing) | fills | percussion |
| --- | --- | --- | --- | --- |
| 66 | club (kit.club_clap, kit.club_hat) | 2114, 0.35, 0.3, 0 | 2323 | perc.tom_high |
| 99 | big (clap.big, hat.closed) | 3466, 0.65, 0.2, 0 | 831 | perc.woodblock |
| 100 | tight (snare.tight, hat.tight) | 1982, 0.65, 0.45, 0 | 5 | perc.woodblock |
| 41 | big (clap.big, hat.closed) | 7752, 0.65, 0.2, 0.1 | 2865 | perc.tom_high |
| 95 | tight (snare.tight, hat.tight) | 1645, 0.5, 0.3, 0 | 7448 | perc.woodblock |
| 123 | big (clap.big, hat.closed) | 6433, 0.65, 0.45, 0 | 7887 | perc.tom_mid |

**house** (6 sets of 6, 3 kits)

| song | kit (clap, hat) | groove (number, busy, unlike usual, swing) | fills | percussion |
| --- | --- | --- | --- | --- |
| 66 | warm (clap.house, hat.soft) | 2114, 0.35, 0.3, 0 | 2323 | kit.house_perc |
| 99 | 909 (kit.house_clap, kit.house_hat) | 3466, 0.65, 0.2, 0 | 831 | perc.clave |
| 100 | crisp (clap.snap, hat.tight) | 1982, 0.65, 0.45, 0 | 5 | perc.clave |
| 41 | 909 (kit.house_clap, kit.house_hat) | 7752, 0.65, 0.2, 0.16 | 2865 | kit.house_perc |
| 95 | crisp (clap.snap, hat.tight) | 1645, 0.5, 0.3, 0 | 7448 | perc.clave |
| 123 | 909 (kit.house_clap, kit.house_hat) | 6433, 0.65, 0.45, 0 | 7887 | perc.conga_high |

**reggaeton** (6 sets of 6, 3 kits)

| song | kit (clap, hat) | groove (number, busy, unlike usual, swing) | fills | percussion |
| --- | --- | --- | --- | --- |
| 66 | warm (clap.snap, hat.soft) | 2114, 0.35, 0.3, 0 | 2323 | kit.reggaeton_perc |
| 99 | dembow (kit.reggaeton_clap, kit.reggaeton_hat) | 3466, 0.65, 0.2, 0 | 831 | perc.bongo |
| 100 | classic (clap.tight, hat.tight) | 1982, 0.65, 0.45, 0 | 5 | perc.bongo |
| 41 | dembow (kit.reggaeton_clap, kit.reggaeton_hat) | 7752, 0.65, 0.2, 0.12 | 2865 | kit.reggaeton_perc |
| 95 | classic (clap.tight, hat.tight) | 1645, 0.5, 0.3, 0 | 7448 | perc.bongo |
| 123 | dembow (kit.reggaeton_clap, kit.reggaeton_hat) | 6433, 0.65, 0.45, 0 | 7887 | perc.conga_slap |
