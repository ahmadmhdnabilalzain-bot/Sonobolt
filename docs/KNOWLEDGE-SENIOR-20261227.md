# From a pool of rules to a DJ who decides, 27 December 2026

Asked for by the owner: the knowledge of a senior international DJ (DJAI-537), for a set that is the customer's own playlist (DJAI-539), at the level of the
winners of international championships (DJAI-540, 544). This page says what was added, on what evidence, and how the deciding steps should use it.
**Nothing here shows that he plays better, or that he is at that level.** That is for the exam and for finished mixes judged blind. The exam's content was neither seen
nor asked for here.

## What the pool holds now

**Every topic is closed (DJAI-549).** An independent second reader read all entries and examples against their pages, documents and the ledger, in several rounds. In their closing check of commit 9a9451c nothing is
wrong, unsupported or against the ledger. They also listed small points that change no decision: `docs/proof/KNOWLEDGE-CLOSING-20261227.md` on branch `claude/knowledge-check-20261227`. "Closed" means that the entries say
what their sources say. It does not mean that a mix made with them sounds better.

| | Before (27 Dec, noon) | Now |
|---|---|---|
| Entries | 302 | 354 |
| House rules (the owner's word) | 59 | 60 |
| Craft: practice / measured / standard | 145 / 35 / 7 | 157 / 24 / 5 |
| Craft: a shop, a maker or an unnamed page (`vendor`) | not told apart | 41 |
| Craft: our own judgement | 56 | 67 |
| Worked examples | 0 | 40 (order 14, join 10, intro 8, showcase 8) |
| Mentality text | none | 13 lines, `knowledge/mentality.md` |

**The source and we are apart.** The field `own` says which part of an entry no source says and we added (264 entries). `practice` is a named DJ, teacher or engineer; `vendor` a weaker page;
`measured` stays only where the advice itself was measured.

**Craft and house rule are apart.** `Entry.kind` is `house` when the entry rests on the owner's word, else `craft`. What his rules allow of a piece of craft stands in its
own field, `limit`; the craft itself is worded without them. `limit` beginning with `Closed (DJAI-...)` means: known, not to be used (9 entries). `setting = "live"`
means: needs a crowd or a stage (12 entries). A look-up for a customer's mix leaves closed and live entries out, except when scratching itself is the question; the catalogue lists and marks them;
`kind="craft"` gives the whole craft and no house rule.

**Removed** since noon: `sets.room-between-big-moments` (now `sets.waves-in-a-long-set`), `genres.amapiano-light-hand`, `levels.car-is-second-opinion`, five entries of advice for a person in
a room (`listening.next-room`, `short-sessions`, `again-next-day-away`, `same-passage-over-and-over`, `quiet-level`), and `scratching.chop-juggle` and `delay-juggle`, which the
fuller `showcase.juggle-*` entries replace. After the check also twelve opinions that changed no decision or that nobody can source; the audit lists them.

## What winners are judged on

| Contest | What is judged | How known |
|---|---|---|
| DMC, rules for 2026 | technical skill and execution; creativity and originality; musical selection and programming; stage presence and performance. **No points or weights are published.** Classic 6 minutes, Open 12, Supremacy duels of 90 seconds, Scratch over given beats | [official rules](https://www.dmcdjchamps.com/rules) and the pages of the four categories, read in full. |
| IDA, rules page for 2025 and 2026 | Show: 6 minutes, musicality and originality first, turntablism at the core. Party rocking: originality, turntablist skill, varied music, above all the mood; judges note their ten best videos from 1 to 10 | [official rules](https://idaworldofficial.com/rules/), read in full |
| Red Bull 3Style | originality, skills, choice of songs, crowd; 15 minutes | A page on the 2018 final, read in full, names the four areas. The weights stood only on a page that refuses automated reading, so the pool no longer carries them |

## The techniques

| Technique | Wins when | Fails when | Suits a playlist | Use here | Entries |
|---|---|---|---|---|---|
| Story across a set | highs, lows, a rest before the finale | full force throughout | yes, first | open | `showcase.sections-with-energy`, `sets.story-in-three-parts` |
| Jump of tempo or genre | lands on a known line, with a reason | no reason to hear | yes | open where no blend is possible | `transitions.big-gap-breath` |
| Drop into the next hook | as big as the one it replaces | weaker payoff | yes | after the regular transition | `transitions.drop-swap`, `drop-on-the-four` |
| Wordplay | one shared word, one sentence | buried or chopped word | yes, rare | may guide the order; the join stays regular | `transitions.wordplay` |
| Voice over another beat | one voice, one groove | two tunes, wrong bar | yes, rare | closed, not built | `transitions.acapella-bridge`, `showcase.live-remix` |
| New drums from stems | old song, exact grid | leaking stems | sometimes | closed | `showcase.live-remix` |
| Quick mixing | the known part, 30 to 90 s | the listener wants the song | no | closed: songs keep their order to chorus 2 | `showcase.quick-mix` |
| Tone play | in key, simple, soon named | bent or unknown notes | rare | closed, not built | `showcase.tone-play-how` |
| Juggling | theme first, then variation | no theme, limping offset | rarely, it is watched | open (DJAI-555), not built | `showcase.juggle-loop`, `-strobe`, `-breakdown`, `-as-music` |
| Scratching | short phrases with rests | long, loud, over the voice | yes, at 80 to 115 BPM | open (DJAI-555) once his turntable is shown to play what he writes; no quota | `scratching.*` |

## Ten things that separate a winner's mix from a clean one

All finalists are in time and in tune. In this order, from what winners and judges say; the entry is `showcase.clean-against-winning`:

| | A clean mix | A winner's mix | For a customer's playlist |
|---|---|---|---|
| 1 | songs in a row | has one idea | what this list is about, seen in its order |
| 2 | expected neighbours | a pair nobody saw coming | one surprise behind a sure song |
| 3 | changes when the bars run out | every change has a reason one can hear | shared word, rhythm, mood or answer |
| 4 | steady force | rests before it peaks | one roomier song before the last climb |
| 5 | best songs anywhere | holds the best back | strongest last (DJAI-059) |
| 6 | good pieces | pieces that belong together | runs by feel, not by label |
| 7 | one move repeated | each move once, in its best form | the join stays regular; riser, order and place vary |
| 8 | fills the time | no second that nobody would miss | long intros and second-best sections go; no song is left out |
| 9 | impresses DJs | a non-DJ can retell it | the test for every special moment |
| 10 | sounds like last year's winner | is one's own | made for this list and no other |

## Evidence, and its weakness

| Kind of source | Read by this session |
|---|---|
| Studies and published standards | 5 papers |
| Competition rules, champions and judges, scratch schools | 8 rule pages, 16 interviews and lessons |
| Arabic, Turkish, Latin and African scenes | 6 pages (English, Spanish, Turkish) |
| DJ teachers and makers of DJ software | about 25 pages |
| Music production | read by the checking helpers: the Sound on Sound pages behind the entries on levels, groove and effects |

**One source carries a lot.** Digital DJ Tips stands behind 65 of 294 craft entries (22 %) and alone behind 41; Sound on Sound behind 44 (15 %) and alone behind 39. 220 craft entries
have one source only. `Entry.witnesses` counts independent sources and the brief says "one source", so that the agent can weigh it.

**Pages not opened.** Most pages that earlier could not be opened have now been read, and their entries were corrected to what the page says. Nine entries still rest partly on a search engine's extract, marked
as such; the second reader did not list them as unreadable. Six rest on a page nobody could open: they are marked `(not readable)`, stand as our own judgement and count no witness.

| What it carries | |
|---|---|
| Studies with counts | overlaps heap up at every 32 beats; different DJs cue one track within a bar of each other in 40 % of cases, within 8 bars in 74 %, within 16 in 86 %; places chosen by the voice raise an automatic DJ from 4.8 to 5.6 of 10 (human 6.7; 103 listeners, 12 pairs); an order with opening, build and close raises coherence by about 1.9 points (99 listeners); neighbours are close in sound, tempo and loudness, **not in key** (dance music only) |
| Champions and judges | Four Color Zack, DJ Angelo and JFB, Mr Switch, Mix Master Mike, Hedspin, Damianito, Knockers: read in full. The shape of a short set, idea above skill, variety, what they cut |
| Still our own reasoning | all songs alike, the odd one out, near twins, songs of one singer apart, dabke as a line dance, bare drums in an intro, six-eight against four, a first song with a pulse, plain intros under a chorus |

**Corrected** after reading the full pages: the nostalgia study (its old hits were also better known, so only the regression speaks for nostalgia); the order of a Turkish evening; what a champion said about mistakes; the IDA scratch rules. An earlier version of this page also said that professionals disagree on places "all the time". The full paper says otherwise: they share the region and rarely the exact bar.
So an exact bar is not the measure of a good choice, but a choice more than 16 bars from any other DJ's is unusual.

**Unknown, and left open** (not filled with our opinion): how a working DJ orders a Gulf or Iraqi set; handing hi-hats over between two records; loops of three beats; mood from key beyond major
and minor; the metre of adani; the strokes of the Gulf patterns, on which sources differ.

**Decided between two house rules, one step open.** The rulebook refuses a long blend when nothing is sung at the end of the leaving song. That refusal is our reading of DJAI-144, where one
generated bridge was judged. Decided by the coordinating session: the hand-over
stays in the second chorus, and if nothing is sung in its last bars the regular transition plays all the same, in the same place, with one melody at a time; the plan says so. **Open for the mixing step:** the rule in `reason/rules.py` still refuses it.

**Known, not in use.** The first mixes use the regular transition (DJAI-521). The brief says that once, in front of the entries, instead of in each of them.

**Kept out:** three sites are reserved for the exam. Nothing in the pool cites them any more, and a test keeps it so. Older documents of this repository still do, and extracts of
some of their pages were seen before the fence; the addresses went to the exam's author.

## Why the knowledge changed his plan and not his choice

Read in the code and in the replay of `handover/DECIDE-FIRST-SONG-20261227.md`:

1. **Entries say what is true, not which option wins.** The model had to make that step alone, among options the entries never name.
2. **A tie goes to the code.** At a join and in an intro two blind listens decide, and the listener is often undecided. Then knowledge has no vote.
3. **Sometimes no offered action could do what the knowledge asked.** Then only the plan can change.
4. **He opens entries by symptom.** A good situation without a fault opens little.

## What the pool offers now

* `knowledge.mentality()`: how he thinks. Put first in every prompt that decides. 13 lines, so it can be there every time.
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
refuses; the mentality stays short; an unopened source says so; craft is worded without house rules; closed and live craft stays out of a customer's look-up; the reserved sites are not cited.
