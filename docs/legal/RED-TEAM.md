# Red-team review of the legal pack (internal, do not publish)

8 November 2026. Reviewed: `TERMS.md`, `PRIVACY.md`, `COPYRIGHT.md` at version 2026-11-05, the product on this branch after merging `origin/main` (`src/djai/lean/web/`, `deploy/`, `site-v3/`), and the served copies in `site-v3/src/legal/`. The text has changed, but the version line stays 2026-11-05 until the code PR bumps `TERMS_VERSION` with it (`tests/test_lean_web_compliance.py` ties the two, and this branch may not edit `src/djai/lean/`). Nothing has been accepted in production yet, so no customer holds the old wording. The 4 November review this file replaces is in git history (commit `8519fef9`).

Section 9 (second review, same day) covers the owner's account sign-up model, the deletion proof, the app stores and the trade-licence facts; it supersedes anything earlier that it contradicts.

No lawyer has reviewed this, and the owner has decided there will be none for the UAE. This review is the only legal check. Every UAE conclusion below rests on article text read on the official portal, uaelegislation.gov.ae, in its English translation; the portal says the Arabic text prevails. Where a point rests on anything else it says so. This file is not privileged: a claimant could ask for it.

Skills used: `legal:compliance-check`, `legal:legal-risk-assessment` (likelihood × severity, 1–5 each), `legal:review-contract`, `agentic-council:guardian-compliance-review`, `agentic-council:skeptic-threat-model`, `anthropic-skills:deep-research` (four parallel researchers and one code auditor), `ponytail:ponytail` (plain, short clauses).

## 1. Verdict

**Blockers must be fixed before launch.** The documents are now as strong as wording can make them, but the product does not yet do what UAE law requires of it, and no wording removes the copyright exposure of making the copies ourselves. The blockers are B1 to B12, A1 to A9 (accounts) and D1 to D11 (deletion proof) in `CODE-CHANGES.md`, and M1 to M10 before the mobile apps ship. The ones that matter most:

1. **Arabic** (B1). The Terms, policies, order page and invoice must be in Arabic. Consumer Protection Law 15/2020 Arts 8(4), 25(1) and 26; Art 30 makes a breach a crime (up to 6 months, AED 3,000 to 200,000).
2. **Invoice and identity block** (B2, B3). The invoice says "DJAI Mix" with no licence, address or phone. Cabinet Resolution 66/2023 Art 6(1); Decree-Law 14/2023 Arts 5(8), 6(9).
3. **UAE-only gate** (B5). Terms 4.5 now says we serve only UAE residents, but nothing checks it. Until it does, foreign laws can reach us through foreign users.
4. **Takedown tool** (B8), **marketing claims** (B9) and the **PostHog consent gate** (B11, B12).

Once B1 to B12 are done, the honest description becomes "safe as far as documents can make us", with the residual risks in section 7. Never "100% safe": section 3 explains why UAE law does not let the music risk move fully to the customer.

## 2. Laws that apply (Phase 1 plan)

"Official" means read on the government's own site. "Secondary" means a law firm, industry body or press report, used only where the official text could not be reached. Every row was checked on 8 November 2026.

### 2.1 UAE federal law

| Law | Articles that bite | What it requires of us | Source |
|---|---|---|---|
| Copyright, Federal Decree-Law 38/2021 (in force 2 Jan 2022) | Art 1: "Reproduction" includes "permanent or temporary electronic storage". Art 7: only the author or right holder may authorise reproduction, modification and alteration. Art 9(1): a licence must be in writing and state the right, purpose, duration and place. Arts 5(2)(c), 16(2): moral right against distortion. Arts 17, 18: performers' and phonogram producers' exclusive rights. Art 22(1): one copy for the personal, non-commercial use "of the copier"; Art 22(9)–(11): transient technical copies deleted automatically. Art 25: the same limits apply to neighbouring rights. Art 35: court orders. Art 39: at least 2 months' prison and/or AED 10,000–100,000; for selling or trading a work "in any form", penalties multiply per work; recidivism at least 6 months and AED 100,000–500,000. Art 42: confiscation, closure up to 6 months. Art 43: compensation. The law has no intermediary or notice-and-takedown safe harbour (index of all 53 articles read) | Section 3 | [Official](https://uaelegislation.gov.ae/en/legislations/1534) |
| Civil Transactions Law, Federal Decree-Law 25/2025 (in force 1 Jun 2026; replaced Federal Law 5/1985) | Art 84(2): majority at 18 Gregorian years. Art 118(2): adhesion contracts. Art 120(2): ambiguity is not read against the adhering party. Art 223: a court may modify unfair adhesion terms or excuse the adhering party. Art 246: whoever causes harm compensates. Art 247: direct harm is compensated "without any condition"; where a direct actor and a causer combine, liability goes to the direct actor; a deceiver is jointly liable. Art 251(1): an act is attributed to the person who did it, not the person who ordered it. Art 253: those responsible share in proportion, and may be held jointly. Art 257: a term excluding or reducing liability for a harmful act is void. Art 258: harm claims within 3 years of learning of it, 15 at most. Art 334(2): liability for fraud or gross fault stays. Art 340: agreed compensation can be reduced if excessive | Sections 3, 4 | [Official](https://uaelegislation.gov.ae/en/legislations/4011) |
| Personal Data Protection Law, Federal Decree-Law 45/2021 (in force 2 Jan 2022) | Art 2(1)(b): applies to us (mainland, not a free zone). Art 4: bases, including contract (4(9)), legal claims (4(3)), other UAE law (4(10)). Art 5(7): no retention after the purpose is spent. Art 6: provable, withdrawable consent. Art 7(4): record of processing. Art 9: breach notice. Art 13(2): purposes, recipients and transfer safeguards before processing. Arts 13–18: rights. Art 20: security. Arts 22–23: transfers. Art 24: complaints to the Data Office. The Executive Regulations and penalty decision (Arts 26, 28) are not issued; the portal lists neither. A Federal Authority for AI and Data was announced on 14 Jun 2026 to absorb the Data Office (secondary: The National, Morgan Lewis) | Privacy 2, 4, 6, 8; C7, C11 | [Official](https://uaelegislation.gov.ae/en/legislations/1972) |
| Consumer Protection, Federal Law 15/2020, and Executive Regulation, Cabinet Resolution 66/2023 (in force 14 Oct 2023) | Law Art 3: covers e-commerce by providers registered in the State. Arts 8(3)–(4): detailed invoice, in Arabic. Arts 10(2), 12: a defective service is re-provided or refunded. Art 17: no misleading advertising. Art 18: promotions need a prior licence. Art 19: no price above the declared price. Art 21: a term that harms the consumer, or exempts us from this law, is void. Art 24(1): compensation rights cannot be contracted away. Arts 25(1), 26: information, contracts and advertising in Arabic. Arts 29–30: criminal penalties. Reg Art 5(3): no card surcharge. Art 6(1): invoice contents. Art 34: harmful terms, including (4) reducing compensation, (6) waiving rights, (8) disproportionate compensation from the consumer, (10)(c) the exception for goods made to the consumer's specifications (relied on here only by analogy, since a mix is a service), (11) not refunding the price. The amending Decree-Law 5/2023 was not seen (secondary only) | Terms 10, 17, 18.4, 20, 21.6; B1, B2, B9; P5, P6 | [Law, official](https://uaelegislation.gov.ae/en/legislations/1455); [Regulation, official](https://uaelegislation.gov.ae/en/legislations/2157) |
| Modern Technology-Based Trade (e-commerce), Federal Decree-Law 14/2023 (in force 16 Sep 2023) | Art 1: we are a "digital trader". Art 5(5): terms and prices public before purchase; purchase is acceptance. Art 5(8): non-paper detailed invoice. Art 6(4): marketing opt-in or opt-out. Art 6(7)–(9): complaint channels; public licence, address and contacts. Art 7: return or replacement for defects. Art 9: disputes go to the courts of the State or the Emirate; no arbitration clause under AED 50,000. Art 10: data law applies; no sharing without consent. Penalties: Cabinet Resolution 200/2025 (amounts secondary, Hadef) | Terms 20; Privacy 10; B2, B3, P3 | [Official](https://uaelegislation.gov.ae/en/legislations/2150); [penalties, official](https://uaelegislation.gov.ae/en/legislations/3989) |
| Electronic Transactions and Trust Services, Federal Decree-Law 46/2021 | Arts 5, 7, 10: electronic acceptance and writing are valid. Arts 6, 18: stored electronic records are admissible | The ticks are a valid written contract and licence (Terms 6.6); keep the records (B6) | [Official](https://uaelegislation.gov.ae/en/legislations/1539) |
| VAT, Federal Decree-Law 8/2017, and Cabinet Resolution 52/2017 | Reg Art 7(1): registration mandatory at AED 375,000; Art 8(1): voluntary at AED 187,500. Law Art 65(4): whoever collects an amount as tax must pay it over | Terms 10.3 says no VAT is charged; the invoice must not say "Tax Invoice" (B2) | [Law, official](https://uaelegislation.gov.ae/en/legislations/1227); [Regulation, official](https://uaelegislation.gov.ae/en/legislations/1226) |
| Child Digital Safety, Federal Decree-Law 26/2025 (in force 1 Jan 2026) | Art 1: child under 18. Art 3(1)(i): covers e-commerce platforms where children use them. Art 8: proportionate age verification, set by a classification the Cabinet has not yet issued (Art 6). Art 18: comply by 1 Jan 2027 | Self-declared 18+ tick today; recheck before 1 Jan 2027 | [Official](https://uaelegislation.gov.ae/en/legislations/3912) |
| Cybercrime, Federal Decree-Law 34/2021 | Art 48: misleading online advertising. Art 53: failing to remove content when ordered (AED 300,000–1,000,000). Art 44: privacy | B9; Copyright Policy 9 (we comply with orders) | Secondary: ADGM-hosted translation; the official page was not read |
| Commercial Transactions, Federal Decree-Law 50/2022 | Commercial books kept at least 5 years; no general Arabic rule found | Invoice retention of 7 years exceeds it | [Official](https://uaelegislation.gov.ae/en/legislations/1610); article number not confirmed |

Arabic: Law 15/2020 Arts 8(4), 25(1) and 26 are the only federal Arabic duties found. Neither the PDPL nor Decree-Law 14/2023 has one.

### 2.2 Dubai, TDRA, music rights, payments

| Body or rule | Finding | Source |
|---|---|---|
| Dubai DET | Online selling on the mainland needs a licence with an e-commerce activity and a TDRA no-objection certificate. The licence is an E-Trader (Professional) licence with the activities "Portal" and software design, which the owner says DET confirmed cover the platform, so the activity is not a risk. Its instruction 12 limits activities to Dubai (section 9.1). DET is a competent authority for consumer complaints (Terms 18.4) | [dubai.ae, official](https://www.dubai.ae/investing/starting-a-business/ecommerce); [u.ae, official](https://u.ae/en/information-and-services/business/Managing-and-growing-your-business/ecommerce) |
| TDRA | The e-activity NOC page says a website "must use a national .ae domain name". The Internet Access Management policy lets TDRA have sites blocked; IFPI's first UAE blocking order (y2mate, Oct 2024) went through it. TDRA does not license an audio tool as such. It is the authority under the Child Digital Safety law | [TDRA NOC, official](https://tdra.gov.ae/en/Services/noc-for-practicing-e-activity); IIPA 2025 (secondary) |
| Collecting societies | Two music CMOs hold Ministry licences under Decree-Law 38/2021: EMRA (April 2025; secondary: CISAC, Hadef) and Music Nation ([2 June 2025, official](https://www.moet.gov.ae/en/-/ministry-of-economy-awards-second-collective-music-management-license-to-music-nation-)). Sources describe their rights as public performance and broadcast. The 2026 tariff guide (Ministerial Resolution 136/2026, fees from Dec 2026; secondary) targets venues and broadcasters. "EMRS" appears only as a 2004 industry initiative, not a licensed body. No source shows a licence that would cover making private mixes | As listed |
| IFPI and labels | MoU with the Ministry of Economy (May 2022); stream-ripping is the enforcement focus | IIPA 2025 (secondary) |
| PostHog (analytics, session replay, flags, error tracking), added by the owner on 8 Nov 2026 | No UAE cookie law was found in the texts read, but PDPL Art 4 makes consent the default basis and analytics fits none of its exceptions; Art 23(1)(b) allows the transfer abroad on explicit consent. So: opt-in banner, nothing loaded before consent, replay masked and kept off the order and job pages (B11, B12). The EU ePrivacy rule on cookies (Directive 2002/58 Art 5(3)) also requires prior consent; its text was not re-read in this review | PDPL, as above |
| Stripe and card schemes | Stripe prohibits selling music or other licensed material without authorisation (account closure risk). Visa's merchant guide (Oct 2026) wants the refund policy shown before checkout with click-to-accept, and access or download records for digital services. Mastercard's current time limits could not be read | Visa guide (official); Stripe docs (official) |

### 2.3 Outside the UAE

These are "unlikely to apply today" only once the UAE-only gate (B5) exists; today nothing stops a foreign order. Section 6 is the per-country table.

| Law | Applies today? | Source |
|---|---|---|
| EU GDPR Arts 3(2), 27 | Unlikely: no offering to people in the EU (EDPB Guidelines 3/2018, example of a non-EU service priced in its own currency) | [GDPR](https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:32016R0679); [EDPB](https://www.edpb.europa.eu/system/files/documents/files/file1/edpb_guidelines_3_2018_territorial_scope_after_public_consultation_en_1.pdf) |
| EU Digital Services Act Arts 2, 3, 11–17 | Unlikely: no substantial connection with the EU. If it applied we would be a hosting service, not an online platform (no dissemination to the public) | [DSA](https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:32022R2065) |
| EU consumer law: Directive 2011/83 (Arts 6, 8(2), 11a from 19 Jun 2026, 16(m)), Directive 93/13, Rome I Art 6 | Unlikely: we do not direct activities to the EU (CJEU *Pammer / Hotel Alpenhof*, C-585/08 and C-144/09) | [CRD](https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:02011L0083-20220528); [2023/2673](https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:32023L2673) |
| EU DSM Directive 2019/790 Art 17 | No: Art 2(6) excludes cloud services that let users upload content for their own use | [DSM](https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:32019L0790) |
| UK GDPR, DPA 2018 s.164A, Consumer Rights Act 2015, CCR 2013, DMCC Act 2024, CDPA 1988 ss.16–18, 21, 28A | Unlikely or no: no UK targeting, no acts in the UK | [legislation.gov.uk](https://www.legislation.gov.uk/ukpga/2015/15/data.htm?view=plain) |
| US DMCA 17 USC §512(c), (i); 37 CFR 201.38 | Not a duty. The safe harbour needs a registered agent with a street address (201.38(b)(1)); "Dubai, UAE" is not enough, so we have none | [§512](https://www.law.cornell.edu/uscode/text/17/512); [201.38](https://www.law.cornell.edu/cfr/text/37/201.38) |
| CCPA/CPRA (threshold US$26,625,000), other state laws, COPPA (16 CFR 312), FTC Act §5 | No: thresholds far off, not directed to children, no US marketing | [CPPA](https://www.cppa.ca.gov/regulations/cpi_adjustment.html); [COPPA](https://www.ecfr.gov/api/renderer/v1/content/enhanced/current/title-16?part=312&section=312.2) |
| Saudi PDPL (M/19, amended M/148); E-Commerce Law (M/126) Art 2(b); new Copyright Law (2026) | PDPL unlikely. The E-Commerce Law reaches foreign sellers whose services are accessible to consumers in the Kingdom, so a working gate matters. The new copyright law (published 13 Feb 2026, effective after 180 days) raises fines to SAR 1,000,000 (secondary) | E-Commerce Law: MISA English text (official); the rest secondary |
| India DPDP Act 2023 s.3; Rules 2025 | No: location-based, and the main Rules start about May 2027 | MeitY Act PDF (official); Rules dates secondary |
| Canada PIPEDA | Unlikely: no real and substantial connection | [OPC 2014-004](https://www.priv.gc.ca/en/opc-actions-and-decisions/investigations/investigations-into-businesses/2014/pipeda-2014-004/) |
| Australia Privacy Act ss.5B(1A), 6D; Australian Consumer Law | No: we do not carry on business in Australia, and the AUD 3m small-business exemption remains | [Act](https://www.legislation.gov.au/C2004A03712/2026-06-04/2026-06-04/text/original/epub/OEBPS/document_1/document_1.html); [OAIC B.21](https://www.oaic.gov.au/privacy/australian-privacy-principles/australian-privacy-principles-guidelines/chapter-b-key-concepts) |
| Berne Convention Arts 9, 11, 12; WCT; WPPT Arts 7, 11 | Baseline everywhere: reproduction and adaptation need permission. The UAE joined Berne and the WCT in 2004 and the WPPT in 2005 | [WIPO Lex, UAE](https://www.wipo.int/wipolex/en/members/profile/AE) |

## 3. Putting the music responsibility on the customer

The owner asked for the structure that keeps responsibility for uploaded music on the customer "100%", and how it is done. This is what UAE law lets a contract do, what it does not, and the structure now in the documents.

### 3.1 What the law allows

- **If the customer really holds the rights, we are licensed.** Copyright Art 9(1) accepts a licence in writing that states the right, purpose, duration and place. Decree-Law 46/2021 Arts 7 and 10 make a ticked electronic statement a writing. Terms 6.6 is now drafted in exactly those four parts, so a customer who holds the rights has given us a valid licence and nothing we did infringed. This is the only layer that removes liability rather than moving it.
- **If the customer lied, they owe us.** Civil Transactions Law Art 247(4) makes a deceiver jointly liable for the harm, and Art 253 shares liability among those responsible. Terms 6.2, 6.7 and 16 turn that into a written promise and a duty to compensate, including what we pay a rights holder and our legal costs.
- **The ticks are good evidence.** Decree-Law 46/2021 Arts 6 and 18 make the stored record admissible. The evidence record holds the exact words, time, IP hash, Terms version and file hashes (Terms 6.4).

### 3.2 What the law does not allow, and why "100%" is impossible

1. **We are the direct actor.** Copyright Art 1 counts even temporary electronic storage as reproduction, and Art 7 reserves modification and alteration to the right holder. Our servers do both. Civil Transactions Law Art 247(2)–(3): direct harm is compensated "without any condition", and where a direct actor and a causer combine, liability goes to the direct actor. Art 251(1): an act is attributed to the person who did it, "not to the person who ordered it". So a rights holder can sue us, not only the customer, and acting on the customer's instructions is no defence.
2. **The rights holder is not bound by our contract.** Nothing the customer signs limits what a label or publisher can claim from us. Art 257 voids any clause excluding or reducing liability for a harmful act.
3. **Criminal liability is personal.** Copyright Art 39 punishes "any Person" who infringes without written permission, and its selling-or-trading limb multiplies per work. A contract cannot transfer a criminal penalty. It falls on the owner personally (section 7, fact F1).
4. **Private use is not our defence.** Art 22(1) permits one copy for the personal, non-commercial use "of the copier". We are paid, we make several copies (stems), we modify, and Art 22 has no modification exception. Art 22(9)–(11) covers transient technical copies only as part of a lawful transmission or process. Private framing lowers the chance of a claim, not the law.
5. **No safe harbour.** The UAE copyright law has no notice-and-takedown protection for service providers. Our takedown policy shows good faith and limits damage, but gives no immunity.
6. **Consumer limits on the indemnity.** Law 15/2020 Art 21 and Reg Art 34(8) void terms that harm the consumer or impose disproportionate compensation, and Civil Art 223 lets a court rewrite unfair adhesion terms. A consumer's duty must stay fault-based and limited to our actual loss (Terms 16.2), and in practice it is worth what a consumer can pay.

Conclusion: the documents now move every part of the music risk that UAE law allows onto the customer. What stays with us whatever the wording is direct civil liability to the rights holder, criminal exposure under Art 39, and the collection risk on the customer's indemnity. Only two things remove it: customers who really hold the rights (their own music, commissioned or licensed tracks), or licences from the rights holders (labels and publishers directly; the two CMOs are not shown to license reproduction for mixes).

### 3.3 The layers, and where each lives

| Layer | Where |
|---|---|
| Clickwrap before every job: rights, age and Terms ticks, the delivery notice, and (B5) a residence and sanctions tick, each tick separate, recorded with exact wording, time, IP hash, Terms version, file hashes | Terms 1.2, 6.1, 6.4; `CODE-CHANGES.md` B5–B7 |
| Warranty covering composition, lyrics, recording, performers, written permissions and moral rights | Terms 6.2(a)–(f), 6.3 |
| Written licence to us in Art 9 form | Terms 6.6 |
| Processing tool on the customer's instruction; no catalogue, no recommendation, no public access | Terms 3.1–3.6 |
| Delete at ready; mix kept 24 h on a private link; no backup | Terms 9 |
| Ban on public or commercial use without the customer's own licences (EMRA, Music Nation, venues) | Terms 7.4, 8 |
| Indemnity with defence costs and amounts paid to rights holders (business); fault-based compensation (consumer) | Terms 16 |
| Liability limits that survive UAE consumer law | Terms 17.1–17.4 |
| Right to refuse, suspend and report to the authorities | Terms 6.5, 13.1 |
| Notice and takedown, block list of identical files, three strikes | Copyright Policy 5, 8; Terms 6.4, 12 |
| Evidence kept 6 years, tied to the 3-year limitation in Civil Art 258 | Privacy 4 |

## 4. Rounds

Likelihood (L) and severity (S) are 1–5; score = L × S. Each round attacked the then-current text and the actual product.

### Round 1: against version 2026-11-05 and the product

| # | Adversary | Claim and law | Weak point | L×S | Fix |
|---|---|---|---|---|---|
| 1 | Consumer inspector | English-only contract, page and invoice: Law 15/2020 Arts 8(4), 25(1), 26; crime under Art 30 | Terms 18.4 said "An Arabic version of these Terms is available in the App". None exists | 4×4=16 | False sentence removed; Terms 21.6 makes Arabic prevail; Arabic is blocker B1 |
| 2 | Consumer inspector | Invoice lacks name, licence, address, phone: Reg Art 6(1) | `invoices.py` seller "DJAI Mix" | 4×3=12 | B2 |
| 3 | Consumer inspector, DET | Public identity and complaints channel: Decree-Law 14/2023 Art 6(7)–(9) | Terms 1.1 said the details were in the footer and on invoices; they are not | 4×3=12 | False sentence removed; B3 |
| 4 | Customer's lawyer | DIFC law and DIFC Courts imposed on a mainland consumer: Law 15/2020 Art 21, Reg Art 34(6), Decree-Law 14/2023 Art 9 | Terms 20.2–20.4 | 3×3=9 | Now UAE law; Dubai courts or the consumer's own emirate; no arbitration |
| 5 | Consumer inspector | Unregistered business implying tax in the price: VAT Law Art 65(4) | Terms 10.3, "includes any tax we must charge" | 2×2=4 | Terms 10.3: not VAT-registered, no VAT charged |
| 6 | Consumer inspector | Terms describe ticks and a sign-up that do not exist | Terms 1.2 (sign-up), 6.1 ("two ticks"; the code has three) | 3×2=6 | Text matches the code |
| 7 | Customer's lawyer | Withdrawal clause promised an immediate-start tick and a confirmation email that do not exist, and a right lasting until download; the code refuses at delivery | Terms 10.10, Annex | 3×2=6 | 10.10 rewritten to the code: withdraw free until delivery. EU/UK version in section 6 |
| 8 | UAE Data Office | Order record listed fields never stored (immediate start, first download, sanctions result); the failed-job message was said to be deleted at 24 h but stays 6 years | Terms 9.6(b); Privacy 2, 4 | 3×2=6 | Text corrected; C5, P2 |
| 9 | UAE Data Office | Policy built on GDPR bases; recipients incomplete (Cloudflare serves the site); placeholders unfilled: PDPL Arts 4, 13(2) | Privacy 2, 3, 6 | 3×3=9 | Privacy rebuilt on PDPL Art 4 and Art 23; Cloudflare added; B10 |
| 10 | UAE Data Office | IP-hash key on the same disk; no record of processing: PDPL Arts 7(4), 20 | Deployment | 2×3=6 | C7, C11 |
| 11 | Competitor | The site's legal pages print the drafting comments, including a note on the owner's VAT decision | `_md.mjs` does not strip comments | 5×3=15 | Served copies now carry no comments; guard B4 |
| 12 | Competitor | "One file, up to 8 hours" when a CPU host refuses about 2.9 hours of songs (a 1.8 h DJ mix; 4.3 before the 9 Nov stems recipe); unproven DJ-quality comparisons: Law 15/2020 Art 17 | `S3/pages/*` | 3×3=9 | B9 |
| 13 | Label's counsel | Direct infringement by our servers and per-work criminal penalty: Copyright Arts 1, 7, 39; Civil Arts 247, 251 | The service itself | 3×5=15 | Wording cannot fix it. Art 9 licence (Terms 6.6), wider warranty (6.2(e)–(f)), block list (6.4). Residual risk 1 |
| 14 | Label's counsel | "Private use" claimed as a shield | Art 22(1) covers only the copier's own non-commercial copy | 2×3=6 | The documents make no such claim; section 3.2 records why |
| 15 | Label's counsel | The same file re-uploaded after a takedown | No block list | 3×3=9 | Terms 6.4, Copyright Policy 5; B8 |
| 16 | Collecting society | Mixes played in venues without a licence | Customers' use | 2×2=4 | Terms 8 already bars it and names EMRA and Music Nation; venue marketing stays held |
| 17 | Customer's lawyer | Link expired unused, no refund: Reg Art 34(11) | Terms 9.8 | 3×2=6 | Kept: the mix was delivered and made to order (by analogy with Art 34(10)(c), which covers goods made to the consumer's specifications, not services), with a free resend if the fault is ours (9.9). Reminder email P4 |
| 18 | Chargeback | No proof of delivery or refund-policy acceptance | Not built | 3×2=6 | P1–P4 before Stripe |
| 19 | Stripe | Prohibited: music without authorisation | Business model | 3×4=12 | Residual risk 3 |
| 20 | EU authority | GDPR representative implied; EU withdrawal text without EU targeting | Privacy 1; Terms 10.10, Annex | 1×3=3 | Removed; UAE-only wording; B5 |
| 21 | US rights holder | DMCA safe harbour implied without a registered agent | Copyright Policy introduction | 1×4=4 | The introduction now says the steps follow §512 because rights holders know them; the US stays closed |
| 22 | Minor's parent | Age wording; a minor's contract is voidable | Terms 4.1; Privacy 9 | 2×2=4 | Privacy states 18 under UAE law (Civil Art 84(2)); refund and deletion on discovery (Terms 4.2) |
| 23 | TDRA | Child Digital Safety duties for e-commerce platforms from 1 Jan 2027 | Self-declared age only | 2×3=6 | Owner check before 1 Jan 2027 |
| 24 | TDRA | E-activity NOC requires a .ae domain | Site on sonobolt.com | 2×2=4 | Licence route is the owner's (handled); point sonobolt.ae at the site if TDRA asks |
| 25 | All | The served Privacy said HTDemucs; the product uses BS-Roformer | `S3/legal/PRIVACY.md` | 2×2=4 | Synced |

### Round 2: against the revised text

| # | Adversary | Finding | L×S | Fix |
|---|---|---|---|---|
| 26 | Label's counsel | New 6.7 began "You then caused us to make copies and changes", which reads as our admission | 2×3=6 | Cut to the duty alone |
| 27 | UAE Data Office | 6-year retention justified by "countries we serve" when we serve one | 2×2=4 | Tied to Civil Art 258 (3 years from knowledge; rights holders learn late) |
| 28 | Consumer inspector | Terms 4.4 said the sanctions confirmation is given "when you sign up"; there is no sign-up and no tick | 3×2=6 | "When you order"; the tick is in B5 |
| 29 | Customer's lawyer | 21.6 makes Arabic prevail before an Arabic text exists | 3×3=9 | Accepted: it is what the law needs. B1 is a blocker, and the Arabic must be translated back and compared |
| 30 | Consumer inspector | The indemnity now names "amounts we pay to a rights holder" for consumers: Reg Art 34(8) | 2×2=4 | Kept: limited to actual loss caused by the consumer's fault, which is proportionate; Civil Art 340(2) lets a court reduce it |

### Round 3: consistency read of the whole pack

| # | Finding | Fix |
|---|---|---|
| 31 | Terms 12.4 said we use no automated tools, but the new block list refuses identical files automatically | 12.4 names the exception |
| 32 | `CHECKLIST.md` still listed the removed Annex as an Operator line | Updated |

### Round 4: fresh eyes (independent reviewer)

A separate agent, given the documents, the product code and the saved law texts but not this file until it had written its findings, attacked as all twelve adversaries. It found eleven new material issues, including one fix recorded in round 1 that had not actually been applied (row 33).

| # | Adversary | Finding | L×S | Fix |
|---|---|---|---|---|
| 33 | EU authority, US rights holder | The pack still read as offered to the EU, UK and US: Terms 17.4 ("EU, EEA, UK and UAE"), 17.5, 18.2, 18.3, 18.5 (California address), 20.5, 20.6; Privacy 8 EU, California and US-state paragraphs; Copyright 4 DSA contact. That is targeting evidence (GDPR Art 3(2); *Pammer*). Row 20 had said "removed" | 3×3=9 | All removed. One catch-all left: Terms 18.3 and Privacy 8 ("not offered outside the UAE; a right that cannot be given up is kept") |
| 34 | Label's counsel | Site copy (`about.mjs`: the party, the passed phone) aims at people who cannot truthfully give the written-licence promise, which reads as inducement | 3×4=12 | B9 extended to `about.mjs` |
| 35 | Consumer inspector | Terms summary said "Only the finished mix stays"; records stay for years. The FAQ says the same | 3×3=9 | Summary now names the records; FAQ in B9 |
| 36 | Customer's lawyer | No delivery time, while 17.4 makes foreseeable consumer loss recoverable: a missed wedding becomes a claim | 3×3=9 | Terms 9.10: no delivery time, up to 96 hours, do not order for a fixed date; 17.4: event loss is foreseeable only if the date was given in writing and accepted |
| 37 | Label's counsel | "We do not take on any duty to [check rights]" documents a choice not to look, while titles are stored and a person may listen; Civil Art 257 makes such a disclaimer void anyway | 3×3=9 | Clause cut to "We do not check rights before processing a job"; 3.1 says a person listens only to judge quality |
| 38 | UAE Data Office | "Legitimate interests" is not a basis in PDPL Art 4 (confirmed: the eleven cases in Art 4 do not include it) | 2×3=6 | Every row now uses Art 4(9), 4(3), 4(10) or consent |
| 39 | Customer's lawyer | 10.10 allowed withdrawal until delivery (email sent), but the code refuses once the mix is ready, including while the email is pending | 2×3=6 | 10.10 now says "until your mix is ready"; C12 |
| 40 | Customer's lawyer | Counter-notice made a UAE consumer consent to a US federal court and US service of process, against Terms 20 and Decree-Law 14/2023 Art 9 | 2×3=6 | Consent to the Dubai courts instead; "penalty of perjury" removed; false statements now cite Civil Art 246 first |
| 41 | UAE Data Office | Privacy 7 volunteered "no security audit" and "secret token" details | 2×3=6 | Those two lines removed; disk encryption is C13. The no-encryption-at-rest line stays until C13, because removing a true limitation would mislead |
| 42 | Label's counsel | We copy lyrics from LRCLIB ourselves; the 6.6 licence covered only "your audio" | 2×3=6 | 6.6(a) now names the lyrics we look up; C14 suggests dropping the lookup |
| 43 | Dubai DET | Trading as "Sonobolt" under a licence in another name | 2×3=6 | Owner check added to B10 |
| 44 | Consistency | 6.4 "both statements" against three ticks | 2×2=4 | "each statement shown to you" |
| 45 | UAE Data Office | Copyright Policy forwards notices and counter-notices with contact details, but Privacy did not list that recipient | 2×2=4 | Privacy 3 row added; Copyright 9 says so |
| — | Competitor | The site's "Pending final legal review" banner claims a review that will not happen | 2×2=4 | B4 |

The reviewer confirmed the citations it could check against the saved official texts: Civil Arts 120, 223, 257, 258, 334(2); Copyright Arts 7, 9(1), 5(2)(c), 16(2), 35, 39.

### Round 5: against the round-4 text, with PostHog

The owner added PostHog on 8 Nov 2026, so this round attacked it as well as the round-4 fixes.

| # | Adversary | Finding | L×S | Fix |
|---|---|---|---|---|
| 46 | UAE Data Office | PostHog loaded on page open would process without consent; PDPL Art 4 makes consent the default and Art 6 requires it to be provable and easy to withdraw | 4×3=12 | Privacy 2 and 11: analytics only on opt-in; B11 |
| 47 | UAE Data Office | Session replay and autocapture would record file names, song titles, emails, and the job and download links, which are bearer secrets | 3×4=12 | Replay only on the marketing site, all text and inputs masked, URLs scrubbed (B12); Privacy 3 lists what PostHog never receives |
| 48 | UAE Data Office | PostHog stores data outside the UAE; analytics is not needed for the contract, so Art 23(1)(d) does not cover it | 3×3=9 | Privacy 6: explicit consent under Art 23(1)(b), asked in the banner |
| 49 | EU authority | An EU visitor to the marketing site gets a cookie without consent | 2×3=6 | Opt-in default for everyone; Do Not Track and Global Privacy Control treated as refusal (Privacy 11, B11) |
| 50 | Consumer inspector | The new event-loss sentence in 17.4 might be read as reducing compensation (Reg Art 34(4)) | 2×2=4 | Kept: it applies the foreseeability rule and yields to written notice of the date |
| 51 | Consistency | Privacy 11 still said "The App does not use analytics" | 3×2=6 | Rewritten |

### Round 6: whole-pack re-read

I re-read the three documents end to end against the code audit and the saved law texts after rounds 4 and 5. No new material issue. Minor fixes: Terms 6.1 now requires a tick for each confirmation the order page asks for, so it stays true when B5 adds the residence tick; 8.2 names only the UAE societies (the US and UK bodies read as targeting); a stray "and" in 6.2(c); the Copyright Policy says a false notice "can include" costs and fees.

### Round 7: fresh eyes again (second independent reviewer)

Round 6 had found nothing new, so a second independent agent checked the whole pack. It confirmed the citations it could check (Copyright Arts 5(2)(c), 7, 9(1), 16(2), 22, 35, 39; Civil Arts 84(2), 120(2), 223, 246, 257) and the product claims it spot-checked, and it found new issues, one of them material on its own.

| # | Adversary | Finding | L×S | Fix |
|---|---|---|---|---|
| 52 | Label's counsel | Intros looped from the customer's own stems counted as our "Added Material", which the customer's warranty and indemnity exclude (6.2(d), 16.1) and which 7.1 and 7.3 claimed as ours | 3×4=12 | Terms 2.3: anything built from the customer's stems is part of the mix, covered by 6, 7 and 16 |
| 53 | Customer's lawyer | One unconfirmed email field; a typo sends the mix and the customer's name to a stranger, and 9.3 calls that delivered | 3×2=6 | Terms 9.2: check the address; a typo reported within 24 hours gets a new link while we hold the mix. C15 (enter the email twice) |
| 54 | Customer's lawyer | The ready email says "reply to this email" (no Reply-To is set by default) and is more absolute about undownloaded mixes than Terms 9.8–9.9 | 3×2=6 | C16 |
| 55 | Chargeback | Brand and entity differ; nothing says what the card statement shows | 3×2=6 | Terms 10.4: statement shows SONOBOLT; P5 |
| 56 | Competitor | Terms 3.6 "we do not keep them, and we do not give them ... to anyone else" contradicts clause 9 and the hosting provider | 2×2=4 | 3.6 now says "beyond what clause 9 allows" and names service providers |
| 57 | UAE Data Office | Repeat-infringer enforcement rested on Art 4(3) alone | 2×2=4 | Basis is now contract (Terms 6.4, 12) and legal claims |
| 58 | EU authority | DSA-style promises ("say whether we used automated tools", "within 6 months") read as EU targeting | 2×2=4 | Removed from Copyright 4 and Terms 12.4 |
| 59 | Minor's parent | A guardian may annul a discerning minor's financial disposition within a year (Civil Art 148(2), read in the saved text) | 2×2=4 | Terms 4.2: refund on a guardian's notice, with no time limit |
| 60 | Citation | Copyright 7 said Art 246 compensation includes legal fees; the article does not say so | 2×2=4 | Cut to the article's words |
| 61 | UAE Data Office | Civil Art 258(2) delays the limitation while a criminal case runs | 2×2=4 | Privacy 4 keeps the record while a criminal case is pending |

The reviewer also repeated three points this file had already decided: the foreign-rights catch-all in Terms 18.1 and 18.3 and Privacy 8 (kept, row 33), titles in the order record (kept, row 37), and the licence activity (the owner's).

### Round 8: re-check of the round-7 fixes (cap reached)

I re-read every changed clause against the rest of the pack: "Added Material" now has one meaning in 2.3, 6.2(d), 7.1, 7.3 and 16.1; 12.4 no longer contradicts the block list in 6.4; 9.2's 24-hour typo window fits the 72-hour mail hold and the 24-hour link. No new material issue. This was round 8, the cap, so the fresh-eyes confirmation that should follow a clean round was not run. Rounds 6 and 8 were clean on my own reading; round 7 shows an independent reader still finds issues, so the next change to these documents should get another independent read.

## 5. Product against documents

The full list is in `CODE-CHANGES.md`. True today and checked in code: delete at render (`retention.py` `delete_songs`), the 24-hour link, the 72-hour mail hold, the 96-hour limit, the 10-minute retry, the 6- and 7-year purges, legal hold, three ticks recorded verbatim, IP stored only as a keyed hash, no cookies or analytics, local BS-Roformer separation, LRCLIB receiving only title, artist and length, MVSEP off by default. The lyric video (PR #195) is not in this tree.

## 6. Open readiness by country

"Today" assumes B5 is built. Without it, every row is "possible".

| Market | Applies today | Before opening, change |
|---|---|---|
| UAE | Yes, fully | Blockers B1–B10 |
| Saudi Arabia (most likely next) | Unlikely; the E-Commerce Law Art 2(b) bites once the service is accessible there | E-Commerce Law Art 6 disclosures; PDPL representative, registration and transfer rules (SDAIA); the new 2026 Copyright Law and its platform conditions; SAR prices; a Saudi consumer and disputes clause in Terms 18 |
| Other GCC | Not researched country by country | Research each before opening |
| EU and EEA | Unlikely | GDPR Art 27 representative; DSA Art 13 legal representative and Arts 11–17; the 14-day withdrawal with an immediate-start tick, durable-medium confirmation and model form (CRD Arts 6, 11a, 16(m)); an "order with obligation to pay" button (Art 8(2)); EUR prices; SCCs for transfers to the UAE |
| United Kingdom | Unlikely | UK GDPR representative; s.164A complaint form; CRA 2015 and CCR 2013 cancellation; DMCC Act total-price rule; GBP prices |
| United States | Unlikely | DMCA agent with a street address (37 CFR 201.38); §512(i) policy in code; CCPA and state laws only above thresholds; COPPA stays out by 18+; FTC §5 substantiation for every claim; a street address for Cal. Civ. Code 1789.3 |
| India | No | DPDP Act notice and consent; Rules apply from about May 2027 |
| Canada | Unlikely | PIPEDA consent and accountability |
| Australia | No | ACL consumer guarantees cannot be excluded; Privacy Act if turnover passes AUD 3m |

## 7. Residual risks, owner and action

| # | Risk | L×S | Owner | Action that removes or reduces it |
|---|---|---|---|---|
| 1 | Direct civil and criminal copyright liability for copies our servers make (Copyright Arts 7, 39; Civil Arts 247, 251) | 3×5=15 | Owner | Licences from labels and publishers, or limiting the service to music customers own or commission. Wording cannot remove it |
| 3 | Stripe may refuse or close the account (prohibited: music without authorisation) | 3×4=12 | Owner | Describe the service accurately to Stripe and ask for approval before launch; have a second payment provider ready |
| 4 | The customer indemnity is worth only what a customer can pay, and is capped for consumers (Law 15/2020 Art 21, Reg Art 34(8), Civil Art 223) | 4×2=8 | Owner | Accept, or sell to business customers who hold venue and mix licences |
| 5 | Model-weight licences for stem separation (accepted by the owner; notices in `third_party/`) | 2×3=6 | Owner | Replace with weights whose licences permit commercial use |
| 6 | PDPL Executive Regulations and penalties may land with a 6-month window (Art 29) | 2×3=6 | Code | C7, C11 now; review the regulations when issued |
| 7 | Child Digital Safety classification may require stronger age checks from 1 Jan 2027 | 2×3=6 | Owner, then code | Check before 1 Jan 2027 |
| 8 | Arabic translation errors would control (Terms 21.6) | 2×3=6 | Code (Claude) | Translate, translate back and compare clause by clause |
| 9 | Foreign users through VPNs | 2×2=4 | Code | B5 tick plus IP check; the residence confirmation puts the breach on the user |
| 10 | Selling outside Dubai may breach E-Trader licence instruction 12 if DET reads it as limiting customers (section 9.1) | 2×3=6 | Owner | Accepted on the owner's reading; optional written confirmation from DET |
| 11 | The public address is the owner's home (Botanica, JVC, Dubai), published at his instruction (section 9.2) | 1×2=2 | Owner | Keep it current; tell DET of changes (instruction 10) |
| 12 | App Review rejects the payment model or the required phone number | 3×2=6 | Owner, code | M1, M10 |

**Fact F1.** Quotesdone Technologies is a sole establishment, and its owner is personally and fully liable for its debts and judgments; dubai.ae says so of the E-Trader licence ([official](https://www.dubai.ae/investing/starting-a-business/ecommerce)). Media and IP liability insurance is an option; disclose the product honestly when asking for cover.

## 8. Not verified

- Official text of Cybercrime Decree-Law 34/2021 (ADGM-hosted translation only), the Consumer amendment Decree-Law 5/2023, and the fine tables in Cabinet Resolutions 66/2023 and 200/2025.
- Who now enforces the PDPL after the Federal Authority for AI and Data announcement.
- EMRA's licence date (10 or 15 April 2025) and the exact rights EMRA and Music Nation manage.
- Mastercard dispute time limits; Visa's 120-day figure (secondary).
- Saudi PDPL Art 2 official text; the new Saudi copyright law's decree number.
- Whether E-Trader instruction 12 limits customers or only the place of business (section 9.1): no official text found; DET's FAQ and invest.dubai.ae did not open.
- The App Store and Google Play pages were read through a summarising fetch; Apple's external-link storefront list and Google's user-choice billing page were not read.
- Whether Cloudflare's visitor-location headers are enabled on the plan the owner chooses (A3).
- ICO guidance (blocked).

## 9. Sign-up model, deletion proof and app stores (8 November 2026, second review)

The owner decided on 8 November 2026: accounts with name, mobile number, email, date of birth and an email one-time code; clickwrap at sign-up logged with version, text hash, time, IP and approximate location; Terms and Privacy as protective as the law allows; no copies or backups of songs, stems or mixes; mobile apps on the App Store and Google Play. He also shared the trade licence facts (below). This section records the law behind the changes and four red-team rounds. Code gaps are in `CODE-CHANGES.md` sections 5 to 8; the procedure is `DELETION-PROOF.md`.

New official texts read on uaelegislation.gov.ae on 8 November 2026: Copyright Decree-Law 38/2021 Arts 9, 12, 13, 15; PDPL Decree-Law 45/2021 Arts 4 to 7, 15, 16; Decree-Law 14/2023 Arts 2, 5, 6, 7. The independent reviewer in round 10 also checked PDPL Arts 13, 22, 23 and Civil Transactions Law Arts 84, 246, 258 against the portal.

### 9.1 Where we may sell: the E-Trader licence

**Facts (owner, 8 Nov 2026; the PDF is not in the repository).** QUOTESDONE TECHNOLOGIES (كوتس دن للتكنولوجيا), sole establishment, E Trader (Professional) licence 1633275, Dubai DET, register 2883503, issued 25 Jun 2026, expires 24 Jun 2027, owner 100 per cent, DE@AE Tier 1. Activities: "Portal" and "Computer Systems & Communication Equipment Software Design"; the owner says DET confirmed they cover the platform, so the activity is not treated as a risk. Licence instruction 12: "E-Trader License activities are only permitted to practice within the Emirate of Dubai."

**Finding: unclear.** No official text says whether instruction 12 limits where the licensee works or where its customers live.

- dubai.ae calls the E-Trader licence a home-based licence run from the owner's residence in Dubai, a sole proprietorship whose owner is fully liable ([official](https://www.dubai.ae/investing/starting-a-business/ecommerce)). That frames the limit around the place of business.
- Dubai Law 13/2011 Arts 6, 17, 18 tie licensed activity and premises to the Emirate ([official](https://dlp.dubai.gov.ae/Legislation%20Reference/2011/Law%20No.%20(13)%20of%202011.html)). Nothing there speaks of remote customers.
- Decree-Law 14/2023 Art 2(1)(b) applies to whoever trades by modern technology "inside the State", and Art 5(2) asks for the licences of "the competent authority", federal or local (Art 1). It neither extends a Dubai licence to other emirates nor limits it.
- u.ae says mainland e-commerce licences come from the seller's emirate and tells sellers to confirm inter-emirate rules with the authority ([official](https://u.ae/en/information-and-services/business/Managing-and-growing-your-business/ecommerce)).
- Consultants say "Dubai only" without citing a rule (secondary, not relied on). DET's FAQ and invest.dubai.ae did not open (certificate error, 403).

**Decision (owner, 8 Nov 2026): the whole UAE.** The first draft of this review limited sales to Dubai residents until DET answered. The owner overruled it. His reasoning: a Dubai licence lets an online business serve the whole UAE, and instruction 12 is about the physical place of business; a home-based e-trader operates from Dubai. That reading fits the official texts above (dubai.ae, Dubai Law 13/2011 and Decree-Law 14/2023 all frame the licence around where the business sits), but no official text confirms it, so a small residual risk stays: if DET reads instruction 12 as limiting customers, sales outside Dubai would breach a licence condition. Optional owner action: written confirmation from DET. The documents say "the United Arab Emirates" again (Terms summary and 4.5, Privacy 1, 2 and 8, Terms 18.3, Copyright Policy introduction); the B5 tick says UAE and the IP check stays at country level.

### 9.2 What the public identity must show

Decree-Law 14/2023 Art 6(9) gives the consumer the right to "the data ... regarding the digital trader license from the competent authority, its address, contact numbers, details of its physical address and its website". The licence number, DET as issuer, "Dubai" and the phone and emails meet everything except the physical address. The licence itself shows none (area, Makani and villa blank), but the law does not depend on what the licence prints. So "Dubai, United Arab Emirates" alone does not meet Art 6(9). Because the licence is home-based, the physical address is the owner's residence. The documents now carry `[AREA]` (Terms 1.1, Privacy 1, Copyright 2), which keeps the draft banner on. Minimum: the area or community, which identifies the place without publishing a villa number. Fuller compliance: ask DET to add the address to the licence (instruction 10) and publish it, or move to a licence with a business address. L×S for area only: 2×2=4. *(Superseded by the 8 Nov 2026 update below: the address is now published.)*

**Update, 8 Nov 2026:** the owner supplied the address, his home, and asked for it to be published: "Botanica, Jumeirah Village Circle (JVC), Dubai, United Arab Emirates". It now replaces `[AREA]` in Terms 1.1, Privacy 1 and Copyright Policy 2, which meets Art 6(9). Terms 1.1 and Privacy 1 name the licence as on the licence: "E Trader licence no. 1633275 (Dubai DET)".

"Sonobolt" is not on the licence. The documents present it as "Sonobolt, a service of Quotesdone Technologies"; registering the mark is an owner action (instruction 7).

### 9.3 The DET instructions printed on the licence

| # | Instruction | Where the pack meets it |
|---|---|---|
| 1 | No counterfeit goods | No goods sold; uploads covered by Terms 6 and 11 |
| 2 | No sales, promotions or offers without permission | P6 |
| 3 | Issue a purchase invoice | B2 |
| 4 | Clear prices and technical descriptions | Terms 2, 10; B9 |
| 5 | Publish the sales policy, including returns and exchange | Terms 9 and 10 are that policy; a "Refunds" link beside the price is an owner action (`CODE-CHANGES.md` 8) |
| 6 | Data in Arabic and another language, prices in AED | B1; prices are AED (Terms 10.1) |
| 10 | No change to registration data without DET | Trade name and address (9.2) |
| 12 | Activities only within Dubai | 9.1 |

### 9.4 Per-upload confirmation and future features

**Why a confirmation at every upload beats a one-time blanket at sign-up.**

1. *Form of the licence.* Copyright Art 9(1): a licence takes effect only "in writing and specifying the right in question, along with indicating the purpose of and the utilization duration and place". A sign-up tick cannot name files that do not exist yet. The upload tick names the files (by hash), the Service, and so the acts, purpose, duration and place (Terms 6.6).
2. *Anything unnamed stays with the author.* Art 9(2): "The Author shall be the owner of all rights not expressly assigned by him." A blanket "everything the Service does now or later" names nothing, so a court could read it as granting nothing.
3. *Rights change.* A customer's licence can expire or be revoked. A tick at the moment of upload states the position on that day for those files.
4. *Evidence and fault.* A specific, recent statement about specific files is better evidence (Electronic Transactions Decree-Law 46/2021 Arts 6, 18) and makes a false one plainly deliberate, which matters for the deceiver's joint liability (Civil Art 247) and the customer's duty to compensate (Terms 16).
5. *Consumer fairness.* A term buried in a sign-up contract is what Civil Art 223 lets a court rewrite. A plain tick at the point of use is hard to call a surprise.

**Future features: the structure.** (Terms 2.2, 2.6, 6.1, 6.6, 6.8; code A4.)

- The sign-up acceptance is a framework. It licenses nothing by itself (6.8).
- Each Service has a row in the table in Terms 2.2: what it does and the acts it needs.
- Each upload tick names one Service. That tick is the written licence, for those files, for the acts in that row, for the purpose of that job, until deletion under 9.1, on our servers in the named country and by email delivery (6.6).
- A new feature gets a new row (a Terms change under 19.1, "a change to the Service that we describe"). The App shows the row before first use and records acceptance, and the feature works only through its own named tick.
- So no act of ours ever rests on a licence for features that did not exist when the customer agreed.

Art 15 (an author's disposal of all future works is void) concerns future *works*, not future *uses*, so it does not apply directly; it shows the same caution in the law. None of this helps when the customer holds no rights at all: Terms 6.6 licenses only "to the extent of the rights you hold". That stays residual risk 1.

### 9.5 App stores

Read on 8 Nov 2026: Apple App Review Guidelines (page dated 16 Oct 2026), Apple's account-deletion guidance, App Privacy Details, the standard EULA and the minimum EULA terms; Google Play Payments and User Data policy pages. A delegated researcher read them through a summarising fetch, so exact wording must be rechecked before submission.

| Rule | Requirement | In the pack |
|---|---|---|
| Apple 3.1.1, 3.1.1(a), 3.1.3(b) | Digital services bought in the app use In-App Purchase; no link or call to action to buy elsewhere outside the storefronts with an entitlement (the UAE is not shown among them, not confirmed); content bought on the web may be used in the app only if it is also sold by IAP | Terms 10.4 (store payments, store refunds first, our refund if the store does not pay); M1 owner decision |
| Apple 5.1.1(i) | Privacy policy linked in App Store Connect and in the app; explains collection, use, retention and deletion | Privacy 2, 4, 5; M3 |
| Apple 5.1.1(iii), (x) | Ask only for data relevant to the core function | Date of birth (age gate) and IP (fraud, evidence) justified in Privacy 2; phone kept by owner's decision, fallback M10 |
| Apple 5.1.1(v) | Account deletion inside the app, of the whole account record; legally required retention may be explained | Terms 5.5; Privacy 5; A5, M2 |
| Apple 5.1.2, App Privacy Details | Disclose data and recipients; label data types | Privacy 2, 3; label list M4 |
| Apple 5.2.1, 5.2.3 | No use of others' protected material; no saving or converting media from third-party sources without authorisation | Terms 6, 11; files only through the document picker, M5 |
| Apple 2.1 | Demo account for login-gated apps | M7 |
| Apple 4.8 | Sign in with Apple only if third-party sign-in is used | None used; M8 |
| Apple minimum EULA terms | Ten terms: acknowledgement, licence scope, support, warranty, product claims, IP claims, legal compliance, developer name and address, third-party terms, Apple as third-party beneficiary | Terms 22.1, 22.2(a)–(i); Terms is the custom EULA (M3). Apple's standard EULA was not chosen: its law and liability terms clash with Terms 17 and 20 |
| Apple age ratings | Ratings 4+ to 18+; adult confirmation required in listed countries (not the UAE) | Date-of-birth gate; M6 |
| Google Payments | Play Billing for in-app digital goods and services; UAE has no alternative billing | Terms 10.4; M1 |
| Google User Data | Policy link in the app and the console; account deletion in the app and by a web link; prominent disclosure; Data safety form | Privacy 5, 11; A5, A8, M2, M4 |
| Google IP policy | Apps may not induce infringement | Terms 6, 11; M5 |

Copyright Art 12 adds a point for us: the licence terms shown when software is installed bind its user, which supports Terms 22 as the App's licence.

### 9.6 The sign-up data under the PDPL

| Data | Purpose | Basis (Art 4) | Minimisation and retention |
|---|---|---|---|
| Name, email, mobile | Account, delivery, contact, one account per person | 4(9) | Deleted 30 days after closure; name and email stay in the sign-up record |
| Date of birth | 18+ gate; proof that we checked (a guardian may annul a minor's disposition, Civil Art 148(2)) | 4(9), 4(3) | Under-18 attempts: not kept. Otherwise in the sign-up record, 6 years after closure |
| One-time code | Proves the email is the customer's | 4(9) | Hash only; 10 minutes or until used |
| IP and approximate location | Fraud prevention, service-area check, evidence of acceptance | 4(9) (security of the service is part of providing it), 4(3) | Raw IP 2 years, then a keyed hash; location kept with the record; approximate and labelled so; never device GPS |
| Sign-up record | Proof of acceptance | 4(9), 4(3) | 6 years after closure; erasure refused under Art 15(3)(b) |
| Deletion log | Proof of deletion | 4(9), 4(3) | 6 years; no audio, no file names |

Art 5(7) (no retention after the purpose) is answered by the periods above; Art 15(3)(b) and (c) let us refuse erasure of records needed to claim or defend rights or required by other law (Privacy 5 now cites it); Art 13 information is given at sign-up (A8) and in Privacy.

### 9.7 Rounds

#### Round 9: my own attack on the new text

| # | Adversary | Finding | L×S | Fix |
|---|---|---|---|---|
| 62 | Data Office | The sign-up record kept a date of birth and IP but no name or email, so after account deletion it could prove nothing | 3×2=6 | Terms 5.3 and Privacy 2 add name and email |
| 63 | Label's counsel | New 6.9 began "We do not choose, check or approve what you upload", the wilful-blindness wording row 37 removed | 3×3=9 | Sentence cut; 6.9 keeps only the allocation between customer and us, with the mandatory-law caveat |
| 64 | Consumer inspector | Terms 10.3 says we charge no VAT; an app store may charge VAT on its own sale | 2×2=4 | Terms 10.4: a store's tax is the store's charge, in its price |
| 65 | Consumer inspector | Deleting the account deletes an undownloaded paid mix | 2×2=4 | Terms 5.5 says so; A5 warns before deletion |
| 66 | Data Office | Is the raw IP needed for 6 years? | 2×3=6 | Raw for 2 years, then keyed hash (Terms 6.4, 9.6(b); Privacy 4; A3) |
| 67 | Data Office | Is fraud prevention a lawful basis? PDPL Art 4 has no legitimate-interest case | 2×3=6 | Basis stated as 4(9), securing the contracted service, with 4(3); recorded in 9.6 |
| 68 | Apple | Minimum EULA terms missing; developer address blank | 3×3=9 | Terms 22; address is B10 |
| 69 | Apple, Google | No in-app deletion; no web deletion link | 4×3=12 | Terms 5.5, Privacy 5; A5, M2 |
| 70 | Apple | Importing from the Music library or a URL would breach 5.2.3 | 2×3=6 | M5, C10 |

#### Round 10: fresh eyes (independent reviewer)

A separate agent, given the diff and the full documents but not this section until it had written its findings, attacked as the Data Office, a consumer inspector, a label's counsel and Apple and Google review. It confirmed the PDPL, Civil Arts 84, 246, 258 and Copyright Art 22 citations it checked. New findings and decisions:

| # | Adversary | Finding | L×S | Decision |
|---|---|---|---|---|
| 71 | Data Office, consumer inspector | Privacy 4 said account details "including your date of birth" are deleted in 30 days, while the sign-up record keeps the date for 6 years | 3×4=12 | Fixed: Privacy 2, 4 and 5 say name, email and date of birth stay in the sign-up record for its period |
| 72 | Label's counsel | The future-features structure was only in prose: 6.6(a) listed acts for the two current Services and the 2.2 table had no acts column, so a new Service's acts would not be in writing; CODE-CHANGES section 4 said to edit 6.6(a) | 3×4=12 | Fixed: 2.2 has an "Acts you license" column; 6.6(a) points to it; 2.6 requires the acts for a new row; 6.6(d) names the country (from Privacy 3); section 4 updated |
| 73 | Consumer inspector, label's counsel | 19.1 says a new version applies after acceptance, but no re-acceptance step existed | 3×3=9 | Fixed: 19.2 describes it; A9 |
| 74 | Label's counsel | Terms 12.3 and Copyright 8.1 called personal-use uploaders infringers, an admission against Copyright Art 22(1) | 2×2=4 | Fixed: "upload without the rights in clause 6, even if they never share a mix" |
| 75 | Data Office | A unique-phone rule in A7 rests on an unverified number | 3×2=6 | Fixed: a phone match is a signal for human review, not proof |
| 76 | Data Office | The job link shows status and invoice for 6 to 7 years | 3×3=9 | Already decided in round 1 (no name or email shown); A10 recommends serving it only to the signed-in owner once accounts exist |
| 77 | Apple, Data Office | Phone not needed for the core function | 4×3=12 | Owner's decision stands; purposes in Privacy 2; fallback M10 |
| — | Label's counsel, Data Office | LRCLIB lyrics lookup should be a blocker | 3×4=12 | Repeat of row 42 and C14; left to the owner, not new |
| — | Data Office | 6-year retention of titles and requests | 3×4=12 | Repeat of rows 27 and 37; decision stands |
| — | Consumer inspector | 24-hour expiry without a reminder | 3×3=9 | Repeat of row 17; the confirmed email (A1) lowers the risk; P4 stays |
| — | Label's counsel | A buyer of a song holds no rights to license | 4×5=20 | Residual risk 1; structural, not a wording issue |
| — | Consistency | Privacy 7 "left out of every backup" against DELETION-PROOF 5 (host replication, swap, core dumps) | 3×3=9 | Kept: replication of the live volume is not a backup, and swap and core dumps are D7 blockers, so Privacy 7 is true at launch |
| — | Apple | Terms 10.4 names web checkout inside the app's EULA | 2×2=4 | Kept: a neutral description is not a call to action. If App Review objects, serve the app a copy of 10.4 that names only the store |
| — | Consistency | CODE-CHANGES cited RED-TEAM section 9, which did not exist yet | — | This section |

#### Round 11: re-read of the round-10 fixes

I re-read every changed clause against the rest of the pack. "Acts you license" in 2.2 matches 6.6(a), 2.6 and 6.8 and the B7 tick; the sign-up record fields agree in Terms 5.3, Privacy 2, 4, 5 and A2; the 2-year IP rule agrees in Terms 6.4, 9.6(b), Privacy 4 and A3; the deletion log is described the same way in Terms 9.4, Privacy 2, 4, 7 and `DELETION-PROOF.md` 2.1; "the Emirate of Dubai" appears in Terms summary, 4.5, Privacy 1, 2 and Copyright Policy introduction and nowhere says "only the UAE". No new material issue.

#### Round 12: final consistency pass (cap reached)

Clause numbers referenced from the new text exist (1.2, 2.2, 2.6, 5.1–5.5, 6.1, 6.4, 6.6, 6.8, 6.9, 9.4, 9.6(d), 10.4, 12.3, 19.2, 21.4, 22.2(i)); served copies in `site-v3/src/legal/` equal the sources without comments. No new material issue. Round 10 shows that an independent reader still finds what my own reading misses, so the next change to these documents should get another independent read before the owner relies on it.

#### After the rounds: independent PR review of 3b5398e0

A separate reviewer confirmed the citations and asked for five fixes, all applied: the "no file names" promise in `DELETION-PROOF.md` 1 and D9 now covers logs and events only, because the order record keeps titles and file names (Terms 9.6(b)); Terms 22.2 now follows Apple's minimum terms of 15 March 2026 (Legacy Contacts, sole responsibility for product warranties not effectively disclaimed, "country or region"); Terms 18.3 and Privacy 8 say "outside the Emirate of Dubai"; Privacy 4 gives the purpose of the 2-year raw IP (fraud, card disputes, evidence) and says the later keyed hash is pseudonymised and kept only for legal claims; line endings restored to LF.

## 10. Hosting, processors and pricing (9 November 2026)

Changed documents: `TERMS.md` 2.1, 2.4, 3.1, 6.6(d), 10.1, 10.2, 10.4, 10.5, 10.7, 10.10, 15.2 and the summary; `PRIVACY.md` 2, 3, 4, 6, 7, 11; `PDPL-RECORD.md`; `DELETION-PROOF.md` 2.1 to 2.3, 3 to 5; and the Arabic and served copies. No lawyer reviewed them: the calls are mine, on the owner's standing rule. The inputs are `docs/OPS-PER-USE.md` and `docs/LENGTH-ESTIMATE.md`, plus the owner's instruction on the hold.

### 10.1 Decisions

| # | Decision | Reason | Residual risk |
|---|---|---|---|
| 1 | Name Microsoft Azure (UAE North) as host and Azure Communication Services (data location UAE) as email provider; the GPU machine is Azure UAE North or, if Azure's GPU is unavailable, AWS Middle East (UAE). One row covers both clouds, so the Gate 0 result needs no policy change | PDPL Arts 22 and 23 govern transfers out of the UAE. Processing in the UAE is no transfer, so no consent or transfer safeguard is needed for these three | A provider's staff abroad may reach data for support. Privacy 6 says so and says they act under the processor contract. Microsoft's and AWS's data protection terms are not re-read here: keep dated copies (`PDPL-RECORD.md` 5) |
| 2 | "Your audio is stored and processed only in the United Arab Emirates" is a Privacy Policy statement and not a Terms promise (Terms 9.5 and 6.6(d) still point to the country in the Privacy Policy) | A Terms promise would give the customer a contract claim and a refund argument if a provider moved data; the Privacy Policy can be changed with notice (section 12), as the owner may later choose another location | If the statement becomes false, the Data Office and consumer law treat it as a misleading statement. G4 in `CODE-CHANGES.md` blocks the known way it could become false |
| 3 | RunPod is not named as a processor | The owner allows it for building and testing with test audio only, never with a customer's upload. Naming it would tell customers their audio goes abroad, which it does not | A mistake sends real audio to RunPod. G4 makes production refuse it. If the owner ever allows it, the rows in `OPS-PER-USE.md` ("Legal documents", last bullet) go in first |
| 4 | Privacy 3 adds "We develop and test our software with test audio, never with yours" | True for RunPod and for the build. It tells customers what test audio means | Re-running a customer's failed job on the owner's own PC to debug it would make it false. Use the customer's re-upload and consent, or do not do it |
| 5 | ClamAV is named and stays on our own server | Already in Privacy 7 after PR #234; no third party receives a file | None new |
| 6 | PostHog EU Cloud, Frankfurt, under a signed DPA, after consent only | Germany is outside the UAE, so the consent route in Art 23(1)(b) from section 2.2 stays; the region is now fixed | The DPA must show "signed" before the first deploy that carries the key (OPS-PER-USE, "First-deploy check") |
| 7 | Stripe: unchanged, under the existing account of Quotesdone Technologies | The seller and the account holder are the same legal person | None new |
| 8 | Price: the customer does not choose the length. We show the estimate and the price at it, hold the estimate plus 10% on the card, charge only the delivered whole minutes at AED 99 per hour, never above the hold, release the rest. If the delivered mix is longer than the hold, the customer pays no more | A hold is not a charge, is disclosed in the summary and in 10.2, and is released. A longer mix costs us, not the customer, which is the owner's rule and the safe side for a consumer | Revenue risk on long mixes. The planner is bound to the hold (`LENGTH-ESTIMATE.md`). The code still holds the top of the band (H1 in `CODE-CHANGES.md`) |
| 9 | Terms 2.4 now says the software may leave out a song it cannot use, so the mix may be shorter than estimated | The estimate counts such songs, which only lowers the bill. Saying so avoids a "not what I ordered" claim under 10.7 | Customers who expected every song in the mix. 10.7 gives a re-run or a refund for a mix materially different from what was ordered |
| 10 | The 2-day lifecycle rule is stated in Privacy 4 and 7 and `DELETION-PROOF.md` | It is the strongest evidence that audio does not linger. The rule runs about once a day, so Privacy 7 says "about once a day" and `DELETION-PROOF.md` 5 says up to about 3 days in the worst case | 2 days covers 24 hours to make the mix plus the 24-hour link window. The owner's rule (9 Nov 2026): a job finishes within 24 hours or fails, is voided and he is alerted; Terms 9.4 and 9.10 say so (G5) |
| 11 | Remove LRCLIB (owner, 9 Nov 2026: no outside lyrics source at launch; production lookup is off) and say lyrics are detected only by our own software | Privacy and Terms must describe what happens. Naming an unused recipient overstates the data flow and the PDPL record would list a processor that gets nothing. This also closes the open point about LRCLIB publishing no operator (rows 42 and C14) | If the lookup is switched on later, the documents must change first (I1 in `CODE-CHANGES.md`) |

### 10.2 Round 13: my own attack on the new text

| # | Adversary | Finding | L×S | Fix |
|---|---|---|---|---|
| 78 | Consumer inspector | "Hold the estimate plus 10%" could be read as a charge | 2×3=6 | 10.2 and the summary say a hold is not a charge, is released, and is the most the customer can pay |
| 79 | Consumer inspector | A hold the customer's card cannot cover blocks the order with no explanation | 2×2=4 | 10.2: if the hold cannot be placed, the order does not start and the customer pays nothing |
| 80 | Consumer inspector | The bank, not we, decides when a release shows. A customer may think we kept it | 3×2=6 | 10.2 says the bank decides how soon its statement shows the release |
| 81 | Consumer inspector | Zip uploads have no estimate in the browser | 3×3=9 | H4 in `CODE-CHANGES.md`: show the estimate after the server reads the songs and before checkout |
| 82 | Data Office | "Stored and processed only in the UAE" against provider support access | 2×4=8 | Privacy 6 states the support-access case; decision 2 |
| 83 | Data Office | Privacy 3 lists a conditional AWS row | 2×2=4 | Kept: it names the only two places the GPU machine can be, both in the UAE |
| 84 | Label's counsel | Terms 6.6(d) licenses "the servers that run the App" while the work happens on a temporary machine | 3×3=9 | 6.6(d) defines "the App's servers" to include the temporary machine; the order-page rights statement (`statements.py`) says "the App's servers", so its wording and `TERMS_VERSION` stay |
| 85 | Consumer inspector | The old example (3 hours, AED 297.00) contradicted the new model | 4×2=8 | New example: estimate 1 h 40 min, AED 165.00; hold AED 181.50; delivered 1 h 37 min, AED 160.05; release AED 21.45 |
| 86 | Data Office | The write-once upload sentence in Privacy 7 depends on Gate 0 (Put Block under Create-only) | 3×2=6 | G2 in `CODE-CHANGES.md` |
| 87 | Competitor | "At launch" in 10.1 (4 hours) goes stale when the cap changes | 2×2=4 | Kept: it ties the Terms to the order page, which shows the real cap (B9) |

Nothing new and material remained after this round. An independent reader should still check the Arabic (`AR-CHECK.md`, last section).

### 10.3 Not verified in this change

- Microsoft's and AWS's data protection terms and their support-access rules (the texts were not read).
- Stripe's authorisation window against the 24-hour job limit and the link window (H3).
- That Azure Communication Services keeps message content in the UAE for the whole delivery path (the data location setting is the owner's, read from `OPS-PER-USE.md`).
- The timing of the storage lifecycle rule on the real account.
