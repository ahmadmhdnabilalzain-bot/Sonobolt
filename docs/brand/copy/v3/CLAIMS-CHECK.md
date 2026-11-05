# Claims check for v3 (internal, do not publish)

5 November 2026. Every claim in v3, run against `../CLAIMS-CHECK.md` and re-checked in the code and ledger on `origin/main` at c9a45f0. The earlier check was made at 96a22b7 and is out of date on several rows: AED pricing, the 8-hour cap, 24 hours, email, zip upload and DJ mix self-revision have all landed since. Its sections 1 to 3 on "first in the world" still stand, and v3 makes no such claim. I am not a lawyer and this is not legal advice.

Status: **True** (the code or Terms support it now). **Must be true** (a launch blocker: the line stays, and the product has to catch up). **Open** (needs a decision).

## Homepage, Pricing and About

| Claim | Status | Evidence, and what to do |
|---|---|---|
| One continuous DJ mix, in a single file | True | `DJAI-138`; one `mix.mp3` per job |
| Up to 8 hours | **Must be true** | Cap is 480 minutes in `pricing.py`, but the longest measured render is 2 hours and 8 hours is unmeasured (`DJAI-138`). Run a real 8-hour job before this ships |
| AED 100 per hour of mix; AED 300; AED 800 | True | `pricing.py`, Terms 10.1 |
| 2 hours 52 costs AED 286.67 | True | Terms 10.2 rule, 172 ÷ 60 × 100 |
| Quote is the most you pay | True | Terms 10.2 |
| Nothing added at checkout | True today | Stripe fees absorbed (`DJAI-137`), no VAT (`DJAI-175`), accountant to confirm once. If VAT comes, it comes out of the price (Terms 10.3) |
| No subscription | True | Nothing recurring exists |
| Nothing to pay if we don't deliver | True | Terms 10.5, 9.9 |
| Run again or refund if faulty | True | Terms 10.7. A re-run needs a new upload, which FAQ says |
| About 27 songs for each hour of DJ mix; about 17 for full songs | True as an estimate | `DJ_AVG_SONG_MINUTES` 2.2, `FULL_AVG_SONG_MINUTES` 3.5. Worth knowing: 8 hours of DJ mix needs about 218 songs. The limit is 250 files |
| Upload together or as a zip | True | Zip handling is in `app.py` on main |
| Email when ready | **Must be true** | `mail.py` is built. It needs SMTP configured and the v3 strings applied |
| Link open 24 hours from sending | True | `retention.py`, `mail.py` |
| Download and keep the file | True | Terms 9.2 asks the customer to keep a copy. Worded for a private copy, and the FAQ limits public use |
| Songs deleted as soon as the mix is ready | **Must be true in the Terms** | `retention.delete_songs` is merged (`DJAI-157`), but Terms 9.1 still says uploads stay until 24 hours after the job finishes. Terms and Privacy have to change, as the ledger already says. This is a better promise than the contract now makes |
| We don't keep your music | True for audio | Non-audio records stay (Terms 9.6, in FAQ). A court or legal hold can override (Terms 9.7). Headline-level simplification, with the exact detail in FAQ |
| Never used to train AI; no public pages or sharing | True | Terms 3.2, 3.4 |
| No mix leaves unchecked | True while settings stay on | `quality_check`, `hold_rejected` and `hold_unchecked` default on. A reject, or a check that could not run, goes to review. **Keep all three on in production** |
| Checks timing, level and every transition | True | `ears` critics: beats, phrase, loudness, `transition_judge`. Says that a check runs. It does not say the verdict is good, and the owner's ear has overruled it (`critic-score-not-quality`, `DJAI-144`) |
| Reworks it where it can | True | `render` and `render_full_songs` both run `revise_rounds` (default 2). A round is kept only if it scores higher |
| A mix that still fails goes to one of our team | True | `resolve_review`, Terms 2.4, 9.3. If nobody decides in 24 hours, it is declined and refunded. For a sole founder, someone has to be watching that queue |
| Founded by DJ Zaino, Ahmad Al Zain; credits | True | Confirmed by the owner (`DJAI-162`). Labelled "as an artist" on the homepage, with the "none connected" line on About |
| A list of every song in the mix | True | `build_tracklist` |
| BPM, key and energy per song, at create and in the tracklist | **Must be true** | Data is in `build_tracklist`, after the mix. Track lines on the create screen aren't built (`DJAI-133`). Marked as estimates |
| Sign-up, My mixes | **Must be true** | Not built (`DJAI-133`, `DJAI-134`). Marked `[NOT BUILT]` in `APP-MICROCOPY.md` |
| Payment at checkout | **Must be true** | Stripe is later (`DJAI-173`). The checkout-off note covers the gap |
| Tools for producers and musicians are coming later | True as a plan | Stated only on About and FAQ, with "later" in the same breath |
| Available in the UAE first | True | `DJAI-176`. Country gate still to build |
| Tracklist shows where each song starts | True in the data | `start` per row. Check that the screen shows it |
| Software makes the mix; no person chooses | True | Terms 3.1 |

## Dropped or reworded

| Old line | What happened | Why |
|---|---|---|
| If it isn't good enough, you don't get it. | Dropped. Replaced by "No mix leaves unchecked" and "If we don't deliver it, you don't pay" | A heuristic passed a mix at 9.4 that the owner called horrible. The new wording promises what the code does and what the Terms pay for |
| It listens to the whole mix. It has heard all of it. Before you hear a second. | Dropped. "Checks" everywhere | Only a person listens. The owner's own note makes the old word misleading |
| The mix that listens to itself. | Dropped | Rejected by the owner (`DJAI-162`) |
| Several minutes per song. | Dropped everywhere | Speed is unmeasured. Replaced by "Longer mixes take longer" and the email promise |
| Some songs were never going to meet. Sonobolt writes the bars. All you hear is one song becoming the next. | Dropped | Reveals method, and the owner called a bridge horrible (`DJAI-144`) |
| Try to find the joins. | Dropped | A dare the product can lose, on the same evidence |
| Plays as if a DJ were playing. It does not stop to think. | Dropped from homepage | An impression that invites a test. "The way a DJ would play them" survives only as the description of a style, in `pricing.py` wording |
| No song plays much past two minutes. | Dropped from marketing | True (`MAX_PLAY_S` 120), and it sounds like a limit |
| The method stays with us. | Reworded | The critic was right: it sounds guarded. Step 2 lists what you get instead |
| Your own licences section for venues; "For business: talk to us" | Moved to HELD, and the footer line removed | `DJAI-140` |
| Your mix is next. | Reworded to "in line" | Not true for a customer third in the queue |

## Changes needed outside the copy

| Change | Where |
|---|---|
| Songs deleted when the mix is ready | Terms 9.1, Privacy (`DJAI-157`) |
| No MC shouts | Terms 2.3 still lists "MC-style vocal shouts" as Added Material. The owner has ruled them out (`DJAI-155`) |
| Reveal no method on customer screens | `static/index.html` still says "beat-matched", "tempo-matched", and "after its 2nd chorus". `app.py` errors mention tempos ("more than 10 BPM apart") |
| Email strings | `mail.py` `compose`. Its docstring points at the old file; point it here |
| Stage labels and error strings | `static/index.html`, `app.py`, `jobs.py` |
| Tick wording | `RIGHTS_STATEMENT`, `AGE_STATEMENT`, `TERMS_VERSION` if the shorter rights line is used. If the long one stays, keep the Terms match |
| `site/build.mjs` rule requiring rights wording on every page | Still conflicts with `DJAI-130`, if that build remains in use |
| Ledger | The rejection and this rewrite need recording in `docs/USER-REQUIREMENTS-LEDGER.md` and `docs/CHECKLIST.md`. I own only this folder, so the caller must add them |

## Decisions and gaps for the owner

1. **Sound.** Nothing on the page can prove the mix sounds right. A simulated reader put it plainly: on words alone, nobody pays AED 300. The largest single gain left is Screen 8, with a cleared demo he has approved.
2. **Files.** Sonobolt needs audio files with rights. Many hosts have a streaming playlist and no files at all, so the mainstream customer in the party story may be unable to order. The FAQ says this straight. No copy can solve it, and it is the biggest business question this rewrite turned up. The first thing to test with real customers is whether they hold files.
3. **Arabic music.** UAE buyers will ask at once. Arabic rhythm and structure are unproven (`DJAI-007`), so the FAQ answer is withheld until he has heard the result. Launching in the UAE with this question unanswered is a real risk.
4. **Turnaround.** Someone planning for Friday has no way to know when to order. Measure it, then state it, ideally on Pricing and the order screen.
5. **Working DJs.** "No DJ booked" sits close to work some of his peers do at villa parties. It is his own story, told in his words, and only he can judge how it lands. The founder screen is the answer the page gives.
6. **Arabic site.** `VOICE.md` lists what it needs. Terms 18.4 and 21.6 promise it, and `RED-TEAM.md` C8 records a law firm's reading on consumer information. Decide before launch.
