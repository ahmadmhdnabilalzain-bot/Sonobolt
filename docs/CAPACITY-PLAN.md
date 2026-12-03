# Capacity plan: 20 customers at once, each ordering a 4-hour mix, every order done in 2 x its length

3 December 2026. Design and arithmetic only: nothing here is built, deployed or run, and no paid run was made.

**Owner requirements (3 Dec 2026, verbatim) this plan answers**

1. "the app should be designed well to handle even 20 customers at the same time requested 4 hours mixes".
2. "target finish time is always double the requested length of audio. (4 hours mix should be completed in 8 hours max)". **The 2x rule: turnaround <= 2 x the requested audio length, from payment to the finished stream, for every order, including each of the 20 concurrent 4 h orders (8 h).** It also applies to Intros (2 x the total track length), stems and mastering.
3. "we wont keep options for the mixes. the mix should not exceed 2 minutes per track". One mode only: every track plays at most 2 minutes, so a 4 h mix needs at least 120 tracks. The old "Full songs" preset goes away (`pricing.PRESETS` still has it; removing it is a code change outside this plan).
4. "till we launch the app we stay on runpod. 3 days before launching, we do the switch to a uae based server". RunPod before launch (test and internal audio only); Azure UAE North (option b) from launch minus 3 days. **The UAE-only rule for customer audio applies from launch** (`docs/OPS-PER-USE.md`, 9 Nov 2026).

**How to read the numbers.** **[M]** measured in a file of this repo (cited). **[R]** read from code, a repo document or Microsoft Learn (cited). **[E]** estimate; the method is stated. **[U]** unverified: check before relying on it. Prices are the list prices recorded on 9 Nov 2026 in `docs/OPS-PER-USE.md`, in US dollars at AED 3.67; not re-read today. A 4 h mix sells for AED 396 = US$108 (AED 99 an hour, `web/pricing.py:38`).

## 0. Summary

1. **Today the app cannot do this.** One process, one worker thread, one global lock, one folder of `job.json` files (section 3). With 20 simultaneous 4 h orders at most 10 are accepted (`max_queue`=10); on a CPU server all are refused (stems would take about 300 h against 24 h); on a GPU server the one worker finishes 1 or 2 orders inside 24 h.
2. **One 4 h order is about 170 tracks and 11 to 20 hours of machine work** (section 1). Twenty at once is 212 to 394 machine-hours, 73 GPU-hours, about 2 TB of scratch disk. It only works split across many machines.
3. **The 8 h rule is feasible but tight.** One serial render is 3.2 to 4.6 h of the 8 h, and 28 minutes go to cold starts, stems transfer, deletion before "ready" and delivery. **Slack for stems and analysis of all 20 orders: 2.9 h as the render is built today; 4.1 to 5.2 h if the render is split into per-song deck tasks plus a short serial assembly** (section 5). A render that crashes at hour 3 and restarts cannot finish in 8 h (floor 5.1 h + 2.5 to 4.6 h); only a resumable, chunked render survives a retry. **Render chunking is therefore in the PR sequence as required** (PR 5 to 7).
4. **What the 8 h rule needs at the peak (170 tracks, 20 orders), with margin:** about 16 to 21 A5000-equivalent GPUs and 31 to 110 CPU lanes with chunking. That is **5 Azure H100 VMs (200 vCPU quota; request 240)** or **23 AWS UAE g5.2xlarge (184 vCPU; request 240)**. Azure A10 would need 21 VMs, 756 vCPU: unrealistic. Without chunking: 8 H100 (320; request 400).
5. **Cost** (compute, 170 tracks): about US$14 to 20 per order and US$274 to 392 for the 20 on Azure H100 (US$11 to 17 and US$226 to 344 on AWS UAE), 13 to 18% of the sale. Idle US$1 to 2 a month. A month of 20 such orders every day: US$8,200 to 11,800 (H100). RunPod would be US$7 to 13 per order but is not allowed for customer audio.
6. **If the Azure quota is not granted** the 8 h rule holds only for fewer simultaneous orders: with 3 H100 VMs, 13 (chunked) or 8 (as built) orders at once; with 2, 8 or 5. Admission control (section 6) refuses or re-times the rest. Microsoft publishes no approval time for GPU quota: self-service requests usually answer within minutes, the rest go to a support ticket (section 5.3). **File the request at least 6 weeks before launch.**
7. **Pre-launch on RunPod, switch to Azure UAE at launch minus 3 days by configuration alone** (section 7), with a runbook, a production guard that refuses every non-UAE provider, and the owner's go/no-go.
8. **Decisions left for the owner:** (A) when the 2x rule cannot be met: refuse the order or take it with a later ETA and the customer's consent (section 6; proposed default: refuse); (B) the smallest mix the 2x rule applies to, or a warm pool of about US$1,200 a month (section 5.5); (C) a mastering product spec; (D) spend approvals for the T-2 load test. Settled by the owner already: the 2x target, one mode, RunPod before launch.

## 1. The workload of one 4-hour order

### 1.1 What the order contains

Every track plays at most 2 minutes (`djedit.MAX_PLAY_S` = 120 s, `djedit.py:125`), so a 4 h mix has at least 120 tracks. The fitted length model is 85.6 s of mix per song plus 46 s [R] (`web/pricing.py:44-45`, 9 real renders, `docs/LENGTH-ESTIMATE.md`): (14,400 - 46) / 85.6 = **168 songs used**. The owner's reference case is 150 songs [R] `OPS-PER-USE.md`. **Stems and analysis run on every uploaded song before the planner drops any** (`pipeline.py`: `separate_stems`, `analyse`, then `plan_set`), so the work follows the **uploads** (limit 250, `settings.py: max_files`), not the songs used.

The plan sizes **170 tracks** (design point) and shows **120** (fewest) and **250** (upload limit) as the range. Average song 3.5 min is an assumption [E] (the one measured song is 3:54).

| | 120 tracks | **170 tracks (design)** | 250 tracks |
|---|---|---|---|
| Audio to separate | 420 min | **595 min** | 875 min |
| Upload, MP3 320 kbit/s [E: 8.4 MB per song] | 1.0 GB | **1.4 GB** | 2.1 GB |
| Upload, lossless [E: 37 MB per song] | 4.4 GB | 6.3 GB | 9.3 GB (over the 8 GB cap) |
| Mix file, 4 h MP3 | 576 MB [M] (8 h = 1.152 GB, `PROGRESS.md`) | same | same |

### 1.2 Stage by stage

"6-vCPU hours" are hours on the 6-vCPU pod or 22-thread PC the figures came from.

| Stage | Unit rate | Source | 120 | **170** | 250 |
|---|---|---|---|---|---|
| Upload, ClamAV, magic-byte check | per file, in the request | [R] `routes/orders.py:270-296` | unmeasured [U] | unmeasured [U] | unmeasured [U] |
| Probe, price, admission | ffprobe, 8 threads | [R] `orders.py:405-420` | seconds [E] | seconds [E] | seconds [E] |
| **Stems, GPU** (A5000, includes model load) | 0.37 min per audio min, one song | [M] `docs/GPU-TEST.md` | **2.59 GPU-h** | **3.67 GPU-h** | 5.40 GPU-h |
| Stems, CPU (the cascade) | 20 min per audio min measured for the launch recipe; the default is 1.5x | [M] 20; [E] 30, `stems_local.py:86-89` | 140 to 210 h | 198 to 298 h | 292 to 438 h |
| Per-song analysis, upgrade, structure, profile (CPU Whisper) | 243 + 17 + 9 + 5 = 274 s per song | [M] `PROGRESS.md`, "Step times of the `job` run" (3 songs) | 9.1 h | 12.9 h | 19.0 h |
| Same, Whisper and beats on the GPU | about 98 s per song | [E] extrapolated, `GPU-TEST.md` | 3.3 h | 4.6 h | 6.8 h |
| Planning (`plan_set`) | not measured at this size | [U] assumed | 0.14 h | 0.2 h | 0.3 h |
| **Render**, one round (`revise_rounds` = 0): per-song deck builds, then joins and master | 27 to 38 s per mix minute | [M] 122 s for a 270 s mix, 188 s for a 299 s mix, `PROGRESS.md`; scaled linearly to 240 min [E] | 1.8 to 2.5 h | 1.8 to 2.5 h | 1.8 to 2.5 h |
| Critic | 11 s per 5 mix minutes | [M] `PROGRESS.md`; linear [E] | 0.15 h | 0.15 h | 0.15 h |
| Verify, shape, deletion before "ready" | whole-mix passes about 13 min per 4 h | [M] 26 min per 8 h, `PROGRESS.md` | 0.2 h | 0.2 h | 0.2 h |

**One order on one machine, GPU-assisted** (GPU stems + analysis + plan + render + critic + verify; low: Whisper on the GPU and 27 s per render minute; high: CPU Whisper and 38 s): **120 tracks 8.1 to 14.7 h; 170 tracks 10.6 to 19.7 h; 250 tracks 14.6 to 27.6 h.** Cross-check: `GPU-TEST.md` extrapolates an 8 h, 220-song mix to 17 to 27 h on one A5000, so 4 h is 8.5 to 13.5 h.

| Kind of work at 170 tracks | Hours | Parallel? |
|---|---|---|
| GPU (stems) | 3.7 | yes, per song |
| Per-song CPU | 4.6 to 12.9 | yes, per song |
| Deck builds (the first part of the render) | a share **f** of the render, unmeasured [U]; assumed 50 to 80% | **yes, per song** (section 5.2) |
| Plan, assembly (joins, master, encode), critic, verify | the rest | **no: serial per order** |

### 1.3 Memory, disk, bandwidth of one order

| Item | Value | Source |
|---|---|---|
| Stems on disk | 320 to 430 MB per song: **170 tracks 54 to 73 GB** (120: 38 to 52; 250: 80 to 108) | [M] 3 songs, `jobs.py: DISK_PER_SONG` |
| Render scratch | 120 MB per mix minute = 29 GB per 240 min | [R] `jobs.py: DISK_PER_MIX_MINUTE` |
| **Peak disk per order** | **about 100 GB** at 170 tracks (60 at 120; 140 at 250) | [E] sum of the rows above and the upload |
| RAM, stems | 2.4 to 2.8 GB RAM; 7.9 GB VRAM at batch 4, 2.4 GB at batch 1 | [M] `GPU-TEST.md` |
| RAM, whole-mix passes | 1.5 GB private, 3.2 GB working set for an 8 h single-file render | [M] `PROGRESS.md`. A 170-song render holds more: unmeasured [U] |
| Container Apps replica ceiling | 4 vCPU and 8 GiB; 8 GiB of ephemeral disk above 1 vCPU | [R] Learn: Containers, Storage mounts |
| Stems moved to the assembly worker | 54 to 73 GB per order | [E]; free inside one Azure region [R] `OPS-PER-USE.md` |

**100 GB of scratch cannot live in a Container Apps replica's own 8 GiB disk**: it needs an Azure Files mount or a dedicated-profile VM disk.

## 2. Twenty orders at once (170 tracks each)

| Resource | Value | Method |
|---|---|---|
| Upload, MP3 / lossless | 28 GB / 126 GB | [E] 20 x 1.4 / 6.3 GB |
| Upload rate if all arrive within 30 min | 125 Mbit/s (MP3) | [E] |
| Scratch disk if all 20 run together | **about 2 TB** (1.2 at 120, 2.8 at 250) | [E] 20 x 100 GB |
| GPU time | **73 A5000-h** | [E] 20 x 3.67 |
| Per-song CPU | 93 to 258 6-vCPU-h | [E] |
| Plan, render, critic, verify | 48 to 62 6-vCPU-h | [E] 20 x (2.4 to 3.1) |
| Total machine-hours, one after another | **212 to 394 h** | [E] |
| Hashing before deletion | about 2 TB read | [E] `retention.prehash` hashes the whole job folder; at 400 MB/s per core about 1.4 core-hours from local disk, longer over SMB [U] |
| Mixes downloaded once | 11.5 GB | [E] |
| RAM, 20 renders at once | up to 160 GiB (20 x the 8 GiB ceiling) | [E] ceiling, not measured [U] |

## 3. What breaks today (found in the code)

Line numbers are on `main` at 49fd1f21.

| # | Bottleneck | Where | With 20 orders |
|---|---|---|---|
| 1 | **One worker thread, one job at a time** | `jobs.py:293` (`djai-worker`), `_worker` 566, `Dockerfile` `--workers 1` | 20 orders run in a line: 212 to 394 h |
| 2 | **Jobs age out while they wait** | `max_job_age_hours`=24 counts from `created_at`, queue included | At 10.6 to 19.7 h per order only 1 or 2 finish inside 24 h; the rest fail, invoices void |
| 3 | **Queue cap of 10** | `settings.py: max_queue`, `orders.py:265` | Orders 11 to 20 get 503. Admission is a count, not a time |
| 4 | **CPU stems refuse the order; GPU has no check** | `stems_local.py:89`, `pipeline.py: stems_overrun_hours`, `orders.py:386-396` | On CPU the limit is 0.9 x 24 h / 30 = 43 min of audio (12 songs). `stems_seconds` is None on a GPU, so **no admission check exists there** |
| 5 | **In-process queue** | `jobs.py:170` `queue.Queue`, `_pending` list | Nothing else can run a task |
| 6 | **Whole job record rewritten on every log line and stage tick** | `jobs.py:534` `_save`, `_log` 541, `_stage` 548 | Many writes a second; on SMB each is a round trip |
| 7 | **One global lock for everything** | `jobs.py:169`; `get` 465 deep-copies by JSON under it; `_save` and `retention.delete_songs` (`retention.py:198`) run under it | Every status poll, download check and submit waits for the worker's saves and for deleting 100 GB |
| 8 | **Process-wide state** | `_job_tmp` (`jobs.py:241`) edits `os.environ["TMPDIR"]`; `_own_tempdir`, `_own_numba_cache`, `sys.stdout` | A second job in one process overwrites the first: **more threads are not a fix; one process or container per task is** |
| 9 | **One process owns the data folder** | `worker.lock` (`jobs.py:184`) | A second replica refuses to start |
| 10 | **Stall guard kills the whole app** | `check_stall` (`jobs.py:266`) `os._exit(70)` after 7200 s silent | One silent job takes 20 sessions with it |
| 11 | **Render is one unresumable step** | `pipeline.py` resumes per-song stems and analysis, but `render` restarts; `MAX_ATTEMPTS`=2 | A crash in hour 3 costs 3 h; under the 2x rule a retry cannot fit |
| 12 | **Uploads go through the app** | `routes/orders.py`, `guards.py:111` | 28 GB through one 2-vCPU replica that also runs ClamAV; Container Apps idle request timeout defaults to 4 minutes [R] Learn: Ingress. The direct-to-Blob upload (`OPS-PER-USE.md` part B) is **not built** |
| 13 | **Disk check is a race** | `jobs.py:260` `disk_ok` | 20 uploads each see room and together overfill it |
| 14 | **Job table held in memory; scans under the lock** | `jobs.py:321` `_load_existing`, `jobs_for`, `job_for_token`, `backlog_audio_seconds` | Fine at 20; grows with every order ever made |
| 15 | **No fairness, no deadline order** | FIFO `queue.Queue`; `ACCOUNT_ACTIVE_JOBS`=2 (`orders.py:60`) | A customer with 250 uploads delays the others |
| 16 | **No ETA before payment; the clock starts at upload** | `queue_position` only after the job exists (`jobs.py:491`); `created_at` is set before payment | The 2x clock needs `paid_at` (`begin()`, `jobs.py:427`) |
| 17 | **GPU path unbuilt** | `infra/modules/gpu-worker.bicep` is a stub; no `worker_entry.py`, `launcher.py` | Stems on a GPU only if the web server has one |
| 18 | **Locks over SMB unproven** | `statefile.py`, `OPS-PER-USE.md` | More than one replica cannot rely on `flock` [U] |
| 19 | **Deletion is on the critical path** | `retention.delete_songs` then `_publish` (`jobs.py:769`): the mix is ready only after the songs are gone (Terms 9.1) | Hashing and deleting 100 GB counts in the 8 h |

Already helpful: per-song resume markers, the 24 h limit, idempotent deletion, hash-pinned stems, `JobManager(engine=...)` takes a fake engine (`tests/test_lean_web.py:53`), nothing shared between jobs (DJAI-064), and a **per-song deck cache** already in `cli.py:593` (`_disk_cached_deck`, used by the revise loop).

## 4. Architecture

Common skeleton (built once, section 8):

- **Web tier**: stateless API, sign-in, payment, status; several replicas; no engine imports.
- **Job store** instead of `job.json`: one small job record, one row per song, one event log; updates by ETag. Orders and invoices unchanged. A `job.json` snapshot is still written when a job ends so `tools/ops/backup.py` and the deletion evidence keep working.
- **Queue and tasks**: an order is a graph: `probe(song)` -> `stems(song)` [GPU] -> `analyse(song)` -> `plan` -> `build_decks(song range)` -> `assemble` -> `critic` -> `deliver`. Per-song and per-deck tasks run in parallel; `plan` starts when the count of finished songs equals the upload count.
- **Idempotent tasks**: key `(job, stage, song, input hash, recipe version)`; output committed with create-if-not-exists; a claim is a lease with heartbeat; a lost lease is retried (2 attempts, as today), then the order fails by the existing void-invoice path.
- **One process or container per task** (removes bottleneck 8).
- **Audio on object storage** (Blob, UAE North, write-once, 2-day lifecycle backstop, `infra/README.md`); scratch on a mount or VM disk; worker deletion receipts (`OPS-PER-USE.md`, "Audio store").
- **Fair scheduler**: next task by **earliest SLA deadline (`paid_at` + 2 x L)**, then round robin by account.
- **Admission control with the ETA before payment** (section 6).
- **GPU behind a `Launcher`** chosen by configuration (section 7).

### Option (a): Container Apps + queue + autoscaled CPU jobs + RunPod serverless GPU

CPU tasks on Container Apps (consumption profile, 4 vCPU / 8 GiB, event-driven on queue length); stems on a RunPod serverless endpoint (Secure Cloud 24 GB, min workers 0). **This is the pre-launch setup** (test audio only). **Forbidden for customer audio from launch** (UAE-only). Idle US$1 to 2 a month [E]. Stock is thin: "most cheap Secure cards read None at some point" [M] `GPU-TEST.md`; worker caps of a new account unknown [U]. Complexity high: two clouds; 54 to 73 GB of stems per order cross the internet unless analysis and decks run on the GPU side too.

### Option (b): same skeleton, GPU in the UAE (the launch setup)

CPU tasks as in (a). Stems on a GPU VM started for the work and deleted after, in the same region and storage account (stems pass through Blob for free). Candidates [R] `OPS-PER-USE.md`: Azure NC40ads **H100** US$9.98 an hour (real CUDA, quota hard); Azure NV36ads **A10** US$4.576 (CUDA on the vGPU unproven, Gate 0; 36 vCPU of quota each); **AWS me-central-1 g5.2xlarge** US$1.487 (A10G, 8 vCPU, a second account, still in the UAE). Boot to ready 5 to 8 min [E], unmeasured; 0.15 h billed per VM start. Idle US$1 to 2 a month with VMs created per order. A VM kept running costs US$3,340 (A10), US$7,285 (H100), US$1,086 (g5) a month: not as a rule.

### Option (c): all on RunPod workers (web on Azure)

One pod per order runs the whole job (the `GPU-TEST.md` path), nothing fanned out: **one order takes 10.6 to 19.7 h, so it cannot meet 8 h for a 170-track order** and is dropped for launch. Useful before launch for tests (cheapest: A5000 pod US$0.27 an hour [M]).

### 4.1 Cost per order and for the 20 (compute only)

CPU part: 4-vCPU / 8 GiB jobs at US$0.432 an hour [R] (`OPS-PER-USE.md` rates); CPU hours = the 6-vCPU hours x 1.5 [E]. GPU speed relative to an A5000: H100 4, A10 0.9, A10G 0.8 [E] `OPS-PER-USE.md`, not measured. Orchestration with chunking adds an estimated 10 to 20% to the CPU part [E] (task starts, downloads), not included.

| Option | **120 tracks** | **170 tracks (design)** | 250 tracks | 20 orders at 170 | Share of the sale (170) |
|---|---|---|---|---|---|
| (a) RunPod serverless GPU + ACA CPU | US$5.5 to 9.8 | **US$7.3 to 13.2** | US$10.1 to 18.4 | US$146 to 264 | 7 to 12% |
| (b) Azure H100 + ACA CPU | US$10.1 to 14.4 | **US$13.7 to 19.6** | US$19.5 to 27.9 | US$274 to 392 + US$7.5 start-ups | 13 to 18% |
| (b) AWS UAE g5 + ACA CPU | US$8.4 to 12.7 | **US$11.3 to 17.2** | US$16 to 24.4 | US$226 to 344 + US$5 | 10 to 16% |
| (b) Azure A10 + ACA CPU | US$16.8 to 21.1 | **US$23.2 to 29.1** | US$33.4 to 41.8 | US$464 to 582 + US$15 | 21 to 27% |
| (c) RunPod pod, whole job | US$2.2 to 4.0 | US$2.9 to 5.3 | US$4.0 to 7.5 | US$58 to 106 | 3 to 5% |

20 orders sell for US$2,158.

### 4.2 Monthly cost

| | Idle month | One 20-order burst (170) | A month of 20 such orders every day (600 orders) |
|---|---|---|---|
| (a) pre-launch | about US$1 to 2 [E] | US$146 to 264 | US$4,400 to 7,900 |
| (b) H100 | about US$1 to 2 | US$282 to 400 | US$8,200 to 11,800 |
| (b) AWS UAE | about US$1 to 2 | US$231 to 349 | US$6,800 to 10,300 |
| (b) A10 | about US$1 to 2 | US$479 to 597 | US$13,900 to 17,500 |

Idle: `OPS-PER-USE.md`'s US$0.75 to 1 for the existing design plus a Storage Queue and Table Storage billed per operation (cents; prices not read [U]). Container Apps free grants (180,000 vCPU-s, 360,000 GiB-s a month [R] Learn: Billing) are under one order. A month of 600 orders sells for about US$64,800.

## 5. The 2x rule: sizing, slack, render chunking, quota

**The clock.** Payment is `begin()` (`jobs.py:427`); the deadline is `paid_at + 2 x L`, stored on the job. "Finished" is `_publish` (`jobs.py:769`), after the songs are deleted (bottleneck 19).

### 5.1 Time budget of one 4 h order [E unless cited]

| Item | Time | Basis |
|---|---|---|
| GPU cold start (boot, driver image, weights) | 8 min | [R] `OPS-PER-USE.md` 5 to 8 min, unmeasured [U]; RunPod about 5 min [M] `GPU-TEST.md` |
| Container Apps job start and pick-up | 1 to 3 min | [U] |
| Moving 54 to 73 GB of stems to the assembly worker | about 10 min | 100 MB/s, unmeasured [U] |
| Deletion and hashing before "ready", 100 GB | about 5 min | SHA-256 at 400 MB/s, unmeasured [U] |
| Delivery (record, mail) | 2 to 5 min | |
| **Overhead** | **about 0.47 h** | 13 min fixed + 0.06 min per mix minute |
| Serial render path as built, 4 vCPU, slow end | **4.6 h** | 1.5 x (2.53 render + 0.2 plan + 0.15 critic + 0.2 verify) |
| **Slack for stems and analysis of all uploads** | **2.9 h** | 8 - 0.47 - 4.6 |

### 5.2 What shortens the serial render, and why it is needed

`cli.render_songs` (`cli.py:621-690`) first builds one **deck per song** (`build_deck`: stretch, intro, effects; independent per song apart from one small dependency, `prev_cue`, the cue fill that must differ from the previous song's, which the plan can assign up front), pages each to disk, and only then **assembles** (peak trims, the joins, the -3 dBTP master, encode: `mix/render.py`, `limiter.py`). The first part is parallel by nature; the second is serial; a per-song disk cache already exists (`_disk_cached_deck`, held in memory today, to be persisted). **What share f of the render is deck building is not measured [U]**; the plan assumes 50 to 80% and PR 5 measures it for free on this PC.

With the decks as tasks (a deck phase of 0.75 h wall, task starts included) the serial path becomes plan + deck phase + assembly + critic and verify:

| f (deck share) | Serial path | Slack for stems and analysis | Extra parallel CPU per order |
|---|---|---|---|
| none (as built) | 4.6 h | **2.9 h** | 0 |
| 50% | 3.5 h | **4.1 h** | 1.9 4-vCPU-h |
| 65% | 2.9 h | **4.6 h** | 2.5 |
| 80% | 2.3 h | **5.2 h** | 3.0 |

Other levers [E]: Whisper and beats on the GPU (per-song 274 s -> 98 s: halves the CPU lanes); an 8-vCPU assembly worker (0.75x, unmeasured); critic and verify overlapped with the encode (about 0.3 h). The render is already one round, so nothing is left to skip.

**Why chunking is required, not optional:** the floor as built is 0.47 + 4.6 = 5.1 h. One render failure and restart costs another 2.5 to 4.6 h: 7.6 to 9.7 h, past 8. With persisted decks a retry redoes one deck (about a minute) or the assembly (about 1 to 1.3 h) and fits. Chunking also cuts the GPUs needed by about a third (next section).

### 5.3 Workers and GPUs for 20 x 4 h in 8 h

Method [E]: GPU lanes = 20 x GPU-h per order x 1.15 (margin for retries and tails) / slack; CPU lanes (4 vCPU) = 20 x per-song CPU x 1.5 x 1.15 / slack; deck lanes = 20 x deck CPU x 1.15 / 0.75 h; assembly lanes 20. Peak vCPU = 4 x the largest lane count. (Arithmetic: section 12.)

| Case | Slack | GPU, A5000-equivalent | H100 VMs (40 vCPU) | g5.2xlarge (8 vCPU) | A10 NV36 (36 vCPU) | CPU lanes, per-song phase | Peak vCPU on Container Apps |
|---|---|---|---|---|---|---|---|
| **170, as built** | 2.9 h | 29.0 | **8** (320) | 37 (296) | 33 (1,188) | 55 to 154 | 220 to 614 |
| **170, chunked, f = 50%** | 4.1 h | 20.8 | **6** (240) | 27 (216) | 24 (864) | 39 to 110 | 233 to 440 |
| **170, chunked, f = 65%** | 4.6 h | 18.2 | **5** (200) | 23 (184) | 21 (756) | 35 to 96 | 303 to 386 |
| **170, chunked, f = 80%** | 5.2 h | 16.2 | **5** (200) | 21 (168) | 19 (684) | 31 to 86 | 373 |
| 120 tracks, chunked 65% | 4.6 h | 12.9 | 4 (160) | 17 (136) | 15 (540) | 24 to 68 | 303 |
| 250 tracks, chunked 65% | 4.6 h | 26.8 | 7 (280) | 34 (272) | 30 (1,080) | 51 to 142 | 303 to 568 |

**Quota to request, 20% headroom over the chunked case [U, all]:**

- **Azure H100 (NCads H100 v5 family), UAE North: 240 vCPU** (6 VMs); 400 if the render stays unchunked. Hard to get.
- **AWS G family, me-central-1: 240 vCPU** (30 g5.2xlarge). Default 0; "AWS raises quotas automatically with use" [R] `OPS-PER-USE.md`. The easier request; needs a second account.
- **Container Apps consumption cores, per environment: 400** chunked (640 as built) [R] Learn: Quotas.
- Azure A10 NV36: 756 to 1,188 vCPU: unrealistic.

**How long does Azure take?** Microsoft Learn: a self-service VM-family request "usually happens within a few minutes"; if it is not fulfilled a support request follows, and **no approval time is published** (a Batch page says "a few minutes up to two business days"). GPU families start at 0 on new pay-as-you-go subscriptions, only paid subscriptions can ask, and Microsoft Q&A threads show requests that need manual review or are declined for capacity [R] Learn: Increase VM-family vCPU quotas; Quickstart: request a quota increase; Q&A. **Planning figure: minutes if auto-approved, otherwise days to weeks, and a decline is possible [U]. File at least 6 weeks before launch, ask for H100 and the A10 sizes in the same ticket, and open the AWS account and request in parallel.**

**If the quota is not granted:**

1. Take the fallback ladder, each rung a configuration change (section 7): AWS UAE g5 (usually the easier request) -> fewer VMs.
2. With fewer GPUs the 8 h rule holds for fewer concurrent orders. Concurrent 170-track orders that hold 8 h [E]:

| H100 VMs | Quota | Chunked (f = 65%) | As built |
|---|---|---|---|
| 2 | 80 vCPU | 8 | 5 |
| 3 | 120 | 13 | 8 |
| 4 | 160 | 17 | 11 |
| 5 | 200 | 21 | 13 |

3. Admission control (section 6) refuses, or re-times with consent, every order beyond that number. **The 2x rule is never silently broken.** A smaller quota only lowers how many orders fit at once.
4. CPU stems are not a fallback: 30 min per audio min.

### 5.4 Autoscaling in time

- A controller tick every 30 s: `desired_gpu = ceil(sum over open orders of remaining GPU-h / the order's slack)`, slack = time to its deadline minus its serial path and overhead; likewise CPU lanes and deck lanes. It starts the whole burst's lanes at the first payment, not one per task; scale-down after 10 idle minutes (the hour is billed anyway on VMs).
- **Cold start is inside the budget** (8 min is 1.7% of 8 h and is in the 0.47 h overhead), and the ETA of an order includes the boot of any lane it needs that is not running.
- Container Apps job executions are event-driven on queue length with `maxExecutions` from section 5.3; their start is seconds to a few minutes [U].
- A refused start (quota) raises `capacity_short`; admission stops accepting beyond what is running or startable.
- A known burst can pre-warm lanes on a schedule (the owner's call; costs the hour price of each lane).

### 5.5 Small orders

The serial path alone is 0.81 to 1.09 x L (render) plus plan, critic and verify, so what is left for everything else is under L. Smallest mix that holds 2 x L, [E] from L >= (fixed + longest per-song path) / (1.94 - serial share), longest per-song path 3 to 6 min at full fan-out:

| Provisioning | Fixed delay | Smallest mix meeting 2 x L |
|---|---|---|
| Scale to zero | about 13 min | **14 to 22 min** |
| Warm GPU and warm CPU worker, always on | about 4 min | **6 to 12 min** |
| Any | | below about 6 min: not possible with this engine (a 1-minute mix would have 2 minutes) |

Warm pool per month [E: price x 730 h]: a warm 4-vCPU / 8 GiB replica about US$95 idle (US$315 busy); a warm GPU: AWS g5.2xlarge US$1,086, Azure A10 US$3,340, H100 US$7,285. **Owner decision:** apply the 2x rule from a minimum length (for example "2 x L, never less than 30 minutes"), or pay for the warm pool. The plan does not invent the floor.

## 6. Admission control: enforcing the 2x ETA

At the quote, before payment, the server simulates the schedule (earliest deadline first, deadline `paid_at + 2 x L`) on the lanes running now plus the lanes the autoscaler may start (capped at the quotas actually granted, with their cold-start delay) and predicts a finish F for the new order and for every accepted order.

1. **Accept** when F <= 0.9 x 2L for the new order **and** every accepted order still meets its deadline. Show F rounded up as the ETA in the quote and on the job page.
2. **Proposed default when it cannot be met: refuse.** 503 with `Retry-After` and "the next start we can promise is about HH:MM". Nothing is held or charged. This is the reading of "always".
3. **Alternative for the owner: accept with a later ETA, by consent.** The page says "this order will take about X h, not 2 x" and the customer ticks it before paying, up to the 24 h platform-failure line (`settings.py: MAX_JOB_AGE_LIMIT_H`). Needs Terms wording on what a late order is owed (a discount, a refund). Setting: `DJAI_ADMISSION=strict|offer`.
4. A quote is not a reservation: capacity is held softly for the checkout window (a setting, 15 min) and **re-checked at payment** (`begin()`); if it is gone, the card hold is released and the customer told, so the clock never starts on an order that would miss.
5. L for admission is the quote's hold length (estimate + 10%); the SLA is judged on the delivered length. Uploads count (stems run on all of them): the quote also uses the upload count, so 250 uploads for a 4 h mix are priced in lanes, not ignored.
6. The same simulation replaces `max_queue` and generalises `stems_overrun_hours` (which has no answer on a GPU, bottleneck 4). An alert fires when a running order's predicted finish passes its deadline.

**Owner decides: strict (refuse) or offer (later ETA).**

## 7. Pre-launch on RunPod, the T-3 switch to Azure UAE North

**Before launch** (development, load tests, internal and test audio only) the GPU launcher runs RunPod. **At launch minus 3 days** it runs Azure UAE North (option b). **The switch is a configuration change, no code change.** From launch, UAE-only applies.

### 7.1 The launcher is configuration

All three providers (`runpod`, `azure`, `aws`) ship in code with PR 12; the choice and every number that differs are settings:

| Setting | RunPod (pre-launch) | Azure (launch) |
|---|---|---|
| `DJAI_GPU_PROVIDER` | `runpod` | `azure` (or `aws`) |
| `DJAI_GPU_REGION` | the pod's data centre | `uaenorth` (`me-central-1` for AWS) |
| `DJAI_GPU_SIZE` | A5000 24 GB | `Standard_NC40ads_H100_v5` |
| `DJAI_GPU_SPEED` (x A5000), `DJAI_GPU_BOOT_S`, `DJAI_GPU_MAX_LANES` | 1, about 300, per-account cap | 4, about 480, granted quota / 40 |
| `DJAI_BLOB_ACCOUNT` and audio container | the test storage account | the UAE audio account |
| Worker image tag | the same image on both | the same image |

Workers always read and write audio through object-store URLs (SAS links), never through a provider-specific disk, so the same worker code runs on both. `capacity.py` (admission, ETA, autoscale) reads the speed, boot and lane settings, so ETAs and quotes change with the switch by themselves.

### 7.2 The production guard (UAE-only from launch)

`launcher.validate(settings)` runs at start-up and before every start:

- With `DJAI_PRODUCTION=1` the provider must be in `{azure, aws}` and the region in `{uaenorth, me-central-1}`; anything else **refuses to start** (not a warning).
- With `DJAI_PRODUCTION=1`, `RUNPOD_API_KEY` present in the environment also refuses to start.
- A unit test per provider and region, and a test that the fake provider is refused in production.
- `DJAI_PRODUCTION=1` is set **at the switch (T-3)**, so the guard is on before any customer exists. That needs the owner's B10 values (`settings.py: owner_values_missing`, `app.refuse_unready_production`) filled in by T-3.

### 7.3 Lead-time items, to pull forward

| Item | Lead time | When |
|---|---|---|
| **Azure GPU quota** (H100 and A10 families, UAE North) and Container Apps cores | minutes to weeks, a decline is possible (5.3) | **file 6+ weeks before launch** |
| AWS account and G-family quota (the fallback) | days | in parallel, same week |
| Gate 0 (`OPS-PER-USE.md`): CUDA on the Azure GPU, boot time, SMB locks | needs the quota first | as soon as any GPU quota is granted |
| Bicep and the launch infra (workers, queue, store, GPU template, autoscale), `what-if` dry-run | weeks; the Azure OIDC fix on the owner's PC is pending [R] `infra/README.md` | dry-run **at least 2 weeks** before T-3 |
| The 4 h render measurement (time, RAM, f) | days | as soon as PR 5 lands |
| Model weights in the UAE Blob account (4.4 GB) | hours | before T-3 |
| Legal rows for the UAE-only wording (`OPS-PER-USE.md`, "Legal documents") | the owner's | before launch |

### 7.4 T-3 switch runbook (checklist; the owner's go/no-go at the end)

**Before T-3 (done):** quota granted and recorded; infra `what-if` clean; the PRs of section 8 merged; the CI synthetic load test green; RunPod is the only GPU traffic so far.

**T-3 days, morning**
1. Deploy the infra (`azure-deploy.yml`, then `infra/check-audio-store.sh`, which fails the deploy if any audio-store setting differs).
2. Flip the configuration: `DJAI_GPU_PROVIDER=azure`, region, size, speed, lanes, blob account, `DJAI_PRODUCTION=1`; remove `RUNPOD_API_KEY` from the production secrets.
3. The start-up guard passes (7.2); `/health` ok; admission reports the new capacity.

**T-3 days, afternoon: smoke tests on Azure**
4. One 3-song order on test audio end to end (upload, GPU stems, analysis, plan, decks, assembly, critic, deliver); GPU boot time and stems rate recorded; the guard test that a RunPod setting is refused.
5. A kill test: stop a worker in the middle of a deck task and in the assembly; both resume.

**T-2 days: the 20 x 4 h load test on Azure**
6. Infra load test: 20 orders of 4 h shape, **fake engine** (scaled sleeps), real queue, store, autoscaler and **real GPU VM starts** (a one-minute real stems job per lane). It asserts every order within 2 x its length on the simulated clock, quota held, no output made twice. Cost about US$50 to 80 [E: 5 H100 VMs for about 1 h plus CPU].
7. The owner may add **one real 4 h order on test audio** (about US$14 to 20, 8 h) to replace the [E] rows of section 1 with a measurement.

**T-1 day: residency and rollback**
8. **Data-residency check** (no customer audio leaves the UAE after the switch): every storage account, VM, job and queue in `uaenorth` (or `me-central-1`); the audio-store settings export of `OPS-PER-USE.md`; the worker network policy allows only the UAE storage and the queue; no RunPod host in the egress allow list; logs hold ids and counts only; weights come from the UAE blob; uploads go straight to Blob (Cloudflare proxies the web pages, not the audio; its request-body limit is a second reason [U]); the self-audit runs clean.
9. **Rollback rehearsal.** Before launch (test audio only): set `DJAI_GPU_PROVIDER=runpod` again and re-run step 4. **After launch RunPod is not a rollback**: rollback is `DJAI_GPU_PROVIDER=aws` (the standing fallback) or closing admission (`DJAI_ADMISSION=closed`: new orders refused, running orders finish).

**T-0: the owner's go / no-go**
10. The owner reads: quota granted and sized for the 8 h rule, the load-test result, the residency check, the rollback rehearsal and the cost to date, and says go or no-go. No launch without the go.

## 8. Recommendation and PR sequence

**Recommended:** the skeleton of section 4; option (b) at launch (Azure H100, else AWS UAE g5, else Azure A10 only if Gate 0 passes and about 760 vCPU is granted); RunPod before launch behind the same launcher; **the render split into per-song deck tasks and a short serial assembly** (PR 5 to 7). **Cost** at 170 tracks: US$14 to 20 per order and US$274 to 392 for the 20 on H100 (US$11 to 17 and US$226 to 344 on AWS UAE); idle US$1 to 2 a month. **Turnaround at peak:** every one of the 20 within 8 h by construction, with 4.1 to 5.2 h of slack for the song work when chunked (2.9 h as built).

Small PRs, each testable; branch `claude/...`, draft PR, CI green, merged by the coordinator.

| # | PR | Files (new unless noted) | Test | Size |
|---|---|---|---|---|
| 1 | **Load-test harness and baseline** | `tests/test_lean_web_capacity.py`, `tests/loadsim.py` (simulated clock, fake engine with scaled sleeps) | 20 x 170 synthetic songs through today's `JobManager`: asserts the section 3 numbers as the "before" | S |
| 2 | **Queue abstraction and fair scheduler** | `web/taskqueue.py` (`put / claim(kinds, lease_s) / heartbeat / complete / fail`, `FileQueue`), `web/scheduler.py` (earliest SLA deadline, round robin by account); `paid_at`, `sla_deadline` on the job | Scheduler and lease-expiry units; harness shows no account starved | M |
| 3 | **Job store** | `web/jobstore.py` (`JobStore`, `FileJobStore`: job, song rows, event log, ETag); `jobs.py` through it; a per-job lock replaces the global one for polls | Existing suite unchanged; concurrent writers; poll latency flat while a job saves | M-L |
| 4 | **Idempotent stage tasks** | `web/tasks.py` (task keys, commit-if-absent outputs, fan-in), `pipeline.py` split into per-song and whole-order tasks, still one process | Kill at each stage and resume with no repeated stems; duplicate delivery gives one output | L |
| 5 | **Render measurement** | `tools/qa/render_split.py` (free, this PC or CI): time `build_deck` against the assembly on a 10-song set | Gives **f**; if f < 40% the slack table is redone before PR 6 | S |
| 6 | **Decks as tasks** | `cli.py`: `build_decks(songs[i:j])` writing the paged deck and its record to the store; a persisted deck manifest replacing the in-memory `cache`; `prev_cue` assigned from the plan | The split render equals the monolithic render (golden sound lock; sample-level tolerance on a fixture); a retried deck task gives the same output | L |
| 7 | **Assembly task** | `cli.py: assemble(decks)` (peak trims, joins, master, encode), resumable from the manifest | Kill during the assembly: it resumes without rebuilding decks | M |
| 8 | **Worker process split** | `web/worker_entry.py` (one task per process), web without the engine, no `worker.lock`, no `os.environ` edits; `deploy/Dockerfile.worker` | Two web replicas on one store; a stalled task no longer exits the web process | L |
| 9 | **Admission control and ETA** | `web/capacity.py` (lanes, rates, quotas from settings; EDF simulation), `DJAI_ADMISSION=strict\|offer\|closed`, `routes/public.py`, `routes/orders.py` (ETA in the quote, re-check at `begin()`); retires `max_queue` | Harness: the order beyond capacity is refused with `Retry-After`; an accepted order's finish within 20% of its ETA | M |
| 10 | **Direct-to-Blob upload** (`OPS-PER-USE.md` part B) | `web/blobstore.py`, `routes/orders.py`, `guards.py`, `site-v3/src/create/**` | Fake blob store: 20 x 170 uploads without the app holding the bytes | L (planned) |
| 11 | **Azure Queue and Table adapters** | `web/taskqueue_azure.py`, `web/jobstore_azure.py` | Azurite in CI; PR 2 and 3 contract tests against both | M |
| 12 | **GPU launcher, guard and autoscale controller** | `web/launcher.py` (`runpod`, `azure`, `aws`, `fake`; `validate` of 7.2), `web/autoscale.py` (the 30 s controller, `capacity_short`), receipts | Fake provider in CI; guard tests; the real RunPod run is a manual workflow on test audio only | L |
| 13 | **Autoscale infra** | `infra/modules/apps.bicep`, `workers.bicep`: event-driven jobs per kind with `maxExecutions` from 5.3, scratch mount, optional warm pool, quota notes | `infra-check` compiles it | M |
| 14 | **20 x 4 h synthetic load test in CI** | extends PR 1: 20 orders x 170 tracks (and 120 and 250), Intros, stems and small-mix orders, fake engine at the section 1.2 rates on a simulated clock, fake launcher with 8-minute boots, injected kills | Passes when **every order finishes within 2 x its length from payment (the 20 x 4 h within 8 h)** at the lanes of 5.3; an order predicted to miss is refused (strict) or flagged (offer); no output made twice; fairness; ETA error under 20%; 100 status polls under a latency bound. **No paid GPU, no audio** | M |
| 15 | **T-3 runbook as a file** | `docs/T3-SWITCH.md` (section 7.4 with commands), `infra/` residency check script | Dry run of the commands on a test resource group | S |

Order: 1 -> 2 -> 3 -> 4 -> 8; 5 now (free, no dependencies); 6 and 7 after 4 and 5; 9 beside 8; 10 any time after 3; 11 after 2 and 3; 12 after 8; 13 after 11 and 12; 14 grows with every PR and lands complete last; 15 two weeks before T-3.

## 9. The 2x rule for the other products

| Product | Work per track of length t | Critical path of one track | What the rule needs |
|---|---|---|---|
| **Sonobolt Intros** (AED 5 a track; 1 to 10 min, `INTROS-PRODUCT.md` on PR #324) | stems 0.37 t on a GPU; analysis, words and intro render about 1.4 t on 4 vCPUs [E: "about 5 minutes" for 3.5 min, unmeasured there] | 1.8 t + fixed delay | SLA is 2 x the sum of the tracks. Tracks are independent, so **an order of N tracks needs about 0.2 GPU lanes and 0.7 CPU lanes at any N**: 20 concurrent orders need about 4 GPUs and 15 CPU lanes. A single 3.5-minute track has 7 minutes against 6.3 minutes of work: it fails even warm (4 min fixed) unless Whisper runs on the GPU (about 1.6 min per track [E]). Meets the rule from about 2 tracks warm, 3 cold |
| **Stems** | 0.37 t on a GPU plus packing | 0.37 t + fixed | Easy at size (0.19 GPU lane per concurrent order); one short track needs a warm GPU (4 min fixed fits, 13 min cold does not) |
| **Mastering** | not built or measured in this repo | unknown | **Cannot be sized.** It meets the rule on one lane if it runs at no more than about 1.5 x real time after the fixed delay: the rate must be measured |

## 10. Decisions

**Settled by the owner:** the 2x rule; one mode with at most 2 minutes per track; RunPod before launch, Azure UAE from T-3; UAE-only from launch.

**Open for the owner:**

1. **When the 2x rule cannot be met: refuse (proposed default) or accept with a later ETA and the customer's consent** (section 6).
2. **The smallest mix the 2x rule applies to**, or a warm pool of about US$1,200 a month (AWS) to US$7,400 (H100) (section 5.5).
3. **A mastering product spec** so its rate can be measured.
4. **Spend approvals** when the time comes: the T-2 infra load test (about US$50 to 80) and an optional real 4 h order on test audio (about US$14 to 20).

## 11. Unmeasured; measure before relying on this

- **f**, the deck share of the render (PR 5), and a real 4 h render: time and RAM (the 3.2 GB figure is an 8 h single-file render); planning at 170 songs.
- Upload plus ClamAV plus hashing throughput of one replica; Container Apps ingress for a 600 MB to 1.4 GB request.
- The CPU stems rate of the default cascade end to end (30 is an estimate).
- GPU boot and job-start times; stems transfer speed (60 GB); deletion and hash time of 100 GB.
- CUDA on the Azure A10 vGPU; every quota (GPU, Container Apps cores, AWS G); RunPod serverless caps and stock.
- Average song length (3.5 min assumed); the real mix of MP3 and lossless; how many uploads exceed the songs used.
- Intros per-track CPU time; the mastering rate.
- Azure Files throughput for 100 GB scratch folders; `flock` over SMB across replicas.
- Storage Queue, Table Storage and Blob prices (cents; not read).

## 12. Arithmetic

- Songs used: (14,400 - 46) / 85.6 = 167.7. Audio min = 3.5 x tracks. Stems GPU h = audio min x 0.37 / 60 (170 tracks: 595 x 0.37 / 60 = 3.67).
- Per-song CPU = tracks x (98 to 274 s) / 3600 (170: 4.6 to 12.9 h). Render = 240 min x (27 to 38 s) / 60 = 1.8 to 2.5 h. Critic 528 s. Verify 0.2 h. Planning 0.14 / 0.2 / 0.3 h.
- CPU cost = 6-vCPU hours x 1.5 x US$0.432. GPU cost = A5000-h / relative speed x price: H100 3.67 / 4 x 9.98 = 9.16; g5 3.67 / 0.8 x 1.487 = 6.82; A10 3.67 / 0.9 x 4.576 = 18.66; RunPod serverless 3.67 x 0.75 = 2.75.
- Slack = 8 - 0.47 - serial path (4.6 as built; chunked: plan 0.3 + decks 0.75 + (1 - f) x 3.8 + critic and verify 0.5). GPU lanes = 20 x 3.67 x 1.15 / slack; at slack 4.6 h: 18.3 A5000-equivalent, / 4 = 4.6, so 5 H100.
- Orders that fit on G H100 VMs: G x 4 x slack / (1.15 x 3.67) (G = 3, slack 4.6: 13.2).
- Warm replica idle: (4 + 8) x US$0.000003 x 2.63 M s = US$95. Revenue: 4 h x AED 99 = AED 396 = US$107.9.
