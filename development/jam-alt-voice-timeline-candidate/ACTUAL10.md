# Earned native voice-timeline repair

## Verified results

The staged repair passed all ten cases, with zero failures, errors or skips: JUnit **6.697 s**, guard `1406a754dc9f42e8bb6696e59998feaf`, complete/exit0 and unchanged production source inventory. Outer elapsed time was **7.842642883 s**, sampled peak process-tree RSS **275.46875 MiB**, minimum sampled available memory **14358.4296875 MiB**. Raw stdout/stderr SHA values were independently checked against the retained successful guard.

The parent then copied the exact **6,744-byte `f9c3885d525a46b894eea3d8458af7c1a329c2f567bcfa6dc7bd881050c5f1b5` worker** into production. Current local production bytes independently match this candidate. The affected production gate passed **57 tests across seven modules**, zero failures/errors/skips, JUnit **8.495 s**. Guard `f7961027d91a444ab5c38340637fed19` completed exit0 with unchanged source inventory in **9.654745645 s**, sampled peak **276.0859375 MiB**. This is an affected-module gate, not a full project-suite claim.

An earlier production invocation used an incompatible import-mode override and ended with two collection errors. Guard `f2e068cadbef42baa33ffb101fb351e1` is separately recorded and receives no feature-RED or passing-test credit. The successful 57-case invocation used the existing tests' normal import mode; it did not change their assertions.

`ACTUAL10.json` binds the exact local metadata copies, original commands, guard IDs, JUnit attributes and worker identities. Metadata registry/publication remains the parent's separate responsibility.

## What changed

The original MP3's container duration included approximately 52 ms beyond the gapless decoded signal. The worker had compared canonical decoded duration against that descriptive header and stopped before model inference. It now counts native decoded frames in bounded 100 ms blocks, establishes the same six-decimal source clock as the baseline, and retains original container duration separately. The canonical-vs-native check still uses the original **20 ms** threshold. Model configuration, source/model hashes, canonical format checks and unknown-tail semantics remain intact.

The ten synthetic cases exercised a real tiny gapless MP3, actual FFmpeg/native/canonical decoding, genuine baseline attachment and original validation/publication paths. Learned model loading and logits were explicitly substituted. Passing these cases does not establish detector accuracy, musical quality or a successful authentic fixed-pair retry.

## Immutable historical packet and current production are distinct

All **19 files** from `.runtime/staged-jam-voice-timeline` were copied byte-for-byte into this new development folder before adding this result record and the final release. Earlier RED, fixture-defect and implementation-pending wording remains unchanged as historical evidence; this document records the later outcome.

In particular, `SOURCE-PINS.json` intentionally still binds the **old 4,942-byte `1b911027…` production worker** that existed when the staged ten-case gate ran. `test_voice_timeline.py` is also the exact earned test. Its initial source-pin check therefore does **not** admit the newly integrated production worker. Do not add this unchanged archival test to current-source CI or present a rerun as verified. A future current-source test adaptation would require its own explicit epoch. The separate 57-case production receipt is the current integrated evidence.

Original worker/test snapshots and both RED attempts remain preserved. No raw recording, model, lyric annotation or audio derivative is included. No local project imports, tests, numerical/audio operations or cloud jobs were performed while preserving this packet.

## Remaining practical limit

The added native decode remains under the original decoder and enclosing branch limits. Its actual cost on the authentic pair has not yet been established by these receipts. The next authentic result must preserve any unsupported, incomplete or failed outcome and cannot infer musical acceptance from these technical gates.
