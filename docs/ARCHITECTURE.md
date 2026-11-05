# Architecture map

One page for someone new. Everything is in `src/djai/lean/`. Checked against the code on 5 Nov 2026; if a
line here is wrong, fix the line. How each stage works and where it is weak: [LEAN-PIPELINE.md](LEAN-PIPELINE.md).
The audit that drives the tidy-up and its open items: [CODE-AUDIT.md](CODE-AUDIT.md).

## Layers

| Layer | Modules | What it does |
| --- | --- | --- |
| Audio basics | `audio_io`, `stretch`, `limiter`, `loudness`, `levels`, `manifest` | decode and encode, time-stretch, peak ceiling, per-song levels, the record of what made a mix |
| Understanding a song | `analyze`, `grid`, `downbeat`, `lyrics`, `lyrics_ref`, `sections`, `upgrade`, `energy`, `phrases`, `waveform`, `structure/`, `music/`, `reason/` | tempo grid and bars, words, choruses, structure, key and chords, energy, and the facts the rules decide on |
| Building sound | `sounds`, `fx`, `fills`, `transition_fx`, `bridge`, `scratch`, `intro`, `intro_audio`, `stems_local` | one-shot library, effects, fills, generated bridges, scratches, instrumental intros, local stems |
| One song's edit | `djedit` | rebuilds a song from blocks cut on its downbeats (intro, chorus copy, verse 1 to mix-out) |
| Several songs | `setplan` (order), `chooser` + `reason/rules` (which transition per join), `mix/` (plan and render) | `mix.plan` puts every deck bar on a global bar and tempo; `mix.render` warps, mixes and masters on one disk-backed buffer |
| The one path | `cli.build_deck`, `cli.render_songs`, `revise_loop` | what the command line and the web app both call |
| Critics | `ears/` | read what `mix.render` wrote and judge it; a critic never changes the mix |
| Web | `web/` | uploads, orders, job queue, delivery, retention |

## Data flow

```
upload / file paths
  -> stems (web/stems or stems_local)          work/tracks/NN/stems
  -> analyze, upgrade, structure, music        work/tracks/NN/analysis.json, structure.json ...
  -> setplan.song_profile, plan_order          key, energy, order of songs
  -> cli.build_deck  (djedit, intro, levels)   one Deck per song
  -> chooser.plan_transitions                  a Shape (technique, overlap ...) per join
  -> mix.plan -> mix.render                    out/mix.wav, mix.mp3, mix_report.json, deck_*.npy
  -> ears.critique                             out/critique.json, critique.md
  -> web only: hold or deliver, mail, retention
```

`mix_report.json` is the contract between the engine and the critics. It carries a `manifest` (code version,
library versions, settings), so a mix can be traced to what made it.

## The web app (`web/`)

- `app.create_app` wires the pieces; the routes are in `routes/` (`public`, `orders`, `mixes`, `admin`), sharing one
  `AppContext` (`context.py`). `guards.py` is the upload gate and the access-log redaction; `statements.py` holds the
  words a customer accepts.
- `jobs.JobManager` owns job state (`job.json`), the queue and the worker thread. `pipeline.JobRun` is one pass through
  the stages (`check_uploads`, `separate_stems`, `analyse`, `plan`, `render`, then the quality check); the manager saves
  and logs for it. `engine.LeanEngine` is the adapter to `djai.lean`; `fullsongs` is the other web module that calls the engine directly.
- `planning` orders the set for the request, `quality` and `views` turn the critic's report into what the customer sees,
  `settings` reads every `DJAI_*` variable, `util` holds the small shared helpers.
- On disk, one folder per job: `job.json`, `uploads/`, `songs/`, `work/tracks/NN/`, `out/`. Retention deletes the audio
  early (`retention.py`); the mix stays for its link.

## Where to look, by symptom

| Symptom | Start here |
| --- | --- |
| A join sounds wrong (level, clash, drift) | `out/critique.md` names the critic and the time; its code is in `ears/<critic>.py`; `ears/revise.REVISE_MAP` says which knob it maps to |
| Wrong technique chosen for a join | `chooser.plan_transitions`, `reason/rules.decide` (it records why) |
| Tempo or bar count off | `grid`, `downbeat`, then `mix/tempo.py` |
| A cut lands off the phrase or clips a word | `djedit`, `structure/`, `mix/seams.py` |
| Song order odd | `setplan.plan_order`, `web/planning.plan_set` |
| Volume jumps or clipping | `levels`, `mix/report.py`, `limiter`, `loudness` |
| Mix differs from yesterday with the same input | `tests/test_lean_golden.py` shows which bars and bands moved; compare `manifest` in `mix_report.json` |
| Job stuck, failed or held | `GET /api/admin/jobs/{id}` (log, stages), `error.txt` in the job folder for the traceback of a whole-job failure, `pipeline.py` for the stage |
| Customer sees the wrong text or state | `web/views.py`, `web/quality.py` |
| Order refused or a limit hit | `web/routes/orders.py` (checks run in the order a customer meets them), `web/settings.py` |
| Audio kept too long or deleted too early | `web/retention.py` |

## Rules that keep it findable

- `tests/test_lean_golden.py` holds the sound steady; a refactor must leave it untouched.
- Moved code is moved, not rewritten; one concern per pull request.
- Known layering breaks (the critics reaching into the engine in `ears/bridgecheck`, `fxcheck`, `loudness`,
  `phrasestart`, `stream`; `genre.py` reaching the legacy tagger in `src/djai/`) are listed in `docs/PROGRESS.md` as next steps.
