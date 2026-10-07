# World-instrument model readiness for B06

Reviewed 2026-09-16. Bounded primary-source research only. No weights, audio, datasets or new dependencies were acquired; no inference, training or default change occurred. This extends [Arabic-instrument reference readiness](ARABIC-INSTRUMENT-READINESS.md) and [representation/role readiness](ROLE-UNDERSTANDING-READINESS.md), rather than treating their older evidence as current implementation status.

## Decision

**A locally plausible audio-text comparison route exists, but a released, licensed model with verified recognition of all five requested instruments was not established.** Oud, qanun/kanun, ney, darbuka and riqq must remain unverified fine-grained classes. The best small next model experiment is a pinned LAION CLAP unfused similarity probe after securing a reference recording, with an explicitly narrow question and no automatic instrument labels. A supervised embedding probe remains a separate route requiring independently labeled examples.

Typing “oud” into an audio-text model creates a comparison target. It does not demonstrate that the audio encoder learned oud timbre, distinguish it from guitar, locate its activity, or identify it in a dense mixture. A broad “flute” or “tambourine” prediction likewise cannot be relabeled as ney or riqq.

## Routes and actual evidence

### 1. LAION CLAP unfused: smallest verified released audio-text candidate in this comparison

The official `laion/clap-htsat-unfused` card exposes CPU audio/text feature extraction and labels the model **Apache-2.0**. Its published task examples concern general audio. No instrument-specific evaluation for the five requested names was found in the inspected card. The released processor expects 48 kHz input, ten-second context, 64 mel features, repeat-padding and random truncation defaults. A future experiment must declare deterministic excerpts instead of silently selecting random portions. [Official model card](https://huggingface.co/laion/clap-htsat-unfused), [pinned processor configuration](https://huggingface.co/laion/clap-htsat-unfused/blob/8fa0f1c6d0433df6e97c127f64b2a1d6c0dcda8a/preprocessor_config.json).

The associated research trains on combinations of AudioCaps, Clotho, LAION-Audio-630K and AudioSet; LAION's collection contains 633,526 audio/text pairs. Those experiments establish retrieval/general sound-classification evidence, not Arabic-instrument recognition. The model card does not resolve every training-source inclusion for the exact converted checkpoint; source overlap with a future Freesound reference remains unknown. [Original paper, training datasets and evaluation](https://arxiv.org/html/2211.06687v1).

The authors also release larger music checkpoints. Their highlighted GTZAN results measure **genre**, not the five instrument identities. Moving to those weights is not a justified shortcut to vocabulary coverage. Upstream repository code is CC0-1.0; the selected converted artifact's own Apache-2.0 declaration should be retained separately. Neither declaration grants rights to every pretraining recording. [Author repository, releases and scope](https://github.com/LAION-AI/CLAP).

### 2. Microsoft CLAP 2023: useful instrument-task evidence, still no target-class evidence

The official model card supports CPU use and declares **MS-PL**; source code has a matching license file. Version 2023 uses HTSAT audio and GPT-2 text, with a seven-second, 44.1 kHz frontend. Do not confuse its 690 MB checkpoint with the 2.33 GB 2022 checkpoint or the captioning model. [Official card](https://huggingface.co/microsoft/msclap), [code license](https://github.com/microsoft/CLAP/blob/main/LICENSE), [2023 configuration](https://github.com/microsoft/CLAP/blob/main/msclap/configs/config_2023.yml).

The paper's 4.6-million-pair experiment includes AudioSet, WavCaps, FSD50K, FMA, NSynth and other audio/text sources. It reports **46.6% Beijing Opera instrument accuracy** and **47.9% NSynth instrument-family accuracy** in its 26-task table. Those are concrete instrument-related evaluations, but none verifies oud, qanun, ney, darbuka or riqq. The authors acknowledge training-audio overlap for some downstream tasks. Their aggregate model-selection procedure also used downstream performance, so the table must not be described as untouched evidence for every task. [Author paper, sections 3–4 and table 2](https://arxiv.org/html/2309.05767v2).

### 3. `musedetect`: compact supervised architecture with rare labels, weak fine-grained generalization

The author-published MedleyDB study includes **oud, darbuka and doumbek** in its label distribution. Its eight-model hierarchy reports instrument micro-F1 **0.45**, versus group micro-F1 **0.78**; the paper describes sharp deterioration for most rare instruments. These aggregate results do not establish usable per-class performance for the three names. It uses 94 recordings after excluding tracks with instrumental bleed, with train/test separation by recording; artist-level separation was not established here. Summing table 1 gives **1,649,685 parameters** for the illustrated 85-output single CNN. [Author paper and figures](https://www.dafx.de/paper-archive/2024/papers/DAFx24_paper_60.pdf), [searchable author manuscript](https://arxiv.org/html/2506.21167v1).

The linked `Seon82/musedetect` repository provides training code under **BSD-3-Clause**, revision `c381a3d45f9d6966393bdda6d247863dab75985d`. Its inspected file tree and README contain no pretrained checkpoint route. Thus this is a reproducible training design, not an installable pretrained solution. Dataset/source recording terms must be checked separately before acquisition or training. [Author code](https://github.com/Seon82/musedetect), [pinned source tree](https://api.github.com/repos/Seon82/musedetect/git/trees/c381a3d45f9d6966393bdda6d247863dab75985d?recursive=1).

### 4. Persian instrument-specific routes: partial label overlap and concrete restrictions

The PCID lead in the prior readiness note includes oud, qanun and ney. Its linked author repository now explicitly says **no license is specified**. The inspected revision `b53ee8c51596c602933a48241bb89132de91e1f8` has scripts, including a model reader, but no weight files in its tree. Do not treat its README's generic model claims as a released, reusable detector. This pass did not establish checkpoint bytes, inference resources or commercial recording permission. [Author repository](https://github.com/arianm01/Instrument-Detection), [pinned tree](https://api.github.com/repos/arianm01/Instrument-Detection/git/trees/b53ee8c51596c602933a48241bb89132de91e1f8?recursive=1).

A 2025 Persian polyphonic-augmentation paper adapts **MERT-v1-330M** and evaluates 491 real five-second excerpts verified by two annotators. Its ten labels include ney, but **not oud, qanun, darbuka or riqq**; daf and tonbak must not be substituted for those percussion identities. It reports best F1 **0.669** for the dastgah augmentation variant. A verifiable released task checkpoint/license was not established from the inspected paper. [Author paper, methods and results](https://arxiv.org/html/2511.05717v1).

The public MERT-v1 base cards declare **CC-BY-NC-4.0**. They expose music representations, not a ready five-instrument classification head. The 95M version was trained on 20,000 hours, while the 330M version lists 160,000 hours; both use five-second pretraining context and 24 kHz audio. Substituting the smaller base does not inherit the Persian paper's adapted-model results. [95M card](https://huggingface.co/m-a-p/MERT-v1-95M), [330M card](https://huggingface.co/m-a-p/MERT-v1-330M).

## Exact acquisition identities and local resource interpretation

These are publisher metadata, not downloaded/checksummed local files:

| Candidate | Exact artifact | Published bytes / identity | What this establishes |
|---|---|---|---|
| LAION unfused | `pytorch_model.bin`, revision `8fa0f1c6d0433df6e97c127f64b2a1d6c0dcda8a` | **614,525,833 bytes**; LFS SHA-256 `1cd3c601bc4afe0fa87be3de4c13dd2cfadd249fac1e29acf74a9b296c3219bb` | Concrete approximately 586 MiB serialized-weight budget; tokenizer/config add about 3.4 MB |
| Microsoft 2023 | `CLAP_weights_2023.pth`, revision `c47d441165daa21986ead0850660917636a81775` | **689,950,036 bytes**; LFS SHA-256 `2cef4016d47d00eb28d153d522f397222057f95000e9bad6b9583c631284a1e6` | Concrete approximately 658 MiB checkpoint budget; text-tokenizer/runtime assets are separate |
| `musedetect` single CNN | No released weights verified | Table-derived float32 parameter storage: **6,598,740 bytes**, excluding buffers | Small architecture; no ready detector or measured PC runtime |
| MERT bases | 95M / 330M parameters | Arithmetic float32 parameter estimates: **380 MB / 1.32 GB**, excluding buffers | Weight storage only; larger contextual activations and task head remain additional |

The release identities come from [LAION model/tree metadata](https://huggingface.co/api/models/laion/clap-htsat-unfused/tree/main) and [Microsoft model/tree metadata](https://huggingface.co/api/models/microsoft/msclap/tree/main), with repository revisions checked through their corresponding model metadata endpoints.

**Engineering estimate, not a benchmark:** loading a 586 MiB tensor checkpoint alongside another parameter copy can consume roughly 1.15 GiB before Python/PyTorch, frontend workspaces and activations. A single-process CPU trial with one short excerpt, two threads, a **3 GiB hard memory ceiling and 600-second deadline** is plausible on the 16 GB PC, but not guaranteed under current memory pressure. Do not promise latency or infer peak RSS from file size. Inspect the loading implementation, keep text prompts in small batches, measure peak process-tree memory and fail explicitly at limits. Full fine-tuning is not the proposed local experiment.

## Reference gap update

The official **Navaa Lab HamNava page explicitly restricts the dataset to non-commercial academic/research use** and asks applicants to agree to that purpose. This resolves the earlier note's uncertainty about a public recording-use statement. The paper's CC-BY article license does not replace these dataset terms. No access request was submitted. [Publisher dataset page and terms](https://navaalab.github.io/resources/dataset/hamnava.html).

Thus the prior CC0 kanun source remains the smallest verified commercial-use positive lead from the existing review. No independently labeled, commercially cleared benchmark spanning all five targets was established. PCID and the Persian augmentation paper cannot fill all five labels; riqq remains a particularly explicit model/evaluation gap. Turkish kanun and Persian ney evidence would also need testing before generalization to Arabic performance traditions.

## Smallest useful next experiment

1. **Prepare references before weights.** Secure the already identified publisher-labeled CC0 kanun recording through its official access route. Keep every excerpt under one original-recording group. Pair a frozen ten-second kanun excerpt with two existing GuitarSet guitar-only source recordings as narrow contrasting instrument protocols. They are not a representative negative population or independent Arabic benchmark. If the kanun source cannot be acquired, stop this experiment at reference readiness rather than buying a model download with no target-positive evidence.
2. **Freeze one model and one text set.** Use the smaller verified LAION unfused artifact above. Fix candidate concepts and aliases before any scores: oud, qanun/kanun, ney, darbuka/doumbek, riqq, guitar, harp, flute and tambourine. Retain each original spelling and avoid conflating broad families with specific identities. English text prompts are the initial controlled condition; Arabic-script prompts would be a separate, unverified language condition. Do not tune the wording after inspecting the evaluation output.
3. **Run three serial bounded clips only.** Hash sources/checkpoint before and after, use deterministic mono 48 kHz excerpts and the pinned frontend, disable automatic downloads in inference, save normalized embeddings and raw cosine similarities. Record memory/runtime and failure coverage. Similarity or prompt-set softmax values must not become calibrated presence probabilities.
4. **Ask a narrow evidence question:** does the kanun concept outrank selected timbral confounders on this one recording, and does it spuriously dominate the guitar contrasts? Report every score and rank, including spelling sensitivity. A favorable result permits a larger source-diverse study; it does not establish kanun recognition, four other instruments, polyphonic detection, frame-level activity or B10 musical roles.

This reference-plus-similarity test is deliberately smaller than training a new five-class head. If broader references become available, a frozen compact audio encoder with a supervised masked multilabel probe can then be compared on identical source-group splits. Independent known/unknown negatives, separate validation for thresholds, mixtures, unseen performers and training-overlap checks are required before publishing fine-grained instrument labels. The user need not supply listening annotations.
