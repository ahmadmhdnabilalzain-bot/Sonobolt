# Two coherent public CC0 preview-kit fixtures — inactive source proposal

Exact parent: `49ff75317c32c7d0fa45c6c48db73b9ea57805d2`. This adapter does not
change canonical source, existing fixtures, model providers, quality thresholds,
or any earlier failure denominator. It acquires and builds fixtures only; it has
no model execution, scoring, workflow, publication or default activation path.

## Fixed source membership and rights

Exactly two same-author Freesound Song Construction Kit packs are selected:

| Case | Pack | Kick | Bass | Snare | Percussion | Main synth |
|---|---:|---:|---:|---:|---:|---:|
| ORION | 34410 | 623303 | 623300 | 623306 | 623301 | 623302 |
| WEB_CRAWLER | 34406 | 623186 | 623189 | 623191 | 623192 | 623193 |

Publisher: `deadrobotmusic`. The original HTML metadata, audited separately in
`.runtime/coherent-cc0-kit-audit`, declares CC0 1.0 per selected sound, common
pack membership and matching song-prefixed titles. SOURCES pins that inventory
and audit, the exact public page URLs, historical HTML hashes, explicit HQ MP3
preview URLs, roles and sound IDs. These first-party declarations support the
fixture; they are not independent proof of all underlying third-party rights.

Freesound's [official API overview](https://freesound.org/docs/api/overview.html)
distinguishes automatically generated MP3/OGG previews from original uploads.
Public previews do not require OAuth2; original downloads do. This adapter sends
no credentials or cookies, rejects redirects, and never requests an original
WAV, login, download or authenticated route. It has no alternate-host fallback,
retry, API key or account-creation path.

For each selected kit, acquisition retrieves its public pack page and five
public sound pages, validates exact current role/title/member/pack/CC0/HQ URL
witnesses, then retrieves only those five explicit HQ MP3s. Current page bytes
are retained and hashed. Historical HTML hashes remain historical witnesses;
changing counters on a page do not masquerade as identical HTML. No publisher
media digest or media byte size was found in the metadata audit. The first
actual acquisition must therefore freeze observed response bytes and SHA-256
before any decoding. A later build must consume those exact owned files.

## Native extent and constructed input

Orion original uploads are declared 60 seconds, Web Crawler 41.3793 seconds.
**Those declarations do not establish preview duration, rate or channel count.**
On Ubicloud, ffprobe must identify exactly one MP3 audio stream at 44.1 kHz stereo.
A finite, positive ffprobe duration at most90 seconds is required before decoding;
a bounded saved WAV size is required before allocating its decoded array.
FFmpeg decodes the whole stream to FLOAT WAV without rate/channel conversion,
cropping, alignment, normalization or filtering. SoundFile then reads the saved
full stream and records actual frames/rate/channels/PCM hash. Full decoded
extents are retained, including everything after the test slice. A preview must
contain at least 1,323,000 actual decoded stereo frames and no more than 90
seconds. A shorter, mono, different-rate or nonfinite preview is refused; it is
not padded, stretched, converted or replaced.

The fixture uses native frames `[0,1323000)` of each layer, a genuine common
30-second window. Each layer's decoded samples retain gain 1.0 and source frame
zero. No per-layer or common input normalization, gain matching, sample-offset
fit, transient alignment, compression or clipping is applied. The input is a
FLOAT64 sum of those decoded FLOAT32 layers rounded once to FLOAT32 and saved.
It can exceed nominal full scale; the FLOAT WAV preserves that fact and records
the actual sample peak instead of adding a limiter.

This preserves **relative levels of the downloaded previews**. Whether Freesound
encoded those previews with exactly the original relative gains, encoder delay,
phase or alignment is unverified. No claim is made that the sum equals the
publisher's full mix, original master, or all of the original song's parts. The
Full Mix, secondary synth, textures, fills and vocals are not acquired. These are
two musically related five-layer constructions, not two complete original songs.

## Gold groups and honest applicability

All truth arrays are constructed before models from the same saved source lanes:

- `kick`: the Kick preview slice.
- `bass`: the Bass preview slice.
- `nonkick_percussion`: FLOAT64 sum of Snare and Percussion, rounded once.
- `melodic`: the Main Synth preview slice.
- `vocals`: exact zero for this constructed input, not positive vocal ground truth.

Group membership is fixed by the immutable catalogue. There is no residual-as-GT,
inference-derived label or source substitution. Separate FLOAT32 summations can
differ by rounding: the fixture records measured maximum absolute reconstruction
error and a conservative absolute roundoff bound. It does not claim one ULP near
zero or fit any output to force equality.

`FIXTURE-FREEZE.json` is published with original/group/full-source file and PCM
hashes, acquisition hash, source membership, input energy, native extent and
physical ownership proofs before a model can consume the returned input. File,
memory and deadline checks repeat after terminal stdout. Failure revokes only
this fixture's owned completion report; source bytes and failed outputs remain.

The unchanged original scalar criteria are pinned as reference for a future
consumer. Positive kick/bass/nonkick reconstruction SNR against these constructed
contributors is meaningful. Each selected lane has full-window contribution
support; off-support energy would be vacuous and is explicitly **not** a validated
silence-leakage test. No independently annotated kick-attack events are supplied.
Positive-SNR applicability is recorded separately for each saved group's positive
reference energy; a silent group has no positive denominator. Zero-vocal
allocation applicability likewise requires positive actual mixture energy.
The adapter does not claim the original attack or nonvacuous off-support gates
have been exercised. No isolated-hat target, positive vocal target, genre-wide,
unseen-song, professional-purity or clean-stage acceptance is established.

## Future Ubicloud-only use

```text
python -B development/coherent-cc0-preview-candidate/fixture.py acquire --case ORION --output NEW_ACQUISITION_ROOT
python -B development/coherent-cc0-preview-candidate/fixture.py build --case ORION --output NEW_FIXTURE_ROOT --acquisition-path NEW_ACQUISITION_ROOT/ACQUISITION.json
```

Repeat with WEB_CRAWLER in a separate root. Every root is exclusive. Acquisition
has a 300-second whole budget, one request per resource, 120 seconds per request,
2 MiB per HTML page and 8 MiB per preview. Whole build is 300 seconds; each
ffprobe/FFmpeg process is limited to 90 seconds and the remaining whole budget.
An enclosing original supervised 600-second/3,072 MiB guard remains required by
the future workflow. This source proposal does not install or launch it.

The returned API is `build_fixture(work,case_id,acquisition_path=...)`, with
`original`, `input_record`, `input_proof`, `group_references`, `group_support`,
`freeze`, `freeze_path`, and `frozen_file_proofs`. Its physical proof tuple is
compatible with the existing raw providers. References are not passed to a raw
provider; the future caller must keep scoring after prediction sealing.

Fifteen prospective source controls cover the fixed catalogue, current licence
and member refusal, prohibited routes, terminal socket reads, truncation/no
retry, case-scoped acquisition, forged/cross-case associations, exact unscaled
partition, invalid geometry, antiphase channels, full native decode, connected
tail retention, terminal memory mutation and stdout-failure revocation. They are
authored for Ubicloud and have not run here. No local target imports, tests,
media acquisition, decoding, DSP, model execution or publication occurred.
