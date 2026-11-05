# Claims check (internal, do not publish)

5 November 2026. I am not a lawyer, and this is not legal advice. No lawyer has reviewed it. Like the other internal legal notes, this file is not privileged.

## 1. Can Sonobolt say "first in the world"?

**No.** Other products already make continuous DJ-style mixes automatically, and some did so years ago. One of them, automixer.ai, takes uploaded files and returns a finished set, much as Sonobolt does.

The only route left is the word "proper": first to make a *proper* mix. That is an opinion that nobody can prove, and a reader would still take "first in the world" as a fact.

I also found no blind comparison of any of these products. So Sonobolt cannot be shown to be behind them, and it cannot be shown to be ahead of them. The owner's belief may turn out to be right about quality. "First" is the wrong word for it either way.

## 2. What I read

| Product | What it does | Date evidence | Source type |
|---|---|---|---|
| [automixer.ai](https://automixer.ai/) | Upload MP3, WAV, FLAC or AIFF. Analyses tempo, key, energy and phrases, proposes an order, generates transitions in seven styles including stem-based, swaps bass at the phrase, ranks 3 to 5 scored options per transition, exports WAV or MP3. From free to US$29.99 a month | Live, © 2026. Launch date not found | Vendor page, read in full |
| [djay Automix AI](https://www.engadget.com/2017/12/12/algoriddims-djay-pro-2-adds-ai-for-dj-cruise-control/) | Chooses and blends tracks by machine learning. [Rebuilt on its stem separation](https://algoriddim.com/press_releases/435-algoriddim-announces-major-update-to-djay-pro-ai) | December 2017; May 2021 | Press; vendor release |
| [Vande Veire and De Bie](https://asmp-eurasipjournals.springeropen.com/track/pdf/10.1186/s13636-018-0134-8) | Open-source research system: raw audio to continuous mixes, for drum and bass. The authors themselves call it the first of its kind, which shows how contested the word is | September 2018 | Peer-reviewed paper, via search summary |
| [RaveDJ](https://www.digitaldjtips.com/create-your-own-dj-mashups-instantly-using-artificial-intelligence/) | One click from song links to a mashup or a long mix | Press from [2018](https://www.edmtunes.com/2018/09/ravedj-artificial-intelligence-mixes/amp/); DJ tips article updated 2021 | Press. Its own site gives only one line |
| [DJ.Studio](https://dj.studio/) | Desktop mix editor. Orders tracks, places starter transitions, then you edit and export. [Its own field test](https://dj.studio/blog/ai-automation-dj-focused-daws) calls the first pass a starting point. Also sold by [Mixed In Key](https://mixedinkey.com/) | Page says it has turned 3 | Vendor |
| [MixMeister](https://www.digitaldjtips.com/reviews/mixmeister-express/) | Older desktop sequencer. Beat-matched default transitions, with the song order set by you | [Founded around 2000](https://equipboard.com/brands/mixmeister); review 2015 | Press, directory |
| [Apple Music AutoMix](https://9to5mac.com/2025/06/16/automix-apple-music-ios-26/) | DJ-style blends during playback, on Apple's catalogue. No uploads | June 2025 | Press |
| [Spotify Mix](https://www.stereonet.com/news/spotifys-new-feature-lets-you-blend-playlists-like-a-dj) | Playlist transitions and presets on Spotify's catalogue. No uploads | August 2025 | Press |
| [Offtrack](https://www.offtrack.com/) | Trims songs to highlights and blends them live, from streaming and local libraries | Not found | Vendor |
| [Mixed In Key](https://mixedinkey.com/) | Key detection, mashup and transition ideas. No full automatic mix on its own page | n/a | Vendor |
| [Serato Stems](https://serato.com/dj/pro/stems) | Real-time stems for a performing DJ. Not automatic mix creation | n/a | Vendor |
| [Mixo](https://www.mixo.dj/) | DJ library management. Does not make mixes | n/a | Vendor |

## 3. Could a narrower "first" or "only" work?

Not yet, and not safely.

| Narrower claim | Finding |
|---|---|
| First to mix from uploads | No. See automixer.ai and desktop tools |
| First stem-based automatic transitions | No. djay 2021, automixer.ai |
| Only one that scores its own work | No. automixer.ai scores and ranks options per transition |
| First to listen to the whole mix and revise it | No competitor page I read says it does this. That is absence of evidence, and only the Full songs style does it today (section 5) |
| Only one that writes new bridges between songs | Same: nothing found, nothing proved, and SFX Engine generates audio between two songs |

"Nothing found" does not support "only". Pages change and unlisted products exist.

## 4. The line to use

**Sonobolt makes the whole DJ mix, from the first bar to the last, without anyone touching a fader.**

With the hero, **The mix that listens to itself.** Both describe what it does, rank nobody and invite no comparison. A rival doing the same thing does not make either line false. I think they sound bigger than "first in the world", which is a phrase every startup reaches for.

Keep the brand guide's rule and `site/build.mjs`'s ban on the phrase.

## 5. Every claim against the product

Checked in the code on `origin/main` at 96a22b7.

| Copy says | Status | What to do |
|---|---|---|
| **Listens to the whole mix** | True for every job: `ears.critique` runs on the rendered mix, and a rejected mix is held | Hero is safe |
| **"Reworked or held back"** | Worded to be true today. **Only Full songs runs the self-revision loop** (2 rounds, `jobs.py` `render_full_songs`). `render` for the DJ mix style has no revise step, so a rejected DJ mix is held for a person, and it is not reworked | **Your brief said it revises before delivery. For the DJ mix, it does not yet.** Either add the loop to that style or keep this wording. Do not write "it fixes its own mistakes" until then |
| "Without anyone touching a fader" | True (Terms 3.1). A person may listen to a held mix but does not edit it | Keep |
| "Writes the bars between them" | `bridge.py` is built, and `mix.py` falls back to a tempo cut when a bridge cannot be built. Its own docstring says nobody has listened to the patterns | Owner should hear several before this ships. Worded "when two songs need it" |
| "No song plays much past two minutes" | `djedit.plan_edit(max_play_s=120)`, DJ mix style only | Worded for DJ mix. Keep "much past" |
| "Up to 8 hours, one file" | **Not true yet.** Limit is 360 minutes (`jobs.py`, `pricing.py`). One file is how it renders today, but nothing I read shows 8 hours has been run | Raise the limit and run a real 8-hour job before launch |
| "AED 100 per hour" | **Not true yet.** `pricing.py` and Terms 10 use US$50 | See section 6 |
| "24 hours" | **Not true yet.** Default is 48 (`jobs.py`, Terms 9.1) | See section 6 |
| "BPM, key and energy on one line" | BPM and key are shown today. Energy is not | Add to track data |
| "Delivery email" and "your download link comes here" | No email code exists (`CHECKLIST.md` row 8) | Build it, because the 24-hour promise leans on it |
| "As if a DJ were playing" | Impression, in the founder's words | Reads as opinion. Keep it there and do not turn it into "as good as" |
| "Try to find the joins" | A dare on quality, with no demo yet | Only after the owner hears a cleared demo |
| Founder credentials | From his own 2026 press kit, with no independent check. Real name is from the owner's brief and is not in the kit | Stated as his bio. Client names stay off the page unless he confirms, and no logos. See `ABOUT.md` |
| Founder note | Drafted from his brief, not his words | Marked `[CONFIRM: his words]`. Not a quote until he approves it |
| Remix and production tools | Not built | Marked "Coming later" |

## 6. Changes needed outside the copy

These must move together or the site and the Terms will disagree.

| Change | Where |
|---|---|
| 24 hours | Terms 9.1 (the one line), `DJAI_RETENTION_HOURS`, `invoices.py` default, `GONE_HTML`. Terms 9.3 makes held mixes expire on the same clock, so **held mixes now need a decision within 24 hours** |
| AED 100, 8 hours | Terms 10.1 and the 10.2 example (AED 300, AED 286.67 at 2:52), `pricing.py`, Stripe currency, invoices. I kept per-minute billing because the Terms have it. If "flat" meant whole hours only, tell me and the price lines change |
| VAT | Terms 10.3 says the consumer price includes tax. If VAT applies, it comes out of AED 100. Ask an accountant |
| Tick wording | `RIGHTS_STATEMENT`, `AGE_STATEMENT`, `TERMS_VERSION` |
| Marketing rules | `site/build.mjs` fails any page lacking "only music you have rights to", which conflicts with DJAI-130. Move the check to the FAQ or remove it. Its ban on "store" and "venue" should stay on the homepage |
| `CHECKLIST.md` row 20 | The product must lose the commercial song title and store descriptions |

## 7. Decisions for the owner

- **Arabic.** You asked for none, and I added none. With about 99% of first users in the UAE this matters more: `RED-TEAM.md` C8 records one law firm's reading that most consumer information must be in Arabic, with reported fines of AED 50,000 to 1m. Terms 18.4 and 21.6 also promise an Arabic version. I could not open the UAE statute. Either make that statement true or take advice before launch.
- **No rights line on the homepage.** Done as you asked. The rights wording sits in the FAQ, Terms and ticks. Marketing weighs more than terms (`RED-TEAM.md` L2, L9), so the safeguard is the copy's framing. It always says "your music" and suggests no song. The "party at home" and "long drive" themes are private uses, which also helps.
- **The method stays private, but the Terms do not.** Terms 2.1 lists stems and the lyrics lookup, and Privacy must keep naming providers. The FAQ handles it: the method is ours, and what happens to your files is in the Terms.
- **The held business section** is in `HOMEPAGE.md`, as asked, and it is written so the licence point is inseparable from the offer. A draft in the repository can still be asked for in a claim (`RED-TEAM.md` L12), and it does not make the offer safe to publish. The footer line stays soft for the same reason.
- **"Rebuilt in another genre"** says "your own track". Keep that word when this feature launches.
- **Name.** No professional trademark search has been done (`docs/brand/kit/README.md`). Copy cannot fix that.

## 8. What a superlative would need

For "first", "only", "best" or "number one", at minimum:

1. One exact sentence defining the claim, including what counts as a "DJ mix" and where.
2. A dated, saved audit of competitors **before** publishing, repeated on a schedule. If a single earlier product exists, the claim fails.
3. For quality claims ("best", "sounds better"): a blind listening test with an independent panel, a stated method, and published results. Own critic scores do not count.
4. Wording that matches the evidence, such as "in our test of X, on this date".
5. Someone qualified signing it off for each country.

**Law, briefly.** In the US, the [FTC requires a reasonable basis](https://www.ftc.gov/legal-library/browse/ftc-policy-statement-regarding-advertising-substantiation) for objective claims before they run. Competitors can also sue under the Lanham Act, and [vague boasting is treated differently from factual statements](https://www.venable.com/files/Publication/073d0951-9fa6-4977-9e68-4deb21a819d8/Presentation/PublicationAttachment/c245d881-6fd8-434e-b068-52959159e864/Best-Explanation-and-Update-on-Puffery-You-Will-Ever-Read-Antitrust-Summer-2017.pdf). "First" is a factual statement. In the UK, the [ASA treats unqualified superlatives as comparisons with every competitor](https://asa.org.uk/advice-online/types-of-claims-superlative.html) and expects evidence. For the UAE, your main market, I found no authority I could read on this point, so that needs checking directly.

## 9. Limits of this check

- Pages were read through a summarising tool, except automixer.ai, which I read in a browser. Check the wording against the live page before relying on it.
- I could not open: DJ Mag on RaveDJ and djay (blocked), ZipDJ (blocked), RaveDJ's own page (no text without running it), Springer's page for the paper (redirect), dptribune (would not resolve). Search summaries stood in where the table says so.
- Most comparisons of rival tools come from DJ.Studio, a competitor. I used them only for what those tools offer, and made no quality judgement from them.
- I listened to none of the products and heard no Sonobolt mix for this work. Nothing here establishes how good any of them sound.
