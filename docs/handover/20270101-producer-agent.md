# The producer's loop, brief and command (DJAI-683)

Files: `src/djai/lean/producer/{agent,brief,working_order,__main__}.py`, `tests/test_lean_producer_agent.py`.
**Implemented** and unit-tested with a scripted stand-in for the model; **measured** in dry runs on store song 66. No real model
call was made, no call to the ears, nothing was spent, nothing has been accepted by ear.

## The working order (DJAI-699 to 702)
- The first answer is a **plan** of the whole song, and no sound is played before one holds: what it is known by, its own tune,
  a two-bar voice loop, the form, two different builds, the bass, every distinct lyric line (at least 70 % kept) and the
  candidates for the drop's tune, the song's own recorded hook (`"own"`) first where it has one (`working_order.check_plan`).
- The brief carries the **fifty steps** as number, name and state (2,100 characters); `step` gives one with its tool and check.
  Every score says `did`, `out` or `ask` for each; `out/steps.md` is the account.
- The run, not the model, puts the questions of **steps 1, 4 and 50** to the person (`out/questions.md`, `result.json` `ask`)
  and goes on: it publishes nothing. `--rights` and `--source` answer the first two beforehand: on the platform the customer's
  upload declares the rights and the upload record is the source, so neither needs the owner. Step 50 is addressed to whoever
  receives the remix, is not waited for, and is left out where nothing is delivered.
- A score that breaks a rule of its style (`style_rules.faults`, forms included) is said back in the rule's words and **never
  rendered**. These have an allowance of their own (4); when it is used up the run ends with nothing handed over. Lyric lines
  heard are counted again in the score itself (`lyrics_kept`).
- **No listener judges a remix** (the lead's order of 1 January: the listening model failed its exam as a judge). The ears are
  asked only about the song, before the plan: `hearing.meet` and `taste.know` (`out/know.json`). No score is heard, no
  rehearsed way is ranked, `taste.gate` is not called. Candidates are chosen by the producer's reasons and the measured checks;
  `result.json` says `taste: not judged` and the delivery gets `TASTE.txt` saying so. Single elements asked in both orders with
  a known bad example are allowed by that order; nothing here does that yet.
- A stretch (a rehearsed way, `play --bars`) is asked only `checks.REHEARSAL_ROWS` where checks has it; a full play asks every row.
- **The engineer mends** (`engineer.mend`, where it is on the train). A draft is mended lightly (`rounds=2`, at most three
  renders), and only when it passes what needs no render (the form, the style's rules, the share of lyric lines). The **kept**
  score gets his full loop once, into `out/final/`; it is taken only when it has no more faults than before and none of a
  new kind, and then `remix.flac` and `best_score.json` are its.
* **Neither version clean** (the light-mended score and the full mend both fault): once a run he is sent back with both
  faults and what each mend did, with one score more than `--turns`. **Nothing with a fault is delivered**: where no version
  is clean in the end there is no `delivery/`, the result says which faults, and the work so far stays in `remix.flac`.
* **Taking away, before giving up** (the lead, 2 January; no thinking): `engineer.take_away(score, material, fault lines)
  -> {"score", "out": [{"track", "from", "to", "why"}]}` mutes the part behind each fault in its bars (never the singer, beat
  or bass; no section emptied; a drop keeps its lead or hook: the engineer's to keep). The loop renders and checks it and keeps
  it only with no fault left; the result's `left_out` and `delivery/LEFT_OUT.txt` name what went. Production's
  `producer/take_away.py` (27746380) is the mute; the loop was tried with a stand-in. When it fails too: `customer` holds one plain sentence,
  `delivery.why` every fault with its bar and what was tried. Checks are always read on the mended file. His version is dropped when it breaks
  the form or a rule or cannot be measured.
- Words that were not read are said so (`material.words_between`), and `sung`, `gaps` and `answer` then refuse.
- After a run the **delivery** is made by `delivery.make` (DJAI-700); it refuses with its reasons in `delivery_refused.json`.

## What it does
- `make(task, folder, out, ask, hear=None, *, style, turns, cap_usd, model, told) -> {done, turns, best, stopped, usd, ask,
  delivery}`.
- `python -m djai.lean.producer plan|play|make`. `play FOLDER SCORE.json --out OUT [--bars A B]` renders and measures a score
  somebody wrote; no model, no money.
- A score he writes may hold a `{"comp": "..x...x.", "from", "to"}` play: the score's chords struck in that rhythm. The loop
  writes it out as notes before the studio sees it (`agent.written_out`); `score.py` does not know the form.
- The design for working with the DJ: `docs/research/producer/TEAM.md` (not built).
- One answer is one turn with its own folder `out/turns/NN/`: `question.txt`, `answer.txt` (written before anything is done with
  it), `score.json`, `mix.flac`, `mix.report.json`, `turn.json`. `out/` also holds `run.json`, `spent.jsonl`, `brief.txt`,
  `best_score.json`, `remix.flac`, `result.json`, `steps.md`, `questions.md`, `delivery/`.
- Run again with the same `out` it goes on: finished turns are neither asked nor played again; a paid, unplayed answer is played.
  Another task, song, style or model in the same `out` is refused.
- A score `score.check` refuses (or cannot walk), one the renderer cannot play, and an answer with no usable JSON are said back
  in words and cost no score (so is a plan that does not hold). Four such answers end the run.
- Allowances: 2 plans, 4 scores (`--turns`), 3 rehearsals, 4 turns of only looking, 4 unusable answers. So at most 17 calls.
- Best score: fewest faults, then signed, then fewest unsure or not measured, then latest. A worse later turn never replaces it;
  he is shown the best one again, and what the worse one changed.
- Done: he says `content` and nothing measured is a `fault`. A faulty score handed in again unchanged with `content`
  ends the run as "he stands by it" (not done). An unchanged score is not rendered twice.

## The protocol (one place: `agent.ANSWER`, `agent.read`, `agent.varied`, `agent.TOOLS`)
One JSON object: `{"plan"}`, or `{"score", "decisions", "needs", "content", "steps"}`, or `{"rehearse": {"from", "to", "ways",
"base"}}` (1 to 4 ways, a way being a whole score or only what differs; at most 32 bars), and/or `{"tools": [{"tool", "args"}]}`.
Tools of the studio: `tune`, `chords`, `song`, `words`, `sound`, `drum`, `how`, `step`, `engineer` (the mix and master
engineer's stages and trouble words), `bass_line` (the song's bass as notes), `rhythm` (chosen for the song, or one written
out), `knowledge` (the whole pool, by words, by step or by name), `loops` (the singer's lines for a drop), `style` (one style
whole), `kick_choice`, `vocal_plan`, `form` (whole-song forms), `fit_instrument` (a recorded instrument for the song's tune),
`improve` (the mix engineer on the last score; listed only with `engineer.py`); and everything in `pattern_tools.TOOLS`
(build-ups and `section_turns` among them). A tool of a neighbour is listed only where its module is in the checkout. A score may
hold `"comp"` plays, `"rhythm"` tracks and `"bass_line": true`: all are written out before the check.

## What the neighbours give
- `material.load`, `render.render(score, material, bars=(a, b))` (`b` not included), `checks.check(rendered, score, material)`.
- Ears, for `--hear`, about the song only: `hearing.from_environment(out, cap_usd)`, `meet` (once a run) and `taste.know`.
- Used when there: `styles`, `style_rules`, `examples`, `devices`, `pattern_tools`, `standards.report` (else
  `reference.report`) after a played score, `mix` (its entries for a failed check come with the next turn), `rhythm_choice`,
  `voice_loops`, `voice_plan`, `bass_line`, `kick_choice`, `forms`, `instrument_fit`, `engineer.improve`, `delivery`,
  knowledge entries and worked examples of stage `remix`.
- **`standards.py` and `engineer.py` had not been pushed** when this was written: both are wired to the calls their builder
  named and tried with stand-ins only.
- The renderer's warnings reach him as `unsure`; each track's loudness, peak, bars and masking, and the master's, are shown too.

## The brief and its size
Cached part (same at every turn): who he is, how to think, the rules for the whole song, the fifty steps, the answer protocol,
the score, sounds, effects, devices, the **two styles that fit best** whole and the others in a line each, the song, its lines,
what was heard, how the styles fit, an example score, the task. Changing part: knowledge (60 entries and the worked examples
until the first score, 12 while revising), the plan, his last score, what was found, the desk's report, rehearsals, tools.

Measured on 1 January 2027 on **store song 66** (129 bars), this branch joined with the newest pushes of every builder
(characters / 3.5, **an estimate, not a tokenizer**; the paid run of 2 January showed about 2.0, so the token column is
about 1.75 times too low, and the planning knowledge has joined the cached part since):

| | characters | tokens |
| --- | --- | --- |
| sounds | 44,500 | 12,700 |
| styles (two whole, the rest in a line) | 37,900 | 10,800 |
| example score | 29,600 | 8,400 |
| the answer and the tools | 10,500 | 3,000 |
| the song and its lines | 12,300 | 5,400 |
| the fifty steps | 2,100 | 600 |
| **cached part** (limit 80,000 tokens) | **158,900** | **47,300** |
| first question | 59,100 | 16,900 |
| **the whole first call** | **218,000** | **64,200** |

A turn after many tool results is larger: 119,000 characters after all 43 tools were asked at once.

## Money
**One total a run:** `--cap-usd` (default 5) covers thinking and listening; `--ears-cap-usd` (default 1.50) is the part of it
the ears may use. Before each call its worst cost is set against what is left and its output limit is shrunk to fit (32,000
tokens at most, none under 12,000): the API door's `max_tokens`, the client door's `CLAUDE_CODE_MAX_OUTPUT_TOKENS`. The ears' ledger reserves each request's worst before sending, and its cap is set to what is left
before each listen. Tested with both spending their worst. It holds while the input is at most one token to 1.7 characters and
the configured prices are the model's.

**Where the two prices come from:** $4 a million tokens in and $20 out are the list price of that tier on
https://platform.claude.com/docs/en/about-claude/pricing, read 1 January 2027 (the page carries no date of its own; it gives
$8 for writing the one-hour cache and $0.20 for reading it, where the estimate counts $0.40, so it is a few cents high). They
are the built-in pair of `structure/dj_doors.py` (noted there 28 December 2026). `plan` prints them, their source and the
total for one remix. A model with another price needs `DJAI_PRODUCER_USD_PER_M`.

Estimate of the thinking, nothing spent ($4 / $20 a million, one-hour cache; low, usual, high = 4, 3.5, 3 characters a token
and 8,000, 20,000, 32,000 tokens written a call), on song 66 through the client door: 3 calls $1.19 / 2.01 / 2.87; 5 calls
$1.68 / 3.00 / 4.37; 8 calls $2.40 / 4.48 / 6.61. **What is written, thinking included, is the largest term and has never been measured.** `plan`
prints the table for the song in hand. The listening is extra and has its own price in the ears' ledger.

### The client door, tried with real calls (2 January 2027, from inside a coding session, $0.027 in all)
A question of a few words, answer "ready", through `ClientDoor` and `make` with a studio that renders nothing.
- It works from inside a session: exit 0, 1.8 s, nothing on stderr.
- The answer names the pinned model and no other. The same answer under another pinned name is refused; a name nobody serves
  is refused by the client at no charge. Nothing is ever replaced by another model.
- `spent.jsonl` holds what the client reports: the first call $0.009856 (1,223 tokens in, 4 out), which is the list price
  exactly (1,221 written to the one-hour cache at $8). It now also keeps `tokens_cached`.
- A second start made no call, and neither did a third with the first turn's record removed (the kept answer is replayed).
- "ready" is no score, so the loop asked again: **four calls, not one** ($0.0058 each after the first). With a real model
  each unusable answer is paid; there are at most four of them.
- What the client adds to every call (read off its requests against a local stand-in, free): about 1,200 tokens of its own —
  the account's e-mail line, a git attribution line, the machine's description — even with no settings loaded. Our brief
  goes first and is the same bytes from call to call, so it is read from the cache. The question is followed by the machine's
  description (a new folder name each time), so **every question is written to the cache at twice the input price and never
  read**: counted in the estimate above (about $0.10 a call over the API door).

### Which door for whom (the lead's decision, 2 January 2027)
**The client door is for our own runs only.** A customer's song goes through the API door (`DJAI_PRODUCER_VIA=api`) with the
service's own key in `ANTHROPIC_API_KEY`, so that no account line of anybody travels with it. `make` says at its start which
door it uses. The client is not built around to save its extra cache write (about $0.10 a call).

## A real run on song 66 (for the lead; not done here)
1. Code: `main` once the second train is on it. Where the join stops on `agent.py` (the hits, voice and bass parts edited it
   too), keep this branch's file: it has their tools.
2. Packs: `python -m djai.lean.producer.packs fetch` (and `fetch hits-freepats hits-vcsl` for the played rhythms). **The run has
   a start gate** (`__main__.missing`): before anything is paid it refuses with one `producer: missing:` line each and its cure
   for: `--out` inside the checkout, a song folder without its sheet, words or parts, a sung song with neither read words nor
   a noted language (the instrument chooser could not tell an Arabic song; a noted language is put on `material.language`,
   which `instrument_fit.arabic` does not read yet), no model name, no key (`api`) or no
   `claude` command (`client`), `--hear` without a listener, Surge XT not installed (`bash tools/ops/setup_surge.sh`, or
   `DJAI_WITHOUT_SURGE=1` to run with the older sounds; `agent.make` refuses this too for any door that keeps `spent`),
   and recordings the style needs (its kit and its example's sounds; with `--style any`, of the two styles that fit best).
3. Song folder: `tools/ops/gate.py` `inputs(DIR, 66)` gives `DIR/in/S66.mp3` and `DIR/stems/S66`; then
   `python -m djai.lean.booth.deck DIR/in/S66.mp3 DIR/stems/S66 DIR/songs 66` (words included, about 20 minutes on CPU).
4. Set `DJAI_PRODUCER_MODEL` (no default), `DJAI_PRODUCER_VIA` (`client` or `api`, the latter with `ANTHROPIC_API_KEY`), and for
   `--hear` `DJAI_LISTENER` (which listening adapter may send).
5. Free first: `python -m djai.lean.producer plan DIR/songs/66 --out OUT`. Then:
   `python -m djai.lean.producer make DIR/songs/66 --out OUT --hear --cap-usd 15 --ears-cap-usd 1 --rights "..." --source "..."`
   (`OUT` outside the checkout).
6. Where to look in `OUT`: the plan in `turns/NN/answer.txt` and `turn.json`; candidates in `turns/NN/way*.flac`; what the ears
   said of the song in `heard_original.txt` and `know.json`; lyric lines kept in the `lyrics_kept` line;
   cost in `spent.jsonl`, `ears_spend.json` and `result.json` `usd`; `remix.flac`, `best_score.json`, `delivery/` or
   `delivery_refused.json`.
7. When somebody does not answer: the model's door fails (network, timeout after 1,800 s and the SDK's retries, refusal, another
   model) - the run stops, says why, and the same command goes on with nothing paid twice. The ears fail - a warning, and he plans without having
   heard the song. The cap is reached - no further call is made.

## Dry run through the command, 1 January 2027 (store 66, free; train 2 `824e9d2b`)
`make` itself, with rules standing in for the model behind its door. Five calls: plan; a three-way rehearsal; a score with a
planted fault (the singer cut to one stretch); the fixed score; its signature. The planted score was refused by the style's
rules before any render and fixed in one revision. **The delivery passed all 13 of its checks** (beat -1.4 ms). The run was
killed by a time limit after the fifth answer, started again, and finished **without asking the model anything again**.

| Stage (4 cores) | seconds |
| --- | --- |
| start gate and first reading of the song (later starts: 7) | 48 |
| brief | 0.6 |
| rehearsal: three 4-bar renders and their checks | 287 |
| the refused score | 50 |
| the fixed score: whole render 71, checks 48 | 119 |
| delivery (versions, stems, page) | 484 |
| **all but the model's thinking** | **about 1,000 (17 min)** |

| Call | characters sent | tokens (estimate) |
| --- | --- | --- |
| 1 plan | 233,600 | 68,600 |
| 2 rehearsal | 234,300 | 68,800 |
| 3 score | 252,700 | 74,100 |
| 4 revision | 258,000 | 75,600 |
| 5 signature | 200,600 | 59,200 |

Of each, 174,600 characters (51,800 tokens) are the cached part. Tokens are characters / 3.5 with every non-Latin character
one token: **not counted by the model**. Thinking for these five calls at $4 / $20 a million with a one-hour cache (the API
door): low $1.54, **usual $2.85**, high $4.19 (8,000, 20,000, 32,000 tokens written a call; 4, 3.5, 3 characters a token);
without the cache $2.01, $3.39, $4.82. What the client door caches is not known.

Left on the stand-in's own score (it is not a remix to judge): a pad against the voice, the kick's note and click, the lead
under the drums, -12.3 LUFS for -9 asked, thin builds, no room for the singer in a verse, and `limiter`: 1.6 and 2.0 dB of
attack lost. **That last check still holds the 1 dB rule that was withdrawn** (`standards.toml` `attack_loss`), while the
brief now asks for 5 dB of attack on the finished file.

When it breaks: a stop at the model's door, a kill during a render, during the checks or during the delivery were each tried
(tests): the next start goes on from the last answer on disk and pays nothing twice. One thing cannot be saved: an answer cut
off in the middle by the network is not received, may still be billed, and is asked again.

## The real `engineer.mend` on song 66, 2 January 2027 (free, stand-in thinking, Surge installed)
Brief to delivery folder **34 minutes**: rehearsal 293 s; a refused score 89 s; the fixed score 550 s (light mend 273 s, then
render and checks 147 s); full mend on the kept score 390 s plus render and checks 132 s; delivery 512 s (before ears' reuse of
the kept render). Both mends changed the score and met every one of their own marks. The delivery passed all 13 checks. The
full mend traded a brightness fault for `voice_masked` (the engineer's own measure said the singer was not masked): under the
rule above it would now not be taken. `limiter` still faulted the withdrawn 1 dB of attack.

**The base score (2 January):** the `draft` tool's score is also kept in `out/base.json`; he may hand it in changed with
`"on_base": true` (merged as a rehearsal's way is) instead of writing it whole, and a rehearsal before his first score starts
from it. Tried with a stand-in. `reggaeton_draft` is not a second tool (its builder's word, until the two are compared).

**Before any render (the lead, 2 January):** a new score is read by `checks.from_score(score, material)` (the score and the
takes' own audio, no render; to be written by checks, asked 2 January; old drums by material's `take_clean.judge`). Its
faults are said back with their bars, costing no score and no render, twice a run at most; then it is played as it is.

**Memory (2 January):** on song 99 one producer process held 12.4 GB and was killed; the lead's aim is 6 GB at the peak.
`make` now runs each heavy stage in a process of its own (`python -m djai.lean.producer stage REQUEST RESPONSE`): a play
(render, files, checks, the desk's report), the engineer's mend, and the delivery. A stage that dies stops the run with its
exit code, and the next start redoes that stage without asking or paying again.

Song 95 (161 bars, 2 January) showed that writing out a score's `bass_line` renders the whole song to level it: 145 s and
3.9 GB, in the main process, every time a score was written out, so the parent held 2.2 to 4.5 GB beside each stage. Now
in processes of their own too: a score written out with the style rules and the score's own read (`vet`, once a score, kept
under `out/done/`), the producer's tools (`tools`) and the take-away (`take`). Left in the main process: the material
(0.26 GB) and the brief (1.55 GB while built, 0.44 after). Measured on song 95: the main process holds 0.44 to 0.45 GB
while every child runs (largest child 3.9 GB), where it held 2.2 to 4.5 GB. The run above was on older code: train 5 keeps a levelled bass on disk by the line and the kicks (c74873e8), so ways and writes
that change neither do not render again. A killed mend goes on at its last finished round where the engineer keeps them
(`kept=out/done/rounds`, production a25d4041; one folder a song). Tried on audio (song 95): a full mend killed after
486 s with 4 rounds kept resumed in 192 s and answered exactly as an unbroken one (540 s, tracks cached by then).

**A quiet lead (the lead, 2 January):** never cured by taking away. Before giving up on `lead_share` the loop renders and
checks each of `engineer.lead_cures(score, material, fault lines) -> [{"what", "score"}]` in the owner's order (the lead lifted
once more on the gate's reading, another instrument on the hook, the looped singer) and keeps the first with no fault
(`result["cured"]`). **Not yet written** (asked of production). A tone fault sent back names the parts that fill its third
octaves in the drop, measured from the played tracks; too little between 300 and 1000 Hz is also said to be a missing chord
part (the lead, 2 January).

## Three songs through the whole loop, 2 January 2027 (stand-in thinking, real studio, nothing paid)
The lead's test: 100 (afro house), 99 (house), 66 (house). All three refused to deliver, with a customer sentence and every
fault named; none was delivered with a fault. The drafts were the craft builder's, with small hand fixes where the style rules
refused them. Song 66, newest branches, stages apart: 52 min; peak per process 7.9 GB (render with checks; all else under
4.7); faults left low_runs, tone, singer_clear, old_drums. Song 99: about 49 min, 9.3 GB, faults lead_share and tone (the old
single process died at 13.9 GB). Song 100: 49 min, faults tone, builds, old_drums. The read of the score before any render
caught old drums on 99 and 66. The times are a rehearsal-heavy stand-in's, not a promise for a paid run.

**The full mend's first round (2 January):** every full play also writes `first.json` (`engineer.measured`, production
`24a7d7d7`); the full mend gets it as `first=` and does not render the kept score again when it is the same score (with a
tune under the drums, or a lufs cap, it renders). Not measured on a real song yet.

**Killed and started again (2 January):** every paid answer, thinking or listening, is on disk before its cost is booked; the
cost account is written whole, never appended half; a finished render-and-check (`NAME.done.json` beside its audio) and a
finished mend (`out/done/`) are kept under the hash of what went in and not done again. Not protected: a call killed while the
model is still answering is paid by the provider and asked again; a stage killed midway is done again (time, no money).

## Choices made
- Stateless, one question a call, like the DJ: the client door allows no more.
- API door: streamed, effort high, adaptive thinking, the brief cached, **no server-side fallback** (DJAI-542: no other model
  may answer). A cut-off or refused answer is counted as spent and stops the run.
- A door failure (network, wrong model) stops the run instead of costing a turn; the same command goes on.
- `--out` inside the checkout is refused: it holds lyrics and audio, and the repository is public.

## Limits and what is missing
- "Best" counts faults: a thin remix that trips no check ranks over a fuller one that trips one.
- The client door gets no cache control of its own; what it costs is what the command reports.
- Not run: a real model, real ears. The ears were bound by their shape and tried with stand-ins only. Song 99 was not run.
- The client door's output limit (`CLAUDE_CODE_MAX_OUTPUT_TOKENS`) is untried with a paid call.
- The steps 1 and 4 questions do not stop the run; whose permission the remix rests on is the person's to say before release.
- Nothing has been heard by a person or by the ears.

## No turn paid for a formal field or a rewrite (the lead, 2 January, after the first paid run on 66)
- Steps not accounted for are a remark (`unsure`), asked with the next report; `out/steps.md` shows "not said".
- A "why" the score form asks for and the score lacks is filled in (`agent.NOT_SAID`), said as a remark, and played.
- `"on_last": true`: the score holds only what changes over the last one that could not be played, else the one he is told to
  start from; `{"score": {}, "on_last": true, "content": true}` signs it. The recorded turns of a run are not re-read, so a
  run started before resumes as it is (the new rule text costs one cache write).
- Kept results (`out/done/`, a play's `.done.json`) are keyed by what went in **and** the producer's code and
  `material.VERSION`, so a run carried on by mended code does not read an old verdict. A last turn refused by older code, with
  no paid answer after it, is judged again before anything is asked (free).
- Cost per turn is mostly reading. The planning knowledge and worked examples (about 59k characters) are now a block of the
  cached brief; a question carries only what bears on the last findings and scores without spaces. On the made turns of song
  95 the questions before the first played score fell from 59k-114k to 0.1k-55k characters; after it little changes, since
  the score itself (55-65k characters) dominates. **History once (for train 8):** the question is `agent.Asked`: the plan and each score he sent
  (the first whole, later ones as what they change over an earlier one; whole again when the change is over 60 % of it), said
  the same way every time after, then the changing report and the `LEFT` line. Both doors send the same text; the API door
  also marks the history's end for a one-hour cache (on the made turns of song 95: up to 59k of 99k characters re-read).
  Not measured on a paid run; whether he composes patches correctly is to be seen in one. The token estimate was characters / 3.5, about half of what the run on song 66 reported (2.04 in the brief, 1.97 in the
  questions); it is characters / 2.0 now, and the cap's guard uses it.
- **One fault left** (train 9, after the first paid run on 66): when the last score, a second or later one, has one fault and
  is the one to start from, the question is short: the fault with its places, the tracks that play there (whole), the other
  tracks by name, "change nothing else". After two short questions that did not cure it, the whole question again. What the
  free last steps (quiet-lead cures, take-away) found goes into the next question.
- **Old hits cut free** (train 9): after every kept score with an `old_drums` fault, `hits_out.cures` (material, 93c37168) is
  played and cut again while a take is still named (three times at most). Kept when the old drums are gone and no fault of a
  new kind appeared; the turn then holds the cut score and audio, and he is told. Tried with stand-ins only.

- **A rule with one fixed cure costs no turn** (the lead, train 9): `producer/repair.py`,
  `repair(score, material, style_faults=None) -> (score, notes)`. Applied before a score is judged, where a style rule is
  broken: the `"level"` a line names is written; the take a line writes out ("Write: add …") goes under the singer, or where
  no take is clean a pad on the score's own chords; two touching sections that "do the same job" are made one. A cure is
  kept only when it leaves fewer lines and none of a new kind. He is told (`repaired` line; also under a refusal for what
  needs taste), and a stored refused turn is judged again with it on resume. In a run apart it is the child stage `repair`.
  The draft's last step can use the same function (agreed with craft). Measured on drafts of the five number sheets broken
  on purpose, against the rules' own sentences: too-loud recordings 29 lines → 0 (20 scores); the song's instruments taken
  away 131 → 41, what is left being "nothing of the song leads the drop" and "no drop takes the hook", which need taste.
  Not seen on a paid run.
- **A bare old hit, in the lead's order** (train 9): 1) `hits_out.cures`; 2) what is still named (`hits_out.left`, also
  where nothing could be cut) gets a new percussion hit laid on it (`repair.cover`: a soft shaker from 2.5 kHz, a warm clap
  from 700 Hz; a lower one cannot be hidden so), kept only when the old drums are gone and no fault of a new kind appeared;
  3) at the run's end the take-away, now with a pad on the chords where it leaves the singer bare (no take is laid back).
  Tried with stand-ins; on 30 drafts of the number sheets the added hits raise no style-rule line and no form fault.
  Not yet judged on audio: whether a laid hit hides a real old one.
