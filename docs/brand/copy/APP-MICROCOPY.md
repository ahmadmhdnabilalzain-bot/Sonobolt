# App microcopy

Screens as they exist in `site/app/js/screens/`. Items marked **Legal** must stay matched to `docs/legal/TERMS.md`, so do not change them for tone alone.

This copy assumes the owner's decisions of 5 November 2026: **24-hour retention, AED 100 per hour, up to 8 hours, always one file**. The Terms and code still say 48 hours, US$50 and 6 hours. `CLAIMS-CHECK.md` section 6 lists what has to change together.

## Sign in and sign-up

| Element | Copy |
|---|---|
| Title | Welcome to Sonobolt. |
| Lede, before accounts ship | Accounts are on the way. For now, each mix has its own private link. |
| Buttons | Continue with Apple · Continue with Google |
| **Sign-up tick (Legal: Terms 1.2)** | I accept the [Terms](/terms) and have read the [Privacy Policy](/privacy). |
| Tick missing | Please tick this box to continue. |

## New mix

| Element | Copy |
|---|---|
| Title | New mix |
| Drop area | Drop your music here, or choose files. |
| Limits | MP3, WAV, M4A or FLAC. Up to {max_file_mb} MB each. |
| Too few songs | Add at least {min_files} songs to make a mix. |
| Song too long | Longer than {n} minutes, so this one will stay out of the mix. |
| Wrong file type | {filename} isn't a file type we can use. |
| Large upload | {size} to upload. Wi-Fi is a good idea, and this page needs to stay open until it finishes. |

**Style** (names and descriptions come from `pricing.py`, so change them there)

| Option | Description |
|---|---|
| DJ mix | Songs are shortened and flow from one to the next, the way a DJ would play them. |
| Full songs | Every song plays whole, joined to the next. |

**Order**

| Option | Description |
|---|---|
| Sonobolt chooses | We find the order. |
| As you listed them | Your order, kept. |

**Shape, offered as chips under Request**

| Now | Copy |
|---|---|
| Start calm and end with a peak | Build to a peak |
| Start high energy, end calm | Start high, end calm |
| Warm up, peak, then cool down | Warm up, peak, cool down |

| Element | Copy |
|---|---|
| Request label | Request, optional |
| Request placeholder | Tell us how it should feel. |
| Length label | Length, up to 8 hours |
| Song count hint | A mix this long needs about {needed} songs. |
| Quote | AED {total} · the most you pay |
| Next | Continue |

*Note: the request placeholder must never name a song or an artist (`CHECKLIST.md` row 20).*

## Confirm your order

Title: **Confirm your order**

| Element | Copy |
|---|---|
| Name hint | For your invoice. |
| Email hint | Your download link comes here. |
| Summary rows | Songs · Style · Length · Order |
| Order values | Chosen by Sonobolt · As you listed them |
| Price note | You pay for the length delivered, never more than this. If we don't deliver, you pay nothing. |
| Section heading | Before we begin |

### The ticks (Legal: Terms 1.2, 4.1, 6.1, 6.2)

Each is one confident line that links the Terms.

| Tick | Copy | If missing |
|---|---|---|
| Rights | I own or hold licences for every right in these songs that this mix and my use of it need, as set out in [clause 6 of the Terms](/terms#6). | Please confirm your rights in these songs. |
| Age | I am 18 or older, or the age of majority where I live if that is higher. | Please confirm your age. |
| Terms, for orders placed without an account | I accept the [Terms](/terms) and have read the [Privacy Policy](/privacy). | Please accept the Terms. |

**Why two ticks and not one.** The brief asked for a single line. Terms 6.1 requires two separate boxes for each job, one for rights and one for age, and 6.4 records the exact wording of both. One box would make those clauses false, so the checkout has one short line per box. Merging them would need Terms 4.1, 6.1 and 6.4 rewritten. I recommend against that, because separate ticks are better evidence.

*Developer note: these replace `RIGHTS_STATEMENT` and `AGE_STATEMENT` in `src/djai/lean/web/app.py`, whose rights line still mentions public playback in a store (`RED-TEAM.md` L2). The wording is recorded with each job, so bump `TERMS_VERSION` at the same time.*

**EU and UK consumers only (Legal: Terms 10.10).** Show this tick only if orders from those countries are taken.

> Please start my mix straight away. I understand I lose my right to withdraw once the mix is fully delivered.

### Order button (Legal: `RED-TEAM.md` C4)

| State | Button |
|---|---|
| Online checkout on | Order and pay AED {total} |
| Checkout off | Place order |

With checkout off, this note stays: **Nothing is charged today. Your invoice shows as unpaid, and we will tell you before any invoice becomes payable.**

## Uploading

| Element | Copy |
|---|---|
| Title | Bringing your music in. |
| Note | Please keep this page open until the upload finishes. After that, you can leave. |
| Finishing | Almost there. Large files take a moment. |
| Cancel | Cancel upload |
| Cancelled | Upload cancelled. No mix was started and nothing is owed. |
| Stopped | The upload stopped. Check your connection and try again. |

## Making the mix

Title: **Your mix is under way.**
Lede: **You can close this page. Your private link brings you back.**
Time: **Several minutes per song, and longer for long mixes.**

The stages keep their code keys and only the words on screen change. The method stays private, so `stems` and `analysis` appear as one stage.

| Key | Label | Line |
|---|---|---|
| `upload` | Received | Your music is with us. |
| `stems`, `analysis` | Reading | Getting to know each song. |
| `planning` | Planning | Deciding how the mix should run. |
| `rendering` | Building | The mix is taking shape. |
| `check` | Listening | Sonobolt is hearing the whole mix through. This part is software. |

| Element | Copy |
|---|---|
| Queued | Your mix is next. |
| Connection lost | We can't reach Sonobolt from here. Your mix carries on regardless. Trying again. |
| Withdraw link (**Legal, wording fixed: Terms 10.10**) | Withdraw from contract here |
| Withdraw screen title | Stop this order? |
| Withdraw body | This stops the mix, and nothing is owed for it. You can withdraw until the mix is delivered. |
| Withdraw button (**Legal, wording fixed**) | Confirm withdrawal |
| Keep button | Keep my order |
| Withdrawn | Order withdrawn. Nothing is owed. |

## Held for review (Legal: Terms 2.4, 9.3)

| Element | Copy |
|---|---|
| Title | One more listen. |
| Body | Our automatic check flagged parts of this mix, so a member of our team is listening before it goes further. They hear it only to judge its quality. |
| Time | If nobody has decided within 24 hours, we decline and delete the mix, and you owe nothing. |
| Declined | We decided not to deliver this mix. It has been deleted, and nothing is owed. |

## Your mix is ready

Title: **Your mix is ready.**

| Element | Copy |
|---|---|
| Lede | This is the only copy. Your link works until {time} on {date}. |
| Primary button | Download your mix |
| Link label | Your private link |
| Link note (**Legal: Terms 3.3**) | Anyone with this link can open your mix, so treat it like a password. |
| Copy link | Copy link |
| Price line | AED {total}. [Open the invoice] |

### Tracklist: one line per track

Each track gets one quiet line under its title and nothing else. No scores, and nothing about what happened at each join.

> **Evening session 2**
> 124 BPM · 8A · Energy 7

| Element | Copy |
|---|---|
| Section heading | Tracklist |
| Note below (**keep: Terms 15.2**) | BPM, key and energy are estimates. Key is in Camelot notation. |

*Developer note: the tracklist shows BPM and key today (`result.js`), with no energy. Energy needs adding to the track data, shown as a whole number from 1 to 10. It is a heuristic reading, and the note above says it is an estimate. The example title is a placeholder.*

### About this mix

| Case | Copy |
|---|---|
| Passed | Our automatic check found nothing to flag. |
| Passed with notes | Our automatic check passed this mix and noted a few moments a careful listener may hear. |
| Short mix | This mix runs {length}, shorter than the {requested} you asked for, because every usable song is in it. You pay for the length delivered. |
| Method line | Checked by software. The rating is an estimate, not a human review. |

*Developer note: notes shown here must not carry internal terms such as stems, bass swaps or tempo meets. Filter them on the way out.*

## Your mixes

| Element | Copy |
|---|---|
| Title | Your mixes |
| Empty | No mixes on this device yet. |
| Note, no accounts | Listed on this device only. A mix also opens from its private link anywhere. |
| Row, available | Ready until {time} on {date} |
| Row, gone | Deleted on {date} |

## Mix deleted

| Element | Copy |
|---|---|
| Title | This mix has closed. |
| Body | The 24 hours have passed and the mix has been deleted. We keep no backup, so it cannot be restored. A new mix is a new order. |
| Button | Make a new mix |
| Kept records (**Legal: Terms 3.3, 9.6**) | Your order record and invoice stay available here, as the [Privacy Policy](/privacy) explains. |

## When something goes wrong

| Case | Title | Body |
|---|---|---|
| Mix failed | This mix could not be made. | Something went wrong on our side. Your invoice is void and you owe nothing. |
| Too few usable songs | This mix could not be made. | Fewer than two songs could be used. Nothing is owed. |
| Songs left out | Songs that could not be used | {list}. The rest of your mix is unaffected. |
| Link incomplete | No mix at this link. | Check that the link is complete. A mix opens only from the exact link it was given. |
| Page missing | Nothing here. | [Make a new mix] |
| Server trouble | Sonobolt is having a problem. | Please try again in a few minutes. |
| Playback | This browser couldn't play the mix. | The download still works. |

Never show raw errors such as a Python exception on a customer screen.

## Delivery email

Sent when a mix is delivered, using the job's real deletion time. Email is not built yet (`CHECKLIST.md` row 8).

**Subject:** Your mix is ready

**Preview text:** Available to download for 24 hours.

---

Hello {first_name},

Your mix is ready.

{length} · {song_count} songs · one file

**[Download your mix]**

Your link is open until {time}, Gulf Standard Time, on {date}. Please download your mix before then.

This is the only copy. We keep no backup, so once the link closes the mix cannot be restored, and a new mix would be a new order.

Anyone with this link can open your mix, so please keep it private.

If the mix seems faulty, reply to this email, ideally before the link closes, and we will put it right.

With thanks,
Sonobolt

AED {total}. [View your invoice]

[COMPANY], [ADDRESS]. Licence [LICENCE DETAILS].
[Terms](/terms) · [Privacy](/privacy)

---

*Note: the faulty-mix line keeps Terms 10.7 and clause 18 intact: a missed download is a new order, and a faulty mix is not. The deletion task can run a few minutes late (Terms 9.4), which is harmless here.*
