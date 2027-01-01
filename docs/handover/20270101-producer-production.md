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

1. This branch holds `claude/producer-join-20270101` at `ca5d832d` and
   `claude/producer-checks-20270101` at `4beead8b`, both merged.
2. A written `strip` replaces the role's usual chain. `production.strip-replaces-the-usual-chain` says so and lists the chains as
   they are in `devices_presets.py`; if those change, change the entry and the voice entries.
3. `look_up` takes `afro house` with a space; the score's style is `afro_house`.
4. Level of a remix and the gap before a drop are worded as the lead gave them (DJAI-692; DJAI-405 for digital silence).
5. One source address (the MusicRadar piece on James Hype) carries the name of a track edit by a third-party artist. It is not a
   song of the owner's.

## How it was checked

- `pytest` on the knowledge, words, mix and reference-tool tests: 722 passed.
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

## The mix and master engineer (asked by the lead)

- `producer/mix_steps.toml`, `producer/mix.py` (`order()`, `stage(id)`, `trouble(word)`), `producer/reference.py`
  (`compare(score, rendered)`, `report(score, rendered)`); `tests/test_lean_producer_mix.py`,
  `tests/test_lean_producer_standards.py`.
- `docs/PRODUCER-FIFTY-STEPS.md` is filled by the checks part; rows 42, 47 and 48 can now name `reference.py`.
- **Not wired into the agent** (`agent.py` is another part): he needs `mix.trouble`, `mix.stage` and `reference.report` after a
  render. Until then nothing he does calls them.
- Method, limits and gaps: `docs/research/PRODUCTION-CRAFT.md`, "The mix and master engineer".
- A new device or check needs an entry in `mix_steps.toml`, or the linking test fails.
- After joining the voice part (`producer/voice_chain.py`, `claude/producer-voice-20270101` at `39a54f4d`, not merged here): the
  voice entries that set an eq or compressor (`voice-highpass`, `voice-bright-over-a-drop`, `voice-even-level`,
  `voice-sibilance`) should change that chain's values, not add a second one, and name it as their tool.

## The standards desk and the loop (the owner, DJAI-712: standards first, not one remix)

- `producer/standards.toml` (targets with source, how measured, recordings, what is ours, what is not known),
  `producer/standards.py` (`measure`, `judge`, `report`, `standard`, `third_range`), `producer/passage.py` (the figures, the
  same code for releases and renders), `producer/engineer.py` (`improve(score, material)`, also
  `python -m djai.lean.producer.engineer SONGFOLDER SCORE.json OUT`).
- `docs/research/producer/releases-measured.json`, made by `tools/analysis/producer_releases.py FOLDER OUT.json` from the 243
  mp3s of the private draft release `djai-private-intro-test-inputs` (fetched over the REST API; `gh release download` is
  refused in a cloud session). Numbers only.
- `producer/reference.py` is now "examples, no pass mark".
- The loop moves only what a score can say: track strips (bells, shelf, highpass, width, clip), track levels (all over or by
  section), `master.lufs` and `master.clip_db`. It does not move reverb returns, bus settings or the limiter.
- Attack loss is measured against the sum of the tracks: a clip on a track is invisible to it.
- The agent does not call the loop yet (the agent part wires it).

## Missing

- The definition of the 10 ms rise figure in `remix-parts.json`.
- A re-check once the devices and style builders have taken values, with `tunes.py` joined.
