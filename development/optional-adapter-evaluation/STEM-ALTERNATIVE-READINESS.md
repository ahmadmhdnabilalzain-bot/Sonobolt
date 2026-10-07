# Four-stem alternative: Spleeter publisher-weight review

Reviewed 7 October 2026. **One candidate meets the requested published-license
criterion: Deezer's original Spleeter four-stem checkpoint.** The authors
explicitly include pretrained models in their MIT release statement. CPU
execution is supported by the published implementation; DJAI-specific runtime,
resource use and separation quality are not yet tested. The candidate is ready
for a bounded acquisition/setup decision, not production promotion.

Only this document was created. No model, package, audio, or converted checkpoint
was downloaded or copied; no runtime package was installed or executed. Public
release/checksum/package metadata and source text were read with bounded requests.

## Explicit weight-license evidence

The authors' [published JOSS paper, page 3](https://joss.theoj.org/papers/10.21105/joss.02154.pdf)
states that Spleeter:

> source code and pre-trained models are available on github and distributed under a MIT license.

The paper is by Romain Hennequin, Anis Khlif, Felix Voituret and Manuel Moussallam
of Deezer Research, published 24 June 2020, DOI
[10.21105/joss.02154](https://joss.theoj.org/papers/10.21105/joss.02154).
The same declaration appears in the publisher's [version-pinned paper source](https://github.com/deezer/spleeter/blob/c8854001ac8acad34a9bc2bd15f28475541828b1/paper.md).

The publisher's [MIT license](https://github.com/deezer/spleeter/blob/c8854001ac8acad34a9bc2bd15f28475541828b1/LICENSE)
names Copyright (c) 2019-present, Deezer SA. Its grant permits commercial use,
copying, modification, distribution and sale subject to preserving the copyright
and permission notice, with its warranty disclaimer. Thus the code license is
not being extended to weights merely by assumption: the authors' paper makes
that connection explicitly.

The current README's license section refers only to code; it does not explicitly
withdraw the paper's pretrained-model grant. The ordinary 2019 public release
below predates the paper and is the four-stem archive still selected by the
official provider. This review concerns that open release, not Spleeter Pro or
a third-party converted model. It establishes a published licensing basis, not
a guarantee covering every possible use or unrelated recording rights.

Retain the exact MIT text, publisher attribution, paper citation and archive
identity with any later authorized copy. The paper itself is CC BY 4.0; that
document license should not be mislabeled as the checkpoint's license.

## Exact candidate identity and integrity anchor

| Field | Publisher evidence read in this review |
| --- | --- |
| Repository | `deezer/spleeter` |
| Model release | [v1.4.0, Spleeter public release](https://github.com/deezer/spleeter/releases/tag/v1.4.0), GitHub release ID `21022168`, published `2019-10-28T13:18:17Z` |
| Selected model | `4stems`, ordinary inference archive; not `4stems-finetune` |
| Asset | `4stems.tar.gz`, GitHub asset ID `15780960` |
| Official URL | https://github.com/deezer/spleeter/releases/download/v1.4.0/4stems.tar.gz |
| Compressed size | **146308147 bytes** (about 139.53 MiB), from the publisher's GitHub release API |
| Publisher SHA-256 | **`3adb4a50ad4eb18c7c4d65fcf4cf2367a07d48408a5eb7d03cd20067429dfaa8`** |
| Checksum source | https://github.com/deezer/spleeter/releases/download/v1.4.0/checksum.json; 248-byte publisher metadata, SHA-256 `61b20d91d73b7462b921cfa4838172d74849a3bece110eb0e46cdc50e7bc9935` |
| Release API | https://api.github.com/repos/deezer/spleeter/releases/tags/v1.4.0 |
| Model format | TensorFlow checkpoint directory packed in tar.gz, consumed by the publisher's TensorFlow Estimator/Saver path. Archive members and expanded size are **not inspected yet**. This is not a Torch state dictionary or an ONNX model. |
| Sources | `vocals`, `drums`, `bass`, `other`; stereo, 44100 Hz |

The publisher's [GitHub model provider](https://github.com/deezer/spleeter/blob/c8854001ac8acad34a9bc2bd15f28475541828b1/spleeter/model/provider/github.py)
pins `LATEST_RELEASE` to `v1.4.0` and uses the published checksum index. The
[four-stem configuration](https://github.com/deezer/spleeter/blob/c8854001ac8acad34a9bc2bd15f28475541828b1/spleeter/resources/4stems.json)
binds the source list, channel count, sample rate and `4stems` directory.

The checksum was read as small text metadata, not by fetching the model. The
release API's `digest` field is null for this old asset, so the separately
published SHA-256 above is the integrity anchor. Local checkpoint integrity
cannot be claimed until the archive is acquired and compared against it.

## CPU feasibility and integration cost

The JOSS paper describes CPU and GPU execution. Its widely cited speed figure
uses a GPU and is **not a CPU latency estimate**. No CPU RAM/time measurement for
DJAI's target machine has been obtained. The [publisher FAQ](https://github.com/deezer/spleeter/wiki/5.-FAQ)
warns that the models are memory intensive and recommends smaller input segments
when needed. A bounded CPU pilot is technically credible; a twenty-track budget
cannot be asserted from these sources.

Publisher source inspected at commit
`c8854001ac8acad34a9bc2bd15f28475541828b1` declares Spleeter 2.4.2. The live
[PyPI 2.4.2 metadata](https://pypi.org/pypi/spleeter/2.4.2/json) agrees on:

- Python >=3.8,<3.12; choose an isolated Python 3.11 worker for this project.
- TensorFlow ==2.12.1; tensorflow-io-gcs-filesystem ==0.32.0.
- NumPy <2.0, pandas >=1.3,<2, norbert >=0.2.1,<0.3.
- ffmpeg-python >=0.2,<0.3, httpx[http2] >=0.19,<0.20, typer >=0.3.2,<0.4.
- The optional MUSDB/museval evaluation extra is unnecessary for inference.

The publisher's `spleeter-2.4.2-py3-none-any.whl` is 48673 bytes with PyPI SHA-256
`11b6aad050f89752e3752e08d8f69c69b699929157424e47c00e3e4db21073f9`.
This small library wheel does not include the TensorFlow dependency stack or
model. Full platform dependency sizes/locks require a separate setup review;
the source commit is not claimed byte-identical to the PyPI wheel without
inspecting that package.

DJAI pins NumPy 2.2.6, so installing Spleeter into the current environment would
conflict with its declared dependencies. Use a separate environment and bounded
subprocess adapter; do not downgrade the active engine. A compatible CPU-only
TensorFlow wheel strategy and complete platform closure must be resolved before
installation. Existing ffmpeg/ffprobe can decode outside that worker.

The [official Separator](https://github.com/deezer/spleeter/blob/c8854001ac8acad34a9bc2bd15f28475541828b1/spleeter/separator.py)
can return per-source arrays and disable its export multiprocessing. A future
adapter should choose one CPU worker, pin its thread limits and avoid the
default process pool. Its default provider may fetch a missing model, and the
file API defaults to 600 seconds: both behaviors need explicit integration
handling so missing assets fail offline and long inputs cannot silently truncate.
No such adapter is implemented by this research.

## Material quality limits and evaluation independence

The default `F=1024` / 4096-point STFT configuration discards frequencies above
approximately **11 kHz**, despite writing 44.1 kHz audio. The publisher offers
16 kHz configurations using the same weights, but those higher bins were not in
training; the FAQ describes artifact and memory tradeoffs. Do not present the
default output as full-bandwidth professional DJ stems. The ordinary model can
still be considered for measured, limited analysis tasks; no voice-presence or
absence conclusion follows automatically from an estimated vocal stem.

The authors report training on private Deezer datasets, including Bean. Their
paper states that MUSDB18 was not used for training, validation or optimization.
That supports using appropriately licensed MUSDB18 references for a separation
benchmark, if separately acquired under their actual terms. It does not make
every future customer song, Arabic recording or other public dataset demonstrably
unseen: the complete private training inventory is unavailable here.

Freeze any later reference selection before results. Split by recording and,
where possible, artist/composition; excerpts from one recording are not
independent songs. Use exact reference editions and distinguish source-separation
distortion/leakage metrics from transition quality and DJ artistry. The checkpoint
license grants no rights to the training audio, customer songs, MUSDB recordings
or separated copyrighted content.

## Existing local alternatives do not close this gap

The local `models/htdemucs-original/manifest.json` identifies the original
`955717e8-8726e21a.th` asset, 84141911 bytes, SHA-256
`8726e21a993978c7ba086d3872e7608d7d5bfca646ca4aca459ffda844faa8b4`.
Its historical license field says repository MIT with no separate overriding
terms located. That is an acquisition-era observation, not explicit weight
permission. The [original author's weight statement](https://github.com/facebookresearch/demucs/issues/327#issuecomment-1134828611)
predates HTDemucs; it is evidence against assuming all Demucs weights inherit
MIT, but is not presented as a checkpoint-specific HTDemucs license. No later
explicit grant covering this exact HTDemucs asset was established in the bounded
review. Therefore it is **not selected as the commercially licensed alternative**.

The local All-In-One fold/ensemble manifests describe semantic-structure
checkpoints, not four-stem separators; their MIT model-card declarations do not
relicense HDemucs/HTDemucs preprocessing assets. A compatibility package or
third-party conversion likewise does not by itself change original weight terms.
The existing manifests and implementation were preserved unchanged.

Inspected local manifest SHA-256 values:

| Manifest | SHA-256 |
| --- | --- |
| `models/htdemucs-original/manifest.json` | `dfc9c63124c961ce547be63ccc2f43d7f952571a46e37469d652990299226eb3` |
| `models/allinone-fold0/manifest.json` | `d6dbaea42eb0ffd209b541954fafa0ed00fc2cfb0a70591f40f2f12402b745a2` |
| `models/allinone-ensemble/manifest.json` | `375975246533d771fcfee764980cc7ba9fd0c20b8c0114bd8e749a42f691c9d5` |

## Bounded next step, not executed

1. Preserve the publisher MIT notice, paper declaration and small release/checksum
   metadata with the future acquisition manifest. The explicit weight-license
   criterion is met for this selected ordinary release.
2. Resolve and record an isolated Python 3.11 CPU dependency closure before
   changing an environment. Do not modify the existing DJAI environment.
3. If acquisition is authorized, fetch only the exact 146308147-byte archive;
   enforce the publisher SHA-256 and a bounded extraction inventory before use.
   Reject traversal, links or unexpected files and record every extracted hash.
4. Prove missing/corrupt assets fail without network access. Then run one short,
   authorized stereo fixture in a guarded CPU worker with a predeclared deadline,
   memory ceiling and disk bound. Record exact frames, finite samples, all four
   stems, process-tree RSS/time and model/configuration identities.
5. Only after that actual result assess connected adapter integration and a small
   independent real-reference comparison. Preserve existing whole-job budgets
   and explicit high-frequency, leakage and unseen-input limits.

No runtime, quality, production-readiness or artistic acceptance claim is made.
