# App microcopy (v3)

Replaces `../APP-MICROCOPY.md`. Every line says what is happening or what happens next. Items marked **Legal** must stay matched to `docs/legal/TERMS.md`, so do not change them for tone alone. Items marked `[NOT BUILT]` describe a screen the product does not have yet (`CLAIMS-CHECK.md`).

The current app (`src/djai/lean/web/static/index.html`) still reveals the method, for example "beat-matched", "tempo-matched" and handover points. Those strings go when this copy lands (DJAI-133).

## Sign up `[NOT BUILT]`

| Element | Copy |
|---|---|
| Title | Bring the songs. |
| Lede | Create your account to start a mix. |
| Buttons | Continue with Apple · Continue with Google |
| **Tick (Legal: Terms 1.2)** | I accept the [Terms](/terms) and have read the [Privacy Policy](/privacy). |
| Tick missing | Please accept the Terms to continue. |
| Returning | Welcome back. |
| Sign in failed | We couldn't sign you in. Please try again, or use another method. |
| Country not open yet | Sonobolt isn't open in your country yet. We're starting in the UAE. |

## New mix

| Element | Copy |
|---|---|
| Title | New mix |
| Drop area | Drop your songs here, or a zip of them. |
| Button | Choose files |
| Limits | MP3, WAV, M4A or FLAC, up to {max_file_mb} MB each. |
| Rights reminder under the drop area | Only songs you have the rights to use this way. [What this means](/questions#rights) |
| Large upload | {size} to upload. Wi-Fi is a good idea, and this page needs to stay open until it finishes. |
| Reading a zip | Opening your zip. |

### Track lines

One line per song: the title, a small waveform, then three figures. No scores, and nothing about what will happen to the song.

> **Evening session 2**
> 124 BPM · 8A · Energy 7

| Element | Copy |
|---|---|
| While a line is loading | Reading this song |
| Figure unavailable | A dash, on its own. No apology |
| BPM tip | Beats per minute: how fast the song moves. |
| Key tip | The song's musical key, in Camelot notation. |
| Energy tip | How hard the song drives, from 1 to 10. |
| **Note under the list (Legal: Terms 15.2)** | BPM, key and energy are our estimates. |
| Remove a song | Remove |
| Count | {n} songs · about {length} |

*The example title is a placeholder. Never use a real song or artist in a sample, a screenshot or a placeholder (DJAI-130).*

*Developer note: `build_tracklist` already returns BPM, key and energy, after the mix. Showing them on the create screen needs a fast reading of each song at upload (DJAI-133).*

### Length

| Element | Copy |
|---|---|
| Label | How long should it run? |
| Help | Up to 8 hours. Always one file. |
| Songs needed | This length needs about {needed} songs. You have {n}. |
| Too few for the length | Add about {extra} more songs, or choose a shorter mix. |
| Quote | AED {total}. That's the most you'll pay. |

### Style

| Option | Description |
|---|---|
| DJ mix | Songs are shortened and hand over from one to the next, the way a DJ would play them. |
| Full songs | Every song plays whole, joined to the next. |

### Running order

| Option | Description |
|---|---|
| Choose it for me | Sonobolt finds the order. |
| Keep my order | Your songs play as you listed them. |

### How it moves

Label: **How should it move?** Offered as chips, and the first is selected by default.

| Option |
|---|
| Leave it to Sonobolt |
| Build to a peak |
| Start high, end calm |
| Warm up, peak, cool down |

| Element | Copy |
|---|---|
| Request label | Anything else? Optional. |
| Request placeholder | Tell us how it should feel. |
| Request too long | Please keep this under 1,000 characters. |
| Next | Continue |

*The placeholder must never name a song or an artist (`CHECKLIST.md` row 20).*

## Confirm your order

Title: **Check your order.**

| Element | Copy |
|---|---|
| Name label and hint | Name. For your invoice. |
| Email label and hint | Email. Your download link comes here, so please check it. |
| Summary rows | Songs · Style · Length · Order |
| Order values | Chosen by Sonobolt · As you listed them |
| Price | AED {total} |
| Price note | You pay for the length delivered, never more than this. If we don't deliver, you pay nothing. |
| 24-hour note | Your link opens for 24 hours once your mix is ready, and it's the only copy. |
| Section heading | Before we begin |

### Ticks (Legal: Terms 1.2, 4.1, 6.1, 6.2)

Two separate boxes for each job, as Terms 6.1 requires. A third for orders placed without an account. The wording is recorded with the job, so any change here bumps `TERMS_VERSION` and matches `RIGHTS_STATEMENT` and `AGE_STATEMENT` in `app.py`.

| Tick | Copy | If missing |
|---|---|---|
| Rights | I own or hold licences for every right in these songs that this mix and my use of it need, as set out in [clause 6 of the Terms](/terms#6). | Please confirm your rights in these songs. |
| Age | I am 18 or older, or the age of majority where I live if that is higher. | Please confirm your age. |
| Terms, no account | I accept the [Terms](/terms) and have read the [Privacy Policy](/privacy). | Please accept the Terms. |

### Order button (Legal: `RED-TEAM.md` C4)

| State | Button |
|---|---|
| Online checkout on | Order and pay AED {total} |
| Checkout off | Place order |

With checkout off, this note stays: **Nothing is charged today. Your invoice shows as unpaid, and we'll tell you before any invoice becomes payable.**

## Uploading

| Element | Copy |
|---|---|
| Title | Bringing your songs in. |
| Note | Please keep this page open until the upload finishes. After that, you can leave. |
| Progress | {percent}% · {n} of {total} songs |
| Finishing | Almost there. Large files take a moment. |
| Cancel | Cancel upload |
| Cancelled | Upload cancelled. No mix was started and you owe nothing. |

## Making the mix

*The owner's brief: "we do our magic", in professional language. Keep some mystery and reveal no method. Give no time we can't keep: speed is unmeasured.*

| Title options | Why |
|---|---|
| **We'll take it from here.** | My pick. It is what a professional says when they take a job off your hands, and step 2 on the homepage says the same |
| Your set is in the works. | Warm, with a nice use of "set". Slightly chatty on a screen people will reread |
| Leave the rest to us. | Good, and it reads a little more like a request than a fact |

Title: **We'll take it from here.**

Lede: **You can close this page. We'll email your link when your mix is ready.**

Time: **Longer mixes take longer.**

The stages keep their code keys. Only the words on screen change. `stems` and `analysis` show as one stage, so the method stays private.

| Key | Label | Line |
|---|---|---|
| `upload` | Songs received | All {n} are in. |
| `stems`, `analysis` | Getting to know your songs | Every song, start to finish. |
| `planning` | Finding the order | Where it opens, and where it goes. |
| `planning`, own order chosen | Following your order | The way you listed it. |
| `rendering` | Mixing | The set is coming together. |
| `check` | Final check | One last pass, first bar to last. This part is software. |

| Element | Copy |
|---|---|
| Queued | Your mix is in line. We'll start it as soon as we can. |
| Connection lost | We can't reach Sonobolt from here. Your mix carries on regardless. Trying again. |
| Withdraw link (**Legal, wording fixed: Terms 10.10**) | Withdraw from contract here |
| Withdraw title | Stop this order? |
| Withdraw body | This stops the mix, and you owe nothing for it. You can withdraw until the mix is delivered. |
| Withdraw button (**Legal, wording fixed**) | Confirm withdrawal |
| Keep button | Keep my order |
| Withdrawn | Order withdrawn. You owe nothing. |

## Held for review (Legal: Terms 2.4, 9.3)

| Element | Copy |
|---|---|
| Title | One more look. |
| Body | Our check flagged parts of this mix, so one of our team is reviewing it before it goes further. They use it only to judge its quality. |
| Time | If nobody has decided within 24 hours, we decline and delete the mix, and you owe nothing. |
| Declined | We decided not to deliver this mix. It has been deleted, and you owe nothing. |

## Your mix is ready

Title: **Your mix is ready.**

| Element | Copy |
|---|---|
| Lede | This is the only copy. Your link is open until {time} on {date}. |
| Primary button | Download your mix |
| Link label | Your private link |
| **Link note (Legal: Terms 3.3)** | Anyone with this link can open your mix, so please treat it like a password. |
| Copy link | Copy link |
| Copied | Copied |
| Price line | AED {total}. [View your invoice] |
| Email waiting | We're sending your link to {email}. |

### Tracklist

| Element | Copy |
|---|---|
| Section heading | Tracklist |
| Line | Same as the track line above |
| **Note (Legal: Terms 15.2)** | BPM, key and energy are our estimates. Key is in Camelot notation. |

### About this mix

| Case | Copy |
|---|---|
| Passed | Our check found nothing to flag. |
| Passed with notes | Our check passed this mix and noted a few moments a careful listener may hear. |
| Short mix | This mix runs {length}, shorter than the {requested} you asked for, because every usable song is in it. You pay for the length delivered. |
| Method line | Checked by software. This is an estimate, not a review by a person. |

*Developer note: notes shown here must not carry internal terms such as stems, bass swaps or tempo meets. Never show the critic's score to a customer (`critic-score-not-quality`).*

## My mixes `[NOT BUILT]`

| Element | Copy |
|---|---|
| Title | My mixes |
| Empty | No mixes yet. Bring the songs, and your first one will appear here. |
| Empty button | Start a mix |
| Row, making | Mixing now |
| Row, in line | In line |
| Row, in review | One more look |
| Row, ready | Open until {time} on {date} |
| Row, closing soon | Closes in {n} hours |
| Row, closed | Closed on {date} |
| Row, not delivered | Not delivered. You owe nothing. |
| Row button, ready | Download |
| Row button, closed | Make it again |
| Row summary | {length} · {n} songs · AED {total} |

*"Make it again" opens a new mix with the same length and style, and the songs empty: they have been deleted. The next screen makes that clear.*

## Mix closed

| Element | Copy |
|---|---|
| Title | This mix has closed. |
| Body | The 24 hours have passed and the mix has been deleted. We keep no backup, so it can't be restored. To have it again, upload your songs and start a new mix. |
| Button | Start a mix |
| **Kept records (Legal: Terms 3.3, 9.6)** | Your order record and invoice stay available here, as the [Privacy Policy](/privacy) explains. |

## Delivery email

Replaces the strings in `src/djai/lean/web/mail.py`. The owner's points all stay: no backup, the only copy, valid 24 hours, not downloaded means paying again, and his line on responsibility (DJAI-134).

| Subject options | Why |
|---|---|
| **Your mix is ready** | My pick. Exact, and it can't be mistaken for marketing |
| Your Sonobolt mix is ready | Clearer in a crowded inbox, if the sender name is unclear |
| Download your mix within 24 hours | Urgent. It would suit a reminder, if one is ever built |

**Subject:** Your mix is ready

**Preview text:** Your link is open for 24 hours, and it's the only copy.

**From:** Sonobolt

---

Hello {first_name},

Your mix is ready.

{length} · {song_count} songs · one file

**[Download your mix]**

Your link is open for 24 hours, until {time} Gulf Standard Time on {date}. Please download your mix before then.

This is the only copy. We keep no backup, so once the link closes the mix can't be restored, and we can't be responsible for a mix that wasn't downloaded in time. To have it again, you would upload your songs and pay for a new mix.

Anyone with this link can open your mix, so please keep it private.

If the link doesn't work or the mix seems faulty, reply to this email, ideally before the link closes, and we'll put it right at no charge.

With thanks,
Sonobolt

AED {total}. [View your invoice]

quotesdone technologies, Dubai, UAE. Licence [LICENCE DETAILS].
[Terms](/terms) · [Privacy](/privacy)

---

*The fault line keeps Terms 9.9, 10.7 and clause 18 intact: a missed download is a new order, and a faulty mix or a broken link is not. If `first_name` is empty the greeting is "Hello,". A reminder email a few hours before closing would save customers real money. It isn't built, so nothing here promises one.*

## When something goes wrong

Each one says what happened, what it costs, and what to do. "You owe nothing" comes first wherever it applies.

### While adding songs

| Case | Copy |
|---|---|
| Too few songs | Add at least {min_files} songs to make a mix. |
| Same song twice | These files are the same song. Add at least 2 different songs. |
| Too many files | That's more than {max_files} songs. Please remove a few. |
| File too large | {filename} is over {max_file_mb} MB. Please choose a smaller copy. |
| Upload too large | That's over the {max_total_gb} GB limit for one mix. Please remove a few songs. |
| Song too long | {filename} runs over {n} minutes, so it will stay out of the mix. |
| Wrong file type | We can't use {filename}. Please choose MP3, WAV, M4A or FLAC. |
| Unreadable file | We can't read {filename}. Please export it again. |
| Unreadable zip | We couldn't open that zip. Please create it again. |
| Unsafe zip | We didn't open that zip, because a file inside has an unsafe path. Please create it again. |

### While ordering

| Case | Copy |
|---|---|
| No length chosen | Choose how long the mix should run. |
| No style chosen | Choose a style: DJ mix or Full songs. |
| Length out of range | Choose a length up to 8 hours. |
| Name missing | Please enter your name for the invoice. |
| Email invalid | Please check your email address. Your download link comes here. |
| Too busy | We're at capacity right now, and your order hasn't been placed. Please try again later. |
| Too many orders | Too many orders from this address. Please try again later. |
| Short of space | We can't take this mix right now, and your order hasn't been placed. Please try again later. |
| Payment declined | Your payment didn't go through, and your order hasn't been placed. Please try another card. |

### While uploading

| Case | Copy |
|---|---|
| Stopped | The upload stopped. Check your connection and try again. |

### While making the mix

| Case | Title | Body |
|---|---|---|
| Mix failed | This mix could not be made. | You owe nothing. The fault was on our side, and your invoice is void. Your songs have been deleted, so a new mix starts with a new upload. |
| Too few usable songs | This mix could not be made. | You owe nothing. Fewer than 2 of your songs could be used together. Try a closer selection of songs. |
| Songs left out | Songs that could not be used | {list}. The rest of your mix is unaffected. |
| Too long in the queue | This mix could not be made in time. | You owe nothing. Your songs have been deleted, so a new mix starts with a new upload. |
| Link could not be sent | We couldn't reach your email address. | You owe nothing. Your download link never reached you, so this mix was not delivered, and it has been deleted. |

### Afterwards

| Case | Title | Body |
|---|---|---|
| Link incomplete | No mix at this link. | Check that the link is complete. A mix opens only from the exact link it was given. |
| Server trouble | Sonobolt is having a problem. | Please try again in a few minutes. Your mix isn't affected. |
| Playback | This browser couldn't play the mix. | The download still works. |
| Page missing (404) | This page isn't in the set. | [Back to the start] |

Never show a raw error such as a Python exception on a customer screen.
