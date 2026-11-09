# Record of processing (UAE PDPL Article 7(4))

Kept by the controller under Federal Decree-Law No. 45 of 2021 on Personal Data Protection, Article 7(4), and given to the UAE Data Office (or the authority that replaces it) when it asks. Internal: not published on the site.

Prepared 8 November 2026 from `PRIVACY.md` and `TERMS.md` as merged in PR #186 (version 2026-11-05 text, changed on 8 November) and the product they describe. Updated 9 November 2026 for the hosting and processor decisions (Microsoft Azure in the UAE, ClamAV, PostHog EU Cloud) and the length-estimate and card-hold pricing; the table in section 5 and the measures in section 6 follow them. Review it whenever either document or the product changes, and at least once a year. Owner: the controller below.

Article 7(4) asks for: the controller's and the data protection officer's details; the categories of personal data; who is allowed to access them; the periods, limits and scope of processing; how data is erased, changed or processed; the purpose; transfers across borders; and the technical and organisational security measures. Each has a section below.

## 1. Controller and contact

| Item | Entry |
|---|---|
| Controller | quotesdone technologies, a sole establishment, E Trader (Professional) licence no. 1633275 (Dubai DET). Trades as Sonobolt |
| Owner | Ahmad Al Zain (sole owner) |
| Address | Botanica, Jumeirah Village Circle (JVC), Dubai, United Arab Emirates (owner's decision, 8 November 2026). The Service is offered across the UAE |
| Contact for data matters | Privacy Officer, support@sonobolt.com; general info@sonobolt.com; +971 56 791 8605 |
| Data protection officer (Art 10) | None appointed. Art 10 requires one for large-scale processing, sensitive data at scale or systematic monitoring; Sonobolt does none of these. The owner acts as Privacy Officer. Recheck if the Executive Regulation sets thresholds |
| Supervisory authority | UAE Data Office (Art 24), or the Federal Authority for AI and Data announced on 14 June 2026 once it takes over |

## 2. Activities, purposes, data, people, basis

Article 4 numbering is the PDPL's. "Contract" is Art 4(9), "legal claims" Art 4(3), "UAE law" Art 4(10), "consent" Arts 4 and 6.

| # | Activity and purpose | Personal data | Whose | Basis |
|---|---|---|---|---|
| 1 | Take an order and make the mix | Name, email, preset, typed request, estimated length, the amount held on the card, final price; audio files with their file names and tags (may contain voices and any personal data in the recording) | Customers; people heard in or named in uploads | Contract |
| 2 | Analyse, separate and check the audio | Stems, transcribed words (lyrics detected by our own software), analysis and quality reports | As 1 | Contract |
| 3 | Deliver the mix | Email address, the email, the download link | Customers | Contract |
| 4 | Keep proof of the customer's confirmations (rights, age, Terms, delivery notice) | Time, account or name and email, keyed hash of the IP address, exact wording shown, Terms version, SHA-256 of each upload | Customers | Contract (Terms 6.4, 12); legal claims |
| 5 | Keep the order record for support, complaints and claims | Name, email, keyed IP hash, song titles, file names, typed request, tracklist with times, tempo, key and energy values, quality result, mix reports, error message, withdrawal | Customers | Contract, then legal claims |
| 6 | Bill and keep accounting records | Invoice: name, email, order number, length, amounts, status. Payment status from Stripe once checkout is live: hold placed, charged, released or refunded (no full card number) | Customers | Contract; UAE law |
| 7 | Run and secure the App | IP address and request details in server logs | Visitors and customers | Contract |
| 8 | Bring a customer back to their job | Job reference in the browser's local storage and page address | Customers | Contract (strictly necessary storage) |
| 9 | Serve only the UAE and respect sanctions | The UAE-residence confirmation; if checked, country from IP or billing address, billing name against public sanctions lists | Customers | Contract; UAE law where it applies |
| 10 | Handle messages, complaints, takedown notices and counter-notices | Names, addresses, phone numbers, emails and the content of the message | Customers, complainants, rights holders | Contract; legal claims |
| 11 | Refuse files named in a valid copyright notice | SHA-256 of the file on a block list | Customers (indirectly) | Legal claims |
| 12 | Account, if the App offers accounts | Name, email, sign-in provider identifier | Account holders | Contract |
| 13 | Analytics, only after the visitor accepts | Page views and page leaves on the website's own pages (address cut to origin and path), referring site (origin only), browser, operating system, device type, screen and window size, language, time zone, PostHog's random visitor and session identifiers; approximate location PostHog derives from the IP address. No clicks, typed text, errors or session recordings are sent (replay off until a staging check) | Visitors who accept | Consent (Art 6); transfer by explicit consent (Art 23(1)(b)) |

No sensitive personal data is sought. Voices are separated and transcribed only to find edit points; no voiceprints are made and no one is identified (Privacy 2). No solely automated decision with a legal or similarly significant effect is made (Art 18): a held mix is about audio quality.

## 3. Who may access the data

| Who | What | Why |
|---|---|---|
| The owner (only person running the Service today) | Everything above, including held mixes | To operate the Service, judge held mixes, answer complaints and notices |
| Any future staff or contractor | Only what their task needs | Bound to confidentiality in writing before access |
| Processors in section 5 | As listed there | On the controller's instructions |
| Courts, authorities, claimants | Records held, where the law requires it or a claim needs it | Privacy 3 |

Access to the server is by the owner's own credentials. Keep a list of anyone else given access, with the date given and withdrawn, beside this record.

## 4. Periods, limits and how data is erased

The source is Privacy 4 and Terms 9. Deletion is by automatic task, retried about every 10 minutes; it removes files from storage and does not overwrite the disk. No audio is backed up. In the Azure design (`docs/OPS-PER-USE.md`) audio sits in Blob storage in UAE North, with soft delete, versioning, change feed and replication off, and on the disk of the temporary GPU machine, which is deleted with the machine; a storage lifecycle rule also deletes any audio blob older than 2 days (24 hours to make the mix plus the 24-hour link window); it only catches failures, because the app deletes on schedule and logs it.

| Data | Kept | Erased by |
|---|---|---|
| Uploads, stems, working files, reports that quote lyrics | Until the mix render and its check are ready; if a job fails, is withdrawn or stopped, until it ends; a job not finished within 24 hours of the customer's confirming the order fails | Automatic task |
| Finished mix | 24 hours from its download link and never beyond 24 hours after it was ready; review is decided inside the job's 24 hours from confirmation; link retries run up to 24 hours after the mix was ready, then the order is cancelled; songs, stems and mix are all gone within 48 hours of the customer's confirming the order | Automatic task |
| Interrupted uploads, quality-check temporary files | Older than 24 hours | Automatic task |
| Error file of a failed job (no audio) | 24 hours; a short description stays in the order record | Automatic task |
| Evidence record, order record | 6 years from the job (Civil Transactions Law Art 258: 3 years from knowledge of the harm; rights holders learn late); longer only while a claim or criminal case is pending | Manual review each year until automated |
| Block-list hash | 6 years from the notice | As above |
| Takedown notices, counter-notices, strikes | 6 years from the last event in the case | As above |
| Invoice | 7 years after the end of its calendar year | As above |
| Account details | Until the account is deleted (within 30 days of a request) | On request |
| Server logs | Up to 30 days | Log rotation (C8: confirm on the host) |
| PostHog events (recordings, if ever switched on) | 12 months (30 days) | PostHog project retention settings (owner sets them when the project is created) |
| Support messages | 2 years after the conversation ends, longer for a pending claim | Manual |
| Job reference in the browser | Until the visitor clears it or starts a new mix | The visitor |
| Encrypted backup of record files (no audio) | 14 copies; each new copy replaces the oldest, so a purged record leaves the backups within 14 days | Rotation |

Correction and other rights (Arts 13–18) are handled on request at support@sonobolt.com, after confirming the requester's identity. Log each request with its date, type, answer and date answered.

## 5. Recipients and transfers across borders (Arts 22, 23)

| Recipient | Role | Data | Country | Safeguard |
|---|---|---|---|---|
| Microsoft Azure, UAE North (Dubai): hosting | Processor | Everything stored on or passing through the servers: the App, records, audio while held (Blob storage) | United Arab Emirates | In country, so no Article 22 or 23 transfer. Microsoft's Products and Services Data Protection Addendum (part of the Azure terms) is the processor contract; keep a dated copy. If Microsoft staff outside the UAE must reach the data for support, they do so under that contract (Privacy 6) |
| Temporary GPU machine that makes the mix: Azure UAE North or, if Azure's GPU is unavailable, Amazon Web Services Middle East (UAE), region me-central-1 | Processor | Audio and the working files made from it, for the hours the mix takes; started per order, deleted with its disk when the job ends | United Arab Emirates | In country, so no transfer. Azure: as above. AWS, only if used: its Customer Agreement and Data Processing Addendum, copy kept |
| Cloudflare (serves sonobolt.com) | Processor | IP address and request details of website visits | United States and global network | Cloudflare's data processing terms; Art 23(1)(d) |
| Microsoft Azure Communication Services: email, sent from notify.sonobolt.com | Processor | Email address and message, including one-time codes and download links | United Arab Emirates (data location UAE) | In country; Microsoft's terms as above |
| Stripe, once checkout is live (existing account of Quotesdone Technologies) | Processor for payments; controller for its own fraud purposes | Payment details given at checkout, order amount (hold and final charge) | United States and others | Stripe's terms and DPA; Art 23(1)(d) |
| Apple, Google, if sign-in is offered | Independent controllers | The fact of signing in | United States and others | Their own policies |
| PostHog, only after Accept | Processor | Usage data in row 13 | Germany (PostHog EU Cloud, Frankfurt) | PostHog DPA signed (check that the PostHog organisation shows "signed" before the first deploy that carries the key); explicit consent (Art 23(1)(b)) |
| The other party to a notice or counter-notice | Independent | The notice and its sender's contact details | Depends | Copyright Policy 5, 6 |

Beat This!, Whisper and BS-Roformer run on servers rented in the UAE; no audio goes to their makers or to any outside stem-separation provider. ClamAV (malware scan) runs on our own server; no file goes to an outside scanner.

RunPod is not a recipient of customer data and is deliberately not listed: it is used only to build and test, with test audio. Production must refuse `DJAI_GPU_PROVIDER=runpod` until this record and `PRIVACY.md` name it (owner's rule of 9 November 2026, `docs/OPS-PER-USE.md`).

## 6. Security measures (Art 20)

In place, from Privacy 7 and the code:

- HTTPS between browser and App; Cloudflare in front of the website.
- One storage folder per job; no files shared between jobs.
- Long random job reference and per-link download token; job pages show no name or email after the audio is deleted.
- In the evidence and order records, IP addresses are kept only as a keyed hash; raw addresses appear only in server logs (up to 30 days).
- Automatic deletion on the schedule in section 4; no audio backups.
- On sonobolt.com (site-v3), analytics load only after consent (the App's own pages get the same gate in the app's half of B11); Do Not Track and Global Privacy Control treated as refusal; autocapture, session replay, feature flags and surveys are off; an allowlist sends only page views and page leaves from the site's own pages, with listed properties of checked type and shape, URLs cut to origin and path, and drops any event whose referrer is another Sonobolt address.
- The owner is the only person with server access.

Decided for the Azure move (`docs/OPS-PER-USE.md`, 9 November 2026); in place when its parts A to C ship (`CODE-CHANGES.md` section 9):

- Uploads go straight to Blob storage through one-blob, Create-only links valid for 15 minutes; uploads are write-once (shared-key access off, `If-None-Match: *` on the final commit), and each upload's name, size and ETag are written to the order and `attestation.json`.
- Soft delete, versioning, change feed and replication are off for the audio storage; a lifecycle rule deletes audio older than 2 days; the daily self-audit lists the container.
- The GPU machine is created with its disk set to delete with it and a hard time limit, uses no network volume, and logs ids and counts only. It posts a signed deletion receipt for each scratch file, which the web tier appends to the deletion log.
- Records (no audio) are backed up encrypted with `age` to a second storage account in the UAE, 14 copies; the owner keeps the private key offline.
- Storage and disks are encrypted at rest by the provider; the App adds none.

Not yet in place, each tracked in `CODE-CHANGES.md`:

| Gap | Item |
|---|---|
| IP-hash key stored on the data volume | C7: set `DJAI_IP_SALT` from the environment |
| Proxy and host log rotation not confirmed at 30 days | C8 |
| Encryption at rest comes from Azure storage and disks once the move ships; confirm in the Gate 0 export | C13 |
| Provider settings (`DJAI_HOSTING_PROVIDER`, `DJAI_SERVER_COUNTRY`, `DJAI_EMAIL_PROVIDER`, `DJAI_EMAIL_PROVIDER_COUNTRY`) not yet set in the deployment; the documents now name the providers | B10 |
| Mistyped email sends the link and name to a stranger | C15: ask for the email twice |

Breaches (Art 9): on learning of a breach likely to affect privacy, assess it, notify the Data Office and, where the data subject's rights are at risk, the people affected, as the Executive Regulation sets out when issued. Record each breach here with date, facts, effects and action taken.

## 7. Pending change

On 8 November 2026 the owner decided an account sign-up model: name, phone, email, date of birth, an email one-time code, and the IP address and location logged, with the Terms accepted at sign-up. The Privacy Policy is being revised for it (branch `claude/legal-signup-20261108`). When that lands, add the new categories (phone, date of birth, one-time codes, location) to section 2 with their purpose, basis and period, and update sections 4 and 5. Until then this record describes the 2026-11-05 text.

## 8. Change log

| Date | Change | By |
|---|---|---|
| 2026-11-08 | First record | Prepared for the owner |
| 2026-11-09 | Hosting and processors filled (Azure UAE North, Azure Communication Services, temporary UAE GPU machine, ClamAV on our own server, PostHog EU Cloud Frankfurt, Stripe under Quotesdone Technologies' account); RunPod recorded as test-only and not a recipient; length-estimate and card-hold data (rows 1 and 6); backup row; security measures for the move | Prepared for the owner |
