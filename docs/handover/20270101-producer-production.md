# Producer part "production": studio craft in the knowledge pool

## What it is

- `src/djai/lean/knowledge/topics/production.toml`: 98 entries, stage `remix`, in the pool's format.
- `docs/research/PRODUCTION-CRAFT.md`: sources, numbers, disagreements, gaps and what the score cannot yet do.

The producer reads them with `knowledge.catalogue("remix")` and opens the ones he wants with `knowledge.entries(ids)`.

## For the lead when joining

1. **This branch does not pass the knowledge tests on its own.** The stage `remix` is added by the remixer's builder in
   `knowledge/__init__.py`. Without it `knowledge.pool()` raises for every caller, so join both together.
2. **The DJ would get all of these too.** `booth/dj.py` `whole_pool` takes every entry of the pool. Measured with
   `len(dj.whole_pool())` in characters: 353,896 without this topic, about 438,000 with it. He is sent that on every turn, so it costs
   money and attention. Suggested: leave out entries whose only stage is `remix` there. `test_what_is_expected_is_read_first...`
   asserts that every entry is in his text, and needs the same exception. The remixer's entries raise the same question.
3. `knowledge.STYLES` has no `afro house` and no `club`. Afro house entries carry no style and say "Afro house" in `when`; ask
   `look_up` with `amapiano`, `reggaeton` or `house`, not `afro_house` or `club`, which raise.
4. -14 LUFS (DJAI-496) against club level for a remix is not decided; the loudness entry says so in `limit`.
5. One entry (`production.gap-before-the-drop`) applies DJAI-405, which was given for the DJ's intro edits, to the remix: keep a
   voice, tail or fill in the gap. The score's `fx silence` can do either, so drop the `limit` if the owner's rule is not meant here.
6. One source address (the MusicRadar piece on James Hype) carries the name of a track edit by a third-party artist. It is not a
   song of the owner's.

## How it was checked

- `pytest tests/test_lean_knowledge*.py` with `"remix"` added to `STAGES` locally and not committed: all pass (558).
- Arithmetic used in the entries (mono fold, layer sums, swing units, beat times, note frequencies) recomputed in a throwaway
  script on synthetic noise.
- All cited addresses were matched against the session's search results (114 before the last two source edits).
- No test file of its own: the pool's tests cover the format, and there is no new code.

## Limits

Implemented, not measured on songs, not accepted by ear. No source page could be opened. Most figures in `listen_for` are mine.

## Missing

- Measured references: section loudness, low-end share and loudness of released remixes per style.
- Anything the checks (`producer/checks.py`) end up naming: the entries' `symptoms` use the pool's fixed list, so a check with a new
  name needs adding to `knowledge.CHECKS` before an entry can point at it.
