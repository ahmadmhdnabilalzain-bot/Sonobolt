# Legal launch checklist (internal, do not publish)

Prepared 4 November 2026 for the owner. Ledger: DJAI-064, 067, 093 to 106. I am not a lawyer, and this is not legal advice. No lawyer has reviewed these documents (DJAI-105). Every risk below stays with you. `RED-TEAM.md` has the hostile review of these documents and what it changed.

**This file, `LEGAL-BRIEF.md`, `RED-TEAM.md` and the ledger are not privileged, because no lawyer is involved.** A claimant can ask for them in a lawsuit. Write every future note as if a claimant will read it. Once a claim or notice is in view, do not delete or alter anything about it.

`TERMS.md`, `PRIVACY.md` and `COPYRIGHT.md` are the customer documents. `TERMS-DRAFT.md` is superseded and should not be published.

## 1. Placeholders

Fill these before publishing. Search each file for `[`.

| Placeholder | Means | Where |
|---|---|---|
| `[APP NAME]` | The product name, once chosen | All three |
| `[COMPANY]` | Legal name exactly as on the trade licence | All three |
| `[ADDRESS]` | Registered street address (the Copyright Office needs a street address, not a P.O. box) | All three |
| `[EMAIL]` | One monitored mailbox for support, privacy and copyright | All three |
| `[AGENT DETAILS]` | Agent's telephone number and any name. You asked for an agent placeholder in the Copyright Policy, and the US statute requires a phone number there | `COPYRIGHT.md` only |
| `[PHONE]` | The company's telephone number. California Civil Code 1789.3 requires it, and EU rules require it if you have one | `TERMS.md` 1.1, 18.5 |
| `[HOSTING PROVIDER]`, `[SERVER COUNTRY]` | Host and server location | `PRIVACY.md` section 3 |
| `[EMAIL PROVIDER]`, `[EMAIL PROVIDER COUNTRY]` | Email sender and its location | `PRIVACY.md` section 3 |

Two items are not brackets, but check them when you publish:

- If you appoint EU or UK representatives, add their names and addresses at the end of `PRIVACY.md` section 1.
- Add licence number and registration details to the App's footer and invoices, because `TERMS.md` 1.1 says they are there.

## 2. Decisions that are yours

| Decision | My recommendation | If you choose otherwise |
|---|---|---|
| **Which company carries this app.** Adding the activity to your existing licence puts the other app's company, and everything it owns, within reach of claims from this one. A separate company for this app is the option that contains this. It costs another licence and more admin, and it gives no protection from personal criminal exposure or your own acts | Use a separate entity if the other app has value worth protecting. Check first what your current licence is. A sole establishment or freelancer permit may give no liability shield at all (my reading, confirm with the licence issuer) | Adding the activity is cheaper and faster. You accept the cross-exposure |
| **Media liability insurance** | Ask for a quote, for both the current and any new entity. Disclose the product honestly, because policies often exclude known risks and non-disclosure can void cover | Without it, a claim is funded from your own pocket |
| **Retention rule** (DJAI-104) | Delete songs and stems on render, keeping only the mix. It reduces what exists, not what was already copied | See section 3 |
| **Evidence record period: 6 years** | Keep it. Reasons in section 8 | A longer period gives more protection and is harder to justify under GDPR Art. 5(1)(e). Change `PRIVACY.md` section 4 and the timer in section 6 together |
| **Marketing to stores** | Your call. `TERMS.md` clause 8 says venues need their own licences either way. Promoting the app as a way to use chart songs in shops is what inducement looks like after *Cox v. Sony*. `pricing.py` says "background music for stores", and the order page says "For stores and venues" | The terms cannot cure what marketing says. A rights holder would quote your marketing, not clause 8 |
| **EU and UK at launch** | See step 6. Either do the representatives and consumer build first, or do not target those regions at launch | Taking EU/UK users without them is a known breach you accept |
| **Launching with third-party commercial recordings at all** | Launch to rights-holding customers first (LEGAL-BRIEF 1.6). You have decided: responsibility stays on uploaders, and no lawyer | Section 9, risk 1 |
| **What the order record keeps for 6 years** | Keep titles and file names only as long as you can justify. Tempo, key, energy and mix reports do little for a legal claim, so drop them from the record after a year or two. This helps under GDPR Art. 5(1)(c), and it leaves less for a claimant to read | Keep it all. `PRIVACY.md` section 4 stays as written, and a regulator can challenge it |

## 3. The retention clause: one line

The audio period appears in two places in `TERMS.md`: clause 9.1, between the `RETENTION RULE` comments, and the "In brief" list, because the owner wants the 24 hours said up front before payment. Every other mention in all three documents points to "the Audio deletion rule" and contains no number.

Today's line matches the code:

> 9.1 **Audio deletion rule:** we keep your uploads, stems, working files and finished mix until 24 hours after your job finishes, and then we delete them.

If you choose deletion on render, replace it with:

> 9.1 **Audio deletion rule:** we delete your uploads, stems and working files as soon as your mix has rendered, and we keep the finished mix until 24 hours after your job finishes, and then we delete it.

Code that must change at the same time: delete `uploads/`, `songs/` and `work/` right after the render and the quality check in `jobs.py`, in `_run`. Note the trade-off: a re-run after a failure, and any human review beyond the mix itself, then need a fresh upload. Keep `DJAI_RETENTION_HOURS` equal to the number in the line. Bump `TERMS_VERSION` in `app.py`, and change the sentences in `invoices.py` and `GONE_HTML` in `app.py` that say what is deleted.

## 4. What you must do personally

### Before launch

| # | Step | Where | Fee, as verified 4 Nov 2026 |
|---|---|---|---|
| 1 | Decide the entity (section 2). Ask the issuer of your licence to add the activity, or set up the new company. Ask in writing which activity covers an online software service that processes customers' files, and say what it does. Your issuer's portal and activity list decide; I do not know which authority issued your licence | Your licence authority's portal. Examples: [Meydan Free Zone guide](https://www.meydanfz.ae/blog/how-to-add-activities-in-trade-license), [JAFZA guide](https://www.jafza.ae/resource-centre/guides/license-activity-amendments/) | Set by your authority. Meydan publishes AED 1,000 per activity beyond its included three groups. Dubai mainland amendments are reported by private guides at about AED 1,000 to 4,000; I found no official DET schedule |
| 2 | Ask the UAE Media Council whether this service needs a media licence. Federal Decree-Law 55 of 2023 covers audio and digital content activity, and I could not determine whether a private processing tool is caught | uaemc.gov.ae (not opened by my tools) | Not known |
| 3 | Designate the DMCA agent. Create an account, file the designation, and list every alternate name the public might search: the app name, the domain and any trade name. Each legal entity needs its own designation. Diary the renewal for 3 years, because an expired designation loses the protection | [Directory and login](https://dmca.copyright.gov/osp/), [FAQ](https://www.copyright.gov/dmca-directory/faq.html), [Help](https://help.copyright.gov/Contact/s/dmca-form) | **US$6** per designation, amendment or resubmission |
| 4 | Open `[EMAIL]`, read it daily, and keep a dated log of notices and strikes. The statute requires a policy that is reasonably implemented, and in *EMI v. MP3tunes* a jury could find that failing to connect takedown notices to repeat users fell short | Your mail provider | Yours |
| 5 | Open Stripe and tell it plainly what the service does. Its UAE list (updated 22 Sep 2026) **prohibits** "sales or distribution of music" and other licensed materials "without appropriate authorization", and services that facilitate infringement. It restricts cyberlockers and file-sharing. Stripe's FAQ says content creation platforms may need preapproval. This is a real rejection risk for your core model, not just a complaint risk. The website must show a refund policy and customer service contact. The public page does not say the licensed activity must match | [Requirements](https://support.stripe.com/questions/uae-account-activation-requirements), [Prohibited and restricted list](https://stripe.com/legal/restricted-businesses), [List FAQ](https://support.stripe.com/questions/prohibited-and-restricted-businesses-list-faqs) | No sign-up fee checked; processing fees not checked |
| 6 | EU and UK, **only if you target those regions** (for example EU currency, language or advertising). Appoint a GDPR Art. 27 representative, a UK GDPR Art. 27 representative, and a DSA Art. 13 legal representative, and notify the DSA coordinator of that member state. A continuing service is unlikely to be "occasional", so assume the exemption does not apply (my reading). A DSA representative can itself be held liable, so expect some providers to decline | [Prighter pricing](https://prighter.com/product/gdprrep) | GDPR rep: Prighter publishes plans from about EUR 35 to 396 a month billed yearly, with the same prices for the UK and 10% off add-ons. Check which plan fits. IT Governance lists GBP 750 ex VAT. DSA rep price not found |
| 7 | Tax. UAE: mandatory VAT registration at AED 375,000 of taxable supplies, voluntary at AED 187,500. UK: a non-UK seller of digital services to consumers must register for UK VAT, and the page mentions no threshold. EU: non-Union One Stop Shop in one chosen member state. DJAI-067's "no VAT line" may not survive these. Take this to an accountant, even with no lawyer | [UAE FTA](https://tax.gov.ae/en/taxes/Vat/Vat.Topics/registration.for.vat.aspx), [UK](https://www.gov.uk/guidance/the-vat-rules-if-you-supply-digital-services-to-private-consumers), [EU OSS](https://vat-one-stop-shop.ec.europa.eu/one-stop-shop/register-oss_en) | No registration fee mentioned on any of the three pages |
| 8 | Have the Arabic version of the Terms and invoice made before accepting UAE consumers. The UAE consumer rules, as reported by CMS, require most consumer information, including contract terms and invoices, in Arabic. `TERMS.md` 18.4 says this version exists | Yours; I can draft it, but a sworn or qualified translator is safer | Not priced |
| 9 | Sign the hosting provider's data processing agreement, including standard contractual clauses if EU/UK data is involved. Choose the server country knowing it is a disclosure | Host's dashboard | Host's terms |
| 10 | Host settings that the documents depend on: HTTPS on, **no disk snapshots or backups of the audio volume**, server logs kept no more than 30 days, MVSEP left off (`MVSEP_ENABLED` unset). Set `DJAI_IP_SALT` so the key is not stored beside the hashes in the data folder, and turn on disk encryption if the host offers it | Host's dashboard | None |
| 11 | Sign-in. Apple needs Developer Program membership. Google needs a project and consent screen | [Apple](https://developer.apple.com/programs/whats-included/); Google Cloud Console | Apple **US$99 a year**. Google not checked |
| 12 | Read all three documents, fill the placeholders, approve, and publish them together with the code in section 6. Keep a dated copy of each published version | | |
| 13 | Use your own or licensed tracks in every demo, screenshot and advert. Never show a chart song | | Free |

### Later

| # | Step | When |
|---|---|---|
| 14 | Re-read the UAE Child Digital Safety Law position: compliance is reported as due by 1 January 2027, and Cabinet detail is pending | Before 1 Jan 2027 |
| 15 | PDPL: no registration step found. Morgan Lewis (June 2026) says the implementing regulations are unissued, no private-sector regulator is clearly designated, and the Data Office is being folded into a Federal Authority for AI and Data announced 14 June 2026. Other, weaker sources say the regulations are out, so check. `PRIVACY.md` section 8 names the regulator loosely for this reason. DIFC or ADGM data registration applies only if your company sits there | When issued |
| 16 | California Civil Code 1789.3 asks for the disclosures at contract and annually by 30 June. Send them by email to California customers if you have any | Each June |
| 17 | EU AI Act Art. 50: machine-readable marking of AI-generated or substantially altered audio. The Omnibus reportedly set 2 December 2026 for systems already on the market and no grace for later systems. Your bridges are rule-based and shouts are recordings, so whether this applies at all is unsettled. Stem separation might count. Cheap precaution: add a metadata tag to the mix | Before EU launch |
| 18 | App stores: Apple's end-user terms (not verified), in-app account deletion (5.1.1(v)), 4.8 login, IAP and no purchase links outside permitted storefronts (3.1.1, which reaches `TERMS.md` 10.4 if shown in the app), 1.2 filtering and reporting for upload and AI content apps, 5.2.1 and 5.2.3. Rate it 18+, because Apple's 17+ tier is gone (the brief is out of date), and keep metadata suitable for 4+ (2.3.8). Google Play: terms accepted before upload, in-app reporting, and "developers may be required to provide evidence" of rights, which you cannot give for user uploads. Google's AI-generated content policy also requires in-app reporting if it applies. See `RED-TEAM.md` seat 4. Separate terms addendum needed | Before store launch |
| 18a | UAE venues: an August 2026 law-firm note says annual EMRA and Music Nation fees start 1 December 2026, across shops, gyms, hotels and cafes, with no published tariff. This is the venue's duty under `TERMS.md` 8.2, but it raises the odds that a venue is asked where its music came from | 1 Dec 2026 |
| 19 | Separate licences for genre remixes and clean versions (DJAI-091 and others), and for any store deal | When built |
| 20 | Trademark for the chosen name | After naming |
| 21 | Yearly: re-verify the DMCA date, the sources in section 10, and that each document still matches the code | Yearly |

## 5. Option not taken: US arbitration

Moises uses AAA arbitration with a class waiver and a 30-day opt-out. I left it out for reasons in section 8. If you want it later, it needs: a US-only clause; a 30-day opt-out; a small-claims carve-out; hearings near the consumer; a carve-out for public injunctive relief (*McGill*); and submission to the AAA Consumer Clause Registry. The AAA says the consumer pays at most US$225, and the business pays the rest and all arbitrator pay.

## 6. Code changes needed to make the documents true (engineering)

**Blocks publication.** Each row is something a document says that the code on `main` (fb00381) does not yet do. Nothing in `src/` was touched by me.

| # | Change | Document clause | Status |
|---|---|---|---|
| 1 | Two ticks per job and the evidence record | Terms 6.1, 6.4; Privacy 2, 4 | Done on `claude/attestation-20261104` (23bc5dc), not yet merged. Written against its `attestation.json` and `TERMS_VERSION = "2026-11-04"` |
| 2 | Rewrite `RIGHTS_STATEMENT`. Today it says "(for example, public playback in a store)", which puts you on notice of that use and suggests a lawful route. Suggested: "For every file in this job, I own or hold licences for all rights needed for it to be copied, separated, altered and combined on my instructions by [COMPANY], and for my planned use of the mix, in both the recording and the composition. Buying or downloading a song does not by itself give me these rights." Bump `TERMS_VERSION` | Terms 6.2, 6.3 | Not done |
| 3 | Terms and Privacy acceptance: an unticked box beside clear links, with the version stored. *Berman* requires conspicuous notice and clear assent | Terms 1.2 | Not done |
| 4 | Accounts with Apple, Google and email. Tie jobs to accounts. Then consider requiring sign-in for `GET /api/jobs/{id}`, which today returns name, email and tracklist to anyone with the link | Terms 3.3, 5; Privacy 2, 7 | Not done. Privacy 7 discloses the link behaviour honestly |
| 5 | Account deletion in settings: delete account within 30 days; keep evidence, order, invoice records | Terms 5.2; Privacy 5 | Not done |
| 6 | Takedown intake: a form with the DMCA and DSA Art. 16 fields, automatic receipt, a case log, an admin action that stops a job, deletes its audio and disables its link, notice to the user with reasons (DSA Art. 17), a counter-notice flow, strike counting, and blocking of terminated users | Copyright 3 to 8; Terms 12, 13 | Not done. Until built, you run it manually from the mailbox and must have the admin action at minimum |
| 7 | EU/UK consumers: a checkbox requesting immediate start and acknowledging the loss of withdrawal once delivered; a "withdraw from contract here" function with "confirm withdrawal" and a durable-medium receipt (CRD Art. 11a, from 19 June 2026); cancel the job and void the invoice | Terms 10.10 | Partly done: the function, its two steps, the stop and the void (`POST /api/jobs/{id}/withdraw`, button on the page). Not done: the immediate-start checkbox, and the receipt on a durable medium (needs email; row 8). Needed only if you sell to EU/UK consumers |
| 8 | Sending email: order confirmation with the Terms on a durable medium before the job starts (CRD Art. 8(7), UK CCR reg. 16), withdrawal receipt, notices | Terms 10.10, 12; Privacy 3 | No email code exists |
| 9 | Retention timers: delete job folders, including `attestation.json`, at 6 years; invoices at 7 years after year end; a strike log at 6 years. Today `retention.py` keeps these with no timer and a comment says "kept for good". Nothing can reach that age before November 2032, so no statement is false on launch day, but the promise needs a job behind it | Privacy 4 | Done: `retention.purge_old_records` |
| 10 | Stripe: charge the final delivered amount (authorise the quote, capture at delivery is the clean shape), voids on failure, refund path. Change the "unpaid (payment integration pending)" wording when live | Terms 10.2 to 10.6 | Not done. Decide whether invoices issued before checkout is live are ever collected; Terms 10.4 promises notice first |
| 11 | Invoices: `SELLER = "DJAI Mix"` must become `[COMPANY]` with address and licence details. Footer links to all documents. Arabic invoice for UAE consumers | Terms 1.1, 18.4 | Not done |
| 12 | Replace the LRCLIB User-Agent, which names the private GitHub repo, with the app name and a contact | Tidy | Repo name removed. Add the app name and a contact once chosen |
| 13 | Preset descriptions: "background music for stores" in `pricing.py` and "For stores and venues" in `static/index.html`. See row 20. Your marketing decision | Section 2 | Yours |
| 14 | If MVSEP is ever turned on: it is a server-wide switch today, so it needs a per-job opt-in showing provider, country (Uzbekistan) and retention (up to about 4 days), and no EU/UK data (no Art. 28 agreement). Otherwise Terms 9.5 and Privacy 3 are false | Terms 9.5 | Off by default in code |
| 15 | MC shouts: keep `SOURCE.json` licence evidence for `$DJAI_MC_SHOUTS`, and do not add a voice imitating a real person | Terms 2.3, 7.5 | Bridge branch not merged; Terms worded as "may contain" |
| 16 | **Job link after deletion.** `GET /api/jobs/{id}`, `/invoice` and `/invoice.html` stay open with no timer after the audio goes, and return name, email, song titles, file names and the typed request. Terms 3.3 and Privacy 7 now say so. Fix: after deletion, return only a status, and put the invoice behind sign-in or a separately sent link | Terms 3.3; Privacy 7 | Not done. The old wording ("until the audio is deleted") was false |
| 17 | Order button: "Create mix" must read "Order with obligation to pay" or an equally clear phrase once payment is live. Under CRD Art. 8(2) a consumer is otherwise not bound by the order | Terms 10 | Not done |
| 18 | Arabic Terms, and the footer showing licence details and links, must exist before you publish wording that says they do | Terms 1.1, 18.4, 21.6 | Not done |
| 19 | Legal hold: a per-job flag that stops audio deletion and the 6-year timer when a notice or claim arrives. `retention.py` has no such flag | Terms 9.7; Copyright 5; Privacy 4 | Done: `job["legal_hold"]`, `POST /api/admin/jobs/{id}/hold` |
| 20 | Remove from the product: the order page's example "start with Say It Right" (a commercial release title, which contradicts Terms 3.1), the two store descriptions, "a 4 h store set" in `jobs.py`, and the "(Official Video)" example in the `display_title` docstring. Git history keeps the old text, so this changes the future, not the record | Terms 3.1, 3.5 | Not done. Your call on the store wording; the song title should simply go |
| 21 | A queued or hung job has no deletion timer, because only finished jobs expire. Add a maximum age | Terms 9.4; Privacy 4 | Done: `DJAI_MAX_JOB_AGE_HOURS` (96, so an 8-hour job has room to finish), then it fails and the normal clock runs |
| 22 | Have a way to log and answer UK complaints: acknowledge within 30 days (DPA 2018 s.164A, in force 19 June 2026). The section asks controllers to make complaining easy, for example with an electronic form | Privacy 8 | Not done. Mailbox and dated log for now |

## 7. What was checked against the code

Read on `origin/main` fb00381, after PR #148 merged, plus `claude/attestation-20261104` and `claude/bridge-20261104`.

| Statement | Code |
|---|---|
| AED 100 per hour, per minute, nearest minute, 1 min to 8 h, one flat total | `pricing.py` `RATE_PER_HOUR`, `billed_minutes`, `seconds_to_minutes`; `jobs.py` `Settings` |
| Quote is the maximum; billed on delivered length; example 172 min = AED 286.67 | `pricing.bill_delivered`; `invoices.finalize` |
| Failed or declined job: invoice void, nothing owed | `jobs.py` `_worker`, `resolve_review`; `invoices.void` |
| Held for review, a person may listen, declined and deleted if undecided | `jobs.py` `_check_quality`, `quality_summary`; `retention.cleanup_expired` |
| Delete 24 h after the link is emailed (held up to 72 h if it cannot be sent, then void); task every 600 s; retries; strays swept by age | `retention.py`, `mail.py`; `Settings.retention_hours`, `mail_hold_hours`, `cleanup_interval_s` |
| What stays: `job.json`, `set_plan.json`, `mix_report.json`, invoice, `attestation.json` | `retention.KEPT_IN_JOB`, `KEPT_IN_OUT`; `invoices.py`; attestation branch |
| Order record contents include typed request and file names | `jobs.py` `submit` (`parse_request` keeps the raw text), `build_tracklist` |
| No lyrics in kept reports | `jobs.py` `park_lyric_text`, `review_from_critique` |
| Per-job storage, nothing shared | `jobs.py` header; `retention._sweep_strays` removes the old `cache/` |
| LRCLIB gets tags' title and artist plus duration; nothing without a title | `lyrics_ref.py` `track_meta`, `search_lrclib` (no album is sent) |
| Beat This!, Whisper, BS-Roformer run locally | `grid.py`, `lyrics.py`, `stems_local.py` |
| ReccoBeats not used by the web path | `setplan.py` provider defaults to none; only the CLI flag enables it |
| MVSEP off unless opted in | `mvsep.api_key` |
| No cookies; one local-storage key; no analytics or external scripts | `static/index.html`, `app.py`: grep found no cookie code, and `djai_job` is the only stored key. **So no `COOKIES.md`**; a short section is in Privacy 11. If you embed Stripe.js or add analytics on your own pages, revisit this |
| Keyed IP hash, not served | `retention.ip_hash`; `jobs.get` strips `ip_hash` |
| Job link gives access, and record and invoice stay open after audio deletion; admin by token | `app.py` `job_status`, `job_mix`, `job_invoice`, `_admin`; `jobs.get` |
| Order page lengths (API accepts 1 min to 6 h; the page offers 15 min or more in 0.25 h steps) | `jobs.py` `Settings`; `static/index.html` |
| Sound library: CC0 and generated; not yet wired into the mix except synthesised hits used by the bridge | `sounds.py`, `docs/SOUND-LIBRARY.md`, bridge branch |

Not provable from code: HTTPS, backups, log retention. Those are host settings (step 10).

## 8. Why these clauses

**Law and venue: DIFC law and DIFC Courts, with consumer carve-outs and no forced arbitration.**

| Option | For | Against | Verdict |
|---|---|---|---|
| DIFC Courts | English language, common-law style. The Courts hear any civil or commercial claim where the parties agree in writing by "specific, clear and express" provisions, and their published clause is used verbatim in Terms 20.3. Small Claims Tribunal up to AED 500,000, which the Courts say is usable in commercial contracts even by entities outside the DIFC and UAE | Parties must opt in clearly, and decisions enforce this strictly. A judgment travels less easily abroad than an award. Whether a consumer's click meets the test against a consumer is untested in what I read, which is one reason consumers get a home-court option | **Chosen** |
| ADGM Courts | English common law applied directly. Founding Law Art. 13(8) and (9), as amended in 2020, allow opt-in with no ADGM connection | I could not read ADGM's guide text. No clear published route for small consumer-size claims in what I read | Fair alternative. Prefer it if your licence is in Abu Dhabi |
| UAE onshore courts | Natural forum for a mainland company, and UAE law applies anyway to UAE consumers | Arabic proceedings, unfamiliar to foreign users | Not chosen; stays available to UAE consumers under 20.4 |
| Arbitration (DIAC, ICC) | New York Convention makes awards portable, useful for a large B2B debt | Costs exceed a US$50 claim. Forced consumer arbitration is on the EU's grey list (Dir. 93/13 Annex 1(q)), and in the UK is automatically unfair for claims up to GBP 5,000 (Arbitration Act 1996 s.91, SI 1999/2167) | Not for consumers. Consider for a large business contract |
| US AAA with class waiver | *Concepcion* protects class waivers in arbitration. It is the market norm at Moises | You pay arbitrators; mass filings are expensive. The dangerous US claimants, labels and publishers, are not parties and are not bound by it | Not at launch (section 5). Instead Terms 20.5 has a class waiver "where the law allows", which is weak without arbitration; 21.1 keeps it from tainting the rest |

**Opt-outs.** None is needed, because no consumer is forced to arbitrate. Consumers can use home courts. The choice of law tells them plainly that home-country mandatory rules still apply, which is what *VKI v Amazon* (C-191/15) requires for a clause not to be unfair.

**Age: 18, or local majority if higher, self-declared per job.** UAE majority became 18 Gregorian on 1 June 2026. Kuwait is reported as 21, hence the higher-of wording. A binding warranty and an indemnity from a minor are close to worthless. No ID checks, since holding ID documents would create more risk than it removes. Self-declaration is weak; Brazil's regulator may not accept it for restricted content (LEGAL-BRIEF section 3).

**Evidence period: 6 years.**

| Place | Period | Source |
|---|---|---|
| US copyright | 3 years from accrual. Under the discovery rule, used by most circuits, a timely claim can reach older infringements (*Warner Chappell v. Nealy*) | 17 USC 507(b) |
| UK tort, including copyright, and contract | 6 years | Limitation Act 1980 ss.2, 5 |
| Germany | 3 years from year-end after knowledge; 10-year long-stop from accrual | BGB 195, 199 |
| UAE | Tort: 3 years from knowledge, 15-year long-stop, as reported from new Art. 258, and one source conflicts. General: 15 years, reported as Art. 429 | Law-firm notes only |

Six years is the longest ordinary fixed period in your main markets. It does not cover every long-stop or discovery-rule claim, and you accept that gap. Ten or fifteen years for a US$50 order would be hard to defend as necessary under GDPR Art. 5(1)(e). The order record uses the same period, so one timer handles both. Invoices use 7 years: UAE firm notes report 5 years for VAT records and 7 years for corporate tax (Art. 56).

**Indemnity and caps.** Full indemnity from business customers. From consumers, only for their fault and only as far as local law allows. Cap: the greater of 12 months' payments or US$100, the shape Moises uses, for business customers and for consumers outside the EU, EEA, UK and UAE. Consumers in those regions get a foreseeable-loss clause instead (17.4). The red-team pass changed this: UK CRA s.57(3) has a price floor only for services, s.47 has none for digital content, and a mix may be either. Annex 1(b) of Dir. 93/13 and UAE rules on clauses that unreasonably limit liability point the same way. Mandatory rights are listed by region because, on my reading of the plain-language requirement, a bare "to the extent permitted by law" tells a consumer too little. The cost of this protection: pursuing a consumer for the indemnity means suing in their home court (Terms 20.4), which will rarely be worth doing.

**Terms changes per job.** UAE rules treat unilateral amendment as detrimental, and EU Annex 1(j) dislikes it. So a new version binds only jobs you place after accepting it, and clause 19.1 lists the reasons in full, because the UK guidance (CMA37) looks for a valid reason specified in the contract. The per-job tick does this at no cost.

**Market comparison.** I read Moises and LALAL.AI for clause structure only, and copied no text. Moises has a rights warranty, a processing licence for output only, opt-in AI training, an indemnity, DMCA with repeat-infringer termination, the US$100 cap, AAA with a 30-day opt-out, and Utah law. LALAL.AI is thinner: a copyright disclaimer rather than a warranty, an indemnity, a voluntary DMCA agent, a 1-year claim limit, and no stated cap, repeat-infringer policy or governing law in the text I read. Ours follows the Moises structure and adds what they lack for this product: per-job attestation, an evidence record, no public performance, and regional carve-outs. I did not use a shortened claim period, since it would be vulnerable for consumers.

## 9. Top residual risks you accept

1. **The terms do not bind labels or publishers.** A rights holder can sue you directly. On my reading no safe harbour covers generated stems and mixes, because your servers make the copies and your engine chooses the cuts. US statutory damages run to US$150,000 per work if willful. No case on this exact service was found; absence of a case is not safety.
2. **UAE criminal exposure, personally.** Copyright law Art. 39 carries imprisonment and fines, reaches "sale, lease or offer for trading in any form", and multiplies the penalty by the number of works infringed, and I found no safe harbour in the unofficial translation. A company does not shield your own acts (my reading).
3. **Your own records can be used against you.** The order record holds chart-song titles for 6 years. The fingerprints prove which exact file passed through. The engine fetches lyrics by title, and a person may listen to a held mix. A claimant will call this knowledge; the *MP3tunes* court accepted what the defendants knew about particular catalogues as red-flag knowledge. The evidence record protects you against the uploader and exposes you to everyone else. Disclosure in a lawsuit is possible.
4. **The indemnity may not pay.** Individuals rarely have the money, and consumer law may cut it back.
5. **No lawyer has checked any of this.** Clauses could fail where I relied on law-firm summaries or unofficial translations, especially UAE law. Severability limits but does not eliminate damage.
6. **Payment and hosting can stop first.** Stripe's restricted list reaches services that facilitate infringement.
7. **Other company.** Unless you separate entities, a judgment here can reach the other app's company.
8. **Consumer and data regimes you may not meet on day one.** EU/UK representatives, the withdrawal button, Arabic versions and VAT are real duties. Launching before them is a choice to accept that risk.
9. **Stripe may refuse the core model.** Its prohibited list names unauthorised sales or distribution of music. If it refuses or closes the account, there is no card payment route on the web.
10. **Your written notes are evidence.** See the warning at the top. The ledger says "for stores such as Zara", and the brief and this file record launching with commercial recordings as a known choice. A claimant would use them to argue willfulness, which raises US statutory damages to as much as US$150,000 per work.

## 10. Basis and limits

**Red-team recheck, 4 November 2026.** `RED-TEAM.md` section 6 lists what was re-opened, corrected or still could not be verified. Where it differs from this section, it is the later reading.

**Method.** Used `founderos:legal-and-incorporation` for scope and its warnings, the method of `anthropic-skills:deep-research`, and `humanizer:humanizer` for wording. I read sources myself rather than through sub-agents so I could check each citation. That skill's standard advice is to confirm with a lawyer; you have decided not to (DJAI-105), so read the risks accordingly. Sources were read 4 November 2026 and summaries came through a fetch tool, so check any exact quote before relying on it.

**Primary sources opened today.** 17 USC 507 and 512; 37 CFR 201.38; Copyright Office FAQ and directory; *Cox v. Sony*, *Warner Chappell v. Nealy*, *AT&T v. Concepcion* (Cornell LII); Limitation Act 1980 ss.2, 5; CRA 2015 ss.47, 57, 74; CCRs 2013 reg. 37; SI 1999/2167 art. 3; OSA 2023 s.3; UK GDPR Art. 27; PECR reg. 6 (the exception's schedule was not shown); BGB 199; GDPR Art. 27; DIFC Courts opt-in page and clause PDF; California Civil Code 1789.3 and Bus. & Prof. Code 22575 (via public.law, not the state's site); OAG and CPPA on the CCPA; FTC on COPPA; Stripe pages; Apple Developer and Support pages; LRCLIB docs; UAE FTA; GOV.UK VAT; EU OSS; AAA consumer page; Moises and LALAL.AI terms. CCPA note: the OAG page still says US$25M, and CPPA gives US$26,625,000 from January 2025.

**From the earlier brief, not reopened today.** EU Dir. 93/13 Annex, Rome I Art. 6, Brussels I summary, CRA s.62 and s.65, Dir. 2011/83 Art. 16 (reopened, but the mirror's text stops at July 2018, so it lacks the 2019 changes to Art. 16(m)), UAE copyright translation by AGIP, GEMA v. Suno, Child Digital Safety Law notes, PPL PRS, EMRA and Music Nation.

**Refused my tools or gave nothing usable.**

- uaelegislation.gov.ae (403): UAE copyright, PDPL and media law not read officially. The UAE rights listed in Privacy 8 and the contract-performance transfer basis in Privacy 6 come from my general knowledge and law-firm notes. That the UAE has no EU or UK adequacy decision is general knowledge, not reopened. The GDPR one-month response time (Art. 12) was also not reopened.
- moet.gov.ae: the consumer law page shows only a title. UAE consumer rules come from Afridi & Angell and CMS notes. CMS says the law disclaims regulating e-commerce providers outside the UAE; yours is inside. Free-zone reach is unverified.
- Lexis Middle East shows only the table of contents of Decree-Law 25 of 2025. Art. 84, 258 and 429 come from Hadeed & Partners and others. I found nothing on adhesion or exclusion clauses in general, and sources conflict on Art. 258, so treat UAE enforceability of clauses 16 and 17 as unknown.
- EUR-Lex (empty response): Art. 11a comes from a Van Bael & Bellis alert and search summaries; DSA Arts. 13, 16, 17 from the unofficial eu-digital-services-act.com; AI Act Omnibus dates from secondary sources that conflict on the grace period's length, though both land on 2 December 2026.
- Curia returned nothing: C-191/15 comes from Van Bael & Bellis commentary, with the citation confirmed by search results.
- EDPB Guidelines 05/2021 and ADGM's Art. 13 guide: PDFs downloaded but not extractable. The statement in Privacy 6 that a user sending data directly is not a Chapter V transfer is my recollection of the Guidelines, supported only partly by summaries, so Privacy 6 is worded without using the word "transfer" for that step. ADGM facts come from search summaries of the guide and law-firm notes.
- leginfo.legislature.ca.gov (403), ICO fee page (403): UK data protection fee not verified; my understanding is that it falls on controllers with a UK presence, so check if you open one. California Civil Code 1668 not read.
- ca9 PDF for *Berman* (404): opened Eric Goldman's post, which gives No. 20-16900, 9th Cir., 5 April 2022. *EMI v. MP3tunes*: Loeb summary only. *McGill v. Citibank*: Akin page refused; relies on search-result quotes and the listed court PDF, not opened.
- dca.ca.gov: the address and phone come from DCA's contact page via search. DCA's pages now call the office the Consumer Information Center, while the statute's name is used in Terms 18.5.

**Assumptions to confirm.** A UAE licence that Stripe accepts; a host configured as step 10 says; web-only launch with no app stores; attestation branch merged; no fingerprinting. If you add fingerprinting, Copyright Policy section 1 must change, and running it without acting on matches may worsen your position.

**Not researched.** Sanctions screening detail, Canada, Australia and other national consumer laws beyond the general clause, Texas and other state privacy thresholds (Texas reportedly reaches non-small businesses without a revenue test), other app stores, export controls.
