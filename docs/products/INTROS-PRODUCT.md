# Sonobolt Intros: fourth product (spec)

3 December 2026. Spec only: no code. Owner (3 Dec 2026, verbatim): "another update to the app is a 4th product. so we have the option of people requesting of adding an intro to their songs. and we will charge 5 dhs per track".

Method of every number: **[read]** from a file in this repo (path given), **[est]** my arithmetic on stated assumptions, **[unmeasured]** a guess to be measured. Nothing here is listening-accepted: PR #311's engine has one listening-accepted track (its PR text).

## 1. Product definition

- **Name** (owner picks): *Sonobolt Intros* (recommended: it follows "Sonobolt Mix / Studio / Visuals", site-v3/src/chrome.mjs), or *Sonobolt Intro Edit*. Arabic: *مقدّمات سونوبولت* (to be checked by an Arabic reader).
- **Customer uploads** songs (files or one zip; same upload, scan and zip-safety path as Mix). **Gets** one MP3 per song: an 8-bar intro, then the original from its first vocal entry, -3 dBTP, 6 ms fade-in (PR #311 `cli intros`), plus a per-song note (native or generated intro) from its JSON report. **Delivery (DJAI-334, 3 Dec 2026): stream-only.** Each finished intro appears in the account's in-app library and is played there (no zip, no download button, no 24-hour link, no DRM), the same as mixes. **A download exists only through the licensed-download exception** (owner, 3 Dec 2026): the customer uploads the record label's copyright authorisation and Sonobolt reviews and approves it; the legal wording is drafted separately in `docs/legal` and is not written here; it keeps playing with the window minimised and stays for as long as the account exists. The email says "your intros are ready" and links to the library. The customer's uploaded songs and stems are still deleted when the intros are ready (DJAI-157); only the output is kept. The player, library, storage and account-deletion rules are designed in `docs/products/STREAM-ONLY.md` (branch `claude/stream-only-spec-20261203`), not here.
- **Price: AED 5 per delivered track**, a flat price, not per minute. Charged only for tracks delivered (below).
- **Limits (proposal)**: 60 s minimum per song (`MIN_SONG_SECONDS`, PR #311) and **10 min maximum (owner, 3 Dec 2026: "max length is 10 minutes for a track and minimum is 1 minute"; set `DJAI_MAX_SONG_MINUTES=10` for this product, the Mix default is 15 [read] settings.py:54)**. Order **minimum 3 tracks (AED 15; owner, 3 Dec 2026: "minimum order is 3 songs")**, **maximum 30 tracks (AED 150)** at launch; `max_files` is 250 [read] but 30 keeps one order well inside the 24 h job limit [est: 30 x 10 min x 0.37 = 111 GPU-min of stems at the cap, 39 at 3.5 min]. Reason for the minimum: section 2.
- **MP3 format**: owner to confirm; recommend 320 kbps CBR (about 8.4 MB for a 3.5 min song, 24 MB at the 10 min cap [est]) so it matches what Mix delivers (check Mix's encoder setting before the build; I did not find the bitrate in the PR). Stored and streamed; never offered as a file unless decision 1 says so.
- **Intro options**: none shown at launch. Fixed defaults: 8 bars, riser **off** (owner's rule of 1 Dec, PR #311), native-intro reuse automatic. A later option list (4/8 bars, riser) needs the owner's riser library first.
- **A track that fails** (too short, unreadable, unsure intro, engine error): that track is not charged, the customer sees a plain reason per track (not "60.0 seconds"; see section 5), the other tracks still deliver (#311: failures never stop the batch). If every track fails the order is void and nothing is charged (Terms 10.5).
- **Re-do**: free re-run if a delivered file is faulty (corrupt, wrong song, clipped); the customer re-uploads that song because songs are deleted (Terms 10.7). No free re-dos for taste: the intro is one fixed recipe. Refund instead, if they prefer. Withdrawal before ready is free (Terms 10.10).
- **Not a mix**: no joining, no crossfades, no length estimate. The customer pays a known total up front.

## 2. Unit economics (all [est] unless marked)

Assumptions: average song 3.5 min; GPU stems 0.37 audio-min per min and US$0.27/h on RunPod [read] docs/GPU-TEST.md, but RunPod is test-audio only [read] docs/OPS-PER-USE.md; production candidates Azure UAE North NV36ads A10 US$4.576/h and AWS me-central-1 g5.2xlarge US$1.487/h [read] OPS-PER-USE.md; A10G is about 0.8 of an A5000 [est there]. US$1 = AED 3.67.

| Cost per track | Calculation | AED |
|---|---|---|
| Stems on GPU, Azure A10 | 3.5 x 0.37 = 1.3 min = 0.0216 h x 4.576 | 0.36 |
| Stems on GPU, AWS g5 | 0.0216 h x 1.25 (slower card) x 1.487 | 0.15 |
| Analysis, words, intro render, CPU | about 5 min on a 4-vCPU job at US$0.43/h [unmeasured; analysis was 243 s per song in docs/GPU-TEST.md, intros skip the planner and critic] | 0.15 |
| GPU start-up per **order** | 0.15 h billed [read] OPS-PER-USE.md: Azure 0.15 x 4.576 = US$0.69; AWS 0.15 x 1.487 | 2.52 / 0.82 |
| **Longest allowed track (10 min), GPU** | stems 10 x 0.37 = 3.7 min: Azure 0.0617 h x 4.576 = US$0.28; AWS 0.0617 x 1.25 x 1.487 = US$0.11; CPU work scaled by length (14 min at US$0.43/h = US$0.10) [unmeasured] | 1.4 (Azure) / 0.8 (AWS) |
| CPU-only fallback (no GPU), 3.5 min track | 3.5 min x 20 to 30 min per audio min = 70 to 105 min at US$0.43/h | 1.9 to 2.8 |
| **CPU-only, 10 min track** | 200 to 300 min at US$0.43/h | **5.3 to 7.9, more than the AED 5 price** |

Per track about **AED 0.5 (Azure) or 0.3 (AWS) at 3.5 min, up to 1.4 / 0.8 at the 10 min cap**; **CPU-only production would lose money on long tracks (about AED 5.3 to 7.9 at 10 min vs AED 5), so Intros needs the GPU path** plus the per-order start-up. Email and the cron are negligible [read] OPS-PER-USE.md (cents). **Kept-output storage (DJAI-334):** Azure Blob hot US$0.0203 per GB-month [read] OPS-PER-USE.md; one 320 kbps track is about 8.4 MB, so US$0.00017 per month, about AED 0.0006 per track-month, **AED 0.04 over 5 years** [est]; it grows with the library and with streaming egress (not priced here; see STREAM-ONLY.md). Small against the AED 5 price, but it is a running cost with no end while the account exists.

**Stripe UAE**: 2.9% + AED 1.00 per successful domestic card; +1% international; +1% currency conversion; AED 60 per dispute [read] docs/PAYMENTS-PLAN.md section 1.2 (read 8 Nov 2026; re-read before launch). Fee on a captured amount follows the captured amount; a cancelled hold costs nothing [read] payments.py header (authorise then capture).

| Order | Revenue | Stripe fee | Compute (Azure / AWS) | Left (Azure / AWS) | Left % |
|---|---|---|---|---|---|
| 1 track | 5.00 | 1.15 (23%) | 3.1 / 1.2 | **0.75 / 2.65** | 15 / 53 |
| 3 tracks | 15.00 | 1.44 | 4.3 / 1.9 | 9.3 / 11.7 | 62 / 78 |
| 5 tracks | 25.00 | 1.73 | 5.5 / 2.6 | 17.8 / 20.7 | 71 / 83 |
| 20 tracks | 100.00 | 3.90 | 14.5 / 7.0 | 81.6 / 89.1 | 82 / 89 |

Reading: AED 5 per track is profitable on every row **before overhead**, but a single track keeps AED 0.75 to 2.65 and one dispute (AED 60) wipes out about 12 tracks of margin; support time, failed tracks (compute spent, nothing charged), international-card surcharge and the owner's time are not modelled. On CPU-only, one track costs AED 1.9 to 2.8 plus the fee, so a single track barely breaks even. **Minimum order 3 tracks (AED 15), decided by the owner and the one I would have recommended**: the fixed AED 1.00 is then under 10% and a failed track does not turn the order negative. Owner may prefer 5 (AED 25). Failed tracks cost compute but not revenue: with a 10% failure rate margin falls by about AED 0.05 per track [est], small.

## 3. Integration with the web app

Reuse: upload, zip check, ClamAV, probe, `Pipeline.check_uploads` and `separate_stems`, the job queue, deletion of the customer songs at ready (outputs kept in the library, DJAI-334), deletion log, accounts, emails, invoices. Payment: **keep authorise-then-capture**: hold N x 5 at checkout, capture delivered x 5 in `settle` (payments.py); this gives "no charge for a failed track" with no refund. Add a fixed 10% hold margin? Not needed: the price is known, so hold = max price = N x 5.

Where the new product plugs in [read]: `pricing.PRESETS` ("dj", "full") feeds `jobs.submit(preset=...)`, `orders._check_quote/_price_order`, `context.quote_for`, `statements.shown(preset)` (hash of the shown Terms text), `payments.start_checkout` (line item name "Sonobolt mix, up to ..."), `invoices.create/finalize` (line items by minutes), `mail.compose`, `routes/mixes.py` (download), `retention.py`.

Build order: **PR-0 (small, first, one session)** defines the interface so the rest run in parallel; then PR-A, PR-B and PR-C in parallel; PR-D last.

| PR | Owner of files (no overlap) | Content |
|---|---|---|
| **PR-0 interface** (after #311 + fixes) | `web/pricing.py`, `web/settings.py`, `tests/test_lean_web_pricing_intros.py` | Preset `"intros"` in `PRESETS` (label, `per_track` flag); `RATE_PER_TRACK = Decimal("5")`; `intro_quote(n_tracks)` returns the same dict shape as `quote()` (`total_amount`, `total`, `currency`, `lines`, `length` replaced by `tracks`); `bill_delivered_tracks(quote, delivered_n)`; `INTRO_MIN_TRACKS=3`, `INTRO_MAX_TRACKS=30` as env-overridable settings. Tests: totals, 2 tracks refused, 31 refused, partial delivery bills delivered x 5. |
| **PR-A engine and jobs** | `web/engine.py`, `web/pipeline.py`, `web/jobs.py`, `web/stems.py`, `web/retention.py`, new `web/intro_store.py`, tests `test_lean_web_intros_job.py`, `test_lean_web_intro_store.py` | `Engine.intros(songs, work, out)` calls the #311 intros engine; `Pipeline.run` branches on `preset == "intros"` (stems, analysis, intros, no plan/render/critic); per-track results `{ok, reason}` stored on the job; `intro_store.py` writes each MP3 to the account library (the library, player and stream endpoints are built by the stream-only PRs of `docs/products/STREAM-ONLY.md` (PR #325); this PR only writes outputs into that library and adds no download route); no zip; retention keeps outputs for the account lifetime and still deletes songs and stems at ready; `stems.py`: refuse `htdemucs` when `settings.production` (new test). Per-track refusal text for short songs. |
| **PR-B order and money** | `web/routes/orders.py`, `web/context.py`, `web/statements.py`, `web/payments.py`, `web/invoices.py`, `web/mail.py`, `web/views.py`, `web/routes/public.py` (quote endpoint), tests `test_lean_web_intros_order.py`, `test_lean_web_intros_payment.py` | `/api/quote` and `POST /api/jobs` accept `preset=intros`, price from `intro_quote`, skip the length estimate and the 409 "price changed" path (price is deterministic); Checkout line item "Sonobolt Intros, N tracks (maximum price)", `unit_amount` N x 5 in fils; `settle` captures delivered x 5, 0 delivered cancels the hold; invoice lines "Intro, AED 5 x n" in AED (also fixes the US$ invoice note in HANDOVER); emails: "your intros are ready" (EN + AR), partial-delivery wording naming failed tracks; Terms version constant bumped (forces re-acceptance, Terms 19.2). |
| **PR-C website and legal** | all of section 4 | no Python. |
| **PR-D end to end** (after A, B) | `tools/qa/e2e_job.py` (intros mode), `tests/test_lean_web_e2e_intros.py`, `docs/products/INTROS-PRODUCT.md` status, `HANDOVER.md`, ledger and checklist rows | 3 songs: one too short, two ok: expect 2 MP3s, charge AED 10, hold released by AED 5, songs deleted, deletion log written. |

Ledger and CHECKLIST rows for the owner's instruction go into the first PR (DJAI-131).

## 4. Website and legal (PR-C)

- Products: `site-v3/src/chrome.mjs` (add "Sonobolt Intros" in EN and AR, link `/intros/`), new `site-v3/src/pages/intros.mjs`, `site-v3/src/pages/home.mjs` (products panel and a "from AED 5 per track" line), `site-v3/src/seo.mjs` (sitemap, titles).
- Pricing: `site-v3/src/limits.js` (add `AED_PER_TRACK = 5`, `MIN_TRACKS`, `MAX_TRACKS`), `site-v3/src/pages/pricing.mjs` (second table: 3, 10, 30 tracks; "pay only for delivered tracks"), `site-v3/src/pages/questions.mjs` (FAQ: what is an intro, what if a track fails, why a 3-track minimum, file format, 60 s minimum).
- Create flow: `site-v3/src/app/create.js`, `api.js`, `copy.mjs` (product choice: Mix or Intros; Intros shows track count and a fixed total).
- Legal (English and Arabic): `docs/legal/TERMS.md` and `.ar.md` (clause 2.2 service description; 10.1 add the per-track price; 10.2 note the hold equals N x 5; 10.5 "a track we do not deliver costs nothing"; 10.7 per-track faulty re-run; 9 and 9.4: songs and stems still deleted at ready, but finished intros are kept for the account lifetime and deleted with the account, clause 5.5; wording from STREAM-ONLY.md), `docs/legal/PRIVACY.md` and `.ar.md` (name the product in the processing purposes; stems tools unchanged), then copy into `site-v3/src/legal/`. Mixing music with an added intro is still the customer's own audio: `docs/legal/COPYRIGHT.md` rights warranty applies; add one line that Intros edits the customer's recording. Lawyer review is still pending (DJAI-105).
- Hourly Mix price: **AED 99 per hour** (owner, 3 Dec 2026: "hourly price is 99"), as in Terms and code; the AED 100 in HANDOVER section 1 and in the coordinator's brief is outdated and needs correcting there, outside this PR.

## 5. Dependencies and blockers

1. **PR #311 merges first**, after its two reviewer fixes: customer text prints "60.0 seconds" (`web/pipeline.py:169`, `web/routes/orders.py:419`; use "1 minute"), and the cached-analysis path skips the length check (location to be found in #311; every path into the engine must check `MIN_SONG_SECONDS`).
2. **No HTDemucs in production.** Its weights are non-commercial. #311's `tools/local/run.sh` defaults `DJAI_STEMS_BACKEND` to `htdemucs` (local use). The web default is already `local` [read] stems.py; PR-A adds a start-up refusal of `htdemucs` when `settings.production`, with a test. Weight-licence risk of the `local` cascade is the owner's (DJAI-182, third_party/bs-roformer/NOTICE.md).
3. **The app is not deployed.** Azure OIDC fix pending on the owner's PC; first Azure GPU gate (OPS-PER-USE.md Gate 0) not run; so section 2 compute is estimated, not measured. Intros needs a real run of 5 to 10 songs through the web path before the price is final.
4. **Stripe live keys exist** (docs/OWNER-LATER.md) but a real test payment and refund is still on the owner's list; Stripe's prohibited-business pre-approval question (PAYMENTS-PLAN.md section 1.3) covers this product too.
5. Engine limits from #311: thresholds uncalibrated; the owner has accepted one track by ear. Do not market quality claims before a listening batch.

## 6. Owner decisions

**Decided, no longer open (owner, 3 Dec 2026): "even for the intro its just stream. if they wanna download, they have to share the copyright approval from record label."** Intros are stream-only like mixes; the licensed-download exception is the only route to a file. Residual risk for the owner to know, my opinion and unmeasured: DJs usually need the file for rekordbox or Serato, so the exception (label paperwork) may be too heavy for most of them and demand may be low.



1. Product name (Sonobolt Intros?).
2. Order maximum 30 tracks (AED 150)? (minimum 3 is decided)
4. MP3 bitrate (320 kbps?).
5. Failed track: no charge (recommended) and free re-run on a fault, no re-do for taste?
6. Any intro option at launch, or fixed 8 bars, riser off?
7. Launch order: with Mix, or after Mix is live?
