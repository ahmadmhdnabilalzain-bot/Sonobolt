# First Azure deploy of Sonobolt (runbook)

Status on 10 Nov 2026: **prepared, not deployed.** Only the budget is live. Nothing under "The first deploy" has been run.
PR #243 (the 24 h job limit the Terms promise) is merged; the real deploy still waits for an explicit "deploy" from the
owner's lead.

Scope: subscription `Azure subscription` (`cef64f52-2166-4c4e-bf81-362fed6b1ca8`, pay as you go, tenant `quotesdone com`),
resource group `sonobolt-uae` (UAE North, exists, holds the email service). `infra/main.bicep` is deployed **into that group**
(resource-group scope, `az deployment group ...`); it never creates a group, and a guard in the template stops a deployment
into any other group. There is no `rg-sonobolt-prod`.

## Done in preparation

| Item | Result |
|---|---|
| Resource providers | Registered (free): `Microsoft.App`, `Microsoft.OperationalInsights`, `Microsoft.Storage`, `Microsoft.ManagedIdentity`, `Microsoft.Quota`, `Microsoft.Network`. Already registered: `Microsoft.Communication`, `Microsoft.Consumption`, `Microsoft.CostManagement`, `Microsoft.Compute`, `Microsoft.Authorization`. |
| Budget | **Live since 10 Nov 2026**: `sonobolt-subscription-monthly`, US$50 per month, subscription scope, start date 1 Nov 2026, from `infra/budget.bicep`. Emails to `management@quotesdone.com` at 80% of **actual** and 100% of **forecast**. The old US$20 portal budget is deleted. |
| What-if of `main.bicep` | Succeeded against the live subscription on 10 Nov (after merging #243), **at subscription scope**: 23 creates, 4 role assignments Azure cannot preview (a fifth only if a weights uploader is given), 3 `Ignore` (the adopted group, email service and domain), no change to anything adopted. The template has since moved to resource-group scope (least privilege for the deploy identity), so the what-if must be run again: `azure-deploy.yml` mode `what-if`. |
| Digest guard | Tested against Azure: an image tagged `:latest` stops the what-if at `webDigest`. The group guard (`groupGuard`) uses the same mechanism and is not yet tested against Azure. |
| GPU quota | Not requested yet; see "GPU quota" below. |

### The budget is live; it alerts, it does not stop spending

Exactly one budget exists: `sonobolt-subscription-monthly`, **created on 10 Nov 2026, US$50 a month, alerts at 80% actual
and 100% forecast**. The portal budget `sonobolt-monthly` (US$20, billing account `AzureSignup`, ledger DJAI-220) was replaced:
the Bicep budget was created first, then the old one deleted on 10 Nov 2026. Both scopes were listed afterwards: one budget in
total. (`az consumption budget list` shows only the subscription scope; the billing-account budget needs the billing-scope
REST path.)

A Cost Management budget sends an email when a threshold is crossed. It does **not** stop, pause or delete anything, and cost data
lags by hours. The real limits are the design: web max 1 replica, no standing GPU, a log cap of 0.1 GB a day, and the GPU worker
being absent from the template. The 100% alert is on the **forecast**, so it fires before the month is over; the 80% alert is on
actual spend.

To change the amount, redeploy with the script, not with `az deployment` directly:

```bash
infra/deploy-budget.sh --parameters amount=60
```

Why the script: Azure does not let an existing budget's start date change (Terraform's azurerm marks it "forces a new
budget"), and a new budget may not start before the current month (Microsoft's budget quickstart: "a past start date should
be selected within the time grain period"). `budget.bicep` therefore defaults `startDate` to the first of the current month
(`utcNow('yyyy-MM-01')`, right for a **new** budget in any month), and `deploy-budget.sh` passes the live budget's own start
date (2026-11-01) on every redeploy. The live budget keeps its start date for good; another one means deleting and
re-creating the budget.

## What the what-if would create, and what it costs

Prices: Azure retail price API, UAE North, read 10 Nov 2026. Free monthly grants on Container Apps: 180,000 vCPU-s,
360,000 GiB-s, 2 M requests. Run times are the assumptions of `infra/README.md`, not measurements.

| Resource (all in `sonobolt-uae`) | SKU / size | Idle, per month | Per awake hour |
|---|---|---|---|
| Container Apps environment `sonobolt-env` | Consumption profile only, not zone redundant | $0 (see risk 1) | n/a |
| Container App `sonobolt-web` | min 0, max 1 replica; `web` 1.0 vCPU / 1 GiB + `clamd` 1.0 vCPU / 3 GiB = 2.0 vCPU / 4.0 GiB | $0 asleep | **$0.216** (2 x $0.0864 + 4 x $0.0108), after the free grants; a wake lasts at least the 300 s scale-down delay |
| Jobs `sonobolt-tick` (every 10 min), `sonobolt-backup` (02:30, only once `DJAI_BACKUP_AGE_RECIPIENT` is set: row 7), `sonobolt-freshclam` (03:17) | 0.25 / 0.5 / 1.5 vCPU | about 15% of the grants, $0 | n/a |
| Log Analytics `sonobolt-logs` | PerGB2018, 30 days, cap 0.1 GB a day | $0 inside the 5 GB free ingestion; worst case about $0.23 a day if the cap were hit and the free 5 GB were used up | n/a |
| Storage `sbrec...` + share `data` | StorageV2 Standard_LRS, Files TransactionOptimized | about $0.06 for 1 GB, plus about $0.65 SMB operations of the tick job (unmeasured) | none |
| Storage `sbaud...` containers `audio`, `model-weights` | Standard_LRS, Hot, shared key off, no soft delete | $0.09 (4.4 GB of weights) | audio costs cents per GB-day while held |
| Storage `sbbak...` container `records-backup` | Standard_GRS, shared key off | cents | none |
| Communication Services `sonobolt-comms` (UAE) | linked to the verified `notify.sonobolt.com` | $0 standing; per email cents | per email |
| Managed identities `sonobolt-id-web`, `-tick`, `-backup` and their data roles: **Storage Blob Data Contributor** (web and tick on the `audio` container, backup on `records-backup`, the optional weights uploader on `model-weights`) and **Storage Blob Delegator** (web, on the audio account, for user-delegation SAS). No Reader role. 4 assignments (3 while backups are off: the backup role comes with the backup job), 5 with a weights uploader | none | $0 | $0 |
| Budget `sonobolt-subscription-monthly` (live, separate template) | free | $0 | n/a |
| **Total at idle** | | **about $0.75 to $1 a month** | web **$0.216** |

Nothing can push idle spending anywhere near US$50, so the "stop and report" condition did not trigger. Not in this table because
not in the template: the GPU worker (Standard_NV36ads_A10_v5, $4.576 per hour per `docs/OPS-PER-USE.md`, created per order and
deleted after). One GPU hour is ten percent of the budget, and ten GPU hours in a month alone pass US$45; the budget email is
the only brake on that, so the launcher (part C) must carry its own hard time limit (the stub says 720 minutes).

Risks to read before the first invoice:

1. The retail API also lists an "Environment Management Hour" at $0.10 an hour (US$73 a month if it applied). It is a charge of
   the dedicated workload profiles; `sonobolt-env` has the Consumption profile only, which the Container Apps pricing page does
   not charge for. Not proven on this account: check Cost Management, cost by meter, on day 2 after the deploy.
2. The records share is reachable from the internet with its account key (README "Images and exposure"). Unchanged here.
3. Docker Hub rate limits can fail the first `clamd` pull; retry, or mirror the image to `ghcr.io`.

## GPU quota

`az quota` can read the quota but not raise it: `StandardNVADSA10v5Family` in UAE North is 0, and the request answers
`ContactSupport`. `az support tickets create` is refused: the subscription has the Free support plan. So this is a portal form
(requests for quota are free):

1. Portal > Quotas > Compute > Region **UAE North** > search `NVADSA10v5` > row **Standard NVADSA10v5 Family vCPUs** > pencil > new limit **36** > Submit.
   (36 is one `Standard_NV36ads_A10_v5`.) If the portal says the request cannot be approved automatically, choose "Create a support request" from there and use the values below.
2. Support request values: Issue type "Service and subscription limits (quotas)"; Quota type "Compute-VM (cores-vCPUs) subscription limit increases"; Deployment model Resource Manager; Location **UAE North**; VM series **NVadsA10v5**; New vCPU limit **36**. Severity C (minimal).
3. The T4 (`NCASv3_T4`) is not sold in UAE North (`docs/OPS-PER-USE.md`), so the A10 is the smallest suitable family. The H100 (`NCadsH100v5`) is the Gate 0 fallback; request it only if the A10 fails the CUDA test.

Answers come by email to the account; Gate 0 (the CUDA test on the A10 vGPU) cannot start before the quota exists.

## Before the deploy (blockers, in order)

1. ~~PR #243 merged (24 h job limit).~~ Done. Then the lead's explicit "deploy".
2. **GitHub Actions must run on this account.** On 10 Nov GitHub refuses Actions runs (billing). Until the owner fixes the
   billing (github.com > Settings > Billing and plans), neither the image workflow nor the deploy workflow can run; only the
   laptop fallback below works, with an image the owner builds and pushes himself.
3. **An image to deploy.** The `publish` job of `.github/workflows/docker.yml` (PR #257; on main it becomes
   `workflow_dispatch` only) builds `deploy/Dockerfile`, pushes the private package `ghcr.io/ahmadmhdnabilalzain-bot/sonobolt-web`
   tagged with the commit, and writes `ghcr.io/ahmadmhdnabilalzain-bot/sonobolt-web@sha256:<digest>` to its run summary. That
   reference is the `image` input of `azure-deploy.yml` (and `SONOBOLT_WEB_IMAGE` on the laptop). The package is private, so
   Azure needs the pull token of owner row 6.
4. **The OIDC sign-in and the environment's secrets and variables** (owner, once): "Deploys from GitHub Actions" below.
5. **Stripe: decided** (the reviewer's recommendation, adopted as the plan). The image keeps `DJAI_PRODUCTION=1` with the
   **live restricted key** (`rk_live_...`). The end-to-end test is **one small order on the owner's own card, with the hold
   cancelled before capture**: no money moves, so there is nothing to refund and no fee. The webhook is a **live-mode**
   endpoint. No test keys and no non-production run.
6. Gate 0 (GPU) is independent of the first deploy: `DJAI_GPU_PROVIDER=azure` is only read when an order needs a GPU.

## What the owner provides or clicks

The owner enters every secret himself: into GitHub's environment secrets (normal route) or into his own shell with no echo and
no history (laptop fallback). Nobody asks for a value in chat, no value is written to a file or to Git, and no Claude session
ever holds one.

| # | What | Exact place | Goes to |
|---|---|---|---|
| 1 | Stripe **live restricted key** `rk_live_...` | Stripe Dashboard (live mode) > Developers > API keys > Create restricted key. Permissions exactly: Checkout Sessions Write, PaymentIntents Write, Refunds Write (`deploy/README.md`, `DJAI_STRIPE_SECRET_KEY`) | GitHub environment secret `DJAI_STRIPE_SECRET_KEY` > Container Apps secret `stripe-secret-key` (web and tick) |
| 2 | Stripe **webhook secret** `whsec_...` | Typed by nobody: `stripe-setup.yml` mode `create-webhook` (built on its own branch; `docs/SECRET-FREE-WORKFLOWS.md` there) creates the live-mode endpoint `https://app.sonobolt.com/api/stripe/webhook` with events exactly `payment_intent.amount_capturable_updated`, `payment_intent.canceled`, `checkout.session.expired`, writes the signing secret straight into the Container Apps secret and restarts the revision. It uses its own key, the environment secret `STRIPE_SETUP_KEY` (see that doc). Manual fallback: Dashboard > Developers > Webhooks > Add endpoint with those values, the secret into GitHub as `DJAI_STRIPE_WEBHOOK_SECRET`, a `full` deploy, then delete that GitHub secret again (a stale copy would overwrite a later rotation) | Container Apps secret `stripe-webhook-secret` (web only) |
| 3 | Email domain | **Already verified** (Domain, SPF, DKIM, DKIM2 all "Verified" on 10 Nov). Nothing to click. DMARC is "NotStarted" and optional: TXT `_dmarc.notify.sonobolt.com` = `v=DMARC1; p=none; rua=mailto:management@quotesdone.com` in Cloudflare DNS | none |
| 4 | SMTP credentials for Azure Communication Services | After the first deploy (it creates `sonobolt-comms`): Portal > Communication Services > `sonobolt-comms` > Email > SMTP usernames > Add SMTP Username: pick or create the Entra application, give it the "Communication and Email Service Owner" role on `sonobolt-comms`, create a client secret (Entra > App registrations > the app > Certificates & secrets). Username is shown on the SMTP usernames page; password is the client secret | GitHub environment secrets `DJAI_SMTP_USER`, `DJAI_SMTP_PASSWORD` > secrets `smtp-user`, `smtp-password` (web and tick). Host `smtp.azurecomm.net`, port 587 are set in the template |
| 5 | Random values | Typed by nobody: the first `full` deploy generates `DJAI_ADMIN_TOKEN`, `DJAI_IP_SALT`, `DJAI_WORKER_RECEIPT_KEY` (`openssl rand -hex 32` on the runner, masked), and every later deploy keeps Azure's values. The owner copies the admin token once into his password manager: Portal > Container Apps > `sonobolt-web` > Settings > Secrets > `admin-token` > show value | secrets `admin-token`, `ip-salt`, `worker-receipt-key` (web only) |
| 6 | GitHub pull token for the private image | GitHub > Settings > Developer settings > Personal access tokens > **Tokens (classic)** > Generate new token (classic): scope **`read:packages` only**, with an expiry date he notes. A **fine-grained token cannot read `ghcr.io`**: the container registry accepts only classic tokens. Or make the package public and skip this row | GitHub environment secret `GHCR_PULL_TOKEN`; the registry user is the variable `SONOBOLT_REGISTRY_USER` = the owner's login (set by `setup-github-oidc.sh`) > Container Apps secret `registry-password` |
| 7 | Backup key (**not needed for the first deploy**) | Until it is set there are **no backups**: the template creates neither the job `sonobolt-backup` nor its write role, and every deploy summary says "backups OFF: set DJAI_BACKUP_AGE_RECIPIENT and redeploy". Owner, on his own PC: `age-keygen -o key.txt` (it prints `Public key: age1...`). Repository > Settings > Environments > `azure-production` > Environment variables > Add variable `DJAI_BACKUP_AGE_RECIPIENT` = that `age1...` line. **key.txt (the private key, `AGE-SECRET-KEY-...`) stays offline with the owner, never in the repo, GitHub or Azure**; the deploy refuses a private key in the variable. Then a session runs `azure-deploy.yml` mode `full` again, which creates the job. (The job's entry point `tools.ops.backup_job` is part D, `infra/README.md`.) | GitHub environment **variable** (public key only) |
| 8 | Owner facts (**nothing to set**: the workflow has defaults, below) | `DJAI_PUBLIC_URL`, `DJAI_OPERATOR_ADDRESS`, `DJAI_OPERATOR_ADDRESS_AR`, `DJAI_HOSTING_PROVIDER`, `DJAI_SERVER_COUNTRY` and the country source `DJAI_GEOIP_DB` (production refuses to start without a country source). Row 9 keeps `app` grey-clouded (DNS only), so requests do not arrive from Cloudflare's addresses and `DJAI_BEHIND_CLOUDFLARE=1` would leave every country "unverified" (`geo.py`); the source is therefore `DJAI_GEOIP_DB`, the DB-IP "IP to Country Lite" CSV (CC BY 4.0) that the image carries at `/opt/geoip/dbip-country-lite.csv`. A variable the owner sets overrides the default | GitHub environment **variables** (optional), not secret |
| 9 | Cloudflare DNS for `sonobolt.com` and the custom domain | After the first deploy: `az containerapp show -n sonobolt-web -g sonobolt-uae --query "{fqdn:properties.configuration.ingress.fqdn,verification:properties.customDomainVerificationId}"`. Cloudflare dashboard > sonobolt.com > DNS > Records > add `CNAME app` > that fqdn, **DNS only (grey cloud)**, and `TXT asuid.app` > the verification id. Then the commands under "Custom domain" below. The marketing site stays on Cloudflare Pages: Pages project > Custom domains > `sonobolt.com` and `www` | DNS records, a managed certificate |
| 10 | `.ae` redirect | Cloudflare > sonobolt.ae > DNS: proxied (orange) placeholder `A @ 192.0.2.1` and `CNAME www` > `sonobolt.ae`; Rules > Redirect Rules > "Redirect from sonobolt.ae and www.sonobolt.ae to https://sonobolt.com/${uri path}", 301, preserve the path. Also: .ae name servers at Tasjeel must point to Cloudflare (the registrar step is still open per `docs/CHECKLIST.md`) | Cloudflare |
| 11 | GPU quota | the portal form above | Microsoft |
| 12 | The OIDC sign-in, once | `bash infra/setup-github-oidc.sh` (next section) | Entra app `sonobolt-deploy`, two role assignments, the GitHub environment |

Secret storage choice: **Container Apps secrets** (as `infra/README.md` says), not Key Vault. A secret there is write-only through
the portal and readable by anyone with Contributor on the app: the owner, and the deploy identity `sonobolt-deploy` (it must
read them to keep them across a `full` deploy). The GitHub environment secrets are the owner's input for the first deploy and
for rotation; after that Azure holds every value, and an empty GitHub secret means "keep Azure's". Key Vault is the upgrade if a
secret must be rotated without a redeploy; it adds a resource and a role, not before launch.

## Deploys from GitHub Actions with OIDC (the normal route)

No Azure secret exists anywhere: GitHub proves "this is a job in the environment `azure-production` of this repository" with
a short-lived OIDC token, and Entra trusts exactly that. Sessions never see a secret; they only dispatch the workflow.

### Once, by the owner

1. On his own machine (Git Bash, or Azure Cloud Shell), signed in with `az login` as the subscription's Owner and, if
   available, `gh auth login`:

   ```bash
   bash infra/setup-github-oidc.sh
   ```

   It creates or reuses (safe to run again): the Entra app registration **`sonobolt-deploy`** and its service principal (no
   client secret); a **federated credential** with issuer `https://token.actions.githubusercontent.com`, audience
   `api://AzureADTokenExchange`, subject `repo:ahmadmhdnabilalzain-bot@286641016/Sonobolt@1408814680:environment:azure-production:ref:refs/heads/main` (immutable owner and repository ids, as GitHub sends them since the rename from `djai-engine`; Azure compares the subject exactly, so a credential holding the old `djai-engine` name is refused, AADSTS700213. Rename note: create the new credential first, rerun `azure-deploy.yml`, then remove the old one; a rename-proof option is a flexible federated credential matching the `repository_id` claim, see the Microsoft page https://learn.microsoft.com/entra/workload-id/workload-identities-github-immutable-subjects, whose exact syntax should be checked there before use) (the script sets the repository's OIDC subject template to repo + environment + ref first; it applies to every OIDC workflow of the repository, and `azure-deploy.yml` is the only one; an older credential with the previous subject is replaced); and two role
   assignments **on the resource group `sonobolt-uae` only**: **Contributor**, and **Role Based Access Control
   Administrator** with a condition that allows adding or removing only **Storage Blob Data Contributor** and **Storage
   Blob Delegator** (the two roles the template assigns), and only for service principals and users, never groups. Nothing is granted on the subscription. It prints the three
   identifiers (client id, tenant id, subscription id; not secrets). **GitHub comes first**: with `gh` signed in it creates
   the environment **`azure-production`** (deployment branch `main` only, read back to confirm; the owner as required
   reviewer where GitHub allows it), and only then touches Azure. If `gh` is missing or not signed in, or the branch rule
   cannot be confirmed, it prints the clicks, **exits non-zero without having created anything in Azure**, and the owner
   re-runs it after fixing that. At the end it sets the variables `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`, `SONOBOLT_REGISTRY_USER`.
2. The environment's **secrets**, typed by the owner into GitHub only (never in chat, never in a session): repository >
   Settings > Environments > `azure-production` > Environment secrets > Add secret, or `gh secret set NAME --env
   azure-production` (it asks for the value with hidden input): `DJAI_STRIPE_SECRET_KEY` (row 1), `GHCR_PULL_TOKEN`
   (row 6), `STRIPE_SETUP_KEY` (for `stripe-setup.yml`), and after the first deploy `DJAI_SMTP_USER`, `DJAI_SMTP_PASSWORD`
   (row 4). Not `DJAI_STRIPE_WEBHOOK_SECRET` (row 2).
3. The environment's **variables** (not secret): **none is required beyond the four the script sets.** The owner facts have
   defaults in `.github/workflows/azure-deploy.yml` (`${{ vars.NAME || 'default' }}`: a variable the owner sets wins):

   | Variable | Default when unset |
   |---|---|
   | `DJAI_PUBLIC_URL` | `https://app.sonobolt.com` |
   | `DJAI_OPERATOR_ADDRESS` | `Botanica, Jumeirah Village Circle (JVC), Dubai, United Arab Emirates` (the line of `invoices.py` `OPERATOR`, the site footer and Terms 1.1) |
   | `DJAI_OPERATOR_ADDRESS_AR` | `بوتانيكا، قرية جميرا الدائرية (JVC)، دبي، الإمارات العربية المتحدة` (the same sources) |
   | `DJAI_HOSTING_PROVIDER` | `Microsoft Azure (UAE North region)` (Privacy section 3 names Microsoft Azure, UAE North) |
   | `DJAI_SERVER_COUNTRY` | `United Arab Emirates` |
   | `DJAI_GEOIP_DB` | `/opt/geoip/dbip-country-lite.csv` (inside the image; next section) |
   | `DJAI_BACKUP_AGE_RECIPIENT` | none: backups OFF until the owner sets it (row 7) |

   Optional: `DJAI_BEHIND_CLOUDFLARE` (only if `app` is ever proxied through Cloudflare) and
   `SONOBOLT_MODELS_UPLOADER_OBJECT_ID` (the owner's user object id). `full` stops before creating anything if
   `DJAI_HOSTING_PROVIDER` is empty or no country source is usable (next section), because production refuses to start on
   either and `/health` would never answer.

### First deploy and the country check (`DJAI_BEHIND_CLOUDFLARE` / `DJAI_GEOIP_DB`)

Production starts only with one country source: `DJAI_BEHIND_CLOUDFLARE=1`, or `DJAI_GEOIP_DB` naming a file that exists.
The image carries the DB-IP "IP to Country Lite" CSV at `/opt/geoip/dbip-country-lite.csv` (`deploy/Dockerfile`, which also
sets `ENV DJAI_GEOIP_DB` to that path; added by PR #262), and the workflow's default is the same path, so **the first `full`
deploy needs no country variable and no upload**. `azure-deploy.sh` accepts a path under `/opt/geoip/` without looking for it:
the file is inside the image, which the runner cannot open. That is safe because production checks the file itself when the
web container starts (`refuse_unready_production` in `web/app.py`) and refuses to start without it; the deploy then fails at
the `/health` wait instead of leaving an app without a country check. **The image must be built from a `main` that contains
PR #262**; an older image fails that way.

A newer table on the records share instead (optional, later): upload it (`az storage file upload --account-name <sbrec...>
--share-name data --source <csv> --path <name>.csv --auth-mode key`), set the variable `DJAI_GEOIP_DB=/data/<name>.csv` and
run `full` again (image-only does not change settings). For a path under `/data/` the script checks that the file is on the
share and refuses if not; on the first deploy the share does not exist yet, so a `/data/` path is refused then.

**Plan limit to know:** in a private repository GitHub offers environments with secrets and branch rules from GitHub Pro up,
but **required reviewers only on GitHub Enterprise** (public repositories have both on every plan). The script tries the
reviewer and says so if GitHub refuses it. Without it, production is guarded by: manual dispatch only, branch `main` only (in
the workflow and in the environment), the typed confirmation, and the federated credential that trusts only this environment.
Then anyone who can push to or merge into `main` can deploy, and that includes sessions that merge PRs. Owner decision: accept
that, or protect `main` so that only he can merge.

### Every deploy, by anyone with the repository (a session included)

Actions > **Azure deploy** > Run workflow, branch `main`:

| Input | Value |
|---|---|
| `image` | `ghcr.io/ahmadmhdnabilalzain-bot/sonobolt-web@sha256:<64 hex>` from the `publish` run summary (anything else is refused before sign-in) |
| `mode` | `what-if` (default, changes nothing) / `image-only` (new image for `sonobolt-web`, `sonobolt-tick`, and `sonobolt-backup` when it exists; secrets, settings and everything else untouched) / `full` (`main.bicep` what-if, then create: the first deploy and infrastructure changes) |
| `confirm` | `deploy-production` for `image-only` and `full` |

From a shell: `gh workflow run azure-deploy.yml --ref main -f image=ghcr.io/...@sha256:... -f mode=what-if`.

What a run does (`infra/azure-deploy.sh`): it refuses while a web replica is running (a second replica during the revision
switch would write the same records share, and a running replica may be serving an order; retry when it sleeps). For `full`
it takes each secret from the GitHub environment, else keeps the live app's value, else generates it (admin token, IP salt,
receipt key) or writes a placeholder: the webhook placeholder starts with `whsec_` (production starts) but matches no Stripe
signature (the webhook answers 400) until `stripe-setup.yml` runs; SMTP gets a placeholder on the first deploy only. It keeps
any custom domain already bound (a `full` PUT would otherwise unbind `app.sonobolt.com`), runs freshclam once if the share has
no signatures, waits for `/health` = 200 on the app's FQDN, and writes image, previous image (for rollback), FQDN, revision and
any placeholder to the run summary. Every value is masked before use; none is printed, uploaded or written to the summary. The
log names only each value's source.

Rollback of a bad image: `image-only` with the "previous image" of the bad run's summary.

## The first deploy, when told to

Order of events:

1. `azure-deploy.yml` mode **`what-if`** with the image. It runs before any secret exists (dummy values; a what-if applies
   nothing). Read it: only creates; `sonobolt-email` and `notify.sonobolt.com` unchanged.
2. **`full`**, `confirm` = `deploy-production`. Creates everything, runs freshclam (the share has no signatures yet), waits for
   `/health`. The summary flags two placeholders: the webhook secret, and SMTP (mail does not work yet).
3. Owner: SMTP (row 4) on the new `sonobolt-comms`, the two GitHub secrets, then **`full`** again; the summary no longer flags
   mail.
4. `infra/check-audio-store.sh` (owner, laptop): no FAIL.
5. **`stripe-setup.yml`** mode `create-webhook` (live mode). Until it has run, nobody is told the address.
6. DNS and the custom domain (row 9 and "Custom domain" below).
7. The end-to-end test (below). Next morning: `az consumption usage list` and Cost Management by meter (risk 1).

`stripe-setup.yml` and `azure-deploy.yml` both change `sonobolt-web`; their concurrency groups now match (both
`azure-production`, no cancel), so GitHub queues the second run until the first ends.

**Small window to know:** `azure-deploy.sh` checks that no replica runs (`refuse_if_awake`) a few seconds before it
creates the new revision. A visitor who wakes the app in that window gets a replica that can overlap the new revision's for
a moment, and two replicas would write the same records share. Deploy at a quiet hour with nobody ordering; the first
deploy has no customer, so it cannot happen there.

**Recommended once, by the owner, after the first deploy** (not done by any script): a delete lock on the resource group, so
a wrong command or a cleanup cannot remove the email service and everything else in it. It stops deletes only, not updates:

```bash
az lock create --name keep-sonobolt-uae --lock-type CanNotDelete --resource-group sonobolt-uae
```

Remove it (`az lock delete --name keep-sonobolt-uae --resource-group sonobolt-uae`) before an intended teardown below.

### Custom domain (owner, once row 9's two DNS records exist)

```bash
az containerapp hostname add  -n sonobolt-web -g sonobolt-uae --hostname app.sonobolt.com
az containerapp hostname bind -n sonobolt-web -g sonobolt-uae --hostname app.sonobolt.com \
  --environment sonobolt-env --validation-method CNAME          # creates and binds a free managed certificate
az containerapp hostname list -n sonobolt-web -g sonobolt-uae -o table          # bindingType SniEnabled
curl -s https://app.sonobolt.com/health                                          # {"ok":true}
```

Every later `full` deploy keeps the binding (it reads the live list first). The managed certificate renews itself only while
the CNAME still points at the app (grey cloud).

### The end-to-end test (the Stripe plan above)

One small order on the owner's own card through `https://app.sonobolt.com`. Stripe takes a **hold** (manual capture); the app
captures only when the download link is emailed. Before that: Stripe Dashboard (live) > Payments > the "Uncaptured" payment >
**Cancel**. No money moves, so nothing is refunded and no fee is charged. Check: Developers > Webhooks > the endpoint > event
deliveries answered 200 for `payment_intent.amount_capturable_updated` and `payment_intent.canceled`, and the app shows the
order released. (Without GPU quota, Gate 0, the job cannot finish; the app then releases the hold itself, which also passes.)

### Laptop fallback (Actions refused or down)

Git Bash, `az login`, `az account set --subscription cef64f52-2166-4c4e-bf81-362fed6b1ca8`. Each secret is entered with **no
echo and no shell history**, exported, used, and cleared:

```bash
read -rs DJAI_SMTP_USER;          export DJAI_SMTP_USER;          echo   # type or paste, Enter; nothing is shown or saved
read -rs DJAI_SMTP_PASSWORD;      export DJAI_SMTP_PASSWORD;      echo   # (first deploy: skip both, a placeholder is used)
read -rs DJAI_STRIPE_SECRET_KEY;  export DJAI_STRIPE_SECRET_KEY;  echo
read -rs SONOBOLT_REGISTRY_TOKEN; export SONOBOLT_REGISTRY_TOKEN; echo   # the classic PAT of row 6
# The workflow's defaults are not in the script: export them here (the values of the table above). The backup key is
# optional (unset: backups OFF).
export SONOBOLT_REGISTRY_USER=ahmadmhdnabilalzain-bot DJAI_PUBLIC_URL=https://app.sonobolt.com \
       DJAI_OPERATOR_ADDRESS='...' DJAI_OPERATOR_ADDRESS_AR='...' DJAI_HOSTING_PROVIDER='Microsoft Azure (UAE North region)' \
       DJAI_GEOIP_DB=/opt/geoip/dbip-country-lite.csv   # DJAI_BACKUP_AGE_RECIPIENT=age1... once row 7 is done
infra/azure-deploy.sh what-if 'ghcr.io/ahmadmhdnabilalzain-bot/sonobolt-web@sha256:...'
infra/azure-deploy.sh full    'ghcr.io/ahmadmhdnabilalzain-bot/sonobolt-web@sha256:...'
unset DJAI_SMTP_USER DJAI_SMTP_PASSWORD DJAI_STRIPE_SECRET_KEY SONOBOLT_REGISTRY_TOKEN
```

It is the workflow's own script, so the same rules apply (random values generated or kept, placeholders, the custom domain
kept, freshclam, health). Only the secret's name is on a command line, so the history holds no value. On a laptop the script
prints no mask lines (they would show the value).

PowerShell, without the script (`az` directly):

```powershell
$s = Read-Host -AsSecureString 'DJAI_STRIPE_SECRET_KEY'; $env:DJAI_STRIPE_SECRET_KEY = [Net.NetworkCredential]::new('', $s).Password
# ... the same for each secret, and $env:NAME = '...' for each fact and SONOBOLT_WEB_IMAGE, then:
az deployment group what-if -g sonobolt-uae --name sonobolt-infra --parameters infra/main.bicepparam
az deployment group create  -g sonobolt-uae --name sonobolt-infra --parameters infra/main.bicepparam
Remove-Item Env:DJAI_SMTP_USER, Env:DJAI_SMTP_PASSWORD, Env:DJAI_STRIPE_SECRET_KEY, Env:SONOBOLT_REGISTRY_TOKEN, `
            Env:DJAI_STRIPE_WEBHOOK_SECRET, Env:DJAI_ADMIN_TOKEN, Env:DJAI_IP_SALT, Env:DJAI_WORKER_RECEIPT_KEY
```

Without the script nothing is generated, kept or protected for him: he enters `DJAI_STRIPE_WEBHOOK_SECRET`, `DJAI_ADMIN_TOKEN`,
`DJAI_IP_SALT`, `DJAI_WORKER_RECEIPT_KEY` the same way (on a redeploy, the values Azure already holds, or a redeploy changes
them), sets `SONOBOLT_WEB_CUSTOM_DOMAINS` to the live list once `app.sonobolt.com` is bound (`az containerapp show -n
sonobolt-web -g sonobolt-uae --query properties.configuration.ingress.customDomains -o json`), and runs freshclam by hand:
`az storage directory create --account-name <sbrec...> --share-name data --name clamav --auth-mode key`, then
`az containerapp job start -n sonobolt-freshclam -g sonobolt-uae`.

### Rollback, step by step (first deploy)

No customer exists before step 7 and nothing is announced, so each rollback stays inside `sonobolt-uae`. **Never** run
`az group delete`: the group holds the adopted email service `sonobolt-email` and its domain `notify.sonobolt.com`, which the
deploy only reads and which no command below touches. Deleting is the owner's; the commands are prepared here for him.

| Step that failed | What is left | What to do |
|---|---|---|
| `what-if` | nothing (it changes nothing) | read the error; fix the input, variable or template |
| `full`, during `az deployment group create` | what was created before the error (Portal > `sonobolt-uae` > Deployments > `sonobolt-infra`, or `az deployment operation group list -g sonobolt-uae -n sonobolt-infra -o table`). No customer data yet | Preferred: fix and run `full` again; it is idempotent and reuses what exists. To remove the attempt instead, delete **only the created resources, by name**, in this order: `az containerapp delete -n sonobolt-web -g sonobolt-uae --yes`; `az containerapp job delete -g sonobolt-uae --yes -n` each of `sonobolt-tick`, `sonobolt-backup`, `sonobolt-freshclam`; `az containerapp env delete -n sonobolt-env -g sonobolt-uae --yes`; `az monitor log-analytics workspace delete -n sonobolt-logs -g sonobolt-uae --force true --yes`; `az communication delete -n sonobolt-comms -g sonobolt-uae --yes` (unlinks the domain; `sonobolt-email` stays); `az storage account delete -g sonobolt-uae --yes -n` each name that `az storage account list -g sonobolt-uae --query "[].name" -o tsv` lists starting with `sbrec`, `sbaud` or `sbbak`; `az identity delete -g sonobolt-uae -n` each of `sonobolt-id-web`, `sonobolt-id-tick`, `sonobolt-id-backup`; then `az role assignment list -g sonobolt-uae -o table` and `az role assignment delete --ids <id>` for any left with an unknown principal. Afterwards `az resource list -g sonobolt-uae -o table` shows only `sonobolt-email` and its domain |
| freshclam (no signatures) | everything deployed; uploads cannot be scanned, so production refuses them | `az containerapp job execution list -n sonobolt-freshclam -g sonobolt-uae -o table`, `az containerapp job logs show -n sonobolt-freshclam -g sonobolt-uae --container freshclam`; Docker Hub "too many requests" passes with a later retry. Run `full` again (it runs freshclam while the share has none), or `az containerapp job start -n sonobolt-freshclam -g sonobolt-uae` and then `az containerapp revision restart` of the latest revision. Nothing to undo |
| `/health` not 200 | everything deployed, the app not starting (no DNS yet, nobody sees it) | `az containerapp logs show -n sonobolt-web -g sonobolt-uae --container web --tail 100`: a production refusal lists the missing settings. Fix the variable or secret in GitHub and run `full` again; for an image fault, `image-only` with a fixed image. Asleep it costs nothing |
| `stripe-setup.yml` | the placeholder webhook secret: every Stripe event is refused (400), so a paid hold could not start a job | take no orders; read its report, fix, run it again. An endpoint created with wrong settings: Stripe Dashboard > Developers > Webhooks > that endpoint > Delete. Any hold taken meanwhile: Payments > Uncaptured > Cancel |
| DNS / custom domain | the two Cloudflare records, maybe a binding and a managed certificate | `az containerapp hostname delete -n sonobolt-web -g sonobolt-uae --hostname app.sonobolt.com --yes`; `az containerapp env certificate list -n sonobolt-env -g sonobolt-uae -o table`, then `az containerapp env certificate delete -n sonobolt-env -g sonobolt-uae --certificate <name> --yes`; delete `CNAME app` and `TXT asuid.app` in Cloudflare. The marketing site (Pages) and the email domain are not affected |
| the end-to-end test | a live hold on the owner's card | Payments > Uncaptured > Cancel (the plan anyway); if the app captured by mistake, Refund (Stripe keeps its fee) |
| OIDC setup, if abandoned | app `sonobolt-deploy`, its two role assignments, the GitHub environment | `az ad app delete --id <client id>` (removes the service principal and the federated credential); `az role assignment list -g sonobolt-uae -o table` and delete the two left with an unknown principal; GitHub > Settings > Environments > `azure-production` > Delete |

## Not verified

The first deploy itself; the resource-group-scope what-if (the scope moved after the last what-if); the group guard against
Azure; `infra/setup-github-oidc.sh` and `azure-deploy.yml` have never run (Actions is refused on this account; `azure-deploy.sh`
was exercised only with a stand-in `az` that returns canned answers); whether Entra accepts the role-assignment condition
exactly as written; whether azure/login finds the subscription when the identity holds roles on the group only; that a
Container Apps PUT without `customDomains` unbinds a hostname (a PUT replaces the whole ingress; guarded against, not observed);
whether Container Apps accepts `subPath` and SMB `flock` as written; the cost lines marked unmeasured; the Environment
Management meter (risk 1). Prices are list prices of 10 Nov 2026.
