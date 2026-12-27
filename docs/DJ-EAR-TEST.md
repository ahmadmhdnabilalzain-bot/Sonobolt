# The listening test: nothing left worth paying for yet (27 December 2026)

**Nothing has been played to any model.** After the booth check was fixed, the free checks together miss only one thing
on a set of 120 made-up tracks: a spoken phrase that loses its last tenth of a second (5 of 8 such files).
A paid test on five files cannot tell a good listener from a lucky one, so **the advice is not to run it**. The checker is
being worked on again for cut words and will be re-read on an unseen set.

## What the free checks find (fresh set, a private seed; 8 files a cell)

| Fault | Engine file check | Booth check | Missed by both |
|---|---|---|---|
| Off beat, clear / subtle | 8 / 8 | 8 / 8 | 0 / 0 |
| Wrong bar, clear / subtle | 8 / 8 | not its job (see below) | 0 / 0 |
| Key clash, clear / subtle | 0 / 0 | 8 / 8 | 0 / 0 |
| Two basses, clear / subtle | 0 / 0 | 8 / 8 | 0 / 0 |
| Cut word, clear / subtle | 0 / 0 | 8 / 3 | 0 / 5 |

On the 40 clean tracks the engine raised nothing; the booth check called 1 "a cut voice". It also said so on 2 wrong-bar
tracks that have no cut. Its "hole" measure fired on wrong-bar tracks only because my files end in a second of silence
(checked: with the tail cut it is silent), so those are not counted as found.

The first 120 files (seed 537) are reported nowhere as a result: the booth check's limits were set on half of them.

## What only listening can judge, and how to test each against a known answer

None of this is measured by the checks above. Each test needs an answer that does not come from the listener or from us:

| Question | Known answer comes from | Limit |
|---|---|---|
| Is this transition musical? | pairs where one is a published professional mix of the two songs, or a planted bad choice (mid-phrase, effect over a voice) | taste; only the planted half is certain |
| Does the energy hold over the set? | the same songs in a planned order and in a deliberately sagging one | only large sags are certain |
| Does a scratch sound right? | a recorded scratch with its pattern named, against one with the pattern broken in time | needs licensed recordings |
| Muddiness the numbers miss | the same mix with a measured low-mid build-up added in steps | tests that step size, not all mud |
| Real sung words cut | free sung recordings with human word times, cut inside a word | no Arabic singing with word times was found |

A listener would have to beat chance on the planted side first. **Built since:** muddy, harsh, robot voice and a scrambled
bar at a join, 20 files a kind (10 faulty), pass at 16 right of 20 (luck 0.6 %), 80 listens, US$0.02 to 0.55; see
`tools/dj_ear/KINDS.md`. A free tone comparison then found the muddy and harsh ones, so **only robot voice and scrambled
bar are left: 40 listens, US$0.01 to 0.27**. The other rows are not built. No call has been made.

## The earlier design (kept for the record)

**Question:** can Qwen3.8-Omni-Flash, the listener the owner chose (DJAI-564), hear faults that our free checks miss?
**Nothing has been played to it.** No account, no key, no call. It waits for knowledge, tools and the program to be on
main and green, and then for the owner's yes (DJAI-562).

**What it hears:** 32 short made-up tracks with a fault our checks did not find, mixed with 40 clean ones, in random
order, each 39 to 53 seconds, once each.

| Fault | Files | What it is | Why the free checks did not find it |
|---|---|---|---|
| Two basses | 16 (8 obvious, 8 faint) | a second bass line over 4 bars | the checker counts two basses only when both sound unbroken for over a bar; these take turns |
| Cut word | 16 (8 cut mid-phrase, 8 lose the last tenth of a second) | a spoken phrase stops early | the checker looks for a cut word only where a song leaves; these are inside the song |
| Clean | 40 | no fault | (to catch a listener that says "fault" to everything) |

**What it must answer:** one fault and its bar, or "clean".

**It passes only if all three hold:** it names the right fault on at least 23 of the 32; it calls at most 4 of the 40
clean files faulty; and on at least 70 % of those it names rightly the bar is within one.

**If it passes:** it may be used to *reject* a file for these two faults, never to approve one. **If it fails:** we do not
rely on its ears for them, write code checks instead, and only then consider another model.

**Cost:** 72 listens, between US$0.02 and US$0.65. The program stops itself at the cap the run is given (US$2 suggested).
Both ends are estimates: published prices disagree (US$0.15 to 3.81 per million tokens in) and none was read on the
maker's own price page.

**Where the audio goes:** to Alibaba Cloud Model Studio, at the region of the address we configure (Singapore is the
international one; a "global" deployment may run in mainland China, so choose a regional one). From search extracts of
Alibaba's pages, not the pages themselves: it is not used for training without permission; prompts and answers are kept
up to 30 days, longer where law or security requires; zero retention is for enterprise customers. These test files are
made up, so nothing of ours or a customer's is in them. **Customers' audio needs its own decision and a privacy policy
that names the receiver.**

**Done since:** the two checks were fixed in code, and the table above is the result.

**Stays unproven either way:** the tracks are made up and far barer than songs; the voice is one person speaking, not
singing; nothing is about taste or about how well anyone mixes. A pass does not show the same faults would be heard in
real music.

## The model, as far as it could be read

| Item | Found | Where |
|---|---|---|
| Model id | `qwen3.8-omni-flash` | maker's report (arXiv 2609.25611) and search extracts of its API page |
| API | OpenAI-compatible chat, streamed; address per workspace and region | search extract |
| Audio | WAV or MP3 among others, up to 3 hours, base64 under 10 MB; resampled to 16 kHz | extract; report |
| Public weights | none found for the Omni model, so it cannot run on our machine and no GPU applies | Hugging Face listing, search |
| Price | not settled, see Cost | third parties disagree |
| Scores | MuChoMusic 82.6, MUSE 85.5 (Gemini 3.8 Flash 78.1, 57.5) | another maker's paper, arXiv 2612.11830 |

Those scores are question-answering about music. None measures finding a fault in a mix.

**Could not be read:** every page of alibabacloud.com and qwen.ai refuses this session, so API details, price and data
terms must be confirmed in the console before the first call.

**One file, or compared with something?** arXiv 2611.29375 plays two short clips and asks "same or different"; the best
model there reached 74 % against people's 87 % and was fooled by hiss. A clean twin does not exist for a real mix, so
using one would overstate the result. The real reference for a cut word is the original song, which we do have; that
is a second arm (twice the cost), worth running only if one file alone fails.

