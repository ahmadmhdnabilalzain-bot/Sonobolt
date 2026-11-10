# Owner steps kept for a local session (browser and laptop)

The owner's rule (10 Nov 2026, DJAI-245): anything that needs him in a browser waits for a local session on his PC, where
Claude drives Microsoft Edge (Claude extension installed). Cloud sessions add to this list and do not ask for these steps
one by one. Secrets are typed into the service's own page, never into chat. Tick each line when done.

## Browser, in this order

1. [ ] **GitHub Actions billing** (blocks every CI run and merge since 10 Nov 10:30 UTC). github.com > Settings > Billing and
       plans: fix the failed payment or raise the Actions spending limit. Then re-run is automatic on the next push; a
       cloud session can resume the merge queue.
2. [ ] **GitHub environment `runpod`** (PR #258). Repository > Settings > Environments > New environment `runpod`;
       Deployment branches: Selected branches, add `main`; no required reviewers. Add secret `RUNPOD_API_KEY` (from
       RunPod > Settings > API Keys). Then delete the repository-level secret `RUNPOD_API_KEY` (Settings > Secrets and
       variables > Actions).
3. [x] **RunPod balance**: no top-up now (owner, 10 Nov: about US$13 there; he refills once these runs finish). The
       first runs spend inside it: `balance_floor_usd` is committed as 0.00 after the read-only reading. After his
       refill the floor is raised to (new balance - (24 - spent so far)), so the US$24 total still holds.
4. [ ] **GitHub classic token for image pulls** (PR #254): GitHub > Settings > Developer settings > Personal access tokens
       (classic) > Generate, scope `read:packages` only. Save it as secret `GHCR_PULL_TOKEN` of environment
       `azure-production` (created by step L1 below; do this step after L1).
5. [ ] **Stripe keys** (live mode):
       - restricted key for the app: Checkout Sessions Write, PaymentIntents Write, Refunds Write > secret
         `DJAI_STRIPE_SECRET_KEY` of `azure-production`;
       - restricted key for setup: Webhook Endpoints Write > secret `STRIPE_SETUP_KEY` of `azure-production`.
6. [ ] **Azure SMTP username** (after the first deploy creates `sonobolt-comms`): Portal > Communication Services >
       sonobolt-comms > Email > SMTP usernames (docs/DEPLOY-FIRST.md row 4) > secrets `DJAI_SMTP_USER`,
       `DJAI_SMTP_PASSWORD` of `azure-production`.
7. [ ] **Azure GPU quota**: Portal > Quotas > Compute > UAE North > Standard NVADSA10v5 Family vCPUs > 36
       (docs/DEPLOY-FIRST.md "GPU quota"). Decide first whether GPUs run on Azure (US$4.58/h) or RunPod (about US$0.27/h).
8. [ ] **Cloudflare DNS** for app.sonobolt.com (after the first deploy prints the FQDN and verification id):
       `CNAME app`, DNS only; `TXT asuid.app` (docs/DEPLOY-FIRST.md row 9). Pages custom domains sonobolt.com and www.
9. [ ] **sonobolt.ae**: Cloudflare redirect rule to sonobolt.com, and the name servers at Tasjeel (row 10).
10. [ ] **Country source decision**: GeoIP file (`DJAI_GEOIP_DB`) or Cloudflare proxying for the app host.

## Laptop terminal (same local session)

- L1. [ ] `bash infra/setup-github-oidc.sh` with `az` and `gh` signed in (creates the `azure-production` environment,
       main only, the OIDC subject, the Entra app and its two roles on sonobolt-uae). Optional: the CanNotDelete lock
       printed in docs/DEPLOY-FIRST.md.
- L2. [ ] Scratch lessons (DJAI-243): download the owner's 15 YouTube lessons with yt-dlp into the private draft release
       `djai-private-scratch-lessons-20261110` (commands in the 10 Nov session; YouTube refuses cloud sessions).
- L3. [ ] Laptop cleanup from the 10 Nov handover: remove `../_rev246`, `../_rev246b`, `../_ledger10`,
       `C:\Users\Opera\Projects\DJAI-azure`; delete the duplicate licence-safe archives after the sha256 check.
