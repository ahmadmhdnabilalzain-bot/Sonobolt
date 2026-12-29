# Mind and ears behind one interface: proposal, nothing built (DJAI-541, 27 December 2026)

Built since, behaviour unchanged: `lean/mind.py` (`think`), used by `dj_mind.hear_gemini` and `groove_build._ask_ear` for words. No second provider, pinned model or model check yet. The text below is the proposal as written.

**Mind**: reads knowledge, names entries, plans, chooses, explains. Text only. **Ears**: compare or hear audio. Today both are
`ear_audit.ask_gemini`; words are the case `wav=None`.

## Interface (new `src/djai/lean/mind.py`, about 60 lines)

```python
Mind = Callable[[str], tuple[dict, dict]]        # prompt -> (JSON answer, {"calls", "input_tokens", "output_tokens", "cost_usd", "model"})
def think(prompt: str, *, timeout_s: float) -> tuple[dict, dict]: ...   # raises NotHeard
```
- Provider chosen by configuration; **default stays today's** (`ear_audit.ask_gemini`, no audio), so nothing switches.
- Model ID from `DJAI_MIND_MODEL`, no default name in Git. An answer whose reported model differs is discarded (no fallback).
- A second provider (the vendor's messages API, about 50 lines) is written only when the owner accepts its price: no key, no
  paid call now. The command-line route used for the proofs is not for the product.
- Ears stay `ear_audit.ask_gemini` with audio, under the same sending switch and owner gate.

## Call sites that move to the mind

| File:line | Today | Change |
|---|---|---|
| `groove_build.py:1371` `rank_actions` (given to `decide.decide(rank=...)`, `:1357` area) | `_ask_ear(None, ...)` | `mind.think`, about 5 lines |
| `dj_mind.py:376` (`ear.ask(None, prompt, read_named)`, naming entries; `:239` `hear_gemini`) | same function for words and audio | the words path takes `mind.think`, about 15 lines |
| `set_mind.py:69-70` | `dj_mind.hear_gemini(None, ...)` | `mind.think`, about 4 lines |
| `reviewer.py:150-159` | sends audio with the question | ears, unchanged; if its brief gets a words step, it uses the mind |
| `tools/qa/canary.py` `claude_mind` | command line | stays a test tool |

`decide.py` needs no change: `rank` is already injected. Tests about 80 lines. Total near 200 lines of source and test without
the second provider. Line numbers are of the coordinator branch and the set-order branch on 27 December.

## Text per song, measured on the pinned model (command line, about 1,200 tokens of its own setup in each request)

| Request | Input tokens | Output | USD | Seconds |
|---|---|---|---|---|
| Name entries (catalogue) | 8,060 | 185 | 0.068 | 2.8 |
| Choose or plan (full text of 12 entries) | 4,600 | 573 | 0.048 | 6.0 |

An intro of the current design: accepted 2 text requests (name, plan), about **12,700 in, 760 out, 0.12 USD**; refused adds
the ranking, about **17,300 in, 1,330 out, 0.16 USD**. Plan and ranking are estimated from the "choose" figure, not measured
themselves. Joins and set order are not measured. Cheaper routes, not tried: caching the catalogue prefix; a smaller model
to name entries. Speed: seconds a request, against 40 to 320 s seen on the listener model for words.
