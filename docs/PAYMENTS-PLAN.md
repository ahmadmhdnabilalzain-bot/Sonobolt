# Sonobolt payments plan

Researched 8 November 2026. Every fact below was read from the provider's or store's own page on that date unless it is tagged **[secondary]** or **[not found]**. Quotes are exact and short; everything else is paraphrase. Pages change, so re-read the clause before relying on it at launch.

Nothing here was sent to anyone. No account was opened, no form was filled. The Stripe message in section 5 is a **draft for the owner's approval**.

Related: `docs/legal/TERMS.md` (clauses 3, 6, 9, 10, 12), `docs/legal/COPYRIGHT.md`, `docs/legal/RED-TEAM.md` (rows 18, 19), `docs/legal/CODE-CHANGES.md` section 2 (P1 to P6), `docs/legal/CHECKLIST.md` (step 5).

## 0. The answer in one page

| Question | Answer |
|---|---|
| Is Sonobolt prohibited by Stripe? | **Not on its face.** No clause names a DJ-mix service on customer-owned files. Three clauses could be argued against it (section 1.1). Stripe says its own review at activation "ultimately determines" support, and it can revoke at any time, so get written confirmation before launch. |
| Does Stripe serve a UAE sole establishment? | **Yes.** Stripe's UAE page lists sole establishments and asks for a "Trade license or freelancer permit issued within the UAE". A personal bank account in the owner's name is accepted for a sole establishment. Whether the Dubai **E-Trader** licence counts as that trade licence is **not stated** and must be asked. |
| Best web provider | **Stripe** (2.9% + AED 1.00 domestic, no setup or monthly fee, hosted Checkout with Apple Pay and Google Pay, best Python SDK). Conditional on the pre-approval answer. |
| Backup | **Tap Payments**, then **Telr**. Neither publishes anything saying an E-Trader licence with no premises address is accepted. Ask both in writing before relying on them. |
| Ruled out for now | Checkout.com (asks for a tax registration; Sonobolt has no VAT number), Amazon Payment Services (needs a "registered company" and a corporate bank account), PayTabs (file-sharing is on its prohibited list), N-Genius (bank-sold, no published terms). Ziina is a last-resort bootstrap only. |
| Must the app use in-app purchase? | **Yes, on both stores, and no exception covers the UAE.** Apple 3.1.1 and the Google Play payments policy. A link or call to action to the web is **forbidden in the UAE storefront** (Apple 3.1.1(a)). |
| Commission | **15%** on Apple (Small Business Program, up to US$1M proceeds a year) and **15%** on Google (inferred: Google's page never names the UAE, but the UAE is not in the list of new-structure markets, so it falls under "all remaining markets": 15% on the first US$1M a year, then 30%). Otherwise 30%. |
| Pricing to net AED 100 | **Apple:** AED 123.53 shown at 15%, AED 150.00 at 30%, **only if Apple withholds 5% UAE VAT** (not confirmed; see 3.5). **Google:** AED 117.65 at 15%, AED 142.86 at 30%, because a UAE developer determines, charges and remits VAT themselves and Google withholds none. |
| Files-only upload and Apple 5.2.3 | Keeps the app clear of the "save, convert, or download media from third-party sources" limb. 5.2.1 and 5.2.2 still apply, so be ready to show that users hold the rights. |

## 1. Stripe

### 1.1 Clauses that could catch this service

Source for all list quotes: [Prohibited and Restricted Businesses](https://stripe.com/legal/restricted-businesses), "Last updated: 2026-09-22". Contract: [Stripe Services Agreement, General Terms](https://stripe.com/ae/legal/ssa) (UAE users contract with Stripe Payments Europe, Limited; Irish law; ICC arbitration in Dublin, Regional Terms 13.1 and 13.2).

| # | Clause (exact) | Class | Could it catch Sonobolt? | How Sonobolt differs | Residual risk |
|---|---|---|---|---|---|
| 1 | "Sales or distribution of music, movies, software, or any other licensed materials without appropriate authorization" (under "Products and services that infringe on intellectual property rights") | Prohibited | Only if Sonobolt sells or distributes music. | It sells a mixing **service** (AED 100 per hour of mix). No catalogue, no streaming, no music supplied. The customer supplies the audio and warrants the rights (Terms 6.2, separate tick per job, 6.1). The only thing delivered is the customer's own derived mix, to that customer. | Low on the literal words. The word "authorization" turns on the customer's rights, which Sonobolt does not verify (Copyright Policy section 1 says uploads are not reviewed for rights). |
| 2 | "Any other products or services that directly infringe or facilitate infringement upon the trademark, patent, copyright, trade secrets, proprietary, or privacy rights of any third party" | Prohibited | **This is the real exposure.** A customer who uploads a pirated or unlicensed track and receives a mix has used the service to infringe. "Facilitate" is wide. | Rights warranty per job (Terms 6), take-down on valid notice and repeat-infringer termination (Terms 12, Copyright Policy), evidence record (Terms 6.4), hash block list for noticed files, no public sharing. These show a system built to stop infringement, but they do not make the risk zero. | **Medium.** Discretionary. This is what pre-approval has to settle. |
| 3 | "Cyberlocker and file-sharing services" (under Restricted Businesses: "require additional due diligence"; "Stripe might not be able to grant approval") | Restricted | A 24-hour download link for a file could be read as file hosting. | One recipient: the customer who made the order. No uploads for others, no public pages, no search, no user-to-user sharing (Terms 3.2). The link carries only that customer's finished mix and is deleted after 24 hours (Terms 9.1). Songs and stems are deleted when the mix is ready. | Low to medium. A reviewer reading only "download link" could misclassify it. Describe it as a delivery link for a processing job. |
| 4 | "Platforms that host or distribute third-party content and enable content creators to: ... Sell exclusive content or digital goods" (Content creation platforms) | Restricted | No. There is no marketplace and no payment to creators. | The FAQ says creators selling "directly to your customers" need no pre-approval ([FAQ](https://support.stripe.com/questions/prohibited-and-restricted-businesses-list-faqs)). | Not applicable. |
| 5 | SSA 1.2(a)(ix): users must not "use the Services to conduct a Prohibited or Restricted Business ... unless Stripe has pre-approved the respective Prohibited or Restricted Business in writing" | Contract | Bites if a clause above applies. | This is the hook for written pre-approval. | See 1.3. |
| 6 | SSA 10.1 (Suspension): Stripe may suspend if "Stripe reasonably believes User is engaged in a business or activity that may be unlawful, enables or facilitates (or may enable or facilitate) illegal or prohibited transactions, may be harmful to a third party, or otherwise presents an unacceptable risk to Stripe" | Contract | Yes: a rights-holder complaint about one customer's upload could trigger it. | Operational answer: act on notices within hours (Copyright Policy), keep a log. | **A standing risk even after approval.** Hence a backup provider (section 4). |
| 7 | List, Prohibited Uses of Stripe Products: use of Stripe "with false, manipulated, inaccurate, or misleading information regarding ... the nature of the business" | Prohibited use | Yes, if the application understates the service. | Describe the service exactly as the draft in section 5 does. Do not choose a vaguer industry category to avoid review. | Avoidable. |

Two points about what Stripe's list does **not** say. It has no clause on "digital content" or "digital goods" as such, and none on audio processing or software services in general. Its Restricted Businesses text also says: "If we do provide approval, note that the approval is specific to each service offer, and it may be modified or revoked by Stripe at any time per the terms of the Stripe Services Agreement." So approval lowers risk; it does not remove it.

**Verdict.** Sonobolt is not a listed prohibited business. It is **conditionally supportable**: clause 2 (facilitating infringement) and clause 3 (file-sharing) are the two readings that could stop it, and both are discretionary. Plan on asking before applying (1.3), keep a second provider ready, and do not take card payments until the written answer is in.

### 1.2 Is Stripe available to a UAE sole establishment, and what does onboarding need?

Sources: [UAE account activation requirements](https://support.stripe.com/questions/uae-account-activation-requirements), [UAE business verification requirements](https://support.stripe.com/questions/uae-business-verification-requirements), [Stripe global availability](https://stripe.com/global). Re-checked in a browser on 8 Nov 2026 (the first fetch returned an empty shell).

- **Available:** yes. The UAE has its own activation and verification pages.
- **Business types listed:** "sole establishments, free zone establishments or branches of sole establishments", LLCs, free zone LLCs and branches of LLCs.
- **Document for a sole establishment:** "Trade license or freelancer permit issued within the UAE". The verification page says: "We cannot support users who do not have a trade license/permit or whose trade license/permit was issued outside of the UAE." It must be "valid, non-expired".
- **The E-Trader licence is not named anywhere.** The Dubai E-Trader (Professional) licence is a trade licence issued by Dubai DET, so it plausibly qualifies, but the pages never say so. **Ask in the Stripe message** (section 5). Do not assume.
- **No premises address on the licence:** the UAE pages **do not state** an address or Ejari requirement. [not found] Whether Stripe asks for a business address in the Dashboard is unconfirmed; the owner will see it at activation.
- **Bank account:** a sole establishment or free zone establishment may use a **personal bank account**; the name on the statement must be the owner's name as on the Stripe account. A corporate account is not required. The document is a bank statement or bank letter, dated within 6 months, showing the account owner name and number. The bank must be on Stripe's supported UAE banks list.
- **People:** "The only individual person on your Stripe account must be the business owner" (or the manager if the licence lists only a manager). Passport and Emirates ID in colour; residence visa is optional for Emirates IDs issued on or after 11 April 2022. If the licence lists managers as well as the owner, each is added as a Controller.
- **Format:** PDF, or JPEG/PNG of the original. No screenshots.
- **No MoA, no VAT certificate** is asked of a sole establishment.
- **Fees ([UAE pricing](https://stripe.com/ae/pricing)):** 2.9% + AED 1.00 per successful domestic card transaction; +1% for international cards; +1% if currency conversion is needed; no setup or monthly fees. Disputes AED 60.00 received (and again AED 60.00 each to counter or appeal; the countered fee is returned on a won dispute). On a one-hour order (AED 100) the domestic fee is AED 3.90 (3.9%); on eight hours (AED 800) it is AED 24.20 (3.0%).
- **Payouts:** AED to a UAE bank account. [Payouts docs](https://docs.stripe.com/payouts): the first payout is typically scheduled "within 7-14 days, depending on your industry, country of operation and risk level". Later schedule (daily, weekly, monthly, manual) is set in the Dashboard; UAE uses business days. The ongoing "T+n" for the UAE is **[not found]** on the pages read.
- **Apple Pay and Google Pay on the web:** Stripe's [Apple Pay page](https://docs.stripe.com/apple-pay) says "For Payment Links or hosted Checkout, Apple Pay works with no additional configuration." The wallet pages list "Apple-supported" and "Google-supported" locations rather than naming the UAE, so confirm in a sandbox. On iOS, see section 3.
- **API quality for a Python web app:** best of the field. Official Python SDK (current major version 16.0.0 per Stripe's own best-practice notes), Checkout Sessions (hosted), signed webhooks, idempotency keys, sandboxes, restricted API keys. Build notes: use `StripeClient`, Checkout Sessions with no `payment_method_types` (dynamic methods), fulfil in a webhook handler for `checkout.session.completed` and `checkout.session.async_payment_succeeded`, use a restricted `rk_` key, one sandbox per environment. Terms 10.2 sets the quote as the maximum and the final price by delivered length; authorise the quote and capture the final amount (manual capture) is one way to avoid refunding after capture. Check how long an authorisation lasts against the 96-hour job limit before choosing; decide at build time.

### 1.3 Is pre-approval possible, and how is it requested?

What Stripe says:

- FAQ: "Stripe might be able to support businesses on its Prohibited and Restricted Businesses list with explicit prior approval. Certain categories, including illegal products or services, are never eligible. Stripe's review upon account activation ultimately determines whether a business is supported." ([FAQ](https://support.stripe.com/questions/prohibited-and-restricted-businesses-list-faqs))
- List, Restricted Businesses: "When you create your Stripe account, you will be asked to provide additional information (such as proof of relevant licenses or more details about your business model) to confirm your eligibility to use Stripe."
- SSA 1.2(a)(ix): use is allowed for a restricted business "unless Stripe has pre-approved the respective Prohibited or Restricted Business in writing". SSA 11.17(e): "Unless expressly stated otherwise, any consent or approval that may be given by a party (i) is only effective if given in writing and in advance", and (ii) may be given or withheld in the party's "sole and absolute discretion". So a pre-approval is only worth having in writing, and Stripe is free to refuse it.
- The list closes with "If you have questions about prohibited and restricted businesses, you can contact us."

What I could **not** find: a dedicated pre-approval form or a named team. The documented routes are (a) the disclosure at account activation, and (b) writing to Stripe through the support site or the sales contact page ([stripe.com/ae/contact/sales](https://stripe.com/ae/contact/sales)). The 4 November legal pack noted that Stripe's UAE support page returned nothing; that page does load now.

**Recommended route.** The owner sends the section 5 message through Stripe's contact channel **before** applying, then describes the business identically in the application. Keep the reply as the written pre-approval (SSA 1.2(ix)). If Stripe replies only "apply and we will review", treat that as no pre-approval and apply with an early, small first month.

## 2. UAE alternatives

Merchant profile used for every check: sole establishment, Dubai DET **E-Trader (Professional) licence** (not a mainland LLC, not a free-zone company), activities "Portal" and "Computer Systems & Communication Equipment Software Design", not VAT-registered, **no physical address on the licence**, tickets of about AED 10 to AED 800, UAE only, Python backend, mobile app later.

**Headline: no alternative's own pages say whether an E-Trader licence with no premises address and no VAT number is accepted.** Each needs a written question. The "E-trader/address" column records what each says about the closest thing.

### 2.1 Summary matrix

| Provider | Sole establishment / E-Trader / no address / no VAT | Fees (published) | Payout | Apple Pay / Google Pay | Music, media or IP clause | Python API |
|---|---|---|---|---|---|---|
| **Stripe** | Sole establishments listed. E-Trader not named. Personal bank account allowed. No VAT or address stated. | 2.9% + AED 1.00; +1% international; no setup or monthly | First payout 7-14 days; then your schedule | Yes on hosted Checkout (UAE named: not on the pages read) | IP clause 2 and cyberlocker clause 3 (section 1) | Excellent |
| **Tap Payments** | Freelancers named as eligible. E-Trader not named. Asks for proof of address (Ejari, utility bill or bank statement). | 2.75% + AED 1 local cards; 3.50% + 1 regional; 3.75% + 1 global; +5% VAT; setup and monthly fee not stated | 5 business days, then Tuesday payouts; minimum AED 1,000 for individuals | Apple Pay yes; Google Pay yes but enabled by Tap | None found | Good REST, no SDK |
| **Telr** | Sole proprietors can apply; "A valid trade license is mandatory". E-Trader and VAT not mentioned. Contact page must show an office address and PO Box. | Startup AED 249/month with 0% + 0 local below AED 10,000 a month; 2.25% + 0.50 with no monthly fee only at AED 50,000+ a month; +0.50% international; +5% VAT | Set in dashboard; initial hold and rolling reserve possible | Apple Pay in all plans; Google Pay enabled by Telr | Bars "Sales or distribution of music ... WITHOUT APPROPRIATE AUTHORIZATION" | Hosted JSON page, no SDK |
| **Ziina** | Professional account needs no trade licence (limit AED 50,000/month); Business account needs a licence (AED 2M/month). Licence types not named. Cash-out to a personal account. | 2.6% + AED 1; +1.5% international or non-AED; refunds and cash-out free; chargeback up to AED 98 | About 12 hours to 5 business days (pages disagree) | Both on the gateway | Prohibits "Cyberlockers and anonymous file-hosting platforms"; restricts "Content creator platforms" | REST, no SDK |
| **PayTabs** | UAE pages list a Freelancer path and a single-owner path (licence + MoA). E-Trader not named. | No UAE rate card published | Weekly (Mondays), 24-48 hours after initiation | Apple Pay yes; Google Pay not found | Prohibited heading "File Hosting / Sharing and Cyberlockers" | No Python SDK |
| **Checkout.com** | Needs a trade licence **and a tax registration document and number**. No VAT means likely blocked. | Custom; "No setup fees", "No account maintenance fees" | AED is T+2 | Both; Google Pay needs enabling | "High-risk file hosting/sharing and cyberlockers" | Official Python SDK |
| **Amazon Payment Services** | "A registered company is necessary", corporate bank account, tax card, proof of address. | 2.80% + AED 1.0 under AED 300,000/month; AED 200 monthly; no setup | Weekly | Apple Pay needs your own Apple Developer account; Google Pay not documented | "Sale or violation of Intellectual property rights"; "Web developing"; "Software/Graphic designing" | No Python SDK |
| **N-Genius (Network International)** | Website needed, no store; "Small businesses and startups can enquire". Licence types not named. | Custom, none published | "Next working day" appears only for the POS app | Both, via relationship manager | Agreement PDF returned 403, not read | REST, unsigned webhooks |

### 2.2 Provider detail

**Tap Payments (backup 1).**
- Eligibility: [business types FAQ](https://support.tap.company/en/support/solutions/articles/153000140292) says freelancers can sign up. E-Trader is not named. The [document checklist](https://support.tap.company/en/support/solutions/articles/153000242639) asks for a licence, signatory ID, owner details, business bank IBAN proof, proof of company address (Ejari, utility bill or bank statement) and a live website with refund, privacy and terms pages. A bank statement showing the owner's address is probably enough for a home-based licence, but confirm.
- Activation usually within 3 business days ([article](https://support.tap.company/en/support/solutions/articles/153000140318)).
- Fees: [UAE terms](https://tap.company/en-ae/terms-and-conditions). Minimum payout AED 100 for corporates and AED 1,000 for individuals; a payout below the minimum costs AED 15 ([payout article](https://support.tap.company/en/support/solutions/articles/153000140304)). The terms say "T+5 daily" for AED wallets while the support article says 5 business days then Tuesdays: ask which applies.
- IP: no music, copyright or file-sharing clause in the terms or the business-types FAQ; no standalone prohibited list found.
- API: [Charge API](https://developers.tap.company/reference/create-a-charge) with hosted page, `reference.idempotent`, HMAC-SHA256 `hashstring` on webhooks ([webhook docs](https://developers.tap.company/docs/webhook)). SDKs for Flutter, iOS, Android and React Native help the later app. No Python SDK; plain `requests` is enough.

**Telr (backup 2).**
- Eligibility: [terms](https://telr.com/terms-and-condition) say sole proprietorships can apply; [pricing](https://telr.com/pricing) says "A valid trade license is mandatory". Documents ([checklist](https://telr.com/documents-checklist)): trade licence, owner passport and visa, MoA or similar, 3 months of bank statements or a bank letter. The [website checklist](https://telr.com/website-checklist) wants an office address and a P.O. Box on the Contact page: a risk for a home-based licence. Approval time not stated.
- Fees ([pricing](https://telr.com/pricing)), by monthly volume: Startup (AED 0 to 9,999) AED 249/month with a "0% + 0" local card fee (the flat fee appears to cover it; confirm with Telr); Entry (AED 10,000 to 24,999) AED 199/month with 2.45% + AED 1; Small (AED 25,000 to 49,999) AED 99/month with 2.35% + AED 0.50; Medium (AED 50,000+) no monthly fee with 2.25% + AED 0.50; custom above AED 500,000. At launch volumes Sonobolt sits in Startup, so budget AED 249 a month. International cards +0.50%. 5% VAT on fees. No setup fee listed. Payout account must be owned by you at a UAE or KSA bank.
- IP ([prohibited list](https://telr.com/prohibited-and-restricted-lines-of-businesses)): "Sales or distribution of music, movies, modifications chips, hacking and cracking materials, copyright unlocking devices" and unauthorised copies. This is close to Stripe's clause 1 and no worse. No file-sharing clause found.
- API: no SDK; [JSON hosted page](https://telr-api.readme.io/reference/payment-page.md); webhook check is SHA-1, not HMAC; duplicates caught only by a unique `cartid`.

**Ziina (last resort).** Lowest barrier, weakest fit. Fees at [ziina.com/fees?tab=business](https://ziina.com/fees?tab=business). Its own help pages disagree on whether a licence is needed at sign-up ([verification](https://intercom.help/ziina-8bdf318a7612/en/articles/12607091-what-are-the-document-requirements-and-steps-for-business-account-verification-and-activation-on-ziina), [cash-out to a personal account](https://intercom.help/ziina-8bdf318a7612/en/articles/8408412-can-i-cash-out-to-my-personal-bank-account)). [Prohibited](https://intercom.help/ziina-8bdf318a7612/en/articles/14653410-what-are-the-prohibited-industries-and-business-models): "Cyberlockers and anonymous file-hosting platforms". [Restricted](https://intercom.help/ziina-8bdf318a7612/en/articles/14653427-what-are-the-restricted-industries-and-business-models): "Content creator platforms" and "Media publishers and production companies" (a music-mixing service might be reviewed under these). API at [docs.ziina.com](https://docs.ziina.com/): payment intents, refunds, webhooks with an optional HMAC header and 4 fixed source IPs; no idempotency key documented. A wallet-style product is a weaker base for a business that needs chargeback handling and receipts.

**PayTabs.** [UAE onboarding](https://ai.paytabs.com/en/onboarding-documentation/) lists a Freelancer path and a single-owner path. No official UAE rate card (the pricing page shows Saudi figures; older support snippets quoting 2.85% + AED 1 with a US$250 setup are unverified). [FAQ](https://ai.paytabs.com/en/faq/) prohibits "File Hosting / Sharing and Cyberlockers" and "Any form of Copyright infringement". That is the clearest file-sharing exclusion among the local providers, so it needs written pre-clearance before any application.

**Checkout.com.** Needs "a trade licence and a tax registration document" with a tax registration number ([verify your business](https://support.checkout.com/hc/en-us/articles/15455000851346-Verify-your-business)); the website must show the merchant address at checkout ([verify your website](https://support.checkout.com/hc/en-us/articles/15455392982802-Verify-your-website)); a bank letter is not accepted, a statement with IBAN is ([bank accounts](https://support.checkout.com/hc/en-us/articles/15455498491282-Verify-your-bank-accounts)). [Eligibility](https://support.checkout.com/hc/en-us/articles/15260165363602-Check-your-eligibility-to-become-a-customer) prohibits "High-risk file hosting/sharing and cyberlockers" and "Infringing any duly registered copyrights/trademarks or other violation of intellectual property rights". The API is excellent (official Python SDK, `Cko-Idempotency-Key`), but the VAT and address requirements clash with Sonobolt's licence, so it is not a launch option.

**Amazon Payment Services.** [Before you start](https://paymentservices.amazon.com/before-you-start) asks for a trade licence or commercial registration, an active corporate bank account and a website open to review. The [FAQ](https://paymentservices.amazon.com/support-center/faq) adds "Unfortunately a registered company is necessary" (answer to whether it works with individuals; whether an e-trader counts is not stated) and that approval "usually takes 20-30 days after all required documents are submitted" (also on the [contact page](https://paymentservices.amazon.com/contact)). The FAQ prohibits "Sale or violation of Intellectual property rights", "Web hosting", "Web developing" and "Software/Graphic designing", and Sonobolt's licensed activity is "Computer Systems & Communication Equipment Software Design". Ask underwriting before applying; not a launch option.

**N-Genius.** Sold through Network International's relationship managers ([self-onboarding](https://www.network.ae/en/contact-us/merchant-self-onboarding), [setup](https://docs.ngenius-payments.com/docs/getting-started-set-up-n-genius.md)). Nothing is published on fees or prohibited businesses; the UAE merchant agreement PDF returned HTTP 403 to the fetch tools and was not read, so read it by hand. Webhooks are unsigned and not retried. Keep for a later, higher-volume phase.

### 2.3 What to ask each of Tap and Telr (one short question each, to be approved by the owner before sending)

1. Do you accept a Dubai DET E-Trader (Professional) licence for a sole establishment, with no VAT registration and no physical premises address on the licence?
2. Which proof of address do you accept for a home-based e-trader?
3. Is a service that mixes customers' own uploaded audio into one MP3 (no music sold or hosted) within your prohibited-business rules?
4. Settlement time, payout minimum and any setup fee.

## 3. Mobile app

### 3.1 Does Apple require in-app purchase?

Source: [App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/), "Last Updated: October 16, 2026".

**Yes. Strong reading (about 90%).** A mix is digital audio that the app orders, receives and plays.

- 3.1.1: "If you want to unlock features or functionality within your app, (by way of example: subscriptions, in-game currencies, game levels, access to premium content, or unlocking a full version), you must use in-app purchase."
- 3.1.1(a): link-out entitlements "are limited to use only in specific storefronts of the App Store". "In all other storefronts, except for the United States storefront, ... apps and their metadata may not include buttons, external links, or other calls to action that direct customers to purchasing mechanisms other than in-app purchase." The UAE is one of those other storefronts.
- 3.1.3(e) exception: "If your app enables people to purchase physical goods or services that will be consumed outside of the app, you must use purchase methods other than in-app purchase". A mix file is not a physical good, and a mixing job is not a real-world service. **Weak reading (about 10%).** Do not build on it.
- 3.1.2 (subscriptions) fits a recurring plan, not pay-per-mix. 3.1.3(f) (free companion to "VoIP, Cloud Storage, Email Services, or Web Hosting") does not list this service.
- 3.1.1 credits: "Any credits or in-game currencies purchased via in-app purchase may not expire, and you should make sure you have a restore mechanism for any restorable in-app purchases."

### 3.2 Does Google Play require Play Billing?

**Yes. Strong reading (about 90%).** [Payments policy](https://support.google.com/googleplay/android-developer/answer/9858738): "Play-distributed apps requiring or accepting payment for access to in-app features or services, including any app functionality, digital content or goods (collectively "in-app purchases"), must use Google Play's billing system for those transactions unless Section 3, 8, or 9 applies." The physical exemption covers physical goods and "physical services (such as transportation services, cleaning services, airfare, gym memberships, food delivery, tickets for live events)". Steering is barred: "Other than the conditions described in Section 3, Section 8, and Section 9, apps may not lead users to a payment method other than Google Play's billing system."

### 3.3 Is there a UAE exception?

**No, as of 8 Nov 2026.** Not found on any official list.

- **Apple:** the external-purchase and alternative-payment programmes cover the US storefront, the EU/EEA, the Netherlands (dating), Russia, South Korea, Brazil (iOS 26.5 and later) and Japan (iOS 26.2 and later). Sources: [StoreKit External Purchase](https://developer.apple.com/documentation/storekit/external-purchase) and the [allowed-regions entitlement](https://developer.apple.com/documentation/bundleresources/entitlements/com.apple.developer.storekit.custom-purchase-link.allowed-regions) (codes `br`, `jp` and EU states; no `ae`). This is absence from every list read, not a sentence saying the UAE is excluded. The Epic v. Apple dispute is a US-storefront matter ([secondary] reports conflict on dates) and does not change the UAE.
- **Google:** [billing choice](https://support.google.com/googleplay/android-developer/answer/17161464) (Australia, Japan, UK, EEA, US), [user choice billing](https://support.google.com/googleplay/android-developer/answer/13821247) (Australia, Brazil, Indonesia, Japan, South Africa, UK, EEA, plus Korea, India and the US in separate sections) and [external offers](https://support.google.com/googleplay/android-developer/answer/14372887) ("limited to EEA users"). No UAE.
- **Consequence:** in the UAE app, no button, link or price pointing to the website. Apple allows communication outside the app: 3.1.3 says "Developers can send communications outside of the app to their user base about purchasing methods other than in-app purchase."
- **Apple Pay in the app:** Stripe's docs state: "In other regions, your iOS app can't accept Apple Pay for digital products, content, or subscriptions." ([Stripe Apple Pay](https://docs.stripe.com/apple-pay), "App Store in-app purchase rules for Apple Pay") Stripe's digital-goods routes (in-app card payments on Android, an external payment page on iOS) are documented for the US and EEA only. So Stripe cannot be the in-app processor in the UAE.

### 3.4 Commission

- **Apple:** [Small Business Program](https://developer.apple.com/app-store/small-business-program/): "Existing developers who made up to 1 million USD in proceeds in the prior calendar year for all their apps, as well as developers new to the App Store, can qualify for the program and the reduced commission." Rate: "15% on paid apps and Apple In-App Purchases"; otherwise 30% ([What's included](https://developer.apple.com/programs/whats-included/)). Proceeds are "sales net of Apple's commission and certain taxes and adjustments". To enrol: be the Account Holder, accept the Paid Apps agreement in App Store Connect, list associated developer accounts. If the year passes US$1M, "the standard commission rate will apply to future sales". Sonobolt would qualify as a new developer. The further 10% tier is tied to EU alternative terms on that page; plan on 15%.
- **Google:** [service fees](https://support.google.com/googleplay/android-developer/answer/112622). The 2026 restructure applies only to "Australia, the European Economic Area, Japan, United Kingdom, or United States". "For all remaining markets until the announced updated service fees are rolled out globally": 15% on the first US$1M of a developer's revenue a year, 30% above it, 15% for subscriptions. The page never names the UAE, so that it falls under "remaining markets" is **an inference** (it is not in the new-structure list). How the 15% tier is enrolled is **[not found]** on that page; check in Play Console.
- **UAE VAT:** Google's [tax page](https://support.google.com/googleplay/android-developer/answer/138000): developers in the UAE are "responsible for determining, charging, and remitting VAT" on in-app purchases, and Google "calculate[s] the service fee off the net price". Sonobolt is not VAT-registered, so the owner needs advice on Google VAT before launch. For Apple, the August 2026 exhibits to Schedule 2 and 3 appear to list the UAE with Apple collecting and remitting tax **[my reading of a PDF layout; confirm in App Store Connect]**.

### 3.5 Pricing under in-app purchase

The web price is AED 100 per hour, charged per minute, with a quote and a refund of the difference (Terms 10.1 to 10.2). In-app purchase does not fit that shape: each purchase is one fixed product, and refunds are decided by the store.

Proposal (design only, needs the owner's decision and a Terms change to 10.4):

1. **Sell consumable minute packs or hour blocks**, for example 15 minutes, 1 hour, 2 hours, 4 hours, 8 hours. Enforce the 8-hour cap and store the entitlement on the server.
2. **A job reserves its quote from the user's balance and returns the unused minutes** when the delivered length is shorter. That mirrors Terms 10.2 without needing a store refund. Because "credits ... may not expire" on Apple, the balance must not lapse; apply the same on Android to keep one rule.
3. **Gross-up so the net matches the web. The two stores differ.** Net of N after commission c needs a price of N / (1 - c).
   - **Apple:** if Apple withholds 5% UAE VAT from the shown price, the displayed price is N / (1 - c) x 1.05: for AED 100 net, **AED 123.53 at 15%** (117.65 before VAT) and **AED 150.00 at 30%** (142.86 before VAT). **This is conditional and unconfirmed.** Apple defines proceeds as the price minus "applicable taxes" without naming the UAE in the pages read; only 2018 press mentions UAE VAT collection by Apple, and the August 2026 exhibit layout I read is ambiguous. If Apple withholds nothing, the numbers are 117.65 and 142.86, as for Google. Confirm in App Store Connect's tax section before setting prices.
   - **Google:** a UAE developer "determine[s], charg[es], and remit[s]" VAT themselves ([tax page](https://support.google.com/googleplay/android-developer/answer/138000)), so nothing is withheld from the sale price. To net AED 100 you need **AED 117.65 at 15%** and **AED 142.86 at 30%** shown. Sonobolt has no VAT registration (Terms 10.3), so the shown price is the total; if the owner registers for VAT later the VAT inside the price lowers the net, and the numbers must be redone.
   - Absorbing the commission instead leaves AED 85 (15%) or AED 70 (30%) per AED 100 sold. These are my arithmetic on the stores' stated bases; check the actual proceeds in App Store Connect and Play Console.
4. **AED price points.** Apple offers 900 price points plus "a custom price point option in each storefront" ([In-App Purchase](https://developer.apple.com/in-app-purchase/)); whether an exact AED value is selectable was **[not retrieved]** (JavaScript-rendered pages). Google shows local currency and lists AED for the UAE.
5. **Do not show the web price in the app.** In the UAE storefront no price comparison or link is allowed.

### 3.6 Reader or companion route (a possible cheaper shape)

[Apple's reader app page](https://developer.apple.com/support/reader-apps/): the External Link Account Entitlement "can be used by approved reader apps distributed in any country or region where the App Store is available", which includes the UAE. Reader apps provide "magazines, newspapers, books, audio, music, or video" as "the primary functionality". Requirements: sign-in, access to content "previously purchased outside of the app", no in-app purchase while using the entitlement, and no price in the link text. Guideline 3.1.3(a): "Apps may allow a user to access previously purchased content or content subscriptions (specifically: magazines, newspapers, books, audio, music, and video)."

A sign-in-and-download app, with upload and payment on the website only, fits the words. **Fit is weak to moderate (about 30 to 40%).** The app's main job would be a shelf for a generated file, not consuming a media catalogue; Apple's 4.2 asks for an app that is more than "a repackaged website"; and any in-app upload-and-order flow takes it out of the reader category. Google has no reader exemption (the payments policy's steering ban applies; a download-only app with no purchase UI is not explicitly addressed). **Ask App Review before building**, as the 4 Nov brief already advised.

### 3.7 Apple 5.2.3 and files-only upload

5.2.3: "Apps should not facilitate illegal file sharing or include the ability to save, convert, or download media from third-party sources (such as Apple Music, YouTube, SoundCloud, Vimeo, etc.) without explicit authorization from those sources. Streaming of audio/video content may also violate Terms of Use, so be sure to check before your app accesses those services. Authorization must be provided upon request."

- **Files-only upload keeps the app out of the second limb.** The app never fetches from a third-party service, never takes a URL, never rips a stream. The user supplies a file already on the device or in the Files app.
- **"Facilitate illegal file sharing":** the only file that leaves the app is the user's own finished mix, to that user, by a private link that expires in 24 hours (Terms 3.2, 9.1). There is no public page and no user-to-user sharing. Keep that true in the app: no share-to-others feature for the link, no public profile.
- **5.2.1 and 5.2.2 still apply** ("Authorization must be provided upon request"). Have the per-job rights tick, the Terms 6.2 warranty, and the take-down path ready to show; demo and screenshot material must be the owner's own or licensed tracks.
- **Guideline 1.2** (user-generated content) names "AI content creation apps" and intellectual property infringement, and wants a filtering method, a report mechanism, a way to block abusive users and published contact information. Private single-user output makes it lighter, but build the report path and published contact anyway. Google's [UGC policy](https://support.google.com/googleplay/android-developer/answer/9876937) and [IP policy](https://support.google.com/googleplay/android-developer/answer/9888072) ("Developers may be required to provide evidence of their rights to use copyrighted content") point the same way.

## 4. Ranked recommendation

### 4.1 Web

| Rank | Provider | Role | Why | Condition |
|---|---|---|---|---|
| 1 | **Stripe** | Primary | Only provider whose own pages list sole establishments and accept a personal bank account; simplest pricing; hosted Checkout with Apple Pay and Google Pay; Python SDK and webhooks make the pay-then-fulfil flow and the refund-the-difference rule (Terms 10.2, 10.6) straightforward. | Written reply to the section 5 message, and confirmation that the E-Trader licence is accepted. |
| 2 | **Tap Payments** | Backup, open in parallel | Names freelancers; published UAE rates; no music or file-sharing clause found; activation in about 3 days; iOS and Android SDKs for later. | Confirm E-Trader and proof-of-address; payout minimum is AED 1,000 for individuals. |
| 3 | **Telr** | Second backup | Names sole proprietors; fixed monthly or no-monthly plans; IP clause is close to Stripe's. | Contact-page address rule; initial hold and reserve. |
| 4 | **Ziina** | Bootstrap only | Lowest entry barrier. | Not for steady use: wallet-style, restricted "Content creator platforms". |
| - | Checkout.com, Amazon Payment Services, PayTabs, N-Genius | Not now | VAT-number, registered-company, file-sharing and bank-sold barriers (section 2). | Revisit with a LLC or VAT registration. |

A second provider matters more than usual here. Stripe may suspend if it "reasonably believes User is engaged in a business or activity that may be unlawful, enables or facilitates (or may enable or facilitate) illegal or prohibited transactions" (SSA 10.1) after one complaint. Having Tap or Telr approved **before** launch is the continuity plan; this also matches the risk row in `RED-TEAM.md` ("have a second payment provider ready").

### 4.2 In-app

1. **Now: no app.** The website is mobile-friendly; add-to-home-screen covers phones. No store commission, no IAP engineering.
2. **When the app is built, in this order of preference:**
   - **Option A (default): IAP consumables** on both stores at 15%, with the minute balance and gross-up in section 3.5. It is the only route with no rejection risk from 3.1.1.
   - **Option B: reader-style companion** (sign-in and download only; upload and pay on the web). Cheaper but 30 to 40% fit; ask App Review before building. If accepted, Terms 10.4's mention of app-store purchases can stay as is.
3. **Never** put a web link, web price or "buy on our site" message in the UAE storefront app.
4. Enrol in the Apple Small Business Program and the Play 15% tier on day one.

### 4.3 What the owner decides or does (nothing here has been done)

| # | Action | Who |
|---|---|---|
| 1 | Approve, edit or reject the Stripe message in section 5, then send it through Stripe's contact page himself | Owner |
| 2 | Confirm the Terms and Copyright Policy URLs the message links are live (`sonobolt.com` did not answer from this machine on 8 Nov) | Owner |
| 3 | Approve the section 2.3 questions to Tap and Telr | Owner |
| 4 | Decide in-app shape (A or B) before the app is designed | Owner |
| 5 | Ask an accountant: Google VAT for a non-registered UAE developer; whether Apple collects UAE VAT on a local developer | Owner |
| 6 | If Stripe declines or Tap or Telr becomes the primary, edit `docs/legal/TERMS.md` clause 10.4 ("operated by Stripe on the web") and clause 14 ("payment through Stripe"), the Privacy Policy processor table (`PRIVACY.md`, Stripe row), and bump `TERMS_VERSION` | Owner decides; text change after |

## 5. Draft message to Stripe support (not sent)

For the owner's approval. Edit the bracketed items. Keep it as short as it is. It claims only what the Terms and Copyright Policy say. It states the limit (uploads are not reviewed for rights) rather than hiding it.

> **Subject:** Pre-approval request: DJ-mix service on customer-owned audio (UAE)
>
> Hello,
>
> We plan to apply for a Stripe account for Sonobolt, a UAE-only online service that turns a customer's own uploaded songs into one DJ-style MP3 mix, and we would like written confirmation, before we apply, that this business is supportable or a list of what Stripe needs from us. We have read the Prohibited and Restricted Businesses list (updated 22 September 2026) and want to be sure we are not caught by "Sales or distribution of music, movies, software, or any other licensed materials without appropriate authorization", by "Any other products or services that directly infringe or facilitate infringement upon ... copyright", or by "Cyberlocker and file-sharing services".
>
> How the service works:
> - The customer uploads audio files they hold the rights to and chooses a length. Files only: there is no link or streaming-service import. Software produces one MP3 mix.
> - We do not sell, license or stream music. We have no catalogue; we store only the customer's own files while processing, and the finished mix for 24 hours. There are no public pages and no sharing between customers.
> - Before each job the customer ticks a separate box confirming they hold every right needed in each file (Terms, clause 6). We keep a record of the confirmation.
> - We delete the uploaded songs and stems as soon as the mix is ready. The finished mix is available to that customer only, by a private link, for 24 hours, and is then deleted (Terms, clause 9).
> - Our Copyright Policy names a copyright agent. On a valid notice we stop the job and disable the link, and we terminate repeat infringers (Terms, clause 12).
> - Price is AED 100 per hour of mix, up to 8 hours, charged in AED by card. Launch is UAE only.
>
> To be accurate about a limit: we do not check uploads for rights ourselves; we rely on the customer's confirmation and on notices.
>
> The operator is quotesdone technologies, a Dubai sole establishment holding a Dubai DET E-Trader (Professional) licence with no VAT registration. Could you also confirm that this licence is accepted as the "trade license" for a sole establishment, and tell us what business address, if any, Stripe needs?
>
> Terms: [TERMS URL]. Copyright Policy: [COPYRIGHT POLICY URL].
>
> Thank you,
> [OWNER NAME], owner, quotesdone technologies
> [CONTACT EMAIL AND PHONE]

Before sending: (a) replace the three placeholders; (b) do not attach the licence (Stripe will ask for it in the Dashboard); (c) apply afterwards with the same description, and do not pick a vaguer industry category.

## 6. Gaps and limits

- E-Trader acceptance is **unconfirmed for every provider**, Stripe included.
- Stripe: no dedicated pre-approval form found; UAE settlement "T+n" and whether a business address is requested at activation are not on the pages read; Apple Pay and Google Pay UAE availability is inferred from Stripe's "Apple-supported" and "Google-supported" locations wording.
- Network International's merchant agreement PDF (403), PayTabs' login-gated pricing articles, Tap's standalone prohibited list (none found), and Amazon's fuller legal documents were not read.
- Apple AED price points and Google's 15% tier enrolment mechanism were not retrieved. Epic v. Apple is covered by secondary sources only.
- UAE consumer-protection rules on stored credit and on expiry, UAE VAT registration, and TDRA media-content rules were not researched here.
- Page text from fetch tools can be summarised by a model; the clauses quoted from Stripe's own list, agreement and FAQ were read from the raw pages or in a browser. The other providers' clauses came from fetch tools and a browser and should be re-read before any application.
- Fees and policies change. Re-read before launch, and again before each application.
