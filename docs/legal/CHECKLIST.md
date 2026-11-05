# Legal launch checklist (internal, do not publish)

Prepared 4 November 2026, rewritten for a worldwide launch on 5 November 2026. Ledger: DJAI-064, 067, 093 to 106, 134, 142, 156 to 159. I am not a lawyer, and this is not legal advice. No lawyer has reviewed these documents (DJAI-105). Nothing here is legally certain, and every risk below stays with you. `RED-TEAM.md` has the hostile review.

**This file, `LEGAL-BRIEF.md`, `RED-TEAM.md`, `DMCA-AGENT-FILING.md` and the ledger are not privileged, because no lawyer is involved.** A claimant can ask for them in a lawsuit. Write every future note as if a claimant will read it. Once a claim or notice is in view, do not delete or alter anything about it.

`TERMS.md`, `PRIVACY.md` and `COPYRIGHT.md` are the customer documents. The app shows a "Draft" banner on each page until its blanks are filled.

## 1. Blanks and the operator

| Blank | Means | Where | Who |
|---|---|---|---|
| `[STREET ADDRESS]` | Physical street address. You gave "Dubai, UAE" only. Legally needed for the DMCA directory (37 CFR 201.38), EU and UK distance selling (geographic address) and California online sales (Bus. & Prof. Code 17538(d)) | `TERMS.md` 1.1 and Annex; `PRIVACY.md` 1; `COPYRIGHT.md` 2 | You |
| `[PHONE]` | The licence shows one. Not published without your approval. EU rules ask for a telephone number, UK rules where one is available, and the DMCA requires one for the agent, publicly. See `DMCA-AGENT-FILING.md` | `TERMS.md` 1.1; `COPYRIGHT.md` 2 | You |
| `[EU REPRESENTATIVE]`, `[UK REPRESENTATIVE]` | GDPR and UK GDPR Art. 27. Name and address, once appointed | `PRIVACY.md` 1 | You appoint; section 5 |
| `[DSA REPRESENTATIVE]` | DSA Art. 13. Name, address, email, phone | `COPYRIGHT.md` 4 | You appoint; section 5 |
| `[HOSTING PROVIDER]`, `[SERVER COUNTRY]` | Host and server location | `PRIVACY.md` 3 | Not chosen (DJAI-136) |
| `[EMAIL PROVIDER]`, `[EMAIL PROVIDER COUNTRY]` | Who sends mail. The code speaks plain SMTP, so whichever you set | `PRIVACY.md` 3 | Not chosen |

Filled: app name Sonobolt; operator quotesdone technologies; licence 1633275; support@sonobolt.com for everything a customer raises (orders, refunds, privacy, withdrawal); info@sonobolt.com for the copyright agent, DSA authorities and general use. I could not confirm that either mailbox works: a DNS lookup for sonobolt.com failed from here. Test both.

**The operator, per the licence.** quotesdone technologies, Dubai, UAE. Trade licence 1633275, Department of Economy and Tourism, Dubai. Issued 25 June 2026, expires 24 June 2027: put the renewal in your calendar. Form: **sole establishment, single owner, you.** Licensed activities: software design and portal. These facts come from your message. I have not seen the PDF, and it must never go in the repo. Do not call it a limited-liability company anywhere; nothing in this pack does.

**What a sole establishment means for you.** Company-formation firms consistently say it has no legal personality apart from its owner and that the owner's liability is unlimited, so personal assets are exposed. I found no official DET page saying so ([example](https://www.sovereigngroup.com/dubai/establishment-or-sole-proprietorship/)), so confirm with DET. If that is right, a claim against Sonobolt is a claim against you and everything else under that licence, including your other app. This is a stronger reason than before to weigh a separate company, which is the decision you have left for later.

**To change the entity later.** The customer documents use one defined term, "the Operator". Edit these four lines and nothing else; `grep -n quotesdone docs/legal/TERMS.md docs/legal/PRIVACY.md docs/legal/COPYRIGHT.md` must show exactly them:

1. `TERMS.md` clause 1.1, marked `OPERATOR`
2. `TERMS.md` Annex, the "To:" line (the EU model form needs the trader's actual name)
3. `PRIVACY.md` section 1, marked `OPERATOR`
4. `COPYRIGHT.md` section 2, marked `OPERATOR`

Also: invoices (`SELLER` in `invoices.py`), `DJAI_MAIL_FOOTER`, a new DMCA designation for the new entity (US$6), new Stripe account, new representative mandates, new licence activity, and bump `TERMS_VERSION`. A customer contract moves to a new entity under `TERMS.md` 21.2.

## 2. Decisions that are yours

| Decision | My recommendation | If you choose otherwise |
|---|---|---|
| **Which company carries this app** (later, DJAI-156) | Decide before real money flows. See section 1 | Staying as you are is cheaper. You accept personal exposure |
| **The phone** | A separate number for the agent | See `DMCA-AGENT-FILING.md` |
| **VAT** | Accountant before launch. Section 5.7 | Unresolved. Do not let me resolve it in the Terms |
| **Treat the DSA as applying?** | Yes. It is unsettled whether a private store-and-process tool is "hosting". Complying costs a few hundred euros a year | A dated written position that it does not apply, ideally with an EU lawyer's view. If you are wrong, every member state can enforce, up to 6% of turnover |
| **Where you do not sell, despite "worldwide"** | Sanctions blocks are not optional (section 5.5). I would also not sell at launch to Russia, Belarus, mainland China and Turkey. Each has a duty that a one-person Dubai business cannot cheaply meet, and at 99% UAE users, it costs almost nothing | Selling there means meeting those duties first: Russian data localisation, a PIPL representative, Turkey's VERBIS registration |
| **Countries with VAT from the first sale** | Section 5.7: register, block, or use a merchant of record | Selling there unregistered is a known breach |
| **Brazil** | Write down whether you sell or block. If the Digital ECA applies, it bars self-declared age and requires a Brazilian representative | You accept that |
| **Charge for work done if a consumer withdraws mid-job?** | No: charge nothing, as `TERMS.md` 10.10 says and the code does. The law allows a proportionate charge, but it needs more wording and a calculation that holds up | Change 10.10 and the tick box together |
| **Media liability insurance** | Ask for a quote. Disclose the product honestly, because policies often exclude known risks and non-disclosure can void cover | Without it, a claim is funded from your own pocket |
| **Evidence record period: 6 years** | Keep it. Reasons in section 8 | A longer period gives more protection and is harder to justify under GDPR Art. 5(1)(e). Change `PRIVACY.md` section 4 and the timer in section 6 together |
| **Marketing to stores** | Your call. `TERMS.md` clause 8 says venues need their own licences either way. Promoting the app as a way to use chart songs in shops is what inducement looks like after *Cox v. Sony*. The product text no longer says it (section 6, row 20) | The terms cannot cure what marketing says |
| **Launching with third-party commercial recordings at all** | Launch to rights-holding customers first (LEGAL-BRIEF 1.6). You have decided: responsibility stays on uploaders, and no lawyer | Section 9, risk 1 |
| **What the order record keeps for 6 years** | Keep titles and file names only as long as you can justify. Tempo, key, energy and mix reports do little for a legal claim, so drop them after a year or two | Keep it all. `PRIVACY.md` section 4 stays as written, and a regulator can challenge it |

Decided and applied: worldwide launch (DJAI-156, supersedes my recommendation against the EU and UK); deletion at render (DJAI-157); terms ticked at sign-up, not on the homepage (DJAI-130); uploader carries responsibility for rights (DJAI-106); AED 100 per hour, 8-hour limit, one file (DJAI-137, 138).

## 3. The retention rule

You decided: songs and stems are deleted when the mix render is ready, and the finished mix stays 24 hours through its link.

| Case | Songs, stems, working files | Mix |
|---|---|---|
| Normal | Deleted when the render and its automatic check finish | 24 hours from sending the link |
| Withheld by the check | Deleted the same way | Until a person decides, for up to 24 hours from the hold. Approved: delivered, then 24 hours from sending. Declined or undecided: deleted |
| Failed, or too old (96 hours) | Deleted when the job ends | None |
| Withdrawn or stopped | Deleted when the job ends, if still held | Deleted if one exists |
| Link cannot be sent | Already deleted | Held up to 72 hours while retrying, then deleted, nothing owed |
| Link broken through our fault | Already deleted | New link and fresh 24 hours while we hold it. After that a free re-run if the customer uploads again, or a refund |
| Legal hold (Terms 9.7) | Kept only if not yet deleted | Kept |
| Upload interrupted before its job started; temporary files from a crash in the check | Deleted once older than 24 hours | None |

I read "render is ready" to include the automatic check, because `_check_quality` reads `work/tracks`. If you want them gone before the check, the check must change first.

The periods are stated in: `TERMS.md` "In brief", 9.1, 9.3, 9.4, 9.9; `PRIVACY.md` section 4; `COPYRIGHT.md` section 1 (no numbers). Everything else points to the Audio deletion rule. In code: `delivery_statement` and `_gone` in `app.py`, the sentence in `invoices.py`, the email in `mail.py`, and the line in `static/index.html` saying "the mix and your uploaded songs are deleted" after the download period, which becomes false (row 23). Keep `DJAI_RETENTION_HOURS` at 24 and `DJAI_MAX_JOB_AGE_HOURS` at 96, or change the documents.

**This is not true in the code yet.** See section 6, row 23. Do not publish before it is.

What you give up: any re-run needs a fresh upload; a fault complaint is harder to rebut because the sources are gone (`RED-TEAM.md` C15); a legal hold can no longer save songs already deleted. What it does not do: a copy can infringe when made, so deleting early reduces what exists, not what was copied.

## 4. What you must do personally

| # | Step | Where | Fee |
|---|---|---|---|
| 1 | Ask DET in writing whether "software design" and "portal" cover an online service that processes customers' files, and say what it does. If not, add the activity. The brief's point stands: do this before Stripe | DET / Invest in Dubai portal | No official schedule found. Private guides report about AED 1,000 to 4,000 for an amendment |
| 2 | Ask the UAE Media Council whether this service needs a media licence. Federal Decree-Law 55 of 2023 covers audio and digital content. I could not determine whether a private tool is caught | uaemc.gov.ae (not opened by my tools) | Not known |
| 3 | File the DMCA agent. All of it is in `DMCA-AGENT-FILING.md` | copyright.gov | **US$6**, renewed every 3 years |
| 4 | Read support@ and info@ daily and keep a dated log of notices and strikes. The statute requires a policy that is reasonably implemented (*EMI v. MP3tunes*) | Your mail | Yours |
| 5 | Open Stripe and tell it plainly what the service does. Its list **prohibits** unauthorised sale or distribution of music and services that facilitate infringement, and restricts file-sharing. This is a real rejection risk for your core model. Its support page returned nothing today, so I did not reconfirm how it treats a sole establishment; the 4 Nov reading says a UAE trade licence is required | [Requirements](https://support.stripe.com/questions/uae-account-activation-requirements), [List](https://stripe.com/legal/restricted-businesses) | Processing fees not checked |
| 6 | Worldwide items: appoint representatives, VAT and the rest | Section 5 | Section 5 |
| 7 | Have the Arabic Terms and invoice made before accepting UAE consumers. UAE consumer rules, as reported by CMS, require them in Arabic, and `TERMS.md` 18.4 says the version exists. I can draft it; a qualified translator is safer | Yours | Not priced |
| 8 | Sign the host's and mail provider's data processing agreements, with standard contractual clauses (and the UK addendum) | Dashboards | Host's terms |
| 9 | Host settings the documents depend on: HTTPS on, **no disk snapshots or backups of the audio volume**, server logs kept no more than 30 days, MVSEP left off (`MVSEP_ENABLED` unset; DJAI-110 says never). Set `DJAI_IP_SALT`. Turn on disk encryption if offered. Set `DJAI_MAIL_FROM`, `DJAI_MAIL_REPLY_TO` to support@sonobolt.com and `DJAI_MAIL_FOOTER`, because the email tells customers to reply and Terms 9.9 sends them to support@ | Host | None |
| 10 | Sign-in. Apple needs Developer Program membership. Google needs a project and consent screen | [Apple](https://developer.apple.com/programs/whats-included/) | Apple **US$99 a year** |
| 11 | Read all the documents, approve, and publish them with the code in section 6. Keep a dated copy of each published version | | |
| 12 | Use your own or licensed tracks in every demo, screenshot and advert | | Free |

Later:

| # | Step | When |
|---|---|---|
| 13 | **UAE Child Digital Safety Law.** Reported as covering websites, with no exemption seen for paid adult tools, and about 1 January 2027 to comply. Age methods wait on a Cabinet classification, so whether a tick box is enough is unknown. I did not find whether the classification or an extension has been issued. This is where your users are | **Before 1 Jan 2027** |
| 14 | PDPL: no registration step found. Morgan Lewis (June 2026) says the regulations are unissued. Other, weaker sources disagree, so check. `PRIVACY.md` section 8 names the regulator loosely for this reason | When issued |
| 15 | California Civil Code 1789.3: send the disclosures to California customers | Each June |
| 16 | EU AI Act Art. 50 has applied since 2 August 2026. Regulation 2026/1744 gave systems already on the market until 2 December 2026 for machine-readable marking of synthetic audio, which a product launching now would likely not get. Whether your mixes count, or fall under the standard-editing exception, is open. Cheap precaution: a metadata tag on the mix | Before EU launch |
| 17 | App stores: account deletion in-app, login rules, IAP, filtering and reporting, proof of rights on request, 18+ rating. See `RED-TEAM.md` seat 4. Separate terms addendum needed | Before store launch |
| 18 | UAE venues: annual EMRA and Music Nation fees are reported to start 1 December 2026. The venue's duty under `TERMS.md` 8.2, but it raises the odds a venue is asked where its music came from | 1 Dec 2026 |
| 19 | Separate licences for genre remixes and clean versions, and for any store deal | When built |
| 20 | Trademark for Sonobolt | After launch |
| 21 | Yearly: re-verify fees, the sources in section 10, and that each document still matches the code. Licence renewal by 24 June 2027 | Yearly |

## 5. Worldwide launch

You decided to launch worldwide. This section replaces my earlier advice to leave out the EU and UK. I checked it against primary sources where my tools could reach them; section 10 says where they could not.

### 5.1 Hard blockers

"Hard" means: do not take a paying customer from that region, or at all, until it is done. Each one is either required by law before the first sale or would make a published statement false.

**You cannot do these by yourself.** A representative must be established in the EU or UK, and you are not. You choose and pay; a firm or a person you trust there signs. You can do everything else on this list yourself, or with my drafts.

| # | Blocker | Region | Public cost | Who |
|---|---|---|---|---|
| 1 | Street address and phone | All | Free if you approve the licence's number; a separate number is not priced | You |
| 2 | Licence covers the activity (step 1) | All | AED 1,000 to 4,000 reported | You, DET |
| 3 | Stripe says yes (step 5) | All | Fees not checked | You, Stripe |
| 4 | Code in section 6, rows 3, 4, 5, 6, 7, 8, 11, 17, 23, 24, 25 | All | Free | Me |
| 5 | Sanctions blocks (5.5) | All | Free lists | Me, you for matches |
| 6 | GDPR Art. 27 representative | EU | EUR 150 to 420 a year | **A firm, not you** |
| 7 | UK GDPR Art. 27 representative | UK | Included with DataRep's EU service, otherwise US$326 to EUR 852 a year | **A firm, not you** |
| 8 | DSA Art. 13 legal representative, and notifying that state's coordinator | EU | EUR 420 or US$439 a year | **A firm, not you.** Notifying: you or the firm |
| 9 | VAT: EU non-Union OSS, UK registration, plus a decision on the conflict (5.7) | EU, UK, UAE | No registration fee shown. Accountant not priced | You, accountant |
| 10 | Arabic Terms and invoice (step 7) | UAE | Not priced | Me, or a translator |
| 11 | Position on the UAE Child Digital Safety Law (step 13) | UAE | Unknown | You |
| 12 | DMCA agent. Not a legal duty, but without it you have no US safe harbour for anything | US | US$6 per 3 years | You |

**Cheapest published set for all three representatives: US$833 a year** (REP27's bundle of GDPR EU, GDPR UK and DSA on its Base plan, on [AWS Marketplace](https://aws.amazon.com/marketplace/pp/prodview-2ifzzigjr2nkm)). Bought separately, the table below adds up to more. It is a list price only: I ran no checkout, and it holds only if the service is also offered in Czechia, which a worldwide launch would. At Prighter, EUR 420 per product with a 10% bundle discount per extra product, roughly EUR 1,100 and more if it puts you in its EUR 852 UK tier. **Any firm may decline you.** A DSA representative can itself be held liable (Art. 13(3)), and you must tell them honestly what the service does. Have a second name ready.

Representative prices read 5 November 2026:

| Provider | GDPR EU, per year | UK, per year | DSA, per year |
|---|---|---|---|
| [DataRep](https://www.datarep.com/) (Ireland) | EUR 150. Package for very few customers; limit text not fully read | Included with EU | Offered, base price not visible, 50% off with GDPR. An Irish representative makes English satisfy Art. 11(3) |
| [REP27](https://aws.amazon.com/marketplace/pp/prodview-7aidli3kkc2ya) (Prague) | US$326, up to 10 requests | US$326 | US$439, or US$720 with GDPR EU, or US$833 with GDPR EU and UK |
| [rep4eu](https://rep4eu-landingpage.pages.dev/pricing/) (Germany) | EUR 348 | Not checked | Quote. Site is on a pages.dev domain, so check the company register first |
| [Prighter](https://prighter.com/pricing/) | EUR 420 (under 10 staff) | EUR 420 or EUR 852: its tiers are unclear, so budget EUR 852 | EUR 420; confirm it is self-serve |
| GDPR Local | GBP 99 a month; scope unclear | Same | Not confirmed |
| EDPO, VeraSafe | Quote only, or page blocked | | |

### 5.2 Everything worldwide requires

| Item | What is needed | Source | Cost | Hard? |
|---|---|---|---|---|
| **GDPR Art. 27** | Written mandate with a representative in a member state where customers are, named in the privacy notice. The "occasional" exemption does not fit, because orders are your regular business. No notification to a regulator. The firm cannot also be your host. Also: Art. 30 record of processing (the under-250 exemption fails, so keep a short one), Art. 28 contracts | [GDPR](https://gdpr-info.eu/art-27-gdpr/), EDPB Guidelines 3/2018 | 5.1 | Yes |
| **UK GDPR Art. 27** | The same. The Data (Use and Access) Act 2025 kept it | [legislation.gov.uk](https://www.legislation.gov.uk/eur/2016/679/article/27) | 5.1 | Yes |
| **UK ICO fee** | £52 a year (or £47 by direct debit) for the lowest tier. Whether it reaches a controller with no UK presence rests on one FOI excerpt saying in-scope controllers pay; ico.org.uk refused my tools | Data Protection (Charges and Information) Regulations 2018 | £52 | Ask the ICO |
| **UK complaints** | Easy route, for example a form, 30-day acknowledgement, in force 19 June 2026 | DPA 2018 s.164A | Free | No |
| **DSA, if it applies** | Art. 11 and 12 contact points, Art. 13 legal representative (written, named to the coordinator with postal address, email and phone, and public), Art. 14 terms, Art. 16 notice form, Art. 17 reasons, Art. 18. Art. 15 reports are excused for micro businesses, and nothing else in these sections is. [Ireland](https://www.cnam.ie/) takes a signed letter; [Belgium](https://www.bipt.be/users/publication/providers-of-intermediary-services-without-an-establishment-in-the-eu-appointment-of-a-legal-representative) takes forms. No filing fee mentioned on either | [DSA](https://eur-lex.europa.eu/eli/reg/2022/2065/oj/eng) | 5.1 | Yes, on my recommendation |
| **EU withdrawal** | 5.3 | [CRD consolidated](https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:02011L0083-20260927) | Build | Yes |
| **UK cancellation** | 5.3. Same in substance. No equivalent of the withdrawal button, so the App's function is extra there | [CCRs 2013](https://www.legislation.gov.uk/uksi/2013/3134) | Build | Yes |
| **Distance-selling notices** | 5.6 | | Build | Yes |
| **EU Accessibility Act** | Micro-enterprises are exempt for services (Art. 4(5)). Nothing limits that to EU traders, on my reading | Dir. 2019/882 | Free | No |
| **EU ODR link** | Not needed. The platform ended 20 July 2025. `TERMS.md` 20.6 says no out-of-court scheme | Reg. 2024/3228 | Free | No |
| **California** | Civil Code 1789.3: name, address, phone, charges, complaint contact (`TERMS.md` 18.5). Street address before payment: Bus. & Prof. 17538(d). CalOPPA policy contents, including Do Not Track (`PRIVACY.md` 11). CCPA: out of scope at your size (US$26,625,000 revenue per CPPA, and the volume test counts only buying, selling or sharing). `PRIVACY.md` honours the rights anyway | public.law and CPPA; the state's own site refused my tools | Free | Blanks only |
| **Other US states** | About 20 state privacy laws in force (secondary count). Most have volume tests you will not meet. Texas and Nebraska have none, and their small-business exemption may not fit a Dubai operator, because the federal definition ties to a US place of business (my reading; no authority found). They ask mainly for a notice, rights handling and consent before selling sensitive data. `PRIVACY.md` 8 covers it. Delaware drops to 10,000 consumers on 1 Jan 2027 (snippet) | IAPP tracker, 13 CFR 121.105 | Free | No |
| **Illinois BIPA** | Applies to voiceprints. Separating and transcribing vocals without identifying speakers is probably outside, but a 2026 court order frames the test as capability to identify. Unsettled. Do not add speaker identification | 740 ILCS 14, *Delgado v. Meta* (N.D. Cal. 2026) | Free | No |
| **COPPA** | Under 13, on actual knowledge. Amended rule compliance date passed 22 Apr 2026. 18+ and close-on-knowledge fits | ftc.gov | Free | No |
| **US sales tax** | Probably nothing due at launch (not verified). Economic-nexus thresholds, typically US$100,000, are counted per state. Which states tax a mix was not verified. Track it | | Accountant | No |
| **US app-store age laws** | Texas SB 2420 is in force; Utah, Louisiana and California AB 1043 are coming. Aimed at app stores and apps, not a web tool (AB 1043's text not read). Before any store launch | | | No |
| **Age** | 5.4 | | Build | Part |
| **Sanctions, export** | 5.5 | | Free | Yes |
| **Turkey, China, Russia** | Section 2. VERBIS, PIPL Art. 53 and data localisation have no size threshold in what was read | | Block, free | Your call |
| **Brazil** | Section 2. LGPD and Digital ECA | | | Your call |
| **Canada, Quebec** | Publish the privacy officer's title and contact. Done in `PRIVACY.md` 1 | | Free | Done |
| **On a trigger** | Nigeria (over 200 data subjects in six months, then registration, from N10,000; recheck), Saudi Arabia (mechanism for foreign controllers unresolved), India (diary 13 May 2027), Korea, Switzerland, Australia, Japan: no action expected at this scale, as long as you do not target them with local currency, language or advertising | | | No |

### 5.3 Withdrawal and the waiver at checkout

**The right.** 14 days from order, for EU, EEA and UK consumers, with no reason needed. A trader outside the EU that targets EU consumers is covered (Commission Guidance 11.2; CMA207 says the same for the UK).

**Which rule.** The service is part digital service, part digital content. No authority classifies one like it. Recital 30 of Dir. 2019/2161 and Guidance 1.5 send doubtful cases to the service rules, so the flow satisfies both Art. 16(a) (service) and Art. 16(m) (digital content), and UK regs 36 and 37. That is my reasoning.

**The tick box.** Unticked, separate from the Terms and rights ticks, above the pay button. A pre-ticked box or a clause in the Terms does not work (Guidance 5.6, 5.7). The wording is mine, approved by no authority:

> EU: I ask Sonobolt to start my mix now, during the 14-day withdrawal period, and I expressly consent to this. I acknowledge that I will lose my right of withdrawal once the contract has been fully performed, which happens when my finished mix has been delivered and I start downloading or streaming it.

> UK: I ask Sonobolt to start my mix now, during the 14-day cancellation period, and I expressly consent to this. I acknowledge that I will lose my right to cancel once the contract has been fully performed, which happens when my finished mix has been delivered and I start downloading or streaming it.

**How it must run:**

1. Before the order: withdrawal information, including where the withdrawal function is (Art. 6(1)(h), `TERMS.md` 10.10).
2. Tick stored with the text version, time, order number and account.
3. Order button reads "Order with obligation to pay" or an equally clear phrase (Art. 8(2), UK reg 14).
4. **The confirmation email goes first, then the job starts** (Art. 8(7), UK reg 16). It repeats the tick text in the email or a PDF, not as a link (C-49/11). This is a sequence the code must enforce.
5. The function: label "withdraw from contract here", then "confirm withdrawal"; visible for the whole period; collects name, order and where to send the confirmation; acknowledges on a durable medium with date and time (Art. 11a, from 19 June 2026). Exists in the app, but it stops at delivery and sends no receipt (section 6, row 7).
6. Log the first download or stream, because that is when the right is lost (section 6, row 7).

**What a mistake costs.** If the waiver or confirmation is missing, the consumer can withdraw and owe nothing, up to 14 days, or about 12 months and 14 days if the withdrawal information was missing too, even after keeping the file. "Non-refundable" wording does not help, so the Terms have none.

**What remains even when done right.** Under Guidance 5.7 the right survives until the link is first opened. A consumer who never opens it can withdraw up to day 14 and get a full refund. That costs you one order's compute. It is why the tick box uses the later trigger: a harder one would be false under that reading.

**Unsettled.** Whether a mandatory tick is valid (the Guidance says a trader need not offer immediate start; a "start after 14 days" option would hedge it, at the cost of an odd product), and whether one statement can serve both Art. 16(a) and 16(m).

### 5.4 Age

**Working rule, as written in `TERMS.md` 4.1:** 18, or the age of majority where you live if higher, self-declared per job, no ID. Minors' contracts are mainly voidable, not an offence, in the sources read, so this is defensible for capacity. A tick records a statement, not an age.

**Add one thing:** when the billing country is known, show the real number in the box for the places below. That is the cheap way to make the "higher" part mean something.

| Show | Places | Confidence |
|---|---|---|
| 21 | Kuwait, Egypt | Medium |
| 21, as a precaution | Bahrain, Indonesia, Nigeria | **Sources conflict. Do not state these as law** |
| 21 | Mississippi (18 for some contracts) | Snippets |
| 20 | Thailand | High |
| 19 | South Korea | High, official text |
| 19 | Algeria; Alabama; Nebraska; Canada: BC, NB, NL, NS, NWT, NU, YT | Medium. Use 19 for all of Canada if only the country is known |
| 18 | Everyone else, including UAE (Gregorian, since 1 June 2026), Saudi Arabia (Hijri, so slightly under; 18 covers it), Japan, Taiwan, Singapore (18 for contracts, 21 general), Morocco, Qatar, Turkey, Pakistan | High to medium. India and Brazil rest on Wikipedia only. Oman, Jordan, Lebanon and Iraq are unverified |

**Where a tick is not enough, if the regime applies:** UAE (pending, step 13); Brazil (self-declaration barred, if in scope); UK Children's Code (self-declaration alone is weak, if likely to be accessed by children). A short, dated note on why a paid adult tool with a card and a rights warranty is not likely accessed would help for the UK. GDPR Art. 8 does not bite, since the basis is contract. Australia's under-16 rule does not appear to reach a private tool.

### 5.5 Sanctions and export

**Block, on sanctions or contract grounds:** Cuba, Iran, North Korea, Crimea, Donetsk, Luhansk, plus Kherson and Zaporizhzhia as a precaution. **Syria:** OFAC no longer runs comprehensive Syria sanctions, but Stripe still prohibits it, so it stays blocked as a contract rule. `TERMS.md` 4.4 lists these.

**Why this reaches you in Dubai.** A non-US person can be liable for causing a US person to violate, for example through dollar payments or a US processor. UAE firm Essentra FZE paid OFAC US$665,112 in 2020; that case involved concealment, so it shows reach, not a likely penalty. Stripe's agreement leaves compliance with you, so its screening does not discharge yours.

**How:** IP country and region check at sign-up, then Stripe Radar at payment on IP, billing and card country, with an explicit rule for missing values, because missing values do not match a rule. Whether custom Radar rules are on the base plan was not confirmed.

**Name screening.** Cabinet Decision 74 of 2020 binds any person in the UAE to freeze and not make funds available. The screening routine is written for financial institutions and designated non-financial businesses, so there is probably no express duty to screen (my reading). Check each paid order anyway: [EOCN and UN](https://www.uaeiec.gov.ae/en-us/un-page), [OFAC](https://sanctionssearch.ofac.treas.gov/), [UK](https://www.gov.uk/government/publications/the-uk-sanctions-list) and EU lists are free. A hosted API runs about EUR 0.10 per query ([OpenSanctions](https://www.opensanctions.org/api/); commercial use is by quote).

**On a match.** Name matches produce false positives, so hold and ask for date of birth. On a real match: do not deliver, do not refund, do not warn the customer first, email tfs@eocn.gov.ae within five business days, tell Stripe.

**Export.** Nothing appears to need filing for an HTTPS-only web tool. BIS's 2014 advisory opinion finds no export where a foreign user sends data to a US server and gets a result; this is reasoning from it. Encryption rules (5D992, Part 740.17) matter only if a downloadable app ships. UAE export control is now Federal Decree-Law 43 of 2021; I saw nothing relevant to a music tool in what was read.

### 5.6 Distance-selling notices

Before the order, on the page or one click away. Mapped from CRD Art. 6(1), UK CCR Schedule 2, E-Commerce Dir. Art. 5 and UK E-Commerce Regulations.

| Notice | Where | Status |
|---|---|---|
| Name, licence number, geographic address | `TERMS.md` 1.1, footer, invoice | Blank address; footer and invoice not built |
| Phone, email | `TERMS.md` 1.1 | Blank phone |
| What the service is, MP3, one file | `TERMS.md` 2, 10.1, order page | Done |
| Total price, tax-inclusive, nothing added | `TERMS.md` 10.2, 10.3, order page | Wording done; tax position open (5.7). Tax-inclusive display is also required by UK drip-pricing rules (DMCC Act s.230) |
| Currency | `TERMS.md` 10.1 | Done |
| Withdrawal: conditions, form, function, loss | `TERMS.md` 10.10, Annex | Code part open |
| Key items directly above the button; button wording | Order page | Not built |
| Confirmation on durable medium before start | Email | Not built |
| Complaints | `TERMS.md` 20.1 | Done |
| Out-of-court scheme | `TERMS.md` 20.6 says none | Done |
| Language | `TERMS.md` 21.6 | Wording done; Arabic not built (section 6, row 18) |

### 5.7 VAT: a conflict for your accountant

I have not resolved this. `TERMS.md` 10.3 does not say whether VAT is due. It does commit to inclusive pricing, so any VAT comes out of your AED 100 (17 to 27% in the EU). Your accountant must check that wording too.

**The conflict.**

- You said: no VAT on the price or invoices (DJAI-067, DJAI-142).
- The licence's printed conditions, as you reported them, say that displayed price lists should include 5% VAT and that the holder must register with the Federal Tax Authority.

**What the FTA says, read today** ([FTA](https://tax.gov.ae/en/taxes/Vat/Vat.Topics/registration.for.vat.aspx)): a business must register if its taxable supplies and imports exceeded **AED 375,000** over the previous 12 months, or are expected to in the next 30 days. It may register voluntarily above **AED 187,500**, also counting taxable expenses. The threshold does not apply to foreign businesses.

**For scale.** At AED 100 per hour, AED 375,000 is 3,750 mix hours in 12 months, from this app alone.

**Questions for your accountant:**

1. Does the licence's condition require registration below the threshold, or is it a standard printed reminder? You need a written answer, ideally from DET or the FTA.
2. A sole establishment is, on secondary sources, the same legal person as you. Does the threshold count all your taxable business, including the other app under the same licence? I think so, but have not verified it. Do zero-rated exports to customers abroad count? (General knowledge says yes; not verified today.)
3. If registered or required: is AED 100 inclusive (AED 95.24 to you and AED 4.76 to the FTA), with a tax invoice showing the VAT? "No VAT on invoices" would not survive that.
4. Is displayed pricing without VAT lawful while unregistered, given the licence wording?
5. Do you need a VAT number on the footer and invoices if registered?

**Abroad, "no VAT" fails sooner, because many countries set no threshold for a foreign seller to consumers:**

| From the first consumer sale | Threshold first |
|---|---|
| EU ([non-Union OSS](https://vat-one-stop-shop.ec.europa.eu/one-stop-shop/register-oss_en), one registration in a member state of your choice, then each customer's rate of 17 to 27%), UK ([Notice 700/1](https://www.gov.uk/government/publications/vat-notice-7001-should-i-be-registered-for-vat/vat-notice-7001-should-i-be-registered-for-vat), register within 30 days), Saudi Arabia, Bahrain, Oman, Turkey, India, Mexico, South Korea | Norway NOK 50,000; Australia A$75,000; New Zealand NZ$60,000; Canada C$30,000; Japan JPY 10 million; Singapore S$1 million and S$100,000; South Africa R2.3 million; Switzerland CHF 100,000 of worldwide turnover, so your UAE sales count, plus a Swiss representative; US states about US$100,000 each |

Several of those rest on secondary sources. Your accountant should confirm before relying on any.

**The options:**

- **Register where needed.** [Stripe Tax](https://stripe.com/tax/pricing) calculates at 0.5% or AED 2 per transaction, with no filing. Its Complete plan starts at AED 330 a month on a one-year contract, and handles EU OSS itself.
- **Block no-threshold countries** until registered. Simple, and not quite "worldwide".
- **Merchant of record.** Paddle and Lemon Squeezy publish 5% plus 50 cents and take the tax role (about AED 6.84 on AED 100). This may make the UAE worse: a foreign seller of record has no UAE threshold, so your UAE buyers would likely pay VAT (my inference). Stripe's own version does not list the UAE. Each must also accept the service, and rights in uploads are the likely problem.

## 6. Code changes needed to make the documents true (engineering)

**Blocks publication.** Checked against `main` at 3467ec9 on 5 November 2026. Nothing in `src/` was touched by me.

| # | Change | Document clause | Status |
|---|---|---|---|
| 1 | Ticks per job and the evidence record | Terms 6.1, 6.4 | Done |
| 2 | Rewrite `RIGHTS_STATEMENT` | Terms 6.2, 6.3 | Done |
| 3 | Terms and Privacy acceptance at **sign-up**, an unticked box beside clear links, version stored; nothing on the homepage (DJAI-130). `TERMS_STATEMENT` is ticked per order today, because there are no accounts. A new Terms version needs a fresh tick before the next job | Terms 1.2, 19 | Not done. Needs row 4 |
| 4 | Accounts with Apple, Google and email. Tie jobs to accounts | Terms 3.3, 5; Privacy 2, 7 | Not done (`/api/me/mixes` returns 401) |
| 5 | Account deletion in settings | Terms 5.2; Privacy 5 | Not done |
| 6 | Takedown intake, case log, strikes, and an **admin action that stops a job, deletes its audio and disables its link** | Copyright 5; Terms 4.2, 12.2, 13.1 | Form, log, strikes and hold are built. Counter-notice and telling the user are manual. **The admin action is not built:** `stop_job` is reached only by withdrawal and the 96-hour timer. Those promises have no code path today |
| 7 | Withdrawal (5.3): tick box and its log; function open until the right is lost, not only until delivery (`withdraw` refuses after delivery); a log of the first download or stream, which `download()` does not record; durable-medium receipt with date and time; refund | Terms 10.10 | Function, two steps and void are built. The rest is not |
| 8 | **Order confirmation by email before the job starts**, carrying the tick text | Terms 10.10; 5.3 | Not done. `mail.py` sends only the "ready" email |
| 9 | Record timers | Privacy 4 | Done |
| 10 | Stripe: charge the delivered amount, voids, refunds, refund blocked on a sanctions match | Terms 10.2 to 10.6 | Not done |
| 11 | Invoices and footer: `SELLER = "DJAI Mix"` must become the Operator with address and licence. `djai-mix-*.mp3` file name. Footer with operator details and links. Arabic invoice | Terms 1.1, 18.4 | Not done |
| 12 | LRCLIB User-Agent: add the app name and a contact | Tidy | Name only, `djai-engine lean` |
| 13 | Merged into row 20 | | |
| 14 | MVSEP: Terms 9.5 and Privacy 3 now say we never send audio out (DJAI-110). Remove the switch, or keep it off | Terms 9.5 | Off by default. Removing it is safer |
| 15 | MC shouts dropped from Terms (DJAI-155) | Terms 2.3 | Done in the documents. Nothing in the web code |
| 16 | Job link after deletion shows status and invoice without name or email | Terms 3.3; Privacy 7 | Done |
| 17 | Order button: "Create mix" must read "Order with obligation to pay" or equal, once payment is live. Otherwise a consumer is not bound | Terms 10; 5.3 | Not done |
| 18 | Arabic Terms | Terms 18.4, 21.6 | Not done |
| 19 | Legal hold | Terms 9.7 | Done. Row 23 must respect it |
| 20 | Store and chart-song wording removed from the product | Terms 3.1, 3.5 | Done: no hits for it in `src/djai/lean/web/` |
| 21 | Maximum job age | Terms 9.4; Privacy 4 | Done (96 h) |
| 22 | Log and answer UK complaints | Privacy 8 | Mailbox and dated log for now |
| 23 | **Delete at render (DJAI-157).** In `jobs.py`, after the render and `_check_quality`: delete `uploads/`, `songs/`, `work/` and the rest of `out/` except the mix and the kept reports, for done and held jobs alike. Respect `legal_hold`. Retry through `cleanup_expired`, marking separately that sources are gone. Change the line in `static/index.html` to say the mix is deleted and the songs were deleted when it was rendered | Terms 9.1, 9.3; Privacy 4; Copyright 1 | **Not on `main`.** The ledger (DJAI-157, on branch `claude/engine-plan-20261105`) says it is being built. These statements are false until then |
| 24 | **Failed, withdrawn, stopped, declined: delete at once.** `jobs.py` sets `expires_at` to 24 hours ahead on failure and on decline; set it to now. Failures today keep songs 24 hours | Terms 9.1, 9.3 | Not done |
| 25 | Sanctions (5.5): country gate at sign-up, Radar rules, per-order name check with stored result, the two confirmations in Terms 4.4 | Terms 4.4; Privacy 2, 4 | Not done. Privacy already describes it |
| 26 | Age box shows the real number where known (5.4). Today it shows the higher-of wording only, which stays true | Terms 4.1 | Optional |
| 27 | Stale text outside `docs/legal`: `deploy/README.md` still says 48 h in three places; `docs/CHECKLIST.md` says 48 h and that code says it; the `retention.py` docstring says failed jobs follow the same clock | | Not mine to edit in this branch |

`TERMS_VERSION` stays `2026-11-05`, because no customer has accepted an earlier version. Bump it, with the first line of `TERMS.md`, at any change after you publish.

## 7. What was checked against the code

Read on `origin/main` 3467ec9, 5 November 2026.

| Statement | Code |
|---|---|
| AED 100 per hour, per minute, nearest minute, 1 min to 8 h, one flat total, one MP3 | `pricing.py`; `jobs.py` `Settings.max_minutes` 480; `app.py` `job_mix`. 8 hours has not been rendered |
| Quote is the maximum; billed on delivered length; example 172 min = AED 286.67 | `pricing.bill_delivered`; `invoices.finalize` |
| Failed or declined job: invoice void, nothing owed | `jobs.py`; `invoices.void` |
| Held for review, a person may listen, declined and deleted if undecided 24 hours after the hold | `jobs.py` `_check_quality`; `retention.cleanup_expired` |
| Mix deleted 24 h after the link is emailed; held up to 72 h if it cannot be sent, then void; task every 600 s, retries; strays swept at 24 h | `retention.py`, `mail.py`, `Settings` |
| **Songs and stems deleted at render; failed and declined jobs deleted at once** | **Not in code: rows 23, 24** |
| What stays: `job.json`, `set_plan.json`, `mix_report.json`, invoice, `attestation.json` | `retention.KEPT_IN_JOB`, `KEPT_IN_OUT` |
| Order record contents include typed request and file names | `jobs.py` `submit`, `build_tracklist` |
| No lyrics in kept reports | `jobs.py` `park_lyric_text`, `review_from_critique` |
| Per-job storage, nothing shared | `jobs.py` header |
| LRCLIB gets tags' title and artist plus duration; nothing without a title | `lyrics_ref.py` |
| Models run locally; MVSEP off unless opted in | `grid.py`, `lyrics.py`, `analyze.py`, `mvsep.api_key` |
| No cookies; one local-storage key; no analytics. **So no `COOKIES.md`**. Revisit if you embed Stripe.js or add analytics | `static/index.html`, `app.py` |
| Keyed IP hash, not served; job link shows no name or email | `retention.ip_hash`; `jobs.get` |

Not provable from code: HTTPS, backups, log retention. Those are host settings (step 9).

## 8. Why these clauses

**Law and venue: DIFC law and DIFC Courts, with consumer carve-outs and no forced arbitration.**

| Option | For | Against | Verdict |
|---|---|---|---|
| DIFC Courts | English language, common-law style. The Courts hear any civil or commercial claim where the parties agree in writing by "specific, clear and express" provisions, and their published clause is used verbatim in Terms 20.3. Small Claims Tribunal up to AED 500,000 | Parties must opt in clearly. A judgment travels less easily abroad than an award. Whether a consumer's click meets the test is untested in what I read, which is one reason consumers get a home-court option | **Chosen** |
| ADGM Courts | English common law applied directly. Opt-in with no ADGM connection allowed | No clear small-claims route in what I read | Fair alternative |
| UAE onshore courts | Natural forum for a mainland licence, and UAE law applies anyway to UAE consumers | Arabic proceedings, unfamiliar to foreign users | Not chosen; stays available to UAE consumers under 20.4 |
| Arbitration (DIAC, ICC) | New York Convention makes awards portable, useful for a large B2B debt | Costs exceed a small claim. Forced consumer arbitration is on the EU's grey list, and in the UK is automatically unfair for claims up to GBP 5,000 | Not for consumers |
| US AAA with class waiver | *Concepcion* protects class waivers in arbitration | You pay arbitrators; mass filings are expensive. Labels and publishers are not bound by it | Not at launch. Terms 20.5 has a class waiver "where the law allows", which is weak without arbitration |

If you want US arbitration later, it needs a US-only clause; a 30-day opt-out; a small-claims carve-out; hearings near the consumer; a *McGill* carve-out; and AAA registry submission. The AAA says the consumer pays at most US$225.

**Opt-outs.** None needed, because no consumer is forced to arbitrate. The choice of law tells consumers plainly that home-country mandatory rules still apply (*VKI v Amazon*, C-191/15).

**Age.** Section 5.4. A binding warranty and an indemnity from a minor are close to worthless. No ID checks, since holding ID documents would create more risk than it removes.

**Evidence period: 6 years.**

| Place | Period | Source |
|---|---|---|
| US copyright | 3 years from accrual. Under the discovery rule, a timely claim can reach older infringements (*Warner Chappell v. Nealy*) | 17 USC 507(b) |
| UK tort, including copyright, and contract | 6 years | Limitation Act 1980 ss.2, 5 |
| Germany | 3 years from year-end after knowledge; 10-year long-stop | BGB 195, 199 |
| UAE | Tort: 3 years from knowledge, 15-year long-stop, as reported, and one source conflicts. General: 15 years | Law-firm notes only |

Six years matches the ordinary period in the UK and is longer than the US and German ones. The UAE's reported general period is longer, at 15 years, so it does not cover every UAE, long-stop or discovery-rule claim, and you accept that gap. Ten or fifteen years for an order of a few hundred dirhams would be hard to defend under GDPR Art. 5(1)(e). Invoices use 7 years: UAE firm notes report 5 years for VAT records and 7 for corporate tax.

**Indemnity and caps.** Full indemnity from business customers. From consumers, only for their fault and only as far as local law allows. Cap: the greater of 12 months' payments or US$100, for business customers and for consumers outside the EU, EEA, UK and UAE. Consumers in those regions get a foreseeable-loss clause instead (17.4). Pursuing a consumer for the indemnity means suing in their home court (Terms 20.4), which will rarely be worth doing.

**Terms changes per job.** UAE rules treat unilateral amendment as detrimental, and EU Annex 1(j) dislikes it. So a new version binds only jobs placed after accepting it, and clause 19.1 lists the reasons in full.

**Market comparison.** I read Moises and LALAL.AI for structure only, and copied no text. Ours follows the Moises structure and adds per-job attestation, an evidence record, no public performance, and regional carve-outs.

## 9. Top residual risks you accept

1. **The terms do not bind labels or publishers.** A rights holder can sue you directly. On my reading no safe harbour covers generated stems and mixes, because your servers make the copies and your engine chooses the cuts. US statutory damages run to US$150,000 per work if willful. No case on this exact service was found; absence of a case is not safety.
2. **UAE criminal exposure, personally.** Copyright law Art. 39 carries imprisonment and fines, and multiplies the penalty by the number of works infringed, and I found no safe harbour in the unofficial translation.
3. **Personal liability.** As a sole establishment, on secondary sources, nothing stands between a civil judgment and your own assets or your other app. Section 1.
4. **Your own records can be used against you.** The order record holds chart-song titles for 6 years. The fingerprints prove which file passed through. The engine fetches lyrics by title, and a person may listen to a held mix. A claimant will call this knowledge. The evidence record protects you against the uploader and exposes you to everyone else.
5. **The indemnity may not pay.** Individuals rarely have the money, and consumer law may cut it back.
6. **No lawyer has checked any of this.** Clauses could fail where I relied on law-firm summaries or unofficial translations, especially UAE law.
7. **Payment and hosting can stop first.** Stripe's list reaches services that facilitate infringement. If it refuses or closes the account, there is no card route on the web.
8. **A worldwide launch multiplies duties you may miss.** Section 5 is what I could check. It is not every country's law, and a launch before the hard blockers is a choice to accept that risk.
9. **A representative is an address, not a shield.** Regulators can reach you through it, and a firm can quit, which leaves the blank open again.
10. **Your written notes are evidence.** The ledger says "for stores such as Zara", and these notes record launching with commercial recordings as a known choice. A claimant would use them to argue willfulness.

## 10. Basis and limits

**Method.** `founderos:legal-and-incorporation` for scope and its warnings; `anthropic-skills:deep-research` for the method, with five research agents on 5 November 2026. I wrote the pack from their notes rather than through its report-writer step, and I read the DMCA and FTA sources myself. That skill's standard advice is to confirm with a lawyer; you have decided not to (DJAI-105), so read the risks accordingly. Pages were mostly read through a summarising tool, so check any exact quote before relying on it.

**Primary sources opened 5 November.** 37 CFR 201.38; Copyright Office FAQ, directory and fee pages; FTA registration page; CRD consolidated text (27 Sept 2026), Dir. 2023/2673, Commission Guidance C/2021/9320, C-641/19; DSA and GDPR text; EDPB Guidelines 3/2018; UK CCRs 2013, UK GDPR Art. 27, DPA s.164A, Data Protection Charges Regs, VAT Notice 700/1; CPPA; EOCN; OFAC; Stripe Radar and tax pricing pages; provider price pages.

**Not verified, or secondary only.** ico.org.uk (403). Sole-establishment liability (consultancies only; no DET page found). DET fee schedule. California, Illinois and Nebraska official code sites (mirrors used). Connecticut's sensitive-data definition. Art. 5n of Reg. 833/2014 (Commission FAQ only). Tax rules in Saudi Arabia, Bahrain, Oman, Turkey, India, Mexico, Korea and Australia (snippets or secondary). Several age rows in 5.4. Whether the Copyright Office's form accepts a non-US address. Stripe's UAE page (empty today). The EU Digital Omnibus's effect on GDPR: pending when last reported, status today not confirmed. National transposition of Art. 11a and its translated labels. Not priced: translator, accountant, insurance, a virtual number, third-party DMCA agents.

**From earlier work, not reopened.** UAE copyright translation by AGIP; *Cox*, *EMI v. MP3tunes*, *Berman*; Dir. 93/13; Rome I; DIFC opt-in clause; Moises and LALAL.AI terms; Apple and Google rules. `LEGAL-BRIEF.md` and `RED-TEAM.md` are dated records. Where they differ from this file, this file is the later reading.

**Refused my tools before and still unread officially.** uaelegislation.gov.ae, so UAE copyright, PDPL and media law are from translations and firm notes. UAE consumer rules come from Afridi & Angell and CMS notes. Treat UAE enforceability of clauses 16 and 17 as unknown.

**Not researched.** Every other national consumer law; the EU Geo-blocking Regulation's effect on a non-EU seller; Kuwait and Qatar VAT; UK Equality Act duties; other app stores.

**Assumptions.** A web-only launch with no app stores; a host configured as step 9; no fingerprinting. If you add fingerprinting, Copyright Policy section 1 must change, and running it without acting on matches may worsen your position.
