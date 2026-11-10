# Kept for the local session (browser and laptop)

The owner's rule (10 Nov 2026, DJAI-245): browser and laptop work waits for a local session on his PC, where Claude does
all of it in Microsoft Edge (Claude extension installed) and in his terminal. He steps in only where a password or a
payment is needed (marked **owner**). Cloud sessions add points here instead of asking. Details live in
docs/DEPLOY-FIRST.md and docs/SECRET-FREE-WORKFLOWS.md.

## Browser

- [ ] GitHub Actions billing: payment failed or spending limit reached; every CI job refused since 10 Nov 10:30 UTC.
      Blocks all merges. **Owner**: payment.
- [ ] GitHub environment `runpod` (main only, no reviewers) holding `RUNPOD_API_KEY`; delete the repository-level copy.
- [ ] GitHub environment `azure-production` secrets: `GHCR_PULL_TOKEN` (classic token, `read:packages`),
      `DJAI_STRIPE_SECRET_KEY` (live restricted key), `STRIPE_SETUP_KEY` (webhook-endpoint key), later `DJAI_SMTP_USER` and
      `DJAI_SMTP_PASSWORD`. **Owner**: sign-ins only.
- [x] Stripe account: QuotesDone's (owner, DJAI-248); the two restricted keys come from it.
- [ ] Stripe Dashboard > Settings > Customer emails: switch off "Successful payments" and "Refunds" (DJAI-255), after
      checking QuotesDone does not rely on Stripe's receipts; if it does, leave them on and ask the owner.
- [ ] Azure SMTP username on `sonobolt-comms` (after the first deploy creates it).
- [ ] Azure GPU quota request, NVadsA10v5, UAE North, 36 vCPUs (after deciding Azure GPU vs RunPod).
- [ ] Cloudflare DNS for app.sonobolt.com (after the first deploy) and the Pages custom domains.
- [ ] sonobolt.ae as the UAE site (DJAI-247): at Tasjeel, point sonobolt.ae to Cloudflare's name servers (**owner**: Tasjeel
      sign-in); then the site on both domains with hreflang (no IP redirect).
- [ ] Country source for the app host: GeoIP file or Cloudflare proxying (owner decision).
- [ ] RunPod: no top-up now (owner, 10 Nov: about US$13 there). He refills once these runs finish. **Owner**: payment.

## Laptop terminal

- [ ] `infra/setup-github-oidc.sh` (Entra app, OIDC subject bound to main, roles on sonobolt-uae); optional delete lock.
- [ ] Scratch lessons (DJAI-243): the owner's 15 YouTube lessons into the private draft release
      `djai-private-scratch-lessons-20261110` (YouTube refuses cloud sessions).
- [ ] Scratch sounds (DJAI-256): download the cleared clips into the private draft release
      `djai-private-scratch-sounds-20261110` (Freesound's file server refuses cloud sessions): Bronxio CC0 own-voice clips
      239468, 239470, 239467, 239473, 239466, 239472, 239471 (pre-scratched loops: references), and public-domain spoken
      words from Citizen DJ (Tony Schwartz collection, no attribution needed) for a raw "ahh" and short words. Shortlist and
      licences: research notes SAMPLE-SOURCES.md.
- [ ] Cleanup from the 10 Nov handover: `../_rev246`, `../_rev246b`, `../_ledger10`, `C:\Users\Opera\Projects\DJAI-azure`;
      duplicate licence-safe archives after the sha256 check.
