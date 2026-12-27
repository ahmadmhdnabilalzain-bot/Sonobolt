# Listening check by Google: draft wording (English and Arabic)

**Draft of 22 December 2026. Not published. Not legal advice. Sending stays off.** It covers what must change before any customer audio goes to Google's Gemini API (ledger DJAI-472). Nothing here changes a live page or a switch. Every legal point is marked **[L]** = for the lawyer.

## 0. Read this first

1. **Two points in Google's own terms may block this. Settle them before editing any page. [L]**
   - The [Gemini API Additional Terms](https://ai.google.dev/gemini-api/terms) say the API is "for developers building with Google AI models for professional or business purposes, not for consumer use." Sonobolt is a business, but it serves consumers.
   - The [Google APIs Terms of Service](https://developers.google.com/terms), which also apply, give Google a "perpetual, irrevocable, worldwide, sublicensable, royalty-free, and non-exclusive license" over content submitted, to "provide, secure, and improve the APIs", and require us to hold the rights to grant it. Our Terms 6.6 take a licence from the customer only to make and deliver their mix. **The wording below does not cure this gap.**
2. **The website and the app do not call the listening check today.** Only the command-line intro builder does (`groove_build`). Turning `DJAI_EAR_AUDIT` on would send nothing from the web pipeline.
3. **Several current sentences become untrue**, including "not sent to the makers of any software we use", "stored and processed only in the UAE" and "gone no later than 48 hours". Google keeps what it receives for its own period.

## 1. Facts

From `src/djai/lean/ear_audit.py` and `groove_build.py`. The request body was also captured in a local run with the network replaced by a stub and a marked file name: no marker appeared in the body, the headers or the audio.

| Question | Answer |
|---|---|
| What is sent | Parts of the **finished** output: the end of the added intro plus about 12 s of the song (40 s at most), and at most one more clip of about 2 bars around a suspected fault. With them: a fixed text question, the tempo, bar times, the bar where the song starts, and a list of fault types |
| What is not sent | File name, title, artist, tags, name, email, order number, IP address of the customer, or the uploaded files and stems. **The sound itself can contain voices and sung or spoken words**, including a name said in a recording |
| Encoding | Mono WAV, 24 kHz, 16-bit, base64 inside a JSON request, over HTTPS to `generativelanguage.googleapis.com` (OpenAI-compatible chat endpoint). Model: `gemini-4-neon` |
| How often | At most 2 requests per listen, retries included. A rebuilt intro is heard again once, so up to 4 requests per track |
| Why | An automatic quality check of the finished audio. It is weak (see the module's own figures), so no wording may promise that it finds faults |
| To whom | Google (which Google company contracts with us is not confirmed **[L]**) |
| Where | Outside the UAE. Google may process or store it in any country where it or its subprocessors have facilities ([data processing terms](https://business.safety.google/processorterms/), 10.1). No region choice was found |
| Google: training | Paid service (active billing account): Google "doesn't use your prompts ... or responses to improve our products" ([terms](https://ai.google.dev/gemini-api/terms), effective 23 March 2026). Sharing logs or feedback with Google removes this |
| Google: retention | 55 days for abuse monitoring ([usage policies](https://ai.google.dev/gemini-api/docs/usage-policies), undated, read 22 December 2026). Authorised Google staff may review flagged content. The page names "text prompts"; **assume audio is included** **[L]**. No self-service way to switch this off |
| Google: extra copies | Request logging is **on by default for new projects** since 26 October 2026, 55 days by default ([logs](https://ai.google.dev/gemini-api/docs/logs-datasets)); it must be switched off. Automatic caching may hold input for up to 24 hours ([zero data retention](https://ai.google.dev/gemini-api/docs/zdr)) |
| Google: role | Processor for prompts and responses under the data processing terms; controller for account and usage data ([services list](https://business.safety.google/services/), 27 April 2026) **[L]** |
| Stored by us: where | `ear-<id>/` beside the file by default (`id` = first 12 characters of the file's SHA-256). **In the intro builder it is instead `<song name>_work/<attempt>/ear/`, so the song's name is in the path** |
| Stored by us: what | `audit.json`, `audit.md`, `overview.png`, `finding-N.png`: waveform and spectrogram pictures of the customer's audio, numbers, and the model's free text, which **may quote words from the song**. The builder's own report also carries the findings and their free text |
| Stored by us: how long | **No deletion rule exists.** Kept until someone removes them. Inside a web job folder the current deletion sweep would remove them with the songs; outside it, never |
| Our logs | Id, outcome, reason, counts and cost. No names |

## 2. Replacement sentences

Plain rules used: say "parts of the finished audio", never "a few seconds"; name Google, not the model; say nothing about how mixes are made (DJAI-272). The wording assumes the recommended basis in section 4, question 3: **express consent at each order**. Section 5 must be true first.

The Arabic is written to read as Arabic. It needs a review by a lawyer who reads Arabic: the Arabic Terms prevail (Terms 21.6). **[L]**

### 2.1 Privacy Policy, section 3: new row in the recipients table

| | EN | AR |
|---|---|---|
| Recipient | Google, for an automatic quality check | Google، لإجراء فحص جودة آلي |
| What they receive | Parts of the finished audio, with basic timing information such as tempo. We add no file name, song title, artist name, or details about you or your order. The sound itself may include voices and words | مقاطع من الملف الصوتي النهائي، مع معلومات توقيت أساسية مثل سرعة الإيقاع. ولا نضيف إليها اسم ملف أو عنوان أغنية أو اسم فنان أو أي بيانات عنك أو عن طلبك. وقد يتضمن الصوت نفسه أصواتاً وكلمات |
| Role | Processor for what we send and its reply; independent controller for its own account and usage records | معالج لما نرسله وللرد عليه، ومتحكم مستقل في سجلاته الخاصة بالحسابات والاستخدام |
| Country | Outside the UAE: any country where Google has facilities | خارج دولة الإمارات: أي دولة تكون لدى Google مرافق فيها |

### 2.2 Privacy Policy, new paragraph at the end of section 3

| EN | AR |
|---|---|
| **The listening check.** An automatic quality check by Google listens to parts of your finished audio. We use Google's paid service. Under its terms, Google does not use what we send, or its reply, to improve its products. Google keeps them for a limited period, currently 55 days, to detect misuse, and its authorised staff may review anything its systems flag. We cannot delete Google's copy before then. The law or Google's legal duties may require a longer period. | **فحص الاستماع.** يستمع فحص جودة آلي تقدّمه Google إلى مقاطع من ملفك الصوتي النهائي. ونستخدم خدمة Google المدفوعة. ووفقاً لشروطها، لا تستخدم Google ما نرسله ولا ردّها عليه لتحسين منتجاتها. وتحتفظ بهما مدة محددة، هي حالياً 55 يوماً، لكشف إساءة الاستخدام، ويجوز لموظفيها المخوّلين مراجعة ما تشير إليه أنظمتها. ولا نستطيع حذف النسخة لدى Google قبل انقضاء هذه المدة. وقد تستلزم القوانين أو التزامات Google القانونية مدة أطول. |

### 2.3 Privacy Policy, sentences to replace

| | Old | New |
|---|---|---|
| §3, EN | Your audio is not sent to the makers of any software we use. | Apart from the listening check by Google described below, your audio is not sent to the makers of any software we use. |
| §3, AR | ولا تُرسل ملفاتك الصوتية إلى الجهات المطوّرة لأي برمجيات نستخدمها. | وباستثناء فحص الاستماع الذي تجريه Google والمبيّن أدناه، لا تُرسل ملفاتك الصوتية إلى الجهات المطوّرة لأي برمجيات نستخدمها. |
| §3, EN | Your audio is stored and processed only in the United Arab Emirates. | We store your audio, and make your mix, in the United Arab Emirates. For the listening check, parts of the finished audio are processed by Google outside the UAE. |
| §3, AR | وتُخزَّن ملفاتك الصوتية وتُعالَج في دولة الإمارات العربية المتحدة فقط. | نخزّن ملفاتك الصوتية ونُعِدّ مكسك داخل دولة الإمارات العربية المتحدة. أما فحص الاستماع، فتعالج Google فيه مقاطع من الملف الصوتي النهائي خارج الدولة. |
| §7, EN | Audio is stored in cloud object storage and on the disks of temporary machines, all in the UAE, encrypted at rest by the provider. | Our copies of your audio are stored in cloud object storage and on the disks of temporary machines, all in the UAE, encrypted at rest by the provider. Google's copy of the parts sent for the listening check is handled under Google's terms (section 3). |
| §7, AR | تُخزَّن الملفات الصوتية في وحدة تخزين سحابية للكائنات وعلى أقراص الخوادم المؤقتة، وكلها داخل دولة الإمارات، وتُشفَّر أثناء التخزين بواسطة المزوّد. | تُخزَّن نسخنا من ملفاتك الصوتية في وحدة تخزين سحابية للكائنات وعلى أقراص الخوادم المؤقتة، وكلها داخل دولة الإمارات، وتُشفَّر أثناء التخزين بواسطة المزوّد. أما نسخة Google من المقاطع المرسلة لفحص الاستماع فتخضع لشروط Google (القسم 3). |

### 2.4 Privacy Policy, sentences to add

| Where | EN | AR |
|---|---|---|
| §4, new row, "Data" | Parts of the finished audio that Google receives for the listening check | مقاطع الملف الصوتي النهائي التي تتلقاها Google لفحص الاستماع |
| §4, new row, "How long" | Google keeps them for a limited period, currently 55 days (section 3). The deletion times in this table are for our copies | تحتفظ بها Google مدة محددة، هي حالياً 55 يوماً (القسم 3). ومواعيد الحذف في هذا الجدول تخص نسخنا نحن |
| §4, second new row | Our notes of the listening check: deleted with your songs. Only the result (passed, fault found or not heard) stays in the order record | ملاحظاتنا عن فحص الاستماع: تُحذف مع أغانيك. ولا يبقى في سجل الطلب إلا النتيجة (اجتاز الفحص، أو رُصد خلل، أو تعذّر الاستماع) |
| §5, after "including your mixes, and ends your access to them at once." | This does not remove the copy Google already holds for its limited period (section 3). | ولا يشمل ذلك النسخة التي سبق أن تلقتها Google وتحتفظ بها للمدة المحددة (القسم 3). |
| §6, new paragraph | Google is outside the UAE. We send it parts of your finished audio only with your express consent, which you give when you order (Article 23(1)(b) of the UAE law). You may withdraw it for later orders. It cannot be withdrawn for audio already sent. | تقع Google خارج دولة الإمارات. ولا نرسل إليها مقاطع من ملفك الصوتي النهائي إلا بموافقتك الصريحة التي تمنحها عند تقديم الطلب (الفقرة (ب) من البند (1) من المادة (23) من القانون الإماراتي). ويجوز لك العدول عنها بالنسبة إلى طلباتك اللاحقة، ولا يسري العدول على ما سبق إرساله. |

### 2.5 Terms of Service

| | Old | New |
|---|---|---|
| Summary and 9.4, add after the deletion sentences, EN | (none) | These deletion times are for our own copies. Google keeps the parts sent for the listening check for its own limited period, as our Privacy Policy explains. |
| Same, AR | (لا يوجد) | وتخص مواعيد الحذف هذه نسخنا نحن. أما المقاطع المرسلة إلى Google لفحص الاستماع فتحتفظ بها المدة المحددة لديها، على النحو المبيّن في سياسة الخصوصية. |
| 9.4, EN | In every case your songs and stems are gone no later than 48 hours after you confirm the order, and a mix from a job that ends without delivery is gone by then too. | In every case our copies of your songs and stems are deleted no later than 48 hours after you confirm the order, and a mix from a job that ends without delivery is deleted by then too. |
| 9.4, AR | وفي جميع الأحوال تُحذف أغانيك ومساراتك المنفصلة في موعد لا يتجاوز 48 ساعة من تأكيدك الطلب، ويُحذف كذلك المكس الناتج عن مهمة تنتهي دون تسليم. | وفي جميع الأحوال تُحذف نسخنا من أغانيك ومساراتك المنفصلة في موعد لا يتجاوز 48 ساعة من تأكيدك الطلب، ويُحذف كذلك المكس الناتج عن مهمة تنتهي دون تسليم. |
| 2.1, last bullet, EN | checks the mix automatically and makes it available for you to stream in the App (clause 9.2). | checks the mix automatically, including a listening check by Google on parts of the finished audio, and makes it available for you to stream in the App (clause 9.2). |
| 2.1, AR | وفحص المكس تلقائيًا وإتاحته لك للبث التدفقي في التطبيق (البند 9.2). | وفحص المكس تلقائيًا، بما في ذلك فحص استماع تجريه Google على مقاطع من الملف الصوتي النهائي، ثم إتاحته لك للبث التدفقي في التطبيق (البند 9.2). |
| 6.6(d), EN | ..., and making the mix available to you to stream in the App. | ..., making the mix available to you to stream in the App, and, for parts of the finished audio only, Google's systems outside the UAE for the listening check, including Google's limited retention of them. |
| 6.6(d), AR | وإتاحة المكس لك للبث التدفقي في التطبيق. | وإتاحة المكس لك للبث التدفقي في التطبيق، وكذلك، بالنسبة إلى مقاطع من الملف الصوتي النهائي فقط، أنظمة Google خارج الدولة لإجراء فحص الاستماع، بما يشمل احتفاظها بتلك المقاطع مدة محددة. |

6.6(c) (licence lasts "until the audio and mix are deleted under clause 9") and the acts in the 2.2 table also need the lawyer's words for Google's copy. **[L]**

### 2.6 Order page (`statements.py`): new tick and one change

New separate tick (Terms 6.1 already keeps ticks separate):

| EN | AR |
|---|---|
| I agree that parts of the finished audio are sent to Google, outside the UAE, for an automatic quality check, and that Google keeps them for a limited period, currently 55 days. | أوافق على إرسال مقاطع من الملف الصوتي النهائي إلى Google خارج دولة الإمارات لإجراء فحص جودة آلي، وعلى احتفاظها بها مدة محددة هي حالياً 55 يوماً. |

Change in the rights statement:

| | Old | New |
|---|---|---|
| EN | on the App's servers and by email delivery. | on the App's servers, by email delivery and, for parts of the finished audio, by Google for the automatic quality check. |
| AR | على خوادم التطبيق وعن طريق التسليم بالبريد الإلكتروني. | على خوادم التطبيق، وعن طريق التسليم بالبريد الإلكتروني، ولدى Google فيما يخص مقاطع من الملف الصوتي النهائي لإجراء فحص الجودة الآلي. |

### 2.7 Questions page (English only)

| Question | Old | New |
|---|---|---|
| Who can hear my music? | Nobody, as a rule. There are no public pages, feeds or sharing, | There are no public pages, feeds or sharing. An automatic quality check by Google listens to parts of the finished audio, and Google keeps them for a limited period. Otherwise, |

The rest of that answer stays, continuing "your music is never used to train anything ...". "Never used to train" holds only on the paid service with no log sharing; Google's abuse monitoring may use flagged data for its policy-enforcement models. **[L]**

| Question | Old | New |
|---|---|---|
| How long do you keep my songs? | Your songs and everything made from them while mixing are deleted as soon as your mix is ready. | Our copies of your songs, and of everything made from them while mixing, are deleted as soon as your mix is ready. Google keeps the parts sent for the quality check for a limited period. |

## 3. Pages and files to change (all in one release)

| File | What |
|---|---|
| `docs/legal/PRIVACY.md`, `PRIVACY.ar.md` | §2.1 to §2.4 above; version date |
| `docs/legal/TERMS.md`, `TERMS.ar.md` | §2.5; version date |
| `site-v3/src/legal/` (the same four files) | The website is built from these copies, not from `docs/legal` |
| `src/djai/lean/web/statements.py` | §2.6, new `TERMS_VERSION`, and the tick in the order page and job evidence |
| `site-v3/src/pages/questions.mjs` | §2.7 |
| `docs/brand/copy/v3/FAQ.md`, `HOMEPAGE.md` | Same claims ("Who can hear", "Your songs are deleted as soon as your mix is ready") so they are not copied back |
| `docs/legal/PDPL-RECORD.md` | Add Google as recipient and a transfer; its line "no audio goes to their makers" becomes wrong |
| `docs/analysis/ANALYSIS-SPEC.md` | "no outside API may receive customer audio" is superseded by DJAI-472 |
| Apple and Google store privacy declarations | Declare audio shared with a third party, if the apps are listed |

Still true, no change needed: no outside stem-separation provider (Terms 9.5); we do not train models on customer audio (Terms 3.4, Privacy 2); PostHog never gets audio; we keep no backup of audio; lyrics lookups use no outside source. "A member of our team may listen only to judge quality" stays true of our team.

Outside this task but noticed: the Questions, Pricing and app pages still describe a 24-hour email download link, while the Terms describe 30 days of streaming.

## 4. Questions for the lawyer **[L]**

1. Does "professional or business purposes, not for consumer use" allow a consumer service that calls the API from its own server? If not, is Google Cloud's Vertex AI, with its own terms and region choice, the route?
2. Can we grant the licence in the Google APIs Terms over customers' recordings, which often contain third-party works? What must the customer licence and the customer's warranty (Terms 6) add? Is sending excerpts a further copyright act that the customer cannot authorise?
3. Transfer basis. PDPL Article 23(1)(b) express consent (drafted above), or 23(1)(d) necessity for the contract? Is (d) credible for a quality check? Can consent be a condition of ordering and still be specific and freely given (Article 6)? Article 23(1)(a) is worded for countries with no data protection law; does it help at all? No adequacy list under Article 22 was found.
4. Article 13(2) asks that, before processing starts, the person is told the purpose, who receives the data inside and outside the UAE, and the cross-border safeguards. Does this wording meet it?
5. Is a recording of voices personal data (the law names voice as an identifier), and does anything here make it biometric or sensitive data? Our view: no identification is done, so not biometric.
6. Do Articles 7 and 8 need more than Google's standard processing terms? Is a written impact assessment needed under Article 21? Record it under Article 7(4).
7. Do the abuse-monitoring copies count as processor or controller use? Can we honour erasure requests when we cannot delete them?
8. Executive Regulations under the law were reported as not yet issued, and the official text could not be opened (the government site refused access; quotes came from unofficial translations). Please confirm against the Arabic.
9. Terms 19 and Privacy 12: what notice and fresh consent do existing accounts need?
10. Does any rule on AI services, or Federal Decree-Law 14 of 2023, add a disclosure?

## 5. What must be true in code before the switch is turned on

Sending and wording
1. The web pipeline calls the check (it does not today), and every clip sent is cut from the finished output. The uploads are never sent.
2. **Fail closed:** send only when `DJAI_EAR_AUDIT=1` is set. Today an unset variable means "on" unless `DJAI_PRODUCTION=1`; a temporary mix machine or any other deployment without that variable would send.
3. Per order: send only if that order accepted the new Terms version and ticked the Google box. Older orders are never sent. Record in the job evidence whether and when audio was sent.
4. A test fixes the request shape: mono, at most 40 s per clip, no names or order data. A longer mix is never sent whole unless the wording is changed first.
5. A failed or skipped listen is shown as "not heard", never as a pass; decide whether such a mix is delivered or held.

Google account (checked by a person, with a dated screenshot)
6. The key belongs to a project with active billing (paid service).
7. Request logging is off; no log datasets or feedback are shared; no opt-in tier that allows training; no Files API, explicit caching or grounding.
8. The data processing terms are in force for that account. The key is in the secret store only.

Retention rule for the `ear-<id>` records
9. **Proposed rule:** listening records are working files. They live inside the job's folder, are deleted by the same sweep as the songs (with deletion-log lines), and never later than 48 hours after the order is confirmed.
10. Customer jobs draw no pictures and keep no free text from the model. The long-lived report keeps only: outcome, fault types, times in the file, request count and cost.
11. No song name in any record path or log line (the intro builder's `<song name>_work` folder must use the job or file id).
12. A test proves that after delivery, failure, withdrawal, account deletion and takedown no `ear-*` or `ear/` folder remains. Development records on the owner's own test material are kept at the owner's choice.

Release order: lawyer answers section 0 and 4 → code items 1 to 12 → publish the new pages and version → notify accounts → only then set `DJAI_EAR_AUDIT=1`.
