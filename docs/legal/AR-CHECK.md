# Arabic text check (B1)

8 November 2026. The Arabic Terms of Service, Privacy Policy and Copyright Policy (`TERMS.ar.md`, `PRIVACY.ar.md`, `COPYRIGHT.ar.md`) are the binding text: Terms 21.6 says the Arabic prevails. This file records how they were checked against the English and every difference found. No lawyer has reviewed the Arabic.

## Method

1. **Translation.** Each document was translated from the final English on `main` into formal UAE legal Arabic, one agent per document, with one shared glossary. The English is the text after PRs #186, #215 and #216, plus this PR's correction of Privacy sections 2, 4 and 11, which now say no session recordings are made. Legal terms come from the official Arabic texts on uaelegislation.gov.ae, read in a browser on 8 November 2026: Federal Decree-Law 45/2021 (personal data), 38/2021 (copyright), 25/2025 (civil transactions), Federal Law 15/2020 and Cabinet Resolution 66/2023 (consumer protection), Federal Decree-Law 14/2023 (modern technology-based trade). Examples: المتحكم، المعالج، صاحب البيانات، مكتب الإمارات للبيانات (PDPL Art 1); النسخ including «التخزين الإلكتروني الدائم أو الوقتي»، فنانو الأداء، منتج التسجيلات الصوتية، الحقوق الأدبية، ترخيص غير استئثاري (Copyright Arts 1, 9, 16 to 18); الغش، الخطأ الجسيم، ضمان الضرر (Civil Transactions Arts 246, 334); المستهلك، المزود، الإعلان المضلل (Consumer Protection Art 1).
2. **Structure.** A script compared each Arabic file with its English line by line: line count, headings and clause numbers, sub-clause letters ((a) is (أ) and so on), table columns, lists, comment lines, every number and amount, every Latin token (emails, phone, licence number, product and company names) and the bracketed placeholders the app fills. All three pass. The one intended difference is the Version line: 2026-11-08 in the Arabic, because the English line moves to 2026-11-08 in PR #214 and the Arabic translates that text.
3. **Blind back-translation.** For each document a different agent, which had not written the Arabic, translated it back into literal English before opening the English. It then compared the two clause by clause and table cell by table cell, fixed every drift in the Arabic, and aligned shared terms across the three documents. The back-translations stay outside the repository.
4. **Second look.** Renderings the back-translators judged to be style were rechecked; two in the Terms were changed (below).

## Result

10 drifts found and fixed, plus 3 cross-document term alignments. No drift changed a number, period, amount, party or negation. The most serious: Privacy 10 narrowed "marketing" to promotional campaigns; Terms 3.1, 7.4 and 8.1 narrowed "stream" to streaming over the internet; Copyright 6 turned "in 10 business days" into "after 10 business days".

## Terms of Service

Method: blind back-translation (back-TERMS.md), then clause-by-clause comparison of all 345 lines (every heading, clause, sub-clause, table cell and bullet), then fixes, then the structure script (check_terms.py: line count, kinds, comment lines, numbers, Latin tokens, bold, cross-refs) which passes.

#### Drifts

| Section | English | Arabic as it was (back-translated) | Drift | Fix (Arabic now says, back-translated) |
|---|---|---|---|---|
| Summary, last bullet | "your rights under UAE consumer law" | "your rights under the UAE consumer protection laws (plural)" | Singular law became plural laws (and "protection" added) | "your rights under the UAE consumer protection law" |
| 1.4 | "including a company, a venue, a store, an agency, and a DJ or producer working professionally" | "including the company, the event venue, the store, the agency, the DJ or the music producer..." | Indefinite list became definite ("the company"), which reads as particular entities | "including a company, an event venue, a store, an agency, a DJ, or the music producer working professionally" |

Judged style or acceptable rendering, not changed: "venue" rendered "event venue" throughout (consistent in 8.2, heading 8, 1.4, summary); "stream" rendered "stream over the internet" (3.1, 7.4, 8.1); "unfair" rendered "arbitrary" (تعسفي, 21.1, the UAE law term); 18.3 heading "Elsewhere" rendered "Outside the UAE" (same content as the clause); "offer" rendered "display" (3.1, list of acts we do not do). The last two are the only ones a lawyer might want to tighten; neither widens or narrows an obligation.

#### Consistency changes (step 4)

- sign-up record: Terms said «سجل التسجيل» (9.6(أ)); Privacy uses «سجل إنشاء الحساب». Terms now «سجل إنشاء الحساب».
- catalogue: Terms said «كتالوج» (3 places); Privacy and Copyright both use «فهرس». Terms now «فهرس».
- Already matching, no change: evidence record (سجل الإثبات), order record (سجل الطلب), deletion log (سجل الحذف), block list (قائمة الحظر), repeat infringer (المتعدّي المتكرر), the Terms (الشروط), Copyright Policy, Privacy Policy, job (مهمة), mix, stems (المسارات المنفصلة), download link, Audio deletion rule, held mix (المكس المعلّق للمراجعة), the Operator (المشغّل), the App, the Service, consumer, business customer, render (إخراج), payment page (صفحة الدفع), «عملية آلية» for the retry task. Not used in the Terms: strike (إنذار is used in Privacy and Copyright), Privacy Officer.

#### Checked, no drift

Whole document checked: title and intro, summary bullets 1-8, 1 to 22 (all sub-clauses, the 2.2 table, 6.2(أ) to (و), 9.6(أ) to (د), 22.2(أ) to (ط)). Numbers, periods (24 h, 72 h, 96 h, 10 min, 14 and 30 days, 2 years, 12 months), amounts (99, 297.00, 283.80, 400), cross-references, the four HTML comment pairs, and the law titles in 18.2 agree with the English. The law titles in 18.2 were compared with the English and BRIEF forms; I did not re-read the law files for them.

#### Changed on the second look (the back-translator had judged them style)

| Section | English | Arabic as it was (back-translated) | Drift | Fix |
|---|---|---|---|---|
| 3.1, 7.4, 8.1 | "stream" | "stream over the internet" | Narrows the act: streaming by other means would fall outside the prohibition | «بثًّا تدفقيًّا» (streaming), no medium named |
| 18.3 heading | "Elsewhere." | "Outside the UAE." | Restates the clause differently from the English heading | «الدول الأخرى.» (other countries) |

## Privacy Policy

Method: blind back-translation (back-PRIVACY.md), then clause-by-clause and cell-by-cell comparison with the English, all 13 sections. Law citations checked against the official Arabic (laws-1972.txt, laws-4011.txt, laws-2150.txt). check_privacy.py: OK (line count, structure, numbers, tokens). Line structure unchanged (162 lines).

Skills applied: legal:compliance-check (legal basis per processing row, Art 4/6/15/23/24 PDPL, retention and transfer logic), agentic-council:advocate-i18n-review (Arabic term consistency across the three documents, Western digits, Latin tokens, bracketed placeholders).

#### Drifts found and fixed (3)

| Section | English | Arabic as it was (back-translated) | Drift | Fix (Arabic now says, back-translated) |
|---|---|---|---|---|
| 10 Marketing (line 141) | "We send marketing only if you have agreed to it" | "We do not send you messages or communications about promotional or marketing campaigns unless you agreed" | Scope narrowed: English covers all marketing; Arabic covered only messages/communications about campaigns (wording lifted from Art 6(4) of the e-commerce law, which the English does not use) | "We do not send you marketing materials unless you agreed" |
| 1 Who we are (line 8) | "E Trader licence no. 1633275 (Dubai DET)" | "licence no. 1633275 issued by the Dubai Department of Economy and Tourism (Dubai DET)" | Added an assertion ("issued by"); English only has a parenthetical; also differed from TERMS.ar.md, which has the plain parenthetical | "licence no. 1633275 (Department of Economy and Tourism in Dubai, Dubai DET)" |
| 5 Deleting your account (line 103) | "we want you to know it before you order" | "before you submit your request/order" (طلبك: the same word is used in this document for both "order" and "request", and the sentence is about an erasure request) | Ambiguous: could read as "before you submit your erasure request", changing the meaning | "before you submit a mix order" |

#### Consistency changes (step 4)

- Terms: «شروطنا» (3 places: sign-up record row, "proof you accepted our Terms" row, Audio deletion rule cross-reference in section 4) changed to «الشروط», as BRIEF2 and TERMS/COPYRIGHT.
- Operator licence authority: aligned with TERMS.ar.md (دائرة الاقتصاد والسياحة في دبي); Latin "Dubai DET" kept because the English has it and check_privacy.py requires it. TERMS.ar.md dropped the Latin; if the owner wants both identical, one of the two must change.
- Checked and already consistent: strike (إنذار), repeat infringer (المتعدّي المتكرر), Copyright Policy, Privacy Policy, evidence record (سجل الإثبات), order record (سجل الطلب), sign-up record (سجل إنشاء الحساب, now identical to TERMS.ar.md clause 5.3 reference after the other agent's edit; I briefly changed it to سجل التسجيل and reverted), job (المهمة), mix, stems, download link, Audio deletion rule, held mix, block list, Operator (المشغّل), App, Service, Privacy Officer, render (إخراج). Consumer, business customer: not used in PRIVACY.

#### Checked, no drift

Version line (only allowed difference), 1 (rest), 2 (all 19 table rows and the paragraphs after the table, including legal-basis quotations Art 4(3), 4(9), 4(10), Art 6, automated decisions), 3 (all 11 rows and the two notes), 4 (all 23 rows and numbers: 96 h, 24 h, 72 h, 6 years, 2 years, 10 min, 7 years, 30 days, 12 months; Civil Transactions Art 258 matches "3 years from knowledge of the harm"; "آلية إخفاء البيانات" is the PDPL's own term for pseudonymisation, so "pseudonymised" is correct), 5 (Art 15(3)(ب),(ج)), 6 (Art 23(1)(أ),(ب),(د) verified), 7 (all nine bullets), 8 (Arts 13-18 and 24), 9, 11, 12, 13. HTML comment lines, placeholders and Latin tokens identical.

#### Not settled / notes

- "نا" (first-person pronoun) in section 1 for "us" is stylistically unusual but not a drift.
- Dual forms («إصدارا»، «متحكمان») fit the content (Terms + policy; Apple + Google) and are not drifts.

## Copyright Policy

Method: blind back-translation first (back-COPYRIGHT.md), then clause-by-clause comparison with the English. Skills applied: legal:compliance-check, agentic-council:advocate-i18n-review (RTL/locale review is not in scope for a policy text; used for consistency of term rendering, Western digits, Latin tokens, bidi-safe line structure). Laws checked: Civil Transactions Law Art 246 (laws-4011) and Copyright Law Art 35 (laws-1534).

| Section | English | Arabic as it was (back-translated) | Drift | Fix (Arabic now says, back-translated) |
|---|---|---|---|---|
| 6, para after list | "tell them we will restore the material **in** 10 business days" | "we will restore the materials **after** 10 working days" | "in" is ambiguous (within / after); "after" resolved the ambiguity and read as a fixed waiting period, against BRIEF rule 3 | "we will restore the materials **in** 10 working days" (same ambiguity as English) |
| 1 | "they hold the rights for the service they chose" | "he owns the **necessary** rights for the service he chose" | added word "necessary" (اللازمة), slightly widens what the user confirms | "he owns the rights for the service he chose" |
| 9 | "to bring or defend a claim" | "to bring a claim or **defend in** it" (الدفاع فيها) | wording differs from the PDPL formula used in TERMS and PRIVACY ("الدفاع عنها"); no change of effect but inconsistent legal term | "to bring a claim or defend it" (الدفاع عنها) |

Total: 3 drifts, all fixed. All are minor; no change of number, period, party, negation or cross-reference was found.

#### Consistency changes (step 4)
Compared against TERMS.ar.md and PRIVACY.ar.md and BRIEF2. Only change: "defend a claim" wording in section 9 (above). Already consistent, no change: strike إنذار; repeat infringer المتعدّون المتكررون; Terms الشروط; Copyright Policy (this document's title «سياسة حقوق المؤلف», same as TERMS/PRIVACY); Privacy Policy سياسة الخصوصية; evidence record سجل الإثبات; order record سجل الطلب; job المهمة; mix المكس (see "Terminology: mix" below); stems المسارات المنفصلة (Stems); download link رابط التنزيل; Audio deletion rule قاعدة حذف الملفات الصوتية; block list قائمة الحظر; the Operator المشغّل; the App التطبيق; the Service الخدمة; render إخراج; "identical file" المطابق في المهام اللاحقة (shared with TERMS). Not present in this document: sign-up record, held mix, consumer, business customer, Privacy Officer.

#### Checked, no drift
Title and version line (only allowed 11-08 difference); intro paragraph; 1 (other than above); 2 (OPERATOR comment lines identical, address, email, phone); 3 (items 1-6 and closing sentence); 4 (list and closing sentence); 5; 6 (items 1-4, 10 and 14 business-day bounds, court-action exception, deletion paragraph); 7 (Art 246 text uses the law's own "ضمان الضرر"; Art 512(f)); 8.1 to 8.5 (three strikes, 12 months, 8.5 cross-reference to clause 10); 9 (Art 35, sections 5 and 6); 10. Line count 86 = 86, heading/list/quote/comment structure and numbers match (check_privacy.py; its only output is the intentional "Dubai" to دبي transliteration, lines 18 and 58).

Notes: "physical signature" is rendered «الخطي» (handwritten), judged equivalent. Not checked: official Arabic title of the US Copyright Act (no UAE-law source; rendered literally as «قانون حق المؤلف الأمريكي», same in both occurrences).

## Open points

- **Ministry name, settled.** «وزارة الاقتصاد والسياحة», as the ministry's own site titles itself (moet.gov.ae/ar, read 8 November 2026; moec.gov.ae redirects there). The Consumer Protection Law of 2020 still says «وزارة الاقتصاد», the name at the time.
- **Licence wording, settled.** From the owner's licence, used in all three documents: licence type «رخصة تاجر (مهنية)» (E Trader (Professional) License), trade name «كوتس دن للتكنولوجيا» (Quotesdone Technologies, kept in Latin in brackets so it matches the English and the invoice), legal form «مؤسسة فردية», issuer «دائرة الاقتصاد والسياحة في دبي», licence no. 1633275. Copyright 2's agent block reads «كوتس دن للتكنولوجيا (Quotesdone Technologies)، Sonobolt».
- **Apple clause 22.** Apple feature names stay in English in brackets after the Arabic (Usage Rules, Media Services Terms and Conditions, Family Sharing, Legacy Contacts); the Arabic for Legacy Contacts is coined here.
- **Copyright 1.** The English "the mix when its download period ends, when its download link is cancelled" has no "or"; the Arabic keeps the same list. If the English gains "or", add «أو».
- **US law.** "section 512 of the US Copyright Act" is «المادة 512 من قانون حق المؤلف الأمريكي»; it has no official Arabic title.
- **Version line.** Arabic 2026-11-08; English 2026-11-05 until PR #214 merges. Whichever merges second must leave both on the same date. (Both are now 2026-11-09; see "Terminology: mix".)

## Independent review fixes

| Where | Was | Now | Why |
|---|---|---|---|
| Terms 6.4, 9.6(b); Privacy 2, 4 | «بصمة رقمية مشفّرة بمفتاح» (keyed hash, rendered as "encrypted with a key") | «بصمة رقمية مُولَّدة بمفتاح سري» (generated with a secret key) | A keyed hash is not encryption; "encrypted" implies the IP address can be recovered |
| Privacy 2 | «السلّم الموسيقي» (musical scale) | «المقام الموسيقي» | The Terms use «المقام الموسيقي» for the musical key; one word for one thing |
| English Terms 1.1, Privacy 1, footer, PDPL record | "E Trader licence no. 1633275 (Dubai DET)" | "E Trader (Professional) licence no. 1633275 (Dubai DET)" | The licence type exactly as on the licence, matching «رخصة تاجر (مهنية)» |

## Terminology: mix (9 November 2026)

The owner chose «مكس» (plural «مكسات») for a DJ mix, in place of "mazij" and its plural (Arabic for "mixture"; written in Latin letters here so that a search for the old word finds nothing). It applies to every Arabic text of Sonobolt. The three Arabic documents, their copies in `site-v3/src/legal/`, and the Arabic strings in `statements.py`, `mail.py`, `invoices.py` and `pricing.py` now use it.

- **Method.** Replaced by morphology, not by substring: the stem changes and prefixes and suffixes stay (the definite article, و/ب/ل, the possessive ك and ي, the plural). The accusative indefinite, which was written with the old stem, is now «مكسًا» in the Terms and «مكساً» in the Privacy Policy (each file keeps the tanwin style it already used). Mix is masculine in both words, so no adjective or pronoun changed.
- **Gloss dropped.** the old term followed by «(الميكس)» in Terms (intro), Privacy 2 and Copyright 1 was a gloss for the old word. It is now «المكس الموسيقي», because «الميكس» only repeated the new term.
- **Version.** The wording of the order-page statements changed (the rights statement and the delivery statement), so under the rule in `statements.py` `TERMS_VERSION` moves to 2026-11-09, and the Version line of the Terms, Privacy Policy and Copyright Policy (English and Arabic, here and in `site-v3/src/legal/`) moves with it. The English wording is unchanged. Accounts that accepted 2026-11-08 are asked to accept again, as designed (A9). The order records keep the hash of the words that were on screen at the time.
- **Checked.** No form of the old word remains in these files; the structure check (line count, clause numbers, Latin tokens) is unchanged by the replacement.

## Hosting and pricing wording (9 November 2026)

The Arabic Terms (summary, 2.1, 2.4, 3.1, 6.6(د), 10.1, 10.2, 10.4, 10.5, 10.7, 10.10, 15.2) and Privacy Policy (sections 2, 3, 4, 6, 7, 11) changed with the English for the Azure hosting, the processors, the length estimate and the card hold. The new Arabic was written from the final English; each file keeps its own tanwin style (fathatan before the alif in the Terms, after it in the Privacy Policy); the word for a mix is «مكس».

- **Method.** A different agent, which had not written the Arabic, translated every changed passage back into literal English before opening the English diff, then compared the two. It also checked terminology, tanwin style, every number and Latin token, and that the Arabic and English files have the same number of lines (346 and 169).
- **Result.** No drift in numbers, amounts, periods, parties or conditions (165.00, 181.50, 160.05 and 21.45 recomputed). Seven wording points, all fixed: «ليس خصمًا» became «ليس تحصيلًا» (a hold is not a charge); the hold «يُبقي ذلك المبلغ محجوزًا على بطاقتك»; the antecedent of "the most you can pay" is now «المبلغ المحجوز»; «مضافًا إليه 10%» agrees with «درهم»; tempo is «سرعة الإيقاع» in 2.4; the malware sentence in Privacy 7 reads «وإذا اشتُبه في ملف أو تعذّر فحصه» (an old error in a changed line); «ميزتَي إصدارات الملفات واللقطات» in Privacy 7.
- **Terms of the trade.** Hold on a card: «حجز» / «المبلغ المحجوز»; release: «الإفراج عن»; charge: «تحصيل» / «نتقاضى». A mix held for review keeps «تعليق», so the two holds stay apart.
- **Not done.** No lawyer has reviewed the Arabic.

## Stream-only and licensed download (3 December 2026)

The English Terms (clauses 2.1, 3.3, 5.5, 6.6(d), 6.10 new, 7.4, 9 rewritten with 9.2, 9.8, 9.11 to 9.13, 10.5, 10.7, 11, 12.2, 17.2, 17.4), the Copyright Policy (sections 1, 3, 5, 6) and the Privacy Policy (sections 2, 3, 4, 5, 8 and the new rows for a licensed-download request) changed for the stream-only rule (PR #328). The Arabic texts changed with them.

- **Method.** The Arabic was written directly from the final English by the same agent that edited the English, clause by clause, with the glossary above. No blind back-translation was done for this change, so it has had less checking than the earlier ones. Do that before publication.
- **Structure check.** Terms: English and Arabic have 380 lines each and the same sequence of clause numbers (6.10, 9.11, 9.12, 9.13, 2.7 and 10.11 are new in both; 2.2 has a Sonobolt Intros row). Copyright: 88 and 88 lines. Privacy: 170 and 170 lines. The `site-v3/src/legal` copies are the `docs/legal` files without the HTML comment lines. The Version lines are unchanged (2026-11-09) on purpose; they move with `TERMS_VERSION` when the stream-only build ships.
- **New terms.** Stream-only: «البث التدفقي فقط». Licensed Download: «التنزيل المرخّص». Authorisation: «التفويض». Record label: «شركة التسجيلات». Rights holder: «صاحب الحقوق». Circumvention: «التحايل». Dormant account: «الحساب الخامل».
- **Placeholders.** `[OWNER DECISION PENDING]` stays in Latin letters in both languages (Terms 9.13, Privacy sections 4 rows). The claims period for authorisation documents and the dormant-account period are not decided.
- **Not done.** No lawyer has reviewed the Arabic. Terms 21.6 says the Arabic prevails, so the Arabic and English must be fixed together.

## Personal, non-commercial use (3 December 2026)

Owner instruction: the app is for personal, non-commercial use, and the texts must say so. English and Arabic changed together in Terms (summary, intro, 1.4, 3.5, 7.2, clause 8 retitled and 8.1 to 8.3 and 8.5 rewritten, 9.2, 9.11(b) and (e), clause 11), Copyright (section 1) and Privacy (section 3 paragraph). Line counts and clause-number sequences still match (Terms 380, Copyright 88, Privacy 171). Method as for the stream-only change above: Arabic written from the English, no blind back-translation yet. Latin platform names (YouTube, SoundCloud, Mixcloud) stay in Latin. New Arabic terms: «الاستخدام الشخصي غير التجاري» (personal, non-commercial use), «المخرج» (output).

## Back-translation fixes (3 December 2026)

Applied in Terms (Arabic) after the back-translation of the stream-only text: an untrue authorisation is «غير صحيح» (9.11(d), 9.11(f) and the clause 11 item, matching 6.7), not «مزوّر», so the indemnity and revocation cover an authorisation that is genuine but untrue; 9.9 «سنصلح الخلل دون أي رسوم»; 9.8 adds «تسجيل الشاشة», drops «الداخلي»; clause 11 adds «استنساخه» for "rip"; the closure warnings (summary, 9.12, 9.13, 17.2, 17.4) use «إخطار / نُخطرك», because «إنذار» is the strike term in the Copyright and Privacy policies. Still open: «التفويض» against «إذن» for the Authorisation, until the research report gives the term Decree-Law 38/2021 uses.

## Research-report wording (3 December 2026)

Applied from `LEGAL-RESEARCH-2026-12-03.md` (PR #331), English and Arabic together: consumer-law savings wording and proportionality in Terms 1.4, 9.8, 9.9, 9.12, 10.8 to 10.10, 16.1, 16.2, 17.3 and 19.1; new 3.7 (personal use); 9.1 early-deletion valve; 9.2 pre-purchase statement; 9.10 cancellation wording; 9.11(b), (d), (h); 9.12 notice-period and 90-day refund (a business choice, not a legal figure); 9.13 proposal (24 months, 30 days' notice, still `[OWNER DECISION PENDING]`); Copyright sections 6 and 7; Privacy authorisation row. Terms are now 382 lines in both languages. The Authorisation term: the report names no term used by Decree-Law 38/2021 (it says "written permission"), so the Arabic is now «الإذن» with the English "Authorisation" in brackets once, in 9.11(أ); «التفويض» is gone from all three Arabic files. Still true: not blind back-translated for these additions, and no lawyer has reviewed the Arabic.

## Owner decisions: 30-day retention, dormant accounts, no business accounts, single-mode Mix (3 December 2026)

English and Arabic changed together (Terms 369 lines each, same clause-number sequence; Copyright 88; Privacy 171):

- **Retention.** Every output stays streamable for 30 days from when it is ready, then is permanently deleted (summary, 9.1, 9.2, 9.12, Copyright section 1, Privacy rows). 9.12 refunds, on a closure not caused by the customer, the work not delivered plus a pro-rata share for each mix still inside its 30 days (price x days remaining / 30).
- **Dormant accounts (9.13).** No sign-in for 12 months: deleted after an email notice at least 30 days before. `[OWNER DECISION PENDING]` removed from the Terms. The 12 months is the coordinator's decision on the owner's instruction ("a year or as per the standards"), not a figure from the research.
- **No business accounts.** The "business customer" category is gone: 1.4 rewritten (individuals only, natural persons, personal non-commercial use), 4.3, 3.7, old 8.5, old 15.3, old 16.1, old 17.2/17.3, old 20.3 and the business parts of 21.1 removed. Renumbered: 15.3 (was 15.4), 16.1 (was 16.2), 17.2 (was 17.4), 20.3 (was 20.4). The consumer-law savings sentences stay (9.9, 9.12, 17.2).
- **Authorisation documents (Privacy).** Kept while the download right exists, then 6 years after it ends or is revoked. The research report ties no article to 6 years (it calls 6 years a margin); the row cites Civil Transactions Law Article 258 (3-year limitation) and says the 6 years is our choice.
- **Mix.** Single mode, no options: the "Full songs" row and "choose the style/preset" wording are gone; each track plays at most 2 minutes (2.1, 2.2, 3.1, 10.2). Privacy section 2 still lists "preset" among order details; not changed here.
- Still true: not blind back-translated for these changes, and no lawyer has reviewed the Arabic.

## Mix pricing and delivery time (3 December 2026)

Owner decisions: a rate of AED 99 per hour, length estimated from the songs (each at most 2 minutes), price shown before payment = rate x estimated length, the customer never pays more than the price shown, roughly 30 songs make an hour; every mix is ready within 24 hours of payment; an order we cannot take is refused before payment with no charge. English and Arabic changed together in the Terms summary, 9.10, 10.2 (the card hold is now the price shown, with no 10% margin; the worked example is AED 165.00 held, AED 160.05 charged, AED 4.95 released), 10.11 and 17.2. Clause 10.1 is unchanged, so the price-parity test still reads the same sentence. Terms are 369 lines in both languages. Not blind back-translated; no lawyer has reviewed the Arabic.

## Stems service row, "preset" removed (3 December 2026)

Terms 2.2 has a new Stems row (the customer-ordered stems output, stream-only, kept 30 days like a mix); 9.1 and the summary now say "working stems" are deleted at render, and 9.12 lists a stem among the outputs kept 30 days. The 10.2 example is now 50 songs, about 1 hour 40 minutes, AED 165.00. Privacy section 2 no longer lists "preset" among the order details. Terms are 370 lines in both languages, Privacy 171. The Stems row is drafted from the pipeline facts (drums, bass, other, vocals); its price and exact behaviour are not stated in the Terms and need the product owner's confirmation.
