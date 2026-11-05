# Red-team review of the legal documents (internal, do not publish)

4 November 2026. Reviewed: `TERMS.md`, `PRIVACY.md`, `COPYRIGHT.md`, `CHECKLIST.md`, with `LEGAL-BRIEF.md` and ledger DJAI-064, 096 to 106. Code: `src/djai/lean/web/` at fb00381, plus `claude/attestation-20261104` at 23bc5dc (PR #149, not merged).

**Note added 5 November 2026.** This is a dated record. The 48-hour and US$ figures below are historic: see `CHECKLIST.md` section 3. Deleting songs and stems at render makes C15 somewhat worse, because the sources are gone sooner when a fault is claimed. The EU/UK items now fall under `CHECKLIST.md` section 5, where the owner is choosing which countries to sell in. `TERMS-DRAFT.md` has since been removed from the repo (still in git history).

I am not a lawyer. No lawyer has reviewed this or the documents (DJAI-105). Legal conclusions below are my reading, not advice. This file is not privileged, and a claimant could ask for it.

Severity: **Critical** can end the business or bring personal exposure. **High** is likely to be struck, penalised or used against you. **Medium** is a real weakness. **Low** is tidying. Status: **Fixed** means the wording changed in this pass. **Open** means it needs code, a decision or an outside step.

## 1. Bottom line

- The terms do not make the service safe, and they cannot. Your servers make the copies, for a fee per hour, and no document changes that (L1).
- The most damaging evidence is outside the terms. The order page itself shows "start with Say It Right" and "For stores and venues" (L2).
- The worst clause was 8.4, which named the Full songs preset while disclaiming it. It is now generic.
- Stripe's prohibited list is harsher than the checklist said (S1). It may refuse the core model outright.
- A privacy statement was false: the job link keeps showing name, email and titles after the audio is deleted (D1).
- The liability cap and severability clause overreached against EU and UK consumers (C1, C3). Both are fixed.

## 2. Seat 1: record label's counsel

| # | Finding | Severity | Status |
|---|---|---|---|
| L1 | **Direct liability.** Terms 2.1 and 6.6 describe you copying, separating, altering and rendering. The fee is per hour of the result, which a plaintiff would call a financial benefit directly attributable to the activity, with control (17 USC 512(c)(1)(B)). *Cox* helps only on contributory liability: the Court took no vicarious or direct question. UAE Art. 39(1)(b) reaches "sale, lease or offer for trading in any form", with the penalty multiplied per work. Accurate terms must describe this, so wording cannot cure it | Critical | Open. Only licences or rights-holding customers remove it |
| L2 | **Purpose evidence in the product.** `index.html` preset: "For stores and venues". `index.html` request placeholder: "start with Say It Right", a commercial release title, which undercuts Terms 3.1 ("we do not recommend"). `pricing.py`: "background music for stores". `app.py` `RIGHTS_STATEMENT`: "public playback in a store". `jobs.py`: "a 4 h store set", and a `display_title` docstring and regex that clean "(Official Video)" from file names. *Cox* inducement needs "specific acts" of encouragement, and these are what a plaintiff would plead. The checklist's marketing rule covered adverts and missed the order page | Critical | Open. `CHECKLIST.md` section 6 rows 2, 13, 20 |
| L3 | **Clause 8.4 hurt most.** It said that choosing "the Full songs preset, or any description of a preset" is no statement of lawfulness. That concedes the preset is understood as a business-use product | High | Fixed: now generic |
| L4 | **Clause 6.3 and 8.2 to 8.3.** They list buyers, streaming subscribers, DJ-pool members and licensed venues as people who may lack rights. A plaintiff reads this as knowing who your customers are. It is also your best anti-inducement evidence. Judgement call | Medium | Open, left as drafted |
| L5 | **"Fingerprint".** The word appeared in Terms 6.4 and Privacy 2, and it reads like content identification, while the checklist assumes "no fingerprinting". The code holds a SHA-256 of the file (`files_sha256`) | High | Fixed: "SHA-256 hash", with its limits stated |
| L6 | **Records as knowledge.** Song titles for 6 years, the exact-file hash, LRCLIB lookups by title and artist, and a person listening to held mixes. *MP3tunes* accepted catalogue-level knowledge as red-flag knowledge. *Capitol v. Vimeo* (2d Cir. 2025) helps on staff merely viewing content. DJAI-106 is your decision to keep the evidence record | High | Open. Decision row added for the order record |
| L7 | **Volition.** "Our software decides the order of the songs and where to cut" was a free admission on who makes the copies | Medium | Fixed: "automatically, within your instructions". The fact itself stands |
| L8 | **6.2(a).** "Every right needed for us" reads as you admitting you need the rights | Low | Fixed: "on your instructions, by us and our service providers". 6.6 still licenses you, as it must |
| L9 | **No lawful-use statement.** *Cox* tailoring turns on substantial non-infringing uses, and the terms named none | Medium | Fixed: 3.5. It is worth little if marketing says otherwise |
| L10 | **Repeat-infringer policy may never fire.** Nobody outside can see a private mix, so notices will be rare, and there is no code for strikes. 512(i) requires reasonable implementation. Three strikes in 12 months allows a slow repeat user to stay. Judgement call on the numbers | Medium | Open. Checklist row 6 |
| L11 | **Deleting after notice.** Copyright 5 said "delete it or disable access", and audio auto-deletes on a timer. Deleting after a notice can look like destroying evidence (my reading; US spoliation rules not opened) | Medium | Wording fixed. Hold mechanism open, row 19 |
| L12 | **Internal documents are discoverable.** The brief's opening, the checklist's risk list and "for stores such as Zara" in the ledger read as knowing choices, which feeds willfulness and up to US$150,000 per work. The tracked `playlist24` workflows, and the local untracked folder `development/aaliyah-reference-comparison` in the main checkout, suggest development on commercial music | High | Open. Warning added to the checklist. Do not delete anything once a claim is in view |

## 3. Seat 2: consumer regulator or consumer lawyer

| # | Region | Finding | Severity | Status |
|---|---|---|---|---|
| C1 | EU, UK, UAE | **Cap and exclusions.** 17.3 capped liability at US$100 or 12 months' fees against consumers, softened only by "where your law allows". UK CRA s.47 has no price floor for digital content, and the checklist relied on s.57(3), which covers services only. Dir. 93/13 Annex 1(b). UAE: unreasonable exclusions are void | High | Fixed: foreseeable-loss clause, 17.4 |
| C2 | EU, UK, UAE | **Consumer indemnity.** 16.3 ("we do not have to bring a claim") applied to consumers. CMA37 warns against indemnities for costs arising without consumer fault, and calls the word jargon | High | Fixed: 16.3 now business-only, fault wording tightened, heading plain |
| C3 | EU, UK | **Severability.** "Reduced only as far as needed" invites a court to rewrite. *Banco Español* (C-618/10): a court can set an unfair term aside, not revise it | High | Fixed for consumers |
| C4 | EU, UK | **Order button** says "Create mix". CRD Art. 8(2): the consumer is not bound unless it says "order with obligation to pay" or similar | High | Open, row 17. Matters when payment goes live |
| C5 | EU, UK | **Withdrawal.** 10.10 gave no start date for the 14 days and no model form (Art. 6(1)(h)). As I recall Art. 10, missing information can extend the period by 12 months (not shown on the page I opened). The Art. 11a function does not exist | High | Text and annex fixed. Function open, row 7 |
| C6 | EU, UK | **Price.** 10.3 allowed tax to be added at checkout. Art. 6(1)(e) requires a tax-inclusive total. Consequence: if you must charge VAT, it comes out of your US$50 | Medium | Fixed. Accountant still needed |
| C7 | EU, UK, UAE | **Changes.** 19.1 used "such as", which is open-ended. CMA37: a valid reason specified in the contract. UAE: unilateral amendment or termination rights are listed as detrimental. 13.2 (closing an account on 30 days' notice) stays exposed in the UAE | Medium | 19 fixed. 13.2 open |
| C8 | UAE | **Arabic and scope.** Most consumer information must be in Arabic, with fines of AED 50,000 to 1m reported by CMS. "Consumer" reportedly includes companies, so 15.3, 16.1 and 17.3 may fail for UAE business customers too. Federal Decree-Law 14 of 2023 on e-commerce was not considered in the original drafting | High | 18.4 now mentions it. Arabic version open, row 18. The e-commerce law is unread |
| C9 | California | **Automatic renewal:** not engaged, since there is no subscription or renewal. **1789.3:** the phone number pointed at another document | Low | Fixed: `[PHONE]` |
| C10 | California | **Class waiver** without arbitration (20.5) is probably void in California (general knowledge, not opened). The savings wording keeps it harmless. Judgement call by the drafter | Low | Open, left |
| C11 | All | **6.2(d)** made customers promise that the whole mix infringes nothing, including your own Added Material | Medium | Fixed there and in 16.1 |
| C12 | All | **Unpaid invoices.** Terms 10.2 sets a price, and 10.4 says payable later if you give notice. A demand for an old unpaid invoice would be weak | Medium | Open, row 10. Decide before launch |
| C13 | EU | **DSA Art. 14** expects the terms to describe moderation, automated tools, human review and complaints | Medium | Fixed: 12.4. Art. 13 representative open |
| C14 | EU, UK | 10.7 re-run: remedies must be free and without significant inconvenience. 21.7 entire-agreement could erase pre-contract statements. 19.3 had no reason | Low | Fixed |
| C15 | EU | Legal guarantee: you carry the burden of proof while the mix is gone after 48 hours, so a fault claim is hard for you to rebut | Low | Open |
| Pass | All | No forced arbitration, home-court option, plain statement that home mandatory law survives (*VKI v Amazon*), refund on non-delivery. These hold up | | |

## 4. Seat 3: data protection authority

| # | Finding | Severity | Status |
|---|---|---|---|
| D1 | **False statement.** Terms 3.3 and Privacy 7 said the link exposes data "until the audio is deleted". `app.py` serves `job_status`, `job_invoice` and `invoice.html` with no time limit, and `jobs.get` keeps `order.customer`, songs and the typed request. Anyone with a leaked link can read them for up to 6 years. An Art. 32 problem as well as a transparency one | High | Wording fixed. Code open, row 16 |
| D2 | **Wrong legal basis.** "Legal obligation" for tax and complaints. GDPR Art. 6(3) requires EU or Member State law, so UAE tax law does not qualify | High | Fixed: legitimate interests, unless EU or UK law applies |
| D3 | **6-year evidence and order records.** The purpose is stated, but no balancing test is written and tempo, key, energy and reports look excessive (Art. 5(1)(c), (e)). No Art. 30 record | High | Open. Write the assessment and record. Decision row added |
| D4 | **Transfers overstated.** Privacy 6 implied safeguards for every provider. LRCLIB has no known operator, so none is possible, and a private recording's tags can hold personal data | High | Wording fixed. Risk open: consider skipping the lookup for EU and UK users |
| D5 | **Recipients hidden.** Host and email provider "on request". Art. 13(1)(e) allows categories, but Art. 13(1)(f) requires transfers to be stated | Medium | Fixed: placeholders |
| D6 | **UAE regulator.** "UAE Data Office" may be stale: Morgan Lewis says it never became fully operational and is being folded into a new federal authority | Medium | Fixed |
| D7 | **UK complaints.** DPA 2018 s.164A applies from 19 June 2026: controllers must make complaints easy and acknowledge within 30 days. The policy was silent | Medium | Text fixed. Process open, row 22 |
| D8 | **Retention table against code.** Audio row true. Strays true. Evidence, order record, invoice, takedown: no timer exists, and a comment says "kept for good". Nothing can reach 6 years before 2032, but a promise with no mechanism is weak. Queued or hung jobs have no timer. Logs and backups are host settings | Medium | Open, rows 9, 21; step 10 |
| D9 | **Salt beside the data.** `ip_salt.key` sits in the data folder by default, so a breach exposes hash and key together, and IPv4 can then be brute-forced | Medium | Open. Step 10 now says to set `DJAI_IP_SALT` |
| D10 | **No encryption at rest** is honestly disclosed, but it is an Art. 32 weakness | Medium | Open. Step 10 |
| D11 | **Representative.** Privacy 1 implies a name will appear. If you target the EU without one, that is a known breach | Medium | Open, step 6 |
| D12 | **Children.** Self-declared 18+ is proportionate for GDPR. UAE Child Digital Safety Law applicability is unsettled and compliance is expected by 1 January 2027 | Low | Open, step 14 |
| D13 | "Staff bound to confidentiality" must be true of anyone who reviews mixes. "Strictly necessary" is not a GDPR basis. The job reference also sits in the page address | Low | Basis and address fixed. Staff point open |
| Pass | Art. 13 structure, retention stated per category, erasure limit stated up front, voice handling, automated-decision statement, no cookie banner needed | | |

## 5. Seat 4: Apple, Google and Stripe

| # | Finding | Severity | Status |
|---|---|---|---|
| S1 | **Stripe prohibited list** (UAE edition, updated 22 Sep 2026): "Sales or distribution of music, movies, software, or any other licensed materials without appropriate authorization", and products or services that "facilitate infringement". The checklist called this a restricted list and framed it as complaint risk. If you describe the service honestly and customers upload commercial songs, rejection is a real outcome. The FAQ says content creation platforms may need preapproval and that accounts may be restricted or shut down | Critical | Checklist fixed. Risk open |
| S2 | **Stripe website.** Needs refund policy and customer service contact. Terms cover refunds, but there is no public footer or link today | Medium | Open, row 11 |
| S3 | **Apple 1.2.** Names apps that "upload" and "AI content creation apps", and requires filtering, reporting, blocking and published contact. A filter on music uploads leads back to fingerprinting, which the owner has declined | High | Open |
| S4 | **Apple 5.2.1 and 5.2.3.** "Authorization must be provided upon request." A reviewer who sees commercial songs can ask for proof you cannot give. Metadata must suit 4+ (2.3.8) | High | Open. Own tracks in all demos |
| S5 | **Apple 3.1.1.** Outside the US, app text may not point to non-IAP purchasing. Terms 10.4 mentions Stripe on the web, so a store build needs a separate addendum | Medium | Open, step 18 |
| S6 | **Apple 5.1.1(v)** in-app deletion; **4.8** private login option; **18+** is the current tier, and the brief's "17+" is out of date | Medium | Checklist fixed. Build open |
| S7 | **Google Play IP policy.** "Modifying copyrighted content may still lead to a violation", and "developers may be required to provide evidence". UGC policy: terms accepted before upload, moderation, in-app reporting. Whether private uploads count is unclear. AI-generated content policy requires in-app reporting if it applies | High | Open, step 18 |
| Pass | Web launch needs none of the store rules. No subscription, so negative-option entries are not engaged | | |

## 6. Citations

**URL check.** All 126 links in the brief and checklist were requested by script. 114 returned 200, which shows the page loads, not that it says what is claimed. 9 were blocked by bot walls: AppleInsider, Bird & Bird, ICO, Music Business Worldwide (3), uaelegislation.gov.ae, Fenwick, BusinessWire. The 3 "404s" were not dead: the FTC page loaded on retry, and the 2 Wikipedia links failed because my script cut the final full stop in "Inc.". I found no confirmed dead link.

**Opened and matching.** 17 USC 507(b), 512 (notice and counter-notice elements in the Copyright Policy match); Copyright Office FAQ and 37 CFR 201.38 (US$6, 3 years, street address, phone); *Cox v. Sony* (25 March 2026); *Warner Chappell v. Nealy* (discovery rule assumed, not decided); Limitation Act s.2; CRA ss.47, 57, 74; CCR regs 36, 37; SI 1999/2167 (GBP 5,000); Dir. 93/13 Annex; CRD Arts 6, 8(2) (via legislation.gov.uk, which may lag later amendments); GDPR Arts 6, 13; DIFC Practice Direction 1 of 2015 (clause in Terms 20.3 matches); California Civil Code 1789.3 (via public.law); DCA address and phone; CPPA threshold US$26,625,000; UAE copyright translation Art. 39; Stripe list and UAE requirements; Apple guidelines text; Google IP, UGC and AI pages; AAA (US$225); Moises; LALAL.AI; Meydan (AED 1,000); JAFZA (AED 500 plus licence fee); Prighter (EUR 35 to 396); Apple US$99; UAE FTA thresholds; UK VAT guidance; EU OSS.

**Corrected in this pass.**

| Document said | Source says |
|---|---|
| Cap is above the UK price floor (s.57(3)) | That floor is for services. s.47 has none for digital content |
| Stripe "restricted list" | The relevant entries are in the prohibited section, including one naming music |
| UI says "background music for stores" | That is `pricing.py`. The order page says "For stores and venues" |
| Complain to the UAE Data Office | Reported as never fully operational and being absorbed (Morgan Lewis, June 2026) |
| A policy not carried out "does not count" (*MP3tunes*) | The court held that a jury could find implementation unreasonable |
| Apple 17+ | Apple's tiers are now 4+, 9+, 13+, 16+, 18+ (`LEGAL-BRIEF.md` section 3 still says 17+, outside this edit pass) |
| Art. 39 summary | Also reaches sale and offer, with the penalty multiplied per work |
| Federal Law 15 of 2020 | Amended by Federal Decree-Law 5 of 2023 (secondary source) |

**Could not verify from a primary source.**

- EUR-Lex returned nothing: CRD Art. 11a text (secondary sources agree on 19 June 2026 and the label), C-191/15 and C-618/10 (commentary only), DSA articles (unofficial site), CRD Arts 8(7) and 10 (from memory), AI Act Omnibus (secondary sources agree on 2 December 2026; Official Journal text not seen).
- uaelegislation.gov.ae blocked: UAE copyright Arabic text, PDPL rights, consumer law text, civil code articles. All UAE statements rest on translations and law-firm notes. CMS's Arabic and "void clause" points are one firm's summary.
- Sources conflict on whether PDPL implementing regulations exist.
- Music Nation's licence: one August 2026 law-firm note, and BusinessWire refused me.
- *McGill* (blocked), *Berman* (secondary only), EDPB Guidelines 05/2021 on direct collection (search results did not cover that point).
- CMA reportedly issued revised unfair-terms guidance in July 2026, and I could not open it. My CMA37 readings are from the 2015 text.
- Apple's "last updated 16 October 2026" did not show in what I read. Apple's minimum end-user terms were not found. Google Play fee table was not re-read.
- LRCLIB: its docs page shows no operator, but I did not search elsewhere, so "does not publish" is limited to that.
- Kuwait age 21, IT Governance GBP 750, and US spoliation rules were not opened.

## 7. Product statements against code

**False or unbuilt on `main` today.** All are recorded in `CHECKLIST.md` section 6.

| Statement | Reality |
|---|---|
| Two ticks and an evidence record (Terms 6.1, 6.4; Privacy 2, 4) | PR #149 only. `main` has one rights tick and no `attestation.json` |
| Tick matches Terms 6.2 and 6.3 | `RIGHTS_STATEMENT` is the old store wording, even on PR #149 |
| Acceptance box for Terms (Terms 1.2) | No box and no link to any legal document in the UI |
| Accounts, sign-in, deletion in settings, session cookie (Terms 5; Privacy 2, 5, 11) | No accounts exist |
| Withdraw function, durable-medium confirmation (Terms 10.10) | Neither exists. No email code |
| Takedown action, strikes, notices to users, blocking (Copyright 5, 8; Terms 12, 13) | Nothing built. There is not even an admin action to stop a job |
| Licence details in footer and on invoices (Terms 1.1) | None. Invoice seller is "DJAI Mix" |
| Arabic version available (Terms 18.4, 21.6) | None |
| 6-year and 7-year deletion (Privacy 4) | No timer |
| HTTPS, no backups, 30-day logs (Privacy 7, 4; Terms 9.4) | Host settings, unproven from code |

**False and now reworded to be true today:** the link's exposure period; order lengths from 1 minute (the page starts at 15 minutes); LRCLIB lyrics used "only during processing" (they stay until job deletion); "crowd-sourced" LRCLIB (unsupported by its docs page); the notice form in the App; hash called a fingerprint.

**Checked and true:** price, per-minute rounding, quote cap, US$143.33 example; void on failure or decline; 48 hours, 10-minute task, retries; held-mix expiry; per-job folders; what stays after deletion; first words removed from `mix_report.json`; LRCLIB sends title, artist and duration and nothing without a title tag; models run locally; MVSEP off by default; no cookies, analytics or external scripts; IP hash not served; CC0 sound sources in `sounds.py`. I grepped the kept reports for lyric fields but did not run a full job and inspect the output, so "designed not to contain lyrics" remains as worded.

**Ledger gap.** DJAI-103 to 106 are not in `docs/USER-REQUIREMENTS-LEDGER.md` on this branch or on `origin/main`. They exist only on `claude/integration-20261104` (for example f2c2b9b). The documents cite them.

## 8. Left as the drafter chose (judgement, not error)

- 6.3 and 8.2's list of who lacks rights (L4).
- Self-declared age, no ID check.
- 6-year periods. I would shorten the order record, which is flagged as a decision.
- Consumer compensation clause 16.2 kept in fault-based form. It may still be struck in the EU and UK, and it is rarely worth enforcing.
- Class waiver without arbitration (20.5), DIFC as venue, three strikes in 12 months, no MVSEP.
- `TERMS-DRAFT.md` stays in the repository as superseded. It is not used, and I was not asked to touch it.

## 9. Method

Used the `anthropic-skills:deep-research` method: separate angles and primary sources first. I read the sources myself rather than through sub-agents, so that each could be checked against the text. Fetches come through a summarising tool, so check an exact quote before relying on it.
