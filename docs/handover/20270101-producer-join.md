# The producer, joined (1 January 2027)

Branch `claude/producer-join-20270101`, on `claude/confident-hypatia-lckt61` at `1282929d`. No pull request yet: the lead opens
it. **Implemented and tested; nothing has been heard.**

## What is joined, at which commit
Merged in the lead's order, then again after each later push. None conflicted.

| Branch `claude/producer-…-20270101` | Commit |
| --- | --- |
| style-club | `458d9b20` |
| style-house | `f971ce06` |
| style-afro | `32b8eae2` |
| style-amapiano | `180d2461` |
| style-reggaeton | `d534b88d` |
| drums | `f8e86c68` |
| hits | `ff60f6d9` |
| instruments | `dd879475` |
| bass | `0e885a8c` |
| synth | `992704d3` |
| voice | `aff42421` |
| material | `5b94f630` |
| devices | `76a75088` |
| render | `966b0b25` |
| checks | `02c093cc` |
| ears | `67dbc49e` |
| craft | `92753b38` |
| production | `c8d4c7da` |
| daw-survey | `c7aad5e1` |
| agent | `3ff8e474` |

## What the join added
- `pyproject.toml`: the producer's data files go into the package. Proof: a wheel was built and listed, all 107 tracked files
  under `lean/producer` and `lean/knowledge` were in it (36 producer `.json`, 5 style `.toml`).
- `tools/ops/setup_env.sh` fetches the sound packs (29 packs, 1,795 files, 1.13 GB by their manifests). A pack that does not come
  leaves its sounds out and stops nothing. The fetch line was run; the whole script was not.
- A missing pack, in plain words: `python -m djai.lean.producer make|plan` names the packs that are not here and the command that
  fetches them (`__main__.py`), and `score.check` says a sound's recordings are missing (`score.py`, the lead's shared file).
- `tests/test_lean_producer_join.py`: every `sounds_*.py` loads and no name is taken twice; the five example scores pass
  `score.check` with the real registry (readiness forced, so that no audio is needed); a missing pack's message; every data file
  is matched by the package-data patterns. With the packs really there, all 226 sounds were ready and the five examples passed.

## Red, and who has it
Last round: `tests/test_lean_producer_*.py`, `test_lean_knowledge.py`, `test_lean_architecture.py` with `pytest -n 4`.
1,016 tests: 1,013 pass with the packs, 1,012 without. No test was skipped or changed to get there.

| Red | When | Why | Who |
| --- | --- | --- | --- |
| `checks::test_no_style_no_balance` | always | it expects no style files; its score asks for `house`, which is here now | checks builder |
| `sound_yardstick::test_every_registered_sound_passes` | always | with the packs, 19 faults in 228: recorded instruments sound before the written start, `choir.ah` is 48 cents flat; two of the 19 are the stand-ins of the next row but one | instruments builder; bass builder (the yardstick is his) |
| `sound_yardstick::test_the_table_covers_every_sound_and_brings_each_role_to_one_level` | always | sounds newer than its table (`python -m djai.lean.producer.yardstick write`), and the stand-ins below | bass builder |
| (inside both) `stand.drum`, `stand.tone` | by test order | `test_lean_producer_pattern_tools.py` registers stand-ins into the real registry when it is imported | daw-survey builder |
| `value_moves::test_every_value_allowed_on_a_made_sound_crossfades_cleanly` | without packs | it walks every `bass.*`, also the recorded `bass.upright`, whose files are not there | daw-survey builder |

## Not joined
- `claude/producer-promises-20270101` (`0011ffa0`): not in the lead's list; its own commit says seven of its tests stay red, each
  a finding.

## For the lead
- `sound_registry.sounds()` marks itself done before it imports the `sounds_*` files. After one of them fails, later calls hand
  out half a registry without a word (it happened with the doubled mallet names). The file is shared ground: not changed here.
- `ruff check src tests` reports 12 errors, all in older tests; the base commit has the same number. None is in the producer.
