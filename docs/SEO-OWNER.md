# Search: the owner's steps

What only the owner can do for sonobolt.com in search, in order. The code side (titles, descriptions, canonical,
hreflang, structured data, sitemap, robots.txt, the 404 page) is in `site-v3/src/seo.mjs` and `docs/SEO-AUDIT.md`.

## 1. Verify the domain in Google Search Console (about 5 minutes)

1. Open https://search.google.com/search-console with the Google account that should own the property.
2. Add property, choose **Domain** (not "URL prefix"), type `sonobolt.com`. A Domain property covers `https://`,
   `www.` and `app.` at once.
3. Google shows a TXT value that starts `google-site-verification=`. Copy it. It is unique to the account, which is why
   it is not in this repository.
4. Put it on the zone, either way:
   - **By the workflow (no Cloudflare login):** GitHub, Actions, **search-console-dns**, Run workflow, zone
     `sonobolt.com`, paste the value. It runs in the `production` environment with the existing `CLOUDFLARE_API_TOKEN`
     (DNS Edit), adds the record if it is not there, and leaves every other record (SPF, DMARC, mail) alone.
   - **By hand:** Cloudflare, sonobolt.com, DNS, Add record:

     | Type | Name | Content | TTL |
     |---|---|---|---|
     | TXT | `@` | `google-site-verification=<the value Google showed>` | Auto |
5. Back in Search Console press **Verify**. If it says the record is not found yet, wait 5 minutes and press it again.
   Keep the record afterwards: removing it un-verifies the property.

Bing Webmaster Tools (https://www.bing.com/webmasters): "Import from Google Search Console" after step 5, no second
record needed.

## 2. Submit the sitemap

Search Console, sonobolt.com, **Sitemaps**, enter `sitemap.xml`, Submit. The address is
`https://sonobolt.com/sitemap.xml` (robots.txt also names it). Expect "Success" and 11 discovered pages once the next
production deploy has run. Then **URL inspection** on `https://sonobolt.com/` and **Request indexing**; do the same for
`/pricing/` and `/questions/`.

What to look at weekly for the first month: Pages (anything "Crawled, currently not indexed"), Core Web Vitals (needs
real visitors, so it fills in slowly), Enhancements (Breadcrumbs, FAQ: Google shows FAQ rich results only for government
and health sites since 2023, so "valid but no rich result" there is expected).

## 3. Before Google crawls the buttons: the app host

Every "Start a mix", "Sign in" and "My mixes" link on the live site points at `https://app.sonobolt.com`, which does
not resolve yet (checked 10 November 2026). Until the app is live, a visitor who presses the main button gets a browser
error, and a crawler records a dead link on every page. The fix is the app go-live (`app-domain.yml`), not a site change.

## 4. sonobolt.ae (DJAI-247)

`site-production.yml` attaches sonobolt.ae and www.sonobolt.ae to the same Pages project as sonobolt.com (branch
`claude/site-ae-20261110`), so both domains serve the same build and there is no redirect by visitor location. To keep the
two domains from competing, each page names one canonical address, the same on both domains (`site-v3/src/seo.mjs`):

| Pages | Canonical on | hreflang |
|---|---|---|
| English (`/`, `/pricing/`, ...) | sonobolt.com | `en` (sonobolt.com), plus `ar` (sonobolt.ae) where an Arabic copy exists, and `x-default` (sonobolt.com) |
| Arabic (`/ar/...`) | sonobolt.ae | `ar` (sonobolt.ae), `en` (sonobolt.com), `x-default` (sonobolt.com) |

The sitemap is served on both domains. It lists every page once, at its canonical address. robots.txt names
`https://sonobolt.com/sitemap.xml`.

What the owner does:

1. Verify a second Search Console Domain property for `sonobolt.ae`, from the same Google account (step 1, zone
   `sonobolt.ae` in the workflow). Search Console accepts the sitemap's .ae entries only when both properties are
   verified by that one account.
2. Submit `https://sonobolt.com/sitemap.xml` in the sonobolt.com property (step 2).

DJAI-247 as first proposed went further: the English pages would also be on .ae, as `en-AE`, with each domain its own
canonical. One Pages project serves the same files on every domain, and a static page cannot name a different canonical
for each host, so that version needs a second build into its own Pages project. The arrangement above is what one project
can do correctly. To put the Arabic pages back on .com, build with `SONOBOLT_AR_ORIGIN=https://sonobolt.com`.

**Merge order:** the Arabic canonicals point at sonobolt.ae. This branch should reach production together with, or after,
the branch that attaches sonobolt.ae.

## 5. Links from other sites (backlinks)

Earned links from sites UAE customers already read count far more than directories. Ask only where Sonobolt is
genuinely news or useful, never buy links, and use the founder's own story (DJ Zaino) as the hook. Each row says why it
fits; order is roughly by fit.

| # | Site | What to ask for | Why it fits |
|---|---|---|---|
| 1 | Mixmag UAE (mixmaguae.com) | A news piece or interview: a Dubai DJ builds a mix service | The UAE edition of the dance-music title; DJ Zaino's credits (Expo 2020, MOTN) are its beat |
| 2 | Time Out Dubai (timeoutdubai.com) | "New in Dubai" or a home-party guide mention | The city's listings guide; covers new local services |
| 3 | What's On (whatson.ae) | Same, nightlife and home-entertaining features | Widest UAE lifestyle reach, runs launch news |
| 4 | Lovin Dubai (lovin.co/dubai) | A short launch story | Social-first local news; likes founder stories |
| 5 | Khaleej Times (khaleejtimes.com), City Times | Founder profile | National daily; culture desk covers local DJs |
| 6 | Gulf News (gulfnews.com), Entertainment | Founder profile or tech-meets-music story | National daily, strong domain authority in the UAE |
| 7 | The National (thenationalnews.com), Arts and Culture | A feature on how mixes are made for events with no DJ | Abu Dhabi daily, long-form culture pieces |
| 8 | Arabian Business (arabianbusiness.com) | Startup brief | Business audience; covers UAE founders |
| 9 | Gulf Business (gulfbusiness.com) | Startup brief | Same audience, often lists new UAE ventures |
| 10 | Entrepreneur Middle East (entrepreneur.com, ME edition) | Founder story | Covers small UAE businesses and sole establishments |
| 11 | Wamda (wamda.com) | Startup news | The MENA startup news site |
| 12 | MAGNiTT (magnitt.com) | A company profile | The MENA startup database; a profile is a link and a citation |
| 13 | Bride Club ME (brideclubme.com) | Vendor Club listing, or a "music for your wedding party" article | UAE wedding guide with a music, bands and DJs section |
| 14 | Arabia Weddings (arabiaweddings.com) | Vendor directory listing | MENA's largest wedding directory (17,000+ companies) |
| 15 | weddingsonline.ae | Supplier listing | UAE wedding supplier directory with a music category |
| 16 | Platinumlist (platinumlist.net) | Partner content for event organisers | The UAE's main event ticketing site; organisers need music between sets |
| 17 | SAE Institute Dubai (sae.edu, Dubai campus) | A talk or a student-project partnership | Audio school in Dubai; a link from an education domain |
| 18 | Mixcloud (DJ Zaino's profile) | Link to sonobolt.com in the profile | His own profile; consistent founder identity (E-E-A-T) |
| 19 | SoundCloud and Spotify for Artists (DJ Zaino) | Same | Same |
| 20 | LinkedIn (company page and Ahmad Al Zain's profile) | Website field and a launch post | Ties the founder to the company for Google's entity graph |
| 21 | Product Hunt (producthunt.com) | A launch | Tech audience; a lasting profile page |
| 22 | There's An AI For That (theresanaiforthat.com) | A listing | The largest AI-tools directory; matches "AI DJ mix" searches |
| 23 | Google Business Profile | A profile for quotesdone technologies, service area UAE | Local results and the knowledge panel; same name, address, phone as the footer |

Do not send songs or claim anything the product cannot show (docs/brand/copy/v3/CLAIMS-CHECK.md). Every outreach
email goes from a sonobolt.com address.
