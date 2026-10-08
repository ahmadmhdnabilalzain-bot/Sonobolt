# Authentic forward using the supervised v3 stem outputs

The genuine CPU forward completed successfully using the previously authenticated
v3 Spleeter outputs of the complete PJS recording. Guard
`d5aa018b149646758bcbe8c3fc61cab0` returned zero with unchanged recorded source
inventory. This is **technical execution only**. No functional labels or chorus
occurrence predictions were evaluated.

## Actual outcome

| Observation | Result |
|---|---|
| Outer elapsed time, including terminal audits | 205.52302469699498 seconds |
| Sampled peak process-tree RSS | 698.09375 MiB |
| Minimum sampled available memory | 13971.453125 MiB |
| Original limits | 600 seconds / 3072 MiB / 256 MiB available floor |
| Full original recording | 531692 frames, mono PCM24, 48000 Hz |
| Each canonical/stem input | 488493 stereo FLOAT frames, 44100 Hz |
| Feature tensor | 4 × 1108 × 81 |
| Function output | 10 × 1108 |
| Boundary output | 1108 |
| Numerical checks | Finite features/outputs and probability column sums passed |
| Input proof rows | 20298 |
| Existing primary dependency closure | 33735 files |
| Current primary source closure | 113 files |

The input proof includes the selected isolated-runtime/model/external assets,
original source, canonical audio, four stems, notice and five original producer
receipts. The separate original primary runtime/model audit also ran. No separation
was rerun for this forward. The genuine loader used the original CPU model in eval
mode with 300631 parameters; the production frontend consumed all four complete
stems. The recorded frontend and forward phases took 0.3081174709950574 and
0.4132801770028891 seconds respectively. Those are stage measurements, not the
overall task latency.

## Exact metadata evidence

| Retained file in `.runtime/cloud-reports` | Bytes | SHA-256 |
|---|---:|---|
| `structure-v3-forward-first-guard.json` | 14965 | `f12a5116f4e687558d7dc44f21660dafa11b8b952ef1dc83227ceb18688d9ded` |
| `structure-v3-forward-first-stdout.json` | 111897 | `de198c153b39c2488f3ac7fbbdc8139e36d5b09815ae37518894e23b9608a904` |
| `structure-v3-forward-first-stderr.txt` | 0 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |

`ACTUAL-V3-FORWARD-IDENTITIES.json` records these exact raw buffers and 16 metadata
relationship checks. Raw stdout and stderr hashes match the completed guard before
report parsing. The report's source identity matches the released 7574 forward.
All five producer receipt byte identities match the separately retained originals;
the derived original-worker identity remains 3630395 bytes / e684d14c… . This is
the documented reconstruction after removing only the three supervisor-added
fields, not a replay of an independently retained raw worker buffer.

The actual function-output hash is
`1e9d99544f035b50bad9a2ff6b8c9c029278d57aa392dd276a85acec8943df06`;
the boundary-output hash is
`5f274ccab5fafb511a6196bf45fca83183ac944c88fbfd389772cb59bac04a7e`.
They and the shapes equal the earlier bounded direct-v2 forward's recorded values.
That is a reproducibility observation on the same reused recording, not independent
measurement, quality validation or a controlled performance comparison.

## Limits and next scope

The original source is one reused Japanese solo-singing recording. The stem model
retains its 11025 Hz band limit, and compatibility of that band with this frontend
is explicitly unvalidated. Finite activations do not establish separation quality,
chorus roles, second-chorus instructions, Arabic coverage or musical quality.

The 41 preceding checks establish metadata admission and the late-observer ordering
repair, while this run establishes execution with the real authenticated inputs.
Historical producer code is retained as historical evidence; the current forward's
primary code is bound separately. Source hashes do not attest loaded instructions,
sequential filesystem proofs are not atomic snapshots, and the outer process-tree
guard is sampled monitoring rather than kernel containment.

Local follow-up only parsed retained metadata and created these identity records.
It did not run a model, read or replay tensors/audio, change source, install software,
or start a second cloud process.
