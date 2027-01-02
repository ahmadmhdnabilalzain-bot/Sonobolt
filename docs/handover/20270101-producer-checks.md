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
| `low_runs` | every section with a beat or the singer (builds and a bare mix-in or mix-out left out): 35 to 80 Hz under the whole mix in the gaps between kicks; the bass tracks' lowest partial; in the drops the 100 ms before each kick under 120 Hz against the drops' own average (`devices_room`, called as it is); where kick and bass play, the bass tracks beside the kick in 36 to 141 Hz | -12 dB with a beat, -20 for the singer alone; lowest partial over 80 Hz: `an octave too high`; more than 7.0 dB empty before a kick: fault (6.5 to 7.0: unsure), naming the cause (bass more than 10 dB under the kick: raise; notes silent over 60 ms before it: lengthen); the 10 dB alone: unsure; sections whose `why` says `no bass` left out | DJAI-711; the room before a kick: the seven released remixes, never more than 6.5 (the lead's reading with `devices_room`) | a standard for dance remixes, not a judgement of the original song |
| `singer` L | straight runs of the song's own voice found in the mix against the bars where the score puts singing; a loop too short for a run counts bar by bar where the mix fits the very song bar the score names (within 3 % of the best fit anywhere; one bar, not two, at a loop's joint) | under 50 % / under 20 % | the lead's method; shares and 3 % chosen. Store song 66, a drop of 2-bar loops: as written 100 % of 16 bars; voice left out 0 %; another song's singer at the same places 0 % | short cries under a drop; takes at half or double time; one song measured for the loop case |
| `old_drums_trace` L | straight runs of the song's drum part found where no take is written | 4 bars: fault (unsure where the singer is found too) | the lead's method | mostly blind under new drums: it says `not measured` when 16 bars laid into a copy are not found |
| `voice_present` | bars where the voice is sung (within 12 dB of its usual) and within 18 dB of the mix; also a take where nobody sings, lifted until heard (fault) | under 25 % / under 15 % of bars | sung rule from `song_check.sheet`; shares chosen | whether the words fit |
| `hook` | places where the score plays the hook, or a take of the instrument's recorded figure, and the track is audible; where the reading of the figure is not sure, a recorded phrase that comes within a minute and returns is `unsure`, not a fault | after 65 s or once / after 95 s or never | chosen | it trusts the score for *what* is played |
| `tune` | each note's pitch on its own track against `material.tunes`, one transposition for all, and note starts | pitch under 75 % or starts under 65 % / 55 % and 45 % | chosen | whether the tune was read right from the song |
| `old_drums` | at each hit of the song's drum part, what is left of it in each take against everything else in the finished mix | refused: 3 hits within 2 bars from 6 dB under; remark: from 20 dB under | Painter and Spanias 2000 for the two levels (see below); the rest ours | a single hit louder than the rest; drums pitch-shifted far; a sound that keeps exact time with the drums |
| `old_drums_quiet` L | the same where the take is quiet | 18 % and -40 dB / 35 % and -30 dB | chosen | the same |
| `flam` L | leftover old hits 12 to 60 ms from a new kick or snare | 1 / 8 hits | chosen (the repo's 30 ms sits inside) | leftovers the line above misses |
| `voice_time` | rendered voice over the song's voice put by the score, 2 bars at a time; takes off the sixteenths by the score's numbers (15 to 30 ms: unsure), unless the move makes up for the song's own drums standing beside its grid there | 15 / 30 ms | 30 ms as `plain.CLOSE_S` | a wrong bar line in the song folder; a lean is read only where the drums agree within 8 ms |
| `drums_time` | each drum track's rise laid over the rise of the same hits played dry | typical 8 / 15 ms, drift 25 ms | chosen; 20 ms late is proven a fault | a groove template is only `unsure`; strips that reshape an attack |
| `tuning` | mode of spectral peaks in cents, new instruments against the voice | 12 / 25 cents | chosen | a singer who slides much |
| `pitch_clash` | held voice notes with an instrument tone 35 to 135 cents away and none on the note | 25 % / 35 % of held time | set on real songs (below) | passing notes count too |
| `voice_masked` | 300 to 4000 Hz, lead and chords 3 dB over the voice, by sung bar | 10 % / 30 % of bars | set on real songs | which one the ear follows; the buses |
| `kick_bass` L | bass louder than kick under 150 Hz in the kick's first 80 ms | over half of kicks: unsure only | set on real songs | an 808 that is meant to stand over |
| `kick_key` L | pitch of the kick's body held against the home chord (`judge_note`, the chooser's rule) | outside 38 to 66 Hz or no note of the chord: unsure only | released kicks keep one note through the chords | short kicks have little pitch |
| `kick_sound` | one kick hit on the kick tracks alone, as the kick chooser measures it; its note by the chooser's rule (`judge_note`: the home chord, 38 to 66 Hz, one note through the song) and the bass note under it | no click, no body, or outside 38 to 66 Hz: fault; outside the style's range, no note of the home chord, or the bass half a tone from it: unsure | released kicks; the click floor of the chooser | the note is read from a short body; the rest are our own limits |
| `kick_phase` L | kick and bass summed under 150 Hz against the two apart | 3 dB lost in 30 % of kicks: unsure only | chosen | |
| `phone` L | kick and bass after mono and a 200 Hz high-pass, against the rest | 24 dB under: unsure only | chosen | what a given phone does |
| `low_mono` | each drop: side against middle under 120 Hz, and the level lost folded to mono | -12 dB, 1.5 dB | `standards.toml` | |
| `width` | channel correlation and side level | under 0.3 or side under -30 dB / under 0 | chosen | |
| `tone` | each drop's third octaves, slope, 126 to 317 Hz and sub, measured by `passage` as the released recordings were | the standards table: p10 to p90 of 243 releases with 3 dB room; any step outside is a fault | `standards.toml` (DJAI-712) | mostly pop releases, not club masters; one range for all styles |
| `sibilance` L | top 0.5 % of 5 to 9.5 kHz against the usual singing level, beside the song's own voice | +5 dB: unsure only | chosen | how harsh it sounds |
| `loudness` | the loudest 8 bars (BS.1770) against what the score asks; under -11 LUFS is a warning whatever was asked | 1 dB unsure, 2 dB fault; under -11: unsure | `standards.toml` (aim -9) | not how loud it feels |
| `true_peak` | 4 times oversampled | over -1 dBTP | `standards.toml` (EBU R128, the repository's ceiling) | |
| `peaks` | each drop: largest sample over the RMS of both channels | under 9 dB fault, over 15 unsure | `standards.toml` (releases p10 10.4, p90 14.8) | |
| `limiter` | each drop of the finished file: its hits' rise in 10 ms and its peak over average; what the master took (attack, limiting, clipper) is told | a fault only under 5 dB of rise or 9 dB of peak over average; over 3 dB of attack lost, or the limiter or clipper past the table: unsure | the lead's rule (the 1 dB of attack lost is withdrawn); released 3.7 to 9.5 dB of rise | no kick in a drop: no rise is read |
| `lead_share` | each drop, from 500 Hz up on the tracks: the marked lead or the singer, the louder of the two (else the loudest other part, no drums or bass), against the drums | under 3 dB over the drums: fault; over 10: unsure | the lead's rule, read on four released drops | four releases split by a separator: a floor, not a target |
| `singer_key` | the score: a tune on a new instrument against the singer's takes; a take moved more than 2 semitones without `why` | any semitone apart: fault | the ears builder's case (store 33), the lead's rule | maqam songs not treated apart; not refused before rendering (`score.check` is the renderer's) |
| `clipping` | runs of 3 full-scale samples | 1 / 10 | chosen | |
| `clicks` | a jump 10 x its surroundings, over a quarter of full scale, at most 10 samples; says which track has it; the attack of a written note or hit of a new instrument is left out; one already in the song's part is only `unsure` | 1 / 3 places | set on real songs | a click under such an attack |
| `gaps` | under -55 dBFS for 0.4 s between first and last sound, silences of the score left out | any | chosen | shorter stutters |
| `balance` L | K-weighted loudness of each track against the kick, beside the style's table | 6 dB: unsure only | the style files (their own judgement) | how loud it seems |
| `tempo` | score `bpm` in the style's range; how far the singer is played from their own speed | outside or over `most_stretch` / over 1.5 x | the style files | whether the stretch sounds clean |
| `phrases` | length of the sections in which the singer does not lead | not in fours: unsure only | the lead's measure of human remixes | |
| `mix_ends` | first and last 8 bars: intro/outro section, a hit on 75 % of beats (an onset or the low end jumping), no singer | any: fault; both ends written under 8 bars (radio form): unsure | chosen | whether it is pleasant to mix |
| `tension` L | before each drop (not a drop that goes on): highs rise, hits thicken, low end out, or the drop steps up | none: unsure only | chosen | tension of harmony |
| `builds` | each section of kind build, from the score and the desk's report: length; how many things grow (roll, rise of noise or pitch, filter or room opening); a reverb or delay send, room move or device on the growing parts; two builds alike (own events, and the build maker's `need_different`). Level and low end of its bars are only a look | under 8 bars with no `why` that speaks of its length, under 3 growing things, no hall, echo, device or growing room, alike: fault; level sinking 3 dB, lows never leaving or stopping at once: unsure (the last bar before a drop may be a hole: left out) | the owner's words (DJAI-711), the lead's reading of them | reads what the desk sent, not whether the reverb is heard; released builds also sink and drop their lows |
| `second_drop` L | 16th-by-band pictures of drop 2 against drop 1 | under 3 / 1.5 dB | chosen | a changed idea with the same sound |
| `unchanged` | bars that match the bar 1, 2 or 4 before them | more than 16 bars: fault | the brief's 16 | slow filters, changing words |

## The lead's rules of the night (2 January 2027)

- **Low end between the kicks:** 35 to 80 Hz (every note the bass tool plays, E1 to Eb2) in gate, checks and bass tool, one constant. 35 to
  62 called a song in D thin for its key. One reading, `bass_line.gap_db`, in all three (the gate's own third-of-a-beat reading is gone).
  The gate's `running_bass`, read again on the releases by the lead: weak blocks (under -15, under -23 where no beat plays) at most 25 %
  (releases 17 % at most, the refused remix 41 %); the middle of the beat -14 or more, **a guard only** (worst release -13, the refused
  -10, so it tells nothing apart). `low_runs` reads each section at -12 and -20; those two were not read again this way.
- **Parts against each other** are read by both channels, (L² + R²) / 2 (`standards.part_power`): lead share, bass beside the kick,
  the singer over the beat.
- **`old_drums`** refuses only where old hits can be heard in the finished mix (`checks.old_heard`, section below). It replaces the
  share-of-a-take limit.
- **`lyrics_kept`** (the owner's rule): under 70 % of the singing is a fault, over 80 % a remark (`forms.kept_share`). A score has no field
  for an instrumental by order yet.
- **`melody_notes`** (the owner's rule): a lead whose `why` says it carries the song's melody, tune or hook and whose written notes are
  under half notes of the tune is a fault (0.5: the styles' note match, the only such limit a tool aims at).
- **`singer_level`**: a warning only. The lead asked for a refusal 1 dB under the quietest of the seven releases; only two are split
  (6.0 and 6.3 dB over the drums above 500 Hz), so the mark is 5.0 and it warns until the other five are read.

## What can refuse a remix (2 January 2027)

A fault stops a delivery for good, so only the owner's rule or a limit read on released recordings refuses; a limit of our own warns
(`checks.SOURCES`, applied in `check()`). Within a refusing line a reason of our own still only warns.

**Refuses: the owner's rule**

| Line | What it reads |
|---|---|
| `voice_present` | no track of the singer at all (a quiet or noisy voice warns) |
| `loudness` | a silent file (off the asked loudness warns) |
| `true_peak` | over -1 dBTP, the professional standard |
| `builds` | under 8 bars, dry, no effect, the same twice (his words); a fall past 10 dB (releases) |
| `old_drums` | the song's drum part played as a track, or old hits of it heard in a take |
| `lyrics_kept` | under 70 % of the song's singing kept (over 80 % is remarked) |
| `melody_notes` | a lead said to carry the song's melody whose notes are mostly not the song's |
| `stems` | no parts apart, so no new drums |

**Refuses: limit read on released recordings**

| Line | What it reads |
|---|---|
| `low_runs` | the bass between the kicks and before them; an octave too high is his complaint |
| `kick_sound` | no click, or a body outside 38 to 66 Hz (no body warns) |
| `low_mono` | the low end wide or lost in mono |
| `limiter` | attack under 5 dB (one release reads 3.7) or peak over average under 9 |
| `lead_share` | the lead under 3 dB over the drums (4 split releases); no lead or a louder part warns |
| `tone` | a third octave, the slope or the sub outside the releases |
| `peaks` | peak over average under 9 in a drop (two releases read 8.9) |

**Only warns: our own limit**

| Line | What it reads |
|---|---|
| `energy_loud` | the remix quieter than the original |
| `energy_low` | 3 dB less low end than the original |
| `energy_hits` | three quarters of the original's onsets |
| `energy_bright` | 4 dB darker than the original |
| `energy_pulse` | a beat 0.2 less steady |
| `energy_sections` | a section under the original's strongest bars |
| `drop_strongest` | a place stronger than the drop |
| `breaks_lower` | a break as full as the drops |
| `energy_curve` | sections out of their written order of strength |
| `voice_bare` | the singer never without low end |
| `low_steady` | the drops' low end moving 6 dB |
| `singer` | the singer found in under a fifth |
| `old_drums_trace` | old drums found where no take is written |
| `hook` | our reading of the hook |
| `tune` | our match of the tune |
| `flam` | eight old hits beside new ones |
| `voice_time` | a take 30 ms off its place |
| `drums_time` | new hits 15 ms off |
| `tuning` | 25 cents from the singer |
| `pitch_clash` | 35 % of held notes rubbing |
| `voice_masked` | lead and chords over the words |
| `singer_key` | a tune a semitone from the singer, or the singer moved over 2 |
| `width` | a correlation under 0 |
| `clipping` | ten flat tops |
| `clicks` | three places |
| `gaps` | a dead gap the score does not ask for |
| `tempo` | the singer stretched past the style's own judgement |
| `mix_ends` | no DJ intro or outro |
| `second_drop` | the second drop like the first |
| `unchanged` | 16 bars with nothing new |
| `singer_level` | the singer under the beat, from two split releases only |
| `source` | a low-rate source |
| `versions` | a radio edit no shorter |
| `chops` | a written chop not heard |
| `dubs` | nothing of the singer leading into a drop |
| `vocal_space` | a verse with no room for the singer |
| `motif` | a drop with no riff heard |
| `pads` | a written pad not heard |
| `mangled` | a written effect not heard |
| `glue` | one bus holding voice and drums |
| `throws` | a send left loud for 16 bars |

Never a fault at all: `kick_bass`, `kick_key`, `kick_phase`, `phone`, `sibilance`, `balance`, `phrases`, `tension`, `old_drums_quiet`.

**The audio gate's rows (`--ours`).** Owner's rule: `builds_differ` (2.5 dB), `true_peak`. Read on releases: `running_bass`,
`drop_lows`, `build` (a drop under 1 dB over its build: refuses 1 of 18 released drops), `kick`, `lead_share` (four split releases),
`attack` (5 dB: one release reads 3.7), `room_before_kick`, `loudness` (only over the loudest release), the nine mix rows (each fails
at most 5 % of 242 releases, **26 % fail at least one**).

Open: the refusing limits that a release does not pass are `build` (1 of 18 drops), `attack` and `limiter` (one release at 3.7),
`peaks` (two releases at 8.9) and the mix rows taken together. `singer`, `hook` and the energy lines read the owner's rules with limits of our own, so they only warn.

## Old drums: refused where they can be heard (2 January 2027, the lead's order)

`checks.old_heard(raw_take, raw_drums, in_mix, mix, tracks, rate=, bar_s=, stretch=)` is the one reading; the material should refuse a take
on it too (told; not done in this branch). At each hit of the song's drum part:

1. **How much is left.** At the song's own tempo, per third octave, the strength and turn of the drums' wave in the take, from all hits
   together. A band counts only where the turns agree past chance, where the same reading 93 ms before and after the hit is under half, and
   never above what the take holds at its quieter hits.
2. **Against what.** In the remix: that share of the take's track at that instant, scaled by what buses and master did to the band, against
   everything else in the finished mix in 20 ms (60 ms under 200 Hz), over the third octaves the hit lives in (within 10 dB of its
   strongest) **and something of it is left** (counting the others too let one loud tone hide the rest of a drum), a loud band also hiding
   10 dB less per band upward and 25 dB downward. Nothing counts under the ear's threshold in quiet or under a quiet room's 20 dB SPL (full
   scale taken as 96 dB SPL).
3. **Verdict.** From 6 dB under: refused when 3 hits lie within 2 bars (any 3, not neighbouring strikes: a quiet hat between two loud
   backbeats would else let them through). From 20 dB under: a remark.

**The two levels.** Noise stops hiding a tone only from about 4 dB under it, and a tone hides noise only from about 24 dB under it
(Painter and Spanias, "Perceptual coding of digital audio", Proc. IEEE 2000). These are the figures as a web search quoted the paper; its
page could not be read from the session. The lead's "5 to 6 dB, noise hiding noise" was not found. The spread slopes, the 10 dB, the 93 ms,
the 96 dB SPL, 3 hits and 2 bars are ours.

**Ladder on real stems** (measured before the last two changes above, which make it a little stricter on the made ladder): the song's own drums laid into a take, so many dB under it (whole-take level). "alone": nothing but the take;
"mix": the finished remix with its new beat. Figures are hits from 6 dB under, of all hits read. The takes already hold their splitter's
leftover, which is what "nothing added" shows.

| added | 66 alone (211) | 66 mix | 99 alone (118) | 99 mix | 100 alone (173) | 100 mix |
|---|---|---|---|---|---|---|
| nothing | 11, refused | 2, remark | 0, remark | 0, remark | 9, refused | 2, remark |
| -6 | 203 | 128 | 118 | 95 | 115 | 85 |
| -12 | 179 | 94 | 117 | 63 | 80 | 51 |
| -20 | 157 | 67 | 109 | 23 | 56 | 25 |
| -30 | 135 | 40 | 89 | 1, remark | 42 | 14 |
| -40 | 89 | 15 | 50 | 0, remark | 31 | 6 |

On 66 and 100 it still refuses at -40 because their own leftover is near the chance test, and a faint addition of the very drums tips more
bands over it. So below about -30 dB the count says little.

**Takes of real renders** (the ones the share limit of 2 % had read):

| Render | takes | by audibility |
|---|---|---|
| 66, craft's version 12A, melody under the singer | 3 places (bars 9, 61, 88) | bars 9 and 61 refused (23 and 13 hits), bar 88 a remark (5 hits, never 3 within 2 bars) |
| 100, amapiano, the song's hook | 4 takes of song bars 45 to 61 | none refused: 2 remarks, 2 passed |
| 99, house, the music | song bars 5 to 13 | passed |

The same reading counted on the most exposed third octave alone refused song 66's plain vocal take (9 hits); that is why the hit's bands are
counted together. **Not checked by ear.** It takes about 17 s on song 66's 33 takes (4 cores, loaded).

`old_drums_quiet` still tells the material's share in the quiet places of the takes and never refuses.

## One command, and the faults a score shows before a render (2 January 2027)

`python -m djai.lean.producer check SCORE.json [FILE] --song FOLDER [--json OUT]` runs the gate and every check line on one remix and
prints what refuses first, then remarks, then what is not known, with a fault count; exit 1 with a fault, 2 when the score or song cannot be
read. `checks.report(score, material, file)` is the same call. The score is rendered for its tracks; a `FILE` that is that render is what
is read, another file is a fault of its own line. Tempo, style, drops and bar 1 come from the score and are not guessed; `gate drops` only
says whether the sound shows each drop as one. `python -m djai.lean.producer.gate FILE --score SCORE.json` reads the same way (craft's
option).

`checks.from_score(written_out(score), material)` renders nothing. It can fault: `builds` (length, what grows, dry, two alike; not their
level or lows), `low_runs` (a section with a beat or the singer has a bass written under fewer than half its bars; some bars lacking is a
remark), `old_drums` (the drum part as a track, or `take_clean.judge` on each piece taken, once a piece), `voice_present`, `lyrics_kept`,
`melody_notes`, `stems`. A stutter take is a piece like any other; no rule is about its length.

`singer_clear` reads `voice_out.measure` (the voice builder's): the words under the beat and hissing s sounds refuse at the limits five
released remixes measured, the rest warns. It plays the remix twice more, and says `not measured` until `voice_out` is joined.

## What the command costs (store song 99, a house remix of 164 bars, 4 cores, 2 January 2027)

The five slowest parts of the check, final code, one run:

| Part | s | peak after it, GB |
|---|---|---|
| `singer_clear` (`voice_out` plays the singer alone and the rest again) | 87 | 8.3 |
| `drums_time` (was 455 s: every hit of every drum track was played again) | 37 | 5.9 |
| `old_drums` | 17 | 6.8 |
| `balance` | 15 | 6.5 |
| `energy_hits` | 15 | 5.2 |

All lines together 267 s; fetching the song's stretches 18 s, the gate 9 s, load 6 s. The render inside the command took 139 s where the
renderer had its tracks cached and 836 s where it had not. A cached run of the final code was not timed as one piece: the parts add to
about **7.5 minutes, where the lead's aim is 3**. Peak memory **8.3 GB, where the aim is 5**; the render holds 3.3 GB of it before a line
runs. Both aims need the renderer: the tracks and report without buses and master when the finished file is given, and a track cache that
survives an edit to files that make no sound (its fingerprint takes in `checks.py`).

## Steadiness of the beat, drum timing and reuse of a render (2 January 2027)

- **`energy_pulse`** (the lead's rule): for club, house, Afro house and future rave, the median of the steadiness over the loud 16-bar
  blocks of the finished mix (within 3 dB of the loudest): under 0.50 fails, under 0.60 is a remark, against no original. Seven released
  remixes read 0.61 to 0.88 this way. Over the limit it names the drum track that costs the most (drums only, one block, each left out in
  turn). Reggaeton and amapiano: printed only. The measure compares frames 11.6 ms apart, so a tempo whose beat falls between two frames
  reads a little low (a steady loop 0.88 at 124 BPM).
- **`drums_time`** looks for a hit's rise no further than half way to the track's next hit (style-afro's finding: a roll read its louder
  neighbour). An attack is learned from 24 hits.
- **`check SCORE FILE`** where `<name>.report.json` of `play` lies beside the file: mix and report are taken from them and the renderer
  makes the tracks only, after each track's reading is compared with the report. A changed score is rendered again.

**Store song 66** (craft's version 12A, 128 bars, 18 tracks), the command on a finished file with its report: **220 s, peak 5.2 GB** (the
render inside it 1.8 s; `singer_clear` 50 s, run last with the other lines' audio let go, which took the peak down from 6.5 GB). The lead
holds 228 s as fine for now; the aim for memory is 5 GB.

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

(The `old_drums` figures below and above are of the reading before 2 January; the present one is measured in its own section.)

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
| `motif` (31) | a drop with no lead, recorded hook or sung hook heard in it | the lead barely heard; over 70 % of a written lead's notes on top of the singer | written leads at their notes; takes of the song's melody marked `lead` or with no role; takes of the song bars of the sung hook | whether it is a good answer |
| `pads` (32) | a pad is written and not heard | a pad barely heard; no pad; 4-bar stretches move under 0.25 octaves and 2 dB | the pad's own track | texture changes inside a stretch |
| `mangled` (33) | a written effect changes the sound's shape under 3 dB | nothing of the song is mangled | part tracks against their takes | mangling done by a strip; chops are taken at their word |
| `glue` (43) | the voice shares a bus with drums | a bus without compressor or clipper, or past 4:1 | the score only (buses are not in the tracks) | what the bus does to the sound |
| `throws` (44) | a send over -9 dB unmoved for 16 bars or more | no send moves up 6 dB within 2 bars before a new section | the score only | whether the throw lands on a word |

**Track levels.** The renderer hands tracks over before the section levels and the master's gain; the checks put both back from its report before asking whether a part is heard. Until 1 January 2027 they did not, and read parts of real renders 4 to 5 dB too quiet, or more.

**The standards lines on released records** (7 store originals as they are, their three loudest 16 s standing for drops): `true_peak` faults 6 (commercial masters often pass -1 dBTP), `tone` 3, `low_mono` 2, `peaks` 1. These are the targets for what we make, not a judgement of the records; with limits drawn at the releases' 10th and 90th percentile, some releases fall outside by construction.

### Heard, band by band
`chops`, `dubs`, `motif` and `pads` judge "heard" by third octaves (31 Hz to 16 kHz): per frame, how far the sound's own strongest bands lie under the mix in
the same band; the median over the frames where it sounds. Up to 12 dB: heard. 12 to 18: barely (`unsure`). Past 18: not heard (`fault`). Both numbers are our
own judgement of masking, not a hearing model. The lines of `checks.py` that ask whether a part is heard (`voice_present`, `hook`, the beat of the song's drums, `mix_ends`) use the same function; `barely` counts as heard there.

### On real renders (1 January 2027)
Four trials rendered and checked: song 99 club, songs 99 and 66 future rave, song 66 club v12. Nobody listened to these lines against the audio; "true" below
is read from the score and from measurements.

The margins below are read with the master's gain and the section levels back on the tracks (see "Track levels"). The first run read the tracks without them,
about 4 dB too quiet, so it also called two chops faint that are heard.

| Line | First run | Finding | Now |
| --- | --- | --- | --- |
| `motif`, song 99 club | fault | wrong: the song's recorded hook plays in both drops, as a take | ok |
| `motif`, v12 | fault at bars 45, 105 | wrong: a take of the song's melody marked `lead`, at the mix's own level in its range | unsure at bar 89: the only lead there (oud, 112 notes) lands on the singer 93 % of the time. True; may be intended in a sung chorus drop |
| `pads`, rave 99 and 66 | fault "cannot be heard" | wrong: 20 dB under the whole mix, level with it in its own range | ok |
| `chops`, rave 99 | fault "cannot be heard" | wrong: 8 dB under in its own range | ok |
| `chops`, song 99 club and v12 | unsure "no chop" | wrong: the voice is stuttered as short takes (v12: 3.5 to 8 dB under in their range) | ok |
| `glue`, song 99 club and v12 | unsure "no compressor" | wrong: a clipper on the drum bus is the glue | ok |
| `dubs`, rave 99 | unsure for two drops | wrong: those drops follow a drop | ok |
| `vocal_space`, rave 99 and 66, bar 17 | fault | true: no send, move or effect, and the voice alone falls 22 to 68 dB within 0.45 s of a phrase | unchanged |
| `source`, song 99 | unsure "nothing above 15.8 kHz" | true of the file; the limit (0.72 of the top) is close to it | unchanged |
| `source` on 66; `stems`; `versions`; `mangled`; `throws`; v12 `throws` | ok, unsure, not measured | agree with the scores | unchanged |

A full check of one render takes 62 to 119 s on this 4-core machine (all lines, not only these).

## The checks against the owner's words (store song 66, version 11)

The owner refused the first full-length remix (DJAI-711). On version 11, nearly the same build, the checks name these without being told:

| What the owner said | Line | What it read |
|---|---|---|
| the kick sounds a bit off | `kick_sound` fault | no click (2 to 6 kHz -43 dB of its power), 55 Hz is not in the chord |
| no low-end bass running | `low_runs` fault | 4 of 8 sections without it; the bass an octave high (98 Hz) |
| the second build is like the first | `builds` fault | the build at bar 85 is the same as the one at bar 45 |

## One reading of a build (2 January 2027)

The level rules of a build stand in `gate.py` only (`build_reading`, `build_sag`, `build_faults`, `build_remarks`, `build_verdict`) and
are read by the gate, `checks` (`builds`), `buildups_fit` and `buildups_judge`. Before this, four places disagreed. The limits come
from the lead's run of the gate (322e7eb0) over the 18 drops of the seven released remixes; this session has not seen the files.

| Part | Released, read this way | Refused | Remark | Tools aim at | Released refused |
|---|---|---|---|---|---|
| drop over the four bars before it | -1 to 6 dB, median 3, 8 of 18 under 3 | under 1 dB | 1 to 3 dB | 3 or more | **1 of 18** (its build is 1 dB louder than the drop) |
| level fall inside (8 bars before the drop, the last left out) | 17 fall 4 or less, one 9 | over 10 dB | over 4.5 dB | no fall | 0 of 18 |
| lows out | 2 to 30 bars before every drop | never | `checks`: never leaving or at once | 5 dB or more under | 0 |
| climb (things that grow) | not readable from audio | `checks` only, from the score: 3 of 4 | | | |
| two builds alike | audio 0.7 to 8.3 dB, one release repeats its build | ours under 2.5 dB (the owner's word) | others | | not a rule for releases |

"Lows gone" was counted at 15 dB under the drop and read 0 where the bass was out for 8 to 30 bars; it is now 5 dB (`bass_out`), bar
by bar under 120 Hz back from the drop, one bar of a fill allowed, up to 36 bars back. **Not yet held against the releases' list.**

On renders: version 11 still fails (`builds`: 4 bars, dry, the same twice; gate: builds 2.3 dB apart). Its drops stand 2 and 3 dB over
their builds, which is now a remark in the gate.

## The room before a kick: the bass fault's source

`devices_room.read_file` (the gate's drops and kicks), under 120 Hz, dB against the drops' own average. The seven released remixes
as the lead ran it, numbers passed on by the devices builder; this session has not seen the files.

| Release | 1 | 2 | 3a | 3b | 4 | 5 | 6 (few kicks) |
|---|---|---|---|---|---|---|---|
| kicks | 160 | 230 | 121 | 47 | 105 | 63 | 16 |
| room | -4.4 | -6.5 | -4.4 | -4.7 | -1.3 | +1.7 | -0.8 |

Release 2 reads 6.5, the most of the seven, so a limit there had no margin: ours is **refused past 7.0 dB under, a remark from
6.5**, and the bass tool aims at about 3.

Our renders of song 66 through the same rule (2 January 2027; drops and tempo from each score):

| Render | room, gate | room, `low_runs` | Cause named | Verdict |
|---|---|---|---|---|
| version 11 (refused) | -8.7 | -8.8 | bass 11 dB under the kick; notes stop 204 ms before it | fault |
| craft's version 12A | -11.2 | -12.0 | notes stop 119 ms before the kick | fault |
| craft's tool-only, train 2 | -3.4 | -3.5 | - | passes |

## What the finished file alone still shows (1 January 2027, three renders)

`gate --ours` on the rendered file, with the original song for its key, no score: no tempo, no drop times. Measured on the branch
at c3e01c93 (the gate has not changed since). "yes": a fault row names it. Nobody listened.

| The owner's point | Version 11 (refused by the owner) | House remix of song 99 | Rave remix of song 99 |
|---|---|---|---|
| kick sounds off | **not measured** (no drop found) | passes (56 Hz, click -25) | passes (55 Hz, click -20) |
| build weak (drop under 3 dB over it) | **not measured** | passes: drop 6 dB over | yes: drop 2 dB over |
| the two builds alike | **not measured** | yes: 0.1 dB apart | not measured (one drop found) |
| no running bass | yes: 11 of 27 blocks thin | passes | passes |
| not mixed | yes: 126 to 317 Hz is -11.9 dB | no mix row fails (loudness -13.0 is a remark) | no mix row fails |

No row of the audio gate hears that a build is **short** or **dry**: it reads only how far the drop stands over it. Those two are the
score check's (`checks`: `builds`).

With the score's tempo and drop times (`--bpm`, `--drop`), version 11 fails all five: `kick`, `build`, `builds_differ`,
`running_bass`, `low_middle`. Without them three of the five are lost, because version 11's drop stands only 2 to 3 dB over its build
and the drop finder finds none (it also read 130.4 BPM for 128). So for our own files always give the drops. A sheet without them now says "drops not found: three points not read" and the command exits
with 2, not 0, when no row faulted.

## The gate: audio only (`producer/gate.py`)

`python -m djai.lean.producer.gate REMIX --original SONG [--ours] [--bpm B] [--drop S] [--style S] [--stems DIR] [--json OUT]`
(`--drop`: seconds of the first drop. `--ours`: a file we made; loudness and true peak are then rules, otherwise remarks.)

**Mix rows**, each limit drawn so that at most 5 % of 242 released recordings fail it (the 243 of the store, one unreadable; loud
passages, measured as the standards' releases were; only numbers kept). **62 of them (26 %) fail at least one mix row: the false alarm.**

| Row | Allowed | Releases failing |
|---|---|---|
| tone_slope | -2.5 to 0.45 dB/octave | 3.7 % |
| low_middle | -10.7 to -3.2 dB | 5.0 % |
| sub | at most -8 dB | 4.5 % |
| third_octaves | at most 35 dB outside, all bands added | 4.1 % |
| peaks | 9 to 16.5 dB | 4.5 % |
| low_mono | at most -5.5 dB | 4.5 % |
| mono_fold | at least -1.5 dB | 3.7 % |
| width | at least 0.45 | 4.5 % |
| clipping | at most 0.1 % | 4.1 % |

**Rows of the remix's form**: they cannot be set on releases, which are not remixes. **They rest on 7 released remixes and 1 refused.**

- `running_bass`: the one row that separated the refused from all seven released (the lead's runs; by the share of weak blocks).
- `build`: with `--ours` a drop that does not stand 3 dB or more over the four bars before it is a **fault**; of another's recording a
  remark. 18 real drops in the seven released remixes (the lead's reading): bass out before every one (2 to 30 bars, median 8, 7 to 33 dB
  under the drop), the whole 3 to 17 dB under, mostly 4 to 7; the treble rises in six. The shape of a build is judged from its score
  (`checks`: `builds`).
- `kick`: body 38 to 66 Hz (the chooser's limits), click -36 dB or more (released -26 to -33); the key's note is a remark.
- `builds_differ`: with `--ours` a **fault** when the four bars into two drops read under 2.5 dB apart (the middle difference of a cell of
  the sound picture); the row also says the level line and the bars without lows. Released remixes read from 0.7 dB up, so for others it is
  a remark. The margin is thin: version 11, the same build twice by the owner's ear, reads 2.2 to 2.4.
- `lead_share` (needs `--stems`): from 500 Hz up; with `--ours` under 3 dB over the drums is a fault, over 10 a remark. Four releases split
  by a separator: a floor, not a target.
- `drop_lows`, `attack`: guards; they did not separate.
- Without `--ours` the drop finder's passages are printed as "full beat from": sung full-beat parts are found too.
- `peaks` is a rule for our own files only (two released remixes read 8.89 and 8.93 against 9). `loudness` under -11 LUFS on ours is a
  warning (a remark); over the ceiling of the standard it is a fault.

**The lead's run on twelve (f9620fea, 73 s for the lot, before the build rows became faults on ours).** Seven released remixes: 2 faults in 126 rows (`builds_differ` on one, 0.7
against 1.8, now a remark; `sub` on one, -6.3 against -8, limit left: one file of seven). Version 11: `running_bass` and `true_peak`
fail, nothing else. So the gate leaves released work in peace and says little about ours beyond the bass.

**On finished audio alone, one row (running bass) has separated the refused remix from the released ones, n = 7 and 1; everything else
guards.** With this the gate is finished; it is not to be tuned further on these recordings.

Limits: the remix-form thresholds were set with these recordings in view, so passing them is not proof for a new song; n = 7 and 1.
Drops are found from the audio and can be wrong: for our own files give every drop (`--drop S S`). Taste is not judged.

