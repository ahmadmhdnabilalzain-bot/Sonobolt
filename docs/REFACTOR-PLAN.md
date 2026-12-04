# Refactor plan: `src/djai/lean` (3 Dec 2026)

Plan only, no code changes. Every number below was measured on `main` on 3 Dec 2026 with throwaway
scripts (`ast` import graph, a synthetic-signal comparison); the scripts are not committed. Method and
limits are stated where a number could mislead. The sound is protected by tests, not by trust: each step
names the tests that must stay green **without** `DJAI_UPDATE_GOLDEN=1` (a refactor never regenerates it).

## 0. The audit's claims, re-checked

| Claim | Measured | Verdict |
|---|---|---|
| 212 files, 58,137 lines | 212 files, 58,137 lines (vendored `bs_roformer` included) | confirmed |
| LUFS in >= 8 places | 10 definitions + 5 inline `pyloudnorm.Meter` uses (section 1) | confirmed, larger |
| 16-module `ears`/`music` cycle | Not a *module-level* cycle. Module-level imports have only 3 small cycles (below). Counting function-local imports, one 31-module SCC spans ears, mix, reason, music, djedit, setplan, energy, genre | wrong shape, worse in total |
| 11-module `hear/` cycle | 11 modules, but only through function-local imports | confirmed (local imports only) |
| cli<->revise_loop, web.context/guards/accounts, web.self_audit<->web.retention, compose<->synth<->render | cli<->revise_loop, web triple, self_audit<->retention: function-local only. compose/render/synth: module-level | confirmed |
| God modules | djedit 1566, setplan 1456, sounds 1177, fills 997, ears.transition_judge 987, web.accounts 956, grid 852, web.jobs 849, cli 727, upgrade 692 | confirmed |
| Functions > 150 lines | 6, not 3: ears.phrasestart.critique 206, upgrade.upgrade_analysis 187, ears.loudness.critique 186, fills.place_fill 171, hear.tastefit_eval.run 167, ears.phrase.critique 156 (23 functions > 100) | larger |
| ~45 env vars in 27 files | 63 names read by `os.environ`/`getenv` in 25 files; 81 distinct `DJAI_*`/`MVSEP_*` literals; 26 files touch `os.environ`; `web.settings` holds ~37 | numbers differ, claim holds |
| 10 near-identical `critique()` | 10 `critique()` in `ears/` (47 to 206 lines, 1,150 total). "Near-identical" is not checked: the signatures match, the bodies were not diffed line by line | partly verified |
| hear.audio fan-in 23, ears.common 22 | 23 and 24 (all imports, function-local included) | confirmed (+2) |
| Other cycles found | `chooser<->reason.predict`, `analyze<->upgrade` (function-local) | new |

Module-level cycles (the only ones that can break import order today): `ears` <-> `ears.report` <->
`ears.transition_judge`; `generative.compose` <-> `.render` <-> `.synth`; `music` <-> `music.clash`.

Cross-package edges (all imports): `hear -> ears` 6, `listener -> ears` 3, `reason -> ears` 1,
`music -> ears` 1, `ears -> music` 1, `ears -> hear` 0. So `ears` and `hear` are not entangled with each
other; the tangle is that `ears`, `music`, `mix`, `reason` and top-level modules reach back into each other
through lazy imports.

## 1. Loudness (one `lean/measure/loudness.py`)

### Current state: 15 sites, 6 different measurements

| Site | What it computes | Result on test signal |
|---|---|---|
| `loudness._lufs` (used by `generative/compose/render._master`, mix) | pyloudnorm integrated, f64, `None` if < 0.4 s or <= -70 | -15.4464 |
| `mix/report.song_loudness`, `levels.song_peak_trims`, `energy.profile`, `setplan.profile` | pyloudnorm integrated on f32 or resampled f64; **raise** `ValueError` under 0.4 s, `-inf` on silence | -15.4464 (f32 differs at 8e-8 LU) |
| `ears/stream.Integrated` | chunked clone of pyloudnorm, float32 between stages | -15.4464 (identical to f32) |
| `hear/measure.LoudnessTrack.integrated` | own gating on 100 ms sub-blocks, K-weighting from `loudness.k_weight` | -15.4464 (equal to 1e-14) |
| `audio_io.integrated_lufs` | FFmpeg `ebur128`, reads a file, one decimal | -15.4 (rounded, not a numeric match) |
| `loudness.short_term_lufs`, `ears/reference.short_term` (chunked copy), `mix/seams._seam_lufs` (median of it) | 3 s ungated, K-weighted along time | -13.5806 median, three copies equal to 1e-13 |
| `listener/listen.loudness_path` | same function at 1 s / 0.1 s; step measured | -9.1212 on a true 9.119 dB step (20 log10 0.35) |
| `hear/measure.LoudnessTrack.over`, `.short_term` | ungated mean of 100 ms blocks | -15.4554 (ungated: 0.009 LU below gated) |
| `reason/predict._lufs`, `ears/introcheck.lufs` | **not LUFS**: bar-power model in dB, and a 60 Hz high-passed RMS in dB | n/a, rename only |

### Are they equivalent? (DJAI-311: compared before claiming)

Method: 20 s stereo synthetic signal (110/165 Hz and 1.5/3 kHz tones plus noise, a 9 dB level step at
12 s), 44.1 kHz, every function called on the same array. Limits: one signal, one rate; real songs, mono
files and other rates were not tested.

- **Integrated family is equivalent** to <= 1e-7 LU on this signal, with three differences that matter:
  (a) FFmpeg rounds to 0.1 LU; (b) pyloudnorm called directly raises on < 0.4 s and returns `-inf` on
  silence, where `_lufs` returns `None`; (c) `song_loudness` and `song_peak_trims` use the raising form, so
  a short deck breaks them today (they guard with `> 3 s`, `song_peak_trims` does not).
- **Short-term family is equivalent** among the three copies (max difference 1.3e-13 LU), and mono input is
  handled by one rule (x2) in one place. It is **not** the integrated number: the median short-term is
  1.87 LU above the gated integrated figure here. Merging "short-term" into "integrated" would change
  `_seam_lufs` and so the seam-ride gain: forbidden.
- **`hear` ungated `over()`** is a third quantity. Keep as a separate function with an explicit `gated=False`.

### Target design

`lean/measure/loudness.py` (new package `measure/`, numpy + scipy only, pyloudnorm imported lazily as today):
`k_filters`, `k_weight`, `integrated(x, rate, *, strict=False) -> float | None` (the `_lufs` contract; `strict`
keeps pyloudnorm's raise for the 3 callers that rely on it), `short_term(x, rate, win_s, hop_s)` plus a
streaming `ShortTerm`/`Integrated` class (move of `ears.stream.Integrated` and `ears.reference.short_term`),
`LoudnessTrack` (moved from `hear.measure`), `file_lufs(path)` (FFmpeg, `audio_io.integrated_lufs` renamed).
`lean/loudness.py` stays as a re-export shim for one release (importers: 12). `predict._lufs` and
`introcheck.lufs` are renamed `bar_level_db` / `band_rms_db`, not merged.

## 2. Layering (ears / hear / music)

Target (imports go down only; enforced by a new test in `tests/test_lean_architecture.py`, which already
walks every import with `ast`):

```
L0 measure/ (loudness, kweight, bands, db helpers)      audio_io, levels, limiter
L1 music/ (grid, key, chords, clash)     hear/ (models, audio, features)
L2 ears/ (critics: take findings from L0/L1 only)       reason/ (predicts from L0/L1)
L3 mix/ , setplan, djedit, listener, upgrade, chooser   (compose steps from L2)
L4 cli, revise_loop, web/
```

Concrete cuts, smallest first: (1) `ears.common` keeps data types and helpers; move `short_term_lufs`,
`k_weight`, band filters, `db` to `measure/`; (2) break `ears` <-> `ears.report` <-> `ears.transition_judge` by
moving `Finding`/`Ctx` to `ears/types.py`; (3) `music.clash` -> `music/_types.py`; (4) turn each lazy
import in the 31-module SCC into a real top-level import or an argument, one module per PR, until the SCC count
falls to zero (the guard test then pins it); (5) one shared
`ears/critic.py` template for the 10 `critique()` functions (rule table + shared ramp/Finding builder). Do
(5) **last**: it touches judging thresholds.

## 3. God modules and long functions

Split by existing seams, not by size. Keep the public names importable from the old module for one release
(`from .djedit_x import *`). Order by lowest risk: `web/accounts.py` (no audio), `web/jobs.py`, `cli.py`,
`upgrade.upgrade_analysis` (187), `sounds.py`, `setplan.py`, `djedit.py`, `fills.place_fill` (171, affects
sound), `hear/tastefit_eval.run` (167). Cap: new modules <= 600 lines, functions <= 100.

## 4. Settings schema

One `lean/settings.py` dataclass tree (`WebSettings`, `StemSettings`, `ModelPaths`, `MailSettings`) built
once by `Settings.from_env(environ)`; `web/settings.py` becomes `WebSettings`. Modules receive a value, not
`os.environ`. Tests: a table test that every `DJAI_*`/`MVSEP_*` literal in `src/` appears in the schema
(fails when a new one is read directly), plus defaults unchanged (assert against a frozen dict of today's
defaults). Engine/ears readers to move: `ears.learned`, `hear.perceive/clap/classes`, `genre`, `fills`,
`stems_local`, `discard`, `lyrics_ref`, `manifest`, `music.validate`.

## 5. Safety net

| Net | Covers | Does not cover |
|---|---|---|
| `tests/test_lean_golden.py` + `tests/golden/mix_songs.json` (per-bar 3-band RMS, width, peak, plan; 0.05 dB; includes a seam ride) | `mix.render`, seams, limiter, fx, gainride | `song_loudness`, `ears`, `hear`, generative |
| `tests/test_lean_generative_compose.py` (`test_loudness_target_and_no_clipping`, `test_render_is_deterministic...`) | `_master`, target within 0.3 LU | no golden numbers for generative audio |
| `tests/test_lean_structure_lock.py` (hash of structure JSON) | structure | audio |
| `tests/test_lean_hear_parity.py` | hear vs pyloudnorm reference | |
| `tests/test_lean_ears.py`, `_ears_reference`, `_energy`, `_hear*`, `_mix_layout`, `_djedit`, `_fills`, `_sounds`, `_setplan`, `_chooser_round2`, `_halftime`, `_listening_notes` | per-module behaviour | |

**Gap, closed by PR-0:** add `tests/golden/loudness_pins.json` (a test that runs every function in section 1 on
a fixed synthetic signal and compares to today's numbers at 1e-6 LU) and a generative-master golden (per-bar
band RMS, same method as `mix_songs.json`). No audio and no hash are stored. These pins are what let PR-1
and PR-2 claim "unchanged" instead of assuming it.

## 6. PR sequence (each is independent after its prerequisite; "ownership" = files the PR may edit)

Baseline: on `main`, `tests/test_lean_golden.py` + `tests/test_lean_hear_parity.py` give 43 passed (Python 3.13 sandbox; CI uses 3.11); the ears and compose tests were not finished when this was written. Each PR must
show the full `pytest tests` green in CI plus its named tests.

| PR | Change | Ownership (exact) | Sound risk | Proof |
|---|---|---|---|---|
| 0 | Pins: `loudness_pins.json` test, generative-master golden, import-cycle count test (records today's 31-SCC as an upper bound) | new `tests/test_lean_loudness_pins.py`, `tests/test_lean_generative_golden.py`, `tests/golden/*.json`, `tests/test_lean_architecture.py` | none | passes on main |
| 1 | Create `measure/loudness.py`; move `k_*`, `_lufs`, `short_term_lufs`; `loudness.py` becomes a shim | new `measure/__init__.py`, `measure/loudness.py`; `loudness.py` | **risky** (everything calls it) | pins + golden + compose + ears + hear tests, bit-identical pins |
| 2a | Repoint `mix/seams`, `mix/report`, `levels`, `listener/listen` | those 4 files | **risky** (seam ride gain) | golden `mix_songs.json`, `test_lean_mix_layout`, `test_lean_listening_notes`, pins |
| 2b | Repoint `hear/measure` (LoudnessTrack move), `hear/*` importers | `hear/measure.py`, `hear/parity.py`, `hear/audio.py` | safe (measurement only) | `test_lean_hear*`, parity |
| 2c | Repoint `ears/stream`, `ears/reference`, `ears/loudness`, `ears/common` | those 4 files | safe (critics only) | `test_lean_ears*`, pins |
| 2d | Repoint `generative/compose/render._master`, `energy`, `setplan.profile`; rename `predict._lufs`, `introcheck.lufs` | `generative/compose/render.py`, `energy.py`, `setplan.py` (profile fn only), `reason/predict.py`, `ears/introcheck.py` | **risky** (`_master` sets final gain) | generative golden, `test_loudness_target_and_no_clipping` |
| 2e | `audio_io.integrated_lufs` -> `file_lufs` | `audio_io.py` + its 2 callers | safe | `test_lean_ears`, `test_lean_hear` |
| 3 | `ears/types.py`; kill the `ears` <-> `report` <-> `transition_judge` cycle; `music/_types.py` | `ears/__init__.py`, `ears/report.py`, `ears/transition_judge.py`, `ears/types.py`, `music/clash.py`, `music/__init__.py`, `music/_types.py` | safe | `test_lean_ears*`, architecture cycle test |
| 4 | Break `generative.compose` <-> `render` <-> `synth` | `generative/compose/*.py` | **risky** (synth) | generative golden |
| 5 | Layering guard test; fix the lazy-import SCC one package at a time (hear, then reason/mix, then top level) | one PR per package, ownership = that package's files + `tests/test_lean_architecture.py` rule line | safe if imports only | full suite; SCC count only goes down |
| 6 | `lean/settings.py`; move engine/ears env reads | `settings.py`, `web/settings.py`, then one PR each: `ears/learned.py`+`hear/{perceive,clap,classes}.py`; `genre.py`+`fills.py`+`discard.py`; `stems_local.py`+`lyrics_ref.py`+`manifest.py`+`music/validate.py` | safe (defaults pinned) | settings table test, `test_lean_web*`, `test_lean_fills`, `test_lean_genre` |
| 7 | Split web god modules: `web/accounts.py`, `web/jobs.py` | each its own PR | none | `test_lean_web*` |
| 8 | Split `cli.py`, `upgrade.py` (`upgrade_analysis`), `sounds.py` | one PR each | sounds is **risky** | golden, `test_lean_sounds` |
| 9 | Split `setplan.py`, `djedit.py`, `fills.place_fill`, `hear/tastefit_eval.run` | one PR each | djedit/fills **risky** | golden, `test_lean_djedit`, `test_lean_fills`, `test_lean_setplan` |
| 10 | `ears/critic.py` shared template for the 10 `critique()` | all 10 `ears/*.py` critics, one PR | judges thresholds, not sound | `test_lean_ears*`, `test_lean_critic_rules`, finding-for-finding comparison on golden set |

Parallelism: after PR-0 and PR-1 land, 2a to 2e touch disjoint files and can run as five Sonnet sessions;
3, 6 and 7 are disjoint from them and from each other. PRs 4, 5, 8, 9, 10 each take one package or file and
should not run in the same package at once. Stop rule for every PR: if a pin or the golden fails, revert
the step; never regenerate the golden to make it pass.

## 7. Not measured

Real songs (only a synthetic 20 s signal); non-44.1 kHz rates; mono and very short inputs end to end;
`critique()` body similarity; runtime or memory change; Python 3.11 behaviour (the sandbox is 3.13).
