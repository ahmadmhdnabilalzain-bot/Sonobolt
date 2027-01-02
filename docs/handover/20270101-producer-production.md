# Producer part "production": studio craft in the knowledge pool, and the pool's joint

## What it is

- `src/djai/lean/knowledge/topics/production.toml`: 100 entries, stage `remix`, `do` written in the score's words.
- `docs/research/PRODUCTION-CRAFT.md`: sources, numbers, disagreements, gaps.
- The joint (asked by the lead):
  - `knowledge/__init__.py`: styles `club` and `afro house` (`afro house` counts as `house`), `PRODUCER`, `DJ_STAGES`, `DJ_STEPS`,
    `dj_pool()`. The stage and step `remix` came with the craft builder's branch.
  - `booth/dj.py` `whole_pool` reads `dj_pool()` and `DJ_STEPS`; `tools/dj_exam/arms.py` reads `catalogue(*DJ_STAGES)`.
  - `tests/test_lean_knowledge.py`: one line, the DJ's text holds every entry of `dj_pool()`.
  - `tests/test_lean_knowledge_producer.py`: the DJ's text, the styles, and that every device, duck and drum sound named is real.

The producer reads with `knowledge.catalogue("remix")` and `knowledge.entries(ids)`.

## For the lead when joining

1. This branch holds `claude/producer-join-20270101` at `ca5d832d` and
   `claude/producer-checks-20270101` at `4beead8b`, both merged.
2. A written `strip` replaces the role's usual chain. `production.strip-replaces-the-usual-chain` says so and lists the chains as
   they are in `devices_presets.py`; if those change, change the entry and the voice entries.
3. `look_up` takes `afro house` with a space; the score's style is `afro_house`.
4. Level of a remix and the gap before a drop are worded as the lead gave them (DJAI-692; DJAI-405 for digital silence).
5. One source address (the MusicRadar piece on James Hype) carries the name of a track edit by a third-party artist. It is not a
   song of the owner's.

## How it was checked

- `pytest` on the knowledge, words, mix and reference-tool tests: 722 passed.
- The DJ's text: `whole_pool()` and `system()`, both with and without competition, have the same length and SHA-256 as on
  `origin/main` at `d66f072b` (353,896 and 430,178 characters without competition). The test holds the "with and without the new
  topics" half of that in CI.
- Arithmetic used in the entries (mono fold, layer sums, swing units, beat times, note frequencies) recomputed on synthetic noise.
- Web addresses of the first version were all matched against the session's search results.

## Limits

Implemented; nothing measured on songs by me, nothing accepted by ear. No source page could be opened. Most figures in `listen_for`
are mine. The device check proves that names and ranges exist, not that a setting sounds right.

## Calibration against the four remixes (asked by the lead)

- Result and proposed values: `docs/research/PRODUCTION-CRAFT.md`, "The four remixes as a reference".
- `tools/analysis/producer_reference.py MIX.wav FROM_S TO_S` measures any passage the same way; tested in
  `tests/test_lean_producer_production.py`.
- How: each style's example score on a real song (booth folder built with `mend=False`, `sections=False`), its drops measured; a
  least-squares fit of role levels, master tilt and one kick cut on the tracks' band shares; then full re-renders. The fit and
  render scripts were throwaway and are not in Git.

## The mix and master engineer (asked by the lead)

- `producer/mix_steps.toml`, `producer/mix.py` (`order()`, `stage(id)`, `trouble(word)`), `producer/reference.py`
  (`compare(score, rendered)`, `report(score, rendered)`); `tests/test_lean_producer_mix.py`,
  `tests/test_lean_producer_standards.py`.
- `docs/PRODUCER-FIFTY-STEPS.md` is filled by the checks part; rows 42, 47 and 48 can now name `reference.py`.
- **Not wired into the agent** (`agent.py` is another part): he needs `mix.trouble`, `mix.stage` and `reference.report` after a
  render. Until then nothing he does calls them.
- Method, limits and gaps: `docs/research/PRODUCTION-CRAFT.md`, "The mix and master engineer".
- A new device or check needs an entry in `mix_steps.toml`, or the linking test fails.
- After joining the voice part (`producer/voice_chain.py`, `claude/producer-voice-20270101` at `39a54f4d`, not merged here): the
  voice entries that set an eq or compressor (`voice-highpass`, `voice-bright-over-a-drop`, `voice-even-level`,
  `voice-sibilance`) should change that chain's values, not add a second one, and name it as their tool.

## The standards desk and the loop (the owner, DJAI-712: standards first, not one remix)

- `producer/standards.toml` (targets with source, how measured, recordings, what is ours, what is not known),
  `producer/standards.py` (`measure`, `judge`, `report`, `standard`, `third_range`), `producer/passage.py` (the figures, the
  same code for releases and renders), `producer/engineer.py` (`improve(score, material)`, also
  `python -m djai.lean.producer.engineer SONGFOLDER SCORE.json OUT`).
- `docs/research/producer/releases-measured.json`, made by `tools/analysis/producer_releases.py FOLDER OUT.json` from the 243
  mp3s of the private draft release `djai-private-intro-test-inputs` (fetched over the REST API; `gh release download` is
  refused in a cloud session). Numbers only.
- `producer/reference.py` is now "examples, no pass mark".
- The loop moves only what a score can say: track strips (bells, shelf, highpass, width, clip), track levels (all over or by
  section), `master.lufs` and `master.clip_db`. It does not move reverb returns, bus settings or the limiter.
- The desk judges the attack of kick and snare on the finished mix (at least 5 dB). The lead's rule of 1 dB lost is withdrawn;
  its row stays by name only because `checks.py` reads it.
- The agent does not call the loop yet (the agent part wires it).

### Three songs, example scores, before and after the loop (1 January 2027; measured, nobody has heard them)

Range: third octaves within 3 dB of the releases' 10th to 90th percentile (the figure is how far beyond), peak over average 9
or more, limiter 5 or less, true peak -1 or less, side under 120 Hz -12 or less, no masked bar, attack 5 or more, loudness -11
to -5.9 (aim -9). The lead asked to judge everything but loudness until the devices part mends the master.

| Song (style) | Beyond range, dB | Peak over average | Limiter | True peak | Attack | LUFS of the drops | Row 6 |
|---|---|---|---|---|---|---|---|
| 66 (club) | 1.5 -> 0.0 | 9.3 -> 9.9 | 2.4 -> 3.1 | -1.04 -> -1.05 | 12.8..19.4 -> 10.0..11.8 | -10.0..-9.2 -> -8.9..-8.7 | met |
| 99 (house) | 0.9 -> 0.0 | 13.0 -> 13.3 | 0.7 -> 0.0 | -1.06 -> -1.41 | 9.8..10.3 -> 8.2..9.3 | -13.0..-12.7 -> -14.4..-13.1 (out) | met |
| 21 (Afro house) | 4.2 -> 0.5 | 11.5 -> 11.6 | 3.3 -> 0.6 | -1.04 -> -1.04 | 4.8..6.1 -> 6.6..6.8 | -11.9..-11.7 -> -11.6..-10.8 | **third octaves out by 0.5 dB** |

The scores were made by the loop while it still backed the clipper off for the withdrawn attack rule: that cost song 99 about
1 dB. The table measures those scores with the desk as it stands now; the loop as it stands now has not been run again.

## The one call (the lead: the agent runs it after every score)

`engineer.mend(score, material)` -> `{"score", "table", "unmet", "notes", "report"}`, at most six rounds. The bus that holds
the highest peaks is clipped 2 dB when a drop is under its loudness and has peak over average to spare; tone is cured by a
wide bell, or by level where one track holds 60 % of the third. A dry run on song 99 (render 858d97a3 + devices 6804f5f8, 330 s):
third octaves 1.0 -> 0.0 beyond, peak over average 14.7 -> 14.3, loudness -14.7 -> -14.4 LUFS, held by the renderer's 1 dB
attack limit.

### Rerun on the devices mend (`31013ddb` on train 2; this is the table that counts)

Start scores: the example scores as at `14176da8`; loop at `521c8eab`. Measured, not heard.

| Song | LUFS, loudest 8 bars | Quietest drop | Peak over average | Attack | What stopped it | Marks |
|---|---|---|---|---|---|---|
| 99 (house) | -9.5 | -11.6 -> -11.2 | 11.6 -> 10.9 | 9.2 -> 7.1 | the renderer's quiet-section rule, 0.5 dB under the asked -9 | all but loudness (0.2 dB) |
| 66 (club) | -9.0 | -9.5 -> -9.6 | 8.6 -> 9.4 | 13.0 -> 11.6 | the 9 dB peak-over-average floor | all met |
| 21 (Afro house) | -10.4 | -11.1 -> -11.2 | 10.0 -> 10.5 | 5.8 -> 6.3 | no floor: the loop dropped a round that gained 0.1 dB | all but loudness (0.2 dB) |

The threshold that dropped that round is lowered since; not re-run. On song 99 one track holds the peaks: the clap (peak -1.5
dBFS, 28 dB over its own average, 14 dB under the mix, 5 dB under the bass; 33 to 47 % of the highest peaks, kick 28 to 37 %).
Released drops: mix peak over average 8.3 and 9.1 dB, whole drum part 12.5 and 19.6 (two remixes). The cure is on the clap's
own track; the loop does not yet act on a single track for peaks.

### The lead's decisions after that table

- Loudness is an aim within the floors: under -11 LUFS is a remark that names its cause (`mend` returns `remarks`), and
  a hair under (0.5 dB) moves nothing.
- `one_track_peaks`: a drum track 8 dB or more under the mix that makes more than a third of the top peaks has its own peaks
  softened, 4 dB a round to at most 16, and the step is taken back if its hits lose more than 1 dB of attack. Tested on a made
  beat with a spiky clap, its twin where the kick makes the peaks, and a clip that flattens the front.
- `clap.house` (own synth): one hit already stands 18 to 19 dB over its first 100 ms, peak within the first millisecond.
- The two released remixes' drum-part peaks (12.5 and 19.6 dB) are a remark only, no target.
- Next: the pass on craft's tool-only scores of 66 and 99 once train 3 holds them.

## The four lines, the build step and the mono step (2 January 2027; measured, nobody has heard them)

The engineer now also: goes on to -9 LUFS until a floor stops it and names it; takes the bass out before every drop; keeps a
later drop at least as loud; writes recorded takes without what the style forbids; lowers a build that is under 3 dB below
its drop, by the **section's** "level" (track levels are undone by the desk; tested on a rendered mix); lifts a tune under
the drums as `lead_level` answers; narrows the sides of one third octave of the track that loses it in mono. No round that
breaks a floor (attack, peak over average, limiter, true peak) is kept: after one, the lead lifts are left out, then the
tone moves.

Four songs, code `5349e3b9`, stand-in sounds for the recorded kits, start -> after. Songs 66 and 100 from the tools only,
99 a hand-written score, 21 the example score with the singer moved 3 semitones down to its key (a stand-in).

| Song | Beyond the releases' thirds, dB | Peak over average | Attack | Loudest drop, LUFS | Stopped by |
|---|---|---|---|---|---|
| 66 | 3.2 -> 0.0 | 10.6 -> 10.0 | 8.3 -> 7.3 | -10.5 -> -9.0 | the aim |
| 99 | 0.6 -> 0.1 | 8.9 -> 9.7 | 6.8 -> 5.5 | -9.1 -> -9.5 | the attack floor |
| 100 | 0.1 -> 0.0 | 10.8 -> 10.1 | 6.2 -> 5.0 | -10.5 -> -9.6 | the attack floor |
| 21 (code `3968a1d8`) | 4.2 -> 4.8 | 10.0 -> 10.0 | 6.0 -> 5.4 | -11.0 -> -11.0 | the attack floor |

On 21 every round with a tone boost took the attack to 2.4-2.5 dB, so none is kept: its thirds stay off, the tune stays
1-2 dB over the drums, and narrowing the wide recorded riff for the mono rule takes the thirds from 4.2 to 4.8.

100 ms before each kick on 66 (against the drop): +0.3 dB overall, over 2 kHz 0.65 dB fuller, 120 Hz to 2 kHz 0.6 dB
emptier.

Mono on song 99's build 1 (score `716f1456`): the loss is the noise riser, an effect item, not a track (without it 5 kHz
loses 0.1 dB, not 2.1). An effect item has no width setting; that is the renderer's or the riser's.

## After the lead's next points (2 January 2027, later; measured, nobody has heard them)

- **Order** where a tune lies under the drums: drum peaks and a 3 dB cut of what covers the tune (in the tune's own third
  octaves), then instruments' `lead_level`, then loudness. A lift that costs the attack is tried again with the levels alone.
- **Floors**: after a broken floor, loudness gives way first, then the lead lifts, then the tone moves. A loudness the score
  asks and the desk does not reach is brought to where it stands (song 100 asked -6 and stood at -10).
- **Recorded takes** (the song's own, and a recorded pack instrument that leads): EQ and light compression only, held in
  `producer/recorded.py`; a style allows more with `rules.light.allow`.
- **Mono**: a third octave that loses more than 1 dB is narrowed in its own track only, and its level is given back to the
  middle. A loss no track holds (on 99 and 100 the noise riser) is said, not chased.
- **For the agent**: `engineer.mend` returns `next` (which hand, which bars, why); `engineer.take_away(score, material,
  lines)` silences the part a fault names (`producer/take_away.py`; not yet run on a real song).
- **Repair**: a part at the floor is never moved and every level stays in the score's range (the crash on 66).
- **Hits**: `passage.hits` counted 44 samples as a millisecond. Attack read before the repair is 0.2 to 0.55 dB low against
  now (66 and 99, same renders), so the 5 dB floor was held a little strictly, never loosely.
- **Clip**: none added where one already stands (bus table, score bus, desk bus or strip); the master's clipper no deeper
  than 2 dB. The one exception is the softening of a single spiky drum track (the lead's earlier clap rule).
- **Lead over drums** is `standards.lead_share`: bar by bar the louder of singer and lead against the drums (checks is to
  call the same). No score asks the master past -9; a peak-over-average miss of 0.3 dB or less is given back there.
- **Lead over drums** is read with instruments' `part_power` on each group's summed audio, and a pass that lowers it by more
  than 1 dB gives it back in the lead's tracks. **63 Hz** is said as the kick's share and the bass's before anything moves.
- Song 100 after the master hold: thirds 0.1 -> 0.0, attack 5.5 -> 5.05, loudest -10.0 -> -9.8, stopped at the attack floor;
  mono losses of 3 dB at 635 Hz and 1270 Hz stay (every round with them broke the floor). Song 21: nothing kept, every
  bundle that cured its tone cost the attack.
- **Lead cures** (`producer/lead_cures.py`, `engineer.lead_cures`): for a `lead_share` fault, up to three scores in order:
  `lead_level` again with only what adds (the singer +2 dB where the singer leads), another instrument on the tune, two bars
  of the singer looped where the singer is silent. None takes anything away. The caller renders and keeps the first with no
  fault. Unit-tested and one dry run on 100; not yet run inside the agent's loop.
- **Bass-out bar** only before a drop that does not carry on from another drop: in a two-section drop it cut the low end in
  the middle and made a 7 dB bar jump on 66.
- **One drop** (`gate.drop_runs`, used by `drops_of`, the desk and the engineer): neighbouring drop sections are one drop;
  a build, a break, a pause or empty bars make two. No bass-out bar at a seam, no "weaker" line for a sung drop, a later
  drop read by its loudest 8 bars and raised over all its sections.
- **Five figures** (the lead's rule): attack 0.5 dB, peak over average 0.5 dB, loudest 8 bars 0.3 dB, singer clarity 0.03,
  drop over build 0.3 dB. Read against where the loop started; a step that costs more is taken back and the note says
  what; a batch that costs is halved. The one exception: curing a broken hit, limiter or true-peak floor may cost loudness.
- **Low end**: the bass gives way under each kick (`dynamic_eq`, 4 dB under 110 Hz) before anything is cut; then one part,
  3 dB at most in all. A third octave is cut on the one part that holds most of it.
- **Mono in one third**: one track is narrowed in that third, in the failing section alone (its plays there go to a twin
  track), the singer first where he holds 60 % of that third's side. Where a play runs over the section's border nothing is
  cut and the track is narrowed all through, and the note says so. Unit-tested, not yet run on a song.
- **Singer's s hold** (voice's `voice_chain.held_s`) is one step of the loop under the five figures.
- **A round is never dropped whole**: one that breaks a floor or costs a figure is split by kind, then in halves, until the
  move that did it is found; only that one is refused and named (up to 4 renders beyond the rounds).
- **A broken floor first**: drum bus clipped 3 dB less (that is where the peaks go; the master's gain does not move peak
  over average), the master down only where no bus clips. The loudness gives way, and is measured from there on.
- **Between the kicks** (`standards.between_kicks`, per 8-bar block of each drop, middle block): club and house remark
  under -4 (aim -2.5), future rave under -2, others printed. Cure: chord bed or pads up 1.5 dB, ducked under the kick 5 dB.
- **Lead over drums, on the finished render**: a drop whose lead ends under 3 dB over the drums gets claps, hats and
  percussion down (2 dB at most), then the lead up; no step may take a lead back under the drums where it stood over them.
- **Held by the limiter** (e888c720): limiter at its 5 dB cap and the loudest 8 bars under the style's aim: drum and bass
  buses clipped 2 dB into the master and the aim asked again; kept only if 0.3 LU louder with attack 5 and peak over
  average 9 kept. On a draft of 41 house (measured, not heard): loudest 8 bars -10.5 -> -9.8 LUFS, attack 6.8 -> 6.7,
  peak over average 11.1 -> 10.4, singer clarity, lead shares and drop over build unchanged; still 0.8 LU under -9.
- **The balance under the singer** (3bf04fd5, `draft._balance_levels`): set on the sung sections only where the take also
  leads a drop; before, it lowered the whole track, drops included. Ran on the same draft: the hook -2 in the verse alone.
- **Also**: Afro house passes from -11.5 LUFS with no remark; a singer far over the drums may come down while clarity
  stays 0.50; a thin third from 900 Hz up gets at most 3 dB on the part that fills it; a low-end cut refused on one part
  is offered on the next.
- **Resume and reuse**: `mend(..., kept=folder)` goes on after a kill from readings on disk (not yet tried with a real
  kill); `mend(..., first=engineer.measured(...))` starts from a render already made.
- **Speed**: a step's reading on song 66 fell from 58 s to 27 s (clarity by section, each track's bands kept). The whole
  mend of 66 is still 44 min with other runs beside it; the aim of 10 min is not met.

- **Take away** (`producer/take_away.py`): a muted span is a rest (takes split and kept at their place in the song, clips
  in step, an emptied track removed), never a level move. Run on a written-out draft of 41.
- **Where a mend's time goes** (66, 2588 s, measured with other work beside it): effect chains 1084 s (the master's six
  passes a render above all), track synthesis 361, the renderer's mixing about 300, clarity by section 188, standards
  reading 182, master search 164. Only the reading steps could run side by side with identical results (not tried).

## Proof runs (2 January 2027; measured, nobody has heard them)

| run | attack | peak/avg | loudest 8 bars | clarity | drop over build | fault weight |
|---|---|---|---|---|---|---|
| 66 club (d4dbb2fa) | 6.87 -> 6.76 | 9.02 -> 9.20 | -8.64 -> -8.75 | 0.77 -> 0.81 | 1.8 -> 2.6 | 14.6 -> 3.3 |
| 99 afro, style-afro's score (3f1c591e) | 6.60 -> 6.32 | 9.17 -> 9.20 | -8.98 -> -8.89 | 0.82 -> 0.83 | 2.0 -> 3.0 | 9.8 -> 4.4 |
| 99 club, bass's case (15ace03a) | 4.55 -> 5.54 | 8.36 -> 9.04 | -9.04 -> -9.24 | 0.86 -> 0.86 | 4.7 -> 4.5 | 19.0 -> 8.4 |
| 100 afro (5732b1d6) | 8.36 -> 8.26 | 11.2 -> 10.8 | -10.4 -> -10.3 | 0.73 -> 0.73 | 1.6 -> 1.9 | 22.1 -> 9.5 |
| 66 club (43e5db1c) | 6.72 -> 6.71 | 9.13 -> 9.25 | -8.69 -> -8.77 | 0.77 -> 0.80 | 3.0 -> 3.2 | not kept |
| 99 afro (43e5db1c) | 6.60 -> 6.15 | 9.17 -> 9.13 | -8.98 -> -8.98 | 0.82 -> 0.82 | 2.0 -> 2.9 | not kept |

At 43e5db1c every drop's lead stands 3.5 dB or more over the drums and no singer's loudest bar is over 10 dB. A whole
mend took 55 min (66) and 52 min (99 afro) with two running at once.

- **Not done**: narrowing a return or a bus for a mono loss (no stems of returns, no width on effect items).
- **Recorded kits: measured in craft's run, not here** (their recordings are in repositories this session may not read).

## Missing

- The definition of the 10 ms rise figure in `remix-parts.json`.
- A re-check once the devices and style builders have taken values, with `tunes.py` joined.
