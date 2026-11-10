# Secret-free workflows

No session ever holds a key. Keys live in GitHub (or Azure) and reach only workflow runs; GitHub cannot show a stored
secret again, not even to the owner. A session starts a workflow with `gh workflow run` and reads its summary, log and
artifact. Nobody asks for a key in chat, and no key is written to a file, an issue or Git.

Status, 10 Nov 2026: written and unit-tested only. GitHub Actions is refused for this account (billing), so neither
workflow has run, and nothing here has touched the real Stripe, Azure or RunPod APIs.

## Where each secret lives

| Name | Kind, place | Entered by | Used by |
|---|---|---|---|
| `STRIPE_SETUP_KEY` | secret of the GitHub environment `azure-production` | owner | `stripe-setup.yml`. A Stripe restricted key, same mode as the app's key (live), with Webhook Endpoints: Write |
| `DJAI_STRIPE_SECRET_KEY` | optional secret of `azure-production` | owner | `stripe-setup.yml` check reports only its class (`rk_live` ...) and whether production accepts it (`payments.key_problems`). The app's own copy is the Container Apps secret `stripe-secret-key` |
| `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID` | variables (not secrets) of `azure-production`; OIDC federated login, no Azure password anywhere | owner | `stripe-setup.yml` and the Azure deploy workflow |
| `stripe-webhook-secret` | Container Apps secret on `sonobolt-web` (`sonobolt-uae`), read by the app as `DJAI_STRIPE_WEBHOOK_SECRET` | `stripe-setup.yml` only, straight from Stripe | the app's webhook |
| `RUNPOD_API_KEY` | secret of the GitHub environment `runpod` (deployment branches: `main` only). Today it still sits at repository level: see owner step 1 | owner | `gpu-test.yml`, `runpod-run.yml`, `runpod-sweep.yml` |

How the owner enters one: GitHub > repository Settings > Environments > `azure-production` > Add environment secret.
Or in his own terminal: `gh secret set STRIPE_SETUP_KEY --env azure-production` (it prompts for the value; nothing is
echoed). Never in chat. Recommended on `azure-production`: required reviewer = owner, deployment branches = `main` only.

## Stripe setup (`.github/workflows/stripe-setup.yml`, `tools/ops/stripe_setup.py`)

Main only, environment `azure-production` (so each run waits for the owner's approval if a reviewer is required).
Target: `https://app.sonobolt.com/api/stripe/webhook` with exactly `checkout.session.expired`,
`payment_intent.amount_capturable_updated`, `payment_intent.canceled` (the three events `payments.py` handles; a test
checks this against the code).

```
gh workflow run stripe-setup.yml -f mode=check                                           # read-only
gh workflow run stripe-setup.yml -f mode=create-webhook -f confirm=create-webhook
gh workflow run stripe-setup.yml -f mode=roll-webhook-secret -f confirm=roll-webhook-secret
gh run list --workflow stripe-setup.yml -L 1        # then: gh run watch <id>; gh run view <id> --log
gh run download <id> -n stripe-setup-report         # report.json: classes, endpoint ids, URLs, events, next step
```

- `check` lists endpoints and says what to do next. `create-webhook` does nothing if a correct endpoint exists, fixes
  its events if they differ, else creates one and writes its signing secret into the Container App, then restarts the
  active revision. If Azure refuses the secret, the new endpoint is deleted again.
- Stripe shows a signing secret only once, at creation, and has no API to roll it. If the endpoint exists but Azure has
  no secret, `roll-webhook-secret` creates a new endpoint, stores its secret, restarts, then deletes the old one.
- `infra/azure-deploy.sh` keeps the live `stripe-webhook-secret` and, until this workflow has run, creates it as a
  placeholder (`whsec_placeholder_...`, which matches no Stripe signature, so the webhook answers 400). `check` reads the
  value, masks it at once and looks only at its prefix: a placeholder counts as absent ("placeholder in Azure", next
  step `create-webhook`). `create-webhook` therefore also rolls a correct endpoint whose Azure secret is a placeholder
  or missing (new endpoint, store, restart, delete the old one); only a real secret plus a correct endpoint is
  "nothing changed". It cannot check that a real secret belongs to this endpoint: send a test event from the Dashboard.

## RunPod runs (`.github/workflows/runpod-run.yml`, `tools/runpod/`)

One allow-listed job (`tools/runpod/jobs.json`) on one Secure Cloud pod, with the `gpu-test` rules: the key and the
GitHub token stay on the runner, the pod gets a throwaway SSH key and deletes itself on time, cleanup always runs.
Money: `tools/runpod/budget.json`, US$24 in total, at most US$6 a run (hard-coded too). The total is a balance floor
(balance before the first paid run minus 24); a pod's life is cut so (price + disk) x hours stays within
min(max_usd, balance - floor), and no pod starts with under 30 minutes.

The key is a secret of the environment `runpod`, limited to `main`, so branch code never sees it. `read-only` and `paid`
jobs run only from `main` (from a branch they are skipped). `rehearse` has no key, is its own job and runs from any
branch. `gpu-test.yml` is built the same way. Both workflows share the concurrency group `runpod`, so a gpu-test pod and
a runpod-run pod never run at once (GitHub keeps one waiting run per group; a third dispatch replaces the waiting one).
Without the key the job fails at its first step with "RUNPOD_API_KEY is not set in the GitHub environment 'runpod'".

Pods are named `sonobolt-run-<job>-<epoch second it deletes itself>`. If `POST /pods` fails with anything but RunPod's
"no instances currently available", the runner terminates every `sonobolt-run-*` pod and stops (a 5xx or timeout may
have created the pod). `cleanup` ends our pods and only reports other pods (gpu-test's, the owner's); it fails only
for a `sonobolt-run-*` pod it could not end. `runpod-sweep.yml` runs hourly from `main` and ends `sonobolt-run-*` pods
more than an hour past the deadline in their name. Do not add required reviewers to `runpod`: the sweep would wait.

```
gh workflow run runpod-run.yml -f job=stems-finetune-smoke                               # read-only: balance, prices, plan
gh workflow run runpod-run.yml -f job=stems-finetune-smoke -f mode=rehearse              # pod script on GitHub's CPU, US$0
gh workflow run runpod-run.yml -f job=stems-finetune-smoke -f mode=paid -f max_usd=2.00 -f baseline=<balance printed>
gh run download <id> -n runpod-run-<id>             # run.json, logs, small numbers files
```

Weights (files matching the job's `weights_globs`) go to the job's private draft release (`gh release download <tag>`),
never to Git or the artifact; audio and other large files are listed and dropped. `stems-finetune-smoke` refuses until
`tools/stemtrain/pod_entry.sh` from PR #255 is on `main`. A GitHub job lasts at most 6 hours, so a longer training run
must checkpoint and continue over several dispatches (the entry gets `POD_DEADLINE_AT`).

## Owner steps

0. **RunPod environment** (new, before any RunPod workflow can work): create the environment `runpod`
   (Settings > Environments, deployment branches: `main` only, no required reviewers), add `RUNPOD_API_KEY` there
   (GitHub UI, or `gh secret set RUNPOD_API_KEY --env runpod`, which prompts), then delete the repository-level
   `RUNPOD_API_KEY`. Until then the workflows find no key and fail at once with a message saying so.
1. **RunPod balance** (DJAI-246): no top-up now; the owner refills after these runs. A session runs the read-only mode
   and commits `balance_floor_usd` = max(0, balance - 24), so the first runs spend inside the balance there (about
   US$13 on 10 Nov). After his refill, the floor is raised to new balance - (24 - spent so far), so the total stays
   within US$24 (paid mode refuses until a floor is committed).
2. **Stripe**: create a restricted key (live mode) with Webhook Endpoints: Write and store it as `STRIPE_SETUP_KEY` in
   `azure-production`. Run `create-webhook` only after `https://app.sonobolt.com` answers.
3. **Azure OIDC**: the app registration, federated credential and environment variables in `docs/DEPLOY-FIRST.md`.
   Contributor on `sonobolt-uae` covers `az containerapp secret set` and `revision restart`.
4. **GitHub Actions billing**, so any of this can run.
