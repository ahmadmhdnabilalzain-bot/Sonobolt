# First Azure deploy of Sonobolt (runbook)

Status on 10 Nov 2026: **prepared, not deployed.** Nothing below the line "Before the deploy" has been run. The real deploy waits
for an explicit "deploy" from the owner's lead, after PR #243 (the 24 h job limit the Terms promise) is merged.

Scope: subscription `Azure subscription` (`cef64f52-2166-4c4e-bf81-362fed6b1ca8`, pay as you go, tenant `quotesdone com`),
resource group `sonobolt-uae` (UAE North, exists, holds the email service). `infra/main.bicep` adopts that group; it does not
create a new one, so there is no `rg-sonobolt-prod`.

## Done in preparation

| Item | Result |
|---|---|
| Resource providers | Registered (free): `Microsoft.App`, `Microsoft.OperationalInsights`, `Microsoft.Storage`, `Microsoft.ManagedIdentity`, `Microsoft.Quota`, `Microsoft.Network`. Already registered: `Microsoft.Communication`, `Microsoft.Consumption`, `Microsoft.CostManagement`, `Microsoft.Compute`, `Microsoft.Authorization`. |
| Budget | `sonobolt-subscription-monthly`, US$50 per month, subscription scope, `infra/budget.bicep`. Emails to `management@quotesdone.com` at 80% of **actual** and 100% **forecast**. |
| What-if of `main.bicep` | Succeeded against the live subscription, again on 10 Nov after merging main (#243): 23 creates, 4 role assignments Azure cannot preview (a fifth only if a weights uploader is given), 3 `Ignore` (the adopted group, email service and domain), no change to anything adopted. No template fix was needed. |
| Digest guard | Tested against Azure: an image tagged `:latest` stops the what-if at `webDigest`. |
| GPU quota | Not requested yet; see "GPU quota" below. |

### The budget alerts; it does not stop spending

Exactly one budget exists. The portal budget `sonobolt-monthly` (US$20, billing account `AzureSignup`, ledger DJAI-220) was
**replaced**: the Bicep-managed `sonobolt-subscription-monthly` was created, then the old one deleted on 10 Nov 2026. Both
scopes were listed afterwards: one budget in total. (`az consumption budget list` shows only the subscription scope; the
billing-account budget needs the billing-scope REST path.)

A Cost Management budget sends an email when a threshold is crossed. It does **not** stop, pause or delete anything, and cost data
lags by hours. The real limits are the design: web max 1 replica, no standing GPU, a log cap of 0.1 GB a day, and the GPU worker
being absent from the template. The 100% alert is on the **forecast**, so it fires before the month is over; the 80% alert is on
actual spend. Redeploy with `infra/budget.bicep` to change the amount (parameter `amount`).

```bash
az deployment sub create --location uaenorth --name sonobolt-budget --template-file infra/budget.bicep
az consumption budget show --budget-name sonobolt-subscription-monthly --query "{amount:amount,grain:timeGrain}"
```

## What the what-if would create, and what it costs

Prices: Azure retail price API, UAE North, read 10 Nov 2026. Free monthly grants on Container Apps: 180,000 vCPU-s,
360,000 GiB-s, 2 M requests. Run times are the assumptions of `infra/README.md`, not measurements.

| Resource (all in `sonobolt-uae`) | SKU / size | Idle, per month | Per awake hour |
|---|---|---|---|
| Container Apps environment `sonobolt-env` | Consumption profile only, not zone redundant | $0 (see risk 1) | n/a |
| Container App `sonobolt-web` | min 0, max 1 replica; `web` 1.0 vCPU / 1 GiB + `clamd` 1.0 vCPU / 3 GiB = 2.0 vCPU / 4.0 GiB | $0 asleep | **$0.216** (2 x $0.0864 + 4 x $0.0108), after the free grants; a wake lasts at least the 300 s scale-down delay |
| Jobs `sonobolt-tick` (every 10 min), `sonobolt-backup` (02:30), `sonobolt-freshclam` (03:17) | 0.25 / 0.5 / 1.5 vCPU | about 15% of the grants, $0 | n/a |
| Log Analytics `sonobolt-logs` | PerGB2018, 30 days, cap 0.1 GB a day | $0 inside the 5 GB free ingestion; worst case about $0.23 a day if the cap were hit and the free 5 GB were used up | n/a |
| Storage `sbrec...` + share `data` | StorageV2 Standard_LRS, Files TransactionOptimized | about $0.06 for 1 GB, plus about $0.65 SMB operations of the tick job (unmeasured) | none |
| Storage `sbaud...` containers `audio`, `model-weights` | Standard_LRS, Hot, shared key off, no soft delete | $0.09 (4.4 GB of weights) | audio costs cents per GB-day while held |
| Storage `sbbak...` container `records-backup` | Standard_GRS, shared key off | cents | none |
| Communication Services `sonobolt-comms` (UAE) | linked to the verified `notify.sonobolt.com` | $0 standing; per email cents | per email |
| Managed identities `-web`, `-tick`, `-backup`; 4 role assignments (5 with a weights uploader) | none | $0 | $0 |
| Budget `sonobolt-subscription-monthly` | free | $0 | n/a |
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

1. PR #243 merged (24 h job limit). Then the lead's explicit "deploy".
2. **An image to deploy.** No workflow publishes the web image to `ghcr.io`. Needed: a manual workflow (`workflow_dispatch`,
   `packages: write`) that builds `deploy/Dockerfile`, pushes `ghcr.io/ahmadmhdnabilalzain-bot/djai-engine` and prints the digest
   (`sha256:...`). Until it exists, `SONOBOLT_WEB_IMAGE` has no value. A private package needs a pull token (owner step 6).
3. **Stripe test keys do not work with this image.** `deploy/Dockerfile` sets `DJAI_PRODUCTION=1`, and production refuses any key
   that is not `sk_live_` or `rk_live_` (`payments.key_problems`). A first run with TEST keys needs `DJAI_PRODUCTION` off, which
   also drops the other production checks. Decision needed before the deploy: either live restricted key with a small real order
   refunded afterwards, or a separate non-production first run. Not decided here.
4. Gate 0 (GPU) is independent of the first deploy: `DJAI_GPU_PROVIDER=azure` is only read when an order needs a GPU.

## What the owner provides or clicks

The owner pastes every secret himself, into his own shell or the portal. Nobody asks for a value in chat and no value is
written to a file or to Git.

| # | What | Exact place | Goes to |
|---|---|---|---|
| 1 | Stripe **keys** (TEST `sk_test_`/`rk_test_` only after blocker 3 is decided; otherwise the live restricted key) | Stripe Dashboard > Developers > API keys > Create restricted key. Permissions exactly: Checkout Sessions Write, PaymentIntents Write, Refunds Write (`deploy/README.md`, `DJAI_STRIPE_SECRET_KEY`) | env var `DJAI_STRIPE_SECRET_KEY` > Container Apps secret `stripe-secret-key` (web and tick) |
| 2 | Stripe **webhook secret** `whsec_...` | Stripe Dashboard > Developers > Webhooks > Add endpoint. URL `https://app.sonobolt.com/api/stripe/webhook`, same mode as the key, events exactly `payment_intent.amount_capturable_updated`, `payment_intent.canceled`, `checkout.session.expired`. Create it **after** the first deploy and row 9 (the URL must answer), copy the signing secret, then redeploy | env var `DJAI_STRIPE_WEBHOOK_SECRET` > secret `stripe-webhook-secret` (web only) |
| 3 | Email domain | **Already verified** (Domain, SPF, DKIM, DKIM2 all "Verified" on 10 Nov). Nothing to click. DMARC is "NotStarted" and optional: TXT `_dmarc.notify.sonobolt.com` = `v=DMARC1; p=none; rua=mailto:management@quotesdone.com` in Cloudflare DNS | none |
| 4 | SMTP credentials for Azure Communication Services | Portal > Communication Services > `sonobolt-comms` > Email > SMTP usernames > Add SMTP Username: pick or create the Entra application, give it the "Communication and Email Service Owner" role on `sonobolt-comms`, create a client secret (Entra > App registrations > the app > Certificates & secrets). Username is shown on the SMTP usernames page; password is the client secret | env vars `DJAI_SMTP_USER`, `DJAI_SMTP_PASSWORD` > secrets `smtp-user`, `smtp-password` (web and tick). Host `smtp.azurecomm.net`, port 587 are set in the template |
| 5 | Random values | generate locally, for example `openssl rand -hex 32` three times (admin token needs 32+ characters) | `DJAI_ADMIN_TOKEN`, `DJAI_IP_SALT`, `DJAI_WORKER_RECEIPT_KEY` > secrets `admin-token`, `ip-salt`, `worker-receipt-key` (web only). Keep the admin token in the owner's password manager |
| 6 | GitHub pull token, only while the image is private | GitHub > Settings > Developer settings > Personal access tokens > fine-grained, read access to Packages only, or make the package public | `SONOBOLT_REGISTRY_USER`, `SONOBOLT_REGISTRY_TOKEN` > secret `registry-password` |
| 7 | Backup key | `age-keygen -o key.txt` on the owner's machine; the public key (`age1...`) goes to `DJAI_BACKUP_AGE_RECIPIENT`. **key.txt stays offline, never in the repo or on Azure** | public key only |
| 8 | Owner facts | `DJAI_OPERATOR_ADDRESS`, `DJAI_OPERATOR_ADDRESS_AR`, `DJAI_HOSTING_PROVIDER`; `DJAI_GEOIP_DB` or `DJAI_BEHIND_CLOUDFLARE=1` (production refuses to start without one country source) | env vars, not secret |
| 9 | Cloudflare DNS for `sonobolt.com` (Cloudflare dashboard > sonobolt.com > DNS > Records) | After the deploy, `az containerapp show -n sonobolt-web -g sonobolt-uae --query "{fqdn:properties.configuration.ingress.fqdn,verification:properties.customDomainVerificationId}"`. Add: `CNAME app` > that fqdn, **DNS only (grey cloud)**; `TXT asuid.app` > the verification id. Then `az containerapp hostname add` and `bind` (managed certificate). The marketing site stays on Cloudflare Pages: Pages project > Custom domains > `sonobolt.com` and `www` | DNS records |
| 10 | `.ae` redirect | Cloudflare > sonobolt.ae > DNS: proxied (orange) placeholder `A @ 192.0.2.1` and `CNAME www` > `sonobolt.ae`; Rules > Redirect Rules > "Redirect from sonobolt.ae and www.sonobolt.ae to https://sonobolt.com/${uri path}", 301, preserve the path. Also: .ae name servers at Tasjeel must point to Cloudflare (the registrar step is still open per `docs/CHECKLIST.md`) | Cloudflare |
| 11 | GPU quota | the portal form above | Microsoft |

Secret storage choice: **Container Apps secrets** (as `infra/README.md` says), not Key Vault. A secret there is write-only through
the portal and visible to anyone with Contributor on the app, which is the owner. Key Vault is the upgrade if a secret must be
rotated without a redeploy; it adds a resource and a role, not before launch.

## The first deploy, when told to

```bash
az login && az account set --subscription cef64f52-2166-4c4e-bf81-362fed6b1ca8
az provider show -n Microsoft.App --query registrationState -o tsv                     # Registered
# export the variables of the owner table above yourself (infra/README.md lists their names); the image is a digest:
case "$SONOBOLT_WEB_IMAGE" in *@sha256:*) ;; *) echo "pin the image by digest"; exit 1;; esac
az deployment sub what-if --location uaenorth --name sonobolt-infra --parameters infra/main.bicepparam   # only creates
az containerapp replica list -n sonobolt-web -g sonobolt-uae -o table                  # empty or not found
az deployment sub create  --location uaenorth --name sonobolt-infra --parameters infra/main.bicepparam
infra/check-audio-store.sh                                                             # no FAIL
az storage directory create --account-name <sbrec...> --share-name data --name clamav --auth-mode login
az containerapp job start -n sonobolt-freshclam -g sonobolt-uae                        # clamd cannot start without signatures
curl -s https://<fqdn>/health                                                          # mail_ok, clamd
```

Order of events: deploy (linkEmailDomain stays `true`, the domain is verified) > freshclam > health > DNS (step 9) > Stripe
webhook (step 2) > redeploy with the webhook secret > one small order end to end > `az consumption usage list` next morning.
Rollback: redeploy the previous digest (the apps module name changes with the digest, so it is a new revision); nothing else moves.

## Later deploys from GitHub Actions with OIDC (plan only; nothing created)

Goal: the laptop is not needed after the first deploy. **Not done:** creating the app registration is a security setting the
owner must approve first.

1. **App registration** `sonobolt-deploy` in Entra (owner approves; `az ad app create`).
2. **Federated credential** on it, no secret: issuer `https://token.actions.githubusercontent.com`, audience `api://AzureADTokenExchange`,
   subject `repo:ahmadmhdnabilalzain-bot/djai-engine:environment:azure-production`. Binding to a GitHub **environment** (not a
   branch) means only a job that passed that environment's approval can sign in.
3. **Roles**, on the resource group `sonobolt-uae` only: Contributor, and "Role Based Access Control Administrator" limited to
   the two blob roles the template assigns (a condition on the assignment). The what-if needs Reader on the subscription.
   `main.bicep` is subscription-scoped only to adopt the group; a deployment at that scope also needs
   `Microsoft.Resources/deployments/*` on the subscription, which Reader plus the group roles do not give. Cheapest fix when this is
   built: move the template to resource-group scope (the group is adopted anyway), then nothing is granted above the group.
4. **GitHub environment** `azure-production` with required reviewer = the owner, and variables `AZURE_CLIENT_ID`,
   `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID` (identifiers, not secrets). Secrets (Stripe, SMTP, tokens) stay in Container Apps and
   are **not** copied into GitHub. A Bicep run needs every secret value, so the workflow only swaps the image
   (`az containerapp update --image <repo>@sha256:...`, and `az containerapp job update` for the tick and backup jobs), which
   leaves the existing Container Apps secrets as they are. `main.bicep` is then run by hand only for infrastructure changes.
5. **Workflows**: `publish-image.yml` (manual, builds and pushes, prints the digest, `permissions: packages: write`),
   `deploy.yml` (manual, input digest and a typed confirmation like `site-production.yml`, `permissions: id-token: write,
   contents: read`, `azure/login` pinned by commit SHA with client-id/tenant-id/subscription-id only, `what-if` then the update,
   health check, summary).
6. Same guard as today: no `pull_request` trigger may reach the environment; fork PRs get no token.

## Not verified

The first deploy itself; whether Container Apps accepts `subPath` and SMB `flock` as written; the cost lines marked unmeasured; the
Environment Management meter (risk 1). Prices are list prices of 10 Nov 2026.
