# Kept for the local session (browser and laptop)

The owner's rule (10 Nov 2026, DJAI-245): browser and laptop work waits for a local session on his PC, where Claude does
all of it in Microsoft Edge (Claude extension installed) and in his terminal. He steps in only where a password or a
payment is needed (marked **owner**). Cloud sessions add points here instead of asking. Details live in
docs/DEPLOY-FIRST.md and docs/SECRET-FREE-WORKFLOWS.md.

## Next local session: Claude does these itself, in this order (updated 16 Nov 2026, DJAI-306)

The owner's rule (DJAI-306): anything that needs him at a keyboard waits for his next local session, where Claude
does it on his PC (Git Bash, Edge with the Claude extension). Cloud sessions never ask for these; they add them here.
He only signs in or pays where marked **owner**.

1. Azure sign-in subject for GitHub (one `az` command, Laptop terminal below; **owner**: `az login` only). Unblocks the app.
2. Then from the cloud or local: deploy the app (`azure-deploy.yml`, mode full), `app-domain.yml`, check
   https://app.sonobolt.com/health.
3. Azure email user name (SMTP) on `sonobolt-comms` into the azure-production secrets; optional delete lock. Launch blocker:
   sign-in codes cannot be mailed without it.
4. Backup key: `age-keygen` on the PC, public key into DJAI_BACKUP_AGE_RECIPIENT, key.txt kept offline (**owner** keeps it).
5. Watermark key (DJAI-301): generate a 32-byte key on the PC, store it as an azure-production secret and mount it as
   DJAI_WATERMARK_KEY_FILE; a copy offline with the backup key (losing it makes old marks unreadable). The mark stays off
   until he picks the strength by ear (below).
6. Google Search Console for sonobolt.com and sonobolt.ae (browser).
7. Scratch competition routines from YouTube into the private release (YouTube refuses the cloud), when scratch resumes.
8. Optional tidiness: delete branch `claude/bridge-beat-20261110` (cloud sessions cannot delete branches).
9. Ear test (DJAI-310/312): create the private draft release `djai-private-alm-ear-test-20261116`, upload
   `alm-ear-clips-v1.tar` (sent in chat 16 Nov; sha256 a63d6175...03f4e), then dispatch `runpod-run.yml` job `alm-ear-test`
   (mode read-only, then paid, max_usd 3.00). Cloud sessions cannot create releases or upload files.
10. Push tag `archive/cleanup-20261116` at `980d9cf7f4c577ca1ad2882e999b76e702886a54` (main before the DJAI-313 clean-up,
    `docs/CLEANUP-20261116.md`; cloud sessions cannot push tags): `git tag archive/cleanup-20261116 980d9cf7f4c577ca1ad2882e999b76e702886a54 && git push origin archive/cleanup-20261116`.

**Only he can decide or hear** (asked when the work reaches them, not before):
- Real Stripe test payment and refund; analytics on (DPA signed 9 Nov per DJAI-202).
- Watermark strength by ear on two real mixes (after the app is live).
- Mobile: in-app purchase pricing, developer accounts.
- Our own generator Stage 2 (on hold, DJAI-303): budget, CC BY data, his own productions, commissioned kits.
- Final listening yes/no on anything the listener (DJAI-305) has already passed.

## Browser

- [x] GitHub Actions billing: payment failed or spending limit reached; every CI job refused since 10 Nov 10:30 UTC.
      Blocks all merges. **Owner**: payment. Done 10 Nov: runs pass again from 11:56 UTC (Actions budget $201 of $300,
      Visa on file). Note: the account's Packages budget is $0, which may refuse private GHCR storage beyond the free tier.
- [x] GitHub environment `runpod` (main only, no reviewers) holding `RUNPOD_API_KEY`; delete the repository-level copy.
      Done 10 Nov: new RunPod key `sonobolt-github-env-runpod` in the environment (owner pasted it into `gh secret set`);
      repository-level secret deleted; the old RunPod key `sonobolt-github` disabled (not deleted). Until PR #258 merges,
      `gpu-test.yml` on main still reads the repository secret and stops at once with no key.
- [x] GitHub environment `azure-production` secrets: `GHCR_PULL_TOKEN` (classic token, `read:packages`),
      `DJAI_STRIPE_SECRET_KEY` (live restricted key), `STRIPE_SETUP_KEY` (webhook-endpoint key), later `DJAI_SMTP_USER` and
      `DJAI_SMTP_PASSWORD`. **Owner**: sign-ins only. Done 10 Nov for the first three: Stripe live restricted keys
      `sonobolt-app` (Checkout Sessions, PaymentIntents, Charges and Refunds: Write) and `sonobolt-setup` (Webhook
      Endpoints: Write); classic token `sonobolt-ghcr-pull` (`read:packages` only, expires 9 Nov 2027). SMTP pair: below.
- [x] Stripe account: QuotesDone's (owner, DJAI-248); the two restricted keys come from it.
- [x] Stripe Dashboard > Settings > Customer emails: switch off "Successful payments" and "Refunds" (DJAI-255), after
      checking QuotesDone does not rely on Stripe's receipts; if it does, leave them on and ask the owner. Checked 10 Nov:
      both were already off in live mode; QuotesDone's own code requires them off (`stripe_checkout/index.ts`, check E).
- [ ] Azure SMTP username on `sonobolt-comms` (after the first deploy creates it). **Local** (needs the owner-level
      `az` sign-in on this laptop), together with the optional delete lock.
- [x] Azure GPU quota request, NVadsA10v5, UAE North, 36 vCPUs. Decided by the owner 10 Nov (DJAI-259): RunPod for all
      GPU work before launch, Azure always for the public service, so the quota is needed before launch. Submitted 10 Nov
      in the portal (the CLI answers ContactSupport; the Support API refuses the Free plan): support request
      2611100050003148, severity C, contact by email to the Azure account. Microsoft answers by email; check with
      `az quota show --resource-name StandardNVADSA10v5Family --scope /subscriptions/<sub>/providers/Microsoft.Compute/locations/uaenorth`.
- [x] Cloudflare API token `sonobolt-github` (the repository secret `CLOUDFLARE_API_TOKEN`) had only Pages Write. Done 10
      Nov: a Zone policy with DNS Edit on exactly sonobolt.com and sonobolt.ae added (dashboard summary read back: Pages Edit
      on the account, DNS Edit on the two zones); the token value did not change. **Cloud** sessions can now write the
      app's DNS records (`CNAME app`, `TXT asuid.app`) and the .ae records through a workflow.
- [ ] Cloudflare DNS for app.sonobolt.com (after the first deploy) and the Pages custom domains. **Cloud** (token above).
      10 Nov: skipped until the cloud session has deployed the app (owner). The Pages domains wait too: the production project `sonobolt-site` does
      not exist yet (`site-production.yml` creates it); only `sonobolt-preview` ("Under development") exists, and
      sonobolt.com has no DNS records.
- [ ] sonobolt.ae as the UAE site (DJAI-247): ~~at Tasjeel, point sonobolt.ae to Cloudflare's name servers~~ already done:
      on 10 Nov the zone is active on Cloudflare and public DNS answers aarav/holly.ns.cloudflare.com, as for sonobolt.com.
      Left: the site on both domains with hreflang (no IP redirect), with the production Pages project.
- [x] Country source for the app host: GeoIP file or Cloudflare proxying. Decided 10 Nov (technical, Claude's call): a GeoIP
      file, DB-IP "IP to Country Lite" (CC BY 4.0, no account, monthly), because app.sonobolt.com stays DNS-only (grey
      cloud) for Azure's managed certificate, so Cloudflare's country header never reaches the app. **Cloud** builds it
      (fetch in a workflow, attribution in third_party/).
- [x] RunPod: no top-up now (owner, 10 Nov: about US$13 there). He refills once these runs finish. Settled (DJAI-246):
      nothing to ask him; the runner's floor keeps spend inside the balance.

## Laptop terminal
- [ ] (Optional, tidiness only) **Rejected BPM bridge (DJAI-304).** It is archived as branch
      `claude/archive-bridge-v2-rejected-20261116` (cloud sessions cannot create tags or delete branches). PR #294 is closed.
      If you want the old working branch gone: github.com/ahmadmhdnabilalzain-bot/Sonobolt/branches, bin icon on
      `claude/bridge-beat-20261110`. Leaving it does no harm.
- [ ] **First Azure deploy blocked (10 Nov 18:49 UTC): the Azure sign-in for GitHub needs its subject updated.** GitHub now
      names this repository by its permanent ids in the deploy token (AADSTS700213 refused the old subject). **Local**
      (needs the owner-level `az login`, no password typed into chat), in Git Bash on the PC, one command:
      `MSYS_NO_PATHCONV=1 az ad app federated-credential create --id e9c98e9e-5ef0-4c3c-b3c5-06e8857dbdf2 --parameters '{"name":"github-azure-production-sonobolt","issuer":"https://token.actions.githubusercontent.com","subject":"repo:ahmadmhdnabilalzain-bot@286641016/Sonobolt@1408814680:environment:azure-production:ref:refs/heads/main","audiences":["api://AzureADTokenExchange"]}'`
      (Alternative: run `infra/setup-github-oidc.sh` from `main` after this PR merges; its default REPO is now Sonobolt. It reuses the credential name `github-azure-production`, so it updates the existing credential in place rather than adding a second one.)
      Order, once: (1) create the new credential with the command above; (2) the cloud session reruns azure-deploy.yml (image ghcr.io/ahmadmhdnabilalzain-bot/sonobolt-web@sha256:d1c8d08e46a0061b6f8bf2f15df2118f03d646a952b5343ebd8391e6c7bfea7f, mode full); (3) after a successful run, delete the old credential with `az ad app federated-credential delete --id e9c98e9e-5ef0-4c3c-b3c5-06e8857dbdf2 --federated-credential-id github-azure-production`.
      Rename-proof option for later: a flexible federated credential (claimsMatchingExpression on the `repository_id` claim), per https://learn.microsoft.com/entra/workload-id/workload-identities-github-immutable-subjects; check its exact syntax there before use.
- [ ] Licence-safe stem audio for #251's second calibration grid (DJAI-268): it lives only on the owner's PC
      (`DJAI-lean/datasets/licence-safe`). Either run `bash tools/qa/stembench/grid2.sh <that dir> <out>` there (about
      1.2 h on 20 cores; branch claude/stems-licence-safe-20261109) and push the outputs, or upload the windows
      (`licence_safe_fetch.py clips`, about 1 GB) to a private draft release for a pod. **Local**, only if the pod cannot
      fetch the public sources itself.
- [ ] Scratch competition routines (DJAI-263): about 6-10 videos, e.g. Red Bull 3Style world finals and DMC world
      finals winning sets (720p, with subtitles if any), into the private draft release
      `djai-private-scratch-routines-20261110` with a MANIFEST (links, sha256), as for the lessons. Research use while
      building (DJAI-240). **Local** (YouTube refuses the cloud).

- [ ] Backup key (DJAI-262): `age-keygen -o key.txt` on the owner's PC; the public key (`age1...`) goes into the
      azure-production variable DJAI_BACKUP_AGE_RECIPIENT (GitHub > Settings > Environments); key.txt stays offline
      (password manager or USB), never in Git or Azure. Until then the first deploy runs with backups OFF (its summary
      says so); the next deploy after this creates the nightly backup job. **Local**.

- [x] `infra/setup-github-oidc.sh` (Entra app, OIDC subject bound to main, roles on sonobolt-uae); optional delete lock.
      Done 10 Nov from PR #254 head 848d2015: environment `azure-production` limited to main (read back; GitHub refused a
      required reviewer on this plan), OIDC subject template repo+context+ref, app `sonobolt-deploy` (client id
      e9c98e9e-5ef0-4c3c-b3c5-06e8857dbdf2, no secret), federated credential for environment azure-production on
      refs/heads/main, Contributor and the conditioned RBAC Administrator on sonobolt-uae only, the four environment
      variables. Git Bash needs `MSYS_NO_PATHCONV=1` (else `/subscriptions/...` scopes are rewritten). The delete lock
      waits for the first deploy (DEPLOY-FIRST.md).
- [x] Scratch lessons (DJAI-243): the owner's 15 YouTube lessons into the private draft release
      `djai-private-scratch-lessons-20261110` (YouTube refuses cloud sessions). Done 10 Nov: 15 MP4 (720p), info.json each,
      English auto-subtitles for 8 (YouTube answered 429 for the rest: transcribe the audio), MANIFEST-lessons.md with the
      links and sha256; 667 MB, draft. Note for the study: lessons 1-10 are about large-BPM transitions (the parked bridge,
      DJAI-237), 11-15 about scratching in FL Studio. **Cloud** studies them: `gh release download
      djai-private-scratch-lessons-20261110`.
- [ ] Scratch sounds (DJAI-256): download the cleared clips into the private draft release
      `djai-private-scratch-sounds-20261110` (Freesound's file server refuses cloud sessions): Bronxio CC0 own-voice clips
      239468, 239470, 239467, 239473, 239466, 239472, 239471 (pre-scratched loops: references), and public-domain spoken
      words from Citizen DJ (Tony Schwartz collection, no attribution needed) for a raw "ahh" and short words. Shortlist and
      licences: research notes SAMPLE-SOURCES.md. 10 Nov: the seven Bronxio clips are in the release (Freesound's HQ MP3
      previews, CC0; the original WAVs need a Freesound login) with MANIFEST-freesound.md. Citizen DJ: the grant reads
      "free to use and reuse ... even for commercial purposes, all without asking permission" (not the words "public
      domain"); clips are being picked by local transcription; MANIFEST-citizen-dj.md follows. If this local session ends
      first, the **cloud** can finish it: the sample packs are on s3.amazonaws.com (citizen-dj-assets.labs.loc.gov).
- [x] Cleanup from the 10 Nov handover: `../_rev246`, `../_rev246b`, `../_ledger10`, `C:\Users\Opera\Projects\DJAI-azure`;
      duplicate licence-safe archives after the sha256 check. Done 10 Nov: `_rev246` and `_rev246b` were empty folders
      (removed); `_ledger10` (claude/handover-20261110 at 5cb08401) and `DJAI-azure` (codex/azure-first-deploy-20261110 at
      19a6ee2d) were clean, no stash, heads on origin: worktrees removed, branches kept. Of the archives only
      `DJAI-lean/datasets/licence-safe/academic/albumdb/stems_mixed.zip` had an extracted copy: all 272 entries matched
      by size and CRC32 and all 259 index files (`tools/qa/stembench/licence_safe_index.json`, PR #251) by sha256, so it
      was deleted (4,959,457,891 bytes, sha256 c7967ecb0b5328a26ee70d7b834754de5d89f10ef9abdb556f9d84b752c12bf2). Kept
      (no extracted copy, not proven duplicates): albumdb `masters_stereo.zip`, chorale_bricks `01_AudioAndAnnotations.zip`,
      five Falcon zips.
