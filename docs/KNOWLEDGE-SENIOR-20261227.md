# From a pool of rules to a DJ who decides, 27 December 2026

Asked for by the owner (DJAI-537): the knowledge of a senior international DJ. This page says what was added, on what evidence, and how
the deciding steps should use it. **Nothing here shows that he plays better.** That is for the exam, which another session writes and whose
content was neither seen nor asked for here.

## What changed

| | Before | Now |
|---|---|---|
| Entries | 302 | 304 (18 out, 20 in, 16 rewritten) |
| Our own judgement | 56 | 40 |
| Named practice / measured | 145 / 35 | 159 / 40 |
| Worked examples | 0 | 29 (order 10, join 11, intro 8) |
| Mentality text | none | 12 lines, `knowledge/mentality.md` |

**New ground:** the occasion; long sets with rests; how to travel in tempo unnoticed; looking three songs ahead; the one surprise; choice before technique,
place before technique; what published mixes measure about phrases and places; Turkish, Latin, afro house, amapiano and Egyptian floors; the faults
teachers name first; clean against memorable.

**Removed**, because the engine cannot do it or nobody here can judge it: five hand techniques (`scratching.jog-or-vinyl`, `chop-juggle`,
`jump-keeps-the-count`, `delay-juggle`, `cue-drumming`), `transitions.double-drop`, `transitions.tone-play`, `harmony.relative-mode`,
`harmony.maqam-pitch-processing`, `phrasing.length-by-tempo-and-style`, `genres.amapiano-light-hand`, `levels.car-is-second-opinion`, and advice for a person in a
room: `listening.next-room`, `short-sessions`, `again-next-day-away`, `same-passage-over-and-over`, `quiet-level`. `sets.room-between-big-moments`
became `sets.waves-in-a-long-set`.

## Evidence, and its weakness

This session could not open web pages: the network refuses them. The new sources were read as extracts of a search engine, often with the passage
quoted, and each says **(search extract)** after its link. Before one of them settles anything important, open the page.

| Strength | What it carries |
|---|---|
| Studies with counts | 1,557 published mixes and 20,765 joins: overlaps heap up at every 32 beats; of the places different DJs chose in one track only 40.4 % lay within a bar of each other. Places chosen by the voice raised an automatic DJ from 4.8 to 5.6 of 10 (human 6.7; 20 pairs). Songs of one's youth raise the wish to dance (online ratings). Very low bass, 11.8 % more movement (one concert) |
| Named DJs in interviews | Laurent Garnier, Ferry Corsten, John Digweed, DJ Jazzy Jeff, Nooriyah, Solomun, Colleen Murphy, warm-up DJs asked by Red Bull |
| Teaching pages and offers of wedding DJs | Latin, Turkish, Egyptian, afro house and amapiano floors, common faults |
| Still our own reasoning | how to order Gulf and Maghreb songs, dabke, what the occasion does to a set |

**Not found:** a working DJ who describes the order of a Gulf, Iraqi or Maghreb party. Only booking pages answer. The owner knows this better than any page found.

**A thought for whoever judges him:** if professionals agree on a place within a bar only 40 % of the time, matching one DJ's exact choice is not the measure
of a good one. Clean, defensible choices and a blind preference are.

## Why the knowledge changed his plan and not his choice

Read in the code and in the replay of `handover/DECIDE-FIRST-SONG-20261227.md`:

1. **Entries say what is true, not which option wins.** The model had to make that step alone, among options the entries never name.
2. **A tie goes to the code.** At a join and in an intro two blind listens decide, and the listener is often undecided. Then knowledge has no vote.
3. **Sometimes no offered action could do what the knowledge asked.** Then only the plan can change.
4. **He opens entries by symptom.** A good situation without a fault opens little.

## What the pool offers now

* `knowledge.mentality()`: how he thinks. Put first in every prompt that decides. 12 lines, so it can be there every time.
* `knowledge.for_situation(step, facts, symptoms, styles=...)`: the worked examples whose facts all hold, then the entries they rest on, then what `look_up` finds.
* `knowledge.lessons(examples)`: each example as options, pick, reason, **what it turns on**, and **what would change it**.

An example is offered only when every fact it needs was measured. Its picks are tested against the rulebook: none is a technique the owner's rules refuse there.

## Proposal for the deciding steps

`decide.py`, `dj_mind.py` and `set_mind.py` belong to other sessions; nothing in them was changed. The same three moves fit all:

**A. Ask for a decision, not for opinions.** After the entries, one question: for each option that can really be played, the strongest reason for and against
with an entry or example id; then the pick, the **one measured fact it turns on**, and what would have changed it. Code checks that the fact was among those sent
(`set_mind` does this for pairs already) and that the option exists. An answer without such a fact does not count.

**B. Give the knowledge the tie.** Order of deciding:

| | Result |
|---|---|
| 1 | a hard limit or a file check that fails: out |
| 2 | the ear prefers one version in both orders: that one |
| 3 | the ear is undecided or not allowed: the option the reasoned question picked **twice, with the options in reverse order the second time** |
| 4 | the two answers differ, or name no fact: the code's choice, as today |

So knowledge decides where the ear cannot, and never against a check or a clear ear. Record which row decided.

**C. Offer what the knowledge asks for.** When the best option is not among the actions, record it as `wished`. The wishes over many songs are the list of what to
build next. From the examples: thinning a melody further for one song (DJAI-531), moving a hand-over to the line's end, a second riser choice.

| File | Change |
|---|---|
| `dj_mind.py` | `consult`: put `mentality()` first; call `for_situation("mix", facts, symptoms, styles=...)`, with `hold` None given as `"none"`; add `lessons` to the prompt. `compare_by_ear` returns `undecided` apart from `lost`, so that row 3 can apply. With `regular_only` the reasoned question covers the details of that transition only |
| `set_mind.py` | facts for the examples: `{symptom: True, ..., "songs": n, "styles": [...]}`; `lessons` before the candidates; ask in step 4 for `turns_on`. Row 2 does not exist here (nothing is heard), so row 3 already is its rule |
| `decide.py` | facts: the symptoms heard at severity 3 or more and the failed checks as true, the other kinds as false after a listen, `own_drums`, `kick_heard`, `opening_bars`; the ranking question gets `lessons`. A kept version is also a decision: name the fact it turns on |
| `genre` to style | `latin` is a style of the pool now; map a Turkish lyric language to `turkish` |

**How to see whether it works**, before any exam: replay the same facts with and without the knowledge, words only, several times each. Count (1) how often the choice
differs, (2) how often it is the same between repeats, (3) how often the fact named is a true one. A knowledge that never changes a choice is dead weight; one that changes
it at random is worse. Whether the changed choice is **better** only an independent judge can say.

## Tests

`tests/test_lean_knowledge.py`: every example rests on entries that exist, uses only facts the steps have, is found by its own facts, and never picks what the rulebook
refuses; the mentality stays short; an unopened source says so.
