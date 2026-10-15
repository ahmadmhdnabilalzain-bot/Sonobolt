# Recorded-reference BSR → DrumSep cascade

Research candidate only. It does not change the application, the published broad-only BSR comparison, the earlier HDEMUCS cascade, or the direct true-drums diagnostic. The earlier broad-only run completed at 545.051 seconds / about 2701 MiB; that is not a full-chain runtime qualification.

## Explicit new full-chain profile

`FULLCHAIN900` is **one total 900-second** measurement process/descendant-tree allowance, 3072 MiB maximum, CPU2, floor256 MiB and minimum-launch1536 MiB. BSR model construction, complete inference, model release, MDX model construction, complete inference, metrics and raw saves all use that one deadline. It is a declared new profile, not a 600-second cascade pass. Asset/source acquisition uses separate pre-inference setup guards; no measurement stage is restarted in another guard. Timeout or memory failure remains an actual failure, never a partially successful cascade.

Interface:

```
python -B development/bsr-cascade-candidate/cascade_runner.py --mode assets --work-root PATH
python -B development/kit-stem-separation-candidate/teacher.py --mode sources --work-root PATH
python -B development/bsr-cascade-candidate/cascade_runner.py --mode measure --work-root PATH
```

Root's named candidate guard wraps the entire final command. The assets command acquires exactly BSR checkpoint/config and MDX checkpoint/config; it never calls the HDEMUCS installer. Both upstream checkouts/package sources and every model file are admitted before loading. The BSR checkpoint's expected SHA256 is the observed raw acquisition digest from the previous actual run, **not a publisher checksum or license grant**. Read SOURCE.json for exact URLs, sizes, hashes and revisions.

## Signal path and original ownership

The exact teacher helper builds the same 30-second mixture of four recorded CC0 kick, snare, pizzicato and arco samples, fixed placements and gain. Saved gold kick/snare/bass and actual mixture energy freeze before inference. Previous raw/native/protocol/constructor identity is checked; equality to unavailable previous decoded PCM/whole WAVs is **unverified**. New file hashes, decoded PCM hashes and current owners are retained.

Run the same pinned author BSR class and demix, original configuration with CPU/FP32/batch1/noAMP, original flash_attn=True CPU SDPA. No architecture, chunk, overlap, rescaling, filter, fitted gain/delay or permutation change. Release BSR state/model/predictions and collect garbage before constructing MDX. This does not guarantee a low peak; the actual process-tree guard measures it.

Save raw BSR stems and retain their original physical identities and PCM hashes. The MDX input is **exactly that original saved BSR drums array**, full-band 44100-Hz stereo with unchanged frames and origin0; no shift, trim, EQ or independent gain. Both original file identity and consumed PCM hash must agree. Safe weights_only/mmap tensor loading, strict state and the existing ready-session adapter run DrumSep six heads once (batch1/overlap4), with finally-close. Total logical calls: **BSR1, DrumSep1, HDEMUCS0**. Multiple internal chunks are not additional logical calls.

Result `BSR-CASCADE-RESULT.json` includes BSR→MDX origin, both inventories/assets, input/reference/output file and PCM hashes, original owner stamps, profile, elapsed time, metrics and false quality-acceptance flag. `CASCADE-BSR-STAGE.json` is explicitly a partial-stage receipt, not completed cascade credit.

## Predeclared engineering screen and retained limitations

Use the unchanged named-reference scorer: final kick SNR ≥10 dB **and improvement ≥3 dB over the current BSR drums-as-kick proxy**, absent-region energy ≤1% of reference energy, all declared attack-crossing errors ≤10 ms; BSR bass SNR ≥10 dB and absent-region energy ≤1%; combined empty vocals+other energy ≤1% of the actual saved mixture energy. Exact-zero-error typed status is not converted to fake infinity. Keep snare, combined-drums and broad-drums-as-kick-proxy diagnostics; the last contains real snare energy and is not isolated kick. No threshold fitting or hidden baseline model call.

Save all six raw drum heads, five requested groups and two **explicit residuals** separately. Validate additive reconstruction. Residuals may contain any source and are not clean instruments. Raw FLOAT peaks can exceed full scale. This first controlled profile returns compact evidence only: **no listening exports or claimed −3 dB delivery**. A later delivery must reuse one shared nonboosting gain with fresh complete-file meters; no per-stem normalization/compression.

Five new software controls cover exact full-band handoff and additive residuals, changed input/same-byte owner substitution, exhausted total deadline, inference-failure cleanup, and true named kick/bass versus proxy scoring. Together with the immutable existing43 they declare48 prospective controls, not executed locally. Upstream nonfinite sanitization, overlapping teacher tails, weight commercial terms, natural-song transfer and professional listening acceptance remain unresolved limits.
