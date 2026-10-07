# Frozen six-case world instrument similarity pilot

## Question and status

This exploratory experiment asks how one pinned CLAP audio/text encoder ranks fixed instrument descriptions for three publisher-labelled world-instrument recordings, two guitar references and an exact silence control. **Relative text similarity does not establish supported instrument recognition, sound presence, or calibrated confidence.** No model/default promotion is part of this experiment.

The protocol was frozen before any CLAP score: [similarity-protocol.json](../benchmarks/world-instrument-pilot/similarity-protocol.json), SHA256 **4f1cb4810df87a51636ef03be93ae42f7c6fc5f469a5fbfff6c72505bc767db7**. Source acquisition, labels and terms are recorded in [reference candidates](WORLD-INSTRUMENT-REFERENCE-CANDIDATES.md). The driver is [evaluate_world_instrument_similarity.py](../scripts/evaluate_world_instrument_similarity.py).

## Cases and fixed excerpts

| Order | Case | Reference basis | Fixed primary prompt |
|---|---|---|---|
| 1 | Arabic qanun, Ariel Qassis / Qanunji | Commons publisher assertion; CC BY-SA 2.5 | qanun |
| 2 | Darbuka, Cassa342 | Commons publisher assertion; CC BY-SA 4.0 | darbuka |
| 3 | Riq, Derbake | Commons publisher assertion; CC BY-SA 4.0 | riq |
| 4 | `00_BN1-129-Eb_solo` | Existing GuitarSet dataset recording identity; CC BY 4.0 | guitar |
| 5 | `01_BN1-129-Eb_solo` | Existing GuitarSet dataset recording identity; CC BY 4.0 | guitar |
| 6 | Generated silence | Exactly 480,000 zero samples, 48 kHz mono FLOAT WAV | Silence. |

The two guitar sources are the first two existing solo IDs sorted lexically. They share the same lead sheet and have previously been inspected for other tasks; they are exploratory contrast references. Their other-instrument absence is not an annotated truth. Attribution remains in the existing [GuitarSet manifest](../benchmarks/guitarset-pilot/manifest.json).

Every input uses exactly its first **[0, 10) seconds**. The worker decodes to 48 kHz mono with FFmpeg, then reads exactly 480,000 frames from frame zero. Shorter inputs fail; no favorable-passage substitution, manual alignment or user annotations are used. The worker retains a hash of the full canonical decoded file and the explicit excerpt frame interval. The silence file is deterministically generated without recording or model inference, and its bytes and hash are pinned in the protocol.

Commons labels identify the asserted instrument only. Expert validation, source activity intervals, verified solo status and other instruments' absence remain unknown. No positive oud or ney source is included, so their presence in the text list does not establish coverage. Instrument spelling aliases remain separate prompt observations.

## Exact prompt policy

The first thirteen prompts use the literal template **`The sound of a {name} being played.`**, in this order:

1. oud
2. qanun
3. kanun
4. ney
5. darbuka
6. doumbek
7. riq
8. riqq
9. guitar
10. harp
11. flute
12. tambourine
13. drums

They are followed by **`The sound of singing.`**, **`The sound of speech.`**, and **`Silence.`**. The literal template is retained, including its articles/plural wording. No rewrite, extra prompt, best-alias selection, prompt-family pooling or softmax is applied after observing scores.

Each result retains all sixteen raw cosine values in original prompt order, all sixteen text embeddings and the audio embedding. Embeddings have 512 dimensions and are normalized. The driver independently checks finite unit vectors, their dot-product agreement with reported cosines, and competition ranks: rank equals one plus the number of strictly larger raw scores; exact ties share rank. A fixed primary spelling is displayed for each reference, while every alias score stays available. No aggregate recognition-accuracy estimate or acceptance threshold is calculated.

## Model, execution and provenance

- Model: `laion/clap-htsat-unfused`, revision **8fa0f1c6d0433df6e97c127f64b2a1d6c0dcda8a**.
- Local model manifest SHA256: **47db0f2ad375feffb053063ed97494e2e36edb58db8d14e2b9dad34217e41100**. Checkpoint SHA256 and every tokenizer/config asset remain in that manifest.
- Runtime: Transformers **5.17.0**, Torch **2.8.0 CPU**, fixed seed 0 and two worker threads. Local-only loading with restricted tensor deserialization; missing/unexpected/mismatched checkpoint keys cause failure.
- Six fresh jobs, strictly serial; each capped at **600 seconds and 3,072 MiB**, with the existing **256 MiB available-memory floor**. No network or dependency/model installation occurs in this driver.
- The driver freezes its code, worker/helper/model/decode/job code, FFmpeg/ffprobe binaries, package versions/distribution inventories and actual CLAP implementation files before the first worker. Distribution RECORD hashes are inventory identities, not a claim to rehash every installed binary. Worker results additionally retain their implementation fingerprint.
- Source, protocol, reference provenance, model manifest and selected runtime identities are checked before and after each job. Each retained worker result has a file hash. Process memory/runtime are observations from the existing bounded job runner.

The first execution, loading, resource or contract failure stops the series; remaining cases are explicitly **not attempted**. A revised implementation requires a separately recorded run. Similarity disagreement with an asserted label is an experimental result and does not trigger a retry or prompt change.

Preparation: `python scripts/evaluate_world_instrument_similarity.py --freeze-only`. This generates the silence control, probes source headers and freezes metadata without workers. Execution: `python scripts/evaluate_world_instrument_similarity.py --run`. The latter writes a unique `similarity-evaluation-.../frozen-run.json` before launching, then retains incremental `results.json`, original worker artifacts and explicit failure coverage.

## Interpretation limits

Six cases do not establish accuracy across performers, tunings, Arabic music, recording conditions, mixtures or all instances of an instrument. Pretraining overlap is unresolved. Scores depend on wording and the fixed comparison set. Silence can receive nonzero similarities or a highest-ranked instrument description; this is precisely why rank cannot be treated as verified sound presence. The next evaluation decision must follow the complete retained results, including failures and controls, without promoting this pilot into product claims.

## Run record

**Completed run:** [similarity-evaluation-ace031996c4e463da1f16663519befa6/results.json](../benchmarks/world-instrument-pilot/similarity-evaluation-ace031996c4e463da1f16663519befa6/results.json). Its [frozen-run.json](../benchmarks/world-instrument-pilot/similarity-evaluation-ace031996c4e463da1f16663519befa6/frozen-run.json) predates the first worker launch. All six cases completed; **zero failures and zero unattempted cases**. Total measured worker time was **91.703 seconds**, and the largest sampled process-tree RSS was **906.922 MiB**. Every checkpoint-loading record reports empty missing, unexpected, mismatched and error lists. No prompts, source excerpts or implementation choices changed after scores were produced.

| Case | Fixed primary description | Primary cosine | Primary rank / 16 | Highest-ranked description | Highest cosine | Worker seconds |
|---|---|---:|---:|---|---:|---:|
| Arabic qanun | qanun | 0.506028 | 6 | ney | 0.674978 | 18.468 |
| Darbuka | darbuka | 0.598359 | 2 | doumbek | 0.648318 | 15.657 |
| Riq | riq | 0.566780 | 2 | drums | 0.573887 | 14.312 |
| GuitarSet performer 00 | guitar | 0.548719 | 1 | guitar | 0.548719 | 14.610 |
| GuitarSet performer 01 | guitar | 0.584181 | 1 | guitar | 0.584181 | 14.344 |
| Generated silence | Silence. | 0.673185 | 1 | Silence. | 0.673185 | 14.312 |

All sixteen scores and ranks per case remain in the results; the table is a compact view, not a recalculated accuracy metric. The qanun spelling **kanun** ranked fourth with cosine 0.579014; the riq spelling **riqq** ranked third with cosine 0.564397. The original fixed primary spellings are unchanged. Doumbek's first-place result is retained as a separate alias observation rather than substituting it into an improved headline metric.

The silence control's highest instrument-description score was **tambourine, 0.395320**, despite its exactly zero source samples. Silence itself ranked first, but nonzero instrument scores on this control demonstrate why cosine values cannot directly mean sound presence. The generated source SHA256 is **cc1955f23bb2c1a2214ace1815ba7c33107fc0059bcac39141d2f7a7b87daa98**.

**Conclusion:** the pinned model and local CPU path are feasible for this bounded experiment. Guitar and silence controls ranked as expected, while the world-instrument descriptions showed spelling dependence and disagreement with publisher labels. These six examples do not justify enabling reliable qanun/riq/darbuka recognition, and provide no positive oud/ney evaluation. Preserve the route as an exploratory similarity tool. Further recognition claims need independently checked instrument identities and activity, diverse performers/recordings, confusing alternatives and calibrated treatment of unknown inputs.

Verification also included metadata probes for all six inputs and five independent driver score-contract cases: valid exact ties, incorrect rank, inconsistent cosine, non-unit embedding and reordered prompts. These checks establish the exercised data/contract behavior, not broad musical quality. The complete execution log is `.runtime/verification/world-instrument-similarity-run.txt`.
