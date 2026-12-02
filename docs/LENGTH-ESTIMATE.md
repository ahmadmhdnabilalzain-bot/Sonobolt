# Mix length estimate and quote (DJAI-222)

The customer no longer picks hours. They choose songs; the server estimates the length of the mix from them; the
page shows the estimate, a band and the price; the card holds **the estimate plus 10%** (owner's rule, 9 Nov 2026,
rounded up to the minute); the customer pays the exact delivered length (per minute at AED 99/hour), never more than
the hold. A mix that runs past the hold is our estimation mistake and is not charged beyond it; a shorter one is
charged only for what was delivered (the rest of the hold is released).

Page copy, for example (100 min estimated): "Your mix: about 1 h 40 min · AED 165. We hold up to AED 181.50 and charge
only the exact length delivered." (`estimate.length`, `estimate.price.total`, `quote.total`.)

## API

Everything below is implemented in `routes/public.py`, `routes/orders.py` and `pricing.py`. There is no `hours`,
`minutes` or `song_minutes` any more (a client that still sends them is ignored; the length is never taken from the client).

### `POST /api/quote` (a preview; no sign-in needed, but a signed-in session must send its `X-CSRF-Token` header like every POST)

Request (JSON):

```json
{"preset": "dj", "clean": false, "song_seconds": [243.1, 198.5, 211.0]}
```

* `preset`: `"dj"` or `"full"`.
* `song_seconds`: each chosen song's length in seconds, as the browser reads it (`0 < s < 3600`, at most 500, at
  least 2). A preview only: the order is priced from the lengths the server reads itself.
* `clean`: `true` is refused ("coming soon") while the option is hidden.

Response 200:

```json
{
  "estimate": {
    "songs": 50, "minutes": 72, "length": "1 h 12 min",
    "low_minutes": 66, "low_length": "1 h 6 min",
    "high_minutes": 78, "high_length": "1 h 18 min",
    "price": {"total_amount": "118.80", "total": "AED 118.80", "currency": "AED"}
  },
  "quote": {
    "minutes": 80, "length": "1 h 20 min", "total_amount": "132.00", "total": "AED 132.00",
    "currency": "AED", "lines": [ ... ], "preset": "dj", "clean": false
  }
}
```

* Units and rounding: lengths in the request are **seconds** (numbers, any decimals). Every `*_minutes` field is a
  whole number of minutes: `minutes` is the estimate to the nearest minute, `low_minutes` is rounded down, `high_minutes`
  rounded up, so `low_minutes <= minutes <= high_minutes` and all are at least 1. `*_length` is the same as text
  (`"1 h 12 min"`, `"45 min"`, `"2 h"`). Money is a string with two decimals in AED (`total_amount` `"118.80"`, `total`
  `"AED 118.80"`); the price is `minutes x 99 / 60` rounded half up to the fils. The band is wider for more songs
  (half-width 2 x (12.6 s x sqrt(songs) + 1.35 s x songs) for a DJ mix, +-7% for Full songs).
* `estimate.price` is the amount at the estimated length (what the customer should expect to pay).
* `low_minutes` / `high_minutes` are **information** (what we expect, about 8 in 9 mixes fall inside): the hold does
  not follow them.
* `quote` is **the most the customer can pay**: `estimate.minutes` plus 10%, rounded up to the whole minute (72 min
  gives 80; integer arithmetic, so 10 min gives 11), never above the longest mix (`config.max_minutes`, 240 by default). It is the card hold and the cap on the final bill
  (Terms 10.2: "the quote is the most you can pay").
* Errors are HTTP 400 `{"detail": "..."}` with text fit to show: fewer than 2 songs; unknown preset; clean; and a mix
  over the longest we make: `These songs make a mix of about 4 h 18 min; the longest we make is 4 h. Please remove
  some songs.` (422 for a malformed body, e.g. a negative length).
* `GET /api/config` has `pricing.max_hours`, `min_files`, `max_files`. Since DJAI-272 (10 Nov 2026) neither it nor the
  quote publishes the estimate's constants or its `method` sentence: the method is in this file and `pricing.py` only.

### `POST /api/jobs` (multipart, signed in, as before)

* Fields: `files` (songs or zips), `preset`, `clean`, `rights`, `age`, `terms`, `residence`, `statements_sha256`,
  `request`, and optionally **`quote_total`**: the `quote.total_amount` the customer was shown (e.g. `"132.00"`).
  `Idempotency-Key` header as before.
* The server stores the files, reads every song's length with its own ffprobe (a file it cannot read, or the pipeline
  would refuse, shorter than 60 s or longer than `max_song_minutes`, is not counted), estimates, prices, and holds
  `quote`. The mix then uses every usable song.
* `quote_total` given and different from the server's quote: **HTTP 409** `{"detail": "The price has changed: these
  songs make a mix of about X and the most you can pay is AED Y. Please check the quote and confirm again.", "estimate": {...},
  "quote": {...}}` (the server's new `estimate` and `quote`, same shapes as above, so the page can show them and ask the
  customer to confirm again); nothing is kept, and no order key is used up.
* Over the longest mix: HTTP 400 with the same text as `/api/quote`; fewer than 2 usable songs: HTTP 400 `Fewer than 2
  of these files are songs we can use ...`. In both the uploads are deleted and nothing is charged.
* 201 body: `{"id", "status_url", "job", "quote", "estimate", "invoice", "checkout_url"?}`; `quote` and `estimate` have the
  shapes above (`estimate.songs` is the server's count).
* A zip's contents are unknown to the browser, so the page cannot preview a zip; it should say the estimate is
  confirmed when the songs arrive and omit `quote_total` (the Stripe page shows "up to X (maximum price)").
* A length written in the `request` text ("make it 2 hours") no longer sets anything.

## Calibration

Data: `docs/length-calibration.json` (numbers only: song lengths, per-song play time, mix length, the report each
came from in `DJAI-lean/work/out`). Every figure below is reproduced by `tests/test_lean_web_length.py`.

### What was measured

Real renders of the current DJ-edit style (second-chorus exit, each song capped at `MAX_PLAY_S` = 120 s), songs
from the 40 test inputs (`DJAI-lean/work/inputs`, 134 to 336 s long, mean 241 s):

| Mix | Songs | Mix length | Sum of song lengths | Mix per song |
|---|---|---|---|---|
| set28_v1 | 28 | 40.7 min | 115 min | 87.3 s |
| new10 (integrated2) | 10 | 15.0 min | 37.3 min | 89.7 s |
| djedit_ab_new, fxv_test, cue_test | 4 | 6.5, 6.1, 6.9 min | | 97.9, 91.2, 103.2 s |
| bridge_test, splitmix_final | 3 | 6.1, 4.6 min | | 121.7, 92.0 s |
| web job on inputs 31, 34, 36, two orders | 3 | 5.0, 4.5 min | | 99.7, 89.9 s |

That is 9 renders from 8 distinct song sets (the web-job pair is one set), 56 song slots, 3 to 28 songs per mix.
Other renders on the PC (about 20 re-renders of the same 10 songs with different code, 897 to 938 s) are the same
song set and add no independent evidence; they show a run-to-run spread of ±2.3% from code changes alone. Renders
made by the unit tests with synthetic songs are excluded.

Finding: **the length of a DJ mix follows the number of songs, not their length.** In the 38 songs of the two big
sets the correlation between a song's duration and the time it plays in the mix is -0.04 (mean play time 104 s,
s.d. 14 s, never above 120 s). The cap is why: a 5.5-minute song and a 2.5-minute song both give about 1.5 minutes.

### Which model is best (leave one song set out)

Each model was fitted on all sets but one and asked for the held-out mix; mean absolute error over the 9 renders:

| Model | Mean abs. error | Worst |
|---|---|---|
| `c × (sum of song durations)` (the owner's first idea), fitted | 15 to 22% | 34 to 40% |
| `c × songs` (minutes per song) | 8.5 to 9% | 23 to 27% |
| **`a + b × songs`** (chosen) | **7.3%** | 20% (a 3-song test with a bridge join) |

With 9 renders, `c × songs` and `a + b × songs` are statistically tied (7.3% against 8.5 to 9% is inside the noise);
`a + b × songs` is kept because it fits the two big sets (10 and 28 songs) to under 1%, where the one-parameter model is
off by 8 to 12%.

Chosen: `mix seconds = 46.0 + 85.6 × songs` (`DJ_FIXED_SECONDS`, `DJ_SECONDS_PER_SONG`). The old planning guess of
2.2 min per song was 50% too high (the data say 1.43). Per-song random error: leave-one-out residuals have a
standard deviation of 12.6 s × sqrt(songs) (`DJ_SIGMA_SECONDS`). The fitted slope itself has a standard error of
1.35 s per song (`DJ_SLOPE_SE_SECONDS`), which adds 1.35 s × songs and dominates for big orders. The band is
±2 × (12.6 × sqrt(songs) + 1.35 × songs) seconds. For 10 songs: 15 min (13 to 17); 28 songs: 41 min (37 to 45); 50
songs: 1 h 12 (1 h 6 to 1 h 18); 170 songs: about 4 h 3 min (3 h 50 to 4 h 17).

Coverage, honestly: in a nested leave-one-set-out check (fit, scatter and slope error all recomputed without the
held-out set) **8 of the 9 renders fell inside this band, and 7 of 9 inside the band without the slope term**
(the earlier claim of 8 of 9 was in-sample). The miss is +73 s on a 3-song test. The hold is the estimate plus 10%,
not the top of the band, so a mix that runs longer than the hold is billed at the hold (our mistake, not charged);
expect that for orders whose true length is more than 10% over the estimate.

**Big orders are extrapolated.** Only two sets have 10 or more songs (10 and 28), from one owner's library; an order
of 50 to 170 songs rests on the slope from those two plus the seven short sets. The slope term widens the band for
them, but nothing was measured above 28 songs.

In code, a song contributes `min(85.6 s, its own length)`: a song shorter than 85.6 s cannot add more than it
lasts. That is a physical bound, not measured (the shortest song in the data is 134 s).

### Full songs

One real render exists: the web job on inputs 31, 34 and 36 (3 songs, 561.0 s of songs) came out 582.2 s, +3.8%.
It is **not enough to calibrate an error.** The estimate is the sum of the song lengths, with a band of ±7% (`FULL_BAND`)
that is the tempo rule's bound, not a measured error: songs more than 10 BPM apart are not joined, and the decks are
tempo-matched, so each song is stretched by at most about 5 to 7% (10 BPM is 5% of 100 BPM, 7% of 70 BPM). The
"intro overlaps the previous outro" assumption in the old docstring was wrong in this render: the mix was longer than
the sum, not shorter. Treat the Full songs band as provisional until more Full renders exist (one 10-song Full render
on the PC would give the first real error).

### Limits

* 8 song sets from one 40-song library of one owner's taste; no customer data. Other genres, slower or faster
  tempo mixes, songs with no chorus or with odd structure may differ.
* Songs the pipeline drops (no chorus, tempo more than 10 BPM from every other song, unreadable) are not in the mix
  but are counted in the estimate if they pass the length checks. set28 used 28 of 30 songs. A set with many such
  songs comes out shorter than estimated, which only lowers the bill.
* The band is a heuristic from a small sample, not a probability (coverage 8 of 9 nested, see above).
* Orders above 28 songs (up to about 170, the 4 h limit) are extrapolated, not measured.
* Rendering code changes move the length (±2.3% seen); rerun `tests/test_lean_web_length.py` after adding renders
  to `docs/length-calibration.json`, and update the constants in `pricing.py` to the refit it prints on failure.

## Billing, and what keeps the work inside what was priced

`pricing.bill_delivered` is unchanged: the delivered duration rounded to the nearest minute, at AED 99/60 per minute,
capped at the quote's minutes.

* **The planner is bound to the hold, loosely.** `plan_set` gets `hold minutes x PLAYED_PER_MIX` (1.13, the pooled
  played-per-mix ratio of the 9 renders, tested) as its ceiling, because it counts played minutes before the overlaps.
  For a typical order that expects the mix to stay inside the hold and keeps every song; songs past the ceiling are left
  out with the reason "not needed for the requested N minutes". It does **not** guarantee the mix is inside the hold:
  the renders had 0.90 to 1.19 played minutes per mix minute, so the worst one would reach 1.13 x 1.107 = about
  **1.25 x the hold**. That is our unbilled GPU cost, never the customer's bill. A ceiling that held every render inside
  the hold (hold / 1.11 played minutes) would drop about 15% of the songs of nearly every order, because the played total
  is typically 17% above the mix while the hold is only 10% above the estimate. It was briefly bound to the site maximum,
  which let a cheap quote become a long render.
* **A header cannot lie about the length.** Before any stem work the job decodes each song to nothing
  (`LeanEngine.decoded_seconds`, ffmpeg, 2 minute limit) and refuses a song whose decoded length exceeds the probed one
  by more than 5% + 2 s ("its audio is longer than its file says, so it cannot be priced or used"; the event
  `length_mismatch` is logged). The song limit (`max_song_minutes`) applies to the decoded length. With fewer than 2
  usable songs left the job fails and the invoice is void (the hold is released, as for any failed job).
  Remaining gap: the price is quoted from the probed lengths, so a lying file lowers the quote only for a song that
  is then refused and never rendered; the cost is one decode.

## Terms sentences that need the separate legal pass

`docs/legal/TERMS.md` (not touched here):

* **10.1**, sentence 3: "You can order any length the order page offers: up to 8 hours, or the lower maximum shown on
  the order page." Now: you upload songs, and we cannot make a mix longer than the maximum shown on the order page (4 hours at launch).
* **10.2**, sentence 1: "Before you order, we show a quote for the length you ask for." Now: before you pay, we show
  the length we estimate for the songs you uploaded, as a range, with the price at the estimate and the maximum price.
* **10.2**, sentences 2 to 5 ("That quote is the most you can pay ... If the mix runs longer than you ordered, you pay
  only the quote ... For example, a 3-hour order is quoted at AED 297.00 ...") need "the maximum price" in place of
  "the quote", "than we estimated" in place of "than you ordered", and a new example (for instance 50 songs: estimated
  1 h 12 min, AED 118.80; maximum AED 132.00 (72 min + 10% = 80 min); delivered 1 h 9 min costs AED 113.85).
* **10.7**: "materially different from what you ordered" is still true; check it against the estimate wording.
* The App's and website's price text ("AED 99 per hour, you choose the hours") and the Arabic Terms 10.1 and 10.2.
* Stripe's hold text: `Sonobolt mix, up to X (maximum price)` is already right.
