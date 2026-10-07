# Bounded Arabic base/turbo comparison candidate

Status: **six new source families acquired and verified; adapter implementation
released after actual34-case RED, awaiting cloud GREEN. No model comparison or
transcription executed.** This folder contains no audio/model weights and
changes no production route. Snapshot: 8 October 2026.

## Purpose and limits

Compare the existing base decoder with the existing pinned `turbo-int8` decoder
on six project-held-out Arabic **read-speech** sentence families. Keep automatic
language detection, original-script references, current acceptance gates and
the existing 600-second / 3072-MiB supervised job boundaries. This is not an
Arabic singing, word-timing, whole-voice-quality or musical acceptance test.
Upstream model-training overlap is unknown. Publisher raw sentences have not
received a new independent performed-word audit.

No production default changes: genuine `LocalAdapters.discover` still considers
installed base before small INT8 and turbo INT8. Installing/copying turbo by
itself does not select it. A future evaluation-only adapter must explicitly bind
one selected backend and all of its original assets; unavailable turbo must
fail closed rather than silently compare base with itself.

## Actual source acquisition

The existing `scripts/fetch_fleurs_pilot.py` supplied the official publisher
route and original two-family exclusions. Its old cached-row requests timed
out in this attempt. We did not rerun that script or overwrite its pilot.

The fixed publisher repository was accessible:

- Dataset edition: `google/fleurs` revision
  `70bb2e84b976b7e960aa89f1c648e09c59f894dd`, configuration `ar_eg`, split `test`.
- [Pinned Arabic annotations](https://huggingface.co/datasets/google/fleurs/blob/70bb2e84b976b7e960aa89f1c648e09c59f894dd/data/ar_eg/test.tsv):
  324236 bytes, publisher Git blob `2ba16a9f43f6fee262819f2bee5fd6662a748d98`,
  locally verified SHA-256
  `af9b9aa3f99c39f90e7f8417f10f2f45a7f783441c6a27abfc2c1bededed4af1`.
- The supported publisher `first-rows` endpoint returned 100 Arabic test rows:
  `https://datasets-server.huggingface.co/first-rows?dataset=google%2Ffleurs&config=ar_eg&split=test`.
  133839 bytes, SHA-256
  `d5473f2283ce99a2f596bd9520ccf5b3c395826442901c04c5cdad84ecb3c2a9`.
- Each selected row's ID, filename, sample count, raw Arabic sentence and
  publisher-normalized sentence matches the pinned TSV. Current media URLs use
  the observed official `/assets/google/fleurs/--/<edition>/--/ar_eg/test/<row>/audio/audio.wav`
  format. No path was invented from the old `/cached-assets/` format.
- The pinned publisher card was verified against Git blob
  `dcc0872174e54ad416dee938651d777378d4ba4f` and SHA-256
  `688f79f2a5c731af3796e9f683eb02f9b3f09d040decd8c5625d0f37098e71c6`.
  Its YAML lines112-113 declare `license: [cc-by-4.0]` as a block list. Preserve
  Google/FLEURS and contributor attribution; input/reference rights remain
  separate from model MIT rights.

`REFERENCE-FREEZE.json` was written **before audio acquisition and before any
predictions**. It binds original publisher metadata, old pilot exclusion
authorities, both reference strings/hashes and the fixed selection rule: first
six unique eligible families in the first100 test rows, full recordings5-20s.
IDs1730/1993 and their normalized raw/publisher-reference hashes are excluded.
A read-only search of existing benchmark `manifest.json` and `protocol.json`
files found only those two prior FLEURS Arabic families. Row7 is23.76s and was
excluded by the pre-existing duration rule, not by a prediction.

The exact freeze contains acquired raw/gold Arabic reference text and is
**excluded from Git** under the project's acquired-annotation publication
boundary. Root owns the exact ignore entry. Keep its original9685bytes/SHA-256
`0ed11046e44b19f27e8efc8c93bd4154578d90abeebdf56e2b6092001ad57106`
unchanged locally and in the separately transferred cloud fixture. The tracked
`SOURCE-INVENTORY.json` contains source/reference identities and hashes, not the
gold sentences. Neither record has been rewritten during adapter implementation.

| Row | Sentence ID | Frames at16000Hz | Seconds | Original WAV bytes |
|---:|---:|---:|---:|---:|
|2|1995|256320|16.02|1025338|
|3|1942|171200|10.70|684858|
|4|1740|133440|8.34|533818|
|5|1771|236160|14.76|944698|
|6|1976|199680|12.48|798778|
|8|1947|101760|6.36|407098|

All six original sources are mono FLOAT32 RIFF WAV,16000Hz. Complete RIFF/data
geometry, publisher frame counts, finite samples, retained byte counts and
SHA-256 were checked using stdlib-only inspection; no decoder/model was loaded.
Total: **4394588 bytes /68.66seconds**, below10MiB/120s. Retained publisher
metadata totals **855877bytes**, below2MiB. The publisher card was fetched twice
because its block-list license syntax failed an overly narrow first string
check; even counting that duplicate successful body, known metadata bodies total
1241491bytes. Timed-out row requests produced no retained payload. No corpus
archive was fetched; the listed243532527-byte test archive was left untouched.

Ignored local originals are under
`C:\Users\Opera\Projects\DJAI\.runtime\arabic-backend-comparison-reference\`.
`SOURCE-INVENTORY.json` binds all six sources, seven publisher metadata files and
the separate immutable acquisition receipt. Media has not been copied to cloud
or uploaded to a transcription service. The source-bound transfer allowlist is
exactly those inventory entries plus its acquisition receipt and the two prior
pilot authorities named by `REFERENCE-FREEZE.json`; the old pilot already
exists in the parent's cloud fixture. Do not transfer arbitrary directory
contents or expired signed URLs as new download authority.

### Exact staging recipe for the parent

1. Read the retained original
   `C:\Users\Opera\Projects\DJAI\development\arabic-backend-comparison-candidate\REFERENCE-FREEZE.json`
   and check its9685byte count and full hash above. Do not reconstruct it from
   JSON or re-download metadata to replace it.
2. Use the parent's existing authorized Codespace transfer to the exact project
   relative path
   `development/arabic-backend-comparison-candidate/REFERENCE-FREEZE.json`.
   Its absence from a Git checkout is expected. The specific transfer command
   follows the existing pattern `gh codespace cp <local-original> remote:/workspaces/djai-engine/development/arabic-backend-comparison-candidate/REFERENCE-FREEZE.json --codespace <existing-name>`;
   this recipe has not been executed by this agent.
3. On the destination, verify the unchanged byte count and SHA before parsing
   it, then resolve only the fixed relative authorities recorded in the
   inventory. The inventory source entries/metadata entries and acquisition
   receipt are the explicit media/reference transfer allowlist. Preserve the
   original prior-pilot metadata and manifest at their existing fixed paths.
4. Freeze this reference identity in the future run protocol before either
   decoder executes. Reference text is for scoring accepted output afterward;
   it must never be passed as language selection, prompt, prefix or hotwords.

## Candidate API and authority

`backend_candidate.py` now exposes:

- `prepare_profile(source_path, *, backend)` — reads one physical bounded
  source, verifies only the selected installed pinned registry and full asset
  closure, then rechecks the original source. Keys: `schema_version`, fixed
  `profile`, `backend`, physical
  `source:{path,bytes,sha256}`, exact
  `selection:{selection,model,local_assets}`, and fixed `configuration`.
- `adapters_for_profile(profile=None)` — returns the **genuine production
  LocalAdapters** when no profile is supplied. An explicit verified profile
  receives a private subclass that retains a deep copy of the original
  authority, selects only that backend for lyrics, and inherits actual worker
  execution and unchanged remaining-budget/dependency kwargs.
- `MODEL_SPECS` — only the pinned base and turbo INT8 editions. The six turbo
  asset identities are retained verbatim; the model file is814054531bytes,
  SHA-256 `7482f978f9493b93b3d0bf68a148a1a62ca02547e8ee981358ff8ef2de8a9418`.
  Total six-asset payload817839047bytes. No new model acquisition occurred.

The implementation verifies original profile semantics and physical authorities
at construction, lyrics discovery, and before/after actual lyrics execution.
After execution it rejects a changed model/source, decoder policy, extra
configuration keys or changed declared CPU/compute settings. It does not alter
accepted text, retry or change other branch discovery/execution. The original
2950byte stub is preserved byte-for-byte as
`frozen-original-backend_candidate.py`, SHA-256
`851b34f4ef5275bb9246c376e185bb58e1d1ea296803382504dfb91b06a18a2c`.

Profile creation binds bytes only. The fixed six-source inventory/header/
reference eligibility still belongs to the later connected evaluation runner;
preparing a generic source profile does not certify that source as FLEURS.
The caller must already have the existing outer guard/deadline active while
preparing/verifying profiles. No separate budget is created here.

The decoder remains `language=None`, `task=transcribe`, word timestamps enabled,
temperature0, beam3, vocal gate0.2. No language/reference prompt, forced attempt,
gate relaxation or alternative normalization belongs in this adapter. A
completed empty/uncertain output stays an abstention. Dedicated voice evidence
does not override the existing transcription gate.

## Frozen RED packet

`test_backend_selection.py` contains19 test functions / **34 cases**. Actual
guarded cloud RED reproduced **27 failures /7 existing behavior passes, zero
errors/skips,0.853seconds**, guard
`18153a327e2f43babef60ff45ee02194`. Local retained XML
`.runtime/cloud-reports/arabic-backend-selection-red.xml` was parsed to confirm
counts; the paired guard receipt uses the `-guard.json` suffix. This result
authorized the repair. The34 test bytes remain unchanged at SHA-256
`29596f1d49735a3d736634875e2c9a3df008156242d30d54f230a416ea0a34d2`.
No pytest/project/model execution occurred locally; source AST parsing and
compilation without execution passed. Actual repaired GREEN remains pending.

Fixtures replace tiny checkpoint bytes and registry outcomes, expensive
baseline/classifier/ASR calls, machine resource readings and map fusion. Actual
production discovery, physical `_local_assets`, typed execute path,
`_execute_worker` for lyrics, public-call keyword forwarding, SharedJobBudget,
automatic analysis and dependency-closure capture stay real. A valid profile is
constructed independently of the preparation stub, so connected failures reach
the actual route rather than merely failing on missing preparation.

Coverage includes explicit turbo with base installed; unavailable backend;
forged profiles, source/model/manifest changes; changed language, prompts,
acceptance gate, beam or task after a completed worker; retained abstention;
source mutation; preflight/worker deadline consumption; unchanged admission
floor; reused sound evidence; and the complete selected model closure.

Parent's bounded repaired cloud command, inside the existing guard:

```text
.venv/bin/python -m pytest -q development/arabic-backend-comparison-candidate/test_backend_selection.py --junitxml=.runtime/cloud-reports/arabic-backend-selection-green.xml
```

The test fixture needs no real audio references or model assets. Root must
inspect the actual repaired result before any connected promotion.
No existing tests elsewhere were modified, including the prior30/22 Arabic
driver/helper cases.

## Remaining connected evaluation work

This packet does not implement the six-case comparison runner or change
`development/optional-adapter-evaluation/evaluate.py`. After adapter GREEN, a
separate connected gate must bind the fixed six-source inventory and actual
package/code closure (including faster-whisper and CTranslate2), preserve
terminal reference checks, and prove the selected backend and configuration in
each genuine saved artifact. Existing inventory pins base only and therefore
cannot simply be reused unchanged for turbo.

The parent owns cloud model availability, exact verified transfer, resource
measurement and inference scheduling. Historical local short-case RSS is not
fresh cloud evidence. Keep the4GiB disk reserve and existing3GiB/600s execution
boundaries. Initial matched runs should report raw and normalized CER,
whitespace WER, accepted coverage, abstention/rejection counts, language
hypotheses and runtime failures, preserving the current original-script scoring
policy. Six families are a small project-held-out diagnostic, not population or
training-disjoint accuracy evidence.
