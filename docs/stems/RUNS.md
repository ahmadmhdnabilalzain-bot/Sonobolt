# Stems runs on RunPod: the record

Sonobolt (code name DJAI). One line per dispatch of `.github/workflows/runpod-run.yml` that started a pod or was meant
to (DJAI-239: US$24 in total, at most US$6 a run; DJAI-297: finish stems first). Costs are the runner's estimate
(pod seconds x the pod's hourly rate + disk), not RunPod's bill; the balance column is what the next read-only run
printed. Outputs: the workflow artifact and, from 16 Nov 2026, a zip of the same text files as an asset of the private
draft release `djai-private-runpod-out` (`runpod-<job>-<run id>.zip`), readable where artifact storage is not.

| Date (UTC) | Run id | Job, mode | Card, US$/h | Cost (estimate) | Balance after | Result |
|---|---|---|---|---|---|---|
| 10 Nov 2026 19:39 | (no pod) | `stems-finetune-smoke`, paid | none in stock | 0.00 | 13.5936 | No card of the job's list in stock; nothing started |
| 10 Nov 2026 20:22 | 42894547087 | `stems-finetune-smoke`, paid, max 1.00 | NVIDIA L4, 0.59 | 0.5665 | about 13.03 | Workflow green but **not clean**: the licence-safe fetch got HTTP 500 from archive.org for the Arteshtorm packs (14 of 17 tracks complete; `arteshtorm-dull-jungle`, `arteshtorm-mirage-or-quantum`, `arteshtorm-baussea` incomplete), then Gate 0 crashed opening `ia-arteshtorm-baussea/Bass Pizzicato.ogg` (a file of an incomplete pack) and the entry still exited 0. From the job log: install, weights, preflight, sources and render started; whether the training settings and the resume check passed is in the artifact, which this session cannot open (artifact storage refused by its network). Fixed in the PR that adds this file: fetch retries with backoff and skips a failed pack with a count and reason, Gate 0 and the scoreboard's clips skip unreadable windows with a count, a required step that fails makes the entry and the workflow fail, and the outputs' summaries are printed into the job log |
| 16 Nov 2026 11:58-12:30 | 43862390156, 43862495609 | `stems-finetune-smoke`, paid | none at or under US$0.60/h | 0.00 | 13.0384 | Refused by the runner: no card of the job's list in stock; nothing started |
| 16 Nov 2026 12:35 | 43863204064 | `stems-finetune-smoke`, paid, max 1.00 | NVIDIA RTX PRO 4000 Blackwell, 0.57 | 0.4612 | 12.6119 (then 12.5863 after billing caught up) | **Clean pass** (status.json: no required step failed, nothing degraded). Licence-safe fetch 17 of 17 tracks; Gate 0 scored 17 of 17 windows: EDM n 13, median judge score 5.9, 11 below 7.5, 10 leaky windows (target leak present; `train: false` only because the anchor is void, which the DJAI-268 amendment replaces by the pilot); preflight max difference 9.8e-7; 30 steps at 3 s x 2 and 5.5 s x 1; resume round trip within 5e-4 in loss (GPU float noise), resume files 0.46 GB each |
| 16 Nov 2026 13:33-13:53 | 43875280399 ... 43879999632 | `listen-render` baseline, paid | none at or under US$0.60/h, or no capacity | 0.00 | 12.5863 | Refused (no stock, one stale baseline, one "no capacity" answer); nothing started |
| 16 Nov 2026 14:37 | 43880209779 | `listen-render` baseline, paid, max 1.00 | NVIDIA A40, 0.59 | 0.1250 | 12.4747 | Exit 0; 3 songs x 4 FLAC in the private draft release `djai-private-stems-listen-baseline-20261116`, but song 30's drums FLAC had 3862 clipped samples and its melody 23 (the separation peaks above the mix; 24-bit FLAC clips). Fixed by PR #297 (one common gain per song) |
| 16 Nov 2026 14:53 | 43890475162 | `eval-scoreboard`, paid, max 3.50 | NVIDIA A40, 0.59 | 0.0681 | 12.4008 | **Failed fast**: Zenodo answered HTTP 403 to the pod's MUSDB18-HQ download (the agent's session got 206 for the same URL); every later step failed and the job exited 1 after 4 minutes. Fixed by PR #298 (both Zenodo URLs, 6 rounds with waits; stop after a failed clips step) |
| 16 Nov 2026 15:40 | 43898781090 | `listen-render` baseline, paid, max 1.00 | NVIDIA A40, 0.59 | 0.1158 | 12.3122 | Exit 0. Same release, every asset replaced: song 30 lowered 3.45 dB on all four stems (drums peak 0.98, 0 clipped samples), residual -128.9 dB; songs 6 and 7 unchanged (0 dB, -123.6 and -127.0 dB) |
| 16 Nov 2026 15:59 | 43902457484 | `eval-scoreboard`, paid, max 3.50 | NVIDIA RTX A5000, 0.27 | 0.3669 | 11.9375 (runner reading after the run, may lag) | **Stopped after the clips step** (exit 1, as designed): MUSDB18-HQ came through this time (20 clips cut), but all 30 licence-safe tracks were skipped with `FileNotFoundError` because `eval_clips` never created the licence-safe root on a fresh pod. No model ran; no scoreboard number. Fixed by PR #306 |
| 16 Nov 2026 17:55-18:10 | 43923646808 (read-only), 43923739438 (paid, max 3.50), 43925488216 (read-only) | `eval-scoreboard` | none started | 0.00 | 11.9352 | **Not started.** The balance (GraphQL, api.runpod.io) read fine, but the runner's pod listing on RunPod's REST host `rest.runpod.io` failed on the GitHub runner with `socket.gaierror: Name or service not known` (DNS) three times in 15 minutes, so the read-only step failed and the paid step never ran. RunPod's status page showed all services operational at 18:08 UTC. The eval-scoreboard run moves to the local session (SCOREBOARD.md, next steps) |

**3 Dec 2026, RunPod sweep outage.** The hourly `RunPod sweep` failed 412 times from 16 Nov 16:21 UTC (`URLError: Name or service not known` on `rest.runpod.io`, the same DNS failure as the 16 Nov 18:00 entry above); no pod was checked for leaks in that time. Pods still delete themselves at the deadline in their name, so the sweep is a backstop; no leak is known, but none was ruled out either. `driver.py` now retries DNS failures, then lists and terminates through GraphQL (`api.runpod.io/graphql`) and fails once with `::error::` naming the host. Verified by unit tests only; the first real sweep on main after the merge is the test.

**3 Dec 2026, own 3-stem jobs added (no run yet, nothing spent).** `tools/runpod/jobs.json` now holds `own3-baseline` (R0 and
R0c in drums, bass, vocals and melody (rhythm = drums + bass) on the 15 held-out licence-safe tracks, estimate US$1-2, max_usd at most 2.50), `own3-surgery` (Mega53 v1.0.21 cut to the
Sonobolt 2-head start, US$0.2-0.5, at most 1.00), `own3-train` (version = stage f1 | f2 | d1, or f1-cont | f2-cont | d1-cont to resume the earlier dispatch's --out from the weights release; US$1-2, 2-4, 6-9 over several
dispatches, at most 4.00 a dispatch) and `own3-eval` (version = init | f1 | f2 | d1; US$0.3-0.6, at most 1.00). All use the
existing runner: read-only prints the plan, prices and balance without creating a pod; paid needs `max_usd` (hard cap 6.00),
the printed `baseline` balance and a dispatch from main; a pod is named `sonobolt-run-<job>-<deadline epoch>` and deletes itself
then, and the hourly sweep ends any that outlive it by an hour. Outputs: text and JSON to the artifact and the
`djai-private-runpod-out` zip; `own3_*.pt` weights only to the private draft release `djai-private-own3-weights-20261203`;
no audio (DJAI-037). **Data reachability, with the Zenodo 403 history in mind (16 Nov entry):** 5 of the 15 held-out tracks are
AlbumDB files on Zenodo, 9 are Internet Archive packs and 2 are Freesound previews. The workflow's `own3_eval.py reach`
step asks the three hosts for file lists from the runner (read-only reports, paid stops before a pod is created); the pod
repeats it, first prints Mega53's head names (`own3_eval.py heads`, stops if `drums`, `bass` or `vocal` is missing), fetches the 15 tracks in 3 rounds and stops with exit 4 before installing torch unless all 15 are complete and
sha256-checked (`OWN3_MIN_TRACKS`). The runner's network is not the pod's, so a pass on the runner is a warning that did not
fire, not a guarantee. `own3-train` and `own3-surgery` stop with exit 2 before the install when `tools/stemtrain/own3/train.py` or
`src/djai/lean/stems_sonobolt.py` (sessions T1b and T1a) is not in the shipped tree; the train job's command line follows PR #327's CLI and the surgery job's follows PR #329's (both taken from the coordinator's
reports of those PRs, neither run here); `own3_eval.py` loads checkpoints through `stems_sonobolt.load(ckpt, device)`.

**3 Dec 2026 23:31 UTC, `own3-baseline`, paid, max_usd 2.00 (run 47228072917): failed at pod creation, no pod, cost 0.00 by the runner's estimate** (balance 11.9352 before; not re-read after). Allow-list, balance, plan, head check and reachability (15 of 15, Zenodo included) passed; then `POST /pods` to `rest.runpod.io` failed DNS (3 tries), the runner stopped as designed (it tries no other card after a non-capacity create error), and cleanup listed 0 pods of ours. No baseline numbers. Same DNS failure as 16 Nov and the sweep outage. Fix in this branch: `create_pod` in `tools/runpod/runner.py` creates the pod through GraphQL (`podFindAndDeployOnDemand`) only when the REST host did not resolve. **The GraphQL field names are not yet tested against the live API**: the create reads the API's own schema first and sends nothing if a field is missing, and read-only runs print that check (`GraphQL create fallback: ...`).

### 2026-12-04 - own3-baseline run 47236478858: GraphQL create answered 400 (no pod, US$0)

- Log: REST `rest.runpod.io` did not resolve (3 tries) in this run and in 47236309129, 47228072917 and 47227744531, so on GitHub runners
  REST DNS failure is persistent (4 of 4 runs). The runner already falls back to GraphQL after the 3 tries (about 6 s lost).
- The 400 came from the first GraphQL call of the create, the introspection read (`__type`); the read-only run's "not checked,
  HTTPError" is the same call. The body was never logged, so the cause is **probable, not proven**: api.runpod.io refuses introspection.
  The mutation itself was never sent.
- Fix: `driver.gql` now raises `GqlError` with the HTTP status and the error messages and paths (never the key); introspection that
  answers an error is a warning and the create goes ahead, because RunPod validates the mutation itself and a rejected one creates
  no pod; the "create failed" line now carries the message. Read-only cannot validate the mutation without sending it: when
  introspection is not served the check says so (`ok: null`). Whether `podFindAndDeployOnDemand` and the field names are right is still untested on the live API.

