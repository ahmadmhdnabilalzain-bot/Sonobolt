# What the DJ agent needs to carry out its knowledge (DJAI-550)

Study and design only; nothing here is built. Pool read: `claude/dj-senior-20261227` at a993e1d (351 entries, 292 of them craft, 41
worked examples). Method: one reader gave each entry one control, the main one its "do" needs. Limits: nobody else has checked
the sorting (DJAI-549 asks for that), an entry that needs several controls is counted once, sizes are estimates.

## The instrument: decks, mixer, effects, turntable with crossfader (DJAI-554)

Asked again without "you cannot touch decks", twice, he asked for the same booth written as curves, not a simulated controller:

| Part | What it is for him |
|---|---|
| **Decks** | one lane per song on the beat grid: cue, start, end, loop, tempo, key |
| **Mixer** | a channel strip per song: level fader, low, mid, high, high- and low-pass, stem levels |
| **Effects** | echo, reverb, reverse swell, riser, roll |
| **Turntable with crossfader** | a virtual record and fader as two curves: where the record is, how open the fader is |

### Turntable and crossfader against `scratch.py`

**He cannot write his own strokes today.** `scratch.curves` takes only pattern names (`TECHNIQUES`, repeated as `Part`). The chain
under it (`scratch.render_curves`) takes **any** two curves, so the missing piece is the way in, not the sound.

| His control | Verdict |
|---|---|
| Source, cue at the onset | engine only: `choose_sample` picks the word and the cue itself |
| Grid: BPM, beat-1 offset, 1/64 and triplets | partly: BPM and 16ths scaled per pattern; no offset, no free positions |
| Record position curve | **in the chain, not in his hands**: `render_curves` |
| Stroke shape and holds | engine only: `Stroke.shape` (hand, motor, release, fall), fixed per pattern |
| Speed readout, warning near 3x | partly: refuses over 5x (`curves`); no warning, nothing shown to him |
| Fader open and close times, edge ramp | engine only: 2 ms ramp, one curve (`_fader`), times from the pattern |
| Record lead before the fader | engine only: fixed 51 ms (`LEAD_S`), not per stroke |
| Hand variation, seeded | missing (`curves` says so) |
| Speed to level and tone | **done by the chain** (velocity output, band-limiting above 1x); he need not set it |
| Release: motor or jog ramp | engine only: one fixed ramp, no choice of machine |
| Backing level or mute per beat | engine only: one fixed dip (`mix.effects.scratch_bar`) |
| Output level, true peak, mono, plot | partly: fixed level under the music; peak and plot not handed to him |

**His written bar, rendered and measured** (96 BPM; chirps, stab, tear, released word; made by hand as curves and sent through
`scratch.render_curves` on a synthetic noise "word"; nothing delivered; DJAI-438 has since been superseded, DJAI-555):

* Each of the five sounds starts 0.2 to 1.1 ms after the time he wrote. The two fader closes measured in the audio are silent
  2 ms after the written time (the ramp). 12 of 14 written open and close times sit within 1.3 ms in the fader curve; the other
  two have no edge because two openings touch.
* Bar length exact (2.5000 s); fastest hand 2.6x.
* **What he did not write and I had to add:** the lead for chirps and tear (without it the attack is played at standstill and
  comes 12 to 15 ms late), and two silent moves to cue the record back between figures. The booth must do both and tell him.
* Stroke ends were not measured in the audio; the position curve is what the chain read. Not heard; a synthetic sound, not a voice.
* `scratch` tests: 231 passed.

**Size to open it to him:** see the plan below (DJAI-555).

## Turntable: pass mark and plan (DJAI-555, written before any code; waits for the coordinator's go)

Scratching is open to him if he can do it, shown like every tool (DJAI-549); it does not wait for the owner's ear (DJAI-536).

### Pass mark

**What he writes.** Test scores, each fixed before its run: the two bars already in `AGENT-TOOLS-ASKED-20261227.md`, one score per
stroke shape, and three he writes **after** the code exists, unseen by the builder.

**What it is played on.** Two probe records whose sound tells the position (a mark every 10 ms of source; a steady 1 kHz tone),
and words or hits from five approved songs, named by number beforehand. Each render twice: alone, and mixed into the finished
file; on the finished file the backing is taken out by subtracting the same file rendered without the scratch.

| # | Measured | Passes when |
|---|---|---|
| 1 | record position at every written point (mark probe) | within 2 ms of source |
| 2 | start of every note he wrote (finished file) | within 5 ms of his time |
| 3 | fader open and close | within 2 ms on the probe, 5 ms on the finished file; shut is at least 40 dB under open |
| 4 | pitch follows speed (tone probe) | 1 kHz x speed within 2 % wherever speed is steady and at least 0.5x; standstill at least 40 dB down |
| 5 | no click | `file_check.clicks` passes; no sample step at a turn or fader edge over 1.1x the largest inside the open sound |
| 6 | the finished file | true peak under -1 dBTP; every check that passed without the scratch still passes; ends before the next one |
| 7 | his added moves | every difference between what he wrote and what was played is listed in `differs`; none unlisted |
| 8 | hand variation | two identical written strokes render differently (timing 1 to 15 ms or length 1 to 8 %), note times stay within 5 ms, same seed gives the same file, variation 0 gives exactly what he wrote |
| 9 | refusals | over 5x, past the end, no clean word, over a singing voice: refused with the reason and the nearest playable score |

**Fails:** any row on any score or song outside its limit, or anything "not judged" or "not measured". A song with no clean word
counts as refused and is named, not passed. Somebody who did not build it reruns from his scores and the raw files.

**What cannot be measured:** whether it sounds like a hand or like a toy; whether the word and the figure suit the moment;
whether a phone speaker carries it. No number here says any of that, and the listening model is not proof of it.

### Plan for the way in (about 290 lines with tests, an estimate)

His score, in the booth's units (beats of the bar 1 to 5, decimals down to 1/64 and triplets):

    {"source": {"song": "leaving" | "next", "cue": n},          # n from the offered clean words and hits
     "record": [{"at_beat": 1.0, "ms": 0, "shape": "hand" | "motor" | "release" | "hold"}, ...],
     "fader":  [{"open": 1.0, "close": 1.125}, ...],
     "lead_ms": 50, "variation": {"seed": 1, "timing_ms": 8, "length_pct": 5}}

| Piece | Where | Lines |
|---|---|---:|
| `offered_cues(stem)`: the clean words and hits with their times, for him to pick | `scratch.py`, on `choose_sample` | 40 |
| `written_curves(score, bpm)`: record and fader curves, leads and silent re-cues added and listed, limits, refusals | `scratch.py`, reusing `_velocity`, `_fader`, `render_curves` | 110 |
| `receipt(audio, score, ...)`: rows 1 to 7 as `Check`s | new `scratch_receipt.py` | 70 |
| the mixer plays a written score over one bar | `mix.deck.Deck`, `mix.effects.scratch_bar` | 20 |
| tests: rows 1 to 9 on the probes, refusals, unchanged presets | `tests/test_lean_scratch_written.py` | 120 |

Preset patterns keep working unchanged. **Not in this step:** choosing where in a set a scratch goes, two-record juggling, a
jog-wheel model.

**To change elsewhere when it is shown** (not by this study): the pool marks 30 entries `Closed (DJAI-438)`;
`reason.rules` still refuses a scratch outside a battle set (DJAI-155); `dj_mind` offers it only when allowed; and the
regular-only rule for the first mixes (DJAI-521) is separate and still stands, so none goes into those unless the owner says.

## Who decides today (DJAI-552): where a calculator decides and the DJ may only object

| Step | Who decides | What he can do | Owner's or customer's limit, rightly in code |
|---|---|---|---|
| Set order | `setplan` | win inside its scores (`set_mind.allowed`), off by default | every song once, first or last fixed, energy direction, blend tempo |
| Passage for the intro | `groove_loop.score_window`, then `ladder` by file checks | ask for the next one (choosing from a list: built, not merged) | no voice, 8 bars, in phrase |
| Keep or rebuild | code keeps its own unless the ear prefers another (`decide.decide`) | refuse and name an action | a version failing more checks does not ship |
| Level | `standard_level`, the level check | a step only when a measurement calls for it (`decide.LEVEL`) | peak under -1 dBTP |
| Drum layer | `beat_layer.reinforce` and its genre pattern | ask for "add a beat" | kick audible |
| Transition type | `reason.rules.decide`, weighted rules | compare; a tie keeps the rulebook's | regular only (DJAI-521): his rule, not a calculator's |
| Hand-over bar, overlap length | `groove_deck.exit_bar`, `mix.plan` | nothing | second chorus (DJAI-054), one voice |
| Effects | `transition_fx.plan_effects`, a seeded picker | riser kind and level | riser and echo (DJAI-521) |
| Key | `mix.keyclash`, `chooser.pitched` | nothing | melody lowered, never removed |

**Booth design for set order (to be built when the set step opens).** He makes the order from the measured facts of all songs and
gives a reason per song and per pair. Code holds only the four limits above and answers with what breaks and where. The solver is a
second opinion he may look at, and the fallback when he gives none.

## His own list, priority 1, against the engine (DJAI-551)

His two runs (`docs/AGENT-TOOLS-ASKED-20261227.md`, on `claude/jolly-fermi-kcec0r`) merged: 11 controls and 9 senses he "cannot work
without". "Measured" means run by me on 27 December on test signals with a known answer, or a test file I ran (software proof,
synthetic audio). **None of it was measured on real songs or heard.**

| Control he asks for | Verdict | Where | How good, as far as I measured |
|---|---|---|---|
| Set order, jobs, timeline | PARTLY. He may only win against the solver within its scores; jobs are named; no 1 ms placement | `set_mind.think`, `set_mind.allowed` | `set_mind` 40, `setplan` 30 tests pass |
| Entry and exit points | NOT IN HIS HANDS. Whole bars and a pickup; no ms offset | `groove_loop.choose_entry`, `groove_deck.exit_bar`, `edge_words.leaving` | `groove_loop` 68, `groove_deck` 34 pass |
| Grid correction | NOT IN HIS HANDS; setting beat 1, metre, half/double or pinning a beat is MISSING as a control | `one_tempo.polish`, `drift_correction`, `grid_offset` | meter reads 5, 10, 20 ms shifts to 0.1 ms, but its zero sat 3.7 ms off on my kick; `grid_offset` leaves 5 ms alone; `grid` 28, `grid_view` 13, `one_tempo` 28 pass |
| Loop builder and assembly | NOT IN HIS HANDS (only "next passage") | `groove_loop.render_loop` | 8 bars at 123 BPM: 0 frames off, passes identical away from seams |
| Splice and crossfade shape | NOT IN HIS HANDS | `fades.splice_at`, `fades.crossfade_gains` | no step beyond the sources' own; equal power flat within 0.2 dB; `fades` 8 pass |
| Stem (part) levels | PARTLY. Only "clean voice"; no dB per part, no move over beats | `mix.render._stems_out`, `_bass_held` | separation quality not measured (no songs with known stems) |
| Volume curves, overlap length | NOT IN HIS HANDS; other lengths and cuts CLOSED for first mixes (DJAI-521) | `mix.overlap` fades; `daw.automation.Lane` (uncalled) | `daw` fader ramp exact (-6.00 dB half way) |
| Bass handover | NOT IN HIS HANDS. Fixed at 150 Hz over 8 bars | `mix.overlap._intro_fader`, `_outgoing_release` | the gradual-swap test passes; bar and length are not choosable |
| Tempo match and travel | NOT IN HIS HANDS; separate methods for drums and sustained parts are MISSING | `stretch.warp`, `stretch.rubberband`, `mix.plan.plan` | ±5 %: length 0.0 ms, pitch held; hits median 2 ms or less, worst 7.4 ms when slowing |
| Loudness and safe ceiling | PARTLY. Whole intro ±1.5 dB; no per-song gain or target | `standard_level.to_standard` | -14.0 LUFS exact on plain noise; with huge spikes stops at -18.3 and says why; peak under -1 |
| Nudge and polarity | MISSING as a control | `daw` places to the sample (uncalled) | `daw` 19 tests pass |

| Sense he asks for | Verdict | Where | How good |
|---|---|---|---|
| Beat, bar, tempo, metre, drift, sureness | PARTLY: he gets the tempo, not the beat map | `grid_view.measure`, `downbeat` | grid figures above; `downbeat` 14 pass. Recorded earlier, not rerun: bar starts 79 % right on 104 labelled recordings |
| Voice map with words | NOT IN HIS HANDS | `lyrics.transcribe`, `edge_words` | `lyrics_ref` 120 pass; accuracy of times not measured |
| Section and phrase map with sureness | PARTLY: the set step gets exit sureness | `song_map`, `structure.sections` | `song_map` 36 pass, analysis sections/downbeat 63 pass |
| Who plays in each bar, in dB | NOT IN HIS HANDS | `groove_loop.features` | exercised by `groove_loop` tests only |
| Ears on any passage | PARTLY: intro versions and join clips, no chosen stretch or single part | `decide.decide`, `dj_mind.join_clip` | weak: refused 5 of 10 rejected and 4 of 10 accepted files (`AI-EAR.md`); on my synthetic noise it named vocals and a drum roll that were not there |
| Energy 1 to 5 per section | PARTLY: one energy number per song, verse against chorus | `energy`, `set_mind.facts` | `energy` 16 pass; no 1 to 5 scale |
| Join check, beat by beat | NOT IN HIS HANDS | `ears.transition_judge.judge` | 31 tests pass |
| Loudness and peaks, decoded MP3 too | NOT IN HIS HANDS | `mix.render.encode_within_ceiling`, report | `mix_layout` 3 pass; not handed back to him |
| Fault finder | PARTLY: failed file checks count against a version, not placed for him | `file_check`, `ears` | not measured here |

**His way of working.** Refusing with a reason exists for the set order (`set_mind.allowed`) and a cut join names neighbours that
would blend (`dj_mind.cut_joins`, its own branch). Missing: repeating back the place understood, "here is what I really did"
in numbers, one render with run-up on request, versions at matched loudness, undo. These are the booth's receipts and belong first.

**What he forgot.** I found no important control missing over all his priorities. The nearest: reverb appears only inside his
reversed swell, while `effects.noise-sweep-not-stock` also wants a long reverb to shape a sweep.

Priorities 2 and 3 (found by code search only, **nothing measured**):

| He asks for | Verdict | Where |
|---|---|---|
| Straighten a drifting player | engine only | `one_tempo.drift_correction` |
| Moving filter, tone bands, mono bottom | engine only (mono is a check, not a control) | `mix.effects._filter_knob`, `daw` (uncalled), `file_check.check_mono` |
| Echo throw | engine only | `mix.effects.echo_out` |
| Drop-out and return, silence | engine only, fixed places | `intro_loop`, `groove_finish` |
| Fill or sound lifted from the song, single-hit edit | missing as a control | |
| Added drum layer with the song's swing | partly (`add_beat`); swing from the song not measured here | `beat_layer.reinforce` |
| Voice from one song over another | engine only, older product | `mashup.py` |
| Ducking | engine only, other products | `intro_render`, `generative/compose` |
| Reverse swell, riser, impact | engine only; he picks two riser kinds at a join | `transition_fx.render_effect` |
| Roll, gate | engine only | `mix.effects.loop_roll` |
| Brake, spinback, rewind, scratch figure | closed | |
| One-semitone shift | engine only | `chooser.pitched` |
| Final delivery | engine only | `standard_level`, `groove_export` |
| Senses: rhythm and swing, key and tuning, notes that clash | partly: computed, given to him in part | `setplan.estimate_key`, `mix.keyclash`, `stem_gates` |
| Seam, stem quality, mono and phone check | engine only, not handed to him | `mix.seams`, `stem_clean`, `file_check` |
| Who the song is, words and shared lines | partly | `genre`, `lyrics`, `reason.words` |
| Second listener | built as `reviewer.py`; how well it judges is not measured here | `reviewer.py` |
| Fair comparison at matched loudness, set overview | missing as his tools | |

**What this changes in the building order below:** his priority 1 puts the grid controls, loop and splice beside passage choice,
and leaves EQ and filter at priority 2. New order for intros: receipts, entry points and passage, loop and splice, part levels,
grid controls, then EQ, drum layer and effects.

## Checks on this study

* **Second reader** (a fresh agent, categories and text only): 28 entries, a seeded 10 % of those sorted by reading. It disagreed
  on **4 (14 %)**: two neighbouring controls (arrange/loop, stem/place), one "which transition" against "stem", one "judging"
  against "order". So single rows can be off by about one in seven; no disagreement moved an entry between "has a tool" and
  "needs none" except that last one.
* **The 7.4 ms after a 5 % stretch was my meter, not the stretch** (a fixed loudness threshold). Two better readings (envelope
  match; `grid_proof.attack_starts`) put synthetic kicks within 1.9 ms, a steady offset of about 1.5 ms one way or the other,
  and noise hats within 2.3 ms by envelope. On hats the attack-start reading still says up to 10.5 ms, because the stretch
  softens the rise. The pool's flam line (`groove.flam-window`) calls under about 10 ms one hit; not heard.
* **The grid meter's zero:** `grid_view` reads the same exact hits -1.7 ms on a 16-bar file and -3.6 ms on a 32-bar file;
  `grid_proof` reads them 0.0 ms (noise hat -2.0 on its low band). So it is `grid_view`'s bias, partly depending on file
  length (traced below); its per-hit readings stay at -1.5. Its pass limit is 12 ms.
* **Not done: any of this on real test songs or drum stems.**

## Stretch timing on real drum stems (measured by the coordinator, not by this study)

`stretch.warp`, `keep_pitch`, ±5 %, 32 s of each of 30 songs (29 with drums), `grid_proof` kick band, hits from `attack_starts`,
envelope match within ±50 ms at correlation over 0.9. Control: a known 7 ms shift read 6.94 median, 7.0 worst.

| | hits | median | 95 % within | 99 % within | over 10 ms | worst |
|---|---:|---:|---:|---:|---:|---:|
| 5 % faster | 1,299 | +2.3 ms | 4.6 | 8.1 | 0.31 % | 19.3 |
| 5 % slower | 1,302 | -2.4 ms | 4.7 | 9.2 | 0.77 % | 17.6 |

About 8 % of 1,415 hits did not match well enough: **not judged**. The offset keeps its sign within a song and flips with the
direction (about 2.3 ms; 1.7 to 4 by song). Weakest songs: 06, 09, 24, 49; largest single readings: 33, 16, 24.

**The two open points, traced by this study on synthetic material** (kick, dense toms, kick over a ringing 808):

* **The steady offset is the stretcher's, not our cut.** One `stretch.rubberband` call and the bar-by-bar `stretch.warp` give the
  same numbers (click onset, ms late: -3.5 at 10 % slower, -1.6 at 5 % slower, +1.5 at 5 % faster, +2.8 at 10 % faster), alike on
  every beat of the bar. It fits one fixed latency of about 31 ms that is not scaled with the audio: offset = 31 ms x (1 - 1/tempo).
  Real drums showed 2.3 ms at 5 %, so the constant depends on the material.
* **Readings over 10 ms: not reproduced, so still open.** No synthetic hit moved more than 4.6 ms (click onset). On the 808 the
  attack reading is already off by up to 4.1 ms on a perfectly timed reference and reached 8.5 ms after the stretch, so ringing
  bass makes the meter itself looser. Whether the real 19 ms readings are the stretch or the meter needs those hits looked at.
* No engine change.

## Why `grid_view`'s zero moves with file length

It reads the low, mid and high band apart and blends them, giving a band more weight the more tightly its hits repeat
(`grid_view._weight`). On the test kick low reads +1 ms, high -1 ms and **mid -8 to -11 ms** (a rise in the mids that is not where
the kick starts). Each window's readings are nearly the same on 16 and 32 bars, but later windows repeat more tightly (spread
0.05 to 0.3 ms against 1.5 in the first), so the mid band counts for more in the longer file: -1.7 becomes -3.6. It is a weighting
by steadiness rather than by rightness. Not changed; its 12 ms limit is wider than the effect.

## Pass mark for tool 2, stems per bar in an intro (written before building)

* **Songs:** eight approved test songs, named by number before the first build: at least two without their own drums, two sung in
  Arabic, one with a near-silent opening. Same eight for every rerun.
* **Moves, the same on each:** voice off bars 1 to 8; bass off bars 1 to 4; drums only bars 1 to 2; melody -6 dB bars 1 to 4;
  drums -3 dB to 0 dB linearly over bars 5 to 6.
* **Measured, before encoding:** (1) each change starts and ends within 5 ms of its bar line; (2) the part's gain per bar is
  within 0.5 dB of the ask, read by subtracting from the unchanged version; a muted part is at least 40 dB down; (3) bars not
  named differ by less than -80 dB.
* **Measured on the finished MP3:** (4) no new click; (5) every file check that passed on the unchanged version still passes;
  true peak under -1 dBTP; `grid_proof` still says GRID OK where it did; voice off: `intro_vocal` passes.
* **Fails:** any one bar of any one song outside a limit; any reading "not judged" or "not measured". Somebody who did not build
  it checks the raw numbers. Listening by the owner is a separate gate, not replaced by this.

## What he has today

* **Intros: no control is fully his.** He has 8 fixed actions (`decide.DOES`): next passage, "retime" (also just the next passage),
  clean voice, straight shape, add a beat, clearer kick, level up, level down. He cannot name a bar, a part, a band or a time.
* **Joins:** he picks among ready versions. With the owner's regular-only rule that is the riser's sound and level
  (`dj_mind.REGULAR_VERSIONS`, branch `claude/dj-mind-20261227`). The other controls of `mix.deck.Shape` are set by code.
* **Set:** the order is **not** his (DJAI-552). `setplan` orders; `set_mind` lets him win only among orders that keep the
  solver's own scores (`set_mind.allowed`), and it is off by default.

## In the engine, not in his hands

| Control | Where it is today |
|---|---|
| passage, entry bar | `groove_loop.choose_entry`, `groove_loop.score_window` |
| hand-over bar | `groove_deck.exit_bar` |
| each stem | `mix.render._stems_out`, `mix.render._bass_held`; the intro engine holds the stems (`groove_loop`) |
| drum layer, kick | `beat_layer.reinforce`, `beat_layer.clear_kick` |
| filter, EQ | `mix.effects._filter_knob`, `mix.keyclash.melody_dips`; `daw.devices.DJEQ3`, `Filter` (nobody calls) |
| riser, effects | `transition_fx.render_effect` |
| echo, loop | `mix.effects.echo_out`, `loop_roll`, `word_loop` |
| cut and crossfade | `fades.splice_at`, `fades.crossfade`, `edge_words.leaving` |
| bass handover | `mix.overlap._intro_fader`, `_outgoing_release` |
| tempo, key | `mix.plan.plan`, `chooser.pitched` |
| grid | `one_tempo.polish`, `one_tempo.drift_correction` |
| reverb, compressor, automation lanes | `daw/` only (nobody calls) |

## The `daw` package

* Imported by nothing outside itself (searched `src` and `tools`). It works: its 19 tests pass.
* They prove: clips land on the exact sample; the same result in any chunk size; the DJ EQ kills and is flat at unity; the echo
  follows the tempo; the limiter holds its ceiling. Measured here on 20 s of noise: a plain clip and the flat linear-phase EQ give
  back the input sample for sample; a killed low band drops 44 dB at 30 to 80 Hz and leaves 1 to 10 kHz alone.
* **Not shown: that it sounds as good as today's mixer.** It has never rendered one of our intros or joins and nobody has heard it.
  It has none of the mixer's safety work (voice guard, pickup gate, riser levelling, key dip, level ride), its `engineer.bass_swap`
  is the old bars 5-6 curve (DJAI-055), and its limiter default is -3 dBTP where groove files use -1.
* Use it for its knobs (automation, EQ, filter, delay, reverb) under our own checks. Do not replace the mixer with it.

## One booth

One request format for intro, join and set: a list of **moves**, each `{control, song or part, from bar.beat, to bar.beat, value,
curve}`. Code snaps it to the grid, refuses what breaks a limit (and says why), renders, measures, and answers with numbers.

| Control | He may ask | Limit held in code | Proof it did it |
|---|---|---|---|
| source | song part by section or bar range | whole bars, inside the song, no voice where none belongs | rendered bars match the source bars |
| arrange | voice, bass, drums, melody on or off per bar | one voice; bar 1 has a beat | each stem's level per bar |
| level | a stem or the whole, -12 to +3 dB | true peak -1 dBTP; the accepted intro level window | dB per bar against the request |
| low, mid, high | cut to kill, boost to +3 dB, moving or still | never two full basses | dB per band per bar |
| filter | high or low pass, from and to, over bars | fully open again on the named beat | cutoff read back from band levels |
| cue, cut | start, end, cut point by beat | not inside a word; declicked | ms from the grid line; click measure |
| loop | 1/4 to 4 bars, how many times | whole musical unit, no voice inside | repeats identical, seam click-free |
| echo, reverb | time in beats, amount, on which part | tail ends before the next voice | tail level at the next entry |
| riser, effect | kind from our library, level within 6 dB | ends on the one; never over the voice | rise per bar; ends within 1 beat |
| drum layer | kick, clap, hat pattern from our library | follows the song's swing | hits against the grid, kick audible on a small speaker |
| tempo, key | within 6 %, half or double, 1 semitone | drums checked after stretch | measured BPM and key after |

Never exposed: what the owner closed (the pool's `Closed` marks, scratching among them until it is shown, DJAI-555), and the other transition types while his
regular-only rule stands (DJAI-521). Knowledge without a control stays readable and is shown as "no tool".

**His senses.** Before a move: tempo, grid confidence, key, sections with how sure, voice spans, each stem's level per bar, bass and
drum presence. After it: the receipt above, `file_check` and `grid_view` on the finished file, loudness and true peak, and the ear
as a comparison of two versions in both orders. The ear is not proven as a judge of one file (`docs/research/AI-EAR.md`); what
was not measured is returned as "not measured", never as passed (DJAI-549).

## Building order (intros only, DJAI-548), one closed step at a time

Sizes are rough line counts including tests. Each step: pass mark written first, checked by someone who did not build it.

| Step | What | Reuses | New, about | Craft entries and examples it gives him |
|---|---|---|---:|---|
| 1 | receipts: measure any move on the rendered file | `file_check`, `grid_view`, `gainride` | 300 | none; every later step needs it |
| 2 | name the passage and the entry bar | `groove_loop` ranked candidates | 150 | 17 |
| 3 | stems and level per bar (arrange) | stems, `groove_loop.render_like` | 300 | 13 arrange + 2 stem |
| 4 | low, mid, high, filter | `daw` `DJEQ3`, `Filter`, `Lane` | 250 | 15 |
| 5 | choose the drum layer | `beat_layer` | 200 | 14 |
| 6 | riser, echo, cut point | `transition_fx`, `mix.effects`, `fades` | 300 | 9 + 7 + 3 |
| 7 | grid: nudge a hit, take the song's swing | `one_tempo` | 400 | 14; last, because today's grid is measured and must not break |

Then, only on the owner's word: the same booth for joins (hand-over point, length, bass, EQ, echo, loop). Missing everywhere:
other metres (6/8, 9/8) and new material (voice over another song, replayed notes); I would not build either now.

## Intros: 115 craft entries + 8 worked examples

in his hands 0 · in part 46 · engine only 56 · missing 2 · closed 0 · no tool 19

| Tool | Entries it serves | Today |
|---|---:|---|
| choose the passage | 17 | in part |
| low/mid/high, filter | 15 | engine only |
| beat grid, swing, nudge | 14 | engine only |
| add or change drums | 14 | in part |
| arrange bar by bar | 13 | in part |
| riser and effects | 9 | engine only |
| where and how to cut | 7 | engine only |
| echo and reverb | 3 | engine only |
| loop and roll | 3 | engine only |
| where it starts, ends, how long | 3 | engine only |
| each stem up/down | 2 | in part |
| new material (voice over, replay) | 1 | missing |
| key and pitch | 1 | engine only |
| master and encode | 1 | engine only |
| other metres (6/8, 9/8) | 1 | missing |

## Joins (mix and effects entries): 207 craft entries + 11 worked examples

in his hands 0 · in part 10 · engine only 121 · missing 7 · closed 34 · no tool 46

| Tool | Entries it serves | Today |
|---|---:|---|
| low/mid/high, filter | 15 | engine only |
| where it starts, ends, how long | 14 | engine only |
| beat grid, swing, nudge | 12 | engine only |
| arrange bar by bar | 11 | engine only |
| riser and effects | 10 | in part |
| add or change drums | 10 | engine only |
| each stem up/down | 10 | engine only |
| where and how to cut | 9 | engine only |
| choose the passage | 8 | engine only |
| echo and reverb | 7 | engine only |
| loop and roll | 7 | engine only |
| key and pitch | 6 | engine only |
| tempo | 6 | engine only |
| other metres (6/8, 9/8) | 4 | missing |
| bass handover | 3 | engine only |
| new material (voice over, replay) | 3 | missing |
| overall level | 2 | engine only |
| master and encode | 1 | engine only |

## Whole set: 67 craft entries + 22 worked examples

in his hands 0 · in part 59 · engine only 5 · missing 4 · closed 6 · no tool 15

| Tool | Entries it serves | Today |
|---|---:|---|
| song order | 59 | in part |
| new material (voice over, replay) | 3 | missing |
| tempo | 2 | engine only |
| key and pitch | 1 | engine only |
| other metres (6/8, 9/8) | 1 | missing |
| where it starts, ends, how long | 1 | engine only |
| each stem up/down | 1 | engine only |

## Every entry's tool

One control per entry: the main one its "do" needs. `closed` and `live` come from the pool's own marks.

- **song order** (59): floors.turkish-blocks, floors.latin-in-blocks, floors.egyptian-party, genres.moombahton-tempo, genres.house-to-amapiano, harmony.compatible-moves, harmony.key-lift, sets.extremes-first, sets.tempo-islands, sets.next-verse-holds-the-floor, sets.hold-something-back, sets.opening-song, sets.known-songs-hold-the-weak-places, sets.same-singer-apart, sets.styles-in-short-runs, sets.arabic-dances-stay-together, sets.three-three-two-bridge, sets.languages-take-turns, sets.odd-metre-corner, sets.shared-word, sets.hear-the-joins-in-a-row, sets.choice-before-technique, sets.look-three-ahead, sets.waves-in-a-long-set, sets.one-level-at-a-time, sets.hide-the-tempo-journey, sets.one-surprise-on-safe-ground, sets.story-in-three-parts, sets.key-is-not-the-order, sets.mixed-list-order-first, sets.bridge-by-energy-and-element, sets.anchor-tempos, sets.odd-one-out, sets.all-alike, sets.near-twins, sets.sure-and-new, showcase.sections-with-energy, showcase.idea-before-skill, showcase.one-world, transitions.set-arc, transitions.small-steps-by-song, set.calm-after-peak, set.same-singer, set.two-tempo-groups, set.peaks-in-a-row, set.goes-nowhere, set.few-songs, set.clash-against-climb, set.beatless-start, set.weak-end, set.several-dances, set.everything-mixed, set.one-fits-nowhere, set.all-the-same-pace, set.a-correct-order-without-a-moment, showcase.fifteen-minutes-flat-out, showcase.hard-or-safe, showcase.three-genres, showcase.peak-too-early
- **closed by the owner** (40): effects.brake-and-tape-stop, effects.spinback, scratching.leave-it-out, scratching.plain-over-clever, scratching.baby-rub, scratching.chirp, scratching.transform, scratching.flare, scratching.crab, scratching.tear, scratching.stab, scratching.forward-drop, scratching.drag-scribble, scratching.record-before-fader, scratching.hide-turns, scratching.velocity-is-the-sound, scratching.vary-the-strokes, scratching.follow-the-beat-and-voice, scratching.phrase-lengths, scratching.leave-gaps, scratching.sample-choice, scratching.hit-or-word, scratching.word-cue-points, scratching.into-the-transition, scratching.fader-curve, scratching.cue-drumming, scratching.jog-or-vinyl, showcase.wordplay-kinds, showcase.tone-play-how, showcase.juggle-loop, showcase.juggle-strobe, showcase.juggle-breakdown, showcase.juggle-as-music, showcase.scratch-solo-shape, showcase.quick-mix, showcase.live-remix, transitions.double-drop, transitions.tone-play, transitions.acapella-bridge, showcase.which-juggle
- **judging (listening, thinking)** (35): effects.one-gesture-or-none, harmony.drums-have-no-key, harmony.label-is-a-shortlist, harmony.clash-by-ear, harmony.vocals-and-rap, harmony.maqam-no-wheel, levels.step-below-notice, listening.straight-through-first, listening.faults-then-taste, listening.headphone-glitch-pass, listening.mono-fold, listening.small-speaker, listening.level-match-before-compare, listening.switch-fast-for-small-differences, listening.test-the-hardest-place, listening.same-passage-against-reference, listening.reference-gap-is-not-a-fault, listening.compare-with-the-untouched, listening.in-a-transition, listening.bounce-then-list, listening.when-to-stop, listening.maker-is-not-the-judge, listening.the-usual-faults, listening.clean-is-not-enough, showcase.simple-enough-to-follow, showcase.cut-and-polish, showcase.clean-under-pressure, showcase.own-voice, showcase.clean-against-winning, songs.section-names-are-guesses, transitions.doing-nothing, vocals.judge-stems-in-the-mix, vocals.shouts-and-ad-libs, intro.only-dull, mix.quiet-arrival
- **which transition** (19): floors.salsa-is-cut-not-blended, genres.disco-song-form, groove.no-drums-do-not-beatmatch, showcase.no-trick-twice, transitions.vary-the-shape, transitions.cut-on-the-one, transitions.end-to-end, transitions.slam-needs-setup, transitions.drop-swap, transitions.big-gap-breath, transitions.wordplay, transitions.drop-on-the-four, mix.plain-pair, mix.wide-gap-with-a-line, mix.wide-gap-no-line, mix.nobody-sings, mix.other-metre, mix.grid-unsure, showcase.shared-word
- **choose the passage** (18): genres.pop-voice-at-the-start, genres.mawwal-opening, genres.khaleeji-three-three-two, genres.mahraganat-own-noise, genres.dabke-opening, genres.reggaeton-intro-states-the-hook, intros.same-sound-world, intros.drum-break-is-not-a-hole, phrasing.donor-without-voice, phrasing.search-the-whole-song, phrasing.opening-is-not-mixable, phrasing.a-cappella-opening, vocals.free-voice-has-no-grid, intro.phrase-cut, intro.short-opening-doubled, intro.other-world, intro.too-empty-with-drums, mix.dirty-loop
- **low/mid/high, filter** (16): effects.filter-sweep-and-return, effects.filter-resonance, groove.layer-only-what-is-missing, groove.kick-bass-one-owns-the-bottom, groove.bass-on-small-speakers, levels.tone-step, levels.masking-pick-a-leader, levels.mud-low-mids, levels.harsh-upper-mids, levels.boxy-or-honky, levels.mono-the-bottom, levels.phone-hears-the-mids, levels.old-next-to-modern-tone, transitions.filter-move, vocals.make-room-under-the-voice, intro.too-full
- **beat grid, swing, nudge** (16): genres.half-time-count, genres.arabic-tempo-drift, genres.iraqi-choubi-rattle, genres.live-drummer-drift, groove.flam-window, groove.drift-adds-up, groove.keep-the-players-timing, groove.one-stray-hit-is-heard, groove.soft-attack-has-a-wide-beat, groove.warp-only-what-drifts, groove.acapella-takes-the-songs-grid, groove.saidi-and-the-false-one, phrasing.one-stays-with-the-groove, phrasing.first-sound-is-not-bar-one, phrasing.irregular-bars-are-local, vocals.early-is-normal
- **arrange bar by bar** (15): genres.amapiano-timekeeper, groove.kick-out-before-the-drop, groove.build-then-bass-returns, phrasing.keep-the-songs-odd-bar, phrasing.one-change-on-the-repeat, phrasing.do-not-over-vary, phrasing.surprises-are-rare, phrasing.intro-order, phrasing.mark-the-phrase-line, phrasing.fill-from-the-song, phrasing.gap-before-the-entry, phrasing.length-by-tempo-and-style, showcase.silence-is-a-tool, vocals.thin-before-the-voice, vocals.fill-into-the-voice
- **add or change drums** (14): genres.trap-added-drums, genres.arabic-rhythm-family, genres.afrobeats-groove, genres.dembow-added-drums, genres.eighties-gated-snare, genres.punjabi-chaal, groove.added-beat-takes-the-swing, groove.borrow-the-songs-groove, groove.layer-attacks-and-polarity, groove.layer-level-and-genre, groove.fill-marks-the-section, groove.maqsum-family-is-not-four-kicks, groove.ayyub-and-gulf-groupings, intro.no-drums-no-kick
- **where it starts, ends, how long** (14): genres.hiphop-rnb-short-overlap, genres.drop-on-the-one, genres.house-techno-long-blend, genres.edm-payoff, harmony.short-hides-clash, harmony.relative-mode, transitions.long-blend-room, transitions.place-before-technique, transitions.phrases-measured, transitions.no-single-right-place, vocals.stretched-line-moves-the-cut, vocals.let-the-line-finish, vocals.singing-up-to-the-seam-is-normal, mix.still-singing
- **each stem up/down** (11): genres.afro-house-percussion, groove.swung-over-straight, harmony.bass-swap-does-not-cure, harmony.bass-note-against-chord, harmony.low-register-roughness, harmony.maqam-join, transitions.gulf-arabic-bridge, vocals.thin-or-watery-stem, vocals.one-lead-at-a-time, intro.voice-left-over, mix.keys-rub
- **riser and effects** (10): effects.riser-must-pay-off, effects.pumped-riser-and-pads, effects.noise-sweep-not-stock, effects.reverse-into-the-one, effects.impact-on-the-one, effects.gate-the-sustained, effects.match-the-era, effects.survive-the-phone, genres.seventies-drum-sound, vocals.reverse-reverb-lead-in
- **needs a live crowd** (10): genres.dancehall-rewind, sets.read-the-floor, sets.warm-up, sets.when-to-peak, sets.whole-night, showcase.judged-3style, showcase.judged-dmc, showcase.judged-ida, showcase.presence, transitions.wedding-moments
- **where and how to cut** (9): phrasing.carry-the-whole-pickup, phrasing.cut-before-the-hit, phrasing.join-under-held-sound, vocals.pickup-and-breath-stay, vocals.indian-late-start, vocals.lead-phrase-lands-on-one, vocals.cut-in-the-gaps, vocals.cut-in-a-held-note, vocals.join-under-a-hit
- **echo and reverb** (7): effects.echo-time-by-tempo, effects.echo-out-on-a-phrase-end, effects.keep-tails-darker-and-out-of-the-way, transitions.echo-out, vocals.throw-the-line-end, vocals.keep-repeats-behind, vocals.tail-before-next-voice
- **loop and roll** (7): effects.roll-short-then-release, harmony.wheel-match-can-still-clash, harmony.align-chord-cycle, phrasing.no-one-off-inside-the-loop, phrasing.loop-a-whole-musical-unit, scratching.jump-keeps-the-count, transitions.loop-to-make-room
- **master and encode** (7): levels.width-must-survive-mono, levels.streaming-targets-differ, levels.limit-only-what-is-needed, levels.limiter-timing, levels.measure-after-encoding, levels.mp3-damage, levels.old-keeps-its-dynamics
- **key and pitch** (6): genres.arabic-pitch, harmony.shift-small, harmony.shift-limit, harmony.stretch-moves-key, harmony.fine-tuning, harmony.maqam-pitch-processing
- **tempo** (6): groove.slowing-is-harder, groove.stretch-by-material, groove.usual-tempo-move, transitions.half-double-time, transitions.tempo-step, mix.half-time
- **new material (voice over, replay)** (5): phrasing.outro-mirrors-the-intro, showcase.three-genres-with-a-reason, vocals.voice-over-instrumental-fit, showcase.melody-from-notes, showcase.mashup-reveal
- **other metres (6/8, 9/8)** (4): floors.turkish-nine, genres.maghreb-six-eight, groove.adani-count-by-ear, groove.six-eight-and-waltz-do-not-blend
- **bass handover** (3): groove.no-hole-in-the-bottom, transitions.bass-swap-eight, transitions.leave-low-end-first
- **overall level** (2): levels.dj-headroom, transitions.keep-the-level
