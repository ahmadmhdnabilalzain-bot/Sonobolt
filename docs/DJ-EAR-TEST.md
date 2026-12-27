# The listening test, before any money is spent (27 December 2026)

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

**Do this first, it is free:** both gaps look fixable in code (count basses that take turns; look for a cut word anywhere).
If the fixed checks catch these files, this test is not needed.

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

## What the free checks did find (8 files a cell, fails on the faulty file and not on its clean copy)

| Fault | File check (engine) | Booth check |
|---|---|---|
| Off beat, 80 ms and 25 ms | 16 of 16 | 16 of 16 |
| Wrong bar, half and whole | 16 of 16 | 0 of 16 |
| Key clash, loud and faint | 0 of 16 | 16 of 16 |
| Two basses | 0 of 16 | 0 of 16 |
| Cut word, inside a song | 0 of 16 | 0 of 16 |

Neither raised a false alarm on the 40 clean files. The booth check had the exact separate channels, which is its best
case. Told where a song leaves and with the cut placed there, it caught 13 of the 16 cut words; that does not count here.
Its "two kicks at once" measure is left out: it finds hundreds of kicks in a silent channel and failed every clean file.
