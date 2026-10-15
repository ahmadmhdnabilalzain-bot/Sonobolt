# Two fixed reusable-five-head trials

This held, unexecuted source proposal is based on exact
`44701d3ee28d7b18ce6ae3e69645066dd246b76f`. Its four files accompany the
four unchanged, separately reviewed provider files. With a root-owned workflow
and source manifest, the eventual packet has ten Git paths. It changes no
canonical source, permanent tests, original criteria or default activation.

There are exactly two declared trials, not two interchangeable benchmarks:

1. **V08**: the same full 40-second controlled remix of recorded sources,
   including the complete 35.208-second V2 recording. This has five-group
   reference targets and the original thirteen engineering checks. It is not
   a natural song or a withheld genre test.
2. **Rxbyn – Bad Side**: the same public full recording identity, decoded
   natively and cropped to unchanged frames0–1323000, a 30-second stereo
   44.1-kHz excerpt. This returns ten audible candidate WAVs. It has no natural
   isolation ground truth and cannot pass an isolation-quality screen.

The catalogue, recording/source identities and original V08 metadata are frozen
in SOURCE.json before any actual operation. Failed original variety, recovery,
FT and paired-component cases remain in their original denominators. No case
substitution, per-case model selection, new threshold or inferred professional
judgment is introduced.

## Commands and original execution boundary

```text
# Separate setup, under the original600-second software guard:
python development/five-head-reusable-candidate/provider.py --mode assets --work-root NEW_ASSET_ROOT

# Separate fixed source acquisition, under the original600-second guard:
python development/stem-variety-candidate/fixture.py acquire --case V08 --output NEW_SOURCE_ROOT

# Each following complete case gets ONE existing900-second guard:
python development/bsr-cascade-candidate/run_cascade_guard.py --minimum-launch-mib 1536 -- python -B development/five-head-trial/runner.py --mode measure --work-root NEW_CASE_ROOT --asset-work-root ASSET_ROOT --acquisition-path NEW_SOURCE_ROOT/ACQUISITION.json
python development/bsr-cascade-candidate/run_cascade_guard.py --minimum-launch-mib 1536 -- python -B development/five-head-trial/runner.py --mode preview --work-root NEW_PREVIEW_ROOT --asset-work-root ASSET_ROOT
```

The enclosing wrapper is the **unchanged existing** `run_cascade_guard.py`,
actual guard profile `full-bsr-mdx-cascade-900s-v1`. `FIVE_HEAD900` is the provider
operation alias, not a renamed or modified supervisor. Its original numeric
limits remain900seconds/3072MiB process tree/256MiB available floor/1536MiB
launch minimum/two CPU threads. No original600-second full-chain pass is
claimed. Each original monotonic start covers input preparation, exactly one
BSR plus one new-five-head forward, saves, scoring/export and final publication.
There are zero FT, HDEMUCS and old-six forwards. The actual outer guard and
dependency setup are supplied by the root-owned workflow, not these four files.

## V08 measurement

The existing frozen fixture constructor creates the unchanged original and
reference files before inference. The raw provider receives only original PCM,
its saved input record/owner, original model admission and shared clock. Gold,
supports, transcript, metrics and pass flags are absent from that API.

Immediately after the raw call, the driver rechecks every retained owner and
seals all16 raw files, inference metadata and exact in-memory array identities
in `RAW-OUTPUT-SEALED.json`. Float64 sums are hashed before FLOAT32 rounding,
so a change hidden by the saved representation is also detected. Scoring begins
only after this seal. These same arrays, source files, gold files, source/recipe
identities, criteria and seal are checked again before final result publication.

The original V08 result is a hash-pinned historical association. Native input
PCM, all five gold PCM hashes, source catalogue, source hashes, complete recipe,
native mappings, supports and membership must match it. Whole WAV-container
identity is not required because a FLOAT WAV PEAK timestamp can change without
changing PCM. Prior result scalars are not substituted for current measurements.

The current drums-as-kick proxy is measured **fresh from this candidate's BSR
drums** after the seal, against the original kick reference. There is no extra
broad forward and no HD/FT proxy. The original13 checks still require every
positive group raw SNR>=10dB, off-support energy<=1% of its reference, combined
empty allocation<=1% of actual saved mixture energy, unchanged kick crossings
within10ms and kick improvement>=3dB over that current broad-drums proxy.
The authoritative check implementation and CRITERIA.json are reused byte-exact.

`MEASURE-RESULT.json` has `status=measured`, `case=V08`, exact model-call counts,
fresh metrics/proxy, baseline association and `assessment.engineering_screen_pass`.
A successful measurement process does **not** mean its screen passed. The
workflow must require that assessment to be true, retain the false result if
not, and must never promote it to clean/professional or general music quality.
The observed old/current BSR drums PCM match is reported separately; no old
proxy is reused even if that match is exact.

## Natural audio return

Acquisition and export reuse the prior natural preview's explicitly pinned
source/function logic, copied into this driver rather than importing an absent
sibling branch. The only numeric export-policy change is the root-authorized
common true-peak aim of-3.9dBFS instead of-3.2dBFS. Raw isolation and engineering
criteria are unchanged.

The known public recording is acquired at its pinned URL/byte count/SHA-256,
then fully decoded with FFmpeg to native FLOAT32 without resampling, downmixing,
seek, normalization or cropping at an encoded packet boundary. The source clock
is native decoded frame0; no encoded-delay/packet mapping is asserted. The
unchanged first30seconds are saved and retained before inference.

After the same raw-output seal, export candidates are the reference; vocals,
melodic, bass, kick, non-kick percussion; and snare, hi-hat, drum residual and
broad residual diagnostics. They preserve all raw groups and keep both residuals
separate. Every candidate must match its saved raw FLOAT32 PCM. Fresh whole-file
meters over all ten determine **one common nonboosting scalar**. Every saved
output is exactly FLOAT32(FLOAT64(raw FLOAT32)*common gain), read back, metered
over its complete duration and required to have sample and true peaks<=-3dBFS.
There is no EQ, limiter, compression, resampling, waveform retiming, per-stem
gain fitting or residual addback.

The ten files are `reference.wav`, `vocals.wav`, `melodic.wav`, `bass.wav`,
`kick.wav`, `nonkick_percussion.wav`, `snare.wav`, `hi_hat.wav`,
`drum_residual.wav` and `broad_residual.wav`, under `export/`, with
`ATTRIBUTION.txt` and `RESULT.json`. The result status is
`listening_candidate_created_quality_unqualified`; `technical_export_pass`
means only native/file/peak checks. Isolation, professional listening, natural
ground truth and engineering-screen claims remain explicitly false. CC-BY3.0
recording attribution is preserved; checkpoint commercial eligibility remains
unestablished.

## Prospective software controls

```text
python -m pytest -q --import-mode=importlib -o addopts='' development/five-head-trial/test_runner.py --junitxml=verification/five-head-trial.xml
```

Controls use real temporary PCM/file ownership and explicitly synthetic inference,
fixture and meter seams. They cover fixed catalogue/full-tail identity, exact
unrounded raw sealing, model-input argument separation and ordering before gold,
ten-file common-gain delivery with actual attenuation, fresh peak rejection,
postwrite mutation/stdout revocation, source drift, gold-memory integrity and
technical-versus-isolation labeling. They do not load a model or prove natural
musical quality. Source AST/JSON/whitespace inspection is the only local check;
all functional software, model, resource and audio trials remain pending on
Ubicloud after independent review and publication.
