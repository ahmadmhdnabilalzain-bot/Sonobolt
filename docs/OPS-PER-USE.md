# Running Sonobolt with no monthly server: a pay-per-use design

9 November 2026. Design note only; nothing here is built, no account was opened, no money was spent. It answers the owner's rule: no rented server, no monthly GPU, a month with no customers costs nothing or a few cents.

Prices are public list prices read on 9 November 2026 (sources at the end), in US dollars (AED 3.67 per US$). **Extrapolated** means worked out from `docs/GPU-TEST.md`, not measured. **Aggregator** means a third-party price site, not the provider's own page.

## What the app assumes today

One process. Records and audio on one local disk (`DATA_DIR`: JSON files, append-only JSONL, a hash-chained deletion log, hard links, file locks). Sign-in codes, pending sign-ups and rate limits in memory. The render worker is a thread of the web process. A cleanup thread every 10 minutes does the 24-hour deletion, mail retries and the daily self-audit. Uploads go through the app as one multipart request of up to 8 GB. None of that fits a service that is asleep when nobody visits, so the design has to split the app into three parts.

## The split

| Part | What it does | Runs on | Idle cost |
|---|---|---|---|
| Site | Static pages | Cloudflare Pages (unchanged) | $0 |
| Web and records | Accounts, orders, quotes, status, invoices, deletion log, email | A scale-to-zero container, one replica at most | about $0 |
| Audio store | Uploads and the finished mix, for hours | Object storage with a delete after 24 hours | $0 when empty |
| Worker | Stems, analysis, render: one job per order | Per-second GPU, started by an order, gone when it ends | $0 |

## (a) The web app on a scale-to-zero container

| | Azure Container Apps, UAE North | Google Cloud Run | Fly.io auto-stop machines |
|---|---|---|---|
| Cost at zero orders | $0: free each month 180,000 vCPU-s, 360,000 GiB-s, 2 M requests. Beyond: $0.000024 per vCPU-s active, $0.000003 idle, $0.000003 per GiB-s | Free tier and per-second billing exist; I could not read the price page, so no figure | A stopped machine costs its image storage, $0.15 per GB-month; a volume $0.15 per GB-month even when stopped: about $0.30 to $0.50 a month for a small app. No free tier |
| Location | **UAE (Dubai)** | None in the UAE: nearest Doha, Dammam, Tel Aviv | No Dubai region on the page I read |
| Upload through the app | Unknown request limit and a short ingress timeout: do not send GBs through it | **32 MiB per request over HTTP/1**, 60 min timeout | No stated cap; the app would still stream GBs |
| Disk for the records | Azure Files mount, $0.0304 per GB-month (1 GB about $0.03) | No ready POSIX disk at zero idle | A volume: real disk, almost no code change |
| Background work while asleep | None: needs an outside tick (below) | Same | Same |
| Cold start | Seconds for a small image (not measured) | About 5 s for the instance | Seconds (not measured) |

The web image must not carry torch and the models: it is a separate, small image. Do not use Azure Container Registry (a standing fee, about $5 a month, unverified); GitHub's registry is free.

**Pick: Azure Container Apps in UAE North**, because the customers' names, emails, phone numbers and invoices then stay in the UAE. Fly.io is the fallback if the Azure disk behaves badly: it needs the least code and sits outside the UAE.

## (b) The heavy work on a per-second GPU

Measured on a RunPod A5000: stems 0.37 minutes per audio minute (GPU-TEST). Whole job on one A5000, extrapolated: **2.1 to 3.4 hours of wall time per mix hour** (so 1 h mix: 2.1 to 3.4 h; 4 h mix: 8.5 to 13.5 h). The whole pipeline running on the GPU worker is the simple version; moving render and Whisper to a CPU job later would cut the bill about in half. Revenue per mix hour: AED 100, about $27.

| | RunPod Serverless (Secure Cloud) | Modal | Azure Container Apps serverless GPU | AWS EC2 GPU, per order, UAE region |
|---|---|---|---|---|
| Idle cost | $0 (no workers) | $0; $30 free compute a month | $0 | $0 |
| Price | 24 GB class $0.75 per hour ($0.000208 per s), as listed; the page does not split flex and active | L4 $0.000222 per s ($0.80 per hour) plus CPU and memory | T4 $0.000104 per s, A100 $0.000756 per s, plus vCPU and memory | g5.xlarge (A10G 24 GB) $1.234 per hour (aggregator) |
| 1 h mix, GPU only | $1.6 to 2.6 | about $1.7 to 2.7 plus CPU | cannot price: T4 speed not measured | $2.6 to 4.2 |
| 4 h mix, GPU only | $6.4 to 10.1 | about $6.8 to 10.8 plus CPU | cannot price | $10.5 to 16.7 |
| Cold start | Image pull and 4.4 GB of weights; the pod test took about 5 minutes to start. Small against a 2-hour job | Similar | Artifact streaming helps; needs a premium registry (a standing fee) | 2 to 4 minutes to boot a VM (not measured) |
| Longest job | Up to 7 days | Not stated | Not stated | Unlimited |
| Where | No UAE data center in the docs I could read; the endpoint can be limited to chosen data centers | Large inputs and outputs always pass through **us-east** (Modal's own docs) | Not in UAE North. Nearest: Central India (T4), West Europe, France, Italy, Sweden | **UAE (me-central-1)**. Needs a GPU quota request and a launch script; availability in that region unchecked |
| Code | A handler that runs the existing pipeline on one job | Same, in Modal's style | Same | Launch, run, terminate |

**Pick: RunPod Serverless, Secure Cloud only.** The owner has the account, the A5000 numbers are measured, the limit is 7 days, and the price is 6 to 10 percent of the sale. Modal is out on data location. Azure's GPU is outside the UAE and unmeasured. **If the lawyer says processing must be inside the UAE, the answer is the AWS option**: about 1.6 times the cost, more engineering, same $0 at idle.

Legal fact for the owner: `docs/legal/CHECKLIST.md` 2.2 says copies made on a foreign server may be judged under that country's copyright law, and that a UAE server would be the consistent choice. A per-use GPU abroad makes temporary copies of the songs there for hours. This is a decision for the owner and the lawyer, not a technical one.

## (c) Durable storage

**Audio (uploads, mix), 24 hours.** Azure Blob in UAE North, hot, $0.0203 per GB-month (an 8 GB upload kept a day costs under a cent). The browser uploads straight to it in blocks through a short single-file link; the worker downloads with a short link, and uploads the mix. Cloudflare R2 ($0.015 per GB-month, 10 GB free, free egress) is cheaper but I found no Middle East location for it (the pages I read list none), so audio would probably rest abroad. R2 is fine for the public model weights (4.4 GB, free tier) that every worker downloads at start.

**Records (accounts, orders, invoices, deletion log), which must be kept for years.**

| | Our files on a mounted disk (Azure Files, UAE North) | Supabase | Cloudflare D1 / R2 objects | Azure Table or Cosmos (UAE North) |
|---|---|---|---|---|
| Cost at zero customers | about $0.03 a month | Free plan: $0, **but a project with no activity for a week is paused**, so the first customer after a quiet week meets a dead sign-up. No backups on free. Pro starts at **$25 a month** | $0 (D1 free plan: 5 GB, 100,000 writes a day) | Pennies; Cosmos free tier exists (price not checked) |
| Location | UAE | No Middle East region; nearest Mumbai or Frankfurt | None listed in the pages I read | UAE |
| Code to change | None in accounts, invoices, retention, deletion log. They keep writing files | Rewrite storage in accounts (666 lines), invoices (305), retention (380), deletion log (500), plus access rules | Same rewrite; JSONL append and the hash chain need conditional writes | Same rewrite |
| Risk | Locks and renames over SMB must be tested; one replica only | Pausing, no UAE, rewrite | Rewrite | Rewrite |

**Pick: keep the files, on an Azure Files share in UAE North.** Supabase is the wrong tool here: the free plan pauses, the paid plan is a monthly fee, and it is outside the UAE. Replacing our sign-in with Supabase Auth buys nothing we need: our accounts code already does email codes, sessions, Terms acceptance evidence, age check, per-browser binding, rate limits and deletion, and it is tested. Replacing it would need a new security review and would still not give us the Terms evidence. Keep Supabase out unless a later feature needs a real database.

Backups of the records: `tools/ops/backup.py` and `restore.py` (written, not yet tested or committed) read a folder and produce an archive of record files only, refusing anything that looks like audio. In this design a nightly GitHub Actions job copies the share with a read-only link, runs them, encrypts with `age` and puts the result in R2 (free tier). The audio store is never touched.

## How deletion proof and "audio never kept" survive

1. **Deletion log.** It stays one chain on the web tier's share, one writer. The worker deletes its scratch files when the job ends and posts a signed receipt (path class, size, SHA-256, time) to a web endpoint, which appends the line. The web tier deletes blobs through the same logged path.
2. **Backstop.** A lifecycle rule deletes any audio blob after 2 days, and the daily self-audit lists the container instead of walking a disk.
3. **No second copy.** On the storage account: **soft delete and versioning off** (Azure turns blob soft delete on by default for new accounts, to be checked), no snapshots, no replication to a second region, no network volume at RunPod, no backups of the audio container. Share snapshots are allowed because the share holds records only.
4. **The worker keeps nothing.** Its disk is destroyed when it stops; its logs hold ids and counts only (a test enforces it); RunPod keeps async results 30 minutes, and ours hold only ids and a done flag. Short links are bearer secrets: 15 minutes, one file each.
5. **One thing changes.** `attestation.json` records the SHA-256 of every upload at order time. With direct uploads the app never sees the bytes, so the worker computes them at job start and the server writes them then. The legal weight of "hash recorded when the order is accepted" needs the lawyer's view.

## What the legal documents must add

- `PRIVACY.md` section 3: the hosting row becomes Microsoft (Azure), UAE; **new row: RunPod, processor, receives your audio files while the mix is made, hours, then destroyed, country of the chosen data center**; Cloudflare row gains Pages and, if used, R2 (encrypted record backups, model weights).
- `PRIVACY.md` section 3, last lines: "run on the servers that run the App" and "We do not send your audio to any outside stem-separation provider" must be reworded (the models run on our rented GPU, not at their makers; audio does go to a processor).
- `PRIVACY.md` section 7 and `DELETION-PROOF.md` 2.3: the audio store, soft delete and versioning off, the lifecycle backstop, the worker's ephemeral disk.
- `PDPL-RECORD.md` section 5: rows for Microsoft (in country), RunPod (transfer abroad, Art 23(1)(a) processor contract or (d) necessity; its terms must be accepted and kept), Cloudflare.
- `CHECKLIST.md` 2.2: the owner's decision on a foreign GPU, or the AWS UAE alternative.
- `DJAI_HOSTING_PROVIDER` and the other three variables: set to Microsoft, UAE.

## What the code must change

| Change | Size |
|---|---|
| Upload: block uploads from the browser to storage, `POST /api/jobs` takes storage keys; order page and site; checks (types, zip rules, probe) move to the worker | Large |
| Worker split: a job entry point that fetches inputs to scratch, runs the existing pipeline, writes the mix back, deletes, posts receipts; the web side starts it and reads status | Large |
| Outside tick: Cloudflare cron (free) calls an authenticated endpoint every 10 minutes for deletion, mail retry and the self-audit | Small |
| Self-audit and retention over blobs as well as disk | Medium |
| Sign-in codes in memory: keep. Set the scale-down delay above 10 minutes; at worst a customer asks for a new code | None |
| Accounts, invoices, mail, compliance, admin routes | None |
| A web image without torch; a worker image with it | Small |

## Cost at zero customers, recommended design

Cloudflare Pages $0 · Container Apps $0 (inside the free grants) · Azure Files about $0.03 · empty Blob $0 · GitHub registry and Actions $0 · RunPod $0 · R2 weights and backups $0 (inside the free 10 GB). **About three cents a month.** One 1 h mix: GPU about $1.6 to 2.6; one 4 h mix: about $6.4 to 10.1 (extrapolated), plus cents for storage and requests.

## Owner actions before anything is built

An Azure account with a card (new), a spending alert and a hard budget on it; the RunPod account he has, with a spending cap; the lawyer's answer on a GPU outside the UAE and on the attestation timing; a Cloudflare R2 bucket (his account). Nothing is needed until he says go.

## Not verified

Cold-start times; the Container Apps ingress limit; SMB locking and rename behaviour for our files; whether blob soft delete is on by default; GPU quota and stock for the AWS option; T4 speed; RunPod's data-center countries; the whole-job times (extrapolated from one 10-song run); the Cloud Run prices.

## Sources

Azure Container Apps prices, Azure Blob and Files prices, Azure GPU meters: prices.azure.com retail API, region uaenorth. Azure free grants: azure.microsoft.com/pricing/details/container-apps. Azure serverless GPU regions: learn.microsoft.com/azure/container-apps/gpu-serverless-overview. RunPod: runpod.io/pricing, docs.runpod.io/serverless/pricing and /serverless/endpoints/endpoint-configurations. Modal: modal.com/pricing, modal.com/docs/guide/region-selection. Cloud Run: docs.cloud.google.com/run/quotas and /run/docs/configuring/services/gpu. Fly.io: docs.fly.io/about/pricing. Cloudflare R2: developers.cloudflare.com/r2/pricing; D1: developers.cloudflare.com/d1/platform/pricing. Supabase: supabase.com/pricing and /docs/guides/platform/regions. AWS g5.xlarge UAE: aws-pricing.com/me-central-1.html (aggregator, 7 Nov 2026).
