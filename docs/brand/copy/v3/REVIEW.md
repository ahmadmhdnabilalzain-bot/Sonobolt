# Self-review of v3

5 November 2026. Reviewed by the writer and one simulated customer panel. No real customer and no outside editor has read this, and the owner has not seen it. "Read aloud" here means read line by line for rhythm against the benchmark samples by the same model that wrote it.

## Summary

The page now has a story, a one-idea-per-screen structure, and every claim traced to code or Terms. Its largest remaining weakness is outside the words: there is no sound to hear, and the page cannot say whether Arabic music works or how long a mix takes. Those are the three gaps a stranger found first.

## What each skill changed

| Skill | What it changed |
|---|---|
| `skills-and-plugins-first` | Set the list used here, with the worktree's own rules winning over generic advice |
| `founderos:positioning-and-gtm` | Set the category as a DJ mix made to order, positioned against the phone going round and the playlist. Rejected "AI DJ" and "audio platform". Fixed the pillar order: one file, your songs, the price. Channels were not in this brief and were not chosen |
| `founderos:landing-page-copy` | Moved the two problem scenes directly after the hero and made the page argue in order, problem to answer to how to proof to price. Kept one action. Its Copy Test (speed, stack, failure) removed the compound claims. Its honest-fallback proof put the founder and no-delivery-no-payment up front, and it flagged the demo as the missing proof |
| `marketing:draft-content` | Page title, description, share line, SEO terms, alt text, and email subject options with preview text |
| `ecc:brand-voice` | Built the voice profile from the owner's own words and the ledger. The benchmarks went into a separate craft analysis, because this skill does not accept them as a voice source. Added the rule against "not X, just Y" and bait questions |
| `design:ux-copy` | Every error now reads what happened, cost, fix. Buttons name the outcome ("Download your mix", "Keep my order"). Waiting screens set expectations without a time. One term per thing across the app |
| `humanizer:humanizer` | Removed the shaped closers and the staged contrasts that v2 relied on ("Done badly, everyone hears it. Done well, nobody notices"). Removed em dashes and "It's not". Forced the third item out of lists where only two were true |
| `marketing:brand-review` | The findings below |
| `founderos:customer-proxy` (agent) | Three simulated strangers, below |

## Customer proxy

Simulated people, not market evidence. Rana, a villa host; Khalid, a driver whose first language is Arabic; Marco, a working DJ. All three understood Screen 1 correctly. It was run on the first draft, using only the words.

| What they said | What changed |
|---|---|
| "Upload them together or as a zip" assumes files. Rana's songs are a streaming playlist | Step 1 now says "song files". FAQ answers streaming directly. The underlying business gap is in `CLAIMS-CHECK.md` |
| How many songs fill three hours? | "About 27 for each hour of DJ mix" added to step 1 |
| "The mix follows, 24 hours after your link is sent": follows what? The deadline feels like a trap | Rewritten plainly. Step 3 now says "and keep the file", which answers the fear of losing it on Friday |
| "train anything": train what? | "train AI" |
| "For the hours without one" is too clipped to explain | "For the hours with no DJ" |
| "Checks": checks for what? If it sounds bad, who decides? | "the timing, the level and every transition". Faulty-mix remedy added on the same screen. Taste stays in the FAQ |
| "Tools for producers and musicians are coming later" is noise to buyers and a threat to DJs | Cut from the homepage. Kept on About and FAQ |
| How do I skip in one file? rekordbox already automixes | Two new FAQ answers |
| BPM means nothing to Rana | Removed from Screen 7. It stays in the app and the FAQ |
| No turnaround, and the party is Friday | **Not fixed.** Speed is unmeasured, so no claim can be made. Flagged for the owner |
| Arabic is never mentioned | **Not fixed.** Unproven. Flagged, and the FAQ answer is withheld |
| They need to hear a transition | **Not fixed.** Screen 8 is ready for a cleared demo |
| "No mix leaves unchecked" and "Three steps. One of them is ours" sound like marketing | **Kept.** One reader each. Both state a fact the page needs, and the rest of the body is plain. Worth testing on real readers |
| "We'll play the set" sounds like marketing to Marco | **Kept.** The owner's line, fixed |
| "No DJ booked" reads as his gigs | **Kept.** The owner's own story. Flagged |

## Brand review against `VOICE.md`

The copy matches the voice profile on length, person, verbs and numbers. Scans of the five customer-facing files found no banned word in the copy itself (the only hits are my notes quoting the owner's "magic"), no em dash and no exclamation mark, and no speed claim. Each headline sentence is 2 to 6 words, and the median whole headline is 5.

| Issue | Location | Severity | Decision |
|---|---|---|---|
| Credits named on the homepage could imply a connection | Screen 5 | Medium | Added "As an artist:" |
| "We don't keep your music" is simpler than Terms 9.6 and 9.7, and contradicts 9.1 as written | Screen 10 | High until Terms change | Terms must follow `DJAI-157`. FAQ states the exact position |
| Step 2 said "ours" twice with the headline | Screen 6 | Low | Cut "That part is ours" |
| "Reads as a warning" risk from the 24-hour figure on the homepage | Screen 6, 10 | Medium | Stated as a benefit. Screen 10 is the first to cut if he disagrees |
| British "licence" against American benchmarks | Terms, FAQ | Low | Keep. Other words are chosen to read the same in both |
| "Up to 8 hours" sits in the hero with no 8-hour render on record | Screen 1, 4, 10 | High | Must be run before launch |
| Comparison with automix might be challenged | FAQ | Low | Describes how automix runs, names no product, and ranks nothing |

### Legal and compliance flags

No superlative, comparison with a named product, testimonial or logo on any page. Rights wording is only in FAQ, ticks, Terms and one line on the upload screen. The HELD venue section stays out of every build. Nobody qualified has reviewed this.

## Read aloud against the samples

Read after Apple's two-word lines and Pioneer's plain instructions. Cut or changed in this pass:

| Was | Now, or cut | Why |
|---|---|---|
| Sonobolt makes the whole DJ mix, from the first bar to the last, without anyone touching a fader. | Cut | 17 words, and a stranger has to picture a fader |
| You don't have to know what a downbeat is. | Cut | The line contains the exact word it says you don't need |
| The first song makes a promise and the last has to keep it. | Cut | A saying that sounds deep and carries no fact |
| Then comes the hard part. | Cut | A staged run-up |
| Nothing happens for a while. | Cut | Sounds like a fault, and it describes process |
| The stage is still yours. | Cut from the homepage | A stranger needs it explained |
| Your room deserves better than an ad break. | Held and rewritten | Pure slogan |
| It plays as if a DJ were playing, and it does not stop to think. | Cut | Reads as a claim about quality the owner hasn't heard |
| The move from one to the other sounds intended. | Cut | The critic's point. Weak ending, and the bridge claim went with it |
| and the hours take care of themselves. | Cut from About | A closer that restates the sentence before |
| Three lines of use cases under "Who it's for" | Replaced by two scenes | The owner's complaint |

Against Apple, these lines are plainer and carry less wit, because there is no footnote and no test behind any boast. Against Pioneer, they are warmer and carry fewer specifications, because the reader isn't a DJ. The lines I would defend hardest are "Somebody always misses the party", "Put the phone down" and "No file does that". The ones I am least sure of are "Three steps. One of them is ours", which v2's critic liked and a simulated reader did not, and the Screen 9 body, which is the longest passage on the page because it carries the most promises.

## Still open

Listed with reasons in `CLAIMS-CHECK.md`: sound, files, Arabic music, turnaround, working DJs, the Arabic site, the licence details. Everything in `ABOUT.md` waits for Ahmad's approval. `docs/brand/SITE-V3-BRIEF.md` did not exist when this was written. The picture notes in `HOMEPAGE.md` are my suggestions, and the copy needs re-reading against the brief when it arrives.
