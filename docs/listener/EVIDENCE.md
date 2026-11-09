# DJ listener and join repair: first runs (10 Nov 2026)

**Status: implemented, measured on test songs, not heard.** Nobody has listened to these results. The listener has
no owner ratings yet, so every score below comes from first-guess limits. Where the listener agrees with the
critic or with the owner's earlier notes, that is a sanity check, not validation.

All songs are the Jamendo test set (31-40). Everything ran on the CPU of the local PC (22 threads, no GPU), with
nothing sent anywhere. Audio and run folders live in the session scratchpad, not in Git.

## 1. The listener on three existing test mixes (new10 order, 9 joins each)

Columns are the listener's score (0-10) and the critic's join rating where the render's `critique.json` has one.
The `lift_new10_final` critique predates per-join ratings, so its critic column is empty.

| Join | integrated2_new10 | lift_new10_final | chooser_new10 |
|---|---|---|---|
| 39 -> 31 | 6.5 / 5.1 | 7.1 / - | 7.3 / 5.8 |
| 31 -> 34 | 6.8 / 7.9 | 8.2 / - | 8.8 / 8.5 |
| 34 -> 36 | 8.8 / 6.1 | 7.7 / - | 8.8 / 6.0 |
| 36 -> 37 | 9.5 / 6.2 | 10.0 / - | 9.5 / 8.6 |
| 37 -> 40 | 10.0 / 5.2 | 9.9 / - | 8.4 / 7.6 |
| 40 -> 35 | 7.0 / 5.7 | 8.3 / - | 7.7 / 6.3 |
| **35 -> 33** | **6.2 weak / 4.2** | **5.8 weak / -** | **3.7 weak / 4.4** |
| 33 -> 38 | 8.6 / 4.7 | 8.5 / - | 8.7 / 3.3 |
| 38 -> 32 | 10.0 / 6.4 | 9.7 / - | 10.0 / 6.5 |

Reading:

- 35 -> 33 is the listener's worst join in all three renders. It is the join the critic also rates near the
  bottom, and the "instrumental with instrumental" kind the owner called horrible on 5 Nov.
- The listener's reasons there are a 7-8 dB energy drop, a blurred groove (0.54-0.60 of the songs' pulse) and
  a level jump of up to +5.9 dB.
- Elsewhere the two reviewers disagree often. Example: 33 -> 38 scores 8.6-8.7 from the listener and 3.3-4.7
  from the critic, whose reasons are harmonic clash. That is expected: they measure different things, and only
  the owner's ratings can say which one he hears.

Cost: 35-75 s per 15-minute mix on the CPU, mostly decoding the MP3.

## 2. Fresh renders with repair (`tools/listener/run_set.py --repair --flag-below 7.0`)

The flag line was raised from the default 6.5 to 7.0 for these runs, so that each set had at least one join to
work on. Both sets were rendered by this branch's engine (main at `5389b003`), so the re-renders come from the
same code as the mix.

### Fidelity

The two-song baseline render (the join's own shape, the two decks alone) matched the full mix to the sample.

- On 39 -> 31: residual -120 dB, gain 0.98, from 80 s before the join to 58 s after it. The match ended where
  the next join starts.
- Critic and listener scores of the baseline equal the mix's own scores within 0.2.

### Results

| Set (mix length) | Weak join (own shape) | Before: critic / listener | Kept | After: critic / listener | Splice window | Rest of the mix moves |
|---|---|---|---|---|---|---|
| A: 40 35 33 38 (6.8 min) | 35 -> 33 (big gap) | 4.4 / 6.1 | long blend, **played as the tempo cut** (19 % tempo gap) | 5.6 / 6.3 | 203.1-213.3 s | +7.5 s |
| A | 33 -> 38 (filter fade) | 3.9 / 6.7 | cut on the phrase | 3.9 / 9.7 | 304.1-308.1 s | 0 s |
| B: 39 31 34 (4.7 min) | 39 -> 31 (big gap) | 5.6 / 6.5 | bass-swap bar (4-bar blend, incoming bass on the one) | 7.6 / 8.5 | 104.4-138.6 s | +1.0 s |

Unflagged joins (40 -> 35 in A, 31 -> 34 in B) were left alone.

Byte check on the real files (`mix.wav` against `mix_repaired.wav`): every sample before the first window and
after each window, up to the next one, is identical.

- A: 203.1 s before, then 83.3 s and 108.7 s after the two windows.
- B: 104.4 s before, 143.5 s after.

`splice` checks this on every run and raises if it ever fails.

True peak in each repaired window (4x oversampled), against the -3 dBTP ceiling:

| Window | Repaired | Original |
|---|---|---|
| A, 35 -> 33 | -3.54 dBTP | -3.73 dBTP |
| A, 33 -> 38 | -3.81 dBTP | -3.59 dBTP |
| B, 39 -> 31 | -3.25 dBTP | -3.25 dBTP |

The local peak ride had nothing to do on these joins: its dip was 0.0 dB.

These figures are from the final code: a linear crossfade at the splice points, and the true peak measured
again after each splice. The kept shapes, scores and windows are the same as in the earlier runs.

### Splice quality

The residual at the splice points was -20.7 dB to -120 dB. A's first window, at -20.7 dB, is just inside the
-20 dB limit: listen there for a seam.

### What the alternatives showed

- **Blends fall back to the tempo cut.** Where the tempos can't meet (35 -> 33, 33 -> 38), `mix.plan` plays both
  blends as the old tempo cut. The repair now records that as `played` / `same_as` and judges that sound once.
- **The choice is smaller than five.** On those joins the real options were tempo cut, cut on the phrase,
  echo-out and filter sweep.
- **Echo-out and filter sweep never won.** The listener heard a 12-20 dB energy hole and a blurred groove in both,
  every time.
- **A's 35 -> 33 gain is small and uncertain.** The kept shape gained 0.7 combined points, and the listener moved
  only from 6.1 to 6.3. It is the least convincing repair here.

## 3. Cost per mix (CPU, measured; GPU minutes: 0)

| | Set A (4 songs, 2 weak) | Set B (3 songs, 1 weak) |
|---|---|---|
| Full render | 246 s | 122 s |
| Critic | 83 s | 38 s |
| Listener | under 3 s | under 1 s |
| Repair | 751 s (about 6 min per weak join) | 323 s |

The two sets ran at the same time on one machine, so each figure is an upper bound. Later reruns under heavier load
took up to 1.5x longer (repair 711-1020 s).

A repair costs one baseline plus up to five alternative renders of two songs, each judged by the critic. That
is about 1 CPU-minute per alternative.

No GPU was used. A local audio-LLM explanation would add GPU time that has not been measured
(`RESEARCH.md` section 3).

## 4. Not known

- **Whether any of this matches the owner's ear.** The listener is uncalibrated until he rates joins
  (`tools/listener/rate.py`). 27 clips from the three new10 renders are cut and ready.
- **Whether a kept repair sounds better.** Both scores are heuristics. The before/after clips are for his ears.
- **Hidden repairs.** The repair only sees joins the listener flags. A bad join the listener misses stays.
- **Thresholds.** The 7.0 flag line used here and the 0.5 margin are first guesses.
