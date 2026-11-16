# Launch plan (DJAI-293)

Written 10 Nov 2026. Target: web app live on **Mon 16 Nov, fallback Tue 17 Nov**; mobile app starts after. "Launch" means sonobolt.com live and working for customers the owner invites first; social posting is a later step (DJAI-238). Sources: `docs/CHECKLIST.md` (reconciled today), `HANDOVER.md`, `docs/DEPLOY-FIRST.md`, `docs/OWNER-LATER.md`, `docs/PRODUCTION-READINESS.md`, `docs/stems/LAUNCH-ORDER.md`.

Effort figures are rough guesses, not measurements. Where: **O** owner, **L** local session on his PC (Edge, `az`, terminal), **C** cloud session.

## 1. Remaining work, grouped

### A. Engine (riskiest, runs in parallel with B)

| # | Item | Where | Depends on | Effort |
|---|---|---|---|---|
| A1 | Stems runs on RunPod and the scoreboard table: four stems vs every public model (DJAI-241, 265, 268). Gate 0 drums pilot: cut melody-in-drums leak by 3 dB on the 13 EDM windows | C (RunPod, US$24 total, US$6 a run, balance about US$13) | #258 allow-listed workflow (merged); licence-safe grid audio on the owner's PC (L, `grid2.sh`, about 1.2 h) | 1 to 2 days, runs overnight |
| A2 | Owner listens to our best stems on 3 songs before any stem use in mixes (DJAI-275) | O (about 30 min) | A1 listening render (`listen-render` job) | 30 min plus a day for the render |
| A3 | Judged full trial mix the owner hears: 10 nearby-BPM songs, no bridge (DJAI-226, 238) | C renders, O listens | A2 decision on stems (else fall back to the current local stems, DJAI-182) | 0.5 day render, 1 h listening |
| A4 | Scratch rebuild against references (DJAI-289, 290, 291): measure the two reference recordings (stroke lengths, pitch curves, fader, levels), judge ours against them, then demos | C analysis, L for the competition routines the cloud cannot fetch (DJAI-263), O ear | owner's 15 lessons in the private release | 3 to 5 days; will not finish in time on his ear's terms unless the references measure close early |
| A5 | ~~BPM bridge (DJAI-285, 235)~~ **Dropped 16 Nov (DJAI-304).** Big tempo gaps use a transition effect (impact with a riser, echo-out, a scratch once his files come), B landing on its 1 at its own tempo; the bridge code left main in `docs/CLEANUP-20261116.md` | - | - | - |
| A6 | Weak joins, 8-hour render never run, critic bar (a mix with a low score still ships): decide the hold rule | C, O decides | A3 | 1 day |

### B. App and infrastructure

| # | Item | Where | Depends on | Effort |
|---|---|---|---|---|
| B1 | Azure first deploy. Blocked on one local command: update the federated credential subject (`az ad app federated-credential update ...`, `docs/OWNER-LATER.md`, PR #274 open); then rerun `azure-deploy.yml` (image `sonobolt-web@sha256:d1c8d08e...`, mode `full`) | L for the `az` command (5 min), then C | owner-level `az login` | 0.5 day |
| B2 | `app.sonobolt.com`: `CNAME app` and `TXT asuid.app` on Cloudflare (token has DNS Edit), Azure managed certificate, GeoIP gate on | C | B1 | 2 h |
| B3 | Sonobolt production site on both domains (`site-production.yml`, DJAI-247), merge #272 (site 8/10) and #277 (About portrait) | C | green CI; #272 owner-accepted (DJAI-292) | 0.5 day |
| B4 | Email sign-in codes: Azure Communication Services SMTP username on `sonobolt-comms`, then `DJAI_SMTP_USER` and `DJAI_SMTP_PASSWORD` environment secrets, deploy `full`. Placeholders mean mail does not work until then | L (sign-in), then C | B1 | 1 h |
| B5 | Live Stripe test payment and refund on a small real order (authorise, capture on mail, refund); webhook via `stripe-setup.yml create-webhook`; Stripe verification of the service description (DJAI-205) | C plus O for the card | B1, B4 | 0.5 day |
| B6 | ClamAV scanning live (sidecar and `freshclam` job), tested with the EICAR test file | C | B1 | 2 h |
| B7 | Backup key (`DJAI_BACKUP_AGE_RECIPIENT`, until set there are no backups), delete lock on the resource group, one restore drill | L for the key, then C | B1 | 3 h |
| B8 | Open rows in `docs/PRODUCTION-READINESS.md` (61 MISSING or PARTIAL): confirm which of the six blockers and eleven before-paid-launch items are now closed by #224, #225, #230, #234, #243, #267; close the rest. Likely open: external health pinger and alerts, an 8-hour measured order, Dependabot and `torch` pin, site CSP and HSTS, five old Actions secrets (DJAI-151), Playwright browser path, axe and a 500 MB phone upload | C | B1 | 2 days |
| B9 | Security: merge the CWE fixes (#265), App Review code gated in production | C | green CI | 0.5 day |
| B10 | GPU quota (support request 2611100050003148) and the public service's GPU path; until then RunPod covers GPU work (DJAI-259) | C waits on Microsoft | none | none from us; check by email |
| B11 | CI and merge hygiene: open PRs #195, #196, #256, #259, #265, #272, #274, #276, #277; each merge restarts the next one's CI (about 20 min) | C | none | 1 day total, parallel |

### C. Owner and legal

| # | Item | Where | Notes |
|---|---|---|---|
| C1 | PostHog: ledger DJAI-202 and DJAI-220 say the EU project is set up and the **DPA is signed (9 Nov)**. So analytics may be switched on with the consent banner; the production site build still waits on the "DPA ticked" gate (#264), so tick it and set the repo variables. Confirm once in the PostHog dashboard that the DPA shows as signed | O ticks, C builds | consent-gated only, no session replay, IP discarded |
| C2 | Search Console verification and sitemap submit for both domains (`docs/SEO-OWNER.md`) | O or L | after B3 |
| C3 | IP filing: UAE copyright registration self-filing pack (DJAI-274); no lawyer; "not a patent" (DJAI-273) | O files, C prepares | not a launch gate |
| C4 | Social accounts: Instagram and LinkedIn first, then Facebook, then TikTok and Snapchat (DJAI-232); profile art exists (#183). Posting is after launch | O creates, C posts via Blotato | after launch |
| C5 | Legal blanks: four in Privacy section 3, DMCA street address, licence activity AED 200 at most (DJAI-192), no lawyer read the texts (DJAI-105) | O | Terms already say what is true; risk stays with the owner |
| C6 | Tasjeel: `.com` registrant verification email, `.ae` organisation error (DJAI-168) | O | may already be resolved; DNS answers on Cloudflare |

### D. Mobile app (after the web launch)

| # | Item | Where | Notes |
|---|---|---|---|
| D1 | Apple Developer Program and Google Play Console accounts | O (identity, payment: Apple US$99 a year, Google US$25 once; check current fees) | start the enrolment on Mon 16 so approval runs while web is live |
| D2 | iOS in-app purchase rules (DJAI-205): digital services consumed in the app generally must use Apple in-app purchase; a mix delivered as a file for a custom service is a grey area. Decide web-pay-only, in-app purchase, or reader-style. Read current App Store Review Guidelines section 3.1 before building | C research, O decides | biggest design risk for mobile |
| D3 | App Review account window (`DJAI_REVIEW_UNTIL`, security finding F1): a review login that expires and is gated in production (#265) | C | needs the store submission date |
| D4 | Store listings, screenshots, privacy labels and data-safety form, age rating, support and privacy URLs, icons (in the brand kit) | C drafts, O approves | privacy labels must match `docs/legal/` Privacy text |
| D5 | Mobile shell (shared tokens exist, DJAI-119), push of API versioning (PRODUCTION-READINESS LATER), 8 h upload from a phone | C | after launch |

## 2. Schedule (today is Tue 10 Nov)

The riskiest work goes first: stems, then scratch and bridge, run in parallel with the deploy chain because they need different people.

| Day | Engine | App and infra | Owner |
|---|---|---|---|
| **Tue 10 (tonight)** | A1: start the stems runs on RunPod (overnight) | merge ready PRs on green; #274 | run the one `az` command (B1) when at his PC |
| **Wed 11** | A1 scoreboard read; A4: measure both scratch references; start listening render for A2 | B1 deploy, B2 DNS, B3 site production | A2 prep; Azure SMTP user (B4) in the same local session |
| **Thu 12** | A2 owner listens to stems on 3 songs (decision: our stems, or the current local stems); A5 bridge prototype on A4 numbers | B4, B5 Stripe live test and refund, B6 ClamAV, B7 backup key | listen; pay the small test order with his card |
| **Fri 13** | A3 judged full trial mix rendered (10 songs, no bridge); scratch demos only if the judge says close to the references | B8 readiness rows, B9 CWE, B10 check | listen to the trial mix; C1 tick PostHog; C2 Search Console |
| **Sat 14** | A6 fix the worst joins the owner names; A4 and A5 final demo set | full dress rehearsal on the live URL: sign-up, upload 10 songs, pay, receive link, delete proof, refund | listen to scratch and bridge demos: accept or switch off |
| **Sun 15** | freeze engine; tag; go or no-go review | freeze infra; backup restore check; alerts reach the owner's phone; rollback rehearsal | decide go or no-go in the evening |
| **Mon 16** | monitor first orders | launch the site to the owner and invited users; D1 start store enrolments | place a real order himself |
| **Tue 17** | fallback launch day if Mon slips | | |

## 3. Go and no-go list for launch day

**Must be true (no-go if any is false):**
1. app.sonobolt.com answers over HTTPS and `/health` is green; production start checks pass (admin token, trusted proxy, https URL).
2. Sign-up with an emailed code works on a real inbox; sign-in codes arrive (B4).
3. One real small order end to end: card hold, mix delivered by link, capture on delivery, refund works (B5).
4. Uploads are malware-scanned and fail closed (B6); songs and stems are deleted when the mix is ready and the deletion log shows it.
5. Backups exist with a tested restore, and the owner receives alert emails (B7, B8).
6. The owner has heard a full trial mix from the current engine and accepts it as shippable (A3). His ear outranks the critic.
7. Terms, Privacy and Copyright pages match the product (24 h link, AED 99 an hour, UAE hosting).
8. Cost caps in place: Azure US$50 a month with 80% alert, RunPod US$24 total.

**May ship switched off (never block launch):**
- **Scratches**: off unless the owner's ear accepts them (DJAI-289; they are off in customer mixes today).
- **BPM bridge**: dropped from the product (DJAI-304). Customer mixes with a gap over 10 BPM use the echo-out and drop (tempo cut) or the big-gap shape the chooser picks.
- **Own fine-tuned stems**: if A2 is not accepted, ship on the current local pretrained stems and say nothing public about the method (DJAI-272).
- Lyric video, production, Apple and Google sign-in, clean versions, WhatsApp, Arabic order flow, analytics (needs only the C1 tick), social posting.

**Fallback:** if any must-be-true item fails on Sun 15, launch Tue 17; if two days are not enough, invite-only soft launch to the owner and a few people, then widen.

## 4. Risks in one place

- Nobody has heard a mix from the current engine yet; this is the largest launch risk.
- Stems quality varies by genre (EDM and Metal lowest in the 5 Nov table); a 10-genre claim is not yet measured by our own judge.
- Scratch and bridge work has been rejected seven times; do not let it consume the deploy week.
- The deploy has never run against live Azure, Stripe or SMTP; the first run will find faults. Budget Wed to Fri for them.
- GitHub Actions budget is nearly all used on days with many pushes ($201 of $300 spent 10 Nov): batch merges.
- Apple's in-app purchase rule may force a design change for the mobile app.
