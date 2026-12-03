# Capacity plan: 20 customers at once, each ordering a 4-hour mix

3 December 2026. Design and arithmetic only: nothing here is built, deployed or run, and no paid run was made.
Owner requirement (3 Dec 2026, verbatim): "the app should be designed well to handle even 20 customers at the same time requested 4 hours mixes".

**How to read the numbers.** Every figure carries a tag.

- **[M]** measured, in a file of this repo (cited).
- **[R]** read from code or a document of this repo or from Microsoft Learn (cited).
- **[E]** estimate; the method is stated beside it.
- **[U]** unverified: a fact someone must check before it is relied on.

Prices are the list prices the repo recorded on 9 Nov 2026 (`docs/OPS-PER-USE.md`) in US dollars at AED 3.67 per dollar; they were not re-read today. A 4 h mix sells for AED 396 = US$108 (AED 99 per hour, `web/pricing.py:38`).

## 0. Summary for the owner

1. **Today the app cannot do this.** One process, one worker thread, one global lock, one folder of `job.json` files (section 2). With 20 simultaneous 4 h orders: at most 10 are accepted (`max_queue`=10), the rest get "mixer is busy"; on a CPU server every one is refused before payment (stems would take 122 h against the 24 h limit); on a GPU server the single worker finishes about 2 to 4 orders inside the 24 h limit and the rest fail with a void invoice.
2. **One 4 h order is about 6 to 10 hours of work for one machine** (70 songs, Full songs) **and 10 to 20 hours for a DJ-edit mix** (168 songs) (section 1). Twenty at once is 114 to 196 machine-hours (Full songs). That is only possible if the work is split across many machines: stems on GPUs, per-song analysis in parallel, one render per order.
3. **The fastest any order can finish is about 3.5 to 4.5 hours**, however much is spent, because one render of a 4 h mix is a single serial job (section 5).
4. **In a pay-per-use design, speed costs quota and start-up overhead, not a proportional bill.** The compute per order is about the same whether the 20 orders finish in 24 h or in 6 h. Being fast needs many GPUs and CPU cores at once; the limit is whether the cloud grants that quota.
5. **Recommendation: option (b), Azure UAE North with the queue-and-worker skeleton that options (a) and (c) share** (section 4). It keeps customer audio in the UAE as the owner decided on 9 Nov. Cost per 4 h Full-songs order about US$7 to 14 of compute (US$24 to 29 for a DJ-edit mix on an A10), 6 to 13% of the sale for Full songs. Idle cost stays about US$1 to 2 a month.
6. **Decisions only the owner can make:** (A) the turnaround target, with what it costs (section 6); (B) whether customer audio may go to RunPod, which is the cheapest and fastest route and is forbidden today.

## 1. The workload of one 4-hour order

### 1.1 What a 4 h order contains

| | A. Full songs | B. DJ edit |
|---|---|---|
| Songs in the mix | about 70 [E: 240 min / 3.5 min each] | about 168 [R: `(14400 - 46 s) / 85.6 s`, `web/pricing.py:44-45`, fitted on 9 real renders, `docs/LENGTH-ESTIMATE.md`] |
| Songs uploaded | 60 to 80 (the brief). Matches A only: 70 songs fill 4 h of Full songs | at least 168; the owner's reference case is 150 songs [R: `docs/OPS-PER-USE.md`] |
| Audio to separate | 245 min [E: 70 x 3.5] | 588 min [E: 168 x 3.5] |
| Upload size, MP3 320 kbit/s | 0.59 GB [E: 8.4 MB per 3.5 min] | 1.41 GB |
| Upload size, lossless WAV | 2.6 GB [E: 37 MB per song] | 6.2 GB (cap 8 GB, `settings.py: max_total_mb`) |
| Mix file | 576 MB MP3 [M: 8 h = 1.152 GB, `docs/PROGRESS.md`] | same |

The 3.5 minutes per song is an assumption (the 3:54 test song of `docs/GPU-TEST.md` is the only measured one). A 60 to 80 song upload cannot make a 4 h DJ-edit mix: `pricing` counts 85.6 s of mix per song, so 70 songs give about 100 minutes. The quote the customer sees would say so. The plan below sizes **A as the main case** (it matches the brief) and **B as the stress case**.

### 1.2 Stage by stage

Unit rates and where they come from. "6-vCPU hours" are hours on the 6-vCPU pod / 22-thread shared PC the figures were taken on.

| Stage | Unit rate | Source | A: 70 songs | B: 168 songs |
|---|---|---|---|---|
| Upload and scan | ClamAV, SHA-256, magic-byte check per file in the request | [R] `routes/orders.py:270-296` | not measured [U] | not measured [U] |
| Probe, price, admission | ffprobe, 8 threads | [R] `routes/orders.py:405-420` | seconds [E] | seconds [E] |
| **Stems, GPU** (RTX A5000, includes model load) | 0.37 min per audio min, one song | [M] `docs/GPU-TEST.md` | **1.51 GPU-h** | **3.63 GPU-h** |
| Stems, GPU (RTX 2000 Ada) | 0.75 | [M] same | 3.06 GPU-h | 7.35 GPU-h |
| **Stems, CPU** | 20 min per audio min, launch recipe; the default "cascade" is 1.5x, so 30 | [M] 20: `GPU-TEST.md`; [E] 30: `stems_local.py:86-89`, not timed end to end | 82 to 122 CPU-h | 196 to 294 CPU-h |
| Per-song analysis, upgrade, structure, profile (CPU Whisper) | 243 + 17 + 9 + 5 = 274 s per song | [M] `PROGRESS.md` "Step times of the `job` run", 3 songs | 5.3 h | 12.8 h |
| Same, Whisper and beats on the GPU | about 98 s per song | [E] extrapolated in `GPU-TEST.md` from pod timings | 1.9 h | 4.6 h |
| Planning (`plan_set`) | not measured at this size | [U] | assumed 0.1 h | assumed 0.2 h |
| **Render**, one round (`revise_rounds`=0) | 27 to 38 s per mix minute | [M] 122 s for a 270 s mix and 188 s for a 299 s mix, `PROGRESS.md`; scaled linearly to 240 min [E] | 1.8 to 2.5 h | 1.8 to 2.5 h |
| Critic | 11 s per 5 mix minutes | [M] `PROGRESS.md`; linear [E] | 0.15 h | 0.15 h |
| Verify, shape, deliver, delete songs | whole-mix passes about 13 min per 4 h | [M] 26 min per 8 h, `PROGRESS.md` | 0.2 h | 0.2 h |
| Store | 576 MB to the audio store | [E] | seconds | seconds |

**Sum for one order on one machine, GPU-assisted:** A **5.7 to 9.8 h**, B **10.5 to 19.5 h** (low: Whisper on the GPU and 27 s per render minute; high: CPU Whisper and 38 s). A cross-check: `GPU-TEST.md` extrapolates an 8 h, 220-song DJ mix to 17 to 27 h on one A5000 pod, so a 4 h one is 8.5 to 13.5 h, in the same range as B.

The work splits into three kinds:

| Kind | A | B | Can it run in parallel? |
|---|---|---|---|
| GPU (stems) | 1.5 h | 3.6 h | Yes, per song |
| Per-song CPU | 1.9 to 5.3 h | 4.6 to 12.8 h | Yes, per song |
| Whole-mix CPU (plan, render, critic, verify) | 2.3 to 3.0 h (6 vCPU) | 2.3 to 3.0 h + planning | **No: one serial job per order** |

### 1.3 Memory, disk, bandwidth of one order

| Item | Value | Source |
|---|---|---|
| Stems on disk | 320 to 430 MB per song: **A 22 to 30 GB, B 54 to 72 GB** | [M] 3 songs, 5 Nov job (`jobs.py: DISK_PER_SONG`) |
| Render scratch | 120 MB per mix minute: 29 GB for 240 min | [R] `jobs.py: DISK_PER_MIX_MINUTE` |
| Peak disk per order | **A about 60 GB, B about 100 GB** (uploads, stems, scratch) | [E] sum; the code's own check asks 78 GB free for A (`DISK_PER_UPLOAD_BYTE`=30) |
| RAM, stems | 2.4 to 2.8 GB RAM; 7.9 GB VRAM at batch 4, 2.4 GB at batch 1 | [M] `GPU-TEST.md` |
| RAM, whole-mix passes | 1.5 GB private, 3.2 GB working set for an 8 h single-file render | [M] `PROGRESS.md`. A real 70- or 168-song render holds more songs open: not measured [U] |
| Per-container ceiling on Azure Container Apps | 4 vCPU and 8 GiB at most; 8 GiB of ephemeral disk per replica above 1 vCPU | [R] Microsoft Learn: Containers in Container Apps, Storage mounts |
| Stems moved between machines (if stems and render run apart) | A 30 GB, B 72 GB per order | [E]; inside one Azure region this is free [R] `OPS-PER-USE.md` |

The 8 GiB ephemeral-disk ceiling matters: **60 GB of scratch cannot live in a Container Apps replica's own disk**. It needs an Azure Files mount or a dedicated-profile VM disk.

## 2. Twenty orders at once

| Resource | A: 70 songs x 20 | B: 168 songs x 20 | Method |
|---|---|---|---|
| Upload, MP3 | 11.8 GB | 28 GB | [E] 20 x section 1.1 |
| Upload, lossless | 52 GB | 124 GB | [E] |
| Upload rate if they arrive within 30 min | 52 Mbit/s | 125 Mbit/s | [E] bytes / 1800 s |
| Scratch disk if all 20 run together | **1.2 TB** | **2.0 TB** | [E] 20 x 60 / 100 GB |
| GPU time | **30 A5000-h** | 73 A5000-h | [E] 20 x 1.51 / 3.63 |
| Per-song CPU | 38 to 107 6-vCPU-h | 92 to 256 | [E] |
| Whole-mix CPU | 46 to 60 6-vCPU-h (20 renders) | same | [E] |
| Total machine-hours, one-machine sequence | **114 to 196 h** | 210 to 390 h | [E] 20 x section 1.2 |
| Hashing for the deletion log | about 1.2 TB read | 2.0 TB | [E] `retention.prehash` hashes the whole job folder before deletion |
| Mixes downloaded | 11.5 GB for one download each | 11.5 GB | [E] 20 x 576 MB |
| Peak RAM, 20 renders at once | up to 160 GiB (20 x 8 GiB ceiling) | same | [E] ceiling, not a measurement [U] |

Hashing: at about 400 MB/s per core (an assumption [U]) 1.2 TB is about 50 core-minutes when read from local disk, much longer through an SMB share.

## 3. What breaks today (found in the code)

Line numbers are on `main` at 49fd1f21.

| # | Bottleneck | Where | What happens with 20 orders |
|---|---|---|---|
| 1 | **One worker thread, one job at a time** | `jobs.py:293` (`djai-worker`), `_worker` 566, `Dockerfile` `--workers 1` | 20 orders run in a line: 114 to 196 h for A |
| 2 | **Jobs age out while they wait** | `settings.py: max_job_age_hours`=24 counts from `created_at`, including the queue | With 6 to 10 h per order, about the first 2 to 4 finish; the rest fail, invoices void |
| 3 | **Queue cap of 10** | `settings.py: max_queue`, `orders.py:265` | Orders 11 to 20 get 503 "mixer is busy". Admission is a count, not a time estimate |
| 4 | **CPU stems refuse the order** | `stems_local.py:89` (rate 30), `pipeline.py: stems_overrun_hours`, `orders.py:390` | Limit is 0.9 x 24 h / 30 = 43 minutes of audio, about 12 songs. A 4 h order is refused on CPU; `stems_seconds` is None on a GPU, so **no admission check exists for GPU servers** (`orders.py:386-388`) |
| 5 | **In-process queue** | `jobs.py:170` `queue.Queue`, `_pending` list | A restart loses the queue order; the `job.json` scan on start re-queues, but nothing else can run a task |
| 6 | **File-based job state, whole record rewritten** | `jobs.py:534` `_save` writes the full dict (log up to 400 lines) with `atomic_write_json` on every `_log` and `_stage` call (541, 548) | Many writes per second during analysis; on an SMB share each is a network round trip |
| 7 | **One global lock for everything** | `jobs.py:169` `self._lock`; `get` 465 deep-copies the job by JSON round trip under it; `_save` and deletion also run under it | Every status poll, download check, submit and the worker's saves queue on one lock. `delete_songs` (`retention.py:198`) deletes 30 to 100 GB under the same lock |
| 8 | **Process-wide state** | `_job_tmp` (`jobs.py:241`) sets `os.environ["TMPDIR"]`; `_own_tempdir` sets `tempfile.tempdir`; `_own_numba_cache`; `sys.stdout` router | A second job in the same process would overwrite the first's temp dir: **more worker threads are not a fix; a process (container) per task is** |
| 9 | **One process owns the data folder** | `worker.lock` (`jobs.py:184`) | A second replica refuses to start; the web tier cannot scale out |
| 10 | **Stall guard kills the whole app** | `check_stall` (`jobs.py:266`): `os._exit(70)` after `job_stall_s`=7200 s of silence | One silent job takes 20 customers' sessions with it |
| 11 | **Render is not resumable** | `pipeline.py` resumes songs by `s["stems"]` and `s["analysed"]`, but `render` restarts; `MAX_ATTEMPTS`=2 | A crash in hour 2 of a render costs the 2 hours; a second crash fails the order |
| 12 | **Uploads go through the app** | `routes/orders.py`, `guards.py:111` | 12 GB through one 2-vCPU replica that also runs ClamAV; Container Apps' default idle request timeout is 4 minutes [R] Learn: Ingress configuration; `OPS-PER-USE.md` already says not to rely on it. The direct-to-Blob upload (its part B) is **not built** (no `blobstore.py`) |
| 13 | **Disk check is a race** | `jobs.py:260` `disk_ok` reads free space; nothing reserves it | 20 uploads each see enough room and together overfill the disk |
| 14 | **Unbounded in-memory job table** | `jobs.py:321` `_load_existing`; `jobs_for`, `job_for_token`, `backlog_audio_seconds` scan all jobs under the lock | Fine at 20; grows with every order ever made, since records are kept for years |
| 15 | **No fairness** | FIFO `queue.Queue`; only `ACCOUNT_ACTIVE_JOBS`=2 and `ACCOUNT_DAILY_ORDERS`=10 (`orders.py:60-61`) | No shortest-first, no deadline order, no per-customer round robin |
| 16 | **No ETA before payment** | `queue_position` exists only after the job exists (`jobs.py:491`) | The customer pays before seeing a time |
| 17 | **GPU path unbuilt** | `infra/modules/gpu-worker.bicep` is "stub, not referenced, defines nothing"; no `worker_entry.py`, `launcher.py` | Stems on a GPU happen only if the web server itself has one |
| 18 | **Shared-state locks over SMB unproven** | `statefile.py` doc, `OPS-PER-USE.md` "Locks on the share" | More than one replica cannot rely on `flock` over Azure Files [U] |

What already helps: per-song resume markers, the 24 h limit, idempotent deletion, hash-pinned stems, `JobManager(engine=...)` taking a fake engine (`tests/test_lean_web.py:53`), one folder per job (nothing shared between jobs, DJAI-064).

## 4. Target architecture options

Common skeleton for all three (built once, section 7):

- **Web tier** (API, sign-in, payment, status): stateless, scales to several replicas; no engine imports.
- **Job store** instead of `job.json`: one small record per job and one row per song, updated with optimistic concurrency (ETag). Orders and invoices stay as they are; a `job.json` snapshot is still written when a job ends, so `tools/ops/backup.py` and the deletion evidence keep working.
- **Queue + tasks**: an order becomes a graph of tasks: `probe(song)` -> `stems(song)` [GPU] -> `analyse(song)` [CPU] -> `plan` -> `render` -> `check_and_deliver`. Per-song tasks run in parallel; `plan` starts when the count of finished songs equals the order's songs.
- **Idempotent tasks**: a task key is `(job, stage, song, input hash, recipe version)`; its output is committed with create-if-not-exists, so a redelivered message finds the output and returns. A claim is a lease with heartbeat; a task that loses its lease is retried (at most 2 attempts, as today) and then fails the order with the existing void-invoice path.
- **One process or container per task**, which removes the process-global environment edits (bottleneck 8).
- **Audio on object storage** (Azure Blob, UAE North, write-once, 2-day lifecycle backstop, as `infra/README.md`), with scratch on a mounted share or VM disk; workers post deletion receipts (design in `OPS-PER-USE.md`, "Audio store").
- **Fair scheduler**: the next task is chosen by earliest deadline (`created_at` + 24 h), then round robin across accounts, so one customer's 168 songs cannot starve 19 others.
- **Admission control with ETA before payment**: the quote asks `capacity.eta(order)` = (queued work in GPU-hours and CPU-hours / lanes in service) + the order's own critical path (section 5). It is refused (503, `Retry-After`) when the ETA is later than 24 h minus a margin, and shown to the customer otherwise. This replaces `max_queue` and generalises `stems_overrun_hours` to GPUs.

### Option (a): Azure Container Apps + queue + autoscaled CPU jobs + RunPod serverless GPU

Web tier and CPU tasks as Container Apps (consumption profile, 4 vCPU / 8 GiB jobs, event-driven by queue length). Stem tasks are sent to a RunPod serverless endpoint (Secure Cloud, 24 GB, min workers 0).

- **Legal: forbidden for customer audio today.** The owner's rule (9 Nov): customer audio never leaves the UAE; RunPod is for test audio only, and production must refuse `DJAI_GPU_PROVIDER=runpod` unless the privacy documents name it and the owner changes the rule in writing (`OPS-PER-USE.md`). Section 6 asks for that decision.
- Idle: about US$1 to 2 a month [E] (the pay-per-use baseline of US$0.75 to 1 [R] `OPS-PER-USE.md` + queue and table cents).
- Compute per 4 h order: A US$3.8 to 6.5, B US$7 to 13 [E]; see 4.1.
- Complexity: high. Two clouds, stems cross the internet to a provider outside the UAE; 30 GB of stems per order must come back or the analysis must run on the GPU side too.
- Stock risk: "most cheap Secure cards read None at some point" [M] `GPU-TEST.md`. Serverless worker caps for a new account are unknown [U].

### Option (b): same skeleton, GPU on Azure UAE North (recommended)

CPU tasks as in (a). Stems run on an Azure GPU VM started for the work and deleted after (or a small scale set), in the same region and storage account, so stems pass through Blob for free.

- Candidates, per hour [R] `OPS-PER-USE.md`: NV36ads A10 US$4.576 (CUDA on this vGPU **unproven**, Gate 0); NC40ads H100 US$9.98 (real CUDA, quota hard to get). Variant (b2): AWS me-central-1 g5.2xlarge US$1.487, still in the UAE, needs a second account.
- Boot to ready: 5 to 8 minutes [E] `OPS-PER-USE.md`, unmeasured. Billed start-up 0.15 h per VM start.
- **Quota is the limiter.** One NV36 is 36 vCPUs of quota; N-series quota starts at 0 on new subscriptions [U]. Section 5 shows how many GPUs each turnaround needs.
- Complexity: medium-high. One cloud, one bill; a VM launcher is new code.
- Idle: about US$1 to 2 a month with VMs created per order or kept deallocated (a deallocated VM still bills its disks [R] `OPS-PER-USE.md`). A VM kept running costs 4.576 x 730 h = **US$3,340 a month**: never.

### Option (c): all on RunPod workers (web stays on Azure)

One RunPod pod or serverless worker per order runs the whole job (the `GPU-TEST.md` path): stems, analysis, render, critic. One container image and one entry point; no stems moved.

- Same legal block as (a), for all audio and all stages.
- Cheapest: an A5000 pod at US$0.27 an hour [M] `GPU-TEST.md`: A US$1.5 to 2.7, B US$2.8 to 5.3 per order (serverless at US$0.75 an hour [R] `OPS-PER-USE.md`: A US$4.2 to 7.4, B US$7.9 to 14.6).
- Slowest per order: 5.7 to 9.8 h (A) as nothing is fanned out, unless an order is split over several pods, which is the (a) design again.
- Complexity: lowest to build, but 20 pods at once depends on stock and per-account caps [U].
- Idle: about US$1 a month.

### 4.1 Cost per order and per peak

Compute only (no web, mail, storage, Stripe). CPU part: 4-vCPU / 8 GiB jobs at US$0.432 an hour [R] (`OPS-PER-USE.md` rates: US$0.000024 per vCPU-s and US$0.000003 per GiB-s); CPU hours are the 6-vCPU hours x 1.5 [E] (`OPS-PER-USE.md` rule: 4 vCPUs take 1.5x). GPU relative speed vs A5000: A10 0.9, A10G 0.8, H100 4 (middle of 3 to 5) [E] `OPS-PER-USE.md`, not measured. Script: arithmetic in section 9.

| Option | GPU part, A (70 songs) | CPU part, A | **Per order, A** | **20 orders, A** | **Per order, B** | 20 orders, B |
|---|---|---|---|---|---|---|
| (a) RunPod serverless + ACA | US$1.13 | US$2.7 to 5.4 | **US$3.8 to 6.5** | US$76 to 130 | US$7.2 to 13.0 | US$144 to 260 |
| (b) Azure A10 | US$7.68 + 0.69 start-up | US$2.7 to 5.4 | **US$11.1 to 13.8** | US$221 to 275 | US$23.6 to 29.4 | US$472 to 588 |
| (b2) Azure H100 | US$3.77 + 0.35 | US$2.7 to 5.4 | **US$6.8 to 9.5** | US$136 to 190 | US$13.9 to 19.7 | US$278 to 394 |
| (b3) AWS UAE g5.2xlarge | US$2.81 + start-up | US$2.7 to 5.4 | about US$5.7 to 8.5 [E] | about US$115 to 170 | about US$11.5 to 17.3 [E] | about US$230 to 345 |
| (c) RunPod pods, whole job | n/a | n/a | **US$1.5 to 2.7** | US$31 to 54 | US$2.8 to 5.3 | US$57 to 106 |

20 orders sell for US$2,158. Compute is 1.4 to 13% of the sale for A, 2.6 to 27% for B.

### 4.2 Monthly cost

| | Idle month (no orders) | One 20-order burst (A) | A month of 20 orders every day (600 orders, A), plus idle |
|---|---|---|---|
| (a) | about US$1 to 2 [E] | US$76 to 130 | US$2,300 to 3,900 |
| (b) A10 | about US$1 to 2 [E] | US$221 to 275 | US$6,700 to 8,300 |
| (b2) H100 | about US$1 to 2 [E] | US$136 to 190 | US$4,100 to 5,700 |
| (c) | about US$1 [E] | US$31 to 54 | US$900 to 1,600 |

The idle figure is `OPS-PER-USE.md`'s US$0.75 to 1 for the existing design plus a Storage Queue and Table Storage billed per operation (cents; prices not read [U]). Container Apps free grants (180,000 vCPU-s and 360,000 GiB-s a month [R] Learn: Billing) are about 50 vCPU-h, less than one order. A month with 600 orders earns about US$64,800.

## 5. Turnaround at peak

Model [E]: all 20 A-orders arrive together; GPU and CPU lanes are perfectly packed; render is one serial job per order on a 4-vCPU container (render path = 1.5 x (render + plan + critic + verify) = 3.4 to 4.5 h); each order's songs fan out over the lanes. **The floor for the last order is about 4.5 h** on 4 vCPUs (about 3 h if an 8-vCPU render were twice as fast as 4, which is **not measured** [U]).

Lanes needed so that all 20 orders are finished within X hours (A, 70 songs; "CPU lane" = one 4-vCPU job running per-song work; render lanes = 20, one per order):

| All 20 done within | GPU lanes (A5000-class) | CPU lanes, per-song phase | Peak vCPUs on Container Apps | Quota to request |
|---|---|---|---|---|
| 24 h (the hard limit) | 2 | 3 to 8 | 80 (20 renders) | 80 vCPU |
| 12 h | 4 | 8 to 21 | 80 to 84 | 84 vCPU; 4 A10 VMs = 144 vCPU, or 2 H100 VMs = 80 vCPU |
| 8 h | 9 | 16 to 45 | 80 to 180 | 180 vCPU; 9 A10 VMs = **324 vCPU**, or 3 H100 VMs = 120 vCPU |
| 6 h | 20 | 37 to 104 | 148 to 416 | 416 vCPU; 20 A10 VMs = **720 vCPU**, or 5 H100 VMs = 200 vCPU |

Reading it: the default consumption-core quota of a Container Apps environment is a setting you request [R] Learn: Quotas (default not stated there [U]). The 8 h and 6 h rows need Azure GPU quota that is **very unlikely to be granted on a new account** for A10 VMs [U]; they are realistic only on RunPod (option a or c) or with H100 or AWS quota. B needs about 2.4 times the GPU lanes and 2.5 times the CPU lanes for the same window.

**Per-order turnaround at peak, by option** (A, 70 songs; "order k" in the fair order; 20 arrive at once):

| Option and sizing | First order done | Median | Last order done | Basis |
|---|---|---|---|---|
| Today (1 worker, GPU) | 5.7 to 9.8 h | most fail | **2 to 4 finish inside 24 h** | [E] 24 h / per-order hours |
| (b) A10, 2 VMs (72 vCPU), CPU lanes 20 | 5 h | 14 h | **about 18 h** | [E] stems 20 x 1.68 / 2 = 16.8 h, then render 3.4 to 4.5 h on the tail |
| (b) A10, 4 VMs (144 vCPU) | 5 h | 9 h | **about 12 h** | [E] stems 8.4 h + render |
| (b2) H100, 2 VMs (80 vCPU), CPU lanes 40 | 4.5 h | 6 h | **about 8 h** | [E] stems 20 x 0.38 / 2 = 3.8 h + render |
| (a) RunPod serverless, 10 GPU workers, CPU lanes 40 | 4.5 h | 6 h | **about 8 h** | [E] stems 30 / 10 = 3 h + render |
| (c) 20 pods, one per order | 6 to 10 h | 6 to 10 h | **6 to 10 h** | [E] all 20 in parallel, none fanned out |

The medians assume fair order by deadline; with round robin across accounts in song order, all 20 finish close together near the last-order time instead. The scheduler chooses between "the first customers finish early" and "everyone finishes together"; the plan uses earliest-deadline-first with round robin among accounts.

## 6. Turnaround options and the decision for the owner

The owner has not set a target; this plan does not invent one. What each choice means (A, 70 songs, 20 orders at once, option b2 / a as the cheap fast row, option b with A10 as the Azure-only row):

| Choice | All 20 done within | What must be in place | Compute for the 20 | Needs |
|---|---|---|---|---|
| **1. Overnight** | 24 h (the existing hard limit) | 2 GPUs, 3 to 8 CPU lanes, 20 renders | US$136 to 275 (H100 or A10) | the least quota: 80 vCPU on Container Apps + 1 to 2 GPU VMs |
| **2. Same day** | 12 h | 4 A10 or 2 H100, 8 to 21 CPU lanes | US$136 to 275 | GPU quota of 80 to 144 vCPU |
| **3. Within a work shift** | 8 h | about 3 H100 or 9 A10 or 9 RunPod workers | US$136 to 275 (US$76 to 130 on RunPod) | GPU quota of 120 to 324 vCPU; or the RunPod decision |
| **4. As fast as possible** | about 4.5 to 6 h | 5 H100 or 20 A10 or 20 RunPod workers, up to 104 CPU lanes | same compute plus about US$14 of GPU start-ups on Azure | 200 to 720 vCPU GPU quota; very unlikely on Azure alone |

The compute bill barely moves between rows: it is the same work. What rises with speed is **quota to request, start-up overhead (each Azure GPU VM start bills 0.15 h = US$0.69) and the risk of not getting the capacity**. If no queueing at all is wanted for the first customer, a warm worker is needed, and a warm 4-vCPU / 8 GiB replica costs about US$95 a month idle [E: (4 + 8) x US$0.000003 x 2.63 M s]; a warm GPU VM costs US$3,340 a month, which no row justifies.

**Decisions only the owner can make**

1. **The turnaround target for 20 simultaneous 4 h orders** (the four rows above) and how much quota risk he accepts. Claude's suggestion: promise "within 24 h" publicly (it is already the platform-failure line), and engineer for 12 h so the promise has margin.
2. **Whether customer audio may be processed on RunPod.** It is the cheapest and fastest route (US$31 to 130 for the 20 orders, 20 parallel GPUs) and is ruled out by his 9 Nov UAE-only rule. If he says no, everything stays on Azure (or AWS UAE) and the 8 h and 6 h rows depend on quota.
3. **Whether the 4 h order may be a DJ-edit mix** (168 songs, 2.4 times the work) or Full songs only at 4 h. The brief's 60 to 80 uploads fit Full songs.

## 7. Recommendation: option (b), built as a skeleton that does not care which GPU provider

**Recommended: option (b)**: Azure UAE North for everything, GPU behind a `Launcher` so the provider is a setting (`DJAI_GPU_PROVIDER` already exists in the OPS design). Reasons: it is the only option that satisfies the UAE-only rule today; the skeleton (queue, store, task split) is identical for (a) and (c), so the owner's RunPod decision changes one adapter, not the design; costs stay at 6 to 13% of the sale for Full songs.

- **Cost:** A, per order US$11 to 14 on an A10 (US$7 to 9.5 on an H100 or about US$6 to 8.5 on AWS UAE); 20 orders US$136 to 275; idle US$1 to 2 a month. B US$24 to 29 on an A10.
- **Turnaround at peak with the quota that is realistic** (4 A10 or 2 H100 VMs): last of 20 in about 8 to 12 h; first in about 4.5 to 5 h.
- **First gate:** `OPS-PER-USE.md` Gate 0 (CUDA on the NV36 vGPU, boot time, quota). If the A10 vGPU fails, move the launcher to H100 or AWS g5; nothing else changes.

### PR sequence (small, each testable; docs and code follow the project rules: branch `claude/...`, draft PR, CI green, merge by the coordinator)

| # | PR | Files (new unless noted) | Test that proves it | Size |
|---|---|---|---|---|
| 1 | **Load-test harness and baseline** | `tests/test_lean_web_capacity.py`, `tests/loadsim.py` (fake clock, fake engine with scaled sleeps) | Runs 20 x 70 synthetic songs through today's `JobManager`: asserts the baseline numbers of section 3 (10 accepted, 2 to 4 finish) as the measured "before" | S |
| 2 | **Queue abstraction** | `web/taskqueue.py`: `TaskQueue.put / claim(kinds, lease_s) / heartbeat / complete / fail`; `FileQueue` (the current in-process behaviour); `web/scheduler.py`: pure function choosing the next task (earliest deadline, round robin by account) | Unit tests for the scheduler and lease expiry; harness shows fairness: no account is starved | M |
| 3 | **Job store** | `web/jobstore.py`: `JobStore` interface, `FileJobStore` (today's files, split into job, song rows, event log; ETag by version counter); `jobs.py` reads and writes through it; per-job lock replaces the global lock for status polls | Existing suite unchanged; concurrent-writer test; poll latency stays flat while a job saves | M-L |
| 4 | **Stage tasks, idempotent and resumable** | `web/tasks.py` (task keys, commit-if-absent outputs, fan-in join); `pipeline.py` split into per-song and whole-mix tasks, still run in one process | Kill the worker at each stage and resume with no repeated stems; duplicate message delivery gives one output; render restart reuses analysis | L |
| 5 | **Worker process split** | `web/worker_entry.py` (one task per process), web without engine import, removal of `worker.lock` and the `os.environ` edits; `deploy/Dockerfile.worker` | Web runs 2 replicas against one store in a test; harness: 20 orders finish with N workers; a stalled task no longer kills the web process | L |
| 6 | **Admission control and ETA** | `web/capacity.py` (lanes, per-stage rates read from settings; ETA); `routes/public.py`, `routes/orders.py` (ETA in the quote before payment; refuse above 24 h minus margin); retires `max_queue` and generalises `stems_overrun_hours` | Harness: with fake lanes, the 21st simultaneous order is refused with `Retry-After`, an accepted order's real finish is within 20% of its ETA | M |
| 7 | **Direct-to-Blob upload** (OPS part B) | `web/blobstore.py`, `routes/orders.py`, `guards.py`, `site-v3/src/create/**` | Fake blob store: 20 x 70 uploads without the app holding the bytes; size and type limits unchanged | L (already planned) |
| 8 | **Azure Storage Queue and Table Storage adapters** | `web/taskqueue_azure.py`, `web/jobstore_azure.py` | Azurite in CI; the same contract tests as PR 2 and 3 run against both | M |
| 9 | **GPU stem worker and launcher** | `web/launcher.py` (`start/stop(handle)`; providers `fake`, `azure`, `aws`, `runpod`-test-only, which production refuses), `web/worker_entry.py` stem kind, receipts | Fake provider in CI; the real provider test is a manual workflow on test audio only (Gate 0) | L |
| 10 | **Autoscale config** | `infra/modules/apps.bicep`, `workers.bicep`: event-driven jobs on queue length (stems, analyse, render lanes), `maxExecutions` per kind, scratch mount, `infra/tests` | `infra-check` compiles it; it states the quota the section 5 table asks for | M |
| 11 | **20 x 4 h synthetic load test in CI** | extends PR 1: 20 orders x 70 songs and 5 x 168 songs, fake engine with the section 1.2 rates on a simulated clock, fake GPU launcher with start-up delays, injected worker kills | Passes when: all 20 finish within the configured window for N lanes; no task runs twice for one output; fairness bound; ETA error under 20%; the 100-poll status load stays under a latency bound. **No paid GPU, no audio, minutes of wall time** | M |

Order and dependencies: 1 -> 2 -> 3 -> 4 -> 5 (the split), with 6 beside 5, 7 any time after 3, 8 after 2 and 3, 9 after 5 and Gate 0, 10 after 8 and 9, 11 grows with every PR (its first form is PR 1; the full form lands last). Real runs on real audio (an 8 h or 4 h order) stay a separate owner-approved measurement that replaces the [E] rows of section 1.

## 8. Unmeasured, to measure before relying on this

- A real 4 h render at 70 and 168 songs: its time, its RAM (the 3.2 GB figure is an 8 h single-file render), and whether it speeds up on 8 vCPUs.
- Planning (`plan_set`) at 168 songs.
- Upload plus ClamAV plus hashing throughput of one web replica; Container Apps ingress behaviour for a 600 MB request.
- The CPU stems rate of the default `cascade` recipe end to end (30 is an estimate).
- CUDA on the Azure A10 vGPU; GPU boot-to-ready; GPU and Container Apps quota; RunPod serverless worker caps and stock.
- Average song length (3.5 min is assumed); real upload mix of MP3 and lossless.
- Azure Files throughput for a 60 GB scratch folder; `flock` over SMB across replicas.
- Hash rate of `retention.prehash` on the share.
- Storage Queue, Table Storage and Blob transaction prices (cents; not read).

## 9. Arithmetic

Reproducible by hand:

- Stems GPU hours = audio minutes x 0.37 / 60: A 245 x 0.37 / 60 = 1.51; B 588 x 0.37 / 60 = 3.63.
- Per-song CPU = songs x (98 to 274 s) / 3600: A 1.9 to 5.3 h; B 4.6 to 12.8 h.
- Render = 240 min x (27 to 38 s) / 60 = 1.8 to 2.5 h. Critic = 528 s = 0.15 h. Verify and deliver 0.2 h. Planning 0.1 (A) or 0.2 h (B).
- CPU part cost = (per-song + planning + render + critic + verify, 6-vCPU h) x 1.5 x US$0.432: A (4.2 to 8.3 h) -> US$2.7 to 5.4; B (6.9 to 15.9 h) -> US$4.5 to 10.3.
- GPU part: A5000-hours / relative speed x price: A10 1.51 / 0.9 x 4.576 = 7.68; H100 1.51 / 4 x 9.98 = 3.77; A10G 1.51 / 0.8 x 1.487 = 2.81; RunPod serverless 1.51 x 0.75 = 1.13.
- Lanes for X hours: window W = X - 4.5 h (render path); GPU lanes = 20 x 1.51 / W; CPU lanes = 20 x (2.9 to 8.0 4-vCPU h) / W; peak vCPU = 4 x max(CPU lanes, 20 render lanes).
- Revenue: 4 h x AED 99 = AED 396 = US$107.9.

## 10. Housekeeping for the coordinator

The owner's 3 Dec requirement needs a ledger entry (`docs/USER-REQUIREMENTS-LEDGER.md`) and a checklist row (`docs/CHECKLIST.md`) under the DJAI-131 rule. This PR is docs-only and touches only this file, as instructed, so those two rows are left for the coordinator to add with the next ledger change. `HANDOVER.md` needs no change until the plan is accepted.
