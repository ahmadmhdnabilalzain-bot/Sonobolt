# DJAI legal brief

> **Note added 5 November 2026.** This brief is a dated record, not the current position. Superseded since: its advice on the EU and UK is replaced by `CHECKLIST.md` section 5, where the owner is choosing which countries to sell in. Every "48 hours" below is historic: songs and stems are now deleted when the mix render is ready, and the finished mix stays 24 hours through its link (DJAI-134, 157). The price is AED 100 per hour, not US$50. The operator is quotesdone technologies, a sole establishment, not a separate company. `TERMS-DRAFT.md` was removed from the repo on 5 November (still in git history). Not legal advice; no lawyer has reviewed it.
>
> **Note added 4 November 2026.** No lawyer is engaged (DJAI-105). The owner decided this himself and has been told that Claude is not a lawyer and that residual legal risk stays with him. Where this brief says "ask a lawyer", read the list below instead. The customer documents are now `TERMS.md`, `PRIVACY.md` and `COPYRIGHT.md`; steps and limits are in `CHECKLIST.md`; `TERMS-DRAFT.md` is superseded. Everything under this note is unchanged from the original brief.
>
> Section 7 items that are now decisions the owner accepts, unanswered by any lawyer:
>
> 1. Launching with users uploading third-party commercial recordings, on the uploader's attestation, without an opinion on direct liability in the UAE (including personal exposure under Art. 39), the US or the EU/UK.
> 2. Treating the UAE as having no hosting safe harbour, based on an unofficial translation, unconfirmed against the Arabic text.
> 3. Supplying mixes that may be played in stores, with venues told to hold their own licences, without an opinion on whether a copying licence is also needed. Marketing to stores is his call.
> 4. Not running fingerprinting at launch, with no opinion on whether to run it or how to act on a match.
> 5. Publishing the Terms, Privacy Policy and Copyright Policy with no legal review, in any region.
> 6. Choosing the entity without legal advice: the existing licence with the activity added, or a separate company.
> 7. Keeping MVSEP off rather than seeking an opinion on it.
> 8. The accuracy of the 48-hour wording, checked against the code by Claude and not by a lawyer.
>
> Section 7 item 9 (VAT and digital-services tax) stays open: `CHECKLIST.md` asks him to see an accountant, and no decision has been recorded. Item 10 is operational and is in `CHECKLIST.md`. The "nice to have" items (licensing talks, insurance quote, EU/UK representatives, store review strategy, remix opinions, Brazil and India, UAE child-safety classification) become his own decisions at the stages `CHECKLIST.md` lists, also without a lawyer unless he changes his mind.

**Research brief, not legal advice. Prepared 4 November 2026 for a qualified lawyer to check.**
Ledger items: DJAI-064, 067, 093, 095, 096, 097, 098. Companion draft: `TERMS-DRAFT.md`.

How to read the labels:

- **Settled**: the text of a statute, a policy page or a final court decision says this.
- **My reading**: my inference from those sources. A lawyer may disagree.
- **Unsettled**: I found no decision that answers it, or courts or sources conflict.

Skills used: `founderos:legal-and-incorporation` (scope and the "call a lawyer" list) and the method of `anthropic-skills:deep-research`. I did the source reading directly rather than through its sub-agents, so I could check each citation myself. Several official sites could not be opened by my tools; see "Source limits" at the end.

## The answer in five lines

1. **No. Users uploading their own files does not save you from copyright issues.** It moves some blame by contract, between you and the user. It does not bind labels or publishers, and it does not change who makes the copies: **your servers do.**
2. Safe harbours protect passive hosts. Your service copies, separates, stretches, cuts and re-arranges songs and sells the result. I found no court that has applied a safe harbour to that. The closest cases point against it.
3. The only thing that removes the risk is a licence, or customers who really hold the rights. Terms, deletion and fingerprinting only reduce it.
4. **The biggest single commercial fact:** if typical customers upload chart songs bought or downloaded elsewhere, then a real fingerprint filter blocks your core business, and no filter leaves you exposed. That is the decision to take to a lawyer first.
5. Store playback (the full-songs preset, "for stores such as Zara" in DJAI-064) needs the store to hold public-performance licences, and it also makes "personal use" positioning untrue.

---

## 1. Uploads and copyright

### 1.1 What "they uploaded it" does and doesn't do

| It does | It doesn't |
|---|---|
| Gives you a contract claim against the user (warranty, indemnity). | Bind a label or publisher. They never signed your terms. |
| Is evidence of good faith, and helps against a "willful" finding (**my reading**). | Stop a rights holder suing you first. |
| Lets you terminate abusers. | Pay out in practice: an individual rarely has the money, and consumer law may cut it back (section 6). |

"Own" also has two meanings. Buying a song gives you a **copy**. The right to copy and adapt it stays with the label (recording) and the publisher (composition). **Settled** in US law: the recording owner's rights include a derivative work where the actual sounds are "rearranged, remixed, or otherwise altered" ([17 USC 114(b)](https://www.law.cornell.edu/uscode/text/17/114)). That sentence describes your product closely. In the US, statutory damages run US$750 to US$30,000 per work, and up to US$150,000 if willful ([17 USC 504(c)](https://www.law.cornell.edu/uscode/text/17/504)).

### 1.2 Safe harbours

**US: DMCA section 512(c)** ([text](https://www.law.cornell.edu/uscode/text/17/512)). **Settled**: it covers infringement "by reason of the storage at the direction of a user". It also requires that you:

- have no actual or red-flag knowledge, or act fast once you do;
- receive no financial benefit directly attributable to the infringement where you have the right and ability to control it;
- remove material quickly on a valid notice;
- register a designated agent; the fee is [US$6 per designation, renewed every three years](https://www.copyright.gov/dmca-directory/faq.html);
- adopt, reasonably implement and tell users about a repeat-infringer termination policy (512(i)).

Counter-notices restore material after 10 to 14 business days unless a suit is filed (512(g)). The Copyright Office FAQ I read does not address non-US providers. LALAL.AI's operator [says it is not subject to US law but complies voluntarily](https://www.lalal.ai/terms-and-conditions/) through a Florida agent, which shows the practice. **My reading**: register anyway; it costs almost nothing.

**EU**

- **DSA Article 6** ([summary of text](https://www.eu-digital-services-act.com/Digital_Services_Act_Article_6.html)): hosting immunity unless you know and fail to act; it does not apply where the user acts under your authority or control, and courts can still order you to stop. A provider with no EU establishment [must appoint an EU legal representative](https://www.eu-digital-services-act.com/Digital_Services_Act_Article_13.html) (Art. 13), and hosts need an [electronic notice-and-action route](https://www.eu-digital-services-act.com/Digital_Services_Act_Article_16.html) (Art. 16). The text I read shows no size carve-out for Art. 16.
- **CDSM Article 17** applies to services that "store and give the public access" to large amounts of uploads, and [Article 2(6) excludes cloud services for users' own use](https://legislation.gov.uk/eudr/2019/790/article/2/data.xht). **My reading**: a private 48-hour link falls outside Article 17. That is not good news as such: it means you don't get Article 17's route either, and ordinary reproduction rights apply.
- **CJEU cases.** *YouTube/Cyando* (C-682/18, 2021): safe harbours are for intermediaries, and [a platform directly liable for infringement falls outside them](https://elawnora.blogspot.com/2021/06/cjeu-rules-on-platform-liability-under.html). *VCAST* (C-265/16, 2017): [a commercial cloud recording service could not rely on private copying](https://ipkitten.blogspot.com/2017/11/breaking-cjeu-rules-in-that-making.html?hl=en), because it both reproduced and made available. *Pelham* (C-476/17, 2019): [even a very short sample is in principle a reproduction, unless altered so the ear cannot recognise it](https://ipkitten.blogspot.com/2019/07/breaking-cjeu-rules-that-unauthorized.html).

**UK**: [regulation 19 of the E-Commerce Regulations](https://www.legislation.gov.uk/uksi/2002/2013/regulation/19) gives a similar storage defence, which also falls away if the user acts under your authority or control.

**UAE**: Federal Decree-Law 38 of 2021.

- I read the [English translation hosted by AGIP](https://www.agip.com/UploadFiles/Laws/UAE/UAE-Copyright-LAW-2021-English.pdf) in full by text search. **It contains no hosting safe harbour, notice-and-takedown process or intermediary provision.** The words "provider", "platform", "hosting" and "intermediary" do not appear. The [official site](https://uaelegislation.gov.ae/en/legislations/1534) refused my tools, so a UAE lawyer must confirm this against the Arabic text.
- Art. 7: only the author or holder may license reproduction (including electronic storage), modification and making available.
- Art. 22(1): a single copy for the "personal, non-profit or professional use of the copier". **My reading**: this doesn't fit a paid service making many copies. Art. 22(9) to (11) cover only incidental technical copies in the course of a legitimate action.
- Art. 5(2)(c): the author can object to modification that distorts the work, and this right cannot be assigned. Art. 17 gives performers reproduction rights.
- **Art. 39 is criminal:** at least two months' imprisonment and a fine of AED 10,000 to 100,000, or either, for infringing without written permission; heavier on repeat. **My reading**: this is the one that should concern you personally, because you live there.

### 1.3 Key question: does a safe harbour cover a service that itself makes copies and new versions?

**Unsettled. I found no decision on stem separation, automated re-arrangement or DJ-mix generation for users.** Absence of a case is not safety; my search would not catch settlements or letters. Here is what pulls each way.

**Helps you**

- *Viacom v. YouTube* (2d Cir. 2012, 676 F.3d 19) and the [2013 remand](https://jolt.law.harvard.edu/digest/district-court-grants-summary-judgment-to-youtube-in-viacom-v-youtube-again): transcoding that makes stored videos more accessible stays inside the harbour. *[UMG v. Shelter Capital](https://en.wikipedia.org/wiki/UMG_Recordings,_Inc._v._Shelter_Capital_Partners_LLC)* (9th Cir.): "by reason of storage" includes access, not only storage. These are about delivering the user's content, not creating new content.
- *[Capitol v. MP3tunes](https://blog.ericgoldman.org/archives/2011/08/mixed_ruling_in.htm)* (S.D.N.Y. 2011): a music locker can qualify, though it lost protection for material not removed after notice.
- Volition: *[Cartoon Network v. CSC](https://en.wikipedia.org/wiki/Cartoon_Network,_LP_v._CSC_Holdings,_Inc.)* (2d Cir. 2008) and *[Fox v. Dish](https://www.copyright.gov/fair-use/summaries/fox-dish-9thcir2013.pdf)* (9th Cir., 747 F.3d 1060): where the customer causes the copy, the customer is the copier, not the provider. This is your best US argument. **My reading of its limits**: those customers pressed record. Your engine chooses the cut points, order and transitions, which looks much more like you than them.
- *[Cox v. Sony](https://www.law.cornell.edu/supremecourt/text/24-171)* (US Supreme Court, 25 March 2026): contributory liability needs intent, shown only by inducement or a service tailored to infringement; mere knowledge is not enough. Two justices concurred only in the judgment and would keep aiding-and-abetting open. It is a real help on **user** infringement. It does not touch **direct** liability for copies you make, and the Court [took up only the contributory question](https://www.faegredrinker.com/en/insights/publications/2026/3/supreme-court-decides-cox-communications-v-sony-music-entertainment), as firm commentary reports. **My reading**: it makes marketing dangerous. Promoting the service as a way to use chart songs in shops without licences is what inducement looks like.

**Hurts you**

- *[Greg Young v. Zazzle](https://blog.ericgoldman.org/archives/2017/06/dmca-safe-harbor-doesnt-protect-zazzles-printing-of-physical-items-greg-young-v-zazzle.htm)* (C.D. Cal. 2017, 2017 WL 2729584): user uploads, the service manufactures to order. Protected for displaying the images, **not** for making the products, because it controlled production and profited. Followed in *[Feingold v. RageOn](https://blog.ericgoldman.org/?p=21427)*, as reported there. This is a district-level analogy about physical goods, not music. **My reading**: it is the closest analogy, and your per-hour fee is a direct benefit from the very act.
- *[UMG v. MP3.com](https://en.wikipedia.org/wiki/UMG_Recordings,_Inc._v._MP3.com,_Inc.)* (S.D.N.Y. 2000, 92 F. Supp. 2d 349): users had to show they had the CD, and the server copies were still infringing, with fair use and "space-shifting" rejected. Very close to "they own it".
- *[Capitol v. ReDigi](https://www.copyright.gov/fair-use/summaries/capitol-records-llc-redigi-inc-no.16-2321-2nd-cir.dec.12.2018.pdf)* (2d Cir. 2018, 910 F.3d 649): lawfully bought files, a commercial service, unauthorised reproduction, no fair use.
- *[EMI v. MP3tunes](https://www.loeb.com/en/insights/publications/2016/11/emi-christian-music-group-inc-v-mp3tunes-llc)* (2d Cir. 2016, 844 F.3d 79): users repeatedly uploading or downloading for **personal use** can be repeat infringers. A narrow policy loses the harbour. Knowledge that certain catalogues were not licensed counted as red-flag knowledge.
- *[ABC v. Aereo](https://www.law.cornell.edu/supremecourt/text/13-461)* (2014): automated, user-triggered design did not save the service, though the Court expressly left remote storage of owned content open.

**Music-AI suits are a different question, but relevant.** Labels' suits against Suno and Udio, and [GEMA v. Suno](https://www.gema.de/en/w/suno-entscheidung-2026) (Munich Regional Court, 31 July 2026, for GEMA), concern **training** on recordings. [Suno's further suits and settlements are moving fast](https://www.law360.com/amp/articles/2544762), so check current status. Lesson for you: never train on client uploads without a licence. Bought-in or learned models also matter: the engine's "knowledge" must not be derived from client audio.

**My overall reading:** the 48-hour storage of the upload might qualify. The generated stems and mix probably would not. Plan as though no safe harbour covers the core product, and treat the harbour as a partial shield worth having because it is cheap.

**Fair use** is a separate US defence, decided case by case. I found no decision on stems or mixes. A private, non-commercial stem split by a person at home is a much better case than a paid service.

**Later features.** Genre remixes are a plain derivative work, higher risk than a mix, and raise moral-rights issues (UAE Art. 5). Clean versions are also modification. Generated "MC" vocals (DJAI-091) raise [EU AI Act Article 50 marking duties](https://www.mccannfitzgerald.com/knowledge/technology-and-innovation/one-month-to-go-eu-ai-act-transparency-compliance). Treat each as needing its own opinion.

### 1.4 Licences that would actually remove the risk

You need two sets per song: the **recording** and the **composition**.

| Right | From whom | Reality |
|---|---|---|
| Recording: copy, remix | Labels directly; Merlin-type bodies for independents | Negotiated deal. [MashApp](https://www.musicbusinessworldwide.com/mashapp-founded-by-a-former-spotify-exec-debuts-music-mixing-platform-licensed-by-all-3-major-labels/) has all three majors, for mixing inside its own app. Dubset [licensed mixes for Apple Music](https://appleinsider.com/articles/16/03/15/apple-dubset-media-sign-deal-enabling-more-mixremix-content-on-apple-music) by identifying tracks and routing royalties. |
| Composition: copy, adapt | Publishers directly; collecting societies in some territories | US compulsory licence is no shortcut: it covers musical works only and [may not change a song's "basic melody or fundamental character"](https://www.law.cornell.edu/uscode/text/17/115). |
| Public performance | [PPL PRS](https://www.gov.uk/live-music-licence) (UK), ASCAP/BMI/SESAC (US), national societies, [EMRA](https://musicbusinessworldwide.com/emirates-music-rights-association-emra-granted-first-collective-management-license-in-the-uae) and [Music Nation](https://www.businesswire.com/news/home/20250603784795/en) (UAE) | Normally the venue's job. Does not cover copying or remixing. |

**My reading**: no single blanket licence exists for "users upload anything and we remix it for a fee". Licensing is realistic later, not for launch. The launch route is **customers who hold rights**: artists with their own masters and songs, labels, or owners of licensed or commissioned music.

### 1.5 What comparable products do (their own terms, read today)

| Product | Approach | Age | Law |
|---|---|---|---|
| [DJ.Studio](https://dj.studio/eula.pdf) | Art. 6.1: the user alone secures all licences, including public performance. Indemnity (Art. 14). Liability cap EUR 1,000. Dropped its [YouTube integration on licensing grounds](https://dj.studio/blog/dj-with-youtube). | 16, or parental permission | Netherlands |
| [Mixcloud](https://www.mixcloud.com/terms/) | **Actually licensed** for streaming: [PRS/PPL, ASCAP, BMI](https://www.prsformusic.com/m-magazine/news/warner-music-signs-licensing-deal-mixcloud), [direct major deals](https://musicbusinessworldwide.com/universal-signs-multi-year-direct-licensing-agreement-with-mixcloud). Personal, non-commercial use. [Three DMCA strikes](https://www.mixcloud.com/dmca/). | 16 | England |
| [Moises](https://moises.ai/terms/) | User warrants rights, indemnity, DMCA agent, repeat-infringer termination. Service licence is personal, yet output may be used commercially with limits. | 13; 13 to 17 need parental consent | Utah, AAA arbitration |
| [LALAL.AI](https://www.lalal.ai/terms-and-conditions/) (OmniSale GMBH) | User "solely responsible", indemnity, voluntary DMCA. No resale of the service without agreement. | "Legal age" | Not stated in the text read |
| [RipX](https://hitnmix.com/terms-of-use/) | Lawful use only; third-party music "with the permission of the copyright owner". | Not stated | Not stated |
| [MVSEP](https://mvsep.com/terms) | User warrants rights. Outputs usable commercially if you hold rights. | Not directed at under-13s | Uzbekistan |

**My reading**: stem tools mostly rely on warranties and takedown, not licences. That is market practice, not proof of legality; they may simply not have been sued yet. Local software (RipX) is also better placed than a server (you).

### 1.6 Risk reducers, ranked

Ranked by risk removed per cost. "Free" means engineering or wording only.

| # | Measure | Cost | What it does | Limit |
|---|---|---|---|---|
| 1 | **Serve rights-holders**: market to artists and labels, ask business customers for proof of licences | Free, some lost sales | Moves real risk | Smaller market |
| 2 | **Marketing discipline**: no chart-song examples, no brand names, no "any song, any store" | Free | Avoids inducement under *Cox* | |
| 3 | **Private by design**: no gallery, sharing page or public link | Free | Avoids public performance, Art. 17, store UGC duties | Already roughly the design |
| 4 | **DMCA agent, takedown, repeat-infringer logic** that really run, plus DSA notice form | US$6 per 3 years; EU representative is extra (not priced) | Partial harbour for uploads | Won't cover generated mixes on my reading |
| 5 | **Per-mix clickwrap attestation** (exists: `RIGHTS_STATEMENT`, versioned, with salted IP hash) | Free | Evidence and contract claim | Doesn't bind rights holders. Note: the wording mentions store playback, so you are on notice of that use |
| 6 | **Fingerprinting** ([ACRCloud](https://www.acrcloud.com/pricing/), Audible Magic) | Not published: ACRCloud's [pricing page shows no rate](https://www.acrcloud.com/pricing/) and a [third-party profile says file scanning is metered per scanned hour](https://apis.io/plans/acrcloud/acrcloud-plans-pricing/); Audible Magic [RightsRx was described in 2019 as a lower-cost monthly subscription](https://www.hypebot.com/audible-magic-adds-rights-audit-the-orchard-signs-on/), price by quote. An old forum figure of US$5.8 per 1,000 is unreliable. Get quotes | Blocks or flags commercial releases | **Two-edged.** A hit tells you it is a known commercial track. Proceeding anyway creates the knowledge that lost MP3tunes the harbour. Only worth it if you act on results, which may block most orders |
| 7 | **Per-job isolation**: end the shared `cache/<sha256>` | Small engineering | Today one canonical copy and stems are shared across jobs. *Cablevision* relied on per-customer copies; a shared master is a worse fact, though [MP3tunes survived deduplication](https://blog.ericgoldman.org/archives/2011/08/mixed_ruling_in.htm) | Loses a compute saving |
| 8 | **Local stems by default**; MVSEP off | Compute | One fewer copy and party; fixes section 4 | Quality or speed |
| 9 | **48-hour deletion** | Exists | Limits privacy harm and scale | The copies were still made. Not a defence |
| 10 | **Personal-use positioning** | Free | Slight help | **Conflicts with the store preset and US$50 per hour** unless you truly drop business use. Don't claim it otherwise |
| 11 | **Media/IP insurance** | Quote | Funds defence | Often excludes known risks |

---

## 2. The business-use trap

A shop, gym or restaurant playing a mix is a **public performance**, and it needs licences whoever made the file.

- **US.** "Publicly" means [a place open to the public](https://www.law.cornell.edu/uscode/text/17/101). The small-business exemption in [17 USC 110(5)](https://www.law.cornell.edu/uscode/text/17/110) covers receiving a broadcast, not playing stored files (**my reading** of the text). Sound recordings have no general performance right in the US other than digital audio transmission ([114(a)](https://www.law.cornell.edu/uscode/text/17/114)), so in the US the store's licences are mainly for compositions (**my reading**). ASCAP and BMI pages refused my tools.
- **UK.** [GOV.UK](https://www.gov.uk/live-music-licence) says playing recorded music in public without TheMusicLicence from PPL PRS is infringement; shops are named.
- **UAE.** EMRA and Music Nation were [licensed in 2025](https://www.aippi.org/news/recent-updates-from-aippi-uae-group-licensing-of-the-first-collection-society-organization-in-the-united-arab-emirate/). I could not find their tariffs.

**Who bears it.** The venue is first in line. You are next in line if you knowingly sell for that purpose (**my reading**; *Cox* inducement). A venue's performance licence does not obviously cover **your** making of the file: that is reproduction and adaptation, a separate right. Lawyer question 3 below.

**How the terms should say it.** Grant nothing. State that the mix comes with no licence, the customer must hold all licences for any playback outside private use, and business customers warrant this and indemnify (`TERMS-DRAFT.md` clause 7). B2B indemnities are generally more enforceable than consumer ones. Keep a separate business order form that asks for the venue's licence reference. Do not name retailers in marketing.

---

## 3. Age

**Is 18+ legally required?** In most places, no: privacy laws set lower ages, and contract law is what bites. It is the right **choice** for this product: card payments, a binding rights warranty and an indemnity are worthless from someone without full capacity, and 18+ removes most children's-data duties.

| Region | Privacy or child-safety rule | Contract capacity | Status |
|---|---|---|---|
| **US** | [COPPA](https://www.ftc.gov/legal-library/browse/rules/childrens-online-privacy-protection-rule-coppa): under 13, if child-directed or with actual knowledge | [Minors' contracts generally voidable](https://www.law.cornell.edu/wex/infancy) | Settled. Texas [app-store law in effect after a stay](https://www.pearlcohen.com/fifth-circuit-stays-injunctions-against-texas-app-store-accountability-act/), source June 2026, may have changed |
| **EU** | [GDPR Art. 8](https://gdpr-info.eu/art-8-gdpr/): 16 default, states may lower to 13; applies only where consent is the basis and the service is offered directly to a child; contract law untouched | National law | Settled. I could not open a reliable per-country table, so I give no national numbers |
| **UK** | [UK GDPR Art. 8](https://www.legislation.gov.uk/eur/2016/679/article/8): 13, with a 2026 power to set 13 to 16. [ICO Code](https://ico.org.uk/about-the-ico/media-centre/news-and-blogs/2024/01/ico-publishes-updated-commissioner-s-opinion-on-age-assurance-for-the-children-s-code/) covers services likely to be accessed by children | Minors' contracts limited (general knowledge, not opened) | Settled for data |
| **UAE** | [Child Digital Safety Law, FDL 26 of 2025](https://www.lw.com/en/insights/UAEs-Child-Digital-Safety-Law-What-Every-Digital-Platform-and-ISP-Should-Know): reaches platforms targeting UAE users regardless of presence; under-18 protection, stricter data rules for under-13; [in force 1 Jan 2026 with compliance by 1 Jan 2027](https://cm.twobirds.com/en/insights/2026/united-arab-emirates/regulating-the-uaes-virtual-playground-new-child-digital-safety-law); Cabinet detail pending | **18 Gregorian** since 1 June 2026, was 21 lunar ([Clyde & Co](https://www.clydeco.com/en/insights/2026/01/change-in-the-uae-s-age-of-legal-capacity), [BSA](https://bsalaw.com/insight/the-uaes-new-civil-transactions-law-redefines-legal-capacity-and-youth-empowerment/); Art. 84 as reported) | **Unsettled** whether a paid adult tool is a "digital platform" under the law |
| **KSA** | [PDPL rules need a verified guardian's consent](https://childreninthedigitalworld.twobirds.com/home/saudi-arabia) for those lacking capacity | [18 by the Hijri calendar, Art. 12(2)](https://www.trans-lex.org/605650/); slightly under 18 Gregorian, so an 18 rule covers it | Secondary |
| **Other GCC** | Not researched per country | Kuwait reported as **21** in a secondary source. Qatar, Bahrain, Oman **not verified** | Use "higher-of" clause |
| **India** | [DPDP](https://www.scconline.com/blog/post/2025/12/26/digital-personal-data-protection-rules-2025-key-highlights/): child means under 18, verifiable parental consent; phased, final phase reported as [May 2027](https://www.scconline.com/blog/post/2025/11/14/meity-notified-digital-personal-data-protection-rules-2025/) | 18; [a minor's contract treated as void](https://en.wikipedia.org/wiki/Mohori_Bibee_v_Dharmodas_Ghose) | Government PDF refused my tools |
| **Brazil** | [Digital ECA, Law 15.211/2025](https://www.gov.br/anpd/pt-br/assuntos/eca-digital/eca-digital-english), in force 17 March 2026; covers services [likely to be accessed by minors](https://biometricupdate.com/202603/andp-publishes-comprehensive-guide-to-age-assurance-as-brazilian-law-takes-effect) | 18, with limits from 16 (general knowledge; official code refused my tools) | **Unsettled**: a vendor blog says [self-declaration is banned for restricted content](https://didit.me/blog/brazil-digital-eca-age-verification/); ANPD guidance is still evolving. Ask Brazilian counsel only if targeting Brazil |

### Recommendation

- **Clause:** 18 or older, or the age of majority where the user lives if higher. No under-18 accounts, no parental-consent route.
- **Check:** one unticked "I am 18 or older" box at sign-up, plus a paid card or wallet as a weak second signal. **No ID or face check.** It would make you hold sensitive data out of proportion to the risk: the ICO [ties the level of assurance to risk](https://ico.org.uk/about-the-ico/media-centre/news-and-blogs/2024/01/ico-publishes-updated-commissioner-s-opinion-on-age-assurance-for-the-children-s-code/), and Brazil's regulator [warns about biometrics and data minimisation](https://biometricupdate.com/202603/andp-publishes-comprehensive-guide-to-age-assurance-as-brazilian-law-takes-effect).
- **On knowledge:** if you learn a user is under age, close the account, refund, delete. Don't aim marketing at minors.
- **Stores:** declare a matching 17+/18+ age rating.
- **Revisit** when UAE Cabinet decisions and Brazilian guidance appear.

---

## 4. Privacy

**What you handle:** name and email, invoices, salted IP hash, rights acceptance, tracklists (kept after deletion), audio (may include private recordings and voices), LRCLIB title and artist queries, lyrics and ASR text during the job.

| Regime | Applies when | Key points |
|---|---|---|
| **UAE PDPL**, FDL 45/2021 | [UAE data subjects, wherever you are](https://www.pinsentmasons.com/en-gb/out-law/guides/business-in-the-uae-navigating-data-protection-regime) | [Implementing regulations still not issued and no clear private-sector regulator, as of June 2026](https://www.morganlewis.com/pubs/2026/06/uae-establishes-federal-authority-for-artificial-intelligence-and-data). A widely repeated 2027 deadline traced only to promotional sources |
| **DIFC Law 5/2020; ADGM Regs 2021** | [If your entity sits there](https://www.pinsentmasons.com/en-gb/out-law/guides/business-in-the-uae-navigating-data-protection-regime) | GDPR-like, with a real regulator. Entity choice decides this |
| **GDPR** | [Offering services to people in the EU](https://gdpr-info.eu/art-3-gdpr/), even from Dubai | [EU representative (Art. 27)](https://gdpr-info.eu/art-27-gdpr/), notices, [processor contracts (Art. 28)](https://gdpr-info.eu/art-28-gdpr/), [transfer safeguards (Art. 46)](https://gdpr-info.eu/art-46-gdpr/) |
| **UK GDPR** | Same idea for the UK | Mirror duties; lawyer to confirm the representative rule |
| **CCPA** | [Over US$25M revenue, or 100,000 Californians, or 50% of revenue from selling data](https://oag.ca.gov/privacy/ccpa) (the page doesn't show any inflation adjustment) | **My reading**: not at launch. Don't sell data, and the privacy policy stays simple |

**Must disclose:** who you are; what you collect and why; each processor and country (hosting, Stripe, email, MVSEP if used, LRCLIB); deletion periods, including what stays after 48 hours; rights and contact.

### MVSEP (read today: [terms](https://mvsep.com/terms), [privacy](https://mvsep.com/privacy-policy))

- **Commercial use: conditionally yes.** Outputs may be used commercially if you hold the rights. CC BY-NC models are website-only, not on the API. Reselling the service is **not addressed either way**. Ask them in writing (turbo@mvsep.com).
- **You personally warrant to MVSEP that you hold the rights** in everything you send. For clients' songs you often cannot truthfully say so.
- **Operator:** sole proprietor in Tashkent, Uzbekistan. Uzbek law and courts. Liability capped at 12 months' fees.
- **Retention beats your promise.** Upload deleted after 1 day; working copy and outputs after **3 days**, plus up to 24 hours. So "deleted after 48 hours" is untrue for MVSEP copies.
- **GDPR problem (their words).** They state that data leaving the EEA has no adequacy decision, that they have **no Standard Contractual Clauses or other Art. 46 safeguard, and offer no Art. 28 data processing agreement.** Processing machines may be outside the EEA.
- **My reading: launch blocker for EU and UK users.** You cannot meet Art. 28 with them today. Default to local separation, or send only for customers outside those regions, and disclose it.

### LRCLIB

Describes itself as [a free and open lyrics database](https://lrclib.net/docs); I found no published terms on commercial use. Query privacy risk is low (title, artist, duration), but filenames can leak personal data. **My reading**: lyrics are themselves copyrighted, so a commercial service copying them, even briefly, is a small extra exposure. The code already keeps them out of retained reports, which is the right design.

### Code versus promise (fix before stating 48 hours)

- `web/jobs.py`: `cache/<sha256>` is "shared by all jobs", and `web/retention.py` keeps it while another job needs it. One song can outlive one customer's 48 hours.
- Check backups and logs.
- `job.json` keeps tracklists after deletion: useful as a record, but they are personal data and evidence. Disclose them and set a period.

---

## 5. Stores and payments

### What is valid where

| Channel | Stripe card | Apple Pay | Google Pay | Apple IAP / Play Billing |
|---|---|---|---|---|
| **Web app** | **Yes** | **Yes**, via Stripe; [IP-infringing sales are barred](https://developer.apple.com/apple-pay/acceptable-use-guidelines-for-websites/) | **Yes**, via Stripe, [except India](https://docs.stripe.com/google-pay.md?platform=web); [unauthorised copyrighted material barred](https://payments.developers.google.com/terms/aup) | Not applicable, no commission |
| **iOS: US storefront** | Only by **linking out** to the web, [no entitlement needed](https://developer.apple.com/app-store/review/guidelines/) (3.1.1(a)) | [On the external page only](https://docs.stripe.com/apple-pay.md?platform=ios) | No | IAP is the in-app route. Ask Apple whether a link-only app with no IAP is accepted |
| **iOS: EEA** | Link-out with entitlement, which the Guidelines describe alongside IAP | [External page](https://docs.stripe.com/apple-pay.md?platform=ios) | No | IAP, plus the link |
| **iOS: Japan, Brazil, Korea** | Entitlement routes exist: [allowed-regions key](https://developer.apple.com/documentation/bundleresources/entitlements/com.apple.developer.storekit.custom-purchase-link.allowed-regions.md), [Korea](https://developer-mdn.apple.com/support/storekit-external-entitlement-kr/) | Check per region | No | IAP, plus any local route |
| **iOS: rest of world, including UAE** | **No links or calls to action** | **"Can't accept"** [for digital products](https://docs.stripe.com/apple-pay.md?platform=ios) | No | **IAP only** |
| **Android: US, EEA** | [In-app third-party processing allowed, per Stripe](https://docs.stripe.com/google-pay.md?platform=android); check Google's programme terms | No | Not confirmed for digital goods: Stripe names its Payment Element, not Google Pay. Check | Optional there |
| **Android: elsewhere, including UAE** | Only via [alternative-billing or external-offer programmes where eligible](https://support.google.com/googleplay/android-developer/answer/9858738) | No | [In-app only for physical goods and services](https://support.google.com/googleplay/android-developer/answer/9858738) | **Play Billing**; policy lists "cloud software and services" |

**Is a mix "digital"?** Apple's Pay exception, [3.1.3(e)](https://developer.apple.com/app-store/review/guidelines/), is for "physical goods or services that will be consumed outside of the app". Apple lists "software as a service" under IAP subscriptions (3.1.2(a)). **My reading**: a mix delivered as a file is digital, so in-app sale needs IAP. **Unsettled**: you could argue a DJ-mix service is consumed outside the app. Ask App Review before building. 3.1.3(f) stand-alone companion apps are limited to VoIP, cloud storage, email and web hosting, so it doesn't fit. 3.1.3(b) lets users access web purchases only if the items are also on IAP. 3.1.3(a) "reader" apps cover previously purchased music, which might support a listen-only app. Ask.

**Recommended path (my reading):** web first with Stripe, Apple Pay and Google Pay. If the app comes later, a free app with no sales inside, except links where the region allows them, is the cheapest shape, **but it may be rejected**: 3.1.1 and 3.1.3(b) expect IAP unless an exception fits. Check 3.1.3(a) with Apple first. Selling through IAP costs 15% to 30% and fights your pricing: IAP uses set price points while you bill actual length pro-rata (DJAI-067), and [credits bought via IAP may not expire](https://developer.apple.com/app-store/review/guidelines/).

### Apple ([Guidelines, last updated 16 October 2026](https://developer.apple.com/app-store/review/guidelines/))

- **Epic v. Apple.** The [Ninth Circuit (Dec. 2025) affirmed contempt but allowed a cost-based link commission](https://www.fenwick.com/insights/publications/ninth-circuit-largely-upholds-ruling-in-epic-v-apple), amount for the district court. The [Supreme Court granted review limited to the contempt question; argument 11 January 2027](https://www.scotusblog.com/cases/apple-inc-v-epic-games-inc-2/). The fee on US links is therefore **unsettled**. A [secondary guide (October 2026)](https://newly.app/how-to/app-store-external-purchase-link) says none is published, and gives 15% or 10% store services commission on link sales in the EU, Japan and Brazil.
- **Fees.** [15% under the Small Business Program up to US$1M proceeds](https://developer.apple.com/app-store/small-business-program/), 10% in some EU and renewal cases; above that the standard rate (30%, general knowledge, not on that page).
- **4.8 Login.** If you use Google login, you must also offer an equivalent private login, which limits data to name and email, hides the email, and doesn't track for ads. Sign in with Apple is the usual way. Not needed if you only use your own accounts. On the web there's no such rule.
- **5.1.1(v).** Account deletion must be possible **in the app**. Invoices can be kept if disclosed.
- **1.2 UGC.** Names "upload" and "AI content creation apps", and requires filtering, reporting, blocking and published contact. **My reading**: a filter on an upload-based music app points straight back at fingerprinting.
- **5.2.1 and 5.2.3.** No copyrighted works without permission; 5.2.3 targets saving or converting media from third-party sources, and "authorization must be provided upon request". Nothing I found specifically addresses user-uploaded music. **My reading: real rejection risk.** A reviewer who sees chart songs in screenshots or demos may ask for proof. Use your own or licensed demo tracks.

### Google Play

- **Fees** ([table](https://support.google.com/googleplay/android-developer/answer/112622)). EEA, UK, US from 30 June 2026 and Australia, Japan from 30 September 2026: 10% plus 5% billing on the first US$1M; above that, 10% on subscriptions, 20% or 25% on other transactions plus 5% billing, or 20% on external links for existing installs. **Remaining markets, including UAE for now:** 15% on the first US$1M, 30% above. [Global rollout reported for September 2027](https://www.macrumors.com/2026/06/24/google-play-store-fee-change/). The [Epic settlement](https://techcrunch.com/2026/03/04/google-settles-with-epic-games-drops-its-play-store-commissions-to-20/) was reported as awaiting court approval; I could not confirm the outcome.
- **[Account deletion](https://support.google.com/googleplay/android-developer/answer/13327111):** in-app path plus a web link, declared in Data safety.
- **[UGC](https://support.google.com/googleplay/android-developer/answer/9876937):** content "accessible by at least a subset" of users. **My reading**: a strictly private file is arguably outside, but keep the terms and report route anyway.
- **[IP](https://support.google.com/googleplay/android-developer/answer/9888072):** bars inducing infringement; descriptions and screenshots count; you may have to prove rights.
- **Other stores:** not researched.

### Stripe for a UAE entity

- [The UAE is a supported country](https://stripe.com/global).
- [You need a UAE-issued trade licence or freelancer permit](https://support.stripe.com/questions/uae-account-activation-requirements). Free-zone establishments and LLCs are listed; LLCs also need a memorandum and a recent bank statement. Owners and managers need passport and Emirates ID. **So there is no Stripe before there is a licence.**
- **[Restricted list](https://stripe.com/legal/restricted-businesses):** bars products or services that directly infringe or **facilitate** infringement of copyright. Cyberlockers are restricted. **My reading**: a rights-holder complaint can end your payment account long before any court does. Tell Stripe what the service is.
- **Tax, not researched in depth.** UAE VAT [mandatory threshold AED 375,000](https://tax.gov.ae/en/taxes/Vat/Vat.Topics/registration.for.vat.aspx). DJAI-067 has no VAT line on invoices. Selling digital services to EU and UK consumers commonly creates registration duties there (general knowledge, not checked). Ask an accountant before launch.

---

## 6. Entity, venue and the limits of "extremely protective"

**Why a company at all:** Stripe needs it, and limited liability helps. It does not protect you from personal criminal exposure under UAE Art. 39 or from your own acts (**my reading**).

| Setup | Effect |
|---|---|
| **Mainland** | Trades freely in the UAE. Federal civil law and PDPL apply. |
| **Ordinary free zone** | Usually cheaper. Secondary sources [conflict](https://www.shuraa.com/blog/2018/11/can-free-zone-companies-do-business-in-dubai-mainland.html) on selling directly to UAE mainland customers, and I found no official statement on online services. Check with the zone. |
| **DIFC** | Common-law, own data law and courts. Parties can [opt in expressly](https://www.addleshawgoddard.com/en/insights/insights-briefings/2021/litigation/dubai-courts-opt-in-difc-courts-jurisdiction), even without a DIFC presence. Costly. |
| **ADGM** | [Directly applies English common law](https://www.adgm.com/adgm-courts). Own data rules. |

**Dispute options for B2B and rest of world.**

- DIFC Courts by express clause; say so precisely, because ["Dubai Courts" can include DIFC](https://www.addleshawgoddard.com/en/insights/insights-briefings/2021/litigation/dubai-courts-opt-in-difc-courts-jurisdiction). I could not confirm the ADGM opt-in mechanism; ask.
- [DIAC 2022 Rules](https://www.bclplaw.com/en-US/insights/diac-rules-2022-finally-fit-for-purpose.html): default seat DIFC; expedited procedure for claims up to AED 1m.
- The UAE is a [New York Convention state since 2006](https://www.newyorkconvention.org/countries), which helps enforce awards abroad.
- **For a US$50 consumer dispute, none of this is proportionate.** A small claims or online process is better.

**What courts won't enforce: "extremely protective" has a ceiling.**

| Place | Limit | Source |
|---|---|---|
| **EU** | Non-negotiated terms that significantly unbalance rights are unfair. Annex lists excluding remedies for non-performance (1(b)), unilateral change without valid reason (1(j)) and forced arbitration (1(q)). The trader can't escape the consumer's home law by choosing another law if it directs activity there. The consumer can sue at home and can be sued **only** at home, even by a non-EU trader. | [Dir. 93/13 Art. 3](https://www.legislation.gov.uk/eudr/1993/13/article/3), [Annex](https://www.legislation.gov.uk/eudr/1993/13/annexes), [Rome I Art. 6](https://www.legislation.gov.uk/eur/2008/593/article/6), [Brussels I Recast summary](https://www.algoodbody.com/insights-publications/briefing-on-recast-brussels-i-regulation) |
| **EU withdrawal** | Consumer loses the 14-day right only with prior express consent and acknowledgement. Build it into checkout. | [Dir. 2011/83 Art. 16(a), (m)](https://www.legislation.gov.uk/eudr/2011/83/article/16) |
| **UK** | Unfair terms not binding; can't exclude death or injury from negligence. | [CRA 2015 s.62](https://www.legislation.gov.uk/ukpga/2015/15/section/62), [s.65](https://www.legislation.gov.uk/ukpga/2015/15/section/65) |
| **US** | Terms need conspicuous notice and clear assent: *[Berman v. Freedom Financial](https://blog.ericgoldman.org/?p=23784)* (9th Cir. 2022). Use a real checkbox. Class waivers in arbitration can stand: *[AT&T v. Concepcion](https://www.law.cornell.edu/supremecourt/text/09-893)* (2011). State rules still apply; California Civil Code 1668 page refused my tools. | |
| **UAE** | [Conditions detrimental to the consumer are void wherever they appear, with unilateral amendment or termination rights as examples, and the "consumer" definition doesn't separate individuals from companies](https://afridi-angell.com/executive-regulations-concerning-the-uae-consumer-protection-law/), so B2B terms may be caught too. Another firm's note describes exemption clauses as void. Penalties [AED 50,000 to 1m](https://cms.law/en/are/legal-updates/the-uae-s-new-consumer-protection-landscape-implications-and-key-provisions). Reach into free zones unverified. | Federal Law 15/2020 and Cabinet Decision 66/2023, via law-firm notes |

**Practical rule.** An over-reaching clause can be struck entirely. Protective **and** enforceable means: real checkbox, consumer carve-outs written in, caps with mandatory-law exceptions, severability. Nothing limits what a label can claim from you, since a label isn't a party.

---

## 7. What to ask a lawyer

**Hire:** a UAE-qualified lawyer with IP and technology practice (ask specifically about music and the 2021 copyright law), plus a music-copyright specialist in the US or UK, because the biggest damages exposure is there. Add EU/UK privacy input if you take those customers. A tax accountant for VAT. A single firm with a Gulf office and a music group may cover the first two. Ask for a fixed-fee opinion on questions 1 to 4.

### Launch blockers for the web app

1. **Can this launch with third-party commercial recordings at all?** Give your direct-liability view for the UAE (Art. 39 and personal exposure), US and EU/UK, on the exact pipeline: server copy, stems, stretch, cut, re-arrange, deliver. Does any safe harbour cover any step? Would restricting to rights-holder customers be enough?
2. **UAE safe harbour:** confirm from the Arabic text that none exists, and whether the criminal article reaches a service provider acting on customer instruction.
3. **Store preset:** can we supply a mix for shop playback if the shop has a performance licence, or does it need a separate copying licence? Is the UK ProDub-type licence or a local equivalent relevant? (I could not verify ProDub.) What should a business customer show us?
4. **Fingerprinting:** should we run it, what should we do on a match, and does running it without blocking worsen our position?
5. **Review `TERMS-DRAFT.md`** and a privacy policy for each target region. Which regions should we exclude at launch?
6. **Entity:** which setup, given online sales to UAE and foreign consumers, Stripe, and the data regime. (No Stripe without a licence.)
7. **MVSEP:** can it be used at all for EU/UK data; do we warrant too much to them? Default for launch: off.
8. **48-hour promise:** is the wording accurate once the shared cache, backups and any third party are fixed? Fix these in code first.
9. **Tax:** VAT and digital-services registration, and whether "no VAT line" (DJAI-067) can stand.
10. **Operational, no lawyer needed:** register the DMCA agent (US$6), open the takedown address, enable the repeat-infringer logic, age checkbox, clean marketing, own demo tracks.

**Timing, honestly:** DJAI-098 targets 8 or 15 November. Items 1 and 6 alone may not fit. A soft launch to customers who confirm they own their masters and songs is the lower-risk version if the date must hold.

### Nice to have, or before the relevant step

| Item | When |
|---|---|
| Label, publisher or society licensing talks | When revenue justifies it |
| Media/IP insurance quote | Soon after launch |
| EU and UK representatives | **Blocker** if targeting those regions; otherwise later |
| App Store and Play review strategy, IAP versus link-out, UGC filter, 3.1.3(a) question to Apple | **Blocker** for store launch |
| Genre remix and clean-version opinion, moral rights, AI marking of generated vocals | **Blocker** for those features |
| Brazil and India counsel | If targeting them |
| UAE Child Digital Safety Law classification | Before 1 January 2027 |

---

## Unsettled, in one list

1. Whether any safe harbour covers automated stems and generated mixes (no case found).
2. Whether the user or the service is the legal "maker" where the engine makes the creative choices.
3. Whether a paid private stem or mix service for lawfully bought songs can be fair use (no case; MP3.com and ReDigi point against).
4. How far *Cox* extends beyond ISPs, and the fate of vicarious liability.
5. Whether a mix counts as digital goods or an outside-the-app service for Apple.
6. The fee on US link-outs (Supreme Court argument January 2027).
7. Whether the UAE Child Digital Safety Law reaches a paid adult tool; PDPL regulations; Brazil's age-assurance rules.

## Source limits

- **Refused or returned nothing to my tools:** EUR-Lex (all EU texts; I used UK legislation.gov.uk mirrors, [gdpr-info.eu](https://gdpr-info.eu/art-3-gdpr/), an unofficial [DSA site](https://www.eu-digital-services-act.com/Digital_Services_Act_Article_6.html)), BAILII, Justia (case opinions), uaelegislation.gov.ae, ASCAP, BMI, India's MeitY PDF, Brazil's Planalto, California's code site.
- **So several case holdings come from law-firm, academic or Copyright Office summaries, not the opinions.** *Viacom*'s 2012 text was not opened; I rely on a Harvard JOLT digest of the remand for transcoding. Lawyer to check against the reporters.
- **UAE law:** an unofficial English translation; the Arabic text controls. New UAE civil-code article numbers are from law-firm notes, one written before publication.
- **Fast-moving and possibly out of date:** Epic v. Apple; Google's settlement and fees; Texas app-store law; Suno and Udio suits; ANPD guidance; PDPL regulations; Apple's regional commissions, which come from a secondary guide.
- **MVSEP, Moises, LALAL.AI, Mixcloud, DJ.Studio, RipX** terms were read on 4 November 2026 and can change. The DJ.Studio copy is its own EULA PDF, version as served that day.
- **Not priced:** fingerprinting, EU and UK representatives, insurance, entity setup, legal fees.
- **Not researched:** other app stores, sector rules beyond those named, export controls and sanctions screening for payments. Ask if relevant.
