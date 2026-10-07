# Functional music structure: readiness and next actual experiment

Reviewed 8 October 2026. Read-only source, installed metadata, publisher and owned
reference audit; no model call, installation, media acquisition or production edit.

**Reuse the existing All-In-One section branch. Its owned weights have an explicit
publisher MIT declaration separate from source-code licensing. CPU Python 3.11
is supported by the installed compatibility package's declared prerequisites.
Reliable chorus identity, occurrence and end remain unaccepted.** Neither lyric
recurrence nor successful model execution closes the second-chorus requirement.

## Assets and rights

| Item | Exact proposal and evidence |
| --- | --- |
| Official research / original implementation | Taejun Kim and Juhan Nam, [All-In-One paper](https://arxiv.org/html/2307.16425v1), [official repository](https://github.com/mir-aidj/all-in-one) |
| Original code | [MIT notice](https://raw.githubusercontent.com/mir-aidj/all-in-one/main/LICENSE), copyright 2023 Taejun Kim; retain the notice with distributed copies |
| Weights declaration | Publisher's **separate** [model-card metadata](https://huggingface.co/taejunkim/allinone/raw/main/README.md) declares `license: mit`; the [fixed repository commit](https://huggingface.co/taejunkim/allinone/commit/379e5fd010b3fdd0ee8381ff8cbcfa51d70b5c19) also displays that license. This is affirmative weight-repository evidence, not an inference from the code license. |
| Fold0 already owned | `C:/Users/Opera/Projects/DJAI/models/allinone-fold0/harmonix-fold0-0vra4ys2.pth`; **1,400,571 bytes**, SHA-256 **0db596dfb0995f41d62f6267d76a9d54c046f1649bd35e1dbeca0c5f9a7b8acd**; freshly hashed in this audit |
| Immutable checkpoint URL | [revision 379e5fd010b3fdd0ee8381ff8cbcfa51d70b5c19 / fold0](https://huggingface.co/taejunkim/allinone/resolve/379e5fd010b3fdd0ee8381ff8cbcfa51d70b5c19/harmonix-fold0-0vra4ys2.pth); publisher's [LFS pointer](https://huggingface.co/taejunkim/allinone/raw/main/harmonix-fold0-0vra4ys2.pth) has the same complete-file SHA and size. The Xet digest is a different identity. |
| Existing ensemble | Eight owned Harmonix-fold checkpoints, 11,204,568 bytes total; `models/allinone-ensemble/manifest.json`, canonical inventory digest `fe2d1c48f77b091393bbf643a4c0bea7d541299a262eef07a7f57cbfbe6affc`. Ensemble is not the automatic branch default. |

MIT permits commercial use with its notice conditions. The model publisher's
21-byte metadata is a sparse grant record: retain that exact declaration, the
original MIT notice, authors/title/revision/checkpoint identity and compatibility
fork notices before copying weights to the evaluation runtime. No dedicated
All-In-One notice is currently retained under `third_party`. This audit does not
prove the complete ownership chain for the training songs or grant rights to
redistribute Harmonix audio. A fixed-revision README fetch was unavailable through
the browser tool; current README metadata and fixed commit license were observed,
not represented as a downloaded immutable notice file.

## CPU runtime: smallest existing route

DJAI imports the independent **all-in-one-infer 3.1.0**, not the original `allin1`
package. Its [tagged prerequisites](https://raw.githubusercontent.com/openmirlab/all-in-one-infer/v3.1.0/pyproject.toml)
declare Python >=3.9 and Torch >=2.0, NumPy, Librosa, Hydra/OmegaConf, HF Hub,
Matplotlib, SciPy, madmom-infer, demucs-infer and SoundFile. CPU attention has a
[built-in Torch implementation](https://raw.githubusercontent.com/openmirlab/all-in-one-infer/v3.1.0/src/allin1_infer/models/dinat.py);
NATTEN is optional. This removes an original source-build prerequisite, not an
actual CPU resource measurement. The installed local METADATA confirms 3.1.0;
cloud importability and cold-run memory/time need an actual guarded receipt.

Pinned [PyPI release metadata](https://pypi.org/pypi/all-in-one-infer/3.1.0/json):
`all_in_one_infer-3.1.0-py3-none-any.whl`, **67,910 bytes**, SHA-256
`c41d6203726e058c6ecf02c513a6c2473d46145b4839446691c211184b5abdc1`.
This is a proposal identity, not an acquired wheel in this task. Freeze the actual
complete installed dependency inventory; unconstrained package lower bounds and
the mutable repository main are not a reproducible runtime lock.

Local `madmom-infer 0.2.0` is BSD-2-Clause code. Its retained NOTICE explicitly
distinguishes optional original Madmom pretrained models, which are noncommercial
CC BY-NC-SA 4.0. Existing section execution uses spectrogram DSP and numeric
boundary helpers, not a pretrained Madmom RNN. Keep this route offline; do not
enable a downloader/model processor merely to reproduce the original install
recipe. Preserve separate fork [MIT/NOTICE](https://raw.githubusercontent.com/openmirlab/all-in-one-infer/v3.1.0/NOTICE)
and dependency notices.

## Existing connected behavior and limits

- `structure_model.load_structure_model` loads the owned explicit checkpoint on
  CPU with `weights_only=True`, two Torch threads, no weight download.
- `structure_worker.work` requires a complete source-bound separation, all four
  named stems and exact canonical frame geometry. Its existing bounded frontend
  produces 100-fps, 81-band features in upstream bass/drums/other/vocals order.
  It preserves activation and feature/window provenance. The standard window is
  180 seconds; long sources are overlapped, changing full-song context.
- `automatic_analysis.LocalAdapters` already discovers fold0 for `sections`,
  depends on stems and launches the real `jobs.run_worker` within the shared
  customer's remaining budget. Reuse this route and dependency closure through
  fusion/publication. Do not create a second supervisor or reset the 600-second
  whole-job allowance. The current default stem branch is HDemucs.
- `semantic.section_candidates` applies uncalibrated score .5 / margin .15
  guards, alternatives and candidate occurrence numbers. Unknown interruptions
  affect counting. Fusion explicitly retains candidates, not verified chorus
  instructions; `set_planner.plan_mix` currently refuses verified-chorus requests.

The original paper used HTDemucs and eight-fold Harmonix evaluation. Existing
HDemucs preprocessing differs. Provisional Spleeter's 11-kHz band limit also
differs from the frontend's 17-kHz filter extent: feeding its files may prove
execution, not equivalent functional accuracy. The paper's boundary/clustering
metrics are not second-chorus completion rates. Its approximately 41/82-second
receptive fields make a short utterance an especially weak semantic test.

The [Harmonix publisher](https://github.com/urinieto/harmonixset) describes 912
Western Pop tracks. Arabic dialects, maqam, rubato, live arrangements and forms
without verse/chorus organization have no demonstrated acceptance here. Language
agnostic acoustic inputs do not establish language/form coverage. Preserve
unknown roles, never rename repeated lyrics as chorus truth.

## Connected next experiment, fixed scope

1. **Authentic technical smoke test:** after actual complete stem publication,
   run sections on the unchanged full PJS100 recording already approved for the
   stem experiment. Bind original source, selected checkpoint/runtime, separation
   request/status/raw/decorated result, every stem, feature/activation output and
   implementation identities before and after publication. Use the existing
   600-second / 3,072-MiB whole experiment with only its remaining allowance and
   existing floor guard. Preserve timeout/abstention/fatal outcomes. Successful
   finite outputs establish this branch's execution only; the 11-second Japanese
   sentence has **no functional-section reference**.
2. **Full accompanied recording:** existing unchanged Rxbyn *Bad Side* is the
   next concrete owned source (asset proposal JSON). Existing acquisition records
   bind its 216.55525-second decoded timeline and per-song CC BY 3.0 notice.
   Run the same connected route on original MP3 bytes, not the mono 16-kHz lyric
   derivative. Retain original Jam-ALT/Jamendo attribution and licenses. The
   publisher lyric-line references can assess timing coverage; they are not
   chorus/verse labels. Freeze predictions before examining independent evidence.
3. **Second-chorus acceptance remains a separate missing gate:** obtain an exact
   licensed full-recording edition with independent functional labels and ordinal
   end reference, including no-chorus and ambiguous controls. Preserve known
   words/voices while measuring when the incoming song becomes predominant after
   the protected second chorus, not merely a numeric fader crossing. Unknown
   maps must still refuse that instruction. Do not infer labels from model output
   or request user listening/coaching as the reference.

Current SALAMI pilots already give adverse development evidence: fold0 guarded
1054 chorus F1 is zero against both annotators; ensemble improves this one file
but remains weak. Their manifests lack explicit audio redistribution rights and
retain unresolved downloaded-edition alignment. CC0 annotations do not license
the recordings. Do not cloud-copy these files or rerun this single pilot as a new
held-out acceptance result. Jam-ALT line timings also cannot fill that role gap.

**This packet prepares an actual bounded branch experiment. It changes no default
model, confidence guard, planner permission or customer instruction claim.**

## Notice-only publisher intake retained

The requested original code MIT license and separate weight-repository MIT
metadata are now retained in [third_party/allinone](../../third_party/allinone/NOTICE.md).
Original code is pinned to Git commit `18e78903c0365147a2c5d4e5e57ebf88cb7d800e`;
its exact LICENSE is 1,066 bytes, SHA-256 `f75e7cd094466fd9a06b31eff35068d07f120fcd0c04e2893df75384ae1c4abf`.
The fixed weights revision remains `379e5fd010b3fdd0ee8381ff8cbcfa51d70b5c19`.
Its exact 21-byte README, SHA-256 `3e0e15fa0c5cc81675bd69af8eb469d128a725c1a7bfc71f03b7877b7b650567`,
and independent fixed model API explicitly declare MIT. The model API LFS fields
match the proposed 1,400,571-byte checkpoint SHA `0db596df...`.

Code license and weight declaration remain distinct. The weight card supplies
no additional copyright or standalone license text; none is invented. Exact
API/raw responses and notice SHA/size receipts are retained. This notice-only
intake downloaded no weight, audio or package, and executed no model or cloud job.
Bind notice identities in the actual preflight before model use. Fork/package and
installed dependency notice closure remain separate; the existing model, CPU,
resource, unknown-role and second-chorus acceptance gates are unchanged.
