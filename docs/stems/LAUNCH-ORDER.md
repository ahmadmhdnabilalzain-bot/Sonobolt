# Stems fine-tune on RunPod: launch order

Sonobolt (code name DJAI). Decisions: DJAI-239 (US$24 in total, at most US$6 a run), DJAI-246 (no top-up now), DJAI-268
(Gate 0 amendment). Jobs: `tools/runpod/jobs.json`. Money: `tools/runpod/budget.json` (`balance_floor_usd` = 0.0 =
max(0, 13.59 - 24)). The pod scripts, Gate 0 and the amendment are in `docs/stems/FINETUNE-RUN.md` (PR #255). Nothing here
has been run; the costs are estimates (the 10 Nov price reading, hours uncertain by a factor of 2), not bills.

## Before the first dispatch

1. PR #258 (this branch) and PR #255 are merged to `main`. Paid mode refuses on any other ref.
2. The GitHub environment `runpod` holds `RUNPOD_API_KEY` (owner step, `docs/SECRET-FREE-WORKFLOWS.md`).
3. Every paid run is preceded by a **read-only** run of the same job; the balance it prints is the `baseline` input.
   The runner takes `min(max_usd, 6, balance - floor, US$24 total left)`; with the floor at 0.0 the balance (US$13.59 on
   10 Nov) bounds the first runs, so steps 1 to 4 below fit and step 5 on needs the owner's refill (DJAI-246), after
   which the floor is raised by the refill in a commit (otherwise the refill would add to the US$24).
4. Free rehearsal of any job on a GitHub CPU runner, any branch, no key: `-f job=<name> -f mode=rehearse`.

Card price limit: US$0.80/h per card since 16 Nov 2026 (owner, DJAI-308; was US$0.60/h). The US$24 total and each
job's `max_usd` are unchanged: a dearer card only shortens the pod's life within the same cap.

## Order (R = `gh workflow run runpod-run.yml -R ahmadmhdnabilalzain-bot/djai-engine --ref main`)

Inputs of the workflow: `job`, `version` (only `listen-render`: `baseline` or `best`; empty for every other job), `mode` (`read-only` | `rehearse` | `paid`), `max_usd` (paid only, at most 6.00),
`baseline` (paid only, the balance in USD from the read-only run). `<bal>` below is that printed number.

| # | job | mode and inputs | Expected US$ | high running total | Gate before the next |
|---|---|---|---|---|---|
| 1 | `stems-finetune-smoke` | `mode=read-only`, then `mode=paid max_usd=1.00 baseline=<bal>` | 0.30 to 0.62 | 0.62 | Gate 0 steps 2-4 numbers, preflight, 30-step memory check, resume round trip all pass; the licence-safe fetch reached its hosts (see FINETUNE-RUN.md, "Can a pod fetch"). If Freesound refused the pod, do the `src-*` fallback first |
| 1b | `listen-render` (baseline, DJAI-275) | `mode=read-only version=baseline`, then `mode=paid version=baseline max_usd=1.00 baseline=<bal>` | 0.15 to 0.45 | 1.07 | Release `djai-private-stems-listen-baseline-<date>` (draft) holds 3 songs x 4 FLAC, `residual.json`, `LISTENING-SHEET.md`; the owner listens. Run only after `stems-finetune-smoke` passed (models and weights reach the pod) |
| 2 | `eval-scoreboard` | `mode=read-only`, then `mode=paid max_usd=3.50 baseline=<bal>` | 1.30 to 3.40 | 4.47 | Artifact has `stemlab_results.json`, `parts_cascade.jsonl`, `scoreboard.md/json`; since DJAI-297 also `tune.md/json`, `tune_rows.jsonl` and `scoreboard_heldout.md/json` (docs/stems/TUNING.md: the public models a product may use, tuned on the tune half, reported on the held-out half) |
| 2b | `eval-competitors` (DJAI-297) | `mode=read-only`, then `mode=paid max_usd=2.50 baseline=<bal>` | 0.80 to 2.40 | 6.87 | Every public model whose licence keeps it out of the product, on the same clips: the bar the Sonobolt names must clear. Its `stemlab_results.json` joins step 2's in the final table |
| 3a | `train-drums` (the pilot, DJAI-268) | `mode=read-only`, then `mode=paid max_usd=3.40 baseline=<bal>` | up to 3.40 | 7.87 | Weights and `resume-state.pt`, `resume-adam.pt` in the draft release |
| 3b | `train-drums-cont`, only if 3a did not finish and the pilot did not fail | `mode=paid max_usd=3.40 baseline=<bal>` | up to 2.60 | 10.47 | Delete the superseded resume pair first: `gh release delete-asset djai-private-stemtrain-weights-20261110 <asset> -R ahmadmhdnabilalzain-bot/djai-engine` |
| 4 | `eval-parts` (drums) | `mode=paid max_usd=1.00 baseline=<bal>` | 0.30 to 0.62 | 11.09 | **Pilot test (DJAI-268):** median melody-in-drums leak on the 13 EDM windows at least 3 dB below ep_17 on both readings, else stop drums and do not start 5 |
| 5a | `train-bass` | `mode=read-only`, then `mode=paid max_usd=3.40 baseline=<bal>` | up to 3.40 | 14.49 | **Needs the owner's refill** (the balance after step 4 is about 3 or less). Raise the floor in a commit by the refill |
| 5b | `train-bass-cont`, only if needed | `mode=paid max_usd=3.40 baseline=<bal>` | up to 2.60 | 17.09 | as 3b, with the `train-bass` resume pair |
| 6 | `eval-parts` (drums and bass) | `mode=paid max_usd=1.00 baseline=<bal>` | 0.30 to 0.62 | 17.71 | The final scoreboard (below) |
| 7 | `listen-render` (best, DJAI-275) | `mode=paid version=best max_usd=1.00 baseline=<bal>` | 0.15 to 0.45 | 18.16 | Release `djai-private-stems-listen-best-<date>`; the owner's ear decides (last step below) |
| - | `train-vocals` | **do not dispatch** | - | - | Not ready: `pod_entry.sh` refuses under 2 h of licensed voice (7.8 min today); needs a 40 GB card (A40 or RTX A6000, within the US$0.80/h limit since DJAI-308) and a decision |

Expected high end **US$20.56** with `eval-competitors` (low about 9.40), inside US$24, every dispatch at most US$6 (here at most 3.50). The
runner's own `max_usd` cap stops each pod; the run's guard in `pod_entry.sh` stops training at US$5.40 of pod time.
Melody has no training run: "Sonobolt Melody" would be the remainder of the other three heads (`stems_scoreboard.py`
`PARTS`), so it is named only if the table finds it better than the cascade's.

Full commands for one row, as a pattern:

```
gh workflow run runpod-run.yml -R ahmadmhdnabilalzain-bot/djai-engine --ref main -f job=<job> -f mode=read-only
gh run watch ; (read the balance in the log)
gh workflow run runpod-run.yml -R ahmadmhdnabilalzain-bot/djai-engine --ref main -f job=<job> -f mode=paid -f max_usd=<max> -f baseline=<bal>
```

## The scoreboard step (DJAI-241 table)

`tools/qa/stems_scoreboard.py` writes the table on the pod already at step 2 (`scoreboard.md/.json`, public models plus
cascade) and at step 4 and 6 (`scoreboard_parts.*`, parts only). The **final table with the Sonobolt rows** is made from
the artifacts of runs 2 and 6, on any machine:

```
gh run download <run id of eval-scoreboard> -R ahmadmhdnabilalzain-bot/djai-engine -D art2
gh run download <run id of last eval-parts>  -R ahmadmhdnabilalzain-bot/djai-engine -D art6
python tools/qa/stems_scoreboard.py art2/*/stemlab_results.json art2/*/parts_cascade.jsonl art6/*/parts.jsonl --out scoreboard
```

(`--boot 2000 --seed 0` by default; add `--with-combos` to include `pod.py`'s averaging, band and cascade combinations.)

What it needs:

- `stemlab_results.json` from `tools/stemlab/pod.py`: every public model, per clip, per stem SDR and SI-SDR against true
  stems, plus the judge per recipe.
- `parts_cascade.jsonl` (the product cascade) and `parts.jsonl` (each fine-tuned head, `ft-drums`, `ft-bass`, ...) from
  `tools/stemtrain/eval_parts.py`: lines `{model, clip, track, genre, set, stem, metric, value}` on **the same clips**:
  MUSDB18-HQ's 20 test clips (evaluation only, deleted on the pod) and one 30 s window of each of the 30 licence-safe
  tracks. A part is paired with the cascade by clip, so a different clip set breaks the pairing.
- numpy only; no audio, no GPU.

Output: one table, rows = public models, the cascade and the fine-tuned parts; columns = genre x stem (vocals, drums,
bass, melody), each cell a mean with a 95 % track-bootstrap interval and n. A part is printed as **Sonobolt Vocals,
Drums, Bass or Melody** only if its paired SDR difference to the cascade's part has an interval above zero; otherwise
"ft-<head> (not named)". SDR where true stems exist; the stemcheck judge (a heuristic 0 to 10 score, not a probability)
only for a genre with none, marked in the header. The owner's listening (Gate 2) still decides promotion; the owner's
launch windows are scored on his PC only.

## Stop conditions

- Any refusal from the runner (floor, cap, missing entry, ref not main) starts nothing and costs nothing.
- Run `-f job=<job> -f mode=read-only` again after any failure: it prints the balance and lists pods; the workflow's
  last step terminates this runner's pods and fails on leftovers.
- The weights, resume files and any audio stay out of Git (DJAI-037); weights go to the private draft release
  `djai-private-stemtrain-weights-20261110`.

## Last step: listening gate (DJAI-275)

After the scoreboard, the best version (the fine-tuned parts if they beat the baseline, else the baseline cascade) renders
Vocals, Drums, Bass and Melody for the **same 3 songs** as the baseline listening set (private draft release
`djai-private-stems-listen-baseline-20261110`) into a private draft release `djai-private-stems-listen-best-<date>`, with a
listening sheet. The owner listens and accepts or rejects by ear. **No stem-based feature (intros, transitions) may use
the new stems until he accepts.** Audio stays out of Git (DJAI-037). Not yet implemented as a job: it needs an entry script
and a `jobs.json` entry (or a local render) before this step can run.

### The `listen-render` job (how the set is made)

`tools/stemtrain/jobs/listen-render.sh` runs `tools/stemtrain/listen_render.py` on the pod. Songs: the private release
`djai-private-playlist24-inputs-20261015`; the runner downloads only `06-*`, `07-*`, `30-*` and the index (GITHUB_TOKEN stays on
the runner, as for every job's `inputs`) and pushes them to the pod, where each file is checked against the index's sha256. The
three are fixed in `listen_render.SONGS` (6 Rolling in the Deep, vocal-led; 30 Blah Blah Blah, dense drums/electronic; 7 Ya Rayah,
Arabic acoustic), so baseline and best use the same songs. `baseline` = `stems_local.separate(..., recipe="cascade")`;
`best` = the same recipe with the newest `train-*_best.ckpt` heads of the weights release (the runner adds those to the pod's
inputs for `version=best` only; with none, the job refuses). Outputs go to the private draft release
`djai-private-stems-listen-<version>-<UTC date>` (FLAC, `residual.json`, `LISTENING-SHEET.md`), never to the artifact or Git.
