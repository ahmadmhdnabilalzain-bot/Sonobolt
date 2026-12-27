# The listening test, before any money is spent (27 December 2026)

**Question:** can the listening model hear faults that our free checks miss? **Nothing has been played to it.** It waits
for knowledge, tools and the program to be on main and green, and then for the owner's yes (DJAI-562).

**What it hears:** 32 short made-up tracks with a fault our checks did not find, mixed with 40 clean ones, in random
order, each 39 to 53 seconds, once each.

| Fault | Files | What it is | Why the free checks did not find it |
|---|---|---|---|
| Two basses | 16 (8 obvious, 8 faint) | a second bass line over 4 bars | the checker counts two basses only when both sound without a break for more than one bar; these take turns |
| Cut word | 16 (8 cut mid-phrase, 8 lose the last tenth of a second) | a spoken phrase stops early | the checker looks for a cut word only where a song leaves; these are inside the song |
| Clean | 40 | no fault | (to catch a listener that says "fault" to everything) |

**What it must answer:** one fault and its bar, or "clean".

**It passes only if all three hold:** it names the right fault on at least 23 of the 32; it calls at most 4 of the 40
clean files faulty; and on at least 70 % of those it names rightly the bar is within one.

**If it passes:** it may be used to *reject* a file for these two faults, never to approve one. **If it fails:** we do not
rely on its ears for them, and write code checks instead.

**Cost:** 72 listens, about US$2 to 5, assuming US$0.03 to 0.06 a listen. The price is not measured.

**Do this first, it is free:** both gaps look fixable in code (count basses that take turns; look for a cut word anywhere).
If the fixed checks catch these files, this test is not needed.

**Stays unproven either way:** the tracks are made up and far barer than songs; the voice is one person speaking, not
singing; nothing is about taste or about how well anyone mixes. A pass does not show the same faults would be heard in
real music.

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
