# The producer, joined (1 January 2027)

Branch `claude/producer-join-20270101`. No pull request yet: the lead opens it. **Implemented and tested; nothing has been heard.**

## What is joined, at which commit
Merged as pushed, round after round. "newer" = commits on the builder's branch that are not in the join.

| Branch `claude/…` | Joined up to | Newer |
| --- | --- | --- |
| confident-hypatia-lckt61 | `ee494bc3` | 1 |
| producer-style-club-20270101 | `458d9b20` | 0 |
| producer-style-house-20270101 | `cf9d782d` | 0 |
| producer-style-afro-20270101 | `cf9e6d8c` | 2 |
| producer-style-amapiano-20270101 | `333d9026` | 0 |
| producer-style-reggaeton-20270101 | `8471f2f7` | 1 |
| producer-drums-20270101 | `f8e86c68` | 0 |
| producer-hits-20270101 | `d1009c51` | 0 |
| producer-instruments-20270101 | `4e9cbc7f` | 0 |
| producer-bass-20270101 | `d9824bad` | 3 |
| producer-synth-20270101 | `992704d3` | 0 |
| producer-voice-20270101 | `147cc0cb` | 1 |
| producer-material-20270101 | `de340eec` | 0 |
| producer-devices-20270101 | `76a75088` | 0 |
| producer-render-20270101 | `da187f8a` | 1 |
| producer-checks-20270101 | `bb66fe4e` | 0 |
| producer-ears-20270101 | `c80fa797` | 0 |
| producer-craft-20270101 | `6c562465` | 0 |
| producer-production-20270101 | `c8d4c7da` | 0 |
| producer-daw-survey-20270101 | `c7aad5e1` | 0 |
| producer-agent-20270101 | `4a845327` | 1 |

## What the join added
- `pyproject.toml`: the producer's data files go into the package. Proved once by building a wheel and listing it (107 tracked
  files, none missing); `tests/test_lean_producer_join.py` now holds the patterns to it.
- `tools/ops/setup_env.sh` fetches the sound packs (about 1.1 GB when written). The fetch line was run; the whole script was not.
- A missing pack in plain words: `python -m djai.lean.producer make|plan` names the packs that are not here, and `score.check`
  says a sound's recordings are missing.
- `tests/test_lean_producer_join.py`: every `sounds_*.py` loads with no name twice; the five example scores pass `score.check`
  with the real registry; the missing-pack message; the data files.

## Renders end to end
All five example scores rendered on a **made-up** song with the real sounds (3 to 4 minutes of audio each, 47 to 191 s to
render, 63 to 122 s to check, no silent track). The tunes `hook` and `riff` were written by hand then, because the reader had
not arrived. With the reader, the house example (its `riff` swapped for `hook`: no riff is read on the made song) rendered in
47 s: 32 checks ok, 4 unsure, 2 not measured, no fault. No real song was tried by the join.

## Red, and who has it
`tests/test_lean_producer_*.py`, `test_lean_knowledge.py`, `test_lean_architecture.py`, `test_lean_booth_dj.py`,
`test_canary.py`, `pytest -n 4`: 1,149 tests, 4 red, with the packs and without.

| Red | Why | Who |
| --- | --- | --- |
| `credits::test_every_registered_sound_has_a_known_licence_and_every_cc_by_file_its_credit` | `kit.club_kick: no licence is known` (the drum machine's `kit.*`) | credits builder, told |
| `credits::test_every_recorded_sound_has_a_made_one_to_stand_in_for_it` | newest round; a recorded sound has no made stand-in | credits builder |
| `sound_yardstick::test_every_registered_sound_passes` | two faults seen before the drum machine came in: `hit.kick_808` late, `stab.saw` early | bass builder (his newer commits) |
| `sound_yardstick::test_the_table_covers_every_sound_and_brings_each_role_to_one_level` | `kit.*`, `stab.saw` and a few more are not in the table | bass builder, told |

Without the packs, `test_lean_producer_hits.py:189` skips itself ("no sample packs on this machine"). The skip is in the
builder's test; the join added none.

## Not joined
- bass, its newest commits: conflict with the join in `sound_yardstick.json` and its test. The bass builder was asked to merge
  the join branch and resolve.
- `claude/producer-promises-20270101` and `claude/producer-likeness-20270101`: on nobody's list to join; the lead decides.

## For the lead
- `sound_registry.sounds()` marks itself done before it imports the `sounds_*` files. After one of them fails, later calls hand
  out half a registry without a word. The file is shared ground: not changed here.
- `ruff check src tests` had 12 errors, all in older tests, as on the base commit of the first join.
