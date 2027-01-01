# The producer, joined: train 1 (1 January 2027)

Branch `claude/producer-join-20270101`. The lead opens the pull request to `main` from it. **Implemented and tested; nothing
has been accepted by ear.**

## What is in train 1
Every builder branch as it stood up to about 19:10 UTC, then the heads the lead named for train 1: checks `e759c631`, the
agent's steps block `017a211b`, production, voice `7129d93e`, style-afro `fcf939f1`, hits `67ce97a6`, render `1ad892f4`, and the
lead's documents and, last, the lead's head with gate A's intro engine (`b235aebc`). `git log --first-parent` shows each merge with its commit.

Material is at `153ff5fc`. The newer `f5006c19` makes the delivery tests' made song lose its figure; the lead has it travel with
the ears builder's changed fixture in train 2.

## Left out, for train 2
- `material` `f5006c19` and later (with the ears commit that changes the made song), `daw-survey` `62f408e1` and later, `amapiano`
  rhythm choice, `hits` `1c509ae8` (kick choice), `agent` after `017a211b`, `render` `561eaf01` and later, `bass`, `synth`
  (the renaming of the five imitations was not pushed), and whatever the other builders pushed after 19:10 (among them `material` `6410b87b`, which needs an
  instrument line in the delivery tests' made song; `style-reggaeton` `b1904d48`, a sixth style; `daw-survey` `31a32d0c`; `style-afro`,
  whose builder asked to hold `6abbff2c` for a corrected head).
- `sounds_kits.files()` was not restored: nothing calls it; `credits.py` reads a kit's own table, and tests render and credit
  every kit piece.

## Changes made in the join (not a builder's own)
- `pyproject.toml`: the producer's data files go into the package; `tests/test_lean_producer_join.py` holds the patterns to it.
- `tools/ops/setup_env.sh`: sound packs only when `DJAI_PRODUCER_PACKS` is set (`core` takes the recorded hits too); else one
  line saying how.
- `sound_registry.sounds()`: a sound file that does not load is raised by name every time, never half a registry.
- `score.check`, `python -m djai.lean.producer`: plain words for recordings that are not on the machine.
- A take carries `fit` to the material, the voice and its remarks; a take of the song's melody part can lead a drop (tested).
- The producer has the drum map as the tool `drum`. The hook check does not count a take of the singer when the hook is the
  instrument's figure.
- Drums (`sounds_drums.py`): claps and shakers strike on time, the open hat rings out, shaker and rim take the roles the styles use.
- Merge conflicts resolved: the yardstick's allow-list and table (several rounds), `credits.py`, `render.py` (cache key with value
  moves), `render_track.py` (lead-in and choke lanes with value moves).
- Other builders' tests touched, each by a few lines: two scores dropped the style `none`, which the score now refuses
  (delivery, ears); the rhythms' score check counts sounds as present.
- `sounds_keys.py`: release and pedal noises are cached by path. Cached by name, a test's fake noise came back as the piano's key-off.

## Public-repository check
Every `.json` score under `docs/`, `tests/` and `producer/` was read for written notes: bass, chords and pads, short chops, and
drop leads that their pages say are new (the builder confirmed the Afro marimba figure). No score carries a song's melody as
notes; the song's tunes appear by name. No Arabic lyric or song-service link was found in scores or tests. Two style files and
`docs/research/STYLE-AFRO-HOUSE.md` cite tutorial and reference videos with their titles, as research sources.

## The suite
`tests/test_lean_producer_*.py`, `test_lean_knowledge.py`, `test_lean_architecture.py`, `test_lean_booth_dj.py`, `test_canary.py`,
`pytest -n 4`, Surge XT installed (`tools/ops/setup_surge.sh`):
| When | With the sound packs | Without |
| --- | --- | --- |
| `dd23e9e6`, whole suite | 1,666 passed, 0 failed, 0 skipped | 1,631 passed, 0 failed, 35 skipped |
| `b235aebc` (lead's intro engine head merged), its five test files | 234 passed | 234 passed |

The 35 skips without packs are the builders' own tests that need the recordings: `test_lean_producer_racks.py` (33),
`test_lean_producer_hits.py` (1), `test_lean_producer_latin.py` (1).

## Not proven
A wheel was built and listed in an earlier round; the set-up script was not run as a whole; no real song was rendered by the join
itself (the builders' real-song pages are theirs); a machine without Surge XT skips its tests.
