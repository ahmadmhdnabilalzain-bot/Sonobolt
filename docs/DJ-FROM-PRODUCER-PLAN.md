# What the DJ can take from the producer: a plan (1 January 2027, DJAI-716)

Plan only. Nothing here is built, run or listened to. It comes from reading `claude/grid-slides-20270101` (the DJ) and
`claude/producer-join-20270101` with its builders' branches (the producer). The plug-in points named for the first three
were checked in the code; the rest comes from two read-through surveys. Neither side's sound has been judged by ear, so
every "gain" below is what should improve, not what has.

## Rules

- No engine change until LIWA 1's 99 songs are delivered.
- Every tool comes in behind a switch that is off. `123` keeps `867a439f6eac…` and `69` keeps `3f30cf755cda…`.
- One code for both: the booth imports the producer's module. Nothing is copied.

## Before any of it

1. **The first joined build of the producer is on `main`** (pull request 524, 1 January 2027); the second and third are
   still to come. No `lean/` code outside `producer/` imports it yet. (When this page was surveyed, on the branch
   `grid-slides`, it was not there at all.)
2. **Bringing it in is not only new files.** The joined builds also change `groove_finish.py` (level ways, `intro_expect`),
   `booth/dj.py` and `knowledge/`. The intro engine imports nothing from `booth/`, but these merges touch it: gate 123 and
   69 right after each.
3. **Several useful pieces are on builders' branches only:** `render_loud.py` and `render_versions.py`
   (`producer-render`), `voice_loops.py` and `voice_plan.py` (`producer-voice`), `kick_choice.py` (`producer-hits`),
   `bass_line.py` (`producer-bass`), `groove_maker.py` and `rhythm_choice.py` (drum and style branches).

## The first three: most gain for least risk

| # | What | Why first | Size |
|---|---|---|---|
| 1 | Loudness by section, **as a report**, with the booth's own carry test run on every mix | Changes no audio | S |
| 2 | The producer's risers and impact as named booth effects, tuned to the song | Sounds only where a score names them | S |
| 3 | The singer's cut points, snapping and cleaning for the booth's vocal shots and loops | Same song class, plain arrays | M |

### 1. Section loudness report
- **Today:** each deck's loud passages go to -13 LUFS (`booth/song.py trim_db`); limiter at -1 dBTP (`booth/engine.py`);
  bar-to-bar and join checks (`booth/check.py check_level_jump`, `check_song_level`). No LUFS reading of the mix or of a
  section. `booth/carry.py problems` (level or low end going thin at a change) runs in `joins.work` and `review`, not in
  `booth/run.py`.
- **Plug in:** after the render in `booth/run.py`: `render_loud.measure(x, rate, bpm, sections)` and `carry.problems`, as
  report lines, not refusals.
- **Change:** the booth passes its mix sections as the list `measure` takes; bring `render_loud.py` from
  `producer-render`.
- **Gain:** a drop that arrives no louder than its build, or a join that sags, is named with a number.
- **Proof:** a made mix with a planted 3 dB sag is named; a flat one is not; the audio is byte for byte the same.

### 2. Risers, snare roll, impact
- **Today:** synth transition sounds through a score's `effects[]` (`booth/engine.py _effect` → `fx.render_fx`), and
  `booth/fx_macro.py` build. `_effect` passes no `root_hz`, so the tonal riser is not tuned. No stand-alone impact.
- **Plug in:** new effect names in `booth/score.py` and `_effect` that call `producer/risers.make(kind, seconds, bpm,
  rate, key)`; `risers.peak_at` places the peak on the bar line.
- **Change:** the booth passes the incoming song's key. `DeckSong.key_at` gives a Camelot code (`8A`), `risers.make` wants
  a note name (`A minor`) and refuses a code: turn it first (the root and mode
  whose `setplan.camelot_code` is that code; no function for this way round exists yet). Key
  unknown, or a song that is in neither major nor minor (`DeckSong.mode`): only the kinds without a pitch, never the
  default A. Do not re-point the existing effect names: old scores must render
  as before.
- **Gain:** a tuned riser and a hit on the drop.
- **Proof:** measured: riser pitch is a note of the key, peak within a few ms of the line, `check.check_mix` passes, an
  old score renders byte for byte. Then ears: `booth/beside.compare`, which can only reject.

### 3. The singer's clean cuts
- **Today:** solo the voice with controls, loop it, `shots` and scratches (`booth/turntable.py`); word edges from
  `wordtimes.measured`; `booth/censor.guard` only mutes; no clean-up of the voice at play time.
- **Plug in:** `producer/voice.cut_points`, `snap`, `clean`, `throw` where the booth places a vocal shot or loop
  (`booth/engine.py`, `booth/workshop.py`); `throw` also as what follows a
  censored word. The marked word stays muted: `throw` keeps and repeats what it is given, so it gets only the clean words
  before the mark (`DeckSong.muted`), never the marked span.
- **Change:** `voice.take` needs the `rubberband` program; `voice.py` on `producer-voice` is newer than the joined one:
  join that first.
- **Gain:** cuts at pauses and without bleed between words; a censored word that keeps the line alive.
- **Proof:** on 10 songs, every snapped cut lands in a pause (level at the cut), none inside a word by `wordtimes`;
  without the switch, renders unchanged. Then ears.

## The rest

| Tool | DJ today | Plug in and change | Gain | Proof | Size and risk |
|---|---|---|---|---|---|
| Song reading: `material.py` (sections with dB, hook, phrases, loops) | `booth/sections.py`, `sheet.measure`, `sounds.cues`, `pairs.points`. A hook is only what is labelled chorus; no energy by section | Add its hook and section dB to the booth's facts and cues. It writes `producer.json` into the song folder | Better mix-in and mix-out choice | Against his marked hooks and entries on songs he knows | M. Risk: a wrong hook misleads the DJ's writing |
| Drum kits, rhythms, groove maker, rhythm chosen for a song | `booth/drummachine.py` (8 styles, one repeated bar), `soundbox` hits. No bridge between styles | `rhythms.tracks` / `groove_maker.groove` → a bridge the booth can order like `workshop.make`; `rhythm_choice.read_beat` reads both songs | Bridges two tempos or styles, with fills | Timing on the grid, no two low drums at once (`check.check_flam`, `check_two_basses`); then ears | L. Risk: new material in a mix; kits need `packs.py fetch` (pinned public files; CC BY credit) |
| Kick and bass fit: `drum_maker.align`, `kick_choice.line_up`, `render_mix.duck_curve` | Manual low/high-pass swap, `duck` under a kick or voice, `check_two_basses`, `check_flam`, `kicks.pairs` | `line_up` to nudge two kicks in a blend; `duck_curve` on the outgoing bass | Fewer flams, cleaner low end | Kick offset and low-end level before and after | M. Risk: booth songs carry beat and bass as one file in places (`score.py`), so the bass cannot be ducked alone there |
| Versions: `render_versions.py` | No edit maker; a score can loop and cut | Only works from a producer score, not from a finished recording | Little for the DJ | — | Not now |
| Blind comparison: `hearing.py` | `booth/beside.compare` already asks in both orders, loudness matched | None | None | — | Not needed |
| Build-ups: `buildups.py` | Score effects and `fx_macro.build` | Example scores for made songs: worth reading as knowledge, not importing | Small | — | S as knowledge only |
| `render_parts.drummer` (the song's swing) | `beat_layer` reads swing but the booth does not play with it | Feed it to the drum machine so a bridge swings like the song | Bridge sits in the groove | Hit offsets against the song's | S once a bridge exists |

## What the DJ does not need

- The producer's score, renderer and `checks.check` (they need its `Rendered` and `Material`).
- `mix.py` (a reader of its manual), its master stage for the DJ's mixes, its synth and sampled instruments.
- `hearing.py`: the DJ has both-order comparison already, and the producer's own notes give it as weak (3 of 8 planted
  faults named).

## What the producer should take from the DJ, not build again

| Need | DJ's code |
|---|---|
| Beat grid and tempo | `one_tempo.remake`, `bar_mend.remake_mended`, `booth/deck.py` |
| Time-stretch and key lock | `lean/stretch.py` (the booth's `engine.py` uses it) |
| Effects | `daw/devices.py`, `booth/fx_registry.register`, `fx.py` |
| Checks on audio | `booth/check.check_mix` (audio and a plan), `limiter.py`, `standard_level.to_standard` |
| Listening | `booth/beside.compare` (can only reject) |
| A song folder from made audio | `booth/bank.write_folder` |
| Censor, word times, tuning | `booth/censor.py`, `wordtimes.py`, `booth/tuning.py` |

## Three points where the first list differs from the code

1. `material.py` reads **no emotional peak and no dips**. The producer's own pages list both as still to build.
2. "Kick and bass made to fit" (`kick_choice.py`) is not joined.
3. Loudness by section and ordered versions are on `producer-render` only.

## Sizes

S: one module or effect name plus tests. M: an adapter, a booth surface and tests. L: several modules and a new booth
feature. Method: judged from reading the code; no prototype was made, so each can be off by one step.
