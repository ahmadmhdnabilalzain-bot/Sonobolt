# HDemucs checkpoint: rights and offline setup review

Reviewed 7 October 2026. **The exact installed asset and offline implementation
are identified; its weights are not covered by the source-code MIT license.**
The original author states a scientific-purpose scope. This review does not
close commercial deployment or broad redistribution rights, and does not assume
that private commercial-app development qualifies merely because it is private.
No model/audio transfer, model download, package installation or inference was
performed. Only small publisher notice/metadata responses were retained.

## Primary evidence and resolved/open questions

| Question | Evidence and conclusion |
| --- | --- |
| Which checkpoint? | [TorchAudio 2.8 model documentation](https://docs.pytorch.org/audio/2.8/generated/torchaudio.pipelines.HDEMUCS_HIGH_MUSDB.html) identifies Hybrid Demucs trained on the MUSDB-HQ training set in the original HDemucs repository. The installed 2.8 pipeline source binds that bundle to `hdemucs_high_musdbhq_only.pt`, four sources and 44100 Hz. It is not the PLUS model or HTDemucs. |
| Code license? | [TorchAudio 2.8 LICENSE](https://github.com/pytorch/audio/blob/v2.8.0/LICENSE) is BSD-2-Clause. Its [HDemucs implementation](https://github.com/pytorch/audio/blob/v2.8.0/src/torchaudio/models/_hdemucs.py) carries an MIT notice. The [original Demucs LICENSE](https://github.com/facebookresearch/demucs/blob/main/LICENSE) is MIT. Applicable original texts are retained under `third_party/hdemucs-musdb/`. |
| Do those licenses cover weights? | No such conclusion is supported. Original author Alexandre Defossez explicitly distinguishes weights from MIT and states they are supplied for scientific purposes in [comment 1134828611](https://github.com/facebookresearch/demucs/issues/327#issuecomment-1134828611). The actual public API response is preserved; the issue HTML omitted its comments. [TorchAudio's version-pinned README](https://github.com/pytorch/audio/blob/v2.8.0/README.md#pre-trained-model-license) likewise treats pretrained-model terms separately. |
| What is resolved for evaluation? | A scientific-purpose statement exists and can be preserved with an appropriately scoped research evaluation. Neither the statement nor the model page supplies a detailed grant identifying this exact converted asset's general redistribution/commercial rights. A blanket clearance for commercial-engine development, distribution or deployment remains open; this review does not authorize that by inference. |
| MUSDB restrictions? | The [dataset publisher](https://sigsep.github.io/datasets/musdb.html) describes academic access and several recording-source licenses. Those are dataset terms. They are not automatically substituted for a checkpoint license. No dataset audio is required for inference and none was acquired. |
| Independent asset authenticity? | The bytes match the existing acquisition manifest. Its own integrity field correctly says this is a locally recorded TLS-download digest. No independent publisher checksum for this exact file was found in the bounded sources inspected. |

The maintainer statement dates from 2022 and is general to the original Demucs
weight release; the official TorchAudio model page provides the provenance
connection, not a new checkpoint-specific license. No secondary project's MIT
tag or assertion about training data was used to override it. Clarification
covering the exact converted checkpoint and intended commercial use would close
the remaining question. No external message was sent.

## Exact local identities, freshly hashed without loading tensors

| Asset | Bytes | SHA-256 |
| --- | ---: | --- |
| `models/hdemucs-musdb/checkpoint.pt` | 334697255 | `85ce4420e0852344b816487b4c4bb821bd406376b93bf684b2b76aa56404c46a` |
| `models/hdemucs-musdb/manifest.json` | 782 | `3640f5205816e39e1ae13df55cadacb3f045a4afe45b853b6d618e7747b90bd3` |
| `third_party/hdemucs-musdb/LICENSE.TORCHAUDIO.BSD-2-Clause` | 1363 | `32638e179931bfe551eabf67b0e67a13b483e166b58dd7263634ab7f89f396f5` |
| `third_party/hdemucs-musdb/LICENSE.HDEMUCS-IMPLEMENTATION.MIT.txt` | 1307 | `fe34465469cfc05e4f750193e7b1489508ecf1ec057f0246eb451246cd0b916c` |
| `third_party/hdemucs-musdb/LICENSE.DEMUCS.MIT` | 1087 | `cf9b17822d1fcd4ff32ccbe14183386fb3adf6f2ff92dc184130823f7fc28173` |
| `third_party/hdemucs-musdb/publisher-weight-scope-comment.json` | 1783 | `c42e9f18cf3dbdaacfaebb8c5f3e7e7b3c6450a5d46f94346db8088ae1b24ef1` |

The installed `_hdemucs.py` file is 39250 bytes, SHA-256
`8a9023efdeb93cefd6119a90c16d689bd8108fdd1485039e53a1d4dcba6fcf0a`.
The original manifest is preserved unchanged, including its limited
`license_sources` list; the new notice supplements it without rewriting history.

## Packages and offline execution path

The current code path is `automatic_analysis` -> `separation.separate(model='hdemucs')`
-> bounded `stems_worker` -> `stem_model.load_stem_model()`. It uses:

- Python 3.11 or 3.12, consistent with project metadata.
- Matching **torch 2.8.0 CPU and torchaudio 2.8.0 CPU**. The installed Windows
  metadata says `2.8.0+cpu`; TorchAudio requires torch 2.8.0. Use Linux wheels
  when preparing a Codespace, not the Windows environment directory. The
  [official previous-version page](https://pytorch.org/get-started/previous-versions/#v280)
  identifies the CPU wheel index and matching release versions.
- The existing project's pinned base dependencies, particularly numpy 2.2.6,
  soundfile 0.13.1 and psutil 7.2.2; the connected analysis path also requires its
  existing scipy/librosa stack. Keep the established environment lock/inventory.
- Torch's matching wheel dependencies. Local metadata lists filelock,
  typing-extensions >=4.10, sympy >=1.13.3, networkx, jinja2 and fsspec, plus
  setuptools for Python >=3.12. Resolve the Linux wheel's actual dependency
  closure during authorized setup; this Windows metadata is not a Linux lock.
- FFmpeg/ffprobe accessible via the project runtime path or PATH, and SoundFile's
  libsndfile support. The worker uses FFmpeg to create a stereo 44100 Hz float WAV.

This branch does **not** import `demucs-infer`, torchvision, Whisper or a dataset
loader. Those may serve other branches but are not required by this loader.
There is no existing `stems` package extra; the torch/torchaudio pair is listed
under other extras. Avoid installing a broad extra solely to load this asset.

`load_stem_model()` checks the installed checkpoint against its manifest, creates
the architecture on the meta device, then loads the local file with
`map_location='cpu', weights_only=True, mmap=True` and `assign=True`. It sets two
Torch threads. [PyTorch 2.8's loading documentation](https://docs.pytorch.org/docs/2.8/generated/torch.load.html)
supports the CPU mapping, restricted weight loading and lazy mapped storage
used here. These settings reduce loading overhead; they do not establish a
fixed inference memory ceiling.

Inference never calls the installer or `SourceSeparationBundle.get_model()`;
the latter downloads an asset in the publisher implementation. Missing or
changed local files fail explicitly. For a future properly scoped evaluation,
preserve the checkpoint and manifest bytes at their relative model paths,
carry the entire notice directory, hash before/after transfer, and use already
installed CPU dependencies. Keep assets and generated audio out of Git. This is
a setup description, not evidence that a Codespace copy or run occurred.

## Actual resource evidence and limits

The existing local record `benchmarks/stem-vocal-development/RESULTS.md`
(SHA-256 `a04ca0624f002e0ee2f54d2c77cdb382681a95dc59adf9cd9a9297e83ee9fe65`)
reports 14 completed HDemucs jobs using two-second segments and 25% overlap.
Peak sampled process-tree RSS was **826.56 MiB**; worker elapsed times summed
to **166.392 seconds**. Each job had a 3072 MiB ceiling, 600-second deadline and
256 MiB available-RAM floor. These are historical narrow-clip measurements,
not a fresh cloud measurement or an upper bound for every recording.

The actual default worker still uses two-second segments and 25% overlap,
four aligned float stereo stems, and weighted overlap/add. Current automatic
branch admission requires at least **2048 MiB available RAM** for stems and
shares the whole-job deadline/memory guard with other work. Preserve those
guards and render reserve; do not assign a new full budget to each adapter.

Four float stereo stems need 1411200 bytes per source second, about **1.346 MiB/s**;
the retained canonical stereo float input adds about **0.336 MiB/s**, before
headers/reports. For a 20-minute input this is approximately 2019 MiB total
stem-plus-canonical disk usage, excluding the checkpoint and other job artifacts.
Chunking bounds inference windows but does not make disk use constant.

The older `docs/BUILD-03.md` synthetic observations (776/816 MiB for 2/16 seconds)
are consistent narrow evidence. The larger HTDemucs measurements in BUILD-05
refer to a different asset/architecture and must not be relabeled HDemucs.

No measured stem-energy fraction is proof of vocal presence or absence.
Historical guitar clips have high estimated-vocal fractions in some short bins,
demonstrating leakage. This asset/setup review establishes neither separation
quality across genres/Arabic nor automatic transition artistry. A future guarded
full stem branch still needs actual connected-route execution and independent
output/identity/resource checks on its exact source and model snapshot.

## Files inspected for the implementation conclusion

| File | SHA-256 at review |
| --- | --- |
| `src/djai/stem_model.py` | `dadcf094975b9e4158a41fad407a31bc8c91a5c235e51ae78609c05204e671d4` |
| `src/djai/stems_worker.py` | `33e028053c4dbeabb3e2564b8b531aa2c4968791c2d2e52257fb2029c198822e` |
| `src/djai/separation.py` | `7767171f232340fcf203d92b91f66ac813311b45adc6786e8a0574885be39e4f` |
| `src/djai/automatic_analysis.py` | `6d9479e9d0078f47bac295d71958411860b7cef3ddc8b214d490a37d00fc7894` |
| `pyproject.toml` | `eb1f2d8b9d22bf9cd4e06990d1b30bc076c3407096332fae81097b3d6a56c838` |
