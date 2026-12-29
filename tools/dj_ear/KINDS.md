# Faults only a listener can judge: set and pass mark, written before the files were built (27 December 2026)

Four kinds, each made in excerpts of about 30 s of freely licensed songs (CC BY, BY-SA), so the answer is known by
construction. Every excerpt is used once: a clean file is not the twin of a faulty one.

| Kind | Faulty | Clean |
|---|---|---|
| muddy | 200 to 500 Hz raised by 6 dB | untouched |
| harsh | 2.5 to 5 kHz raised by 6 dB | untouched |
| robot voice | the separated voice made monotone (phases zeroed), put back | the same separation put back unchanged |
| scrambled join | the first bar after a mid-file join has its four beats in another order | the same join, beats in order |

**Per kind: 10 faulty and 10 clean, one question each** ("is it X: yes or no?"). All files at the same loudness, names
saying nothing.

**Pass, per kind: at least 16 of 20 right.** By luck that happens 0.6 % of the time (all four kinds together under
2.5 %). A listener right 90 % of the time passes with 96 %, one right 85 % with 83 %, one right 75 % only with 41 %.
A kind passes or fails alone; no average across kinds. A file without a readable answer is wrong.

**Cost:** 80 listens, US$0.02 to 0.55 at the published figures (none read on the maker's price page).

Limits: one strength each, so nothing about faint faults. A pass says the listener tells these processed excerpts from
plain ones, not that it would find such a fault in a finished mix, and a raised band is only one way a mix is muddy or
harsh. A scrambled bar is a planted nonsense, not a judgement of whether a musical join is good: no join fault was found
whose answer is certain and which also asks for taste. Which of our checks would also see these was read from their code
(none judges tone or a voice), **not run**.

## Built on 27 December 2026

80 excerpts from 13 songs, private seed. Measured against the same excerpt untouched: muddy files have the band 2.0 to
4.8 dB higher against the whole (6 dB nominal; the whole rises too), harsh files 4.6 to 5.6 dB; in robot files the voice
carries at least 31 % of the level; scrambled bars differ from the plain join by more than their own size. Clean files
measure 0. Nobody has listened to any of them, so whether each fault is plain to a person is not shown: hearing a few
would be the first check, and the owner does not listen (DJAI-535).

## Measured, and two kinds taken off the paid list (28 December 2026)

Booth check on all 80 files and on the 40 faulty files without their faults, with bar lines, the join and htdemucs
channels: **no fault of any kind found** (a check failing on the faulty file and not on its twin). It also failed 6 to 10
of every 10 clean files (mostly `grid`), so it is not built to judge a bare song excerpt, and that may hide something.
The engine's file check is for a finished intro and was not run on these.

Comparing a band's share with **the same stretch of the source song** (1 dB line, fixed before looking) found 10 of 10
muddy and 10 of 10 harsh files with none of 20 clean ones. Against the whole song, with the line picked afterwards, it was
right on 18 and 20 of 20. So **muddy and harsh come off the paid list**, with this limit: it works by construction when the
mix's stretch of the source is known and nothing else changed the tone; a real mix adds EQ and a second song.

**Left for a listener:** robot voice and scrambled join, 40 listens, US$0.01 to 0.27, the same pass mark for each.
