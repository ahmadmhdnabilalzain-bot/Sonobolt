# Legal research for the stream-only model (PR #328)

Date: 3 December 2026. Owner's instruction: "my lawyer wont review. do your own research". Branch `claude/legal-research-20261203`. This file edits nothing else; the coordinator routes the wording changes into the #328 files.

**This is research by an AI assistant, not legal advice.** It reads the official English texts. Where the portal says the Arabic text prevails, the Arabic was not read. Nothing here is a lawyer's opinion, and no UAE court decision was found for any point. See "What research cannot settle" at the end.

## How to read the tags

- **[PRIMARY]**: the quoted words come from the official text on uaelegislation.gov.ae, read in the English translation on 3 Dec 2026. Research agents read the portal pages; the coordinator re-checked four quotes (Copyright Art 22(1), CPL Art 21, new Civil Transactions Law Art 257, PDPL Art 5(7)) against the saved text.
- **[SECONDARY]**: a law-firm, news or search summary. Not relied on for a verdict unless said.
- **[INFERENCE]**: our reasoning from the text. No authority says it. Confidence is capped at Medium.
- **Confidence**: High = the text is clear and on point. Medium = text is clear but applying it to this service is our reading. Low = secondary source or inference only.

## Sources read

| Short name | Instrument | URL |
|---|---|---|
| Copyright Law | Federal Decree-Law 38/2021 (in force 2 Jan 2022, Art 53) | https://uaelegislation.gov.ae/en/legislations/1534 |
| Copyright ExReg | Cabinet Resolution 47/2022 (in force 15 May 2022) | https://uaelegislation.gov.ae/en/legislations/1561 |
| CPL | Federal Law 15/2020, Consumer Protection (amended by Decree-Law 5/2023 [SECONDARY, u.ae], Arts 5, 16, 22, 35 only) | https://uaelegislation.gov.ae/en/legislations/1455/download |
| CPL ExReg | Cabinet Resolution 66/2023 | https://uaelegislation.gov.ae/en/legislations/2157/download |
| DL14 | Federal Decree-Law 14/2023, Modern Technology-Based Trade | https://uaelegislation.gov.ae/en/legislations/2150/download |
| CR200 | Cabinet Resolution 200/2025 (27 Nov 2025), penalties for DL14 | https://uaelegislation.gov.ae/en/legislations/3989/download |
| PDPL | Federal Decree-Law 45/2021, Personal Data Protection | https://uaelegislation.gov.ae/en/legislations (search "Personal Data Protection") |
| CTL 2025 | Federal Decree-Law 25/2025, Civil Transactions Law (portal ID 4011) | https://uaelegislation.gov.ae/en/legislations/4011 |
| WIPO Lex | metadata only for the Copyright Law | https://www.wipo.int/wipolex/en/legislation/details/21365 |

Raw extracts and verbatim quotes are in the session scratchpad (`r1-copyright.md`, `r2-consumer.md`, `r3-pdpl-civil.md`). They are not committed (scratch files, not repo material).

## Top findings, ranked by risk

1. **The Arabic Terms are stale, and Arabic prevails.** #328 changes only the English Terms and Copyright Policy. `TERMS.ar.md` still says the mix stays 24 hours and arrives as a download link (lines 15-16, 39, 62, 94, 160). Terms 21.6 says Arabic prevails, and CPL Art 26 requires Arabic contract text. As the files stand, the controlling text describes the old download model. **Do not publish #328 until the Arabic Terms, Copyright Policy and Privacy Policy match.** (CPL Art 26, Art 30 penalty.)
2. **Site and app copy on `main` still promises a 24-hour download.** `site-v3/src/pages/pricing.mjs:11,101`, `questions.mjs:38-39`, `app/copy.mjs:63,97,122,130-131,199,221,230,232`, and `docs/legal/PRIVACY.md` (retention table, section 5). Selling "download" and delivering "stream-only" is a misdescription risk (CPL Art 17; DL14 Art 7(1) return right for "not as described").
3. **Keeping every mix for the life of the account is the main new copyright exposure.** The service stores a permanent, modified recording for each customer. The exceptions in Art 22 do not cover that well (see section 1). Stream-only reduces the making-available risk, not the storage and alteration risk.
4. **Liability caps and indemnities are weaker than drafted.** The new Civil Code (Art 257) voids "exemption or mitigation" of liability for a harmful act. The CPL (Art 21, Art 24(1)) voids terms that exempt a provider. "Consumer" in both consumer laws includes companies. So the business-customer carve-out (Terms 16.1, 17.2, 17.3) may be void against some business customers.
5. **No-refund and withdrawal wording.** CPL ExReg Art 34(11) lists "Not refunding the price of the goods or the service" as a harmful term. Terms 10.9, 10.10 and 9.8 need savings wording.
6. **Terms 18.2 and the Copyright Policy cite old or wrong provisions.** Check each article reference below; most are right under the new Civil Code (in force 1 June 2026), but the Copyright Policy section 7 cites Art 246 for false notices and that article is a general harmful-act rule.
7. **The Copyright Policy copies the US notice-and-takedown model, but UAE law has no takedown scheme.** That is fine as a voluntary policy, but it must not claim or imply a legal safe harbour.
8. **Site copy aimed at DJs (see section 2(d))** undercuts "personal, non-commercial use only".

## 1. Copyright (Federal Decree-Law 38/2021)

### 1.1 Does a mix, stems or an intro need rights holders' authorisation?

[PRIMARY] Art 1 defines Reproduction as "any form or manner, including download or permanent or temporary electronic storage". Art 7 reserves to the author reproduction (including downloading and electronic storage), communication to the public, "translation, modification, alteration" and making works available "via computers, information networks". Art 17 gives performers copying and making-available rights (17(3), 17(6)). Art 18 gives phonogram producers reproduction "by any means whatsoever" (18(1)), making available (18(4)) and the right to prevent any unlicensed use (18(6)). Art 25 extends the limits in Art 22 to neighbouring rights. Art 9(1) requires a transfer or licence to be in writing and to specify the right, purpose, duration and place. Art 5(2)(c) and Art 16(2) give authors and performers a right to object to modification that distorts the work or damages their reputation; these cannot be assigned.

[INFERENCE] Stem separation, cutting, tempo and pitch change, rearranging, rendering and storing the result are reproduction and modification. They need the permission of the author (composition and lyrics), the phonogram producer (the recording) and, for performances, the performer, unless an exception applies or the customer holds the licences. The draft Terms already say this (6.2(a)-(f)) and list the acts (2.2). **Terms 6.6 matches Art 9(1)**: it states the rights, purpose, duration and place. Keep that structure.

### 1.2 Do the exceptions cover a private streamed copy for the uploader?

[PRIMARY] Art 22 is limited to uses "not contradicting the normal utilization of the Work and causing no harm to lawful interests". Art 22(1) allows "a single copy of the Work for personal and non-commercial or professional use of the copier", excluding fine and applied art, architecture, and software and databases. Sound recordings are not excluded. Art 22(9)-(11) cover temporary copies that are incidental, and 22(11) requires automatic deletion. No text-and-data-mining, remix, sampling or cloud-locker exception exists.

[INFERENCE] **Weak fit.** (a) The exception is for "the copier". A service that does the copying on its own servers is arguably the copier, and it is a commercial operator. No text attributes a machine-made copy to the end user. (b) The result is a modified work, not "a single copy". (c) Permanent storage is the opposite of the automatic-deletion rule in 22(11). (d) A kept, personalised remix library may conflict with "normal utilization". Deleting uploads and stems helps for those intermediate copies only; the kept mix gets no benefit. No UAE decision applying Art 22(1) to a service like this was found. Confidence: Medium (clear text, our application).

### 1.3 What liability does the service carry? Is there a safe harbour?

[PRIMARY] Art 35: a summary-proceedings judge can suspend publication, seize copies and attach revenue; the applicant must file the main claim within 20 days. Art 39(1): infringing any moral or economic right without written permission, including making a work available, carries at least 2 months' imprisonment and/or a fine of AED 10,000 to 100,000; Art 39(2) repeat offence: at least 6 months and AED 100,000 to 500,000. Art 40(1): circumventing or disabling "protection of technology or electronic information intended to organize and manage the rights", and tools designed for that, carries at least 6 months and/or AED 100,000 to 700,000; Art 40(2) repeat: at least 9 months and AED 500,000 to 1,000,000. Art 42: confiscation, destruction, closure of the establishment for up to 6 months, publication of the judgment. Art 43: compensation "as per the general rules"; there is no statutory damages scale.

[PRIMARY] **There is no safe harbour and no notice-and-takedown rule.** Art 46 ("Compliance by Carriers") reads in full: "Without prejudice to any provision set forth in this Decree-Law, national carriers, including airplanes, vessels and trains, shall comply with the provisions thereof." It is about transport, not internet intermediaries. The Copyright ExReg covers only the register, compulsory licences, collective management, accessible formats, customs and future works. [INFERENCE] A UAE host has no statutory shelter, so the service's own conduct is judged directly. The strongest protections are therefore (i) real rights confirmations, (ii) deleting and not sharing, and (iii) acting fast on complaints.

### 1.4 Does stream-only reduce exposure, and by how much?

[PRIMARY] The word "stream" does not appear. Download and storage are Reproduction; delivery to the public is communication to the public or making available ("at a place and time of their own choice").

[INFERENCE] A stream to one account holder only is arguably not "to the public", which cuts the making-available exposure (Arts 7, 17(6), 18(4), 39(1)). It does not cut the reproduction, modification and storage exposure, which exists the moment the service makes and keeps the mix. It also removes the downstream risk that a downloaded file is shared. **Direction: a real reduction in making-available and redistribution risk; no reduction in the service's own copying risk. It cannot be quantified from the text.** Confidence: Medium.

### 1.5 Neighbouring rights

[PRIMARY] Art 20: author's life plus 50 years; performers 50 years from performance or fixation; phonogram producers 50 calendar years from publication or fixation; broadcasters 20 years. A voluntary Work Right Register exists (Art 4; Copyright ExReg Arts 1-6); Art 4(2): failure to register does not prejudice protection. ExReg Art 2(13): a certificate is "not a permit for utilization or circulation". So **a record label's authorisation, not a registry entry, is the proof Sonobolt should ask for in Terms 9.11.** Collective management societies need a Ministry permit (Arts 32-34); they are a possible licensing route (not investigated).

### 1.6 Amendments

[INFERENCE from absence] No amendment found (portal shows "Active", last update 20 Sep 2021; two searches; WIPO page). Confirm on the portal before relying on this.

## 2. Personal, non-commercial use (owner instruction, 3 Dec)

The coordinator asked four questions.

**(a) Does the private-use exception cover Sonobolt?** Probably not by itself. Art 22(1) is a single copy for the personal use "of the copier". See 1.2. The words are "personal and non-commercial **or professional** use", so the statute does not require use to be non-commercial; the problem is who the copier is, not the use. [INFERENCE] Medium.

**(b) How much does the framing reduce exposure?** It reduces the downstream risk: no public performance, no broadcast, no monetised upload by the customer, so fewer claims that Sonobolt induced or enabled public exploitation, and it matches the Art 22 chapeau ("normal utilization", "lawful interests"). It does not remove the service's own reproduction and adaptation. **It is a risk-reducing fact and a contract promise, not a legal exception.** Medium.

**(c) Wording and checkout declaration.**
- Terms clause (add as 3.7 and refer to it in 6.2(b) and 8.1): "3.7 Personal, non-commercial use only. The Service and every mix are for your own private, non-commercial use. You may not play a mix in public, broadcast or stream it to anyone else, upload it to any platform, sell, license or otherwise use it for money or for a business, or let anyone else use it. This is in addition to clauses 7.4 and 8. If you are a business customer, you may use the Service only for internal, non-public purposes that your own licences cover."
- A checkout declaration helps as **evidence and as a second confirmation under clause 6.1**, not as law. Suggested box: "I own or am licensed to use these recordings for this service, and I will use the result only for my own private, non-commercial use." Add a link to clause 3.7. Keep the existing separate rights box; do not merge them.
- Confidence: High that it helps as evidence; Medium on legal effect.

**(d) Does marketing copy undercut the position?** Yes, in places. [PRIMARY: repo files, line numbers on `main` at this date]
- `site-v3/src/pages/home.mjs:312`: "Sonobolt is for the hours when nobody is at the decks." This reads as background play at a venue.
- `site-v3/src/pages/home.mjs:334` and `about.mjs:80,91`: "On stage, a DJ brings the energy... Sonobolt is for the hours outside it", "for the hours when there's no DJ".
- `site-v3/src/chrome.mjs:18`: "Your songs, one continuous DJ set." and `home.mjs:294,304`: "One continuous DJ mix", "The whole DJ mix, first bar to last." These are product descriptions; they are fine if the personal-use line sits next to them.
- `about.mjs:29,38,99`: the founder's profile (Expo 2020, Spotify, YouTube, Mixcloud). That is biography, not an offer, but it signals professional DJ use.
- `questions.mjs:47` already says venues need public-performance licences. Good; keep it.
- Suggested change (marketing, not legal text): replace "the hours when nobody is at the decks" with "for listening at home, in the car, or while you work", and add one line near the price: "For personal, private listening. Not for public play."

## 3. Consumer protection (Federal Law 15/2020 and Cabinet Resolution 66/2023)

[PRIMARY] CPL Art 1 and DL14 Art 1 define "consumer" as "any natural or legal person" who obtains a service to satisfy their own or another person's needs. **A company is not excluded**, so the Terms' 1.4 definition (an individual outside a trade) does not take consumer protection away from a business buyer. CPL Art 21: "Every term in a contract, invoice or otherwise shall be deemed void if it would exempt the provider from any of the obligations provided in this Law." Breach is an offence (CPL Art 29: up to 2 years and AED 10,000 to 2,000,000; ExReg Annex 2 row 13 adds AED 250,000). CPL Art 24(1): the consumer may claim compensation; "Any agreement made otherwise shall be deemed void".

**Refunds and withdrawal.** [PRIMARY] No law in this set gives a general cooling-off or withdrawal right for distance contracts or digital content. DL14 Art 7(1) gives a right to return or replace only for: illegal purchase; defective, incomplete or not as described; delayed so the item is unusable; contrary to the contract terms; other cases set by ministerial decision (none found). Art 7(2) removes the right once the item is used, and for books, movies or programs that can only be used once. CPL ExReg Art 34 lists harmful terms: (11) "Not refunding the price of the goods or the service to the consumer"; (6) waiver of consumer rights; (10) no-return wording, with an exception for goods made to the consumer's specification; (1), (5), (9) unilateral change of terms, services or prices; (8) penalties must be proportionate to actual damage; (3) the provider cannot decide alone whether the service conforms; (4) no reduction of the right to compensation.

**Failed work is not charged.** [PRIMARY] CPL Art 10(2), CPL ExReg Arts 13(1) and 29(1)-(2): where the service is not as agreed, the consumer may choose redo or refund. Terms 10.5 matches. ExReg Art 6(3) (staged payments tied to each stage) supports charging per delivered minute.

**Arabic.** [PRIMARY] CPL Art 26: "The data, advertising and contracts related to the consumer must be in Arabic, and it shall be permitted to use other languages alongside Arabic." CPL Art 8(4): Arabic invoice. CPL Art 25(1): e-commerce providers give "sufficient information in Arabic" on the service, terms, payment and warranty. Breach of Art 26 or 8(4): CPL Art 30, up to 6 months and AED 3,000 to 200,000, plus ExReg Annex 2 rows 3 and 14 (AED 100,000 each).

**Prices and holds.** [PRIMARY] CPL Art 19 and 30, ExReg Art 32(3) (Annex 2 row 39): no charge above the announced price. ExReg Art 5(3): no card surcharge. DL14 Arts 14(3), 15(3): no unannounced fees. No text on card holds. [INFERENCE] Terms 10.2 (hold = estimate + 10%, charge never above the hold) is consistent; the risk is a final charge above the up-front estimate, so keep the "never more than the hold" rule and make the consumer's consent to the hold explicit.

## 4. E-commerce (Federal Decree-Law 14/2023)

[PRIMARY] Information duties and complaints: DL14 Art 6(6)-(9): an always-available complaints channel and public display of the licence, address and contact details (CR200 Annex row 7 fines a missing complaints mechanism). Invoice: DL14 Art 5(8) (detailed non-paper invoice); CPL ExReg Art 6(1) (contents include the trade registration number, tax number if any, date of service, price in local currency). Digital contracts under AED 50,000 may not contain an arbitration clause (DL14 Art 9(2)(b)); Terms 20.4 already says no arbitration. Cooling-off: **none** (see section 3). Executive Regulation of DL14: [INFERENCE from absence] none found as of 3 Dec 2026; Art 20 contemplates one; CR200 is a penalty schedule only. The coordinator did not check the Official Gazette.

## 5. Data protection (Federal Decree-Law 45/2021)

[PRIMARY] **Article numbering differs from some drafts.** Scope and exemptions are Art 2; Art 3 is a discretionary exemption by the Data Office; the consent exceptions are Art 4; the principles (minimisation, accuracy, storage limitation) are Art 5; consent terms Art 6; breach Art 9; DPO Arts 10-12; data subject rights Arts 13-18; security Art 20; impact assessment Art 21; cross-border Arts 22-23. Terms and Privacy cite "Article 15(3)(b) and (c)" for erasure limits; that is correct: Art 15(3)(b) "affects the investigation procedures and claiming and defending rights", (c) "contradicts other legislations to which the Controller is subject".

- **Retention.** Art 5(7): "Personal Data shall not be kept after the purpose of its processing has been exhausted. It may be kept if the identity of the Data Subject has been concealed using the 'Anonymization Mechanism'." The law sets no minimum or maximum period. Dormant accounts are not mentioned anywhere.
- **No exemption for small or non-commercial services.** Art 2(2)(d) exempts only a person processing their own data for personal purposes. Free zones with their own data law (DIFC, ADGM) are outside; not relevant to mainland Dubai (Art 2(2)(g)).
- **Storing rights-holder authorisation documents** (signatory name, role, contact). Best fit: Art 4(3), processing "necessary to initiate any procedures of legal claim or defense of rights". Art 4(9) (performance of a contract) fits where the signatory is a party. Art 13(2) requires telling the person the purpose and recipients. There is no general "legitimate interests" ground. [INFERENCE] The signatory is a third party who has not been told; Privacy should say it is collected from the customer, and the customer's declaration should say they are entitled to pass it on.
- **Cross-border.** Art 1 includes "retrieval", "display" and "sharing ... outside the State" in cross-border processing. [INFERENCE] Remote admin access from outside the UAE, or a foreign vendor reading UAE-stored data, may engage Arts 22-23 even with UAE storage.
- **Executive Regulation: not found as of 3 Dec 2026.** Arts 28-29 required it within 6 months of promulgation; the penalties decision (Art 26) is also not issued. [SECONDARY] Evidence is search and law-firm summaries: Hayat Advisory (checked the portal 30 Oct 2026), qanu.ai (22 Oct 2026), Legal 500 (Sept 2026), Auro (Jul 2026), DLA Piper. No instrument number or date exists. Claims of a "Cabinet Decision" or a 1 Jan 2026 effective date are unsupported. A UAE AI and Data Authority was approved on 14 June 2026 [SECONDARY]; not verified whether the PDPL "Bureau" now sits inside it. Practical effect: breach deadlines and other detail are still open; follow the Art 9 principle (notify without delay).

## 6. Civil Code: exemption clauses, indemnity, adhesion contracts

[PRIMARY] **The Civil Code was replaced.** Federal Decree-Law 25/2025 (issued 1 Oct 2025, portal ID 4011) repeals Law 5/1985 (its Art 2) and entered into force on **1 June 2026** (its Art 3). It is not retroactive (Art 4(1)). The brief's old numbers map as follows: adhesion Art 145 -> Arts 118(2), 223; good faith Art 246 -> Art 221(1); tort rule Art 282 -> Art 246; tort exemption Art 296 -> Art 257; 3-year limitation Art 298 -> Art 258; agreed compensation Art 390 -> Art 340. Terms 18.2 already names Decree-Law 25/2025; good.

- **Art 223 (adhesion):** "the court may modify these conditions or exempt the adhering party from them in accordance with the requirements of justice, and any agreement to the contrary shall be void."
- **Art 257:** "Any condition providing for exemption or mitigation of liability arising from a harmful act shall be void. However, it shall be permissible to stipulate an aggravation of this liability." The new text adds "mitigation", so a cap on liability in tort is probably void too. Confirm against the Arabic.
- **Art 340:** parties may fix compensation in advance; the court may reduce it; "Any agreement contrary ... shall be void"; the creditor may claim more for fraud or gross fault.
- **Contractual liability:** no stand-alone article on caps was found. Art 334(2): the debtor stays liable for fraud or gross fault.
- **Indemnities:** no dedicated rule found. [INFERENCE] They bind the parties but not the third-party claimant, and they are exposed to Arts 223 and 340 (court may reduce) and to the consumer-law rules.
- **Limitation:** 3 years from knowledge of the damage and the person responsible (Art 258).
- **No false-complaint article.** New Art 246 is the general harmful-act rule. The nearest is Art 106 (abuse of right).

## 7. Governing law, courts, language

[PRIMARY] CTL 2025 Art 19(1): contractual obligations "shall be governed by the law of the country expressly agreed upon by the parties"; choosing UAE law is valid. Art 21: jurisdiction and procedure follow the law of the forum. [SECONDARY, not verified in primary text] The Civil Procedure Law is now Federal Decree-Law 42/2022 (in force 2 Jan 2023, amended by Decree-Law 22/2025). Arabic is the language of the courts; foreign documents need an Arabic translation; courts apply UAE jurisdiction rules (a clause cannot enlarge them).

**Is "Arabic prevails" right?** [INFERENCE] Yes, advisable: the courts work in Arabic, the official legal texts say Arabic prevails, and CPL Art 26 requires Arabic contracts. There is no statutory rule on which language prevails. The clause is only safe if the Arabic text is complete and current at the moment of contracting; see top finding 1.

## 8. Clause-by-clause verdicts

Verdict key: **consistent**, **needs change**, **unenforceable risk**.

### Terms 6.10 (warranty about uploads)
- **Verdict: needs change (small).** The warranty is consistent with Arts 7, 9(1), 18 and with the draft's own 6.2/6.6, but it does not make the service's own copying lawful (sections 1.2, 2(b)).
- **Rests on:** Copyright Law Arts 7, 9(1), 17-18, 22(1). https://uaelegislation.gov.ae/en/legislations/1534
- **Wording:** add at the end: "You also promise that you will use every mix only for your own private, non-commercial use (clause 3.7), and that you are not uploading a file in order to obtain a copy of it."  (The "not to obtain a copy" words are already there; keep one copy of them.)
- **Confidence: Medium.** Text is clear; the effect on third parties is our reading.

### Terms 7.4 (no download, copy or stream outside the App)
- **Verdict: consistent.**
- **Rests on:** Copyright Law Art 1 (Reproduction includes download and storage), Art 7, Art 40(1) (circumvention). https://uaelegislation.gov.ae/en/legislations/1534
- **Wording:** no change to the substance. Note: Art 40 protects technological measures. 9.2 says the App uses "no digital rights management", so Art 40 gives no extra protection for the stream; the ban is purely contractual. Optional: add "and you may not use any tool to bypass any technical measure we use, including session, token and link controls".
- **Confidence: Medium.** Whether session or token controls count as a protective "technology" under Art 40(1)(b) is not decided by any case found.

### Terms 9.1, 9.2 (keep mix for life of account; stream-only licence)
- **Verdict: needs change.**
- **Rests on:** Copyright Law Art 1 (permanent storage), Art 22 chapeau and 22(11); CPL Art 25(1) and Art 17 (information, misleading description); DL14 Art 7(1) ("not as described").
- **Why:** keeping each mix indefinitely is the largest copyright risk in the model (1.2, 1.4). Customers who bought expecting a download need a clear pre-purchase statement.
- **Wording (9.2, add):** "Before you pay, the order page tells you that the mix is stream-only, is kept in your account while the account exists, and cannot be downloaded unless clause 9.11 applies."
- **Wording (9.1, add a safety valve):** "We may delete a mix earlier if the law, a court, an authority, a rights holder's valid notice, or a loss of the rights you confirmed requires it. Clause 10.9 and clause 18 still apply."
- **Confidence: Medium.**

### Terms 9.3, 9.4, 9.9, 9.10 (delivery, failed jobs, no charge)
- **Verdict: consistent, one fix in 9.10.**
- **Rests on:** CPL Art 10(2); CPL ExReg Arts 13(1), 29(1)-(2); DL14 Art 7(1) (delay making the item unusable).
- **Wording (9.10, replace the second sentence):** "Beyond that we give no exact delivery time. If a delay makes the mix useless to you, you may cancel and we refund it, as clause 10.5 and clause 18 provide."
- **Confidence: High** for 9.4/9.9 (24-hour failure rule is more generous than the law); Medium for the 9.10 fix.

### Terms 9.5, 9.6, 9.7 (no outside stem provider; records kept; legal hold)
- **Verdict: consistent.**
- **Rests on:** PDPL Art 15(3)(b)-(c), Art 5(7). See section 5 and "Privacy retention" below.
- **Confidence: Medium.**

### Terms 9.8 (circumvention, suspension)
- **Verdict: needs change (refund savings).**
- **Rests on:** Copyright Law Art 40(1); CPL ExReg Art 34(11), 34(8); CPL Art 21.
- **Wording (replace "clause 10.9 applies to refunds"):** "If we suspend or close your access under this clause, we refund any amount you paid for work we have not yet delivered. We keep what you have already received and paid for, and we may claim compensation for proven loss, in proportion to it (clause 16.2)."
- **Confidence: Medium.** Text is clear; whether a mix kept in the account counts as "delivered" is our reading.

### Terms 9.11 (licensed download by exception)
- **Verdict: needs change.**
- **Rests on:** Copyright Law Art 9(1) (written licence stating right, purpose, duration, place), Art 18 (producer's rights), Art 5/16 (moral rights); PDPL Art 4(3), 13(2); CTL 2025 Arts 223, 340 (for the indemnity in 9.11(d)).
- **Why:** (i) The Authorisation must meet Art 9(1): it should state right, purpose, duration and place. (ii) A label cannot always authorise the composition or the performers' moral rights; the draft already asks for the composition holder (9.11(a)). (iii) Signatory data is personal data. (iv) The consumer indemnity in (d) is exposed to Art 340 and CPL ExReg 34(8).
- **Wording (9.11(b)(ii), add):** "and it must state the rights granted, the purpose, the period and the territory."
- **Wording (9.11(h), add):** "We keep only the signatory's name, role, contact details and the signed document, because we need them to check the Authorisation and to bring or defend claims. You confirm that you are entitled to give them to us."
- **Wording (9.11(d), last sentence):** "For a consumer it is limited as in clause 16.2, to loss that we actually suffer and that is proportionate to your fault."
- **Confidence: Medium.**

### Terms 9.12 (retention and account closure)
- **Verdict: needs change.**
- **Rests on:** CPL ExReg Art 34(1), (5), (11); CPL Art 21; CTL 2025 Art 221(1) (good faith in performance).
- **Why:** a customer pays for a mix and loses it when the provider closes the account on 30 days' notice. If the closure is not for the customer's breach, that is a risk under 34(5) and 34(11).
- **Wording (add to 9.12):** "If we close your account under clause 13.2 other than for your breach, we keep your mixes available to stream for the whole notice period, and we refund the price of any mix you paid for in the 90 days before the notice."  (90 days is a business choice; the law does not set one.)
- **Confidence: Medium.**

### Terms 9.13 (dormant accounts, owner decision pending)
- **Verdict: needs change (decision).**
- **Rests on:** PDPL Art 5(7). The law sets no period. Account data must not outlive its purpose; leaving dormant accounts forever is hard to defend.
- **Recommended wording:** "9.13 If you have not signed in to your account for 24 months, we will email you at your account address and in the App, at least 30 days before we delete your mixes and your account. You can stop the deletion by signing in. We then delete the mixes and the account under clause 9.1. Records listed in clause 9.6 stay for the periods in our Privacy Policy."
- **Confidence: Medium** on the 24-month figure (a policy choice; the law is silent); High that a limit is needed.

### Terms 11 (what you may not do)
- **Verdict: consistent, one addition.**
- **Rests on:** Copyright Law Arts 7, 39, 40(1).
- **Wording (add a bullet):** "use a mix or the Service for any public, commercial or business purpose, or share, upload, broadcast or sell it (clause 3.7);"  (the existing bullet on "any public or commercial setting" can be merged.)
- **Confidence: High.**

### Terms 16.1 (business indemnity)
- **Verdict: unenforceable risk.**
- **Rests on:** CPL Art 1 ("natural or legal person"), CPL Art 21, Art 24(1); CTL 2025 Arts 223, 257, 340. https://uaelegislation.gov.ae/en/legislations/4011
- **Why:** a company that buys the service for its own needs can be a "consumer" under the CPL, so 16.1 may be void against it. An indemnity for a third party's claim is not strictly an exemption of the customer's own liability, so Art 257 may not reach it, but Art 223 (court may modify adhesion terms) and Art 340 (court may reduce fixed compensation) can.
- **Wording (add at the end of 16.1):** "This clause applies to the extent the law allows. Where the law treats you as a consumer, clause 16.2 applies instead. A court may reduce what you owe to an amount that is proportionate to your fault and our actual loss."
- **Confidence: Medium.**

### Terms 16.2 (consumer compensation)
- **Verdict: consistent, one addition.**
- **Rests on:** CPL ExReg Art 34(8) (proportionate), 34(4); CTL 2025 Arts 246, 340.
- **Wording (replace "including amounts we pay to a rights holder and reasonable legal costs"):** "including amounts we reasonably pay to a rights holder and reasonable, proven legal costs, in proportion to your fault."
- **Confidence: Medium.**

### Copyright Policy (as changed in #328)
- **Verdict: consistent as a voluntary policy; needs two changes.**
- **Rests on:** Copyright Law Art 35 (court measures, 20 days to file the main action), Arts 39-43; no takedown scheme exists in UAE law (section 1.3). https://uaelegislation.gov.ae/en/legislations/1534
- **Changes:** (1) Section 7 cites "Civil Transactions Law, Article 246" for false notices. Under the 2025 Code Art 246 is the general harmful-act rule. Replace with: "(Civil Transactions Law, Federal Decree-Law 25/2025, the general rule on harmful acts, Art 246)". (2) Section 6 restores material 10-14 business days after a counter-notice "unless ... a court action" is filed. UAE Art 35 gives a rights holder 20 days to file the main claim after a summary order. Add: "We do not claim any legal safe harbour. These steps are our own policy. If a court or authority orders otherwise, we follow the order."
- **Also:** section 2 says "Anyone, anywhere" and the intro says the notice steps follow US section 512; fine. Add the personal-use sentence from clause 3.7 to section 1.
- **Confidence: Medium.**

### Privacy retention (`docs/legal/PRIVACY.md`, not changed by #328)
- **Verdict: needs change.**
- **Rests on:** PDPL Art 5(7), Art 15(3)(b)-(c), Art 4(3), Art 13(2); CTL 2025 Art 258 (3-year limitation).
- **Why:** (i) The retention table row "Finished mix: 24 hours ... download link" and section 5 ("a mix you have not downloaded", "cancels every download link") describe the old model; they now contradict Terms 9.1/9.12. (ii) No row for the mix (kept while the account exists), for dormant accounts, or for authorisation documents. (iii) The 6-year evidence period is justified by the 3-year limitation rule (CTL 2025 Art 258, which runs from knowledge of the damage). [INFERENCE] 6 years is a margin, not a statutory figure; no text says 6.
- **Wording (replace the "Finished mix" row):** "Finished mix | Kept for streaming in your account while the account exists, then deleted when the account is closed or deleted under clause 9.12 of the Terms (or after 24 months of inactivity, clause 9.13)."
- **Wording (new row):** "Authorisation for a licensed download (clause 9.11): the document, the signatory's name, role and contact details, our decision | 6 years from the decision, with the evidence record. Basis: Art 4(3) PDPL (legal claims and their defence). We collect it from you, not from the signatory."
- **Wording (section 5):** replace "including a mix you have not downloaded, and cancels every download link at once" with "including every mix in your account".
- **Confidence: Medium.**

### Other clauses touched by the research (not in the brief's list)
- **1.4 "consumer" definition: needs change.** Add: "Nothing in this clause limits the protection the law gives you as a consumer, which may include companies (Federal Law 15/2020, Art 1)." (CPL Art 1; DL14 Art 1.) Confidence: High.
- **10.9 and 10.10 (no refund after delivery; no withdrawal once ready): needs change.** Add to 10.10: "This does not affect your right to a remedy for a mix that is defective, incomplete, late or not as described (Federal Decree-Law 14/2023, Art 7(1); clause 10.7)." Replace 10.9 "unless mandatory law requires us to" with "except for the amount for work we did not deliver, and as clause 18 provides". Rests on DL14 Art 7(1); CPL ExReg Art 34(6), (11). Confidence: Medium.
- **10.8 ("no refunds for taste"): consistent.** DL14 Art 7(1) is a closed list. Add "but a mix that does not match what you ordered is a fault (clause 10.7)". Confidence: Medium.
- **17.2, 17.3 (caps): unenforceable risk.** Art 257 CTL 2025 and CPL Arts 21, 24(1). 17.1 already saves fraud, gross negligence and mandatory rights. Add: "These limits do not apply to the extent the law does not allow them." Confidence: Medium.
- **19.1, 19.2 (changes to Terms): needs change.** CPL ExReg Art 34(1), (5), (9). Current text is close (only prospective, 30 days' notice, exit with refund). Add: "A change never applies to a job you have already placed or paid for, and you may end the contract without charge if you object." Confidence: Medium.
- **20 (governing law and courts): consistent.** CTL 2025 Art 19(1); consumer may sue in own emirate's court. Confidence: Medium (Civil Procedure Law not read in primary text).
- **21.6 (Arabic prevails): consistent, with a condition.** See top finding 1. Confidence: High that Arabic must exist and be complete; Medium that "prevails" is enforceable as drafted.
- **Provider identity and licence display** (Terms 1.1): DL14 Art 6(6)-(9). Consistent; keep the licence number visible on the site.

## 9. What research cannot settle

- **The Arabic originals.** The portal says the Arabic prevails. We read English translations only. A phrase such as "mitigation of liability" in CTL 2025 Art 257 needs checking in Arabic.
- **Whether Art 22(1) covers a service-made copy.** No court decision found. The conclusion in 1.2 is inference.
- **Whether the service or the customer is "the copier".** A court could go either way; an operator-run mix service is untested.
- **How a court treats an "authorisation from the label".** The text says the record label controls the recording, but not the composition, lyrics or performer rights; 9.11(a) already asks for the composition holder. Moral rights (Art 5, 16) cannot be waived by a label.
- **Enforcement practice.** No information on how the Ministry of Economy or the police act on small streaming or mixing services.
- **Whether a company is a "consumer" in practice.** The statutes say yes in terms; how Dubai courts and the DET treat a business buyer is not known.
- **Executive Regulations still missing** for the PDPL (breach timing, penalties) and DL14. We found none as of 3 Dec 2026; this is a search result, not proof.
- **Civil Procedure Law and Dubai small claims.** Read through secondary sources only. Jurisdiction and translation rules are unverified in primary text.
- **Transitional effect of the new Civil Code** (in force 1 June 2026, not retroactive): contracts made before that date may be judged under the old law.
- **Whether an unregistered or sole-establishment operator is a "Provider"** under the CPL (it defines Provider as a legal person; the e-commerce rules cover natural persons as "Digital Trader"). Unresolved.
- **Anything outside the UAE.** The Terms limit the service to UAE residents, so foreign law is not covered. If the owner opens other countries (the owner said "possibly elsewhere"), the analysis does not carry over.
- **Verification of rights.** Whether Sonobolt can reasonably rely on customer declarations is a matter of fact for a court. No source found says a service that records declarations and acts on notices is protected.

*Method: two research agents read the official English texts on uaelegislation.gov.ae with a page scraper (scraped without cache); a third read the PDPL and the new Civil Code. The coordinator checked the quotes named above and the repo files. Scope limits are stated in each section.*
