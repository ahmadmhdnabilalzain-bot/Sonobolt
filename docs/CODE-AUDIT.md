# DJAI code audit and clean-up plan

Date: 5 November 2026. Requested under DJAI-122: "extremely organized ... I don't want a messy code
that whenever you want to add a feature later on we are in a mess. I want you to easily find bugs."

Audited commit: `06622fc` on `main`. PR #157 (`ears/reference.py`, 613 lines, plus a profile JSON and a
small `ears/report.py` change, a 32nd test file, a `pyproject.toml` package-data line and a PROGRESS note) merged while this
audit ran. It does not touch `mix.py` and changes no
conclusion here, but it is not in the numbers below.

Nothing in the source was changed. All tools ran from a scratch environment outside the repo: ruff 0.17.3,
pyright 1.1.414 (basic mode), vulture, coverage.py, plus small AST scripts for imports, function sizes and
duplicates. CI facts come from the GitHub API. Limits: lint counts are mechanical and include false alarms,
vulture is a 60 % confidence heuristic, and coverage says which lines ran, not whether the result was
checked. Effort figures are estimates in agent-hours, not measurements.

---

## 1. Summary

The product is smaller and healthier than the repo around it suggests. `src/djai/lean` is 27,339 lines with
83 % test coverage. Its tests pass on Linux CI, and it imports exactly one module from outside itself. A render of synthetic songs
is byte-identical between runs, so a golden test is practical. The mess is concentrated in four places:

1. **CI does not tell the truth.** The biggest check on every PR has not passed on `main` in its last 30
   runs, and nobody can tell a real red from the usual red.
2. **Nothing protects the sound.** Tests check properties, not the output, so a refactor could change the
   mix without any test noticing.
3. **A few huge functions and hidden cycles.** `mix.render` is 634 lines with complexity 78, and engine and
   critics import each other through 131 function-level imports.
4. **A bug in a mix cannot be traced to code.** There is no logging, no record of which code version made a
   mix, and findings point at "mix.render".

Three things found on the way are real risks for customers and should not wait for any clean-up:
a crashed critic can still produce a `pass` (P5), a full disk probably kills the whole server (P6), and
per-song failures throw their traceback away (P4).

---

## 2. Current problems, ranked by cost later

Ranked by what each one costs if left alone while the product grows (DJAI-111).

### P1. CI signal is false (highest cost, cheapest fix)

- `Verify DJAI source` runs on every PR and every push to `main`. Its last 30 runs on `main`: **29 cancelled,
  1 in progress, none passed**.
- `Base software (ubuntu-24.04)` runs on `ubicloud-standard-2`. The Ubicloud account is suspended (DJAI-099,
  `AGENTS.md`), so the job never gets a runner and waits until the next push cancels it. In the sampled run it waited 57 minutes
  and was cancelled.
- `Base software (windows-2022)` really fails: 55 failed and 15 errors in 12 minutes. Cause: it installs
  `.[dev]` from `pyproject.toml`, which does not declare the lean dependencies (`pyloudnorm` accounts for 116
  of the import-error lines, `matplotlib` for 2). The POSIX-only `resource` module adds 2 more on Windows.
- The only required check is `test` (`lean-tests.yml`), so the merge gate works, but every PR shows a red X that
  has to be ignored. The day a real failure appears there, it will look like every other day.
- 71 of the 73 workflows, `verify.yml` included, need Ubicloud and refer to old `codex/**` branches. Apart from
  `verify.yml`, none of them appears in the last 200 runs. They are dead weight: of 12,673 workflow lines, only 61
  belong to the two live lean workflows.
- `lean-tests.yml` lists the 31 test files by hand. All 31 are listed today, but a new test file that is not
  added to the list silently never runs.
- Every commit on a `claude/**` PR branch runs the suite twice (push and pull_request): 123 of the last 200
  runs are this workflow. PR #156 shows `test fail` and `test pass` side by side on one commit.

### P2. No protection for the sound

- 556 lean test functions, almost all asserting properties ("the tail is under -x dB"). None compares a full
  render with a known-good one.
- `mix.py` took 30 commits in two days (10 on 3 November, 20 on 4 November) and is on two open branches. Most of
  those edits land in or near one function.
- **Dependencies differ in three places**, so nothing ties what CI tests to what ships:

  | Where | numpy | librosa | How chosen |
  | --- | --- | --- | --- |
  | `pyproject.toml` | 2.2.6 | 0.11.0 | pinned, legacy set, no web or lean extras |
  | `deploy/Dockerfile` | 2.5.4 | 1.0.0 | pinned, what would ship |
  | `lean-tests.yml` | latest | latest | unpinned `pip install` |

  Today the unpinned install happens to resolve to the Dockerfile's numpy, scipy and librosa, which I checked in a
  fresh environment. A new release can change CI results with no commit.

Measured for the plan below: rendering three synthetic songs (86 s of mix, one blend and one tempo cut) gave
byte-identical `mix.wav`, `mix.mp3`, `deck_tracks.npy` and `mix_report.json` across repeat runs and across
`OMP_NUM_THREADS` 1 and 4, in about 35 s on this machine. That one scenario covers 76 % of `mix.py` statements
and 86 % of `transition_fx.py`. Not tested: Linux against Windows. FFmpeg's Rubber Band build differs between
them, so exact hashes can only be trusted on one pinned platform.

### P3. God functions and hidden cycles

Functions of 100 lines or more: **28 of 1,203, holding about 4,900 lines (18 % of the package)**. Top by size, with
McCabe complexity:

| Function | Lines | Complexity |
| --- | --- | --- |
| `mix.render` | 634 | 78 |
| `web.app.create_app` | 275 | 61 |
| `structure.phrase_snap` | 258 | 53 |
| `djedit.render_edit` | 230 | 34 |
| `djedit.plan_edit` | 222 | 44 |
| `web.jobs.JobManager._run` | 211 | 37 |
| `ears.phrasestart.critique` | 206 | 31 |
| `structure.sections_from_lines` | 198 | 45 |
| `upgrade.upgrade_analysis` | 192 | under 25 |
| `ears.loudness.critique` | 184 | 26 |

`structure.py` (2,920 lines) is larger than `mix.py` (2,166) and is not on the known-problems list. It gets the
same treatment, later.

**Cycles.** At import time there is one harmless cycle (`ears` and `ears.report`). Counting function-level
imports, there are five, and the largest joins **16 modules**: `mix`, `bridge`, `transition_fx` and nearly all of
`ears`. The package contains **131 function-level internal imports**, most of which exist to dodge these
cycles. Why this matters:

- `mix` imports `ears.common.short_term_lufs`, and `ears.fxcheck` imports `fills` and `transition_fx`. **The
  judge shares code with the thing it judges**, so a bug on the shared path can hide from the critic.
- `bridge` and `transition_fx` import private names from `mix` (`_lufs`, `_place_riser`).
- `web.fullsongs._patched` replaces functions on the `cli` module at runtime, under a lock, to reuse
  `render_songs`. `cli.main` sets module globals `MVSEP_ROOT` and `SECTIONS`. Behaviour depends on who ran last.

**Stringly-typed contracts.** The plan (`p`), `deck.info`, `overrides` and `mix_report.json` are plain dicts
read by string key across modules. `mix_report.json` is the contract between engine and critics, and no schema
or test defines it. Pyright basic reports **421 errors**, led by `reportArgumentType` 159,
`reportOptionalSubscript` 76 and `reportPossiblyUnboundVariable` 44; `mix.py` has 96 and `djedit.py` 53.

### P4. A mix bug cannot be traced to code

Today's path from a finding to code, for example `double_bass` at seam 3:

1. `critique.md` gives time, severity, evidence and the code `double_bass`. **This part is good**: `Finding` is
   a clean, stable record.
2. `ears/revise.py` `REVISE_MAP["double_bass"]["where"]` says `"mix.render"`: a hand-written string pointing at
   634 lines. Nine codes point there. Three emitted codes have no entry at all (`fx_monotony`,
   `intro_vocal_early`, `mix_too_quiet`), and nothing checks the map.
3. `mix_report.json` has rows for the seam, but **no code version, library versions or arguments**. A week later
   nobody can say which code made a mix or replay it. `revise_log.json` holds the overrides only for revise runs.
4. From there it is reading and print debugging.

Also:

- **No `logging` at all** in the lean package (zero imports). There are 30 `print` calls. `web/jobs.py` replaces
  `sys.stdout` with a per-thread router feeding a capped list in `job.json`, with `HH:MM:SS` timestamps and no date.
- **Tracebacks are lost per song.** `web/jobs.py:1058,1087,1105,1130` keep only the exception type
  ("analysis failed (IndexError)"), deliberately because `job.json` outlives the audio. The traceback is not stored
  anywhere, so that bug cannot be diagnosed afterwards. Only a whole-job failure writes `error.txt`.
- **Config is spread out:** 560 module-level constants, 24 environment variables read in 6 files (14 in
  `web.jobs.Settings`, 10 elsewhere), the tuples `cli.BUILD_KEYS` and `MIX_KEYS`, module globals, and per-deck
  override dicts. The local `env.sh` exports `DJAI_WORK`, which no module reads.
- **23 of the 35 fix actions critics emit have no engine knob** in `revise_loop.apply_actions` (by a scan of literal
  action names). They are skipped with a stated reason, so this is honest, but the self-review loop can act on only
  about a third of what it hears.

### P5. A crashed critic can still pass (bug, launch relevant)

`ears/report.py` catches each critic's exception and records it in `errors`, then computes `verdict` from score
and blocking findings only. A crashed critic contributes no findings, so **a crash can only raise the score**. If
all eight critics crash, the findings list is empty, `sub_scores` gives 10.0 and the verdict is `pass`. `web/jobs.py`
holds a job only on `reject` or when the whole report is missing, so such a mix is delivered. `critic_errors` is saved
but changes nothing. Read from the code, not reproduced in a run.

### P6. Disk full probably kills the server (bug, launch relevant)

- Two of the three `lean-tests` failures in the last 100 runs are `Fatal Python error: Bus error` (exit 135), both in
  `test_render_tempo_cut_echo_out_sweep_then_clean_drop`, both writing a fresh `open_memmap` for `deck_tracks.npy` /
  `vocal_tracks.npy` inside `render`. It is intermittent: on one of those commits the sibling PR run passed; on the
  other it was cancelled, and the next commit passed.
- `WavBuffer` also creates a sparse file and memory-maps it. A write to a mapping that cannot get disk blocks raises
  SIGBUS, which Python cannot catch. **This matches the logs but is not proven**: the runner's free space was not
  recorded.
- There is no free-space check anywhere in the lean package. The engine runs in a thread inside the single uvicorn
  process, so a SIGBUS or an out-of-memory kill takes down the web server, not just one job. On restart the running
  job is marked "interrupted by restart".

### P7. Duplicated logic

Same body after normalising names (AST-proven): `_mono`/`to_mono` (3 modules), `_rdb`, `_smooth`, `sha256`/`sha256_file`,
`_resolve`/`_resolve_path`, local `score`. Same name, needs a look: `_rms` (3), `_onset_env` (2), `_to_rate`, `bar_db`,
`camelot_distance`, `vocal_overlap` (`mix` and `ears.stream`), `played_minutes`, `clean_title`, `_py`.

The ones that matter are **loudness and true peak**: `levels.true_peak_db`, `audio_io.true_peak_dbtp`,
`ears.stream.true_peak_db`, `mix._lufs`, `mix._seam_lufs`, `ears.common.short_term_lufs`, `audio_io.integrated_lufs`.
If engine and critic measure differently, the engine can "fix" what the critic does not hear. A loudness-measurement
bug of this family is already recorded in the comment at `ears/common.py:259`. Test helpers repeat too: 11 local `_deck`-style builders and no
`conftest.py`.

No block of 12 or more identical lines exists across modules, so this is small, not copy-paste sprawl.

### P8. Legacy tree makes everything slower to find

Of 5,992 tracked files, about 120 are the product. See section 3.3. Every search returns legacy hits: there are two
each of `cli.py`, `structure.py`, `lyrics.py`, `render.py`. `pyproject.toml` still points `djai` at the legacy
`djai.cli:main`, has no lean entry point, and declares legacy dependencies.

### P9. Small items

- **Hard-coded paths:** `/home/claude/work` in `energy.py:105,547,581`, `setplan.py:424,1336`, `ears/common.py:706`.
  Code looks for data on a machine path that will not exist in production.
- **Sample rates:** `SAMPLE_RATE = 44100` is defined twice (`__init__`, `sounds`), `22050` appears literally in 10
  modules, and `mix.py:591-592` assumes `44100` in a branch.
- **Magic numbers:** ruff `PLR2004` finds 569 comparisons with bare literals. Most thresholds already have named
  constants with comments (this is good, not the problem), so name them when touching the code; no sweep.
- **Dead code** (no references in `src`, tests or docs): `cli._vocal_active_db`, `mix.noise_riser` (25 lines),
  `structure.phase_clarity` (16), `structure.pseudo_lines_pause` (19), `waveform.waveform_from_file`,
  `energy.fit_model` (34), `energy.EnergyProvider`, `ears.common.prepared_s_to_out`, `ears.stream.rss_mb`. `fit_model`
  may be how the energy model was fitted, so check before deleting. 3 unused imports and 4 unused locals by ruff.
- **`daw/` (2,093 lines):** no production caller, which `docs/DAW-CORE.md` states openly. It has 19 tests. Not dead,
  but unadopted. See decision D2.
- **Stale docs:** `lean/__init__.py` lists a `stems` module that does not exist. `docs/PROGRESS.md` (8,955 lines), which the
  `AGENTS.md` of the older checkout names, sees little use now that the ledger has replaced it.
- **Odd but working:** `seed=len(deck.name)` at `mix.py:757` means two decks with same-length names share a seed.

Checked and fine: ruff's only `F821` (`prev_end`, `mix.py:1604`) is a false alarm. It is assigned in the previous loop
iteration and guarded by `i > 0`. It is still a smell, and the split removes it. No security issues surfaced in this
pass, but this was not a security review.

---

## 3. Measurements

### 3.1 Module sizes (`src/djai/lean`)

| Module | Lines | Top-level defs | Imported by | Holds |
| --- | --- | --- | --- | --- |
| `structure.py` | 2,920 | 78 | 5 | lyric alignment, chorus detection, phrase snap, ASR path, QA, CLI |
| `mix.py` | 2,166 | 52 | 5 | deck model, tempo, plan, overlap, effects, render, buffer, report |
| `setplan.py` | 1,382 | 56 | 6 | set order and song profile |
| `djedit.py` | 1,345 | 40 | 2 | edit plan and render |
| `web/jobs.py` | 1,247 | 25 | 2 | settings, engine adapter, planning, job store, pipeline |
| `sounds.py` | 1,185 | 40 | 4 | sample library, fetch, classify, synth |
| `fills.py` | 984 | 39 | 7 | fills |
| `grid.py` | 854 | 27 | 8 | beat grid |
| `ears/common.py` | 720 | 27 | 16 | timeline, context, DSP helpers |
| `upgrade.py` | 712 | 17 | 4 | analysis v2 and QA |
| `cli.py` | 646 | 17 | 3 | CLI **and** the real `build_deck` / `render_songs` pipeline |

Subpackages: `ears` 4,334 lines, `web` 3,306, `daw` 2,093. Flat modules: 17,606. Also `web/static/index.html` (607 lines).

### 3.2 Static analysis

**ruff, `--isolated`, lean only.** Selected: E, F, W, B, BLE, S, C90, PLR, PLW, UP, SIM, RET, TRY, LOG, T20, ARG, ERA
(without E501). Total 1,427.

| Rule | Count | Reading |
| --- | --- | --- |
| PLR2004 magic-value-comparison | 569 | name when touched, no sweep |
| PLR0913 / PLR0917 too many arguments | 129 / 77 | contract problem, typed objects fix it |
| TRY003 long exception message | 105 | ignore |
| B905 zip without strict | 73 | worth turning on later; can hide length bugs |
| C901 complexity above 10 | 67 | 18 are above 25 |
| PLR0912 / PLR0915 branches / statements | 50 / 47 | same functions as C901 |
| UP037 quoted annotation | 43 | auto-fix when idle |
| T201 print | 29 | replaced in PR 4 |
| BLE001 blind except | 28 | see below |
| B023 closure over loop variable | 28 | the 22 outside `daw/render` read like helpers defined and called inside one loop pass: probably harmless, not proven; `structure` 6, `introcheck` 6, `daw/render` 6, `fxcheck` 4, `cli` 4, `djedit` 2 |
| ARG001 unused argument | 25 | review when touched |
| F841 / F401 / F821 | 4 / 3 / 1 | fix now; F821 is the false alarm above |

`ruff format --check`: 58 of 60 files would change. **Do not reformat while agents are active.** No ruff, type check or
pre-commit config exists in the repo today, and CI runs none.

**Blind excepts (28 BLE001, plus a few more `except Exception`).** Most are documented and record what happened
(`bridge_fallback`, `fills_error`, critic `errors`), which is the right pattern. These hide failures:

| Where | Effect |
| --- | --- |
| `web/jobs.py:1058,1087,1105,1130` | only the exception type survives (P4) |
| `ears/report.py:114` | recorded, but does not affect the verdict (P5) |
| `structure.py:631` | vocal envelope silently `None`; onset refinement off, no record |
| `structure.py:1543` | no consistency term in phrase snap, no record |
| `upgrade.py:340` | lyric evidence silently dropped |
| `lyrics_ref.py:69,234` | missing tags or provider down looks the same as "no lyrics" |
| `ears/loudness.py:266` | energy-flow value silently dropped |
| `mix.py:1940,1958` | `drop` ignores errors; only memory use is at stake, fine |

### 3.3 Repo inventory

| Tree | Tracked files | Size | Purpose | Last change | Product needs it? |
| --- | --- | --- | --- | --- | --- |
| `src/djai/lean` | about 62 | | **the product** | today | yes |
| `src/djai/*.py` | 124 | 21,847 lines | Codex-era engine | 15 Oct | **only `intro_audio.py`** (335 lines, numpy only) |
| `tests/test_lean*` | 31 | 10,248 lines | product tests | today | yes |
| other `tests/` | 142 | 19,541 lines | legacy tests | | only `test_intro_audio.py` |
| `development/` | 2,799 | 60 MB | 948 `.py` files, 227,627 lines of candidates and pins | 16 Oct | no |
| `evidence/` | 2,458 | 150 MB (`cloud` 138 MB) | old receipts | | no |
| `docs/` | 119 | 2.6 MB | lean docs, ledger, legal, plus many old reports | today | a dozen files |
| `scripts/` | 54 | 7,832 lines | legacy evaluators | | `ship.sh` only |
| `.github/workflows/` | 73 | 12,673 lines | 2 live, 71 dead | | 2 |
| `third_party/` | 95 | 965 KB | legacy notices | | not imported; check `CC0-TRANSITION-ASSETS.md` first |
| root | 11 | | `Setup*.ps1`, `Start-*`, `Test-DJAI.ps1`, `independent_audit.py`, handovers | | no |

**Import boundary, verified by AST.** `src/djai/lean` imports from outside itself only in `lean/intro.py`:
`djai.intro_audio`. Legacy code never imports lean. Lean's only mention of `development/` is a docstring
(`web/mvsep.py:8`). Legacy does depend on `development/` (`src/djai/jobs.py`, three tests, three scripts), so **the legacy tree
must leave as one unit**. Git pack size is 44.9 MiB, so this is about clarity, not clone size. No history rewrite is proposed.

**Rules conflict (owner decides, see D1).** `AGENTS.md` on `main` says of the old process, "its history stays in `docs/`,
`evidence/` and `development/`". The older checkout's rule says to "Preserve unfinished source in development/staged-*". Removing
these trees from `main` conflicts with the first reading even when every byte stays on a tag. I have not assumed an answer.

### 3.4 Test safety net

Run locally on Windows with the same test files and packages as CI, with coverage: **864 passed, 2 failed** of 866 cases
(556 test functions, the rest parametrised), 35 minutes under coverage on a busy machine. In CI without coverage it takes about 6
minutes. Statement and branch coverage for `djai.lean`: **83 %** (17,293 statements, 2,404 missed).

Both failures are Windows-only test problems, not product bugs: `test_twenty_minute_mix_memory_bounded` imports the POSIX `resource`
module, and `test_json_safe_replaces_infinities` compares `str(Path("/x"))` with `"/x"`. `main` passes on Linux. Windows is the
development machine, so PR 2 fixes both.

Thin spots that matter, lowest first:

| Module | Coverage | What is not run | Risk |
| --- | --- | --- | --- |
| `cli.py` | 43 % | `build_deck` (46 missed lines), `prepare_all` (37), `render_songs` (24) | **high**: this is the real pipeline; tests mostly build decks by hand and call `mix.render` directly |
| `energy.py` | 56 % | `song_features`, ReccoBeats provider, `fit_model` | medium: network and offline paths |
| `lyrics.py` | 63 % | Whisper call | low: needs a model; CI has no models |
| `levels.py` | 65 % | **`song_peak_trims` (30 of 35 missed lines)** | **high**: sets every song's level; its only test reference monkeypatches it away |
| `audio_io.py` | 65 % | `integrated_lufs`, MP3 path | medium |
| `setplan.py` | 68 % | `song_profile`, `estimate_energy`, CLI | medium |
| `upgrade.py`, `analyze.py` | 76 %, 77 % | model-backed paths | low |
| `ears/learned.py` | 16 % | optional, needs an extra package | low |

Well covered: `mix.py` 90 % (missing: `add_outro` 44 lines, `noise_riser` 21, which is dead), `fills` 94 %, `fx` 96 %, `transition_fx` 99 %,
`web/app` 94 %, `web/jobs` 86 %, `structure` 81 %. Coverage shows the lines ran; property tests can still miss a change in sound, which
is why P2 stands.

Slowest tests: `test_local_search_path_for_large_sets...` (143 s locally), then the bridge and half-time renders (20 to 90 s each). No test
is marked slow, and there is no fast subset for a quick local check. PR 10 adds a `slow` marker; CI keeps running everything.

### 3.5 CI today

| Workflow | Trigger | Runner | Required | State |
| --- | --- | --- | --- | --- |
| `lean-tests.yml`, job `test` | push `claude/**`, `main`; every PR | GitHub-hosted | **yes** | median 6 min wall clock, 3 to 26 min across 56 runs (includes queueing); the test step took 6 min 10 s on the latest `main` run |
| `verify.yml`, `Base software` x2 | push `main`, `codex/**`; every PR | Ubicloud, Windows | no | Ubuntu never starts, Windows fails |
| `verify.yml`, 6 other jobs | manual or `codex/qualified-software/**` | Ubicloud | no | skipped on PRs, shown as grey noise |
| `lean-mvsep-stems.yml` | manual | GitHub-hosted | no | live |
| 70 others | push to dead `codex/**` branches or manual | Ubicloud | no | no runs in the last 200 |

Branch protection: required context `test`, `strict: true`, admins included, 0 approvals, no force push. `strict` means each merge makes every
other PR re-run. With many agents, that is the main queue cost; it is also what keeps `main` honest, so keep it.

**A clean green signal on `main` needs:** PR 1 and PR 2 below, nothing else. No legacy deletion is required for it.

---

## 4. Target structure

`ecc:hexagonal-architecture` does not fit here and was not applied. Each port would have one adapter (one FFmpeg, one Demucs, one web app); a layering
rule enforced by one small test gives the benefit without the ceremony. No config framework, no plugin system, no DI container, no dependency
for import linting.

```
src/djai/lean/
  audio/         LEAF. io (audio_io), dsp (mono, rms, db, smooth, resample), loudness (LUFS, true peak),
                 stretch, limiter. Imports nothing from djai.
  analysis/      "what is in this song": analyze, grid, downbeat, sections, phrases, lyrics, lyrics_ref,
                 energy, waveform, upgrade, structure/ (align, chorus, phrase_snap, asr, build)
  sound/         "what can we add": sounds, fx, fills, transition_fx, bridge
  edit/          "one song's arrangement": intro, djedit (plan, render)
  mix/           "several songs into one": deck, tempo, plan, align, overlap, effects, buffer, render, report
  setplan.py     song order
  pipeline.py    build_deck, render_songs, revise loop: the one path CLI and web both call
  ears/          critics. Reads render files and analysis results from disk, plus audio/. Never imports the engine.
  daw/           unchanged until D2
  web/           app (routes), jobs (store), pipeline stages, settings
  cli.py         argument parsing only
```

**The dependency rule**, one direction only, enforced by `tests/test_lean_architecture.py` (about 30 lines of `ast`, no dependency):

```
audio  <-  analysis, sound, edit, mix  <-  pipeline  <-  cli, web
audio  <-  ears                                          (ears never imports the engine)
```

**`mix.py` split**, keeping `from djai.lean.mix import Deck, plan, render` working through `mix/__init__.py`:

| File | Takes from `mix.py` (line at audit) | About |
| --- | --- | --- |
| `deck.py` | `Deck` 132, `bar_scale`, `bar_bpm`, `vbar`, `cue_bar`, `first_section_bars` 362, `bar_beats` 487 | 80 |
| `tempo.py` | `join_relation` 182, `double_bars`, `tempo_frames` 221, `native_tempo` 310, `entry_exit_bpm` 335 | 170 |
| `plan.py` | `key_rule` 669, `add_outro` 745, `_span`, `_join_units`, `chorus_end_native`, `plan` 851 | 350 |
| `align.py` | `_onset_env` 585, `onset_lag_ms`, `grid_phase_ms`, `deck_grid_phase`, `_grid_beats` | 85 |
| `overlap.py` | `_seam_shape` 381, `seam_ride`, `cut_intro_ride`, `_deck_mix` 689, `split_bands`, `overlap_ride` 2045 | 250 |
| `effects.py` | `echo_out` 509, `hp_sweep` 554, `_place_riser` 1081, `_novelty`, `_lift_guard` 1147 | 270 |
| `buffer.py` | `WavBuffer` 1915, `release_pages`, `open_wav_frames`, `scale_wav`, `_last_sounding`, `stream_master_limit` | 150 |
| `report.py` | `_handover_row` 1020, `song_loudness` 2082, `_active`, `vocal_overlap_spans`, `vocal_overlap` | 120 |
| `render.py` | `render` 1262, then cut into the steps below | 200 at the end |

The 80-line design docstring at the top of `mix.py` moves to `docs/LEAN-PIPELINE.md`, or to the module each rule now lives in.

**`render` steps**, each a named function taking one `RenderState` dataclass. About 30 locals plus loop-carried `prev_track`, `prev_end`, `prev_tail`
and `ho_prev` need a home, so this is the one new class that earns its place:

| Step | Lines | Function |
| --- | --- | --- |
| global bar lengths, DJ pitch | 1272-1329 | `tempo.build_bar_map` |
| buffers, per-join knob points | 1330-1359 | `render.open_render` |
| warp deck | 1366-1409 | `render.warp_deck` |
| incoming and outgoing curves | 1410-1544 | `overlap.deck_curves` |
| chunked band mix | 1545-1562 | `overlap.mix_deck_chunks` |
| beat alignment | 1563-1615 | `align.align_incoming` |
| rides | 1616-1675 | `overlap.apply_rides` |
| sum, diagnostics, carry-over | 1676-1784 | `render.commit_deck` |
| overlaps, risers, cue windows | 1785-1814 | `effects.place_join_effects` |
| master and report | 1815-1895 | `render.finish_master` |

**Rename of `djai.lean`:** do not do it now. Wait for the product name (DJAI-111); it is one mechanical PR.

---

## 5. Phased plan

Rules for every PR: one concern, green `test`, golden unchanged unless it says otherwise, moved code is moved verbatim in its own commit,
no drive-by edits. Merge on green only, `scripts/ship.sh` as today. Estimates are agent-hours.

### Phase 0. A true signal (no product code; start now)

**PR 1. Honest CI (1 h)**
1. In `verify.yml`, remove the `push` and `pull_request` triggers, keeping `workflow_dispatch`.
2. In `lean-tests.yml`, replace the file list with `tests/test_lean*.py`.
3. Limit `push` to `main`, so PR branches run once. Add a `concurrency` group that cancels superseded runs.
4. **Keep the job id `test`**: it is the required context, and renaming blocks every merge.

Done when: PR shows one check, `main` is green.

**PR 2. One dependency set (2 h)**
1. Add `requirements-lean.txt`, pinned, starting from the Dockerfile versions plus test tools.
2. CI and `deploy/Dockerfile` both install from it. Add `djai-lean` entry in `pyproject.toml`.
3. If a pin breaks tests, that is a real finding about what would have shipped: fix in this PR or report it.
4. Windows: skip the memory test where `resource` is missing, and make `test_json_safe_replaces_infinities` path-neutral.

Why before the golden: a baseline made against floating libraries breaks on someone else's release.

### Phase 1. Lock the sound (tests only; before any refactor)

**PR 3. Golden mix test (4 h)**
1. Add `tests/test_lean_golden.py` and `tests/golden/*.json`. Synthetic decks from seeded numpy, no audio files, no network, env cleared (`DJAI_SOUND_LIB`).
2. Scenarios: (a) three songs with blend and tempo cut, already 76 % of `mix.py`; (b) half-time join; (c) bridge. Extend until `mix.py` reaches 90 % or list what remains.
3. Stored fingerprint, JSON only because `AGENTS.md` bars audio in Git:
   - the plan and `mix_report.json` with volatile keys removed: exact, rounded;
   - per-bar RMS and three-band dB of `mix.wav`: within 0.05 dB;
   - SHA-256 of the WAV data: exact only on the pinned Linux CI environment, skipped elsewhere;
   - the critic report for the render: score and finding codes.
4. `DJAI_UPDATE_GOLDEN=1 pytest tests/test_lean_golden.py` regenerates. On failure, print which bars and which bands moved.
5. A deliberately broken render (for example a 0.2 dB gain change) must fail it: prove once and note it in the PR.

Runtime about 2 min. Agents' sound-changing PRs must regenerate the JSON and say so; that diff is the point.

**PR 3b. Golden for `djedit` (2 h).** Same pattern for `render_edit`, and for the web path `fullsongs` if practical.

### Phase 2. Make bugs findable (small, additive; start now)

**PR 4. Run manifest and logging (3 h)**
1. `mix_report.json` gains `manifest`: git SHA (or `DJAI_BUILD_SHA` in the image), library versions, FFmpeg version, arguments, overrides, input hashes. Golden excludes it.
2. stdlib `logging` under `djai.lean`, configured once in `web/app.py` and `cli.py`, with job id via `contextvars`. Convert the 30 prints. Retire `_StdoutRouter` once nothing needs it.
3. Per-song failures append the traceback to `error.txt`, as whole-job failures already do. Check first that it carries no lyrics, per the existing rule at `web/jobs.py:1105`.

**PR 5. Disk guard (2 h)**
1. Before opening `WavBuffer`, estimate bytes and compare with `shutil.disk_usage`. Raise a normal error that fails one job. Same check at job admission.
2. Log free disk at render start, which also settles P6's open question next time it fires.
3. Audio unchanged: golden proves it. Behaviour changes on the failure path only.

**PR 6. Critic crash blocks `pass` (1 h).** Any entry in `errors` caps the verdict at `revise`, and the web path holds the job under `hold_unchecked`. Test: a critic that raises. Behaviour change by design, in the failure path only.

**PR 7. Finding-to-code links (2 h).**
1. Add the 3 missing `REVISE_MAP` codes.
2. Give each entry a `code_ref` dotted path.
3. Add a test: every emitted code is in the map, and every `code_ref` imports. Today's strings get corrected as code moves, so the test keeps them honest during the split.

**PR 8. Lint gate (1 h).** `[tool.ruff]` selecting only what is clean after fixing the 8 F-findings, plus `E9`. Run inside job `test`. Review B023's 28 hits in a separate note; fix real ones as bugs. No reformat.

**PR 9. Paths and dead code (2 h).** Remove `/home/claude/work` defaults, so callers pass the directory. Delete the verified dead functions in P9, one commit each. Fix the `__init__` docstring.

**PR 10. `tests/conftest.py` and thin spots (4 h).** One seeded `make_deck` replacing the 11 local builders. A `slow` marker. Direct tests for `levels.song_peak_trims` and one synthetic `cli.build_deck` to `render_songs` run, the two highest-risk gaps in section 3.4. Tests only.

### Phase 3. Leaf and layering (after Gate A, section 6)

**PR 11. `audio/` leaf (3 h).** Move `audio_io`, `stretch`, `limiter`; add `dsp.py` with the AST-proven identical helpers only; old modules re-export.

**PR 12. One loudness module (3 h).** Move `short_term_lufs` and the K filters to `audio/loudness.py`, breaking `mix` -> `ears`. Compare the other implementations on test signals first. Keep two only where they deliberately differ and say why. If unifying moves the golden, stop and treat it as a sound decision, not a refactor.

**PR 13. Architecture test (1 h).** Add `tests/test_lean_architecture.py` with today's violations listed as an allowlist that may only shrink.

**PR 14. Critics off the engine (4 h).** `ears.fxcheck` (`fills`, `transition_fx`), `bridgecheck` (`bridge`), `phrasestart` (`structure`, `lyrics_ref`), `loudness` (`energy`) and `stream` (`levels`) read what they need from report and analysis files, or from `audio/`. Where a critic truly needs an engine constant, it moves to the report. One critic per commit.

### Phase 4. Split `mix.py` (after Gate B)

Each is one PR of about 1 h, moved verbatim, golden byte-identical:

- **PR 15** `mix.py` to `mix/__init__.py` (pure rename). No test monkeypatches into `mix`, so re-exports keep all 30 test-imported names working; the 5 private ones (`_novelty`, `_lift_guard`, `_lufs`, `_last_sounding`, `_wav_header`) get public names here, along with `_place_riser`, which `transition_fx` imports.
- **PR 16** `deck.py`, **PR 17** `buffer.py`, **PR 18** `tempo.py`, **PR 19** `align.py`, **PR 20** `effects.py`, **PR 21** `overlap.py`, **PR 22** `report.py`, **PR 23** `plan.py`.
- **PR 24 to 29** cut `render` by the table in section 4, one step each, about 2 h each. Introduce `RenderState` in PR 24. Order: `build_bar_map`, `finish_master`, `place_join_effects`, `warp_deck`, `align_incoming`, then the rest. Outer, easy steps go first, so each later diff is smaller.

### Phase 5. The other large units (after Gate C)

| PR | Unit | Steps | Hours |
| --- | --- | --- | --- |
| 30 | `pipeline.py` | move `build_deck`, `render_songs`, caches out of `cli.py` | 3 |
| 31 | `web/fullsongs` | pass parameters explicitly, delete `_patched` | 4 |
| 32 | `web/app.py` | `APIRouter` per group; `create_app` shrinks to wiring | 3 |
| 33-34 | `web/jobs.py` | `_run` into stage functions; store, adapter, planning into own files | 6 |
| 35 | `Settings` | the 10 env vars outside `web.jobs.Settings` join it, in its own documented module | 2 |
| 36-40 | `structure/` | split on its existing section comments: `align` 198, `chorus` 427, `blocks` 663, `snap` 1271, `asr` 1795, `build` 2433; then `phrase_snap` and `sections_from_lines` | 10 |
| 41-42 | `djedit` | `edit/plan`, `edit/render`; then cut both big functions | 6 |
| 43 | `DeckOverrides` | dataclass replacing `BUILD_KEYS`, `MIX_KEYS` and string lookups | 3 |
| 44 | `Plan` | `TypedDict`, schema test for `mix_report.json` | 4 |
| 45 | Pyright ratchet | run on clean directories in CI, widen over time | 2 |
| 46 | Folder moves | `analysis/`, `sound/`, `edit/`, one mechanical PR when no branches are open | 2 |
| 47 | `ruff format` | one commit, with `.git-blame-ignore-revs`, when no branches are open | 1 |

### Phase 6. Legacy archive (after D1; independent of all the above)

**PR 48 (2 h).**
1. Tag `archive/codex-era-20261105` on the commit before removal, and push the tag. Verify by checking out the tag and counting files.
2. Move `intro_audio.py` to `lean/` with its test. Lean then imports nothing external. Golden must not move.
3. In one PR, remove `development/`, `evidence/`, legacy `src/djai/*.py`, legacy tests, legacy scripts, 71 workflows, root scripts, stale docs. Keep license notices required by anything still shipped.
4. Update `AGENTS.md`, `README.md`, `pyproject.toml` (entry point `djai.lean.cli:main`).

Removes about 5,700 files. Touching only files no agent edits means low conflict risk, so it could go as early as you decide.

### Totals

| Phase | Hours (estimate) | When |
| --- | --- | --- |
| 0, 1 | 9 | now |
| 2 | 15 | now |
| 3 | 11 | Gate A |
| 4 | 21 | Gate B |
| 5 | 46 | Gate C |
| 6 | 2 | your decision |
| **Total** | **about 105 agent-hours** | spread over small PRs, stoppable after any of them |

---

## 6. What must wait for the agents

Live overlap at audit time: `mix.py` is on `claude/chorus-lift-20261105` and `claude/melody-eq-20261104` (+143/-20, PR #156). `ears/` has `chorus-lift` and `melody-eq`. `web/` has `claude/backend-e2e-20261105` and `claude/compliance-20261104` (PR #152). `claude/structure-fixes-20261104` also exists, with no commits ahead of `main`.

| Work | Can start | Reason |
| --- | --- | --- |
| PR 1, 2, 3, 3b, 10 | **now** | CI and tests only. The golden adds one regenerate step to sound-changing PRs |
| PR 4 | **now** except `web/jobs.py` parts | touches `mix` report in one place; do `web/` after Gate C or coordinate |
| PR 5, 7, 8, 9 | **now**, with small mix edits last | few lines each |
| PR 6 | **now** | `ears/report.py` only; PR #157 has merged |
| **Gate A:** PR 11-14 | after `chorus-lift` and `melody-eq` merge | they touch `ears/clashes`, `report`, `mix` |
| **Gate B:** PR 15-29 | same, **and** announce a freeze on `mix.py` | any open edit to `mix.py` conflicts with a split. Merge or park every branch first; about 3 days of serial PRs |
| **Gate C:** PR 30-35 | after `backend-e2e` and `compliance` merge | same files |
| PR 36-40 | when no structure branch is open | |
| PR 46, 47 | last, no open branches at all | touch everything |

Never run two PRs from Phase 4 in parallel: each moves code out of the same file.

---

## 7. Urgent before launch, and after

**Before launch:**
- PR 1, 2: green means green, and tests run what ships.
- PR 3: lock the sound.
- PR 4: a customer complaint can be traced.
- PR 5, 6: real customer risks (P5, P6).
- PR 9's path removal.
- Decide on crash isolation (D3).

**After launch, before adding big features:** Phases 3, 4 and PR 30-32. This is the part that answers "adding a feature doesn't make a mess". Doing it before launch is fine if there is time, but none of it changes what a customer hears.

**Later, as touched:** the rest of Phase 5. Do not chase numbers. A 150-line function that reads well can stay.

---

## 8. Decisions only you can make

- **D1. Legacy trees.** `AGENTS.md` keeps them in place today. Options:
  - (a) **Recommended:** archive to a tag, remove from `main`, update `AGENTS.md`. Nothing is lost, and `git checkout archive/codex-era-20261105` restores it all.
  - (b) Move to a separate private repo. Same result, one more thing to own.
  - (c) Keep as is. The product is unaffected once PR 1 lands; the cost is search noise only.
- **D2. `daw/`.** Moving the live mixer onto it is listed as a next step, and all-production growth (DJAI-111) points there. Recommendation: do not migrate `mix.render` now. Finish the split, then port one step behind the golden test, and only when a feature needs a DAW feature. Two renderers is the cost until then.
- **D3. Crash isolation.** Running each job in a child process stops a crash or out-of-memory kill from taking down the server. About a day, and progress reporting has to cross the process boundary. Recommendation: do it before taking paying customers on a shared server; skip it for a private beta with a restart policy.

---

## 9. Proposal: contributor guide (one page)

To become `CONTRIBUTING.md` once Phase 3 lands.

**Where does a new audio feature go?**

| It answers | Put it in |
| --- | --- |
| "What is in this song?" (analysis) | `analysis/` |
| "What sound can we add?" (fill, riser, sample) | `sound/` |
| "How is one song rearranged?" | `edit/` |
| "How do songs join?" | `mix/`: `overlap` for levels and knobs, `effects` for join FX, `tempo`, `plan` |
| Measure or process a signal, no music knowledge | `audio/` |
| "Is the result good?" | `ears/` |
| A new product, such as mastering or stems | a new package beside `mix/`, using `audio/` |

**Rules**
- Imports point one way: `audio` <- engine <- `pipeline` <- `cli`, `web`. `ears` uses `audio` and files on disk, never the engine. `tests/test_lean_architecture.py` enforces it. No imports inside functions to dodge a cycle; a cycle means something is in the wrong place.
- Search before writing. RMS, dB, mono, LUFS and true peak live in `audio/` only.
- New module over 500 lines, or new function over 80 lines: split it, or say in the PR why not.
- Deterministic: every random source takes a seed. No wall clock in audio paths.
- Failures: catch the narrowest exception. If you degrade instead of failing, record it in the report. Never `except Exception: pass`.
- Output: `logging.getLogger(__name__)`, not `print`. Environment variables only in `Settings`. Paths are always parameters.
- Constants: named, at the top of the module that uses them, with a comment giving the unit and the reason.

**Naming**
- Modules: a noun for the thing (`overlap.py`). Functions: verb plus object (`place_riser`).
- Units in names: `_s`, `_db`, `_lu`, `_ms`, `_hz`, `_bars`, `_frames`.
- Leading `_` means private to the module: if another module needs it, make it public.
- Finding codes: `snake_case`, stable forever.

**Tests**
- Every behaviour change ships a test that fails without it. Bug fix: test first.
- One file per module, `tests/test_lean_<module>.py`, using `conftest.make_deck`. Synthetic audio from a seed; no recordings, no network.
- Synthetic tests prove behaviour, not musical quality. Keep "implemented", "measured" and "listening accepted" distinct.
- **Golden rule:** a refactor never changes `tests/golden/`. If your PR changes the sound on purpose, run `DJAI_UPDATE_GOLDEN=1 pytest tests/test_lean_golden.py`, commit it, and state in the PR what moved and why.

**Adding a critic check**
1. New code in an existing critic if it fits, otherwise `ears/<name>.py` with `critique(ctx) -> list[Finding]`. New module: add it to `runs` and `CRITICS` in `ears/report.py`.
2. Measure from the rendered files via `MixContext`, plus `audio/`. Never call the engine: the judge must not share the path it judges.
3. Emit `Finding(critic, code, time_s, severity, title, note, evidence=..., fix=..., where=...)`. State the threshold's basis in the module docstring. Thresholds are heuristics until validated by listening.
4. Add `CONFIDENCE[code]` when the measure is noisy.
5. Add `REVISE_MAP[code]` with `param`, `change`, `where` and `code_ref`. The map test fails otherwise.
6. If it can be fixed automatically, add a `fix["action"]` and handle it in `revise_loop.apply_actions`. Otherwise it is advisory, and says so.
7. Test both sides on synthetic audio: a mix with the flaw fires, a clean one does not.

**Tracing a bug in a mix**
`critique.md` finding -> `REVISE_MAP[code].code_ref` -> function -> `mix_report.json` row and `manifest` for that seam -> rerun at that SHA with the same overrides.

**Shipping:** branch `claude/<topic>-<date>`, one concern per PR, `scripts/ship.sh`, merge on green only. Record new user instructions in the ledger.

---

## Appendix: what to cut (ponytail-audit, biggest first)

- `delete:` `development/`, `evidence/`, legacy `src/djai/*.py`, legacy tests and scripts. Replacement: an archive tag. [D1] (about 5,700 files; 21,847 + 19,541 + 7,832 + 227,627 lines of Python)
- `delete:` 71 workflows, `verify.yml` included. Replacement: nothing. [.github/workflows] (12,612 lines)
- `yagni:` `_patched` runtime monkeypatching. Replacement: explicit parameters. [web/fullsongs.py:77]
- `native:` `_StdoutRouter`. Replacement: stdlib `logging` with `contextvars`. [web/jobs.py:589]
- `delete:` dead functions listed in P9. Replacement: nothing. (about 130 lines)
- `shrink:` 6 identical helpers and 11 test builders. Replacement: `audio/dsp.py`, `conftest.py`.
- Kept, deliberately: `daw/` (D2), `Finding`, `REVISE_MAP`, `WavBuffer` (needed for 4-hour sets).
- Skipped, deliberately: hexagonal layers, config framework, import-linter, mypy plus pyright together, a replay tool (the manifest covers it; add one if tracing still hurts).

`net: about -277,000 lines of legacy Python and -12,600 lines of YAML possible, -0 product deps; product code about -300 lines.`
