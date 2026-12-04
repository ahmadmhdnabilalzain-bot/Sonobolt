# Capacity plan: 20 customers at once, each ordering a 4-hour mix, every mix ready within 24 hours of payment

3 December 2026. Design and arithmetic only: nothing here is built, deployed or run, and no paid run was made. Provider-neutral: the choice of UAE provider is **pending `docs/HOSTING-OPTIONS-UAE.md`** (a separate research), which will plug prices into the layouts of section 5.

**Owner requirements (3 Dec 2026) this plan answers** (the first four verbatim; the rest as relayed by the coordinator)

1. "the app should be designed well to handle even 20 customers at the same time requested 4 hours mixes".
2. **"find so mixes deadline is 24 hours in all cases"**: every mix, of any length, is ready within 24 h of payment, including the 20 x 4 h peak. This **replaces** the earlier "double the audio length" rule.
3. "we wont keep options for the mixes. the mix should not exceed 2 minutes per track": one mode, every track plays at most 2 minutes, so a 4 h mix needs at least 120 tracks. The "Full songs" preset goes away (`pricing.PRESETS` still has it; removing it is a code change outside this plan).
4. "we wont use azure. we need to find a cheaper option". The Azure design of `docs/OPS-PER-USE.md` and `infra/` (Bicep) is no longer the target. **UAE-only for customer audio from launch stays** (that document's rule, 9 Nov 2026).
5. Before launch the GPU work stays on RunPod (test and internal audio only); **3 days before launch the switch to a UAE provider** ("till we launch the app we stay on runpod. 3 days before launching, we do the switch to a uae based server").
6. Pricing: the customer uploads songs, the system estimates the mix length (about 30 songs an hour) and prices it at AED 99 an hour. The 24 h clock starts at payment.
7. Admission (the coordinator's decision): accept unless the earliest-deadline-first simulation predicts the 24 h deadline would be missed; then refuse at the quote with "try again later" and no charge.

**How to read the numbers.** **[M]** measured in a file of this repo (cited). **[R]** read from code or a repo document (cited). **[E]** estimate; method stated. **[U]** unverified. Prices below are **reference prices recorded in the repo on 9 Nov 2026** (`OPS-PER-USE.md`, `GPU-TEST.md`), US dollars at AED 3.67; they are placeholders until `HOSTING-OPTIONS-UAE.md` supplies UAE prices. A 4 h mix sells for AED 396 = US$108.

## 0. Summary

1. **Today the app cannot do this.** One process, one worker thread, one global lock, one folder of `job.json` files (section 3). With 20 simultaneous 4 h orders at most 10 are accepted (`max_queue`=10); on a CPU server all are refused (stems about 200 to 300 h against the 24 h limit); on a GPU server the one worker finishes 1 or 2 orders in 24 h.
2. **One 4 h order is about 120 tracks (design point) and 8 to 15 hours of machine work** (section 1); 170 tracks 10.5 to 19.5 h; the upload limit of 250 tracks 15 to 28 h. Twenty at once at 120 tracks: 52 GPU-hours (A5000-equivalent), 670 to 1,460 vCPU-hours, about 1.2 TB of scratch disk.
3. **24 h is a loose deadline, and that changes the design.** After 0.5 h of overhead and one serial render path of 4.5 h, **19 hours remain for the song work of all 20 orders.** Scale-to-zero is fine for every order size. No warm pool, no small-order floor, **no render chunking** (a retried render, 4.5 h, still fits; section 5.2).
4. **The 20-order peak fits on very little.** It needs only **about 3.1 A5000-equivalent GPUs and 34 to 74 vCPUs running on average** (4.4 GPUs and 42 to 97 vCPUs at 170 tracks). **Yes: one on-demand GPU machine can do it**: one H100-class GPU (about 4 A5000, an [E] relative speed) with about 96 vCPU and 1.2 TB of local disk handles 20 orders at 120 tracks in about 13 to 18 h of running; **two such machines** handle 170 tracks and give a spare. Machines start at the first payment and stop when the queue is empty.
5. **Cheapest compliant layout (provider-neutral): one or two on-demand "big boxes"** (GPU of at least 4 A5000-equivalents, 64 to 96 vCPU, 0.6 to 1.2 TB local disk), each running whole orders with its own scratch, plus a small always-on control node (web, queue, job store). No cross-machine stems transfer. Cost per burst of 20 = box-hours x the provider's hourly price: 13 to 18 hours on one box, or 6.5 to 9 hours on each of two. Prices are the research session's to plug in (section 5.4).
6. **Pre-launch on RunPod** (A5000 pods, test audio only) **behind the same launcher; at T-3 a configuration change moves it to the chosen UAE provider.** A production guard refuses every provider not on the owner's UAE allowlist.
7. **Provider-neutral architecture:** the queue, the job store, the object store and the GPU launcher are adapters (section 4); the PR sequence (section 8) has no Azure part.
8. **Decisions left for the owner:** the UAE provider (pending the research); whether the plan's single-box layout is acceptable against a two-box layout for resilience (section 5.5); the mastering product spec; spend approvals for the load tests. Settled: 24 h for every mix, one mode, RunPod before launch.
9. **One code fact to settle:** the length estimator still says **85.6 s of mix per song (42 songs an hour, 168 for 4 h)** (`web/pricing.py:44-45`); the owner's "about 30 songs an hour" is 120 s per song. This plan sizes **120 and 168 tracks**; the estimator constant needs re-fitting if the owner means 30 an hour.

## 1. The workload of one 4-hour order

### 1.1 What the order contains

Every track plays at most 2 minutes (`djedit.MAX_PLAY_S` = 120 s, `djedit.py:125`), so a 4 h mix has at least 120 tracks. **Stems and analysis run on every uploaded song before the planner drops any** (`pipeline.py`: `separate_stems`, `analyse`, then `plan_set`), so the work follows the uploads (limit 250, `settings.py: max_files`). The plan sizes **120 tracks (design point)**, **168** (what the current length model gives, section 0 point 9) and **250** (upload limit). Average song 3.5 min is an assumption [E] (the one measured song is 3:54).

| | **120 tracks (design)** | 168 tracks | 250 tracks |
|---|---|---|---|
| Audio to separate | **420 min** | 588 min | 875 min |
| Upload, MP3 320 kbit/s [E: 8.4 MB per song] | 1.0 GB | 1.4 GB | 2.1 GB |
| Upload, lossless [E: 37 MB per song] | 4.4 GB | 6.2 GB | 9.3 GB (over the 8 GB cap) |
| Mix file, 4 h MP3 | 576 MB [M] (8 h = 1.152 GB, `PROGRESS.md`) | same | same |

### 1.2 Stage by stage

"6-vCPU hours" are hours on the 6-vCPU pod or 22-thread PC the figures came from; vCPU-hours are assumed conserved across machine sizes [E].

| Stage | Unit rate | Source | **120** | 168 | 250 |
|---|---|---|---|---|---|
| Upload, malware scan, magic-byte check | per file, in the request | [R] `routes/orders.py:270-296` | unmeasured [U] | | |
| Probe, price, admission | ffprobe, 8 threads | [R] `orders.py:405-420` | seconds [E] | | |
| **Stems, GPU** (A5000, includes model load) | 0.37 min per audio min, one song | [M] `docs/GPU-TEST.md` | **2.59 GPU-h** | 3.63 | 5.40 |
| Stems, CPU (the cascade) | 20 measured for the launch recipe; the default is 1.5x | [M] 20; [E] 30, `stems_local.py:86-89` | 140 to 210 h | 196 to 294 h | 292 to 438 h |
| Per-song analysis, upgrade, structure, profile (CPU Whisper) | 243 + 17 + 9 + 5 = 274 s per song | [M] `PROGRESS.md` "Step times of the `job` run", 3 songs | 9.1 h | 12.8 h | 19.0 h |
| Same, Whisper and beats on the GPU | about 98 s per song | [E] extrapolated, `GPU-TEST.md` | 3.3 h | 4.6 h | 6.8 h |
| Planning (`plan_set`) | not measured at this size | [U] assumed | 0.14 h | 0.2 h | 0.3 h |
| **Render**, one round (`revise_rounds` = 0) | 27 to 38 s per mix minute | [M] 122 s for a 270 s mix, 188 s for a 299 s mix, `PROGRESS.md`; linear to 240 min [E] | 1.8 to 2.5 h | same | same |
| Critic | 11 s per 5 mix minutes | [M] `PROGRESS.md`; linear [E] | 0.15 h | same | same |
| Verify, shape, deletion before "ready" | whole-mix passes about 13 min per 4 h | [M] 26 min per 8 h, `PROGRESS.md` | 0.2 h | same | same |

**One order on one GPU machine, one task after another** (low: Whisper on the GPU and 27 s per render minute; high: CPU Whisper and 38 s): **120 tracks 8.1 to 14.7 h; 168 tracks 10.5 to 19.5 h; 250 tracks 14.6 to 27.6 h.** Cross-check: `GPU-TEST.md` extrapolates an 8 h, 220-song mix to 17 to 27 h on one A5000, so 4 h is 8.5 to 13.5 h.

| Kind of work, 120 tracks | Amount | Parallel? |
|---|---|---|
| GPU (stems) | 2.59 A5000-h | yes, per song |
| CPU, whole order (per-song, plan, render, critic, verify) | **33 to 73 vCPU-h** | per-song work yes; the render of one order is one serial job of 4.5 h on 4 vCPUs |

### 1.3 Memory, disk, bandwidth of one order

| Item | Value | Source |
|---|---|---|
| Stems on disk | 320 to 430 MB per song: **120 tracks 38 to 52 GB**; 168: 54 to 72; 250: 80 to 108 | [M] 3 songs, `jobs.py: DISK_PER_SONG` |
| Render scratch | 120 MB per mix minute = 29 GB per 240 min | [R] `jobs.py: DISK_PER_MIX_MINUTE` |
| **Peak disk per order** | **about 60 GB** at 120 tracks (100 at 168; 140 at 250) | [E] sum, with the upload |
| RAM, stems | 2.4 to 2.8 GB RAM; 7.9 GB VRAM at batch 4, 2.4 GB at batch 1 | [M] `GPU-TEST.md` |
| RAM, whole-mix passes | 1.5 GB private, 3.2 GB working set for an 8 h single-file render | [M] `PROGRESS.md`; a 120-song render holds more: unmeasured [U] |

## 2. Twenty orders at once

| Resource | 120 tracks (design) | 168 tracks | Method |
|---|---|---|---|
| Upload, MP3 / lossless | 20 GB / 88 GB | 28 GB / 124 GB | [E] 20 x section 1.1 |
| Upload rate if all arrive within 30 min | 90 Mbit/s (MP3) | 125 Mbit/s | [E] |
| Scratch disk if all 20 run together | **1.2 TB** | 2.0 TB | [E] 20 x 60 / 100 GB |
| GPU time | **52 A5000-h** | 73 | [E] 20 x 2.59 / 3.63 |
| CPU | **670 to 1,460 vCPU-h** | 840 to 1,910 | [E] 20 x section 1.2 |
| One machine, one order after another | 163 to 295 h | 211 to 390 h | [E] |
| Hashing before deletion | about 1.2 TB read | 2.0 TB | [E] `retention.prehash` hashes the whole job folder |
| Mixes downloaded once | 11.5 GB | 11.5 GB | [E] |

## 3. What breaks today (found in the code)

Line numbers are on `main` at 49fd1f21.

| # | Bottleneck | Where | With 20 orders |
|---|---|---|---|
| 1 | **One worker thread, one job at a time** | `jobs.py:293` (`djai-worker`), `_worker` 566, `Dockerfile` `--workers 1` | 20 orders in a line: 163 to 295 h |
| 2 | **Jobs age out while they wait** | `max_job_age_hours`=24 counts from `created_at` (before payment), queue included | At 8 to 15 h per order only 1 or 2 finish; the rest fail, invoices void |
| 3 | **Queue cap of 10** | `settings.py: max_queue`, `orders.py:265` | Orders 11 to 20 get 503. Admission is a count, not a time |
| 4 | **CPU stems refuse the order; GPU has no check** | `stems_local.py:89`, `pipeline.py: stems_overrun_hours`, `orders.py:386-396` | On CPU the limit is 43 min of audio (12 songs). `stems_seconds` is None on a GPU, so **no admission check exists there** |
| 5 | **In-process queue** | `jobs.py:170` `queue.Queue`, `_pending` | Nothing else can run a task |
| 6 | **Whole job record rewritten on every log line and stage tick** | `jobs.py:534` `_save`, `_log` 541, `_stage` 548 | Many writes a second |
| 7 | **One global lock for everything** | `jobs.py:169`; `get` 465 deep-copies by JSON under it; `_save` and `retention.delete_songs` (`retention.py:198`) run under it | Every status poll, download check and submit waits for the worker's saves and for deleting 60 GB |
| 8 | **Process-wide state** | `_job_tmp` (`jobs.py:241`) edits `os.environ["TMPDIR"]`; `_own_tempdir`, `_own_numba_cache`, `sys.stdout` | A second job in one process overwrites the first: **more threads are not a fix; one process per task is** |
| 9 | **One process owns the data folder** | `worker.lock` (`jobs.py:184`) | A second replica refuses to start |
| 10 | **Stall guard kills the whole app** | `check_stall` (`jobs.py:266`) `os._exit(70)` after 7200 s silent | One silent job takes 20 sessions with it |
| 11 | **Render restarts from the beginning** | `pipeline.py` resumes per-song stems and analysis, not `render`; `MAX_ATTEMPTS`=2 | A crash costs up to 4.5 h; it still fits in 24 h (section 5.2) |
| 12 | **Uploads go through the app** | `routes/orders.py`, `guards.py:111` | 20 to 28 GB through the web process that also runs the malware scan; direct-to-object-store upload (`OPS-PER-USE.md` part B) is **not built** |
| 13 | **Disk check is a race** | `jobs.py:260` `disk_ok` | 20 uploads each see room and together overfill it |
| 14 | **Job table in memory; scans under the lock** | `jobs.py:321` `_load_existing`, `jobs_for`, `job_for_token`, `backlog_audio_seconds` | Fine at 20; grows with every order ever made |
| 15 | **No fairness, no deadline order** | FIFO `queue.Queue`; `ACCOUNT_ACTIVE_JOBS`=2 (`orders.py:60`) | |
| 16 | **No ETA before payment; the clock starts at upload** | `queue_position` only after the job exists (`jobs.py:491`); `created_at` precedes payment | The 24 h clock needs `paid_at` (`begin()`, `jobs.py:427`) |
| 17 | **GPU path unbuilt** | `infra/modules/gpu-worker.bicep` is a stub (and Azure is no longer the target); no `worker_entry.py`, `launcher.py` | Stems on a GPU only if the web server has one |
| 18 | **Locks on a shared folder unproven** | `statefile.py`, `OPS-PER-USE.md` | Several nodes cannot rely on `flock` over a network share [U] |
| 19 | **Deletion is on the critical path** | `retention.delete_songs` then `_publish` (`jobs.py:769`): the mix is ready only after the songs are gone (Terms 9.1) | Hashing and deleting 60 GB counts in the 24 h (minutes) |

Already helpful: per-song resume markers, the 24 h limit, idempotent deletion, hash-pinned stems, `JobManager(engine=...)` takes a fake engine (`tests/test_lean_web.py:53`), nothing shared between jobs (DJAI-064), a per-song deck cache in `cli.py:593`.

## 4. Provider-neutral architecture

Four adapters behind small interfaces; nothing in the app names a cloud.

| Adapter | Interface | Implementations |
|---|---|---|
| **TaskQueue** | `put(task)`, `claim(kinds, lease_s)`, `heartbeat`, `complete`, `fail` | `FileQueue` (today's behaviour, tests); **`SqlQueue`** on the job-store database (a claim is a row lock with a lease: Postgres `FOR UPDATE SKIP LOCKED`, SQLite for one node); a provider's own queue later if wanted |
| **JobStore** | job record, one row per song, an event log, update by version number (compare-and-swap) | `FileJobStore` (today's `job.json`, kept for tests and as the end-of-job snapshot that `tools/ops/backup.py` reads); **SQLite** (one control node) or **Postgres** (several nodes) |
| **ObjectStore** | `put/get/delete/list`, `upload_url(job, name, size)`, `head` (size, etag) | local directory (tests); **any S3-compatible store inside the UAE** (the research session names it); write-once, no versioning or soft delete, 2-day lifecycle backstop, as `OPS-PER-USE.md` requires |
| **Launcher** | `start(kind, spec) -> handle`, `stop(handle)`, `status` | `fake` (tests, simulated boot delay); **`runpod`** (now, test audio only); the **UAE provider** (later, after `HOSTING-OPTIONS-UAE.md`) |

Around the adapters:

- **Web tier**: stateless API, sign-in, payment, status, no engine imports; one small always-on **control node** (web, queue, job store) in the UAE. The existing scale-to-zero web design of `OPS-PER-USE.md` was Azure-specific; with a small dedicated node the web tier is simply always on, for the provider's smallest price.
- **Tasks**: an order is a graph: `probe(song)` -> `stems(song)` [GPU] -> `analyse(song)` -> `plan` -> `render` -> `critic` -> `deliver`. A layout (section 5) decides where each runs.
- **Idempotent tasks**: key `(job, stage, song, input hash, recipe version)`; output committed only if absent; a claim is a lease with a heartbeat; a lost lease is retried (2 attempts, as today), then the order fails by the existing void-invoice path.
- **One process per task** (removes bottleneck 8).
- **Fair scheduler**: next task by **earliest deadline (`paid_at` + 24 h)**, ties by round robin across accounts; `ACCOUNT_ACTIVE_JOBS` stays.
- **Admission control** (section 6) and **on-demand machine control** (section 5.3).

## 5. Sizing for the 24 h deadline

**The clock.** `paid_at` is set at `begin()` (`jobs.py:427`); `deadline = paid_at + 24 h`; "ready" is `_publish` (`jobs.py:769`). The hard platform limit `MAX_JOB_AGE_LIMIT_H` = 24 then counts from `paid_at`.

### 5.1 The time budget [E]

| Item | Time |
|---|---|
| Machine start (boot, image, weights; RunPod about 5 min [M] `GPU-TEST.md`; others [U]) and task pick-up | 0.15 to 0.2 h |
| Moving stems between machines (only in layout D) | up to 0.3 h |
| Deletion and hashing before "ready", 60 GB | 0.1 h |
| Delivery (record, mail) | 0.05 h |
| **Overhead** (allowance) | **0.5 h** |
| Serial render path of one order, 4 vCPU, slow end | **4.5 h** | 
| **Left for the song work of all 20 orders** | **about 19 h** (24 - 0.5 - 4.5) |

The song work of the last order has to be finished by hour 19; with earliest-deadline-first the first orders finish early and their renders start while later orders' songs are still being separated, so the 20 renders are staggered; the worst case (all renders aligned) needs 80 vCPU at once.

### 5.2 What 24 h removes

- **No small-order floor.** A 15-minute mix has 24 h like the rest; scale-to-zero (machines started by the first payment, a 5 to 10 minute boot) is invisible against 24 h.
- **No warm pool** (no always-on GPU).
- **No render chunking.** A crash and a full restart of a 4.5 h render at hour 14 still ends by hour 19. (If the owner ever shortens the deadline again, `cli.render_songs` (`cli.py:621-690`) builds one deck per song, cached on disk by `_disk_cached_deck` (`cli.py:593`), before a serial assembly; splitting those two is the first lever, and it is not in the PR sequence.)
- **No fan-out of one order over many machines** is needed; one machine can hold an order from upload to mix.

### 5.3 What the 20-order peak needs

Method [E]: GPU needed = 20 x GPU-h per order x 1.15 (margin for retries and tails) / 19 h; CPU running = 20 x vCPU-h x 1.15 / 22.5 h (renders included). (Script arithmetic: section 12.)

| Tracks per order | GPU, A5000-equivalent, running on average | = H100-class (x4) | = A10G-class (x0.8) | CPU running on average | Orders per day, GPU side, 1 / 2 H100-class |
|---|---|---|---|---|---|
| **120 (design)** | **3.1** | **0.8** | 3.9 | **34 to 74 vCPU** | 26 / 51 |
| 168 | 4.4 | 1.1 | 5.5 | 42 to 97 vCPU | 18 / 36 |
| 250 | 6.6 | 1.7 | 8.3 | 57 to 136 vCPU | 12 / 24 |

Relative GPU speeds are [E] from `OPS-PER-USE.md` (A10 0.9, A10G 0.8, H100 3 to 5, one A5000 = 1), not measured; the research session replaces them with the provider's actual cards. Worst-case peak of CPU 80 vCPU (aligned renders). Whisper on the GPU (the low case) halves the CPU.

The same figures answer "how many orders a day": one H100-class GPU is 26 orders a day at 120 tracks.

**Machines start on demand, by a controller** (`autoscale.py`): at each payment it recomputes `needed = remaining work / time to the earliest deadlines`, starts machines for any shortfall, and stops a machine after 10 idle minutes (billing granularity [U]). If the provider refuses a start (stock, quota), `capacity_short` is raised and admission (section 6) stops accepting.

### 5.4 Layouts, cheapest first

All are provider-neutral; a machine is described by what it must have. Prices are placeholders until the research session fills them.

| Layout | Machines | Each machine | Hours billed for 20 x 120 tracks | Notes |
|---|---|---|---|---|
| **A. One big box** | 1, on demand | GPU of at least 4 A5000-eq (one H100-class), 96 vCPU, 0.6 to 1.2 TB local disk, 100+ GiB RAM [U] | 13 to 18 h running (GPU 13 h, CPU 8 to 18 h in parallel) | cheapest; one box failing loses its in-flight orders (restart on a fresh box from the stored uploads: still in time unless it fails after hour 12) |
| **B. Two big boxes** (recommended minimum for resilience) | 2, on demand | half of A each: 4 A5000-eq GPU, 48 to 64 vCPU, 0.6 TB | about 6.5 to 9 h each, 13 to 18 h in total | same bill as A, finishes in about half the time, and one box can carry the burst alone if the other fails (13 to 18 h still fits) |
| **C. Whole-order GPU boxes** | 10 to 20, on demand | one A5000/A10G-class GPU, 8 vCPU or more, 60 GB disk | 163 to 295 box-hours | simplest (no sharing of boxes, no queue inside a box) and what RunPod pods do now; **3 to 6 times more GPU-hours than A/B** because the GPU idles during analysis and render |
| **D. Split pools** | GPU pool of about 4 A5000-eq and a CPU pool of 34 to 74 vCPU | | GPU 52 A5000-eq-h plus CPU 670 to 1,460 vCPU-h | cheapest if GPU hours are dear and CPU cheap, but moves 38 to 52 GB of stems per order (0.8 to 1.0 TB in a burst) through the object store, which needs more throughput and more adapters |

Cost template per burst of 20 x 120 tracks [E]: **layout A or B** = (GPU box hours, 13 to 18) x price of the box per hour; **layout C** = 163 to 295 x price of the cheap box per hour; **layout D** = 52 x price per A5000-equivalent GPU-hour + 670 to 1,460 x price per vCPU-hour. **Per order** divide by 20.

Worked example with the **reference prices already in the repo**, all placeholders: RunPod A5000 pod US$0.27 an hour [M] `GPU-TEST.md`, so C is 163 to 295 h x 0.27 = **US$44 to 80 per burst, US$2.2 to 4.0 per order (pre-launch)**; AWS g5.2xlarge (A10G, 8 vCPU) US$1.487 an hour [R] `OPS-PER-USE.md`, so 52 / 0.8 = 65 box-hours for the GPU side of D plus CPU: GPU about US$97 per burst (US$4.8 per order) before CPU. The H100-class rows have no price in the repo (the only one recorded was Azure's, US$9.98 an hour, no longer relevant); the research session supplies them. A one-box layout A at a price P per hour costs 13 to 18 x P per burst: at US$5 an hour about US$65 to 90, at US$10 US$130 to 180 [E].

**Control node, always on:** one small server (2 to 4 vCPU, 4 to 8 GiB, 100 to 200 GB for records and the queue database); its monthly price is the research session's.

### 5.5 If capacity is short

- Machines not available when needed (stock, quota): admission stops accepting beyond what is running or startable; orders already accepted keep their 24 h (a box that fails after hour 12 can lose them: this is why two boxes are the recommended minimum).
- With one H100-class GPU (the minimum): 26 orders a day at 120 tracks, 18 at 168. More orders a day need more GPUs, linearly.
- CPU stems are not a fallback (30 min per audio min).
- Lead time for any provider's GPU capacity or quota is unknown until the research session reports; the plan asks for it to be filed **6 weeks before launch** [E, a precaution].

## 6. Admission control (the coordinator's rule)

At the quote, before payment, the server simulates the schedule (earliest deadline first) on the machines running plus the machines the controller can start (limited to what the provider will grant, with their boot delay) and predicts a finish for the new order and for every accepted order.

1. **Accept unless the simulation predicts that the new order, or any accepted order, would miss its 24 h deadline.** The estimated finish is shown as an ETA in the quote and on the job page (it is usually far inside 24 h).
2. **In that rare case: refuse at the quote** with "try again later" and a `Retry-After`; **nothing is held or charged**.
3. A quote is not a reservation: capacity is held softly for the checkout window (a setting, 15 min) and **re-checked at payment** (`begin()`); if capacity is gone, the card hold is released and the customer told, so the clock never starts on an order that would miss.
4. The length for admission is the checkout estimate (about 30 songs an hour, or the fitted model), at the quote's hold length (estimate + 10%); the work is counted on the **uploads** (stems run on all of them), so a 250-song upload for a 4 h mix is simulated as 250.
5. The simulation replaces `max_queue` and generalises `stems_overrun_hours` (which has no answer on a GPU, bottleneck 4). An alert fires when a running order's predicted finish passes its deadline.
6. Setting: `DJAI_ADMISSION=strict|closed` (`closed` refuses every new order; used for rollback and maintenance).

## 7. Pre-launch on RunPod, the switch at T-3, UAE-only from launch

**Before launch** (development, load tests, internal and test audio only) the launcher runs `runpod`. **At launch minus 3 days** it runs the chosen UAE provider. **The switch is configuration, no code change**, which needs the UAE provider's adapter to exist before T-3 (PR 9). From launch, UAE-only applies to customer audio.

### 7.1 What is configuration

| Setting | Pre-launch | At T-3 |
|---|---|---|
| `DJAI_GPU_PROVIDER` | `runpod` | the UAE provider |
| `DJAI_GPU_REGION`, `DJAI_GPU_SPEC` (the machine's card, vCPU, disk) | A5000 pod, its data centre | the chosen machine type, a UAE region |
| `DJAI_GPU_SPEED` (x A5000), `DJAI_GPU_BOOT_S`, `DJAI_GPU_MAX_MACHINES` | 1, about 300, the account's cap | measured, about the boot time recorded, the granted capacity |
| `DJAI_OBJECT_STORE_*` (endpoint, bucket, keys) | the test store | the UAE store |
| `DJAI_DB_URL` (SQLite or Postgres), `DJAI_QUEUE` | test node | the UAE control node |
| Worker image | the same image | the same image |

Workers read and write audio through the object-store adapter (presigned URLs), never a provider-specific disk, so the same worker image runs everywhere. The capacity model (`capacity.py`: ETAs, admission, controller) reads the speed, boot and machine-cap settings, so the quotes change with the switch by themselves.

### 7.2 The production guard

`launcher.validate(settings)` runs at start-up and before every machine start:

- With `DJAI_PRODUCTION=1` the provider must be in the owner's UAE allowlist `DJAI_UAE_PROVIDERS` and the region in `DJAI_UAE_REGIONS`; the allowlists are **empty by default, so production refuses every provider until the owner fills them** after the research.
- With `DJAI_PRODUCTION=1`, `RUNPOD_API_KEY` in the environment refuses to start; the `fake` and `runpod` providers are refused.
- Unit tests per provider and region; a test that the fake and RunPod providers are refused in production.
- `DJAI_PRODUCTION=1` is set **at the switch (T-3)**, so the guard is on before any customer exists. That needs the owner's B10 values (`settings.py: owner_values_missing`, `app.refuse_unready_production`) filled in by T-3.

### 7.3 Lead-time items, to pull forward

| Item | Lead time | When |
|---|---|---|
| **The UAE provider decision** and its account | pending `HOSTING-OPTIONS-UAE.md` | now |
| GPU machine capacity or quota on that provider (stock, card, minimum commitment) | unknown until the research reports [U] | **file 6+ weeks before launch** |
| A real boot-to-ready time, a real stems rate on the chosen card, local disk throughput | needs the machine | as soon as access exists |
| The launcher adapter for that provider and its deploy descriptor | weeks | ready and dry-run **2+ weeks** before T-3 |
| The 4 h render measurement (time, RAM) on the chosen box | days | right after access |
| Model weights in the UAE object store (4.4 GB) | hours | before T-3 |
| Legal rows for the UAE-only wording (`OPS-PER-USE.md`, "Legal documents", adjusted to the chosen provider) | the owner's | before launch |

### 7.4 T-3 switch runbook (the owner's go/no-go at the end)

**Before T-3 (done):** provider chosen and its capacity granted and recorded; adapter and deploy descriptor dry-run; PRs of section 8 merged; the CI load test green; RunPod is the only GPU traffic so far.

**T-3 days, morning**
1. Deploy the control node, the store and the worker image on the UAE provider (its deploy descriptor), run the audio-store settings check (no versioning, no soft delete, write-once, 2-day lifecycle).
2. Flip the configuration of 7.1, fill the allowlists, set `DJAI_PRODUCTION=1`; remove `RUNPOD_API_KEY` from the production secrets.
3. The guard passes (7.2); `/health` ok; admission reports the new capacity.

**T-3 days, afternoon: smoke tests**
4. One 3-song order on test audio end to end; boot time and stems rate recorded; the guard test that a RunPod setting is refused.
5. A kill test: stop a worker mid-song and mid-render; both resume.

**T-2 days: the 20 x 4 h load test on the new provider**
6. Infra load test: 20 orders of 4 h shape (120 tracks), **fake engine** (scaled sleeps), real queue, store, controller and **real machine starts**. It asserts every order is ready within 24 h from payment on the simulated clock, the machine cap is held, no output is made twice. Cost: the machine-hours of a short run [E, a few hours of one box].
7. The owner may add **one real 4 h order on test audio** (about 8 to 15 h of one box) to replace the [E] rows of section 1 with a measurement.

**T-1 day: residency and rollback**
8. **Data-residency check** (no customer audio leaves the UAE after the switch): every machine, store and database in the UAE region; network egress of the workers limited to the UAE store, the queue and the model store; no RunPod host in the allow list; logs hold ids and counts only; weights from the UAE store; uploads go straight to the object store (the proxy in front of the web pages never carries audio); the self-audit runs clean.
9. **Rollback rehearsal.** Before launch (test audio only): set `DJAI_GPU_PROVIDER=runpod` again and re-run step 4. **After launch RunPod is not a rollback**: rollback is the second UAE provider if one is configured, or `DJAI_ADMISSION=closed` (new orders refused, running orders finish).

**T-0: the owner's go / no-go.** He reads: capacity granted, the load-test result, the residency check, the rollback rehearsal and the cost to date. No launch without his go.

## 8. Recommendation and PR sequence

**Recommended layout (provider pending): B, two on-demand big boxes** (each at least 4 A5000-equivalents of GPU, 48 to 64 vCPU, 0.6 TB disk) plus a small always-on control node, behind the neutral adapters of section 4; **A (one box) if the owner prefers the lowest bill and accepts the single point of failure**; RunPod pods (layout C) before launch. At 120 tracks: **the 20-order burst takes about 13 to 18 box-hours in total, and every order is inside 24 h**; the provider's price per box-hour sets the cost (the repo's reference prices give US$44 to 80 per burst on RunPod pods). Idle: the control node only.

Small PRs, each testable; branch `claude/...`, draft PR, CI green, merged by the coordinator.

| # | PR | Files (new unless noted) | Test | Size |
|---|---|---|---|---|
| 1 | **Load-test harness and baseline** | `tests/test_lean_web_capacity.py`, `tests/loadsim.py` (simulated clock, fake engine with scaled sleeps) | 20 x 120 synthetic songs through today's `JobManager`: asserts the section 3 numbers as the "before" | S |
| 2 | **TaskQueue adapter and fair scheduler** | `web/taskqueue.py` (`FileQueue`, `SqlQueue` on SQLite and Postgres), `web/scheduler.py` (earliest deadline `paid_at` + 24 h, round robin by account); `paid_at`, `deadline` on the job | Scheduler and lease-expiry units; the same contract tests run on `FileQueue` and `SqlQueue` | M |
| 3 | **JobStore adapter** | `web/jobstore.py` (`FileJobStore`, `SqlJobStore`: job, song rows, event log, version check); `jobs.py` through it; a per-job lock replaces the global one for polls | Existing suite unchanged; concurrent writers; poll latency flat while a job saves | M-L |
| 4 | **ObjectStore adapter and direct upload** | `web/objectstore.py` (local dir, S3-compatible), `routes/orders.py`, `guards.py`, `site-v3/src/create/**` (presigned upload); replaces `OPS-PER-USE.md` part B's Azure Blob | Fake store: 20 x 120 uploads without the app holding the bytes; size and type limits unchanged | L |
| 5 | **Idempotent stage tasks** | `web/tasks.py` (task keys, commit-if-absent outputs, fan-in), `pipeline.py` split into per-song and whole-order tasks, still one process | Kill at each stage and resume with no repeated stems; duplicate delivery gives one output; a killed render restarts | L |
| 6 | **Worker process split** | `web/worker_entry.py` (one task per process), web without the engine, no `worker.lock`, no `os.environ` edits; `deploy/Dockerfile.worker` | Two web processes on one store; a stalled task no longer exits the web process | L |
| 7 | **Admission control and ETA** | `web/capacity.py` (machine specs, rates, caps from settings; deadline simulation), `DJAI_ADMISSION`, `routes/public.py`, `routes/orders.py` (ETA in the quote, re-check at `begin()`); retires `max_queue` | Harness: the order beyond capacity is refused with `Retry-After`; an accepted order's finish within 20% of its ETA | M |
| 8 | **Launcher interface, RunPod and fake implementations, production guard** | `web/launcher.py` (`start/stop/status`, `fake`, `runpod` for test audio, `validate` of 7.2), receipts | Fake provider in CI; guard tests; the real RunPod run is a manual workflow on test audio only | L |
| 9 | **On-demand machine controller and the UAE provider adapter** | `web/autoscale.py` (start on payment, stop when idle, `capacity_short`); the UAE provider's `Launcher` implementation (after `HOSTING-OPTIONS-UAE.md`) and its deploy descriptor | Fake-launcher tests; the real provider dry-run in the T-3 runbook | M, then M |
| 10 | **24 h synthetic load test in CI** | extends PR 1: 20 orders x 120 tracks (and 168, 250), Intros, stems, small mixes, fake engine at the section 1.2 rates on a simulated clock, fake launcher with boot delays, injected machine and task failures | Passes when **every order is ready within 24 h of payment** on the layout's machines; an order predicted to miss is refused at the quote with no charge; no output made twice; fairness; ETA error under 20%; 100 status polls under a latency bound. **No paid GPU, no audio** | M |
| 11 | **T-3 runbook as a file** | `docs/T3-SWITCH.md` (section 7.4 with commands), a residency check script | Dry run on a test account | S |

Order: 1 -> 2 -> 3 -> 5 -> 6; 4 any time after 3; 7 after 2 and 3; 8 after 6; 9 after 8 and the research; 10 grows with every PR and lands complete last; 11 two weeks before T-3. The Azure-specific parts of the earlier plan (Azure Queue and Table adapters, autoscale Bicep, Container Apps) are gone; `infra/` stays as the archived Azure study.

## 9. Other products

The 24 h deadline covers Intros and Stems as well (coordinator, 3 Dec). The same machines carry the load.

| Product | Work per track | Load of 100 tracks of 3.5 min | Note |
|---|---|---|---|
| **Sonobolt Intros** (AED 5 a track, 1 to 10 min, `INTROS-PRODUCT.md` on PR #324) | stems 0.37 x length on a GPU; analysis, words, intro render about 5 min of 4 vCPUs per 3.5-min track [E: unmeasured there] | 2.2 A5000-h and 8.3 four-vCPU-h | A burst of 1,000 tracks is 22 A5000-eq-h, under half a day of one H100-class GPU |
| **Stems** | 0.37 x length on a GPU plus packing | 2.2 A5000-h | trivial next to the mixes |
| **Mastering** | not built or measured in this repo | unknown | **Cannot be sized**: needs the product spec and a measured rate |

## 10. Decisions

**Settled by the owner:** 24 h for every mix; one mode, at most 2 minutes per track; no Azure; RunPod before launch and a UAE provider from T-3; UAE-only from launch. **Settled by the coordinator:** the admission rule of section 6.

**Open for the owner:**

1. **The UAE provider**, after `HOSTING-OPTIONS-UAE.md`; and the allowlists of 7.2.
2. **Layout A (one box, lowest bill, single point of failure) or B (two boxes, recommended)** (section 5.4).
3. ~~The length estimator~~ settled: 120 tracks per 4 h is the design point (30 songs an hour, 120 s cap); 168 stays as sensitivity; `pricing.py` changes in the Mix single-mode PR, not here.
4. **A mastering product spec** (the 24 h already covers Intros and Stems).
5. **Spend approvals** when the time comes: the T-2 load test and the optional real 4 h order on test audio.

## 11. Unmeasured; measure before relying on this

- A real 4 h render at 120 and 168 tracks on one box: time, RAM; planning at those sizes; whether vCPU-hours really are conserved when 8 to 12 orders share 96 vCPU.
- Upload plus malware scan plus hashing throughput of the control node.
- The CPU stems rate of the default cascade end to end (30 is an estimate); the GPU rate on the chosen card (the relative speeds are estimates).
- Boot-to-ready of the chosen provider's machine; billing granularity; whether a single machine with a 4 A5000-equivalent GPU, 64 to 96 vCPU and 0.6 to 1.2 TB local disk exists at a reasonable price; stock and capacity.
- Local disk throughput for 8 to 12 orders in flight; RAM of a 120-song render.
- Average song length (3.5 min assumed); the real mix of MP3 and lossless; how many uploads exceed the songs used.
- Intros per-track CPU time; the mastering rate.

## 12. Arithmetic

- Audio min = 3.5 x tracks (120: 420). Stems GPU h = audio min x 0.37 / 60 = 2.59 (168: 3.63; 250: 5.40).
- Per-song CPU = tracks x (98 to 274 s) / 3600 (120: 3.3 to 9.1 h). Render = 240 min x (27 to 38 s) / 60 = 1.8 to 2.5 h. Critic 528 s. Verify 0.2 h. Planning 0.14 h. 6-vCPU hours 120 tracks = 5.6 to 12.2, x 6 = 33 to 73 vCPU-h per order.
- Serial render path on 4 vCPUs, slow end = 1.5 x (2.53 + 0.14 + 0.15 + 0.2) = 4.5 h.
- Window = 24 - 0.5 - 4.5 = 19 h. GPU running = 20 x 2.59 x 1.15 / 19 = 3.14 A5000-eq (168: 4.41). CPU running = 20 x (33 to 73) x 1.15 / 22.5 = 34 to 74 vCPU. Orders per day on S A5000-eq of GPU = S x 19 / (1.15 x 2.59): S = 4 gives 25.5.
- Layout C box-hours = 20 x (8.1 to 14.7) = 163 to 295; machines for 20 orders = ceil(20 / floor(23.5 / hours per order)) = 10 to 20.
- Reference prices: RunPod pod US$0.27 an hour; AWS g5.2xlarge US$1.487 an hour at 0.8 A5000; revenue 4 h x AED 99 = AED 396 = US$107.9.
