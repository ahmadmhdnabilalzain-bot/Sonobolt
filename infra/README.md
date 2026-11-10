# Sonobolt infrastructure (part A of docs/OPS-PER-USE.md)

Bicep for Azure, UAE North, pay per use. **Nothing here is deployed yet** (10 Nov 2026) except the budget. CI only compiles,
lints and checks it offline (`.github/workflows/infra-check.yml`, no Azure login). Deploying is
`.github/workflows/azure-deploy.yml` (manual, OIDC, after the owner's one-time `setup-github-oidc.sh`) or the owner's laptop;
runbook `docs/DEPLOY-FIRST.md`.

## Adopted, never created

`main.bicep` deploys at **resource-group scope** into `sonobolt-uae`: `az deployment group create -g sonobolt-uae` fails if
the group is missing, and the template's `groupGuard` stops a deployment into any other group before anything is created.
The email service and domain are `existing` references. A missing one fails the deployment; none can be created again.
(Until 10 Nov 2026 the template was subscription-scoped only to adopt the group; resource-group scope lets the deploy
identity hold roles on this group alone.)

| Resource | Value |
|---|---|
| Resource group | `sonobolt-uae` (UAE North) |
| Email Communication Service | `sonobolt-email`, domain `notify.sonobolt.com` (referenced in `modules/comms.bicep`) |

The one budget is `sonobolt-subscription-monthly` (US$50, alerts only, **live since 10 Nov 2026**), defined in `budget.bicep`
and deployed apart from `main.bicep` with `deploy-budget.sh` (it keeps the live budget's start date, which Azure cannot
change). It replaced the portal budget `sonobolt-monthly` ($20, billing account `AzureSignup`) on 10 Nov 2026. CI fails if
`main.bicep` ever creates a budget. See `docs/DEPLOY-FIRST.md`, which is also the runbook for the first deploy.

## Created, all in `sonobolt-uae`, UAE North

| Resource | Module | Notes |
|---|---|---|
| Records storage account `sbrec<hash>` + Azure Files share `data` | `storage.bicep` | LRS. Account key stays on, because the Container Apps SMB mount needs it (managed-identity SMB is preview). Mounted at `/data`. Holds no audio. |
| Audio storage account `sbaud<hash>`, containers `audio` and `model-weights` | `storage.bicep` | See "Audio store". One account for both containers because `DJAI_BLOB_ACCOUNT` is one name. |
| Backup storage account `sbbak<hash>`, container `records-backup` | `storage.bicep` | `Standard_GRS` (UAE North to UAE Central), shared key off, soft delete / versioning / change feed off, lifecycle backstop 30 days. |
| Container Apps environment `sonobolt-env` (consumption), Log Analytics `sonobolt-logs` | `platform.bicep` | Logs: console and system events only, 30 days, 0.1 GB per day cap. No request bodies, no ingress or storage diagnostics, no audio. |
| Web app `sonobolt-web` | `apps.bicep` | min 0, max 1 replica, default scale-down (300 s) and default HTTP scaler. Containers `web` (1.0 vCPU / 1 GiB) + `clamd` (1.0 vCPU / 3 GiB) = 2.0 vCPU / 4.0 GiB. External HTTPS ingress on 8000. Share mounted at `/data`; clamd gets only the share's `clamav` folder. |
| Jobs `sonobolt-tick` (`*/10 * * * *`), `sonobolt-backup` (`30 2 * * *`), `sonobolt-freshclam` (`17 3 * * *`, UTC) | `apps.bicep` | Same image and share as the web app (freshclam uses the ClamAV image, the version clamd runs). No job is given the web app's address. `sonobolt-backup` and its write role exist only when `backupAgeRecipient` is set (backups OFF until then; the deploy summary says so). |
| Communication Services `sonobolt-comms`, data location UAE, linked to the email domain | `comms.bicep` | `linkEmailDomain=false` until the domain is verified. |
| Managed identities `sonobolt-id-web`, `-tick`, `-backup` and their roles | `identities.bicep`, `storage.bicep` | web: **Storage Blob Data Contributor** on the `audio` container + **Storage Blob Delegator** on the audio account (user-delegation SAS). tick: Storage Blob Data Contributor on `audio`. backup: Storage Blob Data Contributor on `records-backup`. Optional uploader of the weights: Storage Blob Data Contributor on `model-weights`. No Reader role is assigned. freshclam: none. |
| GPU worker | `gpu-worker.bicep` | **Stub, not referenced, defines nothing.** Gate 0 decides the provider. |

## Audio store: how "write-once" and "no soft delete" are enforced

- **Settings written in code**: blob soft delete off, container soft delete off, versioning off, change feed off,
  point-in-time restore off, no public access (account and containers), shared-key access off, LRS (no replication),
  lifecycle rule deleting any blob older than 2 days. ARM re-applies them on every deploy, so a portal change is undone.
- **Drift checks**: `infra/tests/check_template.py` (CI, on the compiled template) fails if any of these changes;
  `infra/check-audio-store.sh` reads the live accounts after every deploy and monthly (the evidence export of
  DELETION-PROOF 2.3) and fails if any differs.
- **Write-once**: shared-key access is off, so no account key exists to sign a wide link; the only upload links are
  user-delegation SAS minted by the web identity. The Create-only permission, 15 minutes, HTTPS and `If-None-Match: *`
  are set by the app (part B); **this definition cannot force them**. What it guarantees is that nothing else can mint
  a link and that an overwritten or deleted blob cannot be recovered. Whether Put Block works under Create-only is
  Gate 0.
- **Not covered**: Azure drops uncommitted blocks only after 7 days, and a lifecycle rule acts on committed blobs. Part B/C
  should commit or delete every upload it starts; the self-audit should list uncommitted blobs (unverified how).

## What the owner supplies at deploy time

Exported as environment variables in the shell that runs the deploy; `main.bicepparam` reads them. Nothing is stored in Git.
An unset required one stops `az deployment ... what-if` at compile time (length check), before anything is sent to Azure.

| Variable | What | Secret |
|---|---|---|
| `SONOBOLT_WEB_IMAGE` | image reference, by digest | no |
| `SONOBOLT_REGISTRY_USER`, `SONOBOLT_REGISTRY_TOKEN` | needed: the GitHub image is private and must stay private (DJAI-272; the image holds the engine's source). A read-only token (`read:packages`) | token: yes |
| `DJAI_PUBLIC_URL` | `https://...` customers see | no |
| `DJAI_SMTP_USER`, `DJAI_SMTP_PASSWORD` | Azure Communication Services SMTP credentials (Entra app, created by the owner in the portal) | yes |
| `DJAI_STRIPE_SECRET_KEY`, `DJAI_STRIPE_WEBHOOK_SECRET` | restricted live key and webhook secret (deploy/README) | yes |
| `DJAI_ADMIN_TOKEN` (32+ characters), `DJAI_IP_SALT`, `DJAI_WORKER_RECEIPT_KEY` | random values | yes |
| `DJAI_BACKUP_AGE_RECIPIENT` | the `age` public key; the private key stays offline. Empty: no backup job | no |
| `DJAI_OPERATOR_ADDRESS`, `DJAI_OPERATOR_ADDRESS_AR`, `DJAI_HOSTING_PROVIDER`, `DJAI_SERVER_COUNTRY`, `DJAI_BEHIND_CLOUDFLARE`, `DJAI_GEOIP_DB` | owner facts, left out when empty | no |
| `SONOBOLT_MODELS_UPLOADER_OBJECT_ID` | optional | no |

The secrets become Container Apps secrets; the app's environment refers to them by name (`secretRef`). Key Vault is not used
(it would be one more resource; add it if rotation without a redeploy is wanted). The records account key used for the mount
is read by ARM at deploy time and never appears in a file or an output.

## Interfaces this definition expects from the other parts

- Part C: `python -m djai.lean.web.tick` exists; the app reads `DJAI_BLOB_ACCOUNT`, `DJAI_BLOB_CONTAINER_AUDIO`,
  `DJAI_BLOB_CONTAINER_MODELS`, `DJAI_GPU_PROVIDER`, `DJAI_WORKER_RECEIPT_KEY`, and uses `AZURE_CLIENT_ID` (set per identity) for
  `DefaultAzureCredential`. The tick job gets only three secrets: `DJAI_SMTP_USER`, `DJAI_SMTP_PASSWORD` (mail retry, the daily
  anchor email) and `DJAI_STRIPE_SECRET_KEY` (`cleanup_expired` calls `payments.sweep()`, which reconciles holds and refunds). It gets
  no webhook secret, admin token, IP salt or receipt key, so the tick entry point must not require them at start-up.
- Part D: the entry point `python -m tools.ops.backup_job` (parameter `backupCommand`) reads `/data/djai`, encrypts to
  `DJAI_BACKUP_AGE_RECIPIENT`, writes to `DJAI_BACKUP_ACCOUNT` / `DJAI_BACKUP_CONTAINER` and keeps `DJAI_BACKUP_KEEP` (14) copies.
  Implemented in `tools/ops/backup_job.py` (records only, via the allow-list in `tools/ops/backup.py`; `age` from the
  image; Blob REST with the job's managed identity; 14 copies so a purged record leaves the backups within 14 days).
- Image: `deploy/Dockerfile` has a python base with `tini`; the jobs override its command.

## Deploy

Normal route: `.github/workflows/azure-deploy.yml` (modes `what-if`, `image-only`, `full`), which runs `azure-deploy.sh`.
Its identity `sonobolt-deploy` (created by `setup-github-oidc.sh`) holds, on `sonobolt-uae` only: Contributor, and Role
Based Access Control Administrator limited by a condition to the two roles above. By hand the deployer needs the same, or
Owner of the group. Providers registered (done 10 Nov):
`Microsoft.App Microsoft.OperationalInsights Microsoft.Communication Microsoft.Storage Microsoft.ManagedIdentity Microsoft.Consumption`.
The manual route below is the laptop fallback; `docs/DEPLOY-FIRST.md` is the full runbook.

```bash
az login && az account set --subscription <subscription id>

# 1. read-only checks of what is adopted
az group show -n sonobolt-uae --query location -o tsv                                    # uaenorth
az resource show -g sonobolt-uae -n sonobolt-email --resource-type Microsoft.Communication/emailServices --query properties.dataLocation -o tsv
az consumption budget show --budget-name sonobolt-subscription-monthly --query amount   # 50 (deployed from budget.bicep, not main.bicep)

# 2. export the values from the table above; the image must be a digest (the template also refuses otherwise)
case "$SONOBOLT_WEB_IMAGE" in *@sha256:*) ;; *) echo "pin the image by digest"; exit 1;; esac
#    then WHAT-IF FIRST and read it:
az deployment group what-if -g sonobolt-uae --name sonobolt-infra --parameters infra/main.bicepparam
#    it must show only creates (plus no change to the three adopted resources)

# 3. only if the web app has no replica running (a second replica would share the records):
az containerapp replica list -n sonobolt-web -g sonobolt-uae -o table                    # empty
az deployment group create -g sonobolt-uae --name sonobolt-infra --parameters infra/main.bicepparam

# 4. after the deploy
infra/check-audio-store.sh                                                               # must print no FAIL
az storage directory create --account-name <sbrec...> --share-name data --name clamav --auth-mode key   # clamd's signature folder
az containerapp job start -n sonobolt-freshclam -g sonobolt-uae                          # first signatures; clamd cannot start without them
```

First deploy while the email domain is still unverified: add `--parameters linkEmailDomain=false`, then deploy again with `true`.
Custom domain for the web app and the weights upload are separate owner steps. The Gate 0 lock test on the share decides
whether the Blob lease replaces `flock`.

## Cost at zero orders

Rates and free grants are from docs/OPS-PER-USE.md; run times are assumptions, not measurements.

| Item | Arithmetic | Per month |
|---|---|---|
| Web app asleep | no replica | $0 |
| Jobs inside the free grants (180,000 vCPU-s, 360,000 GiB-s) | tick 4,320 x 20 s x 0.25 = 21,600 vCPU-s, 43,200 GiB-s; backup 30 x 30 s x 0.5 = 450, 900; freshclam 30 x 120 s x 1.5 = 5,400, 10,800 | about 15% of each grant, $0 |
| Model weights | 4.4 GB x $0.0203 | $0.09 |
| Records share (signatures about 0.4 GB + records), TransactionOptimized tier | about 1 GB x $0.06 | $0.06 |
| SMB operations of the tick job | 4,320 runs x about 100 write/list operations = 432,000 x $0.015 per 10,000 (UAE North price API) | about $0.65, operation count unmeasured |
| Backups (GRS), blob operations | GRS price not read | cents |
| Log Analytics, Communication Services, identities | ingestion under the free allowance (not re-read today), no standing fee | $0 |

**About $0.75 to $1 a month, unmeasured.** The tick job's SMB operations dominate, not storage; the weights are the next
largest. docs/OPS-PER-USE.md said three to five cents, which its own rates contradict (corrected there).
Tier choice: the share stays TransactionOptimized because the operations, not the gigabytes, carry the bill and Hot raises the
per-operation price (its rate was not read, so Hot is not chosen on a guess). To cut the bill, make the tick read fewer files
per run (part C): halving the operations saves about $0.30 a month.

## Images and exposure

- **Pinned by digest.** `webImage` and `clamdImage` must contain `@sha256:`: `main.bicep` refuses the deployment otherwise
  (`substring` at `indexOf(image, '@sha256:')` = -1 in the module name, so ARM stops the what-if and the deployment before
  creating anything, naming `webDigest` or `clamdDigest`; CI checks that the guard is in the template). Bicep has no `fail()`
  and no `@validate`, and its compiler rejects a constant out-of-range `substring`, so the guard is built on the parameter value. `clamdImage` defaults to the digest of `clamav/clamav:1.4_base`
  read from Docker Hub on 9 Nov 2026. Docker Hub limits anonymous pulls per IP address, and Container Apps pulls from shared
  Azure addresses, so a cold start or the freshclam job can fail with "too many requests". Mirroring the ClamAV image to
  `ghcr.io` (and pointing `clamdImage` there) is a part D task.
- **The records share is reachable from the internet.** The consumption environment has no virtual network, so the records
  storage account's SMB endpoint (port 445) answers any caller that has its account key; there is no network rule. What
  protects it: the key exists only inside the Container Apps environment's storage definition (read by ARM at deploy time, never
  in Git or an output), shared-key access is the only way in (no anonymous access), TLS 1.2 and encrypted SMB. The key must
  be rotated (`az storage account keys renew`, then redeploy to refresh the environment storage) after any suspected leak and
  on a schedule: put that in the runbook (part D). A later option is a VNet-integrated environment with a private endpoint
  or service-endpoint rule for the records account; it needs a /27 subnet and was not priced.
- **Actions** in the infra workflow are pinned by commit SHA.

## Not verified

Compiled and linted locally with the Bicep CLI 0.39.26 on 10 Nov 2026 (after the move to resource-group scope); the
subscription-scope what-if of 10 Nov predates that move, so the resource-group what-if is still to be run (`azure-deploy.yml`
mode `what-if`). The `groupGuard` stop is untested against Azure (the same mechanism as the digest guard, which was). Nothing
was deployed, so these are untested against Azure: Communication Services `dataLocation: UAE`, linking before domain
verification, the `clamav/clamav:1.4_base` image running `clamd` and `freshclam` as written (the signatures are read from the
share with `User clamav`; the share's file mode decides whether that works), `subPath` on a folder that must exist first, SMB `flock`
on the mount, and the unused-block limit above.
