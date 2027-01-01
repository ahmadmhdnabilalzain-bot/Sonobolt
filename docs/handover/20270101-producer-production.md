# Producer part "production": studio craft in the knowledge pool, and the pool's joint

## What it is

- `src/djai/lean/knowledge/topics/production.toml`: 100 entries, stage `remix`, `do` written in the score's words.
- `docs/research/PRODUCTION-CRAFT.md`: sources, numbers, disagreements, gaps.
- The joint (asked by the lead):
  - `knowledge/__init__.py`: styles `club` and `afro house` (`afro house` counts as `house`), `PRODUCER`, `DJ_STAGES`, `DJ_STEPS`,
    `dj_pool()`. The stage and step `remix` came with the craft builder's branch.
  - `booth/dj.py` `whole_pool` reads `dj_pool()` and `DJ_STEPS`; `tools/dj_exam/arms.py` reads `catalogue(*DJ_STAGES)`.
  - `tests/test_lean_knowledge.py`: one line, the DJ's text holds every entry of `dj_pool()`.
  - `tests/test_lean_knowledge_producer.py`: the DJ's text, the styles, and that every device, duck and drum sound named is real.

The producer reads with `knowledge.catalogue("remix")` and `knowledge.entries(ids)`.

## For the lead when joining

1. This branch holds the lead's branch at `1282929d` and `claude/producer-craft-20270101` at `92753b38`, both merged.
2. **`score.check` calls `devices.problems()`, which `claude/producer-devices-20270101` at `445338ea` does not have.** A score with a
   `strip` would crash once they are joined, until it is added.
3. A written `strip` replaces the role's usual chain. `production.strip-replaces-the-usual-chain` says so and lists the chains as
   they are in `devices_presets.py`; if those change, change the entry and the voice entries.
4. Two tests skip until the devices and drums branches are joined (`importorskip`). Run here over a copy with their files laid in
   (`445338ea`, `f8e86c68`): all passed.
5. `look_up` takes `afro house` with a space; the score's style is `afro_house`.
6. Level of a remix and the gap before a drop are worded as the lead gave them (DJAI-692; DJAI-405 for digital silence).
7. One source address (the MusicRadar piece on James Hype) carries the name of a track edit by a third-party artist. It is not a
   song of the owner's.

## How it was checked

- `pytest tests/test_lean_knowledge*.py`: 675 passed, 2 skipped (above).
- The DJ's text: `whole_pool()` and `system()`, both with and without competition, have the same length and SHA-256 as on
  `origin/main` at `d66f072b` (353,896 and 430,178 characters without competition). The test holds the "with and without the new
  topics" half of that in CI.
- Arithmetic used in the entries (mono fold, layer sums, swing units, beat times, note frequencies) recomputed on synthetic noise.
- Web addresses of the first version were all matched against the session's search results.

## Limits

Implemented; nothing measured on songs by me, nothing accepted by ear. No source page could be opened. Most figures in `listen_for`
are mine. The device check proves that names and ranges exist, not that a setting sounds right.

## Calibration against the four remixes (asked by the lead)

- Result and proposed values: `docs/research/PRODUCTION-CRAFT.md`, "The four remixes as a reference".
- `tools/analysis/producer_reference.py MIX.wav FROM_S TO_S` measures any passage the same way; tested in
  `tests/test_lean_producer_production.py`.
- How: each style's example score on a real song (booth folder built with `mend=False`, `sections=False`), its drops measured; a
  least-squares fit of role levels, master tilt and one kick cut on the tracks' band shares; then full re-renders. The fit and
  render scripts were throwaway and are not in Git.

## Missing

- Section loudness of the four example remixes, for `production.contrast-in-db`.
- A re-check once the devices and style builders have taken values, with `tunes.py` joined.
