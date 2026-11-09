# Running Sonobolt with no monthly server: a pay-per-use design, audio in the UAE only

9 November 2026, revised the same day on the owner's decisions. Design only: nothing is built. The owner created the Azure resources listed under "Existing Azure resources" today; no other account was opened.

The owner's rules: no rented server and no monthly GPU; a month with no customers costs nothing or a few cents; **customer audio never leaves the UAE**; legal calls are the owner's.

Prices are public list prices read on 9 November 2026 from the providers' own APIs and pages (sources at the end), in US dollars (AED 3.67 per dollar). **Extrapolated** means worked out from `docs/GPU-TEST.md`, not measured. A price in a provider's price list proves the size is sold, not that a new account can get it: that is the gate below.

## What the app assumes today

One process. Records and audio on one local disk (`DATA_DIR`: JSON files, append-only JSONL, a hash-chained deletion log, hard links, file locks). Sign-in codes, pending sign-ups and rate limits in memory. The render worker is a thread of the web process. A cleanup thread every 10 minutes does the 24-hour deletion, mail retries and the daily self-audit. Uploads go through the app as one multipart request of up to 8 GB.

## The design

| Part | Runs on | Cost with no orders |
|---|---|---|
| Site | Cloudflare Pages (unchanged) | $0 |
| Web, accounts, records | Azure Container Apps, UAE North, consumption plan, minimum 0 and maximum 1 replica, **default scale-down delay (300 s)**, image without torch. Nothing calls it on a timer, so with no visitors it sleeps | $0 (free monthly grants: 180,000 vCPU-s, 360,000 GiB-s, 2 M requests; arithmetic below) |
| Malware scan (PR #234) | ClamAV `clamd` as a sidecar container of the web app, scaling to zero with it; `DJAI_CLAMD` points at it; the daily cron job (not the sidecar, which sleeps with the app) runs freshclam and writes the signatures to the share; clamd loads them from the share when it starts. clamd needs about 3 GiB, so the web replica becomes the 2.0 vCPU / 4.0 GiB pair while awake, and the first scan after idle waits about 30 to 60 s while signatures load (the upload page shows "checking your files") | $0 asleep; see the arithmetic below |
| Records disk | Azure Files share (SMB), UAE North, mounted into the app: our JSON files and logs stay as they are | about $0.06 for 1 GB (TransactionOptimized, $0.06 per GB-month) plus about $0.65 for the tick job's SMB operations (432,000 × $0.015 per 10,000; operation count unmeasured) |
| Audio, 24 hours | Azure Blob, UAE North, hot, $0.0203 per GB-month; the browser uploads in blocks straight to it | $0 empty |
| Timers | Azure Container Apps scheduled jobs (cron), **the same small image, mounting the same share, never calling the web app**: a tick every 10 minutes (24 h audio deletion, mail retry, self-audit) and the nightly records backup | $0 (inside the free grants; arithmetic below) |
| Records backup | Encrypted with `age` (the owner keeps the private key offline) into a second storage account, UAE North, geo-redundant to UAE Central; 14 copies kept | cents |
| GPU worker | A machine in a UAE region started for one order, deleted when it ends (below) | $0 |
| Model weights (4.4 GB, public) | A Blob container, UAE North. **Cloudflare R2 is dropped**: nothing needs it | cents |
| Image registry | GitHub's container registry (free). Not Azure Container Registry: a standing fee, about $5 a month, unverified | $0 |

**Total at zero customers: about $0.75 to $1 a month, unmeasured** (the tick job's SMB operations about $0.65 dominate; the 4.4 GB of weights 4.4 × $0.0203 = $0.09; the share about $0.06; backups cents; the first draft said three to five cents, which its own rates contradict). Supabase is not used (below).

## Existing Azure resources (created by the owner on 9 November 2026)

Everything below already exists; **the infrastructure definition (part A) adopts it as `existing` resources and must not create duplicates.**

| Resource | Value |
|---|---|
| Resource group | `sonobolt-uae`, UAE North. Every other Azure resource of this design goes in it |
| Email Communication Service | `sonobolt-email`, data location UAE; custom domain `notify.sonobolt.com` (domain verification in progress) |
| Budget | `sonobolt-monthly`, $20 per month, alerts at 50% and 100%, on billing account `AzureSignup` |

**Email.** The app sends through Azure Communication Services SMTP: host `smtp.azurecomm.net`, port 587 (STARTTLS), sender `noreply@notify.sonobolt.com`, Reply-To `support@sonobolt.com` (the app's existing default). In the app's settings: `DJAI_SMTP_HOST=smtp.azurecomm.net`, `DJAI_SMTP_PORT=587`, `DJAI_MAIL_FROM=noreply@notify.sonobolt.com`, `DJAI_MAIL_REPLY_TO=support@sonobolt.com`, `DJAI_EMAIL_PROVIDER=Microsoft (Azure Communication Services)`, `DJAI_EMAIL_PROVIDER_COUNTRY=United Arab Emirates`. The SMTP user and password are secrets: Container Apps secrets, never in Git. The legal documents' email provider becomes Microsoft (Azure Communication Services, UAE) (list below).

**Why the web app must be allowed to sleep: the arithmetic** (rates from the Azure price API, UAE North: $0.000024 per vCPU-s active, $0.000003 per vCPU-s idle, $0.000003 per GiB-s; free per subscription per month: 180,000 vCPU-s and 360,000 GiB-s). A web replica kept awake all month at 0.25 vCPU and 0.5 GiB uses 0.25 × 2,592,000 s = 648,000 vCPU-s and 0.5 × 2,592,000 = 1,296,000 GiB-s; billed active, that is (648,000 − 180,000) × 0.000024 = $11.23 plus (1,296,000 − 360,000) × 0.000003 = $2.81, **about $14 a month**, nothing sold. So no timer may call the web app (a call every 10 minutes keeps it awake for good), and the scale-down delay stays at the default. With no visitors the web app uses nothing. The cron container does the timer work instead: 4,320 runs a month × an assumed 20 s × 0.25 vCPU = 21,600 vCPU-s and 43,200 GiB-s (0.5 GiB), plus the nightly backup (30 × 30 s × 0.25 vCPU = 225 vCPU-s), about 12% of the vCPU grant and 12% of the memory grant, so **$0**; the grants cover runs of up to 166 s each. Visitors: 100 wake-ups a month of about 330 s each, at the 2.0 vCPU / 4.0 GiB size the malware-scan sidecar needs, is 66,000 vCPU-s and 132,000 GiB-s; with the timers that totals about 87,800 vCPU-s and 175,700 GiB-s, still inside the grants (49% and 49%); the 20 s run time is unmeasured, and the grants are shared with anything else in the subscription.

**With the malware-scan sidecar** (decided 9 Nov 2026): awake, the replica is 2.0 vCPU and 4.0 GiB, so it costs 2.0 × 0.000024 + 4.0 × 0.000003 = $0.000060 per second, about **$0.22 per awake hour**. The free grants cover the first 180,000 / 2.0 = 90,000 s and 360,000 / 4.0 = 90,000 s, about **25 awake hours a month**, before the cron jobs' share. Asleep it is still $0, and the timers do not run clamd. Estimate per order: the app is awake while the customer uploads and pays (plus the 300 s scale-down delay), not while the GPU worker mixes. Unmeasured; check the first real orders.

## GPU inside the UAE: what exists

**Azure, UAE North** (retail price API, Linux, pay as you go; UAE Central lists only 8-GPU ND A100 v4 at $60.9 per hour and a GB200 size, so it is no option):

| Size | GPU | vCPU | $/hour | Notes |
|---|---|---|---|---|
| NV6 / NV12 / NV18 ads A10 v5 | 1/6, 1/3, 1/2 of an A10 (4, 8, 12 GB) | 6, 12, 18 | 0.649 / 1.298 / 2.288 | Too small a share |
| **NV36ads A10 v5** | one A10, 24 GB | 36 | **4.576** | Graphics-class vGPU with a GRID licence: Microsoft's page does not say CUDA compute works. **Must be tested** |
| NC40ads H100 v5 | one H100 (NVL) | 40 | **9.98** | Real CUDA; hard to get a quota for |
| NC24l / NC36 / NC72 … RTX PRO 6000 v6 | Blackwell 96 GB, sizes under 128 vCPU | 24 to 336 | 1.617 to 23.7 | Microsoft Learn lists only 128+ vCPU sizes, so the cheap sizes are probably not generally available: unverified |
| ND A100 v4, ND H100/H200/MI300X | 8 GPUs | 96 | 46.9 to 140 | Far too big |

Not offered in UAE North: T4, V100, the small NC A100 v4 sizes. Azure's serverless GPU (Container Apps) is not in UAE North either (nearest Central India, West Europe, France, Italy, Sweden).

**Conditional option 2: AWS, me-central-1 (UAE)**, used only if Azure's GPU fails Gate 0 (it is one more account and one more bill, which the owner wants to avoid). AWS price file of 7 November 2026; the AWS instance-types page lists G5, G6, G6e and P5en for this region: g6.xlarge (L4 24 GB, 4 vCPU) $0.988 · g5.xlarge (A10G 24 GB, 4 vCPU) $1.234 · **g5.2xlarge (A10G, 8 vCPU, 32 GiB) $1.487** · g6e.xlarge (L40S 48 GB) $2.283. Real CUDA, standard drivers.

**Quota for a new account.** AWS (official table): "Running On-Demand G and VT instances" default **0**, adjustable in Service Quotas; AWS raises quotas automatically with use. Azure: Microsoft's quota page gives no default table; Microsoft Q&A answers say N-series families start at 0 on new pay-as-you-go subscriptions. Request in the portal's Quotas page, usually answered in minutes, otherwise a support ticket. Free trial subscriptions cannot get GPU quota.

**Billing and start.** Azure: a deallocated VM is not billed for compute (its disks and IPs are); the page does not state the billing granularity and I did not confirm per-second billing today. AWS: not re-confirmed today (AWS documents per-second billing with a 60-second minimum for Linux). **Boot to a ready container: neither provider publishes it; my estimate is 5 to 8 minutes** (VM start, driver image, pull of an 8 GB image from GitHub's registry, 4.4 GB of weights from Blob), **unmeasured**. The machine is created per order from a stock GPU image with a start script and its disk set to delete with it, so nothing stands between orders.

### Cost of a mix, with the arithmetic

GPU-TEST measured stems on an RTX A5000 at 0.37 minutes per audio minute. Its extrapolated whole job (8-hour DJ mix, 17 to 27 hours) splits into stems **0.69 h per mix hour** (GPU-bound) and the rest **1.44 to 2.69 h per mix hour** (Whisper on CPU, analysis, render: CPU-bound, measured on a 6-vCPU pod). So the GPU only matters for a quarter of the time, and an expensive GPU is wasted the other three quarters.

Relative GPU speed (my estimate from NVIDIA's published tensor throughput and memory bandwidth, not measured here): A10G about 0.8 of an A5000, A10 0.9, H100 3 to 5. CPU phase: assume the same time with 6 vCPUs, 0.75 of it with 8 vCPUs, 1.5 times with 4. Revenue is $27.2 per mix hour (AED 100). Start-up overhead 0.15 h billed per order.

| Option | How | Per mix hour | 1 h mix | 4 h mix | Share of sale |
|---|---|---|---|---|---|
| AWS g5.2xlarge, whole job on it (conditional option 2) | 1.94 to 3.55 h × $1.487 | $2.9 to 5.3 | $3.1 to 5.5 | $11.7 to 21.3 | 11 to 20% |
| Azure NV36ads A10, whole job on it | 1.94 to 3.55 h × $4.576 | $8.9 to 16.2 | $9.6 to 16.9 | $36 to 66 | 33 to 60% |
| Azure NV36ads A10, **split**: stems on it, the rest on a 4-vCPU CPU job in Container Apps ($0.43 per hour) | 0.77 h × $4.576 + 2.2 to 4.0 h × $0.43 | $4.4 to 5.3 | $5.1 to 6.0 | $18 to 22 | 17 to 20% |
| Azure NC40ads H100, split | 0.17 h × $9.98 + the CPU job | $2.6 to 3.5 | $4.1 to 5.0 | $12 to 15 | 11 to 14% |

Reading it: **on Azure, a whole-job GPU machine costs a third to a half of the sale, so Azure needs the split** (stems on the GPU machine, everything else on cheap CPU, passing stems through Blob in the same region: about 20 GB for a 4 h mix, free inside a region). The H100 split is the cheapest Azure row, but its quota is the least likely to be granted. The AWS whole job is the simplest and about as cheap as the best Azure split row, but needs the second account. The CPU job's 8 GiB limit and the 4 h mix's memory need are unmeasured.

### Recommendation

**Production GPU, in this order of preference** (owner's decision, 9 November 2026):
1. **Azure UAE North, if Gate 0 shows it works** (preferred: one account, one bill, everything in the UAE, a similar per-order cost with the split design: stems on the GPU machine, the rest on CPU Container Apps jobs). `DJAI_GPU_PROVIDER=azure`.
2. **AWS me-central-1 g5.2xlarge, if Azure's GPU fails Gate 0** (still in the UAE; the owner then opens an AWS account and requests the quota a few days before launch). `DJAI_GPU_PROVIDER=aws`.
3. **RunPod Secure Cloud, only if neither UAE option can be obtained**, with the legal rows at the end naming it as a processor abroad. `DJAI_GPU_PROVIDER=runpod`.

**Corrected cost per order, owner's reference case: a 4 h mix built from 150 songs** (estimates, to be measured; the table above assumed fewer songs, so for this case it is superseded): **RunPod about $9 to 14, AWS UAE about $16 to 29**; Azure UAE North with the split design is expected in the same range as AWS (to be measured at Gate 0). Keeping audio in the UAE costs roughly twice the RunPod price, about 15 to 27% of the AED 400 sale (AED 400 is $109).

**RunPod Secure Cloud** (24 GB serverless, $0.75 per hour as listed; its data centers are outside the UAE as far as I could read) has two roles:
- **Build and test (owner's decision, 9 November 2026):** the GPU worker runs on RunPod Secure Cloud with the existing account, **test audio only, never a customer's upload**, with the balance floor in `tools/stemlab/spend.json` as the spending stop. No customer data is involved, so no legal row is needed for this phase.
- **Production: not allowed unless the privacy documents name it.** Production start must **refuse `runpod`** unless the privacy documents name RunPod as a processor (a check in part C's start-up validation, listed in the build plan; not code now). Using RunPod for customers also needs the owner's written change of the UAE-only rule.

**Speed: parallel analysis across worker machines (build item, part C).** One machine does the songs one after another, which is why a 4 h mix is 8 to 14 hours of wall time. The per-song work (stems, beats, lyrics, structure) is independent between songs; only the plan and the render need all of them. The worker launcher starts several machines for one order, each takes a share of the songs and writes its analysis files to the order's storage prefix, then one machine plans and renders. Target: **a 4 h, 150-song mix finishes in roughly 3 to 5 hours at about the same cost** (the same machine-hours spread over more machines, plus start-up overhead per machine, about 6 to 8 minutes each: unmeasured). It needs the engine's per-song cache layout (already keyed per song) and a quota large enough for several machines at once.

**Gate 0 (before launch, in the owner's existing Azure subscription; a test of under $10).** Request quota in UAE North for NV36ads A10 v5 (36 vCPUs) and, as a second try, NC40ads H100 v5 (40 vCPUs); enough for the parallel machines once it works. Then, on one test mix of test audio: (a) **does CUDA and PyTorch run on the NV36ads A10 v5** (GPU visible, one song through `stems_local`); (b) **the split design**: stems on the GPU machine, everything else on CPU Container Apps jobs, passing stems through Blob; **measure wall time and cost** against the table above; (c) time from the start call to a running container; (d) the `flock` and rename tests below. **Decision:** if (a) and (b) work, production uses Azure UAE North for everything. If Azure's GPU cannot be obtained or fails, the owner opens an AWS account and requests the G and VT quota in me-central-1 (an owner action due a few days before launch; approval time is unverified, so ask early) and the same test runs on g5.2xlarge. Only if neither can be obtained does production stay on RunPod Secure Cloud, with the legal rows below. Until Gate 0, building and testing proceed on RunPod with test audio.

## Web tier and records

| | Azure Container Apps, UAE North | Google Cloud Run | Fly.io |
|---|---|---|---|
| Idle cost | $0 (grants above) | not read | about $0.30 to 0.50 a month (stopped machine and volume are billed) |
| Location | **UAE** | no UAE region (Doha, Dammam, Tel Aviv) | no Dubai region on the page read |
| Big uploads through the app | not safe: do not rely on it | 32 MiB per request over HTTP/1 | works |
| Code change | direct-to-Blob upload, timers | same | least |

Pick: Container Apps. Records stay as our files on the Azure Files share (no change to accounts, invoices, retention or the deletion log).

**Why not Supabase.** The free plan pauses a project after a week without activity, so the first customer after a quiet week meets a dead sign-up, and it has no backups. The paid plan starts at $25 a month, which breaks the zero rule. It has no Middle East region (nearest Mumbai, Frankfurt). Using it means rewriting about 1,800 lines of storage code (accounts 666, invoices 305, retention 380, deletion log 500). Supabase Auth would replace a tested sign-in (email code, sessions, Terms acceptance evidence, age check, per-browser binding, rate limits, deletion) with one that does not produce our evidence records, and it would need a new security review for nothing gained. Cloudflare D1 and R2 objects have the same rewrite cost and no Middle East location.

**Locks on the share.** The app takes `fcntl.flock` locks: `worker.lock` (non-blocking, held for the life of the process, `jobs.py`) and a blocking lock around each deletion-log append (`deletion_log.py`). Linux 5.5 and later emulate `flock` over SMB with byte-range locks, which works across machines **unless the mount uses `nobrl`**; Container Apps documents neither its mount options nor its kernel. So it is unproven. With one replica, the in-process locks already serialize threads, and the file locks add nothing. **What breaks if a second replica ever runs** (a rolling update briefly keeps the old revision while the new one starts, and a wrong scale setting): if the SMB lock works, the second process stops at start (the existing `worker.lock` check) and the deploy fails safely; if it does not, both write `accounts.json` (lost updates) and the deletion log (two lines with the same previous hash, a forked chain). **The cron container is a second process on the same share by design**, so cross-process safety is a requirement, not only a deploy hazard. Rule for the tick job (part C): it writes only the deletion log (the existing locked append), each job's `job.json` (under a lock file next to it, re-read inside the lock), invoice delivery state and the daily audit file; it never touches `accounts.json`, the sign-in files or `worker.lock`. The accounts sweep (raw IP to hash after 2 years, sign-up and order lines after 6) has clocks of years, so the web process runs it when it wakes. If the real mount fails the lock test, the tick job and the web app use an Azure Blob lease as the one lock. Rules: maximum replicas 1; deploys stop the old revision first; **a start-up self-test** where a child process must fail to take the lock the parent holds, or production refuses to start; if the real mount fails the test, use an Azure Blob lease as the lock instead (a true distributed lock). Rename-over-existing (`atomic_write_json`) on SMB is also tested at Gate 0.

## Audio store, attestation and deletion proof

1. **Write-once uploads.** The storage account is defined with: blob soft delete **off**, container soft delete **off**, versioning **off**, change feed **off**, no replication, no public access, shared-key access off. Azure's own default is on: portal-created accounts get blob and container soft delete with 7 days, while CLI and PowerShell accounts do not; so the infrastructure definition states every one of these settings explicitly and a check fails the deploy if any differs. Upload links are user-delegation SAS for **one blob, permission Create only** (Microsoft: Create writes a new blob; overwriting needs Write), 15 minutes, HTTPS only, plus `If-None-Match: *` on the final block commit. No link carries Delete. Whether Put Block works under Create-only is tested at Gate 0; if not, the final commit is done by the web tier.
2. **Order record.** At order time the web tier reads each blob's properties and stores **name, size and ETag** in the order and in `attestation.json`. An overwrite is impossible, so the ETag identifies the exact bytes.
3. **Hash at job start.** The worker downloads each blob with `If-Match: <ETag>`, computes the SHA-256 and sends it to the web tier, which **appends** it to the attestation (a second, signed section; the first section is never rewritten) and writes the hash into the deletion log when the blob is deleted.
4. **One chain.** The deletion log stays one hash chain on the share with two writers, the web app and the tick job, each appending only under the log's lock (see Locks), so the chain stays a single sequence. The worker holds no log. When it deletes its scratch files it posts a **receipt** (path class, size, SHA-256, time, method), signed with a key given to that one machine, to an internal web endpoint, which appends the lines. The web tier deletes blobs itself, through the same logged path (`method: blob_delete`).
5. **Backstop.** A lifecycle rule deletes any audio blob older than 2 days. The daily self-audit lists the container instead of walking a disk and raises the same alert for anything past its time.
6. **No second copy.** No snapshots, replication or backup of the audio account; share snapshots are allowed because the share holds records only. The GPU machine is created with its disk set to delete with it and a hard time limit that terminates it; it uses no network volume. Its logs carry ids and counts only (a test enforces it).
7. **Records backup** (`tools/ops/backup.py`, `restore.py`, tested in `tests/test_lean_ops_backup.py`): an allow-list by name (invoices, each job's `job.json` and `attestation.json`, `accounts/accounts.json`, `audits/*.json`, `*.jsonl`); a listed file that looks like audio stops the run before any output; the restore applies the same rule to what it reads and refuses anything else. A new archive replaces the oldest of 14, so a record the app has purged leaves the backups within 14 days (Privacy 7: backups follow the same periods).

## Legal documents: exact changes (UAE-only processing)

For the legal agent. With production GPU option 1 or 2, nothing in them says audio leaves the UAE; option 3 (RunPod) has its own rows at the end.

- `PRIVACY.md` and `PRIVACY.ar.md` section 3, the hosting row: replace `[HOSTING PROVIDER]` and `[SERVER COUNTRY]` with Microsoft (Azure, data center UAE North, Dubai) and United Arab Emirates.
- Same section, the email row: replace `[EMAIL PROVIDER]` and `[EMAIL PROVIDER COUNTRY]` with Microsoft (Azure Communication Services, data location UAE) and United Arab Emirates. `PDPL-RECORD.md` section 5, the email row: the same, processor, in country. Set `DJAI_EMAIL_PROVIDER` and `DJAI_EMAIL_PROVIDER_COUNTRY` to match.
- Same section, **new row**: "Amazon Web Services, region Middle East (UAE) | Your audio files and the working files made from them, for the hours the mix takes; the temporary machine and its disk are deleted when the job ends | Processor | United Arab Emirates". (Only if the AWS option is the one chosen at Gate 0; if the GPU is on Azure, no new row, since Microsoft is already there.)
- Same section: "run on the servers that run the App" becomes "run on servers we rent in the United Arab Emirates"; keep "We do not send your audio to any outside stem-separation provider" and add "Your audio is stored and processed only in the United Arab Emirates."
- `PRIVACY.md` section 7: "Audio is stored as ordinary files on the server's disk" becomes "Audio is stored in cloud object storage and on the disks of temporary machines, all in the UAE, encrypted at rest by the provider; the App adds no encryption of its own." "Each job has its own storage folder" becomes "its own storage area". Add "We switch off soft delete, versioning and snapshots for the audio store." The sentence on records in an encrypted backup stays and now names the 14-copy rule.
- `DELETION-PROOF.md` 2.3: replace the host list with the storage settings of point 1 above, the GPU machine's delete-on-end disk and time limit, the lifecycle backstop, and the evidence exports (`az storage account blob-service-properties show` and `az storage account show` for the storage accounts; AWS `describe-instances` records for each machine, kept monthly). 2.1: add reason/method values `blob_delete`, `worker_scratch` and the signed-receipt origin. Section 5: add "the provider's own replication inside the data center is not a backup we control".
- `PDPL-RECORD.md` section 5: hosting row becomes Microsoft (Azure UAE North), processor, in country, no Article 22/23 transfer; add AWS (me-central-1, UAE) as above if chosen; Cloudflare stays (Pages, IP address and request details). Section on security measures: add one-blob Create-only links of 15 minutes, write-once uploads, signed worker receipts, encrypted records backup with the key held offline.
- `CODE-CHANGES.md`: D5 and D6 (host settings now per the list above), R1 (the backup now exists), a new row for the receipt endpoint and the worker.
- `CHECKLIST.md` 2.2 and B10: the server-location paragraph is now satisfied (UAE); set `DJAI_HOSTING_PROVIDER`, `DJAI_SERVER_COUNTRY=United Arab Emirates`.
- **Only if production uses RunPod (option 3; the owner first changes the UAE-only rule). Exactly these rows:** (1) `PRIVACY.md` and `PRIVACY.ar.md` section 3: new row "RunPod | your audio files and the working files made from them while the mix is made, destroyed when the job ends | Processor | the country of the chosen RunPod data center"; (2) the same section's two sentences saying audio stays in the UAE ("Your audio is stored and processed only in the United Arab Emirates", "run on servers we rent in the United Arab Emirates") are replaced by a statement that processing happens in that data center's country; (3) `PRIVACY.md` section 7: the audio-store sentence names the worker's disk abroad; (4) `PDPL-RECORD.md` section 5: new row, processor abroad, Article 23(1)(a) processor contract, with RunPod's terms kept on file; (5) `DELETION-PROOF.md` 2.3: the worker section records RunPod's settings (no network volume, results kept 30 minutes, ids and a done flag only) and its monthly evidence export instead of the cloud VM exports; (6) `CHECKLIST.md` 2.2: the copyright territoriality note applies again, and the server-location line is no longer satisfied; (7) `DJAI_GPU_PROVIDER=runpod` is allowed in production only after these rows are merged.

## What the code must change, and who owns what

| Part | Size | Files (exclusive) | Interface it must keep |
|---|---|---|---|
| **A. Infrastructure definition** | Medium | `infra/**` (Bicep for Azure, **adopting the existing resource group `sonobolt-uae`, Email Communication Service `sonobolt-email` and budget `sonobolt-monthly` as `existing`, creating none of them again**: storage accounts with the explicit settings, lifecycle, Files share, Container Apps environment, web app, cron jobs, the GPU machine template; only if option 2: AWS launch template, role, security group, quota notes), `.github/workflows/infra-check.yml` | Names of the storage containers, the share mount path `/data`, env var names (below) |
| **B. Direct upload** | Large | `src/djai/lean/web/blobstore.py` (new), `routes/orders.py`, `guards.py`, `static/index.html`, `site-v3/src/create/**`, their tests | `blobstore.issue_upload(job_id, name, size) -> links`, `blobstore.properties(key) -> {size, etag}`, `blobstore.delete(key)` |
| **C. Worker split and receipts** | Large | `src/djai/lean/web/worker_entry.py`, `launcher.py`, `tick.py` (new: `python -m djai.lean.web.tick`, the cron entry), `routes/internal.py` (receipt), `jobs.py`, `retention.py`, `deletion_log.py`, `self_audit.py`, `app.py`, `deploy/Dockerfile.worker`, tests | `Launcher.start(job_id, share) -> handle` and `stop(handle)` (RunPod for test audio, Azure for production, AWS only if Azure fails Gate 0; several machines per order for parallel per-song analysis; start-up validation refuses `DJAI_GPU_PROVIDER=runpod` in production unless the privacy documents name RunPod); `POST /internal/receipt` signed; `python -m djai.lean.web.tick` safe to run beside the web process (rule in "Locks on the share") |
| **F. Sign-in state on the share** | Small | `src/djai/lean/web/accounts.py` and its tests | One-time codes (already an HMAC, 10 minutes, 5 tries), pending sign-ups and the sign-in rate-limit counters kept in a small file under `accounts/` (atomic write, expired entries dropped), so a sleeping and waking web app loses nothing; behaviour and limits unchanged |
| **D. Timers, backup, monitoring, runbook, site deploy** | Medium | `tools/ops/**`, `.github/workflows/site-production.yml`, `docs/OPS-RUNBOOK.md`, `tests/test_lean_ops_*.py` | Backup job reads the share and writes `age`-encrypted archives; the tick job is defined in A and coded in C; nothing calls the web app |
| **E. Legal documents** | Small | `docs/legal/**` | The list above |
| **Gate 0 (owner, then one agent)** | Small | `docs/OPS-GATE0.md` (results) | Decides Azure, AWS or RunPod for part C's launcher (order of preference above) and settles the lock question |

Environment names shared by A, B and C: `DJAI_BLOB_ACCOUNT`, `DJAI_BLOB_CONTAINER_AUDIO`, `DJAI_BLOB_CONTAINER_MODELS`, `DJAI_GPU_PROVIDER` (`runpod` for build and test with test audio only; `azure` for customers, `aws` only if Azure fails Gate 0; production refuses `runpod` unless the privacy documents name it), `DJAI_WORKER_RECEIPT_KEY`. Sign-in codes, pending sign-ups and the sign-in counters move off memory (part F), so the scale-down delay stays at the default and the app can sleep. Invoices, mail, compliance and admin code do not change.

## Site: production deploy (part D)

`.github/workflows/site-production.yml`: manual only, its own Pages project (`vars.CF_PAGES_PROJECT_PRODUCTION`, default `sonobolt-site`), the preview's build and checks, no noindex rewrite, secrets by name only (`CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`, in the `production` environment). It passes `SONOBOLT_POSTHOG_KEY` and `SONOBOLT_POSTHOG_HOST` from repository variables to the build (the key is PostHog's public client key); `site-preview.yml` does not, so preview traffic is not counted. Rollback is the same workflow with `ref` set to an earlier commit or tag.

**First-deploy check:** PostHog's DPA must show "signed" (PostHog, Organization, Legal documents) before the first production deploy that carries the key. The workflow refuses to run with the key set unless `posthog_dpa_signed` is ticked. Pointing the custom domain at the project is a dashboard step for the owner.

## Not verified

Boot-to-ready time on either cloud; CUDA on the Azure A10 vGPU; whether Put Block works under a Create-only link; the Container Apps mount's lock behaviour and rename semantics; the Container Apps ingress limit; whether the small Blackwell sizes are sold in UAE North; GPU stock and quota approval on both clouds; per-second billing granularity on both clouds today; the relative GPU speeds (estimates); the whole-job times (extrapolated from one 10-song run); an 8 GiB CPU job being enough for a 4 h mix.

## Sources

Azure VM and Container Apps, Blob and Files prices: `prices.azure.com` retail API, regions `uaenorth` and `uaecentral`. Azure VM states and billing: learn.microsoft.com/azure/virtual-machines/states-billing. NVadsA10 v5 sizes: learn.microsoft.com/azure/virtual-machines/sizes/gpu-accelerated/nvadsa10v5-series. NC RTX PRO 6000 v6 sizes: learn.microsoft.com/azure/virtual-machines/sizes/gpu-accelerated/nc-rtxpro6000-bse-v6-series. Quotas: learn.microsoft.com/azure/quotas/per-vm-quota-requests (default zero: Microsoft Q&A answers). Serverless GPU regions: learn.microsoft.com/azure/container-apps/gpu-serverless-overview. Free grants: azure.microsoft.com/pricing/details/container-apps. SAS permissions: learn.microsoft.com/rest/api/storageservices/create-service-sas. Soft-delete defaults: learn.microsoft.com/azure/storage/blobs/soft-delete-blob-enable. SMB `flock`: Linux man-pages patch "flock.2: add CIFS details" and Microsoft's Linux SMB mount guidance (`nobrl`). AWS prices: `b0.p.awsstatic.com` price file for Middle East (UAE), published 2026-11-07; instance types by Region: docs.aws.amazon.com/ec2/latest/instancetypes/ec2-instance-regions.html; default quotas: docs.aws.amazon.com/ec2/latest/instancetypes/ec2-instance-quotas.html. RunPod: runpod.io/pricing. Supabase: supabase.com/pricing and /docs/guides/platform/regions. Cloudflare R2 and D1 pricing pages. Cloud Run: docs.cloud.google.com/run/quotas. Fly.io: docs.fly.io/about/pricing.
