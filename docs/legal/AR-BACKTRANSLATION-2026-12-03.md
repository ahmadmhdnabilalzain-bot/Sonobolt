# Arabic back-translation check, stream-only and licensed download (PR #328)

3 December 2026. Branch `claude/legal-ar-check-20261203`, built on `claude/legal-stream-download-20261203`. No lawyer reviews the Arabic (owner decision DJAI-336), and Terms 21.6 says the Arabic prevails, so this check is the only one the new Arabic gets. The `.ar.md` files are **not** changed here; this report only proposes fixes.

## Method and limits

1. A reader who had not seen the English took the changed Arabic lines from `git diff origin/main -- docs/legal/*.ar.md` and translated them literally into English. This covered Terms 2.1, 2.2 (via the summary bullets), 3.3, 5.5, 6.6(d), 6.10, 7.4, 9.1 to 9.13, 10.5, 10.7, 11 (the prohibited-conduct list), 12.2, 16 (via the 9.11(d) cross-references), 17.2, 17.4 and the summary. It also covered Copyright sections 1, 3, 5, 6 and the stream-only paragraph, and every changed Privacy row.
2. Only then was the back-translation compared with the English of the same PR, clause by clause.
3. This is one reader, working alone. It finds drift in meaning. It is not a legal review, and it does not test whether the Arabic legal terms fit UAE courts. Points about the choice of Arabic legal term are marked "suggestion, unverified".
4. Clauses 2.2, 6.10, 11 and 16.1/16.2 appear in the diff only as the cross-references and list items given above. I did not find any changed Arabic line outside what is listed. Clauses 9.5 to 9.7 and 9.10 are unchanged in this PR and were not checked.

**Difference classes.** *Meaning changed*: a legal risk (scope, discretion, indemnity, period). *Obligation*: the duty is weaker or stronger. *Term*: the same English defined term is rendered in different Arabic words, or one Arabic word covers two English terms. *Style*: no legal effect.

## Result in one view

- **No number, period, party or negation changed.** Checked: 24 hours, 48 hours, 10 minutes, 30 days, 24 months, SHA-256, every clause cross-reference in the list above, and both `[OWNER DECISION PENDING]` placeholders (kept in Latin letters).
- **3 differences that matter** (rows 1, 2, 3): "false" became "forged" in the new indemnity and revocation triggers; "put it right" became "deal with"; the list of banned copying methods in 9.8 lost "screen-record".
- **2 term inconsistencies that matter** (rows 4, 5): one Arabic word (إنذار) means both "strike" and "warning"; the central defined term "Authorisation" is rendered with a word that can mean a delegation of authority rather than permission.
- Everything else is style.

## Differences found

"Back-translated" is the literal English of the Arabic, written before the English was opened.

| # | Clause | Arabic, back-translated | English | Class | Suggested Arabic fix |
|---|---|---|---|---|---|
| 1 | 9.11(d) indemnity trigger; 9.11(f) revocation; Terms 11 list ("submit an Authorisation that is false, altered or incomplete") | "the Authorisation being **forged** or incomplete or withdrawn or exceeded" (مزوّرًا). Same word in 9.11(f) and in the 11 list. | "being **false**, incomplete, withdrawn or exceeded"; "proves **false** or incomplete"; "**false**, altered or incomplete" | **Meaning changed / obligation weaker.** "Forged" needs a counterfeit document. An authorisation that is genuine but untrue in content (it covers other works, or the signatory had no authority) is "false" but not "forged". The indemnity and the revocation right would then not clearly cover it. The warranty in (d) says "genuine" (حقيقي), so the warranty reaches further than the indemnity. Elsewhere the Arabic Terms render "false" differently (6.7 uses a different word), so this is also a term slip. | Replace مزوّرًا with «غير صحيح» (or «كاذبًا أو مزوّرًا») in 9.11(d), 9.11(f) and the Terms 11 list item. For the 11 list use «تفويضًا غير صحيح أو معدَّلًا أو ناقصًا». |
| 2 | 9.9 | "...we will **deal with** the matter (سنعالج الأمر) without any fee as long as we still hold the mix" | "we will **put it right** at no charge while we still hold the mix" | **Obligation weaker (low).** "Deal with" promises attention, not a fix. This is our promise, so a consumer could argue the Arabic is vaguer than the English. Under 21.6 the Arabic is what a court reads. | «وسنصلح الخلل دون أي رسوم ما دمنا لا نزال نحتفظ بالمكس» |
| 3 | 9.8 | "...record, or **reproduce**, **capture**, **eavesdrop on**, **intercept** or copy... including audio-capture programs or stream-ripping programs, or recording by **internal** or analogue loopback, browser or developer tools, network interception, or any automated means" | "record, rip, capture, **screen-record**, tap, intercept or otherwise copy... audio-capture or stream-ripping software, loopback or analogue recording, browser or developer tools..." | **Meaning narrower (low).** "Screen-record" is not named. "Any means" and "record" catch it, so the rule probably still bites, but a named method has dropped out of a clause that exists to name methods. The Arabic also adds "internal" to loopback; "loopback" in the English is not limited to internal. | Add «أو تسجيل الشاشة» after «أو التقاطه»; use «أو التسجيل بالتحويل الداخلي أو الخارجي أو التناظري» or drop «الداخلي». The same gap appears in the Terms 11 list item and the summary, which say «تسجيل... أو التقاطه أو نسخه» and omit "rip". Lower priority. |
| 4 | 9.12, 17.2, 17.4 (and the summary) against Copyright 6/8 and Privacy 4 | "**warn**" is ننذرك / إنذار ("we warn you before closing an account"; "after our warning"; "a warning we sent you") | "warn / warning" | **Term.** The same word إنذار is the glossary term for **strike** in the Copyright and Privacy Policies (e.g. Copyright 8.3 «يُزال الإنذار»; Privacy 4 «سجلات الإنذارات»). In 17.2 «إغلاق حسابك بعد إنذارنا لك» a reader can take it as "after we gave you a strike". Nothing in the English links closure warnings to strikes. | Use a different word for the closure warning: «نُخطرك» / «إخطار» (notice) in 9.12, 17.2 and 17.4. Keep إنذار for strike only. |
| 5 | 9.11 and the whole PR ("Authorisation") | «التفويض» = "authorisation" in the sense of delegating authority (as in a power of attorney) | "Authorisation" = documentary proof of the rights holder's permission | **Term (suggestion, unverified).** In Arabic legal usage تفويض usually means delegating someone to act for you. What the rights holder gives is permission or a licence (إذن / ترخيص). A genuine licence letter could be argued not to be a «تفويض». I did not check how the UAE Copyright Law (Federal Decree-Law 38/2021) words rights-holder permission; the 8 November check cited it, so the word it uses is the one to follow. | Check the word in Decree-Law 38/2021. If it is «إذن», change «التفويض» to «الإذن» (or «الإذن الكتابي») across Terms 9.11, 7.4, 11, Copyright 1 and Privacy 2/4. Otherwise keep and record the reason. |
| 6 | 9.11 intro and 9.11(c) | "in our **absolute** discretion" (وفق تقديرنا المطلق), both places | "at our **sole** discretion" | **Style, no change.** Absolute discretion is the usual Arabic for sole discretion and gives us at least the same freedom. Both places agree. Note for later: 10.8 (unchanged) uses «لتقديرنا» without «المطلق». | none |
| 7 | 9.11(d) warranty | "...you have not altered it and have not **removed** anything from it" (لم تحذف منه شيئًا) | "...have not altered it or **left anything out**" | **Style (low).** "Removed from" is narrower than "left out", but "complete" is warranted in the same sentence, so the gap is covered. | «ولم تُغفل منه شيئًا» |
| 8 | Copyright 1, deletion sentence | "the mix when the user's account is closed or when **it** is otherwise deleted under that clause" | "...the mix when the user's account is closed or **we** otherwise delete it under that clause" | **Style (ambiguity, low).** Dropping "we" leaves «حذفه» open: the account or the mix. Reads as "the mix when the account is closed or otherwise deleted", which is the wrong object. | «والمكس عند إغلاق حساب المستخدم أو عند حذفنا له بطريقة أخرى بموجب ذلك البند» |
| 9 | Copyright 6, last paragraph | "...because audio is deleted under **our** terms (شروطنا)... a new **request** (طلب جديد) under the Terms" | "under our Terms... place a new **order**" | **Term (low).** Two slips the 8 November check had already fixed elsewhere: شروطنا against الشروط (Privacy was aligned), and طلب meaning both "request" and "order" (Privacy 5 was fixed to «طلب مكس»). Here a reader could take "new request" as a new notice. | «بموجب الشروط»; «ويجوز لك تقديم طلب مكس جديد وفقًا للشروط» |
| 10 | 9.11(b) | numbering (1), (2), (3) | (i), (ii), (iii) | **Style.** Arabic keeps Latin-digit numbering inside an Arabic-letter list. | none |
| 11 | 9.11(g), 9.11(c) | "falls due" for "payable"; "not an acknowledgement of lawfulness" | "payable"; "not a statement that your use is lawful" | **Style.** Same effect. | none |
| 12 | Copyright 2 ("section 2"), Copyright 5 ("section 5") | «البند 2», «البند 5» | "section 2", "section 5" | **Style.** The Arabic uses البند for both "section" (Copyright) and "clause" (Terms). Consistent with the earlier check. | none |
| 13 | Prohibited-conduct list in Terms 11 (first new bullet) | "record, or capture or copy the stream or the mix in any form" | "record, rip, capture or otherwise copy" | **Style (low).** "Rip" is not named; see row 3. | covered by row 3 |

### Clauses compared with no difference found

2.1/summary bullets 1 and 2 (stream-only, download by exception, "we must approve it"); intro; 3.3; 5.5; 6.6(d); 6.10 (warranty, repeated each job, serious breach, 6.5/6.7/16); 7.4 (including "stream outside the App" and "within the Authorisation and the rights you hold"); 9.1; 9.2 (the six adjectives of the licence, the list of acts withheld, no DRM, "absence of a barrier is not permission", no backup); 9.3 (24 hours from confirming the order, who decides); 9.4 (10 minutes, 24 hours, 48 hours, no overwrite, no snapshot, SHA-256 log); 9.11 (a), (b) apart from numbering, (c), (e), (h); 9.12 (30 days, "only where 13.2 allows immediate closure"); 9.13 (placeholder and 24 months / 30 days kept); 10.5 (release, refund, "unless a sanctions law forbids"); 10.7; 12.2 ("unless the law prevents"); 17.2; 17.4; Copyright 3 item 3, 5 (stop, disable access including streaming, revoke any licensed download, SHA-256 block list, tell the user unless the law prevents it); Privacy account-details, order-details, licensed-download, Azure, PostHog, final mix, held mix, "cannot make available", licensed-download retention, account-details retention, section 5, section 8 and the analytics paragraph (Accept and Reject given equal weight, DNT and GPC treated as a refusal).

## Does the Arabic say anything the English does not?

No new clause, party, number or exception was found in the Arabic. Rows 1, 2, 3 and 7 narrow or soften the English; none widens it. Row 5 is a word choice that could cut either way.

## Glossary of defined terms (Arabic as chosen)

| English | Arabic | Notes |
|---|---|---|
| Terms / Copyright Policy / Privacy Policy | الشروط / سياسة حقوق المؤلف / سياسة الخصوصية | Copyright 6 still has «شروطنا» (row 9) |
| the Operator; the App; the Service | المشغّل؛ التطبيق؛ الخدمة | consistent |
| mix | المكس (pl. المكسات) | owner decision, 9 November |
| stems | المسارات المنفصلة (Stems) | Latin kept in the summary and in Copyright 1 |
| job / job link | المهمة / الرابط الخاص بمهمتك | |
| stream-only; streaming | البث التدفقي فقط؛ البث التدفقي | «بثًّا تدفقيًّا» in 7.4 and 9.8; no medium named |
| Licensed Download | التنزيل المرخّص | «تنزيل مرخّص» in Copyright and Privacy |
| Authorisation (the document) | التفويض | **see row 5** |
| record label | شركة التسجيلات | |
| rights holder | صاحب الحقوق | |
| Audio deletion rule | قاعدة حذف الملفات الصوتية | |
| deletion log; evidence record; order record; sign-up record; block list | سجل الحذف؛ سجل الإثبات؛ سجل الطلب؛ سجل إنشاء الحساب؛ قائمة الحظر | consistent |
| held mix | المكس المعلّق للمراجعة | «تعليق» is used only for a held mix |
| the hold on your card; release | المبلغ المحجوز؛ الإفراج عن | «تحصيل» for charge |
| circumvention | التحايل | heading idea only; 9.8 body uses the list of methods |
| dormant account | الحساب الخامل | |
| sole discretion | وفق تقديرنا المطلق | absolute discretion; row 6 |
| indemnify | تتعهد بتعويضنا | «التعويض» is compensation for loss; no "hold harmless" wording in either language |
| warn / warning (closure) | ننذرك / إنذار | **clashes with strike, row 4** |
| strike | الإنذار | Copyright and Privacy |
| request; order | طلب; طلب | same word for both (row 9) |
| business customer; consumer | العميل التجاري؛ المستهلك | |
| revoke / revocable | إلغاء / قابل للإلغاء | consistent |
| false (information, authorisation) | كاذب / مزوّر | **inconsistent, row 1** |
| licence | ترخيص | |

## What to do before the Arabic is relied on

1. Fix rows 1, 2, 3 and 4 in Arabic (a few words each). They are the only ones with a legal effect on the clauses this PR adds.
2. Decide row 5 by looking at the word the UAE Copyright Law uses for rights-holder permission.
3. Rows 7 to 9 are cheap and improve consistency. Rows 6, 10 to 13 need no action.
4. The `site-v3/src/legal/*.ar.md` copies must change together with `docs/legal`.
5. Both `[OWNER DECISION PENDING]` items (claims period, dormant-account period) are still open in both languages. This check does not cover them.

This was one reader's back-translation, not a legal opinion. "Implemented" here means the report exists; the fixes are proposed, not made.
