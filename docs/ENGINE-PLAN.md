# Sonobolt engine plan: reasoning first

5 November 2026. Owner's instruction (DJAI-153): "focus on the engine upgrades by functions and
knowledge and reasoning and logic more than just rendering. i am not a fan of trial and error
learning. the plan need to be clear."

## 1. The problem

A senior DJ understands two songs, decides what the moment needs, knows why, and then plays it once.
Our engine measures songs well, then mostly follows recipes. Its critic finds faults afterwards. The
last build added a chooser that rendered several options and kept the one the critic liked. That is
trial and error, so it stops here.

The evidence points the same way. Listeners blame the pairing and the cue choice ahead of the fade
(`PRODUCER-KNOWLEDGE.md` section 11), and our worst join, 33 -> 38, is a song-order problem that no
effect can repair.

## 2. How we work from now on

1. **Every change is a stated rule:** "when X, do Y, because Z", with its source: the owner, the study
   or the literature. If nobody can say what it does musically, it doesn't go in.
2. **Decide before audio.** The engine decides from numbers, writes down why, and renders once.
3. **Tests are scenarios, not renders.** Facts go in, a decision and its reason come out. No audio is
   needed, so they are fast, and a wrong decision can be traced to one rule.
4. **A surprise is a bug to find.** If a render disagrees with the prediction, either the understanding
   or the rule is wrong. Find which and fix it. Never retry until the number improves.
5. **The critic checks; it does not steer.** It verifies the one render. Nothing is tuned to raise its
   score.
6. **The owner's ear outranks everything.** Each listening note becomes a rule or a correction, with
   his words kept beside it.

## 3. The six layers

| Layer | The question it answers | What exists | What is missing |
|---|---|---|---|
| 1. Song understanding | What is this song, and how sure are we? | Sections, phrases, chords, key, hook, words, stems, genre, spread across modules | One song object, with a confidence on every fact |
| 2. Set reasoning | Why this order, and where is the set going? | `setplan.py`: tempo, key distance, energy shape | Actual chords, words, opening/build/peak/close roles, a reason per pairing |
| 3. Join reasoning | What does this moment need, and why this move? | `JoinFacts` and refusals in `chooser.py` (PR #177) | A rulebook as readable data, a written reason per join |
| 4. Prediction | Before rendering, what will sound at once, bar by bar? | Nothing as one step; the critic measures after | A dry run on numbers: double bass, two voices, clash, level step, gaps |
| 5. Playing it | Do the planned move, once | `mix/` package | Stop render loops; remove the fixed-recipe paths that remain |
| 6. Explaining and checking | Did it do what it intended? | Critic, per-join ratings, run manifest | Compare prediction with measurement, and report each difference as a bug |

## 4. What the rulebook looks like

Each rule is a small entry: condition, action, reason, source and how sure we are. Examples, already
sourced:

| When | Do | Because | Source |
|---|---|---|---|
| Tempo gap over 8 % | Drums out, let the beat go, 4-5 bars, land B on its line; no tempo ride, no generated kit | 13 of 14 measured seams pull the drums; he called our ride "horrible" | Study 5, owner |
| Tempo gap 3 % or less | Hold tempo flat at the seam | 106 of 141 steady seams | Study 4 |
| Leaving a song | Low end gone 2+ bars before the exit, voice and melody stay up | Bass -18 to -33 dB at exit | Study 4 |
| Bringing a song in | Bass at or after the handover | Incoming bass 12+ dB down in 38-72 % | Study 4 |
| Outgoing word still sounding | No cut; its word finishes first | Chopped words read as mistakes | Curator data, DJAI-004 |
| Any effect | Ends on the one | Owner's rule | DJAI-058 |
| Chords rub on the planned overlap | Choose another pairing first, then shorten the overlap, then a shift up to 1 semitone | Pairing outranks the fade; key alone never blocks | Knowledge 11, study 4 |
| Same word ends A and starts B | Prefer this pairing, hand over within 0.25 s | How 3Style links songs | Study 6 |
| Every song | Ends its turn on the chorus | Owner's rule | Listening notes |

A scenario test looks like: "tempo gap 18 %, A's line ends cleanly, B opens singing: choose big gap,
and the reason names the tempo gap." These run in seconds on every PR.

## 5. Build order

Owner's instruction (DJAI-154): all of it finishes today, 5 November. Steps run in parallel where they can; they are listed in the order they depend on each other. Anything that can't honestly finish today is reported as unfinished, not moved to a later date.

| Step | Build | Done when |
|---|---|---|
| 0 | Chooser decides without rendering; review blockers fixed; PR #177 merged | Independent re-review clear, CI green on the exact commit |
| 1 | Song object: one place for every fact, each with a confidence | Every decision reads from it; low confidence changes the decision, tested |
| 2 | Rulebook v1 and 40+ scenario tests, from the owner's notes, the study and the knowledge file | Every technique is reachable, and each choice names its rule |
| 3 | Set reasoning: pairing by chords, energy and role, with a reason per pairing | One 10-song render with a written reason for every pairing and join, for the owner's ear |
| 4 | Prediction dry run, compared with what the render measures | Each difference is reported as a bug; plans that would double the bass or stack voices are rejected before audio |
| 5 | Harmony: use chords and key by how far they can be trusted (root 71 %, key 72 % today) | Unreliable readings can't force a decision; small key shift governed by a rule |
| 6 | Words: line index, last and first words, rhymes, in pairing as a preference | Exact-word links found on known cases; Arabic checked separately |
| 7 | Hook-led drop swap, once hook location can be trusted (15 of 20 today) | Refuses without a reliable hook |
| 8 | Scratches from the song itself, built from a real study of how they are played (DJAI-155): sample choice, platter and fader movement, rhythm, when one belongs | Each technique renders to its known movement, and a rule says when and why |
| 9 | Owner listens; his notes become rules | Launch decision is his |

**After launch:** loop and exit,
acapella over instrumental. They depend on cleaner stems or the owner's approval, and none is needed
to reason well. MC shouts are dropped entirely (DJAI-155).

**Stopped:** rendering several candidates per join, tuning by repeated renders. Generated bridges are
dropped from the product (DJAI-304); big tempo gaps use a transition effect instead.

## 6. Limits

- Scenario tests prove the logic. They do not prove it sounds good.
- Study thresholds come from 5 sets, 181 seams, and nobody listened. Rules carry that uncertainty.
  There is no house or techno in the sample.
- Good reasoning on a wrong reading is still wrong. Chords, key, hook and genre are imperfect, which is
  why step 1 carries confidence through every decision.
- Taste can't be fully written down. The honest target for launch is an engine that decides for
  reasons you can read and argue with, and that doesn't make the mistakes already identified. Matching
  a senior producer's judgement is a longer road, and only his ear can say how close we are.
