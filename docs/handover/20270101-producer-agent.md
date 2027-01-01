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

Measured on 1 January 2027 on a **made** 96-bar song with every pushed part joined locally (characters / 3.5, **an estimate,
not a tokenizer**): cached part about 44,000 tokens (styles 21,000, sounds 6,600, example 4,500), a question before the first
score 16,500 to 17,800, a revising question about 4,700, a hand-written 80-bar score about 1,200. The pool holds 201 `remix`
entries, about 44,000 tokens in all. A real song's text is longer than the made one's.

## Cost of one remix (estimate)
About $2.7 of thinking: 5 calls, 20,000 tokens written a call (assumed; thinking included), $4 / $20 a million tokens (the DJ's
model's list price; set `DJAI_PRODUCER_USD_PER_M` for the pinned one), one-hour cache. The output assumption is the largest
term and is unmeasured. The ears are not in it. `--cap-usd` (default 10) stops before a call that would pass it; the first call
is judged from an estimate, so one call can overrun a very small cap.

## One whole run, measured
Real material, renderer and checks of the local join, a hand-written score in place of the model, the made song: rehearsal,
tools and two scores ran through. On a 4-core container, 81 bars (2:32): a render 40 s cold and 15 to 17 s with kept tracks,
the checks about 40 s on a whole remix and 5 s on 4 bars. This shows the parts fit; the song is synthetic, so what the checks
said about it means nothing.

What broke between the parts was sent to the lead: two sound names registered twice (synth, instruments); `score.check` calls
`devices.problems`, which devices did not have; the renderer did not yet play the score's `hits`, `choke`, `groove`, `strip`
and `buses`; `hearing` reads `rendered.at` as a number and the renderer gives a function.

## Choices made
- Stateless, one question a call, like the DJ: the client door allows no more.
- API door: streamed, effort high, adaptive thinking, the brief cached, **no server-side fallback** (DJAI-542: no other model
  may answer). A cut-off or refused answer is counted as spent and stops the run.
- A door failure (network, wrong model) stops the run instead of costing a turn; the same command goes on.
- `--out` inside the checkout is refused: it holds lyrics and audio, and the repository is public.

## Limits and what is missing
- "Best" counts faults: a thin remix that trips no check ranks over a fuller one that trips one.
- The client door gets no cache control of its own; what it costs is what the command reports.
- Not run: a real model, real ears, a real song. The ears were bound by their shape and tried with stand-ins only.
