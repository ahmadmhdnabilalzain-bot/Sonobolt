# The producer's loop, brief and command (DJAI-683)

Files: `src/djai/lean/producer/{agent,brief,__main__}.py`, `tests/test_lean_producer_agent.py`.
**Implemented** and unit-tested with a scripted stand-in for the model. No real model call was made, nothing was spent, nothing
has been heard by anybody.

## What it does
- `make(task, folder, out, ask, hear=None, *, style, turns, cap_usd, model) -> {done, turns, best, stopped, usd}`.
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
(level of each part per song bar), `words`, and everything in `pattern_tools.TOOLS`, whose manual is in the brief.

## What the neighbours must give
- `material.load`, `render.render(score, material, bars=(a, b))` (`b` not included), `checks.check(rendered, score, material)`.
- Ears, for `--hear`: `hearing.hear(rendered, score, material, ask)` and `hearing.door(cap_usd=...)` returning that `ask`, with
  `.spent = [{"usd": ...}]` for the count. `make` itself takes any ready `hear(rendered, score, material)`.
- Used when there: `styles`, `devices.manual()`, `pattern_tools`. Knowledge entries and worked examples of stage `remix`.

## The brief and its size
Cached part (same at every turn): who he is and the owner's rules, how to think, the answer protocol, the score, sounds,
effects, devices, styles; then the song, how the styles fit it, the task. Changing part (the question): knowledge (60 entries at
the first turn, 12 while revising), his last score, what was found, rehearsals, allowances.

Measured on a made 96-bar song with material, voice, bass sounds, packs, the writing tools and four styles joined
(characters / 3.5, **an estimate, not a tokenizer**): cached part 88,000 characters, about 25,000 tokens, of which the styles are
16,000. Devices, made synths and drums, recorded instruments and the knowledge entries were not there yet, and a real song's text
is longer.

## Cost of one remix (estimate)
About $2.4 of thinking with the sizes above: 5 calls, 20,000 tokens written a call (assumed; thinking included), $4 / $20 a
million tokens (the DJ's model's list price; set `DJAI_PRODUCER_USD_PER_M` for the pinned one), one-hour cache. The output
assumption is the largest term and is unmeasured. The ears are not in it. `--cap-usd` (default 10) stops before a call that
would pass it; the first call is judged from an estimate, so one call can overrun a very small cap.

## Choices made
- Stateless, one question a call, like the DJ: the client door allows no more.
- API door: streamed, effort high, adaptive thinking, the brief cached, **no server-side fallback** (DJAI-542: no other model
  may answer). A cut-off or refused answer is counted as spent and stops the run.
- A door failure (network, wrong model) stops the run instead of costing a turn; the same command goes on.
- `--out` inside the checkout is refused: it holds lyrics and audio, and the repository is public.

## Limits and what is missing
- "Best" counts faults: a thin remix that trips no check ranks over a fuller one that trips one.
- The client door gets no cache control of its own; what it costs is what the command reports.
- Not run: a real model, real ears, a real song.
