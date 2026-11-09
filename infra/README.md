# Sonobolt infrastructure (part A of docs/OPS-PER-USE.md)

Bicep for Azure, UAE North, pay per use. **Nothing here is deployed**: CI only compiles, lints and checks it offline
(`.github/workflows/infra-check.yml`, no Azure login). Deploying is a later step, by the owner or by Claude with his login.

## Adopted, never created

`main.bicep` deploys at subscription scope so that these are `existing` references. A missing one fails the deployment;
none can be created again.

| Resource | Value |
|---|---|
| Resource group | `sonobolt-uae` (UAE North) |
| Email Communication Service | `sonobolt-email`, domain `notify.sonobolt.com` (referenced in `modules/comms.bicep`) |
| Budget | `sonobolt-monthly` (assumed at subscription scope: check with the command below) |

## Created, all in `sonobolt-uae`, UAE North

| Resource | Module | Notes |
|---|---|---|
| Records storage account `sbrec<hash>` + Azure Files share `data` | `storage.bicep` | LRS. Account key stays on, because the Container Apps SMB mount needs it (managed-identity SMB is preview). Mounted at `/data`. Holds no audio. |
| Audio storage account `sbaud<hash>`, containers `audio` and `model-weights` | `storage.bicep` | See "Audio store". One account for both containers because `DJAI_BLOB_ACCOUNT` is one name. |
| Backup storage account `sbbak<hash>`, container `records-backup` | `storage.bicep` | `Standard_GRS` (UAE North to UAE Central), shared key off, soft delete / versioning / change feed off, lifecycle backstop 30 days. |
| Container Apps environment `sonobolt-env` (consumption), Log Analytics `sonobolt-logs` | `platform.bicep` | Logs: console and system events only, 30 days, 0.1 GB per day cap. No request bodies, no ingress or storage diagnostics, no audio. |
| Web app `sonobolt-web` | `apps.bicep` | min 0, max 1 replica, default scale-down (300 s) and default HTTP scaler. Containers `web` (1.0 vCPU / 1 GiB) + `clamd` (1.0 vCPU / 3 GiB) = 2.0 vCPU / 4.0 GiB. External HTTPS ingress on 8000. Share mounted at `/data`; clamd gets only the share's `clamav` folder. |
| Jobs `sonobolt-tick` (`*/10 * * * *`), `sonobolt-backup` (`30 2 * * *`), `sonobolt-freshclam` (`17 3 * * *`, UTC) | `apps.bicep` | Same image and share as the web app (freshclam uses the ClamAV image, the version clamd runs). No job is given the web app's address. |
| Communication Services `sonobolt-comms`, data location UAE, linked to the email domain | `comms.bicep` | `linkEmailDomain=false` until the domain is verified. |
| Managed identities `sonobolt-id-web`, `-tick`, `-backup` and their roles | `identities.bicep`, `storage.bicep` | web: Blob Data Contributor on the `audio` container + Blob Delegator (user-delegation SAS). tick: Blob Data Contributor on `audio`. backup: Blob Data Contributor on `records-backup`. Optional uploader of the weights: Contributor on `model-weights`. freshclam: none. |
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
| `SONOBOLT_REGISTRY_USER`, `SONOBOLT_REGISTRY_TOKEN` | only if the GitHub image is private | token: yes |
| `DJAI_PUBLIC_URL` | `https://...` customers see | no |
| `DJAI_SMTP_USER`, `DJAI_SMTP_PASSWORD` | Azure Communication Services SMTP credentials (Entra app, created by the owner in the portal) | yes |
| `DJAI_STRIPE_SECRET_KEY`, `DJAI_STRIPE_WEBHOOK_SECRET` | restricted live key and webhook secret (deploy/README) | yes |
| `DJAI_ADMIN_TOKEN` (32+ characters), `DJAI_IP_SALT`, `DJAI_WORKER_RECEIPT_KEY` | random values | yes |
| `DJAI_BACKUP_AGE_RECIPIENT` | the `age` public key; the private key stays offline | no |
| `DJAI_OPERATOR_ADDRESS`, `DJAI_OPERATOR_ADDRESS_AR`, `DJAI_HOSTING_PROVIDER`, `DJAI_SERVER_COUNTRY`, `DJAI_BEHIND_CLOUDFLARE`, `DJAI_GEOIP_DB` | owner facts, left out when empty | no |
| `SONOBOLT_MODELS_UPLOADER_OBJECT_ID` | optional | no |

The secrets become Container Apps secrets; the app's environment refers to them by name (`secretRef`). Key Vault is not used
(it would be one more resource; add it if rotation without a redeploy is wanted). The records account key used for the mount
is read by ARM at deploy time and never appears in a file or an output.

## Interfaces this definition expects from the other parts

- Part C: `python -m djai.lean.web.tick` exists; the app reads `DJAI_BLOB_ACCOUNT`, `DJAI_BLOB_CONTAINER_AUDIO`,
  `DJAI_BLOB_CONTAINER_MODELS`, `DJAI_GPU_PROVIDER`, `DJAI_WORKER_RECEIPT_KEY`, and uses `AZURE_CLIENT_ID` (set per identity) for
  `DefaultAzureCredential`. The tick job gets the web app's environment and secrets (the exact subset it needs is for part C to say).
- Part D: the entry point `python -m tools.ops.backup_job` (parameter `backupCommand`) reads `/data/djai`, encrypts to
  `DJAI_BACKUP_AGE_RECIPIENT`, writes to `DJAI_BACKUP_ACCOUNT` / `DJAI_BACKUP_CONTAINER` and keeps `DJAI_BACKUP_KEEP` (14) copies.
  `tools/ops/backup.py` today has only `make` and `list`, so the name is a proposal.
- Image: `deploy/Dockerfile` has a python base with `tini`; the jobs override its command.

## Deploy (later; not part of this task)

Needs Owner (or Contributor + User Access Administrator) on the subscription, and the providers registered:
`Microsoft.App Microsoft.OperationalInsights Microsoft.Communication Microsoft.Storage Microsoft.ManagedIdentity Microsoft.Consumption`.

```bash
az login && az account set --subscription <subscription id>

# 1. read-only checks of what is adopted
az group show -n sonobolt-uae --query location -o tsv                                    # uaenorth
az resource show -g sonobolt-uae -n sonobolt-email --resource-type Microsoft.Communication/emailServices --query properties.dataLocation -o tsv
az consumption budget show --budget-name sonobolt-monthly --query amount                # 20 (if this fails, the budget is at another scope: fix main.bicep)

# 2. export the values from the table above, then WHAT-IF FIRST and read it:
az deployment sub what-if --location uaenorth --name sonobolt-infra --parameters infra/main.bicepparam
#    it must show only creates (plus no change to the three adopted resources)

# 3. only if the web app has no replica running (a second replica would share the records):
az containerapp replica list -n sonobolt-web -g sonobolt-uae -o table                    # empty
az deployment sub create --location uaenorth --name sonobolt-infra --parameters infra/main.bicepparam

# 4. after the deploy
infra/check-audio-store.sh                                                               # must print no FAIL
az storage directory create --account-name <sbrec...> --share-name data --name clamav    # clamd's signature folder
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
| Records share (signatures about 0.4 GB + records) | about 1 GB x $0.0304 | $0.03 |
| Backups (GRS), SMB and blob transactions | GRS price not read today | cents |
| Log Analytics, Communication Services, identities | ingestion under the free allowance (not re-read today), no standing fee | $0 |

**About 12 to 15 cents a month**, almost all of it the weights and the share. docs/OPS-PER-USE.md said three to five cents; its own
rates make the weights alone 9 cents, so that line is corrected there.

## Not verified

`az bicep` was not run on this machine (no Azure CLI); the compile and lint result is CI's. Nothing was deployed or what-if'd, so
these are untested against Azure: the budget's scope, Communication Services `dataLocation: UAE`, linking before domain
verification, the `clamav/clamav:1.4_base` image running `clamd` and `freshclam` as written (the signatures are read from the
share with `User clamav`; the share's file mode decides whether that works), `subPath` on a folder that must exist first, SMB `flock`
on the mount, and the unused-block limit above.
