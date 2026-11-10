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
| `RUNPOD_API_KEY` | repository secret (exists) | owner | `gpu-test.yml`, `runpod-run.yml` |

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
- A hand-run `infra/main.bicep` sets `stripe-webhook-secret` from `DJAI_STRIPE_WEBHOOK_SECRET` in that shell: an empty
  value overwrites the stored one. The image-only deploy leaves Container Apps secrets alone.

## RunPod runs (`.github/workflows/runpod-run.yml`, `tools/runpod/`)

One allow-listed job (`tools/runpod/jobs.json`) on one Secure Cloud pod, with the `gpu-test` rules: the key and the
GitHub token stay on the runner, the pod gets a throwaway SSH key and deletes itself on time, cleanup always runs.
Money: `tools/runpod/budget.json`, US$24 in total, at most US$6 a run (hard-coded too). The total is a balance floor
(balance before the first paid run minus 24); a pod's life is cut so (price + disk) x hours stays within
min(max_usd, balance - floor), and no pod starts with under 30 minutes. Paid runs start only from `main`.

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

1. **RunPod top-up, about US$23**, in RunPod's billing page. On 10 Nov the balance was US$13.59 against the old
   stemlab floor of US$11.84; the US$24 budget above that floor needs about US$35.84. Then a session runs the read-only
   mode and commits `balance_floor_usd` = that balance minus 24 (paid mode refuses until then).
2. **Stripe**: create a restricted key (live mode) with Webhook Endpoints: Write and store it as `STRIPE_SETUP_KEY` in
   `azure-production`. Run `create-webhook` only after `https://app.sonobolt.com` answers.
3. **Azure OIDC**: the app registration, federated credential and environment variables in `docs/DEPLOY-FIRST.md`.
   Contributor on `sonobolt-uae` covers `az containerapp secret set` and `revision restart`.
4. **GitHub Actions billing**, so any of this can run.
