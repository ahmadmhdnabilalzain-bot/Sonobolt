# The DJ's brain

The engine is the ears and hands: it measures songs and carries out moves. The knowledge pool is what the DJ knows. The agent is
the DJ: before every decision it reads the pool, decides, and writes down why (DJAI-513, 524, 526). A second agent, the
reviewer, hears the result with the same knowledge and without the DJ's reasons first (DJAI-527).

State on 27 December 2026, read from the code of this branch and of `claude/dj-mind-20261227` and `claude/intro-decide-20261227`.
"Built" means implemented and tested in software. No mix has been accepted by ear.

## How a senior DJ goes through a list

This is our own reasoning where the entry says `judgement`; the owner's rows lead wherever they speak.

1. **Know every song first.** How it starts, when the voice comes, where it is biggest, how it moves people.
2. **Settle the direction.** Low to high, the strongest last. Everything else serves that.
3. **Place the difficult songs first.** The slowest, the fastest, the calmest, the odd rhythm. Easy songs fill the gaps.
4. **Think in neighbours.** Same feel, near tempo, a verse that can take over from that chorus. Look at the worst pair, not the average.
5. **Hold something back.** A peak needs lower ground before it, and a short breather makes the next lift felt.
6. **Then the joins, and plainly.** Songs were chosen for what they are. An effect needs a reason.
7. **Hear it as a dancer would.** Straight through, then all joins in a row.

How he turns this into a choice (mentality text, worked examples, who wins a tie): [`KNOWLEDGE-SENIOR-20261227.md`](KNOWLEDGE-SENIOR-20261227.md).

## The order of authority

1. **Hard limits**, held by code. Neither the DJ nor the reviewer can pass them: 10 BPM between songs that blend; two voices never
   together; two full basses never together; overlap at most 8 bars; effects end on beat 1; exactly 8 bars before verse 1 and verse 1
   whole; one exact tempo; the file checks on grid, gaps and clicks; -14 LUFS and -1 dBTP; no scratch before his turntable is shown to play what he writes (DJAI-555); no MC shouts;
   no section moved, repeated or cut out; no song over 2 minutes in a mix.
2. **The owner's rules** in the pool (basis `owner`), the latest first. Followed unless the entry's own `unless` applies.
3. **Measured, standard, practice, judgement**, in that order: advice to weigh against the song in hand (DJAI-512).
4. **No answer or a tie** keeps what the code would have done.

## The decisions

| # | Decision | The engine measures | He reads: stage, then topics | He may decide | He cannot override | He writes down | Today |
|---|---|---|---|---|---|---|---|
| 1 | **Read the songs** | tempo, grid, metre, key, tuning, sections, voice, energy, genre, language | `set`, `analysis`: songs, genres | which readings to doubt, which songs are difficult | a missing reading is not a fact | what is unsure for each song | Measuring is built. **Missing:** the agent never reads the results; singer, language, genre and the size of the verse are not in the profile |
| 2 | **Choose** | length to chorus 2, audio problems | `set`: sets | nothing for a customer's list: all play | the 2-minute limit; never for theme or difficulty | each song left out and why | Built in the app as fixed rules (`web/pipeline.py`) |
| 3 | **Order** | cost of each pair: tempo, chords, tuning, energy, shared word, likeness | `set`: sets, songs, transitions, harmony, genres | the order, among orders that respect the limits | direction of energy; no added wide gap; fixed first or last song | job of each song, reason for each pair, the worst pair | The solver is built (`setplan`, `setlogic`) and gives reasons, but has never read the pool. **Missing:** the DJ's part. Spec below |
| 4 | **Prepare and enter** (the intro) | verse 1, loops, drums, leftover voice, the named file checks | `intro`: intros, phrasing, groove, vocals, genres | the passage, a beat or not, cleaner stems, how much to thin | 8 bars, verse 1 whole, file checks | versions tried, what was heard, entries used | Deciding step built (`decide.py`); reading the pool is being built on its branch. Off by default, never run on a real song |
| 5 | **Leave** | chorus 2 and how sure it is, last word, phrase line | `mix`: transitions, vocals, phrasing | which phrase line, when the map is unsure | the end of a chorus; no word cut | the bar, and how sure | Built as a rule (`groove_deck.exit_bar`). **Missing:** a decision when the map is unsure (18 of 52 songs) |
| 6 | **Join** | tempo gap, clash, entry level, voices, stems | `mix`: transitions, groove, harmony | first mixes: only details of the regular transition. Later: which technique | regular transition first (521); all limits above | facts, options, entries, choice, why | Chooser built as rules. `dj_mind.py` reads the whole list and compares versions by ear: being built, paused. **Missing:** a "regular only" switch |
| 7 | **Effects** | tempo, lift, how the voice comes in, audibility | `effects`: effects | which riser or sweep, one or two bars | ends on 1; under the music; audible; no silence | which, and what it is for | Built as rules, sounds vary by preset. **Missing:** the DJ's choice |
| 8 | **Scratch** | clean word or hit, key | `scratch`: scratching | open since DJAI-555: like every other technique, no quota | not before an independent check of the finished file shows that his turntable plays what he writes | which figure, and why | Built, off |
| 9 | **Level and tone** | LUFS, true peak, bass and bands around each join | `mastering`, `mix`: levels | nothing about level. How far to dip a band | -14 LUFS, -1 dBTP, measured, never by ear | what stayed under the level and why | Built as rules |
| 10 | **Check** | file checks, critic, bar-to-bar level | all stages: listening | what bothers, which version is better, one more try | a failed hard check; the DJ may not approve his own work alone (527) | what was heard, bar by bar, and what was changed | Critic and `ear_audit` built; the exam shows the ear cannot judge one file alone, only compare two. **Missing:** the reviewer, spec below |

So today one decision of ten can reach the pool (4, on its branch), a second is written and paused (6), nobody reviews them (10), and the first three, where a
DJ's night is made, do not.

## Two roles: the DJ and the reviewer (DJAI-527)

| | The DJ | The reviewer |
|---|---|---|
| Does | reads the knowledge, decides, writes his reasons, compares his own versions by ear | hears the finished audio and names what is wrong: place, fault, how bad, entry ids |
| Gets | facts, options, `knowledge.brief` | the audio, the measured facts, `knowledge.review_brief`: what to listen for, the owner's accepted and rejected cases |
| Does not get | the reviewer's wording before he has decided | the DJ's reasons or choice, or which version is new, before his first verdict |
| May | answer each point with a fix or a reason | ask for a fix, at most two rounds |
| May not | approve his own work alone | block by a lone opinion (the owner's test songs: see below, DJAI-536) |

Both stand under the measured checks: neither can pass a file that fails a hard one, and neither can fail one on level (DJAI-499).

**How far the reviewer can be trusted today: hardly.** Measured on files the owner judged (`docs/research/AI-EAR.md`): one file
alone, 5 of 10 rejected and 4 of 10 accepted ones refused, a coin; two versions of one song, 2 right, 3 undecided, 0 wrong. So he
always compares, and an opinion is a request for another version, not a verdict.

**No new field in the pool.** Every entry already serves both: `do` is for making, `listen_for` and `cases` are for reviewing, and the topic
`listening` is how to review.

### What happens at the end

| Case | Result |
|---|---|
| A hard check still fails after the rebuilds | `hold`: not delivered. The app's jobs have this status already (`review`, `held`). By DJAI-510 nobody waits at the other end, so a hold is a defect to fix, not a routine |
| Checks pass, the reviewer names nothing at severity 3 or more | `ok` |
| Checks pass, a fault was named and a new version won in both orders | `ok`, the new version |
| Checks pass, a fault was named, no version did better, or the two do not agree after two rounds | `ok_with_note`: the version with the better checks goes out, the first one on a tie; both views are written down |
| The reviewer could not hear it | `ok_with_note`, "not reviewed" |

**The owner's test songs (DJAI-535, 536: he no longer listens).** The last two rows do not apply to them; customers'
songs keep the table as it is. The reviewer hears the chosen version and the runner-up of the same song, blind, in both
orders, and says of each whether he would play it at a paid event.

| Case | Result |
|---|---|
| The runner-up is not preferred in both orders, no fault is named on the chosen one in both, and not "no" to it in both | "chosen by the agent": `ok`, or `ok_with_note` for what one order saw |
| Disputed, and the runner-up has none of those marks | the DJ yields to the runner-up |
| Disputed otherwise | the DJ builds a third version; still disputed after two rounds: `hold`, both views written down |
| Only one version passes the checks, also after the DJ is asked for another place | `hold`, "nothing to compare" |
| Not heard, or the song's 12 requests are spent | `hold`, "unsettled: not reviewed" or "budget" |

## Build spec: the reviewer

For one Sonnet session. It adds a voice to what exists; it replaces nothing.

**Before you start.** Read `docs/research/AI-EAR.md`, `ear_audit.py`, `decide.py` and `dj_mind.py` with their tests. The joins half needs `dj_mind.py`
(`claude/dj-mind-20261227`) and the new `decide.py` (`claude/intro-decide-20261227`) merged; the intro half needs only the second. If one is missing,
build the intro half and report the rest as open. Own `reviewer.py`, its tests, the two exam judges, and one call in `groove_build.py` and `cli.py`
each. Work on synthetic audio; send nothing, spend nothing.

`ask(wav: bytes, prompt: str, read) -> tuple[dict, int]` as `dj_mind.hear_gemini`, raising `NotHeard`. `checks(audio) -> dict` is handed in by the caller and
returns `{"failed": [names], "worst": float}`: for an intro `file_check.check` plus `grid_view.verdict`, for a join the blocking findings of `ears`.
A first verdict is `{"bars": ["1: ...", ...], "faults": [{"bar", "what", "severity", "symptom", "entries"}], "better": 0, 1 or 2}`; without a word
on what plays it does not count as heard (`decide.read_answer` does the same).

**What exists and is used:** `ears.critique` (measured findings, score, `blocking`), `ears/transition_judge.py` (each join rated from numbers),
`file_check` and `grid_view`, `ear_audit.sending_allowed`, `ask_gemini` and `wav_bytes`, `ear_audit.verify` (one intro file, each claim checked
by code), `revise_loop` (renders again from the critic's findings and keeps the better round), `listener/repair.py` (renders a weak join
with other shapes, off), `dj_mind.join_clip`, `pair_wav` and the two-order comparison, `tools/qa/verdict_exam.py`.

New file `src/djai/lean/reviewer.py`, tests `tests/test_lean_reviewer.py`:

* `Case(audio, rate, facts, bars, styles, stage, against)`: a clip of at most 40 s. `against` is what it is compared with, in this order: the
  previous version of the same file or join; an accepted reference of the same kind, given by the caller from a private folder; else `None`.
* `Fault(bar, what, severity, symptom, entries)`, severity 1 to 5, symptom from `knowledge.SYMPTOMS`, entries the ids he names.
* `first_verdict(case, ask) -> Verdict`: one request. The clip (the pair joined with a silence when `against` exists), the facts, one line per
  symptom, and `review_brief` of `look_up(stage, measured symptoms, 8, styles=...)`. Never the DJ's reasons or choice: `Case` has no field for
  them, so they cannot leak. He describes each bar first, then the faults, then which of the two he would play. Ids not in the pool go
  to `invented`; a fault without a usable bar is dropped.
* `confirm(case, fault, ask) -> bool`: only with `against`: the pair again in the other order. A preference counts when both orders agree.
  Claims code can measure go through the checks first (`ears` findings at that join; for an intro `ear_audit.check`); a claim the numbers
  contradict is `disputed` and asks for nothing.
* `answer(faults, rebuild) -> list[dict]`: the DJ's side. `rebuild(fault)` returns a new version or a reason why not. For an intro it is
  `groove_build.Rebuilder` through `decide.ACTIONS`; for a join the next candidate of `dj_mind.candidates`. First mixes: only the details of the regular transition.
* `review(case, rebuild, ask, checks) -> dict`: at most `ROUNDS = 2`. `{"end": "ok" | "ok_with_note" | "hold", "version", "rounds": [{"faults", "answers",
  "preferred"}], "disputed", "invented", "requests", "why"}`. The DJ's reasons are added to the record after the first verdict.

**Model.** The DJ uses `ear_audit.MODEL`, `gemini-4-neon`. The code notes two that were compared by name: neon caught a doubled kick in 3 of 5
clips, `gemini-4-helium` in 0 of 4, at about a third of the price. The reviewer should be another model, so that both do not share one
blind spot, but helium has not earned it. Make the model a setting (`DJAI_REVIEWER_MODEL`, default neon), and let the exam choose.
`docs/research/AI-EAR.md` warns that nine different models gave about two independent votes: another model is not a second pair of ears by itself.

**Requests.** At most 6 for an intro or a join, 30 for a mix together with `dj_mind`; review the joins with the lowest `transition_judge` rating first.

**Fallbacks.** Not allowed to send, no answer, bad JSON, budget spent: `ok_with_note`, "not reviewed", and the measured checks decide alone. A failed rebuild
keeps the version there was. The reviewer never raises into the build.

**Where it plugs in.** After `decide.decide` in `groove_build.build_song(..., review=False)` and after `dj_mind.think` in the mix command (`--review`). Both off by
default, off in production until the legal texts allow sending audio (`sending_allowed`).

**Tests** (no network): no word of the DJ's reasons in the first prompt; `do` texts are not in it either; a failed hard check ends in `hold` whatever he
says; a lone opinion never ends in `hold`; a preference in one order only changes nothing; a claim the numbers contradict asks for no rebuild; two
rounds at most and the request limit; each row of the table above; invented ids recorded; every fallback.

**The exam, before it counts.** Add judges `dj` and `dj+reviewer` to `tools/qa/verdict_exam.py` beside `checks` and `ear`:

1. Freeze both prompts first. Leave out songs whose case text is in the pool, or remove their `cases` from the brief: otherwise he reads the answer.
2. Score on the owner's verdicts: rejected files caught, accepted files passed, balanced accuracy, next to "pass everything" and "checks alone".
   For pairs (rejected version against accepted version of one song): right in both orders, undecided, wrong.
3. Trust `dj+reviewer` more than `dj` only if, on the same files, those that change verdict change to the right side at least 6 to 0 or 8 to 1.
   With about 10 rejected files a real claim is out of reach; around 18 to 37 are needed. Until then every end says "not proven".
4. There are no verdicts on joins at all yet. The first mixes he hears are the first ones.
Running it sends his files out and costs money (about US$0.10 to 0.70 a question): the coordinator decides when.

## Build spec: the DJ orders the set

For one Sonnet session. New file `src/djai/lean/set_mind.py`, tests `tests/test_lean_set_mind.py`, small additions to `setplan.py` and
`cli.py`. Do not change the solver's costs. The files' own tests must stay green.

**Before you start.** Read `KNOWLEDGE-POOL.md`, `setplan.plan_order`, `reason/setlogic.py`, and `dj_mind.py` with its tests, whose way of asking,
recording and falling back this copies. `dj_mind.py` lives on `claude/dj-mind-20261227`: start from a branch that has it merged, or, if it is
not merged, write the few helpers needed here and say so. Synthetic profiles are in `tests/test_lean_setplan.py` and
`tests/test_lean_reason_set.py`. No private song is needed. Own only the files named above; commit to your own `claude/` branch.

`ask` is always `ask(prompt: str, read: Callable[[dict], dict]) -> tuple[dict, int]`, the parsed answer and the number of requests sent, and raises
`NotAnswered(reason, requests)`. `ask_model` is the real one; tests hand in a function. `profiles`, `facts` and candidates are keyed by song id.
A candidate is `{"name", "order": [ids], "score": score_order(...)}`.

### 1. Facts the DJ needs (`set_mind.facts`)

`facts(profile: dict, track_dir: Path, play_s: float | None = None) -> dict`, one flat dictionary per song, only from saved analysis:

* from the profile: `id`, `bpm_in`, `bpm_out`, `beats_per_bar`, `camelot`, `key_conf`, `tuning_cents`, `energy`, `energy_conf`
* `singer`: a short hash of the lower-cased artist tag (`setplan._artist`), so equal singers can be seen and no name is sent
* `language`: `analysis.json` `lyrics.language`; `style`: the family of `genre.detect_track(track_dir, use_tags=False)`, mapped to the
  pool's names as `dj_mind.styles_of` does (move `STYLE_OF_FAMILY` to `knowledge` only if both need it; otherwise import it)
* `verse_db`: level of the first 8 bars of verse 1 against the last 8 of chorus 2, from `structure_features.json` `beat_db`, summed over
  the stems as power, drums and bass included
* `play_s`: seconds played, handed in by the caller (`cli.played_minutes` times 60; importing `cli` here would be a circle); `exit_sure`: the section map's level for the chorus it leaves on

A value that cannot be read is `None`, never a guess, and never stops the set.

### 2. Symptoms of an order (`set_mind.symptoms`)

`symptoms(ordered: list[dict], plan: dict) -> dict[str, str]`, symptom name to the fact that shows it. Constants at the top of the file,
each with a comment that it is a first guess:

| Symptom | Shown by |
|---|---|
| `tempo_gap` | any pair with `big_gap` in `plan["reasons"]["pairs"][i]["terms"]` |
| `energy_drop` | a pair whose `rule_excess` is over 0, or `verse_db` of the next song under -6 dB after a song in the top third of energy |
| `set_flat` | `metrics["spearman_energy_position"]` under 0.5 for `build` (sign turned for `descend`), 5 songs or more |
| `set_fatigue` | 3 songs in a row in the top third, with songs still to come after them |
| `set_sameness` | equal `singer` side by side |
| `wrong_neighbour` | trusted chord clash at or over `setlogic.HIGH_CLASH`, `tuning` term present, or different `beats_per_bar` |
| `weak_opening` | first song beatless, or in the top third for `build` |
| `weak_ending` | last song not among the top two in energy for `build` |

### 3. Candidate orders (`set_mind.candidates`)

`candidates(profiles, plan, shape, start, end) -> list[dict]`, at most 4, the solver's order first:

1. `setplan.plan_order(...)` as today.
2. The best order without the worst pair. Add `forbid: tuple[str, str] | None = None` to `plan_order` and hand it to `_Problem` through
   `cfg["forbid"]`, which already exists.
3. For `set_sameness`: the solver's order with the second song of the pair moved to its cheapest other place.
4. One order proposed by the model (step 4), when it passes `allowed`.

`setplan.score_order(profiles, ids, shape, **limits) -> dict` is new and public: `metrics`, `reasons`, `cost`, `big_gaps`, `violations` for
a given order **in the shape asked for** (`as_given` scores as `build`, so do not use it for `descend`). Build it from `_Problem`,
`set_metrics` and `setlogic.explain`; `plan_order` should use it for its own report, so the two cannot differ.

### 4. The DJ reads and chooses (`set_mind.think`)

`think(profiles, facts, plan, *, shape, start=None, end=None, ask=ask_model, styles=()) -> tuple[list[str], dict]`, the order and the account.

1. First question, text only: the songs as a table of facts (ids, no titles, no singer names), the solver's order with its reasons, the
   symptoms, and `knowledge.catalogue("set")`. Answer: `{"ids": [entry ids, at most 12], "order": [song ids] or null}`.
2. `knowledge.entries` opens the named ones; add `look_up("set", symptoms, 6, styles=styles)`. Record named, opened, invented.
3. Drop candidates that are not `allowed` (below) and equal ones. If one is left, stop: `why = "nothing to choose"`.
4. Second question: the opened entries (`knowledge.brief`) and the candidates labelled A to D in an order drawn from a fixed seed,
   each with its pairs, metrics and gaps. Answer: `{"best": "A", "jobs": {song id: opening|build|breather|peak|last}, "why": {"id>id": one
   sentence}, "gives_up": sentence, "entries": [ids]}`.
5. Ask the second question again with the labels in reverse order. Another candidate than the solver's wins only if both answers name it.

`allowed(candidate, base) -> str | None` returns why an order is refused. All in code, never left to the model: same set of ids, each once; `start` and
`end` kept; no more big gaps than the base; energy trend in the chosen direction (Spearman not below 0, nor more than 0.2 under the
base); no new pair past `max_energy_drop`; no more metre borders than the base.

Requests go through the same door as the other agents (`ear_audit.sending_allowed` and `ask_gemini`), with the 1-second silent clip that
`dj_mind.consult` uses if text alone is not accepted. At most 3 requests a set.

### 5. Fallbacks

Any error, no permission to send, bad JSON, unknown song id, disagreement between the two answers: the solver's order plays and the account
says so. One or two songs, or `as_given`: no question is asked. The mix never fails because of this step.

### 6. Where it plugs in

* `cli.run_set`: flag `--dj-order` (off by default), after `plan_order` and before `--minutes`. Write the account to
  `set_plan.json` under `dj_order`: facts, symptoms, candidates with costs, entries, both answers, choice, `why`.
* Fix in the same change: `--minutes` takes songs from the start of a rising order and so leaves out the strongest. Use the app's even
  pick (`web/planning.plan_set`) by moving `_even_pick` and the shortening into `setplan`, imported by both.
* The app (`web/planning.py`) stays as it is until the owner has heard mixes ordered this way.

### 7. Tests (no network, the model is a function handed in)

* Facts: a missing file gives `None`; no title or artist appears in any prompt (search the prompt for them).
* Each symptom fires on one made-up order and stays silent on a good one.
* `score_order` of the solver's order gives the same metrics and reasons as `plan_order`, for `build` and `descend`.
* `allowed` refuses: a song missing, one twice, a moved fixed last song, one more big gap, a falling trend.
* The whole `set` list is in the first prompt; an entry the model names is opened and its `Do:` text is in the second.
* The challenger wins only when both orders of labels name it; one vote each keeps the solver's order.
* Error, refusal to send, nonsense JSON, invented ids: solver's order, reason recorded, at most 3 requests.
* `--minutes` on a rising set keeps the highest song last.

### 8. Done when

Ruff clean; the new tests, `test_lean_setplan.py`, `test_lean_reason_set.py`, `test_lean_knowledge.py` and the fast tier pass; the account of one
synthetic 8-song run is shown in the report. Say plainly that no order was heard. A first measure of use: on the owner's new songs, compare
the solver's order and the DJ's by which one he prefers, without telling him which is which.

## Smaller builds, one task each

| For decision | Build | Fallback |
|---|---|---|
| 6 | `dj_mind.think(..., regular_only=True)`: only `md.REGULAR` is a candidate wherever `long_blend` is not refused; the pool is still read and recorded; default on until he approves another. Test: no other name is ever chosen, and a refused blend still takes the rulebook's cut | the chooser's pick |
| 5 | When the chorus map is unsure, offer the two nearest phrase lines whose voice has finished; the DJ picks by entries `songs.section-names-are-guesses` and `transitions.leave-in-chorus-two` | today's bar |
| 7 | The DJ picks among `groove_finish.RISER_PRESETS` (today a seed does), not the one used at the join before | the preset of today |
