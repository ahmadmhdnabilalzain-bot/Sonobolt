# Registering Sonobolt's software: the filing, prepared

10 November 2026. DJAI-273, DJAI-274. The owner files this himself. Everything the form asks for is below, ready to copy, with the deposit built by `tools/legal/ip_deposit.py`. What registration does and does not protect is in `METHOD-EXPOSURE.md`, section 4: copyright covers the code and texts as written, not the method; the method stays a trade secret.

## 1. The service

| | |
|---|---|
| Service | Intellectual Works Rights Registration, UAE Ministry of Economy and Tourism |
| Apply online | https://eservices.moec.gov.ae/IP/IPRegistration?lang=en (link read from the Ministry's eServices page, moet.gov.ae/en/services, on 10 Nov 2026) |
| Service page | https://www.moet.gov.ae/en/w/register-compilations- |
| Fee | AED 50 for each author (individual); AED 200 for each company or institution (read on the service page, 10 Nov 2026) |
| Documents | A copy of the Emirates ID, both sides |
| Time | About 3 working days |
| Incomplete application | Cancelled if not completed within 60 days |
| What it protects | The work as expressed (the code and the pages as written), not the idea or the method |

The documents, time and 60-day rule were read from moet.gov.ae on 10 November 2026 by the session that briefed this work; the fee and the link were read again for this file the same day. Check the service page once more on the day of filing: fees and steps change.

## 2. Who files

Two ways, both offered by the form; the owner chooses:

- **As the individual author** (AED 50): Ahmad Al Zain, with his Emirates ID.
- **As the business** (AED 200): Quotesdone Technologies (كوتس دن للتكنولوجيا), E Trader (Professional) licence no. 1633275 (Dubai DET), a sole establishment owned by him. The form will ask for the licence.

The history in Git (section 4) shows commits by the owner's account and by the AI coding assistants he directs (Claude, Codex). If the form asks who wrote the work or how it was made, answer it as it is; the Ministry decides what it registers.

## 3. What to type into the form

| Field | Value |
|---|---|
| Title of the work | Sonobolt |
| Title in Arabic | سونوبولت (Sonobolt) |
| Type of work | Computer program; website (if the form allows one type only: computer program, and name the website in the description) |
| Description (English) | Sonobolt is a web application and website. A customer uploads their own songs and receives one continuous DJ-style mix as a single audio file, with a tracklist, by a private download link. The work comprises the website, the customer app pages (sign-up, order, my mixes, account) and the server software that runs accounts, orders, payments, email, invoices, the legal pages and the making of the mix. |
| Description (Arabic) | Sonobolt تطبيق ويب وموقع إلكتروني. يرفع العميل أغانيه الخاصة ويستلم مكساً متواصلاً واحداً بأسلوب الدي جي في ملف صوتي واحد، مع قائمة بالمقاطع، عبر رابط تنزيل خاص. ويشمل المصنَّف الموقع الإلكتروني، وصفحات التطبيق الخاصة بالعملاء (التسجيل والطلب ومكساتي والحساب)، وبرمجيات الخادم التي تدير الحسابات والطلبات والمدفوعات والبريد الإلكتروني والفواتير والصفحات القانونية وإعداد المكس. |
| Author | [his full name as on the Emirates ID] |
| Nationality, Emirates ID number, address, phone, email | [his own details] (business address on record: Botanica, Jumeirah Village Circle (JVC), Dubai; phone +971 56 791 8605) |
| Rights holder | [himself, or Quotesdone Technologies: section 2] |
| Date of creation | 7 October 2026 (first recorded version); the deposited version's date is on the deposit's cover |
| Published? | The website is public (today at sonobolt-preview.pages.dev; sonobolt.com from launch); the software itself is not published |
| Copy of the work | The PDF from section 5, if the form asks for one |

The description says what the product does for the customer and nothing about how the mix is made. Keep it that way in any field, note or answer to a question from the Ministry.

## 4. Creation dates, from Git

Read from the full history of `main` on 10 November 2026 (`git log --reverse --date=short -- <path>`):

| Part | First commit |
|---|---|
| The repository (first recorded version of the engine) | 2026-10-07 |
| The current engine (`src/djai/lean`) and web application (`src/djai/lean/web`) | 2026-11-03 |
| The website (`site-v3`) | 2026-11-05 |
| The app pages (`site-v3/src/app`) | 2026-11-09 |

The deposit's cover prints these again from Git, with the commit and date of the version deposited.

## 5. The deposit: proof of authorship, without the engine

If the form asks for a copy of the work, upload identifying material only. Never the mixing engine, and never the whole repository.

Build it on a computer with the repository and Chrome or Edge:

```
python tools/legal/ip_deposit.py            # writes sonobolt-deposit.pdf and .html outside Git
python tools/legal/ip_deposit.py --out D:\ip-filing --chrome "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
```

Default output: `/home/user/research/ip-filing/` (in a cloud session) or `~/sonobolt-ip-filing/`. Run it on `main` after this PR merges, so the cover names a commit on `main`.

What the PDF holds (built and checked on 10 Nov 2026: 55 pages):

1. **Cover**: title, type, author and rights holder to fill in by hand, creation dates, the Git commit of the deposited version, and the count of what is withheld (files and lines only).
2. **Inventory**: each deposited file and its line count, and one line "Withheld (trade secret): N files, M lines". No withheld file is named: the engine's file names themselves describe the method.
3. **Source listing**: the deposited files in a fixed order, each from a new page, cut to the first 25 and the last 25 pages (of 169 on 10 Nov 2026).

The deposited files (`FRONT` and `WEB` in the script):

- The website and app front end, already public in minified form: `site-v3/src/chrome.mjs`, `nav.js`, `limits.js`, `consent.js`, `consent-filter.js`, `ui/idle.js`, `ui/parts.js`, `pages/*.mjs` (home, pricing, questions, about, contact, terms, privacy, copyright, 404, and the shared `_md.mjs`), `pages-js/forms.js`, `css/site.css`, `app/pages.mjs`, `app/copy.mjs`, `app/css.mjs`, `app/api.js`, `app/auth.js`, `app/create.js`, `app/mixes.js`, `app/account.js`, `app/world/world.js`, `peaks.js`, `lanes.js`, `landscape.js`, `cut.js`.
- The web layer's parts that have nothing to do with making a mix: `src/djai/lean/web/` `context.py`, `background.py`, `no_store.py`, `security.py`, `guards.py`, `geo.py`, `zipsafe.py`, `avscan.py`, `statefile.py`, `health.py`, `sitepage.py`, `compliance.py`, `notices.py`, `accounts.py`, `payments.py`, `invoices.py`, `mail.py`, `alerts.py`, and `routes/` `auth.py`, `payments.py`, `public.py`, `mixes.py`, `admin.py`.

Never deposited: everything else under `src/djai/lean` (the engine), the web files that drive it (jobs, pipeline, planning, engine, stems, quality, full songs, request parsing, retention, views and others), the concept scenes and their measured data, tests, tools and documents. The script reads every file before it goes in and stops if one names a model, library or engine step.

The withheld part is still provable later: the cover's commit fixes the whole program's state on that day, and the private repository can produce it if ever needed.

## 6. Optional: the name and logo (trademark)

A separate filing with the same Ministry. Verified on moet.gov.ae, "Register Trademark", 10 November 2026:

| | |
|---|---|
| Service page | https://www.moet.gov.ae/en/w/register-trademark%C2%A0 |
| Apply online | https://services.economy.ae/m/Pages/CategoryServices.aspx?CategoryID=4 (MoET website or smart app) |
| Fees | Examination AED 750 (or AED 2,250 for a one-business-day examination); publication AED 750 after acceptance; registration AED 5,000 after the 30-day objection period |
| Documents | A copy of the mark; the trade licence if a company or establishment applies |
| Time | A decision within 20 working days; the certificate within 30 days of the objection period ending |
| Late fees | Publication fee unpaid 30 days after acceptance: AED 100 a month (at most AED 1,000 a year). Registration fee unpaid 30 days after the objection period: AED 1,000 a month (at most AED 10,000 a year) |
| Search first | "Enquire About Registration of Trademarks" (moet.gov.ae/en/w/enquire-about-registration-of-trademarks) shows whether a similar mark exists. No trademark search has been made for Sonobolt (HANDOVER) |

What to file: the word mark "Sonobolt" and the logo (the Slit symbol and the Splice wordmark, `docs/brand/kit/logo/`), for the goods and services the form's class list offers for downloadable or online software and for music and entertainment services. The form shows the classes and whether each costs extra.

## 7. Steps

1. Merge this PR; run `python tools/legal/ip_deposit.py` on `main`; open the PDF and check the cover.
2. Fill the author and rights-holder lines on the cover by hand, or leave them for the form.
3. Open the online service (section 1), sign in, choose the applicant (section 2), paste section 3, attach the Emirates ID (both sides) and, if asked, the PDF.
4. Pay the fee; keep the receipt and the application number with the PDF, outside Git.
5. Complete any request from the Ministry within 60 days, or the application is cancelled.
6. Optional: the trademark filing (section 6), after the search.
