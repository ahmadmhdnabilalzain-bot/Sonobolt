# The producer's loop, brief and command (DJAI-683)

Files: `src/djai/lean/producer/{agent,brief,__main__}.py`, `tests/test_lean_producer_agent.py`.
**Implemented** and unit-tested with a scripted stand-in for the model. No real model call was made, nothing was spent, nothing
has been heard by anybody.

## What it does
- `make(task, folder, out, ask, hear=None, *, style, turns, cap_usd, model) -> {done, turns, best, stopped, usd}`.
- `python -m djai.lean.producer plan|play|make`. `play FOLDER SCORE.json --out OUT [--bars A B]` renders and measures a score
  somebody wrote; no model, no money.
- A score he writes may hold a `{"comp": "..x...x.", "from", "to"}` play: the score's chords struck in that rhythm. The loop
  writes it out as notes before the studio sees it (`agent.written_out`); `score.py` does not know the form.
- The design for working with the DJ: `docs/research/producer/TEAM.md` (not built).
- One answer is one turn with its own folder `out/turns/NN/`: `question.txt`, `answer.txt` (written before anything is done with
  it), `score.json`, `mix.flac`, `mix.report.json`, `turn.json`. `out/` also holds `run.json`, `spent.jsonl`, `brief.txt`,
  `best_score.json`, `remix.flac`, `result.json`.
- Run again with the same `out` it goes on: finished turns are neither asked nor played again; a paid, unplayed answer is played.
  Another task, song, style or model in the same `out` is refused.
- A score `score.check` refuses (or cannot walk), one the renderer cannot play, and an answer with no usable JSON are said back
  in words and cost no score. Four such answers end the run.
- Allowances: 4 scores (`--turns`), 3 rehearsals, 4 turns of only looking, 4 unusable answers. So at most 15 calls.
- Best score: fewest faults, then signed, then fewest unsure or not measured, then latest. A worse later turn never replaces it;
  he is shown the best one again, and what the worse one changed.
- Done: he says `content` and nothing measured or heard is a `fault`. A faulty score handed in again unchanged with `content`
  ends the run as "he stands by it" (not done). An unchanged score is not rendered twice.

## The protocol (one place: `agent.ANSWER`, `agent.read`, `agent.varied`, `agent.TOOLS`)
One JSON object: `{"score", "decisions", "needs", "content"}`, or `{"rehearse": {"from", "to", "ways", "base"}}` (1 to 4 ways, a way
being a whole score or only what differs; at most 32 bars), and/or `{"tools": [{"tool", "args"}]}`. Tools: `tune`, `chords`, `song`
(level of each part per song bar), `words`, `sound` (one sound's whole line: the long list of recorded hits is grouped in the
brief), and everything in `pattern_tools.TOOLS`, whose manual is in the brief.

## What the neighbours give
- `material.load`, `render.render(score, material, bars=(a, b))` (`b` not included), `checks.check(rendered, score, material)`.
- Ears, for `--hear`: `hearing.from_environment(out, cap_usd)`, `hear`, `meet` (the original, once a run, kept in
  `out/heard_original.txt`) and `compare` (each later way of a rehearsal against the first; `hear` is not run on a rehearsal).
- Used when there: `styles`, `examples` (one finished score, in the fitting style where there is one), `devices.manual()` (only
  once the score manual names devices), `pattern_tools`, knowledge entries and worked examples of stage `remix`.
- The renderer's warnings reach him as `unsure`; each track's loudness, peak, bars and masking, and the master's, are shown too.

## The brief and its size
Cached part (same at every turn): who he is and the owner's rules, how to think, the answer protocol, the score, sounds,
effects, devices, styles; then the song, what was heard, how the styles fit, an example score, the task. Changing part (the
question): knowledge (60 entries and the worked examples until the first score, 12 while revising; the two topics take turns),
his last score, what was found, rehearsals, allowances.

Measured on 1 January 2027 on **store song 66** (129 bars) with the lead's join of every part and this branch
(characters / 3.5, **an estimate, not a tokenizer**; a true count needs a paid key):

| | characters | tokens |
| --- | --- | --- |
| styles (five) | 80,600 | 23,000 |
| example score | 29,600 | 8,400 |
| sounds, as on this machine (88 of 255) | 26,700 | 7,600 |
| the song | 5,750 | 2,200 |
| **cached part** | **179,100** | **51,800** |
| first question | 58,200 | 16,600 |
| **the whole first call** | **237,300** | **68,400** |

Since then the devices block went from 2,530 to 890 tokens and the writing tools from 2,540 to 1,380 (one line each; `how`
gives a tool in full): on the made song the cached part is now 47,700 tokens and the whole first call 64,300.

With every sound pack fetched the sound list is 46,300 characters (recorded hits grouped; 60,400 ungrouped), so the cached
part is about 57,400 tokens. A revising question is about 27,000 characters (knowledge 11,000, his last score 14,000).

## Money
**One total a run:** `--cap-usd` (default 5) covers thinking and listening; `--ears-cap-usd` (default 1.50) is the part of it
the ears may use. Before each call its worst cost is set against what is left and its output limit is shrunk to fit (32,000
tokens at most, none under 12,000): the API door's `max_tokens`, the client door's `CLAUDE_CODE_MAX_OUTPUT_TOKENS` (not yet
tried with a paid call). The ears' ledger reserves each request's worst before sending, and its cap is set to what is left
before each listen. Tested with both spending their worst. It holds while the input is at most one token to 3 characters and
the configured prices are the model's.

Estimate of the thinking, nothing spent ($4 / $20 a million, one-hour cache; low, usual, high = 4, 3.5, 3 characters a token
and 8,000, 20,000, 32,000 tokens written a call), on the made song with this machine's sounds: 3 calls $0.99 / 1.79 / 2.61;
5 calls $1.41 / 2.70 / 4.01; 8 calls $2.03 / 4.06 / 6.12. With every sound pack fetched add a few cents. **What is written,
thinking included, is the largest term and has never been measured.** `plan` prints the table for the song in hand.

## One whole run on a real song, measured
Store song 66, real material, renderer and checks; a score made by rules from the song and the style stood in for the model
(it is not a remix anyone should judge): a rehearsal, the studio's tools and two scores, signed with no fault and 6 lines
unsure. 162 s of studio time on a 4-core container: a render of 112 bars about 10 s with kept tracks (33 s cold, for 4 bars
rehearsed), the checks about 40 s. Making the song folder with words takes about 20 minutes on CPU, once a song. The tunes
were empty (their reader is not written), so "the song's tune is heard" was not measured.

Found between the parts and told to the lead: the `afro_house` and `amapiano` styles name sounds there are no families for
(`flute`, `kalimba`, `marimba`, `rim`, `sax`), so a score that follows them is refused.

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
- Nothing has been heard by a person or by the ears.
