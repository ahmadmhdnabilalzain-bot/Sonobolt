# Existing genuine SALAMI predictions: scoring without DSP

**Four complete saved predictions can be scored by the new public evaluator without rerunning any model.** Fresh local metadata/identity inspection matched their exact hashes against prior saved evaluation receipts, source hashes against the owned MP3 manifests, and both independent reference-file hashes. No1182 prediction was found among eight saved outputs/structure.json files. These are historical developmental estimates, not new unseen-transfer or accuracy acceptance.

| Source | Frozen saved prediction | Bytes | SHA256 | Historical configuration |
|---|---|---:|---|---|
|1054|outputs/job-38b00af004db40f9be3d8a4865bbaee2/structure.json|9205|fd3ba744ca7b46d059dc4b98b68392c374221818cb31e918ceb54ac8458adf1a|Fold0 with HDemucs;1guarded/2raw chorus segments|
|1054|outputs/job-7fe1a38f61154e8f914bcbcd1679ebac/structure.json|9524|ae2625164773b5fdc2defa10f18cdec6fd965f1983a366ced64d40678625ab77|Fold0 with originalHTDemucs,180s window;0guarded/2raw chorus segments|
|1054|outputs/job-b57c3eca5a2446d783822ac6c350d128/structure.json|11685|a025ede631aa10bb1a4323a5bb706729e394741973f50d90e49f07265ef5f412|Eight-fold ensemble with HDemucs;2guarded/3raw chorus segments|
|1078|outputs/job-4db968d4ff7f496090604fe4c6f526ea/structure.json|9552|f8d8367603cf7e5a54071214656a3e5a557ee17d6597582ea491fce16aea21c4|Fold0 with HDemucs,60s window;0guarded/0raw chorus segments|

All have eight ordered, nonoverlapping segments, full source identity, complete/estimated result status, complete saved job status and complete linked separation metadata.1054 duration is179.44961451247167s;1078 is177.12s. All linked canonical/four-stem paths and activation artifacts exist; activation bytes were hash-recorded. Stem sample bytes were not rehashed or decoded in this bounded inventory. The original model is pinnedfold0 0db596df… or the ensemble checkpoint-inventory digestfe2d1c48…; exact names/identities are retained in SAVED-PREDICTION-INVENTORY.json.

## Producer scope must remain historical

Original job receipts record1800-ish granted timeouts and3GiB/floor256 policy. They lack today's cleanup_complete/request/result/implementation publication chain. Stored complete status and matching old evaluation hashes support historical artifact provenance, without retroactively proving the new supervisor protocol. New scoring under the600s guard measures only evaluation, not a fresh600s producer run. Do not retrofit old limits, status fields, window choices or model declarations.

1054 references disagree on chorus/postchorus extent and final occurrence.1078 has no chorus in scorable regions but an unknown tail. The acquired currentMP3 versus indexed_vbr edition correspondence and training overlap remain unresolved; reference-end minus recorded duration is approximately0.09–0.11s for1054 and0.07–0.08s for1078. Such duration agreement does not establish timeline alignment. These files have already been examined developmentally; no held-out claim.

## Small executable next pass

Run the actual new script under the existing project guard with a **fresh ignored output file**. Start with1054ensemble/default guarded, then the same immutable result with explicitly separate raw policy, and1078/default guarded as the known-region absence control. The HTDemucs guarded result is a useful missing-second-occurrence case. No separation/model/activation loading is needed: the script consumes frozen segment JSON, source bytes for SHA, and reference texts.

From the Windows authoritative root, the scoring invocation is:

```text
.venv/Scripts/python.exe -B scripts/evaluate_structure_pilot.py benchmarks/salami-pilot/1054-manifest.json outputs/job-b57c3eca5a2446d783822ac6c350d128/structure.json benchmarks/salami-pilot/1054-ensemble-occurrence-guarded-NEW.json --labels guarded --occurrence-number 2
```

Use the root-owned guarded launcher rather than launching this command from this audit. For the raw diagnostic choose a different fresh output and --labels raw. For1078 use its existing manifest and job-4db... file. A manual selected end is optional; do not fit it to gold to turn measured error into acceptance.

Cloud availability was not queried by this local inventory. Existing manifests contain Windows absolute paths. If parent uses an already-owned cloud copy, first prove exact original source/prediction/reference hashes there; create a new ignored relocated reference manifest containing only path relocation plus unchanged source/reference identities, original-manifest provenance and unresolved edition/training notes. Keep the original manifest unchanged. No fake source stand-in, newly fabricated prediction or annotation rewrite can satisfy the original hashes. Do not upload media through this audit or reacquire anything.

SAVED-PREDICTION-INVENTORY.json contains identity/provenance metadata only, without raw annotation texts or prediction segments. Original datasets/results stay ignored. No local evaluation, audio decoding, project/model imports or new inference has occurred. Parent owns actual scoring and its final preserved receipts.
