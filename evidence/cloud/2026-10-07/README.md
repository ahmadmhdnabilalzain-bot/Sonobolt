# Cloud execution receipts, 7 October 2026

These are preserved runtime receipts, with original local copy paths and SHA-256 identities in [RECEIPTS.json](RECEIPTS.json). They do not establish complete music understanding or expert DJ quality. Generated WAV files, installed packages and source archives remain outside Git.

## Actual public generation path

The frozen experiment used source commit `4cc3dc14b989e91db6a88f07980dc8f90539b921` in Codespace `djai-development-6v9g59vpxqjj25jg9`. It called the production `create_mix` implementation, including real baseline analysis, automatic planning, FFmpeg rendering, global overlap/EQ execution and durable job publication. Twenty distinct 14-second synthetic recordings contained regular pulse signals and individually identifiable carrier tones. No model, API, customer rating or prerecorded DJ mix was used.

| Sources | Requested seconds | Requested and actual frames | Result |
|---|---:|---:|---|
| 2 | 12.123 | 534,624 | Complete |
| 3 | 18.321 | 807,956 | Complete |
| 20 | 120.456 | 5,312,110 | Complete |

Output is stereo at 44,100 Hz. Frame counts use the request's documented rounding to the nearest sample. Every source passed its independent output carrier check. The driver checked finite audio, nonempty dry intervals, source inclusion, one global gain application and unchanged source/code/archive identities. The three-case experiment took 56.4703 seconds, sampled a 468.918 MiB peak process-tree RSS and a 12,696.473 MiB minimum available-memory value. Sampling does not prove a continuous memory bound.

Read the [frozen protocol](public-path/protocol.json), [final results](public-path/results.json) and [individual case observations](public-path/worker-results.json). Exact inputs and archived source are retained in the ignored local runtime copy and the Codespace. The experiment source is available from the recorded Git commit.

## Software regressions

The verification XML files retain exact pytest outcomes, including deliberate RED cases and the first incomplete GUI repair attempt. A filename containing `green` records an attempted gate; its JUnit contents determine whether it actually passed. The [active checkpoint](../../../docs/ACTIVE-CHECKPOINT.md) records later results and production integration status.

Candidate tests substitute expensive model/process or GUI-view boundaries. The production integration gate exercises actual adapter and orchestration functions with real temporary publications. These tests do not establish real model accuracy, Windows kernel containment, visible GUI usability, Arabic singing accuracy, reliable second-chorus instructions or artistic acceptance.
